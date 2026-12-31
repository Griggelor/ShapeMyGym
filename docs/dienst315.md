# ShapeMyGym Server 3.15 · Erster Betrieb auf einem Rechner

**Der Server startet unabhängig von der Spielwelt.** Der Browser kann geschlossen bleiben. Das Dienstfenster muss laufen. Auf diesem Rechner verwaltet der Dienst Nord und Sued und spricht mit lokalen Testpartnern. Nur erfundene Daten verwenden. Kein Studio ist umgestellt.

## In fünf Minuten ausprobieren

1. Das Komplettpaket in einen neuen, privaten Ordner entpacken. Den bisherigen Bestand unverändert lassen. Unter Windows 11 x64 **35_Server.cmd** öffnen. Unter Linux x64 im ShapeMyGym-Ordner **sh Server.sh** ausführen. Für dieses Profil werden die Starter 08 und 09 nicht gebraucht.
2. Beim ersten Start als Leitung ein neues Kennwort für **admin** festlegen. Mindestens zehn Zeichen verwenden. Nur das eigene Konto hat anfangs Zugriff. Nach dem Anmelden oben den Standort **Studio Nord** prüfen.
3. **Serverstatus** öffnen. Nach dem ersten Prüflauf sollen beide Studios eine Uhrzeit zeigen. Bei aktivierter Sicherung auf die erste geprüfte Kopie warten. Nach dem Einrichten und nach wichtigen Eingaben erneut auf **Jetzt sichern** klicken. Zwischen zwei abgeschlossenen und neu angeforderten Sicherungen mindestens 30 Sekunden warten.
4. Über **Einstellungen** zwei Testkonten für Nord anlegen. Unter **Ferndienst** den Dienstplan einrichten und eine Testmeldung auslösen. Bei einem Wechsel auf **Studio Süd** muss dessen eigene Liste erscheinen. [Ablauf und Fristen](ferndienst315.md)
5. Browser schließen und mit **36_Server_oeffnen.cmd** oder **sh Server.sh --open-only** erneut öffnen. Das Konsolenfenster mit **Strg+C** beenden. Im selben Datenordner lässt sich die Arbeit später mit Schritt 1 fortsetzen. Die Konten bleiben bestehen. Nach jedem Neustart ist eine neue Anmeldung nötig.

Bei unerwarteter Ersteinrichtung abbrechen. Zuerst Startordner, Laufwerk und Profil prüfen. Der Server liest weder die Spielstände noch die bisherigen Demo- und Partnerordner automatisch ein. Die Android-Offline-Demo 3.14.1 hat ihren eigenen Datenbestand.

## Die Anzeigen richtig lesen

| Anzeige | Was geprüft wird | Bei einer Störung |
|---|---|---|
| Dienst | Letzter Prüflauf, laufende Hintergrundaufgaben, Speicherplatz und aktivierte Sicherung | Support-ID bei der Leitung unter Einstellungen in der technischen Diagnose nachsehen |
| Standorte | Letzter erfolgreicher Verarbeitungslauf je Standort, auch vor der Ersteinrichtung | Bei fehlendem Standort Datenbestand und Tagesdatum prüfen. Der Zeitstempel bestätigt keine Verbindung zu Tür oder Leser. |
| Tageslauf | Berliner Kalendertag, neu erstellte Belege und vorbereitete Mahnentwürfe des gewählten Studios | Bei Datum in der Zukunft die Rechneruhr prüfen. Kein automatischer Einzug oder Versand |
| Zahlungen | Offene und unklare Versuche, Zeitpunkt des ältesten offenen Versuchs | In Finanzen den **bestehenden** Auftrag prüfen. Bei unklarer Zuordnung keine weitere Belastung anstoßen. |
| Sicherung | Alter der zuletzt geprüften verschlüsselten Kopie seit dem Start | Bei „Aus“ nur mit entbehrlichen Testdaten arbeiten. Bei ausstehender Kopie Schlüssel, Ziel und Speicherplatz prüfen. |

Der Dienst überprüft alle fünf Sekunden die Fristen im Ferndienst und die Tagesmarken. Der erste Lauf nach Einrichtung oder Ausfall arbeitet fällige Belege nach. Die Tagesmarke entsteht in derselben Datenbanktransaktion wie die Belege. Ein zweiter Lauf am selben Tag überspringt diesen Schritt. Regelbasierte Berichte und der Abgleich bekannter Zahlungskennungen werden etwa minütlich aufgerufen. Pro Durchgang fragt der Dienst bis zu acht offene Aufträge je Standort ab. Nur ein geprüfter Partnerstatus ändert die Zahlung. Bei einem Vorgang ohne bestätigte Zahlungskennung ist die Leitung gefragt. [Standortmessungen und Fehlerfälle](zahlung315.md)

