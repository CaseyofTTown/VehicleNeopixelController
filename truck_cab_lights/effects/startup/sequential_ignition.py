"""Nonblocking startup effect for MicroPython. No sleeps or hardware writes."""
import math
from baseeffect import BaseEffect

class Effect(BaseEffect):
    DURATION = 4800
    def __init__(self):
        super().__init__()
        self.elapsed_ms = 0
    def start(self, state):
        super().start(state)
        self.elapsed_ms = 0
    def update(self, state, dt_ms, zones):
        self.elapsed_ms += max(0, dt_ms)
        t = min(1.0, self.elapsed_ms / self.DURATION)
        if t<0.16:
            strip(zones,'grille',dim((220,0,0),1 if (self.elapsed_ms//180)%2==0 else 0))
        elif t<0.48:
            wave(zones,'driver_dash',(t-0.16)/0.32,(255,65,0),5)
        elif t<0.68:
            wave(zones,'passenger_dash',(t-0.48)/0.20,(255,95,0),5)
        elif t<0.82:
            for name in ('driver_seat','passenger_seat'):
                strip(zones,name,dim((255,105,0),(t-0.68)/0.14))
        else:
            beat=1 if (self.elapsed_ms//115)%2==0 else 0.15
            zones.fill_all(dim((255,180,85),beat*pulse(t,0.90,0.10)))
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
