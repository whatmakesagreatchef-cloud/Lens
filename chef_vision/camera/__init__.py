"""Camera input layer.

Everything that produces video frames implements `CameraSource`, and each
family of sources (USB webcams, OBS Virtual Camera, future Meta Ray-Ban glasses,
network streams...) is discovered by a `CameraProvider`. The rest of the app only
talks to the `CameraRegistry` and `CameraManager`, so new camera types can be
added without touching the UI or the AI code.
"""

from chef_vision.camera.base import CameraInfo, CameraProvider, CameraSource
from chef_vision.camera.manager import CameraManager, CameraStatus
from chef_vision.camera.registry import CameraRegistry

__all__ = [
    "CameraInfo",
    "CameraProvider",
    "CameraSource",
    "CameraManager",
    "CameraStatus",
    "CameraRegistry",
]
