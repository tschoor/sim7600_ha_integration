"""Tests fuer Empfang und SMS-Liste, Szenarien aus der Spec sms-receiving."""

from datetime import timedelta
from unittest.mock import patch

import pytest
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import async_capture_events

from custom_components.sim7600 import receiver as receiver_module
from custom_components.sim7600 import store as store_module
from custom_components.sim7600.const import EVENT_SMS_RECEIVED
from custom_components.sim7600.modem import SIM7600Modem
from custom_components.sim7600.receiver import SmsReceiver, network_time
from custom_components.sim7600.store import SmsStore

from .fake_modem import FakeModem, deliver


@pytest.fixture
async def fake():
    modem = FakeModem()
    with modem.patch():
        yield modem


@pytest.fixture
def events(hass):
    return async_capture_events(hass, EVENT_SMS_RECEIVED)


@pytest.fixture
async def start(hass, fake):
    """Empfaenger wie nach einem HA-Start; der Speicher bleibt erhalten."""
    modems: list[SIM7600Modem] = []

    async def _start(active: bool = True, initialized: bool = True):
        modem = SIM7600Modem("p", 115200)
        modems.append(modem)
        store = SmsStore(hass, "entry")
        await store.async_load()
        if initialized:
            store.data["initialized"] = True
        receiver = SmsReceiver(hass, modem, store)
        receiver.active = active
        return receiver

    yield _start
    for modem in modems:
        await modem.disconnect()


def later(**delta):
    now = dt_util.utcnow() + timedelta(**delta)
    return patch.object(dt_util, "utcnow", return_value=now)


def test_network_time() -> None:
    assert network_time("26/12/29,10:15:30+04") == "2026-12-29T10:15:30+01:00"
    assert network_time("26/12/29,10:15:30-08") == "2026-12-29T10:15:30-02:00"
    assert network_time("kaputt") is None


async def test_report_once_after_start(hass, fake, events, start) -> None:
    """SMS waehrend des Starts wird danach gemeldet, spaeter nie erneut."""
    fake.add_sms(deliver("Alarm"))
    receiver = await start(active=False)
    await receiver.async_process()
    assert events == []
    receiver.active = True
    await receiver.async_process()
    await receiver.async_process()
    assert [e.data["message"] for e in events] == ["Alarm"]
    assert events[0].data["sender"] == "+4915112345678"
    assert events[0].data["timestamp"] == "26/12/10,12:00:00+08"
    assert not events[0].data["incomplete"]

    restarted = await start()
    await restarted.async_process()
    assert len(events) == 1
    assert restarted.store.last_received()["text"] == "Alarm"


async def test_crash_between_report_and_save(hass, fake, events, start) -> None:
    """Ohne gespeicherten Merker wird lieber erneut gemeldet."""
    fake.add_sms(deliver("Alarm"))
    receiver = await start()
    saves = 0
    original = receiver.store.async_save

    async def crash() -> None:
        nonlocal saves
        saves += 1
        if saves > 1:
            raise RuntimeError("crash")
        await original()

    with (
        patch.object(receiver.store, "async_save", crash),
        pytest.raises(RuntimeError),
    ):
        await receiver.async_process()
    await (await start()).async_process()
    assert len(events) == 2


async def test_read_error_is_retried(hass, fake, events, start) -> None:
    """Nach einem Lesefehler wird auch eine 'gelesene' SMS gemeldet."""
    fake.add_sms(deliver("Alarm"), read=True)
    receiver = await start()
    fake.overrides["AT+CMGL"] = "ERROR"
    await receiver.async_process()
    assert events == []
    fake.overrides.clear()
    await receiver.async_process()
    assert len(events) == 1


async def test_unreadable(hass, fake, events, start) -> None:
    fake.add_sms("zzzz")
    fake.add_sms(deliver("gut"))
    await (await start()).async_process()
    assert [(e.data["unreadable"], e.data["message"]) for e in events] == [
        (True, "[SMS nicht lesbar]"),
        (False, "gut"),
    ]


async def test_long_sms(hass, fake, events, start) -> None:
    fake.add_sms(deliver("Welt", concat=(5, 2, 2)))
    receiver = await start()
    await receiver.async_process()
    assert events == []
    fake.add_sms(deliver("Hallo ", concat=(5, 2, 1)))
    await receiver.async_process()
    await receiver.async_process()
    assert [e.data["message"] for e in events] == ["Hallo Welt"]


