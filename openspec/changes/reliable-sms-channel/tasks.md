# Tasks

Code-Pfade ohne Ordner liegen in `custom_components/sim7600/`. Formate, Werte und Namen stehen in `design.md`.

Lokale Prüfung (wie `.github/workflows/ci_cd.yml`): `ruff check .`, `ruff format --check .`, `MYPYPATH=. mypy --config-file .mypy.ini custom_components/sim7600`, `PYTHONPATH=. pytest --import-mode=importlib`. Jede Aufgabengruppe ab 2 endet mit fehlerfreier lokaler Prüfung.

## 1. Stufe 0: Versuche am Gerät (ohne Code)

Offen. Die Aufgaben 2 bis 6 wurden auf Wunsch des Autors vorher und auf Grundlage des Handbuchs umgesetzt.

Regeln aus `CLAUDE.md`: Vor jedem Schritt Risiko und Rückweg nennen und Zustimmung abwarten. Netzmodus, APN, Flugmodus, USB-Modus und Reset nicht ändern. Wächter nicht abschalten. Nur ein Prozess nutzt `ttyUSB3`. Keine Zugangsdaten, PINs oder Rufnummern ins Repo.

Zusätzlich: Die Integration vorher in HA deaktivieren und danach wieder aktivieren.

- [ ] 1.1 HA-Integration `sms` (Gammu) an den drei Kriterien aus `design.md` D9 prüfen und das Ergebnis dort festhalten. Zum Rückweg die Gammu-Integration wieder entfernen. Erfüllt sie alle drei, anhalten und neu entscheiden.
- [ ] 1.2 Nur abfragen: `CGMR`, `CPIN?`, `CREG?`, `CSCA?`, `CPMS?`, `CNMI?`, `CATR?`; mit `CPMS="ME"` und `CMGL` nach SMS im Modemspeicher sehen und den alten `CPMS`-Wert wiederherstellen. Ergebnisse (ohne IMEI und Nummern) in `docs/AT_COMMAND_REFERENCE.md` eintragen.
- [ ] 1.3 Mit 0.3.0 eine kurze SMS mit Umlauten senden und eine empfangen; vom Handy eine lange SMS empfangen. Ergebnis in `docs/AT_COMMAND_REFERENCE.md`. Scheitert Senden oder Empfangen, anhalten.
- [ ] 1.4 Alten Wert von `AT+CNMI?` notieren, `AT+CNMI=2,1,0,0,0` setzen, Test-SMS schicken, prüfen, ob `+CMTI` an `ttyUSB3` ankommt, alten Wert wiederherstellen.
- [ ] 1.5 Die `by-id`-Pfade von `ttyUSB2` und `ttyUSB3` und den in HA gespeicherten Portpfad ansehen (nur lesend); `design.md` D7 bestätigen oder korrigieren.

## 2. Testgrundlage und Transport

- [x] 2.1 `tests/fake_modem.py` neu, aus `FakePort` in `tests/test_protocol.py`: SIM-Speicher, Meldungen mitten in Antworten, Sende-Eingabeaufforderung, Fehlercodes, Zeitüberschreitung, Reset. Antwortet je Befehl, nicht in fester Reihenfolge. `test_protocol.py` nutzt es.
- [x] 2.2 `modem.py`, `__init__.py`: dauerhafter Leser nach D1 mit Start und Stopp, Initialisierung, Neuverbinden. `send_sms` und `get_unread_sms` bleiben in dieser Gruppe erhalten. Tests in `tests/test_modem.py`, `tests/test_protocol.py`: `+CMTI` mitten in `CGPSINFO`, spätes `OK` nach Zeitüberschreitung, `> ` ohne Zeilenende, Reset.
- [x] 2.3 `modem.py`, `coordinator.py`: Rufnummern, SMS-Texte und Koordinaten vor jeder Log-Ausgabe schwärzen (D6). Test in `tests/test_modem.py`: Debug-Log ohne diese Werte.

## 3. SMS-Liste und Empfang

- [x] 3.1 `store.py` neu, `const.py`: Format nach D10, Verfall nach Alter, Höchstzahl 2000, sofortiges Speichern; Vorgaben aus D11 als Konstanten. `__init__.py`: `async_remove_entry` löscht die Datei. Test `tests/test_store.py`: Neustart, Verfall, Höchstzahl, Entfernen.
- [x] 3.2 `pdu.py`, `types.py`: `decode_deliver` liefert zusätzlich Referenz, Teilzahl, Teilnummer und Lesbarkeit. Tests in `tests/test_protocol.py`, auch nicht lesbare PDU.
- [x] 3.3 `receiver.py` neu, `modem.py`, `coordinator.py`, `__init__.py`, `sensor.py`: Auflisten, Wiedererkennen, Zusammensetzen, Melden nach HA-Start, SIM pflegen (D2). Im selben Schritt den SMS-Abruf aus dem Coordinator und `get_unread_sms` entfernen; "Last SMS" liest aus dem Speicher. `tests/test_coordinator.py` anpassen. Test `tests/test_receiver.py`: alle Szenarien aus `specs/sms-receiving/spec.md` außer "Upgrade mit eingeschalteter Option" (5.5) und "Alte und neue SMS auf der SIM" (3.4).
- [x] 3.4 `receiver.py`: erster Start ohne Speicherdatei mit Bestandsübernahme. Test in `tests/test_receiver.py`: gelesene und ungelesene SMS, Abbruch beim ersten Lauf.

## 4. Senden

