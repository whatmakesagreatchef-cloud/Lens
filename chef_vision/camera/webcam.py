"""USB / built-in webcams and virtual cameras (e.g. OBS Virtual Camera) via OpenCV."""

from __future__ import annotations

import logging
import sys

import cv2
import numpy as np

from chef_vision.camera.base import CameraInfo, CameraProvider, CameraSource

log = logging.getLogger(__name__)

try:  # probing empty camera slots makes OpenCV print harmless warnings
    cv2.utils.logging.setLogLevel(cv2.utils.logging.LOG_LEVEL_ERROR)
except AttributeError:
    pass

IS_WINDOWS = sys.platform.startswith("win")


def _backend() -> int:
    # DirectShow opens quickly on Windows and uses the same device order as
    # the names reported by pygrabber, so names and indexes line up.
    return cv2.CAP_DSHOW if IS_WINDOWS else cv2.CAP_ANY


def _windows_device_names() -> list[str] | None:
    """Real device names on Windows, e.g. ['Integrated Camera', 'OBS Virtual Camera']."""
    if not IS_WINDOWS:
        return None
    try:
        from pygrabber.dshow_graph import FilterGraph
    except Exception:  # pygrabber not installed or COM unavailable
        return None
    try:
        return list(FilterGraph().get_input_devices())
    except Exception as exc:
        log.warning("Could not read webcam names: %s", exc)
        return None


class WebcamSource(CameraSource):
    def __init__(self, info: CameraInfo) -> None:
        super().__init__(info)
        self._cap: cv2.VideoCapture | None = None

    @property
    def index(self) -> int:
        return int(self.info.options["index"])

    def open(self) -> bool:
        self.close()
        cap = cv2.VideoCapture(self.index, _backend())
        if not cap.isOpened():
            cap.release()
            return False
        # Ask for HD; cameras that can't do it fall back to their default.
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        self._cap = cap
        return True

    def read(self) -> np.ndarray | None:
        if self._cap is None:
            return None
        try:
            ok, frame = self._cap.read()
        except cv2.error as exc:
            log.warning("Camera read error: %s", exc)
            return None
        if not ok or frame is None or frame.size == 0:
            return None
        return frame

    def close(self) -> None:
        if self._cap is not None:
            try:
                self._cap.release()
            finally:
                self._cap = None

    @property
    def is_open(self) -> bool:
        return self._cap is not None and self._cap.isOpened()


class WebcamProvider(CameraProvider):
    kind = "webcam"

    def __init__(self, max_devices: int = 6) -> None:
        self.max_devices = max_devices

    @staticmethod
    def make_info(index: int, name: str | None = None) -> CameraInfo:
        return CameraInfo(
            id=f"webcam:{index}",
            name=name or f"Camera {index + 1}",
            kind=WebcamProvider.kind,
            options={"index": index},
        )

    def list_cameras(self, in_use: set[str] | None = None) -> list[CameraInfo]:
        in_use = in_use or set()
        names = _windows_device_names()
        if names is not None:
            # Windows told us exactly which devices exist; no need to probe.
            return [self.make_info(i, f"{n}  (#{i + 1})") for i, n in enumerate(names)]

        cameras: list[CameraInfo] = []
        for index in range(self.max_devices):
            info = self.make_info(index)
            if info.id in in_use or self._probe(index):
                cameras.append(info)
        return cameras

    @staticmethod
    def _probe(index: int) -> bool:
        cap = cv2.VideoCapture(index, _backend())
        try:
            if not cap.isOpened():
                return False
            ok, _ = cap.read()
            return bool(ok)
        except cv2.error:
            return False
        finally:
            cap.release()

    def create_source(self, info: CameraInfo) -> CameraSource:
        return WebcamSource(info)
