# Dauerprobe für den lokalen Server

Die [Dauerprobe](../scripts/dauerprobe329.py) beobachtet einen einzelnen lokalen Dienst mit synthetischen Testfällen in Nord und Sued. Sie ergänzt die [Betriebsprobe](betrieb320.md) und die [Neustartprobe](../scripts/serverprobe315.py). Der Dienst läuft ohne automatischen Neustart. Ein unerwartetes Prozessende bricht die Messung ab.

## Kurzlauf für die Entwicklung

Im Projektverzeichnis ausführen. Die erste Zeile prüft mit einem kurzen echten Lauf und kontrollierten Fehlerfällen auch die Zeitmessung. Die zweite Zeile schließt die Tageslaufprüfung ein.

```sh
python -B -m unittest -v tests.test_dauerprobe329
python -B scripts/dauerprobe329.py --seconds 18
```

`--seconds` akzeptiert 1 bis 3.600 Sekunden. Die Probe misst sofort, anschließend jede Sekunde und zum Abschluss. Die Start- und Aufräumzeit kommt zur gewählten Dauer hinzu. Im erfolgreichen lokalen Kontrolllauf über 18 Sekunden wurden 19 Stichproben ohne Fehler oder ausgelassene Termine erfasst. Der Dienst wurde geordnet beendet. **Der 72-Stunden-Nachweis steht aus.**

### Zeitlücken beim parallelen Kurzlauf einordnen

`python -B scripts/kurzlauf351.py` startet zehn frische Dienste in fünf Paaren. Jeder Einsekundenlauf braucht zwei pünktliche Messungen. Bei einem Fehler geben der Kurzlauf und der Einzeltest nur festgelegte technische Angaben aus. Auch bei `phase=done` kann ein Termin fehlen. `firstLatencyMs` misst den ersten Prüfblock. `betweenMs` ist der Rest bis zum Beginn des zweiten Prüfblocks, einschließlich Protokollausgabe und Wartezeit. `secondLatencyMs` misst den zweiten Block und zählt nicht zum Abstand der beiden Starts.

Der kontrollierte Zeittest erzeugt 2.092 ms Abstand auf zwei Wegen. Einmal dauert der erste Block selbst 2.092 ms. Einmal dauert er 120 ms und weitere 1.972 ms vergehen bis zur zweiten Messung. Beide Fälle zählen bei null Fachfehlern einen verpassten Termin und scheitern. Die ursprüngliche Windows-Meldung enthielt nur den Gesamtabstand. Ihre Ursache bleibt offen.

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

## Einen vollständigen Lauf prüfen

Ab 3.26.0 ergänzt die Probe alle Zeilen um dieselbe zufällige Laufkennung. Zu Beginn und am Ende vergleicht sie die Version und einen SHA-256-Prüfwert über die Python-Quellen unter `app/`, den Serverstarter sowie die Mess- und Prüfskripte. Die Prüfroutine berücksichtigt unterschiedliche Zeilenenden. Sie erfasst weder lokal erzeugte Daten noch die gesamte installierte Laufzeit.

```sh
python -B scripts/dauernachweis330.py ../dauerprobe329.jsonl
```

Der [Auswerter](../scripts/dauernachweis330.py) verlangt standardmäßig genau einen vollständigen Lauf über 72 Stunden mit 8.641 lückenlosen Messungen, passendem Quellstand und fehlerfreiem Abschluss. Er prüft das Intervall jeder einzelnen Zeile, verstrichene Zeit, Latenz, Zeitabstände, Abweichungen zur Systemuhr sowie die zugehörigen Maximalwerte und Summen. Ein Messpunkt genau am Beginn des Folgeintervalls zählt als verspätet, auch bei der Schlussmessung. Das Format mit `timing=2` misst Einrichtung und Abschluss gesondert. Der Abschluss schließt das Schreiben der letzten Probe ein. Die UTC-Spanne muss zur Summe der Messzeiten passen. Zulässig sind die gemessene Uhrabweichung sowie 1.004 Millisekunden für Rundungen. Bei älteren Protokollen mit identischem Quellprüfwert ohne Einzelzeiten bleiben höchstens zehn zusätzliche Minuten für Einrichtung und Abschluss. Jede Zeile einschließlich der letzten muss mit einem Zeilenumbruch enden. Der Abschluss darf nicht in der Zukunft liegen.

Fremde Zeilen, mehrere aneinandergehängte Läufe, fehlende Stichproben und widersprüchliche Endwerte ergeben einen Fehler.

Bei kurzen Funktionsprüfungen muss der Kurzmodus ausdrücklich angegeben werden. GitHub prüft zusätzlich, dass dasselbe Kurzprotokoll im normalen Prüfmodus abgelehnt wird.

```sh
python -B scripts/dauerprobe329.py --seconds 18 > ../kurzlauf.jsonl
python -B scripts/dauernachweis330.py --kurz ../kurzlauf.jsonl
```

Die Auswertung prüft die innere Konsistenz des Protokolls. Für den Betriebsnachweis sind der verantwortliche Prüfplatz, die unveränderte Originaldatei, die konkrete Laufzeitumgebung und ein separat dokumentierter Ablauf erforderlich. Das Protokoll ist nicht signiert. Eine konsistente Testdatei allein belegt keine tatsächlich durchlaufenen 72 Stunden. Ob die automatische Sicherung eingeschaltet war, zeigt `backups`. Eine funktionsfähige Rücksicherung ist gesondert nachzuweisen.

## Schreibvorgänge der Diagnose

Eine kurze Messung sendet zwei Zustandsprüfungen und sechs Studioabfragen. Für jede Studioabfrage protokolliert der Server Beginn, Abschluss der Datenbanktransaktion und Ergebnis. Die sechs Abfragen ergaben bisher 18 einzelne Schreibtransaktionen in der getrennten Diagnosedatenbank.

Der Entwicklungsversuch fasst bei unverändertem Datenbestand die technische Abschlussmeldung und den direkt folgenden Diagnoseeintrag zusammen. Er gilt nur für Serverstatus, Fallübersicht und die Abfrage einer bereits quittierten Meldung. Voraussetzung ist, dass die eigene frische Datenbankverbindung keine Zeile geändert hat. Die Fallübersicht kann eine Eskalation auslösen. In diesem Fall und bei jeder Neuanlage wird die Abschlussmeldung sofort geschrieben. Beginn, Fehler, Rückabwicklung und Fristen bleiben erhalten. Am Ende des Aufrufs wird ein ausstehender Eintrag auch bei einer Ausnahme geschrieben. Bei einem harten Prozessabbruch vor dem zweiten Eintrag kann die technische Abschlussmeldung einer unveränderten Abfrage fehlen. Fachbelege werden nicht zusammengefasst.

In einer lokalen Vergleichsmessung mit künstlich 120 ms Wartezeit je Öffnen des Diagnosebestands dauerte die Abfragefolge vor der Änderung 2,276 s und danach 1,490 s. Es blieben 18 Diagnoseeinträge in derselben Reihenfolge pro Aufruf. Der Vergleich untersucht eine mögliche Ursache. Er misst die Speicherzeit des Windows-Runners nicht. Der Regressionstest führt die echten HTTP-Aufrufe aus und zählt die Transaktionen ohne künstliche Wartezeit.

~~~sh
python -B -m unittest -v tests.test_diagnose355
python -B scripts/kurzlauf351.py
~~~

Die Dienstdateien sind gegenüber dem portablen R6-Paket geändert. Ein R6-Dauerprotokoll kann diese Fassung nicht freigeben.
