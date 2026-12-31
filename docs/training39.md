# Das persönliche Trainingsbuch · Manager 0.8.0

Öffne in der Verwaltung **Mitglied · privat → Studio öffnen → App-Vorschau → Training**. Im gekoppelten lokalen App-Fenster ist derselbe Bereich verfügbar. Ein Testkonto kann pro Standort eine Einheit offen haben. Der Trainingsplan des Studios bleibt unterhalb des Trainingsbuchs als Text sichtbar. Die Übungen des Mitglieds ändern diesen Plan nicht.

**Nur mit erfundenen Testdaten arbeiten.** Die Angaben werden in der lokalen Testdatenbank und ihren Sicherungen lesbar gespeichert. Der Bereich bietet keine Trainings- oder Gesundheitsberatung.

## Erste Runde

1. **Training starten**. Die Verwaltung merkt sich den Beginn. Jeder gespeicherte Satz bleibt auch nach dem Schließen des Browserfensters erhalten.
2. **Kraft** wählen. Zum Testen „Seilzug“, 10 Wiederholungen und 22,5 kg eingeben. Ein Satz ohne Zusatzgewicht braucht nur einen Namen und die Anzahl. **Letzten Eintrag wiederholen** füllt das Formular mit den letzten Werten aus. Erst mit **Satz speichern** zählt der nächste Satz.
3. **Ausdauer** wählen. Für die Übung „Ergometer“ 14 Minuten und 3.800 Meter eintragen. Im Eingabefeld für Meter die ganze Zahl ohne Tausenderpunkt verwenden. Ein Abschnitt kann auch ohne Streckenangabe gespeichert werden. Die App merkt sich die zuletzt verwendeten Übungsnamen für die nächste Auswahl.
4. Zum Korrigieren einen Eintrag antippen, die Werte ändern oder das Entfernen bestätigen. **Pause** hält die Aktivzeit an und sperrt die Bearbeitung. Nach **Fortsetzen** sind die Einträge wieder bearbeitbar. Die Anzeige zeigt den letzten bestätigten Stand. Über das Pfeilsymbol oben rechts die Uhrzeit und den Stand der Verwaltung neu laden.
5. Mit **Abschließen** bestätigen. Im Verlauf bleiben die Einträge der Einheit und der Vergleich pro Übung sichtbar. Ein Abschluss ist endgültig. **Verwerfen** entfernt nach einer eigenen Bestätigung nur die offene Einheit. Bereits abgeschlossene Einheiten bleiben erhalten.
6. Eine zweite Einheit beginnen und dieselben Namen verwenden. Jetzt für „Seilzug“ zwei Sätze mit je zwölf Wiederholungen und 25 kg, für „Ergometer“ 16 Minuten und 4.300 Meter speichern. Erneut abschließen.

## Was der Vergleich misst

Die dunkelgrüne Linie steht für die betrachtete Einheit, die hellere für die letzte abgeschlossene Einheit mit derselben Übung. Die längere Linie nutzt die volle Breite der jeweiligen Karte. Vergleiche die Linien innerhalb einer Karte. Einträge aus anderen Übungen haben eigene Maßstäbe.

- **Kraft** zeigt die Summe der Wiederholungen und daneben das höchste eingetragene Gewicht dieser Übung. Im Beispiel ergeben zwei Sätze mit je zehn und später zwei mit je zwölf Wiederholungen eine Differenz von +4. Die Gewichtsdifferenz geht nicht in diesen Wert ein.
- **Ausdauer** zeigt die Summe der eingetragenen Zeiten. 14 und später 16 Minuten ergeben +2 Minuten. Die Streckenangabe ist die Summe der erfassten Meter. Fehlende Strecken ergänzen keine geschätzten Werte.
- **Zuordnung** erfolgt pro Mitglied, Standort, Übungsart und Name. Groß- und Kleinschreibung, überzählige Leerzeichen sowie zusammengesetzte Unicode-Zeichen werden vereinheitlicht. Ein neuer Name beginnt einen eigenen Vergleich. Die erste Erfassung wird als „Erstmals“ markiert.
- **Aktivzeit** berechnet der Manager aus Start, Pausen, Fortsetzungen und Abschluss. Er misst die Differenz der Zeitstempel in Sekunden mit Berliner Ortszeit und berücksichtigt die Zeitumstellung. Im gekoppelten Labor gilt die vorgegebene Geschäftszeit. Die Anzeige ist eine Momentaufnahme. Manuell erfasste Ausdauerzeiten sind unabhängig davon und können die Aktivzeit überschreiten.
- **Zutritt** bleibt ein separater Vorgang. Eine protokollierte Übung verändert weder Zutritte und Kursplätze noch Belegung, Abrechnung oder Vertragsstatus. Die App sendet keine Befehle an die Spielwelt oder Partner.

## Schnittstelle für die Entwicklung

Beide Zugänge nutzen dieselbe Manager-Transaktion. Im [Mitgliedervertrag v1](mitglied38.md) sendet das Portal `POST /api` mit `op`, `_site` und angemeldeter Sitzung. Der lokale gekoppelte Zugang legt Konto und Standort bei der Kopplung fest. Er verwendet `POST /v1/workout` bzw. `POST /v1/logWorkout` und nimmt weder `op` noch `_site` im JSON an. Beide erfordern `version` als Ganzzahl 1. Die folgenden Beispiele zeigen nur die gemeinsamen JSON-Felder und setzen ein frisches Testkonto voraus.

