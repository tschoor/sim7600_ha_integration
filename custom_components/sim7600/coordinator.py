"""DataUpdateCoordinator for SIM7600."""

from __future__ import annotations

import time
from datetime import datetime, timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util.location import distance

from .const import (
    CONF_GNSS_INTERVAL,
    CONF_LOCATION_INTERVAL,
    CONF_POLLING_INTERVAL,
    CONF_SYNC_LOCATION,
    DEFAULT_GNSS_INTERVAL,
    DEFAULT_LOCATION_INTERVAL,
    DEFAULT_POLLING_INTERVAL,
    DEFAULT_SYNC_LOCATION,
    DOMAIN,
    LOCATION_MIN_DISTANCE,
    LOGGER,
)
from .modem import SIM7600Modem
from .receiver import SmsReceiver
from .sender import SmsSender
from .store import SmsStore
from .types import GpsData


class SIM7600DataUpdateCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Class to manage fetching SIM7600 data.

    Eigensteuerungslogik:
    - Statische Daten (IMEI, Firmware, Hersteller, Modell) werden einmalig gecacht.
    - GPS wird separat mit gnss_interval abgefragt.
    - State-Persistenz: Letzte bekannte Werte bleiben bei None-Antworten erhalten.
    - UpdateFailed wird nur bei Verbindungsausfall (Exception) geworfen.
    - Der GPS-Zustand wird in jedem Zyklus geprueft.
    - Der SMS-Empfang laeuft in jedem Zyklus, die Logik liegt im Empfaenger.
    - sms_ready beruht nur auf Antworten des laufenden Zyklus.
    """

    data: dict[str, Any]

    def __init__(
        self,
        hass: HomeAssistant,
        modem: SIM7600Modem,
        entry: ConfigEntry,
        store: SmsStore | None = None,
        receiver: SmsReceiver | None = None,
        sender: SmsSender | None = None,
    ) -> None:
        """Initialize the coordinator."""
        # Polling-Interval: zuerst entry.options, dann entry.data, dann Standardwert
        self.polling_interval: int = entry.options.get(
            CONF_POLLING_INTERVAL
        ) or entry.data.get(CONF_POLLING_INTERVAL, DEFAULT_POLLING_INTERVAL)
        self.gnss_interval: int = entry.options.get(
            CONF_GNSS_INTERVAL
        ) or entry.data.get(CONF_GNSS_INTERVAL, DEFAULT_GNSS_INTERVAL)
        self.sync_location: bool = entry.options.get(
            CONF_SYNC_LOCATION,
            entry.data.get(CONF_SYNC_LOCATION, DEFAULT_SYNC_LOCATION),
        )
        self.location_interval: int = entry.options.get(
            CONF_LOCATION_INTERVAL
        ) or entry.data.get(CONF_LOCATION_INTERVAL, DEFAULT_LOCATION_INTERVAL)
        self._gps_refresh_running = False
        self.modem = modem
        # Nur Tests des Coordinators lassen diese weg
        self.store: SmsStore = store  # type: ignore[assignment]
        self.receiver: SmsReceiver = receiver  # type: ignore[assignment]
        self.sender: SmsSender = sender  # type: ignore[assignment]
        self._receive_pending = False
        super().__init__(
            hass,
            LOGGER,
            name=DOMAIN,
            config_entry=entry,
            update_interval=timedelta(seconds=self.polling_interval),
        )

        # Statische Daten — einmalig gecacht, bleiben bis Integration neu startet
        self.imei: str | None = None
        self.firmware: str | None = None
        self.manufacturer: str | None = None
        self.model: str | None = None

        # GPS-Steuerung
        self.gps_enabled: bool = False
        self.last_gnss_update: float = 0.0

        # Fehler-Tracking für Spec 6.5: WARNING nach >3 aufeinanderfolgenden Fehlern
        self._consecutive_failures: int = 0

        # State-Persistenz: letzte bekannte Werte (bleiben bei None-Antworten erhalten)
        self._cached_rssi: int | None = None
        self._cached_signal_dbm: float | None = None
        self._cached_operator: str | None = None
        self._cached_network_mode: str | None = None
        self._cached_system_mode: str | None = None
        self._cached_reg_status: int | None = None
        self._cached_gprs_reg_status: int | None = None
        self._cached_sim_status: str | None = None
        self._cached_gps: GpsData | None = None

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch data from SIM7600.

        Fehlerbehandlung:
        - Exception → UpdateFailed (HA markiert Entities unavailable).
        - None-Antwort einzelner AT-Befehle → kein Fehler, letzter Wert bleibt.
        """
        try:
            # Einstellungen setzen; ein Modem-Reset verwirft sie
            init_ok = await self.modem.initialize()

            # Statische Systeminfo — einmalig abrufen, danach permanent gecacht
            if self.imei is None:
                self.imei = await self.modem.get_imei()
            if self.firmware is None:
                self.firmware = await self.modem.get_firmware()
            if self.manufacturer is None:
                self.manufacturer = await self.modem.get_manufacturer()
            if self.model is None:
                self.model = await self.modem.get_model()

            # GPS-Zustand pruefen; nach einem Modem-Reset wieder einschalten
            self.gps_enabled = await self.modem.set_gps(True)

            # Dynamische Netzwerkdaten — State-Persistenz: neuer Wert überschreibt Cache
            new_rssi = await self.modem.get_signal_quality()
            if new_rssi is not None:
                self._cached_rssi = new_rssi
                self._cached_signal_dbm = -113 + (new_rssi * 2)

            new_operator = await self.modem.get_operator()
            if new_operator is not None:
                self._cached_operator = new_operator

            network_info = await self.modem.get_network_info()
            if network_info.get("mode") is not None:
                self._cached_network_mode = network_info["mode"]
            if network_info.get("system_mode") is not None:
                self._cached_system_mode = network_info["system_mode"]

            new_reg = await self.modem.get_registration_status()
            if new_reg is not None:
                self._cached_reg_status = new_reg

            new_gprs_reg = await self.modem.get_gprs_registration_status()
            if new_gprs_reg is not None:
                self._cached_gprs_reg_status = new_gprs_reg

            new_sim_status = await self.modem.get_sim_status()
            if new_sim_status is not None:
                self._cached_sim_status = new_sim_status

            if self.receiver is not None:
                await self.receiver.async_process()

            # GNSS — zeitgesteuert mit gnss_interval
            now = time.time()
            LOGGER.debug(
                "GPS condition check: enabled=%s, interval=%s, last_update=%s, now=%s",
                self.gps_enabled,
                self.gnss_interval,
                self.last_gnss_update,
                now,
            )
            # Bei aktivem Standortabgleich liest async_refresh_gps das GPS
            if (
                not self.sync_location
                and self.gps_enabled
                and now - self.last_gnss_update > self.gnss_interval
            ):
                new_gps = await self.modem.get_gps_info()
                if new_gps is not None:
                    self._cached_gps = new_gps
                    self.last_gnss_update = now

            self._consecutive_failures = 0
            return {
                "rssi": self._cached_rssi,
                "signal_dbm": self._cached_signal_dbm,
                "operator": self._cached_operator,
                "network_mode": self._cached_network_mode,
                "system_mode": self._cached_system_mode,
                "reg_status": self._cached_reg_status,
                "gprs_reg_status": self._cached_gprs_reg_status,
                "imei": self.imei,
                "firmware": self.firmware,
                "manufacturer": self.manufacturer,
                "model": self.model,
                "sim_status": self._cached_sim_status,
                "sms_ready": bool(init_ok)
                and new_sim_status == "READY"
                and new_reg in (1, 5),
                "gps": self._cached_gps,
            }
        except Exception as err:
            self._consecutive_failures += 1
            if self._consecutive_failures > 3:
                LOGGER.warning(
                    "SIM7600 unreachable for %d consecutive update cycles",
                    self._consecutive_failures,
                )
            raise UpdateFailed(f"Error communicating with SIM7600: {err}") from err

    @callback
    def async_schedule_receive(self) -> None:
        """Empfang ausser der Reihe; mehrere Meldungen werden zusammengefasst."""
        if self._receive_pending or self.receiver is None:
            return
        self._receive_pending = True
        assert self.config_entry is not None
        self.config_entry.async_create_background_task(
            self.hass, self._async_receive(), "sim7600_receive"
        )

    async def _async_receive(self) -> None:
        self._receive_pending = False
        assert self.receiver is not None
        await self.receiver.async_process()
        self.async_update_listeners()

    async def async_refresh_gps(self, _now: datetime | None = None) -> None:
        """Nur das GPS lesen und den HA-Standort nachfuehren."""
        if self._gps_refresh_running or self.data is None:
            return
        self._gps_refresh_running = True
        try:
            gps = await self.modem.get_gps_info()
            if gps is None:
                return
            self._cached_gps = gps
            self.data = {**self.data, "gps": gps}
            self.async_update_listeners()
            await self._async_set_home(gps)
        except (OSError, EOFError) as err:
            # Die Verfuegbarkeit meldet der regulaere Abruf
            LOGGER.debug("GPS refresh failed: %s", err)
        finally:
            self._gps_refresh_running = False

    async def _async_set_home(self, gps: GpsData) -> None:
        """HA-Standort setzen, wenn er sich spuerbar geaendert hat."""
        if gps.latitude == 0 and gps.longitude == 0:
            return
        moved = distance(
            self.hass.config.latitude,
            self.hass.config.longitude,
            gps.latitude,
            gps.longitude,
        )
        if moved is not None and moved <= LOCATION_MIN_DISTANCE:
            return
        await self.hass.config.async_update(
            latitude=gps.latitude,
            longitude=gps.longitude,
            elevation=round(gps.altitude),
        )
