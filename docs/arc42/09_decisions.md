# 9. Architekturentscheidungen

Begründungen und verworfene Alternativen: `openspec/changes/reliable-sms-channel/design.md`.

| Nr. | Entscheidung |
|---|---|
| D1 | Dauerhafter Leser am seriellen Port |
| D2 | Die SMS-Liste, nicht die SIM, entscheidet, was gemeldet ist |
| D3 | SMS-Liste im HA-Speicher, Zugriff per Dienst |
| D4 | Wiederholung nur vor der Übergabe an das Modem |
| D5 | Empfänger als Untereinträge |
| D6 | Logs immer geschwärzt |
| D7 | Portwahl über die Reihenfolge der USB-Schnittstellen |
| D8 | Positionssensor statt `device_tracker` |
