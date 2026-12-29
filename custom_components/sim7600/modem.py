"""Modem communication layer for SIM7600."""

from __future__ import annotations

import asyncio
import re
from collections.abc import Awaitable, Callable
from typing import Any

import serial_asyncio_fast

from .const import LOGGER
from .types import GpsData

# Meldungen, die nie Teil einer Befehlsantwort sind
_EVENT_LINES = frozenset({"RING", "NO CARRIER", "SMS DONE", "PB DONE", "RDY"})
_EVENT_PREFIXES = ("+CMTI:", "+CMT:", "+CLIP:", "+CRING:")
# Meldungen, die nur zur passenden Abfrage gehoeren
_QUERY_PREFIXES = {
    "+CPIN:": "AT+CPIN",
    "+CREG:": "AT+CREG",
    "+CGREG:": "AT+CGREG",
}
_INIT_COMMANDS = ("AT+CMGF=0", 'AT+CPMS="SM","SM","SM"', "AT+CNMI=2,1,0,0,0")
_MAX_RECONNECT_DELAY = 60


class ModemError(OSError):
    """Das Modem hat einen Befehl abgelehnt."""


class NotSentError(Exception):
    """Die SMS wurde sicher nicht an das Netz uebergeben."""


class UnknownResultError(Exception):
    """Die PDU wurde uebergeben, das Ergebnis ist offen."""


def redact(lines: list[str]) -> list[str]:
    """Rufnummern, SMS-Inhalte und Koordinaten fuer das Log entfernen."""
    result = []
    for line in lines:
        if line.startswith(("+CGPSINFO:", "+CLIP:", "+CMT:")):
            line = f"{line.split(':', 1)[0]}: <redacted>"
        elif re.fullmatch(r"[0-9A-Fa-f]{20,}", line):
            line = f"<pdu {len(line)}>"
        result.append(line)
    return result


