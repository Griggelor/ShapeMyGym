# ShapeMyGym · Gesamtreview 3.27.0 R3

**Entscheidung vom 31. Dezember 2026** · ShapeMyGym bleibt eine lokale Testausgabe für synthetische Daten. Für den nächsten Zyklus haben korrekte Buchungen, intakte Bestände und belastbare Betriebsanzeigen Vorrang vor neuen Funktionen. Für echten Studiobetrieb, externen Mitgliederzugang oder automatische Übernahme fehlt die Abnahme.

[Alle 85 Karten mit Belegen und Abnahmekriterien](BACKLOG.md) · [Roadmap](../ROADMAP.md) · [Status](../STATUS.md) · [Tests](Tests.md)

## Was ist noch offen?

81 Karten sind offen. 40 betreffen konkrete Befunde am Verhalten, am Code oder an der Prüfung. 17 sind geplante Erweiterungen, 19 ausstehende Abnahmen und 5 fachliche Entscheidungen. Vier Korrekturen sind einschließlich ihrer Nachweise im Backlog erhalten.

| Priorität | Offen | Bedeutung |
| --- | ---: | --- |
| P1 | 39 | Darunter 21 konkrete Befunde. Die übrigen 18 betreffen die Voraussetzungen für die jeweilige Betriebsart. |
| P2 | 39 | Bedienbarkeit, Qualität, Datenumfang oder Erweiterung des Betriebs |
| P3 | 3 | Zusätzliche Standorte und Vorbereitung des Vertriebs |

