# Browserprüfung der Spielwelt und Kopplung

**Listenprobe 3.22.1** · 15 Schritte mit eigenen Daten in **64_Listenprobe.cmd** oder **sh linux-python.sh -B tests/browser/run.py --listen**. Die Prüfung umfasst Belege, die Mitgliedsakte, Mahnungen, Standortwechsel bei verspäteter Antwort, Postfilter und Lesebestätigung.

**Mitglieder-App 3.10** · `26_Verbindung_Browsertest.cmd` oder `sh linux-python.sh -B tests/browser/run.py --recovery`. Zwölf Prüfungen im isolierten Browser. Der Test unterbricht einen Aufruf vor dem Versand, verwirft nach dem Speichern die Antwort und liefert einmal eine unvollständige Bestätigung. Er prüft das Schließen und Wiederöffnen des Hinweises, den Abgleich nach Neuladen und die identische Wiederholung. Die Störung ist ausschließlich im temporären Testskript enthalten. Unter `--campaign`, `--workout` und `--operations` sind Vergleich, Vorlagen und Gerätebezug integriert. Ergänzend führt `27_App_Geraetewechsel.cmd` einen eigenen HTTP-Prozesstest aus.

**Mitglieder-App 3.9** · Je zwölf Prüfungen mit isolierten Daten. Unter Windows 22 für das Training, 23 für Gespräche, 24 für Gerätekopplung. Unter Linux jeweils einzeln mit `sh linux-python.sh -B tests/browser/run.py` und `--workout`, `--dialog` oder `--device` starten. Die Kopplungsprobe öffnet den zweiten lokalen Ursprung im gleichen Tab und setzt den Einmalcode über ein ausschließlich in dieser temporären Instanz ergänztes Testskript ein. Die Rückmeldung an den Testläufer besteht nur während des Tests. Den Test mit automatischem Skriptstart ausführen. Die Schichtvarianten sind in `--campaign` enthalten.

**Mitglieder-App 3.8** · `21_Mitgliederapp_Browsertest.cmd` oder `sh linux-python.sh -B tests/browser/run.py --member`. Zwölf Prüfungen vom Portal über den persönlichen Ausweis und Kurs bis zur intern geprüften und freigegebenen Antwort im richtigen Konto. Der Test wechselt die Rolle. Die Option `--member` allein ausführen, ohne `--devtools`. Die Optionen `--campaign`, `--operations` und `--analysis` prüfen zusätzlich Schichtserien, Reparaturabnahme und Berichtsstände. Für den Drucktest wird der tatsächliche Druckdialog durch eine Prüffunktion ersetzt.

**Studio-Liga 3.7** · `19_Kampagne_Browsertest.cmd` oder `sh linux-python.sh -B tests/browser/run.py --campaign`. Zwölf Prüfungen rund um Missionen, Spielzeit, Ziele und Übung.

**Monatsanalyse 3.7** · `20_Analyse_Browsertest.cmd` oder `sh linux-python.sh -B tests/browser/run.py --analysis`. Zwölf Prüfungen mit Kalenderplan, Wochenraster, Vergleich und Export. Die Betriebsprobe über `--operations` enthält zusätzlich die Geräteakte und die internen Antwortentwürfe.

**Studiobetrieb 3.6** · `16_Betrieb_Browsertest.cmd` oder `sh linux-python.sh -B tests/browser/run.py --operations`. Zwölf Gruppen im separaten Manager prüfen unter anderem EML, Postzuordnung, Aufgabenwechsel, Gerätedialog, Freigabe, Abschluss, Serie, Rollen und Standortwechsel.

**Ereignisse 3.6** · `17_Events_Browsertest.cmd` oder `sh linux-python.sh -B tests/browser/run.py --events`. Zwölf Gruppen prüfen Menü, Testprofil, Termin und Rücknahme, Eingang, automatische Filter und manuelle Fälle, Geräteverbindung, Kauf, Störung, Freigabe, JSON-Import und Standortwechsel. Beide Tests verwenden flüchtige Daten.

**Trainingsrunde 3.5.** `15_Training_Browsertest.cmd` oder `sh linux-python.sh -B tests/browser/run.py --training` startet zwölf Prüfungen mit temporären Daten. Die Proben steuern Stoßzeit, Plan, Besuchsverlauf, Betreuung, Sperre und Reinigung per Browser. Sie vergleichen die Rechnungen vorher und nachher, prüfen die Bilanz und öffnen ein Gerät aus der Auswertung. Im zweiten Standort müssen Gäste und Eingriffskosten fehlen. Bei der separaten Kartenprobe werden auch Gast- und Gerätetreffer, Kamera und eine synthetische Extrembelegung geprüft.