| Aktion | Eingabe und Ergebnis |
|---|---|
| `member.workout` | Optional `before` als positive ID. Ergebnis mit `version`, `revision`, `at`, `active`, `total`, `history`, `next`. Je Seite bis zu sechs abgeschlossene Einheiten, neueste zuerst. Für die nächste Seite `next` als `before` übergeben, bis `next` leer ist. |
| `member.logWorkout` | `request_id`, zuletzt gelesene `revision` und `step`. Ab der zweiten Aktion zusätzlich `id` der offenen Einheit. Die Quittung enthält `version`, `id`, `step`, `revision` und bei Wiederholung `duplicate: true`. |

**Einheit beginnen**

```json
{"version":1,"step":"start","request_id":"beispiel-training-start","revision":0}
```

**Einen Satz eintragen** mit der vom Start zurückgegebenen Kennung, hier beispielhaft 17, und dem bestätigten neuen Stand 1

```json
{"version":1,"step":"add","request_id":"beispiel-training-satz","revision":1,"id":17,"kind":"strength","name":"Seilzug","reps":10,"grams":22500}
```

**Weitere Schritte**

| `step` | Zusätzliche Felder und Bedingungen |
|---|---|
| `start` | Kein offenes Training. Kein Titel oder Zeitstempel erforderlich. |
| `pause`, `resume` | Nur im jeweils passenden Zustand möglich. |
| `add` | `name` bis 48 Zeichen mit mindestens einem Buchstaben oder einer Zahl. `kind` gleich `strength` oder `cardio`. Maximal 60 Einträge je Einheit. |
| `edit` | `number` aus dem betreffenden Element in `active.entries` und dieselben Felder wie für `add`. Eine Korrektur erhält die Eintragsnummer. |
| `remove` | `number` und `confirmed` als boolescher Wert `true`. |
| `finish`, `discard` | `confirmed` als boolescher Wert `true`. Abschluss erst ab einem Eintrag möglich, auch aus einer Pause. |

Für `strength` gelten 1 bis 999 Wiederholungen (`reps`) und optional 0 bis 999.999 Gramm (`grams`). `cardio` verlangt 1 bis 86.400 Sekunden (`seconds`) und erlaubt 0 bis 999.999 Meter (`meters`). Ausschließlich ganze Zahlen übertragen. Die Oberfläche rechnet kg in Gramm und Minuten in Sekunden um.

Die Verwaltung bindet eine Vorgangskennung an Standort, Konto, Mitglied und Inhalt. `request_id` umfasst 8 bis 100 Zeichen aus `A–Z`, `a–z`, `0–9`, Punkt, Unterstrich, Doppelpunkt und Bindestrich. Eine identische Wiederholung liefert die ursprüngliche Quittung. Bei Abbruch zuerst erneut lesen. Bei unveränderter Absicht und unklarem Ausgang dieselbe vollständige Anfrage erneut senden. Jede neue Aktion braucht eine eigene Kennung. Ändert ein zweites Fenster zwischenzeitlich das Training, muss das erste Fenster den Stand neu laden und die Auswahl überprüfen. Es gibt keine Offline-Warteschlange.

**Speicher und Rechte.** `app/workout.py` speichert offenen Stand, abgeschlossene Einheiten, letzte Werte je Übung und Quittungen im vorhandenen versionierten `meta`-Speicher. Keine Schemaänderung. Das Journal enthält Referenz, Schritt und Revision. Die persönlichen Inhalte werden über diese Aktionen ausschließlich dem zugeordneten Mitglied bereitgestellt. Die Leseansicht der Verwaltung enthält keine persönlichen Sätze. Die Funktion ist für die lokale Entwicklung vorgesehen. Für einen Produktivbetrieb sind unter anderem Einwilligung, Datenminimierung, Aufbewahrung, Löschung sowie die mobile Anmeldung separat zu klären.

## Nachprüfen

- `sh linux-python.sh -B -m unittest tests.test_workout39` prüft 17 Fälle mit Wegwerfdatenbanken, darunter Nord und Sued, Zugriffsschutz, Wiederanlauf nach Rücksicherung, parallele Änderungen, Wiederholungen, Zeitumstellungen, Eingabegrenzen und den Vergleich.
- `sh linux-python.sh -B tests/browser/run.py --workout` oder `22_Workout_Browsertest.cmd` öffnet eine isolierte Browserprobe mit zwölf Prüfschritten. Unter Linux liefen die 17 Fachtests mit System- und Paket-Python sowie 12 von 12 Browserprüfungen in Qt WebEngine bei 320, 395 und 1.400 Pixeln Breite und jeweils 940 Pixeln Höhe. Die hier gezeigten Bildschirmfotos stammen ebenfalls aus Qt WebEngine mit synthetischen Testdaten.
- Die schmale Browseransicht ist kein Test auf einem Android- oder iOS-Gerät. Gerätepilot, Windows-Nachweis und Store-Freigaben stehen aus.
