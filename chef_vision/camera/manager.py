"""Runs the selected camera in a background thread and keeps the latest frame.

The UI polls `latest_frame()` for the preview. Frames never leave this machine
unless the user explicitly asks Chef Vision a question.
"""

from __future__ import annotations

import enum
import logging
import threading
import time
from typing import Callable

import numpy as np

from chef_vision.camera.base import CameraInfo, CameraSource

log = logging.getLogger(__name__)


class CameraStatus(enum.Enum):
    NO_CAMERA = "No camera selected"
    CONNECTING = "Connecting to camera..."
    LIVE = "Live"
    DISCONNECTED = "Camera disconnected - trying to reconnect..."


class CameraManager:
    def __init__(
        self,
        source_factory: Callable[[CameraInfo], CameraSource],
        max_failed_reads: int = 30,
        retry_interval: float = 2.0,
    ) -> None:
        self._source_factory = source_factory
        self._max_failed_reads = max_failed_reads
        self._retry_interval = retry_interval

        self._lock = threading.Lock()
        self._frame: np.ndarray | None = None
        self._frame_time = 0.0
        self._status = CameraStatus.NO_CAMERA
        self._camera: CameraInfo | None = None
        self._thread: threading.Thread | None = None
        self._stop_event: threading.Event | None = None

    # ----- public API -------------------------------------------------
    @property
    def camera(self) -> CameraInfo | None:
        return self._camera

    @property
    def status(self) -> CameraStatus:
        return self._status

    def select(self, info: CameraInfo | None) -> None:
        """Switch to another camera (or None to turn the camera off)."""
        previous_thread, previous_stop = self._thread, self._stop_event
        if previous_stop is not None:
            previous_stop.set()

        with self._lock:
            self._frame = None
            self._frame_time = 0.0
        self._camera = info

        if info is None:
            self._thread = self._stop_event = None
            self._status = CameraStatus.NO_CAMERA
            return

        stop = threading.Event()
        self._stop_event = stop
        self._status = CameraStatus.CONNECTING
        self._thread = threading.Thread(
            target=self._run,
            args=(info, stop, previous_thread),
            name=f"camera-{info.id}",
            daemon=True,
        )
        self._thread.start()

    def latest_frame(self, max_age: float | None = None) -> np.ndarray | None:
        """A copy of the newest frame, or None if there isn't a recent one."""
        with self._lock:
            if self._frame is None:
                return None
            if max_age is not None and time.monotonic() - self._frame_time > max_age:
                return None
            return self._frame.copy()

    def stop(self, timeout: float = 2.0) -> None:
        thread = self._thread
        self.select(None)
        if thread is not None:
            thread.join(timeout)

    # ----- background thread ------------------------------------------
    def _set_status(self, stop: threading.Event, status: CameraStatus) -> None:
        if not stop.is_set():  # ignore updates from a camera we've switched away from
            self._status = status

    def _run(
        self,
        info: CameraInfo,
        stop: threading.Event,
        previous_thread: threading.Thread | None,
    ) -> None:
        # Let the old camera release the device before we open (matters when
        # re-selecting the same camera).
        if previous_thread is not None and previous_thread is not threading.current_thread():
            previous_thread.join(timeout=3.0)

        source: CameraSource | None = None
        try:
            while not stop.is_set():
                source = self._source_factory(info)
                self._set_status(stop, CameraStatus.CONNECTING)
                if not source.open():
                    log.info("Could not open %s; retrying", info.label)
                    source.close()
                    self._set_status(stop, CameraStatus.DISCONNECTED)
                    stop.wait(self._retry_interval)
                    continue

                log.info("Camera %s opened", info.label)
                failures = 0
                while not stop.is_set():
                    frame = source.read()
                    if frame is None:
                        failures += 1
                        if failures >= self._max_failed_reads:
                            log.warning("Camera %s stopped sending frames", info.label)
                            break
                        stop.wait(0.02)
                        continue
                    failures = 0
                    with self._lock:
                        # Checked under the lock: select() sets `stop` before it
                        # clears the frame, so a switched-away camera can't sneak
                        # one last frame in.
                        if stop.is_set():
                            break
                        self._frame = frame
                        self._frame_time = time.monotonic()
                    self._set_status(stop, CameraStatus.LIVE)

                source.close()
                if not stop.is_set():
                    with self._lock:
                        self._frame = None
                    self._set_status(stop, CameraStatus.DISCONNECTED)
                    stop.wait(self._retry_interval)
        except Exception:
            log.exception("Camera thread crashed")
            self._set_status(stop, CameraStatus.DISCONNECTED)
        finally:
            if source is not None:
                source.close()
