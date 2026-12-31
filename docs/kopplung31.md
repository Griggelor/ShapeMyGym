# Anschluss an den Fitnessstudio Manager

**Historischer Vergleich der Version 3.1.** Ab 3.2 steht ein [eigenständiger Anschluss](kopplung32.md) für Manager 0.2.0 und kompatible Nachfolger zur Verfügung. Die damaligen Vergleichspakete sind hier nicht enthalten.

## Was sich heute verbinden lässt

Im Paket 3.1 startet **01_Simulator.cmd** das gekoppelte Labor. **Verwaltung** öffnet die dazugehörige Managementsoftware im Browser. Beide Fenster sehen die gleichen Vorgänge des gewählten Spielstands. Die Verwaltung hat den Stand 0.1.1 als gemeinsame Basis. Sie wurde um die Laboranbindung und die Bearbeitung von Zutrittsfällen erweitert.

| Ausgangspunkt | Ergebnis der Prüfung | Praktische Konsequenz |
| --- | --- | --- |
| Separates Windows-Paket 0.1.1 | Eigener lokaler Dienst und eigener Datenbestand. Die Laboranbindung, die neueren Adapter und die Fallbearbeitung fehlen. | Das unveränderte Programm besitzt keinen Schalter für diesen Simulator. Den Laborstarter verwenden. |
| Originale Weboberfläche 0.1.1 | Die neun Dateien aus dem Originalordner `web` liefen mit der Laborverwaltung. Die fünf ursprünglichen Browserabläufe bestanden. | Die geprüften bisherigen Bedienabläufe sind kompatibel. Für die neuen Ansichten die mitgelieferte Oberfläche 3.1 öffnen. |
| Eigenständige Verwaltung im Paket 3.1 | `Start_Windows.cmd` und `Start_Leer.cmd` bedienen eigene Datenbanken. Die Fallfunktionen im Labor erfordern einen Demo-Spielstand. | Die Startdateien eignen sich für getrennte Verwaltungstests. |
| Echte Partner | Weder echte Zahlung noch Zutrittsfreigabe, Videodaten oder Partnergutschrift sind aktiviert. | Für den Produktivbetrieb fehlen weitere Implementierung und Abnahme. Eine URL-Änderung genügt nicht. |

Der Browsertest bindet ausschließlich die anhand von SHA-256 geprüften Webdateien in eine temporäre Instanz ein und fügt das Prüfskript im Speicher hinzu. Der Server des alten Pakets, seine Startdateien und seine Datenbank werden dabei nicht ausgeführt oder migriert.

## Architekturentscheidung

Die **Auswertung des Durchgangs** ist ein eigener technischer Dienst. In dieser Version liegt er als austauschbare Funktion im dritten Prozess bei den Testpartnern. Damit bleiben drei Prozesse und drei Datenbanken. Bei einer späteren realen Anbindung kann der Messdienst direkt an der Tür laufen. Der Simulator kennt den Ablauf tatsächlich. Die Verwaltung muss ihn aus den gemeldeten Beobachtungen und ihrem Zutrittsjournal rekonstruieren.

1. **Spielwelt** führt die Personen, den Zeitverlauf und die reale Belegung des *Modells*. Ein virtueller Scan durchläuft die Zutrittsprüfung der Verwaltung. Ein zweiter Gast erhält dabei keine weitere Berechtigung.
2. **Testpartner** verarbeitet eine synthetische Zählung. Der Testadapter sendet die Messprobe über einen internen Kanal an den Partnerprozess. Seine Antwort enthält Zeitpunkt, Leser, Anzahl, Richtung und Modellwert. Der Zähldienst erhält keinen Mitgliedsnamen, keinen Vertrag und keine Bilder. Eine Zeugenaussage kann den Zähldienst ersetzen. Mitteilung und zeitliche Verzögerung bleiben reproduzierbar.
3. **Verwaltung** übernimmt den Hinweis einmal je Referenz am Standort. Der Standort und die Berechtigung stammen aus dem Verwaltungskontext. Das Modul vergleicht bestätigte Öffnungen im Zeitfenster und zeigt passende Personen zur Auswahl. Die Entscheidung über Namensauskunft und Frist, die Rechnung sowie alle Zahlungsvorgänge liegen dort. Eine Bewertung, ein Zeitablauf oder ein Sensorwert allein löst keine Rechnung aus.

Die Meldung enthält den ursprünglichen Zeitpunkt in UTC. Ein späterer Empfang und beide Ausprägungen der doppelten Ortsstunde im Herbst bleiben unterscheidbar. Ein Treffer belegt die Einlösung einer Berechtigung. Wer die zusätzliche Person tatsächlich eingelassen hat, bleibt eine eigene Sachfrage.

