"""Translate raw mpremote / mock_runtime output into kid-friendly messages.

Four layers:
  1. Filter noise (REPL prompts, ANSI codes, blank-line collapsing).
  2. Map common errors to friendly bilingual messages.
  3. Synthesize success summaries from event patterns.
  4. (M2) Optional LLM second-pass summarization.

The translator works on a stream of lines from `Device.run()`. Lines
starting with "EVENT " are hardware events (from MockDevice or future
on-device telemetry). Lines starting with "OUT " are user-visible stdout.
Anything else is raw stdout from mpremote.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from typing import Iterable, Literal

Locale = Literal["zh-TW", "en"]


# ----------------------------------------------------------------------
# Layer 1: noise filter
# ----------------------------------------------------------------------

_ANSI_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
_REPL_PROMPT_RE = re.compile(r"^(>>> ?|\.\.\. ?)")
_NOISE_LINES = {
    "MPY: soft reboot",
    "MicroPython",
    "Type \"help()\" for more information.",
}


def _is_noise(line: str) -> bool:
    s = line.strip()
    if not s:
        return True
    if s in _NOISE_LINES:
        return True
    if _REPL_PROMPT_RE.match(s):
        return True
    return False


def _strip_ansi(line: str) -> str:
    return _ANSI_RE.sub("", line)


# ----------------------------------------------------------------------
# Layer 2: error → friendly message
# ----------------------------------------------------------------------

_ERROR_PATTERNS: list[tuple[re.Pattern[str], str, str]] = [
    (
        re.compile(r"OSError:.*ETIMEDOUT", re.I),
        "🔌 感應器沒回應，要不要檢查接線？",
        "🔌 The sensor didn't respond — check the wiring?",
    ),
    (
        re.compile(r"OSError:.*ENODEV", re.I),
        "🔌 找不到那個零件，腳位可能不對。",
        "🔌 That part isn't there — wrong pin?",
    ),
    (
        re.compile(r"\bMemoryError\b"),
        "🧠 ESP32 記憶體不夠用了，程式太長。",
        "🧠 ESP32 ran out of memory — try a shorter program.",
    ),
    (
        re.compile(r"ImportError.*no module named", re.I),
        "📦 ESP32 上沒有那個東西。",
        "📦 That tool isn't on the ESP32.",
    ),
    (
        re.compile(r"\bSyntaxError\b"),
        "✏️ 程式寫法有錯（這是我的錯，重來一次）。",
        "✏️ My code had a typo — let me try again.",
    ),
    (
        re.compile(r"\bKeyboardInterrupt\b"),
        "⏹️ 你按了停止。",
        "⏹️ You pressed stop.",
    ),
    (
        re.compile(r"^Traceback", re.M),
        "🔧 程式有個小問題。",
        "🔧 Something went wrong.",
    ),
]


def _match_error(text: str) -> tuple[str, str] | None:
    for pat, zh, en in _ERROR_PATTERNS:
        if pat.search(text):
            return zh, en
    return None


# ----------------------------------------------------------------------
# Event parsing (from MockDevice or on-device telemetry)
# ----------------------------------------------------------------------

_EVENT_PIN_RE = re.compile(r"EVENT pin=(\d+) action=(\w+)(?:\s+value=(\d+))?")
_EVENT_NEOPIXEL_RE = re.compile(r"EVENT neopixel idx=(\d+) rgb=(\d+),(\d+),(\d+)")
_EVENT_DHT_RE = re.compile(r"EVENT dht temp=(\d+) humidity=(\d+)")
_EVENT_PWM_RE = re.compile(r"EVENT pwm pin=(\d+) freq=(\d+) duty=(\d+)")

# pin id -> human name
_PIN_NAMES = {
    16: ("led_red", "紅燈", "red LED"),
    12: ("led_yellow", "黃燈", "yellow LED"),
    13: ("led_green", "綠燈", "green LED"),
    2:  ("led_builtin", "內建燈", "built-in LED"),
    14: ("buzzer", "蜂鳴器", "buzzer"),
    25: ("relay", "繼電器", "relay"),
    39: ("light", "光感測器", "light sensor"),
    34: ("pot",   "可變電阻", "potentiometer"),
}


@dataclass
class RunSummary:
    pin_actions: Counter = field(default_factory=Counter)  # (pin, action) -> count
    neopixel_colors: list[tuple[int, int, int, int]] = field(default_factory=list)  # (idx, r, g, b)
    dht_readings: list[tuple[int, int]] = field(default_factory=list)
    pwm_used: set[int] = field(default_factory=set)
    user_prints: list[str] = field(default_factory=list)
    error_text: str = ""
    stopped_by_user: bool = False

    @property
    def has_error(self) -> bool:
        return bool(self.error_text) and not self.stopped_by_user


def parse_events(lines: Iterable[str]) -> RunSummary:
    summary = RunSummary()
    error_buf: list[str] = []
    for raw in lines:
        line = _strip_ansi(raw)
        if _is_noise(line):
            continue

        if line.startswith("EVENT "):
            if "stop reason=keyboard_interrupt" in line:
                summary.stopped_by_user = True
                continue
            m = _EVENT_PIN_RE.search(line)
            if m:
                pin = int(m.group(1))
                action = m.group(2)
                summary.pin_actions[(pin, action)] += 1
                continue
            m = _EVENT_NEOPIXEL_RE.search(line)
            if m:
                idx, r, g, b = (int(x) for x in m.groups())
                summary.neopixel_colors.append((idx, r, g, b))
                continue
            m = _EVENT_DHT_RE.search(line)
            if m:
                t_, h = (int(x) for x in m.groups())
                summary.dht_readings.append((t_, h))
                continue
            m = _EVENT_PWM_RE.search(line)
            if m:
                summary.pwm_used.add(int(m.group(1)))
                continue
            continue

        if line.startswith("OUT "):
            content = line[4:]
            if content.startswith("Traceback:"):
                error_buf.append(content[len("Traceback:") :].strip())
            else:
                summary.user_prints.append(content)
            continue

        # Plain mpremote stdout (from RealDevice).
        if "Traceback" in line or "Error" in line:
            error_buf.append(line.strip())
        else:
            summary.user_prints.append(line)

    summary.error_text = "\n".join(error_buf)
    return summary


# ----------------------------------------------------------------------
# Layer 3: success summary
# ----------------------------------------------------------------------


def summarize(summary: RunSummary, locale: Locale = "zh-TW") -> str:
    """Produce a one-line human-friendly description of what happened."""
    if summary.stopped_by_user:
        return "⏹️ 你按了停止。" if locale == "zh-TW" else "⏹️ You pressed stop."

    if summary.has_error:
        err = _match_error(summary.error_text)
        if err:
            return err[0] if locale == "zh-TW" else err[1]
        return "🔧 程式有個小問題。" if locale == "zh-TW" else "🔧 Something went wrong."

    parts: list[str] = []

    # NeoPixels?
    if summary.neopixel_colors:
        colors_seen = {(r, g, b) for _, r, g, b in summary.neopixel_colors if (r, g, b) != (0, 0, 0)}
        if colors_seen:
            if locale == "zh-TW":
                parts.append(f"🌈 RGB 燈亮了 {len(colors_seen)} 種顏色")
            else:
                parts.append(f"🌈 NeoPixel showed {len(colors_seen)} color(s)")

    # LED blinks?
    led_pins = {16, 12, 13}
    for pin in sorted(led_pins):
        ons = summary.pin_actions.get((pin, "on"), 0)
        if ons:
            _, name_zh, name_en = _PIN_NAMES.get(pin, (str(pin), str(pin), str(pin)))
            if locale == "zh-TW":
                parts.append(f"🔆 {name_zh}亮了 {ons} 次")
            else:
                parts.append(f"🔆 {name_en} turned on {ons} time(s)")

    # DHT readings?
    if summary.dht_readings:
        t_, h = summary.dht_readings[-1]
        if locale == "zh-TW":
            parts.append(f"🌡️ 溫度 {t_}°C，濕度 {h}%")
        else:
            parts.append(f"🌡️ Temperature {t_}°C, humidity {h}%")

    # Buzzer?
    if 14 in summary.pwm_used:
        parts.append("🎵 蜂鳴器響了" if locale == "zh-TW" else "🎵 Buzzer played a tone")

    # Relay?
    if summary.pin_actions.get((25, "on")):
        parts.append("⚡ 繼電器開了" if locale == "zh-TW" else "⚡ Relay switched on")

    if parts:
        return "，".join(parts) + "。" if locale == "zh-TW" else ". ".join(parts) + "."

    if summary.user_prints:
        # Just echo back the printed lines.
        joined = " | ".join(p for p in summary.user_prints if p.strip())[:200]
        return joined or ("✅ 跑完了！" if locale == "zh-TW" else "✅ Done!")

    return "✅ 跑完了！" if locale == "zh-TW" else "✅ Done!"


# ----------------------------------------------------------------------
# Public convenience: full pipeline
# ----------------------------------------------------------------------


def translate_run(lines: Iterable[str], locale: Locale = "zh-TW") -> tuple[str, RunSummary]:
    """Take a stream of run output lines, return (friendly_message, summary)."""
    summary = parse_events(lines)
    return summarize(summary, locale), summary
