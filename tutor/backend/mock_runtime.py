"""Tiny MicroPython simulator for offline testing and CI.

Executes the AI-generated script in a sandboxed Python environment that
provides fake `machine.Pin`, `machine.PWM`, `machine.ADC`, `dht.DHT11`,
`neopixel.NeoPixel`, `time.sleep`, and the `kit_pins` constants.

Each hardware action is recorded as an event line yielded back to the
caller, so the UI / BoardCanvas / stdout_translator can react.

Event format (one event per yielded line):
    EVENT pin=<n> action=<on|off|read>
    EVENT neopixel idx=<i> rgb=<r,g,b>
    EVENT dht temp=<c> humidity=<h>
    EVENT pwm pin=<n> freq=<hz> duty=<n>
    OUT  <whatever print() wrote>
"""

from __future__ import annotations

import builtins
import io
import queue
import random
import threading
import time as _real_time
import traceback
from contextlib import redirect_stdout
from typing import Callable, Iterator, Optional

# ----- kit_pins constants (must match firmware repo) -----

KIT_PINS = {
    "LED_BUILTIN": 2,
    "BUTTON_A": 5,
    "BUTTON_B": 36,
    "LED_RED": 16,
    "LED_YELLOW": 12,
    "LED_GREEN": 13,
    "NEOPIXEL": 26,
    "DHT11": 15,
    "LIGHT_ADC": 39,
    "POT_ADC": 34,
    "BUZZER": 14,
    "RELAY": 25,
    "OLED_SDA": 21,
    "OLED_SCL": 22,
    "IR_RECEIVER": 35,
}


