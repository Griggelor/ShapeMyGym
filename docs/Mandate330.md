# Mitglieder und Lastschriftmandate unter Last

Die [Mandatsprobe](../scripts/mandatsprobe330.py) prüft den Beitragslauf bei vielen gleichzeitigen Fälligkeiten. Sie erzeugt eine temporäre Übungsdatenbank mit zwei getrennten Standorten. Sämtliche Einzüge sind lokal simuliert. Es werden weder vorhandene Datenbanken geöffnet noch Zahlungsdienste angesprochen.

## Probe ausführen

Im Quellprojekt mit Python 3.12 oder 3.13 ausführen.

```sh
python -B scripts/mandatsprobe330.py
python -B -m unittest -q tests.test_mandate330
```

Für das portable Linux-Paket gelten die gleichen Prüfungen.

```sh
sh linux-python.sh -B scripts/mandatsprobe330.py
sh linux-python.sh -B -m unittest -q tests.test_mandate330
```

## Abnahme je Standort

Am 30. Dezember 2026 beginnen in der Berliner Testzeit je 2.000 zusätzliche Monatsverträge mit einem offenen Erstbeitrag von 3.490 Cent. Jedes Mitglied hat ein widerrufenes und ein aktives Testmandat. Für 200 Belege ist bereits ein Lastschriftversuch fehlgeschlagen. Für die übrigen 1.800 liegt ein gescheiterter Kartenversuch vor.

1. Die Mitgliedsliste darf ausschließlich Konten des jeweiligen Studios enthalten. Die Mandatsansicht muss mit der vollständigen Finanzansicht übereinstimmen. Die Vorschau enthält je Testkonto die Termine 30. Januar, 28. Februar und 30. März 2027.
2. Der erste Beitragslauf kündigt genau 1.800 Einzüge an. Bei früheren SEPA-Fehlern bleibt der automatische Neuversuch gesperrt.
3. Zwei angemeldete Zugänge widerrufen zeitgleich dasselbe angekündigte Mandat. Danach erteilen beide es erneut. In jeder Runde darf genau eine Änderung gelingen. Eine dritte Sitzung muss beim Lesen der Mandate und der Vorschau einen vollständigen Stand vor oder nach der Änderung sehen. Die [Belegliste](Listen327.md) erkennt den Wechsel und beginnt auf Seite eins. Der Gegenstandort bleibt unverändert.
4. Die erste Ankündigung des widerrufenen Mandats verfällt. Nach der erneuten Erteilung erzeugt der nächste Lauf genau eine neue Ankündigung. Bis dahin bleibt der Buchungsexport unverändert.
5. Am 13. Januar 2027 müssen genau die 1.800 zulässigen Einzüge über jeweils 3.490 Cent erfolgen. Eine Wiederholung darf keine weitere Buchung erzeugen. Die Probe gleicht Buchungsnummer, Beleg, Vertrag, Betrag und Reihenfolge aller CSV-Zeilen sowie den Gesamtsaldo mit dem Nebenbuch des Standorts ab.

Die [Fachtests](../tests/test_mandate330.py) starten zusätzlich zwei konkurrierende Beitragsläufe zum gleichen Fälligkeitstag. Sie prüfen den Standort- und Mitgliedszugriff sowie die Ausnahme für eine ausdrücklich neu erteilte Vorankündigung. Ein früherer Fehler sperrt ausschließlich den betroffenen Beleg. Für dieselbe Mitgliedschaft darf der Folgemonat regulär eingezogen werden.

## Messung und Änderung

Früher suchte der [Beitragslauf](../app/finance.py) für jeden offenen, bearbeitbaren Beleg einzeln nach fehlgeschlagenen oder zurückgegebenen Lastschriften. Jetzt liest er die betroffenen Belegnummern beim ersten gültigen Mandat des Standorts in einer Abfrage. Die Menge bleibt auf die laufende Transaktion beschränkt. Ohne gültiges Mandat entfällt die Abfrage. Das Datenbankschema bleibt unverändert.

Im Vorher-Nachher-Versuch mit der eingebetteten Linux-Laufzeit Python 3.13.5 starteten beide Standorte jeweils mit derselben Datenmenge. Die Probe zählte die Abfragen über die SQLite-Protokollfunktion und erfasste Fortschrittsmeldungen im Abstand von 1.000 SQLite-Schritten. Der Messlauf wurde jeweils zurückgerollt. Die fachlichen Ergebnisse blieben identisch.

| Je Standort | Abfragen früherer SEPA-Fehler | Gemessene SQLite-Schritte im ersten Beitragslauf, ungefähr | Vorankündigungen |
| --- | ---: | ---: | ---: |
| Vor der Änderung | 2.002 | 24.499.000 | 1.800 |
| Nach der Änderung | 1 | 418.000 | 1.800 |

Im vollständigen Durchlauf bearbeitet die Probe Nord zuerst. Beim Start in Sued enthält die gemeinsame Testdatenbank bereits die Einträge aus dem abgeschlossenen Lauf von Nord. Deshalb können die Schrittzahlen voneinander abweichen.

| Standort | Zusätzliche Mitglieder | Zusätzliche Mandate inklusive Historie | Bestätigte Testeinzüge | CSV-Buchungen inklusive Demobestand |
| --- | ---: | ---: | ---: | ---: |
| Nord | 2.000 | 4.000 | 1.800 | 3.811 |
| Sued | 2.000 | 4.000 | 1.800 | 3.811 |

Die Laufzeit in Millisekunden im Prüfprotokoll bezieht sich auf den ersten Beitragslauf mit aktivierter Messung. Rechnerlast und SQLite-Version beeinflussen die Werte. Die Probe trifft keine Aussage zur Anzahl gleichzeitig bedienbarer Studios oder zur Dauer einer Browserdarstellung. Die Mandatsübersicht überträgt weiterhin die vollständige Historie des Standorts. Die [Finanzregeln](finance.md) und die technischen Grenzen für echte Zahlungen bleiben bestehen.