- [x] 4.1 `pdu.py`: bis zu 5 Teile mit 8-Bit-Referenz (GSM-7 je 153, Unicode je 67 Zeichen), Erweiterungszeichen und Surrogatpaare nicht trennen. Tests in `tests/test_protocol.py`.
- [x] 4.2 `modem.py`: `send_pdu` mit `NotSentError` und `UnknownResultError` statt `send_sms`. Tests in `tests/test_protocol.py` ersetzen die `bool`-Fälle.
- [x] 4.3 `sender.py` neu: Notrufsperre, Tageslimit, Versuche, Ergebnisse nach D4; offene Aufträge beim Start auf `unbekannt`. Test `tests/test_sender.py`: alle Szenarien aus `specs/sms-sending/spec.md` außer "Senden an eingerichteten Empfänger" (5.2), Fehler vor und nach der Übergabe, Abbruch, parallele Aufrufe.
- [x] 4.4 `__init__.py`, `services.yaml`: `send_sms` nutzt `sender.py`; neuer Dienst `get_messages` nach D10. Test `tests/test_services.py`.

## 5. Oberfläche und Upgrade

- [x] 5.1 `config_flow.py`, `const.py`, `coordinator.py`: Subentry `recipient` und Optionen nach D11; `delete_sms` aus Formular und Code entfernen. Tests in `tests/test_config_flow.py`.
- [x] 5.2 `notify.py` neu, `__init__.py`: `Platform.NOTIFY` in `PLATFORMS`; eine Entity je Empfänger. Test `tests/test_notify.py`.
- [x] 5.3 `binary_sensor.py` neu, `sensor.py`, `coordinator.py`, `__init__.py`: `Platform.BINARY_SENSOR` in `PLATFORMS`; Entities nach D11, "SMS Ready" nur aus frischen Antworten, Warnung im Log bei vollem SIM-Speicher, Attribute von "SMS History" vom Recorder ausgeschlossen. Klassenname von "Last SMS" bleibt. Tests in `tests/test_sensor.py`, `tests/test_binary_sensor.py`.
- [x] 5.4 `sensor.py`, `__init__.py`: Positionssensor nach D8; `Platform.DEVICE_TRACKER` entfernen, Tracker (`unique_id` `<entry_id>_GPS`) aus der Registry löschen; `device_tracker.py` und `tests/test_device_tracker.py` löschen. Tests in `tests/test_sensor.py`: gültiger Fix, Fix verloren, noch nie ein Fix.
- [x] 5.5 `config_flow.py` (`MINOR_VERSION = 2`), `__init__.py` (`async_migrate_entry`): `delete_sms` aus `data` und `options` entfernen, Portpfad auf `by-id` umschreiben. Test `tests/test_migration.py`: Daten aus 0.3.0; `version` bleibt 1, `serial_port` zeigt auf dasselbe Gerät, `baud_rate` unverändert.
- [x] 5.6 `manifest.json` (PID `9011`), `config_flow.py`: Portwahl nach D7 (Annahme; 1.5 steht noch aus). Tests in `tests/test_config_flow.py`: nur ein Erkennungsvorschlag, Wächter-Port wird nicht geöffnet, kein zweiter Eintrag.
- [x] 5.7 `strings.json`, `translations/en.json`: Texte für Optionen, Subentries und Dienste. Bestehende Entity-IDs bleiben.
- [x] 5.8 `manifest.json`: `version` `1.0.0`. `hacs.json`: `homeassistant` `2026.10.0` (nur diese Linie ist getestet).

## 6. Dokumentation

- [x] 6.1 `README.md`: Empfänger, Dienste, Optionen, Grenzen (kein zertifiziertes Alarmsystem), SMS-Inhalte in Backups und Recorder, Umstieg vom `device_tracker`, Beispiel-Automation Totmannschalter.
- [x] 6.2 `CHANGELOG.md`: 1.0.0 mit den Breaking Changes (`device_tracker`, `delete_sms`).
- [x] 6.3 `docs/SPECIFICATION.md`: veraltete Teile (Textmodus, Tracker) streichen und für das Verhalten auf die Specs verweisen.
- [x] 6.4 `docs/AT_COMMAND_REFERENCE.md`: PDU-Modus, `CMGL`, `CPMS`, `CNMI` mit den Befunden aus 1.2 bis 1.4.
- [x] 6.5 `docs/arc42/01_intro_goals.md` (Ziele, keine Telefonie in 1.0), `docs/arc42/08_concepts.md` (Transport, Speicher), neu `docs/arc42/09_decisions.md` und `docs/arc42/11_risks.md` aus `design.md`.
- [x] 6.6 `CLAUDE.md`: Stand und nächsten Schritt nachführen.

## 7. Abnahme

- [x] 7.1 Die lokale Prüfung läuft ohne Fehler.
- [x] 7.2 Am Gerät, nach Zustimmung: HA-Backup erstellen, Update einspielen, kurze und lange SMS senden, eine SMS während eines HA-Neustarts empfangen und das Ereignis prüfen.
- [ ] 7.3 Am Gerät, nach Zustimmung: auf 0.3.0 zurückgehen (lädt, sendet, Tracker vorhanden), Speicherdatei umbenennen und erneut upgraden.
- [ ] 7.4 Senden ohne Datenverbindung prüfen: am Gerät nur, wenn die Verbindung ohne Netz- oder APN-Änderung ausfällt (z. B. Datenvolumen erschöpft); sonst gilt der Test mit simuliertem Modem als Nachweis.
