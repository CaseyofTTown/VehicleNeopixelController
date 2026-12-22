"""Run in Thonny to identify configured strips; does not run main.py."""
import time
from settingsmanager import SettingsManager
from ledzonemanager import LEDZoneManager

settings = SettingsManager()
settings.load()
zones = LEDZoneManager(settings)
try:
    for number in range(1, 9):
        if zones.identify(number, 12):
            print('Physical zone', number, 'GPIO', zones.PINS[number-1])
            time.sleep(2)
finally:
    zones.blackout()
print('Zone identification complete')
