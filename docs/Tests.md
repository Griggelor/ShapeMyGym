# ShapeMyGym testen

Der einfachste Funktionstest startet den lokalen Webdienst in einem temporären Verzeichnis. Er öffnet die Startseite, meldet sich mit einem Demokonto an und prüft mehrere Fachbereiche. Die Prüfsummenliste gehört zur portablen Ausgabe. Beim Git-Klon fehlt sie planmäßig.

```sh
python -X utf8 -B scripts/check_portable.py
```

## Prüfung der konkreten Testausgabe

Die [Prüfung des fertigen Pakets](Stabilisierung349.md) verbindet Inhaltsvergleich und Tests aus einer frischen Entpackung. `python -B scripts/kurzlauf351.py` führt zehn Kurzläufe in fünf Paaren durch und weist die Teilprotokolle ab. Für die Standorte im digitalen Zwilling prüft `node tests/browser/standort347.js` verspätete Antworten. Das vollständige Zielsystem braucht daneben die getrennte Geräte- und Netzabnahme.

## Start und Abschaltung wiederholen

Mit `python -B scripts/check_portable.py --durchlaeufe 8` startet die Verwaltung achtmal mit jeweils neuem temporärem Bestand. Jede Abschaltung meldet ihre Dauer. Bei der ersten Abweichung endet der Test mit einem Fehler. Die Fristen betragen weiterhin 40 Sekunden für die Startadresse, zehn Sekunden je HTTP-Verbindung und acht Sekunden für das Beenden. Ein einmaliger Zeitablauf aus der früheren Git-Kopie blieb ungeklärt.

Der Windows-x64-Job prüft zusätzlich die getrennten Exporte von Verwaltung und Spielwelt mit jeweils eigener Kopie der isolierten Testlaufzeit. Die Verzeichnisse werden vor und nach den Tests verglichen. Diese CI-Kopien sind unabhängig von der privat gebauten portablen ZIP-Datei.

Weitere Prüfungen betreffen die [App-Freigaben](AppFreigaben343.md), die [laufende Speicherübersicht](Betriebsplan336.md), den [Simulator](Simulation341.md) und die [offenen Abschlussbelege](PGAbsicht342.md).

## Den Quellstand vorbereiten

Python 3.12 oder 3.13 mit SSL und SQLite einschließlich der Methoden `serialize` und `deserialize` verwenden. Unter Linux heißt der Befehl häufig `python3`. Für die vollständigen Tests eine eigene virtuelle Umgebung verwenden. Die Testdienste brauchen freie lokale Ports. Einige Prüfungen starten und beenden mehrere Prozesse. Andere lokale Studioinstanzen vorher beenden.

```sh
python -m venv .venv
```

Unter Linux mit `. .venv/bin/activate` aktivieren. In Windows PowerShell lautet der Aufruf `.\.venv\Scripts\Activate.ps1`. Danach in beiden Fällen die Testabhängigkeit installieren.

```sh
python -m pip install --only-binary=:all: cryptography
python -X utf8 -B -c "from app import server_backup as b; from scripts.teamprofil316 import executable; assert b.available() and executable()"
```

Die letzte Zeile prüft, ob die verschlüsselte Sicherung und das OpenSSL-Programm für die temporären Testzertifikate verfügbar sind. Die Suche unter Windows unterstützt Git für Windows oder OpenSSL-Win64 im Programmverzeichnis. Unter Linux wird unter anderem `/usr/bin/openssl` geprüft. Die mobile Offline-Demo benötigt für den separaten Testbau außerdem ein JDK ab Version 17.

## Welche Tests zu welcher Änderung passen

