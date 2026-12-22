"""
ESP32-S3 Onboard NeoPixel Status Indicator
Author: Casey Jones

BLUE = Calibrating
RED = Stationary
GREEN = Movement detected
3 FLASHES = Driving threshold reached
ORANGE = MPU disconnected

Uses GPIO 48.
Nonblocking operation.
"""

import time
import neopixel
from machine import Pin


class StatusLED:

    NEOPIXEL_PIN = 48
    LED_BRIGHTNESS = 30

    FLASH_DURATION_MS = 1200
    FLASH_INTERVAL_MS = 200

    def __init__(self):

        self.pixel = neopixel.NeoPixel(
            Pin(self.NEOPIXEL_PIN, Pin.OUT),
            1
        )

        self.current_color = None
        self.flash_start_ms = None
        self.driving_confirmed = False

        self.set_color(0, 0, 0)

    def set_color(self, r, g, b):

        color = (
            r * self.LED_BRIGHTNESS // 255,
            g * self.LED_BRIGHTNESS // 255,
            b * self.LED_BRIGHTNESS // 255
        )

        # Avoid unnecessary hardware writes.
        if color == self.current_color:
            return

        self.pixel[0] = color
        self.pixel.write()

        self.current_color = color

    def update(self, state, motion):

        now = time.ticks_ms()

        # ------------------
        # MPU Disconnected
        # ------------------
        if not motion.connected:

            self.set_color(255, 80, 0)

            self.flash_start_ms = None
            self.driving_confirmed = False
            return

        # ------------------
        # MPU Calibrating
        # ------------------
        if not motion.calibrated:

            self.set_color(0, 0, 255)
            return

        # ------------------
        # Movement Detected
        # ------------------
        if state.vehicle_moving:

            # Flash when driving mode is confirmed.
            if (
                state.current_mode == "driving"
                and not self.driving_confirmed
            ):

                self.driving_confirmed = True
                self.flash_start_ms = now

            if self.flash_start_ms is not None:

                elapsed = time.ticks_diff(
                    now,
                    self.flash_start_ms
                )

                if elapsed < self.FLASH_DURATION_MS:

                    if (elapsed // self.FLASH_INTERVAL_MS) % 2 == 0:
                        self.set_color(0, 255, 0)
                    else:
                        self.set_color(0, 0, 0)

                else:
                    self.flash_start_ms = None
                    self.set_color(0, 255, 0)

            else:
                self.set_color(0, 255, 0)

        # ------------------
        # Stationary
        # ------------------
        else:

            self.set_color(255, 0, 0)

            self.flash_start_ms = None
            self.driving_confirmed = False