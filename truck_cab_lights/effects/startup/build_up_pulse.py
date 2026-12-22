"""One-shot startup effect, ~2 seconds, ends by setting finished."""
from baseeffect import BaseEffect


class Effect(BaseEffect):
    def __init__(self):
        super().__init__()
        self.elapsed_ms = 0

    def start(self, state):
        super().start(state)
        self.elapsed_ms = 0

    def update(self, state, dt_ms, zones):
        self.elapsed_ms += max(0, dt_ms)
        progress = min(1.0, self.elapsed_ms / 2000.0)
        intensity = int(100 * (1.0 - abs(2.0 * progress - 1.0)))
        zones.fill_all((intensity, intensity // 2, 0))
        if progress >= 1.0:
            self.finished = True
