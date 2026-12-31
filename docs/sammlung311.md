# Vergleichsreihen sichern · Schichtstudio 3.11

Eine Sammlung bewahrt den ersten und bis zu drei weitere Läufe derselben Schicht. So lässt sich zum Beispiel der Einfluss kurzer und ausführlicher Betreuung später unter denselben Startbedingungen prüfen. Die Datei enthält Entscheidungen und Sollwerte. Beim Öffnen berechnet der Simulator die Läufe neu.

## Beispiel in Nord

1. Spieluhr anhalten. Unter **Missionen → Schichtserien** den Plan **Der erste Ansturm** und das **Schichtstudio** öffnen. Alternativ [Entscheidungen einer abgeschlossenen Schicht übernehmen](schichten310.md).
2. Eine Probe starten. Maßnahmen ändern, **Variante durchspielen** und die Wirkung unter **Verlauf** vergleichen. Sobald zwei Läufe vorhanden sind, erscheint die grüne Zeile für die Sammlung.
3. Einen Namen aus **Betreuung**, **Zutritt**, **Geräte**, **Stoßzeit**, **Wartezeiten** oder **Ferndienst** wählen und eine Nummer von 1 bis 999 eintragen. Im Beispiel heißt die Reihe **Betreuung 27**. Die Auswahl vermeidet Freitexte, in denen echte Kundendaten landen könnten.
4. Eine Variante wählen und **Sammlung speichern** drücken. Die lokale Datei heißt hier `Schichten-Nord-Betreuung-27.json`. **Probe speichern** sichert weiterhin nur den ausgewählten Lauf. Bei offenen Änderungen zuerst die Variante durchspielen oder den Entwurf verwerfen.
5. Das Schichtstudio schließen und am selben Standort neu öffnen. Die JSON-Datei unter **Schichtprobe oder Sammlung** auswählen und **Datei nachspielen** drücken. Erst nach allen Prüfläufen erscheint die zuvor ausgewählte Variante. In der grünen Zeile steht dann **Je 21 Prüfwerte bestätigt**.
6. Zwischen den Karten wechseln und Unterschiede inspizieren. Weitere Varianten lassen sich anfügen und als neue Reihe sichern. Ab dem fünften Lauf wird die älteste zusätzliche Variante aus der Ansicht entfernt. Die Ausgangsprobe bleibt erhalten.

Im abgebildeten Beispiel liegt die Stimmung nach 60 Spielminuten für die drei Läufe bei 77, 81 und 87 von 100. Diese Werte wurden in der isolierten Testwelt gemessen. Der Zeitpunkt auf der Karte, die Kurvenauswahl, die ursprüngliche Spielnummer und die freie Studiowelt werden nicht gespeichert. Nach dem Wiederöffnen heißt der erste Lauf **Start**. Die Nummern der Varianten folgen der Reihenfolge in der Datei.

## Was wird geprüft?

| Teil | Inhalt und Prüfung |
|---|---|
| Dateikopf | `format` ist `studio.collection.1`. `name` ist ein Titel mit Nummer. `selected` ist der Index des gewählten Laufs, beginnend mit 0. |
| `runs` | Zwei bis vier [Schichtproben](schichten39.md) im Format `studio.replay.1`. Jede enthält nur Format, Startprofil, Entscheidungen und Sollwerte. |
| Start | Gleicher Standort, Plan, Testtag 01.12.2026, Profil, Startwert und Besetzung. Import am anderen Standort wird abgewiesen. |
| Format | Maximal 32 KiB pro Sammlung, 8 KiB pro einzeln importierter Probe. Sammlungen im erzeugten JSON-Format mit zwei Leerzeichen Einzug oder kompakt. Doppelte Schlüssel, Zusatzfelder und unbekannte Namen werden abgewiesen. |
| Fachprüfung | Der Simulator validiert jede einzelne Probe erneut über `sim.rehearsal` und spielt sie in einer frischen Testwelt nach. Er vergleicht 19 Kennzahlen sowie die Prüfsummen von Startzustand und Zeitverlauf. |

Eine abweichende Kennzahl in einem einzigen Lauf stoppt die Übernahme der gesamten Reihe. Die App zeigt die betroffene Laufnummer. Ein neu gespeicherter Vergleich beschreibt die aktuell berechneten Resultate. Die Überprüfung sagt nichts über die Herkunft der Datei aus. Für den gezielten Sollwertvergleich mit einer anderen Managergeneration bleibt der [Einzelexport](schichten39.md) verfügbar. Die Sammlung dient dem Schichtstudio und ist keine Sicherung des Spielstands.

## Testnachweis

Unter Linux im Paket `sh linux-python.sh -B tests/browser/run.py --campaign` ausführen. Qt WebEngine bestand die 12 Browsergruppen bei 395 und 1.400 Pixeln Breite. Die erweiterte Prüfung speichert die benannte Reihe im Arbeitsspeicher, importiert sie, prüft die gewählte Variante und vergleicht den laufenden Spielstand vor und nach dem Versuch. Weitere Fälle decken falsche Version, Freitext, doppelte Schlüssel, abweichenden Startwert, manipulierte Sollwerte im zweiten Lauf und den Wechsel nach Sued ab. Der Screenshot zeigt den Testlauf im lokalen Simulator.
