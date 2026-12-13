import asyncio
import logging
from datetime import timedelta

from homeassistant.helpers.event import async_call_later
from homeassistant.util import dt as dt_util

from .api.fermentation_chamber_api import FermentationChamberAPI
from .const import CONF_TEMPERATURE_UNIT, DEFAULT_TEMPERATURE_UNIT,DOMAIN
from .base import BaseRaptNumber

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(hass, entry, async_add_entities):
    brewzilla_coordinator = hass.data[DOMAIN][entry.entry_id]["brewzilla_coordinator"]
    temperature_controller_coordinator = hass.data[DOMAIN][entry.entry_id]["temperature_controller_coordinator"]

    numbers = []

    # BrewZilla
    for device_id in brewzilla_coordinator.data:
        numbers.append(BrewZillaHeatUtilization(brewzilla_coordinator, device_id))
        numbers.append(BrewZillaPumpUtilization(brewzilla_coordinator, device_id))
        numbers.append(BrewZillaTargetTemperature(brewzilla_coordinator, device_id))

    # TemperatureController
    for device_id in temperature_controller_coordinator.data:
        numbers.append(TemperatureControllerTargetTemperature(temperature_controller_coordinator, device_id))

    # Fermentation Chamber
    fermentation_chamber_coordinator = hass.data[DOMAIN][entry.entry_id]["fermentation_chamber_coordinator"]
    for device_id in (fermentation_chamber_coordinator.data or {}):
        numbers.append(FermentationChamberTargetTemperature(fermentation_chamber_coordinator, device_id))

    # Add sensors if any
    if numbers:
        async_add_entities(numbers, update_before_add=True)


class BrewZillaHeatUtilization(BaseRaptNumber):
    def __init__(self, coordinator, device_id):
        super().__init__(
            coordinator, device_id,
            model="BrewZilla",
            name_suffix="Heat Utilization",
            unique_suffix="heat_utilization",
            unit="%",
            min_val=0,
            max_val=100,
            step=5
        )

    @property
    def native_value(self):
        return self.coordinator.data.get(self._device_id, {}).get("heatingUtilisation", 0)

    async def async_set_native_value(self, value: float):
        success = await self.coordinator.api.set_heating_utilization(self._device_id, int(value))
        if success and self._device_id in self.coordinator.data:
            self.coordinator.data[self._device_id]["heatingUtilisation"] = int(value)
            self.async_write_ha_state()


class BrewZillaPumpUtilization(BaseRaptNumber):
    def __init__(self, coordinator, device_id):
        super().__init__(
            coordinator, device_id,
            model="BrewZilla",
            name_suffix="Pump Utilization",
            unique_suffix="pump_utilization",
            unit="%",
            min_val=0,
            max_val=100,
            step=5
        )

    @property
    def native_value(self):
        return self.coordinator.data.get(self._device_id, {}).get("pumpUtilisation", 0)

    async def async_set_native_value(self, value: float):
        success = await self.coordinator.api.set_pump_utilization(self._device_id, int(value))
        if success and self._device_id in self.coordinator.data:
            self.coordinator.data[self._device_id]["pumpUtilisation"] = int(value)
            self.async_write_ha_state()


class BrewZillaTargetTemperature(BaseRaptNumber):
    def __init__(self, coordinator, device_id):
        super().__init__(
            coordinator, device_id,
            model="BrewZilla",
            name_suffix="Target Temperature",
            unique_suffix="target_temperature",
            unit="°C",
            min_val=0.0,
            max_val=110.0,
            step=0.1,
            mode="box"
        )

    @property
    def native_unit_of_measurement(self):
        unit = self.coordinator.config_entry.data.get(CONF_TEMPERATURE_UNIT, DEFAULT_TEMPERATURE_UNIT)
        return "°F" if unit == "F" else "°C"
    @property
    def native_value(self):
        unit = self.coordinator.config_entry.data.get(CONF_TEMPERATURE_UNIT, DEFAULT_TEMPERATURE_UNIT)
        value = self.coordinator.data.get(self._device_id, {}).get("targetTemperature", 20.0)

        if(unit == "F"):
            value = (value * 9/5) + 32
            
        return round(value, 1)

    async def async_set_native_value(self, value: float):
        success = await self.coordinator.api.set_target_temperature(self._device_id, float(value))
        if success and self._device_id in self.coordinator.data:
            self.coordinator.data[self._device_id]["targetTemperature"] = float(value)
            self.async_write_ha_state()


class TemperatureControllerTargetTemperature(BaseRaptNumber):
    def __init__(self, coordinator, device_id):
        super().__init__(
            coordinator, device_id,
            model="Temperature Controller",
            name_suffix="Target Temperature",
            unique_suffix="target_temperature",
            unit="°C",
            min_val=-20.0,
            max_val=120.0,
            step=0.1,
            mode="box"
        )

    @property
    def native_unit_of_measurement(self):
        unit = self.coordinator.config_entry.data.get(CONF_TEMPERATURE_UNIT, DEFAULT_TEMPERATURE_UNIT)
        return "°F" if unit == "F" else "°C"
    @property
    def native_value(self):
        unit = self.coordinator.config_entry.data.get(CONF_TEMPERATURE_UNIT, DEFAULT_TEMPERATURE_UNIT)
        value = self.coordinator.data.get(self._device_id, {}).get("targetTemperature", 20.0)

        if(unit == "F"):
            value = (value * 9/5) + 32

        return round(value, 1)

    async def async_set_native_value(self, value: float):
        success = await self.coordinator.api.set_target_temperature(self._device_id, float(value))
        if success and self._device_id in self.coordinator.data:
            self.coordinator.data[self._device_id]["targetTemperature"] = float(value)
            self.async_write_ha_state()