## Betrieb ohne Browser

Der Standardpfad ist `daten/Server315`. Ein Dienst verwaltet genau ein Paar aus `bestand/manager.sqlite3` und `bestand/partner.sqlite3`. Ein zweiter Start desselben Bestands wird abgewiesen. Die Datei `profil.id` bindet das Verzeichnis an den Manager. Bei fehlenden Daten in einem registrierten Profil kommt es zum Startabbruch. Unter Linux braucht der Serverordner die Rechte 0700 und ein eigenes Konto. Unter Windows nur dem vorgesehenen Konto Zugriff auf den Ordner geben.

Das folgende Linux-Beispiel arbeitet mit einem eigenen Testordner, festem lokalen Port und aktivierter Sicherung. Absolute Pfade verwenden.

~~~sh
sh Server.sh --root "$HOME/ShapeMyGym-Versuch/server" --port 18735 --auto-backup --watch
~~~

In einem zweiten Terminal unter demselben Konto prüfen und die lokale Verwaltung öffnen.

~~~sh
sh Server.sh --root "$HOME/ShapeMyGym-Versuch/server" --check
sh Server.sh --root "$HOME/ShapeMyGym-Versuch/server" --open-only
~~~

- **Adresse.** Der Dienst lauscht auf 127.0.0.1. Ein Start ohne Portangabe wählt einen freien Port. Die private Datei `laufend.json` enthält den Startschlüssel. Nicht weitergeben oder im Support hochladen. Der Browser erhält für den erneuten Start eine neue Adresse.
- **Überwachung.** Das optionale `--watch` startet einen unerwartet beendeten Dienst mit wachsendem Abstand neu. Nach mehr als vier Ausfällen binnen fünf Minuten oder bei fehlerhafter Konfiguration stoppt es. Es gibt keinen Neustart nach absichtlichem Beenden. Ein aktives Fenster ersetzt keinen Betriebssystemdienst nach Rechnerneustart.
- **Lokale Prüfpfade.** `GET /health/live` meldet die Erreichbarkeit des Prozesses. `GET /health/ready` meldet HTTP 200 oder 503 für laufende interne Prüfungen. Beide geben nur ein Statuswort als JSON zurück. Eine ausdrücklich deaktivierte Sicherung ist im Testmodus zulässig. Bereitschaft bestätigt weder ein eingerichtetes Leitungskonto noch externe Erreichbarkeit oder eine abgeschlossene Rückspielprobe.
- **Speicher.** Unter 64 MiB freiem Speicher im Datenordner meldet die interne Prüfung eine Störung. Das Archivziel bei getrennten Datenträgern separat überwachen. Die Sicherung läuft standardmäßig alle 900 Sekunden nach der letzten erfolgreichen Kopie. Mit `--interval` sind 60 bis 86400 Sekunden wählbar. Bei ausbleibender Kopie wird der Dienst nach der Intervallzeit plus 60 Sekunden als gestört gemeldet.
- **Verschlüsselung.** Der portable Starter aktiviert sie, wenn die Bibliothek verfügbar ist. `--auto-backup` fordert sie verbindlich an. Der Testschlüssel liegt dann unter `server.key`, die Archive unter `sicherungen`. Beides ist auf demselben Rechner ausfallgefährdet. Schlüssel gesondert schützen, Archive getrennt sichern und eine Aufbewahrungsfrist festlegen. Nach Aktivierung startet der Dienst bei fehlendem Schlüssel nicht stillschweigend ohne Sicherung. [Schlüssel und Rückspiel in einen neuen Ordner](sicherung315.md)

**Hinweisfotos werden ausgelassen.** Die Arbeitsdatenbanken selbst bleiben lesbar. Die Sicherungsgrenze beträgt 64 MiB je Datenbank. Die kurzen Datenbankkopien erfolgen gemeinsam bei ruhender Verarbeitung. Erst danach folgen das Entfernen der Fotos, die Verschlüsselung und die fachliche Prüfung der Kopie. Ein belegter Datenbestand kann die Sicherung verzögern. Ältere Archive werden nicht automatisch gelöscht.

## Vorbereitung für einen Linux-Testhost

