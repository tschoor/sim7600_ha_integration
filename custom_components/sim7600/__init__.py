"""Die SIM7600 Integration."""

from datetime import timedelta

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.typing import ConfigType

from .const import CONF_BAUD_RATE, CONF_DEBUG_MODE, CONF_SERIAL_PORT, DOMAIN
from .coordinator import SIM7600DataUpdateCoordinator
from .modem import SIM7600Modem

PLATFORMS: list[Platform] = [Platform.SENSOR, Platform.DEVICE_TRACKER]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

SERVICE_SEND_SMS = "send_sms"
ATTR_NUMBER = "number"
ATTR_MESSAGE = "message"

SEND_SMS_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_NUMBER): cv.string,
        vol.Required(ATTR_MESSAGE): cv.string,
    }
)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Registriert den SMS-Dienst einmalig."""

    async def handle_send_sms(call: ServiceCall) -> None:
        entries = hass.config_entries.async_loaded_entries(DOMAIN)
        if not entries:
            raise ServiceValidationError("SIM7600 is not set up")
        modem = entries[0].runtime_data.modem
        try:
            sent = await modem.send_sms(call.data[ATTR_NUMBER], call.data[ATTR_MESSAGE])
        except ValueError as err:
            raise ServiceValidationError(str(err)) from err
        except (OSError, EOFError) as err:
            raise HomeAssistantError(f"Sending SMS failed: {err}") from err
        if not sent:
            raise HomeAssistantError("The modem rejected the SMS")

    hass.services.async_register(
        DOMAIN, SERVICE_SEND_SMS, handle_send_sms, schema=SEND_SMS_SCHEMA
    )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Setzt die Integration über die UI (Config Entry) auf."""
    # Debug-Modus: zuerst options, dann data
    debug = entry.options.get(CONF_DEBUG_MODE, entry.data.get(CONF_DEBUG_MODE, False))
    modem = SIM7600Modem(
        entry.data[CONF_SERIAL_PORT], entry.data[CONF_BAUD_RATE], debug=debug
    )
    coordinator = SIM7600DataUpdateCoordinator(hass, modem, entry)

    try:
        await coordinator.async_config_entry_first_refresh()
    except Exception:
        await modem.disconnect()
        raise

    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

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

    # Reload-Listener: Änderungen über den Options-Flow übernehmen
    entry.async_on_unload(entry.add_update_listener(_async_reload_entry))
    return True


async def _async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Lädt die Integration nach Options-Änderungen neu."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    if unload_ok := await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        await entry.runtime_data.modem.disconnect()
    return unload_ok
