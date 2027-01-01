# ShapeMyGym · Roadmap für den Eigenbetrieb

**Arbeitsstand 3.27.0 R8c · 01.01.2027.** Die portable Installation bleibt als eigenständige Übungsumgebung nutzbar. Jede Stufe muss sich mit synthetischen Daten und einer Wiederanlaufprobe nachweisen lassen.

## Nächster Meilenstein

R8c korrigiert zwei [Befunde aus der Nachprüfung](docs/Nachpruefung361.md). Die Antwortzeiten des Simulators bleiben unter SIM-07 offen. R8b hat die [Diagnoseprüfung](docs/Pruefstand360.md) bestanden. Vor einer stabilen Ausgabe die Windows-Zeiten für Meldung und Fallübersicht weiter aufschlüsseln, den durchgehenden Sicherungsbetrieb auswerten und das ausgelieferte Windows-Paket prüfen. Die Praxisabnahmen für Bildschirmleser, Geräte und getrennte Server bleiben eigenständig.

[Gesamtreview](docs/Gesamtreview345.md) · [Backlog](docs/BACKLOG.md)

R8 erweitert das lokale Rückspiel um eine [Startsperre](docs/Wiederanlauf356.md). Die [Geräteverwaltung](docs/Mitgliederverbund359.md) und die [Übergabe an genau einen Schreibdienst](docs/Schreibwechsel357.md) sind jetzt getrennt im Labor prüfbar. Nächste Schritte sind ein unabhängiger Nachweis der Löschentscheidungen, ein dauerhafter Gerätebestand für die App sowie der Ausfall des bisherigen Entscheidungsdiensts auf einem anderen Rechner. Eine Freigabe verlangt die zugehörigen Praxisnachweise im [Backlog](docs/BACKLOG.md).

Die [Stabilisierung R4 bis R6](docs/Stabilisierung349.md) deckt den ersten Abschnitt für die begleitete Übungsumgebung ab. Für 3.28 folgen die Betriebsabnahme des getrennten App-Profils, gemeinsame Sperrentscheidungen für parallele Dienste und eine Wiederherstellung, die frühere Löschentscheidungen berücksichtigt. Danach den Ersatzbetrieb mit getrennten Rechnern und die Umschaltung des Schreibdiensts nachweisen. Der öffentliche App-Betrieb bleibt bis zur fachlichen und technischen Abnahme gesperrt.

## Projektziel

Ein Studio soll den täglichen Betrieb auf eigenen Rechnern organisieren können. Mit denselben Fachregeln kann ein Team in der Simulation vorab üben, wie es einen Gast einlässt, einen Vorfall bearbeitet oder eine Beitragsbuchung korrigiert. Der Betreiber entscheidet über seine Standorte und seinen Auftritt. Testfälle und echte Vorgänge brauchen getrennte Datenbestände.

[Systemaufbau heute](docs/Systemaufbau.md) · [Funktionsumfang](docs/Funktionen.md) · [Arbeitsplan und Abnahmen](docs/ENTWICKLUNGSZIEL.md)

### In welcher Reihenfolge wird weiterentwickelt?

| Etappe | Prüffall für den Abschluss |
| --- | --- |
| 1. Grenzen der Anwendungen | App und Portal konkurrieren um den letzten Kursplatz. Nur eine Buchung gelingt. Das zweite Mitglied kann sich anschließend einmal auf die Warteliste setzen lassen. Die Simulation verändert den Verwaltungsbestand dabei nicht. |
| 2. Einstellungen und Speicher | Zwei Teamplätze ändern dieselbe Profilversion. Eine Änderung wird bestätigt. Der zweite Platz erkennt den Konflikt. Nach einem Neustart bleibt die bestätigte Fassung sichtbar. |
| 3. Ersatzbetrieb | Ein zweiter Rechner übernimmt den letzten geprüften Bestand. Die Leitung kann Dauer und Datenstand der Übernahme ablesen. Der bisherige Rechner darf nach seiner Rückkehr keine veralteten Änderungen schreiben. |
| 4. Paralleler Dienstbetrieb | Bei Ausfall und Wechsel der Instanz bleiben widerrufene Sitzungen gesperrt. Wiederholte Buchungen, Eintrittsmeldungen und Tagesläufe wirken jeweils nur einmal. |
| 5. Praxistest | Ein überwachter 72-Stunden-Lauf, eine geplante Unterbrechung sowie die Wiederherstellung auf einem Ersatzgerät liefern vergleichbare Messwerte. |

