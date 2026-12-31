# Studiobetrieb im Manager

Der Bereich **Studiobetrieb** verbindet den Posteingang, das Geräteverzeichnis, den Kalender und die Kennzahlen für den gewählten Standort. Die Funktionen laufen auch in einer eigenständig gestarteten Verwaltung. Sie brauchen keine Spielwelt. Im Testbetrieb dienen erfundene E-Mails und lokale Signale als Eingänge. Alle Schreibvorgänge verändern den aktuellen Datenbestand. Für Proben ausschließlich synthetische Daten verwenden.

## Eine E-Mail bis zum Abschluss bearbeiten

1. **Posteingang** öffnen und eine Nachricht manuell erfassen oder eine UTF-8-Datei mit der Endung `.eml` importieren. Als Beispiel eignet sich `test1@example.invalid` in Nord mit dem Betreff „Trainingspause“ und dem Inhalt „Kann ich im Februar pausieren?“
2. Betreff, Absender und Text prüfen. Aus Schlüsselwörtern schlägt der Manager eine Kategorie vor. Ein Treffer über die Absenderadresse allein belegt keine Identität. Die Zuordnung zu einem Mitglied muss ausdrücklich geprüft werden. Auch ohne zugeordnetes Mitglied kann das Team eine Aufgabe erstellen.
3. **Prüfen und zuordnen** öffnen. Kategorie und Fälligkeit wählen, bei Bedarf die Identität unabhängig prüfen und eine interne Notiz hinzufügen. Die Aufgabe erscheint in der normalen Aufgabenliste und im Monatskalender. Sie enthält eine Vorgangsnummer und die Kategorie. Absender, Nachrichtentext und Bearbeitungsnotizen verbleiben im Posteingang.
4. Über den zugehörigen fachlichen Bereich entscheiden, beispielsweise über eine Ruhezeit in der Vertragsverwaltung. Den tatsächlichen Bearbeitungsstand mit einer Notiz abschließen. Der Abschluss schließt die dazugehörige Aufgabe. Wer nur das Häkchen der allgemeinen Aufgabe setzt, hat die Nachricht noch nicht abgeschlossen. Ein fremd zugewiesener Auftrag kann nur durch die zuständige Person oder die Leitung geschlossen werden.

Bei der Kategorie Gerät kann ein Inventareintrag desselben Standorts gewählt werden. Die zugehörige Schaltfläche im bearbeiteten Eingang öffnet dieses Gerät direkt. Der Zustand wird erst durch eine separate Meldung gesetzt.

Die Kategorien umfassen Kündigung, Pause, Zahlungsfrage, Gerätemeldung, Beschwerde und Sonstiges. Für Anfragen per E-Mail gibt es weder einen automatischen Vertragswechsel noch eine automatische Zahlungsfreigabe. Der Betrieb öffnet keine Anhänge, lädt keine externen Inhalte, versendet keine Nachrichten und führt keine Anweisungen aus empfangenen Texten aus.

**Grenzen des Imports** · Eine E-Mail mit eindeutigem Absender, Betreff und auslesbarem Klartextteil ist erforderlich. Multipart-Nachrichten mit Klartext sind möglich. Reines HTML, alleinstehende Anhänge und nicht unterstützte Kodierungen werden zurückgewiesen. Der Browser akzeptiert Dateien bis 40.000 Byte. Die Textfelder erlauben 254 Zeichen für die Adresse, 180 für den Betreff, 6.000 für den Text und 240 für die Message-ID. Das Original mit Anhängen wird nicht archiviert. Ein direkter Postfachabruf, Versand und revisionssichere Langzeitarchivierung sind offen.

**Duplikate** · Die Message-ID gilt je Standort. Die gleiche Kennung mit anderem Inhalt führt zu einem Konflikt. Ohne Kennung wird dieselbe Kombination aus normalisierter Adresse, Betreff und Text nur einmal aufgenommen. Bei absichtlich gleichlautenden neuen Nachrichten jeweils eine eigene Message-ID vergeben. Die unveränderte Wiederholung desselben Auftrags kann auch nach einem Neustart keine zweite Aufgabe erzeugen.

## Gerätesperre und technische Prüfung

So kannst du den Ablauf prüfen.

