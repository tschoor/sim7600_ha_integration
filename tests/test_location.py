"""Tests fuer den Abgleich des HA-Standorts mit dem GPS."""

from datetime import timedelta
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.sim7600.const import DOMAIN
from custom_components.sim7600.coordinator import SIM7600DataUpdateCoordinator
from custom_components.sim7600.types import GpsData

HOME = (52.0, 9.0)


def fix(latitude: float = HOME[0], longitude: float = HOME[1]) -> GpsData:
    """GPS-Fix an der angegebenen Stelle."""
    return GpsData(latitude, longitude, 123.6, 0.0, "010101", "120000.0")


@pytest.fixture
async def coordinator(hass) -> SIM7600DataUpdateCoordinator:
    """Coordinator mit Modem-Mock und bekanntem HA-Standort."""
    await hass.config.async_update(latitude=HOME[0], longitude=HOME[1], elevation=0)
    entry = MagicMock()
    entry.data = {}
    entry.options = {}
    result = SIM7600DataUpdateCoordinator(hass, AsyncMock(), entry)
    result.data = {"gps": None}
    return result


async def test_moves_home(hass, coordinator) -> None:
    """Mehr als 50 m: Standort und Hoehe werden gesetzt."""
    coordinator.modem.get_gps_info.return_value = fix(52.01)
    await coordinator.async_refresh_gps()
    assert hass.config.latitude == 52.01
    assert hass.config.elevation == 124
    assert coordinator.data["gps"].latitude == 52.01


async def test_ignores_jitter(hass, coordinator) -> None:
    """Unter 50 m bleibt der Standort, der Tracker bekommt den Fix trotzdem."""
    coordinator.modem.get_gps_info.return_value = fix(52.0001)
    await coordinator.async_refresh_gps()
    assert hass.config.latitude == HOME[0]
    assert coordinator.data["gps"].latitude == 52.0001


@pytest.mark.parametrize("answer", [None, fix(0.0, 0.0)])
async def test_no_usable_fix(hass, coordinator, answer) -> None:
    """Ohne brauchbaren Fix bleibt der Standort."""
    coordinator.modem.get_gps_info.return_value = answer
    await coordinator.async_refresh_gps()
    assert (hass.config.latitude, hass.config.longitude) == HOME


async def test_modem_error_is_swallowed(hass, coordinator) -> None:
    """Modemfehler brechen den Timer nicht ab."""
    coordinator.modem.get_gps_info.side_effect = TimeoutError
    await coordinator.async_refresh_gps()
    coordinator.modem.get_gps_info.side_effect = None
    coordinator.modem.get_gps_info.return_value = fix(52.01)
    await coordinator.async_refresh_gps()
    assert hass.config.latitude == 52.01


def mock_modem() -> AsyncMock:
    """Modem, das beim Setup plausible Werte liefert."""
    modem = AsyncMock()
    for name in ("imei", "firmware", "manufacturer", "model"):
        getattr(modem, f"get_{name}").return_value = "x"
    modem.get_signal_quality.return_value = 20
    modem.get_operator.return_value = "x"
    modem.get_network_info.return_value = {}
    modem.get_registration_status.return_value = 1
    modem.get_gprs_registration_status.return_value = 1
    modem.get_sim_status.return_value = "READY"
    modem.initialize.return_value = True
    modem.list_sms.return_value = []
    modem.get_sms_storage.return_value = (0, 30)
    modem.set_gps.return_value = True
    modem.get_gps_info.return_value = None
    return modem


@pytest.mark.parametrize("enabled,calls", [(True, 1), (False, 0)])
async def test_timer_follows_option(hass, enabled, calls) -> None:
    """Der Timer laeuft nur bei aktiver Option und endet mit dem Entladen."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={"serial_port": "p", "baud_rate": 115200},
        options={"sync_location": enabled, "polling_interval": 3600},
    )
    entry.add_to_hass(hass)
    modem = mock_modem()
    with patch("custom_components.sim7600.SIM7600Modem", return_value=modem):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done(wait_background_tasks=True)

        modem.get_gps_info.reset_mock()
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=31))
        await hass.async_block_till_done(wait_background_tasks=True)
        assert modem.get_gps_info.call_count == calls

        assert await hass.config_entries.async_unload(entry.entry_id)
        modem.get_gps_info.reset_mock()
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=90))
        await hass.async_block_till_done(wait_background_tasks=True)
        modem.get_gps_info.assert_not_called()
