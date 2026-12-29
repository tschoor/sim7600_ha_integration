# Proposal

## Why

Version 1.0 soll ein SMS-Alarm- und Nachrichtenkanal sein, der auch ohne Datenverbindung arbeitet. Dafür reicht 0.3.0 nicht: Eingehende SMS können unbemerkt verloren gehen (sie werden beim Auflisten als gelesen markiert und teils gemeldet, bevor Automationen zuhören), und ein Sendefehler wird weder wiederholt noch dauerhaft angezeigt.

## What Changes

**Empfang**

- Eingehende SMS werden erst gemeldet, wenn Home Assistant vollständig gestartet ist, und nicht doppelt.
- SMS bleiben auf der SIM. Nur bei fast vollem Speicher wird die älteste bereits gemeldete gelöscht.
- Lange SMS werden unterstützt.

**SMS-Speicher in Home Assistant**

- Home Assistant führt eine dauerhafte, vollständige Liste der SMS mit Zeitstempel, eingehend und ausgehend. Sie übersteht Neustarts.
- Die Liste ist unabhängig von der SIM: Wird dort gelöscht, bleibt der Eintrag in Home Assistant. Das Vorgehen auf der SIM ändert sich dadurch nicht.

**Senden**

- Wiederholung konfigurierbar (Vorgabe: bis zu 3 Versuche), aber nur, wenn die SMS sicher nicht raus ist. Ein unklares Ergebnis wird gemeldet und nicht wiederholt.
- Mehrere Empfänger als `notify`-Ziele.
- Lange SMS statt der heutigen Grenze von 160 bzw. 70 Zeichen.
- Ein konfigurierbares Tageslimit schützt vor SMS-Stürmen und Kosten.
- Senden an Notrufnummern wird gesperrt. Die Sperre ist eine Option (Vorschlag: standardmäßig an).

**Betrieb**

- Anzeigen für "SMS bereit", letzten Sendefehler und Speicherbelegung.
- Die Geräteerkennung deckt PID `9011` ab, ohne den Port des Wächters (`ttyUSB2`) zur Auswahl zu empfehlen.
- Die Doku erhält eine Beispiel-Automation für einen Totmannschalter.
- Tests mit simuliertem Modem (inkl. Reset und Timeout) sowie ein Test für Upgrade und Rückweg.

**Bleibt erhalten:** Dienst `sim7600.send_sms`, Ereignis `sim7600_sms_received`, bestehende Entity-IDs (Ausnahme möglich: `device_tracker`, siehe offene Standort-Frage). Das Skript `camper-lte-watch` wird nicht geändert.

**Nicht in 1.0:** Anrufe und Sprachansagen (frühestens 1.1), Zustellberichte, Mobilfunkortung (LBS).

**Grenzen:** "Ohne Datenverbindung" heisst nicht "immer". Ohne Mobilfunknetz, ohne Strom, bei hängendem Modem oder gesperrter SIM geht keine SMS raus. Die Integration ist kein zertifiziertes Alarmsystem.

## Capabilities

### New Capabilities

- `sms-receiving`: Eingehende SMS verlustfrei melden, Doppelte erkennen, lange SMS zusammensetzen, SIM-Speicher pflegen.
- `sms-sending`: Senden über Dienst und `notify`-Ziele, lange SMS, Wiederholung, klares Ergebnis, Tageslimit, Notrufsperre.
- `sms-history`: Dauerhafte Liste aller ein- und ausgehenden SMS in Home Assistant.
- `sms-channel-status`: Anzeigen, ob der Kanal sendebereit ist, was zuletzt schiefging und wie voll der Speicher ist.
- `modem-port-selection`: Gerät erkennen und einen geeigneten AT-Port wählen.

### Modified Capabilities

Keine. Unter `openspec/specs/` gibt es noch keine Specs.

## Impact

- **Code:** `custom_components/sim7600/` (`modem.py`, `pdu.py`, `coordinator.py`, `__init__.py`, `config_flow.py`, `sensor.py`, `manifest.json`, `services.yaml`, `strings.json`, `translations/`), neue `notify`-Plattform.
- **Tests:** `tests/`.
- **Daten:** SMS-Texte und Rufnummern liegen dauerhaft in Home Assistant und damit auch in dessen Backups.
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
- Eine vollständige Liste passt nicht in Entity-Attribute: Sie wächst unbegrenzt, und der Recorder speichert Attribute nur bis 16 KB. Form der Anzeige und Aufbewahrung werden im Design entschieden.

**Offen**

- Was passiert mit der Option `delete_sms`? Sie widerspricht "SMS bleiben auf der SIM".
- Sollen personenbezogene Daten aus den Logs entfernt werden? Reviewer-Vorschlag, nicht entschieden.

**Offen: Standort (Vorschlag des Autors: `device_tracker` durch Positionssensor ersetzen)**

Befund am Code und an Home Assistant 2026.10.4, nicht am Gerät getestet:

- Der `device_tracker` leitet seinen Zustand aus den Zonen ab. Mit `sync_location` (Vorgabe: an) wandert `zone.home` mit dem Modem, im Stand heisst der Zustand also immer "zu Hause".
- Während der Fahrt kann er kurz "abwesend" zeigen, weil der Zustand berechnet wird, bevor `zone.home` nachgezogen ist. Als Anwesenheitssignal ist er damit unbrauchbar.
- Gegenargument: Bei ausgeschaltetem `sync_location` und fester Heimzone (z. B. "Wohnmobil steht vor dem Haus") ist der Zustand sinnvoll. Andere HACS-Nutzer könnten ihn so verwenden.
- Ein Sensor mit `latitude`/`longitude` funktioniert weiter mit den klassischen Zonen-Triggern und -Bedingungen. Verloren gehen die neuen Zonen-Trigger ("betritt/verlässt") und die Zuordnung zu einer Person, beides nur für `person` und `device_tracker`.

| Variante | Mechanik | Nachteil | Scheitert, wenn |
|---|---|---|---|
| A: Ersetzen | Nur ein Positionssensor; `device_tracker` entfällt. **BREAKING** | Automationen und Personen-Zuordnung auf dem Tracker brechen | jemand Anwesenheit oder Zonen-Trigger braucht |
| B: Sensor, Tracker als Option | Sensor immer; Tracker einschaltbar, bei Neuinstallation aus, beim Upgrade unverändert | Zwei Wege zum selben Standort, mehr Tests | beide Optionen (Tracker und `sync_location`) an sind |
| C: Kopplung an `sync_location` | Sensor immer; Tracker nur, wenn `sync_location` aus ist. **BREAKING** | Verhalten hängt unsichtbar an einer anderen Option | jemand beides will |

