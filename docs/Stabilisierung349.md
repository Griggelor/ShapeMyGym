# ShapeMyGym · Stabilisierung auf dem Weg zu 3.28

## Testausgabe 3.27.0 R6 vom 1. Januar 2027

Die [getrennten Ausgaben](Modulpaket335.md) erlauben den Tausch einer Oberfläche bei unverändertem Backend. Das [Profil für Mitglieder](Mitgliederdienst352.md) ist eine lokale Probe mit eigenem Testbestand. Für einen späteren öffentlichen App-Dienst fehlen unter anderem Betriebskontrolle, gemeinsame Widerrufsentscheidungen und der Nachweis über mehrere Rechner.

Mit dem [App-Vertrag 1.5.0](app311.md) kann ein Mitglied begründete Bearbeitungsstände abrufen. Eine geschlossene Nachricht bestätigt keine Datenlöschung. Die [Prüfung früherer Vertragsstände und des Paketwechsels](Paketwechsel352.md) arbeitet ausschließlich auf neuen Testkopien.

**Wiederholbarkeit der Spielwelt** · In R5 konnte eine verzögerte Antwort des lokalen Testpartners während einer isolierten Schichtprobe den Spielverlauf ändern. Bei künstlich um 2,1 Sekunden verzögerter erster Antwort schlug die bisherige Probe fehl. R6 nutzt in diesem frischen Wegwerflabor die im Szenario geplante Dauer. Der gleiche Verzögerungsversuch bestand. Normale Zutrittsprüfungen, die manuelle Simulation und absichtlich verspätete Testantworten behalten ihre Zeitbedingungen. Für den einzelnen abweichenden Windows-Lauf bleibt die genaue Ursache offen.

## Testausgabe 3.27.0 R5 vom 1. Januar 2027

**Erste Runde im Browser** · Öffne die Produktseite und wähle „Schicht starten“. Drei Entscheidungen ergeben eine Zeitleiste mit Rückmeldung. In der zweiten Runde kannst du das Ergebnis vergleichen. Das kurze Beispiel läuft im Browser ohne Verbindung zum Studio. Für wiederholbare vollständige Schichten und die Aufnahme von Ereignissen nutze den [Simulator](Simulation341.md) und den [digitalen Zwilling](zwilling313.md).