async def test_missing_and_late_part(hass, fake, events, start) -> None:
    """Die Stunde zaehlt ueber Neustarts; spaete Teile kommen einzeln."""
    fake.add_sms(deliver("eins", concat=(5, 2, 1)))
    await (await start()).async_process()
    with later(minutes=59):
        await (await start()).async_process()
    assert events == []
    with later(minutes=61):
        receiver = await start()
        await receiver.async_process()
        fake.add_sms(deliver("zwei", concat=(5, 2, 2)))
        await receiver.async_process()
    assert [(e.data["message"], e.data["incomplete"]) for e in events] == [
        ("eins", True),
        ("zwei", True),
    ]


async def test_enough_space_keeps_all(hass, fake, events, start) -> None:
    fake.total = 8
    for n in range(3):
        fake.add_sms(deliver(f"sms{n}"))
    receiver = await start()
    await receiver.async_process()
    assert len(fake.sms) == 3
    assert receiver.storage == (3, 8)


async def test_full_sim_deletes_oldest_reported(hass, fake, events, start) -> None:
    fake.total = 8
    for n in (2, 0, 1, 3, 4):  # Index-Reihenfolge ist nicht die Zeitreihenfolge
        fake.add_sms(deliver(f"sms{n}", stamp=f"622101210{n}0080"))
    receiver = await start()
    await receiver.async_process()
    assert receiver.storage == (3, 8)
    left = sorted(pdu for _, pdu in fake.sms.values())
    assert left == sorted(
        deliver(f"sms{n}", stamp=f"622101210{n}0080") for n in (2, 3, 4)
    )
    # Geloeschtes bleibt in der Liste und wird nicht erneut gemeldet
    await receiver.async_process()
    assert len(receiver.store.messages) == 5
    assert len(events) == 5


async def test_full_sim_keeps_unreported(hass, fake, events, start) -> None:
    fake.total = 5
    for n in range(5):
        fake.add_sms(deliver(f"sms{n}"))
    receiver = await start(active=False)
    await receiver.async_process()
    assert len(fake.sms) == 5


async def test_expired_entry_stays_quiet_and_deletable(
    hass, fake, events, start
) -> None:
    fake.add_sms(deliver("alt"))
    await (await start()).async_process()
    with later(days=91):
        receiver = await start()
        await receiver.async_process()
        assert receiver.store.messages == []
        fake.total = 5
        await receiver.async_process()
    assert len(events) == 1
    assert fake.sms == {}


async def test_history_limit(hass, fake, events, start) -> None:
    receiver = await start()
    with patch.object(store_module, "MAX_HISTORY_ENTRIES", 3):
        for n in range(5):
            fake.add_sms(deliver(f"sms{n}"))
        await receiver.async_process()
    assert [m["text"] for m in receiver.store.messages] == ["sms2", "sms3", "sms4"]


async def test_first_run(hass, fake, events, start) -> None:
    """Upgrade: gelesene sind Bestand, ungelesene werden gemeldet."""
    fake.add_sms(deliver("alt"), read=True)
    fake.add_sms(deliver("teil", concat=(1, 2, 1)), read=True)
    fake.add_sms(deliver("neu"))
    receiver = await start(initialized=False)
    await receiver.async_process()
    assert [e.data["message"] for e in events] == ["neu"]
    assert {m["text"]: m["status"] for m in receiver.store.messages} == {
        "alt": "bestand",
        "teil": "bestand",
        "neu": "gemeldet",
    }
    await (await start(initialized=False)).async_process()
    assert len(events) == 1


async def test_first_run_aborted(hass, fake, events, start) -> None:
    """Bricht das zweite Auflisten ab, geht die ungelesene nicht verloren."""
    fake.add_sms(deliver("neu"))
    receiver = await start(initialized=False)
    fake.overrides["AT+CMGL=4"] = "ERROR"
    await receiver.async_process()
    assert events == []
    fake.overrides.clear()
    await (await start(initialized=False)).async_process()
    assert [e.data["message"] for e in events] == ["neu"]


def test_hash_ignores_case() -> None:
    assert receiver_module._hash("ab") == receiver_module._hash("AB")


async def test_empty_list_after_reset_is_ignored(hass, fake, events, start) -> None:
    """Passen Liste und Belegung nicht zusammen, bleiben die Merker."""
    fake.add_sms(deliver("einmal"))
    receiver = await start()
    await receiver.async_process()
    fake.overrides["AT+CMGL"] = "OK"
    await receiver.async_process()
    fake.overrides.clear()
    await receiver.async_process()
    assert len(events) == 1