| Änderung | Befehl im Projektordner | Erwartung |
| --- | --- | --- |
| Ausgabe und Dateiauswahl | `python -B scripts/freigabe323.py` | Im sauberen Git-Klon sind nur zulässige Projektdateien enthalten. |
| Modulgrenzen | `python -B scripts/modulpruefung3223.py` | Die aktuellen Quellen stimmen mit dem Modulverzeichnis überein. |
| Mobilansichten | `python -B scripts/mobile_assets311.py --check` | Webvorschau und beide App-Projekte haben die erwarteten Inhalte. |
| Standort und Marke | `python -B -m unittest -v tests.test_standorte323 tests.test_brand314 tests.test_wordmark324 tests.test_produkt324` | Standortwechsel, Betreiberprofil, Wortmarke und App-Kennungen bleiben konsistent. |
| Alle Fachbereiche | `python -X utf8 -B -m unittest discover -s tests -v` | Fehler und fehlgeschlagene Prüfungen brechen den Lauf ab. Übersprungene Fälle im Protokoll prüfen. |
| Zusammenspiel | `python -B -m app.sim_cases` | Die Szenarien laufen mit beiden Standorten, dem Labor und der Verwaltung. |
| Architektur | `python -B scripts/architekturprobe.py` | Genau eine Zusage für den letzten Platz, bewusste Warteliste und korrektes Nachrücken in beiden Studios. |
| Zwei Generationen | `python -B scripts/generationstest.py --manager ../vorige-version --json` | Im Verzeichnis der vorigen Version die Gegenrichtung wiederholen. Auf GitHub wird 3.26.0 als feste Vergleichsversion aus dem Verlauf entpackt. |
| Vertragswechsel | `python -B -m unittest -v tests.test_verwaltungsvertrag325` | Ältere und aktuelle Fenster sowie die App erzeugen zusammen genau eine Buchung. |
| Prozessende | `python -B scripts/simulatorprobe325.py` | Vier Abbrüche lassen die unabhängige Verwaltung erreichbar. |
| Standortübernahme | `python -B scripts/standortprobe326.py` | Die Kopie erhält neue Daten. Die zwei bisherigen Standorte bleiben unverändert. |
| Finanzlisten | `python -B scripts/listenprobe327.py` | Wiederholtes Blättern während Zahlung, Storno und Erstattung liefert vollständige Listen. |
| [Rechnerwechsel](Rechnerwechsel329.md) | `python -B scripts/rechnerwechsel329.py` | Neue Installation aus dem Testabbild mit Vergleich vor und nach Wiederholung aller sechs Aufträge. |
| Verbund | `python -B scripts/verbundprobe329.py` | Abbruch nach Buchung, parallele Tagesläufe, Eintritt, Wechsel und Rückkehr. |
| [Kontrolljournal](Kontrolljournal330.md) | `python -B scripts/journalprobe330.py` | Sechs fehlende Aufträge, acht Quittungen, drei Prozessabbrüche und zwei Standorte. |
| [Mandate](Mandate330.md) | `python -B scripts/mandatsprobe330.py` | Widerruf, neue Zustimmung, Wiederholung des Einzugs und vollständiger Export. |
| [Datenbankwechsel](PGWechsel330.md) | GitHub-Job PostgreSQL unter Plattformen und Last | Die vier Zählertests und die zwei [Kursvergleiche](PGKurse331.md) laufen mit einem isolierten Cluster. Die portable Ausgabe lässt diese Fälle aus. |
| [Abruptes Serverende](PGAusfall332.md) | `python -B -m unittest -v tests.test_pgausfall332` und der separate PostgreSQL-Job | Der lokale Test prüft Entscheidungen. Der Job bricht eine echte Transaktion im selbst erzeugten Cluster ab und vergleicht den Kursbestand nach Übernahme. |
| [Rückstand der Kopie](PGAbstand333.md) | `python -B -m unittest -v tests.test_pgabstand333` und der separate PostgreSQL-Job | Zwei bestätigte Wartelistenaufträge fehlen auf der angehaltenen Kopie. Bis zur Aufholung bleibt sie gesperrt. |
| [App und Netz](../SECURITY.md) | `python -B scripts/appschutz331.py` | Lokaler TLS-1.3-Test mit temporärem Zertifikat. Nord, Sued, Abmeldung, Profilauskunft, Widerruf, Quittung und Neustart. |
| Schutzmaßnahmen | `python -B -m unittest -v tests.test_appzugang331 tests.test_schutz331 tests.test_betriebsschutz331 tests.test_mobilschutz331 tests.test_paketstand331 tests.test_app319 tests.test_mobile39` | Transport, Fristen, Browserrechte, Dateien, native Freigaben und Manifest. Plattformabhängige Fälle werden getrennt ausgewiesen. |
| Frisches Paket | `python -B scripts/check_portable.py --vollstaendig` | Sämtliche Dateien einschließlich Laufzeiten stimmen mit dem Manifest überein. Zusätzliche Inhalte beenden die Prüfung. Für bereits verwendete Kopien die normale Prüfung ohne Option starten. |
| Laufzeit | `python -B scripts/dauerprobe329.py --seconds 18` | Kurze Funktionsprobe. Für die Abnahme den [durchgehenden Lauf](Dauerprobe329.md) gesondert starten. |
| Produktseite | `python -B tests/browser/produktseite.py` | Chrome prüft den statischen Aufbau und die Bedienung in drei Fensterbreiten. |
| Betrieb am Empfang | `python -B scripts/schichttest.py` | Die Schichtaufgaben werden in beiden Teststudios abgeschlossen. |
| Monatsverlauf | `python -B scripts/spielmonat.py` | Zwei 35-Tage-Läufe prüfen Ankünfte und Belegsalden. |
| Server | `python -B scripts/serverprobe315.py --seconds 65` | Neustart, Zurückweisung abgelaufener Sitzungen und Rückspiel in einem eigenen Testverzeichnis. |
| Digitaler Zwilling | `python -B scripts/twinprobe313.py` | Import, Wiederholung, Widerruf und Wiederherstellung sind nachvollziehbar. |

