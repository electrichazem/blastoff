from __future__ import annotations

import logging
from typing import Any, Optional

logger = logging.getLogger(__name__)

# Try to import I2C and PCA9685 libraries
try:
    import board
    import busio
    from adafruit_pca9685 import PCA9685
    HAS_PCA9685 = True
except ImportError:
    HAS_PCA9685 = False


class MockPCA9685Channel:
    """Mock class representing a single PCA9685 channel."""
    def __init__(self, channel_num: int) -> None:
        self.channel_num = channel_num
        self._duty_cycle = 0

    @property
    def duty_cycle(self) -> int:
        return self._duty_cycle

    @duty_cycle.setter
    def duty_cycle(self, value: int) -> None:
        self._duty_cycle = max(0, min(65535, int(value)))
        logger.debug(f"[MockPCA9685] Channel {self.channel_num} duty cycle set to {self._duty_cycle} (0x{self._duty_cycle:04X})")


class MockPCA9685:
    """Mock class representing the PCA9685 I2C board."""
    def __init__(self, address: int = 0x40, frequency: int = 50) -> None:
        self.address = address
        self.frequency = frequency
        self.channels = [MockPCA9685Channel(i) for i in range(16)]
        logger.info(f"[MockPCA9685] Initialized mock board at address 0x{address:02X} with frequency {frequency}Hz")

    def deinit(self) -> None:
        logger.info("[MockPCA9685] Deinitialized mock board")


def get_pca9685(address: int = 0x40, frequency: int = 50) -> Any:
    """
    Initialize and return the PCA9685 hardware instance.
    Falls back to a MockPCA9685 instance if libraries or hardware are missing.
    """
    if HAS_PCA9685:
        try:
            i2c = busio.I2C(board.SCL, board.SDA)
            pca = PCA9685(i2c, address=address)
            pca.frequency = frequency
            logger.info(f"Successfully initialized PCA9685 hardware at I2C address 0x{address:02X}")
            return pca
        except Exception as e:
            logger.warning(f"Failed to initialize PCA9685 hardware (address 0x{address:02X}): {e}. Using Mock driver.")
            return MockPCA9685(address, frequency)
    else:
        logger.info("PCA9685 libraries not available. Using Mock driver.")
        return MockPCA9685(address, frequency)
