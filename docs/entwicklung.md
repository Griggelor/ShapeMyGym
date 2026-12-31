# Erweiterung zum Simulator

## Architekturplanung vom 30.12.2026

[Zielbild, Datenverantwortung und Ausfallproben](Architektur_Eigenbetrieb.md). Die unten beschriebenen Entwicklungsstände dokumentieren den bisherigen Aufbau.

## Stand 3.19

Die [neuen Module](ENTWICKLUNGSZIEL.md) sind über die vorhandene Manager-Sitzung erreichbar. Die Standortabfrage verwendet außerhalb der Spielwelt eine Lesetransaktion. Schreibaufträge durchlaufen eine gemeinsame SQLite-Transaktion. Vertragsvorschau und Bestätigung prüfen denselben Stand. Aufgaben, Monatsprotokolle, Mahnsperren und zurückliegende Pausen ergänzen den bestehenden Metadatenspeicher. Aufgaben, Verträge und Buchungen behalten ihre bisherigen Tabellen. Das [Gesamtreview](Konzeptreview319.md) beschreibt Upgrade, Grenzen und Rückweg.

## Stand 3.13

- **Trennung.** Die Verwaltung entscheidet über Zutritt, Tarif und Fall. `app/facility.py` speichert validierte Einstellungen. Die optionale Kopplung `facility.v1` transportiert nur die Standortregeln. Ältere Versionen verwenden die bisherigen Schichteinstellungen. Die Mitgliederhilfe verwendet vorhandene Nachrichtenwege.
- **Erfassung.** Der Gateway sammelt die für den Standort gewählten laborinternen Signale auf dem Anfragethread. `app/twin.py` verwirft nicht benötigte Felder, erzeugt ein Pseudonym und schreibt erst nach dem üblichen Commit der Labortransaktion. Ein Fehler im Spiegel unterbricht den Fachvorgang nicht. Eine Unterbrechung genau zwischen Fach- und Spiegelcommit kann eine Lücke hinterlassen. Die Anzeige des Verlustzählers allein ist kein Vollständigkeitsnachweis. Der Zwilling ist kein revisionssicheres Journal.
- **Wiedergabe.** Die Oberfläche `web/sim/twin.js` sortiert nach UTC, gruppiert nach Berliner Stunde und friert den Ausschnitt bei der Wiedergabe ein. `scripts/twin_compare.py` verwendet die Generationenprobe auf separaten temporären Beständen. Beide Durchläufe verwenden den gleichen Serverstand, derselbe Basisstand wird zweimal kopiert. Die Referenz verwendet in der Standardprobe denselben Quellstand. Ein abweichendes Vergleichspaket muss separat bereitgestellt werden.
- **Abnahme.** `scripts/twinprobe313.py` prüft Aktivierung, Standortgrenze, Einwegeingang, Schalter und Wiederherstellung. `scripts/twin_feed.py` verarbeitet eine Datei oder fortlaufend zeilenweise vorbereitete Pakete. Die Definitionen in `app/twin.py` und **docs/Zwilling-Eingang.schema.json** müssen bei neuen Kanälen gemeinsam erweitert werden. Die App-Bündel werden mit `scripts/mobile_assets311.py` neu generiert und mit `--check` geprüft.

**Partnerprofile ab 3.3.** `app/partner_manager.py` teilt Verträge, Zutrittsregeln, Rechnungen und Journal mit dem bisherigen Manager. `app/partner_profile.py` bindet die gewählten Testdienste. `app/partner_webhook.py` trennt den Eingang für Zahlungsrückmeldungen vollständig von der Oberfläche. `app/mollie_api.py` und `app/wellpass_api.py` enthalten die gemeinsamen Clients. `app/kapri_api.py` prüft CLOUD-Ereignisse. [Konfiguration und Grenzen](partnerprofile33.md).

