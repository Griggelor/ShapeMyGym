# Projektregeln für ShapeMyGym

1. Vor Änderungen README.md, STATUS.md, ROADMAP.md und die betroffenen Modulhandbücher lesen. Für Reviews SW-Review.txt verwenden. Auf Deutsch und mit nachvollziehbaren Messwerten dokumentieren.
2. Nord zuerst, Sued als getrennten Standort mitprüfen. Der aktuelle Stand ist ein lokaler Testbetrieb. Reale Daten, Zahlungen, Partnermeldungen, Türbefehle und externe Veröffentlichungen benötigen einen eigenen Auftrag und eine freigegebene Umgebung.
3. Neue Geschäftsvorgänge brauchen serverseitige Rollen- und Standortprüfung, unverwechselbare Referenzen und Tests für Duplikate, Fehler und Wiederanlauf. Geld in Cent rechnen. Vertrags- und Zeitgrenzen mit Berliner Datum testen.
4. MCP und Modell dürfen nur dieselben zugelassenen Fachfunktionen benutzen. Keine freie SQL-Ausführung, keine geheimen Werte in Protokollen und kein automatisches Umgehen einer menschlichen Freigabe.
5. Tests mit Wegwerfdatenbanken ausführen. Für Schemaänderungen Migration, Sicherung und Rückspielprobe mitliefern. Demo- und Arbeitsbestand der Nutzer unangetastet lassen.
6. Kleine Änderungen getrennt prüfen. Bei paralleler Arbeit Dateien klar zuweisen. Keine rekursive Delegation. Vor einer Übergabe Fachtests, Serverprobe, Browserabläufe und Tests aus einer frisch entpackten Kopie durchführen und dokumentieren.
7. Portabilität grundsätzlich erhalten. Reguläre Tests und Betrieb sollen ohne Paketinstallation laufen. Native Ergebnisse je Betriebssystem getrennt ausweisen. Offene Windows-Nachweise und Partnerfreigaben als offen dokumentieren.
8. Weder produktive Dateien noch den privaten Laufzeitordner in Git übernehmen. Ohne ausdrückliche Freigabe keine Veröffentlichung, Partneranfrage oder Remote-Änderung.
