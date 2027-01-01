<p align="center"><img src="Marke/ShapeMyGym-Petrol.svg" alt="ShapeMyGym" width="344"></p>

# ShapeMyGym 3.27.0

**Fitnessstudios verwalten, Schichten spielen und Abläufe testen.** Mitglieder, Verträge, Beiträge und Kurse laufen in einer gemeinsamen Verwaltung zusammen. Über die App melden Mitglieder zum Beispiel ein defektes Gerät. Das Team kann die Meldung direkt mit einem Serviceauftrag verknüpfen.

**Digitaler Zwilling und Simulation.** Was passiert, wenn zwei Gäste mit einer Freigabe durch den Eingang gehen? Spiele die Stoßzeit durch, vergleiche die Signale auf der Zeitachse und wiederhole dieselbe Schicht mit einer anderen Entscheidung. So wird aus einer Spielrunde ein Test für die nächste Version.

**Schnittstellen und Hochverfügbarkeit.** Lokale Testpartner bilden Zutritt und Zahlung nach. Auf dem eigenen Server lassen sich Überwachung, Wiederanlauf und die kontrollierte Übergabe erproben. Automatische Übernahme, echte Partneranbindungen und der öffentliche App-Dienst sind Entwicklungsziele.

**[Produktseite](site/index.html)** · [Funktionen](docs/Funktionen.md) · [Systemaufbau](docs/Systemaufbau.md) · [Tests](docs/Tests.md) · [Roadmap](ROADMAP.md) · [Gesamtreview](docs/Gesamtreview345.md) · [Backlog](docs/BACKLOG.md) · [Lizenz](LICENSE.md)

Für den ersten Rundgang genügt ein Browser. Lade das Projekt herunter, entpacke es und öffne `site/index.html` lokal im Browser. GitHub zeigt beim Klick auf die HTML-Datei den Quelltext.

> **Private Nutzung ist kostenlos.** Für jede gewerbliche oder produktive Nutzung brauchst du vorab eine gesonderte kostenpflichtige Lizenz. Das gilt auch für den internen Test eines Fitnessstudios. [ShapeMyGym-Privatlizenz 1.0](LICENSE.md)
>
> **3.27.0 ist eine lokale Testausgabe.** Verwende nur erfundene Daten. Echte Mitgliederdaten, Zahlungen, Partnermeldungen, Türsteuerungen und öffentlicher Serverbetrieb sind auch mit einer kostenpflichtigen Lizenz für diese Ausgabe nicht freigegeben. [Projektstand und offene Abnahmen](STATUS.md)

<p align="center"><a href="site/index.html"><img src="site/studio.webp" alt="Studiomodell mit Empfang, Zugang, Cardio, Hanteln und Kursbereich" width="640"></a></p>

## Testausgabe 3.27.0 R8d

[Gerätewechsel und Abschaltung](docs/Nachpruefung361.md) · R8d korrigiert die Minutengrenze im App-Labor und wartet beim Beenden auf laufende Simulatoraufträge.

[Prüfbericht R8b mit GitHub-Läufen, Paketkennungen und offenen Abnahmen](docs/Pruefstand360.md)

Mit **67_Paketpruefung.cmd** lässt sich die frisch entpackte Ausgabe unter Windows in 50 Durchläufen prüfen. [Anleitung für Windows und Linux](docs/Paketwechsel352.md)

Nach einem [lokalen Rückspiel](docs/Wiederanlauf356.md) mit App-Nachrichten bleibt der Start bis zur Prüfung beider Postfächer gesperrt. Das betrifft Demo und Arbeitsbereich. Die Anleitung beschreibt auch den Weg zurück.

Im Testlabor lassen sich [zwei App-Dienste](docs/Mitgliederverbund359.md) mit gemeinsamen Gerätefreigaben und der [kontrollierte Wechsel des Schreibdiensts](docs/Schreibwechsel357.md) prüfen. Die reguläre App bleibt eine lokale Testausgabe. [Prüfstand und Freigabegrenzen](STATUS.md) · [Offene Aufgaben](docs/BACKLOG.md)

