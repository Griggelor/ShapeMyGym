# Kurzlauf und konkurrierende Diagnosen

QS-08 und QS-14 aus dem [Backlog](BACKLOG.md) benötigen eigene Windows-Ergebnisse. Die folgenden lokalen Versuche verwenden synthetische Daten. Sie erteilen keine Dauerfreigabe.

## Wiederholen

Im Projektordner mit Python 3.12 und 3.13 unter Linux und Windows ausführen. Für die portable Linux-Ausgabe ersetzt `sh linux-python.sh` den Befehl `python`. Die erste Zeile je dreimal als frischen Prozess starten. Fehler einzeln festhalten.

~~~sh
python -B -m unittest -v tests.test_diagnose355 tests.test_diagnostics.Diagnostics.test_parallel_requests_do_not_mix tests.test_diagnostics.Diagnostics.test_parallel_imports_keep_individual_line_numbers
python -B scripts/kurzlauf351.py
python -B -m unittest -v tests.test_diagnose355 tests.test_diagnostics tests.test_dauerprobe329 tests.test_dauerstand344
~~~

## QS-14 · Aufträge eindeutig zuordnen

Fünf Schreiber warten vor der gleichzeitigen Freigabe aufeinander. Jede geöffnete Transaktion wird zusätzlich um 130 ms verzögert. Die Diagnose muss alle fünf Einträge enthalten. Neben der lokalen Warteschlange prüft eine zweite SQLite-Verbindung eine exklusive Dateisperre. Die andere Datei bleibt nutzbar. Die belegte Datei meldet den Ausfall und lässt sich nach Freigabe erneut öffnen. Die Warteschlange muss leer sein. Die Fristen von 1,5 s für den Warteplatz und 250 ms für SQLite bleiben erhalten.

Die beiden HTTP-Proben schicken jeweils zwölf Aufträge über fünf Arbeitsthreads an die lokale Verwaltung. Die erste vergleicht zwei verschiedene Vorgangsarten. Die zweite weist jeder fehlerhaften Importvorschau in Nord und Sued eine eigene CSV-Zeilennummer zu. Sie prüft Antwort und Support-ID sowie die vollständige Folge von Beginn, Rücknahme und Fehler. Eine Verwechslung zweier gleichartiger Vorgänge fällt so ebenfalls auf.

## QS-08 · Einen Fehler vor der ersten Stichprobe eingrenzen

