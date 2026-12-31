# Schichtserien · Eine Situation spielen und vergleichen

Unter **Missionen → Schichtserien** lässt sich eine Abfolge aus Besuchergruppen, Vorfällen und Kundenpost auf die laufende Spielwelt legen. Jede Person aus den Gruppen geht durch die reguläre Zutrittsprüfung. Beschwerden und Reaktionen werden wie im freien Spiel verarbeitet. Die reguläre Studio-Liga darf parallel laufen.

## Eine Schicht ausprobieren

1. Starte den Simulator und den Manager getrennt und wähle Nord. Pausiere die **Spieluhr**. Entscheide dich unter **Ereignisse** für **Spielbetrieb** mit Alltag oder **Einzeltest** für einen gezielten Durchlauf. Für Rückmeldungen der Technik und zur Auswertung der Belegung Geräteübertragung und Zähler einschalten. Speichere die Einstellungen.
2. Öffne **Missionen → Schichtserien → Der erste Ansturm → Serie vorbereiten**. Trage 42 als Startwert für die Gruppen ein. Bestätige **Serie starten**. Die Uhr bleibt stehen.
3. Mit **Nächster Schritt** springst du zum Beginn des nächsten Eintrags. Die Gruppe verteilt sich über fünf Spielminuten. Im Beispiel erreicht der zweite Schritt nach insgesamt acht Minuten die Laufbandstörung. Der dritte Schritt führt bis zur Kundenmail in Minute elf.
4. Über **Posteingang** kannst du die Mail im Manager zuordnen. Unter **Schicht** kannst du den Vorfall bearbeiten. Bei aktivierter Geräteübertragung bleibt eine wirksame Sperre der Verwaltung auch nach der Klärung auf der Karte bestehen. Den Befund und die Freigabe separat in der Verwaltung prüfen.
5. Kehre über die Leiste über der Studiokarte zur Serie zurück. Wähle **Zwischenbilanz**, **Uhr starten** oder den nächsten Schritt. **Bis zum Ende** spult ohne weitere Rückfragen nach Bestätigung vor. Unbeantwortete Vorfälle können verfallen.
6. Nach Abschluss das Ergebnis im **Schichtvergleich** öffnen. **Protokoll** exportiert laufende und zuletzt beendete Schichten dieses Standorts als JSON. Der Export enthält keine Namen, Nachrichteninhalte oder Vertragskennungen.

## Drei Zeitpläne

Alle Zeiten zählen ab dem Start der Serie. Der Standort und die Besuchsmischung des Spielstands bestimmen zusammen mit dem Serienstartwert die Gruppen. Die Uhrzeiten im Ablauf sind unabhängig von der gewählten Geschwindigkeit.

| Serie | Dauer | Geplante Ereignisse |
|---|---:|---|
| Der erste Ansturm | 120 min | Minute 1 sechs Gäste, 8 Laufbandstörung, 11 Kundenmail zum Gerät, 18 vier Gäste, 30 Streit um die Hantelbank, 52 stickige Luft |
| Der zweite Gast | 75 min | Minute 1 drei Gäste, 6 Mitgehen ohne eigenen Scan, 15 Rückfrage nach abgelehntem Zutritt, 27 zwei Gäste, 35 Nebeneingang, 46 falscher Standort |
| Kurschaos | 150 min | Minute 1 Anfrage zu Probetraining, 6 sieben Gäste, 16 Überbuchung, 20 neue Gruppe, 32 fünf Gäste, 49 Beschwerde in der Umkleide, 54 Kundenmail, 71 Tandem |

Für eine Probe ohne Personal bereits **vor dem Start** unter **Schicht → Regeln** den Ferndienst aktivieren. An der Tür wird in Minute sechs ein zusätzlicher Gast simuliert. Dessen Zuordnung muss aus dem tatsächlichen Einlassprotokoll und den im Spiel konfigurierten Hinweisen geprüft werden. Der Zeitplan garantiert keine eindeutige Person. Für eine gezielt bestätigte gemeinsame Türöffnung gibt es zusätzlich die [Mitgehprobe](nachtschicht.md).

Die Ereignisse der Serie werden bewusst ausgewählt. Sie folgen zusätzlich zum Profil und unabhängig von den Schaltern für Zufallsereignisse. Serien mit Kundenpost setzen einen Manager mit Betriebsmodul voraus. Fehlt bei der späteren Zustellung die Unterstützung, ist die Mail als nicht unterstützt gekennzeichnet. Bei voller Schichtliste wird ein zusätzlicher Vorfall als blockiert protokolliert. Das löst keine automatische Freigabe aus.

## Vergleiche richtig lesen

