"""Nonblocking startup effect for MicroPython. No sleeps or hardware writes."""
import math
from baseeffect import BaseEffect

class Effect(BaseEffect):
    DURATION = 5800
    def __init__(self):
        super().__init__()
        self.elapsed_ms = 0
    def start(self, state):
        super().start(state)
        self.elapsed_ms = 0
    def update(self, state, dt_ms, zones):
        self.elapsed_ms += max(0, dt_ms)
        t = min(1.0, self.elapsed_ms / self.DURATION)
        power=min(1.0,t*1.5)
        frequency=0.003+0.014*t*t
        beat=0.25+0.75*math.sin(self.elapsed_ms*frequency)**2
        strip(zones,'grille',dim((25,80,240),power*beat))
        for name in ('driver_dash','passenger_dash'):
            wave(zones,name,t,(40,225,255),5)
        for name in ('driver_seat','passenger_seat'):
            strip(zones,name,dim((15,160,225),power*beat*max(0,(t-0.35)/0.65)))
        if t>0.82:
            zones.fill_all(dim((155,245,255),pulse(t,0.91,0.09)))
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
