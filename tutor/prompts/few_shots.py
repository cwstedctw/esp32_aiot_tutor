"""Few-shot examples for the AI prompt.

Loads canonical example scripts from the firmware repo
(../../esp32_11402AIOT/test_*.py) plus a couple of inline ones.
Each example pairs a kid-friendly request with the exact MicroPython
output we want the model to produce.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import NamedTuple


class Example(NamedTuple):
    request_zh: str
    request_en: str
    code: str


_FIRMWARE_REPO = Path(__file__).resolve().parent.parent.parent.parent / "esp32_11402AIOT"


def _read(name: str) -> str:
    path = _FIRMWARE_REPO / name
    if path.exists():
        return path.read_text(encoding="utf-8").strip()
    return ""


# Inline examples ensure the prompt always has something even when the
# firmware repo is missing.
_INLINE_BLINK_RED = """\
from machine import Pin
from time import sleep
from kit_pins import LED_RED

red = Pin(LED_RED, Pin.OUT)
for _ in range(3):
    red.value(1)
    sleep(0.5)
    red.value(0)
    sleep(0.5)
red.value(0)
"""

_INLINE_BUZZER_DO = """\
from machine import PWM, Pin
from time import sleep
from kit_pins import BUZZER

buzzer = PWM(Pin(BUZZER), freq=523, duty=512)
sleep(0.5)
buzzer.deinit()
"""

# OLED display — one-shot show
_INLINE_OLED_HELLO = """\
from machine import Pin, I2C
from ssd1306 import SSD1306_I2C
from time import sleep
from kit_pins import OLED_SDA, OLED_SCL

i2c = I2C(0, scl=Pin(OLED_SCL), sda=Pin(OLED_SDA))
oled = SSD1306_I2C(128, 64, i2c)

oled.fill(0)
oled.text("你好！", 0, 0)
oled.text("Hello!", 0, 16)
oled.show()
sleep(3)

oled.fill(0)
oled.show()
"""

# Button-driven OLED — A shows one message, B shows another.
# DO NOT use sleep() inside the if-branches; that would block the loop
# and miss other button presses. Just show and let it stay (the OLED
# keeps the last frame until you write a new one).
_INLINE_OLED_BUTTON_TOGGLE = """\
from machine import Pin, I2C
from ssd1306 import SSD1306_I2C
from time import sleep_ms
from kit_pins import OLED_SDA, OLED_SCL, BUTTON_A, BUTTON_B

i2c = I2C(0, scl=Pin(OLED_SCL), sda=Pin(OLED_SDA))
oled = SSD1306_I2C(128, 64, i2c)
button_a = Pin(BUTTON_A, Pin.IN, Pin.PULL_UP)
button_b = Pin(BUTTON_B, Pin.IN, Pin.PULL_UP)

try:
    while True:
        if button_a.value() == 0:
            oled.fill(0)
            oled.text("你好！", 0, 0)
            oled.show()
        if button_b.value() == 0:
            oled.fill(0)
            oled.text("再見！", 0, 0)
            oled.show()
        sleep_ms(50)
except KeyboardInterrupt:
    pass
"""

_INLINE_DHT = """\
from machine import Pin
from time import sleep
import dht
from kit_pins import DHT11

sensor = dht.DHT11(Pin(DHT11))
sensor.measure()
print("temperature:", sensor.temperature(), "humidity:", sensor.humidity())
"""

# Button-driven state machine — A starts, B stops, but the loop keeps
# running so the kid can press A again to restart. KeyboardInterrupt
# is the only way out (the on-screen STOP button sends it).
_INLINE_BUTTON_TOGGLE = """\
from machine import Pin
from neopixel import NeoPixel
from time import sleep_ms
from kit_pins import NEOPIXEL, BUTTON_A, BUTTON_B