| Baustein | Verantwortung |
|---|---|
| `app/sim_events.py`, `web/sim/events.js` | [Quellen, Profile und Zeitplan](studio36.md), synthetische Post, Zustände und anonyme Messintervalle |
| `app/operations.py`, `app/occupancy.py`, `web/operations.js` | [Betrieb](betrieb36.md), Rollen, Termine und Kennzahlen im eigenständigen Manager |
| `app/sim_build.py` | [Investitionen, Plätze und Reihenfolge](ausbau36.md) ohne Rechnungswirkung |
| `app/sim_training.py` | Besuchsphasen, Stationen, Wartelisten und Eingriffe im Standort. [Verträge und Zeitmodell](training35.md) |
| `app/sim_season.py` | Saison, [Kennzahlen](saison35.md), Modellwerte und kontrollierte Wiederkehr. Kein Eintrag im Rechnungsjournal. |
| `web/sim/training.js`, `training.css` | Gastdetails, Verlauf, Stationen und Bilanz aus der bestätigten Welt. |
| `web/sim/world.js` | Eigenständige Pixelgrafik, Bewegung, Eingabe, Kamera, Belegungsmarker. Keine Geschäftsentscheidungen. |
| `web/sim/game.js`, `ui.js`, `editor.js` | Bedienung, Zustandsabruf, Übungsfolgen, Berichte. Schriften DM Sans, DM Mono und Space Grotesk mit beiliegenden OFL-Texten. |
| `app/sim_engine.py` | Spieluhr, Zeitkontext, Ankünfte, Tageswechsel, Bewegungen, Messwerte und Ereignisse je Standort. |
| `app/link_protocol.py`, `app/link_server.py`, `app/link_manager.py` | [Laborvertrag](kopplung32.md), Verbindungsprüfung, Sitzungstrennung und Wiederanlauf. |
| `app/link_trial.py`, `scripts/generationstest.py` | Prüfungen im ausgewählten Manager sowie Vergleich mit der Referenz. |
| `app/lab.py`, `app/manager_node.py` | Sitzungen, Prozesskommunikation und Koordination von Spielwelt und Verwaltung. |
| `app/lab_store.py`, `labor_restore.py` | Vorbereitung, Quittung, Wiederanlauf und Offline-Import. |
| `app/sim_life.py`, `web/sim/life.js` | Schicht, Vorfälle, soziale Effekte, Bewertung und Folgen. |
| `app/providers*.py` | Testpartner, Journal, HTTP und Webhook-Adapter. |
| `app/sim_billing.py` | Musterfall, Testmandate, Warteschlangen, Abstimmung mit dem Finanzjournal. |
| `web/sim/play.js`, `play.css` | Steuerung, Kundenmix, Dateiprofile, Bericht und Direkteinstieg ins Mahnwesen. |
| `app/simulator.py` | Spielzustand und Gerätemodell, Konfiguration, Beobachtung von Verwaltungsscans, Wiederholschutz. |
| `app/sim_actions.py` | Fachadapter für Zutritt, Portal, Beiträge und Kursbuchung. |
| `app/sim_cases.py`, `app/sim_custom.py` | Fester Katalog und beschränkter Ablaufeditor auf Wegwerfdatenbanken. |
| `scripts/sim_client.py` | Lokaler Beispielclient für den getrennt aktivierbaren JSON-Kanal. |

Die [Architektur des Labors](labor3.md) beschreibt die drei Prozesse, die Speichergrenzen, die Quittung und den Wiederanlauf. Die Verwaltung behält Schema 1 und ihre bisherigen Fachmodule. Spielwelt und Partner verwenden je ein eigenes SQLite-Schema mit eigener Anwendungskennung. Das Labor prüft jede Änderung über eine Sitzung oder den internen Taktgeber.

Über `build(...,simulator=True)` wird der Verbund gestartet. Nur für Regressionsprüfungen stehen der interne Dienst `Service(...,simulator=True)` und `isolated_test=True` zur Verfügung. Am normalen Simulatorstarter sind diese Optionen nicht wählbar. Katalog und eigene Testfolgen der Oberfläche starten ein temporäres getrenntes Labor ohne laufende Uhr. Das beschränkt die Auswirkung von Testaktionen auf den jeweiligen Fall.

# Architektur der eigenständigen Verwaltung

## Aufbau

Die Anwendung nutzt einen lokalen Python-Prozess. Er liefert die Browserdateien aus und verarbeitet JSON-Anfragen. Jede Fachaktion läuft in einer eigenen SQLite-Verbindung. Der gemeinsame Standort- und Rollencheck steht vor dem Modulaufruf. Der MCP-Server läuft als getrennter Prozess, kommuniziert über stdin und stdout und benutzt die freigegebenen Werkzeuge aus demselben KI-Modul.

