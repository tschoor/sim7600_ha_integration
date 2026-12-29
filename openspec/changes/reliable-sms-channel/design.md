# Design

## Context

Das Verhalten steht in `specs/`. Zwei Begriffe: Die **SMS-Liste** liegt in Home Assistant, der **SIM-Speicher** auf der SIM.

Prägend für den Aufbau:

- Die Installation läuft auf einem Raspberry Pi im Wohnmobil. Das Modem ist zugleich der LTE-Uplink. Netzmodus, APN, USB-Modus und Reset werden nicht angefasst.
- Auf dem Host läuft der **Wächter** (`camper-lte-watch`). Er besitzt `/dev/ttyUSB2` und sendet bei langem Ausfall `AT+CRESET`. Die Integration nutzt `/dev/ttyUSB3`.
- `modem.py` liest heute nur, während ein Befehl läuft. Spontane Meldungen landen in fremden Antworten.
- `AT+CMGL` markiert SMS als gelesen. Der Status auf der SIM taugt deshalb nicht als Merkmal für "gemeldet".
- Home Assistant ist auf 2026.10.4 festgelegt (Testabhängigkeit).
- Am Gerät wurde nichts ausgeführt. Alle Angaben zum Modemverhalten sind Annahmen aus dem Handbuch.

## Goals / Non-Goals

**Goals:**

- Keine eingehende SMS geht ohne Spur verloren.
- Jeder Sendeauftrag endet mit `gesendet`, `Fehler` oder `unbekannt`.
- Die Integration sendet durch ihre Wiederholungen nichts doppelt.
- Der Transport kann in 1.1 Anrufmeldungen aufnehmen.

**Non-Goals:**

- Anrufe, Sprachansagen, Zustellberichte, LBS.
- Senden, das einen HA-Neustart überdauert.
- Änderungen am Wächter.

## Architecture

```
ttyUSB3 ── Transport (ein Leser) ──┬─ Antwort ──> wartender Befehl
                                   └─ Meldung ──> Ereigniswarteschlange
                                                      │
 Dienst / notify ──> Sendelogik ──> Transport         ▼
          │                                      Empfangslogik
          └──────────────> SMS-Liste (.storage) <─────┘
                               │
                   Ereignisse, Sensoren, get_messages
```

| Baustein | Datei | Aufgabe |
|---|---|---|
| Transport | `modem.py` | Port öffnen, lesen, Antworten von Meldungen trennen, neu verbinden, initialisieren |
| Kodierung | `pdu.py` | PDUs bauen und zerlegen, auch lange SMS |
| Empfangslogik | `receiver.py` | SIM auflisten, Teile zusammensetzen, Doppelte erkennen, melden, SIM pflegen |
| Sendelogik | `sender.py` | Notrufsperre, Tageslimit, Teile, Versuche, Ergebnis |
| Speicher | `store.py` | SMS-Liste, bekannte PDUs, offene Teile, Tageszähler, letzter Fehler |
| Coordinator | `coordinator.py` | Statuswerte und GPS wie bisher abfragen |

Empfang, Senden und Speicher hängen nicht an Entities, damit sie mit einem simulierten Modem testbar sind.

## Decisions

### D1: Dauerhafter Leser

Ein Task liest den Port fortlaufend. Es läuft höchstens ein Befehl gleichzeitig; `send_command(command, limit)` behält seine Signatur.

- **Meldungen:** `+CMTI`, `+CMT`, `RING`, `+CLIP`, `+CRING`, `NO CARRIER`, `SMS DONE`, `PB DONE`, `RDY` gehen immer in die Ereigniswarteschlange. `+CPIN:`, `+CREG:` und `+CGREG:` gehören zur Antwort, wenn die passende Abfrage läuft, sonst sind sie Meldungen.
- **Fehler:** Bei Zeitüberschreitung oder Abbruch wird der Port verworfen. Fehlt die Sende-Eingabeaufforderung, geht vorher `ESC` hinaus.
- **Neuverbinden:** nach 1, 2, 4 … höchstens 60 Sekunden. Wartende Befehle enden mit einem Verbindungsfehler.
- **Initialisierung:** `AT+CMGF=0`, `AT+CPMS="SM","SM","SM"`, `AT+CNMI=2,1,0,0,0`; nach jedem Verbinden und in jedem Abfragezyklus. Sie nutzt den schon gehaltenen Befehlslock und nimmt ihn nicht erneut. Antwortet ein Befehl mit `ERROR`, gilt der Kanal als nicht bereit.