pixels = NeoPixel(Pin(NEOPIXEL), 3)
button_a = Pin(BUTTON_A, Pin.IN, Pin.PULL_UP)
button_b = Pin(BUTTON_B, Pin.IN, Pin.PULL_UP)

flashing = False
on = False
try:
    while True:
        if button_a.value() == 0:
            flashing = True
        if button_b.value() == 0:
            flashing = False
            for i in range(3):
                pixels[i] = (0, 0, 0)
            pixels.write()
        if flashing:
            on = not on
            color = (64, 0, 0) if on else (0, 0, 0)
            for i in range(3):
                pixels[i] = color
            pixels.write()
        sleep_ms(200)
except KeyboardInterrupt:
    pass

for i in range(3):
    pixels[i] = (0, 0, 0)
pixels.write()
"""


@lru_cache(maxsize=1)
def load_examples() -> list[Example]:
    """Build the few-shot list. Falls back to inline if firmware repo missing."""
    test_led = _read("test_led.py")
    test_red_blink = _read("test_red_blink.py")
    test_rgb_once = _read("test_rgb_once.py")
    test_sensor = _read("test_sensor.py")

    return [
        Example(
            request_zh="讓紅燈閃 3 次",
            request_en="blink the red LED 3 times",
            code=_INLINE_BLINK_RED,
        ),
        Example(
            request_zh="紅黃綠三顆燈一起閃 10 次",
            request_en="blink red, yellow, green together 10 times",
            code=test_red_blink or _INLINE_BLINK_RED,
        ),
        Example(
            request_zh="讓三顆 NeoPixel 變紅綠藍各亮一秒",
            request_en="light the 3 NeoPixels red, green, blue for one second each",
            code=test_rgb_once or "",
        ),
        Example(
            request_zh="讀溫度溼度跟光感",
            request_en="read temperature humidity and light",
            code=test_sensor or _INLINE_DHT,
        ),
        Example(
            request_zh="蜂鳴器發 Do 的聲音",
            request_en="play a Do note on the buzzer",
            code=_INLINE_BUZZER_DO,
        ),
        Example(
            request_zh="按 A RGB 開始閃，按 B 停",
            request_en="press A to start RGB flashing, press B to stop",
            code=_INLINE_BUTTON_TOGGLE,
        ),
        Example(
            request_zh="OLED 顯示 你好",
            request_en="show 'Hello' on the OLED",
            code=_INLINE_OLED_HELLO,
        ),
        Example(
            request_zh="按 A 在 OLED 顯示 你好，按 B 顯示 再見",
            request_en="press A to show 'Hello' on OLED, press B to show 'Bye'",
            code=_INLINE_OLED_BUTTON_TOGGLE,
        ),
    ]


@lru_cache(maxsize=2)
def render_few_shots(locale: str = "zh-TW") -> str:
    """Render the few-shot block as a single string for the system prompt."""
    examples = load_examples()
    lines: list[str] = []
    for ex in examples:
        if not ex.code.strip():
            continue
        request = ex.request_zh if locale.startswith("zh") else ex.request_en
        lines.append(f"### Example\n學生 / Student: {request}\n你 / You:\n{ex.code}\n")
    return "\n".join(lines)


@lru_cache(maxsize=1)
def load_kit_pins() -> str:
    """Return the contents of the firmware repo's kit_pins.py."""
    pins = _FIRMWARE_REPO / "lib" / "kit_pins.py"
    if pins.exists():
        return pins.read_text(encoding="utf-8").strip()
    # Fallback inline copy in case the firmware repo is missing.
    return """\
LED_BUILTIN = 2
BUTTON_A = 5
BUTTON_B = 36
LED_RED = 16
LED_YELLOW = 12
LED_GREEN = 13
NEOPIXEL = 26
DHT11 = 15
LIGHT_ADC = 39
POT_ADC = 34
BUZZER = 14
RELAY = 25
OLED_SDA = 21
OLED_SCL = 22
IR_RECEIVER = 35
"""
