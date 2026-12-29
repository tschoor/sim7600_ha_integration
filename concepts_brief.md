# Konzept-Brief: sim7600 1.0 als Alarm- und Nachrichtenkanal

Author: Timo Schoormann
Date: 2026-12-29

## Overview

**Idee:** Version 1.0 der Home-Assistant-Integration `sim7600` macht aus dem SIM7600G-H einen Alarm- und Nachrichtenkanal, der auch ohne Datenverbindung funktionieren soll:

- Alarme per SMS oder Sprachanruf (gesprochener Text per TTS, falls die Firmware das kann)
- eingehende SMS und Anrufe als Ereignisse für Automationen
- Standort (GPS oder Mobilfunkzelle), Funk- und Hardware-Status

**Ergebnis in Kürze:**

- Ausgehende SMS erscheinen machbar, sind aber auf dem Gerät noch nie getestet.
- Sprachanrufe und TTS sind ungeprüft. Sie könnten den LTE-Uplink stören.
- Die vorhandene Version 0.3.0 ist für einen Alarmkanal nicht zuverlässig genug. Eingehende SMS können unbemerkt verloren gehen.
- Vor der Planung sollte ein Versuch am Gerät stehen.

**Grundlage:** Sieben Reviewer haben Code, Dokumente und Teile des AT-Handbuchs gelesen. Am Gerät wurde nichts ausgeführt. Das Handbuch gilt für die ganze Serie, die Firmware des Geräts kann abweichen. Aussagen zum Mobilfunknetz (Rückfall auf 2G/3G) sind Allgemeinwissen und nicht belegt.

| Reviewer | Status |
|---|---|
| egm-design | abgeschlossen |
| egm-codebase-details | abgeschlossen |
| egm-zoom-out | abgeschlossen |
| egm-comprehension | abgeschlossen |
| egm-implementation-readiness | abgeschlossen |
| egm-structural | abgeschlossen |
| egm-inventive-catalyst | abgeschlossen |

## Analysis

Pfade ohne Ordner liegen in `custom_components/sim7600/`.

### Blocker

**B1. SMS und Sprache sind mit dieser SIM unbewiesen.**
Senden und Empfangen mit 0.3.0 wurden nie getestet. Ob Anrufe, VoLTE und TTS funktionieren, ist offen. Das ganze Konzept hängt daran.

**B2. Ein Anruf kann den LTE-Uplink unterbrechen.**
Ohne VoLTE fällt ein Anruf vermutlich auf 2G/3G zurück oder scheitert. Daten können dann stocken oder ausfallen. Das gilt auch für eingehende Anrufe, also kann jeder, der die SIM anruft, das auslösen. Das widerspricht der Vorgabe, den Uplink nicht zu gefährden.

**B3. Eingehende SMS können still verloren gehen (schon heute).**
- `AT+CMGL=0` markiert Nachrichten beim Auflisten als gelesen (`modem.py:225`). Sie werden nicht erneut geholt.
- Die erste Abfrage läuft schon beim Start (`__init__.py:66`). Die Ereignisse feuern, bevor Automationen vermutlich zuhören.
- Dekodierfehler, Timeout oder ein Fehler beim Löschen verlieren ebenfalls Nachrichten.
- `delete_sms` ist standardmässig aus. Der SMS-Speicher läuft irgendwann voll, neue SMS werden dann abgewiesen.

**B4. Anrufe und spontane Modemmeldungen kann der Code nicht empfangen.**
`modem.py` liest nur, während ein Befehl läuft. `RING`, `+CLIP`, `+CMTI` landen später in fremden Antworten. `NO CARRIER` und `BUSY` gelten nicht als Ende und führen zum Timeout. Für Anrufereignisse braucht es einen Umbau: ein dauerhafter Leser, der Meldungen und Antworten trennt. Zuerst ist zu prüfen, an welchem Port diese Meldungen ankommen (`AT+CATR`), denn `ttyUSB2` gehört dem Wächter.

**B5. Zustellung von Alarmen ist nicht definiert.**
- Ein Sendeversuch, keine Warteschlange (`__init__.py:36-48`).
- Nach einem Timeout ist unklar, ob die SMS raus ist. Ein neuer Versuch kann sie doppelt senden.
- "Vom Netz angenommen" heisst nicht "beim Handy angekommen". "Angerufen" heisst nicht "gehört" (Mailbox).

