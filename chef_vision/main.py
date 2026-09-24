"""Starts Chef Vision."""

from __future__ import annotations

import logging
import sys

from chef_vision.config import PROJECT_ROOT, Settings


def _setup_logging() -> None:
    log_dir = PROJECT_ROOT / "logs"
    handlers: list[logging.Handler] = [logging.StreamHandler(sys.stdout)]
    try:
        log_dir.mkdir(exist_ok=True)
        handlers.append(logging.FileHandler(log_dir / "chef_vision.log", encoding="utf-8"))
    except OSError:
        pass
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=handlers,
    )


def main() -> None:
    _setup_logging()
    log = logging.getLogger("chef_vision")

    try:
        import customtkinter as ctk
    except ImportError as exc:
        print(f"A required part is missing ({exc}). Double-click install.bat to fix it.")
        sys.exit(1)

    from chef_vision.camera import CameraManager, CameraRegistry
    from chef_vision.camera.webcam import WebcamProvider
    from chef_vision.speech import create_speaker
    from chef_vision.ui.app import ChefVisionApp, configure_appearance
    from chef_vision.vision import create_provider

    settings = Settings.from_env()
    log.info("Starting Chef Vision (provider=%s, model=%s)", settings.provider, settings.model)

    # Future camera types (OBS stream, Meta Ray-Ban, IP cameras) register here.
    registry = CameraRegistry([WebcamProvider(max_devices=settings.max_cameras)])
    camera = CameraManager(registry.create_source)
    speaker = create_speaker(enabled=settings.speak, rate=settings.speech_rate)

    configure_appearance()
    root = ctk.CTk()
    ChefVisionApp(root, settings, registry, camera, speaker, create_provider)
    root.mainloop()


if __name__ == "__main__":
    main()
