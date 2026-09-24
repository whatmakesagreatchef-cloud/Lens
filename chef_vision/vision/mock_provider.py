"""Offline demo provider: no internet or API key needed.

Useful for checking the camera and interface work before adding a real key.
"""

from __future__ import annotations

import io

from PIL import Image

from chef_vision.vision.base import VisionProvider


class MockVisionProvider(VisionProvider):
    name = "mock"

    @property
    def model(self) -> str:
        return "demo"

    def analyse(self, image_jpeg: bytes, question: str, system_prompt: str) -> str:
        with Image.open(io.BytesIO(image_jpeg)) as image:
            width, height = image.size
        return (
            f"DEMO MODE - no AI connected. I received a {width} by {height} image and your "
            f"question: \"{question}\". Add an API key in the .env file and set "
            "CHEF_VISION_PROVIDER=anthropic to get real answers."
        )
