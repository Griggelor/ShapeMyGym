# ShapeMyGym testen

Der einfachste Funktionstest startet den lokalen Webdienst in einem temporären Verzeichnis. Er öffnet die Startseite, meldet sich mit einem Demokonto an und prüft mehrere Fachbereiche. Die Prüfsummenliste gehört zur portablen Ausgabe. Beim Git-Klon fehlt sie planmäßig.

```sh
python -X utf8 -B scripts/check_portable.py
```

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
| Betrieb am Empfang | `python -B scripts/schichttest.py` | Die Schichtaufgaben werden in beiden Teststudios abgeschlossen. |
| Monatsverlauf | `python -B scripts/spielmonat.py` | Zwei 35-Tage-Läufe prüfen Ankünfte und Belegsalden. |
| Server | `python -B scripts/serverprobe315.py --seconds 65` | Neustart, Zurückweisung abgelaufener Sitzungen und Rückspiel in einem eigenen Testverzeichnis. |
| Digitaler Zwilling | `python -B scripts/twinprobe313.py` | Import, Wiederholung, Widerruf und Wiederherstellung sind nachvollziehbar. |

Einzelne Tests setzen Windows-Paketdateien, eine bestimmte Plattform oder native Bibliotheken voraus. Ein übersprungener Fall gilt für die betreffende Plattform weiterhin als offen.

## Browser

Für einen sichtbaren Lauf `python -B tests/browser/run.py` aufrufen. Sobald die Seite geöffnet ist, den Test im selben Tab bis zum Ergebnis laufen lassen. Die ausgegebene lokale Startadresse gehört ausschließlich zu dieser Sitzung. Sie darf nicht in öffentliche Fehlerberichte gelangen. Mit `--leitung`, `--simulator`, `--member` oder `--pilot` lassen sich Bereiche getrennt prüfen. Die [Browseranleitung](../tests/browser/README.md) beschreibt die Szenarien.

Für automatisierte Tests mit Chrome oder Chromium unter Linux wird ein eigenes temporäres Browserprofil verwendet. Die Startadresse wird dabei nicht ausgegeben.

```sh
python -B tests/browser/headless.py standard leitung simulator member pilot
python -B tests/browser/headless.py --all
```

## Automatische Prüfung auf GitHub

Der [Workflow](../.github/workflows/test.yml) läuft bei Push und Pull Request und kann manuell gestartet werden. Er trennt schnelle Prüfungen, die Fachtests unter Linux und Windows, die Simulation und die Browserläufe. In GitHub unter **Actions** den betreffenden Commit öffnen. Der erste fehlerhafte Schritt zeigt, welcher lokale Befehl wiederholt werden sollte. Die Jobs benötigen keine produktiven Zugangsdaten.

Unter Linux läuft die vollständige Sammlung je Python-Version in einem Prozess. Die Windows-Läufe verteilen die gleiche Sammlung auf vier getrennte Rechner je Python-Version. Innerhalb einer Gruppe laufen die Tests nacheinander. Mit `python -B scripts/testgruppe.py 2 4` lässt sich etwa die zweite Gruppe des betreffenden Commits nachstellen. Alle vier Gruppen zusammen decken die vollständige Sammlung ab.

Für öffentliche Fehlerberichte genügen Commit, Plattform, Python-Version, Testname, erwartetes Verhalten und das abweichende Ergebnis mit synthetischen Testdaten. Die [Hinweise zur Veröffentlichung](Freigabe323.md) erläutern die zusätzliche Prüfung mit einer privaten Suchliste. Diese Liste gehört weder in die Versionsverwaltung noch in öffentliche Protokolle.

## Lokale Partner und Geräte auf Windows prüfen

```sh
python -B -m unittest -v tests.test_kapri_api tests.test_partner3 tests.test_attach_provider tests.test_protocols34
```

Der lokale Geräteempfänger und die Zahlungsadapter müssen eine abgelehnte Meldung mit dem vorgesehenen HTTP-Status beantworten. Ein Verbindungsabbruch gilt als Fehler. Bei einer frühen Ablehnung schließen die Adapter zuerst die Schreibseite der Verbindung. Bereits unterwegs befindliche Restdaten werden anschließend für höchstens 100 Millisekunden und insgesamt maximal 16 KiB verworfen. Sie gelangen in keine Fachfunktion.

Bei einer bestätigten Testbuchung muss ein unabhängiger Leser die Änderung bereits sehen können. Eine zweite Prüfung öffnet den Partnerbestand nach dem Beenden erneut. Für die [Zutrittsprüfung](protokolle34.md) bleibt die Antwortfrist von 750 Millisekunden bestehen.

Der Test für verzögerte Diagnoseeinträge simuliert an beiden Teststandorten je 800 Millisekunden Schreibzeit. Die Partnerantwort wird zuerst bewertet. Die Zeit zum Speichern des Messwerts zählt damit zum Gesamtaufwand des Vorgangs und fließt nicht in die gemessene Antwortzeit ein. Ein eigener Fehlerfall prüft, dass auch bei einem Zeitablauf genau ein Diagnoseeintrag übrig bleibt.
