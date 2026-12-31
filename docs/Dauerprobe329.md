# Dauerprobe für den lokalen Server

Die [Dauerprobe](../scripts/dauerprobe329.py) beobachtet einen einzelnen lokalen Dienst mit synthetischen Testfällen in Nord und Sued. Sie ergänzt die [Betriebsprobe](betrieb320.md) und die [Neustartprobe](../scripts/serverprobe315.py). Der Dienst läuft ohne automatischen Neustart. Ein unerwartetes Prozessende bricht die Messung ab.

## Kurzlauf für die Entwicklung

Im Projektverzeichnis ausführen. Die erste Zeile prüft mit einem kurzen echten Lauf und kontrollierten Fehlerfällen auch die Zeitmessung. Die zweite Zeile schließt die Tageslaufprüfung ein.

```sh
python -B -m unittest -v tests.test_dauerprobe329
python -B scripts/dauerprobe329.py --seconds 18
```

`--seconds` akzeptiert 1 bis 3.600 Sekunden. Die Probe misst sofort, anschließend jede Sekunde und zum Abschluss. Die Start- und Aufräumzeit kommt zur gewählten Dauer hinzu. Im erfolgreichen lokalen Kontrolllauf über 18 Sekunden wurden 19 Stichproben ohne Fehler oder ausgelassene Termine erfasst. Der Dienst wurde geordnet beendet. **Der 72-Stunden-Nachweis steht aus.**

## Durchgehender Lauf über 72 Stunden

Einen eigenen Testrechner mit freiem temporärem Speicher und geregelter Stromversorgung vorbereiten. Ruhezustand und geplante Unterbrechungen bei der Terminwahl berücksichtigen. Für die Ausgabe jedes Mal einen neuen Dateinamen außerhalb des Projektordners wählen. Die Shell kann eine vorhandene Datei bei der Umleitung überschreiben.

```sh
python -B scripts/dauerprobe329.py --hours 72 > ../dauerprobe329.jsonl
```

Diese Option startet den Echtzeitlauf ausdrücklich. Der Sollwert beträgt 259.200 Sekunden, mit einer Stichprobe alle 30 Sekunden und einer Schlussmessung. Erwartet werden **8.641 Stichproben**. Ein abgebrochener Lauf wird vollständig neu begonnen. Kurze Läufe ergeben auch in Summe keinen Langzeitnachweis.

Die Probe startet einen eigenen Serverprozess auf der lokalen Loopback-Adresse. Datenbank, Testkonto, temporärer Startschlüssel und gegebenenfalls Sicherungen entstehen im Wegwerfverzeichnis. Bei verfügbarer Sicherungsbibliothek aktiviert die Probe automatische verschlüsselte Sicherungen mit einem Intervall von einer Stunde. `backups` zeigt den tatsächlichen Modus. Ohne Bibliothek prüft der Lauf ausschließlich den Betrieb ohne Sicherungen.

## Was bei jeder Messung passiert

1. Der Beobachter prüft Prozess, Erreichbarkeit und Betriebsbereitschaft. Nach jeweils vier Stunden erneuert er die Sitzung der Testleitung.
2. Er liest über [`POST /api/v1`](Verwaltungsvertrag325.md) zuerst den Status von Nord, dann von Sued. Ab der 15. Sekunde prüft er das Tageslaufdatum nach Berliner Zeit. In der ersten Minute nach Mitternacht ist das Datum des Vortags zulässig.
3. Beide Standorte haben bei der Einrichtung je einen eigenen angenommenen Testfall erhalten. Dieselbe Auftragskennung wird in jeder Messung erneut gesendet. Der Server muss die jeweilige Quittung wiedererkennen und genau einen unveränderten eigenen Fall anzeigen. Bei einem Fehler in Nord wird Sued weiterhin geprüft.
4. Nach der Schlussmessung schließt die Probe die beiden Testfälle, kontrolliert die offenen Fallzahlen und meldet das Testkonto ab. Sie beendet den Dienst und entfernt den temporären Bestand. Strg+C bricht den Lauf mit einem Fehlerstatus ab.

## Protokoll auswerten

Die Standardausgabe enthält je Zeile ein JSON-Objekt. Eine Startzeile nennt Messziel, Intervall und UTC-Zeit. Jede Messung enthält Nummer, verstrichene Millisekunden, Prüfdauer, Fehlergruppen und ausgelassene Termine. Der Abschluss enthält die folgenden Zähler und Kennzeichen. Startadressen, Schlüssel, Sitzungen, Konten, Fallnummern, Antwortinhalte und fremde Fehlertexte bleiben außerhalb des Protokolls.

| Feld der Zeile `summary` | Bedeutung |
| --- | --- |
| `phase`, `completed`, `cleanStop` | Letzte Phase, Erreichen der Schlussmessung und geordnetes Dienstende. Eine fehlende Schlusszeile macht den Lauf unvollständig. |
| `samples`, `failedSamples`, `errors`, `failures` | Zahl der Messungen, Messungen mit Fehlern und Anzahl der fehlgeschlagenen Prüfgruppen insgesamt sowie getrennt nach Prozess, Dienst und Standort. |
| `outages` | Zusammenhängende Folgen fehlerhafter Stichproben. Ein einzelner Standortfehler kann eine solche Folge beginnen. Eine genaue Ausfalldauer zwischen zwei Messungen ist daraus nicht ablesbar. |
| `elapsedMs`, `maxGapMs`, `missedSamples` | Monoton gemessene Zeit bis zur letzten Stichprobe, längster Abstand zwischen Stichproben und Anzahl übersprungener Termine. Verspätete Messungen werden nicht nachträglich aufgefüllt. |
| `maxClockDriftMs` | Größte Abweichung zwischen verstrichener Systemzeit und monotoner Laufzeit. Ein großer Unterschied kann auf Ruhezustand oder Uhrkorrektur hinweisen. |
| `ok`, `continuous72h` | Erfolg aller Phasen und gesondertes Kennzeichen für einen erfolgreichen vollständigen 72-Stunden-Lauf. Im Kurzmodus bleibt `continuous72h` immer falsch. |

Der Prozess liefert bei Erfolg Exitcode 0. Ein Fehler, ein verpasster Termin, ein Abstand über zwei Messintervalle, eine Uhrabweichung über 30 Sekunden oder ein ungeordnetes Ende verhindern die Freigabe des Laufs. Bei Problemen die erste fehlerhafte Stichprobe und die Schlusszeile vergleichen. Der Lauf zeigt die beobachtete Erreichbarkeit für dieses Testprofil. Unabhängige Rechner, Stromausfall, Wiederherstellung und reale Geräte bleiben eigene [Abnahmeprüfungen](Architektur_Eigenbetrieb.md).
