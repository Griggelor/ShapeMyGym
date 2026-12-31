# Plattformen und Last prüfen

Der [zusätzliche Workflow](../.github/workflows/extended.yml) prüft in neun Jobs die entpackte Quelle, beide nativen App-Projekte und große Datenbestände. Die [regulären Tests](Tests.md) kontrollieren weiterhin bei jedem Push die Fachlogik unter Windows und Linux sowie die Browserabläufe.

Bei Push auf `main` und `entwicklung/3.*` sowie bei Pull Requests zählen Änderungen an den gemeinsamen Verzeichnissen für Backend, Web, Mobilgeräte, Werkzeuge und Tests. Auch Python-Einstiegspunkte und JSON-Verträge sind erfasst. Eine reine Textänderung in der Dokumentation benötigt nur die reguläre Prüfung.

Im PostgreSQL-Job kommen drei Prüfungen hinzu. Die [Wahl des Ersatzdienstes](Journalwahl337.md) verwendet zwei lokale Prozesse mit getrennten Journalen. Die [Kursfreigaben](Kurszugang338.md) prüfen die Vergabegrenze und den Widerruf im selben Speicher wie die Buchung. Die [Belegprobe](PGBeleg334.md) legt für den Ausfall bei Replikationsrückstand einen eigenen Cluster an. Im regulären Browserlauf wird die getrennt exportierte Offline-Vorschau aus einem neuen Verzeichnis in Chrome geöffnet.

## Was bedeutet ein grüner Lauf?

| Job | Prüfkriterium | Grenze |
| --- | --- | --- |
| Quellarchiv auf Linux ARM64, Windows 11 ARM und macOS 26 (Intel) | Drei Rechner entpacken jeweils den getesteten Commit, starten den Webdienst und prüfen beide Standorte. | Diese Probe verwendet Python auf dem jeweiligen Rechner. Die separat verteilte Windows-x64-Laufzeit muss zusätzlich geprüft werden. |
| [Windows x64](../scripts/ci_portabel331.py) | Eine frische Git-Kopie startet mit einer aus dem eingerichteten CPython 3.13 abgeleiteten Laufzeit. Suchpfade, Kindprozess, SQLite, SSL, vollständiges Manifest und Architekturprobe müssen stimmen. | Separater Testbau auf einem Runner. Die tatsächlich ausgelieferte Windows-Laufzeit und ein PC ohne Entwicklungswerkzeuge bleiben separat abzunehmen. |
| [Rechnerwechsel](Rechnerwechsel329.md) | Ein frischer Windows-Runner prüft das Rückspiel der Linux-Testkopie, neun Tabellen und die Wiederholbarkeit von sechs Aufträgen. Im zweiten Versuch muss das [Journal](Kontrolljournal330.md) sechs seit der Sicherung fehlende Aufträge ergänzen. | Offline-Wechsel ohne gleichzeitigen Betrieb der Quelle. |
| [PostgreSQL](PGSpeicher330.md) | Parallele Aufträge und [Kursbuchungen](PGKurse331.md), Wechsel der Schreibgeneration, [Replikation und Übergabe](PGWechsel330.md) sowie [Abbruch bei offener Transaktion](PGAusfall332.md) und [Übernahmesperre bei Rückstand](PGAbstand333.md) in getrennten temporären Clustern. | Zwei Prozesse auf demselben Linux-Rechner, ausschließlich synthetische Zähler. |
| Große Bestände | [Mandate und Einzüge](Mandate330.md), Salden, Teilansichten, standortbezogene Belegung und Fotoquote stimmen auch bei mehreren Tausend Einträgen. | Die Laufzeiten hängen vom Rechner ab. Der Test misst einzelne Abfragen, keine Zahl gleichzeitiger Nutzer. |
| Android | Gradle baut den verbundenen Piloten und seine Instrumentierungs-APK. Die Signaturen und die verpackten Webdateien werden geprüft. | Der Test läuft ohne Emulator. Die Bedienung auf einem Android-Gerät bleibt offen. |
| iOS | Auf macOS 26 (standardmäßig Intel) kompiliert Xcode die App und das UI-Testziel für den Simulator. Die Paketkennung und die verpackten Webdateien werden geprüft. | Der Standardlauf startet die UI-Tests nicht. Eine signierte Ausgabe für ein Gerät ist ein eigener Arbeitsschritt. |

Die drei Archivprüfungen verwenden einen Pfad mit Leerzeichen und Umlaut. Die Kopie muss die Privatlizenz, die Hinweise zu Drittkomponenten, die Einführung, den Starter, die Mitgliederansicht, die Produktseite mit Studiobild und die Start- und Architekturproben enthalten. Die [Architekturprobe](../scripts/architekturprobe.py) und die Fachtests prüfen pro Teststandort die Konkurrenz um den letzten Kursplatz. Nach dem Aktualisieren kann das zweite Mitglied der Warteliste beitreten. Eine Wiederholung nach Neustart darf keine zusätzliche Buchung erzeugen. Der getrennte Simulator verändert nur seinen eigenen Bestand. Die Archivprüfung kontrolliert außerdem den vollständigen Verbindungsabschluss bei abgewiesenen Anfragen im [lokalen Archivfenster](Tests.md).

