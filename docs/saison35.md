# Studiobilanz · Ein Stammstudio aufbauen

Im Reiter **Training** öffnet **Bilanz** die Auswertung des ausgewählten Standorts. Sie zeigt, wie viele Gäste ihren Plan schaffen, zu welchen Zeiten Engpässe auftreten und wie sich Eingriffe über mehrere Spieltage auswirken. Nord und Sued entwickeln sich unabhängig voneinander. Die Bilanz bezieht sich auf den jeweiligen Spielstand.

## Der erste Spieltag

1. Starte die [Spielwelt](spielmodus.md) und öffne **Training → Stoßzeit starten**. Wähle zehn zusätzliche Ankünfte. Der Simulator lässt 20 Spielminuten verstreichen und pausiert. Regulär geplante Besuche laufen mit. Die Verwaltung prüft jeden Zutritt. Die Probe kann Testverträge und Testbelege erzeugen.
2. Wähle auf der Karte ein belegtes Gerät. Die Warteliste zeigt die Reihenfolge der Gäste. Klicke einen wartenden Gast an und prüfe Trainingsziel, Motivation und Zeitbudget. Über **+ 5 min** kannst du den Besuch schrittweise verfolgen. Bei besetzter Schicht kann **Alternative zeigen** den Ablauf verändern.
3. Lass im Spielmodus zunächst eine Stunde verstreichen und kontrolliere anschließend, wer noch im Studio ist. Erst das Ende des Trainingsbesuchs bringt ihn in die Bilanz. Den Betrag einer erfolgreichen Betreuung siehst du bereits beim Eingriff als Aufwand.
4. Öffne **Bilanz**. Klicke im Tagesdiagramm auf eine Säule. Vergleiche Wartezeit, aktive Trainingsminuten und Saldo. Unter **Spielbilanz** siehst du die drei jüngsten Rückmeldungen zu beendeten Trainings. Nur ein Teil der Gäste schreibt zusätzlich eine Bewertung im simulierten [Bewertungsboard](spiel-ui.md).
5. Aktiviere unter **Schicht → Regeln** die sozialen Effekte. Beobachte nach mehreren Tagen, welche Gäste wiederkommen. Für diesen Versuch eignen sich Abos und Firmenfitness besonders gut. Die Automatik erstellt bei Tageskarten jeweils eine neue Testidentität.

**Tipp zum Vergleich.** Stelle zwei Kopien derselben [Sicherung](sicherung.md) bereit und beginne jeweils bei pausierter Uhr. Sperre in beiden Durchläufen das erste Laufband über **Defekt auslösen**. Repariere es einmal sofort, im anderen Durchlauf lässt du die Sperre auslaufen. Spiele in beiden Kopien dieselbe Zeitspanne weiter. Vergleiche zunächst die Belegung und die Verteilung auf andere Geräte, später die Warteminuten und den Modellwert. Bei wenig Betrieb kann die Reparatur mehr kosten, als sie im betrachteten Zeitraum bringt.

## Geräte vergleichen

Unter den Tageswerten stehen die neun Stationen, absteigend nach den Warteminuten aller Gäste sortiert. Belegungsminuten enthalten auch unterbrochene Sätze. Als Einheit zählt nur ein abgeschlossener Abschnitt. Die Stationssummen umfassen die bisherige Trainingshistorie am Standort, unabhängig von der gewählten Tagessäule. Ein Klick öffnet das Gerät mit seiner aktuellen Warteschlange.

## Wie die Zahlen entstehen

