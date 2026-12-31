# ShapeMyGym 3.16 · Den Testverbund starten

**Ziel der ersten Schicht** ist ein vollständig geklärter Türkontakt in Nord. Der zweite Leser in Sued läuft unabhängig weiter. Im selben Paket steht ein Vergleich zweier Testjournale bereit. Alle Konten, Verträge und Zahlungen für diesen Versuch müssen erfunden sein.

## Schnellstart

Das ZIP vollständig in einen **neuen privaten Ordner** entpacken. Die Version 3.16 verwendet mit dem Starter 38 einen eigenen Datenordner `daten/Betrieb316`. Der eigenständige Start 35 arbeitet weiterhin mit `daten/Server315`. Ein vorhandenes Studio wird weder übernommen noch umgestellt. Die Offline-App 3.14.1 und die Spielwelt sind getrennte Versuche.

| Aufgabe | Windows 11 x64 | Linux x64 im ShapeMyGym-Ordner |
|---|---|---|
| Verbund mit Verwaltung und Alarmfenster starten | `38_Testverbund.cmd` | `sh Betrieb.sh` |
| Laufende Verwaltung wieder öffnen | `38a_Verwaltung.cmd` | `sh Betrieb.sh --again Manager` |
| Laufendes Alarmfenster wieder öffnen | `38b_Alarm.cmd` | `sh Betrieb.sh --again Alarm` |
| Ersten Teamplatz starten | `39_Team.cmd` | `sh Betrieb.sh --join Team-01` |
| Leser für Studio Nord öffnen | `40a_Leser_Nord.cmd` | `sh Betrieb.sh --reader Nord` |
| Leser für Studio Süd öffnen | `40b_Leser_Sued.cmd` | `sh Betrieb.sh --reader Sued` |
| Buchungen abgleichen | `41_Abgleich.cmd` | `sh linux-python.sh -B scripts/abgleich316.py --dialog` |
| Alle vier Bereiche mit eigenen Wegwerfdaten prüfen | `42_Verbund_pruefen.cmd` | `sh linux-python.sh -B scripts/verbundprobe316.py` |

1. Starter **38** öffnen. Das Konsolenfenster bleibt geöffnet. Der Manager, sein Alarmempfänger und beide Standortdienste laufen als eigene Prozesse. Eine Aufsicht kann den Manager nach einem Absturz neu starten. Beim Schließen der Browserfenster arbeiten die Prozesse weiter. Mit **Strg+C** in den jeweiligen Konsolen zuerst den separaten Teamplatz und dann den Verbund beenden.
2. Beim ersten Start als **admin** ein eigenes Testkennwort mit mindestens zehn Zeichen vergeben. Unter **Nord → Serverstatus** auf den ersten erfolgreichen Durchgang beider Standorte warten. Standortdienst und Alarmempfänger sollen „Verbunden“ anzeigen. Bei aktiver Sicherung den ersten Erfolg und nach dem Einrichten eine neue Sicherung prüfen. Das erste Archiv kann noch leer sein.
3. Unter **Einstellungen → Lokale Benutzer** zwei Konten mit eigenen Kennwörtern anlegen. Im **Ferndienst** den Service als Erstkontakt und die Technik als Ersatzkontakt eintragen. 60 Sekunden je Stufe lassen Zeit für die erste Probe. Über **Serverstatus → Geräte verwalten** den [Teamzugang](team316.md) zuordnen. Das zweite Konto kann in der lokalen Verwaltung arbeiten.
4. Über **Testmeldung → Hilfe am Eingang** eine Meldung anlegen. Im [Alarmfenster](alarm316.md) den Empfang bestätigen. Im Ferndienst ist der Fall noch offen. Am Teamplatz übernehmen, an die Technik übergeben und dort annehmen. Erst nach der Prüfung abschließen. Für Sued bleiben Dienstplan und Meldungen getrennt. Das lokale Alarmfenster zeigt beide Standorte.
5. Mit **40a** die [Kontaktstörung](standort316.md) prüfen. Einen gültigen Test-QR aus dem Zutrittsmodul in den Leser kopieren und „Kontakt fehlt“ wählen. Vor einer Klärung unter **Zutritt** bleibt der Ferndienstabschluss gesperrt. „Kein Besuch“ schreibt den Verbrauch wieder gut, „Besuch bestätigt“ erhält ihn. Den nächsten Prüflauf abwarten und anschließend im Ferndienst abschließen.
6. Mit **41** zuerst beide korrekten Oktoberbeispiele vergleichen. Dann die absichtlichen Centabweichungen wählen. Der [Monatsabgleich](abgleich316.md) muss in jedem Studio trotz unverändertem Saldo beide betroffenen Buchungen nennen. Die Gegenbuchungen sind synthetisch. Virtuagym bleibt führend.

## Wenn etwas fehlt

