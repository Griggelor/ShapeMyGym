# Kontrollierter Wechsel mit physischer PostgreSQL-Replikation

Die [Wechselprobe](../scripts/pgwechsel330.py) untersucht einen geplanten Wechsel auf **einem Rechner**. Sie verwendet zwei getrennte PostgreSQL-Prozesse mit eigener Datenablage und eigenen lokalen Unix-Sockets. Beide liegen im selben temporären Prüflabor. Die Probe belegt bei Erfolg, dass die zweite Datenbank bestätigte Testaufträge aus dem Änderungsprotokoll übernommen hat und die alten Schreibrechte nach dem Wechsel abweist.

## Voraussetzungen

Der [PostgreSQL-Prüfjob](../.github/workflows/extended.yml) führt zuerst die [Auftragsprobe](PGSpeicher330.md) aus. Zum Schluss laufen die portablen Prüfungen mit `python -B -m unittest -v tests.test_pgwechsel330` und der eigentliche Wechsel mit `python -B scripts/pgwechsel330.py`. Ein erfolgreicher Lauf der portablen Tests allein bestätigt keine Replikation.

Der Job verwendet PostgreSQL ab Version 14 mit den zugehörigen Programmen `pg_basebackup`, `pg_ctl` und `pg_controldata`. Der Ausgangsserver lässt ausschließlich lokale Socket-Verbindungen zu. Sein WAL-Protokoll ist für Replikation eingerichtet. Der Job hält die Prozessnummer, das Datenverzeichnis und den Startzeitpunkt der Quelle in `pgwechsel330.start` fest. Vor dem Abschalten der Quelle gleicht die Probe diese Zuordnung erneut ab.

Die Probe akzeptiert keine Zielpfade oder Verbindungsargumente. Sie legt ein neues Unterverzeichnis `standby` im privaten Verzeichnis `SMG_PG_LAB` an. Ein bereits vorhandenes Ziel führt zum Abbruch. Die Steuerung stoppt die zugehörigen Dienste auch bei Fehlern. Der Job prüft beim Beenden zusätzlich, ob in einem der beiden Prüfverzeichnisse noch ein Server läuft. Die temporären Bestände und Serverprotokolle verbleiben beim kurzlebigen Runner.

## Ablauf

1. **Ausgangsbestand sichern.** Die Probe schreibt je einen synthetischen Auftrag in Nord und Sued. `pg_basebackup` erzeugt eine physische Basiskopie mit Wiederherstellungskonfiguration. Die Probe prüft die gemeinsame Systemkennung und vergleicht Quittungen, Generation und Standortstände im lesenden Bereitschaftsbetrieb.
2. **Rückstand erzeugen.** Der Bereitschaftsserver hält die Wiedergabe des Write-Ahead Logs (WAL) kurz an. Die Quelle bestätigt danach je Standort einen weiteren Auftrag. Diese beiden Quittungen fehlen zwangsläufig in der vorherigen Basiskopie.
3. **Aufholung nachweisen.** Die Probe sperrt den Auftragsbestand gegen weitere Änderungen und liest die auf der Quelle dauerhaft geschriebene WAL-Position. Der Bereitschaftsserver muss das WAL bis zu dieser Position empfangen haben, während die Wiedergabe noch zurückliegt. Seine Daten entsprechen zunächst der Basiskopie. Nach Freigabe müssen die Wiedergabeposition und alle vier Quittungen den Zielstand erreichen.
4. **Quelle abschalten.** Der einzige Auftraggeber sendet keine weiteren Änderungen. Die Probe stoppt die Quelle über `pg_ctl`. Sie verlangt, dass Prozessdatei und Socket verschwunden sind, die Statusabfrage keinen laufenden Server meldet und `pg_controldata` einen sauber heruntergefahrenen Bestand ausweist.
5. **Ziel freigeben.** Vor der Hochstufung prüft die Steuerung nochmals Herkunft, Wiederherstellungsrolle, WAL-Position und Daten. Direkt vor `pg_ctl promote` muss die Quelle weiterhin gestoppt sein. Erst nach beendeter Wiederherstellung und erneutem Datenabgleich wechselt die Schreibgeneration von 1 auf 2.
6. **Quittungen wiederholen.** Die frühere Generation muss neue Aufträge und Wiederholungen ablehnen. Die neue Generation erhält für die vier bisherigen Vorgänge exakt die ursprünglichen Quittungen. Je Standort wird anschließend ein neuer Auftrag gespeichert. Erwartet werden drei Quittungen je Standort mit sieben Einheiten in Nord und neun in Sued.

## Ergebnis richtig lesen

| JSON-Feld | Bedeutung |
| --- | --- |
| `rueckstand_bytes` | Positiver Abstand zwischen der erfassten WAL-Position der Quelle und der zuletzt wiedergegebenen Position während der Pause. Darin können auch technische Protokolleinträge enthalten sein. |
| `nachfuehrung_ms` | Lokale Zeit vom Beginn der abschließenden Sperr- und Empfangsprüfung bis zum vollständigen Vergleich der aufgeholten Kopie |
| `stopp_bis_nachpruefung_ms` | Zeit vom Beginn des Quellenstopps bis nach Hochstufung, Rollenwechsel, Quittungsprüfung und neuen Testaufträgen |
| `ursprung_gestoppt`, `altschreiber_gesperrt` | Die Quelle war beim Wechsel nachweislich gestoppt. Am neuen Server wurden die alten Schreibgenerationen abgewiesen. |

Die Werte sind Messungen eines kontrollierten Laborablaufs. Ein unerwarteter Totalausfall, eine Netzwerkpartition, getrennte Strom- und Speicherbereiche, die automatische Wahl einer Primärinstanz, die Wiederaufnahme des alten Servers und ein dauerhafter Betrieb mit garantierter Wiederherstellungszeit bleiben [offene Abnahmen](Architektur_Eigenbetrieb.md).
