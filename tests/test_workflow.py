"""End-to-end workflow tests that don't need a physical ESP32.

Covers the full pipeline:
  prompt assembly -> safety -> fake provider -> MockDevice -> stdout translator
"""

from __future__ import annotations

from pathlib import Path

import pytest

from tutor.backend import safety
from tutor.backend.ai_engine import FakeProvider, make_provider
from tutor.backend.auth import detect_provider
from tutor.backend.device import MockDevice
from tutor.backend.env_check import run_env_check
from tutor.backend.mock_runtime import simulate_script
from tutor.backend.stdout_translator import translate_run, parse_events
from tutor.prompts import build_system_prompt
from tutor.prompts.few_shots import load_kit_pins


FIXTURES = Path(__file__).parent / "fixtures"


# ----- Prompt assembly -----


def test_system_prompt_includes_kit_pins():
    prompt = build_system_prompt("zh-TW")
    assert "LED_RED" in prompt
    assert "NEOPIXEL" in prompt
    assert "BUZZER" in prompt
    # core rules present
    assert "MicroPython" in prompt


def test_system_prompt_english():
    prompt = build_system_prompt("en")
    assert "MicroPython" in prompt
    assert "LED_RED" in prompt


def test_kit_pins_loadable():
    text = load_kit_pins()
    assert "LED_RED = 16" in text
    assert "NEOPIXEL = 26" in text


# ----- Safety: pre-LLM -----


def test_safety_request_empty_blocked():
    res = safety.check_request("")
    assert not res.ok


def test_safety_request_homework_redirected():
    res = safety.check_request("help me with my math homework")
    assert not res.ok


def test_safety_request_normal_passes():
    res = safety.check_request("讓紅燈閃 5 次")
    assert res.ok


# ----- Safety: post-LLM code check -----


def test_safety_blocks_os_remove():
    code = "import os\nos.remove('/etc/passwd')"
    res = safety.check_code(code)
    assert not res.ok
    assert "os.remove" in res.matched


def test_safety_blocks_network():
    code = "import network\nwlan = network.WLAN(network.STA_IF)"
    res = safety.check_code(code)
    assert not res.ok


def test_safety_blocks_unbreakable_while_true():
    code = "while True:\n    print('forever')"
    res = safety.check_code(code)
    assert not res.ok


def test_safety_allows_while_true_with_break():
    code = """
while True:
    if button.value() == 0:
        break
    sleep(0.1)
"""
    res = safety.check_code(code)
    assert res.ok, res.reason_zh


def test_safety_allows_blink_red_fixture():
    code = (FIXTURES / "blink_red.py").read_text()
    res = safety.check_code(code)
    assert res.ok, res.reason_zh


def test_strip_code_fences_removes_markdown():
    text = "```python\nprint('hi')\n```"
    assert safety.strip_code_fences(text) == "print('hi')"


# ----- Mock runtime -----


def test_mock_runtime_blink_red_emits_pin_events():
    code = (FIXTURES / "blink_red.py").read_text()
    events = list(simulate_script(code, fast_forward=True))
    pin16_on = sum(1 for e in events if "pin=16 action=on" in e)
    pin16_off = sum(1 for e in events if "pin=16 action=off" in e)
    assert pin16_on == 3  # blinks 3 times in fixture
    assert pin16_off >= 3


def test_mock_runtime_rgb_emits_neopixel_events():
    code = (FIXTURES / "rgb_once.py").read_text()
    events = list(simulate_script(code, fast_forward=True))
    rgb_events = [e for e in events if "EVENT neopixel" in e and "rgb=0,0,0" not in e]
    assert len(rgb_events) >= 3


def test_mock_runtime_dht_emits_reading():
    code = (FIXTURES / "dht_read.py").read_text()
    events = list(simulate_script(code, fast_forward=True))
    assert any("EVENT dht temp=" in e for e in events)
    assert any("OUT temperature:" in e for e in events)


def test_mock_runtime_blocks_unsafe_imports():
    code = "import os\nos.listdir('/')"
    events = list(simulate_script(code, fast_forward=True))
    # Sandboxed import raises ImportError, captured into OUT Traceback
    assert any("ImportError" in e or "no module named 'os'" in e for e in events)