Die Etappen beschreiben Ziele. Die konkreten Prüfungen für Last, Buchhaltung, ältere Verträge, Barrierefreiheit und echte Geräte stehen im [Entwicklungsplan](docs/ENTWICKLUNGSZIEL.md).

## Stand der Abnahme mit 3.27.0

| Etappe | Im Projekt nachprüfbar | Noch offen |
| --- | --- | --- |
| 1 · Anwendungen | [Zwei Verwaltungspfade und die App](docs/Verwaltungsvertrag325.md) wiederholen dieselbe Buchung. Die [Architekturprobe](scripts/architekturprobe.py) prüft den letzten Kursplatz und Nachrücken. Ein [Simulatorabbruch](docs/Simulatorprobe325.md) vor oder nach der Bestätigung lässt die unabhängige Verwaltung weiterarbeiten. Die [Archivprobe](docs/Tests.md) startet Verwaltung und Mitgliederportal ohne die Dateien der Spielwelt. | Getrennt auslieferbare Dienste, gemeinsame Bibliotheken für den Monatsabgleich und die Profilerneuerung, verschiedene native App-Generationen und reale Gerätetests. |
| 2 · Einstellungen | [Katalog und Fotoquoten](docs/Konfiguration326.md) prüfen konkurrierende Änderungen und Wiederherstellung. [Finanzlisten](docs/Listen327.md) erkennen Änderungen während des Blätterns. Ein [dritter Standort](docs/Standortprobe326.md) wird in einer isolierten Datenkopie geprüft. Die [Mandatsprobe](docs/Mandate330.md) kontrolliert 4.000 Mandate je Standort. | Freie Standortzahl in den Anwendungen, unabhängige Archivziele und Integration der Journale in den normalen Dienst. |
| 3 · Ersatzbetrieb | Die [Rechnerwechselprobe](docs/Rechnerwechsel329.md) verbindet einen Linux-Job mit einem neuen Windows-Job. Der [lokale Wechsel](docs/Verbund329.md) prüft die Kopie vor der Übernahme, verweigert konkurrierende Übernahmen und sperrt den zurückkehrenden alten Prozess. Das [separate Journal](docs/Kontrolljournal330.md) führt sechs Aufträge nach einer älteren Sicherung nach. | Eigener Ersatzrechner und unabhängiges Archivziel. Messung von Unterbrechung und Datenverlust mit getrennter Stromversorgung. |
| 4 · Parallele Dienste | Zwei lokale Verwaltungsprozesse teilen ausgewählte Sitzungen und Quittungen. Je Standort wirken Buchung, Tageslauf und virtueller Eintritt nur einmal. Das [PostgreSQL-Labor](docs/PGSpeicher330.md) prüft die Schreibgeneration und den [geplanten Wechsel](docs/PGWechsel330.md) zwischen zwei Prozessen. Die [Kursprobe](docs/PGKurse331.md) umfasst Platzvergabe, Warteliste und Quittungen bei Übergabe und Rückkehr. Die [Ausfallprobe](docs/PGAusfall332.md) unterbricht einen Prüfserver vor der Bestätigung. Die [Rückstandsprobe](docs/PGAbstand333.md) verlangt die Ablehnung einer veralteten Kopie. | Vollständige Anbindung der Studiovorgänge, Netzwerkpartition, Rückkehr unter Last und unabhängiger Zugriff auf den Dienst. |
| 5 · Praxis | Die [Dauerprobe](docs/Dauerprobe329.md) trennt einen kurzen Funktionstest vom durchgehenden 72-Stunden-Lauf. Die [Auswertung](scripts/dauernachweis330.py) verlangt einen einheitlichen Quellstand und alle Messpunkte. | Echter Langzeitlauf, Kaltstart, Stromausfall, Wiederherstellungszeit, Hardware- und Geräteabnahme. |

