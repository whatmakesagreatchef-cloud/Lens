"""Test doubles that stand in for real cameras and AI services."""

from __future__ import annotations

import numpy as np

from chef_vision.camera.base import CameraInfo, CameraProvider, CameraSource
from chef_vision.vision.base import VisionProvider


def make_frame(width: int = 640, height: int = 480, value: int = 120) -> np.ndarray:
    return np.full((height, width, 3), value, dtype=np.uint8)


class FakeSource(CameraSource):
    """A camera that can be told to fail or unplug itself."""

    def __init__(self, info: CameraInfo, frames_before_unplug: int | None = None,
                 can_open: bool = True) -> None:
        super().__init__(info)
        self.frames_before_unplug = frames_before_unplug
        self.can_open = can_open
        self._open = False
        self.reads = 0

    def open(self) -> bool:
        self._open = self.can_open
        return self._open

    def read(self):
        if not self._open:
            return None
        self.reads += 1
        if self.frames_before_unplug is not None and self.reads > self.frames_before_unplug:
            return None
        return make_frame()

    def close(self) -> None:
        self._open = False

    @property
    def is_open(self) -> bool:
        return self._open


class FakeProvider(CameraProvider):
    kind = "fake"

    def __init__(self, count: int = 2) -> None:
        self.count = count

    def list_cameras(self, in_use=None):
        return [CameraInfo(id=f"fake:{i}", name=f"Fake {i}", kind=self.kind) for i in range(self.count)]

    def create_source(self, info):
        return FakeSource(info)


class RecordingVision(VisionProvider):
    name = "recording"

    def __init__(self, answer: str = "I can see a chopping board.") -> None:
        self.answer = answer
        self.calls: list[tuple[bytes, str, str]] = []

    def analyse(self, image_jpeg, question, system_prompt):
        self.calls.append((image_jpeg, question, system_prompt))
        return self.answer