| Anzeige | Bedeutung |
|---|---|
| Besuche beendet | Ausgänge von Gästen, die ein automatisches Training begonnen haben. Dazu gehören Abbrüche und manuelles Auschecken nach Trainingsbeginn. |
| Pläne geschafft | Der Gast ist bis zum Ende seines Plans gekommen. Ein Wechsel zu einem Ersatzgerät ist möglich. |
| Aktive Minuten | Zeit am Gerät oder im Gruppentraining. Umziehen, Gerätewechsel, Gespräche und Warten zählen separat zum Aufenthalt. |
| Ø Wartezeit | Summe der Warteminuten geteilt durch alle beendeten Besuche, einschließlich derer ohne Wartezeit. Auch Warten auf den Kursbeginn zählt. |
| Ø Motivation | Durchschnitt beim Verlassen des Studios. Jeder abgeschlossene Besuch erhält dasselbe Gewicht. |
| Wiederkehr | Anteil der ersten Folgebesuche an weiteren aktiven Trainingstagen an allen beendeten Besuchen. Mehrere Besuche am selben Tag bringen höchstens einen solchen Zähler. |
| Stammgäste | Anzahl unterschiedlicher Mitglieder mit mindestens einer aktiven Trainingsminute an jeweils mindestens drei verschiedenen Eintrittstagen. |
| Regelmäßige Gäste | Bis zu sechs Profile, geordnet nach Trainingstagen, Besuchen und letztem Trainingstag. Hier können auch Gäste mit weniger als drei Tagen erscheinen. Die Prozentzahl ist ihre letzte Motivation. |
| Soziale Kontakte | Sicht der einzelnen Gäste bei Abreise. Ein Gespräch zwischen zwei Gästen ergibt nach beiden Abreisen zwei Kontaktpunkte. Auch die gemeinsame Teilnahme an einem Gruppenkurs kann Kontakte erzeugen. |
| Spielbilanz | Modellwert der beendeten Besuche abzüglich des Einsatzaufwands. Ein negativer Saldo ist möglich. |

Bloßes Betreten, abgewiesene Check-ins, zusätzliche Personen ohne Einlass und manuelle Rundgänge ohne begonnenen Trainingsplan bringen keinen Trainingswert. Eine vorzeitig beendete Einheit ohne aktive Minute kann in der Zahl beendeter Besuche auftauchen, zählt aber weder für Stammgäste noch als aktiver Trainingstag.

**Beispiel für Wiederkehr.** Lea trainiert am Montag zweimal und am Mittwoch und Freitag je einmal. Tom kommt am Mittwoch zum ersten Mal. Damit sind fünf Besuche beendet. Die zwei weiteren Trainingstage von Lea ergeben 40 % Wiederkehr. Lea ist Stammgast. Diese Kennzahl beschreibt den Besuchsmix. Eine vertragsbezogene Kündigungsquote lässt sich daraus nicht ableiten.

### Uhrzeit und Tagesverlauf

Die Säulen enthalten bis zu 14 Spieltage einschließlich des laufenden Tags. Die Menge der beendeten Besuche und ihr Wert zählen an dem Tag, an dem die Einheit abgeschlossen wird. Betreuung und Wartung zählen an dem Tag, an dem die Aktion erfolgreich war. Am Übergang um Mitternacht verarbeitet die Spieluhr zunächst die letzte fällige Minute, dann eröffnet sie den nächsten Tag.

Die vier Zeitgruppen von 0 bis 6 Uhr, 6 bis 12 Uhr, 12 bis 17 Uhr und 17 bis 24 Uhr beziehen sich auf alle bisherigen Trainings. Maßgeblich ist der Beginn des Trainingsbesuchs in Berliner Ortszeit. Ein um 16:55 Uhr begonnener Besuch bleibt in der Nachmittagsgruppe, auch wenn der Gast erst nach 17 Uhr geht. Eine manuell eingecheckte Person kann ihren Trainingsplan später starten. In diesem Fall gilt der spätere Planbeginn.

## Modellwert und Kosten

Die folgenden Beträge sind frei gewählte Spielparameter. Die Berechnung verwendet ganze Cent. Sie schätzt den Nutzen einer gut verlaufenen Einheit für die Entwicklung des Studios. Sie liefert keine Umsatz- oder Gewinnprognose.

| Bestandteil je beendetem Trainingsbesuch | Wert |
|---|---:|
| Je aktive Minute, höchstens 30 Minuten | +0,10 € |
| Je Motivationspunkt bei Abreise, höchstens 100 Punkte | +0,02 € |
| Je Warteminute | −0,10 € |

Unter fünf aktiven Minuten ist der Wert null. Ansonsten wird die Summe auf mindestens null begrenzt. Bei einem Abbruch zählt die Hälfte, gegebenenfalls auf ganze Cent abgerundet. Pro Besuch sind höchstens 5,00 € möglich.

**Rechenbeispiel.** Ein Gast schafft seinen Plan mit 38 aktiven Minuten, 80 Motivationspunkten und 5 Warteminuten. Daraus ergeben sich 3,00 € + 1,60 € − 0,50 € = **4,10 €**. Bei einem Abbruch mit identischen Werten wären es 2,05 €. Hatte das Team den Gast vor dem erfolgreichen Abschluss einmal motiviert, bleiben nach 1,00 € Aufwand insgesamt 3,10 € für die Spielbilanz.

