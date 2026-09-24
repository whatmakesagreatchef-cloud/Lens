"""Abstract camera interfaces."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

import numpy as np


@dataclass(frozen=True)
class CameraInfo:
    """Describes one camera the user can pick.

    `id` is unique across all providers, e.g. "webcam:0".
    `kind` names the provider that created it, e.g. "webcam".
    `options` carries provider-specific details (device index, URL, ...).
    """

    id: str
    name: str
    kind: str
    options: dict[str, Any] = field(default_factory=dict, compare=False, hash=False)

    @property
    def label(self) -> str:
        return self.name


class CameraSource(ABC):
    """A single live video source. Frames are BGR numpy arrays (OpenCV layout)."""

    def __init__(self, info: CameraInfo) -> None:
        self.info = info

    @abstractmethod
    def open(self) -> bool:
        """Connect to the camera. Returns True on success."""

    @abstractmethod
    def read(self) -> np.ndarray | None:
        """Return the next frame, or None if no frame could be read."""

    @abstractmethod
    def close(self) -> None:
        """Release the camera. Must be safe to call more than once."""

    @property
    @abstractmethod
    def is_open(self) -> bool:
        ...


class CameraProvider(ABC):
    """Discovers cameras of one kind and creates sources for them."""

    kind: str = "abstract"

    @abstractmethod
    def list_cameras(self, in_use: set[str] | None = None) -> list[CameraInfo]:
        """Return the cameras currently available.

        `in_use` holds ids of cameras the app already has open; providers should
        report them as available without re-probing (probing an open device can
        fail on Windows).
        """

    @abstractmethod
    def create_source(self, info: CameraInfo) -> CameraSource:
        ...