## Frühere Testausgabe 3.27.0 R6

[Frontend und Backend](docs/Modulpaket335.md) lassen sich getrennt ausgeben und gemeinsam starten. Die Leitung entscheidet über [Löschanträge](docs/datenschutz311.md) pro Datenbereich. Die Mitglieder sehen die Entscheidungen auch nach Ende des Gesprächs. Die Software löscht dabei keine Daten automatisch.

Ein [lokaler App-Dienst](docs/Mitgliederdienst352.md) prüft sechs Funktionen getrennt von der Verwaltung. [Paketwechsel und Herkunft](docs/Paketwechsel352.md) beschreiben den Test einer neuen Ausgabe und den Rückweg. Der öffentliche App-Betrieb bleibt gesperrt.

## Vorherige Testausgabe 3.27.0 R5

Auf der [Startseite](site/index.html#schicht) kannst du direkt eine kurze Schicht mit drei Entscheidungen spielen. Sie nutzt ausschließlich Beispieldaten im Browser. Der vollständige Simulator bietet wiederholbare Schichten und ein eigenes Labor. Frühere Spielstände behalten ihre damaligen Pausenzeiten.

Die [Runde R5](docs/Stabilisierung349.md) erweitert außerdem die App-Auskunft, den zentralen Konfigurationskatalog und die Prüfung verschiedener Verwaltungsstände.

## Frühere Testausgabe 3.27.0 R4

[Stabilisierung auf dem Weg zu 3.28](docs/Stabilisierung349.md) · [Aktuelles Backlog](docs/BACKLOG.md) · [Abnahmeplan](ROADMAP.md)

**Nur mit neuen, synthetischen Übungsbeständen einsetzen.** Bei Kursen ist die Warteliste eine eigene Entscheidung. Eine abgelaufene App-Buchung wird auch im getrennten Manager zurückgenommen. Der Ferndienst merkt sich kurze Ausfälle bei voller Liste. Vor einer Datenübernahme prüft die Verwaltung Struktur und Zuordnungen. Die Freigabe für echte Standorte, einen öffentlich erreichbaren App-Dienst und parallelen Schreibbetrieb steht aus.

## Frühere Testausgabe 3.27.0 R3

**Nur mit neuen Übungsbeständen starten.** Das [Gesamtreview](docs/Gesamtreview345.md) beschreibt offene Fehler bei Kursen, Zahlungen und der Übernahme bestehender Datenbanken. Frühere Einzelpakete können beim Monatsabgleich scheitern. Die korrigierte Ausgabe enthält das fehlende Modul. Die Freigabe für den Studiobetrieb steht aus.

- **[App-Zugänge im Einzelserver](docs/AppFreigaben343.md)**. Zwei Testplätze und der lokale App-Zugang teilen sich die Grenze für neue Verbindungen desselben Mitglieds. Eine Verlustmeldung erfasst auch eine noch laufende Direktanmeldung am Testplatz.
- **[Spielwelt mit digitalem Zwilling](docs/Simulation341.md)**. Ein eigener Export startet mit lokalen Testpartnern und eigenem Spielstand. Die Studioverwaltung kann unabhängig davon arbeiten.
- **[Speicher im laufenden Betrieb](docs/Betriebsplan336.md)**. Mit `--live` liest die Studioleitung eine geprüfte Momentaufnahme für Nord und Sued. Bei unklarem Stand bleiben die Zahlen gesperrt.
- **[Wiederanlauf nach einem Prozessabbruch](docs/PGAbsicht342.md)**. Im PostgreSQL-Labor kann eine neue Steuerung einen vor dem Absturz begonnenen Auftrag mit den tatsächlich gespeicherten Buchungen abgleichen.

## Testpakete 3.27.0 R2

- **[Verwaltung und Offline-Vorschau einzeln](docs/Modulpaket335.md).** Für einen Schreibtisch ohne Spielwelt lässt sich die Verwaltung separat ausgeben. Die Vorschau startet im Browser ohne Verbindung zum Studio. Die vollständige portable Ausgabe bleibt verfügbar.
- **[Speicher und Einstellungen](docs/Betriebsplan336.md).** Die Studioleitung kann Belegung und Fotoquoten beider Standorte, Sicherungen und das Zweitziel in einem lokalen Bericht prüfen.
- **[Ersatzbetrieb](docs/Journalwahl337.md).** Zwei getrennte Kopien eines Kontrolljournals bewerben sich bei derselben Stelle um die Übernahme. Im Datenbanklabor werden außerdem [gemeinsame Kursfreigaben](docs/Kurszugang338.md) und die [letzten Bestätigungen nach einem Prozessabbruch](docs/PGBeleg334.md) geprüft.

R2 ergänzt Werkzeuge und Prüfungen. Die laufende Anwendung bleibt auf Version 3.27.0. Der reguläre Server verwaltet seinen eigenen SQLite-Bestand.

## Neu in der Testausgabe 3.27.0

- **[Netzzugänge und Sitzungen](SECURITY.md).** Wer die App am Testplatz verwendet, braucht eine gesonderte Freigabe. Der App-Server beendet den Zugriff nach 15 Minuten ohne erfolgreiche Fachanfrage. Das Abfragen des Verbindungsstatus hält die Sitzung nicht offen.
- **[Der letzte freie Platz](docs/PGKurse331.md).** Zwei Anmeldedienste greifen im PostgreSQL-Labor auf denselben Kurs zu. Die Probe erfasst Wartelisten, Storno, Nachrücken und Belege auch bei Prozessabbruch und Wechsel der Datenbank.
- **[Portable Installation](docs/ErweiterteTests.md).** Ein eigener Windows-x64-Job prüft die isolierte Laufzeit, einen Kindprozess und den Start des Studios aus einer frischen Kopie. Die optionale vollständige Prüfung vergleicht alle ausgelieferten Dateien vor der ersten Nutzung mit dem Manifest.

## Seit 3.26.0

- Nach einer älteren Sicherung holt der [Ersatzdienst im Test](docs/Kontrolljournal330.md) sechs fehlende Aufträge nach. Die Probe unterbricht einen Prozess an drei verschiedenen Stellen und prüft jede Quittung.
- Die [Mandatsprobe](docs/Mandate330.md) prüft je Standort 2.000 zusätzliche Mitglieder und 4.000 Mandatsdatensätze. Der Beitragslauf liest frühere Lastschriftfehler in einer gemeinsamen Abfrage pro Standort.
- Zwei [PostgreSQL-Prozesse](docs/PGWechsel330.md) erproben die Übergabe der Schreibrechte auf einem Testrechner. Der portable Server bleibt bei SQLite und braucht keine Datenbankinstallation.
- Für den [Android-Piloten](docs/Androidprobe330.md) und die [iOS-App](docs/iOSprobe330.md) sind jetzt eigene Bedienprüfungen in virtuellen Geräten vorgesehen. Die separate Android-Offlineausgabe bleibt erhalten.

## Seit 3.25.0

- Die [Verwaltung](docs/Verwaltungsvertrag325.md) verwendet `/api/v1`. Bestehende Fenster können weiterhin `/api` verwenden. Der [Simulator](docs/Simulatorprobe325.md) lässt sich unabhängig unterbrechen und neu starten.
- Die Studioleitung kann [Fotoquoten pro Standort und Mitglied](docs/Konfiguration326.md) ändern. [Finanzlisten](docs/Listen327.md) melden zwischenzeitlich geänderte Buchungen und beginnen mit aktuellen Summen von vorn.
- Die [Standortprobe](docs/Standortprobe326.md) prüft vor dem Rückspiel, ob Kennungen und Verweise zum Standort passen. Der reguläre Betrieb unterstützt weiterhin zwei Standorte.
- Die [Verbundprobe](docs/Verbund329.md) testet zwei Dienste auf demselben Rechner. Der reguläre Server bleibt ein Einzelserver. Die [Roadmap](ROADMAP.md) nennt die noch fehlenden Nachweise für eine stabile Ausgabe.

## Die erste Schicht starten

Für die Verwaltungsdemo aus dem Quellprojekt brauchst du Python 3.12 oder 3.13 mit SQLite und SSL sowie einen aktuellen Browser. Öffne ein Terminal im Projektordner. Unter Linux heißt der Python-Befehl häufig `python3`.

```sh
python -X utf8 -B studio.py
```

1. Wähle **Studioleitung → Studio öffnen**. Die Demo beginnt in **Studio Nord**.
2. Öffne **Standorte** und vergleiche die offenen Aufgaben beider Studios. Wähle in der Karte für **Studio Süd** die Zahl unter **Offene Aufgaben**, um zur passenden Liste zu wechseln.
3. Wechsle zurück nach Nord. Unter **Übersicht → Standort einrichten** kannst du den Anzeigenamen ändern. Die Zuordnung von Mitgliedern und Belegen bleibt erhalten.

Der Dienst läuft auf `127.0.0.1`. Falls sich der Browser nicht öffnet, verwende die vollständige Adresse aus dem Terminal auf demselben Rechner. Die Adresse enthält eine private Startkennung. Beende den Dienst mit **Strg+C**. Beim nächsten Start findest du deine Änderungen wieder.

## Den passenden Einstieg wählen

| Das möchtest du ausprobieren | Start im Quellprojekt | Anleitung |
| --- | --- | --- |
| Verwaltung mit Demokonten | `python -B studio.py` | [Erste Schritte](docs/Einstieg323.md) |
| Zwei Studios ohne Demomitglieder einrichten | `python -B studio.py --empty` | [Standorte](docs/Standorte323.md) |
| Eine Schicht mit Gästen und Störungen simulieren | `python -B studio.py --simulator` | [Trainingsrunde](docs/spielwelt35.md) |
| Die Mitglieder-App ohne Server ansehen | [Vorschau](mobile/Vorschau/index.html) lokal im Browser öffnen | [App und Plattformen](docs/Mobil323.md) |
| Den Wiederanlauf einer Testzentrale üben | `python -B scripts/betriebsprobe320.py` | [Betriebsprobe](docs/betrieb320.md) |

**Welche Daten gehören zusammen?** In der Verwaltungsdemo teilen sich Portal und Team denselben Bestand. Die leere Einrichtung und jeder Spielstand haben eigene Datenbanken. Um die Folgen eines simulierten Besuchs nachzuvollziehen, öffne **Verwaltung** direkt aus der Spielwelt. Die Offline-Vorschau arbeitet mit festen Beispieldaten.

**Portables Paket.** Das Quellprojekt enthält weder eine mitgelieferte Python-Laufzeit noch eine fertige APK. Wenn du die separate portable Ausgabe hast, entpacke sie in einen neuen Ordner und starte mit `Start_Windows.cmd` oder `sh Start_Linux.sh`. Weitere Starter stehen in [START_HIER.txt](START_HIER.txt).

## Wie arbeiten die vier Bereiche zusammen?

| Bereich | Was du ausprobieren kannst |
| --- | --- |
| [Server und Backend](docs/Systemaufbau.md) | Der Dienst prüft Rollen und Standort, verarbeitet Buchungen und speichert Belege. Mit der [Testzentrale](docs/einrichtung318.md) kannst du Überwachung, Sicherung und Wiederanlauf erproben. |
| [Verwaltungsfrontend](docs/Funktionen.md) | Bearbeite Verträge als Servicekraft, prüfe Zahlungseingänge im Bereich Finanzen und vergleiche als Studioleitung die Aufgaben beider Standorte. |
| [Simulator](docs/spielwelt35.md) und [digitaler Zwilling](docs/zwilling313.md) | Simuliere Gäste, Warteschlangen und Geräteausfälle. Vergleiche auf der Zeitachse, wann der Leser den Zutritt freigab und wann der Sensor einen Durchgang meldete. |
| [Mitglieder-App](docs/Mobil323.md) | Teste Kursbuchungen, Trainingspläne und Meldungen. Im gekoppelten Testbetrieb erreicht eine Nachricht die Verwaltung. Die Offline-Vorschau bleibt getrennt. |

**Anbindungen.** Die [Protokollprüfungen](docs/protokolle34.md) decken unter anderem Testabläufe für EGYM Wellpass und Mollie ab. Epassi und Hansefit werden lokal nach einem Referenzformat simuliert. Der [Kapri-Prüfstand](docs/kapri34.md) arbeitet mit einem virtuellen Leser. Die Freigabe mit realen Anbietern und Geräten steht aus.

**Nächste Schritte.** Die [Architektur für den Eigenbetrieb](docs/Architektur_Eigenbetrieb.md) beschreibt die Voraussetzungen für automatische Übernahme und parallele Schreibzugriffe mehrerer Server. Die [Plattform- und Lasttests](docs/ErweiterteTests.md) zeigen, was GitHub bereits automatisch prüft und wo noch echte Geräte nötig sind.

## Welche Nutzung ist erlaubt?

Der Quellcode ist öffentlich einsehbar (Source Available). Die [Privatlizenz 1.0](LICENSE.md) erlaubt dir als Privatperson, die Simulation zu spielen, den Quellcode zu untersuchen und für dich anzupassen. Sie erlaubt keine Weitergabe eigener Programmpakete. Die Rechte nach den GitHub-Nutzungsbedingungen, etwa für Forks auf der Plattform, bleiben erhalten.

Ein Verein braucht auch dann eine kostenpflichtige Lizenz, wenn er echte Mitgliedschaften ehrenamtlich verwaltet. Möchte er ausschließlich mit erfundenen Daten für einen nicht gewerblichen Zweck üben, kann er dafür eine gesonderte kostenlose Erlaubnis anfragen. Eine Betreiberlizenz kann Beschäftigte und Mitglieder einschließlich App-Nutzung abdecken.

Für Lizenzanfragen wende dich über dieses GitHub-Projekt an die Projektverwaltung. Persönliche Angaben, Vertragsunterlagen und Zugangsdaten gehören nicht in öffentliche Beiträge. Für [Drittkomponenten](DRITTKOMPONENTEN.md) gelten die jeweils eigenen Bedingungen.

## Hinweise zur Version und zur Entwicklung

Mit 3.24.0 trägt das Projekt den Namen **ShapeMyGym**. Der kreisende Adler bleibt erhalten. Der Auftritt jedes Studios lässt sich [separat gestalten](docs/marke314.md). Die Prüfung von Marken und Domains bleibt offen.

Bewahre frühere Installationen samt Daten getrennt auf. Für geeignete Testkopien aus 3.23.0 gibt es eine [Anleitung zur Übernahme](docs/Migration323.md). Ältere Serverarchive und Spielstände benötigen die zugehörige Ausgabe.

Zum ersten Funktionstest im Quellprojekt genügt `python -B scripts/check_portable.py`. Prüfe vor der Betriebsprobe und den vollständigen Tests die [Testvoraussetzungen](docs/Tests.md) für Zertifikate und verschlüsselte Sicherungen.

Für Änderungen am Code führen [Systemaufbau](docs/Systemaufbau.md) und [Modulverzeichnis](docs/MODULVERZEICHNIS3223.json) zu den zuständigen Dateien. Weitere Hinweise stehen unter [Paketbau](docs/git.md), [Veröffentlichungsprüfung](docs/Freigabe323.md) und [Komponenten und Nutzungsbedingungen](DRITTKOMPONENTEN.md).