**Partnerprofil 3.4.** `13_Partner_Browsertest.cmd` oder `sh linux-python.sh -B tests/browser/run.py --partner` verwenden und das Fenster bis **8/8** im Vordergrund lassen. Die Probe prüft Kapri, den Aggregator mit Doppelscan, Wellpass-Karte und Leistungsende sowie Tageskarte, Teilrückbuchung von 321 Cent und Aufhebung, gesperrtes und gültiges Mandat. Alle Änderungen bleiben in temporären Testdaten.

Über `03_Simulator_Browsertest.cmd` oder unter Linux `sh linux-python.sh -B tests/browser/run.py --simulator` wird eine temporäre Testinstanz gestartet. Das Browserfenster bis zur Meldung **17/17** im Vordergrund lassen. Der Server beendet sich nach dem Ergebnis. Den abgeschlossenen Tab schließen.

Der erste Ablauf prüft 26 Eigenschaften einer separaten Karte, einschließlich der zehn Ziele, Zoom, Tastatur, Pause, Markierungen, Alarm und Animation. Drei Fälle prüfen den unbemerkten Zugang, die Verwaltungsaufgabe bis zum Abschluss, die Bewertung mit Studioreaktion und die Empfehlung als Probetraining. Weitere Abläufe prüfen den Einlass im Verwaltungsjournal, Spinde und Kurse, Testzahlung, Portal-QR, zwei Partnerfehler, Nottaste, Standorttrennung, Wiederholung, isolierte Abnahme und den eigenen Kartenrückgabe-Test. Drei neue Fälle laden Spielregeln, starten und pausieren den Zeitraffer, kontrollieren die Antwort des Testnetzes, den Erinnerungsentwurf und den Zahlungsausgleich aus der Verwaltung. Die Prüfungen bedienen die echte Oberfläche und vergleichen wichtige Ergebnisse mit dem Backend. Beide Testserver unterstützen den Parameter `--no-browser` für automatisierte Umgebungen.

# Browserprüfung mit fünf Testfällen

Im Projektordner ausführen. Windows 11 nutzt das mitgelieferte Python.

```powershell
.\runtime\python.exe -B tests\browser\run.py
```

Unter Linux mit Python 3.12 oder 3.13 und einem lokalen Browser starten.

```sh
python3 -B tests/browser/run.py
```

Der Befehl erzeugt für diesen Lauf eine frische temporäre Demodatenbank und startet den lokalen Anwendungsserver an einem freien Port auf `127.0.0.1`. Das Testskript lädt nur in dieser Instanz. Es benötigt keine zusätzlichen Pakete. Die reguläre Studio-Datenbank bleibt unberührt.

Den geöffneten Tab bis zum Ergebnis im Vordergrund lassen. Öffnet sich kein Browser, die angezeigte Adresse vollständig im Browser öffnen. Der Tab und das Terminal zeigen das Ergebnis. Der Server beendet sich nach Abschluss oder nach 120 Sekunden Wartezeit und entfernt den temporären Bestand. Exitcode 0 meldet fünf bestandene Prüfungen. Bei einem Fehler endet der Lauf mit Exitcode 1. Für einen neuen Durchlauf den Befehl erneut ausführen.

## Prüfumfang

1. Der Epassi-Gast bucht einen Kurs, sagt ab und stellt eine Serviceanfrage. Service prüft die Zuordnung zum richtigen Mitglied.
2. Der Gast verknüpft sein Testkonto, simuliert den App-Check-in und erzeugt einen QR-Code. Service prüft den Code zur simulierten Tarifzeit 12 Uhr und wiederholt den Scan. Nur der erste Versuch darf den virtuellen Türimpuls auslösen.
3. Das Wellpass-Mitglied erzeugt nach der Test-TAN einen neuen Code. Service verarbeitet die synthetische Kapri-Meldung mit ausbleibendem Türkontakt, klärt den Vorgang und prüft die Mengenansicht ohne Finanzbeträge.
4. Ein neues Mitglied registriert sich in Nord und schließt einen Vertrag über zwölf Monate ab. Der Test prüft den offenen Erstbeitrag von 64,80 € einschließlich Startgebühr, bestätigt die simulierte Kreditkartenzahlung und kontrolliert den bezahlten Status sowie den virtuellen Einlass per QR-Code.
5. Die Leitung öffnet eine fehlerhafte CSV-Datei. Geprüft werden Zeile, Feldmarkierung und Support-ID, der zugehörige Ablauf mit Rücknahme und Fehlercode sowie die Auslösung des JSON-Downloads. Der Test fängt den Download vor der Ablage ab und prüft die Exportantwort auf einen Testmarker und fremde Support-IDs.

