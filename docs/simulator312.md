# Schichtstudio 3.12 · Was bringt eine einzelne Maßnahme?

Im Studio fällt das Laufband aus. Zwei Gäste streiten um die Hantelbank und die Luft im Trainingsraum wird stickig. Eine kurze Reaktion kann Zeit sparen. Wie viel gewinnen die Gäste durch ein persönliches Gespräch? Du kannst jetzt mehrere Varianten nach unterschiedlichen Zielen bewerten und eine einzelne Entscheidung unter denselben Startbedingungen prüfen.

## Sofort ausprobieren

1. **08_Simulator_Server.cmd** und anschließend **09_Manager.cmd** öffnen. Unter Linux x64 entsprechend `sh Simulator_Server.sh` und `sh Manager.sh` in getrennten Terminals starten.
2. In Nord die Spieluhr anhalten. **Missionen → Schichtserien → Der erste Ansturm → Schichtstudio** wählen.
3. Im Feld **Schichtprobe oder Sammlung** die Datei `Beispiele/Reihe-Nord.json` aus dem entpackten Paket auswählen und **Datei nachspielen** anklicken. Die drei Durchläufe werden in separaten Testwelten berechnet und jeweils mit den 21 gespeicherten Werten verglichen.
4. Im Abschnitt mit dem Pokal zwischen **Stimmung** und **Reaktionszeit** umschalten. Gold kennzeichnet den Bestwert. Die grüne Umrandung zeigt, welche Variante du gerade auf der Karte siehst.
5. Die Karte von **Variante 2** wählen. Unter **Geänderte Entscheidungen** auf **Erster Unterschied** klicken. Die Wiedergabe springt zur ersten gemeinsamen Messung, an der sich die beiden Läufe in mindestens einem der fünf beobachteten Werte unterscheiden.
6. Bei **Streit um die Hantelbank** auf **Einzeln testen** klicken. Das Studio nimmt alle Entscheidungen des Startlaufs und ersetzt nur das Verhalten und die Reaktionsminute an der Hantelbank. Die Lüftung bleibt so behandelt wie im Startlauf. Die neue Variante lässt sich erneut untersuchen oder in die Sammlung aufnehmen.
7. Zum Gegenversuch nach Sued wechseln, **Der zweite Gast** öffnen und `Beispiele/Reihe-Sued.json` laden. Dort geht es um ein unbemanntes Studio mit Videosignal. Die simulierten Hinweise können über die regulären Prozesse im getrennten Manager geprüft werden. Der isolierte Schichtversuch verändert den freien Spielstand und seine Fälle nicht.

Für eine eigene Reihe mit **Probe starten** beginnen, pro Vorfall eine Aktion und Spielminute wählen und **Variante durchspielen**. Alternativ [Entscheidungen einer abgeschlossenen Schicht übernehmen](schichten310.md). Ab zwei Läufen erscheint die Zielwertung. Ab dem fünften Lauf behält das Schichtstudio den ersten Lauf und die drei neuesten Varianten. Rechtzeitig [eine Sammlung speichern](sammlung311.md), falls du den bisherigen Vergleich behalten möchtest.

## So liest du die Zielwertung

| Ziel | Vergleich über die gesamte Schicht |
|---|---|
| Stimmung | Höchster gemessener Stimmungswert am Schichtende auf der Skala von 0 bis 100 |
| Reaktionszeit | Zuerst mehr rechtzeitige Reaktionen, bei Gleichstand mehr geklärte Vorfälle, anschließend die geringere Summe der Reaktionsminuten |
| Ruf | Größte Änderung des Rufwerts während der Schicht |
| Trainingspläne | Höchste Zahl abgeschlossener Trainingspläne |

Bei der Reaktionszeit stehen die drei Angaben für **rechtzeitig / geklärt / Minuten**. Jede Reaktionszeit ist der Abstand zwischen dem geplanten Vorfall und dem ausgewählten Eingriff. Wartet das Team ab, zählt dieser Vorfall nicht als Eingriff. Die Zahl der geklärten Fälle hat deswegen Vorrang vor dem Zeitvergleich. Die Summe misst die Wartezeit bis zur Reaktion und sagt nichts über die Arbeitsdauer der Maßnahme aus. Bei identischen Ergebnissen stehen mehrere Läufe gemeinsam auf Platz eins.

