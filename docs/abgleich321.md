# ShapeMyGym 3.21 · Bestände vor und nach dem Rückspiel vergleichen

## Erste Probe

Die [Anleitung zur Rückspielprüfung](uebernahme321.md) beschreibt die Auswahl von Sicherungen, Profil und Schlüssel für Windows und Linux.

Mit **63_Uebernahmeprobe.cmd** zwei Übungsstände erzeugen und prüfen. Die Übung arbeitet mit erfundenen Daten in einem temporären Ordner. Das erwartete Ergebnis ist `DIFFERENT`. Die zweite Sicherung enthält zusätzliche Vorgänge.

| Standort | Erster Stand | Zweiter Stand | Was zu prüfen ist |
|---|---:|---:|---|
| Nord | 44,90 € offen | 33,15 € offen | 11,75 € als Testüberweisung verbucht |
| Sued | 89,80 € offen | 89,80 € offen | Eine Pause, eine Mahnsperre und eine Kartenzahlung mit unklarem Ausgang über 44,90 € |

Die 44,90 € in Sued sind Teil der offenen Forderungen. Die Bestätigung fehlt, daher weder nochmals einziehen noch als bezahlt behandeln. Die Übung prüft, dass ein zweiter Auftrag gesperrt bleibt.

Für eine eigene Rückspielprobe **62_Uebernahme.cmd** verwenden. Ohne zweite Quelle vergleicht ShapeMyGym die ausgewählte Sicherung mit ihrer isolierten Rückspielkopie. Bei zwei Quellen vergleicht es den ersten Stand mit der Rückspielkopie des zweiten. Beide müssen aus derselben Zentrale stammen. Das Verfahren vergleicht Sicherungen und erfasst keine Änderungen, die erst nach der letzten Sicherung im laufenden Betrieb entstanden sind.

## Ergebnis lesen

| Ergebnis | Bedeutung und nächster Schritt |
|---|---|
| `MATCH` | Die verglichenen Fachfelder und der geprüfte Teil des Partnerjournals stimmen überein. Für die erfassten Regeln liegen keine Sperrgründe vor. Zeitpunkte und die Arbeit seit dem letzten Sicherungsstand zusätzlich prüfen. |
| `REVIEW` | Die verglichenen Bestände stimmen überein, enthalten aber klärungsbedürftige Vorgänge oder der Zielstand ist älter. Die betroffenen Bereiche in der zuständigen Anwendung nachsehen. |
| `DIFFERENT` | Unterschiede in mindestens einem Standort oder im Partnerjournal. Zeitpunkt, Richtung und betroffene Felder prüfen. Auch die Hinweise je Standort lesen. |

**Keine automatische Übernahme.** Ein übereinstimmender Vergleich ist keine Freigabe für einen Produktivwechsel. Bei Abweichungen die ursprünglichen Stände sicher aufbewahren. Korrekturen anhand der Originalunterlagen im freigegebenen System durchführen und anschließend eine neue Sicherung prüfen.

Jeder Standort hat eigene Zahlen. Zwei gegenläufige Änderungen können sich in einer Summe aufheben. Deshalb vergleicht ShapeMyGym zusätzlich jeden erfassten Datensatz anhand seiner internen Zuordnung. Bewegen sich zwei Buchungen um jeweils einen Cent in entgegengesetzte Richtungen, bleibt der Journalsaldo gleich. Sind die Belege unverändert, weist die Kontrolle zwei abweichende Belegsalden aus.

### Sperrgründe je Standort

Die Hinweise berücksichtigen **beide** Stände. Bei einem bereits bereinigten Fall zeigt der Vergleich der jeweiligen Zähler, auf welcher Seite noch Klärbedarf bestand.

| Code | Prüfung |
|---|---|
| `CHANGED` | Datensätze, Felder oder Kennzahlen weichen ab. Auch planmäßige Änderungen erscheinen hier. |
| `LEDGER` | Forderung, Zahlung oder Gutschrift stimmt bei mindestens einem Beleg nicht mit den Buchungen überein. Auch ungültige Buchungsarten und Vorzeichen prüfen. |
| `PAYMENT` | Zahlungsstatus, Betrag, Gebühr, Belegzuordnung oder Gegenbuchung prüfen. |
| `PENDING`, `UNKNOWN`, `UNASSIGNED` | Zahlung läuft, ihr Ausgang ist unklar oder die Zuordnung zum Anbieter fehlt bei einem offenen Karten- oder PayPal-Vorgang. Keine erneute Belastung auslösen. |
| `LEGACY`, `PARTNERS` | Alter Vertragsabschluss ohne vollständigen Referenznachweis oder fehlende Angaben zu Vertragspartner bzw. zahlender Person. Originalunterlagen prüfen. |
| `PARTNER_CHECK` | Offene Partnerzuordnung, offene Partnerabrechnung oder ungeklärtes Partnerereignis. |
| `DISPUTE`, `REVIEW` | Widerspruch oder offene Belegprüfung. |
| `INCOMPLETE`, `ORPHAN` | Unvollständige Angaben, Lücken in einer Änderungskette, unplausible Daten oder fehlende bzw. standortfremde Zuordnung. Die Zähler beziehen sich auf Beanstandungen. Ein Vorgang kann mehrere auslösen. |

