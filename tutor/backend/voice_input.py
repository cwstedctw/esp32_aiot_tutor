"""Speech-to-text via SpeechRecognition (Google free service by default).

Falls back gracefully if the package isn't installed: a friendly error
goes to the chat instead of crashing.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass
class VoiceResult:
    ok: bool
    text: str = ""
    error_zh: str = ""
    error_en: str = ""


def listen_once(timeout: float = 5.0, phrase_time_limit: float = 8.0, locale: str = "zh-TW") -> VoiceResult:
    """Capture one utterance from the default microphone and transcribe.

    Uses SpeechRecognition + Google's free recognizer (needs internet).
    """
    try:
        import speech_recognition as sr
    except ImportError:
        return VoiceResult(
            ok=False,
            error_zh="語音功能要安裝 SpeechRecognition 套件：執行 uv add SpeechRecognition",
            error_en="Voice needs the SpeechRecognition package: run `uv add SpeechRecognition`",
        )

    recognizer = sr.Recognizer()
    try:
        with sr.Microphone() as source:
            recognizer.adjust_for_ambient_noise(source, duration=0.4)
            audio = recognizer.listen(source, timeout=timeout, phrase_time_limit=phrase_time_limit)
    except sr.WaitTimeoutError:
        return VoiceResult(
            ok=False,
            error_zh="沒聽到聲音，再試一次。",
            error_en="Didn't hear anything — try again.",
        )
    except AttributeError as exc:
        # `sr.Microphone()` raises AttributeError when PyAudio is missing
        return VoiceResult(
            ok=False,
            error_zh=f"麥克風後端缺套件：{exc}（試 uv add pyaudio）",
            error_en=f"Mic backend missing: {exc} (try `uv add pyaudio`)",
        )
    except OSError as exc:
        return VoiceResult(
            ok=False,
            error_zh=f"找不到麥克風：{exc}",
            error_en=f"No microphone available: {exc}",
        )
    except Exception as exc:
        return VoiceResult(
            ok=False,
            error_zh=f"語音輸入出錯：{type(exc).__name__}: {exc}",
            error_en=f"Voice error: {type(exc).__name__}: {exc}",
        )

    google_lang = "zh-TW" if locale.startswith("zh") else "en-US"
    try:
        text = recognizer.recognize_google(audio, language=google_lang)  # type: ignore[attr-defined]
    except sr.UnknownValueError:
        return VoiceResult(
            ok=False,
            error_zh="聽不清楚你說什麼，再說一次？",
            error_en="Couldn't understand — try again?",
        )
    except sr.RequestError as exc:
        return VoiceResult(
            ok=False,
            error_zh=f"語音辨識服務有問題：{exc}",
            error_en=f"Speech service error: {exc}",
        )

    return VoiceResult(ok=True, text=text.strip())


def is_available() -> bool:
    """True if both SpeechRecognition and PyAudio (for microphone) are importable."""
    try:
        import speech_recognition  # noqa: F401
    except ImportError:
        return False
    try:
        import pyaudio  # noqa: F401
        return True
    except ImportError:
        return False
