# ShapeMyGym 3.16 · Alarmempfang im Testverbund

**Empfang bestätigen heißt nur, dass jemand die Meldung gesehen hat.** Die Annahmefrist läuft weiter. Erst **Übernehmen** im [Ferndienst](ferndienst315.md) legt die Zuständigkeit fest. Der Abschluss verlangt zusätzlich ein Prüfergebnis. Die Übung sendet keine Nachricht an Personen, schaltet keine Tür und löst keinen Notruf aus.

Für einen späteren externen Versuch steht der [optionale HTTPS-Testmelder](melder316.md) bereit. Er erfordert einen eigenen Start mit freigegebenem Ziel.

## Kurze Probe mit beiden Studios

1. **38_Testverbund.cmd** oder unter Linux **sh Betrieb.sh** öffnen. Das Konsolenfenster geöffnet lassen. Der Manager und der Empfänger laufen in eigenen Prozessen. **38b_Alarm.cmd** oder **sh Betrieb.sh --again Alarm** öffnet das Alarmfenster bei Bedarf erneut.
2. In Nord als Leitung eine **Testmeldung → Hilfe am Eingang** erstellen. Im Alarmfenster die Fallnummer prüfen und **Empfang bestätigen** drücken. Die Meldung bleibt im Ferndienst offen.
3. Die Frist verstreichen lassen. Die nächste Eskalationsstufe löst ein neues Signal aus und verlangt eine eigene Empfangsquittung. Ohne Ersatzkontakt geht die Meldung direkt an die Leitung. Mit eingerichteter Bereitschaft folgt zuerst der Ersatzkontakt.
4. Eine zweite Meldung in Sued erzeugen. Das Alarmfenster zeigt die beiden Standorte zusammen. Beide Fälle im Ferndienst des jeweiligen Standorts einzeln übernehmen und abschließen.
5. Für einen hörbaren Test **Ton einschalten** drücken. Ein kurzer Prüfton ertönt, sofern der Browser und das Ausgabegerät die Wiedergabe erlauben. Bei ausstehenden Empfangsquittungen wiederholt das offene Fenster den Signalton etwa alle zehn Sekunden. **Ton ausschalten** beendet die Ausgabe.

Der Empfänger ist für die Person am privaten lokalen Testrechner vorgesehen. Wer die private Startadresse besitzt, kann die knappen Meldungen beider Studios lesen und ihren Empfang bestätigen. Die Anzeige enthält Standort, Art, Fallnummer, Bearbeitungsstand und Zeitpunkte. Sie enthält keine Teamnamen, Kontaktdaten oder freien Texte. Zugriff auf den Arbeitsordner und die Startadresse entsprechend einschränken.

## Was bei Ausfall passiert

| Beobachtung | Verhalten |
| --- | --- |
| Manager beendet oder nicht bereit | Der Empfänger prüft selbst ungefähr alle zwei Sekunden den lokalen Bereitschaftsstatus. Nach drei aufeinanderfolgenden Fehlproben erscheint eine eigene Serverstörung. Die erste Fehlprobe ist schon in der Kopfzeile sichtbar. |
| Serverstörung bleibt unquittiert | Nach 20 Sekunden eskaliert sie zur Leitung. Eine Empfangsquittung beendet das Signal. Die Störung bleibt bis zur erfolgreichen Prüfung sichtbar und wechselt dann automatisch zu **Behoben**. |
| Empfänger gestoppt | Bei aktiviertem Alarmweg fehlt im Serverstatus die Verbindungsbestätigung. Nach 15 Sekunden ohne erfolgreichen Kontakt gilt der Testserver als gestört. Offene Übertragungen bleiben gespeichert. |
| Verbindung wieder verfügbar | Der Manager sendet den jeweils letzten Fallstand. Ein inzwischen abgeschlossener Fall erscheint als erledigt. Veraltete Alarmstufen werden nicht nachträglich vorgespielt. |
| Browser geschlossen | Die getrennten Prozesse verarbeiten weiter. Sichtbare und hörbare Signale erfordern ein geöffnetes und funktionsfähiges Fenster. |
| Rechner, Strom oder gemeinsame Festplatte ausgefallen | Beide Prozesse können gleichzeitig ausfallen. Ein unabhängiger Meldeweg auf einem zweiten System und eine erreichbare Bereitschaft bleiben für den Echtbetrieb erforderlich. |

Im Verbund **Strg+C** zu drücken beendet alle Prozesse gemeinsam. Für einen getrennten Versuch unter Linux zwei Terminals im entpackten ShapeMyGym-Ordner verwenden. Zuerst den Manager mit einem eigenen Testordner starten.

~~~sh
sh Server.sh --root "$HOME/ShapeMyGym-Alarmprobe" --alarm --open
~~~

