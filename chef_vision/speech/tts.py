"""Reads answers aloud.

On Windows this uses the built-in Windows speech engine through PowerShell, so
no extra software is needed. Each answer runs in its own process, which makes
"Stop speaking" instant and keeps the app responsive.
"""

from __future__ import annotations

import logging
import re
import shutil
import subprocess
import sys
import threading
from abc import ABC, abstractmethod

log = logging.getLogger(__name__)


def clean_for_speech(text: str) -> str:
    """Remove markdown symbols the speech engine would read out literally."""
    text = re.sub(r"[*_#`>|]+", " ", text)
    text = re.sub(r"^\s*[-•]\s+", "", text, flags=re.MULTILINE)
    return re.sub(r"\s+", " ", text).strip()


class Speaker(ABC):
    enabled: bool = True

    @abstractmethod
    def speak(self, text: str) -> None:
        """Start speaking `text` without blocking. Interrupts anything already playing."""

    @abstractmethod
    def stop(self) -> None:
        ...

    @property
    def available(self) -> bool:
        return True


class NullSpeaker(Speaker):
    def speak(self, text: str) -> None:
        pass

    def stop(self) -> None:
        pass

    @property
    def available(self) -> bool:
        return False


class ProcessSpeaker(Speaker):
    """Speaks by running an external command that reads the text from stdin."""

    def __init__(self, command: list[str]) -> None:
        self._command = command
        self._process: subprocess.Popen | None = None
        self._lock = threading.Lock()

    def speak(self, text: str) -> None:
        text = clean_for_speech(text)
        if not self.enabled or not text:
            return
        self.stop()
        flags = subprocess.CREATE_NO_WINDOW if sys.platform.startswith("win") else 0
        try:
            process = subprocess.Popen(
                self._command,
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=flags,
            )
        except OSError as exc:
            log.warning("Text-to-speech unavailable: %s", exc)
            return
        with self._lock:
            self._process = process
        threading.Thread(target=self._feed, args=(process, text), daemon=True).start()

    @staticmethod
    def _feed(process: subprocess.Popen, text: str) -> None:
        try:
            process.stdin.write(text.encode("utf-8"))
            process.stdin.close()
        except OSError:
            pass

    def stop(self) -> None:
        with self._lock:
            process, self._process = self._process, None
        if process is not None and process.poll() is None:
            try:
                process.kill()
            except OSError:
                pass


def _windows_command(rate: int) -> list[str]:
    script = (
        "Add-Type -AssemblyName System.Speech;"
        "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer;"
        f"$s.Rate = {int(rate)};"
        "$in = New-Object System.IO.StreamReader([Console]::OpenStandardInput(), [Text.Encoding]::UTF8);"
        "$s.Speak($in.ReadToEnd())"
    )
    return ["powershell", "-NoProfile", "-NonInteractive", "-Command", script]


def create_speaker(enabled: bool = True, rate: int = 1) -> Speaker:
    speaker: Speaker
    if sys.platform.startswith("win"):
        speaker = ProcessSpeaker(_windows_command(rate))
    elif sys.platform == "darwin" and shutil.which("say"):
        speaker = ProcessSpeaker(["say"])
    elif shutil.which("espeak"):
        speaker = ProcessSpeaker(["espeak", "--stdin"])
    else:
        speaker = NullSpeaker()
    speaker.enabled = enabled
    return speaker
