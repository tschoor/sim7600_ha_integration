"""Tests fuer das Senden, Szenarien aus der Spec sms-sending."""

import asyncio
from datetime import timedelta
from unittest.mock import patch

import pytest
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.util import dt as dt_util

from custom_components.sim7600 import const
from custom_components.sim7600.modem import SIM7600Modem
from custom_components.sim7600.sender import SmsSender
from custom_components.sim7600.store import SmsStore

from .fake_modem import FakeModem


@pytest.fixture
async def fake():
    modem = FakeModem()
    with modem.patch(), patch.object(const, "RETRY_PAUSE", 0):
        yield modem


@pytest.fixture
async def make(hass, fake):
    modems: list[SIM7600Modem] = []

    async def _make(**options):
        modem = SIM7600Modem("p", 115200)
        modems.append(modem)
        store = SmsStore(hass, "entry")
        await store.async_load()
        return SmsSender(modem, store, **options)

    yield _make
    for modem in modems:
        await modem.disconnect()


def last(sender):
    return sender.store.messages[-1]


async def test_sent(fake, make) -> None:
    sender = await make()
    await sender.async_send("+49 151-123.45", "Hallo")
    assert len(fake.sent) == 1
    assert (last(sender)["status"], last(sender)["number"]) == (
        "gesendet",
        "+4915112345",
    )
    assert sender.store.data["daily"]["parts"] == 1
    assert sender.store.data["last_error"] is None


@pytest.mark.parametrize(
    "number", ["112", "1 1 0", "9-1-1", "999", "(11)2", "1.1.2", "abc", "1\x1a"]
)
async def test_rejected_number(fake, make, number) -> None:
    sender = await make()
    with pytest.raises(ServiceValidationError):
        await sender.async_send(number, "x")
    assert fake.written == []
    assert last(sender)["status"] == "fehler"
    assert sender.store.data["last_error"]["result"] == "fehler"


async def test_block_off(fake, make) -> None:
    sender = await make(block_emergency=False)
    await sender.async_send("112", "x")
    assert len(fake.sent) == 1


async def test_too_long(fake, make) -> None:
    sender = await make()
    with pytest.raises(ServiceValidationError):
        await sender.async_send("+49123", "x" * 766)
    assert fake.sent == []


async def test_daily_limit(fake, make) -> None:
    sender = await make(daily_limit=2)
    await sender.async_send("+49123", "x")
    with pytest.raises(ServiceValidationError):
        await sender.async_send("+49123", "x" * 200)
    assert len(fake.sent) == 1
    # Zaehler uebersteht den Neustart
    restarted = await make(daily_limit=2)
    await restarted.async_send("+49123", "x")
    with pytest.raises(ServiceValidationError):
        await restarted.async_send("+49123", "x")
    tomorrow = dt_util.now() + timedelta(days=1)
    with patch.object(dt_util, "now", return_value=tomorrow):
        await restarted.async_send("+49123", "x")
    assert len(fake.sent) == 3


async def test_retry_before_handover(fake, make) -> None:
    sender = await make()
    fake.prompt_replies = ["ERROR", "ERROR"]
    await sender.async_send("+49123", "x")
    assert len(fake.sent) == 1


@pytest.mark.parametrize("attempts", [1, 3])
async def test_gives_up(fake, make, attempts) -> None:
    sender = await make(attempts=attempts)
    fake.prompt_replies = ["ERROR"] * 5
    with pytest.raises(HomeAssistantError):
        await sender.async_send("+49123", "x")
    assert len(fake.prompt_replies) == 5 - attempts
    assert last(sender)["status"] == "fehler"
    assert sender.store.data["daily"]["parts"] == 0


async def test_unknown_is_not_retried(fake, make) -> None:
    sender = await make()
    fake.send_replies = ["+CMS ERROR: 38"]
    with pytest.raises(HomeAssistantError, match="38"):
        await sender.async_send("+49123", "x")
    assert len(fake.sent) == 1
    assert last(sender)["status"] == "unbekannt"
    assert sender.store.data["daily"]["parts"] == 1
    error = dict(sender.store.data["last_error"])
    await sender.async_send("+49123", "x")
    assert sender.store.data["last_error"] == error


async def test_later_part_fails_before_handover(fake, make) -> None:
    sender = await make()
    original = sender.modem.send_pdu
    calls = 0

    async def second_fails(pdu, length, on_handover):
        nonlocal calls
        calls += 1
        if calls == 2:
            fake.prompt_replies = ["ERROR"]
        await original(pdu, length, on_handover)

    with (
        patch.object(sender.modem, "send_pdu", second_fails),
        pytest.raises(HomeAssistantError),
    ):
        await sender.async_send("+49123", "x" * 300)
    assert (calls, len(fake.sent)) == (2, 1)
    assert last(sender)["status"] == "unbekannt"
    assert sender.store.data["daily"]["parts"] == 1


@pytest.mark.parametrize(
    "stage,result", [("prompt", "fehler"), ("result", "unbekannt")]
)
async def test_cancelled(fake, make, stage, result) -> None:
    sender = await make()
    if stage == "prompt":
        fake.prompt_replies = [None]
    else:
        fake.send_replies = [None]
    task = asyncio.create_task(sender.async_send("+49123", "x"))
    await asyncio.sleep(0.05)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert last(sender)["status"] == result


async def test_parallel_calls_run_in_order(fake, make) -> None:
    sender = await make()
    await asyncio.gather(*(sender.async_send("+49123", str(n)) for n in range(3)))
    assert len(fake.sent) == 3
    assert [m["status"] for m in sender.store.messages] == ["gesendet"] * 3


async def test_recover_after_restart(fake, make) -> None:
    sender = await make()
    sender.store.add("out", "+49123", "x", dt_util.now().isoformat(), "offen")
    await sender.store.async_save()
    restarted = await make()
    await restarted.async_recover()
    assert last(restarted)["status"] == "unbekannt"
    assert restarted.store.data["last_error"]["reason"] == "restart"
