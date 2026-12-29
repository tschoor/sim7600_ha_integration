"""Config flow for SIM7600 4G & GPS Gateway integration."""

from __future__ import annotations

import os
import re
from typing import Any

import serial
import serial.tools.list_ports
import voluptuous as vol
from homeassistant.components import usb
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    ConfigSubentryFlow,
    OptionsFlow,
    SubentryFlowResult,
)
from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.service_info.usb import UsbServiceInfo

from .const import (
    CONF_BAUD_RATE,
    CONF_BLOCK_EMERGENCY,
    CONF_DAILY_LIMIT,
    CONF_DEBUG_MODE,
    CONF_GNSS_INTERVAL,
    CONF_HISTORY_DAYS,
    CONF_LOCATION_INTERVAL,
    CONF_NAME,
    CONF_NUMBER,
    CONF_POLLING_INTERVAL,
    CONF_SEND_ATTEMPTS,
    CONF_SERIAL_PORT,
    CONF_SYNC_LOCATION,
    DEFAULT_BAUD,
    DEFAULT_BLOCK_EMERGENCY,
    DEFAULT_DAILY_LIMIT,
    DEFAULT_GNSS_INTERVAL,
    DEFAULT_HISTORY_DAYS,
    DEFAULT_LOCATION_INTERVAL,
    DEFAULT_POLLING_INTERVAL,
    DEFAULT_SEND_ATTEMPTS,
    DEFAULT_SYNC_LOCATION,
    DOMAIN,
    LOGGER,
    SUBENTRY_RECIPIENT,
)

# USB-Netzmodus: Reihenfolge der seriellen Schnittstellen ist
# Diagnose, NMEA, AT (Waechter auf dem Host), AT/Modem, Audio
_RNDIS_PID = "9011"
_WATCHDOG_POSITION = 2
_AT_POSITION = 3


def _interface_number(port: Any) -> int:
    match = re.search(r":\d+\.(\d+)$", port.location or "")
    return int(match.group(1)) if match else 0


def _device_group(port: Any) -> str:
    return port.serial_number or (port.location or "").split(":")[0]


def _rndis_groups(ports: list[Any]) -> list[list[Any]]:
    """Serielle Ports je Modem im Netzmodus, nach Schnittstelle sortiert."""
    groups: dict[str, list[Any]] = {}
    for port in ports:
        if port.vid == 0x1E0E and port.pid == 0x9011:
            groups.setdefault(_device_group(port), []).append(port)
    return [sorted(group, key=_interface_number) for group in groups.values()]


def _options_schema(
    polling_interval: int = DEFAULT_POLLING_INTERVAL,
    gnss_interval: int = DEFAULT_GNSS_INTERVAL,
    debug_mode: bool = False,
    sync_location: bool = DEFAULT_SYNC_LOCATION,
    location_interval: int = DEFAULT_LOCATION_INTERVAL,
    send_attempts: int = DEFAULT_SEND_ATTEMPTS,
    daily_limit: int = DEFAULT_DAILY_LIMIT,
    history_days: int = DEFAULT_HISTORY_DAYS,
    block_emergency: bool = DEFAULT_BLOCK_EMERGENCY,
) -> vol.Schema:
    """Schema für wiederverwendbare Options-Felder."""
    return vol.Schema(
        {
            vol.Optional(CONF_POLLING_INTERVAL, default=polling_interval): vol.All(
                vol.Coerce(int), vol.Range(min=15)
            ),
            vol.Optional(CONF_GNSS_INTERVAL, default=gnss_interval): vol.All(
                vol.Coerce(int), vol.Range(min=15)
            ),
            vol.Optional(CONF_DEBUG_MODE, default=debug_mode): bool,
            vol.Optional(CONF_SYNC_LOCATION, default=sync_location): bool,
            vol.Optional(CONF_LOCATION_INTERVAL, default=location_interval): vol.All(
                vol.Coerce(int), vol.Range(min=15)
            ),
            vol.Optional(CONF_SEND_ATTEMPTS, default=send_attempts): vol.All(
                vol.Coerce(int), vol.Range(min=1, max=5)
            ),
            vol.Optional(CONF_DAILY_LIMIT, default=daily_limit): vol.All(
                vol.Coerce(int), vol.Range(min=1, max=500)
            ),
            vol.Optional(CONF_HISTORY_DAYS, default=history_days): vol.All(
                vol.Coerce(int), vol.Range(min=1, max=3650)
            ),
            vol.Optional(CONF_BLOCK_EMERGENCY, default=block_emergency): bool,
        }
    )