Einzelne Tests setzen Windows-Paketdateien, eine bestimmte Plattform oder native Bibliotheken voraus. Ein übersprungener Fall gilt für die betreffende Plattform weiterhin als offen.

## Verwaltung ohne Simulationsdateien

`python -B scripts/ci_archiv.py` liest den eingecheckten Stand aus Git in zwei frische Verzeichnisse. Eine Kopie enthält ausschließlich die im Modulverzeichnis aufgeführten Backend- und lokalen Testpartnermodule, die Webdateien von Verwaltung und Mitgliedern, die Zeitzonendatei für Berlin, Lizenzhinweise, die Hilfsprogramme für Rückspiel, Monatsabgleich und Teamprofile sowie zwei Testdateien. Simulator, Manager-Labor, digitaler Zwilling und native App-Projekte fehlen.

Der erste Prozess bucht über `/api/v1` je einen Platz in Nord und Sued. Der zweite öffnet denselben Bestand und muss die beiden Anfragen als Wiederholungen erkennen. Die Kursbelegung und die Versionsnummer dürfen sich nicht erneut ändern. Beide Python-Prozesse starten ohne Drittanbieterpakete und ohne den ursprünglichen Projektpfad. Ein weiterer Test kontrolliert am Server eine manuelle Testzahlung von 44,90 Euro und deren Storno nach Wiederanlauf. Danach durchläuft das vollständige Archiv die übrigen Proben.

Der Monatsabgleich ist ein eigenständig aufrufbares Programm, dessen Vergleichsfunktionen die Finanzverwaltung beim Öffnen nachlädt. Die Profilerneuerung verwendet die Funktionen des Teamprofilprogramms. Beide sind deshalb in der Dateiauswahl ausdrücklich aufgeführt. Die Funktionen zur Profilerneuerung werden bei dieser Probe nicht ausgeführt.

Dieser Versuch klärt die Abhängigkeit von der Spielwelt. Die Verwaltung liefert noch die Webvorschau der Mitglieder aus und enthält lokalen Testpartnercode. Eine getrennt installierbare Serverausgabe bleibt ein eigenes Ziel.

## Browser

Für einen sichtbaren Lauf `python -B tests/browser/run.py` aufrufen. Sobald die Seite geöffnet ist, den Test im selben Tab bis zum Ergebnis laufen lassen. Die ausgegebene lokale Startadresse gehört ausschließlich zu dieser Sitzung. Sie darf nicht in öffentliche Fehlerberichte gelangen. Mit `--leitung`, `--simulator`, `--member` oder `--pilot` lassen sich Bereiche getrennt prüfen. Die [Browseranleitung](../tests/browser/README.md) beschreibt die Szenarien.

Für automatisierte Tests mit Chrome oder Chromium unter Linux wird ein eigenes temporäres Browserprofil verwendet. Die Startadresse wird dabei nicht ausgegeben.

