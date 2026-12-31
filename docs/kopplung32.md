# Ein Simulator für mehrere Manager-Versionen

**Ab 3.3** können dieselben Managerquellen auch [ohne die Spielsteuerung](partnerprofile33.md) starten. Für die Kopplung gilt der Laborvertrag 1. Beim Verbindungsaufbau meldet der Manager, welche Zusatzfunktionen er unterstützt.

Der Simulator 3.2.0 enthält eine feste Laborumgebung. Die Verwaltung 0.2.0 ist die erste Fassung mit einem eigenständigen Anschluss an diese Umgebung. Beide Programme lassen sich aus verschiedenen Ordnern desselben Rechners starten. Der Simulator kennt die laufende Verbindungsnummer und die vom Manager gemeldete Version. So kannst du z. B. eine offene Rücklastschrift mit der bisherigen Version erzeugen und die Folgeschritte mit einer neueren Fassung prüfen.

Für aktuelle App-Aufträge bestätigt der Simulator beim Verbinden `memberCommit=1`. Der Manager hält den Prüfer nur für den laufenden App-Aufruf und ordnet ihn der Sitzung, dem Standort und der Fachfunktion zu. Ein Abbruch vor dem Speichern hinterlässt keine Erfolgsquittung. Bei unklarer Antwort nach der Bestätigung über die Auftragskennung den Stand abrufen. [App-Fristen und Geräte](AppFreigaben343.md)

## Die richtige Probe wählen

| Fragestellung | Vorgehen | Aussage |
|---|---|---|
| Übernimmt der Nachfolger einen offenen Fall? | [Beide Programme starten](ansichten32.md), Fall anlegen, Manager beenden und aus einer zweiten Kopie verbinden. | Dieselbe Welt, dieselben Testkonten und dieselbe Verwaltungsdatenbank werden weitergeführt. |
| Weicht die Berechnung von der Referenz ab? | [Generationstest](generationstest.md) mit einem zweiten Manager-Ordner und `--katalog` starten. | Übernahmeprobe und zwei gleich vorbereitete Welten. Neun Werte vergleichen, danach die Regeln des Kandidaten in beiden Studios prüfen. |
| Betrifft die Änderung einen selbst definierten Fall? | Im verbundenen Simulator **Prüfstand** öffnen und eine eigene Folge anlegen. | Jeder Lauf verwendet eigene temporäre Daten und führt die Geschäftsregeln des verbundenen Managers aus. |
| Funktioniert ein echtes Partnerkonto? | Separat mit den freigegebenen Spezifikationen, Testzugängen und Geräten prüfen. | Der lokale Partnerdienst liefert modellierte Antworten. Eine echte Partnerfreigabe bleibt offen. |

**Wichtig bei Änderungen am Datenschema.** Vor dem Wechsel eine gemeinsame Sicherung erstellen. Der neue Manager schreibt beim manuellen Wechsel im selben Verwaltungsbestand. Eine erfolgreiche Verbindung garantiert keine Rückwärtskompatibilität nach einer Migration. Bei geänderten Formaten zuerst an einer zurückgespielten Kopie arbeiten und den alten Stand getrennt behalten. Nur vertrauenswürdige Programmordner verwenden.

## Zuständigkeiten

- **Simulator** hält Spielwelt, Standortuhren, Personen, Belegung und Messereignisse. Er koordiniert die Reihenfolge der Befehle und die gemeinsame Sicherung. Er startet beim Verbinden den Testpartner und hält dessen Daten auch über einen Wechsel hinweg vor.
- **Testpartner** verarbeitet die HTTP-Aufträge der Verwaltung und sendet Rückmeldungen an ihren aktuellen Empfänger. Eine simulierte Videoauswertung meldet z. B. zwei Durchgänge zu einem Zeitstempel. Sie liefert keine Identität und erhebt keine Bilddaten.
- **Manager** führt die Verwaltungsdatenbank. Nur dort liegen die fachlichen Entscheidungen zu Zutritt, Leserabgleich, Auskunft, Empfänger, Tageskarte, Zahlung und Mahnlauf. Die Verwaltung enthält die HTTP-Adapter und den Empfänger für Zahlungsnachrichten. Sie öffnet keine Datenbank der Spielwelt oder der Testpartner.

