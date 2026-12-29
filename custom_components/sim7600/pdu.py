"""Kodierung und Dekodierung von SMS im PDU-Format (3GPP TS 23.040 / 23.038)."""

from __future__ import annotations

from .types import Deliver

MAX_PARTS = 5

GSM7 = (
    "@£$¥èéùìòÇ\nØø\rÅåΔ_ΦΓΛΩΠΨΣΘΞ\x1bÆæßÉ !\"#¤%&'()*+,-./0123456789:;<=>?"
    "¡ABCDEFGHIJKLMNOPQRSTUVWXYZÄÖÑÜ§¿abcdefghijklmnopqrstuvwxyzäöñüà"
)
GSM7_EXT = {
    0x0A: "\f",
    0x14: "^",
    0x28: "{",
    0x29: "}",
    0x2F: "\\",
    0x3C: "[",
    0x3D: "~",
    0x3E: "]",
    0x40: "|",
    0x65: "€",
}
_GSM7_EXT_REVERSE = {char: code for code, char in GSM7_EXT.items()}
ESCAPE = 0x1B


def _unpack7(data: bytes, count: int, skip_bits: int = 0) -> list[int]:
    bits = int.from_bytes(data, "little") >> skip_bits
    return [(bits >> (7 * i)) & 0x7F for i in range(count)]


def _pack7(septets: list[int]) -> bytes:
    bits = 0
    for i, value in enumerate(septets):
        bits |= value << (7 * i)
    return bits.to_bytes((7 * len(septets) + 7) // 8, "little")


def _decode_gsm7(septets: list[int]) -> str:
    result: list[str] = []
    escaped = False
    for value in septets:
        if escaped:
            result.append(GSM7_EXT.get(value, " "))
            escaped = False
        elif value == ESCAPE:
            escaped = True
        else:
            result.append(GSM7[value])
    return "".join(result)


def _encode_gsm7(text: str) -> list[int] | None:
    septets: list[int] = []
    for char in text:
        if char in _GSM7_EXT_REVERSE:
            septets += [ESCAPE, _GSM7_EXT_REVERSE[char]]
        elif char != "\x1b" and char in GSM7:
            septets.append(GSM7.index(char))
        else:
            return None
    return septets


def _swapped(data: bytes) -> str:
    """Halbbyte-vertauschte BCD-Ziffern lesen."""
    digits = "".join(f"{b & 0x0F:X}{b >> 4:X}" for b in data)
    return digits.rstrip("F")


def _concatenation(udh: bytes) -> tuple[int, int, int] | None:
    """(Referenz, Teilzahl, Teilnummer) aus dem User Data Header."""
    pos = 0
    while pos + 1 < len(udh):
        element, size = udh[pos], udh[pos + 1]
        data = udh[pos + 2 : pos + 2 + size]
        if element == 0x00 and len(data) == 3:
            return data[0], data[1], data[2]
        if element == 0x08 and len(data) == 4:
            return int.from_bytes(data[:2], "big"), data[2], data[3]
        pos += 2 + size
    return None


def decode_deliver(pdu: str) -> Deliver:
    """Empfangene SMS zerlegen."""
    data = bytes.fromhex(pdu)
    pos = 1 + data[0]  # SMSC ueberspringen
    first = data[pos]
    if first & 0x03 != 0:
        raise ValueError("not an SMS-DELIVER PDU")
    pos += 1

    digits, address_type = data[pos], data[pos + 1]
    pos += 2
    raw = data[pos : pos + (digits + 1) // 2]
    pos += len(raw)
    if address_type & 0x70 == 0x50:  # alphanumerischer Absender
        sender = _decode_gsm7(_unpack7(raw, digits * 4 // 7))
    else:
        sender = _swapped(raw)
        if address_type & 0x70 == 0x10:
            sender = f"+{sender}"

    dcs = data[pos + 1]
    pos += 2
    stamp = data[pos : pos + 7]
    pos += 7
    values = [f"{b & 0x0F}{b >> 4}" for b in stamp[:6]]
    zone = f"{stamp[6] & 0x07}{stamp[6] >> 4}"
    sign = "-" if stamp[6] & 0x08 else "+"
    timestamp = "{}/{}/{},{}:{}:{}".format(*values) + sign + zone

    length = data[pos]
    body = data[pos + 1 :]
    header = body[0] + 1 if first & 0x40 else 0  # User Data Header

    if dcs & 0x0C == 0x08:
        text = body[header:length].decode("utf-16-be", errors="replace")
    elif dcs & 0x0C == 0x04:
        text = body[header:length].decode("latin-1")
    else:
        skipped = (header * 8 + 6) // 7
        septets = _unpack7(body, length - skipped, skipped * 7)
        text = _decode_gsm7(septets)

    concat = _concatenation(body[1:header]) if header else None
    if concat and not 1 <= concat[2] <= concat[1]:
        concat = None
    return Deliver(sender, timestamp, text, *(concat or (None, 1, 1)))


def _split(units: list[list[int]], limit: int) -> list[list[int]]:
    """Zeichen auf Teile verteilen, ohne eines zu zerschneiden."""
    parts: list[list[int]] = [[]]
    for unit in units:
        if len(parts[-1]) + len(unit) > limit:
            parts.append([])
        parts[-1] += unit
    return parts


def _submit(
    number: str, first: int, dcs: int, length: int, payload: bytes
) -> tuple[str, int]:
    international = number.startswith("+")
    digits = number.lstrip("+")
    padded = digits + "F" * (len(digits) % 2)
    address = "".join(padded[i + 1] + padded[i] for i in range(0, len(padded), 2))
    tpdu = (
        f"{first:02X}00{len(digits):02X}{'91' if international else '81'}{address}"
        f"00{dcs:02X}{length:02X}{payload.hex().upper()}"
    )
    return "00" + tpdu, len(tpdu) // 2


def encode_submit(number: str, text: str, reference: int = 0) -> list[tuple[str, int]]:
    """SMS zum Versand kodieren: je Teil (PDU als Hex, Laenge fuer AT+CMGS).

    ValueError, wenn der Text mehr als MAX_PARTS Teile braucht.
    """
    septets = _encode_gsm7(text)
    if septets is not None:
        if len(septets) <= 160:
            return [_submit(number, 0x01, 0x00, len(septets), _pack7(septets))]
        units = [_encode_gsm7(char) or [] for char in text]
        chunks = _split(units, 153)
    else:
        payload = text.encode("utf-16-be")
        if len(payload) <= 140:
            return [_submit(number, 0x01, 0x08, len(payload), payload)]
        chunks = _split([list(char.encode("utf-16-be")) for char in text], 134)

    if len(chunks) > MAX_PARTS:
        raise ValueError(f"message needs more than {MAX_PARTS} SMS")

    result = []
    for index, chunk in enumerate(chunks, 1):
        udh = bytes([5, 0, 3, reference & 0xFF, len(chunks), index])
        if septets is not None:
            # 1 Fuellbit hinter dem 6-Byte-Header, Header zaehlt 7 Septette
            bits = sum(value << (7 * i) for i, value in enumerate(chunk)) << 1
            data = bits.to_bytes((7 * len(chunk) + 8) // 8, "little")
            result.append(_submit(number, 0x41, 0x00, len(chunk) + 7, udh + data))
        else:
            data = udh + bytes(chunk)
            result.append(_submit(number, 0x41, 0x08, len(data), data))
    return result