| Datei oder Verzeichnis | Verantwortlichkeit |
|---|---|
| `studio.py` | Befehlszeile, Datenbankauswahl, Instanzsperre, Browserstart und Lebensdauer des Zeitgebers |
| `app/server.py` | HTTP an 127.0.0.1, Startschlüssel, Sitzung, Berechtigungen und Sicherung |
| `app/diagnostics.py` und `app/errors.py` | Positivlisten für technische Ereignisse, Support-IDs und sichere Kundentexte |
| `app/db.py` und `app/common.py` | Erstaufbau, Version 1, Beispieldaten, Zeit und Standortbindung |
| `app/studio.py` | Mitglieder, Tarifversionen, Vertragsregeln, Kurse, Aufgaben und Import |
| `app/finance.py` und `app/scheduler.py` | Nebenbuch in Cent, Fälligkeit, Rückgabe, SEPA-Simulation und Mahnstufen |
| `app/finance_mollie.py` | Getrennter Testclient für absichtliche Testaufrufe |
| `app/access.py` | Zutrittsrecht, Einmalcodes, Partnerprüfungen, Ereignisse und Berichtsdifferenzen |
| `app/ai.py` und `mcp_stdio.py` | Lesewerkzeuge, Freigaben, Kostenlimits, Tagesbericht und gemeinsamer MCP-Zugriff |
| `web` | HTML, CSS, Module in JavaScript ohne CDN, Paketmanager oder Build-Schritt |
| `restore.py` | Dateisperren, Offline-Sicherung, Schema- und Integritätsprüfung, Austausch und Widerruf von Zugängen |

Die Startadresse enthält einen Sitzungseinstieg im URL-Fragment. Der Browser entfernt das Fragment aus der sichtbaren Adresse und speichert es im jeweiligen Tab. Die lokale API prüft Host, Origin, Inhaltstyp und Startschlüssel. Nach der Anmeldung wird zusätzlich eine Sitzung für sechs Stunden benötigt. Ein geändertes Kennwort oder deaktiviertes Konto beendet bestehende Berechtigungen beim nächsten Aufruf. Demokonten sind für geführte Tests ohne Passwort verfügbar. Betriebssystemzugriff auf den Datenordner bleibt eine eigene Vertrauensgrenze.

Die Oberfläche ruft `POST /api` mit `op`, `_site` und den jeweiligen Eingabefeldern auf. Die Fachoperationen stehen in den Funktionen `handle` der Module. GET liefert nur die Startseite und die bekannte Liste statischer Dateien. Dieses interne API hat keinen Versionsvertrag für Fremdsoftware. Der vorgesehene lokale KI-Zugang ist MCP über stdio.

## Technische Entscheidungen

- Beträge sind ganzzahlige Cent. Datumsgrenzen richten sich nach Europe/Berlin, Ereigniszeitpunkte nach UTC. `app/Berlin.tzif` liefert die Zeitzone auch ohne Systemdatenbank. Die Datei bei geänderten Zeitzonenregeln aktualisieren.
- SQLite im WAL-Modus, Fremdschlüssel pro Verbindung und Schreibtransaktionen mit `BEGIN IMMEDIATE`. Getrennte Datenbanken für Demo und leeren Testbetrieb. Nur eine Studioinstanz pro Datei. Der MCP-Host greift nebenläufig auf dieselbe Datei zu. Dateifreigaben und Cloud-Ordner sind ungeeignet.
- Der erste Stand erstellt Schema 1 in einer leeren Datenbank. Die Einrichtung ist wiederholbar. Eine fremde Versionsnummer oder ein unpassender Modus wird abgewiesen. Vor dem ersten Schemawechsel versionierte Migration mit vorheriger Sicherung, Datentest, altem Referenzschema und Rückweg ergänzen.
- Verträge tragen eine Abschlussreferenz zur Erkennung von Wiederholungen und eine Kopie der Preise. Eine Rolle für Zahlung oder Vertrag ist ein Name am Vertrag. Eigene Identitäts- und Zahlungskonten für Dritte bleiben offen.
- Einmalcodes gelten 60 Sekunden. Das Backend bewertet den Vertrag beim Erzeugen und beim Scan. Netzwerkbesuch, Zugangsentscheidung, Türkontakt und spätere Gutschrift sind getrennt. Unklare Ausgänge bleiben Prüffälle.
- Ein lokales Sprachmodell darf höchstens ein zugelassenes Lesewerkzeug wählen. Es erhält keine direkte SQL-Schnittstelle. Ein Vorschlag führt nach menschlicher Bestätigung zu einer internen Prüfaufgabe. Geldbewegungen und Türbefehle liegen außerhalb der KI-Werkzeuge.

