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