class SIM7600Modem:
    """Interface to communicate with SIM7600 via AT commands."""

    def __init__(self, port: str, baudrate: int, debug: bool = False) -> None:
        """Initialize the modem interface."""
        self.port = port
        self.baudrate = baudrate
        self.debug = debug
        self.init_ok = False
        self.on_event: Callable[[str], None] | None = None
        self._writer: asyncio.StreamWriter | None = None
        self._reader_task: asyncio.Task[None] | None = None
        self._reconnect_task: asyncio.Task[None] | None = None
        self._pending: tuple[str, asyncio.Queue[str | None]] | None = None
        self._lock = asyncio.Lock()
        self._closed = False

    async def connect(self) -> None:
        """Port oeffnen, Leser starten und das Modem einstellen.

        Der Aufrufer haelt den Befehlslock.
        """
        if self._closed:
            raise ConnectionError("Modem connection has been closed")
        if self._writer is not None:
            return
        reader, self._writer = await serial_asyncio_fast.open_serial_connection(
            url=self.port, baudrate=self.baudrate
        )
        self._reader_task = asyncio.create_task(self._read_loop(reader))
        await self._initialize()

    async def initialize(self) -> bool:
        """Einstellungen erneut setzen; ein Modem-Reset verwirft sie."""
        async with self._lock:
            try:
                async with asyncio.timeout(20):
                    if self._writer is None:
                        await self.connect()
                    else:
                        await self._initialize()
            except (OSError, EOFError, TimeoutError, asyncio.CancelledError):
                self._drop()
                raise
        return self.init_ok

    async def _initialize(self) -> None:
        ok = True
        for command in _INIT_COMMANDS:
            ok = (await self._exchange(command))[-1] == "OK" and ok
        self.init_ok = ok

    async def disconnect(self) -> None:
        """Endgueltig trennen; spaetere Befehle oeffnen den Port nicht mehr."""
        self._closed = True
        if self._reconnect_task is not None:
            self._reconnect_task.cancel()
        async with self._lock:
            self._drop()

    def _drop(self) -> None:
        """Port schliessen; der naechste Aufruf oeffnet neu."""
        writer, self._writer = self._writer, None
        task, self._reader_task = self._reader_task, None
        self.init_ok = False
        if task is not None:
            task.cancel()
        if writer is not None:
            try:
                writer.close()
            except OSError:
                pass

    async def _read_loop(self, reader: asyncio.StreamReader) -> None:
        """Einziger Leser des Ports."""
        buffer = b""
        try:
            while chunk := await reader.read(256):
                buffer += chunk
                while b"\n" in buffer:
                    raw, buffer = buffer.split(b"\n", 1)
                    self._dispatch(raw.decode(errors="replace").strip())
                # Die Sende-Eingabeaufforderung kommt ohne Zeilenende
                if self._pending and buffer.lstrip().startswith(b">"):
                    self._pending[1].put_nowait(">")
                    buffer = b""
        except (OSError, EOFError):
            pass
        self._connection_lost()

    def _connection_lost(self) -> None:
        self._reader_task = None
        self._drop()
        if self._pending:
            self._pending[1].put_nowait(None)
        if (
            self.on_event
            and not self._closed
            and (self._reconnect_task is None or self._reconnect_task.done())
        ):
            self._reconnect_task = asyncio.create_task(self._reconnect())

    async def _reconnect(self) -> None:
        delay = 1
        while not self._closed:
            await asyncio.sleep(delay)
            try:
                await self.initialize()
                return
            except (OSError, EOFError, TimeoutError):
                delay = min(delay * 2, _MAX_RECONNECT_DELAY)

    def _dispatch(self, line: str) -> None:
        """Zeile der laufenden Abfrage oder den Meldungen zuordnen."""
        if not line:
            return
        command = self._pending[0] if self._pending else ""
        is_event = line in _EVENT_LINES or line.startswith(_EVENT_PREFIXES)
        for prefix, query in _QUERY_PREFIXES.items():
            if line.startswith(prefix) and not command.startswith(query):
                is_event = True
        if is_event:
            if self.on_event:
                self.on_event(line)
        elif self._pending and line != command:
            self._pending[1].put_nowait(line)

    async def _write(self, data: str) -> None:
        if self._writer is None:
            raise ConnectionError("Serial port closed")
        self._writer.write(data.encode("ascii"))
        await self._writer.drain()

    async def _next_line(self) -> str:
        assert self._pending is not None
        line = await self._pending[1].get()
        if line is None:
            raise ConnectionError("Serial port closed")
        return line

    async def _read_final(self) -> list[str]:
        """Zeilen bis zum Abschlusscode lesen."""
        lines: list[str] = []
        while True:
            line = await self._next_line()
            if line == ">":
                continue
            lines.append(line)
            if line in ("OK", "ERROR") or line.startswith(("+CME ERROR", "+CMS ERROR")):
                return lines

    async def _exchange(self, command: str) -> list[str]:
        """Befehl senden und Antwort lesen; der Aufrufer haelt den Lock."""
        previous, self._pending = self._pending, (command, asyncio.Queue())
        try:
            LOGGER.debug("Sending AT command: %s", command)
            await self._write(f"{command}\r\n")
            return await self._read_final()
        finally:
            self._pending = previous

    async def send_command(self, command: str, limit: float = 10.0) -> list[str]:
        """Send an AT command and return the response lines.

        Bei Timeout oder Portfehler wird der Port geschlossen und die Exception
        weitergereicht, damit keine verspaetete Antwort dem naechsten Befehl
        zugeordnet wird.
        """
        async with self._lock:
            try:
                async with asyncio.timeout(limit):
                    await self.connect()
                    lines = await self._exchange(command)
            except (OSError, EOFError, TimeoutError, asyncio.CancelledError):
                self._drop()
                raise
            if self.debug:
                LOGGER.debug("Response: %s", redact(lines))
            return lines

    async def _query_text(self, command: str, prefix: str) -> str | None:
        """Einzeilige Textantwort, nur wenn der Befehl mit OK endete."""
        lines = await self.send_command(command)
        if not lines or lines[-1] != "OK":
            return None
        for line in lines[:-1]:
            if line.startswith(prefix):
                return line.removeprefix(prefix).strip()
            if not line.startswith("+"):  # "+..." sind unverlangte Meldungen
                return line
        return None

    async def get_signal_quality(self) -> int | None:
        """Get RSSI signal quality (0-31 or 99)."""
        lines = await self.send_command("AT+CSQ")
        for line in lines:
            if match := re.search(r"\+CSQ:\s*(\d+),", line):
                rssi = int(match.group(1))
                return rssi if rssi != 99 else None
        return None

    async def get_operator(self) -> str | None:
        """Get the current operator name."""
        lines = await self.send_command("AT+COPS?")
        for line in lines:
            if match := re.search(r'\+COPS:\s*\d+,\d+,"([^"]+)"', line):
                return match.group(1)
        return None

    async def get_network_info(self) -> dict[str, Any]:
        """Get detailed network info via AT+CPSI?."""
        lines = await self.send_command("AT+CPSI?")
        info: dict[str, Any] = {}
        for line in lines:
            if line.startswith("+CPSI:"):
                parts = line.replace("+CPSI: ", "").split(",")
                if len(parts) >= 2:
                    info["mode"] = parts[0]
                    info["system_mode"] = parts[1]
                if len(parts) >= 3:
                    info["mcc_mnc"] = parts[2]
                break
        return info

    async def get_imei(self) -> str | None:
        """Get the modem IMEI."""
        lines = await self.send_command("AT+CGSN")
        for line in lines:
            if re.match(r"^\d{15}$", line):
                return line
        return None

    async def get_firmware(self) -> str | None:
        """Get the firmware version."""
        value = await self._query_text("AT+CGMR", "+CGMR:")
        return value.removeprefix("Revision:").strip() if value else None

    async def get_manufacturer(self) -> str | None:
        """Get the modem manufacturer."""
        return await self._query_text("AT+CGMI", "+CGMI:")

    async def get_model(self) -> str | None:
        """Get the modem model."""
        return await self._query_text("AT+CGMM", "+CGMM:")

    async def get_sim_status(self) -> str | None:
        """Get SIM card status via AT+CPIN?."""
        lines = await self.send_command("AT+CPIN?")
        for line in lines:
            if match := re.search(r"\+CPIN:\s*(.+)", line):
                return match.group(1).strip()
        return None

    async def get_registration_status(self) -> int | None:
        """Get network registration status."""
        lines = await self.send_command("AT+CREG?")
        for line in lines:
            if match := re.search(r"\+CREG:\s*\d+,(\d+)", line):
                return int(match.group(1))
        return None

    async def get_gprs_registration_status(self) -> int | None:
        """Get GPRS network registration status."""
        lines = await self.send_command("AT+CGREG?")
        for line in lines:
            if match := re.search(r"\+CGREG:\s*\d+,(\d+)", line):
                return int(match.group(1))
        return None

    async def send_pdu(
        self,
        pdu: str,
        length: int,
        on_handover: Callable[[], Awaitable[None]] | None = None,
    ) -> None:
        """Eine SMS-PDU senden.

        Die Uebergabe beginnt mit dem ersten geschriebenen PDU-Byte. Davor
        gibt es NotSentError, danach UnknownResultError.
        """
        async with self._lock:
            handed_over = False
            try:
                async with asyncio.timeout(20):
                    await self.connect()
                    if (await self._exchange("AT+CMGF=0"))[-1] != "OK":
                        raise NotSentError("modem rejected PDU mode")
                self._pending = (f"AT+CMGS={length}", asyncio.Queue())
                async with asyncio.timeout(10):
                    await self._write(f"AT+CMGS={length}\r")
                    while (line := await self._next_line()) != ">":
                        if line == "ERROR" or line.startswith(("+CMS", "+CME")):
                            raise NotSentError(line)
                if on_handover:
                    await on_handover()
                async with asyncio.timeout(60):
                    handed_over = True
                    await self._write(f"{pdu}\x1a")
                    lines = await self._read_final()
                if lines[-1] != "OK":
                    raise UnknownResultError(lines[-1])
            except (OSError, EOFError, TimeoutError) as err:
                reason = type(err).__name__
                if handed_over:
                    self._drop()
                    raise UnknownResultError(reason) from err
                await self._abort_input()
                raise NotSentError(reason) from err
            except NotSentError:
                await self._abort_input()
                raise
            except asyncio.CancelledError:
                self._drop()
                raise
            finally:
                self._pending = None

    async def _abort_input(self) -> None:
        """Eingabemodus verlassen und den Port verwerfen."""
        if self._writer is not None:
            try:
                await self._write("\x1b")
            except OSError:
                pass
        self._drop()

    async def list_sms(self, status: int = 4) -> list[tuple[int, str]]:
        """SMS auf der SIM als (Index, PDU); 4 = alle, 0 = ungelesene."""
        if (await self.send_command("AT+CMGF=0"))[-1] != "OK":
            raise ModemError("modem rejected PDU mode")
        lines = await self.send_command(f"AT+CMGL={status}", limit=30)
        if lines[-1] != "OK":
            raise ModemError("listing SMS failed")
        return [
            (int(match.group(1)), pdu)
            for header, pdu in zip(lines, lines[1:], strict=False)
            if (match := re.match(r"\+CMGL:\s*(\d+),", header))
        ]

    async def get_sms_storage(self) -> tuple[int, int] | None:
        """Belegte und gesamte Plaetze des SIM-Speichers."""
        for line in await self.send_command("AT+CPMS?"):
            if match := re.match(r'\+CPMS:\s*"SM",(\d+),(\d+)', line):
                return int(match.group(1)), int(match.group(2))
        return None

    async def delete_sms(self, index: int) -> bool:
        """Delete an SMS from modem storage by index."""
        lines = await self.send_command(f"AT+CMGD={index},0")
        return "OK" in lines

    async def set_gps(self, enable: bool) -> bool:
        """Enable or disable GPS, gemessen am tatsaechlichen Zustand."""
        target = 1 if enable else 0
        state = await self.send_command("AT+CGPS?")
        if any(line.startswith(f"+CGPS: {target}") for line in state):
            return True
        return "OK" in await self.send_command(f"AT+CGPS={target}")

    async def get_gps_info(self) -> GpsData | None:
        """Get GPS location information.

        Alle Felder (lat, lon, altitude, speed, date, time) sind verpflichtend.
        Fehlt ein Feld → None zurückgeben, kein partielles GpsData-Objekt.
        """
        lines = await self.send_command("AT+CGPSINFO")
        for line in lines:
            if line.startswith("+CGPSINFO:"):
                content = (
                    line.replace("+CGPSINFO: ", "").replace("+CGPSINFO:", "").strip()
                )
                if not content or content == ",,,,,,,,":
                    return None

                parts = content.split(",")
                if len(parts) < 9:
                    return None

                try:
                    lat_raw = parts[0]
                    lat_dir = parts[1]
                    lon_raw = parts[2]
                    lon_dir = parts[3]
                    date_str = parts[4]
                    time_str = parts[5]
                    alt_str = parts[6]
                    speed_str = parts[7]

                    # Alle Pflichtfelder müssen vorhanden sein
                    required = [
                        lat_raw,
                        lat_dir,
                        lon_raw,
                        lon_dir,
                        date_str,
                        time_str,
                        alt_str,
                        speed_str,
                    ]
                    if not all(required):
                        return None

                    # Latitude: ddmm.mmmmmm → Dezimalgrad
                    lat_deg = float(lat_raw[:2])
                    lat_min = float(lat_raw[2:])
                    latitude = lat_deg + (lat_min / 60.0)
                    if lat_dir == "S":
                        latitude = -latitude

                    # Longitude: dddmm.mmmmmm → Dezimalgrad
                    lon_deg = float(lon_raw[:3])
                    lon_min = float(lon_raw[3:])
                    longitude = lon_deg + (lon_min / 60.0)
                    if lon_dir == "W":
                        longitude = -longitude

                    altitude = float(alt_str)
                    speed = round(float(speed_str) * 1.852, 1)  # Knoten -> km/h

                    return GpsData(
                        latitude=latitude,
                        longitude=longitude,
                        altitude=altitude,
                        speed=speed,
                        date=date_str,
                        time=time_str,
                    )
                except (ValueError, IndexError):
                    LOGGER.debug("Error parsing GPS data")
                    return None
        return None
