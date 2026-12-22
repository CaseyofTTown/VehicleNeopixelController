"""MPU6050 motion manager for ESP32-S3 MicroPython.

Call update() frequently from the main loop; it samples at most every
SAMPLE_INTERVAL_MS. No asyncio task is required. Calibration assumes the
sensor is stationary during the first CALIBRATION_SAMPLES readings.
"""
import math
import struct
import time
from machine import Pin, I2C


class MotionManager:
    MPU_ADDR = 0x68
    SAMPLE_INTERVAL_MS = 40       # 25 Hz
    RETRY_INTERVAL_MS = 5000
    CALIBRATION_SAMPLES = 75      # about 3 seconds at 25 Hz
    MOVING_CONFIRM_MS = 500       # sustained activity before asserting motion
    MOTION_HOLD_MS = 12000        # hold moving after last meaningful activity
    # MPU6050 configured for +/-2 g and +/-250 degrees/second.
    ACCEL_SCALE = 16384.0
    GYRO_SCALE = 131.0
    # Floors for detection; adjust after measuring real truck vibration.
    ACCEL_ACTIVITY_G = 0.055
    GYRO_ACTIVITY_DPS = 2.5
    TURN_THRESHOLD_DPS = 7.5
    GRAVITY_FILTER_ALPHA = 0.02

    def __init__(self):
        self.connected = False
        self.i2c = None
        self.accel_x = self.accel_y = self.accel_z = 0
        self.gyro_x = self.gyro_y = self.gyro_z = 0
        self.pitch = self.roll = 0.0
        self.temperature = 0.0
        self.is_moving = False
        self.turning_left = self.turning_right = False
        self.calibrated = False
        self.activity_g = 0.0
        self.rotation_dps = 0.0
        self._last_sample_ms = None
        self._last_retry_ms = None
        self._activity_start_ms = None
        self._last_activity_ms = None
        self._gyro_bias = [0.0, 0.0, 0.0]
        self._gravity = [0.0, 0.0, 1.0]
        self._reference_gravity = [0.0, 0.0, 1.0]
        self._cal_count = 0
        self._cal_acc = [0.0, 0.0, 0.0]
        self._cal_gyro = [0.0, 0.0, 0.0]
        self._cal_gyro_noise = 0.0
        self._cal_acc_noise = 0.0
        self._previous_cal_acc = None
        self._accel_threshold = self.ACCEL_ACTIVITY_G
        self._gyro_threshold = self.GYRO_ACTIVITY_DPS

    def _reset_calibration(self):
        self.calibrated = False
        self._cal_count = 0
        self._cal_acc = [0.0, 0.0, 0.0]
        self._cal_gyro = [0.0, 0.0, 0.0]
        self._cal_gyro_noise = 0.0
        self._cal_acc_noise = 0.0
        self._previous_cal_acc = None
        self._activity_start_ms = None
        self._last_activity_ms = None
        self.is_moving = False
        self.turning_left = self.turning_right = False

    def initialize(self):
        now = time.ticks_ms()
        self._last_retry_ms = now
        try:
            if self.i2c is None:
                self.i2c = I2C(0, scl=Pin(9), sda=Pin(3), freq=400000)
            if self.MPU_ADDR not in self.i2c.scan():
                raise OSError('MPU6050 not found at 0x68')
            self.i2c.writeto_mem(self.MPU_ADDR, 0x6B, b'\x00')  # wake
            self.i2c.writeto_mem(self.MPU_ADDR, 0x1B, b'\x00')  # +/-250 dps
            self.i2c.writeto_mem(self.MPU_ADDR, 0x1C, b'\x00')  # +/-2 g
            self.i2c.writeto_mem(self.MPU_ADDR, 0x1A, b'\x03')  # DLPF ~44 Hz accel, 42 Hz gyro
            self.connected = True
            self._last_sample_ms = None
            self._reset_calibration()
            print('MPU6050 connected; keep stationary for calibration')
            return True
        except (OSError, ValueError) as exc:
            self.connected = False
            print('Motion initialization failed:', exc)
            return False

    def update(self):
        """Perform at most one sample when due; returns True if sampled.

        Hardware I2C access is synchronous and may block briefly.
        """
        now = time.ticks_ms()
        if not self.connected:
            if (self._last_retry_ms is None or
                    time.ticks_diff(now, self._last_retry_ms) >= self.RETRY_INTERVAL_MS):
                self.initialize()
            return False
        if (self._last_sample_ms is not None and
                time.ticks_diff(now, self._last_sample_ms) < self.SAMPLE_INTERVAL_MS):
            return False
        self._last_sample_ms = now
        try:
            raw = self.i2c.readfrom_mem(self.MPU_ADDR, 0x3B, 14)
            (self.accel_x, self.accel_y, self.accel_z, raw_temp,
             self.gyro_x, self.gyro_y, self.gyro_z) = struct.unpack('>hhhhhhh', raw)
            self.temperature = raw_temp / 340.0 + 36.53
            ax = self.accel_x / self.ACCEL_SCALE
            ay = self.accel_y / self.ACCEL_SCALE
            az = self.accel_z / self.ACCEL_SCALE
            gx = self.gyro_x / self.GYRO_SCALE
            gy = self.gyro_y / self.GYRO_SCALE
            gz = self.gyro_z / self.GYRO_SCALE
            if not self.calibrated:
                self._calibrate_sample(ax, ay, az, gx, gy, gz)
                return True
            self._process_sample(now, ax, ay, az, gx, gy, gz)
            return True
        except (OSError, ValueError) as exc:
            self.connected = False
            self.is_moving = False
            self.turning_left = self.turning_right = False
            self._reset_calibration()
            print('MPU6050 read failed:', exc)
            return False

    def _calibrate_sample(self, ax, ay, az, gx, gy, gz):
        acc = (ax, ay, az)
        gyro = (gx, gy, gz)
        for i in range(3):
            self._cal_acc[i] += acc[i]
            self._cal_gyro[i] += gyro[i]
        self._cal_gyro_noise += abs(gx) + abs(gy) + abs(gz)
        if self._previous_cal_acc is not None:
            p = self._previous_cal_acc
            self._cal_acc_noise += math.sqrt((ax-p[0])**2 + (ay-p[1])**2 + (az-p[2])**2)
        self._previous_cal_acc = acc
        self._cal_count += 1
        if self._cal_count < self.CALIBRATION_SAMPLES:
            return
        n = self._cal_count
        self._gravity = [v / n for v in self._cal_acc]
        self._reference_gravity = self._gravity[:]
        self._gyro_bias = [v / n for v in self._cal_gyro]
        # Conservative noise floors; these are starting values, not field calibration.
        avg_gyro = self._cal_gyro_noise / n
        avg_acc_change = self._cal_acc_noise / max(1, n-1)
        self._gyro_threshold = max(self.GYRO_ACTIVITY_DPS, avg_gyro * 3.0)
        self._accel_threshold = max(self.ACCEL_ACTIVITY_G, avg_acc_change * 4.0)
        self.calibrated = True
        print('MPU6050 calibration complete')

    def _process_sample(self, now, ax, ay, az, gx, gy, gz):
        gx -= self._gyro_bias[0]
        gy -= self._gyro_bias[1]
        gz -= self._gyro_bias[2]
        a = self.GRAVITY_FILTER_ALPHA
        gravity = self._gravity
        gravity[0] += a * (ax - gravity[0])
        gravity[1] += a * (ay - gravity[1])
        gravity[2] += a * (az - gravity[2])
        dx = ax - gravity[0]
        dy = ay - gravity[1]
        dz = az - gravity[2]
        self.activity_g = math.sqrt(dx*dx + dy*dy + dz*dz)
        self.rotation_dps = math.sqrt(gx*gx + gy*gy + gz*gz)
        # Relative tilt from the startup gravity baseline; useful for slosh effects.
        ref = self._reference_gravity
        self.pitch = math.degrees(math.atan2(gravity[1], math.sqrt(gravity[0]**2 + gravity[2]**2)) -
                                  math.atan2(ref[1], math.sqrt(ref[0]**2 + ref[2]**2)))
        self.roll = math.degrees(math.atan2(-gravity[0], gravity[2]) -
                                 math.atan2(-ref[0], ref[2]))
        # Axis-specific turning only makes sense once mounting orientation is known.
        self.turning_left = gz < -self.TURN_THRESHOLD_DPS
        self.turning_right = gz > self.TURN_THRESHOLD_DPS
        active = (self.activity_g >= self._accel_threshold or
                  self.rotation_dps >= self._gyro_threshold)
        if active:
            self._last_activity_ms = now
            if self._activity_start_ms is None:
                self._activity_start_ms = now
            if time.ticks_diff(now, self._activity_start_ms) >= self.MOVING_CONFIRM_MS:
                self.is_moving = True
        else:
            self._activity_start_ms = None
            if (self._last_activity_ms is not None and
                    time.ticks_diff(now, self._last_activity_ms) >= self.MOTION_HOLD_MS):
                self.is_moving = False

