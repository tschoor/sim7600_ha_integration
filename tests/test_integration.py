"""Setup, Dienste, Entities, Upgrade und Entfernen mit simuliertem Modem."""

from unittest.mock import patch

import pytest
from homeassistant.config_entries import ConfigSubentryData
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_capture_events,
)

from custom_components.sim7600.const import DOMAIN, EVENT_SMS_RECEIVED
from custom_components.sim7600.sensor import fix_time
from custom_components.sim7600.store import SmsStore
from custom_components.sim7600.types import GpsData

from .fake_modem import FakeModem, deliver


@pytest.fixture
async def fake():
    modem = FakeModem()
    modem.overrides["AT+CGPSINFO"] = (
        "+CGPSINFO: 5231.450000,N,01324.550000,E,291226,101500.0,10.0,0.0,0.0\r\nOK"
    )
    with modem.patch():
        yield modem


def make_entry(hass, **kwargs) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        data=kwargs.pop("data", {"serial_port": "p", "baud_rate": 115200}),
        options={"sync_location": False, **kwargs.pop("options", {})},
        subentries_data=[
            ConfigSubentryData(
                data={"name": "Timo", "number": "+49123"},
                subentry_type="recipient",
                title="Timo",
                unique_id=None,
            )
        ],
        **kwargs,
    )
    entry.add_to_hass(hass)
    return entry


async def setup(hass, entry) -> None:
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)


async def test_entities_and_services(hass, fake) -> None:
    fake.add_sms(deliver("Hallo"))
    entry = make_entry(hass, minor_version=2)
    await setup(hass, entry)

    assert hass.states.get("binary_sensor.sim7600_modem_sms_ready").state == "on"
    assert hass.states.get("sensor.sim7600_modem_last_sms").state == "Hallo"
    storage = hass.states.get("sensor.sim7600_modem_sim_storage")
    assert (storage.state, storage.attributes["total"]) == ("1", 30)

    await hass.services.async_call(
        "notify",
        "send_message",
        {"entity_id": "notify.timo", "message": "Alarm", "title": "Bus"},
        blocking=True,
    )
    await hass.services.async_call(
        DOMAIN, "send_sms", {"number": "+49456", "message": "x"}, blocking=True
    )
    assert len(fake.sent) == 2
    history = hass.states.get("sensor.sim7600_modem_sms_history")
    assert history.state == "3"
    assert history.attributes["entries"][0]["number"] == "+49456"

    response = await hass.services.async_call(
        DOMAIN,
        "get_messages",
        {"direction": "out", "since": "2000-01-01 00:00:00"},
        blocking=True,
        return_response=True,
    )
    assert [m["text"] for m in response["messages"]] == ["x", "Bus: Alarm"]
    assert "hashes" not in response["messages"][0]

    position = hass.states.get("sensor.sim7600_modem_position")
    assert position.state == "2026-12-29T10:15:00+00:00"
    assert position.attributes["latitude"] == pytest.approx(52.524166, rel=1e-5)

    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_cmti_triggers_receive(hass, fake) -> None:
    events = async_capture_events(hass, EVENT_SMS_RECEIVED)
    entry = make_entry(hass, minor_version=2)
    await setup(hass, entry)
    fake.add_sms(deliver("sofort"))
    fake.emit('\r\n+CMTI: "SM",0\r\n')
    await hass.async_block_till_done()
    await hass.async_block_till_done(wait_background_tasks=True)
    assert [e.data["message"] for e in events] == ["sofort"]
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_not_ready_when_modem_fails(hass, fake) -> None:
    entry = make_entry(hass, minor_version=2)
    await setup(hass, entry)
    fake.overrides["AT+CSQ"] = None
    fake.unreachable = True
    fake.reset()
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get("binary_sensor.sim7600_modem_sms_ready").state == "off"
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_upgrade_from_030(hass, fake) -> None:
    """delete_sms und Tracker verschwinden, der Port wird stabil, nichts sonst."""
    entry = make_entry(
        hass,
        version=1,
        minor_version=1,
        data={"serial_port": "/dev/ttyUSB3", "baud_rate": 115200, "delete_sms": True},
        options={"delete_sms": True},
    )
    registry = er.async_get(hass)
    registry.async_get_or_create(
        "device_tracker", DOMAIN, f"{entry.entry_id}_GPS", config_entry=entry
    )
    fake.add_sms(deliver("alt"), read=True)
    with patch(
        "homeassistant.components.usb.get_serial_by_id",
        return_value="/dev/serial/by-id/usb-SimTech-if03-port0",
    ):
        await setup(hass, entry)

    assert (entry.version, entry.minor_version) == (1, 2)
    assert entry.data == {
        "serial_port": "/dev/serial/by-id/usb-SimTech-if03-port0",
        "baud_rate": 115200,
    }
    assert "delete_sms" not in entry.options
    assert not registry.async_get_entity_id(
        "device_tracker", DOMAIN, f"{entry.entry_id}_GPS"
    )
    assert len(fake.sms) == 1
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_remove_entry_deletes_history(hass, fake, hass_storage) -> None:
    fake.add_sms(deliver("privat"))
    entry = make_entry(hass, minor_version=2)
    await setup(hass, entry)
    key = f"{DOMAIN}.{entry.entry_id}"
    assert key in hass_storage
    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert key not in hass_storage
    store = SmsStore(hass, entry.entry_id)
    await store.async_load()
    assert store.messages == []


async def test_recipient_flow(hass, fake) -> None:
    entry = make_entry(hass, minor_version=2)
    await setup(hass, entry)

    async def add(name, number):
        flow = await hass.config_entries.subentries.async_init(
            (entry.entry_id, "recipient"), context={"source": "user"}
        )
        return await hass.config_entries.subentries.async_configure(
            flow["flow_id"], {"name": name, "number": number}
        )

    assert (await add("A", "abc"))["errors"] == {"number": "invalid_number"}
    assert (await add("A", "+49 123"))["errors"] == {"number": "number_in_use"}
    assert (await add(" ", "+49999"))["errors"] == {"name": "name_required"}
    assert (await add("Anna", "+49 999"))["type"] == "create_entry"
    await hass.async_block_till_done(wait_background_tasks=True)
    assert hass.states.get("notify.anna")

    subentry = next(s for s in entry.subentries.values() if s.title == "Anna")
    unique_id = er.async_get(hass).async_get("notify.anna").unique_id
    flow = await hass.config_entries.subentries.async_init(
        (entry.entry_id, "recipient"),
        context={"source": "reconfigure", "subentry_id": subentry.subentry_id},
    )
    result = await hass.config_entries.subentries.async_configure(
        flow["flow_id"], {"name": "Anna B", "number": "+49888"}
    )
    assert result["reason"] == "reconfigure_successful"
    await hass.async_block_till_done(wait_background_tasks=True)
    assert er.async_get(hass).async_get("notify.anna").unique_id == unique_id
    assert await hass.config_entries.async_unload(entry.entry_id)


@pytest.mark.parametrize(
    "date,time,expected",
    [("291226", "101500.0", "2026-12-29T10:15:00+00:00"), ("x", "y", None)],
)
def test_fix_time(date, time, expected) -> None:
    result = fix_time(GpsData(1, 2, 3, 4, date, time))
    assert (result and dt_util.as_utc(result).isoformat()) == expected
