# Spec Delta

## Purpose

Eingehende SMS verlustfrei an Home Assistant melden und dabei den begrenzten Speicher der SIM benutzbar halten.

## ADDED Requirements

### Requirement: Meldung erst nach vollständigem Start
Das System SHALL für jede eingehende SMS das Ereignis `sim7600_sms_received` mit `sender`, `message` und `timestamp` auslösen, und zwar erst, wenn Home Assistant vollständig gestartet ist.

#### Scenario: SMS während des Neustarts
- **WHEN** eine SMS eintrifft, während Home Assistant nicht läuft oder noch startet
- **THEN** wird das Ereignis nach Abschluss des Starts ausgelöst

### Requirement: Mindestens einmal, im Normalbetrieb genau einmal
Das System SHALL jede SMS mindestens einmal melden. Eine bereits als gemeldet gespeicherte SMS MUST NOT erneut gemeldet werden. Die Meldung wird erst nach dem Auslösen als erledigt gespeichert.

#### Scenario: Neustart von Home Assistant oder Modem
- **WHEN** eine gemeldete SMS nach einem Neustart noch auf der SIM liegt
- **THEN** wird kein weiteres Ereignis ausgelöst

#### Scenario: Absturz zwischen Melden und Speichern
- **WHEN** Home Assistant abstürzt, nachdem das Ereignis ausgelöst, aber bevor die SMS als gemeldet gespeichert wurde
- **THEN** wird die SMS nach dem Start erneut gemeldet

#### Scenario: Fehler beim Lesen
- **WHEN** das Lesen mit Zeitüberschreitung oder Portfehler abbricht
- **THEN** werden die betroffenen SMS bei einer späteren Abfrage gemeldet, auch wenn das Modem sie schon als gelesen führt

### Requirement: Nicht lesbare SMS bleiben sichtbar
Das System SHALL eine SMS, deren Inhalt es nicht dekodieren kann, als nicht lesbar melden und MUST NOT sie ungemeldet verwerfen.

#### Scenario: Dekodierfehler
- **WHEN** eine SMS nicht dekodiert werden kann
- **THEN** wird ein Ereignis mit einem Hinweis statt des Textes ausgelöst und die übrigen SMS werden normal verarbeitet

### Requirement: Lange SMS als eine Nachricht
Das System SHALL die Teile einer langen SMS zu einer Nachricht mit einem Ereignis zusammensetzen.

#### Scenario: Alle Teile vorhanden
- **WHEN** alle Teile einer langen SMS eingetroffen sind
- **THEN** wird genau ein Ereignis mit dem vollständigen Text ausgelöst

#### Scenario: Teil fehlt
- **WHEN** eine Stunde nach dem ersten empfangenen Teil noch Teile fehlen
- **THEN** wird der vorhandene Text gemeldet und als unvollständig gekennzeichnet

### Requirement: Aufbewahrung auf der SIM
Das System SHALL empfangene SMS auf der SIM belassen. Nur wenn weniger als 5 Plätze frei sind, SHALL es die älteste in Home Assistant gespeicherte SMS löschen, die gemeldet oder beim Upgrade als Bestand übernommen wurde, bis wieder 5 Plätze frei sind.

#### Scenario: Genug Platz
- **WHEN** mindestens 5 Plätze frei sind
- **THEN** wird keine SMS gelöscht

#### Scenario: Speicher fast voll
- **WHEN** weniger als 5 Plätze frei sind
- **THEN** werden nur die ältesten gemeldeten oder als Bestand übernommenen SMS gelöscht; noch offene bleiben erhalten

### Requirement: Keine Option zum Sofortlöschen
Das System SHALL die bisherige Option `delete_sms` nicht mehr anbieten und ihren gespeicherten Wert MUST ignorieren.

#### Scenario: Upgrade mit eingeschalteter Option
- **WHEN** eine Installation mit `delete_sms` = an aktualisiert wird
- **THEN** lädt die Integration ohne Fehler und löscht nur noch bei fast vollem Speicher

### Requirement: Bestand beim Upgrade
Das System SHALL beim ersten Start nach dem Upgrade bereits als gelesen geführte SMS ohne Ereignis in die SMS-Liste übernehmen und ungelesene wie neue SMS melden.

#### Scenario: Alte und neue SMS auf der SIM
- **WHEN** beim ersten Start gelesene und ungelesene SMS auf der SIM liegen
- **THEN** lösen nur die ungelesenen ein Ereignis aus, und alle stehen in der Liste
