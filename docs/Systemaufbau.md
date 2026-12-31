# Systemaufbau und Datenflüsse

**ShapeMyGym 3.27.0 · Manager 0.26.0**

Der Startmodus bestimmt, welche Prozesse laufen und welcher Datenbestand sich ändert. Am Einzelplatz bedient ein Python-Dienst die Verwaltung und das Mitgliederportal. Im Labor arbeiten Spielwelt, Manager und Testpartner zusammen. Die Testzentrale hat eine eigene Einrichtung für den überwachten Betrieb.

[Projektübersicht](../README.md) · [Funktionen und Startwege](Funktionen.md) · [Modulverzeichnis](MODULVERZEICHNIS3223.json) · [Tests](Tests.md)

## Vier Anwendungsbereiche

| Bereich | Verantwortung | Einstieg in den Quellcode |
| --- | --- | --- |
| Verwaltungsfrontend | Die Rolle bestimmt die Navigation. Die Oberfläche erfasst Eingaben, zeigt Vorschauen und holt Bestätigungen ein. | [Navigation und Ansichten](../web/main.js), [Anfragen](../web/shell.js), [Empfang](../web/reception.js) |
| Backend | Der Dienst prüft Sitzung und Standort. Die Fachmodule prüfen Rechte und Geschäftsregeln und speichern die Ergebnisse. | [HTTP und Fachaufrufe](../app/server.py), [Verträge](../app/vertrag319.py), [Zutritt](../app/access.py), [Beiträge](../app/finance.py) |
| Simulator und digitaler Zwilling | Die Spielwelt steuert Zeit, Gäste, Geräte und Vorfälle. Der Laboradapter übermittelt Fachaufträge an die Laborverwaltung. Der [Zwilling](zwilling313.md) macht die Ereignisse auf einer Zeitachse vergleichbar. | [Labor](../app/lab.py), [Spieluhr](../app/sim_engine.py), [Besuche](../app/sim_actions.py), [Darstellung](../web/sim/world.js) |
| Mitglieder-App | Mitglieder sehen eigene Ausweise, Kurse, Trainingsdaten und Nachrichten. Die Offline-Vorschau enthält feste Beispiele. | [Mitgliederansicht](../web/member.js), [App-Zugang](../app/mobile.py), [Schnittstelle](Mitglieder-App.openapi.json) |

Die [Auslieferungslisten](../app/webassets3223.py) umfassen 34 Dateien für die Verwaltung, 30 für die Spielwelt und 16 für die Mitgliederansicht. Vier Dateien teilen sich Verwaltung und Mitgliederansicht. Die Listen legen fest, welche Dateien ein Dienst ausliefert. Für die Freigabe einer Aktion ist das Backend zuständig. Am Einzelplatz lädt derselbe Dienst Verwaltung und Mitgliederansicht. Der gemeinsame Laborstart ergänzt die Spielwelt. Nur der getrennte Simulator beschränkt sich auf die 30 Labordateien.

### Was passiert beim letzten freien Kursplatz?

Das Mitglied kann im Portal oder in der gekoppelten App buchen. Für beide Zugänge entscheidet der Server über denselben Kursbestand. Kommen zwei Anfragen gleichzeitig an, bestätigt er eine Buchung. Das andere Mitglied kann anschließend die Warteliste wählen. Storniert der Empfang die erfolgreiche Buchung, rückt das wartende Mitglied nach. Ein Kurs mit derselben Kennung im getrennten Simulator bleibt unverändert. Die [Architekturprobe](../scripts/architekturprobe.py) prüft genau diesen Ablauf für beide Standorte.

Die [statische Produktseite](../site/index.html) führt den Ablauf mit Beispieldaten vor. Sie gehört zu keinem der laufenden Dienste.

## Einzelplatz und Mitgliederportal

Beim Start wählt [studio.py](../studio.py) die Datenbank, setzt die Instanzsperre und öffnet einen lokalen HTTP-Dienst auf `127.0.0.1`. Standardmäßig vergibt das Betriebssystem den Port. Die Startadresse enthält eine private Kennung. Im Browser führt `/` zur Verwaltung und `/mitglied` zur Mitgliederansicht.

### Vom geänderten Studionamen zum gespeicherten Profil