Im [Windows-Lauf mit Python 3.12](https://github.com/Griggelor/ShapeMyGym/actions/runs/53131175205/job/164527806824) endete die Einrichtung vor der ersten Messung. Null Fehler in den Stichproben sagen hier nichts über die Einrichtung aus. Die damalige Ursache bleibt offen.

Das Kurzskript beobachtet jetzt `info`, `setup` und je Standort `remote.report` sowie `remote.ack` im tatsächlichen Einrichtungsablauf. Bei einem Fehler zeigt es pro erreichtem Schritt Millisekunden und, soweit eingetroffen, den HTTP-Status. Die Kategorien unterscheiden Zeitablauf (`timeout`), Transport (`transport`), HTTP-Fehler (`http`), Dekodierung (`decode`), Antwortprüfung (`response`), anschließende fachliche Prüfung (`check`) und sonstige Fehler (`other`). Bei einem Fehler der abschließenden Standortprüfung ist die Kennzeichnung dem letzten Aufruf zugeordnet. Es werden keine Antworttexte oder Kennungen übernommen.

Nach beiden Messungen liest der Kurzlauf die Diagnose per HTTP vor der Abmeldung. Für die sechs Studioaufrufe je Messung zeigen `.commit` und `.ok` die seit Beginn der jeweiligen Serveranfrage vergangenen Millisekunden bis zum Erzeugen des Eintrags. Die Zeit ohne Zusatz ist die am Client gemessene HTTP-Dauer. Die drei Werte überlappen sich. Sie isolieren keine reine Schreibzeit. Maxima können aus unterschiedlichen Aufrufen stammen. Eine unvollständige Diagnose lässt die Kurzprüfung scheitern. Die zusätzliche Abfrage liegt außerhalb der beiden Messfenster. Der direkte Dauerlauf und sein Protokoll bleiben unverändert.

Der Prüfer startet fünf Paare mit je zwei frischen Diensten. Die Grenzen bleiben bei fünf Sekunden je HTTP-Verbindung, einer Sekunde Sollabstand und einem verspäteten Schlussmesspunkt ab 2.000 ms seit Beginn. Neben zehn nachträglich gekürzten Protokollen prüft er einen elften Dienst. Nach dem Schreiben der ersten Messung löst der Beobachter bewusst `KeyboardInterrupt` aus. Erwartet werden Exitcode 1, `cancelled`, geordnetes Dienstende und Zurückweisung als Kurz- und Dauerbeleg. Das übt den Abbruchpfad ohne externes Betriebssystemsignal.

## Lokale Ergebnisse vom 1. Januar 2027

Frisch entpackter Arbeitsstand auf Basis von `0ba53dd` mit parallelen Entwicklungsänderungen, Dienstprüfwert `c8dc939196fc1dc923ddeb872165274ca7f89915b9422b287c312c61cc88327b`. Die beiden Serien liefen auf derselben Linux-x64-Maschine gleichzeitig mit weiteren Tests.

| Laufzeit | Erfolgreiche Starts | Messungen | Größter Messabstand | Längster setup-Aufruf | Abgewiesene Teilprotokolle / Abbrüche |
| --- | ---: | ---: | ---: | ---: | ---: |
| 3.12.16 | 10 | 20 | 1.270 ms | 1.747 ms | 10 / 1 |
| 3.13.5 portabel | 10 | 20 | 1.034 ms | 1.197 ms | 10 / 1 |

Unter beiden Systemlaufzeiten bestanden je drei Serien mit je acht Diagnoseprüfungen. Eine gezielt von 4 auf 5 geänderte Diagnosezeile ergab genau einen Testfehler. Die vier Testmodule bestanden zunächst je 40 Prüfungen in 39,36 s und 42,92 s. Nach der Umstellung des Einzeltests auf den instrumentierten Einstieg bestanden die fünf Dauerstandtests erneut in 35,32 s und 32,72 s. Mit der portablen Laufzeit bestanden die fünf Dauerstandtests und die Einrichtungssimulation in 44,02 s. Die unveränderte Kommandozeile der Dauerprobe bleibt separat geprüft. Für die Einrichtung wurden ein Zeitablauf, HTTP 503 und eine fachlich unvollständige Antwort kontrolliert eingespeist.

Die erste portable Messung scheiterte am Import von `asyncio` durch `unittest.mock`. Der Messprozess benötigt diese Abhängigkeit jetzt nicht mehr. Ein weiterer Versuch im laufend bearbeiteten Verzeichnis wurde bei geändertem Dienstprüfwert in der Phase `source` verworfen. Die Vergleichsserien oben liefen deshalb in einer eigenen Kopie. Ein später geänderter Dienst benötigt seine eigene Abnahme.

## Gruppenweise Diagnoseablage ab R8b

Beim [ersten von drei Wiederholungsläufen unter Windows 3.12](https://github.com/Griggelor/ShapeMyGym/actions/runs/53133662694/job/164535582165) fehlte unter R8a nach fünf konkurrierenden Schreibvorgängen mindestens ein BEGIN. Die reguläre Testgruppe war unmittelbar zuvor erfolgreich. Die genaue Verzögerung des Prüfgeräts ist unbekannt. Das Verhalten ließ sich lokal mit der gleichen Fünfergruppe und 450 ms Wartezeit je geöffneter Transaktion nachstellen. Vier von fünf Einträgen blieben erhalten. Der letzte Teilnehmer überschritt die Wartefrist der Einzelzugriffe.

R8b sammelt neu eintreffende Schreibaufträge für dieselbe Diagnosedatei während des Öffnens. Es gibt keine zusätzliche Sammelpause. Mit Beginn der SQL-Übergabe steht die Gruppe fest. Alle Teilnehmer warten auf die Bestätigung der gemeinsamen Transaktion. Bei Fehlschlag erhält keiner Erfolg. Ein vorher abgelaufener Auftrag wird aus der Gruppe entfernt. Die Wartefrist vor Übernahme bleibt bei 1,5 Sekunden, die SQLite-Frist bei 250 ms. Die tatsächliche Laufzeit einer bereits begonnenen Transaktion hängt vom Datenträger ab und kann die gesamte Gruppe aufhalten. Die fachliche Datenbank bleibt getrennt.

Die Gegenprobe mit 450 ms ergab einmal Öffnen und fünf bestätigte Einträge. Die ursprüngliche Probe mit 130 ms läuft unverändert. Zwei neue Tests prüfen die gemeinsame Transaktion einschließlich Rollback und das Ausscheiden vor der Übergabe. Die Plattformserie umfasst jetzt je zehn Prüfungen pro Wiederholung. Zusätzliche unabhängige Versuche unter Linux mit Python 3.12 und 3.13 bestätigten Fehler beim dritten Einfügen und beim Commit ohne Teilzeilen, einen nachfolgenden Schreiber, getrennte Dateien, Fristablauf und ausbleibende vorzeitige Erfolgsmeldungen.
