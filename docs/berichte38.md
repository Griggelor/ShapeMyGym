# Monatsberichte der Studioleitung

Wann wurden die Zahlen des letzten Monats festgehalten? Sind inzwischen Zählermeldungen nachgereicht oder Öffnungszeiten korrigiert worden? Der Manager kann für Nord und Sued jeweils eigene Stände ablegen, die damaligen Kennzahlen erneut anzeigen und eine Korrektur als weitere Version sichern.

## Anleitung

1. Im Manager als **Studioleitung** anmelden, den Standort wählen und **Studiobetrieb → Monatsanalyse** öffnen.
2. Im laufenden Monat führt die Schaltfläche **Bericht** zum zuletzt abgeschlossenen Kalendermonat. Der Name des Monats steht auf der Schaltfläche. Für ältere Berichte über die Pfeile zum betreffenden Monat wechseln und **Monatsbericht** wählen. In einer zukünftigen Monatsvorschau fehlt die Schaltfläche.
3. Die erste Vorschau zeigt **Aktuell**. Prüfe Belegung und Messabdeckung, Sperrzeiten, Kundenpost, Termine und das Zahlungsjournal. Bei unvollständiger Erfassung nennt der Manager die offenen Punkte. Solche Hinweise müssen vor der Ablage bestätigt werden.
4. Einen kurzen sachlichen Vermerk eingeben und **Version 1 ablegen** wählen. Keine Namen von Mitgliedern, Zugangsdaten oder Freitexte aus E-Mails in den Vermerk kopieren. Der Vermerk wird dauerhaft zusammen mit der Benutzerkennung gespeichert.
5. Werden später Zahlen für den Monat ergänzt oder korrigiert, den Bericht erneut öffnen oder **Aktualisieren** wählen. Die linke Wertespalte zeigt die ausgewählte Version, die rechte die neu berechneten Zahlen. Abweichende Werte sind markiert. Geänderte Bereiche können auch dann erscheinen, wenn nur die Zeitverteilung oder der zugrunde liegende Öffnungsplan abweicht.
6. Den Grund der Änderung vermerken und **Version 2 ablegen**. Mit **Älter** und **Neuer** zwischen den Ständen wechseln. Nur aus der neuesten Ansicht lässt sich ein Folgestand ablegen. Gibt es keine geänderten Monatswerte, bleibt die Eingabe ausgeblendet.
7. **Drucken · V1** liefert die Übersicht der ausgewählten Version für den Druckdialog des Browsers. Bei Bedarf dort „Als PDF speichern“ wählen, sofern angeboten. **JSON · V1** exportiert den vollständigen gespeicherten Stand mit Tageswerten, Wochenraster, Öffnungszeiten, Prüfsumme und Hinweisen. Beide Ausgaben enthalten ausschließlich die gewählte Fassung. Der separate JSON-Export der Monatsanalyse liefert weiterhin die aktuelle Auswertung samt Vormonat.

**Aktualisieren** liest die Werte neu und verwirft noch nicht gespeicherten Eingabetext. Bei einer unterbrochenen Übertragung zunächst denselben unveränderten Auftrag wiederholen oder den Verlauf öffnen. Die Serverprüfung verhindert, dass ein überholter Stand unbemerkt abgelegt wird.

## Rechenprobe mit einem Nachtrag

Im Dezember 2026 in einem frischen Testbestand für November alle Öffnungszeiten leer lassen und für den 2. November eine Ausnahme von 8 bis 10 Uhr setzen. Über den [Dateieingang](eingang37.md) oder den regulären Zähleraufruf beide Intervalle nacheinander übernehmen. Die Zeitstempel sind Berliner Ortszeit mit UTC-Versatz.

| Schritt | Ereignis | Messabdeckung | Belegung |
|---|---|---:|---:|
| Erste Lieferung | 2. November 2026, 8 bis 9 Uhr, 3 Personen bei 10 Plätzen | 50 % | 30 % |
| Ablage | 60 Minuten Lücke bestätigen, Version 1 festhalten | 50 % | 30 % |
| Nachtrag | 9 bis 10 Uhr, 9 Personen bei 10 Plätzen | 100 % | 60 % |
| Korrektur | Version 2 mit Begründung ablegen | 100 % | 60 % |

Version 1 enthält weiterhin die halbe Messzeit und die ursprüngliche Warnung. Fehlende Messminuten gelten als unbekannt. Die Auswertung erfindet keine zusätzlichen Besucher und setzt keine Messlücke mit einem leeren Studio gleich. Die [Definitionen der Kennzahlen](analyse37.md) gelten auch im Bericht.

## Technische Aufträge einordnen

Leitung und Technik sehen in der Monatsanalyse bei vorhandenen Vorgängen die Rubrik **Reparaturaufträge**. Die Ablage im Monatsbericht bleibt der Leitung vorbehalten. Der Service erhält keine Reparaturstatistik. Der Bericht enthält Zahlen ohne Firmenbezeichnung, Belegreferenz oder Auftragsvermerk.

- **Beauftragt**, **abgenommen** und **storniert** zählen die jeweiligen Schritte im Berichtszeitraum. Ein im Oktober erteilter und im November abgenommener Auftrag zählt somit in zwei verschiedenen Monaten.
- **Noch offen** umfasst auch übernommene Aufträge aus früheren Monaten. Ein Auftrag ist überfällig, sobald sein Fristtag am Stichtag überschritten ist. Eine spätere Abnahme verändert einen früheren Stichtag nicht.
- **Nacharbeit** zählt ausdrücklich angeforderte Nachbesserungen. **Erneute Störung** erfasst die im Verlauf dokumentierten Rückfälle nach Rückmeldung. Für denselben Auftrag sind mehrere Ereignisse möglich.
- **Ø bis zur Abnahme** bezieht sich auf alle im Zeitraum abgenommenen Aufträge. Die Zeit läuft ab Beauftragung einschließlich Nächten, Schließtagen und vorangegangener Monate. Die Dauer der Gerätesperre kann abweichen. Ein Abbruch hebt beispielsweise die Sperre nicht automatisch auf.

