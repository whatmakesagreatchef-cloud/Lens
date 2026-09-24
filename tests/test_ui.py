"""Smoke test: builds the real window with fake camera + fake AI and presses buttons."""

import os
import time

import pytest

tk = pytest.importorskip("tkinter")
ctk = pytest.importorskip("customtkinter")

from chef_vision.camera import CameraManager, CameraRegistry
from chef_vision.config import Settings
from chef_vision.speech.tts import NullSpeaker
from chef_vision.ui.app import ChefVisionApp, configure_appearance

from tests.fakes import FakeProvider, RecordingVision


@pytest.fixture
def root():
    if os.name != "nt" and not os.environ.get("DISPLAY"):
        pytest.skip("no display available")
    try:
        configure_appearance()
        root = ctk.CTk()
    except tk.TclError:
        pytest.skip("cannot open a window")
    yield root
    try:
        root.destroy()
    except tk.TclError:
        pass


def pump(root, seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        root.update()
        time.sleep(0.01)


def pump_until(root, condition, timeout=5.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        root.update()
        if condition():
            return True
        time.sleep(0.01)
    return False


def test_full_ask_loop(root):
    vision = RecordingVision("I can see approximately six plated portions.")
    registry = CameraRegistry([FakeProvider(count=2)])
    manager = CameraManager(registry.create_source)
    app = ChefVisionApp(root, Settings(provider="fake", speak=False), registry, manager,
                        NullSpeaker(), lambda s: vision)

    assert pump_until(root, lambda: app._photo is not None), "preview should show frames"
    assert list(app.camera_menu.cget("values")) == ["Fake 0", "Fake 1"]

    # quick action
    app.action_buttons[2].invoke()
    assert "ANALYSING" in app.activity.cget("text")  # analysing indicator shown
    assert pump_until(root, lambda: not app._busy)
    assert "six plated portions" in app.response_text()
    assert vision.calls[0][1].startswith("How many portions")

    # typed question
    app.question_entry.insert(0, "Is anything missing?")
    app.ask_button.invoke()
    assert pump_until(root, lambda: len(vision.calls) == 2 and not app._busy)
    assert vision.calls[1][1] == "Is anything missing?"

    # switch camera
    app._on_camera_chosen("Fake 1")
    assert manager.camera.id == "fake:1"

    # no frames are sent without a button press
    pump(root, 0.3)
    assert len(vision.calls) == 2
    app.close()


def test_no_camera_message(root):
    vision = RecordingVision()
    registry = CameraRegistry([FakeProvider(count=0)])
    app = ChefVisionApp(root, Settings(provider="fake", speak=False), registry,
                        CameraManager(registry.create_source), NullSpeaker(), lambda s: vision)
    assert pump_until(root, lambda: not app._refreshing)
    app.ask("What can you see?")
    assert "can't see anything" in app.response_text()
    assert vision.calls == []
    app.close()
