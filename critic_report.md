# Stufe 7: Kritik

Zwei frische Reviewer (`egm-design`, `egm-style`; `egm-structural` entfällt bei OpenSpec). Gekürzte Fassung, alle Befunde enthalten.

Eigene Prüfungen: `openspec validate` gültig; 6 Capabilities im Proposal entsprechen den 6 Spec-Ordnern; nur `ADDED`-Blöcke, also keine Basis-Spec-Konflikte.

## Design (0 Blocker, 9 Major, 6 Nit)

| Nr. | Ort | Befund | Empfehlung |
|---|---|---|---|
| DM1 | D1 | Nach Timeout oder Abbruch ist nichts geregelt: spätes `OK` kann ein falsches `gesendet` ergeben, Eingabemodus bleibt offen, Reset ohne Portfehler lässt die Initialisierung aus. | Port verwerfen oder neu synchronisieren (`ESC`), Startmeldungen erkennen, Tests. |
| DM2 | D1, D7, `modem-port-selection` | Nach `AT+CRESET` kann `/dev/ttyUSB3` eine andere Schnittstelle sein, auch die des Wächters. | Auf `by-id` umstellen, vor Neuverbinden Schnittstelle prüfen. |
| DM3 | D4, `sms-sending` | Teilerfolg, Abbruch im Betrieb, Zähler bei `Fehler`, maximale Aufrufdauer, Alarm nach Sturm fehlen. | D4 ergänzen. |
| DM4 | `sms-sending`, `sms-history`, `sms-receiving` | Pi ohne Echtzeituhr und ohne NTP: Limit, Verfall und 1-h-Frist sind nach Zeitsprüngen falsch. | Monoton messen, Netz- oder GPS-Zeit, Risiko nennen. |
| DM5 | `sms-receiving` Aufbewahrung, D1 | Spec löscht nur in HA gespeicherte SMS; nach Verfall des Eintrags bleibt die SMS für immer auf der SIM. `CPMS` hat drei Ziele; SMS in `ME` fehlen. | Löschen an Merker binden; `ME` in Stufe 0 prüfen. |
| DM6 | `sms-receiving` lange SMS | Verspätete Teile, Neustart während der Frist, Referenz-Wiederholung, offene Teile auf voller SIM. | Szenarien und Schlüssel festlegen. |
| DM7 | D3 | Liste und Schreiblast unbegrenzt; beschädigte Datei nach Stromausfall nicht geregelt. | Obergrenze, Ablehnungen sammeln, Verhalten bei unlesbarem Speicher. |
| DM8 | Migration Plan | Nach Rückweg und erneutem Upgrade lösen unter 0.3.0 verarbeitete SMS erneut Ereignisse aus. | Bestandsübernahme auch nach Rückweg. |
| DM9 | D2, D9, Open Questions | Keine Kriterien für Gammu, keine Alternative bei D2, kein Go/No-Go für Stufe 0. | Ergänzen. |
| DN1 | D2 | Wiedererkennung nicht dekodierbarer SMS offen (PDU-Hash). | |
| DN2 | Risks vs. Spec | Upgrade-Ausnahme fehlt in der Spec. | |
| DN3 | D6 | Recorder speichert auch Ereignisse mit Nummer und Text; "auf keiner Stufe" nur für Logs der Integration. | |
| DN4 | `sms-channel-status` | "angemeldet" undefiniert; `ERROR`/`None` muss "nicht bereit" sein. | |
| DN5 | Notrufsperre | `+49112`, `0049112` offen. | |
| DN6 | D7 | Quelle der Schnittstellennummer und "dasselbe Gerät" offen. | |

## Stil (0 Blocker, 13 Major, 10 Nit)

| Nr. | Befund |
|---|---|
| SM1 | "Verlustfrei" ist nicht gedeckt; belegt ist nur "nicht ohne Spur verloren". |
| SM2 | Szenario "Fehler beim Lesen" widerspricht der Upgrade-Ausnahme. |
| SM3 | "Vollständige Liste" gilt nur bis zum Höchstalter. |
| SM4 | D1 "funktioniert auch ohne sie" ist ungetestet. |
| SM5 | "teils gemeldet, bevor Automationen zuhören" ist im Brief nur vermutet. |
| SM6 | Proposal nennt die Notrufsperre noch "Vorschlag". |
| SM7 | "Kanal funktioniert" verspricht mehr, als die Anzeige prüft. |
| SM8 | "SMS möglich" ist zirkulär. |
| SM9 | "kommt an" ist ohne Zustellbericht nicht prüfbar. |
| SM10 | "SMS-Speicher" meint HA-Liste und SIM. |
| SM11 | "Meldung/melden" überladen; "offen" in der Spec undefiniert. |
| SM12 | "auf den alten Tracker anpassen" sagt das Gegenteil. |
| SM13 | Zwei Risiken in `design.md` sind unverständlich (Schreiblast, `+CMTI`). |
| SN1-10 | Wächter uneinheitlich benannt; "üblicherweise" unbelegt; absolute Zusagen; Umgangssprache; unklarer Satz zum SIM-Vorgehen; Metapher "Netz"; unklares "er"; "klassische/neue" Zonen-Trigger; vage Wörter in Specs; "heisst/heißt". |
