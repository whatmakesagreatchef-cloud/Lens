import io
from types import SimpleNamespace

import pytest
from PIL import Image

from chef_vision.assistant import QUICK_ACTIONS, SYSTEM_PROMPT, ChefAssistant
from chef_vision.config import Settings
from chef_vision.vision import VisionError, create_provider
from chef_vision.vision.anthropic_provider import FALLBACK_BETA, AnthropicVisionProvider
from chef_vision.vision.images import frame_to_jpeg
from chef_vision.vision.mock_provider import MockVisionProvider

from tests.fakes import RecordingVision, make_frame


def test_frame_to_jpeg_downscales_large_frames():
    data = frame_to_jpeg(make_frame(3840, 2160))
    with Image.open(io.BytesIO(data)) as image:
        assert image.format == "JPEG"
        assert max(image.size) == 1568


def test_frame_to_jpeg_keeps_small_frames():
    with Image.open(io.BytesIO(frame_to_jpeg(make_frame(640, 480)))) as image:
        assert image.size == (640, 480)


def test_factory_picks_provider_and_rejects_unknown():
    assert isinstance(create_provider(Settings(provider="mock")), MockVisionProvider)
    with pytest.raises(VisionError):
        create_provider(Settings(provider="nope"))


def test_anthropic_requires_key():
    with pytest.raises(VisionError, match="API key"):
        create_provider(Settings(provider="anthropic", anthropic_api_key=""))


class FakeMessages:
    def __init__(self, response):
        self.response = response
        self.kwargs = None

    def create(self, **kwargs):
        self.kwargs = kwargs
        return self.response


def fake_client(text="Six portions visible.", stop_reason="end_turn"):
    response = SimpleNamespace(
        stop_reason=stop_reason,
        content=[SimpleNamespace(type="thinking", thinking=""), SimpleNamespace(type="text", text=text)],
    )
    return SimpleNamespace(messages=FakeMessages(response), beta=SimpleNamespace(messages=FakeMessages(response)))


def test_anthropic_request_shape():
    client = fake_client()
    provider = AnthropicVisionProvider(api_key="", model="claude-opus-5", effort="low", client=client)
    answer = provider.analyse(b"\xff\xd8jpeg", "Count portions", "SYSTEM")
    assert answer == "Six portions visible."

    sent = client.beta.messages.kwargs
    assert sent["model"] == "claude-opus-5"
    assert sent["system"] == "SYSTEM"
    assert sent["output_config"] == {"effort": "low"}
    assert sent["betas"] == [FALLBACK_BETA] and sent["fallbacks"] == "default"
    image, text = sent["messages"][0]["content"]
    assert image["type"] == "image" and image["source"]["media_type"] == "image/jpeg"
    assert text == {"type": "text", "text": "Count portions"}


def test_other_models_use_plain_endpoint():
    client = fake_client()
    provider = AnthropicVisionProvider(api_key="", model="claude-sonnet-5", client=client)
    provider.analyse(b"x", "q", "s")
    assert client.messages.kwargs is not None
    assert "fallbacks" not in client.messages.kwargs


def test_anthropic_refusal_is_handled():
    provider = AnthropicVisionProvider(api_key="", client=fake_client(text="", stop_reason="refusal"))
    assert "can't help" in provider.analyse(b"x", "q", "s")


def test_assistant_sends_frame_and_question():
    vision = RecordingVision()
    answer = ChefAssistant(vision).ask(make_frame(), "  Is my station organised?  ")
    assert answer.ok and answer.text == "I can see a chopping board."
    image, question, system = vision.calls[0]
    assert image[:2] == b"\xff\xd8"  # JPEG
    assert question == "Is my station organised?"
    assert system == SYSTEM_PROMPT


def test_assistant_without_frame_does_not_call_ai():
    vision = RecordingVision()
    answer = ChefAssistant(vision).ask(None, "What can you see?")
    assert not answer.ok and vision.calls == []


def test_assistant_reports_errors_instead_of_crashing():
    class Failing(RecordingVision):
        def analyse(self, *args):
            raise VisionError("No internet")

    answer = ChefAssistant(Failing()).ask(make_frame(), "q")
    assert not answer.ok and answer.text == "No internet"


def test_empty_question_uses_default():
    vision = RecordingVision()
    ChefAssistant(vision).ask(make_frame(), "")
    assert vision.calls[0][1] == QUICK_ACTIONS[0].prompt


def test_mock_provider_mentions_image_size():
    text = MockVisionProvider().analyse(frame_to_jpeg(make_frame(320, 240)), "hi", "s")
    assert "320 by 240" in text


def test_quick_actions_match_spec():
    assert [a.label for a in QUICK_ACTIONS] == [
        "WHAT DO YOU SEE?", "CHECK MY STATION", "COUNT PORTIONS",
        "IDENTIFY INGREDIENTS", "WHAT SHOULD I DO NEXT?",
    ]


def test_system_prompt_covers_safety_rules():
    lowered = SYSTEM_PROMPT.lower()
    for phrase in ["never state that food is safe", "temperature", "outside the frame",
                   "assumptions", "concise"]:
        assert phrase in lowered
