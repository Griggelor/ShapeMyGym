# ShapeMyGym · Entwicklungsziele

[Nachprüfung R8c](Nachpruefung361.md) · [Prüfbericht R8b mit GitHub-Läufen, Paketkennungen und offenen Abnahmen](Pruefstand360.md)

[Stabilisierung R4](Stabilisierung349.md) · [Gesamtreview 3.27.0 R3](Gesamtreview345.md) · [Backlog](BACKLOG.md)

**3.27.0 · Lokaler Testbetrieb.** Die Software verwendet zwei neutrale Teststandorte und hält den Studioauftritt vom Produktnamen getrennt. Hinweise zum Start und zum Prüfen der Standorttrennung stehen im [Einstieg](Einstieg323.md).

## Woran sich das Projekt messen lassen soll

- **Studioleitung** kann für jeden Standort offene Aufgaben, Einnahmen und Abweichungen bis zum zugrunde liegenden Vorgang verfolgen.
- **Empfang und Ferndienst** können eine unterbrochene Schicht übernehmen. Bei unklaren Zutrittsmeldungen bleibt erkennbar, welche Entscheidung noch aussteht.
- **Mitglieder** können ihre eigenen Buchungen, Hinweise und Antworten auch nach einem Gerätewechsel wiederfinden. Ein gesperrtes Gerät verliert den Zugang.
- **Entwicklung und Qualitätssicherung** können denselben Testfall mit einer festen Ausgangslage wiederholen und die Folgen einer Änderung in beiden Studios vergleichen.
- **Betrieb** kann die aktuellen Daten sichern, auf einem anderen Rechner wiederherstellen und die Zeit bis zur Wiederaufnahme messen. Die [Roadmap](../ROADMAP.md) führt vom Einzelplatz bis zu mehreren eigenen Servern.

Die [Funktionsübersicht](Funktionen.md) beschreibt den heutigen Umfang. Der [Systemaufbau](Systemaufbau.md) erklärt, wie die Anwendungen dabei zusammenarbeiten.

## Was als erledigt zählt

Neue Funktionen mit synthetischen Daten für beide Standorte prüfen. Normalbetrieb, abgewiesene Eingaben, Wiederholung, Wiederanlauf und die passende Anleitung gehören zusammen. Die [aktuellen Prüfergebnisse](../STATUS.md) lassen sich von den Beispielen in den Fachkapiteln unterscheiden. Externe Nachweise separat dokumentieren.

## Teilabnahmen 3.27.0

Die [Roadmap](../ROADMAP.md) hält die Ergebnisse zu Vertragswechsel, Profilkonflikten, Finanzlisten und lokaler Übernahme getrennt von den offenen Abnahmen fest. Das [separate Journal](Kontrolljournal330.md) erprobt die Nachführung auf einem Ersatzbestand. Im [Datenbanklabor](PGWechsel330.md) sollen nach dem geplanten Wechsel die Wiedereingliederung und später das Verhalten während einer Netztrennung geprüft werden.

Die [Kursprobe](PGKurse331.md) prüft in einem separaten Cluster das Nachrücken sowie die Rekonstruktion aus bestätigten Belegen. Bei der Übernahme müssen die Zugriffsrechte der beiden Standorte erhalten bleiben. Die [Sicherheitsanforderungen](../SECURITY.md) gelten auch für jedes weitere Serverprofil. Ein zukünftiger Zugang von einem persönlichen Telefon braucht einen eigenen Anmeldeweg sowie den Nachweis, dass eine Sperre am nächsten Server sofort wirkt.

### Fortschritt mit den Werkzeugen in R2

Der [Modulexport](Modulpaket335.md) bietet eine Verwaltung ohne Spielwelt und eine unabhängige Vorschau. Die [Speicherübersicht](Betriebsplan336.md) führt den Katalog und den tatsächlichen Platzbedarf zusammen. Bei der Übernahme sind [Zielauswahl](Journalwahl337.md), [Belegabgleich](PGBeleg334.md) und [Zugang zur Kursvergabe](Kurszugang338.md) getrennte Prüfungen. Die Übernahme des vollständigen laufenden Studios auf einem unabhängigen Ersatzrechner ist weiterhin eine eigene Abnahme.

## Schwerpunkte