```sh
python -B tests/browser/headless.py standard leitung simulator member pilot
python -B tests/browser/headless.py --all
```

## Was zeigt die Buchungsprobe?

Die [Architekturprobe](../scripts/architekturprobe.py) startet lokale Dienste in einem temporären Verzeichnis. Das Mitgliederportal und ein gekoppelter App-Zugang senden zwei konkurrierende Buchungen über `/api` und `/v1/booking`. Das zweite Mitglied wählt nach dem Konflikt die Warteliste. Die Verwaltung storniert die erfolgreiche Buchung. Die Probe kontrolliert, ob der Platz einmal nachbesetzt wird und Wiederholungen auch nach Neustart keine zweite Buchung auslösen. Gleiche Kurskennungen im Simulator dürfen daran nichts ändern. Der Test spricht HTTP und ersetzt die Bedienprüfung auf dem Gerät nicht.

## Die Produktseite separat testen

Für den lokalen Rundgang im entpackten Projekt [site/index.html](../site/index.html) öffnen. Für eine eigenständige statische Ausgabe im Projektordner folgenden Befehl ausführen. `Konto` durch den GitHub-Kontonamen ersetzen. Das Ziel muss leer sein und außerhalb des Projekts liegen.

```sh
python -B scripts/produktseite.py ../produktseite --repository Konto/ShapeMyGym
```

Der [Export](../scripts/produktseite.py) enthält nur die Produktseite, ihre Grafiken, lokale Schriften und Lizenzhinweise. Die Dokumentation verweist dann auf den Zweig `main`. Die interaktive Buchung ist ein Beispiel im Browser. Sie benötigt weder Backend noch Mitgliederdaten. Der [Chrome-Test](../tests/browser/produktseite.py) prüft den Export separat von der Verwaltung.

## Automatische Prüfung auf GitHub

Der [Workflow](../.github/workflows/test.yml) läuft bei Push und Pull Request und kann manuell gestartet werden. Er trennt schnelle Prüfungen, die Fachtests unter Linux und Windows, die Simulation und die Browserläufe. In GitHub unter **Actions** den betreffenden Commit öffnen. Der erste fehlerhafte Schritt zeigt, welcher lokale Befehl wiederholt werden sollte. Die Jobs benötigen keine produktiven Zugangsdaten.

Unter Linux läuft die vollständige Sammlung je Python-Version in einem Prozess. Die Windows-Läufe verteilen die gleiche Sammlung auf vier getrennte Rechner je Python-Version. Innerhalb einer Gruppe laufen die Tests nacheinander. Mit `python -B scripts/testgruppe.py 2 4` lässt sich etwa die zweite Gruppe des betreffenden Commits nachstellen. Alle vier Gruppen zusammen decken die vollständige Sammlung ab.

Der zweite Workflow für [Plattformen und Last](ErweiterteTests.md) prüft zusätzlich ARM64, macOS, native App-Pakete und große Bestände. Er läuft wöchentlich, bei Änderungen an ausgewählten Dateien oder auf Anforderung. Die jeweiligen Protokolle zeigen, welche Geräte- und Simulatorprüfungen tatsächlich gelaufen sind.

Für öffentliche Fehlerberichte genügen Commit, Plattform, Python-Version, Testname, erwartetes Verhalten und das abweichende Ergebnis mit synthetischen Testdaten. Die [Hinweise zur Veröffentlichung](Freigabe323.md) erläutern die zusätzliche Prüfung mit einer privaten Suchliste. Diese Liste gehört weder in die Versionsverwaltung noch in öffentliche Protokolle.

## Wiederanlauf und Statuswechsel unter Windows

Zwei weitere Windows-Jobs prüfen mit Python 3.12 und 3.13 jeweils drei vollständige Starts mit eigenem Datenordner. Jeder Durchgang muss einzeln bestehen. Der Manager kann schon antworten, bevor die Zentrale, die beiden Leser, die Aufsicht, der Alarmempfänger, die Wartung und der Prüfdienst bereit sind. Die Probe behält das Zeitlimit von 75 Sekunden nach der Managerantwort bei. Endet die Zentrale, bricht sie sofort ab. Sie meldet die Phase, fehlende Prüfungen und bekannte Dienstzustände ohne Startadressen, Kennungen, Dateipfade oder Inhalte aus Fehlermeldungen.

