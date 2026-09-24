"""Application settings, read from environment variables / a .env file.

Nothing secret is hard-coded here. Copy .env.example to .env and edit it.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _load_dotenv() -> None:
    try:
        from dotenv import load_dotenv
    except ImportError:  # python-dotenv is optional at runtime
        return
    load_dotenv(PROJECT_ROOT / ".env", override=False)


def _bool(value: str | None, default: bool) -> bool:
    if value is None or value.strip() == "":
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _int(value: str | None, default: int) -> int:
    try:
        return int(value) if value not in (None, "") else default
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    provider: str = "anthropic"
    anthropic_api_key: str = ""
    model: str = "claude-opus-5"
    effort: str = "low"
    speak: bool = True
    speech_rate: int = 1
    max_cameras: int = 6

    @classmethod
    def from_env(cls, load_file: bool = True) -> "Settings":
        if load_file:
            _load_dotenv()
        env = os.environ
        effort = (env.get("CHEF_VISION_EFFORT") or "low").strip().lower()
        if effort not in {"low", "medium", "high", "xhigh", "max"}:
            effort = "low"
        return cls(
            provider=(env.get("CHEF_VISION_PROVIDER") or "anthropic").strip().lower(),
            anthropic_api_key=(env.get("ANTHROPIC_API_KEY") or "").strip(),
            model=(env.get("CHEF_VISION_MODEL") or "claude-opus-5").strip(),
            effort=effort,
            speak=_bool(env.get("CHEF_VISION_SPEAK"), True),
            speech_rate=max(-10, min(10, _int(env.get("CHEF_VISION_SPEECH_RATE"), 1))),
            max_cameras=max(1, min(20, _int(env.get("CHEF_VISION_MAX_CAMERAS"), 6))),
        )
