"""Simple time-based green breathing effect; no sleeps or GPIO writes."""
from baseeffect import BaseEffect
import math


class Effect(BaseEffect):
    def __init__(self):
        super().__init__()
        self.elapsed_ms = 0

    def start(self, state):
        super().start(state)
        self.elapsed_ms = 0

    def update(self, state, dt_ms, zones):
        self.elapsed_ms += max(0, dt_ms)
        wave = (1.0 + math.sin(self.elapsed_ms * 0.00314)) * 0.5
        green = int(10 + 100 * wave)
        zones.fill_all((0, green, 5))
