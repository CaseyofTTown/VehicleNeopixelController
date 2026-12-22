"""Nebula Drift: gentle, continuously running parked animation.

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
        # Two phase-shifted waves blend purple and blue per pixel.
        paint(zones,'grille',color((65,14,105),0.18+0.3*breathe(t,17.0)))
        for side,name in enumerate(('driver_dash','passenger_dash')):
            zone,n=pixels(zones,name)
            for i in range(n):
                x=i/max(1,n-1)
                w=breathe(t,24.0,2*math.pi*x+side)
                rgb=(int(35+50*w),int(5+12*(1-w)),int(70+35*(1-w)))
                zones.set_pixel(zone,i,color(rgb,0.35))
        for side,name in enumerate(('driver_seat','passenger_seat')):
            paint(zones,name,color((55,10,90),0.15+0.28*breathe(t,21.0,side)))
