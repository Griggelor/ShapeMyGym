# Trainingsablauf ab 3.5 · Hinweise für die Entwicklung

## Wer steuert den Besuch?

Ein bestätigter Eintritt erzeugt einen Eintrag in `world.inside`. Für jeden dieser Gäste liefert `sim_training.view` genau eine Zeile in `training.guests`. Mitglieder-ID, Vertrag und Besuchsnummer ordnen den Trainingsplan dem richtigen Aufenthalt zu. Die zusätzlichen Personen aus [Zutrittsvorfällen](leben.md) bleiben separat unter `life.extras`. Sie belegen Platz im Studio und erhalten keine Mitgliedsnummer oder Trainingswertung.

`app/sim_training.py` speichert pro Standort den Zustand unter `game.training`. Die [Spieluhr](spielmodus.md) berücksichtigt über `deadlines` alle kommenden Phasenwechsel und Freigaben. `sync` verarbeitet die Änderungen. Der Browser zeichnet die bestätigten Zustände und animiert die Wege dazwischen. Öffnen und Aktualisieren der Karte verbrauchen keinen Zufall.

## Phasen in Spielminuten

| Phase | Ablauf |
|---|---|
| `entry`, `change` | 2 Minuten am Empfang, dann 3 bis 5 Minuten Umziehen. Fehlt ein freier Spind, sinkt die Motivation um 8 Punkte. |
| `walk`, `wait` | 2 Minuten Weg zur Station, danach bei Bedarf anstellen. `station` bezeichnet hier das Ziel. |
| `train`, `course` | Erst jetzt ist die Station belegt. Kraft ist mit 8 bis 15 Minuten geplant, Cardio mit 12 bis 19. Auf drei austauschbaren Matten beginnen gemeinsame 15-Minuten-Kurse zu jeder vollen Stunde sowie 20 und 40 Minuten danach. Einstieg bis zwei Minuten nach Beginn, gemeinsames Ende. |
| `rest`, `chat` | Zwischen Einheiten dauert die Pause je nach Tempo 2, 3 oder 5 Minuten. Mit aktiven sozialen Effekten können zwei Gäste im selben Bereich ins Gespräch kommen, wenn beiden mindestens zwei Minuten bleiben. |
| `change`, `leave` | Nach Abschluss oder Abbruch 3 Minuten in der Umkleide. Anschließend den Spind freigeben und 2 Minuten später auschecken. |
| `idle` | Manuell gesteuerter Besuch. **Plan starten** aktiviert die Automatik. Ein manueller Raum- oder Spindwechsel unterbricht einen laufenden Plan. |

**`duration`** ist die geplante Aufenthaltsdauer. `elapsed` zählt verstrichene Spielminuten, `remaining` die Zeit bis zur nächsten Phasenprüfung. `minutes` zählt aktive Minuten einschließlich abgebrochener Einheiten. `sessions` zählt ausschließlich abgeschlossene Einheiten. Gruppenkurse sind lokale Trainingsabläufe. Kursreservierungen und Wartelisten der Verwaltung bleiben separate Fachvorgänge.

## Profil und Wiederholbarkeit

Standort und Mitgliedsnummer bestimmen Aussehen, Tempo, Geduld und eines von sieben Trainingszielen. Spielstartwert, Besuchsnummer und Zahl bisheriger Trainingsbesuche variieren den Ablauf. Bei einem Drittel der Wiederholungsbesuche wechselt die letzte geplante Station. Von 11 bis vor 14 Uhr entfällt mit zwei Dritteln Wahrscheinlichkeit eine Station. Von 17 bis vor 21 Uhr verlängert sich die letzte geplante Einheit um drei Minuten.

Für einen Vergleich dieselbe geschlossene Sicherung, Programmversion, Spielzeit, Einstellungen und Befehlsfolge verwenden. Beim manuellen Übernehmen eines Altbesuchs aus 3.4 ersetzt `auto` seine noch offenen Spind-, Wechsel- und Ausgangstermine. Der bisherige Ablauf bleibt bis zur Übernahme bestehen.

## Belegung, Motivation und Eingriffe

