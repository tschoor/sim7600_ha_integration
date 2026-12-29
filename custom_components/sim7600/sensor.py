"""Support for SIM7600 sensors."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
    UnitOfLength,
    UnitOfSpeed,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import SIM7600DataUpdateCoordinator
from .types import GpsData


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up SIM7600 sensors based on a config entry."""
    coordinator = entry.runtime_data

    async_add_entities(
        [
            SIM7600SignalSensor(coordinator, entry),
            SIM7600OperatorSensor(coordinator, entry),
            SIM7600NetworkModeSensor(coordinator, entry),
            SIM7600SystemModeSensor(coordinator, entry),
            SIM7600IMEISensor(coordinator, entry),
            SIM7600FirmwareSensor(coordinator, entry),
            SIM7600SIMStatusSensor(coordinator, entry),
            SIM7600LastSMSSensor(coordinator, entry),
            SIM7600SpeedSensor(coordinator, entry),
            SIM7600AltitudeSensor(coordinator, entry),
            SIM7600DateSensor(coordinator, entry),
            SIM7600TimeSensor(coordinator, entry),
            SIM7600PositionSensor(coordinator, entry),
            SIM7600LastSendErrorSensor(coordinator, entry),
            SIM7600SIMStorageSensor(coordinator, entry),
            SIM7600SMSHistorySensor(coordinator, entry),
        ]
    )


class SIM7600SensorBase(CoordinatorEntity[SIM7600DataUpdateCoordinator], SensorEntity):
    """Base class for SIM7600 sensors."""

    def __init__(
        self, coordinator: SIM7600DataUpdateCoordinator, entry: ConfigEntry
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_{self.__class__.__name__}"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": "SIM7600 Modem",
            "manufacturer": "SimTech",
            "model": "SIM7600 Series",
        }


class SIM7600SignalSensor(SIM7600SensorBase):
    """Representation of a SIM7600 signal strength sensor."""

    _attr_name = "Signal Strength"
    _attr_device_class = SensorDeviceClass.SIGNAL_STRENGTH
    _attr_native_unit_of_measurement = SIGNAL_STRENGTH_DECIBELS_MILLIWATT
    _attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def native_value(self) -> float | None:
        """Return the state of the sensor."""
        return self.coordinator.data.get("signal_dbm")


class SIM7600OperatorSensor(SIM7600SensorBase):
    """Representation of a SIM7600 operator sensor."""

    _attr_name = "Operator"
    _attr_icon = "mdi:antenna"

    @property
    def native_value(self) -> str | None:
        """Return the state of the sensor."""
        return self.coordinator.data.get("operator")


class SIM7600NetworkModeSensor(SIM7600SensorBase):
    """Representation of a SIM7600 network mode sensor."""

    _attr_name = "Network Mode"
    _attr_icon = "mdi:cellular-4g"

    @property
    def native_value(self) -> str | None:
        """Return the state of the sensor."""
        return self.coordinator.data.get("network_mode")


class SIM7600SystemModeSensor(SIM7600SensorBase):
    """Representation of a SIM7600 system mode sensor."""

    _attr_name = "System Mode"
    _attr_icon = "mdi:cog"

    @property
    def native_value(self) -> str | None:
        """Return the state of the sensor."""
        return self.coordinator.data.get("system_mode")


class SIM7600IMEISensor(SIM7600SensorBase):
    """Representation of a SIM7600 IMEI sensor."""

    _attr_name = "IMEI"
    _attr_icon = "mdi:barcode"
    _attr_entity_category: EntityCategory = EntityCategory.DIAGNOSTIC

    @property
    def native_value(self) -> str | None:
        """Return the state of the sensor."""
        return self.coordinator.data.get("imei")


class SIM7600FirmwareSensor(SIM7600SensorBase):
    """Representation of a SIM7600 firmware sensor."""

    _attr_name = "Firmware Version"
    _attr_icon = "mdi:software-control-major-weight"
    _attr_entity_category: EntityCategory = EntityCategory.DIAGNOSTIC

    @property
    def native_value(self) -> str | None:
        """Return the state of the sensor."""
        return self.coordinator.data.get("firmware")


class SIM7600SIMStatusSensor(SIM7600SensorBase):
    """Representation of a SIM7600 SIM status sensor."""

    _attr_name = "SIM Status"
    _attr_icon = "mdi:sim"
    _attr_entity_category: EntityCategory = EntityCategory.DIAGNOSTIC

    @property
    def native_value(self) -> str | None:
        """Return the state of the sensor."""
        return self.coordinator.data.get("sim_status")


class SIM7600StoreSensor(SIM7600SensorBase):
    """Sensor, der auch bei Aenderungen der SMS-Liste neu schreibt."""

    async def async_added_to_hass(self) -> None:
        """Am Speicher anmelden."""
        await super().async_added_to_hass()
        self.async_on_remove(
            self.coordinator.store.async_add_listener(self._handle_store_update)
        )

    @callback
    def _handle_store_update(self) -> None:
        self.async_write_ha_state()

    @property
    def available(self) -> bool:
        """Die Liste bleibt auch ohne Modem lesbar."""
        return True


