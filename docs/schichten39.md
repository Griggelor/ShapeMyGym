# Schichtstudio · Entscheidungen nachspielen und vergleichen

Unter **Missionen → Schichtserien** einen der [drei Zeitpläne](schichten38.md) wählen und bei angehaltener Spieluhr oben **Schichtstudio** öffnen. Das Studio rechnet die gewählte Schicht in einer eigenen temporären Testwelt. Die normale Schicht und der [Spielmodus](spielmodus.md) bleiben erhalten.

## Erste Probe

1. Starte Simulator und Manager wie gewohnt. In Nord **Der erste Ansturm** wählen, im Schichtstudio Startwert **42**, **Vor Ort** und **Persönlich kümmern** einstellen. **Probe starten** berechnet die gesamte Schicht. Das dauert einige Sekunden.
2. **Abspielen** wechselt durch die Zeitpunkte. Über die Pfeile, eine Minutenmarke oder den Titel einer Entscheidung direkt springen. Orange markiert Vorfälle, Grün die ausgewählte Minute. Auf der Karte werden die Gäste, Warteschlangen, offenen Meldungen und Geräte zum gewählten Zeitpunkt dargestellt. Der Ausschnitt der Spielwelt ist interaktiv. Mit dem Mausrad oder den Tasten + und − lässt sich die Darstellung vergrößern oder verkleinern.
3. In Minute 8 fällt ein Laufband aus. Schau bei Minute 11 nach der Post und bei Minute 30 nach der Hantelbank. Die Karte zeigt jeweils den Stand unmittelbar **vor** den Eingriffen der gewählten Minute. Darunter stehen die folgenden Aktionen. Der nächste Zeitpunkt zeigt deren Wirkung.
4. Bei **Laufband ausgefallen** zum Beispiel **Offen lassen** wählen oder die Reaktionszeit auf die Spielminute **25** verschieben. Danach **Variante durchspielen**. Die Schichtbilanz zeigt den neuen Endstand und Differenzen zum vorherigen Lauf. **Alle Messwerte und Vergleich** öffnet die vollständige Tabelle.
5. **Probe speichern** erzeugt eine kleine JSON-Datei mit den Eingaben und Sollwerten des zuletzt berechneten Laufs. Über **Erneut prüfen** sofort kontrollieren oder das Fenster schließen und im Schichtstudio über **Datei nachspielen** erneut öffnen. Die Datei gehört zum gewählten Standort. Bei abweichenden Werten zuerst die Unterschiede prüfen, bevor eine neue Referenz gespeichert wird.

Das Schichtstudio arbeitet immer mit der in diesem Paket enthaltenen Managementversion in einer eigenen Laborinstanz. Die im Kopf der Spielwelt angezeigte Managerverbindung gehört zum regulären Spielstand. Für den Vergleich mit einer zweiten Installation dient das unten beschriebene Prüfprogramm. Der geöffnete Manager bleibt bei allen Varianten in seiner bisherigen Welt.

## Drei Aufgaben zum Ausprobieren

| Plan | Versuchsaufbau | Beobachtung |
|---|---|---|
| Der erste Ansturm | Bei der Hantelbank die schnelle Reaktion wählen, das Laufband offen lassen. | Wartezeit, verpasste Fälle, Stimmung und Ruf prüfen. Eine Entscheidung im Spiel erteilt keine technische Freigabe. |
| Der zweite Gast | Ferndienst mit Videosignal wählen. Erst kurz vor der Frist auf die zusätzliche Person reagieren. | Meldungen, tatsächlich Anwesende und bestätigte Eintritte vergleichen. Das Videosignal ist simuliert. Personen werden weder erkannt noch automatisch belastet. |
| Kurschaos | Zuerst alles offen lassen. Im zweiten Lauf auf die Gruppe eingehen und der Beschwerde in der Umkleide nachgehen. | Bewertung, vollständige Pläne, Training und Post nach 150 Minuten vergleichen. Soziale Effekte sind im Profil eingeschaltet. |

## Reproduzierbare Startvorgaben

Die Probe beginnt mit den synthetischen Testbeständen des Pakets am 1. Dezember 2026 um 09:00 Uhr Berliner Zeit. Der gewählte Startwert von 1 bis 999999 bestimmt die Besuchergruppen. Das festgelegte Testprofil verwendet Spielstartwert 42, planmäßige Gruppen, soziale Effekte, Bewertungstafel, Belegungszähler und Geräteübertragung. Zusätzliche automatische Besuche, technische Zufallsfehler, automatische Kundenpost und der SEPA-Musterfall sind ausgeschaltet. Die ausgewählten Serientermine bleiben aktiv. Bei Ferndienst wird die Video-Gegenstelle mit normaler Antwort verwendet.

