"""Picks the vision provider named in the settings."""

from __future__ import annotations

from typing import Callable

from chef_vision.config import Settings
from chef_vision.vision.base import VisionError, VisionProvider


def _anthropic(settings: Settings) -> VisionProvider:
    from chef_vision.vision.anthropic_provider import AnthropicVisionProvider

    return AnthropicVisionProvider(
        api_key=settings.anthropic_api_key, model=settings.model, effort=settings.effort
    )


def _mock(settings: Settings) -> VisionProvider:
    from chef_vision.vision.mock_provider import MockVisionProvider

    return MockVisionProvider()


# Add new providers here, e.g. "local": _local_model
_PROVIDERS: dict[str, Callable[[Settings], VisionProvider]] = {
    "anthropic": _anthropic,
    "mock": _mock,
}


def available_providers() -> list[str]:
    return sorted(_PROVIDERS)


def create_provider(settings: Settings) -> VisionProvider:
    factory = _PROVIDERS.get(settings.provider)
    if factory is None:
        raise VisionError(
            f"Unknown AI provider '{settings.provider}'. "
            f"Set CHEF_VISION_PROVIDER to one of: {', '.join(available_providers())}."
        )
    return factory(settings)
