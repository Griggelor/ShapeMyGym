# Schicht, Rundgang und Bewertungsboard

## Eine unerlaubte Trainingseinheit nachspielen

1. Einen freien Spielstand öffnen, Nord wählen und die [Spieluhr](spielmodus.md) pausieren. Unter **Schicht → Regeln** die automatischen Vorfälle ausschalten. Für diesen Versuch genügen die manuellen Aktionen.
2. Unter **Schicht → Vorfall auslösen → Zutritt** den Fall **Training ohne Zutritt** wählen. Die Person trainiert im Kraftbereich. **Vor Ort** zählt jetzt eine Person mehr als **Check-ins**. Die Person belegt Platz, ohne einen Scan, eine Mitgliedschaft oder eine Buchung zu erzeugen.
3. In der Verwaltung die Aufgaben des Standorts ansehen. Das Team weiß von diesem Fall noch nichts. In der Spielwelt einen **Rundgang** machen. Jetzt kennt das Team den Vorfall und die Verwaltung erhält eine Aufgabe. Ein zweiter Rundgang erzeugt kein Duplikat.
4. Über **Zum Empfang begleiten** das Gespräch suchen oder über **Training beenden** schnell reagieren. Der Gast verlässt die Fläche. Die Verwaltung schließt die zugehörige Aufgabe, sofern sie offen und frei oder der handelnden Person zugeordnet ist. Eine Aufgabe, die ein anderes Teammitglied übernommen hat, bleibt bei diesem Teammitglied.
5. Die **Gästestimmen** im Bewertungsboard lesen und eine Antwort wählen. Stimmung, Ruf und Erfahrungspunkte können sich verändern. Die ursprüngliche Sternezahl bleibt erhalten.
6. Den Fall wiederholen und eine Spielstunde verstreichen lassen. Nach 30 Spielminuten meldet ein Gast das unerlaubte Training. Nach 60 Minuten geht die Person. Die Schicht verbucht den Fall als verpasst, auf dem Board erscheint eine schlechte Bewertung und die gemeldete Aufgabe bleibt zur Nacharbeit offen. Sued hat einen eigenen Schichtverlauf.

Die Karte zeigt auch unentdeckte Abweichungen für die Testleitung. Was in der Spielwelt sichtbar ist, hat die Verwaltung erst nach einer Meldung in ihrer Aufgabenliste. Die Simulation kann auch eine Überbelegung darstellen. Reguläre Zutrittsversuche berücksichtigen die zusätzlichen Personen.

| Testfall | Bereich | Wie das Team davon erfährt | Ende nach |
|---|---|---|---|
| Training ohne Zutritt · `intruder` | Kraft | Rundgang oder spätere Beschwerde | 60 min |
| Zwei Gäste, ein Scan · `tailgate` | Cardio | Sofortige Meldung | 30 min |
| Über den Nebeneingang · `side_entry` | Kursraum | Nur durch Rundgang | 45 min |
| Trotz Ablehnung im Studio · `refused` | Umkleide | Sofortige Meldung | 25 min |

Ohne Entdeckung bleibt der Fall am Nebeneingang im Verlauf der Spielwelt. Die Verwaltung erhält keine Aufgabe, auf dem Board gibt es keine öffentliche Beschwerde. Die Szene mit zwei Gästen beschreibt einen zusätzlichen Besucher. Der reguläre Eintritt lässt sich davor über einen echten Test-Check-in nachspielen.

## Entscheidungen unter Zeitdruck

Der Katalog enthält 30 Szenen mit je zwei Entscheidungen. Außer den vier zusätzlichen Personen gibt es Rückfragen zu Zutritt und Jugendtarif, Warteschlangen, Beschwerden über Partnerstatus, Tageskarten, Abbuchung und Vertragsruhe, fehlende Vertretung, ausgefallene Geräte, Reinigung, Spindprobleme, überbuchte Kurse, Streit um Geräte, Videoaufnahmen und weitere Situationen. Die Umgebung liefert diese Gesprächsanlässe und simuliert die Rückmeldung der Gäste. Ein Gespräch ändert weder Vertragsdaten noch Partnerstatus, Belege oder Kursbuchungen. Den zugehörigen Geschäftsvorfall über die regulären Funktionen der Verwaltung oder den Prüfstand erstellen und prüfen.

