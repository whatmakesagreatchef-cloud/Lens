"""Provider-neutral interface for image understanding."""

from __future__ import annotations

from abc import ABC, abstractmethod


class VisionError(Exception):
    """A problem the user should be told about in plain language."""


class VisionProvider(ABC):
    name: str = "abstract"

    @property
    def model(self) -> str:
        return ""

    @abstractmethod
    def analyse(self, image_jpeg: bytes, question: str, system_prompt: str) -> str:
        """Send one JPEG image plus a question; return the answer text.

        Raise `VisionError` with a friendly message when something goes wrong.
        """