### Major

**M1. "Funktioniert ohne Daten" hat enge Grenzen.**
Abgedeckt sein können: Datenvolumen leer, APN- oder `usb0`-Problem, zu schwaches Netz für Daten (jeweils nur, wenn SMS dann noch geht). Nicht abgedeckt: kein Netz, Pi, HA oder Strom weg, Modem hängt, SIM gesperrt oder ohne Guthaben. Stille bedeutet also nicht, dass alles gut ist.

**M2. Der LTE-Wächter arbeitet gegen den Kanal.**
Bei langem Ausfall sendet er `AT+CRESET`, genau wenn der Alarmkanal gebraucht wird. Das kann SMS oder Anruf abbrechen. Modemeinstellungen (`CLIP`, `CNMI`, `CDTAM`) müssen nach jedem Neustart des Modems neu gesetzt werden.

**M3. TTS spricht vermutlich kein Deutsch.**
Das Handbuch nennt für `AT+CTTS` nur Englisch und Chinesisch. Ersatzweg: WAV-Datei erzeugen, auf das Modem oder die TF-Karte laden und in den Anruf abspielen (`AT+CDTAM=1`). Ungeprüft.

**M4. Fallen bei Anrufbefehlen.**
`ATH` legt bei der Voreinstellung `AT+CVHU=1` nicht auf; `AT+CHUP` verwenden. Ein Anruf braucht eine Ablaufsteuerung mit fester Höchstdauer und sicherem Auflegen. `112` wird vom heutigen Nummernmuster akzeptiert und sollte gesperrt werden.

**M5. Kosten und Sturm von Alarmen.**
Ein flatternder Sensor kann unbegrenzt SMS auslösen. Es fehlen Sperrzeit, Tageslimit und begrenzte Warteschlange.

**M6. Man merkt nicht vorab, ob der Kanal funktioniert.**
Es fehlen Anzeigen für "SMS bereit", letzter Sendeerfolg, Fehlercode und Speicherbelegung. Heute bleiben alte Werte nach Fehlern stehen.

**M7. Zelle-Ortung (LBS) widerspricht dem Umfang.**
`AT+CLBS` braucht eine Datenverbindung im Modem und einen Server. Ohne Daten geht es nicht. Die Zell-ID aus `CPSI` kann als Diagnosewert bleiben.

**M8. USB-Erkennung und Portwahl.**
`manifest.json` passt nur auf PID 9001, das Gerät meldet 9011. 9011 einfach zu ergänzen würde alle seriellen Schnittstellen anbieten, auch den Wächter-Port. Die README nennt `ttyUSB2` als Möglichkeit. Doppelte Einträge für dasselbe Modem sind möglich.

**M9. Verträge und Dokumente.**
- Dienst `sim7600.send_sms`, Ereignis `sim7600_sms_received` und die Entity-IDs beim Umbau beibehalten.
- `docs/SPECIFICATION.md` ist veraltet (z. B. SMS im Textmodus). `docs/arc42/01_intro_goals.md` nennt Telefonie-Steuerung über MQTT.
- Lange SMS: Senden ist auf 160 bzw. 70 Zeichen begrenzt, empfangene Teile kommen als einzelne Ereignisse an.

**M10. Datenschutz in Logs.**
Koordinaten stehen auf INFO im Log, im Debug-Modus auch SMS-Rohdaten mit Absender und Text.

### Widersprüche und mögliche Auflösungen

| Widerspruch | Auflösung (Vorschlag) |
|---|---|
| Ein Modem ist Uplink und Alarmkanal | SMS als gesicherte Stufe, Sprache nur als freiwillige Stufe nach bestandenem Test |
| Alarm soll zuverlässig sein, Senden ist einmalig | Ausgangsspeicher mit Ablaufzeit und Status "unbekannt", oder Wiederholung in der Automation (offen) |
| Ereignisse sollen sicher sein, sie feuern aber nur einmal | SMS-Speicher des Modems als Eingangskorb: nach HA-Start zustellen, Doppelte erkennen, erst danach löschen |
| Ausfall soll gemeldet werden, das meldende System fällt aus | Totmannschalter ausserhalb des Fahrzeugs, z. B. tägliche Lebenszeichen-SMS, die das Handy erwartet |
| Fernsteuerung ist bequem, die Anruferkennung fälschbar | Vorlage mit Einmalcode, der an die eigene Nummer geht (nicht im Kern) |