Festgehalten werden alle im Schichtstudio wählbaren Entscheidungen und die genaue Minute pro Vorfall. Bei gleichem Zeitpunkt gilt die Reihenfolge im Plan. Ein verborgener Vorfall wird vor der gewünschten Maßnahme durch den regulären Rundgang beziehungsweise eine Meldung sichtbar gemacht. Eine ausbleibende Antwort steht ausdrücklich im Plan. Das Studio zeichnet Zustände zu geplanten Ereignissen, zum Ende des Gruppeneinlasses, bei Eingriffen, zur halben und vollen Stunde sowie am Abschluss auf. Die Bewegung zwischen zwei Zeitpunkten interpoliert die Darstellung.

**Grenze des Formats.** Der gesicherte Ausgangspunkt ist eine feste Testkonfiguration samt Prüfwert. Das Schichtstudio enthält keine frei gewählte Nutzerdatenbank. Freie Spielstände, nachträglich eingetragene Verwaltungsentscheidungen, manuelle Gerätefreigaben oder weitere Aktionen anderer Sitzungen sind dem regulären Labor und der [gemeinsamen Sicherung](sicherung.md) vorbehalten. Der bisherige **Protokoll**-Export `studio.series/1` bleibt ein Verlaufsbericht.

## Vergleich mit einer anderen Managergeneration

Im entpackten Hauptordner starten. Beispiel unter Linux mit der enthaltenen Laufzeit

```sh
sh linux-python.sh -B scripts/schichtprobe39.py --export Ansturm.json
sh linux-python.sh -B scripts/schichtprobe39.py Ansturm.json --manager "../Vorversion/ShapeMyGym"
sh linux-python.sh -B scripts/schichtprobe39.py --plan gate --standort Sued --ferndienst --seed 42
```

Unter Windows in PowerShell

```powershell
.\runtime\python.exe -X utf8 -B scripts\schichtprobe39.py --export Ansturm.json
.\runtime\python.exe -X utf8 -B scripts\schichtprobe39.py Ansturm.json --manager "..\Vorversion\ShapeMyGym"
```

- Als Datei lässt sich auch die im Browser gespeicherte Probe verwenden. Eine Datei bestimmt sämtliche Startwerte selbst. Ohne Datei stehen die Pläne `rush`, `gate`, `club` und die Option `--abwarten` zur Verfügung. Der Standard ist Nord mit Plan `rush`, Wert 42 und Betreuung vor Ort.
- Nur vertrauenswürdige lokale Installationen auswählen. Der ausdrücklich als Kommandozeilenargument angegebene Ordner enthält ausführbaren Programmcode. Der Dateiexport kann diesen Ordner weder setzen noch ändern.
- Ohne `--manager` prüft das Programm zwei separate Starts derselben Managementversion. Für den Generationenvergleich die ältere kompatible Ausgabe unter `--manager` angeben. Sie legt den temporären Testbestand an. Nach dem Schließen werden alle drei Datenbanken in zwei leere Verzeichnisse kopiert. In jedem Verzeichnis werden der aktuelle Simulator und der jeweilige Manager unabhängig über den [Laborvertrag v1](kopplung32.md) gestartet. Die Prüfungen rufen die lokalen HTTP-Schnittstellen auf.
- Das Feld `passed` muss wahr sein und das Programm mit Code 0 enden. `differences` im Hauptobjekt nennt Abweichungen zwischen beiden Läufen. Das jeweilige Labor benennt zusätzlich seine Abweichungen zu den Sollwerten der Datei. `checkedExpected` zeigt, ob eine Datei mit Sollwerten vorlag. Eine Abweichung führt zu Code 1. Fehlerhafte Kommandozeilenparameter können Code 2 auslösen. `--export` erzeugt nur bei bestandener Prüfung eine neue Datei und überschreibt keine bestehende Datei.

## Format, Abgrenzung und Prüfwerte

`sim.rehearsal` ist ein eigener, standortgebundener Aufruf im Simulator für die angemeldete Laborleitung. Als Eingabe dient genau eines der Felder `draft` für einen neuen Plan oder `document` für den vollständigen Dateitext. Die Spieluhr muss pausiert sein. Die Prüfung beginnt nach Abschluss der Transaktion im laufenden Spielstand. Aktionen in der Probe benutzen die regulären Schnittstellen `sim.life`, `sim.play`, `sim.state`, `ops.analysis` und `ops.view`. Kein zusätzlicher Prüfaufruf wurde im Manager eingerichtet.