`+CMTI` löst nur das Auflisten aus. Zusätzlich wird beim Start, nach jedem Neuverbinden und im Abfrageintervall aufgelistet. Der Empfang ist so ausgelegt, dass er ohne Meldungen auskommt. `AT+CATR` (Zielport der Meldungen) wird nicht geändert, solange Stufe 0 nicht zeigt, dass es nötig und für den Wächter unschädlich ist.

Rejected by author: ein Befehl nach dem anderen wie bisher (Anrufe in 1.1 bräuchten den Umbau dann doch; der Reviewer riet zum Verschieben).

### D2: Die SMS-Liste entscheidet, was gemeldet ist

Eine SMS wird am SHA-256 ihrer PDU wiedererkannt, nicht am SIM-Index. Das gilt auch für nicht lesbare SMS.

Zustände je PDU: `offen` (gelesen, Ereignis noch nicht ausgelöst), `gemeldet`, `bestand` (beim Upgrade ohne Ereignis übernommen). Reihenfolge: auflisten (`AT+CMGL=4`) → als `offen` speichern → Ereignis auslösen → als `gemeldet` speichern. Vor dem vollständigen Start von HA (`async_at_started`) bleibt sie `offen`. Der Merker lebt, solange die PDU auf der SIM liegt, auch wenn der Listeneintrag verfallen ist.

"Erster Start" heißt: Es gibt noch keine Speicherdatei. Dann werden zuerst die ungelesenen SMS aufgelistet (`AT+CMGL=0`) und als `offen` gespeichert, danach alle übrigen als `bestand`.

Gelöscht wird nur, wenn weniger als 5 Plätze frei sind, und nur, was als `gemeldet` oder `bestand` vermerkt ist.

Lange SMS werden über Absender, Referenznummer und Teilzahl zugeordnet. Offene Teile werden mit ihrem Ersteingang gespeichert.

### D3: SMS-Liste im HA-Speicher, Zugriff per Dienst

Ein `Store` je Config Entry (Format in D10). Zustandswechsel werden sofort mit `async_save` geschrieben. Die Liste hat neben dem Höchstalter eine feste Höchstzahl von 2000 Einträgen. Beim Entfernen der Integration löscht `async_remove_entry` die Datei.

Ein Dienst `sim7600.get_messages` liefert die Liste als Antwort. Ein Sensor zeigt die letzten 5 Einträge; diese Attribute schließt der Recorder aus.

Rejected by author: eigene SQLite-Datei (mehr Code und eigene Migration); HA-Kalender (zweckfremd, bei vielen und langen Einträgen unübersichtlich); nur Höchstalter ohne Höchstzahl (fremde SMS könnten die Liste beliebig vergrößern).

### D4: Wiederholung direkt im Aufruf

`modem.send_pdu(pdu, length)` wirft `NotSentError` (vor der Übergabe) oder `UnknownResultError` (danach, mit Fehlercode). Die Übergabe beginnt mit dem ersten geschriebenen PDU-Byte.

| Fehler | Folge |
|---|---|
| Vor der Übergabe (Port weg, keine Eingabeaufforderung, `CMGF` abgelehnt) | neuer Versuch, am Ende `Fehler` |
| Nach der Übergabe (Zeitüberschreitung, Portverlust, `ERROR`, `+CMS ERROR`) | `unbekannt`, kein neuer Versuch |

- Wiederholt wird nur, solange noch kein Teil des Auftrags übergeben wurde. Scheitert ein späterer Teil, endet der Auftrag mit `unbekannt`.
- Pause zwischen Versuchen 5 s; Zeitlimit 10 s für die Eingabeaufforderung, 60 s für das Ergebnis. Ein Aufruf dauert so höchstens etwa 7 Minuten.
- Ein Teil zählt ab seiner Übergabe für das Tageslimit und wird davor gespeichert. Nichts wird zurückgebucht.
- Aufträge laufen nacheinander. Wird der Aufruf abgebrochen, ist das Ergebnis `unbekannt`, falls schon übergeben wurde, sonst `Fehler`.
- Findet der Start einen Auftrag ohne Ergebnis, erhält dieser Auftrag `unbekannt`.
- Notrufsperre: Leerzeichen und `/ ( ) - .` entfernen, dann exakter Vergleich mit `110`, `112`, `911`, `999`.
- Zeigt Stufe 0, dass `CREG` verlässlich ist, zählt ein Versuch ohne Netzanmeldung als "vor der Übergabe".

