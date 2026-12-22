"""Molten Lava - rich, slow-moving parked/idle effect.

Deep burgundy crust, glowing red-orange lava pockets and occasional golden
hot spots drift organically across the dashboard strips. The grille acts
as a slowly breathing magma chamber; both seats glow with delayed warmth.

LEARNING NOTES:
- Each pixel's color comes from a sum of smooth sine waves, not random flashes.
- Spatial waves (pixel position) plus temporal waves (elapsed time) make lava
  appear to flow. Different wavelengths avoid obvious repeating patterns.
- Color is interpolated through a palette rather than changing abruptly.
- dt_ms drives all movement. No sleeps or hardware writes inside an effect.
- Controller calls zones.clear() before each update, and zones.show() after.
- This effect runs indefinitely; TruckController decides when to switch.
- Works with differing strip lengths, including zero-length/uninstalled zones.
"""
import math
from baseeffect import BaseEffect


class Effect(BaseEffect):
    # Colors progress from cooled crust to the hottest molten core.
    PALETTE = (
        (9, 0, 2),       # nearly black volcanic crust
        (42, 0, 4),      # dark burgundy
        (105, 5, 0),     # deep red
        (175, 25, 0),    # molten red-orange
        (230, 75, 2),    # bright orange
        (255, 145, 15),  # golden lava
        (255, 195, 65),  # rare hot center
    )

    def __init__(self):
        super().__init__()
        self.elapsed_ms = 0

    def start(self, state):
        super().start(state)
        self.elapsed_ms = 0

    @staticmethod
    def _clamp(value):
        return max(0.0, min(1.0, value))

    @classmethod
    def _palette_color(cls, heat):
        # Smoothly interpolate between adjacent colors in the palette.
        position = cls._clamp(heat) * (len(cls.PALETTE) - 1)
        lower = min(len(cls.PALETTE) - 2, int(position))
        fraction = position - lower
        a, b = cls.PALETTE[lower], cls.PALETTE[lower + 1]
        return (
            int(a[0] + (b[0] - a[0]) * fraction),
            int(a[1] + (b[1] - a[1]) * fraction),
            int(a[2] + (b[2] - a[2]) * fraction),
        )

    @staticmethod
    def _scale(rgb, amount):
        amount = max(0.0, min(1.0, amount))
        return tuple(int(channel * amount) for channel in rgb)

    def _heat(self, position, seconds, phase=0.0):
        # Three overlapping currents create uneven, slowly evolving lava.
        # Time divisors are seconds, so the pattern drifts rather than chases.
        slow = math.sin(position * 8.0 - seconds * 0.43 + phase)
        medium = math.sin(position * 17.0 + seconds * 0.27 + phase * 1.7)
        detail = math.sin(position * 29.0 - seconds * 0.18 + phase * 0.8)
        mixed = 0.50 + 0.25 * slow + 0.16 * medium + 0.09 * detail
        # A curved heat response makes hot pockets pop against dark crust.
        return self._clamp(mixed) ** 1.25

    def update(self, state, dt_ms, zones):
        self.elapsed_ms += max(0, dt_ms)
        t = self.elapsed_ms / 1000.0

        # Grille: a massive, slow-breathing lava chamber, no sudden flashes.
        breath = 0.5 - 0.5 * math.cos(t * 2.0 * math.pi / 9.5)
        grille_heat = 0.40 + 0.26 * breath + 0.09 * math.sin(t * 0.31)
        zones.fill_location('grille', self._scale(
            self._palette_color(grille_heat), 0.55 + 0.25 * breath))

        # Dashboards: molten pockets flow inward from both doors toward seats.
        for side, name in enumerate(('driver_dash', 'passenger_dash')):
            zone = zones.mapping.get(name, 0)
            count = zones.length(zone)
            for pixel in range(count):
                x = pixel / max(1, count - 1)
                heat = self._heat(x, t, side * 1.37)
                # Subtle darker boundaries give the impression of crust.
                rgb = self._palette_color(heat)
                zones.set_pixel(zone, pixel, self._scale(rgb, 0.55 + 0.35 * heat))

        # Seats: soft, delayed whole-strip glow, as if heated by the dashboard.
        for side, name in enumerate(('driver_seat', 'passenger_seat')):
            heat = self._heat(0.88, t - 1.7, side * 1.37)
            rgb = self._palette_color(0.22 + 0.55 * heat)
            zones.fill_location(name, self._scale(rgb, 0.28 + 0.30 * heat))

    def stop(self):
        pass