Eine Datei im Format `studio.replay.1` trägt die Felder `format`, `start`, `choices` und `expected`. Die Obergrenze ist 8 KiB. Zulässig sind der feste Starttag, das Profil `studio327` oder `studio39`, die zwei Standorte, drei bekannte Pläne, der Startwert und die Auswahl der Besetzung. Für jeden Vorfall ist genau ein Eintrag mit Ereigniskennung, absoluter Spielminute seit Beginn und einer der drei Aktionen `care`, `quick` oder `wait` vorgesehen. Die früheste Minute ist die des Vorfalls, die letzte liegt vor der Frist und vor dem Schichtende. Bei `wait` gilt die ursprüngliche Ereignisminute. Unbekannte oder doppelte Felder, ein anderer Standort, fremde Aktionen, Dateipfade und ungültige Zahlen führen zur Ablehnung. Die gespeicherte Datei enthält keine Namen, Vertragsnummern, Inhalte von Nachrichten, Programme oder Startschlüssel.

### Warum haben ältere Dateien ein anderes Profil?

Neue Schichtproben verwenden `studio327`. Beim Wechsel von einer Einzelpause zum Gespräch endet zuerst die Einzelpause. Beide Gäste sehen danach die gemeinsamen Minuten in ihrer Route. Ältere Dateien und ihre Varianten behalten `studio39`. In diesem Profil zählt die vorangegangene Pause des ersten Gastes zum Gespräch und beim zweiten Gast erscheint der gesamte Abschnitt als Ruhepause. Das Labor wählt diesen Ablauf nur beim Start der ersten Serie im frischen Testmodus. Mit dem Ende der Serie endet auch die Sonderbehandlung.

Innerhalb einer Sammlung müssen alle Läufe dasselbe Profil haben. Für einen Vergleich nach den neuen Regeln eine neue Probe mit demselben Plan, Startwert und denselben Entscheidungen anlegen. Beim Beispiel Ansturm Nord bleiben alle 19 Kennzahlen gleich, während sich die Prüfsummen für Ausgangsstand und Zeitverlauf ändern. Beide werden bei jeder Prüfung vollständig verglichen.

### Welche Werte prüft das Labor?

19 Kennzahlen decken Ankünfte, Einlässe, Ablehnungen, Fehler, Fallentscheidungen, Rechtzeitigkeit, verpasste Situationen, Bewertungen, Antworten, Rufänderung, fertige Pläne, Trainingszeit, Wartezeit, eingegangene Mails, Messminuten, Personenminuten, Gerätesperrminuten, Zutrittsmeldungen und offene Vorfälle ab. Die letzten beiden Werte kommen aus der Spielwelt. Die vier Werte für Post, Messdauer, Personensumme und Sperrzeit kommen aus der Verwaltungsanalyse. Trainings- und Wartezeiten zählen bei Abschluss eines Besuchs. Die beiden Prüfsummen vergleichen die startende Spielwelt einschließlich Profil und Gruppen sowie die ausgewählten Zustände, Schritte und Maßnahmen. Sie sind weder eine Echtheitsbestätigung noch ein vollständiger Vergleich aller Datenbankzeilen.

## Kontrollläufe unter Linux x64

Die folgenden Messungen mit Startwert 42 und sofortiger persönlicher Betreuung ergaben für den Manager 0.8.0 und den separat gestarteten Manager 0.7.0 jeweils gleiche Werte und Prüfsummen.

| Wert | Nord · Ansturm | Sued · Zweiter Gast mit Ferndienst |
|---|---:|---:|
| Eintritte | 10 | 5 |
| Rechtzeitige Entscheidungen | 3 | 4 |
| Vollständige Pläne | 9 | 2 |
| Trainingsminuten | 407 | 87 |
| Warteminuten | 106 | 0 |
| Messminuten | 120 | 75 |
| Personenminuten | 751 | 295 |
| Sperrminuten | 112 | 0 |
| Posteingänge | 1 | 0 |
| Zutrittsmeldungen | 0 | 2 |

Die Fachtests stehen in `tests/test_replay39.py`. Die zwölf Browsergruppen unter `--campaign` enthalten auch Maßnahme, Kartenwechsel, Variante, Dateierzeugung, Import und Wiederholung mit unverändertem Spielstand. Die kleine Ansicht wurde im Browserfenster geprüft. Tests mit echter Telefonhardware und ein nativer Windows-Lauf stehen aus.

## Nächster Schritt

Entscheidungen einer regulären Schichtserie als bearbeitbaren Entwurf ins Schichtstudio übernehmen. Dafür müssen die protokollierten Entscheidungen eindeutig zu den geplanten Vorfällen gehören. Bei zusätzlichen Eingriffen oder unvollständiger Aufzeichnung soll die Übernahme erklären, welche Teile fehlen. Den Vergleich mit beliebigen gesicherten Spielwelten anschließend eigenständig mit geschlossenen Testkopien prüfen.