Bei Rollenwechseln verwendet das Skript die Abmelde- und Anmeldefunktionen der Anwendung und füllt das Anmeldeformular aus. Es prüft die QR-Grafik auf Vorhandensein und übernimmt den Text aus dem zugehörigen Eingabefeld. Eine optische Dekodierung, Kamera, reale Tür und echte Partnerkonten sind nicht Teil dieses Tests.

## Entwicklertools und Automatisierung

Mit `--no-browser` die lokale Startadresse ausgeben lassen und in einem vorhandenen Browser öffnen. Die Prüfungen starten automatisch.

Mit `--devtools` wartet das Testfenster auf den manuellen Start. Auf der Anmeldeseite dieses temporären Testtabs die Browserkonsole öffnen und dieselbe Testdatei laden.

```js
import("/static/regression.js")
```

Beide Optionen lassen sich kombinieren. Die reguläre Anwendung stellt die Testdatei und den Rückmeldekanal nicht bereit. Die lokale Startadresse enthält ein kurzlebiges Geheimnis. Bitte nicht weitergeben oder in Testberichten speichern.

## Ferndienst und Original-Manager

`07_Ferndienst_Browsertest.cmd` oder `sh linux-python.sh -B tests/browser/run.py --night` prüft neun Schritte im Verbund einschließlich Fehlalarm, direkter Fallauswahl, zweier möglicher Zutritte, der Antwort durch ein Testmitglied, beider Rechnungsempfänger und Mahnentwurf. Für diesen Test erfolgt die Navigation zwischen Spielwelt und Verwaltung im selben Tab einer temporären Instanz.

Optional können die bisherigen fünf Verwaltungsabläufe mit den **Original-Webdateien des entpackten Pakets 0.1.1** gegen die Laborverwaltung getestet werden. Den Pfad zum alten Ordner mit dem Unterordner `web` angeben. Das alte Programm bleibt geschlossen. Die Prüfsummen in `tests/browser/manager-011.json` müssen für alle neun Dateien passen. Nur diese Dateien werden geladen. Testdaten entstehen in einem temporären Verzeichnis.

```powershell
.\runtime\python.exe -X utf8 -B tests\browser\run.py --manager-011 "C:\Test\Manager-011\ShapeMyGym"
```

```sh
sh linux-python.sh -B tests/browser/run.py --manager-011 ../manager/ShapeMyGym
```

Die Probe testet den Browserzugriff des alten Webclients auf den neuen Dienst. Der separat gestartete Server von 0.1.1 besitzt keinen Anschluss an das Labor.

## App-Pilot und eigene Daten ab 3.11

**28_Datenschutz_Browsertest.cmd** oder `--privacy` prüft zwölf Gruppen zu eigenen Daten, Exportauswahl, Löschantrag, unklarer Rückmeldung und freigegebenem Dialog. Der Test fängt die Dateiausgabe ab.

**30_App_Brueckentest.cmd** oder `--pilot` führt 28 Prüfungen in drei Abschnitten aus. Erst die Offline-Demo, dann die JavaScript-Aufrufe für Android und iOS mit je einer nachgebildeten Geräteantwort. Der isolierte Server nutzt die gebündelten Skripte und setzt nur im Test die Erlaubnis für den lokalen Ergebniskanal. Abdeckung von Ausweis, App-Wechsel, Rücktaste, Anmeldung, Kalender, Datenexport und Sitzungsende. Echte Geräte und Dateidialoge sind gesondert zu prüfen.

**--campaign** enthält nun auch den Export und erneuten Abgleich der Vergleichsreihen. Falsche Sollwerte, falsche Version und Standortwechsel werden geprüft.

## 3.12

Die Gruppen `--pilot` und `--workout` prüfen zusätzlich Intervallplanung, Pausen, Rundenauswertung, Wechsel zwischen Seiten, Offline-Grenzen, Zuordnung zur geöffneten Einheit und Doppelklick. Die Gruppe `--training` vergleicht Warteschlangen mit dem aktuellen Simulationszustand, merkt eine Gruppe, prüft den Zeitsprung und wechselt von Nord nach Sued. `--campaign` untersucht die Bewertung und einen isolierten Schichtversuch. Die Zahl der Gruppen bleibt gleich. Die einzelnen Abläufe enthalten zusätzliche Prüfbedingungen.

Alle Tests auf temporären Servern ausführen. Die Geräteabnahme der APK ist ein eigener Test. Die lokale Browserprobe umfasst weder den Android-Installer noch die Android Runtime oder das iOS-System.