Der [Prüfstand 3.27.0](STATUS.md) enthält Messwerte, die zugehörigen GitHub-Läufe und die Freigabeentscheidung. Die technischen Kurzproben, die Abnahme der fertigen Pakete und die Prüfung auf unabhängigen Rechnern bleiben getrennte Schritte.

### Ergänzungen in 3.27.0 R3

| Bereich | Umgesetzt | Weitere Abnahme |
| --- | --- | --- |
| Anwendungspakete | [Spielwelt und Zwilling](docs/Simulation341.md) mit separatem Übungsbestand, Testmanager und lokalem Partnerdienst | Verwaltungsoberfläche und Backend getrennt aktualisieren und die Kompatibilität der Generationen nachweisen. |
| Speicher | [Live-Momentaufnahme](docs/Betriebsplan336.md) aus einer geprüften SQLite-Kopie bei gleichzeitigem Schreiben | Reserven, physische Trennung und Wiederanlauf auf dem konkreten Speichersystem bestätigen. |
| Zugänge | [Gemeinsame Grenzen](docs/AppFreigaben343.md) innerhalb eines laufenden Serverprozesses, Fristprüfung vor Abschluss der App-Buchung | Einen zweiten Server an dieselbe Rechteverwaltung anbinden. Sperren und Zeitfenster über Prozesswechsel erhalten. |
| Ersatzbetrieb | [Dauerhafte Auftragsabsicht](docs/PGAbsicht342.md) vor zwei Buchungen im PostgreSQL-Labor | Verlust der gesamten Steuerungsmaschine, unabhängiger Speicher, Netzunterbrechung und Rückkehr eines veralteten Knotens unter Last. |
| Dauerbetrieb | [Status eines laufenden Protokolls](docs/Dauerstand344.md) getrennt von der Abschlussprüfung | 72 ununterbrochene Stunden mit demselben Dienst und geordnetem Ende nachweisen. |

### Ergänzungen in 3.27.0 R2

| Schritt | Erweiterung | Noch nachzuweisen |
| --- | --- | --- |
| Anwendungen | [Verwaltung und Vorschau](docs/Modulpaket335.md) werden mit eigenen Dateilisten und Prüfsummen ausgegeben. | Verwaltungsfrontend und Backend getrennt betreiben. Den Export der Spielwelt aus R3 auf realen Zielgeräten abnehmen. |
| Konfiguration | [Betriebsplan](docs/Betriebsplan336.md) mit Dateigrößen, Reserven, Fotoquoten und Zweitziel. | Live-Prüfung aus R3 im Dauerbetrieb und räumliche Trennung vor Ort bestätigen. |
| Wiederanlauf | [Zwei Journalabbilder](docs/Journalwahl337.md) erhalten eine gemeinsame Entscheidungsstelle. [Externe Belege](docs/PGBeleg334.md) überleben den Verlust des bestätigenden Prozesses. | Ausfall zwischen Datenbankbestätigung und Belegablage, Wegfall der Steuerung und eine getrennte Entscheidungsstelle prüfen. |
| Parallele Dienste | [Kurszugang](docs/Kurszugang338.md) mit zentraler Frist, Vergabegrenze, Kontosperre und Widerruf in der Buchungstransaktion. | Auf alle Berechtigungen und Zugänge ausweiten. Identität und Anmeldeversuche bei Dienstverlust und Netztrennung prüfen. |

### Schutz vor einer Netzfreigabe

