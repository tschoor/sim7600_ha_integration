"""Dauerhafte SMS-Liste und Zustand des SMS-Kanals."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Any
from uuid import uuid4

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import DEFAULT_HISTORY_DAYS, DOMAIN, MAX_HISTORY_ENTRIES

VERSION = 1
_INTERNAL = ("hashes",)


class SmsStore:
    """SMS-Liste, bekannte PDUs, offene Teile, Tageszaehler, letzter Fehler."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry_id: str,
        history_days: int = DEFAULT_HISTORY_DAYS,
    ) -> None:
        """Speicher fuer einen Config Entry."""
        self.history_days = history_days
        self._store: Store[dict[str, Any]] = Store(
            hass, VERSION, f"{DOMAIN}.{entry_id}", private=True, atomic_writes=True
        )
        self._listeners: list[Callable[[], None]] = []
        self.data: dict[str, Any] = self._empty()

    @staticmethod
    def _empty() -> dict[str, Any]:
        return {
            "initialized": False,
            "messages": [],
            "seen": {},
            "open_parts": {},
            "closed_parts": {},
            "daily": {"date": "", "parts": 0},
            "last_error": None,
        }

    @property
    def messages(self) -> list[dict[str, Any]]:
        """Alle Eintraege in Reihenfolge der Aufnahme."""
        return self.data["messages"]

    async def async_load(self) -> None:
        """Gespeicherten Stand laden."""
        self.data = {**self._empty(), **(await self._store.async_load() or {})}
        self._prune()

    async def async_save(self) -> None:
        """Verfall anwenden, sofort schreiben und Zuhoerer benachrichtigen."""
        self._prune()
        await self._store.async_save(self.data)
        for listener in list(self._listeners):
            listener()

    async def async_remove(self) -> None:
        """Datei loeschen."""
        await self._store.async_remove()

    @callback
    def async_add_listener(self, listener: Callable[[], None]) -> Callable[[], None]:
        """Bei jeder Aenderung aufrufen."""
        self._listeners.append(listener)
        return lambda: self._listeners.remove(listener)

    def _prune(self) -> None:
        """Alte und ueberzaehlige Eintraege entfernen, offene Empfaenge nie."""
        limit = dt_util.utcnow() - timedelta(days=self.history_days)

        def keep(message: dict[str, Any]) -> bool:
            return (
                _pending(message) or datetime.fromisoformat(message["added"]) >= limit
            )

        messages = [m for m in self.messages if keep(m)]
        excess = len(messages) - MAX_HISTORY_ENTRIES
        if excess > 0:
            drop = {m["id"] for m in [m for m in messages if not _pending(m)][:excess]}
            messages = [m for m in messages if m["id"] not in drop]
        self.data["messages"] = messages

    def add(
        self,
        direction: str,
        number: str,
        text: str,
        time: str,
        status: str,
        **extra: Any,
    ) -> dict[str, Any]:
        """Eintrag anhaengen; gespeichert wird erst mit async_save."""
        message = {
            "id": uuid4().hex,
            "direction": direction,
            "number": number,
            "text": text,
            "time": time,
            "added": dt_util.utcnow().isoformat(),
            "status": status,
            "reason": None,
            **extra,
        }
        self.messages.append(message)
        return message

    def set_error(self, result: str, reason: str) -> None:
        """Letzten Sendefehler merken."""
        self.data["last_error"] = {
            "time": dt_util.utcnow().isoformat(),
            "result": result,
            "reason": reason,
        }

    def last_received(self) -> dict[str, Any] | None:
        """Zuletzt gemeldete eingehende SMS."""
        return next(
            (
                m
                for m in reversed(self.messages)
                if m["direction"] == "in" and m["status"] == "gemeldet"
            ),
            None,
        )

    def query(
        self,
        direction: str | None = None,
        since: datetime | None = None,
        until: datetime | None = None,
    ) -> list[dict[str, Any]]:
        """Eintraege gefiltert, neueste zuerst."""
        result = []
        for message in self.messages:
            when = datetime.fromisoformat(message["time"])
            if (
                (direction and message["direction"] != direction)
                or (since and when < since)
                or (until and when > until)
            ):
                continue
            public = {k: v for k, v in message.items() if k not in _INTERNAL}
            result.append((when, public))
        return [m for _, m in sorted(result, key=lambda item: item[0], reverse=True)]


def _pending(message: dict[str, Any]) -> bool:
    return message["direction"] == "in" and message["status"] == "offen"
