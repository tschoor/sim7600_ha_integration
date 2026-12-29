# Goldfish Annotated Review Report

Status: resolved

Entscheidungen: E1 Dauerleser bleibt in 1.0; E2 Höchstzahl 2000; E3 keine Sperrzeit; E4 beides bleibt im Change. Alle PROPOSE FIX übernommen. Nach den Änderungen kein erneutes Review.

**Target:** `openspec/changes/reliable-sms-channel/`
**Active Scope Files:** `proposal.md`, `design.md`, `tasks.md`, `specs/*/spec.md` (alle unter dem Zielordner)
**Quelle der Befunde:** `consolidated_review_report.md` und die Stufenberichte. Am Bundle ist noch nichts geändert.

## Deine Entscheidungen (zuerst)

Die Kritik stützt sich auf den Text. Die Gründe für den heutigen Stand sind deine Entscheidungen.

### E1: Dauerleser in 1.0? (B1, Blocker)
- **AI Suggestion:** ESCALATE. Mein Rat: auf 1.1 verschieben.
- **Behalten:** Anrufe in 1.1 brauchen ihn. Preis: Umbau von funktionierendem GPS und Status, mehr Fehlerfälle. Scheitert, wenn Meldungen an einem anderen Port ankommen; dann bringt er in 1.0 nichts.
- **Verschieben:** Weiter ein Befehl nach dem anderen, SMS im Abfrageintervall auflisten. Preis: bis zu 60 s Verzögerung, Umbau kommt mit den Anrufen. `design.md` D1, Goals, Diagramm und `tasks.md` 2.2 werden gekürzt.

### E2: Feste Höchstzahl für die SMS-Liste? (A9)
- **AI Suggestion:** ESCALATE. Du hast "nach Alter" statt "nach Anzahl" gewählt.
- **Zusätzliche Grenze 2000 Einträge, ohne Option:** Datei bleibt klein; bei einer SMS-Flut fallen alte Einträge früher raus.
- **Nur Alter:** Liste und Schreiblast wachsen mit fremden SMS; als Risiko benennen.

### E3: Sperrzeit gegen Sensorsturm? (A8)
- **AI Suggestion:** ESCALATE. Steht im Brief (M5), aber nicht unter "Festgelegt".
- **Keine Sperrzeit:** Risiko benennen; ein Sturm kann das Tageslimit vor dem echten Alarm verbrauchen.
- **Sperrzeit:** gleicher Text an gleiche Nummer innerhalb von 10 Minuten wird abgelehnt; unterdrückt auch gewollte Wiederholungen.

### E4: SMS-Liste und Tracker-Ersatz im selben Change (A11)
- **AI Suggestion:** ESCALATE für den Umfang (du hast beides verlangt), PROPOSE FIX für die fehlende Begründung.
- **Proposed Edit:** `proposal.md` "Why", anhängen: "Außerdem soll der SMS-Verlauf in Home Assistant nachlesbar sein, und der heutige `device_tracker` soll entfallen, weil sein Zustand bei synchronisiertem Standort nichts aussagt."

## Vorgeschlagene Korrekturen (PROPOSE FIX)

### B2 Phasen und Plattformen (Blocker)
`tasks.md`:
- 2.4 streichen; das Herauslösen des SMS-Abrufs wandert in 3.3, damit der Empfang nie fehlt.
- 5.2 und 5.3: `Platform.NOTIFY` bzw. `Platform.BINARY_SENSOR` in `PLATFORMS` (`__init__.py`) eintragen.
- 5.4: `Platform.DEVICE_TRACKER` entfernen und den Tracker (`unique_id` `<entry_id>_GPS`) im selben Schritt aus der Registry löschen.
- Kopf: "Jede Aufgabengruppe endet mit fehlerfreier lokaler Prüfung."

### B3 Speicher und Dienst (Blocker)
`design.md`, neu "D10: Datenformat":
- `Store` mit Schlüssel `sim7600.<entry_id>`, Version 1, sofort mit `async_save`.
- `messages`: `id`, `direction` (`in`/`out`), `number`, `text`, `time` (ISO 8601 mit Zone; eingehend Netzzeit), `added`, `status` (`offen`/`gemeldet`/`bestand`/`gesendet`/`fehler`/`unbekannt`), `reason`.
- `seen`: SHA-256 der PDU → `state`; lebt, solange die PDU auf der SIM liegt. Ersetzt in D2 die Wiedererkennung über Absender, Zeit und Text (gilt auch für nicht lesbare SMS).
- `open_parts` (mit Ersteingang), `daily` (`date`, `parts`), `last_error`.
- `get_messages`: optional `direction`, `since`, `until`; Antwort `{"messages": [...]}`, neueste zuerst, `SupportsResponse.ONLY`.