Der [Zugangsplan](SECURITY.md) unterscheidet den Offline-Betrieb, den lokalen HTTPS-Testzugang und die beiden optionalen Dienste im privaten Netz. Die [App-Prüfung](scripts/appschutz331.py) verbindet beide Standorte über TLS 1.3. Sie prüft das Verhalten nach Entzug einer Gerätefreigabe und Neustart. Die [Prüfung der Paketdateien](scripts/check_portable.py) ergänzt die Windows-Startprobe.

Vor einem öffentlichen Netzbetrieb brauchen wir einen dafür ausgelegten Dienst mit eigener Mitgliederidentität, getrennten Verwaltungswegen, nachvollziehbarer Schlüsselrotation und einer unabhängigen Sicherheitsabnahme. Bei jeder weiteren Serverinstanz müssen Widerruf, Anmeldegrenzen und Ablaufzeiten über die Instanzen hinweg wirksam bleiben. Bis dahin bleibt der Testzugang lokal oder im ausdrücklich freigegebenen privaten Testnetz.

### Nächste Schritte

1. Den Geltungsbereich der Journalsperre auf getrennte Rechner erweitern. Den Versuch mit den beiden Journalabbildern auf unabhängige Rechner verteilen. Bei unterbrochener Verbindung darf kein Bewerber eigenständig entscheiden. Weitere Fachvorgänge und den Abgleich größerer Bestände einbeziehen.
2. Den gemeinsamen Kurszugang an eine übergreifende Identitätsverwaltung anbinden. Die Probe für offene Abschlüsse auf den Ausfall der gesamten Steuerungsmaschine erweitern. Eine unabhängige Entscheidung über die Schreibrechte und die Rückkehr unter Last erproben.
3. Den [Windows- und Netzversuch](docs/Abnahme332.md) mit unabhängigen Rechnern durchführen. Je Zielgerät die native App mit Kopplung, Hintergrundwechsel, Bildhinweis und Widerruf abnehmen. Nutzbare und gesperrte Geräte nach dem Wechsel erneut prüfen.
4. Vor einer stabilen Veröffentlichung sämtliche ausstehenden Abnahmen mit dem konkreten Quellstand verbinden. Kurze GitHub-Läufe lassen sich nicht zu einem Dauertest addieren.

## 1. Vier getrennte Anwendungen

| Bereich | Vorhanden | Nächster prüfbarer Schritt |
| --- | --- | --- |
| Frontend | Eigene Dateiliste der Verwaltung und getrennte Rezeption | Alle Geschäftsvorgänge ausschließlich über den versionierten Backend-Vertrag ausführen. |
| Backend | Serverseitige Rollen, Standortrechte und kontrollierte Eingaben | Versionierte Schnittstellen und für jede Änderung eine Kompatibilitätsprüfung liefern. |
| Simulator und digitaler Zwilling | Eigene Spielstände, lokale Testpartner, getrennter Managerstart und Ereigniswiedergabe | Simulation mit eigenem Datenverzeichnis vollständig abkoppeln. Den Abbruch eines Prozesses ohne Wirkung auf andere Bestände nachweisen. |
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

Die [Privatlizenz 1.0](LICENSE.md) erlaubt die kostenlose private Nutzung. Jede gewerbliche oder produktive Nutzung erfordert vorab eine gesonderte kostenpflichtige Lizenz. Die technische Freigabe für den Echtbetrieb steht aus. Die [Produktseite](site/index.html) zeigt die Module mit Beispieldaten. Marken- und Domainprüfung, dauerhafte App-Kennungen und Signierung bleiben eigene Aufgaben. Die [Hinweise zu Drittkomponenten](DRITTKOMPONENTEN.md) gelten für die jeweils genannten Bestandteile.

Vor jeder Veröffentlichung die [Dateiprüfung](docs/Freigabe323.md) und die [Tests](docs/Tests.md) durchführen. Private Prüflisten, Betriebsprofile, Schlüssel, Sicherungen und Daten bleiben außerhalb des Projekts. Für echte Partner, Zahlungen und Zutrittsgeräte gelten getrennte Freigaben. Der [Status](STATUS.md) beschreibt die Grenzen der Testumgebung.
