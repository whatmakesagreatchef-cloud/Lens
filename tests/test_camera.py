import time

from chef_vision.camera import CameraManager, CameraRegistry, CameraStatus
from chef_vision.camera.base import CameraInfo
from chef_vision.camera.webcam import WebcamProvider

from tests.fakes import FakeProvider, FakeSource


def wait_for(condition, timeout=3.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if condition():
            return True
        time.sleep(0.01)
    return False


INFO = CameraInfo(id="fake:0", name="Fake 0", kind="fake")


def test_registry_combines_providers_and_creates_sources():
    registry = CameraRegistry([FakeProvider(count=3)])
    cameras = registry.list_cameras()
    assert [c.id for c in cameras] == ["fake:0", "fake:1", "fake:2"]
    assert isinstance(registry.create_source(cameras[1]), FakeSource)


def test_registry_survives_a_broken_provider():
    class Broken(FakeProvider):
        kind = "broken"

        def list_cameras(self, in_use=None):
            raise RuntimeError("driver crashed")

    registry = CameraRegistry([Broken(), FakeProvider(count=1)])
    assert [c.id for c in registry.list_cameras()] == ["fake:0"]


def test_manager_goes_live_and_serves_frames():
    manager = CameraManager(lambda info: FakeSource(info))
    manager.select(INFO)
    try:
        assert wait_for(lambda: manager.status == CameraStatus.LIVE)
        frame = manager.latest_frame(max_age=2)
        assert frame is not None and frame.shape == (480, 640, 3)
    finally:
        manager.stop()
    assert manager.status == CameraStatus.NO_CAMERA
    assert manager.latest_frame() is None


def test_manager_detects_unplug_and_reconnects():
    sources = []

    def factory(info):
        # first source "unplugs" after 5 frames, later ones keep working
        source = FakeSource(info, frames_before_unplug=5 if not sources else None)
        sources.append(source)
        return source

    manager = CameraManager(factory, max_failed_reads=3, retry_interval=0.05)
    manager.select(INFO)
    try:
        assert wait_for(lambda: len(sources) >= 2), "manager should reopen the camera"
        assert wait_for(lambda: manager.status == CameraStatus.LIVE)
        assert not sources[0].is_open  # old handle released
    finally:
        manager.stop()


def test_manager_reports_camera_that_will_not_open():
    manager = CameraManager(lambda info: FakeSource(info, can_open=False), retry_interval=0.05)
    manager.select(INFO)
    try:
        assert wait_for(lambda: manager.status == CameraStatus.DISCONNECTED)
        assert manager.latest_frame() is None
    finally:
        manager.stop()


def test_switching_cameras():
    manager = CameraManager(lambda info: FakeSource(info))
    manager.select(INFO)
    other = CameraInfo(id="fake:1", name="Fake 1", kind="fake")
    try:
        assert wait_for(lambda: manager.status == CameraStatus.LIVE)
        manager.select(other)
        assert manager.camera == other
        assert wait_for(lambda: manager.status == CameraStatus.LIVE)
    finally:
        manager.stop()


def test_webcam_info_ids():
    info = WebcamProvider.make_info(2)
    assert info.id == "webcam:2"
    assert info.kind == "webcam"
    assert info.options["index"] == 2
    assert info.name == "Camera 3"


def test_webcam_listing_reports_in_use_camera_without_probing(monkeypatch):
    provider = WebcamProvider(max_devices=3)
    monkeypatch.setattr(WebcamProvider, "_probe", staticmethod(lambda index: False))
    cameras = provider.list_cameras(in_use={"webcam:1"})
    assert [c.id for c in cameras] == ["webcam:1"]
