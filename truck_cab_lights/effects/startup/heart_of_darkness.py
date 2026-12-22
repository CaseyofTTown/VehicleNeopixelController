"""Nonblocking startup effect for MicroPython. No sleeps or hardware writes."""
import math
from baseeffect import BaseEffect

class Effect(BaseEffect):
    DURATION = 7200
    def __init__(self):
        super().__init__()
        self.elapsed_ms = 0
    def start(self, state):
        super().start(state)
        self.elapsed_ms = 0
    def update(self, state, dt_ms, zones):
        self.elapsed_ms += max(0, dt_ms)
        t = min(1.0, self.elapsed_ms / self.DURATION)
        phase=(self.elapsed_ms%1100)/1100.0
        beat=max(pulse(phase,0.12,0.09),0.7*pulse(phase,0.34,0.08))
        strength=(0.3+0.7*t)*beat
        strip(zones,'grille',dim((180,0,12),strength))
        for name in ('driver_dash','passenger_dash'):
            wave(zones,name,min(1.0,max(0.0,(phase-0.12)/0.6)),dim((190,0,18),strength),5)
        for name in ('driver_seat','passenger_seat'):
            strip(zones,name,dim((160,0,15),strength*pulse(phase,0.65,0.25)))
        if t>0.86:
            zones.fill_all(dim((255,75,65),pulse(t,0.93,0.07)))
        if t >= 1.0:
            self.finished = True

def mix(a,b,t):
    t=max(0.0,min(1.0,t))
    return tuple(int(a[i]*(1-t)+b[i]*t) for i in range(3))

def dim(c,k):
    k=max(0.0,min(1.0,k))
    return tuple(int(v*k) for v in c)

def zone(zones,name):
    return zones.mapping.get(name,0)

def strip(zones,name,color):
    zones.fill_location(name,color)

def dots(zones,name,centers,width,color):
    n=zones.length(zone(zones,name))
    for i in range(n):
        energy=0.0
        for center in centers:
            d=abs(i-center)
            energy=max(energy,max(0.0,1.0-d/max(1.0,width)))
        if energy>0:
            zones.set_pixel(zone(zones,name),i,dim(color,energy*energy))

def wave(zones,name,progress,color,width=3):
    n=zones.length(zone(zones,name))
    dots(zones,name,[progress*(n+width)-1],width,color)

def pulse(x,center,width):
    return max(0.0,1.0-abs(x-center)/width)