## Technische Diagnose erweitern

Für Eingabefehler `ensure` oder `AppError` mit einem festen, handlungsorientierten Kundentext und einem stabilen Code verwenden. Ein optionaler Feldname und eine Zeilennummer ermöglichen die Markierung im Browser. Keine Eingabewerte, fremden Fehlertexte, Zugangsdaten oder URLs interpolieren. Neue Codes, Vorgänge und Feldnamen in den Positivlisten von `app/diagnostics.py` ergänzen. Unbekannte Kategorien werden verworfen oder auf feste Ersatzwerte abgebildet. Neue Probleme mit künstlichen Markierungen im HTTP-Fehler, Diagnosespeicher und Export prüfen.

Der lokale Server bindet eine Diagnose an den synchron bearbeitenden Thread. Der Tageslauf und die Schnittstellenprozesse erhalten eigene Kennungen. Diese Zuordnung muss bei einer späteren Umstellung auf asynchrone oder verteilte Verarbeitung neu geprüft werden. Der getrennte Diagnosespeicher ist ein entbehrlicher lokaler Zwischenspeicher. Er enthält keine fachlichen Migrationsdaten. Bei beschädigtem Diagnosebestand das Programm schließen und den Diagnose-Unterordner separat aufbewahren. Der nächste Start erzeugt den Ordner neu.

## Testbefehle aus dem Projektordner

```sh
python3 -X utf8 -B scripts/check_portable.py
python3 -X utf8 -B -m unittest discover -s tests -v
python3 -X utf8 -B tests/browser/run.py
python3 -X utf8 -B studio.py --no-browser --port 0
```

Für ein optionales Fremdclient-Experiment steht `scripts/check_mcp_sdk.py` bereit. Es benötigt eine getrennte Entwicklungsumgebung mit MCP-Python-SDK, siehe KI-Handbuch. Normale Installation, Selbsttest und Browserprüfung kommen ohne dieses SDK aus.

## Komponenten und Herkunft

Bei Änderungen an einzelnen Modulen gilt die [Privatlizenz](../LICENSE.md) auch für enthaltene geschützte Teile von ShapeMyGym. Eigene Anpassungen für die persönliche Nutzung sind erlaubt. Die Privatlizenz gestattet keine Veröffentlichung eigener Programmpakete. Beim Einbinden neuer Fremdkomponenten deren Herkunft und Bedingungen prüfen und die [Übersicht](../DRITTKOMPONENTEN.md) mit den zugehörigen Lizenztexten aktualisieren.

Die private portable Ausgabe verwendet CPython 3.13 für Windows x64, native Erweiterungen und zugehörige Bibliotheken einschließlich SQLite, OpenSSL, libffi und Microsoft-Laufzeit.

Der kleine eigene Konsolenstarter in `scripts/winmain.S` übergibt die Unicode-Befehlszeile an `Py_Main`. `scripts/build_launcher.py` baut ihn mit GNU Binutils auf einem x86-64-Linux-System und ersetzt dabei `runtime/python.exe`. Die Datei ist unsigniert. `runtime/python313._pth` begrenzt den Python-Suchpfad auf die ZIP-Bibliothek, das Laufzeitverzeichnis und den Projektordner.

`runtime/python313.zip` enthält eine auf die Anwendung begrenzte Python-Standardbibliothek aus CPython 3.13.5 unter Debian. Sie enthält keine Paketinstallation. Die native Laufzeit und diese Python-Dateien haben unterschiedliche Patchstände. Der Nachbau unter Linux prüft die Imports und Anwendungslogik, die statische PE-Prüfung prüft lokale Importnamen. Für allgemeine Python-Programme oder für eine externe Distribution ist diese Zusammenstellung nicht vorgesehen. Vor einer Weitergabe die Laufzeit aus einem einheitlichen, verifizierten offiziellen Windows-Build erzeugen, die Weitergaberechte insbesondere der Microsoft-Komponenten prüfen und den neuen Stand unter Windows testen.

Lizenztexte und Hinweise stehen in `runtime`, daneben für den QR-Encoder und die Zeitzonendaten in `app/vendor`. Die privaten Planungsdokumente und der Laufzeitordner bleiben aus Git ausgeschlossen.

## Erweiterung ab 3.6

