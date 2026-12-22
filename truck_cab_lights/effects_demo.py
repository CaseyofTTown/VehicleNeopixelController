"""Standalone first effects test. Run from Thonny; main.py unchanged.
Requires nonzero LED counts in settings.json and connected strips.
"""
import time
from settingsmanager import SettingsManager
from ledzonemanager import LEDZoneManager
from effectmanager import EffectManager

FRAME_MS = 20
settings = SettingsManager()
settings.load()
zones = LEDZoneManager(settings)
effects = EffectManager()
effects.initialize()
state = None  # These three simple effects do not inspect state.

def play(name, kind, duration_ms, mode):
    if not effects.load_effect(name, kind, state):
        print('Missing effect:', kind, name)
        return
    start = time.ticks_ms()
    previous = start
    while time.ticks_diff(time.ticks_ms(), start) < duration_ms:
        frame_start = time.ticks_ms()
        dt = max(0, time.ticks_diff(frame_start, previous))
        previous = frame_start
        zones.clear()
        effects.update(state, dt, zones)
        zones.show(mode=mode, brightness=0.15)
        if effects.current_effect and effects.current_effect.finished:
            break
        elapsed = time.ticks_diff(time.ticks_ms(), frame_start)
        time.sleep_ms(max(0, FRAME_MS - elapsed))
    effects.unload_current_effect()

try:
    play('build_up_pulse', 'startup', 3000, 'parked')
    play('ghost_green', 'idle', 6000, 'parked')
    play('calm_red', 'driving', 6000, 'driving')
finally:
    zones.blackout()
print('Effect demonstration complete')
