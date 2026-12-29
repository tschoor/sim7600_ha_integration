# Gesamtbericht: Review `reliable-sms-channel`

Neun frische Reviewer, Stufen 5-9, ohne Zwischenstopps. Am Bundle wurde nichts geändert. Am Gerät ist nichts getestet. Die Stufenberichte sind gekürzte Fassungen.

**Urteil: nicht umsetzungsreif.** Die Verhaltensbeschreibung trägt überwiegend; `tasks.md` und `design.md` lassen zu viel offen. `openspec validate` ist gültig.

## Intent Check (Stufe 6, wörtlich)

**What this proposes:** Version 1.0 der Integration soll ein verlässlicher SMS-Alarm- und Nachrichtenkanal werden, der ohne Datenverbindung arbeitet. Eingehende SMS werden erst nach vollständigem HA-Start und mindestens einmal gemeldet, bleiben auf der SIM und landen zusätzlich in einer dauerhaften Liste in HA. Beim Senden gibt es `notify`-Ziele, lange SMS, ein eindeutiges Ergebnis (`gesendet`, `Fehler`, `unbekannt`), Wiederholung nur ohne Doppelrisiko, Tageslimit und Notrufsperre. Dazu kommen Statusanzeigen, eine schonende Portwahl für PID `9011`, geschwärzte Logs und ein Positionssensor anstelle des `device_tracker`. Vor der Umsetzung stehen Versuche am Gerät (Stufe 0).

**How the existing system works, per this document:** Die Integration (0.3.0) läuft auf einem Raspberry Pi mit HA Container und spricht über `/dev/ttyUSB3` mit einem Modem, das zugleich der LTE-Uplink ist. Ein fremder Watchdog nutzt `/dev/ttyUSB2` und setzt das Modem bei langem Ausfall zurück. `modem.py` liest nur während eines Befehls. Das Auflisten markiert SMS als gelesen, eingehende SMS können deshalb verloren gehen, und Sendefehler werden weder wiederholt noch dauerhaft angezeigt. Es gibt den Dienst `sim7600.send_sms`, das Ereignis `sim7600_sms_received`, die Option `delete_sms`, einen Sensor "Last SMS", eine Standortsynchronisierung und einen `device_tracker`.

## Zusammengefasste Punkte je Hauptdatei

| Datei | Blocker | Major |
|---|---|---|
| `tasks.md` | 4 | 6 |
| `design.md` | 1 | 9 |
| `specs/` | 0 | 4 |
| mehrere Dateien (Begriffe, Zusagen) | 0 | 1 |

Nits stehen in den Stufenberichten.

## Blocker

| Nr. | Punkt | Beleg |
|---|---|---|
| 🔴 B1 | Der Dauerleser dient vor allem 1.1 und gefährdet GPS und Status. **Deine Entscheidung aus dem Entwurf; der Reviewer widerspricht ihr.** | `design.md` D1: "Anrufe in 1.1 bräuchten den Umbau dann doch" |
| 🔴 B2 | Phasen ohne lauffähigen Stand; `PLATFORMS` wird nie angepasst. | `tasks.md` 2.4, 5.4; `__init__.py:18` |
| 🔴 B3 | Speicherschema und `get_messages`-Vertrag fehlen. | `tasks.md` 3.1, 4.3 |
| 🔴 B4 | Transport-Schnittstelle, Meldungspräfixe und Verhalten nach Timeout fehlen. | `tasks.md` 2.2; `design.md` D1: "z. B. `+CMTI`, `RING`" |
| 🔴 B5 | Sendeablauf offen (Pause, Übergabezeitpunkt, Teile, Zähler), und `send_sms` kann `Fehler` nicht von `unbekannt` trennen. | `tasks.md` 4.2; `design.md` D4; `modem.py` `send_sms` |

## Major

