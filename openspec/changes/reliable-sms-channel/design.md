# Design

## Context

Das Verhalten steht in `specs/`. Prägend für den Aufbau:

- `modem.py` liest heute nur, während ein Befehl läuft. Spontane Meldungen landen in fremden Antworten.
- `AT+CMGL` markiert SMS als gelesen. Der Status auf der SIM taugt deshalb nicht als Merkmal für "gemeldet".
- Ein Watchdog auf dem Host besitzt `/dev/ttyUSB2` und sendet bei langem Ausfall `AT+CRESET`. Die Integration nutzt `/dev/ttyUSB3`.
- Das Modem ist zugleich der LTE-Uplink. Netzmodus, APN, USB-Modus und Reset werden nicht angefasst.
- Home Assistant ist auf 2026.10.4 festgelegt (Testabhängigkeit).
- Am Gerät wurde nichts ausgeführt. Alle Angaben zum Modemverhalten sind Annahmen aus dem Handbuch.

## Goals / Non-Goals

**Goals:**

- Keine eingehende SMS geht ohne Spur verloren.
- Jeder Sendeauftrag endet mit `gesendet`, `Fehler` oder `unbekannt`.
- Nichts wird doppelt gesendet.
- Der Transport kann in 1.1 Anrufmeldungen aufnehmen.

**Non-Goals:**

- Anrufe, Sprachansagen, Zustellberichte, LBS.
- Senden, das einen HA-Neustart überdauert.
- Änderungen an `camper-lte-watch`.

## Architecture

```
ttyUSB3 ── Transport (ein Leser) ──┬─ Antwort ──> wartender Befehl
                                   └─ Meldung ──> Ereigniswarteschlange
                                                      │
 Dienst / notify ──> Sendelogik ──> Transport         ▼
          │                                      Empfangslogik
          └──────────────> SMS-Speicher (.storage) <──┘
                               │
                   Ereignisse, Sensoren, get_messages
```

| Baustein | Aufgabe |
|---|---|
| Transport (`modem.py`) | Port öffnen, lesen, Antworten von Meldungen trennen, neu verbinden, Modem nach jedem Verbinden initialisieren |
| Empfangslogik | SIM auflisten, Teile zusammensetzen, Doppelte erkennen, melden, SIM pflegen |
| Sendelogik | Sperre, Tageslimit, Teile bilden, Versuche, Ergebnis |
| SMS-Speicher | Liste, bekannte SMS, Tageszähler, letzter Fehler |
| Coordinator | Statuswerte und GPS wie bisher abfragen |

Empfang, Senden und Speicher sind eigene Module ohne Abhängigkeit von Entities, damit sie mit einem simulierten Modem testbar sind.

## Decisions

### D1: Dauerhafter Leser statt Lesen je Befehl

Ein Task liest den Port fortlaufend. Es läuft höchstens ein Befehl gleichzeitig. Zeilen mit bekanntem Meldungspräfix (z. B. `+CMTI`, `RING`) gehen in die Ereigniswarteschlange, alle anderen an den wartenden Befehl. Die Sende-Eingabeaufforderung `> ` endet ohne Zeilenumbruch und muss auf Byte-Ebene erkannt werden.

Nach jedem Verbinden setzt der Transport `CMGF=0`, den SMS-Speicher auf die SIM (`CPMS`) und die Meldung neuer SMS per Index (`CNMI`, `+CMTI`, keine Direktzustellung).

`+CMTI` löst nur das Auflisten aus. Zusätzlich wird beim Start, nach jedem Neuverbinden und im Abfrageintervall aufgelistet. Ob Meldungen an `ttyUSB3` ankommen, ist ungetestet; der Empfang funktioniert auch ohne sie.

Die Einstellung `AT+CATR` (Zielport der Meldungen) wird nicht geändert, solange Stufe 0 nicht zeigt, dass es nötig und für den Watchdog unschädlich ist.

Rejected by author: Abfragen wie bisher (Anrufe in 1.1 bräuchten den Umbau dann doch).

### D2: Die Liste in Home Assistant entscheidet, was gemeldet ist

Eine SMS wird an Absender, Zeitstempel des Netzes, Text und gegebenenfalls Teilkennung wiedererkannt, nicht am SIM-Index.

Reihenfolge: auflisten → als "offen" speichern → Ereignis auslösen → als "gemeldet" speichern. Vor dem vollständigen Start von HA bleibt sie "offen". Die Merker bekannter SMS leben so lange wie die SMS auf der SIM, auch wenn der Listeneintrag verfallen ist.

Beim ersten Start nach dem Upgrade werden zuerst die ungelesenen SMS aufgelistet und als "offen" gespeichert, dann alle übrigen als "Bestand" ohne Ereignis.

Gelöscht wird nur, wenn weniger als 5 Plätze frei sind, und nur, was gemeldet oder Bestand ist.

### D3: Liste im HA-Speicher, Zugriff per Dienst

Die Daten liegen als JSON in `.storage`. Ein neuer Dienst `sim7600.get_messages` liefert die Liste als Antwort, filterbar nach Richtung und Zeitraum. Ein Sensor zeigt die letzten 5 Einträge; diese Attribute werden vom Recorder ausgeschlossen. Zustandswechsel werden sofort geschrieben, nicht verzögert.

Rejected by author: eigene SQLite-Datei (mehr Code und eigene Migration); HA-Kalender (zweckfremd, bei vielen und langen Einträgen unübersichtlich).

### D4: Wiederholung direkt im Aufruf

