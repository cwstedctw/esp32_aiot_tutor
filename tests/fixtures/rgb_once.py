from machine import Pin
from neopixel import NeoPixel
from time import sleep
from kit_pins import NEOPIXEL

pixels = NeoPixel(Pin(NEOPIXEL), 3)
pixels[0] = (64, 0, 0)
pixels[1] = (0, 64, 0)
pixels[2] = (0, 0, 64)
pixels.write()
sleep(1)
for i in range(3):
    pixels[i] = (0, 0, 0)
pixels.write()
