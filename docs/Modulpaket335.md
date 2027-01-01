# ShapeMyGym · Verwaltung und App-Vorschau einzeln starten

Ein Ordner mit `studio.py` enthält den Verwaltungsdienst. Ein Ordner mit `index.html`
im Hauptverzeichnis enthält die Offline-Vorschau für Mitglieder. Beide sind
lokale Testausgaben für erfundene Daten. Es gelten `LICENSE.md` und die
Hinweise in `DRITTKOMPONENTEN.md`. Private Nutzung ist kostenlos. Gewerbliche
oder produktive Nutzung erfordert vorab eine kostenpflichtige Lizenz.

## Verwaltung

Im frisch entpackten Verwaltungsordner mit Python 3.12 oder 3.13 einschließlich
SQLite und SSL die folgenden Befehle nacheinander ausführen. Unter Windows
kann anstelle von `python3` der Aufruf `py -3.13` verwendet werden.

```sh
python3 -B scripts/check_portable.py --vollstaendig
python3 -B studio.py --db ../Uebung/studio.sqlite3
```

Die Prüfung vergleicht alle Dateien und startet die Verwaltung einmal mit einer
Wegwerfdatenbank. Für den zweiten Befehl einen freien Pfad im eigenen privaten
Übungsordner wählen. Die Verwaltung öffnet einen Browser am lokalen Rechner.
Als Studioleitung die Demo in Nord aufrufen, danach zu Sued wechseln. Die
angezeigte Adresse vertraulich behandeln. Mit Strg+C im Terminal beenden.
Beim nächsten Start mit demselben Datenbankpfad bleibt der Übungsstand erhalten.

Das Paket bietet die Verwaltungsoberfläche, die Rezeption, die integrierte
Mitgliederansicht und den lokalen Dienst zusammen an. Die Spielwelt und der
separate Labormanager sind ausgeklammert. Die entsprechenden Schalter im
gemeinsamen Startskript sind für das vollständige Projekt bestimmt. Lokale
Testpartner gehören zu den Abhängigkeiten der Verwaltung. Es werden weder
Partnerprofile noch ein 24/7-Betriebsverbund eingerichtet.

## Frontend und Backend getrennt aktualisieren

Das Backend enthält den lokalen Dienst ohne HTML, CSS oder JavaScript. Das
Frontend enthält die Browserseiten für Verwaltung, Rezeption und Mitglieder
ohne Python, Datenbank oder eigenen Server. Der Dienst liefert die ausgewählten
Seiten am selben lokalen Ursprung wie die Verwaltungs-API aus. Die
Offline-Vorschau bleibt ein eigenständiges Angebot.

Beide Ordner aus dem Quellprojekt ausgeben und einzeln gegen den jeweils
verwendeten Quellstand prüfen. Als Ziele neue Ordner neben dem Projekt wählen.

```sh
python3 -B scripts/modulpaket335.py backend --ziel ../Backend
python3 -B scripts/modulpaket335.py frontend --ziel ../Frontend
python3 -B scripts/modulpaket335.py backend --ziel ../Backend --pruefen
python3 -B scripts/modulpaket335.py frontend --ziel ../Frontend --pruefen
```

Im Backend-Ordner prüft der erste Befehl eine frische Kopie samt Start und
Demoanmeldung. Der zweite startet die Verwaltung mit dem gewählten Frontend.

```sh
python3 -B scripts/check_portable.py --vollstaendig
python3 -B studio.py --frontend ../Frontend --db ../Uebung/studio.sqlite3
```

Ohne `--frontend` startet das Backend-Paket nur den lokalen Dienst. Der
Browser bleibt geschlossen, für die Startseite und die Mitgliedervorschau
antwortet der Dienst mit HTTP 404. Das gemeinsame Paket `verwaltung` verwendet
weiterhin seine eingebauten Seiten. Die getrennte Auswahl gilt für den
lokalen Einzelplatz. Das Simulatorlabor und Partnerprofile behalten ihre
bisherigen Startwege.

### Versionen, Wechsel und Rückkehr

`MODUL.json` nennt die jeweilige Version und die API-Pfade. Das Backend nutzt
die Manager-Version, das Frontend eine eigene Versionsnummer aus
`FRONTEND_VERSION` in `scripts/modulpaket335.py`. Das Frontend benötigt
`/api/v1` für die Verwaltung und `/v1/` für die App. Vor der Datenbankanlage
prüft der Dienst den Vertrag, die festgelegten Webdateien und ihre Prüfsummen.
Ein inkompatibles Paket stoppt den Start. Für neue Dateinamen oder geänderte
API-Pfade müssen die Lieferlisten und Verträge beider Seiten zusammenpassen.

Für eine neue Oberfläche einen zweiten geprüften Frontend-Ordner anlegen.
Den Dienst mit Strg+C beenden und beim Neustart nur das Ziel von `--frontend`
ändern. Für die Rückkehr wieder den bisherigen Ordner angeben. Bei beiden
Starts denselben externen Datenbankpfad nutzen. Der Dienst hält die geprüften
Dateien bis zum nächsten Start im Speicher. Nur Pakete aus einer
vertrauenswürdigen Quelle verwenden, da die Browserseiten die angemeldete
Verwaltung bedienen können.

## App-Vorschau

