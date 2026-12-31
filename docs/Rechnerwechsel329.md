# Wiederherstellung zwischen Linux und Windows

[Die Rechnerwechselprobe](../scripts/rechnerwechsel329.py) beantwortet eine konkrete Frage. Kann eine zweite Installation ohne den alten Arbeitsordner zwei bestätigte Kursbuchungen, zwei Testzahlungen und zwei Standortprofile wiederfinden und dieselben Aufträge folgenlos wiederholen?

## Lokaler Test

```sh
python -B scripts/rechnerwechsel329.py
python -B -m unittest -v tests.test_rechnerwechsel329
```

Der lokale Aufruf erzeugt eine Demodatenbank in einem neuen temporären Ordner und entfernt sie vor dem Rückspiel in ein anderes Verzeichnis. Es gibt keinen Parameter für eine vorhandene Datenbank. Die Übung arbeitet mit einem festen Berliner Geschäftstag. Die Testzahlung verwendet den internen Kartenablauf ohne Anbieterzugang.

## Zwei getrennte GitHub-Jobs

1. Im [erweiterten Workflow](../.github/workflows/extended.yml) erzeugt der Linux-Job die Testdaten. In Nord und Sued werden je ein Standortprofil gespeichert, 4.490 Cent auf einem offenen Testbeleg verbucht und ein Kursplatz gebucht. Der Job hält die Antworten unabhängig von der Sicherung fest.
2. Der Test berechnet vor dem Sichern je Tabelle die Zeilenanzahl und eine Prüfsumme über alle geordneten Zeilen. Der Vergleich umfasst Mitglieder, Verträge, Dokumente, Kurse, Buchungen, Rechnungen, Zahlungsversuche, Buchungsjournal und Metadaten einschließlich der Fachquittungen.
3. Der Windows-Job erhält ausschließlich eine komprimierte, synthetische Übungskopie und drei Vergleichswerte über die Jobausgaben. Die Größe ist begrenzt. Es entsteht kein Download-Artefakt. Die Daten sind wie alle Angaben im öffentlichen Workflow als öffentlich zu behandeln. Diese Übertragung darf ausschließlich für die automatisch erzeugten Beispieldaten verwendet werden.
4. Windows prüft Größe, Dateiintegrität, Schema, Standortgrenzen und die getrennten Vergleichswerte. Die reguläre Offline-Wiederherstellung schreibt in einen frischen Bestand. Anschließend wiederholt der Manager alle sechs Fachaufträge unter denselben Vorgangskennungen. Quittungen, alle geprüften Tabellen und die Summe von 8.980 Cent müssen erhalten bleiben.

Eine Gegenprobe verschiebt einen Cent zwischen zwei Rechnungen im selben Studio. Obwohl Gesamtsumme und Transportprüfsumme stimmen, muss der Vergleich vor der Wiederherstellung abbrechen. Getrennte Tests kürzen die Übertragung und verändern die Vergleichswerte.

**Aussagegrenze.** Die Zeitangabe umfasst das lokale Einlesen, Prüfen, Wiederherstellen und Wiederholen am Ziel. Wartezeit auf den Runner und Übertragung sind darin nicht enthalten. Die Quelle läuft beim Rückspiel nicht mehr. Die Auftragsquittungen und der Prüfwert sind ein Vergleich für diesen Sicherungszeitpunkt. Für den laufenden Betrieb fehlen weiterhin ein fortgeschriebenes unabhängiges Journal, die Sperre eines weiterlaufenden Altsystems auf einem anderen Rechner sowie die Prüfung nach Strom- und Netzausfall.

## Bestätigungen nach der Sicherung

Bei der [Journalprobe](Kontrolljournal330.md) ist die Sicherung absichtlich veraltet. Ein getrennt gespeicherter Verlauf liefert die fehlenden Aufträge und Quittungen. Der Versuch prüft zusätzlich einen Prozessabbruch mitten in der Übernahme.
