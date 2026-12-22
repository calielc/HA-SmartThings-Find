from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .entity import SmartThingsFindEntity
from .utils import parse_stf_date

# The connection check reports result code 1200 when the tag answered.
CONNECTION_OK = "1200"


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    """Set up SmartThings Find binary sensor entities."""
    data = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        ConnectedBinarySensor(data["coordinator"], device) for device in data["devices"]
    )


class ConnectedBinarySensor(SmartThingsFindEntity, BinarySensorEntity):
    """On when the tag answered the last connection check."""

    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator, device: dict) -> None:
        super().__init__(coordinator, device, "device_connected", "Connected")

    def _check_op(self) -> dict:
        for op in self.tag_data.get("ops", []):
            if op.get("oprnType") == "CHECK_CONNECTION":
                return op
        return {}

    @property
    def is_on(self) -> bool | None:
        op = self._check_op()
        if not op:
            return None
        return op.get("oprnResultCode") == CONNECTION_OK

    @property
    def extra_state_attributes(self) -> dict:
        """How the tag was reached. Samsung does not say which device relayed it."""
        check = self._check_op()
        used_op = self.tag_data.get("used_op") or {}
        used_loc = self.tag_data.get("used_loc") or {}
        enc = used_op.get("encLocation") or {}
        return {
            "checked_at": parse_stf_date(check["oprnDoneDate"]) if check.get("oprnDoneDate") else None,
            "status_code": check.get("oprnStsCd"),
            "result_code": check.get("oprnResultCode"),
            "location_operation": used_op.get("oprnType"),
            "location_type": used_op.get("locationType") or enc.get("locationType"),
            "location_recorded_at": used_loc.get("gps_date"),
        }
