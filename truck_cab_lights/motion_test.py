"""
ESP32-S3 MPU6050 Motion Test
Author: Casey Jones

Onboard NeoPixel:
BLUE   = Calibrating
RED    = Stationary
GREEN  = Movement detected
3 FLASHES = 15-second driving threshold reached
ORANGE = MPU disconnected
"""

import time
import neopixel

from machine import Pin
from motionmanager import MotionManager


# ----------------------------------
# CONFIGURATION
# ----------------------------------

NEOPIXEL_PIN = 48

DRIVING_CONFIRM_MS = 15000

LED_BRIGHTNESS = 30


# ----------------------------------
# NEOPIXEL SETUP
# ----------------------------------

pixel = neopixel.NeoPixel(
    Pin(NEOPIXEL_PIN, Pin.OUT),
    1
)


def set_color(r, g, b):

    pixel[0] = (
        r * LED_BRIGHTNESS // 255,
        g * LED_BRIGHTNESS // 255,
        b * LED_BRIGHTNESS // 255
    )

    pixel.write()


# ----------------------------------
# MOTION MANAGER
# ----------------------------------

motion = MotionManager()

motion.initialize()


# ----------------------------------
# MOTION TRACKING
# ----------------------------------

motion_start_ms = None

driving_confirmed = False

flash_start_ms = None


# ----------------------------------
# MAIN TEST LOOP
# ----------------------------------

print("Starting Motion Detection Test")


while True:

    now = time.ticks_ms()

    # MotionManager internally limits
    # sensor polling to 25 Hz.

    motion.update()

    # ------------------------------
    # SENSOR STATUS
    # ------------------------------

    if not motion.connected:

        set_color(255, 80, 0)

        motion_start_ms = None
        driving_confirmed = False
        flash_start_ms = None

    elif not motion.calibrated:

        set_color(0, 0, 255)

    # ------------------------------
    # MOVEMENT DETECTED
    # ------------------------------

    elif motion.is_moving:

        if motion_start_ms is None:

            motion_start_ms = now

            print("Movement detected")

        moving_duration = time.ticks_diff(
            now,
            motion_start_ms
        )

        # Check 15-second threshold

        if (
            moving_duration >= DRIVING_CONFIRM_MS
            and not driving_confirmed
        ):

            driving_confirmed = True

            flash_start_ms = now

            print("DRIVING MODE CONFIRMED")

        # Three flashes after confirmation

        if flash_start_ms is not None:

            elapsed = time.ticks_diff(
                now,
                flash_start_ms
            )

            if elapsed < 1200:

                if (elapsed // 200) % 2 == 0:

                    set_color(0, 255, 0)

                else:

                    set_color(0, 0, 0)

            else:

                flash_start_ms = None

                set_color(0, 255, 0)

        else:

            set_color(0, 255, 0)

    # ------------------------------
    # STATIONARY
    # ------------------------------

    else:

        set_color(255, 0, 0)

        if motion_start_ms is not None:

            print("Movement ended")

        motion_start_ms = None

        driving_confirmed = False

        flash_start_ms = None

    # Cooperative polling interval
    # for this standalone test.

    time.sleep_ms(20)