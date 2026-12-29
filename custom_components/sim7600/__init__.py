"""Die SIM7600 Integration."""

from datetime import timedelta
from typing import Any

import voluptuous as vol
from homeassistant.components import usb
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
    callback,
)
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.typing import ConfigType
from homeassistant.util import dt as dt_util

from .const import (
    CONF_BAUD_RATE,
    CONF_BLOCK_EMERGENCY,
    CONF_DAILY_LIMIT,
    CONF_DEBUG_MODE,
    CONF_DELETE_SMS,
    CONF_HISTORY_DAYS,
    CONF_SEND_ATTEMPTS,
    CONF_SERIAL_PORT,
    DEFAULT_BLOCK_EMERGENCY,
    DEFAULT_DAILY_LIMIT,
    DEFAULT_HISTORY_DAYS,
    DEFAULT_SEND_ATTEMPTS,
    DOMAIN,
)
from .coordinator import SIM7600DataUpdateCoordinator
from .modem import SIM7600Modem
from .receiver import SmsReceiver
from .sender import SmsSender
from .store import SmsStore

PLATFORMS: list[Platform] = [Platform.BINARY_SENSOR, Platform.NOTIFY, Platform.SENSOR]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

SERVICE_SEND_SMS = "send_sms"
SERVICE_GET_MESSAGES = "get_messages"
ATTR_NUMBER = "number"
ATTR_MESSAGE = "message"

SEND_SMS_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_NUMBER): cv.string,
        vol.Required(ATTR_MESSAGE): cv.string,
    }
)
GET_MESSAGES_SCHEMA = vol.Schema(
    {
        vol.Optional("direction"): vol.In(["in", "out"]),
        vol.Optional("since"): cv.datetime,
        vol.Optional("until"): cv.datetime,
    }
)


def _loaded_coordinator(hass: HomeAssistant) -> SIM7600DataUpdateCoordinator:
    entries = hass.config_entries.async_loaded_entries(DOMAIN)
    if not entries:
        raise ServiceValidationError("SIM7600 is not set up")
    return entries[0].runtime_data


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Registriert die Dienste einmalig."""

    async def handle_send_sms(call: ServiceCall) -> None:
        sender = _loaded_coordinator(hass).sender
        await sender.async_send(call.data[ATTR_NUMBER], call.data[ATTR_MESSAGE])

    async def handle_get_messages(call: ServiceCall) -> ServiceResponse:
        since, until = (
            dt_util.as_utc(call.data[key]) if key in call.data else None
            for key in ("since", "until")
        )
        store = _loaded_coordinator(hass).store
        return {"messages": store.query(call.data.get("direction"), since, until)}

    hass.services.async_register(
        DOMAIN, SERVICE_SEND_SMS, handle_send_sms, schema=SEND_SMS_SCHEMA
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_GET_MESSAGES,
        handle_get_messages,
        schema=GET_MESSAGES_SCHEMA,
        supports_response=SupportsResponse.ONLY,
    )
    return True


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Entfallene Option `delete_sms` entfernen.

    Nur die Nebenversion steigt, damit 0.3.0 den Eintrag noch laden kann.
    """
    if entry.version > 1:
        return False
    hass.config_entries.async_update_entry(
        entry,
        data={k: v for k, v in entry.data.items() if k != CONF_DELETE_SMS},
        options={k: v for k, v in entry.options.items() if k != CONF_DELETE_SMS},
        minor_version=2,
    )
    return True


async def _async_stable_port(hass: HomeAssistant, entry: ConfigEntry) -> str:
    """Portnummern aendern sich nach einem Modem-Reset, by-id-Pfade nicht."""
    port: str = entry.data[CONF_SERIAL_PORT]
    if not port.startswith("/dev/ttyUSB"):
        return port
    stable = await hass.async_add_executor_job(usb.get_serial_by_id, port)
    if stable != port:
        hass.config_entries.async_update_entry(
            entry, data={**entry.data, CONF_SERIAL_PORT: stable}
        )
    return stable


def _option(entry: ConfigEntry, key: str, default: Any) -> Any:
    return entry.options.get(key, entry.data.get(key, default))


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Setzt die Integration über die UI (Config Entry) auf."""
    port = await _async_stable_port(hass, entry)
    modem = SIM7600Modem(
        port,
        entry.data[CONF_BAUD_RATE],
        debug=_option(entry, CONF_DEBUG_MODE, False),
    )
    store = SmsStore(
        hass,
        entry.entry_id,
        _option(entry, CONF_HISTORY_DAYS, DEFAULT_HISTORY_DAYS),
    )
    await store.async_load()
    receiver = SmsReceiver(hass, modem, store)
    sender = SmsSender(
        modem,
        store,
        attempts=_option(entry, CONF_SEND_ATTEMPTS, DEFAULT_SEND_ATTEMPTS),
        daily_limit=_option(entry, CONF_DAILY_LIMIT, DEFAULT_DAILY_LIMIT),
        block_emergency=_option(entry, CONF_BLOCK_EMERGENCY, DEFAULT_BLOCK_EMERGENCY),
    )
    await sender.async_recover()
    coordinator = SIM7600DataUpdateCoordinator(
        hass, modem, entry, store=store, receiver=receiver, sender=sender
    )

    try:
        await coordinator.async_config_entry_first_refresh()
    except Exception:
        await modem.disconnect()
        raise

    @callback
    def handle_event(line: str) -> None:
        if line.startswith("+CMTI:"):
            coordinator.async_schedule_receive()

    modem.on_event = handle_event
    entry.runtime_data = coordinator

    # Der device_tracker ist durch den Positionssensor ersetzt
    registry = er.async_get(hass)
    if tracker := registry.async_get_entity_id(
        "device_tracker", DOMAIN, f"{entry.entry_id}_GPS"
    ):
        registry.async_remove(tracker)

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    async def start_receiving(_hass: HomeAssistant) -> None:
        # Vorher koennten noch keine Automationen zuhoeren
        receiver.active = True
        coordinator.async_schedule_receive()

    entry.async_on_unload(async_at_started(hass, start_receiving))

    if coordinator.sync_location:
        entry.async_on_unload(
            async_track_time_interval(
                hass,
                coordinator.async_refresh_gps,
                timedelta(seconds=coordinator.location_interval),
            )
        )
        entry.async_create_background_task(
            hass, coordinator.async_refresh_gps(), "sim7600_initial_gps"
        )

    # Reload-Listener: Optionen und Empfaenger uebernehmen
    entry.async_on_unload(entry.add_update_listener(_async_reload_entry))
    return True


async def _async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Lädt die Integration nach Änderungen neu."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    if unload_ok := await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        entry.runtime_data.receiver.active = False
        await entry.runtime_data.sender.async_wait_idle()
        await entry.runtime_data.modem.disconnect()
    return unload_ok


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """SMS-Texte und Rufnummern beim Entfernen loeschen."""
    await SmsStore(hass, entry.entry_id).async_remove()