* Die Frist beträgt je nach Szene 15 bis 90 Spielminuten. Zur Halbzeit sinkt bei einem bekannten Fall die Stimmung um zwei Punkte und die spätere Bewertung um einen Stern. Die Pausentaste der Geschäftsuhr hält die Fristen an.
* Die **Teamlast** setzt sich aus bis zu 40 Punkten für die tatsächliche Belegung, sechs je offenem Fall und dem Arbeitsaufwand zusammen. Alle zwei Spielminuten baut sich ein Punkt Arbeitsaufwand ab. Die Anzeige endet bei 100.
* Eine ausführliche Lösung kostet 22 Punkte Arbeitsaufwand und bringt bis zu fünf Sterne. Eine schnelle Lösung kostet fünf Punkte und bringt bis zu vier Sterne. Bei mindestens 75 Punkten Teamlast erzeugt die ausführliche Lösung eine weitere, negative Bewertung wegen der Wartezeit.
* Ein entdeckter, verpasster Fall kostet weitere vier Stimmungspunkte und eine Serie gelöster Fälle endet. Der **Ruf** verändert sich bei einer Bewertung um die Sternezahl abzüglich drei. Keine Antwort verändert die eingegangene Bewertung. Eine persönliche Antwort verbessert zusätzlich den Ruf um einen Punkt und kostet sieben Punkte Arbeitsaufwand.
* Alle 100 Erfahrungspunkte steigt das Team eine Stufe auf, vom Einstieg bis zum **Lieblingsstudio** auf Stufe fünf. Die Ziele belohnen unter anderem einen erfolgreichen Rundgang, frühe Entscheidungen und eine Serie von fünf gelösten Fällen.

## Automatik und Gemeinschaft

**Vorfälle automatisch erzeugen** ist anfangs eingeschaltet. Je volle Spielstunde von 06:00 bis einschließlich 21:00 Uhr beträgt die voreingestellte Chance 12 %. Tageszeit, Auslastung und bei aktiver Gemeinschaft auch Stimmung und Ruf beeinflussen die Auswahl. Die stündlichen Situationen sind unabhängig von der Anzahl geplanter Check-ins. Bei abgewiesenen Gästen oder hoher Auslastung kann mit derselben Wahrscheinlichkeit zusätzlich eine Beschwerde auftreten, höchstens einmal in 60 Spielminuten. Reguläre Ankünfte können bei aktiver Automatik auch bei einer Vorfallquote von 0 % Gästestimmen erzeugen.

**Soziale Effekte** sind anfangs aus. Aktivieren und unter **Gemeinschaft** die Szene **Training zu zweit** wählen. Die ausführliche Antwort erzeugt eine Verabredung und eine synthetische Probetrainingsanfrage für die Verwaltung. Auch die Vereinsempfehlung kann eine Anfrage erzeugen. Das Vermitteln einer Kursgruppe bringt ein Tandem ohne neue Anfrage. Nach 1.440 Spielminuten melden sich die beiden wieder. Bei mindestens 55 Stimmung und 50 Ruf gibt es Lob, andernfalls eine Absage. Die Verabredung allein bucht keinen zusätzlichen Zutritt.

Beim nächsten Tagesplan können Stimmung, Ruf und aktive Tandems die Besucherzahl um höchstens sechs Ankünfte erhöhen oder senken. Ein Plan mit null Besuchen bleibt leer. Für alle übrigen Profile gilt der Bereich von einem bis 80 Besuchen. Nach Abschalten der sozialen Effekte enden die geplanten Tandemtreffen. Historische Beiträge und bereits erzeugte Anfragen bleiben bestehen. Die optionale Reaktion auf freigegebene Testpost verarbeitet der Simulator separat über die Finanzfunktionen der Verwaltung.

Für wiederholbare Fachtests beide Schalter ausschalten und mit einer frischen Kopie desselben Spielstands arbeiten. Bereits begonnene Fälle behalten ihre Fristen. Die technischen Störungsquoten und das Besuchsprofil der Spieluhr werden separat eingestellt.

