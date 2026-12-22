"""Nonblocking startup effect for MicroPython. No sleeps or hardware writes."""
import math
from baseeffect import BaseEffect

class Effect(BaseEffect):
    DURATION = 6500
    def __init__(self):
        super().__init__()
        self.elapsed_ms = 0
    def start(self, state):
        super().start(state)
        self.elapsed_ms = 0
    def update(self, state, dt_ms, zones):
        self.elapsed_ms += max(0, dt_ms)
        t = min(1.0, self.elapsed_ms / self.DURATION)
        colors=((255,0,0),(255,100,0),(255,220,0),(0,210,40),(0,100,255),(150,0,220))
        for name in ('driver_dash','passenger_dash'):
            n=zones.length(zone(zones,name))
            for i in range(n):
                pos=i/max(1,n-1)
                if pos<=t*1.2:
                    ci=min(5,int((pos+t*0.4)*5)%6)
                    zones.set_pixel(zone(zones,name),i,dim(colors[ci],min(1.0,t*3)))
        for name in ('driver_seat','passenger_seat','grille'):
            strip(zones,name,dim(colors[min(5,int(t*6))],max(0,(t-0.45)*1.7)))
        if t>0.83:
            zones.fill_all(dim((255,255,255),pulse(t,0.91,0.09)))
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