Die Zielwertung nutzt ausschließlich berechnete Läufe. Ein geänderter Entwurf bleibt offen, bis du ihn durchspielst oder verwirfst. Die ausgewählte Zielkategorie bleibt beim Wechsel zwischen Varianten erhalten. Sie wird beim Schließen zurückgesetzt. Am Dateiformat der Sammlung ändert sich nichts.

### Beobachtung und Einzelversuch

Der erste Unterschied vergleicht **Stimmung, anwesende Personen, geklärte Fälle, bestätigte Eintritte und Zutrittsmeldungen**. Die Ansicht zeigt die Werte am ersten gemeinsamen Zeitpunkt mit einer Abweichung. Für eine Variante ist der erste Lauf der Bezugspunkt, für den ersten Lauf die neueste Variante. Ein zusätzlicher Eingriff kann einen Messzeitpunkt erzeugen, den es in der anderen Variante nicht gibt. Solche Minuten werden übersprungen. Die Werte der Karte stammen jeweils aus dem Moment vor dem Eingriff dieser Minute.

Wenn sich eine Variante in mehreren Maßnahmen vom ersten Lauf unterscheidet, steht unter jedem geänderten Vorfall **Einzeln testen** zur Verfügung. Beim Vergleich mit dem ursprünglichen Durchlauf ist so genau eine Entscheidung verändert. Dazu gehören die gewählte Maßnahme und ihre Minute. Ein gemessener Unterschied bezieht sich auf den gewählten Plan, das konkrete Startprofil und die simulierten Gäste. Im freien Spiel können andere Besuche und zusätzliche Eingriffe zu anderen Folgen führen.

## Gemessene Beispielreihen

Beide Reihen beginnen am 1. Dezember 2026 um 09:00 Uhr mit dem Startwert 42. Die folgenden Werte wurden für den gesamten Lauf ermittelt.

| Standort und Lauf | Stimmung am Ende | Rechtzeitig / geklärt / Minuten | Rufänderung | Pläne |
|---|---:|---:|---:|---:|
| Nord · Start | 67 | 1 / 1 / 3 | 0 | 9 |
| Nord · Variante 1 | 81 | 3 / 3 / 3 | +4 | 9 |
| Nord · Variante 2 | 87 | 3 / 3 / 6 | +6 | 9 |
| Sued · Start | 59 | 0 / 0 / 0 | −3 | 2 |
| Sued · Variante 1 | 79 | 4 / 4 / 0 | +4 | 2 |
| Sued · Variante 2 | 91 | 4 / 4 / 3 | +8 | 2 |

In Nord wurde das Ersatzgerät jedes Mal in Minute 11 erklärt. Beim persönlichen Gespräch in Variante 2 beginnt die Reaktion an der Hantelbank in Minute 33. Bei der kurzen Reaktion in Variante 1 ist es Minute 30. Variante 2 hat am Ende die höchste Stimmung und Variante 1 die beste Reaktionszeit. Die technische Sperre des Laufbands beträgt in allen drei Durchläufen 112 Minuten. Über die technische Freigabe entscheidet weiterhin der Manager.

In Sued kamen in allen drei Läufen zwei Zutrittsmeldungen an. Der Startlauf endet mit zwei offenen Vorfällen und 365 Personenminuten. In den beiden Varianten wurden jeweils vier Fälle geklärt und 295 Personenminuten erfasst. Eine Meldung allein beweist weder eine Identität noch eine Zahlungspflicht.

## Mehrere Managergenerationen prüfen

**31_Schichtreihe.cmd** startet unter Windows die Beispielreihe für Studio Nord mit zwei getrennten Starts desselben Managers. Für einen Vergleich mit einer Vorversion deren vertrauenswürdigen, vollständig entpackten Paketordner ausdrücklich angeben. Die folgenden Beispiele werden im Stammordner des neuen Pakets ausgeführt.

Windows PowerShell

~~~powershell
.\runtime\python.exe -X utf8 -B scripts\sammlung312.py Beispiele\Reihe-Nord.json --manager "..\Vorversion\ShapeMyGym" --bericht "Nord-Pruefung.json"
~~~

Linux x64

~~~sh
sh linux-python.sh -B scripts/sammlung312.py Beispiele/Reihe-Nord.json --manager "../Vorversion/ShapeMyGym"
sh linux-python.sh -B scripts/sammlung312.py Beispiele/Reihe-Sued.json --manager "../Vorversion/ShapeMyGym" --bericht "Sued-Pruefung.json"
~~~