def simulate_script(
    code: str,
    *,
    fast_forward: bool = False,
    should_stop: Callable[[], bool] = lambda: False,
    user_inputs: Optional[dict] = None,
) -> Iterator[str]:
    """Execute `code` in a sandbox, yielding event/OUT lines.

    Set `fast_forward=True` to skip real `sleep()` delays (for tests).
    Otherwise sleeps are real so the UI feels like the real device.

    `user_inputs` lets the UI inject simulated values:
        {"button_a": 0|1, "button_b": 0|1, "pot": 0..4095, "light": 0..4095}
    Useful when kids click the on-screen button or drag a slider.
    """
    # Don't use `or {}` — when caller passes an empty dict (the common
    # initial state), `{} or {}` creates a NEW dict, breaking the live
    # link to UI button presses. Only default when truly None.
    if user_inputs is None:
        user_inputs = {}

    # Live-stream events to the consumer instead of buffering them.
    event_q: queue.Queue = queue.Queue()
    _DONE = object()
    def emit(line: str) -> None:
        event_q.put(line)

    def _maybe_sleep(seconds: float) -> None:
        if should_stop():
            raise KeyboardInterrupt
        if not fast_forward:
            _real_time.sleep(min(seconds, 5.0))  # cap at 5s per call for safety

    # ---- fake machine module ----

    class _Pin:
        IN = "IN"
        OUT = "OUT"
        PULL_UP = "PULL_UP"

        def __init__(self, pin: int, mode: str = "OUT", pull: Optional[str] = None):
            self._pin = pin
            self._mode = mode
            self._value = 0

        def value(self, v: Optional[int] = None) -> Optional[int]:
            if v is None:
                # Don't flood the queue with read events — only emit when
                # we cross a meaningful boundary (kept simple: skip pin reads).
                if self._pin == 5:
                    return user_inputs.get("button_a", 1)
                if self._pin == 36:
                    return user_inputs.get("button_b", 1)
                return self._value
            new_v = int(bool(v))
            # Dedupe: don't re-emit if state didn't change.
            if new_v == self._value:
                return None
            self._value = new_v
            emit(f"EVENT pin={self._pin} action={'on' if self._value else 'off'}")
            return None

        def on(self) -> None:
            self.value(1)

        def off(self) -> None:
            self.value(0)

    class _ADC:
        ATTN_0DB = "ATTN_0DB"
        ATTN_2_5DB = "ATTN_2_5DB"
        ATTN_6DB = "ATTN_6DB"
        ATTN_11DB = "ATTN_11DB"

        def __init__(self, pin):
            self._pin = pin._pin if isinstance(pin, _Pin) else int(pin)

        def atten(self, _level) -> None:
            pass

        def read(self) -> int:
            if self._pin == 39:
                v = user_inputs.get("light", random.randint(800, 3500))
            elif self._pin == 34:
                v = user_inputs.get("pot", random.randint(0, 4095))
            else:
                v = random.randint(0, 4095)
            emit(f"EVENT pin={self._pin} action=adc value={v}")
            return v

    class _PWM:
        def __init__(self, pin, freq: int = 1000, duty: int = 0):
            self._pin = pin._pin if isinstance(pin, _Pin) else int(pin)
            self._freq = freq
            self._duty = duty
            emit(f"EVENT pwm pin={self._pin} freq={freq} duty={duty}")

        def freq(self, f: Optional[int] = None) -> Optional[int]:
            if f is None:
                return self._freq
            self._freq = f
            emit(f"EVENT pwm pin={self._pin} freq={f} duty={self._duty}")
            return None

        def duty(self, d: Optional[int] = None) -> Optional[int]:
            if d is None:
                return self._duty
            self._duty = d
            return None

        def deinit(self) -> None:
            emit(f"EVENT pwm pin={self._pin} deinit")

    class _I2C:
        def __init__(self, *args, **kwargs):
            sda = kwargs.get("sda")
            scl = kwargs.get("scl")
            sda_pin = sda._pin if isinstance(sda, _Pin) else None
            scl_pin = scl._pin if isinstance(scl, _Pin) else None
            emit(f"EVENT i2c sda={sda_pin} scl={scl_pin}")
        def scan(self):
            return [0x3C]  # OLED at the standard SSD1306 address

    fake_machine = type(
        "machine", (), {"Pin": _Pin, "ADC": _ADC, "PWM": _PWM, "I2C": _I2C}
    )()

    # ---- fake SSD1306 OLED module ----

    class _SSD1306:
        def __init__(self, w, h, i2c=None, addr=0x3C):
            self._w = w
            self._h = h
            self._lines: list[str] = []
            emit(f"EVENT oled init w={w} h={h}")

        def fill(self, color):
            self._lines.clear()
            emit(f"EVENT oled clear")

        def text(self, text, x, y, color=1):
            self._lines.append(text)
            # Escape any commas / newlines so the parser stays simple
            safe = str(text).replace("\n", " ").replace("|", "/")
            emit(f"EVENT oled text x={x} y={y} value={safe}")

        def show(self):
            emit("EVENT oled show")

        def pixel(self, *args, **kwargs):
            pass
        def hline(self, *args, **kwargs):
            pass
        def vline(self, *args, **kwargs):
            pass
        def rect(self, *args, **kwargs):
            pass

    fake_ssd1306 = type("ssd1306", (), {
        "SSD1306_I2C": _SSD1306,
        "SSD1306": _SSD1306,
    })()

    # ---- fake neopixel module ----

    class _NeoPixel:
        def __init__(self, pin: _Pin, n: int):
            self._pin = pin._pin if isinstance(pin, _Pin) else int(pin)
            self._n = n
            self._buf: list[tuple[int, int, int]] = [(0, 0, 0)] * n

        def __setitem__(self, idx: int, rgb) -> None:
            r, g, b = rgb
            self._buf[idx] = (int(r), int(g), int(b))

        def __getitem__(self, idx: int):
            return self._buf[idx]

        def __len__(self) -> int:
            return self._n

        def write(self) -> None:
            for i, (r, g, b) in enumerate(self._buf):
                last = getattr(self, "_last_emitted", None)
                if last is None:
                    self._last_emitted = [(0, 0, 0)] * self._n
                    last = self._last_emitted
                if last[i] == (r, g, b):
                    continue
                last[i] = (r, g, b)
                emit(f"EVENT neopixel idx={i} rgb={r},{g},{b}")

        def fill(self, rgb) -> None:
            for i in range(self._n):
                self[i] = rgb

    fake_neopixel = type("neopixel", (), {"NeoPixel": _NeoPixel})()

    # ---- fake dht module ----

    class _DHT11:
        def __init__(self, pin: _Pin):
            self._pin = pin._pin if isinstance(pin, _Pin) else int(pin)
            self._t = 0
            self._h = 0

        def measure(self) -> None:
            self._t = random.randint(22, 28)
            self._h = random.randint(50, 70)
            emit(f"EVENT dht temp={self._t} humidity={self._h}")

        def temperature(self) -> int:
            return self._t

        def humidity(self) -> int:
            return self._h

    fake_dht = type("dht", (), {"DHT11": _DHT11})()

    # ---- fake time module ----

    class _Time:
        @staticmethod
        def sleep(seconds: float) -> None:
            _maybe_sleep(float(seconds))

        @staticmethod
        def sleep_ms(ms: int) -> None:
            _maybe_sleep(ms / 1000.0)

        @staticmethod
        def ticks_ms() -> int:
            return int(_real_time.time() * 1000)

        @staticmethod
        def ticks_diff(a: int, b: int) -> int:
            return a - b

    fake_time = _Time

    # ---- fake kit_pins module ----

    fake_kit_pins = type("kit_pins", (), KIT_PINS.copy())()

    # ---- module registry ----

    fake_modules = {
        "machine": fake_machine,
        "neopixel": fake_neopixel,
        "dht": fake_dht,
        "time": fake_time,
        "kit_pins": fake_kit_pins,
        "ssd1306": fake_ssd1306,
    }

    real_import = builtins.__import__

    def safe_import(name, globals=None, locals=None, fromlist=(), level=0):
        if name in fake_modules:
            mod = fake_modules[name]
            return mod
        # Block any other import — keeps the sandbox tight.
        raise ImportError(f"no module named '{name}' (mock device)")

    sandbox_globals: dict = {
        "__builtins__": {
            **{k: getattr(builtins, k) for k in (
                "abs", "all", "any", "bool", "dict", "enumerate", "float",
                "int", "len", "list", "max", "min", "print", "range",
                "round", "set", "str", "sum", "tuple", "zip",
                "True", "False", "None", "Exception", "OSError",
                "ValueError", "TypeError", "ZeroDivisionError",
                "KeyboardInterrupt", "isinstance",
            )},
            "__import__": safe_import,
        },
    }

    # Custom stdout that emits each line as a real-time event.
    class _LiveStdout(io.TextIOBase):
        def __init__(self):
            self._buf = ""
        def write(self, s: str) -> int:
            self._buf += s
            while "\n" in self._buf:
                line, self._buf = self._buf.split("\n", 1)
                emit(f"OUT {line}")
            return len(s)
        def flush(self) -> None:
            if self._buf:
                emit(f"OUT {self._buf}")
                self._buf = ""

    def _runner() -> None:
        try:
            with redirect_stdout(_LiveStdout()):
                exec(compile(code, "<generated>", "exec"), sandbox_globals)
        except KeyboardInterrupt:
            emit("EVENT stop reason=keyboard_interrupt")
        except Exception as exc:
            tb = traceback.format_exception_only(type(exc), exc)
            for line in tb:
                for sub in line.rstrip().splitlines():
                    emit(f"OUT Traceback: {sub}")
        finally:
            event_q.put(_DONE)

    runner_thread = threading.Thread(target=_runner, daemon=True)
    runner_thread.start()

    while True:
        item = event_q.get()
        if item is _DONE:
            break
        yield item

    runner_thread.join(timeout=1.0)
