"""Bilingual string table (zh-TW / en)."""

from __future__ import annotations

from typing import Literal

Locale = Literal["zh-TW", "en"]

_STRINGS: dict[str, dict[Locale, str]] = {
    "app.title": {
        "zh-TW": "ESP32 AIOT 小老師",
        "en": "ESP32 AIOT Tutor",
    },
    "status.connected": {
        "zh-TW": "已連線",
        "en": "Connected",
    },
    "status.disconnected": {
        "zh-TW": "未連線",
        "en": "Disconnected",
    },
    "status.running": {
        "zh-TW": "執行中…",
        "en": "Running…",
    },
    "status.mock": {
        "zh-TW": "🔧 模擬模式（沒有真的 ESP32）",
        "en": "🔧 Mock mode (no real ESP32)",
    },
    "input.placeholder": {
        "zh-TW": "你想要 ESP32 做什麼？",
        "en": "What would you like ESP32 to do?",
    },
    "button.send": {
        "zh-TW": "送出 ▶",
        "en": "Send ▶",
    },
    "button.stop": {
        "zh-TW": "🛑 停 止",
        "en": "🛑 STOP",
    },
    "button.mic": {
        "zh-TW": "🎤 語音",
        "en": "🎤 Voice",
    },
    "toggle.show_code": {
        "zh-TW": "顯示程式",
        "en": "Show code",
    },
    "ai.thinking": {
        "zh-TW": "正在想…",
        "en": "Thinking…",
    },
    "ai.greeting": {
        "zh-TW": "嗨！你想要 ESP32 做什麼？試試看：「讓紅燈閃 5 次」",
        "en": "Hi! What would you like ESP32 to do? Try: 'blink the red LED 5 times'",
    },
    "ai.no_provider": {
        "zh-TW": "找不到 AI 金鑰，請先在 .env 設定。",
        "en": "No AI key configured — please set one in .env first.",
    },
    "ai.no_internet": {
        "zh-TW": "需要網路才能用 AI，請檢查網路連線。",
        "en": "Internet required for AI — please check your connection.",
    },
    "device.no_port": {
        "zh-TW": "找不到 ESP32，請插上 USB 線。",
        "en": "ESP32 not found — please plug in the USB cable.",
    },
    "stop.pressed": {
        "zh-TW": "⏹️ 你按了停止",
        "en": "⏹️ You pressed stop",
    },
    "translator.unknown_success": {
        "zh-TW": "✅ 跑完了！",
        "en": "✅ Done!",
    },
    "translator.code_problem": {
        "zh-TW": "🔧 程式有個小問題",
        "en": "🔧 Something went wrong",
    },
}


def t(key: str, locale: Locale = "zh-TW") -> str:
    """Translate a string key. Falls back to the key itself if missing."""
    entry = _STRINGS.get(key)
    if not entry:
        return key
    return entry.get(locale) or entry.get("en") or key


def both(key: str) -> tuple[str, str]:
    """Return (zh-TW, en) pair."""
    return t(key, "zh-TW"), t(key, "en")
