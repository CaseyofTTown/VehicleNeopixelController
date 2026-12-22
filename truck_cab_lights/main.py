"""
Truck LED Controller Entry Point
Author: Casey Jones
Original: 12/8/26
"""

import time
import sys
import uasyncio as asyncio

from truckcontroller import TruckController


# Target frame interval
FRAME_INTERVAL_MS = 20


async def main():

    controller = TruckController()

    print("Initializing Truck Controller...")

    try:
        initialized = await controller.initialize()

        if not initialized:
            print("Initialization failed.")
            return

    except Exception as e:
        print("!!! Critical Initialization Failure !!!")
        print("Error Type:", type(e).__name__)
        print("Error Details:", e)
        sys.print_exception(e) 
        return

    print("Initialization complete.")
    print("Entering main loop.")

    await run_controller_loop(controller)


async def run_controller_loop(controller):

    while True:

        start_ms = time.ticks_ms()

        try:
            await controller.update()

        except Exception as e:
            print("Critical Controller Loop Error:", e)

        elapsed_ms = time.ticks_diff(
            time.ticks_ms(),
            start_ms
        )

        remaining_ms = FRAME_INTERVAL_MS - elapsed_ms

        if remaining_ms > 0:
            await asyncio.sleep_ms(remaining_ms)
        else:
            await asyncio.sleep_ms(0)


if __name__ == "__main__":

    try:
        asyncio.run(main())

    except KeyboardInterrupt:
        print("Controller stopped by user.")

    except Exception as e:
        print("FATAL SYSTEM FAILURE:", e)