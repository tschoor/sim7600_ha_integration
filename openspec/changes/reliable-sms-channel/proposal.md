# Proposal

## Why

Version 1.0 soll ein SMS-Alarm- und Nachrichtenkanal sein, der auch ohne Datenverbindung arbeitet. Dafür reicht 0.3.0 nicht: Eingehende SMS können unbemerkt verloren gehen (sie werden beim Auflisten als gelesen markiert und vermutlich teils gemeldet, bevor Automationen zuhören), und ein Sendefehler wird weder wiederholt noch dauerhaft angezeigt. Außerdem soll der SMS-Verlauf in Home Assistant nachlesbar sein, und der heutige `device_tracker` soll entfallen, weil sein Zustand bei synchronisiertem Standort nichts aussagt.

## What Changes

**Empfang**

- Eingehende SMS werden erst gemeldet, wenn Home Assistant vollständig gestartet ist, und nicht doppelt. Nach einem Absturz zwischen Melden und Speichern wird erneut gemeldet.
- SMS bleiben auf der SIM. Nur bei fast vollem Speicher wird die älteste bereits gemeldete (oder beim Upgrade übernommene) gelöscht.
- Lange SMS werden unterstützt.
- **BREAKING:** Die Option `delete_sms` entfällt.
- Beim Upgrade kommen schon gelesene SMS ohne Ereignis in die Liste.

**SMS-Liste in Home Assistant**

- Home Assistant führt eine dauerhafte Liste der SMS mit Zeitstempel, eingehend und ausgehend. Sie übersteht Neustarts.
- Die Liste ist unabhängig von der SIM: Wird dort gelöscht, bleibt der Eintrag in Home Assistant. Einträge verfallen nach einem einstellbaren Höchstalter; die Liste hat höchstens 2000 Einträge.

**Senden**

- Wiederholung konfigurierbar (Vorgabe: bis zu 3 Versuche), aber nur, wenn die SMS sicher nicht gesendet wurde. Ein unklares Ergebnis, auch jede Fehlerantwort nach Übergabe des Textes, wird gemeldet und nicht wiederholt.
- Mehrere Empfänger als `notify`-Ziele.
- Lange SMS statt der heutigen Grenze von 160 bzw. 70 Zeichen.
- Ein konfigurierbares Tageslimit schützt vor SMS-Stürmen und Kosten.
- Senden an Notrufnummern wird gesperrt. Die Sperre ist eine Option (standardmäßig an).

**Standort**

- **BREAKING:** Der `device_tracker` entfällt. Er leitet "zu Hause/abwesend" aus einem Standort ab, der sich mit `zone.home` ändert.
- Ein Positionssensor liefert die Koordinaten. Die bestehende Option `sync_location`, die `zone.home` auf die GPS-Position nachführt, bleibt.
- Automationen, Karten und Personen-Zuordnungen, die den alten Tracker verwenden, müssen angepasst werden. Zonen-Trigger und -Bedingungen, die Koordinaten auswerten, funktionieren mit dem Sensor; die Trigger "betritt/verlässt" für `person` und `device_tracker` und die Personen-Zuordnung nicht.

**Betrieb**

- Anzeigen für "SMS bereit", letzten Sendefehler und Belegung des SIM-Speichers.
- Die Geräteerkennung deckt PID `9011` ab, ohne den Port des Wächters (`camper-lte-watch` auf dem Host im Wohnmobil, `ttyUSB2`) zur Auswahl zu empfehlen.
- Logs enthalten keine Rufnummern, SMS-Texte oder Koordinaten.
- Ein dauerhafter Leser verarbeitet Modemmeldungen.
- Die Doku erhält eine Beispiel-Automation für einen Totmannschalter.
- Tests mit simuliertem Modem (inkl. Reset und Timeout) sowie ein Test für Upgrade und Rückweg.

**Bleibt erhalten:** Dienst `sim7600.send_sms`, Ereignis `sim7600_sms_received`, bestehende Entity-IDs mit Ausnahme des `device_tracker`. Das Skript `camper-lte-watch` wird nicht geändert.

**Nicht in 1.0:** Anrufe und Sprachansagen (frühestens 1.1), Zustellberichte, Mobilfunkortung (LBS).

**Grenzen:** "Ohne Datenverbindung" heißt nicht "immer". Ohne Mobilfunknetz, ohne Strom, bei hängendem Modem oder gesperrter SIM geht keine SMS raus. Die Integration ist kein zertifiziertes Alarmsystem.

## Capabilities

### New Capabilities

- `sms-receiving`: Eingehende SMS melden, ohne dass eine ohne Spur verloren geht, Doppelte erkennen, lange SMS zusammensetzen, SIM-Speicher pflegen.
- `sms-sending`: Senden über Dienst und `notify`-Ziele, lange SMS, Wiederholung, klares Ergebnis, Tageslimit, Notrufsperre.
- `sms-history`: Dauerhafte Liste der ein- und ausgehenden SMS in Home Assistant.
- `sms-channel-status`: Anzeigen, ob der Kanal sendebereit ist, was zuletzt schiefging und wie voll der SIM-Speicher ist.
- `modem-port-selection`: Gerät erkennen und einen geeigneten AT-Port wählen.
- `position-reporting`: Position als Sensor bereitstellen, ohne Anwesenheitszustand.

### Modified Capabilities

Keine. Unter `openspec/specs/` gibt es noch keine Specs.

## Impact

- **Code:** `custom_components/sim7600/` (`modem.py`, `pdu.py`, `coordinator.py`, `__init__.py`, `config_flow.py`, `sensor.py`, `device_tracker.py` (entfällt), `manifest.json`, `services.yaml`, `strings.json`, `translations/`), neue Plattformen `notify` und `binary_sensor`, neuer Dienst `sim7600.get_messages`.
- **Tests:** `tests/`.
- **Daten:** SMS-Texte und Rufnummern liegen dauerhaft in Home Assistant und damit auch in dessen Backups.
- **Doku:** `README.md`, `CHANGELOG.md`, `docs/SPECIFICATION.md` (veraltet), `docs/arc42/`.
- **System:** Raspberry Pi mit HA Container; das Modem ist zugleich LTE-Uplink. Netzmodus, APN, USB-Modus und Reset werden nicht angefasst.
- **Voraussetzung:** Die Versuche am Gerät (Stufe 0: SMS senden und empfangen, Vergleich mit der Gammu-Integration) stehen noch aus.
