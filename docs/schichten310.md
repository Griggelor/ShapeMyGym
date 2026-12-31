# Aus der eigenen Schicht lernen · Simulator 3.10

Was verändert sich, wenn du den Streit an der Hantelbank sofort klärst? Spiele eine Schicht, übernimm deine Entscheidungen ins Schichtstudio und vergleiche die Folgen. Für die Versuche wird jeweils eine neue temporäre Testwelt geöffnet. Die Gäste und Vorgänge des laufenden Spiels bleiben erhalten.

## In wenigen Schritten zum Vergleich

1. Im Simulator die Uhr anhalten. **Missionen → Schichtserien → Der erste Ansturm** wählen, die [Serie starten](schichten38.md) und mit **Nächster Schritt** bis Minute 11 gehen. Für ein ruhiges Umfeld eignet sich vorab **Ereignisse → Einzeltest**.
2. Unter **Schicht** beim ausgefallenen Laufband ein Ersatzgerät erklären. Zurück zu den Missionen gehen. Die beiden nächsten Vorfälle für diese Probe offen lassen und die Serie mit **Bis zum Ende → Vorspulen** abschließen.
3. **Ergebnis & Entscheidungen** öffnen. Alternativ unten unter **Schichtvergleich** eine der letzten acht Serien wählen. Unter **Entscheidungen übernehmen** beginnt der erste Lauf mit den protokollierten Maßnahmen. Der Einstieg über **Schichtstudio** bietet auch die jüngste übertragbare Serie des gewählten Plans an.
4. Bei Hantelbank und Luftqualität jeweils die kurze Reaktion wählen und **Variante durchspielen**. Dann beide Maßnahmen auf die ausführliche Betreuung stellen und eine weitere Variante spielen. Jede Zeitangabe zählt seit Beginn der Serie.
5. In der Karte Minute 60 wählen. Unter **Verlauf** zwischen **Stimmung**, **Personen** und **Geklärte Fälle** wechseln. Über die Karten mit der Nummer der Variante gelangst du zu deren Entscheidungen und Verlauf. Der ursprüngliche Durchlauf und die drei neuesten Varianten bleiben bis zum Schließen des Fensters verfügbar.
6. Über **Probe speichern** den gewünschten berechneten Lauf als eigene JSON-Datei sichern. Offene Änderungen vorher durchspielen oder verwerfen. Jede Datei enthält genau einen Lauf. Die Prüfung mit einer zweiten Managergeneration ist im [Schichtstudio-Handbuch](schichten39.md) beschrieben.

## Der abgebildete Versuch in Nord

Startwert 42, mit Personal. Das Laufband wurde in allen drei Varianten ab Minute 11 durch ein anderes Gerät ersetzt. Die geänderten Entscheidungen betreffen jeweils den Streit in Minute 30 und die Luftqualität in Minute 52.

| Maßnahmen bei beiden Vorfällen | Stimmung nach 60 Minuten | Rechtzeitige Entscheidungen der ganzen Schicht |
|---|---:|---:|
| Offen gelassen | 77 von 100 | 1 von 3 |
| Kurze Reaktionen | 81 von 100 | 3 von 3 |
| Ausführliche Betreuung | 87 von 100 | 3 von 3 |

Die Werte stammen aus der Simulation. Der Unterschied von zehn Stimmungspunkten gilt für diesen Versuch. Die ursprüngliche freie Schicht hatte 104 Warteminuten und das standardisierte Testprofil im Schichtstudio 106. Die 112 Sperrminuten bleiben auch bei guter Betreuung bestehen. Die technische Freigabe gehört in die Verwaltung.