**Was bei der Stabilisierung auffiel** · Die [regulären](https://github.com/Griggelor/ShapeMyGym/actions/runs/53043160043) und [erweiterten Prüfungen](https://github.com/Griggelor/ShapeMyGym/actions/runs/53043160068) von R4 waren zusammen in 13 von 24 Jobs erfolgreich. Eine veränderte Aufteilung von Trainingspausen verschob ältere Aufzeichnungen. Das ursprüngliche Profil bleibt für diese Schichten erhalten. Eine zu spät eintreffende Fehlermeldung aus der Einrichtung konnte die Kontrollstelle nach erfolgreicher Sicherung im Fehlerzustand halten. Nach frischem Erfolg zählt für dieselbe Aufgabe der aktuelle Zustand. Die Tests für ungültige Kurskennungen und für die Belegzahl beim Jahreswechsel prüfen jetzt auch die zuvor abweichenden Abläufe.

**Vier abgeschlossene Karten** · Das [Backlog](BACKLOG.md) dokumentiert den neuen Konfigurationskatalog, zwei Vergleiche mit 3.26.0 und mehrteilige Auskünfte. Bei den Vertragsaltfällen fehlt nach der ersten erfolgreichen Migrationsprobe noch der Nachweis für weitere Generationen. Bei der [App-Auskunft](datenschutz311.md) verhindert ein gemeinsamer Stand, dass Teile verschiedener Zeitpunkte zusammengefügt werden. Die neue Offline-APK hat eine eigene Testsignatur. Sie ist kein signiertes Update für eine frühere Installation.

**Was der Betrieb bereits zeigt** · Bei der lokalen Verbundprobe lagen nach einem Wechsel zehn Quittungen für zwei Standorte vor. Die Nachprüfung endete nach 593,1 ms. Die Architekturprobe bestätigte in beiden Studios eine Buchung, einen Konflikt, ein Nachrücken und ein unabhängiges Laborsignal. Je 50 Abschaltungen unter Linux mit Systemlaufzeit und mitgelieferter Laufzeit gelangen. Diese Einzelmessungen belegen weder ein Verfügbarkeitsversprechen noch einen automatischen Rechnerwechsel.

**Nächste Abnahme** · Zuerst Mitgliederdienst, gemeinsame Freigaben und Widerruf sowie die Wiederanwendung früherer Löschentscheidungen klären. Dann getrennte Rechner mit unabhängiger Kontrolle, Übernahme und Rückkehr nach Ausfall prüfen. Die unveränderten Zeitgrenzen gelten auch für Windows. Ein durchgängiges 72-Stunden-Protokoll fehlt weiterhin.

## Testausgabe 3.27.0 R4

**Stand vor R5** · Für neue lokale Übungsbestände in Nord und Sued. Die getrennte Verwaltung behält den Versionsstand 0.26.0. Der Stand ist keine Freigabe für den öffentlichen App-Zugang, die Verarbeitung echter Mitgliederdaten oder einen unbeaufsichtigten Studiobetrieb.

[Offene Aufgaben und Abnahmen](BACKLOG.md) · [Ursprüngliches Review R3](Gesamtreview345.md) · [Ziele des Eigenbetriebs](../ROADMAP.md)

## Was ein Team jetzt ausprobieren kann

| Aufgabe | Erwartetes Ergebnis |
| --- | --- |
| Den letzten Kursplatz gleichzeitig im Portal und über die App wählen | Eine Festbuchung. Das andere Mitglied entscheidet anschließend ausdrücklich über die Warteliste. Eine alte Absage berührt eine spätere Neuanmeldung auch nach einem Neustart nicht. |
| Während eines Scans den Standort wechseln oder die Kamera schließen | Eine verspätete Antwort bleibt beim ursprünglichen Auftrag. Die neue Eingabe bleibt erhalten. Der Doppelscan wiederholt die gewählten Leserbedingungen. |
| Am Übungsmanager die App-Frist während der Buchung erreichen | Buchung und Quittung werden gemeinsam zurückgenommen. Nach einer erfolgreichen Buchung lässt sich die bestätigte Quittung von einer neuen Verbindung abrufen. Für den App-Test beide Module aus derselben Ausgabe starten. |
| Einen Ausfall mit bereits 64 offenen Meldungen üben | Der Ferndienst zeigt den ausstehenden Fall. Bei Rückkehr des Lesers vor dem nächsten freien Platz folgt eine Nachsicht mit Beginn und Ende, ohne erneuten Alarmversand. |
| Einen Besuch nach dem Monatsabschluss bestätigen | Der ursprüngliche Partnerbericht bleibt unverändert. Ein weiterer tatsächlicher Besuch erzeugt einen getrennt prüfbaren Nachtrag. Historische Vorgänge ohne passende lokale Auftragsbindung bleiben in Klärung. |
| Eine Tageskarte verspätet nachberechnen | Ein Tarifwechsel seit dem Durchgang sperrt die Rechnung. Eine eindeutige Grundlage zeigt Zeitfenster, Preis und Startgebühr. Bei Freigabe entsteht eine verbrauchte Karte ohne weiteres Zutrittsrecht. |
| Ein großes Gegenjournal vergleichen | Im Labor ergaben 22.010 Buchungen pro Standort je eine Freigabe. Ein fehlender Abschnitt, eine doppelte Referenz oder ein Cent Abweichung verhinderten sie. Die [Monatsprüfung](finanz319.md) erklärt die Grenzen. |
| Die Archivablage beobachten | Quelle und Kopie zeigen die Aktualität der Daten unabhängig vom Prüfbericht. Bei 3.687 von 4.096 Dateien beginnt die Warnung. Keine automatische Löschung. |

## Daten und Architektur

Vor der ersten Änderung prüft der Manager vorhandene Datenbanken lesend. Bei einem Konflikt die Ausgangsdatei aufbewahren. Fremde Dateien, unbekannte Versionen und unvollständige Module werden abgewiesen. Die Prüfungen umfassen Verweise, Mitglied und Vertrag am Beleg sowie den gespeicherten Studioauftritt. Für die Wiederherstellung wird die vollständige Struktur verlangt. Bei einer WAL-Datei ohne gemeinsamen Index muss ausreichend Platz für eine private Prüfkopie vorhanden sein.

In einem frühen gleichzeitigen Startversuch gab es einen Konflikt beim Wechsel zum WAL-Modus. Nach einer begrenzten Wiederholung des Wechsels gelangen im lokalen Test 75 Neuanlagen mit je acht gleichzeitigen Starts. Das belegt einen lokalen Startablauf. Für eine gemeinsame Schreibentscheidung auf mehreren Servern bleibt BET-12 offen.

Standortprofil und Markenauftritt liefern bei einer Wiederholung die ursprünglich bestätigte Revision und den aktuellen Stand. Bei früheren Quittungen kann die bestätigte Revision unbekannt sein. Ältere Teamoberflächen ohne Auftragskennung und Kursrevision müssen vor einer Kursänderung aktualisiert werden.

Die Monatsauswertung gruppiert das Journal einmal. In Sued sank die Zahl der SQLite-Schritte mit 4.000 zusätzlichen Belegen in der synthetischen Probe von rund 129 Millionen auf rund 785.000. Die Rückgaben blieben gleich. Eine unabhängige Zahlung in Sued war während der lesenden Monatsauswertung für Nord möglich. Eine Freigabe prüft die Buchungen nochmals in ihrer Schreibtransaktion.

## Prüfschritte für ein konkretes Paket

Die produktiven Abnahmen bleiben im [Backlog](BACKLOG.md) getrennt von den funktionalen Prüfungen. Bei der Prüfung einer selbst erzeugten Komplettausgabe im frischen Bauverzeichnis mit passendem Handbuch und separater Offline-APK ausführen.

```sh
python3 -B scripts/kandidat349.py ../Testpaket.zip --apk ../ShapeMyGym_3.27.0_Offline.apk --volltest
```

Der [Paketprüfer](../scripts/kandidat349.py) vergleicht den Baucommit, das normalisierte Quellmanifest, die im ZIP enthaltene Quellkopie, die Privatlizenz, die Referenz der 40 Laufzeitdateien und gegebenenfalls die APK. Erst nach Übereinstimmung startet er genau diese Paketbytes in einem neuen temporären Ordner. Er prüft die isolierte Laufzeit, Anmeldung, Abschaltung und das Modulverzeichnis. Mit `--volltest` müssen alle vier Gruppen mit konsistenter Gesamtzahl abschließen. Ausgelassene Tests bleiben separat ausgewiesen. Der lokale Baucommit identifiziert den verwendeten Git-Bestand. Bei abweichendem Git-Objektformat dient das normalisierte Quellmanifest zum Inhaltsvergleich.

Der JSON-Bericht nennt Prüfsummen, Modulzahlen, Laufzeit und offene Karten. Bei einem Abbruch gibt es keinen positiven Bericht. Auch ein vollständiger Paketlauf setzt `stabil` nicht selbsttätig. Für eine echte Freigabe fehlen unter anderem unabhängige Geräte, Wiederanlauf im Zielnetz, externe Fachabnahmen und ein vollständiger Dauerlauf für denselben Quellstand. Ein Lauf aus R3 gilt nur für R3. Die Offline-APK wurde mit den aktuellen Webdateien neu gebaut und mit einer eigenen Testsignatur geprüft. Sie ist kein signaturgleiches Update der früheren Demo. Für den Test ein separates Android-Profil verwenden. Die Webvorschau enthält dieselben Oberflächenänderungen.

## Wiederholbare Teilprüfungen

```sh
python3 -B -m unittest tests.test_bestand346 tests.test_konfiguration326 tests.test_verwaltungsvertrag325
python3 -B -m unittest tests.test_buchung347 tests.test_finanzen348 tests.test_finabschnitte348
python3 -B -m unittest tests.test_besuche350 tests.test_incidents tests.test_edge316 tests.test_link
python3 -B -m unittest tests.test_diagnostics tests.test_betrieb317 tests.test_archiv317 tests.test_monitor317
python3 -B -m unittest tests.test_dauerprobe329 tests.test_dauerstand344 tests.test_kandidat349
python3 -B scripts/kurzlauf351.py
node tests/browser/standort347.js
```

Für die Kurzläufe je fünf Paare mit zwei unabhängigen Diensten starten. Jeder Lauf erhält einen frischen Bestand. Die Prüfung kontrolliert auch, dass ein Teilprotokoll ohne Schlusszeile niemals einen Dauerbetrieb bestätigt. Der zusätzliche Windows-Lauf prüft dieselbe Folge mit Python 3.12 und 3.13. Die ursprüngliche sporadische Störung bleibt ohne gesicherte Ursachenfeststellung dokumentiert.

Die fachlichen Tests verwenden synthetische Daten und teilweise eine kontrollierte Uhr. Die Browserproben ersetzen keine Kamerahardware und keine Prüfung mit einem Bildschirmleseprogramm. Die reale Verfügbarkeit des Studios und die Erreichbarkeit eines Bereitschaftsteams sind separat abzunehmen.
