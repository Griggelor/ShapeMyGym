# Finanzlisten bei gleichzeitigen Buchungen

Wer in Nord die offenen Belege durchgeht, kann währenddessen an einer zweiten Kasse eine Zahlung erhalten. Dadurch rücken die folgenden Einträge auf. Beim nächsten Seitenwechsel zeigt ShapeMyGym einen Hinweis und beginnt mit den aktualisierten Summen auf Seite 1. Das gilt auch beim Zurückblättern. Eine Buchung in Sued verändert den Vergleichsstand von Nord nicht.

Die Prüfung gilt für Belege, Zahlungen und Mahnpost sowie die Belege der Mitgliedsakte und das Zahlungsprotokoll eines einzelnen Belegs. Im Mahnwesen beginnen Mahnpost und Wiedervorlagen gemeinsam wieder auf der ersten Seite. Beim Wechsel der Ansicht, des Filters, der Sitzung oder des Standorts startet eine neue Auswahl.

## Schnittstelle

Der [Lesevertrag 1](listen3221.md) unterstützt das optionale Feld `snapshot` in `state.financeView` und `finanz.page` für die Ansichten `bills`, `payments`, `dunning`, `member` und `invoice`. Beim ersten Abruf eine leere Zeichenfolge und den Seitenanfang 0 verwenden.

```json
{"op":"finanz.page","version":1,"_site":"Nord","kind":"bills","filter":"offen","offset":0,"snapshot":""}
```

Für die nächste Seite `offset` um 25 erhöhen und den Wert von `finance.page.snapshot` unverändert mitsenden. Die Antwort legt die angezeigte Seite fest.

| Antwort | Verhalten der Oberfläche |
| --- | --- |
| `changed` ist `false` | Die Seite mit dem zurückgemeldeten `offset` anzeigen. |
| `changed` ist `true` | Vorige Seiten verwerfen. Neue Seite 1, Summen und Änderungshinweis gemeinsam anzeigen. Beim Weiterblättern den neuen Vergleichsstand verwenden. |
| Vergleichsstand fehlt oder ist widersprüchlich | Die aktuelle Oberfläche verwirft die unklare Seite und fordert zum erneuten Öffnen auf. |

Ältere Clients dürfen das Feld ganz weglassen. Sie erhalten das bisherige Antwortformat und sehen zwischen zwei Seiten keine automatische Warnung. `summary` und `mandates` sind ungeteilt. Der Wert ersetzt weder die Anmeldung und Standortprüfung noch die Versionsprüfung bei Änderungen einzelner Belege.

## Technische Grenzen

Der Server liest Auswahl, Berliner Geschäftstag, Regeln, Belege, Zahlungsversuche, Mahnpost, Wiedervorlagen, Partnerkorrekturen und die zugehörigen Stammdaten in derselben SQLite-Transaktion wie die Seite. Er berechnet einen SHA-256-Vergleichswert zeilenweise in fester Reihenfolge. Auch eine Korrektur bei gleichen Beträgen und Zeilenzahlen wird sichtbar. Jede Änderung im berücksichtigten Finanzbestand des Standorts kann die Liste neu beginnen lassen, auch außerhalb des gewählten Filters.

Zwischen zwei Anfragen bleibt keine Lesetransaktion offen. Der Server hält keine historische Kopie bereit. Neue Buchungen erkennt die Oberfläche beim nächsten Abruf. Bei sehr vielen Änderungen kann eine längere Durchsicht mehrfach neu beginnen. Die Prüfung benötigt pro Seitenwechsel einen Durchlauf durch die berücksichtigten Datensätze. Die Antwort bleibt auf 25 Einträge pro Liste begrenzt. Es gibt keine Änderung am Datenbankschema.

## Wiederholbare Abnahme

```sh
python -B -m unittest -q tests.test_listen327 tests.test_listen3221 tests.test_finance tests.test_finanz319 tests.test_acceptance_finance
python -B scripts/listenprobe327.py
python -B tests/browser/headless.py listen
```

Die [Fachtests](../tests/test_listen327.py) erzwingen unter anderem eine bestätigte Zahlung genau zwischen Summenabfrage und Seitenauswahl. Der laufende Abruf liefert die vollständige bisherige Seite. Der nächste Abruf zeigt die neue erste Seite. Weitere Prüfungen betreffen den Neustart, eine zurückgerollte Änderung, identische Summen, den Tageswechsel, Rechte und die getrennten Standorte.

Die [Lastprobe](../scripts/listenprobe327.py) legt ausschließlich temporäre Testdaten an. Pro Standort konkurriert ein Leitungszugang mit einem eigenen Finanzzugang bei Zahlung, Storno und Erstattung. Die Probe vergleicht jede Antwort mit dem vollständigen Stand vor oder nach der Buchung. Im abschließenden Durchlauf müssen Reihenfolge, Summen und sämtliche Einträge ohne Lücken oder Wiederholungen mit der Gesamtansicht übereinstimmen.

| Standort | Seiten im abschließenden Durchlauf | Belege | Zahlungsversuche | Mahnpost |
| --- | ---: | ---: | ---: | ---: |
| Nord | 243 | 2.005 | 2.005 | 2.001 |
| Sued | 243 | 2.005 | 2.005 | 2.001 |

Die Laufzeit steht pro Standort als Median im Prüfprotokoll. Sie hängt vom Rechner und der übrigen Last ab. Der [Browsertest](../tests/browser/listen_test.js) prüft zusätzlich den sichtbaren Hinweis nach einem Widerspruch und das Weiterblättern vom aktualisierten Stand aus.
