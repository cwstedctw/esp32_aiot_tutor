# Kid-safe MicroPython subset

## Allowed
- `from machine import Pin, ADC, PWM, I2C` — hardware control
- `from neopixel import NeoPixel` — RGB LED strip
- `from time import sleep, sleep_ms, ticks_ms` — timing
- `import dht` — temperature/humidity sensor
- `from kit_pins import *` — board pin constants

## Forbidden
- `os`, `sys`, `gc` — system internals
- `network`, `urequests`, `socket`, `ujson` — network
- `_thread`, `uasyncio` — concurrency
- `esptool`, `flash`, `bootloader` — never

## Loop policy
- Prefer `for _ in range(N):` over `while True:`.
- If `while True:` is unavoidable, the body must include a button-A escape:
  ```
  if Pin(BUTTON_A, Pin.IN, Pin.PULL_UP).value() == 0:
      break
  ```

## Safe-end policy
- Last statements: turn off all LEDs, write `(0,0,0)` to all NeoPixels, `pwm.deinit()` any PWM.
