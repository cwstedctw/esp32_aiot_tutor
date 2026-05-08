"""Pre- and post-LLM safety guardrails.

Pre: classify user request as off-topic / unsafe before sending to the LLM.
Post: regex-check generated MicroPython for forbidden imports and unsafe patterns.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal


# --- forbidden patterns in generated code ---

_FORBIDDEN_PATTERNS: list[tuple[re.Pattern[str], str, str]] = [
    (re.compile(r"\bos\.remove\b"), "os.remove", "刪除檔案 / file deletion"),
    (re.compile(r"\bos\.rmdir\b"), "os.rmdir", "刪除資料夾 / dir deletion"),
    (re.compile(r"\bos\.unlink\b"), "os.unlink", "刪除檔案 / unlink"),
    (re.compile(r"\bimport\s+os\b"), "import os", "系統模組 / os module"),
    (re.compile(r"\bfrom\s+os\b"), "from os ...", "系統模組 / os module"),
    (re.compile(r"\bimport\s+sys\b"), "import sys", "系統模組 / sys module"),
    (re.compile(r"\bimport\s+network\b"), "import network", "網路模組 / network"),
    (re.compile(r"\burequests\b"), "urequests", "網路請求 / http"),
    (re.compile(r"\bsocket\b"), "socket", "網路 socket"),
    (re.compile(r"\besptool\b"), "esptool", "韌體工具 / flash tool"),
    (re.compile(r"\bflash_erase\b", re.I), "flash_erase", "清除韌體 / erase flash"),
    (re.compile(r"\bbootloader\b", re.I), "bootloader", "bootloader"),
]


# Pre-LLM keyword routing: obviously off-topic requests redirected without
# spending tokens. Keep small and conservative — the LLM handles the rest.
_OFFTOPIC_KEYWORDS = [
    "math homework",
    "數學作業",
    "寫作業",
    "essay",
    "作文",
    "write a story",
    "說故事",
]


@dataclass(frozen=True)
class SafetyResult:
    ok: bool
    reason_zh: str = ""
    reason_en: str = ""
    matched: str = ""

    @classmethod
    def good(cls) -> "SafetyResult":
        return cls(ok=True)


def check_request(user_text: str) -> SafetyResult:
    """Pre-LLM check on the kid's request."""
    if not user_text.strip():
        return SafetyResult(
            ok=False,
            reason_zh="想做什麼呢？打幾個字告訴我吧～",
            reason_en="What would you like to make? Type a few words!",
        )
    lowered = user_text.lower()
    for kw in _OFFTOPIC_KEYWORDS:
        if kw in lowered:
            return SafetyResult(
                ok=False,
                reason_zh="這個我幫不上忙耶 — 我們這裡是玩 ESP32 的，要不要試試「讓紅燈閃」？",
                reason_en="I can't help with that — let's play with the ESP32 instead. Try 'blink the red LED'?",
                matched=kw,
            )
    return SafetyResult.good()


def check_code(generated_code: str, *, teacher_mode: bool = False) -> SafetyResult:
    """Post-LLM regex check on generated MicroPython."""
    for pattern, name, label in _FORBIDDEN_PATTERNS:
        if pattern.search(generated_code):
            if teacher_mode and name in {"import network", "urequests"}:
                # Allow networking in teacher mode for advanced lessons.
                continue
            return SafetyResult(
                ok=False,
                reason_zh=f"這個程式用到 `{name}`（{label}），不太安全，我重寫一個吧。",
                reason_en=f"That code uses `{name}` ({label}) which isn't safe — let me try again.",
                matched=name,
            )

    if _has_unbreakable_loop(generated_code):
        return SafetyResult(
            ok=False,
            reason_zh="這個程式會跑不停，我得加個停止鍵才行。",
            reason_en="That code would loop forever — I need to add a stop condition.",
            matched="while True without break",
        )

    return SafetyResult.good()


_WHILE_TRUE_RE = re.compile(r"^\s*while\s+True\s*:", re.MULTILINE)
_BREAK_RE = re.compile(r"\bbreak\b")
_KBD_INTERRUPT_RE = re.compile(r"KeyboardInterrupt")
_SLEEP_RE = re.compile(r"\b(sleep|sleep_ms)\s*\(")


def _has_unbreakable_loop(code: str) -> bool:
    """Block `while True:` unless it has a break path AND a sleep.

    A bare `while True: led.value(0)` floods events even with KeyboardInterrupt
    handling, so we additionally require a sleep call inside the file. This
    is a heuristic; for kid-level programs it's a reasonable bar.
    """
    if not _WHILE_TRUE_RE.search(code):
        return False
    has_escape = bool(_BREAK_RE.search(code) or _KBD_INTERRUPT_RE.search(code))
    has_sleep = bool(_SLEEP_RE.search(code))
    return not (has_escape and has_sleep)


# --- code cleanup ---

_FENCE_RE = re.compile(r"^```\w*\s*\n(.*?)\n```\s*$", re.DOTALL)
_LEADING_FENCE_RE = re.compile(r"^```\w*\s*\n")
_TRAILING_FENCE_RE = re.compile(r"\n```\s*$")


# Names the AI commonly forgets to import. Each entry: regex of usage → import line.
_AUTOFIX_IMPORTS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\bNeoPixel\s*\("), "from neopixel import NeoPixel"),
    (re.compile(r"\bdht\.DHT11\b"),  "import dht"),
    (re.compile(r"\bSSD1306_I2C\b"), "from ssd1306 import SSD1306_I2C"),
    (re.compile(r"\bI2C\s*\("),      "from machine import I2C"),
    (re.compile(r"\bADC\s*\("),      "from machine import ADC"),
    (re.compile(r"\bPWM\s*\("),      "from machine import PWM"),
    (re.compile(r"\bPin\s*\("),      "from machine import Pin"),
    (re.compile(r"\bsleep\s*\("),    "from time import sleep"),
]


def autofix_imports(code: str) -> str:
    """Prepend missing imports the AI forgot. Idempotent."""
    lines_to_add: list[str] = []
    for usage_re, import_line in _AUTOFIX_IMPORTS:
        if usage_re.search(code) and import_line not in code:
            lines_to_add.append(import_line)
    if not lines_to_add:
        return code
    return "\n".join(lines_to_add) + "\n" + code


def strip_code_fences(text: str) -> str:
    """Remove markdown ``` fences if the model added them despite instructions."""
    text = text.strip()
    m = _FENCE_RE.match(text)
    if m:
        return m.group(1).strip()
    text = _LEADING_FENCE_RE.sub("", text)
    text = _TRAILING_FENCE_RE.sub("", text)
    return text.strip()
