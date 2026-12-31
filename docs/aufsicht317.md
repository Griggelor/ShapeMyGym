# ShapeMyGym 3.17 · Lokale Prozessaufsicht

**Bei einem Ausfall in Nord soll der Testeingang in Sued weiterarbeiten.** Im beaufsichtigten Verbund startet ShapeMyGym den betroffenen Prozess einzeln neu. Ein offener Fall behält seinen Bearbeitungsstand. Die Studioleitung prüft die tatsächliche Funktion am Standort, bevor sie eine Störung abschließt.

## Start und Kontrolle

1. Im neu entpackten Testpaket **43_Betrieb.cmd** oder unter Linux x64 **sh Leitstelle.sh** starten. Das private Profil liegt standardmäßig unter `daten/Betrieb317`. Ausschließlich erfundene Testdaten verwenden.
2. Unter **Serverstatus** die vier Dienste prüfen. Der Manager, der Alarmempfänger und die beiden Standortdienste laufen in eigenen Prozessen. Die ersten Signale können einige Sekunden dauern. Zusätzlich die Sicherung und den letzten Kontakt des jeweiligen Lesers prüfen.
3. Nach einem Neustart eine alte Browseransicht schließen und mit dem zum Betrieb gehörenden Starter erneut öffnen. **43a_Verwaltung.cmd** und **43b_Alarm.cmd** öffnen die aktuelle Anmeldung und den Empfänger. **43c_Team.cmd** öffnet den ersten Teamplatz. **43d_Leser_Nord.cmd** und **43e_Leser_Sued.cmd** öffnen die jeweiligen Leser. Unter Linux etwa `sh Leitstelle.sh --reader Nord` verwenden. Bei abweichendem Ordner überall dasselbe `--root` angeben.
4. Eine neue Anmeldung ist nach einem Managerneustart erforderlich. Bei einem unterbrochenen Zutritt zuerst den letzten Vorgang und den Türkontakt unter **Zutritt** prüfen. Eine ungeklärte Genehmigung kann weiterhin den nächsten Versuch sperren. Keine Rechnung oder Zahlung aufgrund einer ausgebliebenen Browserantwort wiederholen.
5. Mit **Strg+C** das Hauptfenster geordnet beenden. Im älteren Verbund mit Starter 38 gelten weiter die [Regeln aus 3.16](verbund316.md). Eine zusätzliche Prozessaufsicht durch systemd für dieselben Kinder ist in diesem Aufbau nicht vorgesehen.

## Meldungen einordnen

| Zustand | Wirkung und nächste Prüfung |
|---|---|
| Läuft | Das letzte lokale Lebenszeichen der Dienstschleife liegt vor. Beim Manager bestätigt dies eine Antwort von `/health/live`. Die fachliche Betriebsbereitschaft, die Türstellung und die tatsächliche Zustellung separat prüfen. |
| Prüfung | Beim Start fehlt das erste Signal oder ein Dienst wartet auf eine Verbindung zum Manager. Ein vorübergehender Verbindungsverlust allein lässt den Leser und den Empfänger weiterlaufen. |
| Neustart | Die Aufsicht hat einen Abbruch oder ausbleibende Lebenszeichen festgestellt. Sie wartet vor den nächsten Versuchen eine, zwei und vier Sekunden und ersetzt ausschließlich den betroffenen eigenen Prozess. |
| Gesperrt | Drei neue Startversuche innerhalb der letzten fünf Minuten sind bereits erfolgt oder ein Startfehler mit Rückgabewert 2 verlangt eine manuelle Prüfung. Bis zur Prüfung bleibt der betroffene Dienst gestoppt. Erst Ordnerrechte, Datenbestand, Zertifikate, freie lokale Ports und Speicherplatz prüfen, dann den gesamten Verbund geordnet neu starten. |
| Aufsichtsstatus fehlt oder ist veraltet | Aktuellen Stand im Startfenster und auf der separaten Kontrollstelle prüfen. Ein früherer grüner Zustand bestätigt keine gegenwärtige Erreichbarkeit. |

Die Dienste melden sich etwa einmal pro Sekunde über private Leitungen ihrer Elterninstanz. Nach einem erfolgreichen Start gelten zwölf Sekunden ohne Lebenszeichen als Stillstand. Vor dem ersten Signal eines Ersatzprozesses sind bis zu 45 Sekunden vorgesehen. Ein unansprechbarer Prozess erhält zunächst eine Anforderung zum Beenden. Reagiert er nach einer weiteren Sekunde weiterhin nicht, beendet die Aufsicht genau dieses eigene Kind über seinen Prozesshandle. Erst danach kann ein Ersatzprozess starten. Betriebssystemlast und Bereinigung können die Zeiten verlängern.

