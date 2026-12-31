# Ein dritter Standort in einer Testkopie

**Ergebnis.** Die relationale Datenbank kann die ausgewählten Datensätze eines weiteren Standorts unter eigener Kennung aufnehmen. In der Probe bleiben die vorhandenen Zeilen für Nord und Sued vollständig erhalten. Die laufende Anwendung unterstützt weiterhin ausschließlich Nord und Sued. Der dritte Standort bleibt eine abgeschlossene Datenprobe.

## Ablauf

Im Projektordner ausführen.

```sh
python -B scripts/standortprobe326.py
python -B -m unittest tests.test_standortprobe326 tests.test_restore tests.test_standortwechsel323
```

Das Skript akzeptiert keine Dateipfade. Es erzeugt einen temporären Demobestand, eine lokale Sicherung, einen getrennten Versuchskandidaten und ein unabhängiges Rückspielziel. Eine vorgegebene Datenbank aus der Startumgebung bleibt unberührt. Am Ende bleiben nur die ausgegebenen Summen und Prüfergebnisse.

1. Für Nord und Sued je einen Profilwechsel mit unterschiedlichen Fotogrenzen speichern und einen Testbeleg zu einem vorhandenen Vertrag hinzufügen. Den Ausgangsstand mit dem normalen Offline-Werkzeug sichern.
2. Die Sicherung in eine neue SQLite-Datei kopieren. Prüfen, dass der dritte Standort zu Beginn keine Mitglieder, Dokumente, Rechnungen oder Buchungen im Journal hat.
3. In einer Transaktion für West einen eigenen Tarif, ein Mitglied, ein gesperrtes Testkonto, einen Vertrag mit Teilnehmerzeile, ein Dokument, einen Kurs, eine Kursbuchung und einen Anfangsbeleg mit Journalbuchung anlegen. Die Rechnung erzeugt das Finanzmodul. Es wird keine Zahlung ausgelöst.
4. Vor dem Commit und nach dem erneuten Öffnen alle Tabellen mit dem Ausgangsstand vergleichen. Originalzeilen einschließlich Dokumentinhalten, Profilverlauf, Vorgangsquittungen, Rechnungen und Journal bleiben mit derselben Häufigkeit vorhanden. Zehn zusätzliche Zeilen gehören zum neuen Standort. Für Teilnehmer und Journal wird die Zuordnung über Vertrag beziehungsweise Rechnung geprüft.
5. Die Startprüfung und die Sicherungsvorschau müssen den Drei-Standort-Kandidaten ablehnen. Die ursprüngliche Zweistandortsicherung in ein separates Verzeichnis zurückspielen. Dort alle Zeilen bis auf die beiden erwarteten Journalvermerke zum Rückspiel mit dem Ausgangsstand vergleichen. Originalbestand und Sicherungsdatei abschließend erneut prüfen.

## Referenzlauf

| Standort | Mitglieder | Vertragsdokumente | Rechnungen | Rechnungssumme | Summe der Journalbuchungen |
| --- | ---: | ---: | ---: | ---: | ---: |
| Nord | 6 | 1 | 5 | 274,30 € | 54,80 € |
| Sued | 6 | 1 | 5 | 274,30 € | 54,80 € |
| West, nur in der Testkopie | 1 | 1 | 1 | 21,00 € | 21,00 € |

Die Beträge dienen als Kontrollsummen je Standort. Die Probe vergleicht zusätzlich alle 32 Tabellen zeilenweise. Auch ein geänderter Dokumenttext bei unveränderten Summen oder eine Journalzeile mit falschem Rechnungsverweis beendet die Probe mit einem Fehler.

## Rückspiel und Fehlerfälle

Die Vorschau und das Offline-Rückspiel prüfen die zulässigen Standortkennungen in den Geschäftstabellen und in den bekannten standortgebundenen Speicherschlüsseln. Bei direkten Fremdschlüsseln zwischen Tabellen mit Standortspalte darf ein Datensatz nicht auf einen anderen Standort verweisen. Die Prüfung umfasst keine beliebigen Verweise in Freitexten.

Ältere Schlüssel, offene Vorschläge und Besuchsnachweise ohne Standortangabe bleiben nur im Rahmen der vorgesehenen Entwertung beim Rückspiel zulässig. Vor dem Austausch durchläuft die bereinigte Arbeitskopie noch einmal die reguläre Standortprüfung. Die Tests vergleichen beim Abbruch Ziel und Sicherungsdatei byteweise mit dem vorherigen Stand. Die Sperren der Offline-Wiederherstellung bleiben aktiv.

## Noch offen

Für einen echten dritten Standort fehlen insbesondere ein verbindliches Verzeichnis mit stabilen Kennungen, die Ersteinrichtung samt Rechten, die Auswahl im Frontend, die Zuordnung in App und Simulator, standortgebundene Schnittstellen und eine über alle Module geprüfte Migration. Die Probe ändert weder das Datenbankschema noch die zulässigen produktiven Standortkennungen.

Der Rückweg verwendet den Stand **vor** der Erweiterung. Spätere Änderungen eines zusätzlichen Standorts lassen sich damit nicht in einen älteren Zweistandortbestand übernehmen. Für einen realen Wechsel braucht es einen getrennt erhaltenen neuen Bestand, einen abgestimmten Schreibstopp oder ein Änderungsjournal sowie eine fachliche Prüfung der Differenzen.
