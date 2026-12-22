from homeassistant.components.image import ImageEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from .const import DOMAIN


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    """Set up one picture entity per device that has an icon."""
    devices = hass.data[DOMAIN][entry.entry_id]["devices"]
    async_add_entities(
        DevicePicture(hass, device)
        for device in devices
        if device["data"].get("icons", {}).get("coloredIcon")
    )


class DevicePicture(ImageEntity):
    """The icon Samsung shows for the device, so it appears on the device page."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, hass: HomeAssistant, device: dict) -> None:
        super().__init__(hass)
        data = device["data"]
        self._attr_unique_id = f"stf_device_picture_{data['dvceID']}"
        self._attr_name = f"{data['modelName']} Picture"
        self._attr_device_info = device["ha_dev_info"]
        self._attr_image_url = data["icons"]["coloredIcon"]
        self._attr_image_last_updated = dt_util.utcnow()