1. Ein Gerät mit einer eindeutigen Kennung wie `CARDIO-01` anlegen. Die Kennung ist je Standort eindeutig und unterscheidet Groß- und Kleinschreibung. Pro Standort sind bis zu 500 Geräte vorgesehen.
2. **Defekt** melden. Eine bereits vorhandene Sperre wird aktualisiert. Beim ersten Sperren entsteht eine Aufgabe „Gerät … prüfen“. Auch eine Meldung zu erforderlicher Reinigung oder fehlender Verbindung sperrt das Gerät.
3. Eine positive Meldung nach der Reparatur ändert den gemeldeten Zustand. Die bisherige Sperre bleibt bestehen. **Freigabe prüfen** erfordert einen Vermerk und die aktuelle Version des Geräts. Bei weiterhin negativer Meldung ist eine ausdrücklich bestätigte Vor-Ort-Korrektur nötig. Eine zwischenzeitliche neue Meldung verhindert den Abschluss mit einem veralteten Formular.
4. Nach Freigabe endet die Sperre und die Prüfaufgabe wird geschlossen. Ein bereits geplanter Wartungstermin bleibt bestehen. Umgekehrt hebt der Abschluss eines Kalendereintrags keine Gerätesperre auf. Der Manager zeigt am Gerät die acht jüngsten Ereignisse mit Verantwortlichen, Zeit und Vermerken.

Die Sperre ist ein betrieblicher Datensatz. Sie trennt kein physisches Gerät vom Strom, ersetzt keine Vor-Ort-Sicherung und bestätigt keine reale Abnahme. Eine Kundenmail zur Störung bleibt zunächst eine Meldung, die ein Teammitglied prüfen muss. Meldungen des Gerätekanals greifen dagegen direkt auf den Inventarvorgang zu.

## Was steht als Nächstes an?

Die Kalenderansicht bündelt offene Aufgaben, Kurse, Prüfungen, Wartungen und dokumentierte Abschlüsse. Wähle einen Tag, die kommenden sieben Tage, den Monat oder die überfälligen Pläne. Fälligkeiten sind lokale Kalendertage in der Zeitzone Europe/Berlin. Einträge ohne Gerätekennung betreffen das gesamte Studio.

- **Einmalig** · Bei 0 Monaten endet der Plan mit einem dokumentierten Abschluss.
- **Wiederkehrend** · 1 bis 120 Monate. Nur die nächste offene Fälligkeit ist verbindlich. Ein späterer Monat kann eine Prognose zeigen, solange der vorausgehende Termin offen ist. Eine Prognose lässt sich nicht getrennt erledigen.
- **Beispiel** · Für eine monatliche Prüfung ab 31. Januar 2028 folgen der 29. Februar und der 31. März. Der ursprüngliche Tag bleibt erhalten.
- **Verspätet** · Erfolgt der Abschluss erst nach mehreren Intervallen, wird der nächste reguläre Termin nach dem Abschluss berechnet. Die alte Fälligkeit und der tatsächliche Abschlusstag bleiben im Verlauf erhalten. Für ausgefallene Termine entstehen keine nachträglichen Prüfnachweise.
- **Vorzeitig** · Ein früherer Abschluss ist möglich. Der nächste Termin folgt weiterhin dem ursprünglichen Rhythmus. Derselbe Plan kann nur einmal pro Kalendertag abgeschlossen werden. Das Format unterstützt Jahre 1900 bis 2150. Danach endet die Vorausplanung.

Um einen falsch angelegten Plan zu korrigieren, beende den bestehenden Plan mit einem Grund und erstelle einen neuen. Das Beenden entfernt offene Fälligkeiten und Prognosen. Im Verlauf bleiben der Grund und alle früheren Abschlüsse sichtbar. Es erhöht die Zahl erfolgreich abgeschlossener Prüfungen nicht.

Der Abschluss dokumentiert den Vorgang am aktuellen Betriebstag. Er erfordert einen Vermerk. Der jeweilige Betreiber bestimmt die anzuwendenden Prüfarten, Intervalle und verantwortlichen Personen selbst. Das Programm liefert keine gerätespezifischen Prüffristen und trifft keine Aussage über gesetzliche Vorgaben.

## Kennzahlen und Aussagegrenzen

