"""Discover and run frame-based effects; controller owns switch timing.

This manager is synchronous. It does not own GPIO, frame scheduling,
random-selection timing, or transitions. Those will be integrated with
LEDZoneManager and TruckController in a coordinated next step.
"""
import os
import sys


class EffectManager:
    STARTUP_DIR = 'effects/startup'
    IDLE_DIR = 'effects/idle'
    DRIVING_DIR = 'effects/driving'
    VALID_TYPES = ('startup', 'idle', 'driving')

    def __init__(self):
        self.startup_effects = {}
        self.idle_effects = {}
        self.driving_effects = {}
        self.current_effect = None
        self.current_effect_name = ''
        self.current_effect_type = ''

    def initialize(self):
        print('Scanning effect directories...')
        self.scan_effects()
        print('Effect Manager Ready')
        return True

    def scan_directory(self, directory):
        effects = {}
        try:
            for filename in os.listdir(directory):
                if filename.endswith('.py') and filename != '__init__.py':
                    effects[filename[:-3]] = filename
        except OSError as exc:
            print('WARNING: Unable to scan', directory, '-', exc)
        return effects

    def scan_effects(self):
        self.startup_effects = self.scan_directory(self.STARTUP_DIR)
        self.idle_effects = self.scan_directory(self.IDLE_DIR)
        self.driving_effects = self.scan_directory(self.DRIVING_DIR)
        print('Effects Loaded:', len(self.startup_effects), 'startup,',
              len(self.idle_effects), 'idle,', len(self.driving_effects), 'driving')

    def get_startup_effects(self):
        return list(self.startup_effects.keys())

    def get_idle_effects(self):
        return list(self.idle_effects.keys())

    def get_driving_effects(self):
        return list(self.driving_effects.keys())

    def _catalog(self, effect_type):
        if effect_type == 'startup':
            return self.startup_effects
        if effect_type == 'idle':
            return self.idle_effects
        if effect_type == 'driving':
            return self.driving_effects
        return None

    def load_effect(self, effect_name, effect_type, state=None):
        catalog = self._catalog(effect_type)
        if catalog is None or effect_name not in catalog:
            print('Effect unavailable:', effect_type, effect_name)
            return False
        try:
            module_name = 'effects.' + effect_type + '.' + effect_name
            module = __import__(module_name, None, None, ['Effect'])
            cls = getattr(module, 'Effect', None)
            if cls is None:
                raise ValueError('Effect class missing')
            effect = cls()
            if not callable(getattr(effect, 'update', None)):
                raise ValueError('Effect.update missing')
            if not callable(getattr(effect, 'start', None)):
                raise ValueError('Effect.start missing')
            if not callable(getattr(effect, 'stop', None)):
                raise ValueError('Effect.stop missing')
            effect.start(state)
        except Exception as exc:
            print('Effect load failed:', module_name, exc)
            sys.print_exception(exc)
            return False
        self.unload_current_effect()
        self.current_effect = effect
        self.current_effect_name = effect_name
        self.current_effect_type = effect_type
        return True

    def unload_current_effect(self):
        if self.current_effect is not None:
            try:
                self.current_effect.stop()
            except Exception as exc:
                print('Effect stop error:', exc)
                sys.print_exception(exc)
        self.current_effect = None
        self.current_effect_name = ''
        self.current_effect_type = ''

    def update(self, state, dt_ms=0, zones=None):
        if self.current_effect is None:
            return False
        if zones is None:
            # No rendering target yet. Avoid calling a three-argument effect
            # with a missing zone manager.
            return False
        try:
            self.current_effect.update(state, dt_ms, zones)
            return True
        except Exception as exc:
            print('Effect runtime error:', self.current_effect_name, exc)
            sys.print_exception(exc)
            self.unload_current_effect()
            return False

    def reload_effects(self):
        self.scan_effects()

    def get_current_effect(self):
        return self.current_effect_name

    def get_current_effect_type(self):
        return self.current_effect_type

