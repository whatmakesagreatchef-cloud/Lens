"""Collects all camera providers so the app sees one combined camera list."""

from __future__ import annotations

import logging

from chef_vision.camera.base import CameraInfo, CameraProvider, CameraSource

log = logging.getLogger(__name__)


class CameraRegistry:
    def __init__(self, providers: list[CameraProvider] | None = None) -> None:
        self._providers: dict[str, CameraProvider] = {}
        for provider in providers or []:
            self.register(provider)

    def register(self, provider: CameraProvider) -> None:
        """Add a camera family, e.g. a future MetaRayBanProvider or StreamProvider."""
        self._providers[provider.kind] = provider

    def list_cameras(self, in_use: set[str] | None = None) -> list[CameraInfo]:
        cameras: list[CameraInfo] = []
        for provider in self._providers.values():
            try:
                cameras.extend(provider.list_cameras(in_use=in_use))
            except Exception:
                log.exception("Camera provider %s failed to list cameras", provider.kind)
        return cameras

    def create_source(self, info: CameraInfo) -> CameraSource:
        provider = self._providers.get(info.kind)
        if provider is None:
            raise KeyError(f"No camera provider registered for '{info.kind}'")
        return provider.create_source(info)