| Anzeige | Datenquelle und Berechnung |
|---|---|
| Zutritte | Je Standort und Betriebsmonat freigegebene Leservorgänge mit Türöffnung, Offenalarm oder als genutzt geklärtem Fall. Eine bloße Freigabe bei ausbleibendem Kontakt reicht nicht aus. |
| Besucher | Verschiedene bekannte Mitgliedsnummern dieser Zutritte. Eine weitere Person ohne Buchung erhöht diese Zahl nicht. |
| Abgelehnt | Ausdrücklich abgelehnte Zutrittsversuche. Offene Klärungsfälle sind eine eigene Kennzahl `pending`. |
| Verteilung nach Uhrzeit | Gezählt nach Berliner Ortsstunde des Zutrittsereignisses. Bei der Zeitumstellung werden beide Durchläufe der wiederholten Stunde zusammengefasst. |
| Kursbelegung | Summe der Buchungen geteilt durch Summe der angebotenen Plätze in Kursen des Monats. Rundung auf ganze Prozent. Ohne Plätze bleibt die Quote leer. |
| Eingang und offene Nachrichten | Eingänge im gewählten Empfangsmonat sowie heute noch neue oder in Bearbeitung befindliche Nachrichten aus allen Monaten. |
| Gerätesperren | Aktueller Stand aller Geräte mit wirksamem Zustand ungleich `ok`. |
| Prüfungen und Wartungen | Tatsächliche Abschlüsse des Monats. Fällig zählt die verbindlichen offenen Pläne im Monat. Überfällig zählt alle offenen Pläne vor dem heutigen Tag, auch aus anderen Monaten. |

Die Stundenverteilung misst Eintritte. Die gleichzeitige Belegung wird unabhängig davon über den optionalen anonymen Zähler gemessen. Die Kursquote misst Buchungen und kann von der tatsächlichen Teilnahme abweichen. Gerätebelastung und die Aufenthaltsdauer sind nur dann betrieblich auswertbar, wenn entsprechende Messdaten vorliegen. Die Werte der [Trainingssimulation](training35.md) fließen in diese Management-Kennzahlen nicht ein.

## Rechte und Schnittstelle

| Vorgang | Leitung | Service | Technik |
|---|---|---|---|
| Posteingang, Zuordnung und Abschluss | ja | ja | nein |
| Inventar und Zustandsmeldung | ja | ja | ja |
| Freigabe, Prüfplan und Abschluss | ja | nein | ja |
| Aggregierte Kennzahlen | ja | ja | ohne E-Mail-Zahlen |
| Kalender | vollständig | vollständig | technische Pläne und deren Abschlüsse |

Mitglieds- und Finanzrollen haben keinen Zugriff auf `ops.*`. Die bestehende allgemeine Aufgabenliste bleibt für ihre bisherigen Rollen sichtbar. Der Anwendungsdienst prüft die Standortbindung vor jedem Aufruf. Der Bereich verwendet dieselbe Transaktion und dieselbe Berechtigungsprüfung wie andere Manager-Fachvorgänge.

**Interne Vorgänge über POST /api** · Die authentifizierte Sitzung und `_site` sind erforderlich. Schreibende Aufträge erfordern zusätzlich eine eindeutige `request_id` aus 8 bis 100 lateinischen Buchstaben, Ziffern, Punkt, Unterstrich, Doppelpunkt oder Bindestrich. Dieselbe Kennung darf pro Standort nur für denselben Auftrag mit identischen Feldern verwendet werden. Die Antwort liefert `id` und `duplicate`. Das Betriebsmodul arbeitet ohne externe URLs oder Geheimnisse.

| Vorgang | Eingaben neben Sitzung und Standort |
|---|---|
| `ops.view` | Optional `month` im Format JJJJ-MM, `offset` ab 0 und `includeMail`. Die aktuelle Mailseite umfasst höchstens 50 Einträge. Neue Nachrichten stehen vor zugewiesenen und abgeschlossenen. `includeMail=false` lädt nur die Kennzahlen und die übrigen Betriebsbereiche. |
| `ops.mail` | `sender`, `subject`, `body` und optional `message_id` oder alternativ nur `eml` als Text |
| `ops.triage` | `id`, `category`, optional `member_id`, `note`, `due` und für Geräteanliegen `code`. Bei Zuordnung zum Mitglied nach Prüfung `confirmed=true` übergeben. |
| `ops.close` | `id` und `note` |
| `ops.occupancy` | Leitung oder Technik. `samples` mit 1 bis 512 Intervallen, siehe unten. |
| `ops.devices` | Keine Nutzdaten. Liefert je Gerät nur Kennung, Name, Status, letzte Meldung und Version. |
| `ops.signal` | `code`, bei Neuanlage `name`, `status` aus `ok`, `dirty`, `broken`, `offline` und optional `note` |
| `ops.release` | `code`, `revision`, `note`, bei noch gemeldeter Störung zusätzlich `inspected=true` |
| `ops.plan` | `code` für ein Gerät oder leer für das gesamte Studio, `title`, `kind` aus `inspection` oder `maintenance`, `due` und `months` |
| `ops.complete` | `id`, `revision` und `note` |
| `ops.stopPlan` | `id`, `revision` und `note` mit dem Grund |

