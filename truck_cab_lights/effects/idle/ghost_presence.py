"""Ghost Presence: gentle, continuously running parked animation.

LEARNING NOTES:
- update() receives dt_ms, the milliseconds since the last frame.
- self.elapsed_ms accumulates time; no sleep() means BLE and motion can run.
- zones.clear() is called by TruckController before update().
- RGB channels range from 0 to 255; brightness is handled by LEDZoneManager.
- This effect never sets finished=True. TruckController controls switching.
- Strip pixel 0 is assumed to be at the door for dashboard travel.
"""
import math
from baseeffect import BaseEffect

# The functions below are small reusable animation-building blocks.
def clamp(x):
    return max(0.0, min(1.0, x))

def color(rgb, strength):
    """Multiply RGB by a 0..1 intensity; keep values in LED range."""
    k = clamp(strength)
    return tuple(int(v * k) for v in rgb)

def breathe(seconds, period, phase=0.0):
    """Smooth 0..1 breathing wave. period is seconds per full breath."""
    return 0.5 - 0.5 * math.cos(2 * math.pi * seconds / period + phase)

def paint(zones, name, rgb):
    """Use logical names so effects do not depend on GPIO wiring."""
    zones.fill_location(name, rgb)

def pixels(zones, name):
    """Get physical zone number and installed LED count."""
    number = zones.mapping.get(name, 0)
    return number, zones.length(number)

def glow_dot(zones, name, center, radius, rgb, power=1.0):
    """Soft moving cluster; distance determines each pixel's intensity."""
    zone, count = pixels(zones, name)
    for i in range(count):
        distance = abs(i - center) / max(1.0, radius)
        glow = max(0.0, 1.0 - distance)
        if glow:
            zones.set_pixel(zone, i, color(rgb, power * glow * glow))

class Effect(BaseEffect):
    def __init__(self):
        super().__init__()
        self.elapsed_ms = 0

    def start(self, state):
        super().start(state)
        self.elapsed_ms = 0

    def update(self, state, dt_ms, zones):
        # Time-based motion stays smooth even if frame intervals vary.
        self.elapsed_ms += max(0, dt_ms)
        t = self.elapsed_ms / 1000.0
        # Grille is the heartbeat; drifting clusters cross both dashboards.
        paint(zones, 'grille', color((0, 90, 42), 0.13 + 0.42*breathe(t, 7.3)))
        for side, name in enumerate(('driver_dash', 'passenger_dash')):
            zone, n = pixels(zones, name)
            # Different periods avoid obvious mirrored mechanical movement.
            progress = 0.5 - 0.5*math.cos(2*math.pi*t/(13.1+side*3.7))
            glow_dot(zones, name, progress*max(0,n-1), 4, (10, 120, 65), 0.65)
            # When the cluster reaches the seat end, that seat 'catches' it.
            catch = max(0.0, (progress-0.78)/0.22)
            seat = ('driver_seat','passenger_seat')[side]
            paint(zones, seat, color((0, 70, 42), 0.08+0.38*catch*catch))
