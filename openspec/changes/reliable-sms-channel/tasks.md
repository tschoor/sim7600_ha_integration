# Tasks

Pfade ohne Ordner liegen in `custom_components/sim7600/`.

Lokale Prüfung ("CI-Prüfung"): `ruff check .`, `ruff format --check .`, `mypy custom_components/sim7600`, `safety check`, `PYTHONPATH=. pytest`.

## 1. Stufe 0: Versuche am Gerät (ohne Code)

Regeln aus `CLAUDE.md`: Vor jedem Schritt Risiko und Rückweg nennen und Zustimmung abwarten. Netzmodus, APN, Flugmodus, USB-Modus und Reset nicht ändern. Watchdog nicht abschalten. Nur ein Prozess nutzt `ttyUSB3` (Integration vorher in HA deaktivieren, danach wieder aktivieren). Keine Rufnummern oder PINs ins Repo.

- [ ] 1.1 HA-Integration `sms` (Gammu) gegen Bedarf und GPS auf demselben Port vergleichen; Ergebnis in `design.md` D9 festhalten. Deckt sie den Bedarf, hier anhalten und neu entscheiden.
- [ ] 1.2 Nur abfragen: `CGMR`, `CPIN?`, `CREG?`, `CSCA?`, `CPMS?`, `CNMI?`, `CATR?`; Ergebnisse (ohne IMEI und Nummern) in `docs/AT_COMMAND_REFERENCE.md`.
- [ ] 1.3 SMS senden und empfangen, mit Umlauten und als lange SMS. Scheitert das, anhalten.
- [ ] 1.4 Prüfen, ob `+CMTI` an `ttyUSB3` ankommt; geänderte Werte zurücksetzen.
- [ ] 1.5 USB-Schnittstellennummern von `ttyUSB2` und `ttyUSB3` feststellen (nur lesend); `design.md` D7 bestätigen oder korrigieren.

## 2. Testgrundlage und Transport

- [ ] 2.1 `tests/fake_modem.py` neu: simuliertes Modem mit SIM-Speicher, Meldungen mitten in Antworten, Sende-Eingabeaufforderung, Fehlercodes, Zeitüberschreitung, Reset. Grundlage für alle weiteren Tests.
- [ ] 2.2 `modem.py`: dauerhafter Leser, ein Befehl gleichzeitig, Meldungen in eine Warteschlange, Neuverbinden, Initialisierung nach jedem Verbinden (D1). Tests in `tests/test_modem.py`, `tests/test_protocol.py`; Prüfung: eine `+CMTI` mitten in `CGPSINFO` verfälscht keine Antwort.
- [ ] 2.3 `modem.py`, `coordinator.py`: PDUs und Koordinaten vor jedem Log schwärzen (D6). Test: Log im Debug-Modus enthält weder Nummer noch Text noch Koordinaten.
- [ ] 2.4 `coordinator.py`: SMS-Abruf herauslösen, GPS und Status unverändert. `tests/test_coordinator.py`, `tests/test_gps.py`, `tests/test_location.py` anpassen.

## 3. SMS-Speicher und Empfang

- [ ] 3.1 `store.py` neu: Liste, Merker bekannter SMS, Tageszähler, letzter Fehler, Verfall nach Alter, sofortiges Speichern (D3). Test `tests/test_store.py`: Neustart und Verfall.
- [ ] 3.2 `pdu.py`: Teilkennung langer SMS beim Dekodieren liefern, nicht lesbare Inhalte kennzeichnen. `types.py` erweitern. Tests in `tests/test_protocol.py`.
- [ ] 3.3 `receiver.py` neu: Auflisten, Wiedererkennen, Zusammensetzen (1 h), Melden erst nach HA-Start, SIM pflegen (D2). `__init__.py` startet ihn. Test `tests/test_receiver.py`: jedes Szenario aus `specs/sms-receiving/spec.md`, inkl. Absturz zwischen Melden und Speichern.
- [ ] 3.4 `receiver.py`: Bestandsübernahme beim ersten Start nach dem Upgrade. Test mit gelesenen und ungelesenen SMS.

