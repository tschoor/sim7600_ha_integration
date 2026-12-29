# Stufe 8: Zweiter Zoom-Out

Ein frischer Reviewer (`egm-zoom-out`). Frage: Welche Ergänzungen aus den Stufen 5-7 braucht 1.0 wirklich? Kein Blocker. Gekürzte Fassung.

## Befunde

| Nr. | Stufe | Befund | Minimale Lösung |
|---|---|---|---|
| Z1 | Major | DM5 ist nötig: verfallene Einträge machen SMS auf der SIM unlöschbar. | Löschen an den Merker "gemeldet/Bestand" binden. |
| Z2 | Major | Sendeablauf (DM3, M6-M8, F7) braucht Regeln. | Übergabe beginnt mit dem ersten PDU-Byte; ein Teil zählt ab Übergabe; wiederholt wird nur, solange noch kein Teil übergeben wurde. |
| Z3 | Major | DM1/DM2 löst der Code schon großteils. | Port bei Timeout verwerfen, `ESC` beibehalten; `CPMS`/`CNMI` je Abfragezyklus setzen; rohen `/dev/ttyUSB3`-Eintrag einmalig auf `by-id` umschreiben. |
| Z4 | Major | Über 1.0 hinaus: CMS-Positivliste (F1), Sperrzeit (F2), zwei Speicher und Sammeln von Ablehnungen (F4, DM7), Netz-/GPS-Zeit (DM4). | Risiken in je einem Satz nennen; höchstens eine feste Höchstzahl für die Liste. |
| Z5 | Major | Upgrade-Abbruch braucht keine Mechanik. | Ausnahme in die Spec schreiben. |
| Z6 | Major | F6/DN4 nötig. | "Bereit" nur aus Antworten des laufenden Zyklus; "angemeldet" = Status 1 oder 5. Anmeldung optional vor Übergabe prüfen (kleine Fassung von F1). |
| Z7 | Major | Gammu-Kriterien und Go/No-Go fehlen. | 2-3 Muss-Kriterien; ohne SMS-Senden und -Empfang keine Umsetzung. |
| Z8 | Nit | Dauerleser, SMS-Verlauf und Tracker-Ersatz sind Entscheidungen des Besitzers; die Kritik daran (ZB1, ZM1, ZM2) bleibt sachlich bestehen. | |

## Übrige Ergänzungen

**Nötig, klein:** feste Sendepause und maximale Aufrufdauer (F5, N2); verspätete Teile als eigene unvollständige Nachricht, Stundenfrist übersteht Neustart (DM6, F8); PDU-Hash zur Wiedererkennung (DN1); fehlende Liste wird wie Upgrade behandelt (DM7); vor erneutem Upgrade alte Listendatei umbenennen, nur Doku (DM8); Recorder-Hinweis in README (DN3); Schnittstellennummer aus `by-id` (DN6); alle `CPMS`-Ziele auf SIM, `ME` in Stufe 0 prüfen.

**Nötig, nur Text:** M2-M5, SM1, SM3-SM13, N4, N5.

**Nicht nötig:** F9, DN5, F2-Anzeige, N1, N6, N7, übrige Stil-Nits.
