# Stufe 9: Umsetzungsreife

Ziel: `openspec/changes/reliable-sms-channel/tasks.md`. Drei frische Reviewer. Gekürzte Fassung. **Nicht umsetzungsreif.**

`openspec instructions apply`: `state: ready`, 33 Aufgaben. Das prüft nur die Form.

## egm-implementation-readiness (4 Blocker, 9 Major, 3 Nit)

- IR-B1 Phasen ohne stabilen Stand: 2.4 entfernt den Empfang vor dem Ersatz (3.3); 5.4 löscht `device_tracker.py`, `PLATFORMS` bleibt.
- IR-B2 Speicherschema und `get_messages` fehlen (3.1, 3.2, 4.3).
- IR-B3 Transport-Schnittstelle, Meldungspräfixe, AT-Befehle, Fake-Modem offen (2.1, 2.2).
- IR-B4 Sendelogik: Pause, Zeitlimits, Teile, Zähler, Parallelität, Notrufvergleich, Fehlertypen offen (4.1, 4.2).
- IR-M1 Vertrag der Empfangslogik (3.3, 3.4). IR-M2 Optionen, Subentries, `notify`. IR-M3 Statusanzeigen. IR-M4 Positionssensor ohne Tests. IR-M5 Migration. IR-M6 Portwahl. IR-M7 Version 1.0.0 und Mindestversion fehlen. IR-M8 Dateilisten unvollständig. IR-M9 Stufe 0 nicht ausführbar (1.1, 1.3, 1.4).
- IR-N1-3 Schwärzungsformat; CI-Befehle weichen von `ci_cd.yml` ab; Textschlüssel fehlen.

## egm-codebase-details (3 Blocker, 17 Major, 6 Nit)

- CD-B1 `PLATFORMS` (`__init__.py:18`) wird nirgends angepasst (5.2-5.5).
- CD-B2 `modem.send_sms` liefert nur `bool` und kann `Fehler` und `unbekannt` nicht unterscheiden; keine Aufgabe ändert das (2.2, 4.2).
- CD-B3 Datenschema und Dienst-API nicht festgelegt (3.1, 4.3).
- CD-M1 Transport (auch: nicht reentranter Lock bei Initialisierung). M2 vorhandene Testinfrastruktur übergangen. M3 Folgen von 2.4. M4 Dekoder-Vertrag. M5 HA-Anbindung. M6 Kriterium "erster Start". M7 Kodierregeln. M8 Sendewerte. M9 Subentries. M10 "bereit" gegen Cache. M11 neue Sensoren. M12 Positionssensor. M13 Migration. M14 Schnittstellennummer. M15 Version 1.0.0. M16 `hacs.json`-Wert. M17 Liste bleibt beim Entfernen der Integration liegen.
- CD-N1-6 CI-Befehle; Pfadregel; Logstellen; `translation_key`; Reload bei Subentries; README-Stellen.

## egm-style (0 Blocker, 9 Major, 9 Nit)

- TS-M1 Pfadregel falsch. M2 Regeln aus `CLAUDE.md` unvollständig. M3 1.1 ohne Kriterien. M4 1.3/1.4 unklar. M5 2.3 Schwärzungsumfang. M6 "jedes Szenario" nicht erfüllbar (3.3, 4.2). M7 5.3/5.5 doppeldeutig. M8 6.4 verweist auf Befunde, die 1.2 nicht liefert. M9 7.2 unverständlich.
- TS-N1-9 Begriffe, Stichwortstil, Überschrift "Oberfläche".
