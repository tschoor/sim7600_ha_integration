# Proposal

## Why

Version 1.0 soll ein SMS-Alarm- und Nachrichtenkanal sein, der auch ohne Datenverbindung arbeitet. Dafür reicht 0.3.0 nicht: Eingehende SMS können unbemerkt verloren gehen (sie werden beim Auflisten als gelesen markiert und teils gemeldet, bevor Automationen zuhören), und ein Sendefehler wird weder wiederholt noch dauerhaft angezeigt.

## What Changes

**Empfang**

- Eingehende SMS werden erst gemeldet, wenn Home Assistant vollständig gestartet ist, und nicht doppelt.
- SMS bleiben auf der SIM. Nur bei fast vollem Speicher wird die älteste bereits gemeldete gelöscht.
- Lange SMS werden unterstützt.

**Senden**

- Bis zu 3 Versuche, aber nur, wenn die SMS sicher nicht raus ist. Ein unklares Ergebnis wird gemeldet und nicht wiederholt.
- Mehrere Empfänger als `notify`-Ziele.
- Lange SMS statt der heutigen Grenze von 160 bzw. 70 Zeichen.
- Ein Tageslimit schützt vor SMS-Stürmen und Kosten.

**Betrieb**

- Anzeigen für "SMS bereit", letzten Sendefehler und Speicherbelegung.
- Die Geräteerkennung deckt PID `9011` ab, ohne den Port des Wächters (`ttyUSB2`) zur Auswahl zu empfehlen.
- Die Doku erhält eine Beispiel-Automation für einen Totmannschalter.
- Tests mit simuliertem Modem (inkl. Reset und Timeout) sowie ein Test für Upgrade und Rückweg.

**Bleibt erhalten:** Dienst `sim7600.send_sms`, Ereignis `sim7600_sms_received`, bestehende Entity-IDs. Das Skript `camper-lte-watch` wird nicht geändert.

**Nicht in 1.0:** Anrufe und Sprachansagen (frühestens 1.1), Zustellberichte, Mobilfunkortung (LBS).

**Grenzen:** "Ohne Datenverbindung" heisst nicht "immer". Ohne Mobilfunknetz, ohne Strom, bei hängendem Modem oder gesperrter SIM geht keine SMS raus. Die Integration ist kein zertifiziertes Alarmsystem.

## Capabilities

### New Capabilities

- `sms-receiving`: Eingehende SMS verlustfrei melden, Doppelte erkennen, lange SMS zusammensetzen, SIM-Speicher pflegen.
- `sms-sending`: Senden über Dienst und `notify`-Ziele, lange SMS, Wiederholung, klares Ergebnis, Tageslimit.
- `sms-channel-status`: Anzeigen, ob der Kanal sendebereit ist, was zuletzt schiefging und wie voll der Speicher ist.
- `modem-port-selection`: Gerät erkennen und einen geeigneten AT-Port wählen.

### Modified Capabilities

Keine. Unter `openspec/specs/` gibt es noch keine Specs.

## Impact

- **Code:** `custom_components/sim7600/` (`modem.py`, `pdu.py`, `coordinator.py`, `__init__.py`, `config_flow.py`, `sensor.py`, `manifest.json`, `services.yaml`, `strings.json`, `translations/`), neue `notify`-Plattform.
- **Tests:** `tests/`.
- **Doku:** `README.md`, `CHANGELOG.md`, `docs/SPECIFICATION.md` (veraltet), `docs/arc42/`.
- **System:** Raspberry Pi mit HA Container; das Modem ist zugleich LTE-Uplink. Netzmodus, APN, USB-Modus und Reset werden nicht angefasst.
- **Voraussetzung:** Die Versuche am Gerät (Stufe 0: SMS senden und empfangen) stehen noch aus.

## Alternatives & Risks

*Temporärer Abschnitt; wandert beim Design nach `design.md`.*

**Alternative, noch nicht geprüft:** HA-Integration `sms` (Gammu) statt eigener Integration. Für eigenen Code spricht: GPS und SMS teilen sich einen Port.

**Risiken**

- SMS senden und empfangen ist mit dieser SIM und Firmware nie getestet. Scheitert das, ist der ganze Change hinfällig.
- "Mindestens ein Ereignis" und "keine Doppelten" sind bei einem Absturz zwischen Melden und Speichern nicht beide garantiert.
- Ob nach einem `+CMS ERROR` die SMS "sicher nicht raus" ist, ist nicht belegt.
- `AT+CRESET` durch den Wächter kann ein laufendes Senden abbrechen.

**Offen**

- Was passiert mit der Option `delete_sms`? Sie widerspricht "SMS bleiben auf der SIM".
- Sollen Notrufnummern wie `112` gesperrt und personenbezogene Daten aus den Logs entfernt werden? Beides sind Reviewer-Vorschläge, nicht entschieden.