- Je Standort läuft höchstens eine Serie. Abbrechen beendet nur die noch ausstehenden Schritte. Eingetretene Gäste, offene Meldungen, Verträge und Buchungen bleiben bestehen. Die letzten acht Abschlüsse einschließlich Abbrüchen werden aufbewahrt.
- Die Ergebnisansicht vergleicht eine abgeschlossene Schicht mit dem davor liegenden vollständigen Durchlauf desselben Plans. Unterschiedliche Ausgangsdaten werden gekennzeichnet. Die Kennung bezieht sich ausschließlich auf die lokale Spielwelt. Die Bestände des Managers und der Gegenstellen werden dafür nicht ausgelesen.
- Die Zähler beziehen den gesamten Standort während des Zeitfensters ein. Ankünfte sind automatische Besuchsversuche inklusive der Gruppen. Trainings- und Warteminuten werden beim Abschluss eines Besuchs gezählt. Vorher schon anwesende Gäste können dadurch ihren gesamten Besuch beitragen. Der Rufwert zeigt die Veränderung in Punkten.
- Die Liste der Eingriffe umfasst bis zu 60 Aktionen im Studioalltag pro Serie, etwa Rundgänge, Antworten auf Bewertungen und Entscheidungen zu Vorfällen. Weitere Eingriffe werden gezählt. Der Auszug ist kein wieder einspielbares Abbild sämtlicher Einstellungen, Manager- oder Partneraktionen.
- Derselbe Gruppenstartwert allein garantiert keine identische Schicht. Für einen kontrollierten Vergleich mit eigenen Eingriffen zuerst eine [Sicherung](sicherung.md) anlegen. Für jeden Lauf dieselbe Kopie, Programmversion, Uhrzeit, denselben Standort und dieselben Einstellungen verwenden. Auch die zeitliche Reihenfolge der Entscheidungen muss übereinstimmen.

## Automatischer Vergleich in zwei getrennten Laboren

Das Prüfprogramm legt zwei unabhängige temporäre Verzeichnisse an und startet nacheinander jeweils den Simulator mit Partnerdienst und den separaten Manager. Auf dem regulären Spielstand werden keine Daten angelegt. Beide Durchläufe beginnen am 1. Dezember 2026 um 9 Uhr in Nord. Der Vergleich prüft alle Schritte, Einlassentscheidungen der Gruppen, den Entscheidungsauszug, den Endstand und zwei Werte aus der Verwaltung. Sued dient als Kontrolle.

```sh
sh linux-python.sh -B scripts/schichtvergleich38.py
sh linux-python.sh -B scripts/schichtvergleich38.py --abwarten
```

Unter Windows `sh linux-python.sh` durch `runtime\python.exe` ersetzen. Mit `--seed 77` lässt sich ein anderer Gruppenstartwert prüfen. Beide Befehle verwenden getrennte Testdaten und geben ihr Ergebnis als JSON aus.

Beim Test mit Startwert 42 stimmten beide Laborläufe je Variante überein. Das Profil nutzte keine zusätzlichen Besuche, automatischen Vorfälle, Social-Effekte, Bewertungen oder planmäßigen Kundenmails. Die Schicht setzte die drei Vorfälle und die eine Mail explizit.

| Messwert | Entscheidungen in Minute 11, 30 und 52 | Ohne Eingriff |
|---|---:|---:|
| Eingelassen | 10 | 10 |
| Rechtzeitig gelöste Fälle | 3 | 0 |
| Verpasste Fälle | 0 | 3 |
| Trainingspläne abgeschlossen | 9 | 9 |
| Trainingsminuten | 407 | 407 |
| Warteminuten | 104 | 104 |
| Personenminuten der Verwaltung | 751 | 751 |
| Gerätesperre in Minuten | 112 | 112 |

Die Sperre beginnt in Minute acht und dauert bis zum Ende der Probe an. Das Prüfprogramm erteilt keine technische Freigabe. Die Gesprächsentscheidung allein darf eine Sperre nicht aufheben.

## Schnittstelle und Grenzen

`sim.state` liefert unter `series` den Katalog `plans`, die aktuelle `revision`, `active`, `history` und `attempts`. Die Steuerung läuft über `sim.life` mit der Berechtigung der Laborleitung. Ein Beispiel für einen neuen Spielstand

```json
{"op":"sim.life","_site":"Nord","cmd":"series","action":"start","code":"rush","revision":0,"seed":42,"request_id":"serie-start-0001"}
```

Die Codes `rush`, `gate` und `club` entsprechen der Tabellenreihenfolge. Für `next`, `finish` und `cancel` den Startwert weglassen und die aktuelle Serienversion übernehmen. Für jede neue Aktion eine eigene Vorgangskennung wählen. Bei unklarer Bestätigung denselben Auftrag mit identischer Kennung wiederholen. Die Steuerung setzt eine pausierte Spieluhr voraus. Reguläre Zeitsprünge oder der automatische Betrieb berücksichtigen alle Schritte und beenden die Auswertung an der Frist.

Die Serie bleibt vollständig im Simulator. Die Verwaltung erhält ihre üblichen Besucher-, Geräte-, Belegungs- und Mailvorgänge. Der JSON-Export trägt das Format `studio.series/1`. Die Fachtests stehen in `tests/test_shifts38.py`. Die Browserprobe `--campaign` prüft zusätzlich zur Liga die Auswahl, die Startwerteingabe, das Vorrücken, die Kartenleiste, den Abbruch und die Ergebnissicht.
