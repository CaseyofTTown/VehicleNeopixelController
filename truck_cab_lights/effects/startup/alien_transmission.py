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
        for name in ('driver_dash','passenger_dash'):
            n=zones.length(zone(zones,name))
            tick=self.elapsed_ms//105
            for i in range(n):
                bit=((i*17+tick*31+zone(zones,name)*13)^((i+tick)*7))%11
                if bit<3:
                    zones.set_pixel(zone(zones,name),i,(20,210,60) if bit<2 else (0,160,185))
        strip(zones,'grille',dim((90,15,150),0.2+0.7*math.sin(self.elapsed_ms*0.009)**2))
        for name in ('driver_seat','passenger_seat'):
            strip(zones,name,dim((15,160,90),1 if (self.elapsed_ms//240+zone(zones,name))%5==0 else 0.07))
        if t>0.79:
            zones.fill_all(dim((25,245,220),pulse(t,0.89,0.11)))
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
