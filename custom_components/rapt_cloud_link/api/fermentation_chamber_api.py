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
        """Ask RAPT to change the chamber's target.

        Returns (ok, retry_after): retry_after is the number of seconds to wait
        before trying again when RAPT is rate limiting (HTTP 429), otherwise None.
        """
        session = async_get_clientsession(self.hass)
        url = self._get_url(
            f"/FermentationChambers/SetTargetTemperature?fermentationChamberId={device_id}&target={temperature}"
        )
        async with session.post(url, headers=self._build_headers()) as resp:
            if resp.status == 429:
                try:
                    retry_after = float(resp.headers.get("Retry-After", ""))
                except ValueError:
                    retry_after = 15.0
                _LOGGER.warning(
                    "RAPT is rate limiting requests; will retry setting the chamber target in %.0f s", retry_after
                )
                return False, retry_after
            if resp.status != 200:
                _LOGGER.error(
                    "Setting fermentation chamber %s target to %s failed: HTTP %s",
                    device_id, temperature, resp.status,
                )
                return False, None
            # The API answers 200 with a JSON boolean; "false" means it refused the change.
            body = (await resp.text()).strip().lower()
            if body == "false":
                _LOGGER.error("RAPT refused target %s for fermentation chamber %s", temperature, device_id)
                return False, None
            return True, None
