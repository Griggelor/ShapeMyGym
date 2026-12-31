# Studio ausbauen und Kapazitäten vergleichen

Im Simulator erhält jeder Standort ein eigenes Baubudget. Ein älterer Spielstand startet mit seinen neun bisherigen Stationen und deren bisherigen Messwerten. Bis zu drei weitere Plätze passen in die vorhandenen Räume. Jeder gekaufte Platz kann tatsächlich belegt werden. Eine freie Grundrissplanung mit neuen Räumen oder Geschossen gibt es in diesem Stand noch nicht.

## So funktioniert der Ausbau

1. Spieluhr anhalten und im Reiter **Training** den **Ausbau** öffnen. Alternativ in der **Bilanz** auf **Studio ausbauen** gehen.
2. Auf der Raumkarte die Belegung, die Zahl der aktuell Wartenden und die gesamte Wartezeit der aufgestellten Geräte vergleichen. Wartezeiten zählen pro Person. Im Kursraum zählt die Zeit bis zum gemeinsamen Beginn mit.
3. Das freie Feld oder **Kaufen** auswählen. Preis, Budget danach und neue Tageskosten prüfen. Mit dem zweiten Klick wird der Kauf verbindlich im Spielstand gespeichert.
4. Eine neue Station trägt ein goldenes Plus in der Spielwelt. Die Leiste unter jedem Gerät bleibt auch dann anklickbar, wenn dort jemand trainiert. Über die Gerätedetails lässt sich ein Platz mit dem linken Nachbarn tauschen. Beim ersten Platz wird mit dem letzten getauscht. **Spiegeln** dreht die gesamte Reihe um. Beide Aktionen sind kostenlos. Der Platzwechsel verändert die Darstellung, laufende Trainings, Gerätekennungen und Warteschlangen bleiben erhalten.
5. Mit **Stoßzeit** Gäste einladen. Im Ausbau, in der Geräteliste oder in der Bilanz beobachten, welche Angebote tatsächlich genutzt werden. Im **Kassenbuch** sind die letzten 20 Käufe, Verkäufe und Umbauten sichtbar.
6. Nur Zusatzausstattung kann verkauft werden. Ein Platz mit Störung, Sperre, Belegung oder offenem Trainingsplan bleibt erhalten. Bei einem Kursausfall gilt das für alle Matten. Nach dem Verkauf enthält das Kassenbuch die zusammengefasste Nutzungs- und Wartezeit der abgebauten Ausstattung. Beim erneuten Kauf startet der Zähler dieses Platzes im Simulator bei null.

In der Bilanz stehen die aktuellen Messwerte und das Kassenbuch auch im JSON-Export unter `stations` und `build`. Der Export ist eine Auswertung, kein wiederherstellbarer Spielstand.

## Was kostet eine Erweiterung?

| Raum | Zusatzplatz | Gerätekennung | Kauf | Betrieb je 1.440 Spielminuten |
| --- | --- | --- | ---: | ---: |
| Cardio | Laufband 3 | `run3` | 720,00 € | 6,00 € |
| Kraft | Kurzhanteln 2 | `bells2` | 350,00 € | 2,00 € |
| Kursraum | Kursmatte 4 | `mat4` | 120,00 € | 0,50 € |

Das Startbudget beträgt **850,00 €**. Dazu kommt der bisherige Spielsaldo aus dem Modellwert abgeschlossener Besuche abzüglich des Aufwands für Einsätze. Käufe und laufende Kosten mindern das verfügbare Budget. Verkäufe erhöhen es. Die kompletten Kosten eines abgebauten Geräts bleiben verbucht. Das Spielvermögen ist das verfügbare Budget zuzüglich des Wiederverkaufswerts der aufgestellten Erweiterungen.

Die laufenden Kosten zählen anteilig seit dem Kauf. Der Wiederverkaufswert beginnt bei 80 % des Preises und fällt linear über 180 Spieltage auf einen Restwert von 20 %. Betriebsaufwand und Wertverlust werden je Anschaffung auf ganze Cent abgerundet. Beispiel für das zusätzliche Laufband nach 720 Spielminuten ohne Besuchserlöse oder andere Einsätze.

| Kennzahl | Betrag |
| --- | ---: |
| Startbudget abzüglich Kauf | 130,00 € |
| Betriebskosten nach einem halben Tag | 3,00 € |
| Verfügbares Budget | 127,00 € |
| Wiederverkaufswert | 574,80 € |
| Spielvermögen | 701,80 € |

Im **Spielmodus** muss das verfügbare Budget den Kauf decken. Der **Testmodus** erlaubt Überziehung, damit ein vollständiger Gerätepark unmittelbar geprüft werden kann. Nach dem Wechsel in den Spielmodus bleiben der Kontostand, die gekauften Geräte und sämtliche Kosten erhalten. Ein Verkauf erhöht das Budget nur um den tatsächlichen Restwert. Wer getrennte wirtschaftliche Ergebnisse benötigt, verwendet dafür getrennte Spielstände.

Die Beträge dienen allein dem Spiel. Die Verwaltung erhält durch den Kauf oder Verkauf weder eine Rechnung noch eine Zahlung. Die Kassenbuchwerte sind keine Prognose für einen echten Standort.

## Geräte, Störungen und Freigabe

