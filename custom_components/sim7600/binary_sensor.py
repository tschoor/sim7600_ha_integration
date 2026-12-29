"""Sendebereitschaft des SMS-Kanals."""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import SIM7600DataUpdateCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Anzeige anlegen."""
    async_add_entities([SIM7600SMSReadySensor(entry.runtime_data, entry)])


class SIM7600SMSReadySensor(
    CoordinatorEntity[SIM7600DataUpdateCoordinator], BinarySensorEntity
):
    """Modem antwortet, SIM bereit, im Mobilfunknetz angemeldet."""

    _attr_name = "SMS Ready"
    _attr_icon = "mdi:message-check"

    def __init__(
        self, coordinator: SIM7600DataUpdateCoordinator, entry: ConfigEntry
    ) -> None:
        """Am Modem-Geraet anhaengen."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_sms_ready"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": "SIM7600 Modem",
            "manufacturer": "SimTech",
            "model": "SIM7600 Series",
        }

    @property
    def available(self) -> bool:
        """Immer verfuegbar; ein Ausfall heisst 'aus'."""
        return True

    @property
    def is_on(self) -> bool:
        """Nur Werte aus dem letzten erfolgreichen Zyklus."""
        return self.coordinator.last_update_success and bool(
            self.coordinator.data.get("sms_ready")
        )
