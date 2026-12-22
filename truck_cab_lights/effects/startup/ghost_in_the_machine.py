"""Nonblocking startup effect for MicroPython. No sleeps or hardware writes."""
import math
from baseeffect import BaseEffect

class Effect(BaseEffect):
    DURATION = 8400
    def __init__(self):
        super().__init__()
        self.elapsed_ms = 0
    def start(self, state):
        super().start(state)
        self.elapsed_ms = 0
    def update(self, state, dt_ms, zones):
        self.elapsed_ms += max(0, dt_ms)
        t = min(1.0, self.elapsed_ms / self.DURATION)
        fade=math.sin(math.pi*t)**0.7
        strip(zones,'grille',dim((15,115,55),fade*(0.25+0.3*math.sin(self.elapsed_ms*0.002)**2)))
        for j,name in enumerate(('driver_dash','passenger_dash')):
            n=zones.length(zone(zones,name))
            center=((self.elapsed_ms*(0.004+j*0.0013))%max(1,n))
            if (self.elapsed_ms//750+j)%4!=0:
                dots(zones,name,[center],4,dim((25,180,105),fade))
        for name in ('driver_seat','passenger_seat'):
            strip(zones,name,dim((8,110,70),fade*(0.12+0.32*math.sin(self.elapsed_ms*0.003)**2)))
        if t>0.78:
            zones.fill_all(dim((30,190,125),pulse(t,0.88,0.12)))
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
