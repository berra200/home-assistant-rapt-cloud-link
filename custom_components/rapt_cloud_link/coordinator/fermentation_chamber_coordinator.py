from .base_coordinator import BaseRaptCoordinator
from ..api.fermentation_chamber_api import FermentationChamberAPI
from homeassistant.helpers.update_coordinator import UpdateFailed


class FermentationChamberDataUpdateCoordinator(BaseRaptCoordinator):
    def __init__(self, hass, token_manager, update_interval, entry):
        super().__init__(hass, token_manager, update_interval, entry, name="Fermentation Chamber API")

    async def _async_update_data(self):
        try:
            api = await self._get_token_and_api(FermentationChamberAPI)
            devices = await api.get_fermentation_chambers()
            return {device["id"]: device for device in devices if "id" in device}
        except Exception as err:
            raise UpdateFailed(f"Failed to fetch Fermentation Chamber data: {err}") from err
