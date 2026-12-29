# 8. Querschnittliche Konzepte
* **Logging:** Standard-Python-Logger. Rufnummern, SMS-Texte und Koordinaten werden nie protokolliert.
* **Asynchronität:** Vermeidung von blockierenden Aufrufen auf dem Haupt-Thread von Home Assistant.
* **Transport:** Ein Leser je Port trennt Befehlsantworten von Meldungen; höchstens ein Befehl gleichzeitig.
* **Speicher:** Ein HA-`Store` je Config Entry hält SMS-Liste, bekannte PDUs, Tageszähler und letzten Fehler.