## Kimaldi und spätere Partner

Der hier angenommene Leser ist **Kimaldi Kapri Online**. Im [Herstellerhandbuch](https://www.kimaldi.com/documentos_kimaldi/Kimaldi/KapriOnline/Kapri-Guide-ES.pdf) beschreiben die Abschnitte zu CLOUD die Übermittlung ausgewählter Ereignisse vom Terminal an einen Server per HTTP POST mit JSON. Die Auswertung sollte deshalb das gespeicherte Journal mit der Messzeit abgleichen. Im Labor erzeugt der virtuelle Leser eine synthetische Nachricht. Eine nachträgliche Personenabfrage am realen Gerät wird weder vorausgesetzt noch getestet. Modell, Firmware, Betriebsart, Uhrensynchronisation, Gerätekennung und tatsächlicher Türkontakt müssen noch verifiziert werden.

| Anbindung | Heutiger Stand | Vor einem echten Betrieb |
| --- | --- | --- |
| Kapri | Testnachrichten, Leser, Zutrittsentscheidung und Türzustände | Testgerät einschließlich Uhrabweichung, Wiederholung, Kontakt und Netzunterbrechung abnehmen |
| EGYM Wellpass | Lokale HTTP-Teilprofile für Verknüpfung und Zulassungsprüfung | Freigegebenes Partnerkonto, Vertragsprofil und Abnahmedaten |
| Epassi / Hansefit | Lokaler fachlicher Ablauf für Nachweis, Besuch und Abgleich | Technische Spezifikation und Zugang für die konkrete deutsche Integration |
| Zahlungsdienst und Bank | Mollie-Teilprofile, Rückmeldungen, simulierte SEPA-Vorgänge und Mahnlauf | Zugänge und serverseitiger Schlüsselspeicher, echte Zahlungs- und Rückgabedaten, Abgleich und Abnahme |
| Zählung oder Video | Generierte Ereignisse mit vorgegebenen Testwerten | Ereignisformat, Qualität der Messung und Fehlalarmquote mit realem Gerät prüfen. Zweck, Rechte und Löschkonzept klären. |

Die Zuordnung und die Berechnung an die einlassende Person sind **Testregeln**. Vor einem Einsatz mit echten Menschen sind Anspruchsgrundlage und Vertragsbedingungen, Auskunftsprozess, datenschutzgerechte Erfassung und die Bearbeitung von Einwänden getrennt zu prüfen. Der Name eines Gastes allein ist keine verifizierte Rechnungsanschrift.

## Übergabe an die Manager-Entwicklung

Eine gemeinsame Codebasis im Manager beibehalten, damit Änderungen an der Zutrittsentscheidung, der Fallbearbeitung und den Belegen für beide Betriebsarten gleich bleiben. Die Zugangsdaten und alle für die Spielwelt reservierten Steuerbefehle müssen außerhalb eines künftigen Echtprofils bleiben.

| Aufgabe | Dateien im Paket |
| --- | --- |
| Fallregeln, Auswahl, Testpostfach und Beleg | `app/incidents.py`, `app/studio.py`, bestehende `app/finance.py` |
| Darstellung, Falllink und Beitragsfilter | `web/incidents.js`, `web/incidents.css`, `web/main.js`, `web/finance.js`, `web/shell.js`, `web/index.html` |
| Fachbefehle und lokaler Prozesskanal | `app/server.py`, `app/manager_node.py`, `app/lab.py` |
| Simulierter Messdienst und Transport | `app/passage.py`, `app/providers_local.py`, `app/providers_http.py` |
| Zeit, Personen und Animation | `app/sim_engine.py`, `app/sim_life.py`, `web/sim/` |
| Prüfungen | `tests/test_incidents.py`, `tests/test_unstaffed.py`, `tests/browser/night.js`, `tests/browser/manager-011.json` |

Für die nächste gemeinsame Version empfiehlt sich eine stabile, versionierte Verwaltungsschnittstelle mit getrennten Verträgen für Einlass, Beobachtung, Finanzvorgänge und Rückmeldungen. Die aktuellen privaten Prozessbefehle sind innerhalb des Pakets gekoppelt. Eine separat installierte externe Verwaltung kann sie noch nicht als freigegebene Netzschnittstelle ansprechen. Neue Adapter zuerst in einer Partner-Testumgebung gegen dieselben Geschäftsabläufe prüfen. Eine Betriebsart erst beim Start der Verwaltung auswählen und dabei eigene Datenbestände und Berechtigungen erzwingen.

Die [Testprofile](partner3.md) zeigen die heutigen Abweichungen. Die [Fallregeln](faelle.md) dokumentieren die Geschäftsvorgänge. Der [Browsertest](../tests/browser/README.md) prüft die Bedienabläufe.