Die Auswahl des Managers erfolgt nur über die Kommandozeile. Der Ordner enthält ausführbaren Code. Die Sammlung kann keinen Programm- oder Datenbankpfad vorgeben. Die Prüfung kontrolliert alle Eingaben, bevor ein Labor startet. Der als Vergleich angegebene Manager legt den synthetischen Ausgangsbestand an. Nach dem Beenden kopiert das Programm die drei geschlossenen Datenbanken für jede Kombination aus Variante und Managementversion in einen eigenen temporären Ordner. Jede Kopie läuft separat über die lokalen HTTP-Schnittstellen des aktuellen Simulators und der jeweiligen Verwaltung. Es wird keine neue Schnittstelle im Manager benötigt.

### Ergebnis lesen

Der Bericht im Format `studio.collection-check.1` wird auf der Konsole ausgegeben. `--bericht` kann zusätzlich eine neue JSON-Datei anlegen. Ein vorhandener Dateiname wird abgewiesen. Der Bericht ist eine Auswertung. Zum Nachspielen weiter die ursprüngliche Sammlung verwenden.

| Feld | Bedeutung |
|---|---|
| `passed` und `failedRuns` | Zusammenfassung und betroffene Laufnummern ab 1. Lauf 1 ist der Startlauf, Lauf 2 entspricht nach dem Import Variante 1 |
| `reference` und `candidate` | Versionen der beteiligten Programme. Die Referenz verwendet den Manager des aktuellen Pakets |
| `runs[].changedDecisions` | Gegenüber dem Startlauf andere Maßnahmen oder Zeitpunkte |
| `runs[].betweenManagers` | Abweichende Prüfwerte derselben Variante zwischen den beiden Managern. `expected` ist hier die neue Referenz, `actual` der Vergleich |
| `runs[].firstFrameDifference` | Erster abweichender Kartenstand zwischen den Managern mit Minute und betroffenen Feldern. Ein fehlender Messpunkt heißt `sample` |
| `runs[].reference.againstFile` | Unterschiede zwischen den Sollwerten der Datei und den gemessenen Werten der Referenz. Entsprechend unter `candidate` |
| `deltaFromStart`, `endMood` und `firstImpact` | Kennzahländerungen gegenüber dem ersten Lauf derselben Managementversion, Endstimmung und erster gemeinsam beobachteter Unterschied |

Jeder Lauf enthält die [19 Kennzahlen und zwei Prüfsummen der Einzelprobe](schichten39.md). Die Prüfung vergleicht beide Manager jeweils mit der Datei und miteinander. Eine abweichende Zahl kann daher auch dann auffallen, wenn beide Manager sie identisch berechnen. Ungleiche Werte stoppen die restlichen Läufe nicht. Bei ungültiger Eingabe oder fehlerhaftem Laborstart bricht die Prüfung ab. Nur `passed: true` zusammen mit Rückgabecode 0 bestätigt den Test. Ein Unterschied oder Laufzeitfehler ergibt Code 1, ein ungültiger Programmaufruf kann Code 2 ergeben.

## Teststand

Die zwei Beispielreihen liefen unter Linux x64 mit Simulator 3.12 und den Managern 0.11.0 und 0.10.0. Alle sechs Varianten stimmten in den 21 Werten und den geprüften Kartenzuständen überein. Im Gegenversuch wurde die gespeicherte Wartezeit ausschließlich im zweiten nördlichen Lauf von 106 auf 107 geändert. Beide Manager berechneten 106. Nur der zweite Lauf wurde beanstandet.

Die Fachtests in `tests/test_sammlung312.py` prüfen die Beispieldaten, Formatgrenzen, ungültige Startprofile, doppelte Felder, unveränderte Zielpfade, Messzeitpunkte und Abweichungen. Die browserseitigen Prüfungen in `tests/browser/campaign_test.js` umfassen zusätzlich Zielwechsel, Gleichstand, den Einzelversuch mit offener Änderung und das Anspringen des ersten Unterschieds. Das Bild zeigt die tatsächliche Spielansicht in Qt WebEngine unter Linux. Windows und reale Studiovorgänge wurden hier nicht geprüft.
