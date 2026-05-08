from machine import Pin
import dht
from kit_pins import DHT11

sensor = dht.DHT11(Pin(DHT11))
sensor.measure()
print("temperature:", sensor.temperature(), "humidity:", sensor.humidity())
