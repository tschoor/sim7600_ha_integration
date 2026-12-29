# Stufe 6: Verständnistest

Ein frischer Reviewer (`egm-comprehension`) ohne Vorwissen, nur Bundle inkl. `tasks.md`. Ergebnis: kein Blocker, 8 Major, 7 Nit.

## What this proposes

Version 1.0 der Integration soll ein verlässlicher SMS-Alarm- und Nachrichtenkanal werden, der ohne Datenverbindung arbeitet. Eingehende SMS werden erst nach vollständigem HA-Start und mindestens einmal gemeldet, bleiben auf der SIM und landen zusätzlich in einer dauerhaften Liste in HA. Beim Senden gibt es `notify`-Ziele, lange SMS, ein eindeutiges Ergebnis (`gesendet`, `Fehler`, `unbekannt`), Wiederholung nur ohne Doppelrisiko, Tageslimit und Notrufsperre. Dazu kommen Statusanzeigen, eine schonende Portwahl für PID `9011`, geschwärzte Logs und ein Positionssensor anstelle des `device_tracker`. Vor der Umsetzung stehen Versuche am Gerät (Stufe 0).

## How the existing system works, per this document

Die Integration (0.3.0) läuft auf einem Raspberry Pi mit HA Container und spricht über `/dev/ttyUSB3` mit einem Modem, das zugleich der LTE-Uplink ist. Ein fremder Watchdog nutzt `/dev/ttyUSB2` und setzt das Modem bei langem Ausfall zurück. `modem.py` liest nur während eines Befehls. Das Auflisten markiert SMS als gelesen, eingehende SMS können deshalb verloren gehen, und Sendefehler werden weder wiederholt noch dauerhaft angezeigt. Es gibt den Dienst `sim7600.send_sms`, das Ereignis `sim7600_sms_received`, die Option `delete_sms`, einen Sensor "Last SMS", eine Standortsynchronisierung und einen `device_tracker`.

## Befunde

| Nr. | Stufe | Ort | Befund |
|---|---|---|---|
| M1 | Major | `design.md` Risks, `sms-receiving` | Die Spec verlangt Meldung mindestens einmal, das Design nimmt beim abgebrochenen Upgrade-Lauf stillen Bestand hin. |
| M2 | Major | Proposal, Design, `sms-channel-status` | "SMS-Speicher" meint mal die HA-Liste, mal den Speicher der SIM. |
| M3 | Major | Proposal, Design | "Wächter", "Watchdog" und `camper-lte-watch` werden nie verbunden; das Fahrzeug wird nicht eingeführt. |
| M4 | Major | Proposal "Standort", D8 | "Neue" gegen "klassische" Zonen-Trigger ist nicht erklärt. |
| M5 | Major | Proposal, `position-reporting` | `sync_location` und das Nachführen von `zone.home` werden nicht erklärt. |
| M6 | Major | `sms-sending`, D4 | Unklar, ob der Tageszähler bei `Fehler` zurückgenommen wird und ob Versuche zählen. |
| M7 | Major | `sms-sending` | Wiederholung von Teil 2 einer langen SMS nach angenommenem Teil 1 ist offen. |
| M8 | Major | D4 | "Übergabe" der PDU ist nicht definiert (erstes Byte, ganze PDU, Abschlusszeichen; Teilschreiben). |
| N1 | Nit | `modem-port-selection`, Design | "Netzmodus" hat zwei Bedeutungen; PID `9001`/`9011` nicht erklärt. |
| N2 | Nit | D1, D4 | Abfrageintervall, Versuchspause und Zeitüberschreitung ohne Wert. |
| N3 | Nit | `sms-receiving` | Nachzügler-Teile und Neustart während der Stunde offen. |
| N4 | Nit | `sms-history` | Unklar, welcher Zeitstempel ordnet; Alter ab Aufnahme begründen. |
| N5 | Nit | Design | "Sperre" und "Teilkennung" nicht erklärt. |
| N6 | Nit | Proposal, `tasks.md` 1.1 | Gammu-Vorbehalt fehlt im Proposal; Aufgabe 1.1 schwer verständlich. |
| N7 | Nit | `tasks.md` 7.2 | Wie die Datenverbindung ohne Netzänderung fehlt und wer entscheidet, ist offen. |