Die vollständigen Zahlen liegen im JSON-Feld `data.repairs`. Der Druck und der Vergleich zeigen eine kompakte Auswahl. Das Kapitel [Reparaturen](reparatur38.md) beschreibt den Bearbeitungsweg.

## Datenqualität und Grenzen

- Der Manager erlaubt nur vollständig abgelaufene Kalendermonate nach Berliner Zeit. Eine Monatsanalyse des laufenden Monats bleibt als Live-Ansicht verfügbar. Für die Ablage gibt es keine automatische Freigabe und keinen Versand.
- Bestätigungspflichtige Hinweise umfassen fehlende Öffnungsminuten, Messlücken, abgeschlossene Termine ohne Kostenangabe und unzugeordnete Zahlungsvorgänge. Eine Bestätigung dokumentiert die Kenntnis dieser Einschränkungen. Der Bericht kann auch ohne Zählerdaten sinnvoll sein, etwa für den Zahlungsabgleich. In diesem Fall bleibt die Belegung unbekannt.
- Der Zahlungssaldo folgt den erfassten Journalbuchungen. Die tatsächliche Bankabstimmung, eine vollständige Kostenrechnung und eine Gewinnermittlung stehen noch aus. Berichtskosten sind die im Prüf- und Wartungsabschluss angegebenen Beträge. Die Ablage löst keinerlei Buchung aus.
- Die Fassung enthält aggregierte Werte, die Gerätekennungen bei Sperrzeiten, den Ablagevermerk und die Benutzerkennung der Leitung. Ablage und Exporte sind lokal im Klartext lesbar. Rechner, Sicherungen und exportierte Unterlagen vertraulich behandeln. Im Labor ausschließlich synthetische Daten verwenden.
- Änderungen erstellen neue Fassungen. Die Anwendung bietet keine Funktion zum Löschen oder Überschreiben abgelegter Berichte. Jede Fassung enthält die Prüfsumme ihres Vorgängers. Der Manager prüft beim Öffnen die Folge bis zum zuletzt gespeicherten Stand. Bei einer Lücke oder Beschädigung die [Sicherung](sicherung.md) prüfen. Die Folge und ihr letzter Prüfwert liegen in derselben Datenbank. Das Verfahren kann versehentlich beschädigte Einträge erkennen. Eine externe Beglaubigung, manipulationssichere Speicherung oder rechtliche Zertifizierung leistet es nicht. Eine ältere Rücksicherung enthält nur die bis dahin vorhandenen Stände.

## Lokale Fachschnittstelle

Nur die Rolle `admin` des berechtigten Standorts hat Zugriff. Die folgenden Parameter gehören zur authentifizierten Managersitzung. `month` ist ein Kalendermonat im Format `JJJJ-MM`.

| Aktion | Eingabe | Ergebnis |
|---|---|---|
| `ops.report` | `_site`, `month`, optional `revision` als positive ganze Zahl | `current`, `warnings`, `preview`, `revision` der neuesten Fassung oder 0, ausgewählte Fassung in `saved` oder null, `canSave` und `differences` |
| `ops.publishReport` | `_site`, `month`, aktuelle `revision`, `preview` aus der letzten Vorschau, `note` mit 1–240 Zeichen, `acknowledged` als Wahrheitswert, `request_id` | Standort, Monat, neue Fassung, Prüfsumme und Angabe `duplicate` |

Für identische Wiederholungen dieselbe Vorgangskennung verwenden. Für eine geänderte Anfrage die Vorschau neu laden und eine neue Kennung vergeben. Bei geänderten Messdaten zwischen Vorschau und Bestätigung wird der Auftrag abgelehnt. Die Zahlen werden in der Transaktion der Ablage direkt aus den Fachdaten des Standorts berechnet. Der Aufrufer kann keine eigenen Kennzahlen einsetzen.

Das Format `studio.report/1` enthält `data` und Metadaten. Für eine lokale Kontrolle der Prüfsumme `checksum` aus einer Kopie des JSON-Objekts entfernen. Den Rest wie in `app/operations.py` mit `json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)` serialisieren und die UTF-8-Bytes mit SHA-256 prüfen. Die Vorgängerprüfsumme steht im Feld `previous`. Der erste Stand hat keinen Vorgänger. Datensätze liegen im vorhandenen `ops.v1`-Speicher des Managers. Das SQL-Schema bleibt unverändert.

### Prüfung im Paket

Unter Linux im entpackten Verzeichnis ausführen. Für Windows `sh linux-python.sh` durch `runtime\python.exe` ersetzen. Die Browserprobe lässt sich dort auch über `20_Analyse_Browsertest.cmd` starten.

```sh
sh linux-python.sh -B -m unittest tests.test_reports38 tests.test_analysis37
sh linux-python.sh -B tests/browser/run.py --analysis
```

Die Fachtests verwenden Wegwerfdatenbanken für Monatswechsel, Rollen, getrennte Standorte, gleichzeitige Aufträge, Wiederholungen, Versionsvergleich, Beschädigung und Rücksicherung. Der Browserlauf prüft zusätzlich die Bedienung und den Zugriff auf ältere Stände.