class Sim7600ConfigFlow(ConfigFlow, domain=DOMAIN):  # type: ignore[call-arg]
    """Handle a config flow for SIM7600 4G & GPS Gateway."""

    VERSION = 1
    MINOR_VERSION = 2

    def __init__(self) -> None:
        """Initialize the flow."""
        self._discovery_info: UsbServiceInfo | None = None

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> Sim7600OptionsFlow:
        """Return the options flow handler."""
        return Sim7600OptionsFlow()

    @classmethod
    @callback
    def async_get_supported_subentry_types(
        cls, config_entry: ConfigEntry
    ) -> dict[str, type[ConfigSubentryFlow]]:
        """Empfaenger werden als Untereintraege verwaltet."""
        return {SUBENTRY_RECIPIENT: RecipientSubentryFlow}

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            self._async_abort_entries_match(
                {CONF_SERIAL_PORT: user_input[CONF_SERIAL_PORT]}
            )
            try:
                await self._validate_input(user_input)
            except CannotConnect:
                errors["base"] = "cannot_connect"
            except Exception:  # pylint: disable=broad-except
                LOGGER.exception("Unexpected exception")
                errors["base"] = "unknown"
            else:
                return self.async_create_entry(
                    title=user_input[CONF_SERIAL_PORT], data=user_input
                )

        ports = await self.hass.async_add_executor_job(serial.tools.list_ports.comports)

        def _stable_paths() -> dict[str, str]:
            # by-id-Pfade ueberstehen eine neue Nummerierung nach Modem-Reset
            reserved = {
                group[_WATCHDOG_POSITION].device
                for group in _rndis_groups(ports)
                if len(group) > _WATCHDOG_POSITION
            }
            return {
                usb.get_serial_by_id(port.device): f"{port.device} ({port.description})"
                for port in ports
                if port.device not in reserved
            }

        list_of_ports = await self.hass.async_add_executor_job(_stable_paths)

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_SERIAL_PORT): vol.In(list_of_ports),
                    vol.Required(CONF_BAUD_RATE, default=DEFAULT_BAUD): vol.In(
                        [9600, 19200, 38400, 57600, 115200]
                    ),
                }
            ).extend(_options_schema().schema),
            errors=errors,
        )

    async def async_step_usb(self, discovery_info: UsbServiceInfo) -> ConfigFlowResult:
        """Handle USB discovery."""
        LOGGER.debug("USB discovery: %s", discovery_info)

        await self.async_set_unique_id(discovery_info.device)
        self._abort_if_unique_id_configured()
        if discovery_info.pid.upper() == _RNDIS_PID and (
            reason := await self._async_rndis_abort(discovery_info.device)
        ):
            return self.async_abort(reason=reason)

        self._discovery_info = discovery_info
        self.context["title_placeholders"] = {"port": discovery_info.device}
        return await self.async_step_discovery_confirm()

    async def _async_rndis_abort(self, device: str) -> str | None:
        """Im Netzmodus nur die AT-Schnittstelle anbieten, ohne Ports zu oeffnen."""
        ports = await self.hass.async_add_executor_job(serial.tools.list_ports.comports)
        configured = [e.data[CONF_SERIAL_PORT] for e in self._async_current_entries()]

        def _check() -> str | None:
            real = os.path.realpath(device)
            for group in _rndis_groups(ports):
                devices = [os.path.realpath(port.device) for port in group]
                if real not in devices:
                    continue
                if any(os.path.realpath(path) in devices for path in configured):
                    return "already_configured"
                if len(devices) > _AT_POSITION and devices[_AT_POSITION] == real:
                    return None
            return "not_at_port"

        return await self.hass.async_add_executor_job(_check)

    async def async_step_discovery_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Confirm discovery — zeigt vollständiges Konfigurationsformular."""
        if self._discovery_info is None:
            return self.async_abort(reason="unknown")

        if user_input is not None:
            return self.async_create_entry(
                title=self._discovery_info.device,
                data={
                    CONF_SERIAL_PORT: self._discovery_info.device,
                    CONF_BAUD_RATE: DEFAULT_BAUD,
                    **user_input,
                },
            )

        return self.async_show_form(
            step_id="discovery_confirm",
            data_schema=_options_schema(),
            description_placeholders={"port": self._discovery_info.device},
        )

    async def _validate_input(self, data: dict[str, Any]) -> None:
        """Validate the user input allows us to connect."""
        port = data[CONF_SERIAL_PORT]
        baud = data[CONF_BAUD_RATE]

        def _check_port() -> None:
            try:
                ser = serial.Serial(port, baud, timeout=2)
                try:
                    ser.write(b"AT\r\n")
                    answer = ser.read_until(b"OK\r\n")
                finally:
                    ser.close()
            except Exception as err:
                raise CannotConnect from err
            if b"OK" not in answer:
                raise CannotConnect

        await self.hass.async_add_executor_job(_check_port)


class Sim7600OptionsFlow(OptionsFlow):
    """Handle options for SIM7600 integration.

    Erlaubt die nachträgliche Änderung von polling_interval, gnss_interval
    und debug_mode ohne Neu-Konfiguration der seriellen Verbindung.
    """

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the options form."""
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        # Aktuelle Werte aus options (falls geändert) oder data (Ersteinrichtung)
        current_polling = self.config_entry.options.get(
            CONF_POLLING_INTERVAL,
            self.config_entry.data.get(CONF_POLLING_INTERVAL, DEFAULT_POLLING_INTERVAL),
        )
        current_gnss = self.config_entry.options.get(
            CONF_GNSS_INTERVAL,
            self.config_entry.data.get(CONF_GNSS_INTERVAL, DEFAULT_GNSS_INTERVAL),
        )
        current_debug = self.config_entry.options.get(
            CONF_DEBUG_MODE,
            self.config_entry.data.get(CONF_DEBUG_MODE, False),
        )

        current_sync = self.config_entry.options.get(
            CONF_SYNC_LOCATION,
            self.config_entry.data.get(CONF_SYNC_LOCATION, DEFAULT_SYNC_LOCATION),
        )
        current_location_interval = self.config_entry.options.get(
            CONF_LOCATION_INTERVAL,
            self.config_entry.data.get(
                CONF_LOCATION_INTERVAL, DEFAULT_LOCATION_INTERVAL
            ),
        )

        current_sms = {
            key: self.config_entry.options.get(
                key, self.config_entry.data.get(key, default)
            )
            for key, default in (
                (CONF_SEND_ATTEMPTS, DEFAULT_SEND_ATTEMPTS),
                (CONF_DAILY_LIMIT, DEFAULT_DAILY_LIMIT),
                (CONF_HISTORY_DAYS, DEFAULT_HISTORY_DAYS),
                (CONF_BLOCK_EMERGENCY, DEFAULT_BLOCK_EMERGENCY),
            )
        }

        return self.async_show_form(
            step_id="init",
            data_schema=_options_schema(
                polling_interval=current_polling,
                gnss_interval=current_gnss,
                debug_mode=current_debug,
                sync_location=current_sync,
                location_interval=current_location_interval,
                **current_sms,
            ),
        )