- **Teamzugang aus.** Testprofile, Uhrzeit und Laufzeit prüfen. Linux benötigt für die automatische Profilerstellung ein verfügbares OpenSSL. Das Windows-Paket nutzt seine OpenSSL-Bibliothek. Ein ungültiges Testprofil wird beim Verbundstart abgewiesen. Die anderen Dienste können weiterarbeiten. Der [Profilwechsel](team316.md) erfordert neue Gerätefreigaben.
- **Bereits belegt.** Keine zweite Instanz für denselben Datenordner starten. Der Teamzugang verwendet lokal Port 18736. Für einen zweiten, vollständig getrennten Versuch unter Linux etwa `sh Betrieb.sh --root "$HOME/ShapeMyGym-Versuch2" --team-port 18746 --open` verwenden. Bei weiteren Aufrufen für diesen Versuch denselben `--root` angeben.
- **Sicherung aus.** Verfügbarkeit der [Sicherungsbibliothek](sicherung315.md) prüfen. Für den vollständigen automatischen Test 42 muss sie funktionieren. Das lokale Standardziel und der Schlüssel liegen auf demselben Rechner. Für die Wiederherstellungsübung getrennte Kopien nutzen. Fotos, Empfängerbestand, Lieferjournal und Geräteprofile sind im Serverarchiv ausgenommen. Beim Rückspiel werden Teamfreigaben und ausstehender Alarmversand verworfen. Offene Fälle müssen von Hand geprüft werden.
- **Prozess beendet.** Im Verbund zeigt das Terminal einen Ausfall an. Einen ausgefallenen Leser oder Alarmempfänger nach Prüfung durch einen geordneten Neustart des Verbunds zurückholen. Ein unverändert ausgefallener Manager kann vom getrennten Empfänger erkannt werden. Bei einem Ausfall des gesamten Rechners ist eine zweite Überwachungsstelle nötig.
- **Kein externer Versand.** Der [HTTPS-Testmelder](melder316.md) ist eine eigene Option. Die Starter 38 bis 42 kontaktieren kein externes Ziel. Für einen späteren Test muss die Zielstelle ausdrücklich festgelegt und der Versand separat eingeschaltet werden.

## Wiederholbare Nachweise

Die folgenden Prüfungen verwenden jeweils private temporäre Ordner, Zufallskennwörter und freie lokale Ports. Der Verbund darf parallel geöffnet bleiben. Der kurze Neustarttest beendet genau den von ihm erzeugten Testprozess. Ein längerer Lauf hält den Testrechner und das Terminal über die genannte Zeit belegt.

~~~sh
sh linux-python.sh -B scripts/verbundprobe316.py
sh linux-python.sh -B scripts/tunnelprobe316.py
sh linux-python.sh -B scripts/neustart316.py
sh linux-python.sh -B scripts/neustart316.py --hours 72
~~~

Die Verbundprobe verfolgt den Weg von der bezahlten 10er-Karte über den fehlenden Kontakt bis zur ausdrücklichen Entscheidung im Zutrittsmodul. Beim wiederholten Abschluss entsteht kein zweiter Vorgang. Die Tunnelprobe verwendet zwei Loopback-Adressen am selben Port. Die Neustartprobe legt veraltete Startdateien an, prüft deren Austausch und unterbricht dann den gestarteten Manager. Sie erwartet eine neue Team-Anmeldung, zwei verbundene Leser, wiederhergestellten Alarmempfang, genau einen erhaltenen Fall und ein gültiges Archiv. Der optionale Langlauf prüft danach im Abstand von etwa 30 Sekunden die lokalen Dienste, die Sicherung und die beiden Standortmeldungen. Alle 15 Minuten erscheint ein Zwischenstand. Er ersetzt keine Schicht mit realen Anwendern. [aktueller Prüfstand](../STATUS.md)

## Linux-Testhost

Unter `deploy/verbund316` liegen geprüfte Vorlagen für systemd. Der Programmordner der Vorlage ist `/opt/shapemygym`, das private Datenverzeichnis `/var/lib/shapemygym316`. Die Vorlagen setzen ein eigenes Systemkonto `shapemygym`, einen schreibgeschützten Programmordner, die Linux-Laufzeit und eine verfügbare Sicherungsbibliothek voraus. Vor der Einrichtung muss die Testleitung die tatsächlich verwendeten Pfade prüfen.

- Der Verbund `shapemygym316.target` fasst Verwaltung, Empfänger und zwei Instanzen des Lesers zusammen. Jeder Prozess wird einzeln überwacht. Bei Fehlern greift ein begrenzter Neustart. Ein Startfehler mit Code 2 verlangt eine manuelle Prüfung. Der Manager wird hier ohne zusätzliche Prozessaufsicht von ShapeMyGym gestartet. Port 18735 bleibt auf den Rechner beschränkt. Nie mit einem zweiten Server auf demselben Port oder im selben Ordner starten.
- Für die optionale Teamanbindung erst ein getrenntes Testprofil vorbereiten. Nur dessen Unterordner `Server` gehört auf den Testhost. Das Muster `team.conf.example` beschreibt die zusätzliche Dienstkonfiguration. Ein Gerät erhält nur sein eigenes Profil. Das Muster öffnet keinen externen Port. Die Vorlagen erlauben nur lokalen Netzwerkverkehr, der HTTPS-Testmelder ist darin nicht enthalten.
- Vor der ersten Schicht den lokalen Rückweg zur Verwaltung sicherstellen. Auf dem Testhost muss unter dem Dienstkonto ein lokaler Browser erreichbar sein, wenn die Oberfläche benutzt werden soll. Mit dem Dienstordner unter diesem Konto `sh Betrieb.sh --root /var/lib/shapemygym316 --again Manager` oder `--again Alarm` aufrufen. Bei einem Server ohne grafische Sitzung bleibt die Einrichtung der Leitung über eine zugelassene lokale Konsole zu klären. Keine Startdatei weitergeben.
- Die Dateien wurden mit `systemd-analyze verify` geprüft. Es wurde kein Dienst installiert. Rechnerneustart, Datenträgerausfall, Wiederherstellung auf einem zweiten Rechner, ein unabhängiger Meldeweg und die Abnahme unter Windows 11 stehen aus.
