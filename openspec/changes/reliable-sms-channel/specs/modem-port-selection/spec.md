# Spec Delta

## Purpose

Das Modem im USB-Netzmodus erkennen und einen AT-Port wählen, ohne Ports anderer Programme zu stören.

## ADDED Requirements

### Requirement: Erkennung im Netzmodus
Das System SHALL Modems mit VID `1E0E` und PID `9001` oder `9011` erkennen.

#### Scenario: Netzmodus
- **WHEN** ein Modem mit PID `9011` neu angeschlossen ist
- **THEN** wird seine Einrichtung genau einmal angeboten

### Requirement: Fremde Ports schonen
Das System SHALL bei Erkennung und Auswahl den für andere Dienste reservierten AT-Port (bei `9011`: `ttyUSB2`) nicht vorschlagen und MUST NOT an einen Port Befehle senden, den der Benutzer nicht gewählt hat.

#### Scenario: Mehrere serielle Schnittstellen
- **WHEN** das Modem mehrere serielle Schnittstellen anbietet
- **THEN** ist der Wächter-Port weder vorgeschlagen noch wird er zur Prüfung geöffnet

### Requirement: Bestehende Einrichtung bleibt
Das System SHALL eine bestehende Einrichtung beim Upgrade mit demselben Port und denselben Entity-IDs weiterbetreiben und MUST NOT für dasselbe Modem einen zweiten Eintrag anbieten.

#### Scenario: Upgrade mit eingerichtetem Modem
- **WHEN** eine bestehende Installation auf `ttyUSB3` aktualisiert wird
- **THEN** läuft sie ohne neue Einrichtung weiter und es erscheint kein Erkennungsvorschlag

#### Scenario: Gespeicherter Pfad ohne feste Zuordnung
- **WHEN** eine bestehende Einrichtung einen Pfad wie `/dev/ttyUSB3` gespeichert hat
- **THEN** wird er beim Upgrade auf den stabilen Pfad derselben Schnittstelle umgestellt