## Technische Einbindung

Der Simulator speichert den Zustand unter `life` je Standort. Die Funktionen in `app/sim_life.py` verwenden ausschließlich diesen JSON-Zustand, Spieluhr und Welt. Die Verwaltung verarbeitet die Aufträge `task`, `done` und `lead` über ihren eigenen Prozess. Die lokalen Bewertungen enthalten fiktive Rufnamen und Textbausteine. Es gibt keine öffentliche Veröffentlichung.

Die Oberfläche nutzt `sim.life` über die lokale, angemeldete Laborleitung. Für einen Befehl sind `_site` und eine eindeutige `request_id` aus 12 bis 64 Buchstaben, Ziffern, Minus oder Unterstrich erforderlich. Bei einer verlorenen Antwort dieselbe Kennung und denselben Inhalt erneut senden. Der externe Testkanal unter `/labor/` bietet diese Befehle nicht an.

| Befehl `cmd` | Weitere Felder |
|---|---|
| `settings` | `settings` mit einem oder mehreren der Felder `automatic`, `social` als Wahrheitswert und `rate` als Ganzzahl von 0 bis 100 |
| `spawn` | `kind` aus `life.catalog`, optional `detected` bei den vier zusätzlichen Personen |
| `inspect` | Keine. Entdeckt alle noch unbemerkten Personen am Standort. |
| `resolve` | Fallnummer `id` und `choice` aus den aktuellen Falloptionen |
| `reply` | Bewertungsnummer `id` und `choice` aus `personal` oder `short` |

Die Antwort liefert den aktuellen Stand. `life.booked` zählt registrierte Gäste, `life.unregistered` die zusätzlichen Personen, `life.physical` die Summe. Die negativen Kennungen aus `life.extras` dienen nur der Animation. Gleichzeitig sind bis zu zwölf Fälle und zwölf aktuelle Tandems darstellbar. Das Board zeigt die jüngsten 40 Beiträge. Die Gesamtzahl und der Sternedurchschnitt umfassen alle Bewertungen des Spielstands. Der Schichtverlauf hält die jüngsten 50 Meldungen.

Im Ablaufprotokoll stehen unter anderem `life.spawn`, `life.detect`, `life.resolve`, `life.missed`, `life.review`, `life.reply` und `life.lead`. Die Fallnummer verbindet den Vorfall mit `shift.task` und `shift.done`. Deren `event_id` ist die Aufgabennummer der Verwaltung. Bei `life.review` bezeichnet `id` die Bewertung und `event_id` den auslösenden Fall, bei spontanen Ankunftsreaktionen null.

## Fachtests

Unter Linux im Paketordner ausführen.

```sh
sh linux-python.sh -B -m unittest discover -s tests -p 'test_life*.py' -v
```

14 Tests des Spielmoduls liefen unter Linux mit Python 3.12.16 und der enthaltenen Laufzeit 3.13.5 erfolgreich. Die Tests probieren beide Entscheidungen aller 30 Szenen aus. Ein synthetischer Jahreslauf ab 1. Januar 2026 erzeugte bei 100 % Wahrscheinlichkeit und aktiven sozialen Effekten 5.840 stündliche Ereignisse und erreichte alle 30 Typen. Bei beiden Berliner Zeitumstellungen 2026 ergaben 2.880 Einzelschritte mit wiederholtem Neuladen und ein Sprung über die gleiche Zahl verstrichener Minuten identische Zustände, Protokolldaten und Aufträge. Diese Modulprüfungen decken weder native Windows-Bedienung noch Freigaben realer Partner ab.

Eine zusätzliche Linux-Probe gegen die drei lokalen Prozesse verwendete einen temporären Spielstand. Die Servicerolle konnte den Rundgang nicht starten. In Nord blieben eine doppelte Anfrage und ein Wechsel nach Sued ohne zusätzliche Aufgaben. Die aktive Lösung schloss die passende Verwaltungsaufgabe. Eine Empfehlung erschien als Probetrainingsanfrage und der Zähler blieb nach einem Neustart erhalten.
