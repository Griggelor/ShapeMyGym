# Kontrollierter Wechsel mit physischer PostgreSQL-Replikation

Die [Wechselprobe](../scripts/pgwechsel330.py) untersucht einen geplanten Wechsel auf **einem Rechner**. Im temporären Prüflabor laufen höchstens zwei PostgreSQL-Prozesse gleichzeitig. Jeder verwendet ein eigenes Datenverzeichnis und einen eigenen lokalen Unix-Socket. Die Probe belegt bei Erfolg, dass die zweite Datenbank bestätigte Testaufträge aus dem Änderungsprotokoll übernommen hat und die alten Schreibrechte nach dem Wechsel abweist.

## Voraussetzungen

Der [PostgreSQL-Prüfjob](../.github/workflows/extended.yml) führt zuerst die [Auftragsprobe](PGSpeicher330.md) aus. Zum Schluss laufen die portablen Prüfungen mit `python -B -m unittest -v tests.test_pgwechsel330 tests.test_pgwechsel331` und der eigentliche Wechsel mit `python -B scripts/pgwechsel330.py`. Ein erfolgreicher Lauf der portablen Tests allein bestätigt keine Replikation.

Der Job verwendet PostgreSQL ab Version 14 mit den zugehörigen Programmen `pg_basebackup`, `pg_ctl` und `pg_controldata`. Der Ausgangsserver lässt ausschließlich lokale Socket-Verbindungen zu. Sein WAL-Protokoll ist für Replikation eingerichtet. Der Job hält die Prozessnummer, das Datenverzeichnis und den Startzeitpunkt der Quelle in `pgwechsel330.start` fest. Vor dem Abschalten der Quelle gleicht die Probe diese Zuordnung erneut ab.

Die Probe akzeptiert keine Zielpfade oder Verbindungsargumente. Sie legt die neuen Unterverzeichnisse `standby` und `returning` im privaten Verzeichnis `SMG_PG_LAB` an. Ein bereits vorhandenes Ziel führt zum Abbruch. Die Steuerung stoppt die zugehörigen Dienste auch bei Fehlern. Der Job prüft beim Beenden zusätzlich, ob in einem der drei Prüfverzeichnisse noch ein Server läuft. Die temporären Bestände und Serverprotokolle verbleiben beim kurzlebigen Runner.

## Ablauf

1. **Ausgangsbestand sichern.** Die Probe schreibt je einen synthetischen Auftrag in Nord und Sued. `pg_basebackup` erzeugt eine physische Basiskopie mit Wiederherstellungskonfiguration. Die Probe prüft die gemeinsame Systemkennung und vergleicht Quittungen, Generation und Standortstände im lesenden Bereitschaftsbetrieb.
2. **Rückstand erzeugen.** Der Bereitschaftsserver hält die Wiedergabe des Write-Ahead Logs (WAL) kurz an. Die Quelle bestätigt danach je Standort einen weiteren Auftrag. Diese beiden Quittungen fehlen zwangsläufig in der vorherigen Basiskopie.
3. **Aufholung nachweisen.** Die Probe sperrt den Auftragsbestand gegen weitere Änderungen und liest die auf der Quelle dauerhaft geschriebene WAL-Position. Der Bereitschaftsserver muss das WAL bis zu dieser Position empfangen haben, während die Wiedergabe noch zurückliegt. Seine Daten entsprechen zunächst der Basiskopie. Nach Freigabe müssen die Wiedergabeposition und alle vier Quittungen den Zielstand erreichen.
4. **Quelle abschalten.** Der einzige Auftraggeber sendet keine weiteren Änderungen. Die Probe stoppt die Quelle über `pg_ctl`. Sie verlangt, dass Prozessdatei und Socket verschwunden sind, die Statusabfrage keinen laufenden Server meldet und `pg_controldata` einen sauber heruntergefahrenen Bestand ausweist.
5. **Ziel freigeben.** Vor der Hochstufung prüft die Steuerung nochmals Herkunft, Wiederherstellungsrolle, WAL-Position und Daten. Direkt vor `pg_ctl promote` muss die Quelle weiterhin gestoppt sein. Erst nach beendeter Wiederherstellung und erneutem Datenabgleich wechselt die Schreibgeneration von 1 auf 2.
6. **Quittungen wiederholen.** Die frühere Generation muss neue Aufträge und Wiederholungen ablehnen. Die neue Generation erhält für die vier bisherigen Vorgänge exakt die ursprünglichen Quittungen. Je Standort wird anschließend ein neuer Auftrag gespeichert. Erwartet werden drei Quittungen je Standort mit sieben Einheiten in Nord und neun in Sued.

## Rückkehr des früheren Knotens

