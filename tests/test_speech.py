from chef_vision.speech.tts import NullSpeaker, ProcessSpeaker, clean_for_speech, create_speaker


def test_clean_for_speech_strips_markdown():
    assert clean_for_speech("**Six** portions\n- two need _garnish_") == "Six portions two need garnish"


def test_create_speaker_never_fails():
    speaker = create_speaker(enabled=False)
    assert speaker.enabled is False
    speaker.speak("hello")  # disabled: must not raise
    speaker.stop()


def test_process_speaker_can_be_stopped():
    speaker = ProcessSpeaker(["cat"])
    speaker.speak("hello chef")
    speaker.stop()
    speaker.stop()  # idempotent


def test_null_speaker():
    s = NullSpeaker()
    assert not s.available
    s.speak("x")
    s.stop()
