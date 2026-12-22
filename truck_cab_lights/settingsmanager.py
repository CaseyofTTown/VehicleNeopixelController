"""Validated, power-loss-conscious JSON settings for MicroPython.

No automatic writes on set/update. Call save() outside animation-critical
periods. GPIO assignments are fixed by hardware, not BLE-editable.
"""
import os
import json


class SettingsManager:
    PINS = (4, 6, 40, 1, 2, 10, 37, 20)
    LOCATIONS = ('grille_zone', 'driver_seat_zone', 'passenger_seat_zone',
                 'driver_dash_zone', 'passenger_dash_zone')
    DEFAULT_SETTINGS = {
        'settings_version': 1, 'device_name': 'Truck LED Controller',
        'startup_effect_mode': 'random', 'idle_effect_mode': 'random',
        'driving_effect_mode': 'selected',
        'startup_effect': 'build_up_pulse',
        'parked_preset': 'ghost_green', 'driving_preset': 'calm_red',
        'demo_mode_enabled': True, 'master_brightness': 1.0,
        'parked_brightness': 1.0, 'driving_brightness': 0.35,
        'driving_mode_delay_ms': 15000, 'parked_mode_delay_ms': 180000,
        'idle_effect_duration_ms': 60000, 'driving_effect_duration_ms': 60000,
        'transition_type': 'crossfade', 'transition_duration_ms': 500,
        'motion_enabled': True, 'water_effect_enabled': False,
        'water_effect_strength': 0.5, 'boot_animation_enabled': True,
        'allow_effect_uploads': True, 'debug_logging': False,
        'zone_1_enabled': True,
        'zone_2_enabled': True,
        'zone_3_enabled': True,
        'zone_4_enabled': True,
        'zone_5_enabled': True,
        'zone_6_enabled': False,
        'zone_7_enabled': False,
        'zone_8_enabled': False,
        'grille_zone': 1,
        'driver_dash_zone': 2,
        'passenger_dash_zone': 3,
        'driver_seat_zone': 4,
        'passenger_seat_zone': 5,
        'led_hardware': {
            '1': {'gpio': 4,  'count': 60},
            '2': {'gpio': 6,  'count': 60},
            '3': {'gpio': 40, 'count': 60},
            '4': {'gpio': 1,  'count': 60},
            '5': {'gpio': 2,  'count': 60},
            '6': {'gpio': 10, 'count': 0},
            '7': {'gpio': 37, 'count': 0},
            '8': {'gpio': 20, 'count': 0},
        },
    }

    def __init__(self, filename='settings.json'):
        self.filename = filename
        self.settings = self._defaults()
        self.dirty = False

    @classmethod
    def _defaults(cls):
        # JSON round-trip creates independent nested dictionaries.
        return json.loads(json.dumps(cls.DEFAULT_SETTINGS))

    @staticmethod
    def _bool(value):
        return type(value) is bool

    @staticmethod
    def _integer(value, lo, hi):
        return type(value) is int and lo <= value <= hi

    @staticmethod
    def _number(value, lo, hi):
        return type(value) in (int, float) and lo <= value <= hi

    def _valid(self, key, value):
        defaults = self.DEFAULT_SETTINGS
        if key not in defaults:
            return False
        if key == 'settings_version':
            return self._integer(value, 1, 1)
        if key == 'led_hardware':
            if not isinstance(value, dict) or set(value) != set(defaults[key]):
                return False
            for number, expected in defaults[key].items():
                item = value[number]
                if (not isinstance(item, dict) or set(item) != {'gpio', 'count'} or
                    type(item['gpio']) is not int or item['gpio'] != expected['gpio'] or
                    not self._integer(item['count'], 0, 1000)):
                    return False
            return True
        if key in self.LOCATIONS:
            return self._integer(value, 0, 8)
        if key.startswith('zone_') and key.endswith('_enabled'):
            return self._bool(value)
        if key in ('master_brightness', 'parked_brightness',
                   'driving_brightness', 'water_effect_strength'):
            return self._number(value, 0.0, 1.0)
        if key in ('driving_mode_delay_ms', 'parked_mode_delay_ms',
                   'idle_effect_duration_ms', 'driving_effect_duration_ms'):
            return self._integer(value, 0, 3600000)
        if key == 'transition_duration_ms':
            return self._integer(value, 0, 10000)
        if key in ('startup_effect_mode', 'idle_effect_mode', 'driving_effect_mode'):
            return value in ('random', 'selected') and type(value) is str
        if key == 'transition_type':
            return type(value) is str and value in ('crossfade', 'fade_black', 'instant')
        if key in ('device_name', 'startup_effect', 'parked_preset', 'driving_preset'):
            return type(value) is str and 0 < len(value) <= 64
        if type(defaults[key]) is bool:
            return self._bool(value)
        return False

    def _merge_valid(self, data):
        merged = self._defaults()
        if not isinstance(data, dict):
            raise ValueError('Settings root must be a JSON object')
        if data.get('settings_version', 1) != 1:
            raise ValueError('Unsupported settings version')
        for key, value in data.items():
            if key == 'led_hardware' and isinstance(value, dict):
                # Merge per-output counts so older partial configs survive.
                for number, item in value.items():
                    if number not in merged['led_hardware'] or not isinstance(item, dict):
                        continue
                    pin = merged['led_hardware'][number]['gpio']
                    count = item.get('count', 0)
                    if item.get('gpio', pin) == pin and self._integer(count, 0, 1000):
                        merged['led_hardware'][number]['count'] = count
                continue
            if self._valid(key, value):
                merged[key] = value
        return merged

    def load(self):
        # Recover completed temporary save if primary is missing/corrupt.
        for path in (self.filename, self.filename + '.bak', self.filename + '.tmp'):
            try:
                with open(path, 'r') as stream:
                    candidate = json.load(stream)
                self.settings = self._merge_valid(candidate)
                self.dirty = path != self.filename
                print('Settings Loaded:', path)
                return self.settings
            except (OSError, ValueError, TypeError) as exc:
                print('Settings unavailable:', path, exc)
        self.settings = self._defaults()
        self.dirty = True
        print('Using default settings; save explicitly when safe')
        return self.settings

    def save(self):
        """Save via temporary file and backup. May block LED rendering."""
        tmp = self.filename + '.tmp'
        backup = self.filename + '.bak'
        try:
            with open(tmp, 'w') as stream:
                json.dump(self.settings, stream)
            # Validate completed JSON before replacing the primary.
            with open(tmp, 'r') as stream:
                self._merge_valid(json.load(stream))
            try:
                os.remove(backup)
            except OSError:
                pass
            try:
                os.rename(self.filename, backup)
            except OSError:
                pass
            os.rename(tmp, self.filename)
            self.dirty = False
            print('Settings Saved')
            return True
        except (OSError, ValueError, TypeError) as exc:
            print('Settings Save Error:', exc)
            return False

    def get(self, key, default=None):
        return self.settings.get(key, default)

    def set(self, key, value):
        if not self._valid(key, value):
            raise ValueError('Invalid or protected setting: ' + str(key))
        if self.settings.get(key) != value:
            self.settings[key] = json.loads(json.dumps(value))
            self.dirty = True
        return True

    def update(self, updates):
        if not isinstance(updates, dict):
            raise ValueError('Expected dictionary of updates')
        # Validate everything before changing anything.
        for key, value in updates.items():
            if not self._valid(key, value):
                raise ValueError('Invalid or protected setting: ' + str(key))
        for key, value in updates.items():
            self.set(key, value)
        return True

    def get_all(self):
        # Return a snapshot so callers cannot bypass validation.
        return json.loads(json.dumps(self.settings))

    def reset_defaults(self):
        self.settings = self._defaults()
        self.dirty = True
        return self.save()