Der Manager bietet beim Verbindungsaufbau optional `operations.v1` an. Der Laborvertrag v1 mit seinen Pflichtmerkmalen und die vorhandenen Partnerpfade bleiben bestehen. Die Zusatzfunktionen laufen über `dispatch` und dieselben freigegebenen `ops.*`-Aufrufe wie in der eigenständigen Verwaltung. Ohne das Merkmal kann ein älterer Manager den Basiskatalog verwenden. Neue Post- und Technikfunktionen erfordern den passenden Manager. Während eines Vergleichs die Verbindung deshalb vorab prüfen. Die zweistufige Sicherung schließt die lokalen Quellen und die Betriebsdatensätze ein.

- `sim.state.events36` enthält `revision`, `supported`, `settings`, Szenen, Mailvorlagen, Queue und Quittungen. `sim.life` mit `cmd=event_settings` erfordert eine angehaltene Uhr, die aktuelle Revision, die vollständig bearbeiteten Einstellungen und `cancelArrivals`. Einstellungen des Spielmodus können die Revision ebenfalls verändern. Ein veralteter Entwurf muss neu geladen werden.
- `event_fire` nimmt `type` aus `scene` und `mail`, einen zugehörigen Schlüssel `kind` und `delay` in Minuten. `event_cancel` entfernt über `seq` genau einen künftigen Eintrag. Immer eine eindeutige `request_id` aus 12 bis 64 Buchstaben, Ziffern, Bindestrichen oder Unterstrichen senden. Gleicher Auftrag mit gleicher Kennung bleibt wiederholsicher.
- Die Zählerquelle sammelt zeitlich verdichtete Intervalle bis zur Speicherung. Pakete bis 256 Intervalle laufen innerhalb der Spieltransaktion. Das Zählermodul prüft Zeiträume und Widersprüche unabhängig vom Absender. Die Oberfläche nutzt ausschließlich vom Manager berechnete Monatswerte.
- Ein Gerät meldet seinen technischen Zustand bei erster Verbindung und jeder Änderung. `ops.devices` hält die Abfrage der Sperren frei von Auftragsnotizen. Änderungen über `ops.signal` oder `ops.release` werden bei aktivierter Schnittstelle zurückgespielt. Ein vorübergehender Kursausfall durch fehlende Kursleitung bleibt auf den Spielbetrieb begrenzt.
- Pragmatische Grenze der lokalen Version ist der JSON-Speicher in `meta` pro Objekt mit eigener Historie. Vor großem Livebetrieb sind Datenvolumen, Indexierung, Zugriffsgrenzen, Postarchiv, Löschprozesse und Warteschlangen mit realistischen Lastprofilen zu prüfen.

## Erweiterung ab 3.7

Die Studio-Liga in `app/sim_campaign.py` berechnet Fortschritt aus vorhandenen Spielwerten. `app/lab.py` koordiniert Ereignisse und Spielzeit. `web/sim/campaign.js` stellt die vom Server ermittelten Ziele dar. Die Verwaltung benötigt weder Missionsnamen noch Startwerte oder Spielregeln. In Gegenrichtung erreicht die technische Sperre aus einem negativen Bericht bei aktivierter Geräteübertragung den betroffenen Trainingsplatz.

Der Manager speichert seine eigenen Geräteakten und Entwurfsfassungen in `app/operations.py`. `app/analysis.py` liest die Fachbestände je Standort. Die Darstellung in `web/analysis.js` darf dieselben Berichte rollenabhängig als JSON exportieren. Die bestehenden Datensätze werden ergänzt, ohne Änderungen am SQL-Schema zu verlangen. Der unabhängige Eingang in `app/intake.py` nutzt die Manageroberfläche über HTTP. Quittungen ermöglichen die erneute Zustellung nach einem Absturz. Er ist im Paket auf die lokale Testumgebung begrenzt.

### Reproduzierbare Schicht über drei Prozesse

Alle folgenden Proben legen Wegwerfdaten an. Im entpackten Paket starten und lokale Testprozesse vollständig auslaufen lassen. Unter Windows `sh linux-python.sh` durch `runtime\python.exe` ersetzen.

```sh
sh linux-python.sh -B scripts/eingangsprobe37.py
sh linux-python.sh -B scripts/betriebsschicht37.py
sh linux-python.sh -B scripts/betriebsschicht37.py --manager "../Version 3.6/ShapeMyGym"
```

