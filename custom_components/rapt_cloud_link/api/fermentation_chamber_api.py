import logging
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from ..const import API_BASE_URL

_LOGGER = logging.getLogger(__name__)


class FermentationChamberAPI:
    def __init__(self, hass, token, entry):
        self.hass = hass
        self.token = token
        self.entry = entry

    def _build_headers(self):
        return {
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/json",
        }

    def _get_url(self, path: str) -> str:
        return f"{API_BASE_URL}{path}"

    async def get_fermentation_chambers(self):
        session = async_get_clientsession(self.hass)
        url = self._get_url("/FermentationChambers/GetFermentationChambers")
        async with session.get(url, headers=self._build_headers()) as resp:
            resp.raise_for_status()
            return await resp.json()

    async def set_target_temperature(self, device_id, temperature):
        session = async_get_clientsession(self.hass)
        url = self._get_url(
            f"/FermentationChambers/SetTargetTemperature?fermentationChamberId={device_id}&target={temperature}"
        )
        async with session.post(url, headers=self._build_headers()) as resp:
            if resp.status != 200:
                _LOGGER.error(
                    "Setting fermentation chamber %s target to %s failed: HTTP %s",
                    device_id, temperature, resp.status,
                )
                return False
            # The API answers 200 with a JSON boolean; "false" means it refused the change.
            body = (await resp.text()).strip().lower()
            if body == "false":
                _LOGGER.error("RAPT refused target %s for fermentation chamber %s", temperature, device_id)
                return False
            return True
