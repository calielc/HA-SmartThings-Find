"""Shared base for the per-device diagnostic entities."""
from homeassistant.helpers.update_coordinator import CoordinatorEntity


class SmartThingsFindEntity(CoordinatorEntity):
    """A coordinator entity bound to one SmartThings Find device."""

    _attr_has_entity_name = False

    def __init__(self, coordinator, device: dict, key: str, label: str) -> None:
        super().__init__(coordinator)
        self.device_id = device["data"]["dvceID"]
        self._attr_unique_id = f"stf_{key}_{self.device_id}"
        self._attr_name = f"{device['data']['modelName']} {label}"
        self._attr_device_info = device["ha_dev_info"]

    @property
    def tag_data(self) -> dict:
        return self.coordinator.data.get(self.device_id) or {}

    @property
    def available(self) -> bool:
        return bool(self.tag_data.get("update_success"))