1. Die Leitung bestätigt die Änderung. Das Frontend sendet einen JSON-Aufruf an `POST /api/v1`. Der [Verwaltungsvertrag](Verwaltungsvertrag325.md) unterstützt auch `POST /api` für ältere Fenster. Die Aktion `studio.profileSet` enthält unter anderem den Standort, die erwartete Profilversion und eine Vorgangskennung.
2. [Service.request und Service.context](../app/server.py) öffnen eine SQLite-Verbindung und prüfen Sitzung, Kontoversion, Freischaltung und Standortberechtigung. [Die Profilverwaltung](../app/facility.py) verlangt die Rolle Studioleitung und prüft den Entwurf gegen die [Feldregeln](../app/settings322.py).
3. Haben zwei Personen dieselbe Version geöffnet, kann die zweite eine inzwischen gespeicherte Änderung nicht mit ihrem veralteten Entwurf überschreiben. Sie muss die aktuelle Fassung laden und erneut prüfen.
4. Bei Erfolg schreibt der Dienst Profil, Verlauf, Quittung und Journaleintrag in derselben Transaktion. Eine identische Wiederholung mit derselben Vorgangskennung erzeugt keine weitere Version. Verwenden zwei unterschiedliche Aufträge dieselbe Kennung, weist der Dienst den Konflikt zurück.

Der [Tageslauf](../app/scheduler.py) prüft beim Start und anschließend im Abstand von 60 Sekunden, ob je Standort Beiträge zu verarbeiten sind. Er läuft, solange der eigenständige Verwaltungsprozess aktiv ist. Die [Geschäftsuhr](../app/common.py) verwendet Berliner Ortszeit. Der Simulator kann für eine einzelne Anfrage eine Spielzeit setzen.

### Welche App spricht mit welchem Dienst?

| Zugangsweg | Verbindung und Berechtigung |
| --- | --- |
| [Offline-Vorschau](../mobile/Vorschau/index.html) und Android-Offline-Demo | Nutzen eingebettete Beispieldaten. Ein Training verändert keinen Managerbestand. |
| App-Vorschau im Mitgliederportal | Verwendet die Mitgliedersitzung und `/api/v1` desselben Managers. Eine Meldung erreicht dort den Posteingang des Studios. |
| [Gekoppelter Browser und mobile Pilotprojekte](app311.md) | Ein eigener lokaler App-Port begrenzt die Aktionen auf festgelegte `/v1/`-Routen. Die Direktanmeldung mit Kennwort und die verbundenen Plattformprojekte benötigen den lokalen HTTPS-Testzugang. |
| [Mitgliederplatz im Testverbund](app319.md) | Der PC-Starter verbindet sich über ein freigegebenes Geräteprofil mit der Zentrale. Der Teamdienst stellt dafür eigene `/v1/app/`-Routen bereit. Das Geräteprofil gehört zum PC-Test. |

Der [Generator](../scripts/mobile_assets311.py) ergänzt die gemeinsame Webansicht um Dateien für die Demo. Die [App-Anleitung](Mobil323.md) erklärt, wie Vorschau, Android- und iOS-Projekt auf denselben Stand gebracht werden.

## Gemeinsamer Laborstart

Bei `python -B studio.py --simulator` startet der Simulator einen eigenen Managerprozess. Dieser bindet einen lokalen Testpartner ein. Das Diagramm zeigt die drei Prozesse und die Datenbanken eines Spielstands. Die Verwaltungsdemo bleibt außerhalb dieses Ablaufs.

```mermaid
flowchart TD
    UI["Browser mit Spielwelt und Verwaltung"]
    SIM["Simulator und Spieluhr"]
    MGR["Manager im Labor"]
    PART["Lokaler Testpartner"]
    WORLD[("Gäste, Räume und Ereignisse")]
    DATA[("Verträge, Zutritt und Belege")]
    BOOK[("Testkonten und Zahlungsstatus")]
    UI <-->|HTTP und JSON| SIM
    SIM <-->|Fachauftrag und Ergebnis| MGR
    MGR <-->|Anfrage und Rückmeldung| PART
    SIM --> WORLD
    MGR --> DATA
    PART --> BOOK
```

Der [Simulator](../app/lab.py) und der [Managerprozess](../app/manager_node.py) tauschen beim gemeinsamen Start JSON-Nachrichten über die Standardein- und -ausgabe aus. Die [Testpartner](../app/providers.py) nutzen lokales HTTP. Der [Schnittstellenauszug](Partner-Labor.openapi.json) beschreibt ausgewählte Zahlungs- und Firmenfitnessvorgänge.

Beim [getrennten Start](ansichten32.md) wartet der Simulator auf den Manager. Beide müssen denselben Spielstand wählen. Die Datei `Manager.fitlink` gehört zum Spielstand und bleibt privat. Der [Laborvertrag](Laborvertrag-v1.json) und die [Protokollprüfung](../app/link_protocol.py) legen die erwartete Version und die benötigten Funktionen fest.

### Was passiert bei einem abgebrochenen Besuch?

