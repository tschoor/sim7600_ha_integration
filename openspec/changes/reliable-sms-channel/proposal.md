# Proposal

## Why

Version 1.0 soll ein SMS-Alarm- und Nachrichtenkanal sein, der auch ohne Datenverbindung arbeitet. Dafür reicht 0.3.0 nicht: Eingehende SMS können unbemerkt verloren gehen (sie werden beim Auflisten als gelesen markiert und teils gemeldet, bevor Automationen zuhören), und ein Sendefehler wird weder wiederholt noch dauerhaft angezeigt.

## What Changes

**Empfang**

- Eingehende SMS werden erst gemeldet, wenn Home Assistant vollständig gestartet ist, und nicht doppelt. Nach einem Absturz zwischen Melden und Speichern wird lieber erneut gemeldet.
- SMS bleiben auf der SIM. Nur bei fast vollem Speicher wird die älteste bereits gemeldete gelöscht.
- Lange SMS werden unterstützt.
- **BREAKING:** Die Option `delete_sms` entfällt.
- Beim Upgrade kommen schon gelesene SMS ohne Ereignis in die Liste.

**SMS-Speicher in Home Assistant**

- Home Assistant führt eine dauerhafte, vollständige Liste der SMS mit Zeitstempel, eingehend und ausgehend. Sie übersteht Neustarts.
- Die Liste ist unabhängig von der SIM: Wird dort gelöscht, bleibt der Eintrag in Home Assistant. Das Vorgehen auf der SIM ändert sich dadurch nicht. Einträge verfallen nach einem einstellbaren Höchstalter.

**Senden**

- Wiederholung konfigurierbar (Vorgabe: bis zu 3 Versuche), aber nur, wenn die SMS sicher nicht raus ist. Ein unklares Ergebnis, auch jede Fehlerantwort nach Übergabe des Textes, wird gemeldet und nicht wiederholt.
- Mehrere Empfänger als `notify`-Ziele.
- Lange SMS statt der heutigen Grenze von 160 bzw. 70 Zeichen.
- Ein konfigurierbares Tageslimit schützt vor SMS-Stürmen und Kosten.
- Senden an Notrufnummern wird gesperrt. Die Sperre ist eine Option (Vorschlag: standardmäßig an).

**Standort**

- **BREAKING:** Der `device_tracker` entfällt. Er leitet "zu Hause/abwesend" aus einem Standort ab, der mit `zone.home` mitwandert.
- Ein Positionssensor liefert die Koordinaten. Die Synchronisierung des HA-Standorts bleibt.
- Beim Upgrade müssen Automationen, Karten und Personen-Zuordnungen auf den alten Tracker angepasst werden. Die neuen Zonen-Trigger ("betritt/verlässt") und die Personen-Zuordnung gibt es für den Sensor nicht.

**Betrieb**

- Anzeigen für "SMS bereit", letzten Sendefehler und Speicherbelegung.
- Die Geräteerkennung deckt PID `9011` ab, ohne den Port des Wächters (`ttyUSB2`) zur Auswahl zu empfehlen.
- Die Doku erhält eine Beispiel-Automation für einen Totmannschalter.
- Tests mit simuliertem Modem (inkl. Reset und Timeout) sowie ein Test für Upgrade und Rückweg.

**Bleibt erhalten:** Dienst `sim7600.send_sms`, Ereignis `sim7600_sms_received`, bestehende Entity-IDs mit Ausnahme des `device_tracker`. Das Skript `camper-lte-watch` wird nicht geändert.

**Nicht in 1.0:** Anrufe und Sprachansagen (frühestens 1.1), Zustellberichte, Mobilfunkortung (LBS).

**Grenzen:** "Ohne Datenverbindung" heisst nicht "immer". Ohne Mobilfunknetz, ohne Strom, bei hängendem Modem oder gesperrter SIM geht keine SMS raus. Die Integration ist kein zertifiziertes Alarmsystem.

## Capabilities

### New Capabilities

- `sms-receiving`: Eingehende SMS verlustfrei melden, Doppelte erkennen, lange SMS zusammensetzen, SIM-Speicher pflegen.
- `sms-sending`: Senden über Dienst und `notify`-Ziele, lange SMS, Wiederholung, klares Ergebnis, Tageslimit, Notrufsperre.
- `sms-history`: Dauerhafte Liste aller ein- und ausgehenden SMS in Home Assistant.
- `sms-channel-status`: Anzeigen, ob der Kanal sendebereit ist, was zuletzt schiefging und wie voll der Speicher ist.
- `modem-port-selection`: Gerät erkennen und einen geeigneten AT-Port wählen.
- `position-reporting`: Position als Sensor bereitstellen, ohne Anwesenheitszustand.

### Modified Capabilities

Keine. Unter `openspec/specs/` gibt es noch keine Specs.

## Impact

- **Code:** `custom_components/sim7600/` (`modem.py`, `pdu.py`, `coordinator.py`, `__init__.py`, `config_flow.py`, `sensor.py`, `device_tracker.py` (entfällt), `manifest.json`, `services.yaml`, `strings.json`, `translations/`), neue `notify`-Plattform.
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
- Nach einem Absturz zwischen Melden und Speichern kann eine Automation zweimal laufen.
- Weil nach Übergabe des Textes nie wiederholt wird, bleiben manche echte Netzfehler ohne zweiten Versuch.
- `AT+CRESET` durch den Wächter kann ein laufendes Senden abbrechen.
- Eine vollständige Liste passt nicht in Entity-Attribute: Sie wächst unbegrenzt, und der Recorder speichert Attribute nur bis 16 KB. Form der Anzeige und Aufbewahrung werden im Design entschieden.

**Offen**

- Sollen personenbezogene Daten aus den Logs entfernt werden? Reviewer-Vorschlag, nicht entschieden.

**Standort, entschieden:** `device_tracker` durch Positionssensor ersetzen.

- Nicht gewählt: Tracker als Option (behält zwei Wege zum selben Standort und den irreführenden Zustand, sobald Synchronisierung und Tracker an sind).
- Nicht gewählt: Tracker an `sync_location` koppeln (Verhalten hängt unsichtbar an einer anderen Option).
- In Kauf genommen: Bei ausgeschalteter Synchronisierung und fester Heimzone ging mit dem Tracker ein sinnvoller Zustand verloren.