## Goals vs. Non-Goals

### Vorgegeben (aus der Aufgabenbeschreibung)

**Ziele**
- Alarme per SMS oder Anruf (TTS, falls unterstützt)
- Eingehende SMS und Anrufe als Ereignisse
- Standort über GPS oder Mobilfunkzelle, Funk- und Hardware-Status
- Kanal soll bei fehlender Datenverbindung weiterarbeiten
- Empfänger sind der Besitzer und sein Handy
- Nutzbar für andere HACS-Nutzer, getestet nur auf der eigenen Hardware

**Nicht-Ziele**
- Netzwerkdienste im Modul (TCP, HTTP, FTP, MQTT, NTP usw.)
- Alles, was den LTE-Uplink gefährdet
- Eingebaute Fahrzeugsteuerung per SMS oder Anruf (über eigene Automationen möglich)
- Riskante Steuerbefehle: fehlen oder nur ausdrücklich freigeschaltet

### Vorschläge der Reviewer (noch nicht entschieden)

- Im Ziel nennen, welche Ausfälle abgedeckt sind, und dass dies kein zertifiziertes Alarmsystem ist.
- Den ursprünglichen Wunsch "1:1 die Funktionen der Waveshare-Dokumentation" durch eine Liste ersetzen: unterstützt, freiwillig, ausgeschlossen, ungetestet. So wie formuliert widerspricht er dem Umfang.
- LBS, Audiobuchse, TF-Karte und Aufnahme nicht in 1.0 (TF-Karte wäre für den WAV-Ersatzweg zu TTS nötig).
- Kein Dienst für freie AT-Befehle. `CUSBPIDSWITCH`, `CFUN`, `CRESET`, `CNMP`, `CGDCONT`, `NETOPEN` nie anbieten.

## Alternatives Weighed

Keine dieser Alternativen ist entschieden oder verworfen.

| Frage | Option A | Option B | Einschätzung der Reviewer |
|---|---|---|---|
| Eigene Integration oder vorhandene | `sim7600` ausbauen | HA-Integration `sms` (Gammu), ggf. Community-Lösung für Anrufe | Kurzer Versuch empfohlen; nicht geprüft. Für eigenen Code spricht: GPS und SMS auf einem Port |
| Umfang 1.0 | Nur zuverlässige SMS | SMS plus Anruf (mit oder ohne TTS) | Mehrheit: SMS zuerst |
| Anruf | Nur klingeln lassen, Inhalt per SMS | Gesprochene Nachricht | Klingeln ist einfacher; TTS später |
| Wiederholungen | In HA-Automationen | Ausgangsspeicher in der Integration | Uneinig |
| Transport | Abfragen beibehalten (reicht für SMS) | Dauerhafter Leser für Modemmeldungen | Für Anrufereignisse ist B nötig; ob schon in 1.0, ist offen |
| Eingehende Anrufe | Zurückstellen | In 1.0 | Offen; steht in der Hypothese |
| HA-Oberfläche | Dienst `send_sms` und Bus-Ereignis | Zusätzlich `notify`- und `event`-Entities | `notify` pro Empfänger empfohlen; Ereignisform vor 1.0 festlegen |
| TTS auf Deutsch | Modem-TTS | WAV aus HA (z. B. Piper) | Am Gerät prüfen |
| Ausfall des ganzen Systems | Nichts tun, nur dokumentieren | Externer Totmannschalter als Vorlage | B kostet SMS und kann in Funklöchern Fehlalarm geben |
| Wächter-Konflikt | Nur Warteschlange übersteht den Reset | "Beschäftigt"-Sperre, die der Wächter beachtet (mit Zeitlimit) | B koppelt Integration und Host-Skript und kann die Erholung verzögern |

## Key Decisions & Staging for Next Steps

### Festgelegt

Die Punkte unter "Vorgegeben", ausser den hier geänderten.

