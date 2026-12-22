"""Steady red decorative effect. Grille override happens in zone manager."""
from baseeffect import BaseEffect


class Effect(BaseEffect):
    def update(self, state, dt_ms, zones):
        zones.fill_all((85, 0, 0))