Die drei Archivprüfungen starten zusätzlich die [Verbundprobe](Verbund329.md) und die [Journalprobe](Kontrolljournal330.md) mit absichtlichen Prozessabbrüchen. Im Lastjob prüft die [Listenprobe](Listen327.md) parallel veränderte Belege und seitenweise Summen.

Die mobilen Prüfungen lesen die HTML-, CSS- und JavaScript-Dateien direkt aus der gebauten App und vergleichen sie mit der [lokalen Vorschau](../mobile/Vorschau/index.html). Fehlende, zusätzliche oder geänderte Dateien in der Mitgliederansicht führen zum Fehler. Die Testpakete verbleiben auf dem jeweiligen Runner. Der Workflow hat nur Lesezugriff auf die Projektinhalte. Die Rechnerwechselprobe verwendet ausschließlich automatisch erzeugte, öffentliche Beispieldaten als Jobausgaben. Es werden keine Installationspakete oder Datenarchive als Downloads bereitgestellt.

Für die Bedienung gibt es zwei weitere Workflows. Der [Android-Emulator](Androidprobe330.md) und der [iPhone-Simulator](iOSprobe330.md) führen Tests an den gebauten App-Projekten aus. Der erfolgreiche Paketbau allein belegt diese Tests nicht. Ein virtueller Lauf ersetzt weder ein physisches Gerät noch eine Kamera- oder Netzwerkabnahme.

## Auslösen und Auswerten

Am Montag um 04:23 Uhr UTC ist ein wöchentlicher Lauf eingeplant. Bei Push auf `main` und bei Pull Requests lösen Änderungen an den Mobilprojekten, den Lizenzdateien, den beteiligten Testskripten und dem Workflow selbst die Prüfungen aus. Die genaue Auswahl steht unter `paths`. Bei anderen Änderungen lässt sich der Lauf vorab von Hand starten.

In GitHub **Actions → Plattformen und Last → Run workflow** öffnen, den gewünschten Stand auswählen und bei Bedarf Zusatzprüfungen aktivieren.

- **ios_ui** verlegt den iOS-Job auf Apple Silicon und startet vier UI-Tests auf einem verfügbaren iPhone-Simulator. Geprüft werden der erneute Demostart, eine Hinweisvorschau, die Reaktion auf einen ungültigen Port und der Wechsel in den Hintergrund. Das verwendete Modell und die Plattformversion stehen im Jobprotokoll.
- **lint** führt nach dem Android-Bau zusätzlich `:app:lintDebug` aus.

Die beiden Zusatzschritte erscheinen ohne Auswahl als übersprungen. Für einen Gerätenachweis gelten die Anleitungen zum [Android-Piloten](android311.md) und zum [iOS-Piloten](ios311.md). Kamera, Gerätewechsel und reale Partneranbindungen benötigen gesonderte Abnahmen.

## Messwerte lesen

Im Job **Große Bestände** legt die erste Probe je Standort 2.000 zusätzliche Rechnungen mit Zahlungen und 2.000 Nachrichten an. Sie vergleicht unter anderem die Finanzsummen der Gesamtansicht mit denen der Teilansichten. Die Übersicht und die abgefragten Seiten für Belege und Zahlungen müssen kleiner bleiben als die vollständige Antwort.

Eine zweite Datenbank enthält je Standort 2.000 zusätzliche Dokumente, 2.000 Nachrichten und 24 synthetische Fotos. Der 25. Anhang muss abgewiesen werden. Die Probe prüft ferner die gezählten Bytes, die Trennung der beiden Standorte und das Fehlen der eingefügten Inhalte in der Speicherübersicht.

Die Zusammenfassung zeigt die Größe der Antworten in Byte und den Median aus sieben Messungen. Die prozentuale Verringerung bezieht sich auf die übertragene Datenmenge der Übersicht gegenüber der Vollansicht. Ein Lauf mit kurzen Antwortzeiten liefert keine Zusage für den Produktivbetrieb.

## Auf dem eigenen Rechner wiederholen

Im Git-Klon mit Python 3.12 oder 3.13 ausführen. Die Archivprobe verwendet den letzten Commit. Die Lastprobe verwendet den aktuellen Arbeitsstand. Beide legen nur vorübergehende Übungsbestände an.

```sh
python -B scripts/ci_archiv.py
python -B scripts/ci_last.py
```

Der [Paketvergleich](../scripts/ci_mobil.py) erwartet ein gebautes Pilotpaket. Für Android ist dies die Debug-APK des Gradle-Projekts. Für iOS den Pfad zur Simulator-App im eigenen Build-Verzeichnis einsetzen.

```sh
python -B scripts/ci_mobil.py android mobile/android/app/build/outputs/apk/debug/app-debug.apk
python -B scripts/ci_mobil.py ios Build/Products/Debug-iphonesimulator/ShapeMyGym.app
```

Die [Android-Werkzeuge](https://developer.android.com/build/releases/agp-8-13-0-release-notes) verwenden Gradle 8.13 mit der [Prüfsumme der Binärdistribution](https://gradle.org/release-checksums/). Die iOS-Prüfung verwendet Apples [Build für Testziele](https://developer.apple.com/library/archive/technotes/tn2339/_index.html). Die verfügbaren [GitHub-Runner](https://docs.github.com/en/actions/reference/runners/github-hosted-runners) und die darauf installierten Werkzeuge können sich ändern. Bei einem Fehler zuerst den betroffenen Schritt und die Version der Werkzeuge prüfen.