## Gegenkontrollen und Grenzen

- Für jeden Beleg gilt **Forderung − bezahlt − Gutschrift = Restbetrag**. Positive Restbeträge zählen als offen, negative als Guthaben. Ein Guthaben bedeutet für sich genommen keine ausgeführte Erstattung. Gebühren werden getrennt ausgewiesen. Beträge in Bearbeitung und unklare Beträge sind keine Zahlungseingänge.
- Die Prüfung erfasst Vertrags- und Mitgliedszuordnungen, Tarife, Vertragsdokumente, Abschlussnachweise sowie gespeicherte und historische Pausen. Bei Parteienkorrekturen prüft sie die fortlaufenden Versionen, Vor- und Folgestände, die Zuordnung der Beleg- und Mandatsgrenzen, die aktuellen Parteien und die getrennten Protokolleinträge. Sie beurteilt weder Identität noch Wirksamkeit eines Vertrags.
- Belege, Buchungsjournal, Zahlungen, Mahnsperren, Mahnstufen, Entwürfe, SEPA-Hinweise, Testmandate und gespeicherte Monatsprüfungen werden getrennt verglichen. Eine Mahnsperre, ein offener regulärer Betrag oder eine dringende Aufgabe allein sperrt den Vergleich nicht. Die Monatsprüfung mit der ursprünglichen Gegenliste bleibt ein eigener Arbeitsschritt.
- Der Vergleich berücksichtigt Aufgaben samt Zuständigkeit und Dringlichkeit sowie Zuordnungen, Abrechnungen und Ereignisse im Partnerbereich. Es findet keine Abfrage bei Zahlungsanbietern oder Partnern statt.
- Erfasst sind ausgewählte Fachfelder. Die Prüfung deckt weder sämtliche Konfigurationen und Protokolle noch Zugangsdaten, Sitzungen oder Bilder ab. Das Rückspiel entwertet alte Berechtigungen absichtlich. Der Bericht enthält keine Namen, Einzelwerte aus Freitexten, Kennungen, Zahlungsreferenzen oder Dateipfade. Summen und kleine Fallzahlen können dennoch Rückschlüsse ermöglichen. Berichte vertraulich behandeln.

## Technischer Leseschlüssel

`app.abgleich321.compare(left, right, cancel=...)` liest zwei bereits geöffnete SQLite-Verbindungen zu vorbereiteten Managerkopien. Profilbindung und Öffnung der Archive liegen in `app.uebernahme321`. Die reine Fachprüfung schreibt keine Daten, übernimmt keine Transaktionen und liefert nur die beiden Standortabschnitte.

- `before` und `after` enthalten Zähler und Beträge. Alle Schlüssel mit Endung `Cent` bezeichnen ganze Cent. `delta` enthält nur veränderte Kennzahlen, jeweils zweiter minus erster Stand.
- `records` nennt pro betroffenem Bereich die Anzahl hinzugefügter, entfernter und geänderter Datensätze. `fields` zählt geänderte Felder bei übereinstimmenden Schlüsseln. Mehrere Felder können denselben Datensatz betreffen. Neu vergebene Schlüssel erscheinen als Entfernung und Zugang.
- `unchanged` beschreibt die Übereinstimmung. `review` nennt prüfbedürftige Kennzahlen, `blockers` die zugehörigen Gründe. Bei unveränderten Daten kann es weiterhin Sperrgründe geben. Die festgelegten deutschen Beschriftungen stehen in `METRIC_LABELS`, `GROUP_LABELS`, `FIELD_LABELS` und `BLOCKER_LABELS`.
- `compact(report)` baut die Ausgabe aus bekannten Feldern und geprüften Zählern neu auf. Bei einer widersprüchlichen Struktur liefert es `None`. Ein solcher Bericht darf nicht für eine Entscheidung verwendet werden.
- Bei Abbruch (`CANCELLED`), unpassender Struktur (`SCHEMA`), nicht zuordenbaren oder unlesbaren Daten (`DATA`, `IO`), überschrittener Prüfgrenze (`LIMIT`) oder Änderungen während der Prüfung (`CHANGED` als Fehler) bricht der Kern mit `ComparisonError` ohne Teilergebnis ab. Nach Sicherung eines stabilen Ausgangsstands neu prüfen.

Die Fachtests verwenden Wegwerfdatenbanken. Die Lastprobe legt zusätzlich zu den beiden vorhandenen Aufgaben je 10.000 weitere pro Standort an. Bei der letzten Aufgabe in Sued ändert sie nur den Titel. Die Prüfung erwartet genau einen Feldunterschied, unveränderte Zähler, 2.000 offene dringende Aufgaben je Standort und einen JSON-Fachbericht unter 4 KiB. Der Test misst die Fachprüfung unabhängig vom Entschlüsseln und Rückspielen der Archive.

Aus dem Programmordner laufen die Tests mit beiden Linux-Laufzeiten.

```sh
python3 -B -m unittest discover -s tests -p test_abgleich321.py -v
sh linux-python.sh -B -m unittest discover -s tests -p test_abgleich321.py -v
```