| Eingriff unter Training | Aufwand |
|---|---:|
| Reparieren | 15,00 € |
| Reinigen | 2,50 € |
| Motivieren | 1,00 € |
| Alternative zeigen | 0,50 € |
| Pause anbieten | 0,50 € |

Das Starten eines Plans und das gezielte Auslösen einer Störung sind kostenfrei. Erfolglos abgewiesene Aktionen erzeugen keinen Aufwand. Eine Schichtentscheidung kann die Motivation und damit indirekt den Besuchswert verändern. Die eigenen Teamlastpunkte der Schicht werden nicht noch einmal in Geld umgerechnet. Miete, Gehälter, Energiekosten, Tarifpreise und Partnervergütungen sind außerhalb dieser Modellrechnung.

**Abgrenzung zur Verwaltung.** Die Geldwerte der Studiobilanz verändern keine Forderung, Lastschrift, Erstattung oder Zahlung. Eine Wartung erzeugt keine Rechnung im Manager. Echte Fachabläufe mit synthetischen Testdaten, etwa eine Tageskarte im Rahmen der Stoßzeit, erscheinen unabhängig davon in der Verwaltungssoftware. Für die Prüfung dieser Abläufe sind die Belege und das Zahlungsjournal der Verwaltung maßgeblich.

## Wochenziele und sechs Stufen

Ein Wochenziel läuft für jeweils sieben Spieltage ab Tag 1. Das Soll richtet sich nach den eingestellten täglichen Ankünften zu Beginn der Woche. Eine Änderung der Besucherzahl verändert ein laufendes Ziel nicht. Bei einer Einstellung von null verwendet die Zielberechnung den Wert eins, damit eine leere Woche keinen automatischen Erfolg bringt. Die Planung erzeugt dadurch keine zusätzlichen Gäste.

| Woche im Viererzyklus | Ziel | Bei 20 geplanten Ankünften pro Tag |
|---|---|---:|
| 1 | Dreimal das Tagessoll an vollständigen Trainingsplänen | 60 |
| 2 | Dreimal das Tagessoll an vollständigen Plänen mit höchstens drei Warteminuten | 60 |
| 3 | Zweimal das Tagessoll an Trainings mit mindestens fünf aktiven Minuten und 80 Motivation | 40 |
| 4 | Hundertmal das Tagessoll an aktiven Trainingsminuten | 2.000 min |

Ab Woche fünf beginnt der Zyklus erneut. Jede geschaffte Woche wird genau einmal als Erfolg gezählt. Auch nach dem Erreichen des Ziels läuft der Zähler bis zum Wochenwechsel weiter. Nicht erreichte Wochenziele kosten keine erworbene Stufe.

Jeder der fünf folgenden Meilensteine bringt eine Stufe, in beliebiger Reihenfolge.

- 10 Trainingspläne abschließen.
- 3.000 aktive Minuten sammeln.
- 5 Stammgäste gewinnen.
- An 28 verschiedenen Tagen aktive Minuten verzeichnen.
- 12 Wochenziele erfüllen.

Der Weg führt von **Auftakt** über **Im Takt**, **Feste Routine**, **Stammteam** und **Sporttreff** bis **Stadtfavorit**. Diese Langzeitwertung ist unabhängig von den Erfahrungspunkten der Schicht. Die Spieluhr bleibt auf 366 verstrichene Spieltage begrenzt.

## Bewertungen und erneute Besuche

Nach dem Training fließen Endmotivation, Wartezeit und Abbrüche in den Eindruck ein. Bei aktiven sozialen Effekten zählen auch Begegnungen, Studiostimmung und Ruf. Eine hilfreiche Reaktion auf eine Beschwerde kann deshalb spätere Besuche beeinflussen. Die ursprüngliche Sternezahl einer beantworteten Bewertung bleibt bestehen.