Die Empfängerprüfung berücksichtigt zusätzlich das Lebenszeichen des internen Prüflaufs. Beim Leser wird die lokale Schleife überwacht, ein fehlender Kontakt zur Verwaltung zusätzlich als Verbindungsproblem gemeldet. Die fachlichen Fehlermeldungen für ausbleibende [Lesersignale](standort316.md) und den [Alarmempfänger](alarm316.md) bleiben aktiv. Eine Gerätefreigabe, Fallübernahme, Empfangsquittung, Zahlungsbestätigung oder erneute Türöffnung entsteht durch die Aufsicht nicht.

## Grenzen

- Der Bericht `aufsicht317.json` im privaten Profil enthält einen Zeitstempel sowie Dienstnamen, Zustände, feste Begründungen, Zähler und Wartezeiten. Der Bericht wird bei Änderungen und nach etwa drei Sekunden atomar ersetzt. Ab zwölf Sekunden Alter gilt er als veraltet. Unbekannte Felder und Werte werden verworfen. Der Bericht dient der Anzeige. Die Aufsicht entnimmt ihm keine Befehle oder Prozesskennungen.
- Bei Verlust des Hauptprozesses endet die Steuerleitung für alle vier Kinder. Noch ansprechbare Kinder beenden sich und geben ihre Sperren frei. Gleichzeitig eingefrorene Prozesse, ein vollständiger Rechnerausfall oder ein gestopptes Betriebssystem benötigen eine unabhängige Kontrolle. Die separate Kontrollstelle und laufende Browserfenster sind eigene Programme.
- Nach dem Verlust einer Datenbank wird kein leerer Ersatzbestand als automatische Reparatur gestartet. Ein erneuter Start des Managers erwartet die bisherige Profilkennung. Den [Wiederherstellungsversuch](rueckspiel317.md) in einem isolierten Ordner überprüfen. Die Entscheidung über einen Wechsel des aktiven Bestands bleibt bei der Studioleitung.
- Betroffen sind die vier lokalen Testprozesse. Der Starter allein gewährleistet keinen automatischen Systemstart, keine externe Hilfeleistung und keine Verfügbarkeit rund um die Uhr.

## Ausfallprobe

Die [Prüfung](../scripts/aufsichtprobe317.py) nutzt einen eigenen Wegwerfbestand, eine neue Testidentität, private Profile und freie lokale Ports. Sie beendet den Testleser in Nord, den eigenen Alarmempfänger und den eigenen Manager nacheinander. Mit `--haenger` wird der Testempfänger unter Linux über SIGSTOP eingefroren. Für die Vollprobe werden eine verfügbare Sicherungsbibliothek und Testzertifikate benötigt. Die [sieben Fachtests](../tests/test_aufsicht317.py) prüfen zusätzlich die Wiederanlaufgrenze, frühere Statusberichte, Verbindungsfehler sowie den Verlust des übergeordneten Prozesses.

~~~sh
sh linux-python.sh -B scripts/aufsichtprobe317.py
sh linux-python.sh -B scripts/aufsichtprobe317.py --haenger
sh linux-python.sh -B -m unittest -v tests.test_aufsicht317
~~~

~~~bat
runtime\python.exe -X utf8 -B scripts\aufsichtprobe317.py
runtime\python.exe -X utf8 -B -m unittest -v tests.test_aufsicht317
~~~

Die Tabelle zeigt einzelne Linux-x64-Läufe bis zur erneuten Meldung aller vier Dienste. Die Zeiten umfassen Erkennung, gegebenenfalls das Beenden, die Wartezeit und die erneute Anmeldung der lokalen Dienste. Die Prüfung persönlicher Anmeldungen folgt gesondert.

| Laufzeit und Versuchsart | Leser Nord | Alarmempfänger | Manager |
|---|---:|---:|---:|
| Paket-Python, Prozessabbruch | 4,58 s | 6,28 s | 9,10 s |
| Paket-Python, Empfänger eingefroren | 3,01 s | 19,57 s | 6,28 s |
| System-Python, Prozessabbruch | 2,01 s | 4,04 s | 5,02 s |
| System-Python, Empfänger eingefroren | 2,78 s | 15,91 s | 5,84 s |

In allen vier Durchgängen behielt Sued seinen Leserprozess. Der Originalfall in Nord blieb genau einmal offen, der Alarm blieb unquittiert. Der Manager wies die alten Verwaltungs- und Teamsitzungen ab. Beide Neuanmeldungen gelangen. Die sieben Fachtests bestanden mit beiden Linux-Laufzeiten. Die native Abnahme unter Windows 11, ein Rechnerneustart und ein echter Standortausfall bleiben offen.
