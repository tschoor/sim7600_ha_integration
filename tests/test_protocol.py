"""Tests fuer PDU-Kodierung."""

import pytest

from custom_components.sim7600.pdu import decode_deliver, encode_submit

from .fake_modem import DELIVER, deliver


def test_decode_gsm7() -> None:
    """Bekannte DELIVER-PDU mit 7-Bit-Text."""
    sms = decode_deliver(DELIVER)
    assert sms.sender == "+31641600986"
    assert sms.timestamp == "02/08/26,19:37:41+08"
    assert sms.text == "How are you?"
    assert sms.reference is None


def test_decode_unicode_multiline() -> None:
    """UCS2-Text mit Zeilenumbruch und einer Zeile 'OK' bleibt vollstaendig."""
    assert decode_deliver(deliver("Grüße\nOK\n€")).text == "Grüße\nOK\n€"


def test_decode_part() -> None:
    """Referenz, Teilzahl und Nummer aus dem Header."""
    sms = decode_deliver(deliver("abc", concat=(7, 3, 2)))
    assert (sms.reference, sms.total, sms.sequence, sms.text) == (7, 3, 2, "abc")


@pytest.mark.parametrize("pdu", ["zz", "00", "0001000B91"])
def test_decode_unreadable(pdu: str) -> None:
    """Kaputte PDUs werfen ValueError oder IndexError."""
    with pytest.raises((ValueError, IndexError)):
        decode_deliver(pdu)


def test_encode_submit_known_pdu() -> None:
    """Bekanntes Beispiel: 'hellohello' an eine internationale Nummer."""
    [(pdu, length)] = encode_submit("+46708251358", "hellohello")
    assert pdu == "0001000B916407281553F800000AE8329BFD4697D9EC37"
    assert length == len(pdu) // 2 - 1


def _as_deliver(pdu: str) -> str:
    """Den Inhalt einer SUBMIT-PDU als DELIVER verpacken, um ihn zu lesen."""
    data = bytes.fromhex(pdu)[1:]
    address = 2 + (data[2] + 1) // 2 + 2  # erstes Byte, MR, Laenge, Typ, Ziffern
    pid_dcs = data[address : address + 2]
    tail = data[address + 2 :]
    first = 0x04 | (data[0] & 0x40)
    return (
        "00"
        + f"{first:02X}{data[2]:02X}"
        + data[3:address].hex()
        + pid_dcs.hex()
        + "62210121000080"
        + tail.hex()
    )


@pytest.mark.parametrize(
    "text,parts",
    [
        ("a" * 160, 1),
        ("a" * 161, 2),
        ("a" * 152 + "€" + "b" * 100, 2),
        ("x" * 765, 5),
        ("ü€{}" * 100, 5),
        ("Ω✓" * 35, 1),
        ("✓" * 71, 2),
        ("✓" * 66 + "😀" + "✓" * 30, 2),
    ],
)
def test_long_sms_roundtrip(text: str, parts: int) -> None:
    """Alle Teile zusammen ergeben wieder den Text."""
    pdus = encode_submit("+49123", text, reference=9)
    assert len(pdus) == parts
    decoded = [decode_deliver(_as_deliver(pdu)) for pdu, _ in pdus]
    assert "".join(sms.text for sms in decoded) == text
    if parts > 1:
        assert [(s.reference, s.total, s.sequence) for s in decoded] == [
            (9, parts, i) for i in range(1, parts + 1)
        ]


@pytest.mark.parametrize("text", ["x" * 766, "✓" * 336])
def test_too_long(text: str) -> None:
    """Mehr als fuenf Teile werden abgelehnt."""
    with pytest.raises(ValueError):
        encode_submit("+49123", text)
