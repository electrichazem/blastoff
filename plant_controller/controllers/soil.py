from __future__ import annotations

import time
import logging

from plant_controller.hardware.relay_manager import RelayManager
from plant_controller.hardware.syringe_driver import SyringeDriver
from plant_controller.utils.datatypes import SystemState

from .base import BaseController

logger = logging.getLogger(__name__)


class SoilController(BaseController):
    def __init__(self, relays: RelayManager, syringe: SyringeDriver, config: dict) -> None:
        super().__init__("soil", config)
        self.relays = relays
        self.syringe = syringe
        self.moisture_min = config.get("moisture_min", 0.35)
        self.pulse_ml = config.get("pulse_ml", 0.5)
        self.pump_relay = config.get("pump_relay", "water_pump")
        self.flow_rate = config.get("flow_rate_ml_s", 1.5)  # ml per second for peristaltic pump
        self._next_check = 0.0

    def update(self, state: SystemState) -> None:
        if not self.enabled:
            if self.pump_relay in self.relays.names:
                self.relays.set_state(self.pump_relay, False)
            return
        now = time.time()
        if now < self._next_check:
            return
        soil_moisture = state.soil.moisture
        if soil_moisture is None or soil_moisture >= self.moisture_min:
            self._next_check = now + 10
            return

        # Check if the pump relay exists in our configured relays
        if self.pump_relay in self.relays.names:
            run_time = self.pulse_ml / self.flow_rate
            logger.info(f"Soil moisture low ({soil_moisture:.2f} < {self.moisture_min:.2f}). Watering {self.pulse_ml}ml on relay '{self.pump_relay}' for {run_time:.2f}s")
            self.relays.set_state(self.pump_relay, True)
            time.sleep(run_time)
            self.relays.set_state(self.pump_relay, False)
        else:
            # Fallback legacy syringe mechanism (in case config is not updated)
            logger.warning("Configured pump_relay not found. Falling back to legacy syringe dosing.")
            self.relays.set_state("plant_output", True)
            self.syringe.dispense_ml(self.pulse_ml, direction_up=False)
            self.relays.set_state("plant_output", False)

        self._next_check = now + self.config.get("settle_time_seconds", 60)
