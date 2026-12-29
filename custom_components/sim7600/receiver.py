"""Empfang: SIM auflisten, Teile zusammensetzen, melden, SIM pflegen."""

from __future__ import annotations

import asyncio
import hashlib
from datetime import datetime, timedelta, timezone
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from .const import EVENT_SMS_RECEIVED, LOGGER, PART_TIMEOUT, SIM_MIN_FREE
from .modem import SIM7600Modem
from .pdu import decode_deliver
from .store import SmsStore

UNREADABLE_TEXT = "[SMS nicht lesbar]"


def _hash(pdu: str) -> str:
    return hashlib.sha256(pdu.upper().encode()).hexdigest()


def network_time(stamp: str) -> str | None:
    """Netzzeit 'yy/MM/dd,HH:mm:ss+zz' (Viertelstunden) als ISO 8601."""
    try:
        local = datetime.strptime(stamp[:17], "%y/%m/%d,%H:%M:%S")
        offset = timedelta(minutes=15 * int(stamp[17:]))
        return local.replace(tzinfo=timezone(offset)).isoformat()
    except ValueError:
        return None


class SmsReceiver:
    """Gleicht die SIM mit der SMS-Liste ab."""

    def __init__(
        self, hass: HomeAssistant, modem: SIM7600Modem, store: SmsStore
    ) -> None:
        """Empfangslogik; Ereignisse erst nach `active = True`."""
        self.hass = hass
        self.modem = modem
        self.store = store
        self.active = False
        self.storage: tuple[int, int] | None = None
        self._lock = asyncio.Lock()

    async def async_process(self) -> None:
        """Ein Durchlauf; Modemfehler werden beim naechsten Mal nachgeholt."""
        async with self._lock:
            try:
                if not self.store.data["initialized"]:
                    await self._import_existing()
                entries = await self.modem.list_sms()
                self._take_in(entries, bestand=False)
                self._flush_parts()
                await self.store.async_save()
                await self._report()
                await self._tidy_sim(entries)
            except (OSError, EOFError, TimeoutError) as err:
                LOGGER.debug("Reading SMS failed: %s", type(err).__name__)

    async def _import_existing(self) -> None:
        """Erster Lauf: ungelesene melden, gelesene nur uebernehmen.

        Das Auflisten markiert SMS als gelesen, daher zuerst die ungelesenen
        speichern.
        """
        unread = await self.modem.list_sms(0)
        self._take_in(unread, bestand=False)
        await self.store.async_save()
        self._take_in(await self.modem.list_sms(), bestand=True)
        self._flush_parts(all_bestand=True)
        self.store.data["initialized"] = True
        await self.store.async_save()

    def _take_in(self, entries: list[tuple[int, str]], bestand: bool) -> None:
        """Unbekannte PDUs in Liste oder offene Teile uebernehmen."""
        seen = self.store.data["seen"]
        state = "bestand" if bestand else "offen"
        for index, pdu in entries:
            key = _hash(pdu)
            if key in seen:
                continue
            seen[key] = {"state": state}
            now = dt_util.utcnow().isoformat()
            try:
                sms = decode_deliver(pdu)
            except (ValueError, IndexError, KeyError):
                LOGGER.warning(
                    "Could not decode SMS at index %s (length %s)", index, len(pdu)
                )
                self._add("", UNREADABLE_TEXT, None, state, [key], unreadable=True)
                continue
            if sms.reference is None:
                self._add(sms.sender, sms.text, sms.timestamp, state, [key])
                continue

            group = f"{sms.sender}|{sms.reference}|{sms.total}"
            open_parts = self.store.data["open_parts"]
            if group not in open_parts and group in self.store.data["closed_parts"]:
                self._add(
                    sms.sender, sms.text, sms.timestamp, state, [key], incomplete=True
                )
                continue
            part = open_parts.setdefault(
                group,
                {
                    "sender": sms.sender,
                    "total": sms.total,
                    "first": now,
                    "stamp": sms.timestamp,
                    "bestand": True,
                    "parts": {},
                    "hashes": [],
                },
            )
            part["parts"][str(sms.sequence)] = sms.text
            part["hashes"].append(key)
            part["bestand"] = part["bestand"] and bestand

    def _flush_parts(self, all_bestand: bool = False) -> None:
        """Vollstaendige oder ueberfaellige lange SMS abschliessen."""
        now = dt_util.utcnow()
        open_parts = self.store.data["open_parts"]
        closed = self.store.data["closed_parts"]
        for group, part in list(open_parts.items()):
            complete = len(part["parts"]) >= part["total"]
            age = (now - datetime.fromisoformat(part["first"])).total_seconds()
            if not (
                complete or age >= PART_TIMEOUT or (all_bestand and part["bestand"])
            ):
                continue
            del open_parts[group]
            if not complete:
                closed[group] = now.isoformat()
            text = "".join(part["parts"][k] for k in sorted(part["parts"], key=int))
            state = "bestand" if part["bestand"] else "offen"
            for key in part["hashes"]:
                self.store.data["seen"].setdefault(key, {})["state"] = state
            self._add(
                part["sender"],
                text,
                part["stamp"],
                state,
                part["hashes"],
                incomplete=not complete,
            )
        for group, when in list(closed.items()):
            if now - datetime.fromisoformat(when) > timedelta(days=1):
                del closed[group]

    def _add(
        self,
        sender: str,
        text: str,
        stamp: str | None,
        state: str,
        hashes: list[str],
        incomplete: bool = False,
        unreadable: bool = False,
    ) -> None:
        self.store.add(
            "in",
            sender,
            text,
            (stamp and network_time(stamp)) or dt_util.utcnow().isoformat(),
            state,
            timestamp=stamp or "",
            incomplete=incomplete,
            unreadable=unreadable,
            hashes=hashes,
        )

    async def _report(self) -> None:
        """Offene SMS melden und erst danach als gemeldet speichern."""
        if not self.active:
            return
        for message in list(self.store.messages):
            if message["direction"] != "in" or message["status"] != "offen":
                continue
            self.hass.bus.async_fire(
                EVENT_SMS_RECEIVED,
                {
                    "sender": message["number"],
                    "message": message["text"],
                    "timestamp": message["timestamp"],
                    "incomplete": message["incomplete"],
                    "unreadable": message["unreadable"],
                },
            )
            message["status"] = "gemeldet"
            for key in message["hashes"]:
                if key in self.store.data["seen"]:
                    self.store.data["seen"][key]["state"] = "gemeldet"
            await self.store.async_save()

    async def _tidy_sim(self, entries: list[tuple[int, str]]) -> None:
        """Merker aufraeumen; bei fast vollem Speicher alte SMS loeschen."""
        seen: dict[str, dict[str, Any]] = self.store.data["seen"]
        keys = {_hash(pdu): (index, pdu) for index, pdu in entries}
        self.storage = await self.modem.get_sms_storage()
        if self.storage is None:
            return

        # Merker nur vergessen, wenn Liste und Belegung zusammenpassen. Eine
        # faelschlich leere Liste wuerde sonst alles erneut melden.
        gone: list[str] = []
        if self.storage[0] == len(entries):
            in_open = {
                key
                for part in self.store.data["open_parts"].values()
                for key in part["hashes"]
            }
            gone = [key for key in seen if key not in keys and key not in in_open]
            for key in gone:
                del seen[key]

        used, total = self.storage
        missing = SIM_MIN_FREE - (total - used)
        if missing > 0:
            done = [
                (index, pdu, key)
                for key, (index, pdu) in keys.items()
                if seen.get(key, {}).get("state") in ("gemeldet", "bestand")
            ]
            for index, _, key in sorted(done, key=lambda d: _age(d[1]))[:missing]:
                if await self.modem.delete_sms(index):
                    seen.pop(key, None)
                    used -= 1
            self.storage = used, total
            if used >= total:
                LOGGER.warning("SIM SMS storage is full (%s/%s)", used, total)
        if gone or missing > 0:
            await self.store.async_save()


def _age(pdu: str) -> str:
    """Sortierschluessel nach Netzzeit in UTC; nicht lesbare zuerst."""
    try:
        when = network_time(decode_deliver(pdu).timestamp)
    except (ValueError, IndexError, KeyError):
        return ""
    return dt_util.as_utc(datetime.fromisoformat(when)).isoformat() if when else ""