## 4. Senden

- [ ] 4.1 `pdu.py`: lange SMS in bis zu 5 Teile mit Teilkennung kodieren (GSM-7 und Unicode, Erweiterungszeichen nicht trennen). Tests in `tests/test_protocol.py`.
- [ ] 4.2 `sender.py` neu: Notrufsperre, Tageslimit, Versuche, Ergebnisse nach D4; offene Aufträge beim Start auf `unbekannt`. Test `tests/test_sender.py`: jedes Szenario aus `specs/sms-sending/spec.md`, Fehler vor und nach Übergabe.
- [ ] 4.3 `__init__.py`, `services.yaml`: `send_sms` nutzt `sender.py`; neuer Dienst `get_messages` mit Antwort, Filter nach Richtung und Zeitraum. Test `tests/test_services.py`.

## 5. Oberfläche

- [ ] 5.1 `config_flow.py`, `const.py`: Empfänger als Subentries; Optionen für Versuche, Tageslimit, Höchstalter, Notrufsperre; `delete_sms` entfernen. Tests in `tests/test_config_flow.py`.
- [ ] 5.2 `notify.py` neu: eine Entity je Empfänger. Test `tests/test_notify.py`.
- [ ] 5.3 `binary_sensor.py` neu ("SMS bereit"), `sensor.py`: letzter Sendefehler, Speicherbelegung, letzte 5 Einträge (vom Recorder ausgeschlossen). "Last SMS" behält seine Entity-ID. Tests in `tests/test_sensor.py`.
- [ ] 5.4 `sensor.py`: Positionssensor (D8). `device_tracker.py` und `tests/test_device_tracker.py` löschen.
- [ ] 5.5 `__init__.py`: Migration (Nebenversion), `delete_sms` verwerfen, Tracker aus der Registry entfernen. Test `tests/test_migration.py`: Upgrade von 0.3.0-Daten; Eintrag bleibt für 0.3.0 ladbar.
- [ ] 5.6 `manifest.json` (PID `9011`), `config_flow.py`: Portwahl nach D7 mit den Werten aus 1.5. Tests: nur ein Angebot, Watchdog-Port wird nicht geöffnet, kein zweiter Eintrag.
- [ ] 5.7 `strings.json`, `translations/en.json`: Texte für neue Optionen, Subentries, Entities und Dienste.
- [ ] 5.8 `hacs.json`: Mindestversion von Home Assistant für Config Subentries eintragen.

## 6. Dokumentation

- [ ] 6.1 `README.md`: Empfänger, Dienste, Optionen, Grenzen (kein zertifiziertes Alarmsystem), SMS-Inhalte in Backups, Umstieg vom `device_tracker`, Beispiel-Automation Totmannschalter.
- [ ] 6.2 `CHANGELOG.md`: 1.0.0 mit den Breaking Changes (`device_tracker`, `delete_sms`).
- [ ] 6.3 `docs/SPECIFICATION.md`: auf Verweise und aktuelles Verhalten kürzen; sie ist veraltet (Textmodus, Tracker).
- [ ] 6.4 `docs/AT_COMMAND_REFERENCE.md`: PDU-Modus, `CMGL`, `CPMS`, `CNMI` nach Stand aus 1.2.
- [ ] 6.5 `docs/arc42/01_intro_goals.md` (Ziele, keine Telefonie in 1.0), `docs/arc42/08_concepts.md` (Transport, Speicher), neu `docs/arc42/09_decisions.md` und `docs/arc42/11_risks.md` aus `design.md`.
- [ ] 6.6 `CLAUDE.md`: Stand und nächsten Schritt nachführen.

## 7. Abnahme

- [ ] 7.1 CI-Prüfung vollständig grün.
- [ ] 7.2 Am Gerät, nach Zustimmung: HA-Backup, Update, SMS-Alarm ohne Datenverbindung der HA (ohne Netz- oder APN-Änderung, sonst nur per Test belegen), Empfang nach HA-Neustart.
- [ ] 7.3 Am Gerät, nach Zustimmung: Rückweg auf 0.3.0 und erneutes Upgrade.