- **2026-12-29:** 1.0 ist zuverlässiges SMS (Stufe 0 und 1). Anrufe und Sprachansage kommen frühestens in 1.1. Damit sind Anruf-Alarme, Anruf-Ereignisse und TTS nicht Teil von 1.0.
- **2026-12-29, Paket für 1.0** (diese Punkte ersetzen die offenen Entscheidungen 2 bis 6):
  - Eingehende SMS erst melden, wenn HA vollständig gestartet ist, ohne Doppelte. Sie bleiben auf der SIM; nur bei fast vollem Speicher wird die älteste bereits gemeldete gelöscht.
  - Senden: bis zu 3 Versuche, nur wenn die SMS sicher nicht raus ist. Unklares Ergebnis wird gemeldet, nicht wiederholt.
  - `camper-lte-watch` bleibt unverändert.
  - In 1.0: mehrere Empfänger (`notify`), lange SMS, Tageslimit, Anzeigen für "SMS bereit", letzten Sendefehler, Speicherbelegung.
  - Nicht in 1.0: Zustellberichte, Mobilfunkortung (LBS).
  - Totmannschalter nur als Beispiel-Automation in der Doku.

### Offene Entscheidungen

1. Entschieden: Anrufe nicht in 1.0 (siehe Festgelegt).
2. Wer wiederholt fehlgeschlagene Alarme, wie lange, und gibt es eine Eskalation (SMS, dann Anruf)?
3. Zustellregeln für eingehende SMS: wann gelten sie als zugestellt, wann werden sie gelöscht?
4. Wie werden Integration und `camper-lte-watch` abgestimmt?
5. LBS: streichen (Empfehlung) oder behalten? Die Hypothese nennt Zell-Ortung.
6. Braucht 1.0 Zustellberichte, mehrere Empfänger, lange SMS, Limits?

### Vorgeschlagene Stufen

**Stufe 0: Versuche am Gerät, ohne Code.** Jeder Schritt nur nach Zustimmung, mit genanntem Risiko und Rückweg.
- Nur Abfragen: `CGMR`, `CPIN?`, `CREG?`, `CEREG?`, `CPSI?`, `CNSMOD?`, `CSCA?`, `CPMS?`, `CNMI?`, `CATR?`, `CLIP?`, `CVHU?`, `CDTAM?`, `CTTS=?`. Dafür darf nur ein Prozess `ttyUSB3` nutzen.
- SMS senden und empfangen, auch Umlaute und lange Texte.
- Prüfen, an welchem Port Modemmeldungen ankommen; Werte danach zurücksetzen.
- Nur vor Ort: ein- und ausgehender Anruf mit Ping über `usb0`, Netzart und Erholungszeit notieren. TTS nur, wenn das besteht.
- Ein Reviewer schlug vor, dafür den Wächter zu pausieren. Die Arbeitsanweisung verbietet das Abschalten von Wächtern. Ob eine befristete Pause in Frage kommt, muss der Besitzer ausdrücklich entscheiden.
- Kurzer Vergleich mit der Gammu-Integration.

**Stufe 1: Zuverlässige SMS.**
Verlustfreier Empfang, Speicherpflege, klares Sendeergebnis (gesendet, Fehler, unbekannt), Diagnoseanzeigen, Schutz vor SMS-Sturm, PID-9011-Korrektur mit sicherer Portwahl, Tests mit simuliertem Modem (inkl. Reset und Timeout), Upgrade- und Rückweg-Test.

**Stufe 2: Anrufe, nur bei bestandenem Test.**
Umbau des Transports, Ablaufsteuerung mit Höchstdauer, zunächst nur Klingeln, als freiwillige Option.

**Stufe 3: TTS oder WAV-Ansage** und weitere Extras, nur bei Bedarf und bestandenem Test.

Version 1.0 erscheint nach Stufe 1. Die Anruf-Versuche aus Stufe 0 werden für 1.0 nicht gebraucht.

### Vorgeschlagene Abnahmekriterien

- Ein SMS-Alarm geht bei abgeschalteter Datenverbindung innerhalb einer festgelegten Zeit raus.
- Jeder Sendeversuch endet sichtbar mit Erfolg, Fehler oder unbekannt.
- Jede eingehende SMS erzeugt mindestens ein Ereignis, auch nach HA- oder Modem-Neustart.
- Ein Anruf hat eine Höchstdauer und wird auch bei Fehlern beendet.
- Der Uplink verliert pro Anruf höchstens eine festgelegte Zeit.

### Dokumentation

Das Konzept nach Annahme in `docs/arc42/` festhalten (Ziele, Randbedingungen, Bausteine, Entscheidungen, Risiken). `docs/SPECIFICATION.md` auf das Verhalten kürzen und aktualisieren.
