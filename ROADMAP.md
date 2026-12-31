# ShapeMyGym · Roadmap für den Eigenbetrieb

**Ausgangspunkt 3.24.0 · 31.12.2026.** Die portable Installation bleibt als eigenständige Übungsumgebung nutzbar. Jede Stufe muss sich mit synthetischen Daten und einer Wiederanlaufprobe nachweisen lassen.

## Projektziel

Ein Studio soll den täglichen Betrieb auf eigenen Rechnern organisieren können. Mit denselben Fachregeln kann ein Team in der Simulation vorab üben, wie es einen Gast einlässt, einen Vorfall bearbeitet oder eine Beitragsbuchung korrigiert. Der Betreiber entscheidet über seine Standorte und seinen Auftritt. Testfälle und echte Vorgänge brauchen getrennte Datenbestände.

[Systemaufbau heute](docs/Systemaufbau.md) · [Funktionsumfang](docs/Funktionen.md) · [Arbeitsplan und Abnahmen](docs/ENTWICKLUNGSZIEL.md)

### In welcher Reihenfolge wird weiterentwickelt?

| Etappe | Prüffall für den Abschluss |
| --- | --- |
| 1. Grenzen der Anwendungen | Die Mitglieder-App bucht den letzten Kursplatz. Eine zeitgleiche zweite Buchung kommt genau einmal auf die Warteliste. Die Simulation verändert den Verwaltungsbestand dabei nicht. |
| 2. Einstellungen und Speicher | Zwei Teamplätze ändern dieselbe Profilversion. Eine Änderung wird bestätigt. Der zweite Platz erkennt den Konflikt. Nach einem Neustart bleibt die bestätigte Fassung sichtbar. |
| 3. Ersatzbetrieb | Ein zweiter Rechner übernimmt den letzten geprüften Bestand. Die Leitung kann Dauer und Datenstand der Übernahme ablesen. Der bisherige Rechner darf nach seiner Rückkehr keine veralteten Änderungen schreiben. |
| 4. Paralleler Dienstbetrieb | Bei Ausfall und Wechsel der Instanz bleiben widerrufene Sitzungen gesperrt. Wiederholte Buchungen, Eintrittsmeldungen und Tagesläufe wirken jeweils nur einmal. |
| 5. Praxistest | Ein überwachter 72-Stunden-Lauf, eine geplante Unterbrechung sowie die Wiederherstellung auf einem Ersatzgerät liefern vergleichbare Messwerte. |

Die Etappen beschreiben Ziele. Die konkreten Prüfungen für Last, Buchhaltung, ältere Verträge, Barrierefreiheit und echte Geräte stehen im [Entwicklungsplan](docs/ENTWICKLUNGSZIEL.md).

## 1. Vier getrennte Anwendungen

| Bereich | Vorhanden | Nächster prüfbarer Schritt |
| --- | --- | --- |
| Frontend | Eigene Dateiliste der Verwaltung und getrennte Rezeption | Alle Geschäftsvorgänge ausschließlich über den versionierten Backend-Vertrag ausführen. |
| Backend | Serverseitige Rollen, Standortrechte und kontrollierte Eingaben | Versionierte Schnittstellen und für jede Änderung eine Kompatibilitätsprüfung liefern. |
| Studio und Simulation | Eigene Spielstände, lokale Testpartner, getrennter Managerstart | Simulation mit eigenem Datenverzeichnis vollständig abkoppeln. Den Abbruch eines Prozesses ohne Wirkung auf andere Bestände nachweisen. |
| Handy-App | Eigene Auslieferungsliste, Android- und iOS-Projekte sowie Offline-Demo | Auf physischen Geräten Kopplung, Widerruf, Foto, Rückkehr aus dem Hintergrund und Update prüfen. |

## 2. Zentrale Speicher- und Variablenverwaltung

Die erste Übersicht erfasst Standortprofile, Grenzen und belegten Speicher. Das [Modulverzeichnis](docs/MODULVERZEICHNIS3223.json) enthält verwendete Speicherorte und Variablennamen ohne private Werte.

- Weitere Einstellungen, Umgebungsvariablen und Speichergrenzen mit Eigentümer, Gültigkeitsbereich, Standardwert und Änderungsverlauf erfassen.
- Technische Kennungen dynamisch erweiterbar machen. Ein dritter Standort darf weder Daten der ersten beiden übernehmen noch bestehende Zuordnungen ändern.
- Kopien aus älteren Beständen und Profilwechsel anhand von Summen, Verweisen, unveränderten Originalbelegen und Rückweg abnehmen.
- Sicherung und unabhängiges Kontrolljournal über getrennte Ausfallbereiche prüfen. Wiederanlauf mit fehlender Kopie und unterbrochener Übernahme testen.

## 3. Hochverfügbarkeit auf eigenen Servern

| Schritt | Abnahmekriterium |
| --- | --- |
| Einzelserver | Ausfall und Neustart von Diensten, Speicherknappheit und Wiederherstellung auf einem anderen Rechner mit Zeitmessung belegen. |
| Gemeinsamer Zustand | Sitzungen, Berechtigungsentzug, Datenänderungen und Auftragskennungen bleiben nach Instanzwechsel konsistent. |
| Parallele Instanzen | Wiederholte Buchungen, Hintergrundläufe und Zutrittsereignisse dürfen auch bei paralleler Bearbeitung nur einmal wirken. |
| Replizierter Speicher | Ausfall des führenden Knotens, Netzwerkpartition und Rückkehr eines veralteten Knotens ohne widersprüchliche Schreibfreigaben testen. |
| Langzeitbetrieb | Last, Ausfallzeit, Datenverlustfenster und Wiederherstellungsdauer auf getrennten Rechnern messen. Ziele vor Einsatz mit dem Betreiber festlegen. |

Die lokale SQLite-Datei bleibt an einen verantwortlichen Dienst gebunden. Für parallele Schreibinstanzen ist ein anderer, koordinierter Speicherpfad nötig. Der [Architekturplan](docs/Architektur_Eigenbetrieb.md) führt die Prüffälle aus.

## 4. Abnahme und Verteilung

Die Veröffentlichung des Quellcodes dient dem Testen und der Weiterentwicklung. Für eine Verteilung als Produkt bleiben Marken- und Domainprüfung, dauerhafte App-Kennungen, Signierung und Nutzungsbedingungen gesonderte Aufgaben. Die [Hinweise zu Drittkomponenten](DRITTKOMPONENTEN.md) gelten für die jeweils genannten Bestandteile.

Vor jeder Veröffentlichung die [Dateiprüfung](docs/Freigabe323.md) und die [Tests](docs/Tests.md) durchführen. Private Prüflisten, Betriebsprofile, Schlüssel, Sicherungen und Daten bleiben außerhalb des Projekts. Für echte Partner, Zahlungen und Zutrittsgeräte gelten getrennte Freigaben. Der [Status](STATUS.md) beschreibt die Grenzen der Testumgebung.
