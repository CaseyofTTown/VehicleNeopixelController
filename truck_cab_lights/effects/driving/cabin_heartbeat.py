"""Cabin Heartbeat - restrained, continuous driving effect.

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
        # A softened double heartbeat; no full-brightness spikes.
        phase = (t % 1.25) / 1.25
        first = max(0.0, 1.0 - abs(phase - 0.15) / 0.16)
        second = max(0.0, 1.0 - abs(phase - 0.40) / 0.18)
        beat = max(first, 0.6 * second)
        for name in ('driver_dash', 'passenger_dash'):
            zones.fill_location(name, level((65, 0, 3), 0.22 + 0.12 * beat))
        for name in ('driver_seat', 'passenger_seat'):
            zones.fill_location(name, level((50, 0, 2), 0.17 + 0.08 * beat))
