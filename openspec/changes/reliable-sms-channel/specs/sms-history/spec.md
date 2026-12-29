# Spec Delta

## Purpose

Eine dauerhafte, von der SIM unabhängige SMS-Liste in Home Assistant für empfangene und gesendete SMS.

## ADDED Requirements

### Requirement: Alle SMS bis zur Grenze
Das System SHALL jede empfangene SMS und jeden Sendeauftrag, auch abgelehnte, in einer Liste führen, bis Höchstalter oder Höchstzahl erreicht sind, mit Richtung, Rufnummer, Text, Zeitstempel und bei gesendeten dem Ergebnis.

#### Scenario: Gemischter Verlauf
- **WHEN** eine SMS empfangen und eine gesendet wurde
- **THEN** enthält die Liste beide, nach Zeit geordnet und nach Richtung unterscheidbar

#### Scenario: Abgelehnter Auftrag
- **WHEN** ein Auftrag am Tageslimit oder an der Notrufsperre scheitert
- **THEN** steht er mit Ergebnis `Fehler` und Grund in der Liste

### Requirement: Abrufbar und dauerhaft
Die Liste SHALL in Home Assistant für Benutzer und Automationen abrufbar sein, Neustarts überstehen und vom Löschen auf der SIM unberührt bleiben.

#### Scenario: Löschen auf der SIM
- **WHEN** eine SMS wegen fast vollem Speicher von der SIM gelöscht wird
- **THEN** bleibt ihr Eintrag in der Liste

#### Scenario: Großer Verlauf
- **WHEN** die Liste viele Einträge enthält
- **THEN** sind alle abrufbar, nicht nur die neuesten

### Requirement: Aufbewahrung nach Alter
Das System SHALL Einträge entfernen, die länger als ein einstellbares Höchstalter in der Liste stehen, Vorgabe 90 Tage. Noch auf der SIM liegende SMS MUST NOT dadurch erneut gemeldet werden.

#### Scenario: Eintrag abgelaufen
- **WHEN** ein Eintrag das Höchstalter überschreitet
- **THEN** verschwindet er aus der Liste

#### Scenario: Abgelaufen, aber noch auf der SIM
- **WHEN** die zugehörige SMS noch auf der SIM liegt
- **THEN** wird weder ein Ereignis ausgelöst noch der Eintrag neu angelegt

### Requirement: Höchstzahl
Das System SHALL höchstens 2000 Einträge führen und beim Überschreiten den ältesten entfernen.

#### Scenario: Liste voll
- **WHEN** ein Eintrag zu 2000 vorhandenen hinzukommt
- **THEN** wird der älteste entfernt

### Requirement: Löschen beim Entfernen
Das System SHALL die gespeicherte Liste löschen, wenn die Integration entfernt wird.

#### Scenario: Integration entfernt
- **WHEN** der Benutzer die Integration entfernt
- **THEN** bleiben keine SMS-Texte oder Rufnummern in ihrem Speicher zurück
