"""Low Tide - restrained, continuous driving effect.

The grille's mandatory amber override is applied by LEDZoneManager.show().
No sleep(), no show(), no hardware access here. The controller handles timing.
The effect never sets finished: timed/manual switching belongs to controller.
"""
import math
from baseeffect import BaseEffect


def level(rgb, amount):
    """Scale RGB brightness from 0..1 without exceeding 255."""
    amount = max(0.0, min(1.0, amount))
    return tuple(int(c * amount) for c in rgb)


def wave(t, seconds, phase=0.0):
    """Smooth 0..1 sine wave with a full cycle lasting 'seconds'."""
    return 0.5 - 0.5 * math.cos(2 * math.pi * t / seconds + phase)


class Effect(BaseEffect):
    def __init__(self):
        super().__init__()
        self.elapsed_ms = 0

    def start(self, state):
        super().start(state)
        self.elapsed_ms = 0

    def update(self, state, dt_ms, zones):
        self.elapsed_ms += max(0, dt_ms)
        t = self.elapsed_ms / 1000.0
        # Driver-side and passenger-side dash and seats are interior zones.
        # Gentle blue-green gradient across the dashboards, no moving bright spots.
        for side, name in enumerate(('driver_dash', 'passenger_dash')):
            number = zones.mapping.get(name, 0)
            count = zones.length(number)
            for i in range(count):
                position = i / max(1, count - 1)
                strength = 0.18 + 0.13 * wave(t, 24.0, position * 2.2 + side * 0.5)
                zones.set_pixel(number, i, level((0, 42, 70), strength))
        for name in ('driver_seat', 'passenger_seat'):
            zones.fill_location(name, level((0, 30, 50), 0.20))
