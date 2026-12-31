# Zwischenstand einer 72-Stunden-Probe

Vom Projektordner aus eine eigene, bereits laufende [Dauerprobe](Dauerprobe329.md) auf demselben Rechner prüfen. Den Dateinamen durch das vorhandene lokale JSONL-Protokoll ersetzen. Der Befehl liest einmal und startet keinen Dienst.

```sh
python3 -B scripts/dauerstand344.py ../dauerprobe329.jsonl
```

| Rückgabe | Status | Bedeutung |
| --- | --- | --- |
| 2 | `INCOMPLETE` | Der bisherige Verlauf passt. Weitere Messungen oder der bestätigte Abschluss fehlen. |
| 1 | `STALE` | Der letzte bestätigte Messzeitpunkt ist zu alt oder liegt zu weit in der Zukunft. Prüfplatz und Uhr prüfen. |
| 1 | `INVALID` | Datei, Quellstand oder Messfolge ist unbrauchbar. Auch ein erfolgreicher Kurzlauf fällt hierunter. |
| 0 | `VERIFIED` | Der [bestehende Prüfer](../scripts/dauernachweis330.py) hat 8.641 Messungen und den geordneten Abschluss eines einzigen 72-Stunden-Protokolls bestätigt. |

`samples` zählt geprüfte Messungen, `expectedSamples` das Soll. `elapsedMs` und `maxGapMs` zeigen die gemessene Zeit und die längste Messlücke in Millisekunden. Eine noch offene JSON-Zeile am Ende wird zurückgestellt. Selbst die letzte Messung allein genügt nicht. Der Abschluss muss vollständig mit Zeilenumbruch vorliegen und darf nicht nach der Prüfuhr liegen. Die Regeln des [Auswerters](Dauerprobe329.md) gelten auch hier. Nur bei bestätigtem Abschluss gilt `continuous72h=true`. Dann zeigt `backups`, ob die Sicherungsfunktion eingeschaltet war.

Die Zwischenprüfung vergleicht Startzeit plus gemessene Dauer mit der aktuellen Uhr. Sie toleriert vier Intervalle Rückstand (120 Sekunden einschließlich Einrichtung) und ein Intervall Vorlauf (30 Sekunden). Vor der ersten Messung zählt die Startzeit. Der Zwischenstand bestätigt weder die aktuelle Erreichbarkeit noch ein Weiterlaufen des Prozesses. Bei Änderungen während des Lesens ist ein erneuter Versuch vorgesehen. Ist der Stand weiterhin unklar, später erneut prüfen.

Ein geprüftes Protokoll belegt die innere Konsistenz der Datei. Für die Abnahme bleiben der dokumentierte Prüfplatz und der tatsächliche Verlauf erforderlich. Laufkennung, Dateipfad, Quellprüfwert und Zeileninhalte erscheinen nicht in der Ausgabe.

`python3 -B -m unittest -v tests.test_dauerstand344` prüft synthetische Verläufe und einen echten lokalen Kurzlauf von einer Sekunde. Diese Tests erzeugen keinen 72-Stunden-Nachweis.