Die Datei `deploy/shapemygym.service` ist eine Vorlage für systemd mit automatischem Wiederanlauf. Sie ist im Paket inaktiv. Sie setzt ein separates Konto und eine Gruppe namens `shapemygym`, lesbare Programmdateien unter `/opt/shapemygym`, eine passende Python-Laufzeit und eine verfügbare Sicherungsbibliothek voraus. Das private Arbeitsverzeichnis ist `/var/lib/shapemygym`. Die Vorlage verwendet den festen Port 18735. Sie nutzt die Dienstüberwachung von systemd. Der zusätzliche Schalter `--watch` entfällt hier.

Die Vorlage wurde syntaktisch mit `systemd-analyze verify` geprüft. Ein automatischer Start nach Rechnerneustart und ein Rückwechsel des installierten Dienstes stehen aus. Keine Portfreigabe eingerichtet. Kein Dienst für Teamgeräte außerhalb des Hosts. Für einen späteren Test auf dem Zielhost vor einem Versionswechsel die alte Programmversion behalten, eine Kopie zurückspielen und Datenstand sowie Profil prüfen. Bei Rückkehr das zum jeweiligen Programmstand geprüfte Paar verwenden. Eine Version 3.14.1 kann das neue Serverprofil nicht lesen.

## Abnahme auf Wegwerfdaten

**37_Server_pruefen.cmd** startet unter Windows die Kurzprobe und einen synthetischen Oktober. Unter Linux sind die drei folgenden Aufrufe einzeln möglich. Der dritte Aufruf benötigt 72 echte Stunden auf einem durchgehend laufenden Rechner.

~~~sh
sh linux-python.sh -B scripts/serverprobe315.py
sh linux-python.sh -B scripts/monatsprobe315.py
sh linux-python.sh -B scripts/serverprobe315.py --hours 72
~~~

Die Serverprobe startet in einem privaten temporären Ordner, beendet ihren eigenen Kindprozess nach einer Testmeldung und prüft neue Zugangsdaten, Standorttrennung, Übernahme, Abschluss sowie das Rückspiel der offenen Fallakte. Danach werden beide Studios regelmäßig abgefragt. Für den Langlauf bleibt der Prozess im Vordergrund. Alle 15 Minuten erscheint ein Zwischenstand. Erst der vollständige Lauf mit `completed=true`, abschließendem **OK** und Rückgabecode 0 gilt als bestanden. Die Dauerprüfung überwacht den lokalen Dienst ohne reale Nutzerlast. Sie ersetzt keine Ausfallprobe an einem Standort.

Der synthetische Oktober prüft 31 Tage pro Standort mit je einer Tageskarte täglich. 28 Testzahlungen pro Standort gelingen, drei schlagen planmäßig fehl. Der Manager erhält keine sofortige Rückmeldung. Zwei Statusabfragen pro Auftrag prüfen das Nachholen und den Schutz vor Doppelbuchungen. Die Kontrolle rechnet die UTC-Zeit im Journal in Berliner Zeit um und vergleicht den Export mit dem vorab festgelegten Soll. Je Standort bleiben 29,70 Euro offen. Der [lesende Monatsabgleich](monatsabgleich315.md) für vorbereitete Exporte ist ein gesondertes Werkzeug.

## Vor dem Pilot in Nord

1. Windows-Starter und Sicherung auf einem Windows-11-Rechner prüfen. Den Linux-Dienst auf dem vorgesehenen Testhost nach Neustart, Verbindungsverlust und Datenträgerausfall beobachten. Die Wiederherstellung einschließlich Schlüssel und Löschvermerken auf einem zweiten Rechner proben.
2. Externe Benachrichtigung samt Rückmeldung und Vertretung üben. Lokale Meldungen erreichen derzeit nur das geöffnete Ferndienstfenster. Eine Meldung kann auch bei geschlossenem Fenster eskalieren. Das ist keine echte Alarmierung.
3. Zugriff der Teamgeräte, Standortverbindung, Partnertests und Hardware separat freigeben. Die lokale Türentscheidung, der Ausfall des Lesers und die erreichbare Hilfe müssen vor Ort geprüft werden. Der Server sendet keine realen Türbefehle.
4. Die Zuordnung von Buchungs- und Belegschlüsseln prüfen. Einen vollständigen freigegebenen Monat für Nord nur lesend mit Virtuagym vergleichen, Differenzen auflösen und die Rückkehr zum Altsystem erproben. Sued bleibt bis zur Abnahme getrennt.