Für den letzten Aufruf den Pfad zu einem separat entpackten, vertrauenswürdigen Paket anpassen. Der ältere Manager legt die Anfrage und die Zuordnung an. Der aktuelle Manager übernimmt Versionierung, Öffnungszeiten, Prüfung und Sperre. Nach einem weiteren Neustart werden bereits bestätigte Schreibvorgänge wiederholt. Eine technische Freigabe und ein Mailabschluss schließen die Probe ab. Die Prüfung erwartet 180 Messminuten bei sechs offenen Stunden, 35 Minuten Sperre, 125 Euro Berichtskosten, zwölf Minuten bis zur Zuordnung und 47 Minuten bis zum Abschluss. Rechnungen bleiben durch die Berichtskosten unverändert. Die Kontrollabfragen für Sued dürfen keine Vorgänge aus Nord anzeigen.

Für neue Anbieteradapter gilt weiterhin der separate Nachweis am zugelassenen Testsystem. Weder der Dateieingang noch ein erfolgreicher Generationsvergleich beweist eine Produktivkopplung.

## Erweiterung ab 3.8

Die eigenen Vorgänge des Mitglieds stehen in `app/member.py`. Die Ansicht `web/member.html` fordert nur diese Projektion und den vorhandenen QR-Vorgang an. Ein neuer Versionszähler in `app/studio.py` verhindert, dass die App einen durch eine andere Buchung veränderten Platz ungefragt übernimmt. Bei mobilen Nachrichten speichert der Manager die Zuordnung zum ursprünglichen Mitglied unabhängig von dessen Mailadresse. Die Trennung von interner Fassung und veröffentlichter Antwort ist serverseitig verbindlich. [Mitgliederschnittstelle](mitglied38.md)

Für Reparaturen nutzt `app/operations.py` die vorhandene technische Sperre und Auftragsgeschichte. `app/analysis.py` wertet Reparaturzeiten und Nacharbeit je Standort aus. `app/reports.py` speichert ausdrücklich bestätigte Monatsstände. `app/sim_shifts.py` orchestriert ausschließlich in der Simulation die Ereignisse. Weder der Zeitplan noch seine Ziele werden dem Manager als Spielwissen übergeben. Die vorhandenen Tabellen und der gesicherte Metadatenspeicher bleiben erhalten.

Die beiden Programme `scripts/schichtvergleich38.py` und `scripts/mitgliedsprobe38.py` erzeugen eigene Datenverzeichnisse und sprechen die lokalen Dienste über ihre regulären Schnittstellen an. Die erste Probe vergleicht zwei kontrollierte Läufe. Die zweite prüft Kursbuchung, Meldung, technische Abnahme und Sichtbarkeit einer Antwort über einen Neustart hinweg. Für eigene Vergleiche den Ausgangsstand getrennt sichern. Ein älterer Manager darf auf einem neuen Stand die erweiterten Sperren und Postfachrechte nicht ersetzen.

## Erweiterung ab 3.9

Der getrennte Manager erzeugt auf Anforderung einen zweiten HTTP-Ursprung. `app/mobile.py` begrenzt die Operationen, ordnet die kurzlebige Gerätesitzung der Portalanmeldung zu und reicht die Anfragen zur normalen Berechtigungsprüfung weiter. Die Simulation, die Mitarbeiterfunktionen und die Partnerprofile haben dort keine Routen. [App-Zugang](app39.md) · [Schnittstelle](Mitglieder-App.openapi.json)

`app/member_calendar.py` erzeugt einen einzelnen Kalendertermin. `app/workout.py` speichert Übungen, Pausenzeiten, Historie und Vergleichswerte im bisherigen Managerbestand. `app/member.py` und `app/operations.py` führen die öffentliche Unterhaltung und interne Arbeitsfassung getrennt. Das Datenbankschema bleibt erhalten. Vor einem Versionswechsel geschlossene Testsicherungen aufbewahren. Alte Manager nur mit getrennten Kopien vergleichen.

`app/sim_replay.py` verarbeitet drei vorgegebene Schichtpläne und die zeitlich zugeordneten Aktionen in temporären Welten. Die Darstellung liest Momentaufnahmen. Der Manager enthält keine Auswertung der Spielentscheidungen. Die Abnahme verwendet `scripts/schichtprobe39.py` und `scripts/mobileprobe39.py`. Beide sind aus dem entpackten Hauptordner aufrufbar. Die Kopplungsprobe braucht keine aktive Benutzersitzung.

## Erweiterung ab 3.10

