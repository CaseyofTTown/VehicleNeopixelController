class TruckState:
    def __init__(self, settings_dict=None):  # <-- MODIFIED HERE TO ACCEPT SETTINGS DICT
        # If no settings are provided (e.g., testing without a config file),
        # we use a fallback dictionary of all default values to maintain functionality.
        if settings_dict is None:
            settings = {}
        else:
            settings = settings_dict  # Use the loaded settings as our source of truth

        # ------------------
        # System State
        # ------------------
        self.power_enabled = settings.get("power_enabled", True)
        self.current_mode = settings.get("current_mode", "parked")
        self.parked_preset = settings.get("parked_preset", "ghost_green")
        self.driving_preset = settings.get("driving_preset", "calm_red")

        # Startup / Demo
        self.startup_complete = False

        # ------------------
        # Active Effects
        # ------------------
        self.current_effect = ""
        self.current_effect_type = ""

        self.previous_mode = "parked"

        # ------------------
        # Lighting (Now pulled from settings)
        # ------------------
        self.master_brightness = settings.get("master_brightness", 1.0)  # Fallback added
        self.parked_brightness = settings.get("parked_brightness", 1.0)  # Fallback added
        self.driving_brightness = settings.get("driving_brightness", 0.35)  # Fallback added

        # ------------------
        # Motion State
        # ------------------
        self.vehicle_moving = settings.get("vehicle_moving", False)

        # MPU data often needs to be initialized to zero, as it's runtime specific
        self.pitch = settings.get("pitch", 0.0)
        self.roll = settings.get("roll", 0.0)
        self.turning_left = settings.get("turning_left", False)
        self.turning_right = settings.get("turning_right", False)

        # ------------------
        # Motion Timers (Using default values if not set in config)
        # ------------------
        # These timestamps are runtime-only. None means no active interval.
        # Never restore old ticks_ms() timestamps after a reboot.
        self.motion_start_ms = None
        self.motion_stop_ms = None
        self.driving_mode_delay_ms = settings.get("driving_mode_delay_ms", 15000)
        self.parked_mode_delay_ms = settings.get("parked_mode_delay_ms", 180000)

        # ------------------
        # Motion Features (Now pulled from settings)
        # ------------------
        self.motion_enabled = settings.get("motion_enabled", True)  # Fallback added
        self.water_effect_enabled = settings.get("water_effect_enabled", False)
        self.water_effect_strength = settings.get("water_effect_strength", 0.50)

        # ------------------
        # Feature Flags (Now pulled from settings)
        # ------------------
        self.boot_animation_enabled = settings.get("boot_animation_enabled", True)

        # ------------------
        # Raw MPU Data (These should always default to zero unless explicitly configured)
        # ------------------
        self.accel_x = settings.get("accel_x", 0)
        self.accel_y = settings.get("accel_y", 0)
        self.accel_z = settings.get("accel_z", 0)
        self.gyro_x = settings.get("gyro_x", 0)
        self.gyro_y = settings.get("gyro_y", 0)
        self.gyro_z = settings.get("gyro_z", 0)
        self.temperature = settings.get("temperature", 0.0)

        # ------------------
        # Connectivity (These are runtime flags and should default to False/Initial State)
        # ------------------
        self.bluetooth_connected = settings.get("bluetooth_connected", False)

        # ------------------
        # Runtime
        # ------------------
        self.uptime_ms = 0

        # ------------------
        # Diagnostics (Defaults to loaded setting or sensible default)
        # ------------------
        self.imu_connected = settings.get("imu_connected", False)
        self.debug_logging = settings.get("debug_logging", False)