- Die Spielwelt übergibt den Testbesuch an den Manager. Dieser prüft den Zutritt. Die Spielwelt führt getrennt davon die tatsächliche Anwesenheit im simulierten Raum.
- Bei einer Änderung bereitet die Spielwelt ihren lokalen Stand für den Wiederanlauf vor. Der Manager bestätigt die Fachänderung zusammen mit einer Quittung. Beim [Wiederanlauf](../app/lab_store.py) bleibt der vorbereitete Schritt mit passender Quittung erhalten. Andernfalls stellt die Spielwelt die vorherigen Werte wieder her.
- Ein Testpartner kann einen Auftrag bereits gespeichert haben, obwohl die Antwort ausblieb. Der Zahlungsstatus muss dann über die zugehörige Referenz [abgeglichen werden](labor3.md). Die Quittung zwischen Manager und Spielwelt deckt die Buchung beim Partner nicht ab.

Der optionale [digitale Zwilling](zwilling313.md) zeichnet ausgewählte Signale nach der fachlichen Bestätigung auf. Bei einer Unterbrechung kann eine Lücke entstehen. Für die Belegprüfung bleibt das Journal der Verwaltung maßgeblich. Die [Spiegeldateien](../app/twin.py) liegen getrennt vom gemeinsamen Spielstandarchiv.

## Speicherorte und Einstellungen

Die Tabelle zeigt die Standardpfade relativ zum Projektordner. Eigene Pfadangaben können sie verändern.

| Bestand | Speicherort | Verhalten |
| --- | --- | --- |
| Verwaltungsdemo | `daten/studio.sqlite3` | [Einrichtung und Beispieldaten](../app/db.py) für beide Studios |
| Leere Einrichtung | `daten/arbeitsbereich.sqlite3` | Eigener Bestand mit Tarifvorlagen. Beim nächsten Start mit `--empty` bleibt die Einrichtung erhalten. |
| Laborplatz 1 | `daten/Labor3/spiel-1/` | `spiel-1.sqlite3`, `spiel-1.verwaltung.sqlite3` und `spiel-1.partner.sqlite3` zusammen [sichern und wiederherstellen](sicherung.md) |
| Testzentrale | `daten/Zentrale318/` | [Eigene Konfiguration](../app/zentrale318.py), Geräteprofile und Betriebsdaten. [Archivvorschau](archiv320.md) und Rückspiel separat prüfen. |

**Standorte.** Die Schlüssel `Nord` und `Sued` bleiben auch bei geänderten Anzeigenamen erhalten. Im [Standortprofil](standorte322.md) sind Anzeigename, Betriebsart, Suchfenster und Antwortfrist versioniert. Die Rückkehr zu einer früheren Fassung erzeugt eine neue Version. Der [Betreiberauftritt](marke314.md) lässt sich unabhängig davon ändern.

**Speicheranzeige.** Unter **Einstellungen → Werte, Speicher und Verlauf** zählt die [Speicherverwaltung](../app/storage3223.py) je Standort Vertragstexte, Posteingänge, Hinweisfotos, Profilverlauf, Klärvermerke und Journaltexte. Die angezeigte SQLite-Größe umfasst beide Standorte und enthält diese Inhalte bereits. Sicherungen, Protokolldateien und freier Platz auf dem Laufwerk gehören nicht zu dieser Messung.

**Variablen.** Das [Modulverzeichnis](MODULVERZEICHNIS3223.json) erfasst unter anderem Konstanten, Speicherzugriffe und erkannte Umgebungsnamen. Die [Modulprüfung](module3223.md) vergleicht den Quellstand statisch mit diesem Verzeichnis. Ein vollständiger Katalog aller Einstellungen, Geltungsbereiche und Änderungsrechte steht noch aus.

## Vom Einzelplatz zur Testzentrale

Die [Einrichtung](einrichtung318.md) startet mit lokalen Einstellungen. Die [Prozessaufsicht](../app/aufsicht317.py) überwacht Manager, Alarmempfänger und je einen simulierten Leser für beide Studios. Für Team und Kontrollstelle sind eigene [Geräteprofile im privaten Testnetz](netz318.md) vorgesehen. Eine [Betriebsprobe](betrieb320.md) übt Profilwechsel, Neustart und Wiederherstellung in temporären Ordnern desselben Rechners.

**Grenze der Hochverfügbarkeit.** Sitzungen liegen teilweise im jeweiligen Prozess. Je SQLite-Bestand gibt es einen verantwortlichen Dienst. Eine zweite Kopie auf demselben Laufwerk schützt bei einem Laufwerksausfall nicht. Vor einem automatischen Wechsel zwischen Servern müssen Sitzungen, Schreibrechte und laufende Aufträge auch bei Verbindungsverlust eindeutig zugeordnet bleiben. Die [Architekturplanung](Architektur_Eigenbetrieb.md) beschreibt die erforderlichen Ausfallversuche. [Status](../STATUS.md) und [Roadmap](../ROADMAP.md) unterscheiden vorhandene Nachweise von den nächsten Schritten.
