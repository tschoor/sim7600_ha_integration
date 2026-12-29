# Stufe 5: Zoom-Out und Widerspruchsprüfung

Ziel: `openspec/changes/reliable-sms-channel/`. Zwei frische Reviewer (`egm-zoom-out`, `egm-inventive-catalyst`). Gekürzte Fassung ihrer Berichte, alle Befunde enthalten. Am Gerät ist nichts belegt.

## Zoom-Out (nicht bestanden: 1 Blocker, 3 Major, 5 Nit)

| Nr. | Stufe | Ort | Befund | Vorschlag |
|---|---|---|---|---|
| ZB1 | Blocker | `design.md` Goals, D1 | Der Dauerleser dient vor allem 1.1. 1.0 braucht ihn nicht ("der Empfang funktioniert auch ohne sie"), er gefährdet aber funktionierendes GPS und Status. | In 1.0 je Befehl lesen und im Intervall auflisten, Leser mit den Anrufen entwerfen; sonst aus 1.0-Bedarf begründen. |
| ZM1 | Major | `proposal.md` "SMS-Speicher", D3 | SMS-Verlauf, `get_messages` und 5er-Sensor sind im "Why" nicht begründet. | Eigener Change, oder Bedarf nennen und 5er-Sensor streichen. |
| ZM2 | Major | `specs/position-reporting`, D8 | Der BREAKING-Ersatz des Trackers hat nichts mit SMS zu tun und erhöht Upgrade- und Rückweg-Risiko. | Eigener Change. |
| ZM3 | Major | D9 | Für "Gammu deckt den Bedarf" fehlen Kriterien; das Argument GPS und SMS auf einem Port fehlt. | Muss-Kriterien nennen, früh entscheiden. |
| ZN1 | Nit | `sms-sending`, `proposal.md` | Optionen auf Vorrat (Versuche, abschaltbare Notrufsperre); Proposal sagt noch "Vorschlag: standardmäßig an". | Angleichen, ggf. vereinfachen. |
| ZN2 | Nit | D7 | `if02` wird für alle HACS-Nutzer ausgeblendet; die Spec verlangt nur "nicht vorschlagen". | Hinweis statt Ausblenden. |
| ZN3 | Nit | `position-reporting` | Höhe, Geschwindigkeit, Fix-Zeit gibt es schon als Sensoren. | Attribute kürzen oder begründen. |
| ZN4 | Nit | `design.md` Architecture | `pdu.py`, bestehende Nummernnormalisierung, `Store`, `async_at_started` nicht genannt. | Ergänzen. |
| ZN5 | Nit | D1 | Byte-Erkennung von `> ` ist Implementierungsdetail und im Code schon gelöst. | Kürzen. |

## Widerspruchsprüfung (6 Major, 3 Nit)

| Nr. | Stufe | Ort | Befund | Auflösung | Folgekosten |
|---|---|---|---|---|---|
| F1 | Major | D4, `sms-sending` | Im Funkloch kommt vermutlich die Eingabeaufforderung und erst dann `+CMS ERROR`; die Wiederholung greift dann nie. | Netzanmeldung vor Übergabe prüfen; kurze Positivliste sicherer CMS-Codes, in Stufe 0 belegen. | Falsch eingestufter Code führt zu Doppelversand. |
| F2 | Major | `sms-sending` Tageslimit, Status | Ein Sturm verbraucht das Limit, danach wird der echte Alarm verworfen; die Sperrzeit aus dem Brief fehlt; "bereit" ignoriert das Limit. Offen: zählt ein `Fehler` mit? | Sperrzeit für gleiche Texte, Limit in der Anzeige sichtbar. | Gewollte Wiederholungen werden unterdrückt. |
| F3 | Major | D2, `sms-receiving` | Abbruch des Upgrade-Laufs verschluckt ungelesene SMS, entgegen der Spec. | Merker "Upgrade läuft" speichern, dann alles als offen behandeln; oder einzeln lesen. | Alte SMS können erneut melden. |
| F4 | Major | D3, `sms-history` | Sofortiges Neuschreiben der ganzen Liste; auch abgelehnte Aufträge wachsen unbegrenzt. | Kritischen Zustand getrennt speichern, Historie gebündelt, Höchstzahl. | Zwei Speicher, mögliche Lücken in der Liste. |
| F5 | Major | D4 | Pausendauer, Gesamtfrist und Sperre während Pausen fehlen; ein Modem-Reset wird nicht überbrückt. | Gesamtfrist mit wachsenden Pausen, Sperre freigeben. | Längere Aufrufe, geänderte Reihenfolge. |
| F6 | Major | `design.md` Coordinator, `sms-channel-status` | Der bisherige Wert-Cache widerspricht "kein alter bereit-Wert". | Bereitschaft nur aus frischen Antworten. | Anzeige kann flattern. |
| F7 | Nit | `sms-sending`, D4 | Wiederholung bei teilweise gesendeter langer SMS ist widersprüchlich. | Je Teil wiederholen, danach `unbekannt`. | Fortschritt je Teil halten. |
| F8 | Nit | `sms-receiving` | Nachzügler-Teile nach 1 h sind nicht geregelt. | Als Ergänzung melden. | Zwei Ereignisse je Nachricht. |
| F9 | Nit | `position-reporting` | Letzte Position geht beim Neustart verloren. | `RestoreSensor`. | Veraltete Position möglich. |

In `modem-port-selection` kein falscher Kompromiss.
