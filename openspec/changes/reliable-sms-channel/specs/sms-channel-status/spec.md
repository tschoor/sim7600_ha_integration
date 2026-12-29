# Spec Delta

## Purpose

Vor einem Alarm erkennbar machen, ob das Modem sendebereit ist, was zuletzt schiefging und wie voll der SIM-Speicher ist.

## ADDED Requirements

### Requirement: Anzeige "SMS bereit"
Das System SHALL anzeigen, ob der Kanal sendebereit ist: Modem antwortet, SIM ist bereit und im Mobilfunknetz angemeldet (Heimnetz oder Roaming). Sie MUST NOT auf zwischengespeicherten Werten beruhen. Ob das Netz eine SMS annimmt, etwa bei fehlendem Guthaben, zeigt sie nicht.

#### Scenario: Modem antwortet nicht
- **WHEN** eine Abfrage des Modems scheitert
- **THEN** zeigt die Anzeige nicht "bereit"

#### Scenario: Nur die Datenverbindung fehlt
- **WHEN** nur die Datenverbindung fehlt
- **THEN** bleibt die Anzeige "bereit"

### Requirement: Letzter Sendefehler
Das System SHALL den letzten Auftrag mit Ergebnis `Fehler` oder `unbekannt` mit Zeitpunkt, Ergebnis und Grund anzeigen, auch nach späteren Erfolgen und nach Neustarts.

#### Scenario: Erfolg nach Fehler
- **WHEN** nach einem Fehler eine SMS gesendet wird
- **THEN** bleibt der letzte Fehler mit seinem Zeitpunkt sichtbar

### Requirement: Speicherbelegung
Das System SHALL belegte und gesamte Plätze des SIM-Speichers anzeigen.

#### Scenario: Speicher voll mit ungemeldeten SMS
- **WHEN** kein Platz frei ist und keine gemeldete SMS gelöscht werden kann
- **THEN** zeigt die Anzeige die volle Belegung und eine Warnung steht im Log

### Requirement: Keine personenbezogenen Daten im Log
Das System MUST NOT Rufnummern, SMS-Texte oder Koordinaten in die Logs der Integration schreiben, auf keiner Stufe und auch nicht im Debug-Modus.

#### Scenario: Debug-Modus
- **WHEN** der Debug-Modus an ist und SMS oder GPS-Daten verarbeitet werden
- **THEN** enthält das Log weder Nummern noch Texte noch Koordinaten
