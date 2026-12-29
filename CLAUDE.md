# sim7600: Home-Assistant-Integration für das Waveshare SIM7600G-H 4G HAT

Antworte auf Deutsch, kurz und konkret. Allgemeine Code-Standards stehen in `GEMINI.md`
und `DEVELOPMENT_WORKFLOW.md` (Git Flow).

## Stand (29.12.2026)

- Version 1.0.0 ist implementiert und mit simuliertem Modem getestet. Als Testversion veröffentlicht; die
  **Abnahme am Gerät läuft**.
- Offen: `openspec/changes/reliable-sms-channel/tasks.md`, Gruppe 1 (Stufe 0) und 7.2 bis 7.4.
- Konzept: `concepts_brief.md`; Verhalten und Aufbau: `openspec/changes/reliable-sms-channel/`.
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
- Installiert ist die Testversion 1.0.0-dev.9982642 (29.12.2026, manuell nach
  `/opt/homeassistant/custom_components/`, kein HACS), "SMS Ready" an; `sync_location` an.

## Am Gerät geprüft (1.0.0-dev.9982642, 29.12.2026)

Kurze und lange SMS in beide Richtungen, Empfang während eines HA-Neustarts.

## Noch ungetestet am Gerät

Verhalten bei `AT+CRESET`, Rückweg auf 0.3.0, Position, Meldungen (`+CMTI`) an `ttyUSB3`, Portreihenfolge.
Laut Autor (29.12.2026) funktionieren SMS; getestet mit 0.3.0.

## Regeln für Tests am Gerät

- Jeden Schritt vorher mit Risiko und Rückweg nennen und Zustimmung abwarten.
- Netzmodus, APN, Flugmodus, USB-Modus und Reset nicht ändern.
- Wächter nicht abschalten. Nur ein Prozess darf `ttyUSB3` nutzen.
- Keine Zugangsdaten, PINs oder Rufnummern ins Repo schreiben.
