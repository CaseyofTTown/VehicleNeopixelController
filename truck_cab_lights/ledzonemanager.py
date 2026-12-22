"""Eight-output WS2812/NeoPixel zone buffers for ESP32-S3 MicroPython.

Effects modify buffers. show() applies brightness, grille override, optional
crossfade and one GLOBAL estimated-current limit before any hardware writes.
The estimate is not a hardware current limit; use fusing and test with a meter.
"""
from machine import Pin
import neopixel


class LEDZoneManager:
    PINS = (4, 6, 40, 1, 2, 10, 37, 20)
    LOCATIONS = ('grille', 'driver_dash', 'passenger_dash',
                 'driver_seat', 'passenger_seat')
    AMBER = (255, 110, 0)

    MAX_LED_CURRENT_MA = 4000
    MAX_CHANNEL_CURRENT_MA = 20
    # Conservative estimate of idle controller current per powered LED.
    IDLE_LED_CURRENT_MA = 1

    def __init__(self, settings):
        if hasattr(settings, 'get_all'):
            settings = settings.get_all()
        self.settings = settings
        self.counts = {}
        self.buffers = {}
        self.drivers = {}
        self.enabled = {}
        self.mapping = {}
        self._last_output = {}
        self.last_estimated_current_ma = 0.0
        self.last_requested_current_ma = 0.0
        self.last_power_scale = 1.0
        hw = settings.get('led_hardware', {})
        for index, pin in enumerate(self.PINS, 1):
            cfg = hw.get(str(index), {})
            if cfg.get('gpio', pin) != pin:
                raise ValueError('GPIO mapping mismatch on zone %d' % index)
            count = cfg.get('count', 0)
            if type(count) is not int or count < 0 or count > 1000:
                raise ValueError('Invalid LED count on zone %d' % index)
            self.counts[index] = count
            self.enabled[index] = bool(settings.get('zone_%d_enabled' % index, False))
            if self.enabled[index] and count:
                self.drivers[index] = neopixel.NeoPixel(Pin(pin, Pin.OUT), count)
                self.buffers[index] = [(0, 0, 0)] * count
                self._last_output[index] = [(0, 0, 0)] * count
        for location in self.LOCATIONS:
            number = settings.get(location + '_zone', 0)
            if type(number) is not int or number < 0 or number > 8:
                raise ValueError('Invalid location mapping: ' + location)
            self.mapping[location] = number
        self.blackout()

    @staticmethod
    def _color(color):
        if len(color) != 3:
            raise ValueError('RGB must contain three channels')
        return tuple(max(0, min(255, int(v))) for v in color)

    def clear(self):
        for buffer in self.buffers.values():
            for i in range(len(buffer)):
                buffer[i] = (0, 0, 0)

    def fill(self, zone_number, color):
        buffer = self.buffers.get(zone_number)
        if buffer is None:
            return False
        rgb = self._color(color)
        for i in range(len(buffer)):
            buffer[i] = rgb
        return True

    def fill_all(self, color):
        for zone in self.buffers:
            self.fill(zone, color)

    def fill_location(self, location, color):
        return self.fill(self.mapping.get(location, 0), color)

    def set_pixel(self, zone_number, index, color):
        buffer = self.buffers.get(zone_number)
        if buffer is None or index < 0 or index >= len(buffer):
            return False
        buffer[index] = self._color(color)
        return True

    def length(self, zone_number):
        return self.counts.get(zone_number, 0)

    def snapshot(self):
        """Copy the last actually displayed (already limited) RGB frame."""
        return {zone: list(buffer) for zone, buffer in self._last_output.items()}

    def show(self, mode='parked', brightness=1.0, fade_from=None, blend=1.0):
        """Build complete frame, limit estimated aggregate LED current, write.

        fade_from is a snapshot of already-displayed RGB values; brightness
        is applied only to the NEW frame before blending, avoiding double dim.
        The driving grille amber override is immediate, as before.
        """
        brightness = max(0.0, min(1.0, float(brightness)))
        blend = max(0.0, min(1.0, float(blend)))
        grille = self.mapping.get('grille', 0)
        pending = {}
        channel_sum = 0
        led_count = sum(self.counts[z] for z in self.drivers)
        idle_ma = led_count * self.IDLE_LED_CURRENT_MA

        # Pass 1: calculate every requested output without writing hardware.
        for zone in self.drivers:
            source = self.buffers[zone]
            previous = fade_from.get(zone) if fade_from is not None else None
            force_amber = mode == 'driving' and zone == grille
            frame = []
            for i in range(len(source)):
                rgb = self.AMBER if force_amber else source[i]
                new_rgb = (int(rgb[0] * brightness),
                           int(rgb[1] * brightness),
                           int(rgb[2] * brightness))
                if previous is not None and i < len(previous) and not force_amber:
                    old = previous[i]
                    new_rgb = (int(old[0] * (1.0 - blend) + new_rgb[0] * blend),
                               int(old[1] * (1.0 - blend) + new_rgb[1] * blend),
                               int(old[2] * (1.0 - blend) + new_rgb[2] * blend))
                frame.append(new_rgb)
                channel_sum += sum(new_rgb)
            pending[zone] = frame

        requested_channels_ma = channel_sum * self.MAX_CHANNEL_CURRENT_MA / 255.0
        self.last_requested_current_ma = idle_ma + requested_channels_ma
        available_ma = max(0.0, self.MAX_LED_CURRENT_MA - idle_ma)
        if requested_channels_ma > available_ma and requested_channels_ma > 0:
            scale = available_ma / requested_channels_ma
        else:
            scale = 1.0
        self.last_power_scale = scale

        # Pass 2: same scale across ALL zones, then write each strip once.
        displayed_sum = 0
        for zone, driver in self.drivers.items():
            output = self._last_output[zone]
            for i, rgb in enumerate(pending[zone]):
                result = (int(rgb[0] * scale),
                          int(rgb[1] * scale),
                          int(rgb[2] * scale))
                driver[i] = result
                output[i] = result
                displayed_sum += sum(result)
            driver.write()
        self.last_estimated_current_ma = (
            idle_ma + displayed_sum * self.MAX_CHANNEL_CURRENT_MA / 255.0
        )

    def power_status(self):
        """Diagnostics suitable for a future BLE status command."""
        return {
            'configured_leds': sum(self.counts[z] for z in self.drivers),
            'requested_ma': round(self.last_requested_current_ma, 1),
            'estimated_ma': round(self.last_estimated_current_ma, 1),
            'budget_ma': self.MAX_LED_CURRENT_MA,
            'power_scale': round(self.last_power_scale, 3)
        }

    def blackout(self):
        self.clear()
        for zone, driver in self.drivers.items():
            output = self._last_output[zone]
            for i in range(len(output)):
                output[i] = (0, 0, 0)
                driver[i] = (0, 0, 0)
            driver.write()
        self.last_estimated_current_ma = (
            sum(self.counts[z] for z in self.drivers) * self.IDLE_LED_CURRENT_MA
        )
        self.last_requested_current_ma = self.last_estimated_current_ma
        self.last_power_scale = 1.0

    def identify(self, zone_number, brightness=20):
        """Dim white diagnostic; use show() so power limiting still applies."""
        self.blackout()
        if zone_number not in self.drivers:
            return False
        value = max(0, min(60, int(brightness)))
        self.fill(zone_number, (value, value, value))
        self.show(mode='parked', brightness=1.0)
        return True