Die Kontrollfunktionen in `app/mobile.py` bleiben im Manager. `app/member_session.py` prüft das an die Sitzung gebundene Mitglied und verwendet Quittungen aus der vorhandenen Datenbank. Die mobile Ansicht ruft nur den Belegstatus ab. Die Testunterbrechung wird im gesonderten Browserlauf über `tests/browser/recovery_test.js` eingebracht. [App-Transport und Tests](app310.md) · [Trainingsauswertung](training310.md)

`ops.serviceLink` verknüpft Meldungen mit einer konkreten Aufgabe und deren damaligem Gerät. Das Labor übernimmt Änderungen über die vorhandene technische Schnittstelle. [Serviceprüfung](service310.md)

`app/sim_capture.py` und `web/sim/variants.js` gehören zur Simulation. Die Übernahme bezieht sich auf die dokumentierten Entscheidungen einer regulären Serie. Es wird keine Kundendatenbank an eine andere Managergeneration übergeben. [Schichtvarianten](schichten310.md)

## 3.11 · 27.12.2026 · Manager 0.10.0

- Laborprotokoll 1 und Partnerschnittstellen unverändert. Die vier zusätzlichen Wege der Mitglieder-API liegen im separaten lokalen Eingang des Managers. Zugang, Beleg und Kontobindung bleiben Aufgabe der Verwaltung. Der Simulator kennt keine Gerätekennwörter oder Antragsoberfläche.
- Neue App-Quellen für Android und iOS. Gemeinsame Ressourcen aus web, eigene Testdaten aus einer temporären Datenbank, ein eingeschränkter QR-Zeichner und ein statischer Abgleich über drei identische Dateisätze. Das Archiv enthält die Entwicklungsprojekte samt Tests und die sofort lauffähige Browser-Demo.
- Das bestehende Metadatenmodell speichert Antrag und Beleg in der Transaktion der Mitgliederpost. Es ist keine Datenbankschemamigration erforderlich. Der Export enthält nur die explizit gewählten Bereiche. Ein Löschantrag löst keine automatische Daten- oder Vertragsänderung aus.
- Schichtsammlungen liegen als lokale Dateien vor. Ergebnisse werden erst nach dem Neuberechnen und Vergleichen aller Varianten übernommen. Einzeldateien bleiben lesbar.
- Abnahmeplan mit zwei Laufzeiten, echter TLS-Probe, zwei App-Verträgen, getrennten Prozessen, drei Browserbreiten und zwei Simulatorgenerationen. Einzelheiten und Grenzen im [aktuellen Rundgang](studio311.md), [App-Vertrag](app311.md) und im Paketstatus.

## Entwicklungsrunde 3.12

- **Simulation** · `web/sim/wait.js` ordnet die bestätigten Besuche nach Wartezeit. `training.js` steuert den Reiter und die Auswahl, `world.js` zeichnet die Marker. Die Besuchskennung enthält Mitglied, Vertrag und Ankunft. Die Marke wird bei Standortwechsel und zurückgesetzter Zeit verworfen.
- **Vergleich** · `web/sim/variants.js` und `replay.js` bewerten Läufe, isolieren eine Maßnahme und suchen die erste abweichende gemeinsame Messung. `scripts/sammlung312.py` erzeugt den Bericht `studio.collection-check.1` aus den bestehenden Sammlungen. [Definition und Beispiele](simulator312.md).
- **Mitgliederzugang** · `web/interval.js` verwaltet den Timer im Speicher. Die bestätigte Übernahme verwendet die bestehende Tagebuchfunktion mit Auftragsschlüssel und Revision. Der Server erhält keine Spielparameter oder automatischen Timerbuchungen. `app/mobile.py` liefert die beiden neuen statischen Ressourcen. Die Schnittstellenversion bleibt bestehen.
- **Native Projekte** · Gemeinsame Ressourcen in Vorschau, Android und iOS. Die verbundene Android-App bleibt vom eingeschränkten Host `mobile/android-offline` getrennt. Das mobile Projekt verwendet die aktualisierten Versionskennungen. [Bau und Abgrenzung](host312.md).
- **Regression** · `tests/test_host312.py`, `tests/test_apk312.py` und `tests/test_sammlung312.py` ergänzen die Fachtests. Die Browsergruppen Training, Schichtstudio, Pilot und Tagebuch enthalten neue Prüfungen. Für diese Erweiterungen war keine Datenmigration nötig.