So kann die lokale Simulation weiter benutzt werden, während etwa die physische Geräteabnahme noch fehlt. **Nur neue private Testordner und neue Datenbankpfade verwenden.** Bereits vorhandene Dateien vor einer Übernahme getrennt sichern und bis zur Klärung von [ARCH-01](BACKLOG.md#arch-01) und [ARCH-02](BACKLOG.md#arch-02) außerhalb der Testausgabe belassen.

## Produktentscheidung

Der größte Nutzen des Konzepts liegt im gemeinsamen Durchspielen einer Schicht. Ein Team kann dieselbe fachliche Entscheidung in Verwaltung, Portal und Testlabor nachvollziehen. Das gelingt für viele Einzelvorgänge. Die kritischen Unterschiede zeigen sich, wenn eine Antwort verspätet eintrifft, eine Entscheidung wiederholt wird oder sich der Stand zwischen Anzeige und Bestätigung ändert.

Ein Beispiel ist der letzte Kursplatz. Der bisherige Architekturtest meldet in beiden Studios eine Buchung, einen Konflikt und ein Nachrücken. Der sichtbare Portalbutton benutzt einen anderen Fachweg. Wenn die App den Platz inzwischen belegt, kann aus dem ursprünglich gewünschten Buchen unmittelbar eine Wartelistenanmeldung werden. Ein zweiter Fall betrifft eine verspätete alte Stornierung nach einer Neubuchung. Die Korrektur gehört an die gemeinsame fachliche Entscheidung und in einen Test über den tatsächlich sichtbaren Button.

**Ziel für den nächsten Meilenstein** · Ein begleitetes, wiederholbares Übungsstudio, in dem Mitglied, Empfang und Leitung denselben Vorgang nach Neustart erklären können. Die erste Abnahme gilt für Nord und anschließend separat für Sued. Echte Zahlung, Anbieterkommunikation, Türsteuerung und Kundendaten bleiben außerhalb dieses Schritts.

## Zehn Perspektiven

| Perspektive | Was trägt | Was jetzt zählt |
| --- | --- | --- |
| [Mitglieder und Empfang](BACKLOG.md#ux) | Für die App gibt es eine ausdrückliche Buchungsabsicht und Quittungen. | Portalabsicht und Stornierungen angleichen. Alte Leserantworten und abgebrochene Kameraaktionen dürfen nicht in einen späteren Dialog gelangen. |
| [Buchhaltung](BACKLOG.md#fin) | Die monatliche Kontrollrechnung und der technische Gegenvergleich sind nutzbar. | Erstattung bei ungeklärtem zweitem Zahlungsversuch sperren. Zeitfolge und Verwertbarkeit großer Exporte prüfen. |
| [Zutritt und Partner](BACKLOG.md#zut) | Labor, Klärfälle und Ferndienst bilden getrennte Abläufe ab. | Scanentscheidung, Partnerregistrierung und bestätigten Besuch getrennt führen. Verspätete Klärungen auch im Folgebesuch und Monatsnachtrag berücksichtigen. Bei voller Fallliste darf eine Störung nicht verschwinden. |
| [Daten und Architektur](BACKLOG.md#arch) | Modulverzeichnis, Profile, getrennte Übungsbestände und Exporte schaffen prüfbare Grenzen. | Vor der ersten Änderung Datenbanktyp, Version und Fachverweise prüfen. Oberfläche und Backend bleiben gemeinsam auszuliefern. |
| [Betrieb und Hochverfügbarkeit](BACKLOG.md#bet) | Wiederanlauf, Übertragung von Belegen und Schreibwechsel sind im Labor prüfbar. | Alter der letzten verwendbaren Sicherung, vollständiges Zeitprotokoll und Übernahme auf eigenständigen Rechnern nachweisen. |
| [Server und Zugriffsrechte](BACKLOG.md#sec) | Der Einzelserver koordiniert App-Freigaben über seine lokalen Wege und Teamplätze. | Eigenständige Mitgliedsgeräte, verbindlicher Widerruf zwischen Servern und eigener Betriebsweg für externe Verbindungen fehlen. |
| [Datenschutz und Support](BACKLOG.md#dat) | Einzelabruf von Fotos und ein technischer Diagnosebericht mit begrenzten Feldern sind vorhanden. | Gesprächsabschluss, Bearbeitungsentscheidung und Ausführung einer Löschung unterscheiden. Ältere Sicherungen berücksichtigen und unvollständige Ausgaben kennzeichnen. |
| [Simulation und Zwilling](BACKLOG.md#sim) | Spielstände, lokale Dienste und Beobachtung sind separat startbar. | Tatsächlichen Leser, Ablehnung, Warteliste und zeitliche Reihenfolge korrekt abbilden. Vor Kapazitätsprognosen Modellannahmen kalibrieren. |
| [KI und MCP](BACKLOG.md#ki) | Modellvorschläge führen nach Bestätigung zu internen Prüfaufgaben. | Konkreten Modellhost, Rollenumfang und Freigabeprozess vor Verwendung mit Betriebsdaten entscheiden und prüfen. |
| [Qualität und Produktsteuerung](BACKLOG.md#qs) | Fachtests, Geräteprojekte, CI und Offline-Handbuch sind vorhanden. | Reale Betriebsabläufe als Regressionen pflegen. Last, Abschaltung, Bedienhilfen und Herkunft der tatsächlich genutzten Ausgabe nachweisen. |

## Welche Befunde bestimmen die Reihenfolge?

| Arbeitsfolge | Karten | Wann der Schritt endet |
| --- | --- | --- |
| 1 · Daten vor dem ersten Schreiben prüfen | ARCH-01 bis ARCH-05 | Unbekannte oder widersprüchliche Dateien bleiben beim Start bytegleich. Eine gültige Kopie lässt sich mit allen Referenzen öffnen und zurückspielen. |
| 2 · Kurs und Beleg eindeutig zuordnen | UX-01, UX-02, FIN-02, FIN-05 | Eine Absage trifft nur die gemeinte Buchung. Die Warteliste erfordert eine Entscheidung. Ungeklärte Beträge und widersprüchliche Zeitfolgen bleiben zur Prüfung offen. |
| 3 · Empfang und Zutritt abgleichen | UX-03, UX-04, ZUT-01 bis ZUT-05, SIM-01 | Abbruch und Standortwechsel bleiben wirksam. Nur bestätigte Besuche zählen, jeweils genau einmal am richtigen Standort. Lesung und Partnerregistrierung bleiben separat nachvollziehbar. |
| 4 · Betriebsnachweise belastbar machen | BET-01 bis BET-03, BET-05 | Frische Statusmeldungen verdecken keine veralteten Sicherungen. Erzeuger, Zwischenprüfung und Abschlussprüfung bewerten denselben Verlauf einheitlich. |
| 5 · Grenzen der Anwendungen fertigstellen | ARCH-08, ARCH-09, ARCH-11, ARCH-12, SEC-04 | Frontend, Backend, Simulation und App lassen sich mit definierten Versionen und Rückweg kombinieren. Der zentrale Katalog erkennt ausgelassene Felder. |
| 6 · Betrieb schrittweise abnehmen | SEC-01 bis SEC-03, SEC-05, DAT-01, DAT-02, DAT-05, BET-08 bis BET-13, UX-12, QS-02, FIN-08, ZUT-07, ZUT-08 | Erst Einzelplatz und Wiederherstellung, danach Ersatzrechner und parallele Dienste. Pro Zielumgebung eigene belegte Entscheidung. |

Schritte 1 bis 4 decken alle 21 offenen P1-Befunde ab und können parallel bearbeitet werden. Die weiteren P1-Karten betreffen Ausbau und Abnahmen. Die restlichen Punkte sind in den zehn Rollen vollständig aufgeführt. Die Priorisierung ist ein Vorschlag anhand der Folgen für Mitglieder und Betrieb.

## Architektur und zentrale Verwaltung

- **Backend** · Alle schreibenden Pfade sollen dieselben Regeln für Standort, Rolle, Auftragskennung, Revision und Quittung verwenden. Kursbuchung und Belegkorrektur dienen als erste Vergleichsfälle. Ein wiederholter Auftrag muss sein ursprüngliches Ergebnis von der heutigen Anzeige unterscheiden.
- **Verwaltungsfrontend** · Der Export enthält weiterhin Weboberfläche und Dienst. Erst getrennte Versionsverträge, Kompatibilitätsproben in beiden Richtungen und ein getesteter Rückweg erlauben unabhängige Aktualisierungen.
- **Simulation und digitaler Zwilling** · Das Einzelpaket enthält einen Testmanager mit lokalen Partnern. Spielhandlungen und beobachtete Leserereignisse sind verschiedene Sachverhalte. Aufzeichnungen bleiben getrennt von einem Verwaltungsbestand.
- **Mitglieder-App** · Die Offline-APK arbeitet ohne Netzwerkberechtigung. Die verbundenen nativen Projekte verwenden lokale Testwege. Ein persönliches Telefon braucht ein eigenes Geräteprofil mit Einzelwiderruf und einen eng begrenzten Mitgliederdienst.
- **Speicher und Variablen** · Das Register ist ein Anfang. Konfiguration, Speicherorte, Zuordnung und Änderungsrechte brauchen je Wert eine maßgebliche Definition. Ein wirksamer Test lässt kontrolliert einen Eintrag fehlen und erkennt genau diese Abweichung. Zentrale Verwaltung bedeutet keine gemeinsame Ablage sämtlicher Schlüssel und Fachdaten.
- **Mehrere Server** · Zuerst eine nachvollziehbare Übernahme mit genau einer gültigen Schreibberechtigung. Danach parallele Anwendungsinstanzen mit gemeinsamer Rechteentscheidung und dauerhaften Quittungen. Der [PostgreSQL-Versuch](PGAbsicht342.md) setzt den Erhalt des lokalen Auftragsjournals voraus. Bei Verlust des gesamten Rechners bleibt die fachliche Übernahme offen.

## Sicherheit und Datenschutz

Bewertet wurden die vorgesehenen Schutzmaßnahmen, ihre Dokumentation und die vorhandenen Funktionstests. Der Prüfrahmen umfasst weder einen Penetrationstest noch die Konfiguration eines realen Internetservers. Es wurden keine fremden Systeme, realen Mitgliedsdaten oder Partnerzugänge verwendet.

Der [Zugangsplan](../SECURITY.md) beschreibt die lokalen und privaten Wege. Das öffentliche Repository macht keine laufende Installation erreichbar. Die Browserports der Testausgabe bleiben lokal. Für den Einzelserver sind gemeinsame Vergabegrenzen und die Prüfung unmittelbar vor der App-Buchung nachgewiesen. Die [Abgrenzung zum getrennten Übungsmanager](AppFreigaben343.md) bleibt bestehen.

Für eine spätere externe Betriebsart gelten eigene Entscheidungen zu Gerätefreigabe, Rücknahme, Betriebsgrenzen, Zertifikatswechsel, Wiederherstellung und Support. Die [Python-Dokumentation zum lokalen HTTP-Server](https://docs.python.org/3.13/library/http.server.html) und die [OWASP-Hinweise zum Sitzungsende](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) dienen als Orientierung. Eine Freigabe für öffentlichen Verkehr wird daraus nicht abgeleitet.

## Prüfgrundlage und Messwerte

Ausgangspunkt war der R2-Stand und die laufende Testausgabe R3. Drei parallel arbeitende Reviewer und eine übergreifende Gegenprüfung haben die Sichtweisen mit [SW-Review.txt](../SW-Review.txt), dem [älteren Konzeptreview](Konzeptreview319.md), den Modulhandbüchern und dem [Entwicklungsziel](ENTWICKLUNGSZIEL.md) abgeglichen. Der Umfang ist ein risikobasiertes Gesamtreview. Es wurde keine vollständige Einzelprüfung jeder Quellzeile vorgenommen.

| Probe | Beobachtung | Reichweite |
| --- | --- | --- |
| Modulprüfung und Struktur | 247 Quelldateien in der Modulprüfung. In den Python-Dateien direkt unter `app/` enthielt der Syntaxbaum 1.748 Funktionsdefinitionen, davon fünf mit über 100 Zeilen. | Länge dient der Auswahl für die Wartbarkeitsprüfung. Der eigentliche Test vergleicht Fachentscheidungen. |
| Bestehende Tests der Reviewer | Architektur 99, Portal 27, Finanzen 91, Zutritt 62, Simulation 46 bestanden. Zusätzlich 70 erfolgreiche Tests zum korrigierten Modulbau und Finanzbereich. | Die Gruppen überschneiden sich mit der Gesamtsuite. Keine Addition zu einer höheren Gesamtzahl. |
| Datenbankstart | Bei einer fremden Datei mit einer Mustertabelle entstanden sowohl beim Demo- als auch beim Leerstart 33 Tabellen. In einer zweiten unabhängigen Probe bestätigt. | Vorhandene abweichende Testdateien. Kein Nachweis, dass reguläre Buchungen solche Dateien erzeugen. |
| Zahlungen | 351 Cent ließen sich bei 639 Cent ungeklärtem Rest erstatten. In einer zweiten Probe wurde eine auf den Vortag zurückgesetzte Erstattung beim Monatsabschluss akzeptiert. | Getrennte Datenbanken je Studio, ausschließlich Übungszahlungen und simulierte Uhr. |
| Skalierung | Bei 22.010 Buchungen lagen die Monatsdateien über der Importgrenze. Bei 4.000 zusätzlichen Belegen sank die gemessene SQLite-Arbeit mit einem temporären Vergleichsindex von rund 129 Millionen auf 669.000 Schritte. | Das ist ein Laborvergleich. Der Index gehört bislang zu keiner ausgelieferten Migration. |
| Empfang und Zwilling | Zwei Portalabläufe über HTTP, sechs isolierte JavaScript-Proben sowie fünf Beobachtungen zu Spielwelt und Zwilling. | Die Kameraabläufe sind simuliert. Echte Geräte und Bedienhilfen bleiben eigene Abnahmen. |
| Dauerbetrieb | Der neue Einzelserverlauf begann am 31.12.2026 um 21:36 Uhr MEZ. Aus getrennten Zwischenständen wird keine gemeinsame Laufzeit gebildet. | Der Lauf ist offen. Die Bewertung setzt zusätzlich übereinstimmende Prüfer nach BET-02 und BET-03 voraus. |

Für den korrigierten Paketcode 2c0ea08f bestanden alle 24 Jobs der [regulären Prüfung](https://github.com/Griggelor/ShapeMyGym/actions/runs/53036600805) und der [erweiterten Prüfung](https://github.com/Griggelor/ShapeMyGym/actions/runs/53036600796). Je Python-Version (3.12 und 3.13) liefen unter Linux 1.689 Fachtests erfolgreich und 10 blieben ausgelassen, unter Windows 1.679 erfolgreich und 20 ausgelassen. Chrome bestand 244 Prüfungen in 19 Gruppen. Diese Ergebnisse gehören zum genannten Code vor dem zusätzlichen Reviewtest.

Die Zusatzproben sind in den Karten mit Ausgangslage und erwarteter Wirkung beschrieben. Sie sind noch nicht sämtlich automatisiert. Für jede Korrektur soll der zugehörige Fehlerfall als Regressionstest erhalten bleiben.

## Bereits korrigiert und weiterhin offen

Die [Revision für die Einzelpakete](https://github.com/Griggelor/ShapeMyGym/commit/2c0ea08faef6e3d7083c25580b256f5f689c901c914e68c29190168d290b4a9b) schließt FIN-01 und erweitert für BET-07 die Filter der Plattformtests. Frühere einzelne Verwaltungspakete können trotz erfolgreichen Starts keine Monatsübersicht liefern. Nur die neu gebauten Kopien für diese Probe verwenden. QS-11 und QS-12 dokumentieren den aktualisierten Einstieg und die korrigierte Testumgebung.

Ein lokaler Zeitablauf beim Beenden und ein sporadisch fehlgeschlagener Windows-Kurzlauf bleiben in QS-02 und QS-08 ausdrücklich offen. Zwei lokale Serien mit je 20 regulären Abschaltungen sind ein Teilnachweis. Ein grüner Quelltest ersetzt keine Abnahme des konkreten Windows-Pakets.

**Freigabe** · Lokale Übungen in neuen Beständen sind möglich. Eine bestehende Installation wird nicht umgestellt. Es gibt keinen stabilen Release, keine Freigabe für öffentliche App-Nutzung und keine Zusage für Hochverfügbarkeit.
