"""Tests fuer serielles Protokoll und PDU-Kodierung ohne Hardware."""

import asyncio
from unittest.mock import patch

import pytest

from custom_components.sim7600.modem import SIM7600Modem
from custom_components.sim7600.pdu import decode_deliver, encode_submit

OK_CSQ = b"AT+CSQ\r\r\n+CSQ: 20,99\r\nOK\r\n"
DELIVER = "07911326040000F0040B911346610089F60000208062917314800CC8F71D14969741F977FD07"


class FakePort:
    """Antwortet auf jeden Schreibvorgang mit dem naechsten Skript-Eintrag."""

    def __init__(self, replies: list[bytes | None]) -> None:
        self.reader = asyncio.StreamReader()
        self.replies = replies
        self.written: list[bytes] = []
        self.closed = False

    def write(self, data: bytes) -> None:
        self.written.append(data)
        reply = self.replies.pop(0) if self.replies else None
        if reply == b"":
            self.reader.feed_eof()
        elif reply is not None:
            self.reader.feed_data(reply)

    async def drain(self) -> None:
        pass

    def close(self) -> None:
        self.closed = True


def connect(*ports: FakePort):
    """Liefert nacheinander die Fake-Ports."""
    queue = list(ports)

    async def opener(**_: object):
        port = queue.pop(0)
        return port.reader, port

    return patch(
        "custom_components.sim7600.modem.serial_asyncio_fast.open_serial_connection",
        side_effect=opener,
    )


@pytest.mark.parametrize("reply,error", [(b"", ConnectionError), (None, TimeoutError)])
async def test_port_reopened_after_failure(reply, error) -> None:
    """Dateiende und Timeout schliessen den Port; danach wird neu geoeffnet."""
    bad, good = FakePort([reply]), FakePort([OK_CSQ])
    modem = SIM7600Modem("p", 115200)
    with connect(bad, good):
        with pytest.raises(error):
            await modem.send_command("AT+CSQ", limit=0.05)
        assert bad.closed
        assert await modem.get_signal_quality() == 20


async def test_echo_is_skipped() -> None:
    """Das Echo wird nicht als Antwort gelesen."""
    with connect(FakePort([b"AT+CGMR\r\r\n+CGMR: FW1\r\nOK\r\n"])):
        assert await SIM7600Modem("p", 115200).get_firmware() == "FW1"


async def test_cms_error_ends_response() -> None:
    """+CMS ERROR beendet die Antwort sofort."""
    with connect(FakePort([b"+CMS ERROR: 500\r\n"])):
        lines = await SIM7600Modem("p", 115200).send_command("AT+CMGF=0", 1)
    assert lines == ["+CMS ERROR: 500"]


async def test_closed_modem_stays_closed() -> None:
    """Nach dem Entladen wird der Port nicht mehr geoeffnet."""
    modem = SIM7600Modem("p", 115200)
    await modem.disconnect()
    with pytest.raises(ConnectionError):
        await modem.send_command("AT")


def test_decode_gsm7() -> None:
    """Bekannte DELIVER-PDU mit 7-Bit-Text."""
    sender, timestamp, text = decode_deliver(DELIVER)
    assert sender == "+31641600986"
    assert timestamp == "02/08/26,19:37:41+08"
    assert text == "How are you?"


def test_decode_unicode_multiline() -> None:
    """UCS2-Text mit Zeilenumbruch und einer Zeile 'OK' bleibt vollstaendig."""
    body = "Grüße\nOK\n€".encode("utf-16-be")
    pdu = f"00040B911346610089F6000820806291731480{len(body):02X}{body.hex()}"
    assert decode_deliver(pdu)[2] == "Grüße\nOK\n€"


def test_encode_submit_known_pdu() -> None:
    """Bekanntes Beispiel: 'hellohello' an eine internationale Nummer."""
    pdu, length = encode_submit("+46708251358", "hellohello")
    assert pdu == "0001000B916407281553F800000AE8329BFD4697D9EC37"
    assert length == len(pdu) // 2 - 1


@pytest.mark.parametrize("number", ['1"\rAT+CFUN=0', "abc", "1\x1a", ""])
async def test_send_sms_rejects_injection(number: str) -> None:
    """Ungueltige Nummern erreichen das Modem nicht."""
    with connect(), pytest.raises(ValueError):
        await SIM7600Modem("p", 115200).send_sms(number, "x")


async def test_send_sms_sends_only_hex() -> None:
    """Der Text geht kodiert ans Modem, Steuerzeichen bleiben wirkungslos."""
    port = FakePort([b"OK\r\n", b"\r\n> ", b"+CMGS: 1\r\nOK\r\n"])
    with connect(port):
        modem = SIM7600Modem("p", 115200)
        assert await modem.send_sms("+49 123", "a\x1aAT+CFUN=0")
    body = port.written[-1].decode()
    assert body.endswith("\x1a")
    assert all(char in "0123456789ABCDEF" for char in body[:-1])


async def test_send_sms_rejected_by_modem() -> None:
    """+CMS ERROR → False."""
    port = FakePort([b"OK\r\n", b"> ", b"+CMS ERROR: 38\r\n"])
    with connect(port):
        assert await SIM7600Modem("p", 115200).send_sms("+49123", "x") is False


async def test_read_unread_sms() -> None:
    """Listenantwort im PDU-Modus."""
    reply = f"+CMGL: 7,0,,31\r\n{DELIVER}\r\nOK\r\n".encode()
    with connect(FakePort([b"OK\r\n", reply])):
        messages = await SIM7600Modem("p", 115200).get_unread_sms()
    assert [(m.index, m.message) for m in messages] == [(7, "How are you?")]
