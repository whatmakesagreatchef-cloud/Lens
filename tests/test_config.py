from chef_vision.config import Settings


def test_defaults(monkeypatch):
    for key in ["CHEF_VISION_PROVIDER", "ANTHROPIC_API_KEY", "CHEF_VISION_MODEL",
                "CHEF_VISION_EFFORT", "CHEF_VISION_SPEAK", "CHEF_VISION_MAX_CAMERAS"]:
        monkeypatch.delenv(key, raising=False)
    s = Settings.from_env(load_file=False)
    assert s.provider == "anthropic"
    assert s.model == "claude-opus-5"
    assert s.effort == "low"
    assert s.speak is True
    assert s.anthropic_api_key == ""


def test_values_are_parsed_and_clamped(monkeypatch):
    monkeypatch.setenv("CHEF_VISION_PROVIDER", " MOCK ")
    monkeypatch.setenv("CHEF_VISION_SPEAK", "no")
    monkeypatch.setenv("CHEF_VISION_EFFORT", "bogus")
    monkeypatch.setenv("CHEF_VISION_SPEECH_RATE", "99")
    monkeypatch.setenv("CHEF_VISION_MAX_CAMERAS", "abc")
    s = Settings.from_env(load_file=False)
    assert s.provider == "mock"
    assert s.speak is False
    assert s.effort == "low"
    assert s.speech_rate == 10
    assert s.max_cameras == 6


def test_env_example_lists_every_setting():
    from chef_vision.config import PROJECT_ROOT
    text = (PROJECT_ROOT / ".env.example").read_text()
    for key in ["CHEF_VISION_PROVIDER", "ANTHROPIC_API_KEY", "CHEF_VISION_MODEL",
                "CHEF_VISION_EFFORT", "CHEF_VISION_SPEAK", "CHEF_VISION_SPEECH_RATE",
                "CHEF_VISION_MAX_CAMERAS"]:
        assert key in text
    assert "sk-ant-api" not in text  # no real key committed
