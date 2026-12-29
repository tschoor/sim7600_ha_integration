"""Tests fuer den Transport mit simuliertem Modem."""

import asyncio
import logging
from unittest.mock import patch

import pytest

from custom_components.sim7600.modem import (
    NotSentError,
    SIM7600Modem,
    UnknownResultError,
    redact,
)

from .fake_modem import FakeModem, deliver

_REAL_TIMEOUT = asyncio.timeout


@pytest.fixture
async def setup():
    fake = FakeModem()
    modem = SIM7600Modem("p", 115200)
    with fake.patch():
        yield fake, modem
    await modem.disconnect()


def short_timeouts():
    """Alle Zeitlimits des Transports stark verkuerzen."""
    return patch.object(asyncio, "timeout", lambda _: _REAL_TIMEOUT(0.05))


async def test_initializes_after_connect(setup) -> None:
    fake, modem = setup
    assert await modem.get_signal_quality() == 20
    assert fake.written[:3] == [
        "AT+CMGF=0\r\n",
        'AT+CPMS="SM","SM","SM"\r\n',
        "AT+CNMI=2,1,0,0,0\r\n",
    ]
    assert modem.init_ok
    fake.overrides["AT+CNMI"] = "ERROR"
    assert not await modem.initialize()


async def test_event_inside_response(setup) -> None:
    """Meldungen mitten in einer Antwort gehen an den Empfaenger."""
    fake, modem = setup
    events: list[str] = []
    modem.on_event = events.append
    fake.overrides["AT+CSQ"] = '+CMTI: "SM",3\r\nRING\r\n+CSQ: 20,99\r\nOK'
    assert await modem.send_command("AT+CSQ") == ["+CSQ: 20,99", "OK"]
    assert events == ['+CMTI: "SM",3', "RING"]


async def test_event_while_idle(setup) -> None:
    fake, modem = setup
    events: list[str] = []
    modem.on_event = events.append
    await modem.send_command("AT")
    fake.emit('\r\n+CMTI: "SM",1\r\n+CREG: 5\r\n')
    await asyncio.sleep(0.01)
    assert events == ['+CMTI: "SM",1', "+CREG: 5"]


@pytest.mark.parametrize("broken", ["eof", "silent"])
async def test_reopen_after_failure(setup, broken) -> None:
    """Dateiende und Zeitlimit verwerfen den Port; danach wird neu geoeffnet."""
    fake, modem = setup
    await modem.send_command("AT")
    fake.overrides["AT+CSQ"] = None
    if broken == "eof":
        task = asyncio.create_task(modem.send_command("AT+CSQ"))
        await asyncio.sleep(0.01)
        fake.reset()
        with pytest.raises(ConnectionError):
            await task
    else:
        with pytest.raises(TimeoutError):
            await modem.send_command("AT+CSQ", limit=0.05)
    fake.overrides.clear()
    assert await modem.get_signal_quality() == 20
    assert fake.opened == 2


async def test_reconnects_on_its_own(setup) -> None:
    fake, modem = setup
    modem.on_event = lambda _: None
    await modem.send_command("AT")
    fake.reset()
    await asyncio.sleep(1.1)
    assert fake.opened == 2
    assert modem.init_ok


async def test_closed_modem_stays_closed(setup) -> None:
    _, modem = setup
    await modem.disconnect()
    with pytest.raises(ConnectionError):
        await modem.send_command("AT")


async def test_send_pdu(setup) -> None:
    fake, modem = setup
    handed = []

    async def on_handover() -> None:
        handed.append(True)

    await modem.send_pdu("00AA", 1, on_handover)
    assert fake.sent == ["00AA"]
    assert handed == [True]


@pytest.mark.parametrize("prompt", ["ERROR", "+CMS ERROR: 38", None])
async def test_not_sent_without_prompt(setup, prompt) -> None:
    fake, modem = setup
    await modem.send_command("AT")
    fake.prompt_replies = [prompt]
    with short_timeouts(), pytest.raises(NotSentError):
        await modem.send_pdu("00AA", 1)
    assert fake.sent == []
    assert "\x1b" in fake.written


async def test_not_sent_without_port(setup) -> None:
    fake, modem = setup
    fake.unreachable = True
    with pytest.raises(NotSentError):
        await modem.send_pdu("00AA", 1)


@pytest.mark.parametrize("reply", ["+CMS ERROR: 500", "ERROR", None])
async def test_unknown_after_handover(setup, reply) -> None:
    fake, modem = setup
    await modem.send_command("AT")
    fake.send_replies = [reply]
    with short_timeouts(), pytest.raises(UnknownResultError):
        await modem.send_pdu("00AA", 1)
    assert fake.sent == ["00AA"]


async def test_list_sms(setup) -> None:
    fake, modem = setup
    pdu = deliver("Hallo")
    fake.add_sms(pdu)
    assert await modem.list_sms(0) == [(0, pdu)]
    assert await modem.list_sms(0) == []
    assert await modem.list_sms() == [(0, pdu)]
    assert await modem.get_sms_storage() == (1, 30)
    fake.overrides["AT+CMGL"] = "ERROR"
    with pytest.raises(OSError):
        await modem.list_sms()


async def test_debug_log_is_redacted(setup, caplog) -> None:
    fake, modem = setup
    modem.debug = True
    pdu = deliver("geheim")
    fake.add_sms(pdu)
    fake.overrides["AT+CGPSINFO"] = (
        "+CGPSINFO: 5231.450000,N,01324.550000,E,250321,023504.0,10.0,1.5,0.0\r\nOK"
    )
    with caplog.at_level(logging.DEBUG, logger="custom_components.sim7600"):
        await modem.list_sms()
        await modem.get_gps_info()
        await modem.send_pdu(pdu, 1)
    assert "AT+CMGL=4" in caplog.text
    assert pdu not in caplog.text
    assert "5231" not in caplog.text
    assert "52.5" not in caplog.text


def test_redact() -> None:
    assert redact(['+CLIP: "+49123",145', "OK"]) == ["+CLIP: <redacted>", "OK"]