Dann den Empfänger im zweiten Terminal unter demselben Betriebssystemkonto starten.

~~~sh
sh linux-python.sh -B alarm316.py --root "$HOME/ShapeMyGym-Alarmprobe" --open
~~~

Den ersten Prozess mit **Strg+C** beenden, den zweiten weiterlaufen lassen. Nach Erscheinen der Serverstörung den ersten Befehl mit demselben Ordner wiederholen. Die Störung sollte verschwinden. Ohne `--open` läuft der Empfänger ohne Browser. Mit `--open-only` einen laufenden Empfänger wieder öffnen. Mit `--check` den Verbindungsstatus prüfen. Der Standardordner dieser Einzelstarts ist `daten/Server315`, der Testverbund verwendet `daten/Betrieb316`.

## Anzeige am Teamplatz

Der freigegebene TLS-Teamplatz zeigt einen eigenen Hinweis nur für den angemeldeten Standort. Die Anzeige nennt die Anzahl offener Übernahmen und Eskalationen. Bei Verbindungsverlust warnt sie vor einem veralteten Stand. Namen und Fallnummern erscheinen weder im Signaltext noch in der Adresse. **Ton einschalten** aktiviert den optionalen lokalen Prüfton und weitere Signale. Solange eine Übernahme offen ist, ertönt der Ton ungefähr alle 15 Sekunden.

Das Teamfenster fragt über die bestehende Verbindung die freigegebene Fallliste etwa alle fünf Sekunden ab. Es versucht dies auch im Hintergrund und aktualisiert beim Wechsel zurück in den Tab. Die Abfrage kann ebenfalls über einen bereits eingerichteten, freigegebenen Tunnel laufen. Im Standby, bei geschlossenem Fenster, nach Abmeldung oder bei gedrosselten Browsern ist kein zuverlässiges Signal möglich. Die Anzeige quittiert nichts. Eine aktive Übernahme im Ferndienst bleibt erforderlich.

## Speicherung und Nachweis

Der [Versand](../app/alarm316.py) registriert neu angelegte Testfälle bei aktivem `--alarm`. Fall und ausstehender Stand werden gemeinsam in `manager.sqlite3` gespeichert. Nach Übertragungsfehlern folgen Wiederholungen mit einer, zwei und höchstens vier Sekunden Pause. Die Übermittlung über 127.0.0.1 hält keine Schreibtransaktion offen. Der Sender prüft zuerst den Empfänger am selben Anschluss und akzeptiert nur eine zum Versuch passende signierte Speicherbestätigung. Ändert sich ein Fall während der Übertragung, bleibt der neue Stand in der Warteschlange.

Der [Empfänger](../app/alarm316_receiver.py) speichert die Versionen und ihre Empfangsquittungen in `alarm/empfang.sqlite3`. Standort, Fallnummer und Version unterscheiden die Meldungen. Bei verloren gegangener Antwort bleibt eine vorhandene Quittung erhalten. Die Oberfläche zeigt die aktuellen Stände und die letzten zehn Erledigungen. Frühere Versionen verbleiben im lokalen Bestand. Die privaten Dateien `laufend.json` und `alarm/laufend.json` enthalten Zugangsschlüssel und gehören weder in Berichte noch in freigegebene Ordner.

Die [Serversicherung](sicherung315.md) umfasst die beiden Serverdatenbanken. Die separate Empfängerablage ist ausgenommen. Beim Rückspiel werden Versandwarteschlange und Zuordnung zum Alarmweg entfernt. Alte Fälle bleiben für die manuelle Prüfung im Ferndienst sichtbar und lösen auch bei späterer Eskalation keine neue Zustellung aus. Neue Testmeldungen lassen sich im zurückgespielten Profil wieder regulär zustellen.

Die [14 Fachtests](../tests/test_alarm316.py) verwenden Wegwerfbestände. Sie prüfen unter anderem eine verlorene Antwort, neue Versionen während der Übertragung, die getrennte Quittung, einen hängenden Prüflauf, falsche Zugangsmerkmale, einen fehlenden Empfangsbestand und das Rückspiel eines offenen Falls.

~~~sh
sh linux-python.sh -B -m unittest -v tests.test_alarm316
~~~

Unter Linux bestanden alle 14 Tests mit System- und Paket-Python. In einer lokalen Browserprobe wurde der Managerprozess abgebrochen. Nach 6,3 Sekunden war der eigene Störungsfall sichtbar. Eskalation, Entstörung nach Neustart, Abschluss und erneuter Start des Empfängers ohne Dublette wurden beobachtet. Das ist eine Einzelmessung. Native Windows-Tests, ein tatsächlich entfernter Teamplatz und die hörbare Wiedergabe am Zielgerät sind offen.