### B4 Transport (Blocker; Umfang hängt an E1)
`design.md` D1, ergänzen:
- `send_command` bleibt. Bei Timeout oder Abbruch wird der Port verworfen, nach fehlender Eingabeaufforderung vorher `ESC` gesendet.
- Initialisierung: `AT+CMGF=0`, `AT+CPMS="SM","SM","SM"`, bei Dauerleser `AT+CNMI=2,1,0,0,0` (Werte in Stufe 0 prüfen); nach jedem Verbinden und in jedem Abfragezyklus, ohne den Befehlslock doppelt zu nehmen.
- Nur bei Dauerleser: Meldungen sind `+CMTI`, `RING`, `+CLIP`, `+CRING`, `NO CARRIER`, `SMS DONE`, `PB DONE`, `RDY`, sowie `+CPIN:`/`+CREG:` ohne passende laufende Abfrage. Neuverbinden mit 1, 2, 4 … höchstens 60 s.
- `tests/fake_modem.py` entsteht aus `FakePort` in `tests/test_protocol.py` und ersetzt ihn.

### B5 Sendeablauf (Blocker)
`design.md` D4, ergänzen (und gleichlautend `sms-sending`):
- `modem.send_pdu` wirft `NotSentError` (vor der Übergabe) oder `UnknownResultError` (danach, mit Code). Die Übergabe beginnt mit dem ersten geschriebenen PDU-Byte.
- Wiederholt wird nur, solange noch kein Teil des Auftrags übergeben wurde. Pause 5 s; Zeitlimit 10 s für die Eingabeaufforderung, 60 s für das Ergebnis.
- Ein Teil zählt ab seiner Übergabe für das Tageslimit und wird davor gespeichert; nichts wird zurückgebucht.
- Aufträge laufen nacheinander. Abbruch des Aufrufs: `unbekannt`, falls schon übergeben, sonst `Fehler`.
- Notrufsperre: Leerzeichen, `/ ( ) - .` entfernen, dann exakter Vergleich mit `110`, `112`, `911`, `999`.
- Fehlt vor der Übergabe die Netzanmeldung, gilt der Versuch als nicht gesendet und wird wiederholt (nur falls Stufe 0 den Wert als verlässlich zeigt).

### A1 SIM-Löschregel
`specs/sms-receiving`: "die älteste in Home Assistant gespeicherte SMS löschen, die gemeldet oder beim Upgrade als Bestand übernommen wurde" → "die älteste SMS löschen, die als gemeldet oder Bestand vermerkt ist, auch wenn ihr Listeneintrag verfallen ist". Alle `CPMS`-Ziele auf die SIM; in Stufe 0 prüfen, ob in `ME` SMS liegen.

### A2 Portnummer nach Reset
`design.md` D7 und `tasks.md` 5.5: Ein gespeicherter Pfad `/dev/ttyUSB*` wird beim Upgrade einmalig auf den `by-id`-Pfad desselben Geräts umgeschrieben. Die Schnittstellennummer kommt aus dem Suffix `-ifNN-`.

### A3 Randfälle beim Empfang
`specs/sms-receiving`: Teile, die nach der Meldung eintreffen, werden als eigene unvollständige Nachricht gemeldet; die Stundenfrist übersteht Neustarts. Ereignis erhält `incomplete` und `unreadable`. `design.md` D2: "erster Start" heißt, es gibt noch keine Speicherdatei.

### A4 Upgrade-Abbruch
`specs/sms-receiving`, "Bestand beim Upgrade", ergänzen: "Bricht dieser erste Lauf ab, dürfen vom Modem bereits als gelesen geführte SMS als Bestand ohne Ereignis übernommen werden."

### A5 Rückweg
`design.md` Migration Plan: "Vor einem erneuten Upgrade die alte Speicherdatei umbenennen, sonst melden unter 0.3.0 verarbeitete SMS erneut."