Der Aufruf wartet, bis ein Ergebnis vorliegt. Die Grenze ist die Übergabe der PDU an das Modem:

| Fehler | Folge |
|---|---|
| Vor der Übergabe (Port weg, keine Eingabeaufforderung, `CMGF` abgelehnt) | Pause, neuer Versuch, am Ende `Fehler` |
| Nach der Übergabe (Zeitüberschreitung, Portverlust, `ERROR`, `+CMS ERROR`) | `unbekannt`, kein neuer Versuch |

Vor der Übergabe werden Auftrag und Tageszähler gespeichert. Findet der Start einen Auftrag ohne Ergebnis, erhält er `unbekannt`.

Rejected by author: dauerhafte Warteschlange (Ergebnis käme nicht im Aufruf, alte Alarme gingen verspätet raus).

### D5: Empfänger als Untereinträge

Jeder Empfänger ist ein Config Subentry mit Name und Nummer und erzeugt eine `notify`-Entity. Die Entity hängt an der Kennung des Untereintrags, nicht am Namen.

Rejected by author: Liste in den Optionen (fehleranfällig, Umbenennen ändert die Entity).

### D6: Logs immer geschwärzt

Rufnummern, SMS-Texte und Koordinaten erscheinen auf keiner Log-Stufe, auch nicht im Debug-Modus. Der Transport schwärzt PDUs und `CGPSINFO`-Antworten, bevor er protokolliert. Fehlermeldungen nennen Index und Länge statt Inhalt.

Rejected by author: Klartext im Debug-Modus (ein vergessener Schalter schreibt alles mit); unverändert lassen.

### D7: Portwahl über die USB-Schnittstellennummer

Bei PID `9011` bietet die Erkennung nur die Schnittstelle an, die heute `ttyUSB3` entspricht (angenommen `if03`), und bricht für alle anderen ab, ohne sie zu öffnen. Die manuelle Auswahl lässt die Wächter-Schnittstelle (angenommen `if02`) weg. Gibt es schon einen Eintrag für dasselbe USB-Gerät, wird nichts angeboten. Die Nummern sind in Stufe 0 zu prüfen.

### D8: Positionssensor mit Zeitpunkt als Zustand

Der Zustand ist der Zeitpunkt des letzten Fixes, die Koordinaten stehen in den Attributen. So bleiben klassische Zonen-Trigger nutzbar, ohne einen Anwesenheitswert zu erzeugen.

Rejected by author: Tracker als Option (zwei Wege zum selben Standort, irreführender Zustand bei aktiver Synchronisierung); Tracker an `sync_location` koppeln (verstecktes Verhalten).

### D9: Gammu wird vor der Umsetzung geprüft

Erste Aufgabe in Stufe 0 ist ein kurzer Vergleich mit der HA-Integration `sms` (Gammu). Deckt sie den Bedarf, wird dieser Entwurf neu bewertet.

## Risks / Trade-offs

- **SMS mit dieser SIM unbewiesen** → Stufe 0 (senden, empfangen, Umlaute, lange SMS) vor der Umsetzung.
- **Umbau des Transports betrifft auch GPS und Status** → simuliertes Modem mit Meldungen mitten in Antworten, Reset und Zeitüberschreitung; Rückweg auf 0.3.0 testen.
- **Meldungen an fremdem Port** → regelmäßiges Auflisten als Netz.
- **`AT+CRESET` während des Sendens** → Ergebnis `unbekannt`; die Automation entscheidet.
- **Wiederholung im Aufruf überdauert keinen längeren Modem-Reset** → Ergebnis `Fehler` sichtbar; bewusst keine Warteschlange.
- **Nie wiederholen nach der Übergabe** → echte Netzfehler bleiben ohne zweiten Versuch.
- **Doppelte Meldung nach Absturz** → in Kauf genommen.
- **Upgrade-Lauf bricht beim Auflisten ab** → vom Modem schon als gelesen markierte, noch nicht gespeicherte SMS gelten danach als Bestand und lösen kein Ereignis aus. Sie stehen in der Liste.
- **Liste wird bei jeder Änderung ganz neu geschrieben** (SD-Karte) → Höchstalter und Tageslimit begrenzen den Versand, eingehende SMS begrenzen sie nicht.
- **SMS-Inhalte in Backups** und im Recorder über den bestehenden Sensor "Last SMS" → in der README nennen.
- **Uneingeschränktes `+CMTI` durch fremde Absender** → löst nur Auflisten aus; mehrere Meldungen werden zusammengefasst.

## Migration Plan

1. Stufe 0 am Gerät, jeder Schritt nach Zustimmung, mit Risiko und Rückweg.
2. Upgrade: `delete_sms` verwerfen, `device_tracker` aus der Registry entfernen. Nur die Nebenversion des Config Entry steigt, damit 0.3.0 den Eintrag beim Rückweg noch lädt.
3. Vor dem Update am Fahrzeug: HA-Backup. Automationen, Karten und Personen auf den alten Tracker anpassen.
4. Rückweg: Version 0.3.0 über HACS wählen. Die Liste bleibt in `.storage` liegen; der Tracker entsteht neu.

## Open Questions

Klärt Stufe 0; sie ändern Konstanten oder einzelne Befehle, nicht den Aufbau:

- Kommen `+CMTI`-Meldungen an `ttyUSB3` an?
- Sind die Schnittstellennummern in D7 richtig?
- Unterstützt die Firmware lange SMS und `CPMS` wie angenommen?
