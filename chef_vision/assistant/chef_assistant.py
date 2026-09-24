"""Glue between a captured frame, the vision provider and the chef's question."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass

import numpy as np

from chef_vision.assistant.prompts import DEFAULT_QUESTION, SYSTEM_PROMPT
from chef_vision.vision.base import VisionError, VisionProvider
from chef_vision.vision.images import frame_to_jpeg

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class ChefAnswer:
    question: str
    text: str
    ok: bool
    seconds: float
    provider: str = ""
    model: str = ""


class ChefAssistant:
    def __init__(self, provider: VisionProvider, system_prompt: str = SYSTEM_PROMPT) -> None:
        self.provider = provider
        self.system_prompt = system_prompt

    def ask(self, frame_bgr: np.ndarray | None, question: str) -> ChefAnswer:
        question = (question or "").strip() or DEFAULT_QUESTION
        started = time.monotonic()

        def answer(text: str, ok: bool) -> ChefAnswer:
            return ChefAnswer(
                question=question,
                text=text,
                ok=ok,
                seconds=time.monotonic() - started,
                provider=self.provider.name,
                model=self.provider.model,
            )

        if frame_bgr is None:
            return answer(
                "I can't see anything right now. Check the camera is connected and the "
                "live preview is showing, then try again.",
                ok=False,
            )
        try:
            image = frame_to_jpeg(frame_bgr)
            log.info("Sending %d KB image to %s", len(image) // 1024, self.provider.name)
            text = self.provider.analyse(image, question, self.system_prompt)
            return answer(text, ok=True)
        except VisionError as exc:
            log.warning("Vision error: %s", exc)
            return answer(str(exc), ok=False)
        except Exception as exc:  # never let one bad request crash the app
            log.exception("Unexpected error while analysing image")
            return answer(f"Something went wrong: {exc}", ok=False)