Die Gästesimulation verteilt neue Trainingspläne auch auf die weiteren Plätze. Bei Andrang oder einer Störung kommen gleichartige freie Zusatzplätze als Alternative infrage. Die vierte Matte nimmt am regulären Kursbeginn teil. Der Überfüllungsgrenzwert im ausgebauten Bereich steigt um eine Person. Die Zutrittsgrenze des Studios bleibt unverändert.

Der Simulator unterscheidet den lokalen Zustand eines Geräts (`physical`) von einer betrieblichen Sperre (`hold`). Die kombinierte Verfügbarkeit (`status`) steuert die Belegung. Mit aktivierter Zustandsübermittlung und einem verbundenen Manager mit Betriebsmodul lässt sich der Rückkanal prüfen.

1. Laufband 3 kaufen, das Gerät öffnen und **Defekt auslösen** wählen. Das Studio unterbricht ein laufendes Training und meldet den lokalen Defekt.
2. Im Simulator reparieren. Ist eine betriebliche Sperre aktiv, zeigt die Karte ein Schloss und die Detailansicht verlangt eine Freigabe im Manager. Die Station bleibt für Training und Verkauf gesperrt.
3. Den Vorgang im Manager prüfen und freigeben. Sobald die Sperre aufgehoben und das Gerät lokal einsatzbereit ist, kann wieder daran trainiert werden.

Bei einem Defekt oder Schmutz mit lokaler Frist reicht das bloße Ablaufen der Frist ebenfalls nicht zum Aufheben einer aktiven Managersperre. Automatischer Verschleiß erfordert den Schalter für Verschleiß, aktive automatische Schichtvorfälle und eine positive Vorfallrate. Manuelle Gerätestörungen lassen sich unabhängig davon auslösen. Ein Verkauf betrifft die Aufstellung im Simulator. Die Verwaltung behält ihre eigene Gerätehistorie. Die Gerätekennung bezeichnet den Platz, keine vom Hersteller vergebene Seriennummer.

## Reproduzierbare Probe

Der Fachtest `test_capacity_example_from_the_manual` in `tests/test_build36.py` vergleicht zwei Durchläufe des Trainingsmodells in Nord. Start am 27.12.2026 um 09 Uhr, Seed 42, soziale Effekte und Verschleiß aus, Testmodus, 24 gleichzeitig eintretende Testgäste mit Mitglieds- und Besuchsnummern 1 bis 24, danach 200 Spielminuten. Der Test legt die Gäste direkt im Trainingsmodell an. **Stoßzeit** in der Oberfläche verteilt Ankünfte zeitlich und führt zusätzliche Zutrittsprüfungen durch.

| Messwert nach 200 Minuten | Ausgangsstudio | Mit allen drei Erweiterungen |
| --- | ---: | ---: |
| Stationen | 9 | 12 |
| Abgeschlossene Besuche einschließlich Abbrüchen | 24 | 24 |
| Vollständig absolvierte Trainingspläne | 7 | 12 |
| Trainingsminuten | 614 | 688 |
| Warteminuten | 541 | 400 |
| Modellwert der Besuche vor Investitionen und Betrieb | 23,55 € | 42,36 € |

In dieser Probe sinkt die Summe der Wartezeiten um 141 Minuten. Der zusätzliche Besuchswert von 18,81 € deckt die Anschaffungskosten in dieser Runde bei Weitem nicht. Andere Besuchsprofile und Startzeiten können zu anderen Ergebnissen führen.

## Technische Trennung und Teststart

`app/sim_build.py` verwaltet Eigentum, Plätze und Spielgeld. `app/sim_training.py` entscheidet über Belegung, Warteschlangen und Störungen. Die Darstellung in `web/sim/world.js` und `web/sim/training.js` liest diese Daten. Der Standort und die Berechtigung als Laborleitung werden am bestehenden lokalen Simulatoreingang geprüft. Ein Ausbauauftrag gehört ausschließlich zum Simulator.

| Feld des Aufrufs `sim.life` | Bedeutung |
| --- | --- |
| `cmd` | `build` |
| `action` | `buy`, `sell`, `left` oder `flip` |
| `target` | Gerätekennung, beim Spiegeln `cardio`, `weights` oder `course` |
| `revision` | Revisionsnummer aus `sim.state.build.revision` |
| `quoteCent` | Optional bei Kauf und Verkauf. Die Oberfläche sendet den bestätigten Betrag in Cent mit Vorzeichen, um nachträgliche Wertänderungen zu erkennen. |
| `request_id` | Eindeutige Auftragskennung für den Wiederholungsschutz je Standort |

Die Uhr muss pausiert sein. Eine erfolgreich verarbeitete Kennung mit identischem Inhalt kann bei Verbindungsabbruch erneut gesendet werden. Ein Auftrag mit veralteter Revision oder verändertem bestätigtem Preis wird abgelehnt. Die Prüfläufe verwenden temporäre Daten und keine realen Partner.

```sh
sh linux-python.sh -B -m unittest tests.test_build36 tests.test_training35 tests.test_season35
```

Zusätzlich prüft die Browserfolge `tests/browser/run.py --training` die bisherigen Trainingsabläufe. Die Standortprobe im neuen Fachtest kontrolliert getrennte Budgets in Nord und Sued und einen Neustart des lokalen Dienstes. Windows und reale Partner sind durch diese Linux-Prüfungen nicht abgedeckt.