Die Oberflächen haben eigene lokale HTTP-Ports und Anmeldungen. Eine Sitzung gilt für genau eine Seite und eine Verbindung. Der Simulator weist Verwaltungsaufträge zurück. Der Manager weist Spielbefehle zurück. Über die Spielwelt sind die vorgesehenen Testaktionen und Quersprünge der Studioleitung möglich. Die Demo ist für einen vertrauenswürdigen lokalen Benutzer ausgelegt.

## Anschluss für die nächste Generation

1. **Referenz behalten.** Das ausgelieferte Simulatorpaket in einem eigenen Ordner unverändert aufbewahren. Im Entwicklungsordner des Managers den Einstieg `studio.py --lab-manager --link <Datei>`, `app/link_manager.py`, den Fachdienst `app/manager_node.py` und die HTTP-Adapter beibehalten oder vertragskompatibel ersetzen. Die Versionsmeldung steht in `app/link_protocol.py` als `MANAGER_VERSION`.
2. **Getrennt starten.** Der Pfad führt zur aktiven Datei `daten/Labor3/spiel-N/Manager.fitlink` des Simulators. Die Datei enthält ein temporäres Geheimnis. Sie bleibt im Ursprungsordner. Der Manager bestimmt daraus den Speicherort seiner eigenen Datei `spiel-N.verwaltung.sqlite3`. Beim Vergleich im Skript muss der Kandidat zusätzlich den Teststart ohne Browser und das Beenden über die Standardeingabe unterstützen.
3. **Kompatibilität prüfen.** Protokoll und Speicherformat müssen jeweils die Ganzzahl 1 sein. Alle Einträge unter `features` in der [Vertragsübersicht](Laborvertrag-v1.json) sind erforderlich. Die Produktnummern dürfen verschieden sein. Unbekannte Protokollstände, fehlende Pflichtfunktionen, ein falscher Spielstand oder eine zweite aktive Verwaltung werden zurückgewiesen. Die Versionsmeldung ist eine Eigenangabe des Programms.
4. **Referenztests aus dem alten Ordner starten.** Der neue Manager soll die alten Testfälle beantworten. Deshalb den Generator und den Katalog aus dem aufbewahrten Simulator benutzen. Erst nach fachlicher Prüfung erwarteter Änderungen eine neue Referenz anlegen. Die aktuelle Fassung kann einen kompatiblen Kandidaten je Spielstand testen.
5. **Vertrag fortschreiben.** Bei inkompatiblen Änderungen eine neue Protokoll- oder Speicherversion vergeben, alte Testprofile erhalten und die Umstellung an einer Kopie prüfen. Die Kompatibilitätsprüfung wertet die angegebenen Versionen und Fähigkeiten aus. Die Tests überprüfen das tatsächliche Verhalten.

## Optionale Funktionen des Managers

Die Vertragsübersicht führt die Zusatzfunktionen unter `optionalManagerFeatures`. Der Manager ergänzt die unterstützten Kennungen im Feld `features` seiner `attach`-Nachricht. Der Simulator wertet sie bei jeder Verbindung neu aus. Ein Manager, der nur die Pflichtfunktionen meldet, kann sich weiterhin verbinden.

| Kennung | Auswirkung der Meldung |
| --- | --- |
| `kapri.eui64.v1` | Der Prüfstand verwendet für den zweiten Leser eine synthetische 16-stellige Gerätekennung. |
| `operations.v1` | Die Spielwelt zeigt die Anbindung der Betriebsereignisse unter `events36.supported` an. |
| `facility.v1` | Schichtregeln der Spielwelt können mit dem Standortprofil abgeglichen werden. `facilityLinked` zeigt die Verbindung an. |
| `brand.v1` | Die Spielwelt fragt den aktuellen Studioauftritt mit `studio.brandRead` ab und liefert ihn in `brand`. |

