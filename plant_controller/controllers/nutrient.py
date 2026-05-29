from __future__ import annotations

import time
import logging

from plant_controller.hardware.relay_manager import RelayManager
from plant_controller.hardware.syringe_driver import SyringeDriver
from plant_controller.utils.datatypes import SystemState

from .base import BaseController

logger = logging.getLogger(__name__)


class NutrientController(BaseController):
    def __init__(self, relays: RelayManager, syringe: SyringeDriver, config: dict) -> None:
        super().__init__("nutrient", config)
        self.relays = relays
        self.syringe = syringe
        self.ec_min = config.get("ec_min", 1.6)
        self.ec_max = config.get("ec_max", 2.0)
        self.dose_ml = config.get("dose_ml", 1.0)
        self.flow_rate = config.get("flow_rate_ml_s", 1.0)  # ml per second for peristaltic pumps
        self.dilution_relay = config.get("dilution_relay", "water_pump")
        self._cooldown_until = 0.0

    def _select_channel(self, name: str) -> None:
        for relay in ("nutrient_a", "nutrient_b", "main_water", "mix_tank"):
            if relay in self.relays.names:
                self.relays.set_state(relay, relay == name)

    def _dose(self, channel: str, ml: float) -> None:
        # Check if the syringe is disabled (uses NullSyringe)
        from plant_controller.system_manager import NullSyringe
        if isinstance(self.syringe, NullSyringe):
            # Timed direct relay dosing (Peristaltic Dosing Pump)
            if channel in self.relays.names:
                run_time = ml / self.flow_rate
                logger.info(f"Nutrient: Dosing {ml}ml on peristaltic pump '{channel}' for {run_time:.2f}s")
                self.relays.set_state(channel, True)
                time.sleep(run_time)
                self.relays.set_state(channel, False)
            else:
                logger.warning(f"Nutrient: Peristaltic pump channel '{channel}' not found in relays.")
        else:
            # Legacy Syringe Dosing
            self._select_channel(channel)
            self.syringe.dispense_ml(ml, direction_up=False)
            self._select_channel("")

    def update(self, state: SystemState) -> None:
        if not self.enabled:
            # Safe state: turn off dosing and dilution pumps
            for relay in ("nutrient_a", "nutrient_b", self.dilution_relay):
                if relay in self.relays.names:
                    self.relays.set_state(relay, False)
            return
        now = time.time()
        if now < self._cooldown_until:
            return
        ec = state.reservoir.ec or state.reservoir.tds
        if ec is None:
            return
        if ec < self.ec_min:
            self._dose("nutrient_a", self.dose_ml)
            self._dose("nutrient_b", self.dose_ml)
            self._cooldown_until = now + self.config.get("cooldown_seconds", 300)
        elif ec > self.ec_max:
            # Dilute the reservoir with fresh water
            from plant_controller.system_manager import NullSyringe
            if isinstance(self.syringe, NullSyringe):
                if self.dilution_relay in self.relays.names:
                    run_time = self.dose_ml / self.flow_rate
                    logger.info(f"Nutrient EC high ({ec:.2f} > {self.ec_max:.2f}). Diluting with water on relay '{self.dilution_relay}' for {run_time:.2f}s")
                    self.relays.set_state(self.dilution_relay, True)
                    time.sleep(run_time)
                    self.relays.set_state(self.dilution_relay, False)
                else:
                    logger.warning(f"Nutrient EC high, but dilution_relay '{self.dilution_relay}' not found in relays.")
            else:
                # Legacy Syringe dilution
                self._select_channel("main_water")
                self.syringe.dispense_ml(self.dose_ml, direction_up=False)
                self._select_channel("")
            
            self._cooldown_until = now + self.config.get("cooldown_seconds", 300)