**Diagramm lesen.** Die durchgezogene Linie zeigt den gewählten Lauf. Gestrichelte Linien gehören zu den anderen Läufen. Die Kurve hält den letzten beobachteten Zustand bis zum nächsten Messpunkt. Die Karten zeigen einen Strich, falls der genaue Zeitpunkt im betreffenden Lauf fehlt. Bei einem Wechsel auf einen Lauf ohne den ausgewählten Zeitpunkt springt die Darstellung zum Anfang. Der dargestellte Zeitpunkt liegt jeweils vor dem Eingriff dieser Minute. Die Bilanz rechts gilt für die gesamte Serie. Sie vergleicht eine Variante mit dem ersten Lauf, den ersten Lauf mit der jüngsten Variante. Nach **Erneut prüfen** oder einem Dateiimport steht der Sollwertvergleich im Vordergrund.

## Was wird übertragen?

- Der Simulator erfasst die lokale Fallnummer genau beim Öffnen eines geplanten Vorfalls. Auch zwei gleichartige Fälle in derselben Spielminute sind dadurch unterscheidbar. Bei einem vollständigen Abschluss ordnet er die Entscheidung anhand dieser Fallnummer zu.
- Der Entwurf enthält Standort, Serienplan, Startwert für die Gruppe, anfängliche Besetzung sowie die Maßnahme und die Minute für jeden geplanten Vorfall. Ein vollständig protokollierter Vorfall ohne Entscheidung wird auf **Offen lassen** gesetzt. Die Fallnummer selbst gehört nicht in die Prüfdatei.
- Der Simulator weist auf weitere aufgezeichnete Eingriffe hin. Rundgänge, zusätzliche Vorfälle, Antworten auf Bewertungen oder Einstellungsänderungen gehören nicht zum Entwurf. Ein notwendiger Rundgang wird im Labor vor der Entscheidung ausgeführt. Managerhandlungen, Partnerzustände, zusätzliche Besucher und Änderungen anderer Sitzungen werden nicht rekonstruiert.
- Es gelten der feste Testtag und das Profil aus [3.9](schichten39.md). Die Bewertung der geänderten Entscheidungen erfolgt zwischen diesen standardisierten Läufen. Der freie Ausgangsstand kann andere Ergebnisse haben.
- Bei abgebrochenen Serien, fehlender Zuordnung aus älteren Spielständen, blockierten Schritten, gekürzten Protokollen, ungültigen Zeiten, doppelten Zuordnungen oder einer abweichenden Reihenfolge gleichzeitiger Entscheidungen erklärt die Ergebnisansicht die Einschränkung. Die manuelle Schichtprobe bleibt erreichbar.

## Nachweis und Schnittstellen

`app/sim_capture.py` erstellt den Entwurf beim Abschluss im Simulator. Die Schichthistorie unter `sim.state → series → history` erhält pro neuem Eintrag `transfer`. Ein verwendbarer Eintrag enthält `draft`, `selected`, `skipped` und `outside`. Andernfalls liefert `reason` den Hinweis für die Anzeige. Altdaten ohne dieses Feld bleiben lesbar. Das Managerprotokoll, die Fachvorgänge und das Dateiformat `studio.replay.1` bleiben unverändert.

Unter Linux prüfen `sh linux-python.sh -B -m unittest tests.test_schicht310` und `sh linux-python.sh -B tests/browser/run.py --campaign` den Weg. Die zehn neuen Fachtests decken unter anderem beide Standorte, einen Neustart, wiederholte Übermittlung, gleichartige Vorfälle, ungültige Zuordnungen sowie beide unveränderten Beispieldateien aus 3.9 ab. Die zwölf Browsergruppen prüfen auch die Schichtübernahme, Änderungen, die Rückkehr zur ersten Variante und den unveränderten Spielstand. Die Bildschirmfotos stammen aus Qt WebEngine unter Linux mit synthetischen Testdaten.

Als nächste Erweiterung bietet sich eine gemeinsame Datei für mehrere Varianten mit eigenen Sollwerten an. Der Vergleich beliebiger geschlossener Spielstandkopien bleibt ein separater Entwicklungsschritt.