Die Probe lässt das ursprüngliche Datenverzeichnis `data` abgeschaltet und bewahrt es bis zum Ende des Prüflaufs auf. Der frühere Knoten kehrt im Labor mit einer **neuen lesenden Kopie** im Verzeichnis `returning/data` zurück. Die nun führende Datenbank in `standby/data` ist dafür die Quelle von `pg_basebackup`. Die Verzeichnisnamen beschreiben die Reihenfolge der Einrichtung. Die aktuellen Rollen prüft das Skript direkt in PostgreSQL.

1. Die frische Kopie muss alle sechs bisherigen Quittungen mit den damaligen Revisionen, Summen und Schreibgenerationen enthalten. Die Probe prüft die physische Systemkennung und den WAL-Empfang.
2. Bei angehaltener Wiedergabe reicht die Probe auf der Kopie je Standort einen gültigen Auftrag der Generation 2 ein. Nur die PostgreSQL-Ablehnung mit SQLSTATE `25006` für eine schreibgeschützte Transaktion zählt. Fehler am Standort, eine veraltete Generation oder eine unterbrochene Verbindung brechen die Probe ab.
3. Die neue Primärinstanz muss dieselben Aufträge erstmals annehmen. Die Probe prüft auf der Kopie zunächst den WAL-Empfang bei noch ausstehender Wiedergabe und anschließend die vollständige Aufholung bis zur bestätigten Position.
4. Zum Schluss müssen alle acht Quittungen auf beiden Seiten übereinstimmen. Erwartet werden vier Aufträge je Standort mit neun Einheiten in Nord und zwölf in Sued. Die Steuerung prüft erneut die Rollen, den fortgesetzten Stillstand der alten Datenbank und die unveränderte Kontrolldatei `global/pg_control` des alten Verzeichnisses.

## Was passiert mit dem Kurs?

Die [Kursvergabe](PGKurse331.md) läuft in einem eigenen Schema auf derselben Instanz. Vor der Basiskopie bucht je Standort ein Mitglied den letzten Platz. Während der Wiedergabepause kommt ein weiteres Mitglied auf die Warteliste. Die Kopie muss vor der Übernahme den richtigen Platz und die richtige Reihenfolge zeigen. Die Absage nach der Übernahme lässt genau die wartende Person nachrücken.

Die neu aufgebaute lesende Kopie muss auch den Versuch der zweiten Absage je Standort mit SQLSTATE `25006` abweisen. Nach derselben Absage auf dem aktiven Server und der anschließenden Replikation sind beide Kurse leer. Die Probe erfordert acht Kursquittungen, alle Kontozuordnungen und den passenden Generationswechsel. Die Kurswerte werden separat von den synthetischen Zählern ausgewiesen.

Siehe auch die [gesonderte Probe mit einem abrupten Ende der Quelle](PGAusfall332.md). Sie startet in einem neuen, unabhängigen Labor.

## Ergebnis richtig lesen

| JSON-Feld | Bedeutung |
| --- | --- |
| `rueckstand_bytes` | Positiver Abstand zwischen der erfassten WAL-Position der Quelle und der zuletzt wiedergegebenen Position während der Pause. Darin können auch technische Protokolleinträge enthalten sein. |
| `nachfuehrung_ms` | Lokale Zeit vom Beginn der abschließenden Sperr- und Empfangsprüfung bis zum vollständigen Vergleich der aufgeholten Kopie |
| `stopp_bis_nachpruefung_ms` | Zeit vom Beginn des Quellenstopps bis nach Hochstufung, Rollenwechsel, Quittungsprüfung und neuen Testaufträgen |
| `ursprung_gestoppt`, `altschreiber_gesperrt` | Die Quelle war beim Wechsel nachweislich gestoppt. Am neuen Server wurden die alten Schreibgenerationen abgewiesen. |

Im zusätzlichen Ergebnisobjekt `rueckkehr` sind `nur_lesen` und `aufgeholt` nur bei bestätigtem Schreibschutz und vollständigem Abgleich wahr. `abgelehnte_auftraege` zählt die beiden abgewiesenen Versuche, `quittungen` die acht übernommenen Belege. `rueckstand_bytes` erfasst den Rückstand während der zweiten Wiedergabepause. `dauer_ms` misst den Neuaufbau samt Prüfungen und abschließendem Stopp der lesenden Kopie getrennt vom ersten Wechsel.

Die Werte sind Messungen eines kontrollierten Laborablaufs. Ein unerwarteter Totalausfall, eine Netzwerkpartition, getrennte Strom- und Speicherbereiche, die automatische Wahl einer Primärinstanz, die Rückkehr eines physisch getrennten Rechners unter laufender Last und ein dauerhafter Betrieb mit garantierter Wiederherstellungszeit bleiben [offene Abnahmen](Architektur_Eigenbetrieb.md).