- Der [Architekturplan](Architektur_Eigenbetrieb.md) und die [Roadmap](../ROADMAP.md) beschreiben die Trennung von Verwaltungsoberfläche, Backend, Simulation und Mitglieder-App sowie die Abnahme für den Eigenbetrieb.
- Das [Modulverzeichnis](module3223.md) beschreibt den bisherigen Umfang der Speicherverwaltung und die erlaubten Abhängigkeiten. Die Standortprofile haben einen [eigenen Verlauf](standorte322.md).
- [Altfälle](altfaelle3222.md), [Finanzlisten und Posteingang](listen3221.md), [Aufgaben](aufgaben321.md), [Vertragsparteien](parteien321.md) und [Rückspielvergleich](abgleich321.md) bilden zusammen eine standortübergreifende Probe.
- Die [Betriebsprobe](betrieb320.md) und die [Notfallübung](notfall318.md) bereiten die spätere Prüfung mit unabhängigen Rechnern vor. Der Standortwechsel innerhalb einer einzelnen Installation weist keine Hochverfügbarkeit nach.

## Nächste Arbeit in der Reihenfolge des Betriebsrisikos

1. **Modulgrenzen und Speicher.** Die bestehende Erfassung auf weitere Speicherorte und Gerätekonfigurationen ausdehnen. Zuständige Module, Konfigurationsquellen und Speicherorte maschinenlesbar führen. Abweichungen und unzulässige Zugriffe durch Modulprüfungen erkennen. Danach weitere Betreiber- und Gerätewerte zentral verwalten.
2. **Last und Zusammenarbeit.** Die [automatischen Lastproben](ErweiterteTests.md) für Belege, Dokumente, Post und Fotoquoten mit der [Mandatsprobe](Mandate330.md) verbinden und bei gleichzeitigen Geschäftsabläufen über mehrere Dienste wiederholen. Bei Änderungen zwischen zwei Seiten einen konsistenten Stand ermöglichen. Die [Buchungsprobe](../scripts/architekturprobe.py) mit alten und neuen Clients wiederholen. Die vollständigen Exporte erhalten.
3. **Mitgliederzugang auf eigenen Geräten.** Vom Teamplatz getrennte Geräteberechtigungen und Widerruf, Anmeldung ohne Verwaltungsprofil, Testtransporte der nativen Projekte und Wiederherstellung laufender Buchungen ausarbeiten. Bestehende Offline-Ausgabe separat erhalten.
4. **Fachliche Restpunkte.** Zuordnungen für unabhängige Gegenjournale, Übergabe an die Buchhaltung, Altfälle, Prüfung von Löschung und Rückspiel, Kalibrierung der Simulation sowie Tastatur- und Bildschirmleserzugang abarbeiten. Danach den gesamten Modulkatalog erneut prüfen.
5. **Betriebsgrenzen.** Windows-Aufgabenplanung und Linux-Dienstbetrieb nach Kaltstart mit getrennten Konten, Startprotokoll, Kontrollplatz und Archivziel abnehmen. Unterbrechung während Vormerkung, Sicherung und Bestandsübernahme prüfen. Das Archiv bleibt lesend. Bei Platzmangel einen eigenen, kontrollierten Aufbewahrungsprozess mit nachvollziehbarer Entscheidung der Leitung ausarbeiten.

## Externe Abnahmen

- Native Starts auf den vorgesehenen Windows-11-Rechnern ohne Entwicklungsinstallation sowie Android- und iOS-Geräte. Veröffentlichung und Signierung bleiben getrennte Entscheidungen.
- Separates Sicherungsmedium und zweiter physischer Rechner. Ein durchgehender 72-Stunden-Lauf mit überwachter Kontrollstelle, Stromunterbrechung in einer gesonderten Probe und Wiederherstellung auf einem Ersatzgerät.
- Freigegebene Vergleichsdateien für den Monatsabgleich und die tatsächlichen Partner. Bei fehlender Gegenquelle bleibt der fachliche Abgleich offen.
- Leser, Türkontakte, Alarmempfang, Fernreaktion und Personalübergabe. Nord zuerst, Sued als eigene Abnahme. Keine Live-Türbefehle oder Partnermeldungen aus der Entwicklungsumgebung.

## Je Runde

Änderungen in kleinen, nachvollziehbaren Schritten einchecken. Versionsnummern und Dokumentation fortführen. Die Fachtests mit der Paketlaufzeit, die neuen Tests mit einer zweiten Laufzeit, Browserabläufe, Dienststart, Rückspiel und eine frische Paketkopie prüfen. Die Prüfsummen und die enthaltene Quellhistorie mit der lokalen Revision vergleichen. Einschränkungen im Status ausweisen. Die ausgelieferte Kopie enthält keine privaten Betriebsdaten.