Die Version liegt im Namensraum `ops.v1.` des vorhandenen Manager-Speichers. Es werden keine Tabellen umgebaut. Einträge entstehen mit dem ersten Schreibzugriff. Das allgemeine Audit enthält die Vorgangskennung, keine E-Mail-Texte. Das Betriebsjournal, Zuordnungen und persönliche Angaben gehören dagegen zum Datenbestand und damit auch zur unverschlüsselten [Sicherung](sicherung.md). Zugang entsprechend beschränken. Für einen Rückweg eine vor dem Update erstellte geschlossene Sicherung aufbewahren. Vor einem realen Einsatz fehlen unter anderem ein freigegebener Eingangsdienst, Aufbewahrungs- und Löschregeln, ein Modell für mehrere unabhängige Verwaltungsserver sowie die Abnahme realer Gerätekanäle.

**Prüfung** · `sh linux-python.sh -B -m unittest -v tests.test_operations36` prüft mit einer temporären Verwaltungsdatenbank unter anderem Nachrichtendubletten, parallele Eingänge, Rechte, Standorttrennung, Wiederanlauf, Sicherung und Rückspiel, Schaltjahr, Überfälligkeit, gesperrte Geräte und Kennzahlen.

## Anonymer Personenzähler

Eine Zählerquelle meldet, wie viele Personen während eines abgeschlossenen Zeitintervalls gleichzeitig im Studio waren. Bei jeder Änderung der Personenzahl oder der verfügbaren Kapazität beginnt ein neues Intervall. Pro Standort gibt es eine konsolidierte Zeitreihe. Mehrere Teilzähler müssen vor der Übergabe zusammengeführt werden. Eigene Zusatzfelder und personenbezogene Kennungen werden abgelehnt.

```json
{
  "op": "ops.occupancy",
  "_site": "Nord",
  "request_id": "zaehler-36-beispiel-01",
  "samples": [
    {"start":"2026-12-05T05:30+01:00","minutes":30,"people":10,"capacity":20},
    {"start":"2026-12-05T06:00+01:00","minutes":10,"people":8,"capacity":4},
    {"start":"2026-12-05T07:00+01:00","minutes":10,"people":0,"capacity":10}
  ]
}
```

Der Auftrag läuft im authentifizierten Managerkontext. Die Beispieleingabe setzt eine Uhr nach Ende der Messungen voraus. Startzeiten von 2000 bis 2099 bis zur Minute mit UTC-Versatz oder `Z` angeben. Zulässig sind 1 bis 1.440 abgeschlossene Minuten pro Intervall, 0 bis 100.000 Personen und 1 bis 100.000 Plätze. Gleiche überlappende Messungen werden vereinigt. Bei widersprüchlicher Überlappung wird der gesamte Auftrag zurückgewiesen. Keine Hochrechnung für unbeobachtete Zeiten.

Unter `ops.view → kpi.occupancy` stehen Minuten, Zahl berührter Kalendertage, Personen- und Platzminuten, Prozentquote, Durchschnitt, früheste Spitze, Minuten über Kapazität und 24 stündliche Quoten. Die Zeiten werden nach Europe/Berlin gruppiert. Leere Stunden haben den Wert `null`. Die zweifache Herbststunde fließt mit beiden Echtzeitabschnitten in denselben Stundenbalken ein. Der Beispieldatensatz ergibt 380 Personenminuten in 50 Messminuten bei 740 Platzminuten, 51,4 % und 10 Minuten über Kapazität. Die Lücke zwischen 06:10 und 07:00 ist kein gemessener Leerstand.

Das lokale Studio zählt die tatsächlich im Modell anwesenden Personen inklusive der unberechtigten Gäste. Es schickt bei aktivem Zähler nur aggregierte Intervalle. Der Zustand bis unmittelbar vor einem Ereignis gehört zum alten Intervall. Eine pausierte Uhr schreibt keine weiteren Minuten. Der Manager kann dieselben Eingaben unabhängig von der Studioanwendung verarbeiten. Ein Treiber für reale Zähler ist noch nicht enthalten.