- Jede Station bedient ihre Warteschlange nach Ankunft. Bei hoher Nachfrage wird bereits vor dem Losgehen eine weniger belastete Alternative gesucht. Nach 6 bis 16 Minuten persönlicher Geduld prüft der Gast einen Wechsel. Sind dabei insgesamt mindestens 20 Warteminuten erreicht, bricht er ab.
- Die Motivation bleibt zwischen 0 und 100. Eine erledigte Einheit bringt 4 Punkte. Eine unterbrochene Einheit wegen einer Störung kostet 12 Punkte. Unter 25 Punkten geht der Gast beim nächsten geplanten Gerätewechsel. Das Zeitbudget bis zum Abbruch beträgt `duration` plus Geduld plus 8 Minuten.
- Mehr als 3 registrierte Gäste im Kursraum, 4 im Kraft- oder Cardiobereich oder 6 am Empfang oder in der Umkleide kosten einmal je Besuch 5 Punkte. Belastende Schichtmeldungen kosten zusätzlich je 5 Punkte im betroffenen Bereich. Eine ausführliche Lösung bringt dort 9 Punkte und lenkt Wartende um, eine kurze Antwort bringt 2 Punkte.
- Mit aktiven sozialen Effekten bringt ein gemeinsamer Kurs 4 Punkte, ein Gespräch 5. Frühere Motivation beeinflusst den nächsten Besuch. Die [Studiobilanz](saison35.md) wertet `training.end` aus. Reine manuelle Zutrittsproben ohne Plan bleiben ungewertet.

Die angemeldete Testleitung verwendet `sim.life` mit Standort, eindeutiger `request_id`, `cmd=training`, `intervention` und `target`. Für einen Wiederholungsversuch denselben Inhalt und dieselbe Kennung senden.

| Ziel | Operationen |
|---|---|
| Mitgliedsnummer als Ganzzahl | `auto`, einmalig `encourage` (+11 Punkte), `redirect` und `rest`. Im personallosen Betrieb ist nur `auto` möglich. |
| `run1`, `run2`, `bike`, `rack`, `bells`, `bench` oder `mat1` bis `mat3` | `break` sperrt für 60 Minuten, `soil` für 15. `repair` und `clean` beenden die passende Sperre vorzeitig. Bei Schichtmeldungen zuerst den Fall klären. |

Bei aktiver Vorfallautomatik und einer Quote über null wird jede neunte abgeschlossene Nutzung zur Reinigung fällig. An Geräten außer Matten hat jeder 31. Einsatz einen Defekt zur Folge. Bei Überschneidung hat der Defekt Vorrang. Die Quote schaltet diesen Verschleiß ein oder aus. Die Intervalle sind feste Spielannahmen.

## Wartezeit, Historie und Wiederaufnahme

`route` enthält bis zu 16 beendete Abschnitte je anwesendem Gast. `phaseMinutes` beschreibt die laufende Phase. `waitMinutes` einer Station summiert alle dort angefallenen Personenminuten einschließlich laufender Wartezeiten. Zwei Personen, die je vier Minuten warten, ergeben acht Minuten. Bei austauschbaren Kursmatten zählt die zuletzt zugewiesene Matte. Die Bilanz exportiert die Stationsdaten zusätzlich unter `stations`. In einem zuvor gespeicherten Stand beginnt die Zählung mit der ersten Ausführung dieses Modells.

Eine Unterbrechung speichert die verbleibenden Geräteminuten. Die Gruppenkurse bleiben an den gemeinsamen Beginn gebunden. Ein Besuch aus 3.4 mit ausstehenden Terminen ist in `training.guests` durch `legacy` erkennbar. Sobald die Bedienperson einen Raum- oder Spindwechsel auslöst oder den Plan übernimmt, werden nur die noch offenen Bewegungs-, Spind- und Abreisetermine desselben Besuchs entfernt.

Die Diagnosedaten enthalten den Abschlussgrund als `training.end.status` und die betroffene Station als `training.fault.station` im jeweiligen Datenblock. Namen und freie Eingaben werden aus diesem Journal herausgehalten. Der exportierte Spielbericht enthält dagegen synthetische Gastnamen. Zum Teilen der Diagnose das technische Protokoll verwenden.

## Prüfung und Grenzen

`sh linux-python.sh -B -m unittest -v tests.test_training35` prüft isoliert unter anderem 30 gleichzeitige Gäste, Spinde, Warteschlangen, Gruppenkurse, Geräteausfälle und die Gleichheit von Minutenlauf und Zeitsprüngen nach erneutem Laden. Die Tests verwenden synthetische Daten. Für den vollständigen Prozessverbund den [Generationstest](generationstest.md) und die Stoßzeit in der Spielwelt verwenden. Reale Geräte, Nutzungszeiten und Kursbuchungen sind durch die Modelltests nicht validiert.