# The chamber only reports to RAPT every telemetryFrequency seconds (900 by default), and RAPT's
# targetTemperature changes when it does. Until then the requested value is shown as pending.
CHAMBER_SEND_DELAY = 2.0          # seconds of quiet before a change is sent, so +/- presses become one request
CHAMBER_MAX_SEND_ATTEMPTS = 4
CHAMBER_PENDING_TIMEOUT = timedelta(minutes=35)


class FermentationChamberTargetTemperature(BaseRaptNumber):
    """Fermentation Chamber target temperature (the API works in °C)."""

    def __init__(self, coordinator, device_id):
        device = (coordinator.data or {}).get(device_id, {})
        min_c = device.get("minTargetTemperature")
        max_c = device.get("maxTargetTemperature")
        # The API reports 0 / 0 when no limits are set, so only use them when they form a real range.
        if min_c is None or max_c is None or max_c <= min_c:
            min_c, max_c = -10.0, 40.0
        super().__init__(
            coordinator, device_id,
            model="Fermentation Chamber",
            name_suffix="Target Temperature",
            unique_suffix="target_temperature",
            unit="°C",
            min_val=float(min_c),
            max_val=float(max_c),
            step=0.1,
            mode="box"
        )
        self._pending = None          # requested target in °C, not yet reported back by the chamber
        self._pending_since = None
        self._send_unsub = None
        self._sending = False

    def _is_fahrenheit(self):
        unit = self.coordinator.config_entry.data.get(CONF_TEMPERATURE_UNIT, DEFAULT_TEMPERATURE_UNIT)
        return unit == "F"

    def _to_display(self, celsius):
        if celsius is None:
            return None
        return round(celsius * 9 / 5 + 32 if self._is_fahrenheit() else celsius, 1)

    def _reported(self):
        return (self.coordinator.data or {}).get(self._device_id, {}).get("targetTemperature")

    @property
    def native_unit_of_measurement(self):
        return "°F" if self._is_fahrenheit() else "°C"

    @property
    def native_min_value(self):
        return self._to_display(self._attr_native_min_value)

    @property
    def native_max_value(self):
        return self._to_display(self._attr_native_max_value)

    @property
    def native_value(self):
        return self._to_display(self._pending if self._pending is not None else self._reported())

    @property
    def extra_state_attributes(self):
        return {
            "reported_target": self._to_display(self._reported()),
            "pending": self._pending is not None,
        }

    def _handle_coordinator_update(self):
        if self._pending is not None and not self._sending and self._send_unsub is None:
            reported = self._reported()
            if reported is not None and abs(reported - self._pending) < 0.05:
                self._pending = None
            elif dt_util.utcnow() - self._pending_since > CHAMBER_PENDING_TIMEOUT:
                _LOGGER.warning(
                    "Fermentation chamber %s has not reported target %.1f °C after %s; showing the reported value again",
                    self._device_id, self._pending, CHAMBER_PENDING_TIMEOUT,
                )
                self._pending = None
        super()._handle_coordinator_update()

    async def async_set_native_value(self, value: float):
        celsius = (float(value) - 32) * 5 / 9 if self._is_fahrenheit() else float(value)
        self._pending = round(celsius, 2)
        self._pending_since = dt_util.utcnow()
        self.async_write_ha_state()
        # Restart the quiet period: only the last value of a run of presses is sent.
        if self._send_unsub:
            self._send_unsub()
        self._send_unsub = async_call_later(self.hass, CHAMBER_SEND_DELAY, self._async_send_pending)

    async def _async_send_pending(self, _now=None):
        self._send_unsub = None
        if self._pending is None or self._sending:
            return
        self._sending = True
        target = self._pending
        try:
            for attempt in range(1, CHAMBER_MAX_SEND_ATTEMPTS + 1):
                api = await self.coordinator._get_token_and_api(FermentationChamberAPI)
                ok, retry_after = await api.set_target_temperature(self._device_id, target)
                if ok:
                    _LOGGER.info("Fermentation chamber %s target set to %.2f °C; waiting for the chamber to report it", self._device_id, target)
                    return
                if retry_after is None or attempt == CHAMBER_MAX_SEND_ATTEMPTS:
                    break
                await asyncio.sleep(min(retry_after, 60) * attempt)
                if self._pending != target:
                    return  # a newer value was requested meanwhile; its own send takes over
            _LOGGER.error("Could not set fermentation chamber %s target to %.2f °C", self._device_id, target)
            if self._pending == target:
                self._pending = None
                self.async_write_ha_state()
        except Exception as err:  # network errors etc.
            _LOGGER.error("Setting fermentation chamber %s target failed: %s", self._device_id, err)
            if self._pending == target:
                self._pending = None
                self.async_write_ha_state()
        finally:
            self._sending = False
            # A value requested while this send was running is sent now.
            if self._pending is not None and self._pending != target and self._send_unsub is None:
                self._send_unsub = async_call_later(self.hass, CHAMBER_SEND_DELAY, self._async_send_pending)

    async def async_will_remove_from_hass(self):
        if self._send_unsub:
            self._send_unsub()
            self._send_unsub = None
        await super().async_will_remove_from_hass()
