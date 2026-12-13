from .const import CONF_TEMPERATURE_UNIT, DEFAULT_TEMPERATURE_UNIT,DOMAIN
from .base import BaseRaptNumber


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

    def _is_fahrenheit(self):
        unit = self.coordinator.config_entry.data.get(CONF_TEMPERATURE_UNIT, DEFAULT_TEMPERATURE_UNIT)
        return unit == "F"

    @property
    def native_unit_of_measurement(self):
        return "°F" if self._is_fahrenheit() else "°C"

    @property
    def native_min_value(self):
        value = self._attr_native_min_value
        return round(value * 9 / 5 + 32, 1) if self._is_fahrenheit() else value

    @property
    def native_max_value(self):
        value = self._attr_native_max_value
        return round(value * 9 / 5 + 32, 1) if self._is_fahrenheit() else value

    @property
    def native_value(self):
        value = (self.coordinator.data or {}).get(self._device_id, {}).get("targetTemperature")
        if value is None:
            return None
        if self._is_fahrenheit():
            value = value * 9 / 5 + 32
        return round(value, 1)

    async def async_set_native_value(self, value: float):
        celsius = (float(value) - 32) * 5 / 9 if self._is_fahrenheit() else float(value)
        celsius = round(celsius, 2)
        success = await self.coordinator.api.set_target_temperature(self._device_id, celsius)
        if success and self._device_id in (self.coordinator.data or {}):
            self.coordinator.data[self._device_id]["targetTemperature"] = celsius
            self.async_write_ha_state()
        await self.coordinator.async_request_refresh()