class SIM7600LastSMSSensor(SIM7600StoreSensor):
    """Representation of a SIM7600 last SMS sensor."""

    _attr_name = "Last SMS"
    _attr_icon = "mdi:message-text"

    @property
    def native_value(self) -> str | None:
        """Return the state of the sensor."""
        last = self.coordinator.store.last_received()
        return last["text"][:255] if last else None  # HA-Grenze fuer Zustaende

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return extra state attributes."""
        if last := self.coordinator.store.last_received():
            return {
                "message": last["text"],
                "sender": last["number"],
                "timestamp": last["timestamp"],
            }
        return {}


class SIM7600LastSendErrorSensor(SIM7600StoreSensor):
    """Letzter Auftrag mit Ergebnis fehler oder unbekannt."""

    _attr_name = "Last Send Error"
    _attr_icon = "mdi:message-alert"
    _attr_device_class = SensorDeviceClass.TIMESTAMP

    @property
    def native_value(self) -> datetime | None:
        """Zeitpunkt des Fehlers."""
        error = self.coordinator.store.data["last_error"]
        return datetime.fromisoformat(error["time"]) if error else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Ergebnis und Grund."""
        error = self.coordinator.store.data["last_error"]
        return {k: error[k] for k in ("result", "reason")} if error else {}


class SIM7600SIMStorageSensor(SIM7600StoreSensor):
    """Belegte Plaetze im SMS-Speicher der SIM."""

    _attr_name = "SIM Storage"
    _attr_icon = "mdi:sim-outline"

    @property
    def native_value(self) -> int | None:
        """Belegte Plaetze."""
        storage = self.coordinator.receiver.storage
        return storage[0] if storage else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Gesamte Plaetze."""
        storage = self.coordinator.receiver.storage
        return {"total": storage[1]} if storage else {}


class SIM7600SMSHistorySensor(SIM7600StoreSensor):
    """Anzahl der Eintraege in der SMS-Liste."""

    _attr_name = "SMS History"
    _attr_icon = "mdi:message-text-clock"
    _unrecorded_attributes = frozenset({"entries"})

    @property
    def native_value(self) -> int:
        """Anzahl."""
        return len(self.coordinator.store.messages)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Die fuenf neuesten Eintraege."""
        return {"entries": self.coordinator.store.query()[:5]}


def fix_time(gps: GpsData) -> datetime | None:
    """Zeit des Fixes aus ddmmyy und hhmmss.s (UTC)."""
    try:
        return datetime.strptime(gps.date + gps.time[:6], "%d%m%y%H%M%S").replace(
            tzinfo=UTC
        )
    except ValueError:
        return None


class SIM7600PositionSensor(SIM7600SensorBase):
    """Letzte GPS-Position ohne Anwesenheitsaussage."""

    _attr_name = "Position"
    _attr_icon = "mdi:crosshairs-gps"
    _attr_device_class = SensorDeviceClass.TIMESTAMP

    @property
    def native_value(self) -> datetime | None:
        """Zeit des letzten Fixes."""
        gps: GpsData | None = self.coordinator.data.get("gps")
        return fix_time(gps) if gps is not None else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Koordinaten, Hoehe, Geschwindigkeit."""
        gps: GpsData | None = self.coordinator.data.get("gps")
        if gps is None:
            return {}
        return {
            "latitude": gps.latitude,
            "longitude": gps.longitude,
            "altitude": gps.altitude,
            "speed": gps.speed,
        }


class SIM7600SpeedSensor(SIM7600SensorBase):
    """Representation of a SIM7600 speed sensor."""

    _attr_name = "Speed"
    _attr_device_class = SensorDeviceClass.SPEED
    _attr_native_unit_of_measurement = UnitOfSpeed.KILOMETERS_PER_HOUR
    _attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def native_value(self) -> float | None:
        """Return the state of the sensor."""
        gps: GpsData | None = self.coordinator.data.get("gps")
        return gps.speed if gps is not None else None


class SIM7600AltitudeSensor(SIM7600SensorBase):
    """Representation of a SIM7600 altitude sensor."""

    _attr_name = "Altitude"
    _attr_device_class = SensorDeviceClass.DISTANCE
    _attr_native_unit_of_measurement = UnitOfLength.METERS
    _attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def native_value(self) -> float | None:
        """Return the state of the sensor."""
        gps: GpsData | None = self.coordinator.data.get("gps")
        return gps.altitude if gps is not None else None


class SIM7600DateSensor(SIM7600SensorBase):
    """Representation of a SIM7600 GNSS date sensor."""

    _attr_name = "GNSS Date"

    @property
    def native_value(self) -> str | None:
        """Return the state of the sensor."""
        gps: GpsData | None = self.coordinator.data.get("gps")
        return gps.date if gps is not None else None


class SIM7600TimeSensor(SIM7600SensorBase):
    """Representation of a SIM7600 GNSS time sensor."""

    _attr_name = "GNSS Time"

    @property
    def native_value(self) -> str | None:
        """Return the state of the sensor."""
        gps: GpsData | None = self.coordinator.data.get("gps")
        return gps.time if gps is not None else None
