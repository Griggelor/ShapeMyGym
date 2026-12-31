# Wie wirkt eine schnelle Reparatur?

Die beiden Prüfungen vergleichen dieselbe Situation ohne Ausfall, mit einem einstündigen Ausfall und mit Reparatur nach fünf Spielminuten. In den letzten beiden Fällen fällt ein belegtes Einzelgerät nach 20 Minuten aus. Ausschlaggebend ist die größte aktuelle Warteschlange. Die Kursmatten bleiben bei der Auswahl außen vor. Die Uhr läuft danach in allen drei Durchgängen weitere 180 Spielminuten. Alle Daten sind synthetisch.

## Mit echtem, separat gestarteten Testmanager

Beende den eigenen Spielstand für diese Probe nur dann, wenn du seine Systemlast vermeiden möchtest. Der Vergleich startet getrennte Prozesse auf freien lokalen Ports und schreibt in temporäre Ordner. Die vorliegende Messung nutzte als ersten Prüfling den Manager 0.4.0 aus dem 3.4-Paket. Nach 20 Spielminuten übernahm der Manager 0.4.0 aus diesem Paket bei laufendem Server und pausierter Uhr.

| Fall mit Laufband 2 | Pläne fertig | Trainingsminuten | Ø Wartezeit | Ø Motivation | Saldo im Spiel |
|---|---:|---:|---:|---:|---:|
| Ohne Ausfall | 8 von 10 | 448 | 10 min | 79 | 34,62 € |
| Defekt | 9 von 10 | 446 | 9 min | 79 | 35,88 € |
| Reparatur nach 5 min | 9 von 10 | 442 | 10 min | 80 | 20,58 € |

Die zehn Ankünfte durchlaufen die Verwaltung. Der Vergleich prüft die Trennung der beiden HTTP-Zugänge und die Wiederanmeldung beim Wechsel. Derselbe Gruppenauftrag wird mit derselben Kennung nochmals gesendet. Die Belegung muss unverändert bleiben. Rechnungsliste, vollständige Abreise und die leere Statistik des anderen Standorts werden geprüft.

In dieser einzelnen Gruppe führt der Ausfall sogar zu einem zusätzlich abgeschlossenen Plan. Der Wechsel auf andere Geräte verändert die Reihenfolge der Wartenden. Die schnelle Reparatur kostet 15 € im Spiel. Die Beträge sind Modellwerte. Aus dieser Gruppe lässt sich keine allgemeine Investitionsentscheidung ableiten.

Im entpackten Hauptordner starten. Ohne `--manager` übernimmt eine zweite Instanz desselben Pakets. Für den Vergleich mit einer älteren Ausgabe `--manager` und den Pfad zu deren entpacktem `ShapeMyGym`-Ordner ergänzen. Dabei wird lokaler Programmcode aus dem angegebenen Paket ausgeführt. Nur eigene geprüfte Pakete verwenden.

**Windows 11 x64**

```bat
runtime\python.exe -X utf8 -B scripts\studioprobe35.py
runtime\python.exe -X utf8 -B scripts\trainingsauswertung.py
```

**Linux x64**

```sh
sh linux-python.sh -B scripts/studioprobe35.py
sh linux-python.sh -B scripts/trainingsauswertung.py
```

## Serienprobe des Trainingsmodells

Das zweite Programm `trainingsauswertung.py` untersucht die Spielmechanik isoliert. Es benötigt weder Partner noch Verwaltung. Dreißig Gruppen mit je zehn Gästen beginnen um 7, 12, 18 und 22 Uhr. Jede Person erscheint im Abstand von zwei Minuten. Alle drei Varianten jeder Gruppe stimmen unmittelbar vor dem Eingriff vollständig überein. Für jede einzelne Gruppe prüft das Programm die zehn Abreisen sowie die Gleichheit der aufsummierten Trainings- und Warteminuten aus Sicht der Gäste und der Geräte.

| Je 1.200 Besuche | Ohne Ausfall | Defekt | Nach 5 min repariert |
|---|---:|---:|---:|
| Plan abgeschlossen | 1.098 | 1.061 | 1.094 |
| Anteil | 91,5 % | 88,4 % | 91,2 % |
| Ø Training | 41,76 min | 41,17 min | 41,87 min |
| Ø Wartezeit | 9,74 min | 10,39 min | 9,81 min |
| Ø Motivation | 77,21 | 75,31 | 75,26 |

Mit der schnellen Reparatur wurden 33 Pläne mehr abgeschlossen als bei unbehandeltem Ausfall. Die bereits erlebte Unterbrechung beeinflusst weiterhin die Motivation. Bei den Gästen aus der Mittagsgruppe ist die normale Trainingsdauer mit durchschnittlich 35,26 Minuten kürzer als in der Abendgruppe um 18 Uhr mit 45,09 Minuten.

**Grenzen der Aussage** · Die 3.600 Durchläufe beruhen auf wiederholten Gruppen. Es sind keine 3.600 unabhängigen Menschen. 7 und 22 Uhr verwenden dieselbe Grundregel, entsprechend sind diese Teilergebnisse identisch. Die Probe belegt Unterschiede im Modell und die Konsistenz der Zeitsummen. Für den Vergleich mit einem realen Studio fehlen empirische Nutzungsdaten. Beide Programme geben anonymisierte Summen als JSON aus.
