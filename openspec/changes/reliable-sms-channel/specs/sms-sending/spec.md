# Spec Delta

## Purpose

SMS-Alarme und Nachrichten über das Modem senden, mit sichtbarem Ergebnis und Schutz vor Doppelversand und Kosten.

## ADDED Requirements

### Requirement: Senden über Dienst und Empfängerziele
Das System SHALL SMS über den Dienst `sim7600.send_sms` (`number`, `message`) und über je ein `notify`-Ziel pro eingerichtetem Empfänger senden. Empfänger sind in der Oberfläche verwaltbar.

#### Scenario: Senden an eingerichteten Empfänger
- **WHEN** eine Automation das `notify`-Ziel eines Empfängers mit einem Text aufruft
- **THEN** wird der Text an dessen Nummer gesendet

#### Scenario: Senden ohne Datenverbindung
- **WHEN** die Datenverbindung fehlt, das Modem aber antwortet, die SIM bereit und im Mobilfunknetz angemeldet ist
- **THEN** wird die SMS gesendet

### Requirement: Lange SMS
Das System SHALL Texte, die nicht in eine SMS passen, als zusammengehörige lange SMS mit höchstens 5 Teilen senden.

#### Scenario: Text mit mehreren Teilen
- **WHEN** ein Text länger als eine SMS, aber nicht länger als 5 Teile ist
- **THEN** werden alle Teile als zusammengehörige Nachricht an das Netz übergeben

#### Scenario: Text zu lang
- **WHEN** ein Text mehr als 5 Teile bräuchte
- **THEN** wird nichts gesendet und der Aufruf mit einem Fehler abgelehnt

### Requirement: Eindeutiges Ergebnis
Jeder Sendeauftrag SHALL sichtbar mit genau einem Ergebnis enden: `gesendet` (vom Netz angenommen), `Fehler` (sicher nicht gesendet) oder `unbekannt`. Bei `Fehler` und `unbekannt` MUST der Aufruf einen Fehler melden.

#### Scenario: Zeitüberschreitung nach Übergabe
- **WHEN** nach Übergabe des Textes an das Modem keine Antwort kommt
- **THEN** ist das Ergebnis `unbekannt`

#### Scenario: Fehlerantwort nach Übergabe
- **WHEN** das Modem nach Übergabe des Textes mit `+CMS ERROR` oder `ERROR` antwortet
- **THEN** ist das Ergebnis `unbekannt` und der Fehlercode wird angezeigt

#### Scenario: Lange SMS nur teilweise angenommen
- **WHEN** ein Teil übergeben wurde und ein späterer Teil scheitert, auch vor seiner Übergabe
- **THEN** ist das Ergebnis `unbekannt` und nichts wird wiederholt

#### Scenario: Aufruf abgebrochen
- **WHEN** der Aufruf abgebrochen wird
- **THEN** ist das Ergebnis `unbekannt`, falls Text übergeben wurde, sonst `Fehler`

### Requirement: Wiederholung nur ohne Doppelrisiko
Das System SHALL einen Sendeauftrag nur wiederholen, solange noch kein Teil davon an das Modem übergeben wurde. Die Übergabe beginnt mit dem ersten geschriebenen Byte. Die Zahl der Versuche ist von 1 bis 5 einstellbar, Vorgabe 3.

#### Scenario: Modem vor der Übergabe nicht erreichbar
- **WHEN** der Versuch scheitert, bevor der Text übergeben wurde
- **THEN** wird bis zur eingestellten Zahl erneut versucht und danach `Fehler` gemeldet

#### Scenario: Ergebnis unbekannt
- **WHEN** ein Versuch mit `unbekannt` endet
- **THEN** wird nicht wiederholt

### Requirement: Tageslimit
Das System SHALL die Zahl gesendeter SMS-Teile je Kalendertag (Ortszeit) begrenzen. Das Limit ist einstellbar, Vorgabe 20. Jeder Teil zählt ab seiner Übergabe, unabhängig vom Ergebnis; nicht übergebene Teile zählen nicht. Der Zähler MUST Neustarts überstehen.

#### Scenario: Limit erreicht
- **WHEN** ein Auftrag mehr Teile braucht, als das Limit heute noch zulässt
- **THEN** wird nichts davon gesendet, nichts für später vorgemerkt und ein Fehler gemeldet

#### Scenario: Neuer Tag
- **WHEN** ein neuer Kalendertag beginnt
- **THEN** steht das volle Limit wieder zur Verfügung

### Requirement: Notrufsperre
Das System SHALL bei eingeschalteter Sperre das Senden an Notrufnummern, mindestens `110`, `112`, `911` und `999`, ablehnen. Die Sperre ist eine Option und standardmäßig an.

#### Scenario: Notrufnummer bei aktiver Sperre
- **WHEN** an `112` gesendet werden soll, auch mit Leerzeichen oder den Zeichen `/ ( ) - .` geschrieben
- **THEN** wird nichts gesendet und ein Fehler gemeldet

#### Scenario: Sperre ausgeschaltet
- **WHEN** die Option aus ist und an `112` gesendet werden soll
- **THEN** wird der Auftrag wie jeder andere behandelt
