"""Senden: Notrufsperre, Tageslimit, Teile, Versuche, Ergebnis."""

from __future__ import annotations

import asyncio
import re
from collections.abc import Awaitable, Callable
from random import randrange

from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.util import dt as dt_util

from . import const
from .modem import NotSentError, SIM7600Modem, UnknownResultError
from .pdu import encode_submit
from .store import SmsStore

SENT = "gesendet"
FAILED = "fehler"
UNKNOWN = "unbekannt"


class SmsSender:
    """Fuehrt Sendeauftraege nacheinander aus."""

    def __init__(
        self,
        modem: SIM7600Modem,
        store: SmsStore,
        attempts: int = const.DEFAULT_SEND_ATTEMPTS,
        daily_limit: int = const.DEFAULT_DAILY_LIMIT,
        block_emergency: bool = const.DEFAULT_BLOCK_EMERGENCY,
    ) -> None:
        """Sendelogik mit den Optionen des Config Entry."""
        self.modem = modem
        self.store = store
        self.attempts = attempts
        self.daily_limit = daily_limit
        self.block_emergency = block_emergency
        self._lock = asyncio.Lock()
        self._reference = randrange(256)

    async def async_wait_idle(self) -> None:
        """Vor dem Entladen laufende Auftraege abschliessen lassen."""
        async with self._lock:
            pass

    async def async_recover(self) -> None:
        """Auftraege ohne Ergebnis (Absturz, Neustart) als unbekannt fuehren."""
        stale = [
            m
            for m in self.store.messages
            if m["direction"] == "out" and m["status"] == "offen"
        ]
        for message in stale:
            message["status"], message["reason"] = UNKNOWN, "restart"
            self.store.set_error(UNKNOWN, "restart")
        if stale:
            await self.store.async_save()

    async def async_send(self, number: str, text: str) -> None:
        """Eine SMS senden.

        ServiceValidationError bei abgelehntem Auftrag, HomeAssistantError bei
        `fehler` oder `unbekannt`.
        """
        number = re.sub(r"[ /().-]", "", number)
        async with self._lock:
            parts, rejection = self._prepare(number, text)
            message = self.store.add(
                "out", number, text, dt_util.now().isoformat(), "offen"
            )
            if rejection:
                await self._finish(message, FAILED, rejection)
                raise ServiceValidationError(f"SMS not sent: {rejection}")
            await self.store.async_save()

            handed_over = False

            async def on_handover() -> None:
                nonlocal handed_over
                self._daily()["parts"] += 1
                await self.store.async_save()
                handed_over = True

            try:
                result, reason = await self._send_parts(
                    parts, on_handover, lambda: handed_over
                )
            except BaseException as err:
                result = UNKNOWN if handed_over else FAILED
                await self._finish(message, result, type(err).__name__)
                raise
            await self._finish(message, result, reason)

        if result != SENT:
            raise HomeAssistantError(f"SMS result '{result}': {reason}")

    async def _send_parts(
        self,
        parts: list[tuple[str, int]],
        on_handover: Callable[[], Awaitable[None]],
        handed_over: Callable[[], bool],
    ) -> tuple[str, str | None]:
        for pdu, length in parts:
            attempt = 1
            while True:
                try:
                    await self.modem.send_pdu(pdu, length, on_handover)
                    break
                except UnknownResultError as err:
                    return UNKNOWN, str(err)
                except NotSentError as err:
                    # Nach der ersten Uebergabe wird nichts wiederholt
                    if handed_over():
                        return UNKNOWN, str(err)
                    if attempt >= self.attempts:
                        return FAILED, str(err)
                    attempt += 1
                    await asyncio.sleep(const.RETRY_PAUSE)
        return SENT, None

    def _prepare(
        self, number: str, text: str
    ) -> tuple[list[tuple[str, int]], str | None]:
        """Pruefen und kodieren: (Teile, Ablehnungsgrund)."""
        if self.block_emergency and number in const.EMERGENCY_NUMBERS:
            return [], "emergency number blocked"
        if not re.fullmatch(r"\+?[0-9]{3,20}", number):
            return [], "invalid phone number"
        self._reference = (self._reference + 1) % 256
        try:
            parts = encode_submit(number, text, self._reference)
        except ValueError as err:
            return [], str(err)
        if len(parts) > self.daily_limit - self._daily()["parts"]:
            return [], "daily limit reached"
        return parts, None

    def _daily(self) -> dict:
        today = dt_util.now().date().isoformat()
        if self.store.data["daily"]["date"] != today:
            self.store.data["daily"] = {"date": today, "parts": 0}
        return self.store.data["daily"]

    async def _finish(self, message: dict, result: str, reason: str | None) -> None:
        message["status"], message["reason"] = result, reason
        if result != SENT:
            self.store.set_error(result, reason or "")
        await self.store.async_save()
