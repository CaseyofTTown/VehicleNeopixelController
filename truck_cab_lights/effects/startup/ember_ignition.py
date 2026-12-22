"""Ember Ignition - synchronized fire-inspired startup animation.

Dashboard chasers travel toward the seats, which catch each pulse.
The grille breathes throughout. Three increasingly intense passes
finish with a whole-system ignition flare and fade to black.

Nonblocking. No hardware writes or sleeps.
"""

import math
from baseeffect import BaseEffect


class Effect(BaseEffect):
    DASH_ZONES = (2, 3)
    SEAT_ZONES = (4, 5)
    GRILLE_ZONE = 1

    PASSES = (
        (2400, 1, (110, 3, 0), 3),
        (1800, 1, (210, 35, 0), 5),
        (1500, 2, (255, 110, 12), 6),
    )
    FLARE_DURATION = 800

    def __init__(self):
        super().__init__()
        self.elapsed_ms = 0
        self.seat_energy = 0.0

    def start(self, state):
        super().start(state)
        self.elapsed_ms = 0
        self.seat_energy = 0.0

    @staticmethod
    def clamp(value):
        return max(0.0, min(1.0, value))

    @staticmethod
    def scale(color, brightness):
        brightness = Effect.clamp(brightness)
        return (
            int(color[0] * brightness),
            int(color[1] * brightness),
            int(color[2] * brightness)
        )

    def draw_chaser(self, zones, zone, progress, color, width):
        count = zones.length(zone)
        if count <= 0:
            return
        head = progress * (count + width) - 1
        for pixel in range(count):
            distance = head - pixel
            if 0 <= distance < width:
                intensity = 1.0 - distance / width
                intensity = intensity * intensity
                zones.set_pixel(zone, pixel, self.scale(color, intensity))

    def draw_grille(self, zones, progress, color):
        breath = (1.0 - math.cos(progress * math.pi * 4)) / 2.0
        brightness = 0.12 + breath * 0.55
        zones.fill(self.GRILLE_ZONE, self.scale(color, brightness))

    def draw_seats(self, zones, progress, color):
        if progress < 0.72:
            return
        seat_progress = self.clamp((progress - 0.72) / 0.28)
        pulse = math.sin(seat_progress * math.pi)
        brightness = pulse * 0.85
        for zone in self.SEAT_ZONES:
            zones.fill(zone, self.scale(color, brightness))

    def draw_pass(self, zones, elapsed, duration, chasers, color, width):
        progress = self.clamp(elapsed / duration)
        self.draw_grille(zones, progress, color)
        for zone in self.DASH_ZONES:
            if chasers == 1:
                self.draw_chaser(zones, zone, progress, color, width)
            else:
                for offset in (0.0, 0.45):
                    chase_progress = (progress - offset) / (1.0 - offset)
                    if 0 <= chase_progress <= 1:
                        self.draw_chaser(zones, zone, chase_progress, color, width)
        self.draw_seats(zones, progress, color)

    def draw_flare(self, zones, elapsed):
        progress = self.clamp(elapsed / self.FLARE_DURATION)
        if progress < 0.25:
            brightness = progress / 0.25
        else:
            fade = (progress - 0.25) / 0.75
            brightness = (1.0 - fade) ** 2
        zones.fill_all(self.scale((255, 125, 25), brightness))

    def update(self, state, dt_ms, zones):
        self.elapsed_ms += max(0, dt_ms)
        elapsed = self.elapsed_ms
        for duration, chasers, color, width in self.PASSES:
            if elapsed < duration:
                self.draw_pass(zones, elapsed, duration, chasers, color, width)
                return
            elapsed -= duration
        if elapsed < self.FLARE_DURATION:
            self.draw_flare(zones, elapsed)
            return
        self.finished = True

    def stop(self):
        pass
