"""Chromatic Overdrive: escalating, colorful startup ignition (~12 seconds).

Both dashboard strips chase from pixel 0 (door) toward their last pixel
(seat). Passes grow from 1 to 2, 4, 8, then 16 simultaneous chasers.
Each pulse has a repeatable pseudo-random color and a soft glowing tail.
The seats catch incoming energy, while the grille breathes like a reactor.
A final colorful surge resolves into a warm flash and fades to black.

LEARNING NOTES:
- Controller clears buffers before calling update(), then calls zones.show().
- dt_ms controls elapsed animation time; never sleep or write hardware here.
- Normalized positions make this work with different strip LED counts.
- Color selection is deterministic for each pulse, so colors do not flicker
  randomly every frame. No new random objects or lists per LED frame.
- finished becomes True once; the controller then chooses the next effect.
- Assumes each dash is wired from the outside (pixel 0) toward the seat.
"""
import math
from baseeffect import BaseEffect


class Effect(BaseEffect):
    # Each phase: duration milliseconds, number of traveling pulses, width
    PHASES = (
        (2600, 1, 3),
        (2300, 2, 4),
        (2000, 4, 5),
        (1700, 8, 6),
        (1400, 16, 7),
    )
    FINALE_MS = 1800
    TOTAL_MS = sum(phase[0] for phase in PHASES) + FINALE_MS
    DASHES = ('driver_dash', 'passenger_dash')
    SEATS = ('driver_seat', 'passenger_seat')
    PALETTE = (
        (255, 18, 55), (255, 95, 0), (255, 195, 10),
        (25, 220, 80), (0, 175, 255), (100, 65, 255),
        (215, 45, 235), (255, 50, 135),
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

    @staticmethod
    def _scale(rgb, amount):
        k = Effect._clamp(amount)
        return (int(rgb[0] * k), int(rgb[1] * k), int(rgb[2] * k))

    def _pulse_color(self, phase, pulse, side):
        # Small integer hash: visually varied, but stable across frames.
        seed = (phase * 41 + pulse * 29 + side * 17 + 13)
        return self.PALETTE[(seed ^ (seed >> 3)) % len(self.PALETTE)]

    def _grille(self, zones, seconds, heat):
        # Accelerating reactor heartbeat as energy builds.
        speed = 0.6 + 1.9 * heat
        breath = 0.5 - 0.5 * math.cos(seconds * speed * math.pi * 2)
        color = (int(95 + 140 * heat), int(6 + 55 * heat), int(28 + 35 * heat))
        zones.fill_location('grille', self._scale(color, 0.15 + 0.5 * breath))

    def _draw_dash(self, zones, name, phase_index, count_pulses,
                   width, progress, heat, side):
        zone = zones.mapping.get(name, 0)
        length = zones.length(zone)
        if length <= 0:
            return
        # Pulses are released successively. Each reaches the seat by phase end.
        # Overlapping pulses ADD light, clamped to 255, for a brightening rush.
        for pixel in range(length):
            r = g = b = 0.0
            for pulse in range(count_pulses):
                release = pulse / (count_pulses + 1.0)
                local = (progress - release) / (1.0 - release)
                if local < 0.0 or local > 1.0:
                    continue
                head = local * (length + width) - 1
                distance = head - pixel
                if 0 <= distance < width:
                    tail = (1.0 - distance / width) ** 1.5
                    strength = tail * (0.42 + 0.58 * heat)
                    rgb = self._pulse_color(phase_index, pulse, side)
                    r += rgb[0] * strength
                    g += rgb[1] * strength
                    b += rgb[2] * strength
            if r or g or b:
                zones.set_pixel(zone, pixel,
                                (min(255, int(r)), min(255, int(g)), min(255, int(b))))

    def _draw_seats(self, zones, phase_index, progress, pulses, heat):
        # Each approaching chaser causes a soft, whole-seat energy response.
        glow = 0.0
        for pulse in range(pulses):
            release = pulse / (pulses + 1.0)
            local = (progress - release) / (1.0 - release)
            if 0.75 <= local <= 1.0:
                # A smooth half-wave near arrival, no sudden flash.
                arrival = (local - 0.75) / 0.25
                glow += math.sin(arrival * math.pi) * 0.38
        glow = self._clamp(glow * (0.4 + heat * 0.6))
        for side, name in enumerate(self.SEATS):
            rgb = self._pulse_color(phase_index, pulses - 1, side)
            zones.fill_location(name, self._scale(rgb, 0.07 + glow))

    def _finale(self, zones, elapsed):
        t = self._clamp(elapsed / self.FINALE_MS)
        if t < 0.48:
            # Rainbow flood rises from each door toward each seat.
            progress = t / 0.48
            for side, name in enumerate(self.DASHES):
                zone = zones.mapping.get(name, 0)
                length = zones.length(zone)
                for i in range(length):
                    x = i / max(1, length - 1)
                    if x <= progress:
                        rgb = self.PALETTE[min(7, int(x * 8))]
                        zones.set_pixel(zone, i, self._scale(rgb, 0.7 + 0.3 * progress))
            zones.fill_location('grille', self._scale((255, 90, 50), progress))
            for name in self.SEATS:
                zones.fill_location(name, self._scale((255, 110, 35), progress * 0.8))
        else:
            # Final warm ignition, then a smooth fade to black.
            fade = (t - 0.48) / 0.52
            intensity = (1.0 - fade) ** 2
            zones.fill_all(self._scale((255, 145, 65), intensity))

    def update(self, state, dt_ms, zones):
        self.elapsed_ms += max(0, dt_ms)
        elapsed = self.elapsed_ms
        passed = 0
        for phase_index, (duration, pulses, width) in enumerate(self.PHASES):
            if elapsed < duration:
                progress = self._clamp(elapsed / duration)
                heat = (phase_index + progress) / len(self.PHASES)
                self._grille(zones, self.elapsed_ms / 1000.0, heat)
                for side, name in enumerate(self.DASHES):
                    self._draw_dash(zones, name, phase_index, pulses,
                                    width, progress, heat, side)
                self._draw_seats(zones, phase_index, progress, pulses, heat)
                return
            elapsed -= duration
            passed += duration
        if elapsed < self.FINALE_MS:
            self._finale(zones, elapsed)
        else:
            self.finished = True

    def stop(self):
        pass