| Nr. | Punkt | Beleg |
|---|---|---|
| 🟡 A1 | Spec-Fehler: Nach Verfall des Listeneintrags ist die SMS nie mehr von der SIM löschbar. | `sms-receiving` "Aufbewahrung auf der SIM": "in Home Assistant gespeicherte SMS" |
| 🟡 A2 | Nach Modem-Reset kann `/dev/ttyUSB3` der Wächter-Port sein. | `design.md` D7; `modem-port-selection` "Fremde Ports schonen" |
| 🟡 A3 | Empfang: nicht lesbare SMS, verspätete Teile, Erkennung des ersten Starts offen. | `sms-receiving` "Lange SMS als eine Nachricht" |
| 🟡 A4 | Abgebrochener Upgrade-Lauf widerspricht der Spec. | `design.md` Risks: "gelten danach als Bestand" |
| 🟡 A5 | Nach Rückweg und erneutem Upgrade melden alte SMS erneut. | `design.md` "Migration Plan" |
| 🟡 A6 | "SMS bereit" behielte mit dem heutigen Cache alte Werte. | `sms-channel-status` "Anzeige"; `coordinator.py` |
| 🟡 A7 | Im Funkloch greift die Wiederholung vermutlich nie (unbelegt). | `design.md` D4: "`+CMS ERROR`" |
| 🟡 A8 | Ein Sensorsturm verbraucht das Tageslimit, dann fällt der echte Alarm weg. | `sms-sending` "Tageslimit" |
| 🟡 A9 | Liste und Schreiblast unbegrenzt; defekte Datei nicht geregelt. | `design.md` D3 und Risks |
| 🟡 A10 | Ohne NTP und Echtzeituhr stimmen Limit, Verfall und Fristen nicht. | `sms-sending` "Tageslimit": "Kalendertag (Ortszeit)" |
| 🟡 A11 | SMS-Verlauf und Tracker-Ersatz sind im "Why" nicht begründet. **Deine Entscheidungen.** | `proposal.md` "Why" |
| 🟡 A12 | Kein Kriterium für Gammu, kein Go/No-Go für Stufe 0. | `design.md` D9 |
| 🟡 A13 | Stufe 0 ist nicht ausführbar: 0.3.0 kann keine lange SMS senden. | `tasks.md` 1.3 |
| 🟡 A14 | Optionen, Subentries, Entities, Positionssensor ohne Schema. | `tasks.md` 5.1-5.4 |
| 🟡 A15 | Migration und Portwahl ohne Details. | `tasks.md` 5.5, 5.6 |
| 🟡 A16 | Dateilisten, Tests, Version 1.0.0, `hacs.json`-Wert fehlen. | `tasks.md` 2.1, 5.8, 6.2 |
| 🟡 A17 | SMS-Daten bleiben nach Entfernen der Integration liegen. | `tasks.md` 3.1 |
| 🟡 A18 | Unklare oder doppeldeutige Aufgabentexte. | `tasks.md` 3.3: "jedes Szenario" |
| 🟡 A19 | Zu weite Zusagen ("verlustfrei"), "SMS-Speicher" doppelt belegt. | `proposal.md` "New Capabilities" |
| 🟡 A20 | "Neue" und "klassische" Zonen-Trigger, `sync_location` unerklärt. | `proposal.md` "Standort" |

## Was Stufe 8 nicht in 1.0 sehen will

CMS-Code-Liste (A7), Sperrzeit für gleiche Texte (A8), zweiter Speicher (A9), Netz- oder GPS-Zeit (A10). Stattdessen je ein Satz unter Risks, für A9 höchstens eine feste Höchstzahl. Kleinste Lösungen für die übrigen Punkte stehen in `intermediate_zoom_out_report.md`.

## Rückverfolgung

| Punkt | Rohbefunde |
|---|---|
| B1 | ZB1, Z8 |
| B2 | IR-B1, CD-B1, CD-M3 |
| B3 | IR-B2, CD-B3 |
| B4 | IR-B3, CD-M1, DM1, Z3 |
| B5 | IR-B4, CD-B2, CD-M8, DM3, F5, F7, Z2, Stufe-6 M6-M8 |
| A1 | DM5, Z1 |
| A2 | DM2, Z3 |
| A3 | DM6, F8, IR-M1, CD-M4, CD-M6, DN1 |
| A4 | F3, Stufe-6 M1, SM2, DN2, Z5 |
| A5 | DM8 |
| A6 | F6, DN4, Z6, IR-M3, CD-M10 |
| A7 | F1 |
| A8 | F2 |
| A9 | F4, DM7 |
| A10 | DM4 |
| A11 | ZM1, ZM2 |
| A12 | ZM3, DM9, Z7 |
| A13 | IR-M9, TS-M3, TS-M4 |
| A14 | IR-M2, IR-M4, CD-M9, CD-M11, CD-M12 |
| A15 | IR-M5, IR-M6, CD-M13, CD-M14 |
| A16 | IR-M7, IR-M8, CD-M2, CD-M5, CD-M7, CD-M15, CD-M16 |
| A17 | CD-M17 |
| A18 | TS-M1, TS-M2, TS-M5-M9 |
| A19 | SM1, SM3-SM11, SM13, Stufe-6 M2, M3 |
| A20 | Stufe-6 M4, M5, SM12 |
