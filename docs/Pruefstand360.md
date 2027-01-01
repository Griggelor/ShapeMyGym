# Prüfbericht 3.27.0 R8b · 1. Januar 2027

**Ergebnis für den lokalen Testbetrieb.** Die Software bleibt eine private Testausgabe mit synthetischen Daten. Der [Backlog](BACKLOG.md) trennt behobene Befunde, Ausbauten, Abnahmen und Entscheidungen. Eine öffentliche Binärfreigabe steht aus.

[Geprüfter Programmstand](https://github.com/Griggelor/ShapeMyGym/commit/183b7f9e06306caad4add7e8a7c611d2ac7587ad741aae7bb2f7d7d849690d13) · [Fachprüfungen](https://github.com/Griggelor/ShapeMyGym/actions/runs/53134816261) · [Erweiterte Prüfungen](https://github.com/Griggelor/ShapeMyGym/actions/runs/53134816198)

Die Ergebnisse beziehen sich auf den verlinkten Commit, soweit keine andere Revision angegeben ist. Dieser Bericht und die nachgezogenen Karten gehören zu einem späteren Dokumentationsstand. Das Paket enthält den Stand vor der Auswertung.

## Ergebnisse auf GitHub

Im ersten Durchlauf bestanden 23 von 24 Jobs. Alle neun erweiterten Prüfungen und die vier Kombinationen aus Betriebssystem und Python-Version waren erfolgreich. Der separate Windows-Kurzlauf unter Python 3.12 überschritt einmal die Frist. Die [gezielte Wiederholung dieses einen Jobs](https://github.com/Griggelor/ShapeMyGym/actions/runs/53134816261/job/164541977731) am unveränderten Stand bestand. Damit waren 24 von 24 Jobs grün. Der ursprüngliche Fristverstoß bleibt für die Freigabe relevant.

| System und Python | Bestandene Fachtests | Ausgelassen | Fehlgeschlagen | Größte Abschaltzeit der zusätzlichen 50 Starts |
| --- | ---: | ---: | ---: | ---: |
| [Linux 3.12](https://github.com/Griggelor/ShapeMyGym/actions/runs/53134816261/job/164539266082) | 1.819 | 11 | 0 | 214 ms |
| [Linux 3.13](https://github.com/Griggelor/ShapeMyGym/actions/runs/53134816261/job/164539265995) | 1.819 | 11 | 0 | 214 ms |
| [Windows 3.12](https://github.com/Griggelor/ShapeMyGym/actions/runs/53134816261/job/164539265794) | 1.809 | 21 | 0 | 188 ms |
| [Windows 3.13](https://github.com/Griggelor/ShapeMyGym/actions/runs/53134816261/job/164539265859) | 1.809 | 21 | 0 | 189 ms |

Je Laufzeit dieselbe Sammlung von 1.830 Tests. Unter Windows verteilen sich die Tests auf vier Gruppen mit 424, 441, 557 und 408 Fällen. Die Links führen dort zur ersten Gruppe mit den zusätzlichen Serien. Sieben Datenbankfälle laufen separat mit PostgreSQL. Weitere Auslassungen betreffen Betriebssystem, Dateirechte und die nur im Paket verfügbare Laufzeit. Die zusätzlichen Abschaltungen und die Diagnosewiederholungen sind in den Fachtestsummen nicht enthalten. Die Android- und iOS-Jobs prüfen den Bau der App und der jeweiligen Testziele. Ein erfolgreicher Bau belegt keine Bedienprobe auf einem physischen Gerät.

Die Produktseite bestand im [Chrome-Lauf](https://github.com/Griggelor/ShapeMyGym/actions/runs/53134816261/job/164539265479) bei 390, 768 und 1.366 Pixeln einschließlich Tastaturprüfungen. Für UX-09 fehlen weiterhin die Prüfung mit einem Bildschirmleser und die Fokusprüfung in den vier Anwendungsoberflächen.

### Korrekturen auf dem Weg zum Paket

Der [Windows-Lauf mit R8a](https://github.com/Griggelor/ShapeMyGym/actions/runs/53133662694/job/164535582165) bestand die reguläre Fachgruppe, verlor aber bei der anschließenden Wiederholung mindestens einen Diagnoseeintrag. Der [Vergleich](Kurzpruefung358.md) behandelt die Wartezeit und den gemeinsamen Abschluss gleichzeitig anstehender Schreibvorgänge. Im ersten [R8b-Quellcheck](https://github.com/Griggelor/ShapeMyGym/actions/runs/53134666507/job/164538722061) fehlte die aktualisierte Modulübersicht. Der Folgecommit änderte nur dieses generierte Verzeichnis. Die laufende Vorserie wurde durch den neuen GitHub-Lauf abgelöst. Die [Quellprüfung](https://github.com/Griggelor/ShapeMyGym/actions/runs/53134816261/job/164539265739) bestätigt 247 Dateien für die Modulgrenzen und das gleiche Quellmanifest wie das private Paket.

## Betriebsproben

- **Wiederherstellung.** In [R8](https://github.com/Griggelor/ShapeMyGym/actions/runs/53132828229) erwartete der ältere Test für einen verknüpften Reparaturauftrag sofortigen Zugang zum wiederhergestellten Bestand. Die neue [Postfachprüfung](Wiederanlauf356.md) sperrte diesen Zugang korrekt. Das war der einzige Fehler in 29 gezielten Rückspieltests und betraf beide Plattformen und Python-Versionen. R8a prüft erst die Sperre, dann die abgewiesene Entfernung und die fortbestehende Sperre. Erst nach ausdrücklicher Freigabe muss der alte Auftragsverlauf wieder verfügbar sein. Keine Lockerung der Dienstprüfung.
- **Arbeitsbereich.** Zusätzlicher automatisierter Versuch über den Einstieg von `restore.py` mit PA, einer leeren Einrichtung und Testkonten. Zweimal durchgeführt, einmal für jeden Standort. Eine Nachricht mit Foto entfernen, bei der zweiten nur das Foto entfernen und die beiden Nachrichten des jeweils anderen Studios unverändert lassen. Die Zuordnung blieb nach je zwei Neustarts richtig. Der Originalbestand blieb unverändert. Eine unabhängige Quelle für die Entscheidungen und der Archivabgleich fehlen noch.
- **Mitglieder-App.** Zwei [HTTPS-Prozesse](Mitgliederverbund359.md) teilen sich auf einem Rechner den Katalog für aktive Geräte. Die Probe erfasst Buchung, Quittung, Dienstwechsel, Widerruf, Ersatz und einen Neustart. Ausstehend sind das dauerhafte Geräteprofil einschließlich inaktiver Geräte und der Einsatz auf realen Mobilgeräten.
- **Schreibdienst.** Der [PostgreSQL-Lauf](https://github.com/Griggelor/ShapeMyGym/actions/runs/53134816198/job/164539314802) bestand einschließlich `test_two_targets_during_bookings_and_controlled_return`. Zwei Bewerber konkurrierten während Buchungen. Die Prüfung umfasst den Abgleich beider Studios, die Sperre der alten Generation und die kontrollierte Rückkehr. [BET-12](Schreibwechsel357.md) verlangt zusätzlich getrennte Rechner und den Ausfall der Entscheidungsstelle.
- **Paketwechsel.** R7a → R8b → R7a unter Linux. Neun Tabellen je Vergleich, zwei Buchungen und insgesamt 8.980 Cent Testzahlungen blieben über beide Standorte gleich. Rückspiel samt Abgleich dauerte 343 und 219 ms. Beide Paketverzeichnisse blieben unverändert. Die Rückkehr übernimmt keine nachträglichen Buchungen. Die Architekturprobe bestätigte je Studio den letzten Platz, den Konflikt, das Nachrücken und ein unabhängiges Laborsignal sowie konsistente Ansichten nach Neustart.

## Windows-Kurzläufe und parallele Diagnose

[Anleitung und Gegenproben](Kurzpruefung358.md) · Die Serien liefen je in fünf Paaren mit zwanzig Messungen. Die maximale Dauer eines einzelnen Einrichtungsschritts und der Abstand zweier Messungen sind unterschiedliche Größen.

| Serie | Erfolgreiche Starts | Längster Einrichtungsschritt | Größter Messabstand | Verworfene Teilprotokolle / Abbrüche |
| --- | ---: | ---: | ---: | ---: |
| [R8 · 3.12](https://github.com/Griggelor/ShapeMyGym/actions/runs/53132828229/job/164532980466) | 10 | 3.413 ms | 1.187 ms | 10 / 1 |
| [R8 · 3.13](https://github.com/Griggelor/ShapeMyGym/actions/runs/53132828229/job/164532980544) | 10 | 579 ms | 1.075 ms | 10 / 1 |
| [R8a · 3.12](https://github.com/Griggelor/ShapeMyGym/actions/runs/53133662694/job/164535581847) | 10 | 877 ms | 1.531 ms | 10 / 1 |
| [R8a · 3.13](https://github.com/Griggelor/ShapeMyGym/actions/runs/53133662694/job/164535581918) | 10 | 483 ms | 1.000 ms | 10 / 1 |
| [R8b · 3.13](https://github.com/Griggelor/ShapeMyGym/actions/runs/53134816261/job/164539265681) | 10 | 599 ms | 1.047 ms | 10 / 1 |
| [R8b · 3.12 · Wiederholung](https://github.com/Griggelor/ShapeMyGym/actions/runs/53134816261/job/164541977731) | 10 | 907 ms | 1.187 ms | 10 / 1 |

**QS-08 bleibt offen.** Im [ersten 3.12-Lauf von R8b](https://github.com/Griggelor/ShapeMyGym/actions/runs/53134816261/job/164539265725) dauerte die erste Folge 2.827 ms und die zweite 1.344 ms. Zwischen beiden blieb keine Pause. Eine Stichprobe verpasste ihre Frist bei null Fachfehlern und geordnetem Ende. Die Einrichtung war abgeschlossen. Dieser Ausfall unterscheidet sich vom Abbruch vor dem ersten Messpunkt von R7a.

| Erste Folge | Nord | Sued |
| --- | ---: | ---: |
| Serverstatus | 140 ms | 332 ms |
| Wiederholte Meldung | 1.095 ms | 174 ms |
| Fallübersicht | 835 ms | 223 ms |

Die zwei Zustandsprüfungen brauchten 1 und 12 ms. Bei der wiederholten Meldung in Nord lag der Zeitwert bis zum protokollierten Abschluss der Fachtransaktion bei 1.015 ms, bei der Fallübersicht bei 203 ms. Die Verzögerung verteilt sich also auf unterschiedliche Phasen. Der jeweilige Anteil von Speicherzugriff, Prozesswartezeit und HTTP ist noch unbekannt. Die nächste Messung soll die Wartezeit der Diagnosedatei, das Öffnen, den Transaktionsabschluss und die Antwortausgabe einzeln ausweisen. Die Abnahmegrenze bleibt bei 2.000 ms für den Messabstand.

QS-14 erfüllt die technische Abnahme. Die vier verlinkten Plattformläufe führten je drei zusätzliche Serien mit zehn Prüfungen aus. Alle 120 Ausführungen bestanden. Sie enthalten fünf gleichzeitig schreibende Teilnehmer und zwölf Anfragen mit fünf Arbeitsthreads, die Prüfung der individuellen Fehlerzeile pro Support-ID, getrennte Dateien, Rückabwicklung und Fristablauf. Es handelt sich um Wiederholungen derselben zehn Prüffälle.

## Entpacktes Testpaket

Das entpackte ZIP bestand unter Linux x64 mit der integrierten Python-Laufzeit 3.13.5 die vollständige Inhaltsprüfung und den Start mit Anmeldung, Studio, Finanzen, Zutritt, KI und Abmeldung. In den vier Gruppen bestanden 1.821 von 1.830 Fachtests. Sieben Fälle für den separaten PostgreSQL-Job und zwei Windows-Fälle wurden ausgelassen. Nach dem Testlauf bestätigte ein vollständiger erneuter Start auch die unveränderten Paketdateien und das Aufräumen. Das im Vorbau fehlgeschlagene Prüfbeispiel für das Modulverzeichnis bestand im korrigierten ZIP.

Die [Paketprüfung](Paketwechsel352.md) muss während zweier noch offener Antworten abschalten, anschließend die Datenbank exklusiv prüfen und alle Testdaten aufräumen. Das Zeitlimit von acht Sekunden gilt für die Abschaltung. Außerhalb dieser Phase lag die längste Startzeit unter gleichzeitiger lokaler Testlast bei 8.067 ms.

| 50 vollständige Durchläufe je Umgebung | Start | Parallele Abfragen | Abschaltung | Nachprüfung | Aufräumen |
| --- | ---: | ---: | ---: | ---: | ---: |
| Linux x64 · privates ZIP · P95 / Maximum in ms | 7.071 / 8.067 | 1.806 / 2.770 | 963 / 1.107 | 37 / 38 | 23 / 42 |
| [Windows x64 · isolierter Nachbau](https://github.com/Griggelor/ShapeMyGym/actions/runs/53134816198/job/164539314904) · P95 / Maximum in ms | 1.230 / 1.421 | 645 / 1.603 | 187 / 190 | 4 / 4 | 2 / 2 |

Die Ausführungen nutzten unterschiedliche Rechner und Paketmanifeste. Die Tabelle dient der Abnahme je Umgebung. Für QS-02 fehlt die konkrete private Windows-Ausgabe auf dem Zielgerät. Eine unbenutzte Kopie unter Windows 11 x64 entpacken und **67_Paketpruefung.cmd** starten. Erwartet werden `bestanden=true`, `durchlaeufe=50` und das unten angegebene Paketmanifest. Für die spätere Übung eine eigene Kopie verwenden.

### Zuordnung und Wiederholung

| Inhalt | SHA-256 |
| --- | --- |
| ShapeMyGym_3.27.0_R8b_Portabel_x64.zip | `c6e920a2c76ce33243c0996f3cfb66f601c78135e74aead51c991fa3e3d1862d` |
| ShapeMyGym_3.27.0_R8b_Herkunft.json | `536048b26e5f9768130f589a48f222bd639d00ff68095a3921eb89941e93e366` |
| Paketmanifest für 1.054 Dateien | `ef11ade547cbd888247979a1dd7ac595cd538dc09bb906def12dd33ec3e8541c` |
| Normalisiertes Quellmanifest für 1.011 Dateien | `10a9eebd1ffc652b2ee297dcb381e41294cd2f065e0b200fa27fbee8626580a8` |
| Dienststand R8b | `d37d72ef5d9059551fa1e16417ab2979630d6f8f9368aa7b4da0c9f57270b27e` |

Die Herkunftsdatei führt den lokalen Baucommit `6ea842f0744249df170f9f616754b44787aab8d8`. Das Quellmanifest lässt sich im Git-Projekt mit dem oben verlinkten Programmstand abgleichen.

~~~sh
python -B scripts/paketvergleich332.py --quellen --stand 183b7f9e06306caad4add7e8a7c611d2ac7587ad741aae7bb2f7d7d849690d13
~~~

Im entpackten Paket unter Linux die [Herkunft vergleichen](Paketwechsel352.md) und die folgenden Befehle im Paketordner ausführen. Protokolle außerhalb der geprüften Kopie speichern.

~~~sh
sh linux-python.sh -B scripts/check_portable.py --vollstaendig
sh linux-python.sh -B scripts/architekturprobe.py
for g in 1 2 3 4
do
  sh linux-python.sh -B scripts/testgruppe.py "$g" 4 || exit 1
done
sh linux-python.sh -B scripts/paket360.py
~~~

Das Paket enthält 40 Laufzeitdateien und die abgeglichene Offline-APK mit Testsignatur. Es gibt keine Paketunterschrift. Die Prüfsummen allein bestätigen keinen Herausgeber.

## Noch ausstehende Betriebsnachweise

Am 1. Januar 2027 um 12:54:15 Uhr MEZ begann eine [Dauerprobe](Dauerprobe329.md) mit Sicherungen und beiden Standorten in einer separaten Kopie des R8b-Dienstes. Der Abgleich des Modulverzeichnisses änderte den Dienstprüfwert nicht. Frühere Protokolle von R8 oder R8a gelten für einen anderen Dienststand. Der Paketprüfer wies das laufende Protokoll erwartungsgemäß ab. Beim Zwischenabgleich meldete der R8b-Prüfer nach 26 von 8.641 Punkten mit maximal 30.010 ms Abstand für diesen Lauf `INCOMPLETE` und für das ältere R8-Protokoll `INVALID`. Ein vollständiger Nachweis wäre frühestens am 4. Januar um 12:54:15 Uhr MEZ möglich. Fortbestand der Testumgebung und erfolgreicher Abschluss sind offen.

Erst nach Abschluss im R8b-Paket `sh linux-python.sh -B scripts/paket360.py --dauer DATEI` ausführen. Beide Auswerter müssen 8.641 Messungen, mindestens 72 Stunden, höchstens 60 Sekunden Abstand und aktive Sicherungen bestätigen. Für einen geänderten Dienst ist eine eigene Serie nötig. Die Prüfungen für unabhängige Hardware, reale Endgeräte, Wiederanlauf und die weiteren [Freigabegrenzen](BACKLOG.md) bleiben separat erforderlich.