Rejected by author: dauerhafte Warteschlange (Ergebnis käme nicht im Aufruf, alte Alarme gingen verspätet hinaus); Wiederholung nach `+CMS ERROR`; Sperrzeit für gleiche Texte (würde gewollte Wiederholungen unterdrücken).

### D5: Empfänger als Untereinträge

Jeder Empfänger ist ein Config Subentry mit Name und Nummer und erzeugt eine `notify`-Entity. Die Entity hängt an der Kennung des Untereintrags, nicht am Namen.

Rejected by author: Liste in den Optionen (fehleranfällig, Umbenennen ändert die Entity).

### D6: Logs der Integration immer geschwärzt

Rufnummern, SMS-Texte und Koordinaten erscheinen auf keiner Log-Stufe der Integration, auch nicht im Debug-Modus. Der Transport schwärzt PDUs und `CGPSINFO`-Antworten vor dem Protokollieren. Fehlermeldungen nennen Index und Länge statt Inhalt. Ereignisse, die HA selbst aufzeichnet, fallen nicht darunter.

Rejected by author: Klartext im Debug-Modus (ein vergessener Schalter schreibt alles mit); unverändert lassen.

### D7: Portwahl über die Reihenfolge der USB-Schnittstellen

Die seriellen Schnittstellen eines Modems (VID `1E0E`, PID `9011`) werden nach ihrer USB-Schnittstellennummer sortiert. Die dritte (heute `ttyUSB2`) gehört dem Wächter, die vierte (`ttyUSB3`) nutzt die Integration. Die Erkennung bietet nur die vierte an und öffnet keinen Port; die manuelle Auswahl lässt die dritte weg. Gehört der Port eines vorhandenen Eintrags zum selben Modem, wird nichts angeboten.

Gegenüber der ersten Fassung zählt die Reihenfolge statt einer festen Nummer: Im Netzmodus belegt die Netzwerkschnittstelle vermutlich die ersten Nummern. Stufe 0 prüft die Reihenfolge.

Ein gespeicherter Pfad `/dev/ttyUSB*` wird beim Setup auf den `by-id`-Pfad desselben Geräts umgeschrieben, weil sich die Nummern nach einem Reset ändern können.

### D8: Positionssensor mit Zeitpunkt als Zustand

Der Zustand ist der Zeitpunkt des letzten Fixes, die Koordinaten stehen in den Attributen. Zonen-Trigger und -Bedingungen, die Koordinaten auswerten, funktionieren weiter. Die Trigger "betritt" und "verlässt" für `person` und `device_tracker` entfallen.

Rejected by author: Tracker als Option (zwei Wege zum selben Standort, irreführender Zustand bei aktiver Synchronisierung); Tracker an `sync_location` koppeln (verstecktes Verhalten).

### D9: Gammu wird vor der Umsetzung geprüft

Die HA-Integration `sms` (Gammu) ersetzt diesen Entwurf nur, wenn sie alle drei Punkte erfüllt: SMS und GPS auf einem Port, keine Doppelmeldungen, klares Sendeergebnis. Ohne funktionierendes Senden und Empfangen in Stufe 0 gibt es keine Umsetzung.

### D10: Datenformat

`Store` mit Schlüssel `sim7600.<entry_id>`, Version 1:

| Schlüssel | Inhalt |
|---|---|
| `messages` | Liste: `id`, `direction` (`in`/`out`), `number`, `text`, `time` (ISO 8601 mit Zone; eingehend Netzzeit), `added`, `status` (`offen`/`gemeldet`/`bestand`/`gesendet`/`fehler`/`unbekannt`), `reason` |
| `seen` | SHA-256 der PDU → `state` |
| `open_parts` | Absender, Referenz, Teilzahl, Ersteingang, Teiltexte |
| `daily` | `date`, `parts` |
| `last_error` | `time`, `result`, `reason` |

`get_messages` nimmt optional `direction`, `since`, `until` und antwortet mit `{"messages": [...]}`, neueste zuerst nach `time` (`SupportsResponse.ONLY`). Das Höchstalter zählt ab `added`.

### D11: Oberfläche

