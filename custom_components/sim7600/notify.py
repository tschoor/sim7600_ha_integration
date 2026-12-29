"""Ein notify-Ziel je Empfaenger."""

from __future__ import annotations

from homeassistant.components.notify import NotifyEntity, NotifyEntityFeature
from homeassistant.config_entries import ConfigEntry, ConfigSubentry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import CONF_NUMBER, DOMAIN, SUBENTRY_RECIPIENT
from .sender import SmsSender


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Entities der Empfaenger anlegen."""
    for subentry in entry.subentries.values():
        if subentry.subentry_type == SUBENTRY_RECIPIENT:
            async_add_entities(
                [SIM7600Recipient(entry.runtime_data.sender, entry, subentry)],
                config_subentry_id=subentry.subentry_id,
            )


class SIM7600Recipient(NotifyEntity):
    """SMS an einen eingerichteten Empfaenger."""

    _attr_has_entity_name = True
    _attr_name = None
    _attr_icon = "mdi:message-arrow-right"
    _attr_supported_features = NotifyEntityFeature.TITLE

    def __init__(
        self, sender: SmsSender, entry: ConfigEntry, subentry: ConfigSubentry
    ) -> None:
        """An die Kennung des Untereintrags gebunden, nicht an den Namen."""
        self._sender = sender
        self._number: str = subentry.data[CONF_NUMBER]
        self._attr_unique_id = f"{entry.entry_id}_{subentry.subentry_id}"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, subentry.subentry_id)},
            "name": subentry.title,
        }

    async def async_send_message(self, message: str, title: str | None = None) -> None:
        """Text senden."""
        await self._sender.async_send(
            self._number, f"{title}: {message}" if title else message
        )
