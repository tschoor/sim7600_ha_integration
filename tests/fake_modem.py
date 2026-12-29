"""Simuliertes SIM7600 an der seriellen Schnittstelle, ohne Hardware."""

import asyncio
import re
from unittest.mock import patch

DELIVER = "07911326040000F0040B911346610089F60000208062917314800CC8F71D14969741F977FD07"


def deliver(
    text: str,
    sender: str = "4915112345678",
    stamp: str = "62210121000080",
    concat: tuple[int, int, int] | None = None,
) -> str:
    """SMS-DELIVER-PDU im UCS2-Format; concat = (Referenz, Teile, Nummer)."""
    padded = sender + "F" * (len(sender) % 2)
    address = "".join(padded[i + 1] + padded[i] for i in range(0, len(padded), 2))
    body = text.encode("utf-16-be")
    if concat:
        body = bytes([5, 0, 3, *concat]) + body
    first = 0x44 if concat else 0x04
    return (
        f"00{first:02X}{len(sender):02X}91{address}0008{stamp}"
        f"{len(body):02X}{body.hex().upper()}"
    )


class _Port:
    def __init__(self, modem: "FakeModem") -> None:
        self.reader = asyncio.StreamReader()
        self.modem = modem
        self.closed = False

    def write(self, data: bytes) -> None:
        self.modem.received(data.decode())

    async def drain(self) -> None:
        pass

    def close(self) -> None:
        self.closed = True


class FakeModem:
    """Antwortet je Befehl; Verhalten laesst sich je Test umstellen."""

    def __init__(self) -> None:
        self.sms: dict[int, list] = {}  # Index -> [gelesen, PDU]
        self.total = 30
        self.sim = "READY"
        self.creg = 1
        self.written: list[str] = []
        self.sent: list[str] = []  # uebergebene PDUs
        self.send_replies: list[str | None] = []  # je Teil; None = keine Antwort
        self.prompt_replies: list[str | None] = []  # statt der Eingabeaufforderung
        self.overrides: dict[str, str | None] = {}
        self.port: _Port | None = None
        self.opened = 0
        self.unreachable = False
        self._awaiting_pdu = False

    def add_sms(self, pdu: str, read: bool = False) -> int:
        index = max(self.sms, default=-1) + 1
        self.sms[index] = [read, pdu]
        return index

    def emit(self, text: str) -> None:
        assert self.port is not None
        self.port.reader.feed_data(text.encode())

    def reset(self) -> None:
        """Modem-Neustart: der Port liefert Dateiende."""
        assert self.port is not None
        self.port.reader.feed_eof()

    def received(self, data: str) -> None:
        self.written.append(data)
        if data == "\x1b":
            self._awaiting_pdu = False
        elif self._awaiting_pdu:
            self._awaiting_pdu = False
            self.sent.append(data.rstrip("\x1a"))
            reply = self.send_replies.pop(0) if self.send_replies else "+CMGS: 1\r\nOK"
            if reply is not None:
                self.emit(f"{reply}\r\n")
        elif data.startswith("AT+CMGS="):
            if self.prompt_replies:
                reply = self.prompt_replies.pop(0)
                if reply is not None:
                    self.emit(f"{reply}\r\n")
                return
            self._awaiting_pdu = True
            self.emit("\r\n> ")
        else:
            command = data.strip()
            reply = self._reply(command)
            if reply is not None:
                self.emit(f"{command}\r\r\n{reply}\r\n")

    def _reply(self, command: str) -> str | None:
        for prefix, reply in self.overrides.items():
            if command.startswith(prefix):
                return reply
        if match := re.match(r"AT\+CMGL=(\d)", command):
            lines = []
            for index, entry in sorted(self.sms.items()):
                if match[1] == "4" or not entry[0]:
                    lines += [f"+CMGL: {index},{int(entry[0])},,20", entry[1]]
                    entry[0] = True
            return "\r\n".join([*lines, "OK"])
        if match := re.match(r"AT\+CMGD=(\d+)", command):
            self.sms.pop(int(match[1]), None)
            return "OK"
        replies = {
            "AT+CPMS?": f'+CPMS: "SM",{len(self.sms)},{self.total}\r\nOK',
            "AT+CPIN?": f"+CPIN: {self.sim}\r\nOK",
            "AT+CREG?": f"+CREG: 0,{self.creg}\r\nOK",
            "AT+CGREG?": "+CGREG: 0,1\r\nOK",
            "AT+CSQ": "+CSQ: 20,99\r\nOK",
        }
        return replies.get(command, "OK")

    def patch(self):
        """Ersetzt das Oeffnen der seriellen Schnittstelle."""

        async def opener(**_: object):
            if self.unreachable:
                raise OSError("port missing")
            self.opened += 1
            self._awaiting_pdu = False
            self.port = _Port(self)
            return self.port.reader, self.port

        return patch(
            "custom_components.sim7600.modem.serial_asyncio_fast."
            "open_serial_connection",
            side_effect=opener,
        )