- **Optionen:** `send_attempts` (1–5, Vorgabe 3), `daily_limit` (1–500, 20), `history_days` (1–3650, 90), `block_emergency` (an).
- **Subentry `recipient`:** `name`, `number` (Prüfung wie beim Senden, Nummer eindeutig, änderbar). Eine Änderung lädt die Integration neu.
- **Ereignis `sim7600_sms_received`:** `sender`, `message`, `timestamp`, `incomplete`, `unreadable`.

| Entity | Zustand | Attribute |
|---|---|---|
| `binary_sensor` "SMS Ready" | an/aus | – |
| "Last Send Error" | Zeitpunkt | `result`, `reason` |
| "SIM Storage" | belegte Plätze | `total` |
| "SMS History" | Anzahl Einträge | `entries` (5, nicht im Recorder) |
| "Position" | Fix-Zeit in UTC aus `ddmmyy`/`hhmmss` | `latitude`, `longitude`, `altitude`, `speed` |
| "Last SMS" (bestehend) | wie bisher | liest aus dem Speicher |

"SMS Ready" entsteht nur aus Antworten des laufenden Abfragezyklus: Modem antwortet, `CPIN` ist `READY`, `CREG` ist 1 oder 5, die Initialisierung war erfolgreich. Zwischengespeicherte Werte zählen nicht.

## Risks / Trade-offs

- **SMS mit dieser SIM unbewiesen** → Stufe 0 vor der Umsetzung.
- **Umbau des Transports betrifft auch GPS und Status** → simuliertes Modem mit Meldungen mitten in Antworten, Reset und Zeitüberschreitung; Rückweg auf 0.3.0 testen.
- **Meldungen an fremdem Port** → regelmäßiges Auflisten als Rückfallebene.
- **`AT+CRESET` während des Sendens** → Ergebnis `unbekannt`; die Automation entscheidet.
- **Wiederholung im Aufruf überbrückt keinen längeren Modem-Reset** → Ergebnis `Fehler`; bewusst keine Warteschlange.
- **Im Funkloch kommt die Fehlerantwort womöglich erst nach der Übergabe** → dann wird nicht wiederholt.
- **Ein Sensorsturm verbraucht das Tageslimit** → ein späterer echter Alarm wird abgelehnt und steht als letzter Sendefehler da. Automationen sollten selbst drosseln.
- **Ohne NTP und Echtzeituhr** können Tageslimit, Verfall und Fristen nach Zeitsprüngen falsch greifen.
- **Doppelte Meldung nach Absturz** → in Kauf genommen.
- **Der erste Lauf nach dem Upgrade bricht ab** → vom Modem schon als gelesen markierte, noch nicht gespeicherte SMS gelten als Bestand und lösen kein Ereignis aus. Sie stehen in der Liste.
- **Die Liste wird bei jeder Änderung ganz neu geschrieben** (SD-Karte) → Höchstalter und Höchstzahl begrenzen die Dateigröße.
- **SMS-Inhalte in Backups** und im Recorder (Ereignisse, "Last SMS") → in der README nennen.
- **Fremde Absender können beliebig viele `+CMTI`-Meldungen auslösen** → sie werden zu einem Auflisten zusammengefasst.

## Migration Plan

1. Stufe 0 am Gerät, jeder Schritt nach Zustimmung, mit Risiko und Rückweg.
2. Upgrade: `delete_sms` entfernen, `device_tracker` aus der Registry löschen, Portpfad auf `by-id` umschreiben. Nur die Nebenversion des Config Entry steigt, damit 0.3.0 den Eintrag beim Rückweg noch lädt.
3. Vor dem Update im Wohnmobil: HA-Backup. Automationen, Karten und Personen-Zuordnungen, die den alten Tracker verwenden, anpassen.
4. Rückweg: Version 0.3.0 über HACS wählen. Die Speicherdatei bleibt liegen; der Tracker entsteht neu. 0.3.0 meldet keine SMS, die 1.0 schon aufgelistet hat.
5. Vor einem erneuten Upgrade die alte Speicherdatei umbenennen, sonst lösen unter 0.3.0 verarbeitete SMS erneut Ereignisse aus.

## Open Questions

Klärt Stufe 0:

- Kommen `+CMTI`-Meldungen an `ttyUSB3` an?
- Stimmt die Reihenfolge der Schnittstellen in D7?
- Unterstützt die Firmware lange SMS, `CPMS` und `CNMI` wie angenommen? Liegen SMS im Modemspeicher (`ME`)?
- Ist `CREG` verlässlich genug für die Prüfung in D4?
