"""Modem communication layer for SIM7600."""

from __future__ import annotations

import asyncio
import re
from typing import Any

import serial_asyncio_fast

from .const import LOGGER
from .pdu import decode_deliver, encode_submit
from .types import GpsData, SmsData


class SIM7600Modem:
    """Interface to communicate with SIM7600 via AT commands."""

    def __init__(self, port: str, baudrate: int, debug: bool = False) -> None:
        """Initialize the modem interface."""
        self.port = port
        self.baudrate = baudrate
        self.debug = debug
        self._reader: asyncio.StreamReader | None = None
        self._writer: asyncio.StreamWriter | None = None
        self._lock = asyncio.Lock()
        self._closed = False

    async def connect(self) -> None:
        """Connect to the modem."""
        if self._closed:
            raise ConnectionError("Modem connection has been closed")
        if self._reader is None:
            (
                self._reader,
                self._writer,
            ) = await serial_asyncio_fast.open_serial_connection(
                url=self.port, baudrate=self.baudrate
            )

    async def disconnect(self) -> None:
        """Endgueltig trennen; spaetere Befehle oeffnen den Port nicht mehr."""
        async with self._lock:
            self._closed = True
            self._drop()

    def _drop(self) -> None:
        """Port schliessen; der naechste Aufruf oeffnet neu."""
        writer, self._reader, self._writer = self._writer, None, None
        if writer is not None:
            try:
                writer.close()
            except OSError:
                pass

    async def _write(self, data: str) -> None:
        assert self._writer is not None
        self._writer.write(data.encode("ascii"))
        await self._writer.drain()

    async def _read_response(self, echo: str) -> list[str]:
        """Zeilen bis zum Abschlusscode lesen."""
        assert self._reader is not None
        lines: list[str] = []
        while True:
            raw = await self._reader.readline()
            if not raw:
                raise ConnectionError("Serial port closed")
            line = raw.decode(errors="replace").strip()
            if not line or line == echo:
                continue
            lines.append(line)
            if line in ("OK", "ERROR") or line.startswith(("+CME ERROR", "+CMS ERROR")):
                return lines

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
                    LOGGER.debug("Sending AT command: %s", command)
                    await self._write(f"{command}\r\n")
                    lines = await self._read_response(command)
            except (OSError, EOFError, TimeoutError, asyncio.CancelledError):
                self._drop()
                raise
            if self.debug:
                LOGGER.debug("Response: %s", lines)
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

    async def send_sms(self, number: str, message: str) -> bool:
        """Send an SMS message (PDU mode).

        ValueError bei ungueltiger Nummer oder zu langem Text.
        """
        number = re.sub(r"[ /()-]", "", number)
        if not re.fullmatch(r"\+?[0-9]{3,20}", number):
            raise ValueError("invalid phone number")
        pdu, length = encode_submit(number, message)

        if "OK" not in await self.send_command("AT+CMGF=0"):
            return False

        async with self._lock:
            try:
                await self.connect()
                assert self._reader is not None
                LOGGER.debug("Sending SMS")
                await self._write(f"AT+CMGS={length}\r")
                try:
                    async with asyncio.timeout(10):
                        await self._reader.readuntil(b"> ")
                except TimeoutError:
                    LOGGER.warning("Timeout waiting for SMS prompt")
                    await self._write("\x1b")  # Eingabemodus abbrechen
                    self._drop()
                    return False
                async with asyncio.timeout(60):
                    await self._write(f"{pdu}\x1a")
                    lines = await self._read_response(pdu)
            except (OSError, EOFError, asyncio.CancelledError):
                self._drop()
                raise
            return lines[-1] == "OK"

    async def get_unread_sms(self) -> list[SmsData]:
        """Check for unread SMS messages and return them with their storage index."""
        if "OK" not in await self.send_command("AT+CMGF=0"):
            return []
        lines = await self.send_command("AT+CMGL=0", limit=30)

        messages: list[SmsData] = []
        for header, pdu in zip(lines, lines[1:], strict=False):
            if not (match := re.match(r"\+CMGL:\s*(\d+),", header)):
                continue
            try:
                sender, timestamp, text = decode_deliver(pdu)
            except (ValueError, IndexError):
                LOGGER.warning("Could not decode SMS at index %s", match.group(1))
                continue
            messages.append(
                SmsData(
                    index=int(match.group(1)),
                    sender=sender,
                    timestamp=timestamp,
                    message=text,
                )
            )
        return messages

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
        LOGGER.debug("GPS info response: %s", lines)
        for line in lines:
            if line.startswith("+CGPSINFO:"):
                content = (
                    line.replace("+CGPSINFO: ", "").replace("+CGPSINFO:", "").strip()
                )
                if not content or content == ",,,,,,,,":
                    return None

                parts = content.split(",")
                LOGGER.debug("GPS parts: %s", parts)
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
                except (ValueError, IndexError) as err:
                    LOGGER.debug("Error parsing GPS data: %s", err)
                    return None
        return None