- Bei eingeschalteter Schichtautomatik gelangen Rückmeldungen mit einem oder zwei Sternen mit 55 % Wahrscheinlichkeit auf das Board, andere mit 18 %. Die Auswahl ist für denselben Startwert, Gast, Trainingsbeginn und Besuchszähler reproduzierbar. Nach einem manuellen Abbruch wird keine zusätzliche Trainingsbewertung erzeugt.
- Die sozialen Effekte steuern zusätzlich die Priorität wiederkehrender Gäste. Die Automatik mischt zuerst wie bisher die möglichen Verträge. Unter den bis zu 20 Kandidaten bevorzugt sie Personen mit besseren bisherigen Erfahrungen. Der Index `chance` liegt zwischen 0 und 100 und gibt eine relative Priorität an. Er ist keine Prozentwahrscheinlichkeit. Er kann die Position gegenüber der ursprünglichen Reihenfolge um bis zu zehn Plätze gewichten.
- Nach dem ersten Besuch entspricht der Index dem persönlichen Eindruck. Später wird der neue Eindruck mit dem bisherigen Index gemittelt. Bei ausgeschalteten sozialen Effekten bleibt die vorgemischte Kandidatenreihenfolge unverändert.
- Die Verwaltung entscheidet weiterhin, ob ein Vertrag für den Besuch infrage kommt. Die bevorzugte Auswahl erteilt keine Berechtigung und löst keine zusätzliche Buchung aus. Reine Tageskartenprofile schaffen ohne erneut genutzte Mitgliedsidentitäten keine Stammgäste.

## Export und Tests für die Entwicklung

Über **Bilanz → JSON speichern** erhältst du einen Auszug im Format `studio.season/1` mit Standort, Spielzeit, Startwert und der aktuellen Auswertung. Der Auszug kann fiktive Namen und interne Nummern enthalten. Verwende ausschließlich erfundene Daten. Der Export enthält weder sämtliche früheren Gäste noch die vollständige Spielwelt. Für reproduzierbare Variantenvergleiche ist eine gemeinsame Sicherung nötig.

| Übergang im Simulator | Aufgabe |
|---|---|
| `daily(game, emit)` | Die Tagesreihe fortschreiben und Wochenziele zum Wechsel neu bestimmen. |
| `finish(game, data, emit)` | Einmalig beim Ereignis `training.end` zählen und gegebenenfalls eine Vorlage für das Bewertungsboard liefern. |
| `expense(game, op, target, emit)` | Nach einer erfolgreichen Aktion unter Training den Einsatzaufwand addieren. |
| `profile(game, member_id)` | Bisherige Besuche, Trainingstage, letzte Motivation und Präferenz für den nächsten Trainingsplan auslesen. |
| `prefer(game, ids)` | Nur die Reihenfolge der bereits ausgewählten Vertragsnummern anpassen. |
| `view(game)` | Eine lesende Kopie der Auswertung als `season` für die Spielwelt bereitstellen. |

Die Daten liegen unter `game["season"]` im Standortzustand der Simulation. Beim Wechsel von einer älteren Version beginnt die Statistik mit dem ersten neuen Tageslauf oder der ersten erfassten Aktion. Frühere Besuche werden nicht rückwirkend rekonstruiert. Die Ereignisarten `season.finish`, `season.cost`, `season.goal` und `season.day` liefern die Werte zur Fehlersuche. Das Journal ist auf 3.000 Einträge pro Standort begrenzt. Die Summen der Saison bleiben erhalten, wenn ältere Protokolleinträge entfallen.

Der Standort hält bis zu 1.800 ausführliche Profile sowie die acht jüngsten Besuchsergebnisse und 14 Tagessummen bereit. Ältere, nicht mehr im Auswahlpool benötigte Profile werden auf kumulierte Zahlen ohne Namen reduziert. Die sechs führenden Profile und die Kandidaten des Rückkehrpools bleiben dabei erhalten. Der Analyseexport bietet eine Auswahl von sechs Gästen und den acht jüngsten Ergebnissen. Die aktuellen aktiven Trainings sind separat unter `training` abrufbar.

Mehrfach zugestellte Aktionen mit derselben Vorgangskennung werden durch die Spielsteuerung abgefangen. Ein direkter zweiter Aufruf von `finish` oder `expense` wäre eine doppelte Zählung. Beide Funktionen sind interne Verarbeitungsschritte und keine öffentlichen Schnittstellen der Verwaltung.

Gezielter Test unter Linux im entpackten Paketordner

```sh
sh linux-python.sh -B -m unittest -v tests.test_season35
```

Der Modultest prüft unter anderem die Centbeträge, Nullaktivität, Tagesgrenzen, soziale Gewichtung, die Übergabe an das lokale Board, die Verdichtung bei 1.839 Gastprofilen und zwei identische 99-Tage-Verläufe mit und ohne wiederholtes Laden aus JSON. Diese beiden Verläufe verwenden vorgegebene Trainingsabschlüsse. Sie ersetzen keinen 99-Tage-Test mit laufender Verwaltung und Zahlungsverkehr.
