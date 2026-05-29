from __future__ import annotations

import logging
from typing import Optional, Any

from .gpio import get_gpio

logger = logging.getLogger(__name__)


class PWMChannel:
    def __init__(
        self,
        pwm_pin: Optional[int] = None,
        dir_pin: Optional[int] = None,
        frequency: int = 1000,
        pca_channel: Optional[int] = None,
        pca9685: Optional[Any] = None,
    ) -> None:
        self.gpio = get_gpio()
        self.pwm_pin = pwm_pin
        self.dir_pin = dir_pin
        self.frequency = frequency
        self.pca_channel = pca_channel
        self.pca9685 = pca9685

        # Initialize Peltier Direction pin (must be standard Pi GPIO output)
        if self.dir_pin is not None:
            self.gpio.setup(self.dir_pin, self.gpio.OUT)
            logger.info(f"Initialized Peltier direction pin on BCM pin {self.dir_pin}")

        # Check if using PCA9685 PWM output or direct GPIO
        if self.pca9685 is not None and self.pca_channel is not None:
            self._pwm = None
            logger.info(f"Initialized PCA9685 Peltier PWM output on channel {self.pca_channel}")
        elif self.pwm_pin is not None:
            self.gpio.setup(self.pwm_pin, self.gpio.OUT)
            self._pwm = self.gpio.PWM(self.pwm_pin, self.frequency)
            self._pwm.start(0.0)
            logger.info(f"Initialized direct GPIO Peltier PWM on BCM pin {self.pwm_pin}")
        else:
            raise ValueError("Must specify either 'pwm_pin' or 'pca_channel' with a 'pca9685' instance.")

    def set_output(self, duty_cycle: float, forward: bool = True) -> None:
        duty_cycle = max(0.0, min(100.0, duty_cycle))
        if self.dir_pin is not None:
            self.gpio.output(self.dir_pin, bool(forward))

        if self.pca9685 is not None and self.pca_channel is not None:
            # PCA9685 duty cycle is 16-bit (0 to 65535)
            val_16bit = int((duty_cycle / 100.0) * 65535)
            try:
                self.pca9685.channels[self.pca_channel].duty_cycle = val_16bit
            except Exception as e:
                logger.error(f"Failed to set PCA9685 channel {self.pca_channel} duty cycle: {e}")
        elif self._pwm is not None:
            self._pwm.ChangeDutyCycle(duty_cycle)

    def stop(self) -> None:
        if self.pca9685 is not None and self.pca_channel is not None:
            try:
                self.pca9685.channels[self.pca_channel].duty_cycle = 0
            except Exception as e:
                logger.error(f"Failed to stop PCA9685 channel {self.pca_channel}: {e}")
        elif self._pwm is not None:
            self._pwm.stop()
        if self.dir_pin is not None:
            self.gpio.output(self.dir_pin, False)
        logger.info(f"Stopped Peltier PWM outputs (dir_pin={self.dir_pin}, pca_channel={self.pca_channel})")