Nach dem simulierten Abbruch prüft der Test die erneute Anmeldung, die Meldungen beider Standorte, den verspäteten Anschluss der Kontrollstelle und das geordnete Ende. Die reguläre Abschaltung muss die Statusdateien entfernen.

Der [Dateitest](../tests/test_archiv317.py) hält die vorige Statusdatei zum Lesen geöffnet. Sperrt Windows den Austausch, schließt er den Leser bei der ersten Wartezeit. Nur bei den Windows-Fehlern 5, 32 oder 33 wartet der Dienst vor einem weiteren Versuch 10, 20, 40, 80 und zuletzt 160 Millisekunden. Die bisherige Meldung bleibt beim atomaren Austausch bis zum Erfolg erhalten. Besteht die Störung fort, geht der Fehler an den Aufrufer. Gleiches gilt für das Entfernen der eigenen Meldung beim Beenden. Die Behandlung betrifft keine fachlichen Buchungen. Die Prüfung umfasst kurzzeitige und dauerhafte Sperren sowie andere Fehler.

## Archivfenster unter Windows

Bei einer früh abgewiesenen Anfrage können Teile des Inhalts erst nach der Antwort eintreffen. Das lokale Archivfenster schließt zuerst die Schreibseite der Verbindung. Es verwirft noch eintreffende Daten höchstens 100 Millisekunden lang und bis zu insgesamt 16 KiB. So kann der Client die vollständige Fehlermeldung lesen. Die Bedingungen für die Abweisung bleiben unverändert.

```sh
python -B -m unittest -v tests.test_archivfenster320 tests.test_attach_provider.LoopbackResponse
```

Der Test erwartet den genauen HTTP-Status und den vollständigen Antworttext. Er prüft außerdem den Verbindungsabschluss, den unveränderten Auftragsstand und die nächste reguläre Anfrage. Ein Verbindungsabbruch führt zum Fehler. Die Probe wiederholt die fehlgeschlagene Anfrage nicht.

## Lokale Partner und Geräte auf Windows prüfen

```sh
python -B -m unittest -v tests.test_kapri_api tests.test_partner3 tests.test_attach_provider tests.test_protocols34
```

Der lokale Geräteempfänger und die Zahlungsadapter müssen eine abgelehnte Meldung mit dem vorgesehenen HTTP-Status beantworten. Ein Verbindungsabbruch gilt als Fehler. Bei einer frühen Ablehnung schließen die Adapter zuerst die Schreibseite der Verbindung. Bereits unterwegs befindliche Restdaten werden anschließend für höchstens 100 Millisekunden und insgesamt maximal 16 KiB verworfen. Sie gelangen in keine Fachfunktion.

Der verschlüsselte Zugang für Team und App sendet bei Ablehnung ebenfalls zuerst die vollständige Statusantwort. Die TLS-Verbindung bleibt während des begrenzten Verwerfens offen. Ein vorzeitiges Schließen kann unter Windows dazu führen, dass der Client keinen HTTP-Status erhält. Die Fristen und Mengengrenzen für Restdaten gelten auch hier. Die gezielten Tests umfassen die Reihenfolge der Schreibvorgänge und den Transport mit Testzertifikaten.

```sh
python -B -m unittest -v tests.test_attach_provider.LoopbackResponse tests.test_app319
```

Bei einer bestätigten Testbuchung muss ein unabhängiger Leser die Änderung bereits sehen können. Eine zweite Prüfung öffnet den Partnerbestand nach dem Beenden erneut. Für die [Zutrittsprüfung](protokolle34.md) bleibt die Antwortfrist von 750 Millisekunden bestehen.

Der Test für verzögerte Diagnoseeinträge simuliert an beiden Teststandorten je 800 Millisekunden Schreibzeit. Die Partnerantwort wird zuerst bewertet. Die Zeit zum Speichern des Messwerts zählt damit zum Gesamtaufwand des Vorgangs und fließt nicht in die gemessene Antwortzeit ein. Ein eigener Fehlerfall prüft, dass auch bei einem Zeitablauf genau ein Diagnoseeintrag übrig bleibt.
