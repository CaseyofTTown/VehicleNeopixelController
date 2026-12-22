"""Truck controller: motion, frame rendering, and JSON-driven effect selection.

Effect selection belongs here; EffectManager only loads/runs an effect.
TODO: Add BLE command queue and deferred settings persistence later.
"""
import time
import sys
import random
from truckstate import TruckState
from motionmanager import MotionManager
from effectmanager import EffectManager
from settingsmanager import SettingsManager
from ledzonemanager import LEDZoneManager
from statusled import StatusLED
from blemanager import BLEManager



class TruckController:
    def __init__(self):
        self.state = TruckState()
        self.settings = SettingsManager()
        self.motion = MotionManager()
        self.effect_manager = EffectManager()
        self.zones = None
        self.initialized = False
        self.boot_time_ms = time.ticks_ms()
        self.last_frame_ms = self.boot_time_ms
        self.last_mode = None
        self.effect_started_ms = None
        self.startup_active = False
        self.status_led = StatusLED()
        # ------------------
        # Bluetooth Manager
        # ------------------
        # Initialized after the controller's other managers.
        # BLE handles communication and authentication.
        # TruckController executes authorized commands.
        self.ble_manager = None 
        # not write flash or manipulate animation buffers directly.
        self.last_selection = None
        # ------------------
        # Transitions and failed-effect retry
        # ------------------
        self.transition_from = None
        self.transition_started_ms = None
        self.transition_duration_ms = 0
        self.retry_after_ms = None
        self.retry_kind = None
        # Preserve the last visible frame if an effect fails to load.
        self.effect_failed = False
        # ------------------
        # Demo Mode
        # ------------------
        # Demo mode is runtime-only and never automatically
        # starts when the controller boots.
        self.demo_active = False
        self.demo_playlist = []
        self.demo_index = 0
        self.demo_started_ms = None
        self.demo_effect_duration_ms = 15000

    async def initialize(self):
        print('Loading Settings...')
        self.settings.load()
        self.load_settings()
        print('Initializing LED Zones...')
        self.zones = LEDZoneManager(self.settings)
        print('Initializing Motion Manager...')
        motion_ok = self.motion.initialize()
        self.state.imu_connected = motion_ok
        print('Motion System Online' if motion_ok else 'Motion System Offline - Fallback Mode')
        print('Initializing Effects...')
        self.effect_manager.initialize()
        # ------------------
        # Initialize Bluetooth
        # ------------------
        print("Initializing Bluetooth...")

        try:
            self.ble_manager = BLEManager(self.settings)
            print("Bluetooth Online")

        except Exception as exc:
            print("Bluetooth Initialization Failed:", exc)
            sys.print_exception(exc)
            self.ble_manager = None
        # Inactive motion timers always use None, never zero.
        self.state.motion_start_ms = None
        self.state.motion_stop_ms = None
        self.last_mode = self.state.current_mode
        self.last_frame_ms = time.ticks_ms()
        self.initialized = True
        if self.state.boot_animation_enabled:
            self.startup_active = self._choose_and_load('startup')
        if not self.startup_active and self.retry_after_ms is None:
            self._choose_and_load(self._effect_type_for_mode())
        print('Truck Controller Ready')
        return True

    def load_settings(self):
        self.state.parked_preset = self.settings.get('parked_preset', 'ghost_green')
        self.state.driving_preset = self.settings.get('driving_preset', 'calm_red')
        self.state.master_brightness = self.settings.get('master_brightness', 1.0)
        self.state.parked_brightness = self.settings.get('parked_brightness', 1.0)
        self.state.driving_brightness = self.settings.get('driving_brightness', 0.35)
        self.state.driving_mode_delay_ms = self.settings.get('driving_mode_delay_ms', 15000)
        self.state.parked_mode_delay_ms = self.settings.get('parked_mode_delay_ms', 180000)
        self.state.motion_enabled = self.settings.get('motion_enabled', True)
        self.state.water_effect_enabled = self.settings.get('water_effect_enabled', False)
        self.state.water_effect_strength = self.settings.get('water_effect_strength', 0.5)
        self.state.boot_animation_enabled = self.settings.get('boot_animation_enabled', True)
        self.state.debug_logging = self.settings.get('debug_logging', False)

    def _effect_type_for_mode(self):
        return 'driving' if self.state.current_mode == 'driving' else 'idle'

    def _selection_settings(self, kind):
        if kind == 'startup':
            return ('startup_effect_mode', 'startup_effect', 'build_up_pulse')
        if kind == 'driving':
            return ('driving_effect_mode', 'driving_preset', 'calm_red')
        return ('idle_effect_mode', 'parked_preset', 'ghost_green')

    def _available(self, kind):
        if kind == 'startup':
            return self.effect_manager.get_startup_effects()
        if kind == 'driving':
            return self.effect_manager.get_driving_effects()
        return self.effect_manager.get_idle_effects()

    def _choose_and_load(self, kind):
        mode_key, name_key, default_name = self._selection_settings(kind)
        selection = self.settings.get(mode_key, 'selected')
        available = self._available(kind)
        if not available:
            print('No effects installed for', kind)
            self._schedule_retry(kind)
            return False
        if selection == 'random':
            choices = [n for n in available if n != self.effect_manager.get_current_effect()
                       or kind != self.effect_manager.get_current_effect_type()]
            if not choices:
                choices = available
            # Try each installed effect once if one fails to import/start.
            while choices:
                name = choices.pop(random.randrange(len(choices)))
                if self._load_effect(name, kind):
                    return True
            self._schedule_retry(kind)
            return False
        if selection in ('selected', 'user_selected'):
            name = self.settings.get(name_key, default_name)
            if name not in available:
                print('Selected effect not installed:', kind, name)
                self._schedule_retry(kind)
                return False
            if self._load_effect(name, kind):
                return True
            self._schedule_retry(kind)
            return False
        print('Unknown effect mode:', selection)
        self._schedule_retry(kind)
        return False

    def _schedule_retry(self, kind):
        self.retry_kind = kind
        self.retry_after_ms = time.ticks_add(time.ticks_ms(), 5000)
        print('Effect selection failed; retry in 5 seconds:', kind)

    def _load_effect(self, name, kind):
        # Snapshot the last actually displayed frame BEFORE switching.
        # LEDZoneManager.show() handles brightness once and limits current.
        old_frame = (self.zones.snapshot() if self.zones is not None and
                     self.effect_manager.current_effect is not None else None)
        if self.effect_manager.load_effect(name, kind, self.state):
            now = time.ticks_ms()
            self.effect_started_ms = now
            self.retry_after_ms = None
            self.retry_kind = None
            self.effect_failed = False
            self.last_selection = (kind, name)
            duration = self.settings.get('transition_duration_ms', 500)
            transition_type = self.settings.get('transition_type', 'crossfade')
            if (old_frame is not None and transition_type == 'crossfade' and
                    type(duration) is int and duration > 0):
                self.transition_from = old_frame
                self.transition_started_ms = now
                self.transition_duration_ms = duration
            else:
                self.transition_from = None
                self.transition_started_ms = None
            print('Playing:', kind, name)
            return True
        return False

    def _schedule_effects(self, now):
        # ------------------
        # Mode changes have priority over effect timers and startup.
        # ------------------
        mode = self.state.current_mode
        kind = self._effect_type_for_mode()
        if mode != self.last_mode:
            self.last_mode = mode
            self.startup_active = False
            self.retry_after_ms = None
            self._choose_and_load(kind)
            return

        # A failed selection is retried at most once per 5 seconds.
        if self.retry_after_ms is not None:
            if time.ticks_diff(now, self.retry_after_ms) < 0:
                return
            retry_kind = self.retry_kind or kind
            self.retry_after_ms = None
            if retry_kind == 'startup' and not self.startup_active:
                retry_kind = kind
            loaded = self._choose_and_load(retry_kind)
            if retry_kind == 'startup' and loaded:
                self.startup_active = True
            return

        # ------------------
        # One-shot startup: the effect decides when it is finished.
        # ------------------
        if self.startup_active:
            effect = self.effect_manager.current_effect
            if effect is None or effect.finished:
                self.startup_active = False
                self._choose_and_load(kind)
            return

        # ------------------
        # Selected effects persist; random effects rotate on a timer.
        # ------------------
        current = self.effect_manager.current_effect
        if current is None:
            self._choose_and_load(kind)
            return
        if self.effect_manager.get_current_effect_type() != kind:
            self._choose_and_load(kind)
            return
        mode_key, name_key, default_name = self._selection_settings(kind)
        selection = self.settings.get(mode_key, 'selected')
        if selection in ('selected', 'user_selected'):
            chosen = self.settings.get(name_key, default_name)
            if self.effect_manager.get_current_effect() != chosen:
                self._choose_and_load(kind)
            return
        if selection != 'random':
            return
        duration_key = ('driving_effect_duration_ms' if kind == 'driving'
                        else 'idle_effect_duration_ms')
        duration = self.settings.get(duration_key, 60000)
        if type(duration) is not int or duration < 100:
            duration = 60000
        if (self.effect_started_ms is not None and
                time.ticks_diff(now, self.effect_started_ms) >= duration):
            self._choose_and_load(kind)

    async def update(self):
        if not self.initialized:
            return
        try:
            now = time.ticks_ms()
            dt_ms = max(0, time.ticks_diff(now, self.last_frame_ms))
            self.last_frame_ms = now
            self.state.uptime_ms = time.ticks_diff(now, self.boot_time_ms)
            if self.state.motion_enabled:
                self.motion.update()
                self.state.imu_connected = self.motion.connected
            
            self.update_state()
            # ------------------
            # Onboard Status LED
            # ------------------
            self.status_led.update(
                self.state,
                self.motion
            )
            # ------------------
            # Bluetooth Communication
            # ------------------
            if self.ble_manager is not None:

                # Process incoming BLE packets.
                self.ble_manager.process()
                self.state.bluetooth_connected = (
                    self.ble_manager.conn is not None
                    )
                # Retrieve one authenticated command.
                command = self.ble_manager.pop_command()

                if command is not None:

                    # Execute through TruckController,
                    # never directly inside a BLE callback.
                    self.process_ble_command(command)
            # ------------------
            # Animation Scheduling
            # ------------------
            if self.demo_active:
                self.update_demo(now)
            else:
                self._schedule_effects(now)
                
            self.zones.clear()
            rendered = self.effect_manager.update(self.state, dt_ms, self.zones)
           
           # Check whether a demo startup animation
            if not rendered and self.effect_manager.current_effect is None:

                self.effect_failed = True
                if self.demo_active:
                    self.advance_demo()
                else:
                    if self.startup_active:
                        self.startup_active = False

                    if self.retry_after_ms is None:
                        self._schedule_retry(
                            self._effect_type_for_mode()
                        )
            
            
            # Handle one-shot startup completion on this frame, after update().
            if self.startup_active and not self.demo_active:
                effect = self.effect_manager.current_effect
                
                if effect is not None and effect.finished:
                    self.startup_active = False
                    self._choose_and_load(self._effect_type_for_mode())
                    self.zones.clear()
                    self.effect_manager.update(self.state, 0, self.zones)
            
            self.state.current_effect = (
            self.effect_manager.get_current_effect())
            self.state.current_effect_type = (
            self.effect_manager.get_current_effect_type())
            self.state.startup_complete = not self.startup_active
            self.render()
        except Exception as exc:
            print('Controller Error:', exc)
            sys.print_exception(exc)
            
    def process_ble_command(self, command):
        """
        Execute authenticated commands received through BLEManager.

        BLEManager handles communication and authentication.
        TruckController owns the actual operations.

        Commands are processed during the normal controller loop,
        never directly inside a Bluetooth interrupt.
        """

        if self.ble_manager is None:
            return

        if not isinstance(command, dict):
            self.ble_manager.respond(
                False, error="invalid_command"
            )
            return

        cmd = command.get("cmd")
        #print(f"command:  {cmd}")  #enable to print ble commands from app to console but get_status prints every 5(s)
        # ------------------
        # Controller Capabilities
        # ------------------
        if cmd == "capabilities":

            self.ble_manager.respond(True, {
                "protocol": 1,
                "device_id": "Caseys_Tundra_Lights",
                "zone_count": 8,
                "motion_detection": True,
                "demo_mode": True,
                "effect_uploads": False,
                "power_monitoring": True
            })

        # ------------------
        # Retrieve Settings
        # ------------------
        elif cmd == "get_settings":

            self.ble_manager.respond(
                True,
                self.settings.get_all()
            )

        # ------------------
        # Retrieve Installed Effects
        # ------------------
        elif cmd == "get_effects":

            self.ble_manager.respond(True, {
                "startup": sorted(self._available("startup")),
                "idle": sorted(self._available("idle")),
                "driving": sorted(self._available("driving"))
            })

        # ------------------
        # Controller Status
        # ------------------
        elif cmd == "get_status":

            self.ble_manager.respond(True, {
                "mode": self.state.current_mode,
                "moving": self.state.vehicle_moving,
                "effect": self.effect_manager.get_current_effect(),
                "effect_type": self.effect_manager.get_current_effect_type(),
                "demo_active": self.demo_active,
                "imu_connected": self.state.imu_connected,
                "bluetooth_connected": self.state.bluetooth_connected,
                "power": self.zones.power_status()
            })

        # ------------------
        # Update Settings
        # ------------------
        elif cmd == "set_setting":

            key = command.get("key")
            value = command.get("value")

            allowed = (
                "master_brightness",
                "parked_brightness",
                "driving_brightness",
                "parked_preset",
                "driving_preset",
                "startup_effect",
                "startup_effect_mode",
                "idle_effect_mode",
                "driving_effect_mode",
                "idle_effect_duration_ms",
                "driving_effect_duration_ms",
                "transition_type",
                "transition_duration_ms",
                "demo_mode_enabled",
                "debug_logging"
            )

            if key not in allowed:
                self.ble_manager.respond(
                    False, error="setting_not_allowed"
                )
                return

            valid = False

            if key.endswith("_brightness"):
                valid = (
                    type(value) in (int, float)
                    and 0 <= value <= 1
                )

            elif key.endswith("_duration_ms"):
                valid = (
                    type(value) is int
                    and 100 <= value <= 3600000
                )

            elif key.endswith("_effect_mode"):
                valid = value in (
                    "random", "selected", "user_selected"
                )

            elif key == "transition_type":
                valid = value in ("crossfade", "instant")

            elif key in ("demo_mode_enabled", "debug_logging"):
                valid = type(value) is bool

            elif key in (
                "parked_preset",
                "driving_preset",
                "startup_effect"
            ):
                kind = (
                    "startup" if key == "startup_effect"
                    else "driving" if key == "driving_preset"
                    else "idle"
                )

                valid = (
                    type(value) is str
                    and value in self._available(kind)
                )

            if not valid:
                self.ble_manager.respond(
                    False, error="invalid_setting"
                )
                return

            self.settings.set(key, value)
            #reset rotation timing when switching animation modes
            if key in("startup_effect_mode","idle_effect_mode","driving_effect_mode"):
                self.effect_started_ms = time.ticks_ms()

            # Apply runtime settings without restarting.
            self.load_settings()

            self.ble_manager.respond(True, {
                "setting": key,
                "saved": False
            })

        # ------------------
        # Save Settings
        # ------------------
        elif cmd == "save_settings":

            success = self.settings.save()
            self.ble_manager.respond(success)

        # ------------------
        # Reload Settings
        # ------------------
        elif cmd == "reload_settings":

            self.settings.load()
            self.load_settings()

            self.ble_manager.respond(True, {
                "hardware_reinitialized": False
            })

        # ------------------
        # Manually Select Animation
        # ------------------
        elif cmd == "play_effect":

            kind = command.get("type")
            name = command.get("name")

            # ------------------
            # Validate Animation
            # ------------------
            if kind not in ("startup", "idle", "driving"):
                self.ble_manager.respond(
                    False, error="invalid_effect_type"
                )
                return

            if (
                type(name) is not str
                or name not in self._available(kind)
            ):
                self.ble_manager.respond(
                    False, error="invalid_effect"
                )
                return

            # ------------------
            # Motion Safety
            # ------------------
            # Startup and idle animations can only be
            # manually played while parked.
            #
            # Driving animations can be selected at any
            # time, but only previewed while parked.

            parked = (
                self.state.current_mode == "parked"
                and not self.state.vehicle_moving
            )

            if kind != "driving" and not parked:
                self.ble_manager.respond(
                    False, error="parked_only"
                )
                return

            # ------------------
            # Stop Demo Mode
            # ------------------
            if self.demo_active:
                self.stop_demo()

            # ------------------
            # Update Selection Settings
            # ------------------
            mode_key, preset_key, _ = (
                self._selection_settings(kind)
            )

            # Save selected animation in memory.
            self.settings.set(mode_key, "selected")
            self.settings.set(preset_key, name)

            # Refresh runtime settings.
            self.load_settings()

            # ------------------
            # Play Animation
            # ------------------
            success = True

            if kind == "driving":

                if self.state.current_mode == "driving":
                    # Change the active driving animation.
                    success = self._load_effect(name, kind)

                else:
                    # Remember the driving preset.
                    # Parked preview support is added
                    # separately to avoid scheduler conflicts.
                    success = True

            elif kind == "idle":
                success = self._load_effect(name, kind)
                if success:
                    self.startup_active = False
            elif kind == "startup":

                # Start the one-shot startup animation.
                success = self._load_effect(name, kind)

                if success:
                    self.startup_active = True

            # ------------------
            # Return Result
            # ------------------
            self.ble_manager.respond(
                success,
                {
                    "effect": name,
                    "type": kind,
                    "mode": "selected",
                    "saved": False
                } if success else None
            )
        # ------------------
        # Start Demo Mode
        # ------------------
        elif cmd == "start_demo":

            self.ble_manager.respond(self.start_demo())

        # ------------------
        # Stop Demo Mode
        # ------------------
        elif cmd == "stop_demo":

            self.ble_manager.respond(self.stop_demo())

        # ------------------
        # Next Demo Animation
        # ------------------
        elif cmd == "next_demo":

            success = (
                self.advance_demo()
                if self.demo_active else False
            )

            self.ble_manager.respond(success)

        # ------------------
        # Unknown Command
        # ------------------
        else:

            self.ble_manager.respond(
                False, error="unknown_command"
            )
    
    def update_state(self):
        now = time.ticks_ms()
        if self.motion.connected and hasattr(self.motion, 'pitch'):
            self.state.pitch = self.motion.pitch
            self.state.roll = self.motion.roll
            self.state.accel_x = self.motion.accel_x
            self.state.accel_y = self.motion.accel_y
            self.state.accel_z = self.motion.accel_z
            self.state.gyro_x = self.motion.gyro_x
            self.state.gyro_y = self.motion.gyro_y
            self.state.gyro_z = self.motion.gyro_z
            self.state.temperature = self.motion.temperature
        else:
            self.state.pitch, self.state.roll = 0.0, 0.0
            self.state.accel_x, self.state.accel_y = 1.0, 1.0  # Existing fallback values
        self.state.vehicle_moving = (
            self.state.motion_enabled and self.motion.connected and
            self.motion.calibrated and self.motion.is_moving
        )
        self.state.turning_left = self.motion.turning_left if self.state.vehicle_moving else False
        self.state.turning_right = self.motion.turning_right if self.state.vehicle_moving else False
        if self.state.vehicle_moving:
            if self.state.motion_start_ms is None:
                self.state.motion_start_ms = now
            self.state.motion_stop_ms = None
            if (time.ticks_diff(now, self.state.motion_start_ms) >=
                    self.state.driving_mode_delay_ms and
                    self.state.current_mode != 'driving'):
                self.state.current_mode = 'driving'
                if self.state.debug_logging:
                    print('Driving Mode Enabled')
        else:
            if self.state.motion_stop_ms is None:
                self.state.motion_stop_ms = now
            self.state.motion_start_ms = None
            if (time.ticks_diff(now, self.state.motion_stop_ms) >=
                    self.state.parked_mode_delay_ms and
                    self.state.current_mode != 'parked'):
                self.state.current_mode = 'parked'
                if self.state.debug_logging:
                    print('Parked Mode Enabled')

    def render(self):
        mode = self.state.current_mode
        if self.demo_active and self.demo_playlist:
            kind, name = self.demo_playlist[self.demo_index]
            if kind == "driving" :
                mode = "driving"
            else:
                mode = "parked"
                
        mode_brightness = (self.state.driving_brightness if mode == 'driving'
                           else self.state.parked_brightness)
        # ------------------
        # Crossfade: blend the last displayed frame into the new effect.
        # No sleep; transition progresses using real elapsed milliseconds.
        # ------------------
        fade_from = None
        blend = 1.0
        if self.transition_from is not None:
            elapsed = max(0, time.ticks_diff(time.ticks_ms(),
                                             self.transition_started_ms))
            if elapsed >= self.transition_duration_ms:
                self.transition_from = None
                self.transition_started_ms = None
            else:
                fade_from = self.transition_from
                blend = elapsed / self.transition_duration_ms
        self.zones.show(mode=mode,
                        brightness=self.state.master_brightness * mode_brightness,
                        fade_from=fade_from, blend=blend)

    
    def build_demo_playlist(self):

        playlist = []

        for kind in ("startup", "idle", "driving"):

            names = sorted(self._available(kind))

            for name in names:
                playlist.append((kind, name))

        return playlist

    def start_demo(self):
        
        if not self.settings.get("demo_mode_enabled", True):
            print("Demo Mode Disabled in Settings")
            return False

        if self.state.current_mode != "parked":
            return False

        if self.state.vehicle_moving:
            print("Exiting Demo mode due to movement")
            return False
        
        if not self.state.motion_enabled:
            print("Exiting Demo mode due to motion disabled")
            return False

        if not self.motion.connected:
            print("Exiting Demo mode due to motion not connected")
            return False

        if not self.motion.calibrated:
            print("Exiting Demo mode due to lack of calibration")
            return False

        self.demo_playlist = self.build_demo_playlist()

        if not self.demo_playlist:
            return False

        self.demo_index = 0
        self.demo_active = True
        self.startup_active = False

        
        if self.play_demo_effect():
            return True
         
        # First animation failed; try the remaining effects.
        return self.advance_demo()
    
    def play_demo_effect(self):

        if not self.demo_playlist:
            return False

        kind, name = self.demo_playlist[self.demo_index]

        if not self._load_effect(name, kind):
            return False

        self.demo_started_ms = time.ticks_ms()

        return True
    
    def stop_demo(self):
        if not self.demo_active:
            return False

        self.demo_active = False
        self.demo_playlist = []
        self.demo_index = 0
        self.demo_started_ms = None

        print("Demo Mode Stopped")

        # Restore normal animation selection.
        self._choose_and_load(
            self._effect_type_for_mode()
        )

        return True

    def update_demo(self, now):

        if not self.demo_active:
            return

        # Immediately stop demo mode if movement is detected.
        if self.state.vehicle_moving:
            self.stop_demo()
            return

        if not self.demo_playlist:
            self.stop_demo()
            return

        kind, name = self.demo_playlist[self.demo_index]

        # Startup animations finish naturally.
        if kind == "startup":

            effect = self.effect_manager.current_effect

            if effect is None:
                self.advance_demo()
                return

            if effect.finished:
                self.advance_demo()

        # Idle and driving animations use a fixed duration.
        else:

            elapsed = time.ticks_diff(
                now,
                self.demo_started_ms
            )

            if elapsed >= self.demo_effect_duration_ms:
                self.advance_demo()
                
                
    def advance_demo(self):

        if not self.demo_active:
            return False

        total = len(self.demo_playlist)

        if total == 0:
            self.stop_demo()
            return False

        # Try each animation at most once.
        for attempt in range(total):

            self.demo_index = (
                self.demo_index + 1
            ) % total

            if self.play_demo_effect():
                return True

        print("No playable demo effects.")
        self.stop_demo()
        return False