`index.html` direkt im Browser öffnen und das Beispielmitglied in Nord ansehen.
Den Ordner `static` neben der Startseite belassen. Die Vorschau zeigt feste
Übungsdaten, darunter eine Kursbuchung und Beispieltrainings. Sie funktioniert
ohne Python, Anmeldung oder Verbindung zur Verwaltung. Die Seitenrichtlinie
sperrt Netzaufrufe der App. Kopplung, Kamera, Synchronisation und der Betrieb
auf physischen Geräten benötigen gesonderte Prüfungen.

## Pakete aus dem vollständigen Quellprojekt erstellen

Einen geprüften Quellstand verwenden und in dessen Hauptordner wechseln. Der
Elternordner für die Ausgabe muss vorhanden sein. Für jeden Export einen neuen
Ordner außerhalb des Projekts angeben. Auch leere vorhandene Ordner bleiben
unangetastet.

```sh
python3 -B scripts/modulpruefung3223.py
python3 -B scripts/modulpaket335.py verwaltung --ziel ../Verwaltung
python3 -B scripts/modulpaket335.py vorschau --ziel ../Vorschau
python3 -B scripts/modulpaket335.py verwaltung --ziel ../Verwaltung --pruefen
python3 -B scripts/modulpaket335.py vorschau --ziel ../Vorschau --pruefen
python3 -B -m unittest -q tests.test_modulpaket335
```

In einer Linux-Umgebung mit Chrome oder Chromium lässt sich der tatsächliche
Seitenstart zusätzlich prüfen. Der Browser öffnet die Datei aus einer neuen
Kopie in einem eigenen Profil. Der Test erwartet unter anderem die Anzeige
von Studio Nord und das Trainingsangebot.

```sh
SMG_MODUL_BROWSER=1 python3 -B -m unittest -v tests.test_modulpaket335.Modulpaket.test_vorschau_nur_lokale_browserdateien
SMG_MODUL_BROWSER=1 python3 -B -m unittest -v tests.test_modulpaket335.Modulpaket.test_frontend_wechsel_und_rueckweg_mit_demselben_backend
```

Die Auswahl verwendet feste Python- und Ressourcenlisten sowie die beim Start
geltenden Webdateien. Der Export vergleicht die Zuordnungen mit dem
Modulverzeichnis und wendet die Dateiprüfung des Projekts an. Die Vorschau muss
mit der Ausgabe des App-Generators aus einem frisch erzeugten Übungsbestand
übereinstimmen. Studiobestände, Schlüsseldateien, Laufzeiten und Simulatorquellen
sind nicht Teil der Auswahl. Die Verwaltung enthält die Lizenztexte zu den
Berliner Zeitzonendaten und dem QR-Encoder. Die übergreifenden Drittanbieterhinweise
nennen auch Schriften der Spielwelt, die beide Pakete weglassen.

`SHA256SUMS.txt` listet alle übrigen Dateien mit ihrem SHA-256-Wert auf.
`--pruefen` vergleicht zusätzlich die gesamte Ordnerstruktur und sämtliche
Dateien einschließlich der Prüfliste mit demselben Quellstand. Dafür genügt
eine frische Kopie ohne Git und ohne Zusatzpakete. Lokale Änderungen am
Quellprojekt können die Ausgabe verändern. Die Prüfliste bestätigt weder
die Herkunft der Quellen noch die Freigabe zur Veröffentlichung. Die
vollständige Prüfung ist für frische Ordner vorgesehen. Zusätzliche Daten
oder Protokolle im Paket führen zu einer Abweichung.

## Separate private ZIP-Ausgaben

Der [Archivbau](../scripts/modularchiv339.py) erzeugt aus derselben Auswahl ein eigenständiges Archiv. Die private Verwaltungsausgabe enthält zusätzlich die geprüften 40 Laufzeitdateien der Vollausgabe sowie Starter für Windows und Linux x64. Die Vorschau bleibt ein reiner Browserordner. Die ZIP-Dateien enthalten weder die vollständige Projektgeschichte noch die Studio-Simulation.

Im eigenen geprüften Build-Ordner mit den freigegebenen Laufzeiten und der privaten Begriffsliste außerhalb des Projekts ausführen.

```sh
python3 -B scripts/modularchiv339.py verwaltung --ziel ../Verwaltung.zip --begriffe ../pruefliste.txt
python3 -B scripts/modularchiv339.py vorschau --ziel ../Vorschau.zip --begriffe ../pruefliste.txt
```

Denselben Befehl mit `--pruefen` ausführen, um das Archiv mit den zugelassenen Quelldateien zu vergleichen. Bei der Benutzung zuerst die separat erhaltene Prüfsumme vergleichen und in einen neuen privaten Ordner entpacken. Die fertige Verwaltung startet mit `Start_Windows.cmd` oder `sh Start_Linux.sh`. Ein Verwaltungsordner hat seinen eigenen Testbestand. Für die portable Verwaltung gelten die Angaben in `START_HIER.txt`.

## Monatsabrechnung im Einzelpaket

Bei älteren Einzelpaketen kann die Monatsübersicht trotz erfolgreichem Start fehlen.
Die korrigierte Ausgabe enthält `scripts/monatsabgleich315.py` in Verwaltung und
Simulator. In beiden Kopien öffnet die Studioleitung die Finanzübersicht für Nord,
danach für Sued. Gegenprobe im Quellprojekt mit
`python3 -B -m unittest tests.test_modulpaket335 tests.test_simulation341`.
