# ShapeMyGym 3.20 · Den Wiederanlauf üben

Eine Zentrale, zwei Studios und drei Geräteprofile. Ein Wechsel wird im laufenden Betrieb vorbereitet. Die Leitung bestätigt die Umschaltung nach dem Stopp. Anschließend prüft sie die Startfähigkeit und gibt die benötigten Teamplätze erneut frei. Die neue Betriebsprobe übt diese Reihenfolge mit selbst erzeugten Daten.

## Der erste Test dauert wenige Minuten

1. Die vollständige ZIP in einen neuen, beschreibbaren Ordner entpacken. Eine frühere Installation und deren Daten aufbewahren. Einen privaten Rechner ohne Echtdaten verwenden.
2. Unter Windows 11 x64 **61_Betriebsprobe.cmd** öffnen. Unter Linux x64 im ShapeMyGym-Ordner **sh linux-python.sh -B scripts/betriebsprobe320.py** ausführen. Die Laufzeit und der Testbestand sind unabhängig von der bisher eingerichteten Zentrale. Die Probe benötigt zwei lokale Loopback-Adressen, mehrere freie Ports und ein beschreibbares temporäres Verzeichnis.
3. Am Ende den Wert **ok** prüfen. Bei Erfolg stehen dort zwei Standorte, drei Geräte und zwei erhaltene Aufgaben sowie mindestens zwei Startproben je Ablage. Das Feld **sameDevice** ist hier absichtlich wahr. Die Zweitablage befindet sich im selben temporären Ordner und würde bei einem Laufwerksausfall ebenfalls verloren gehen. Die Probe legt keinen Systemdienst an.

| Station | Was die Betriebsprobe tatsächlich prüft |
| --- | --- |
| Start | Eine neue lokale Testzentrale startet, die Leitung legt für Nord und Sued je eine dringende Aufgabe an. |
| Geräte | Die beiden Teamprofile erhalten getrennte Freigaben. Der Kontrollplatz meldet sich in einem eigenen Prozess. |
| Übergabe | Die Profile werden neu vorbereitet und für jedes Gerät einzeln vorgemerkt. Der bestehende Zugang bleibt bis zur Umschaltung funktionsfähig. |
| Unterbrechung | Die Probe beendet die Dienste geordnet. Nach der Umschaltung startet sie die Zentrale ausschließlich mit dem vorhandenen Profil. |
| Zugriff | Die alte Sitzung und beide bisherigen Teamprofile werden abgewiesen. Die beiden Aufgaben sind noch vorhanden. Neue Teamprofile benötigen erneut die Freigabe der Leitung. Erst der laufende Beobachter gilt als verbundene Kontrolle. |
| Rückspiel | Die Probe legt zwei zusätzliche verschlüsselte Sicherungen an. Anschließend wird die Zweitablage befüllt. Die Vorschau startet für jede Ablage mindestens zwei voneinander unterscheidbare Zeitstände. |

## Im eingerichteten Testverbund

| Ziel | Einstieg | Entscheidung |
| --- | --- | --- |
| Sicherungen vor einer Änderung prüfen | [58 · Archivvorschau](archiv320.md) | Bei einer Warnung alle Stände erhalten. Ein erfolgreiches Rückspiel mit der erwarteten letzten Buchung vergleichen. |
| Team und Kontrollstelle umstellen | [49 und 59 · Profilwechsel](wechsel320.md) | Individuelle Folgeprofile ausgeben, Kennungen vergleichen und die Übergabe an allen Plätzen bestätigen. Den Stopp einplanen. |
| Zentrale nach dem Stopp starten | [60 · Wiederanlauf](anlauf320.md) | Bestehendes Profil, Alarmjournal, Sicherung und Schlüssel müssen zusammenpassen. Vor dem Probelauf den ersten regulären Start und die Einrichtung abschließen. |
| Kontrollstelle überprüfen | [51 und 55 · Zweiter Rechner](netz318.md) | Den getrennten Rechner verbinden, den tatsächlichen Empfang nachweisen und die Zuständigkeit für Störungen klären. |

**Wenn eine Prüfung scheitert**, zuerst kontrollieren, welche Zentrale und welcher Datenordner gewählt wurden. Einen unveränderten Stand für die Analyse behalten. Bei einer fehlenden Datenbank oder einem unklaren Schlüssel die [Notfallanleitung](notfall318.md) verwenden. Falls ein Profilwechsel bereits bestätigt wurde, müssen alle betroffenen Geräte auf die neue Generation umgestellt werden. Einen früheren Schlüsselstand nie durch eine improvisierte Mischung einzelner Dateien wiederherstellen.

## Übernahme und Rückweg

Die Version 3.20 ändert die Fachschemata gegenüber 3.19 nicht. Betriebszustände und Vormerkungen sind neu. Vor dem Wechsel zuerst mit einer getrennten Übungskopie prüfen. Den alten Testbetrieb geordnet beenden, getrennt sichern und eine Wiederherstellung mit der bisherigen Ausgabe testen. Keine zwei Versionen auf denselben Datenordner richten. Die ältere Ausgabe versteht die Vormerkung nicht. Für den Rückweg eine getrennte, zusammengehörige Kopie des ursprünglichen Teststands verwenden. Nach einer Umschaltung alte Geräteprofile gesperrt lassen und Zugänge geordnet neu vergeben. Änderungen nach dem Sicherungszeitpunkt vorher abgleichen. Für ältere Bestände gilt zusätzlich der [Übernahmehinweis aus 3.19](Konzeptreview319.md).

## Was vor einem Einsatz bleibt

Die lokale Prüfung vergleicht technische Zustände. Für Nord werden ein eigenständiges Sicherungsmedium, ein physischer Kontrollplatz, ein betreuter Neustart nach Stromausfall, die Abnahme auf Windows und ein protokollierter Lauf über mindestens 72 Stunden benötigt. Sued folgt mit eigener Infrastruktur und eigenem Protokoll. Kein automatischer Wechsel des führenden Systems. Keine echte Zahlung, Türöffnung oder Partnermeldung. Siehe [aktueller Prüfstand](../STATUS.md) und [nächste Aufgaben](ENTWICKLUNGSZIEL.md).
