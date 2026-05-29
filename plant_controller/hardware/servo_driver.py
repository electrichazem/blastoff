from __future__ import annotations

import logging
from typing import Dict, Any, Optional

from .gpio import get_gpio

logger = logging.getLogger(__name__)

try:
    from adafruit_motor import servo
    HAS_ADAFRUIT_SERVO = True
except ImportError:
    HAS_ADAFRUIT_SERVO = False


class ServoDriver:
    def __init__(self, servo_pins: Dict[str, Any], frequency: int = 50, pca9685: Optional[Any] = None) -> None:
        self.gpio = get_gpio()
        self.frequency = frequency
        self.pca9685 = pca9685
        self._pwm_channels: Dict[str, Any] = {}
        self._pca_servos: Dict[str, Any] = {}

        for name, pin_cfg in servo_pins.items():
            # Check if using PCA9685 configuration
            if self.pca9685 is not None and isinstance(pin_cfg, dict) and "pca_channel" in pin_cfg:
                ch = pin_cfg["pca_channel"]
                min_pulse = pin_cfg.get("min_pulse", 500)
                max_pulse = pin_cfg.get("max_pulse", 2500)
                if HAS_ADAFRUIT_SERVO:
                    try:
                        self._pca_servos[name] = servo.Servo(
                            self.pca9685.channels[ch],
                            min_pulse=min_pulse,
                            max_pulse=max_pulse
                        )
                        logger.info(f"Initialized PCA9685 Servo '{name}' on channel {ch}")
                    except Exception as e:
                        logger.error(f"Failed to initialize PCA9685 Servo '{name}' on channel {ch}: {e}")
                        self._pca_servos[name] = None
                else:
                    # Fallback to mock servo behavior
                    class MockServo:
                        def __init__(self, ch_num: int):
                            self.ch_num = ch_num
                            self._angle = 90.0

                        @property
                        def angle(self) -> float:
                            return self._angle

                        @angle.setter
                        def angle(self, val: float) -> None:
                            self._angle = val
                            logger.info(f"[MockServo] Channel {self.ch_num} angle set to {val}°")
                    self._pca_servos[name] = MockServo(ch)
                    logger.info(f"Initialized Mock PCA9685 Servo '{name}' on channel {ch}")
            else:
                # Direct BCM GPIO fallback
                pin = pin_cfg if not isinstance(pin_cfg, dict) else pin_cfg["pin"]
                self.gpio.setup(pin, self.gpio.OUT)
                pwm = self.gpio.PWM(pin, self.frequency)
                pwm.start(0.0)
                self._pwm_channels[name] = pwm
                logger.info(f"Initialized Direct GPIO Servo '{name}' on BCM pin {pin}")

    @staticmethod
    def _angle_to_duty(angle: float) -> float:
        angle = max(0.0, min(180.0, angle))
        duty = 2.5 + (angle / 180.0) * 10.0
        return duty

    def set_angle(self, name: str, angle: float) -> None:
        if name in self._pca_servos:
            if self._pca_servos[name] is not None:
                angle = max(0.0, min(180.0, angle))
                self._pca_servos[name].angle = angle
        elif name in self._pwm_channels:
            duty_cycle = self._angle_to_duty(angle)
            self._pwm_channels[name].ChangeDutyCycle(duty_cycle)
        else:
            raise KeyError(f"Unknown servo {name}")

    def stop_all(self) -> None:
        for pwm in self._pwm_channels.values():
            pwm.stop()
        if self.pca9685 is not None:
            # PCA9685 channels are kept at their last angle or de-energized if desired
            pass
