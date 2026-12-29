# sim7600: Home-Assistant-Integration für das Waveshare SIM7600G-H 4G HAT

Antworte auf Deutsch, kurz und konkret. Allgemeine Code-Standards stehen in `GEMINI.md`
und `DEVELOPMENT_WORKFLOW.md` (Git Flow).

## Stand (29.12.2026)

- Ziel: Version 1.0 als zuverlässiger SMS-Alarm- und Nachrichtenkanal.
- Konzept und Entscheidungen: `concepts_brief.md` (Abschnitt "Festgelegt" ist verbindlich,
  der Rest sind Vorschläge der Reviewer).
- Nächster Schritt: `egm-draft` im Format OpenSpec **full**, Grundlage `concepts_brief.md`.
  Benötigt `openspec` >= 1.2.0, < 2.0.0 (`npm install -g @fission-ai/openspec@^1.2.0`).
  Noch nicht angelegt: `openspec/`.
- `docs/SPECIFICATION.md` ist veraltet (z. B. SMS im Textmodus). Der Code gilt.
- AT-Handbuch (ganze Serie, Firmware kann abweichen):
  https://www.waveshare.com/w/upload/a/af/SIM7500_SIM7600_Series_AT_Command_Manual_V3.00.pdf

## Zielsystem

- Raspberry Pi 4B im Wohnmobil, Home Assistant Container (kein Supervisor), Insellösung.
  Stabilität geht vor neuen Funktionen.
- Das Modem ist gleichzeitig der LTE-Uplink (USB-Netzmodus, `1e0e:9011`, `usb0`,
  getaktet). Geht er verloren, ist der Pi aus der Ferne nicht erreichbar.
- ModemManager ist absichtlich maskiert.
- `/dev/ttyUSB2` gehört einem Wächter-Skript auf dem Host, das bei langem Ausfall
  `AT+CRESET` sendet. Die Integration nutzt `/dev/ttyUSB3`.
- Installiert ist 0.3.0, Option `delete_sms` aus, `sync_location` an.

## Noch ungetestet am Gerät

SMS empfangen, SMS senden, Verhalten bei `AT+CRESET`.

## Regeln für Tests am Gerät

- Jeden Schritt vorher mit Risiko und Rückweg nennen und Zustimmung abwarten.
- Netzmodus, APN, Flugmodus, USB-Modus und Reset nicht ändern.
- Wächter nicht abschalten. Nur ein Prozess darf `ttyUSB3` nutzen.
- Keine Zugangsdaten, PINs oder Rufnummern ins Repo schreiben.
