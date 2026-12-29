# Spec Delta

## Purpose

Die GPS-Position des Modems als reinen Messwert bereitstellen, ohne daraus Anwesenheit abzuleiten.

## ADDED Requirements

### Requirement: Positionssensor
Das System SHALL die letzte bekannte GPS-Position als Sensor mit den Attributen `latitude`, `longitude`, Höhe, Geschwindigkeit und Zeitpunkt des Fixes bereitstellen. Sein Zustand MUST NOT ein Anwesenheits- oder Zonenwert sein.

#### Scenario: Gültiger Fix
- **WHEN** das Modem eine Position liefert
- **THEN** zeigt der Sensor deren Koordinaten

#### Scenario: Fix geht verloren
- **WHEN** nach einem Fix keine Position mehr geliefert wird
- **THEN** bleibt die letzte Position mit ihrem ursprünglichen Zeitpunkt sichtbar

#### Scenario: Noch nie ein Fix
- **WHEN** seit dem Start keine Position geliefert wurde
- **THEN** ist der Sensor unbekannt und ohne Koordinaten

### Requirement: Kein device_tracker
Das System SHALL keinen `device_tracker` mehr bereitstellen und den bisherigen beim Upgrade aus der Entity-Registry entfernen. Die Synchronisierung des HA-Standorts bleibt unverändert.

#### Scenario: Upgrade
- **WHEN** eine Installation mit `device_tracker` aktualisiert wird
- **THEN** ist der Tracker entfernt, der Positionssensor vorhanden und `zone.home` wird wie bisher nachgeführt
