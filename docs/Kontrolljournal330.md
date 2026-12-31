# Bestätigte Vorgänge nach einer Sicherung wiederherstellen

Eine Sicherung von 08 Uhr enthält eine um 09 Uhr gebuchte Kursstunde noch nicht. Die [Journalprobe](../scripts/journalprobe330.py) sichert deshalb zusätzlich den Auftrag und die ursprüngliche Antwort. Sie prüft beim Wiederanlauf, ob sich die fehlende Änderung aus demselben Ausgangsstand mit genau derselben Wirkung wiederholen lässt.

## Probe ausführen

Im Quellprojekt mit Python 3.12 oder 3.13 ausführen. Im portablen Linux-Paket `python` durch `sh linux-python.sh` ersetzen.

```sh
python -B scripts/journalprobe330.py
python -B -m unittest -v tests.test_journal330
```

Die Probe legt ausschließlich frische Übungsbestände in temporären Ordnern an. Der [Labordienst](../app/kontrolljournal330.py) hat keinen öffentlichen Endpunkt. Die reguläre Verwaltung schreibt kein zweites Journal. Der Versuch verwendet die vorhandenen Rollen und die fachlichen Routinen für Kursplätze, lokale Kartensimulation und Standortprofile. Es gibt keine Verbindung zu Banken oder Zutrittsgeräten.

## Was als bestätigt gilt

1. Der Dienst sperrt den lokalen Bestand und danach das getrennte SQLite-Journal. Vor dem Ausführen prüft er Standortrechte, die Schreibgeneration, die bisherige Eintragsfolge und den Fachstand. Ausstehende Einträge werden zuerst nachgeführt.
2. Er führt den Auftrag in einer offenen Transaktion aus. Das Journal erhält die geordnete Eingabe, Benutzerkennung, Standort, Geschäftszeit samt Kennzeichen der wiederholten Herbststunde, Antwort und einen Prüfwert über den neuen Fachstand. Lokale Fortschrittsfelder und das bei einer Wiederherstellung ergänzte Audit sind vom Vergleich ausgenommen.
3. Der Journaleintrag wird vor der lokalen Buchung festgeschrieben. Erst danach sendet der Dienst die Antwort. Fehlt diese, muss der Aufrufer dieselbe Vorgangskennung verwenden. Bei gleicher Person, gleichem Standort und gleicher Eingabe liefert der Dienst die vorhandene Antwort. Eine andere Eingabe unter dieser Kennung ergibt einen Konflikt.
4. Zum Wechsel sperrt der Dienst das Journal und übergibt den letzten Vergleichswert. Der Ersatzdienst benötigt die passende wiederhergestellte Sicherung, das vollständige Journal und diesen Wert. Er vergleicht bei jedem nachgeführten Auftrag die Antwort und den Fachstand. Erst nach vollständigem Abgleich darf die nächste Schreibgeneration übernehmen.

## Was im Test ausfallen darf

| Unterbrechung | Erwartetes Ergebnis |
| --- | --- |
| Vor dem Festschreiben im Journal | Beide Transaktionen werden verworfen. Ein neuer Versuch erzeugt genau eine Buchung. |
| Nach dem Festschreiben im Journal, vor der lokalen Bestätigung | Der erste Versuch ist verbindlich. Der Dienst trägt die Buchung nach und erkennt die Wiederholung. |
| Nach der Übernahme im Ersatzbestand, vor Freigabe des Journals | Der bereits nachgeführte Bestand bleibt gesperrt. Die angefangene Übergabe lässt sich ohne erneute Buchung abschließen. |
| Fehlendes Journal, Lücke, geänderter Fachstand oder falscher Vergleichswert | Keine Freigabe. Die Probe erkennt auch einen veralteten zweiten Bewerber am selben Journal. |

Die Sicherung enthält zwei bestätigte Profiländerungen. Je Standort kommen danach eine Kursbuchung, eine simulierte Zahlung von 44,90 Euro und eine Profiländerung hinzu. Die sechs Aufträge fallen in die beiden gleichlautenden Ortszeiten beim Wechsel auf Winterzeit. Der Ersatzdienst spielt sie nach Kursende ein. Beim erneuten Senden aller acht Aufträge bleiben zwei Buchungen und insgesamt 89,80 Euro an Testzahlungen. Der [erweiterte Workflow](ErweiterteTests.md) übergibt die künstlichen Testdaten von Linux an Windows.

## Grenzen

Die Sperre gilt für ein gemeinsames maßgebliches Journal. Zwei getrennte Kopien derselben gesperrten Journaldatei könnten jeweils einen anderen Rechner aktivieren. Sicherung, Journal und Vergleichswert reisen im Versuch über denselben Kanal. Die Prüfung deckt widersprüchliche Zustände auf, belegt aber weder unabhängige Aufbewahrung noch Schutz vor einem gemeinsamen Verlust. Auch eine gemeinsame Netzwerkfreigabe für SQLite ist hier nicht vorgesehen.

Die Prüfung liest für jeden Auftrag die gesamte bisherige Folge und den Fachbestand. Für große Datenmengen fehlen kontrollierte Zwischenstände und ein Verfahren zur Aufbewahrung. Echte Hochverfügbarkeit erfordert außerdem eine gemeinsame Entscheidung über den aktiven Server bei unterbrochener Netzverbindung, die gesicherte Rückkehr alter Instanzen und einen Versuch auf getrennten Rechnern. Die [PostgreSQL-Probe](PGWechsel330.md) untersucht dafür zunächst die Datenbankebene.