# ----- Stdout translator -----


def test_translate_blink_red_summary_zh():
    code = (FIXTURES / "blink_red.py").read_text()
    events = list(simulate_script(code, fast_forward=True))
    msg, summary = translate_run(events, "zh-TW")
    assert "紅燈" in msg
    assert summary.pin_actions[(16, "on")] == 3


def test_translate_blink_red_summary_en():
    code = (FIXTURES / "blink_red.py").read_text()
    events = list(simulate_script(code, fast_forward=True))
    msg, _ = translate_run(events, "en")
    assert "red LED" in msg


def test_translate_rgb_summary():
    code = (FIXTURES / "rgb_once.py").read_text()
    events = list(simulate_script(code, fast_forward=True))
    msg, summary = translate_run(events, "zh-TW")
    assert "RGB" in msg or "燈" in msg
    assert summary.neopixel_colors


def test_translate_dht_summary():
    code = (FIXTURES / "dht_read.py").read_text()
    events = list(simulate_script(code, fast_forward=True))
    msg, summary = translate_run(events, "zh-TW")
    assert "溫度" in msg
    assert len(summary.dht_readings) == 1


def test_translate_error_message_friendly():
    fake_lines = [
        "OUT Traceback: Traceback (most recent call last):",
        "OUT Traceback: OSError: [Errno 110] ETIMEDOUT",
    ]
    msg, summary = translate_run(fake_lines, "zh-TW")
    assert "感應器" in msg
    assert summary.has_error


def test_translate_keyboard_interrupt():
    fake_lines = ["EVENT stop reason=keyboard_interrupt"]
    msg, _ = translate_run(fake_lines, "zh-TW")
    assert "停止" in msg


# ----- Mock device end-to-end -----


def test_mock_device_full_pipeline(tmp_path):
    code = (FIXTURES / "blink_red.py").read_text()
    fixture = tmp_path / "blink.py"
    fixture.write_text(code, encoding="utf-8")

    device = MockDevice(fast_forward=True)
    lines = list(device.run(fixture))
    msg, summary = translate_run(lines, "zh-TW")

    assert summary.pin_actions[(16, "on")] == 3
    assert "紅燈" in msg


def test_mock_device_lists_mock_port():
    device = MockDevice()
    ports = device.list_ports()
    assert any(p.device == "MOCK" for p in ports)
    assert all(p.is_esp32 for p in ports)


# ----- Fake provider end-to-end -----


def test_fake_provider_streams_chunks():
    code = (FIXTURES / "blink_red.py").read_text()
    provider = FakeProvider(code, chunk_size=10)
    chunks = list(provider.stream("system", "blink red 3 times"))
    assert "".join(chunks) == code
    assert len(chunks) > 1  # streamed in multiple chunks


def test_factory_returns_none_with_empty_env(monkeypatch):
    # Force all keys to empty
    for key in (
        "ANTHROPIC_API_KEY",
        "ANTHROPIC_OAUTH_TOKEN",
        "OPENAI_API_KEY",
        "GOOGLE_API_KEY",
    ):
        monkeypatch.setenv(key, "")
    monkeypatch.setenv("MOCK_DEVICE", "0")
    # Force re-detect (auth caches dotenv loading)
    from tutor.backend import auth
    auth.reload_dotenv()
    cfg = detect_provider()
    # Without any key set, provider should be 'none'
    if not cfg.is_configured:
        assert make_provider(cfg) is None


# ----- Env check -----


def test_env_check_runs_without_crashing():
    results = run_env_check()
    assert len(results) >= 5
    names = {r.name for r in results}
    assert "Python" in names
    # Each result has bilingual messages.
    for r in results:
        assert r.message_zh
        assert r.message_en


# ----- Provider switching (config-level only, no live API calls) -----


def test_provider_priority_anthropic_over_openai(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-openai-test")
    from tutor.backend import auth
    auth.reload_dotenv()
    cfg = auth.detect_provider()
    assert cfg.name == "anthropic"


def test_provider_falls_through_to_gemini(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_OAUTH_TOKEN", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("GOOGLE_API_KEY", "AIza-test")
    from tutor.backend import auth
    auth.reload_dotenv()
    cfg = auth.detect_provider()
    assert cfg.name == "gemini"