## Nachrichten im Laborvertrag 1

Der Anschluss verwendet TCP auf `127.0.0.1` mit einem UTF-8-JSON-Objekt pro Zeile. Die [Feldliste und Grenzen](Laborvertrag-v1.json) ergänzen die Referenzimplementierung. Fachliche Nutzdaten werden von `app/manager_node.py`, `app/lab.py` und `app/link_trial.py` definiert. Für einen unabhängigen Nachbau in einer anderen Sprache werden zusätzliche Nutzdatenschemata benötigt.

| Richtung | Paket | Bedeutung |
|---|---|---|
| Manager → Simulator | `attach` | Profil, Spielstand, Schlüssel, Ortsprüfung, eigene Version, Webzugang und Port für Zahlungsrückmeldungen. |
| Simulator → Manager | `welcome` | Profil, Startzeit, Verbindungsnummer, Berechtigung für Aufträge und neue lokale Partnerverbindung. Bei Ablehnung ggf. `reject`. |
| Manager → Simulator | `ready` | [Testpartner](partner32.md) hat Version und Rückrufport bestätigt. Die Verwaltungsdatenbank ist geöffnet. |
| Simulator ↔ Manager | `rpc` mit `receipt`, dann `answer` | Letzte Quittung abgleichen, unbestätigte Änderung der Welt zurücknehmen oder bestätigen. |
| Simulator → Manager | `online` | Beide Seiten können Anfragen verarbeiten. Die Zählung beginnt pro Simulatorstart neu. |
| Simulator ↔ Manager | `rpc` und `answer` | Fortlaufende Sequenz je Verbindung, erste Anfrage 1. Antwort mit Ergebnis und Ereignissen oder strukturiertem Fehler. |
| Manager → Simulator | `command` | Zusätzliche kurze Verbindung mit Sitzungsticket und zweiter Zeile für den Auftrag aus der Verwaltungsoberfläche. Der Simulator koordiniert die Transaktion und ruft die Fachfunktion im Manager auf. |

**Spielzeit.** Bei einem frischen Spielstand ist `08_Simulator_Server.cmd --slot 3 --lab-date 2026-03-26` ein Beispiel für einen festen Start um 09:00 Uhr Berliner Zeit. Mit `09_Manager.cmd --slot 3` verbinden. Für eine Fortsetzung das Datum weglassen. Eine bereits gespeicherte Uhr bleibt erhalten. Der Wechsel über die Sommerzeit und eine Unterbrechung vor dem ersten Anschluss sind getestet.

**Transaktionen.** Nach `begin` laufen Fachbefehle unter der Standortuhr. `commit` schreibt bei einer Weltänderung die Quittung mit der Verwaltungsbuchung. Bei Abbruch prüft der Simulator sie vor der Fortsetzung. Der Testpartner führt sein eigenes Journal. Falls eine Zahlung nach einer Unterbrechung ungeklärt bleibt, den Abgleich und den Beleg prüfen. Keine doppelte Zahlung durch blindes Wiederholen anstoßen. Ein fehlender Verwaltungsversuch kann eine manuelle Prüfung erfordern.

**Diagnose.** Über `link.status` auf dem jeweiligen lokalen Browserzugang lassen sich Version, Spielstand, Zustand und Verbindungsnummer ermitteln. Die Antwort enthält auch einen internen Sprunglink mit Zugangsschlüssel. Nie die gesamte Antwort weitergeben. Bei einem Fehler die Kennung der Anwendung und die bereinigten Berichte verwenden. Den Anschluss weder ins LAN weiterleiten noch als öffentliche API betreiben. Der Simulator erfordert einen kompatiblen lokalen Manager und einen gemeinsamen Spielstandordner. Reale Partnerzugänge gehören in gesondert geprüfte Adapter.