class RecipientSubentryFlow(ConfigSubentryFlow):
    """Empfaenger anlegen und aendern."""

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Neuer Empfaenger."""
        return await self._async_form("user", user_input)

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Bestehenden Empfaenger aendern."""
        return await self._async_form("reconfigure", user_input)

    async def _async_form(
        self, step_id: str, user_input: dict[str, Any] | None
    ) -> SubentryFlowResult:
        errors: dict[str, str] = {}
        current = self._get_reconfigure_subentry() if step_id == "reconfigure" else None
        if user_input is not None:
            number = re.sub(r"[ /().-]", "", user_input[CONF_NUMBER])
            data = {CONF_NAME: user_input[CONF_NAME].strip(), CONF_NUMBER: number}
            others = (
                sub
                for sub in self._get_entry().subentries.values()
                if current is None or sub.subentry_id != current.subentry_id
            )
            if not data[CONF_NAME]:
                errors[CONF_NAME] = "name_required"
            elif not re.fullmatch(r"\+?[0-9]{3,20}", number):
                errors[CONF_NUMBER] = "invalid_number"
            elif any(sub.data[CONF_NUMBER] == number for sub in others):
                errors[CONF_NUMBER] = "number_in_use"
            elif current is None:
                return self.async_create_entry(title=data[CONF_NAME], data=data)
            else:
                return self.async_update_and_abort(
                    self._get_entry(), current, title=data[CONF_NAME], data=data
                )

        schema = vol.Schema(
            {vol.Required(CONF_NAME): str, vol.Required(CONF_NUMBER): str}
        )
        suggested = user_input or (dict(current.data) if current else {})
        return self.async_show_form(
            step_id=step_id,
            data_schema=self.add_suggested_values_to_schema(schema, suggested),
            errors=errors,
        )


class CannotConnect(HomeAssistantError):
    """Error to indicate we cannot connect."""