### A6 "SMS bereit"
`design.md`: Die Anzeige entsteht nur aus Antworten des laufenden Zyklus; angemeldet heißt `CREG` 1 oder 5.

### A7 und A10 Risiken
`design.md` Risks, zwei Sätze: "Im Funkloch kann die Fehlerantwort erst nach der Übergabe kommen; dann wird nicht wiederholt." und "Ohne NTP und Echtzeituhr können Tageslimit, Verfall und Fristen nach Zeitsprüngen falsch greifen."

### A12 Gammu und Stufe 0
`design.md` D9: Muss-Kriterien: SMS und GPS auf einem Port, keine Doppelmeldung, klares Sendeergebnis. Ohne funktionierendes Senden und Empfangen in Stufe 0 keine Umsetzung.

### A13 Stufe 0 ausführbar
`tasks.md` 1.3: Senden mit 0.3.0 (kurz, Umlaute), lange SMS nur **empfangen**; langes Senden wird in 7.2 geprüft. 1.4: `AT+CNMI?` notieren, `AT+CNMI=2,1,0,0,0` setzen, Test-SMS, alten Wert wiederherstellen.

### A14 Entities und Optionen
`design.md`, neu "D11: Oberfläche":
- Optionen: `send_attempts` (1–5, 3), `daily_limit` (1–500, 20), `history_days` (1–3650, 90), `block_emergency` (an).
- Subentry `recipient`: `name`, `number` (Prüfung wie beim Senden, Nummer eindeutig, änderbar; Änderung lädt neu).
- `binary_sensor` "SMS Ready"; Sensoren "Last Send Error" (Zeitpunkt; `result`, `reason`), "SIM Storage" (belegt; `total`), "SMS History" (Anzahl; `entries` mit 5 Einträgen, nicht im Recorder), "Position" (Fix-Zeit UTC aus `ddmmyy`/`hhmmss`; `latitude`, `longitude`, `altitude`, `speed`).
- "Last SMS" bleibt und liest aus dem Speicher.

### A15 und A16 Migration, Dateien, Version
`tasks.md`: `MINOR_VERSION = 2` in `config_flow.py` mit `async_migrate_entry`; `delete_sms` aus `data` und `options` entfernen; je Aufgabe fehlende Dateien und Testdateien nachtragen (`test_protocol.py`, `test_coordinator.py`, `binary_sensor`, Positionssensor, Schwärzung); `manifest.json` `version` 1.0.0; `hacs.json` `homeassistant` `2026.10.0`.

### A17 Integration entfernen
`design.md` D3 und `tasks.md` 3.1: `async_remove_entry` löscht die Speicherdatei (mein Vorschlag, aus Datenschutzgründen).

### A18 Aufgabentexte
`tasks.md`: Pfadregel auf Code-Dateien begrenzen; "keine Zugangsdaten" ergänzen; 3.3 und 4.2 nennen die abgedeckten Szenarien; 5.3 "Attribute vom Recorder ausgeschlossen"; 6.4 verweist auf 1.2–1.4; 7.2 verständlich formulieren; CI-Befehle wie in `ci_cd.yml`.

### A19 und A20 Begriffe und Zusagen
"SMS-Liste" (HA) und "SIM-Speicher" trennen; "Wächter" einheitlich und einmal als `camper-lte-watch` im Wohnmobil einführen; "verlustfrei" → "ohne Verlust ohne Spur"; "Vorschlag: standardmäßig an" → "standardmäßig an"; "kommt an" → "wird vom Netz angenommen"; Zonen-Trigger benennen ("Zonen-Trigger mit Koordinaten bleiben, `entered`/`left` für `person`/`device_tracker` entfallen"); `sync_location` in einem Satz erklären; "auf den alten Tracker anpassen" → "Automationen, die den alten Tracker verwenden, anpassen".

## Nits (DECLINE)

F9 (letzte Position nach Neustart), DN5 (`+49112`), F2-Anzeige des Limits, `translation_key`, übrige Stil-Nits. Sie werden nur mitgenommen, wenn die Stelle ohnehin geändert wird.

## Zählung

PROPOSE FIX: B2–B5, A1–A7, A10, A12–A20. ESCALATE: B1, A8, A9, A11. CONTEST: keine.
