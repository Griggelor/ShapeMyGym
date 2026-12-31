# Monatsabgleich mit zwei vorbereiteten CSV-Dateien

Der [lesende Vergleich](../scripts/monatsabgleich315.py) prüft Buchungen eines Standorts und eines Berliner Kalendermonats. Er läuft lokal ohne Zugangsdaten, Netzwerk, Datenbank oder Änderungen an den Dateien. Alle bisherigen Versuche verwenden synthetische Daten. Es fand kein Abgleich mit Virtuagym statt.

Ein eigener [Monatsversuch](../scripts/monatsprobe315.py) erzeugt unter Linux mit `sh linux-python.sh -B scripts/monatsprobe315.py` einen Wegwerfbestand und prüft das ShapeMyGym-Journal gegen ein synthetisches Soll für den Oktober 2026. Er kennt die Belegzuordnung seiner eigenen Testfälle.

## Beispiel ohne Dateien

~~~sh
sh linux-python.sh -B scripts/monatsabgleich315.py --beispiel
~~~

Unter Windows lautet der Aufruf `runtime\python.exe -X utf8 -B scripts\monatsabgleich315.py --beispiel`. Der absichtlich abweichende Fall endet mit Code **1**. Er verwendet in beiden Journalen diesen Aufbau.

~~~csv
standort;buchungstag;referenz;beleg;vorgang;betrag_cent;gebuehr_cent;waehrung
Nord;2026-12-01;A001;B001;beitrag;4490;0;EUR
Nord;2026-12-02;A002;B001;zahlung;-2000;19;EUR
Nord;2026-12-03;A003;B001;zahlung;-2490;0;EUR
Nord;2026-12-08;A004;B001;rueckbuchung;300;0;EUR
~~~

Die zweite Datei setzt in Zeile 5 die Rückbuchung auf **301 Cent**. Beide Teilzahlungen zusammen decken den Beitrag von 4.490 Cent. Nach der Rückbuchung ergeben sich 300 Cent und 301 Cent Saldo. Die separate Gebühr beträgt jeweils 19 Cent. Der Bericht weist eine Differenz von +1 Cent und Zeile 5 beider Quellen aus.

## Zwei lokale Testdateien vergleichen

Die Beispieldaten als `alt.csv` und `neu.csv` in einen eigenen Testordner kopieren. Der folgende Aufruf aus dem Paketstamm geht von einem Unterordner `probe` aus. Bei identischen Inhalten ist Code **0** zu erwarten. Eine Änderung wie im Beispiel liefert Code **1**.

~~~sh
sh linux-python.sh -B scripts/monatsabgleich315.py --standort Nord --monat 2026-12 --virtuagym probe/alt.csv --shapemygym probe/neu.csv
~~~

~~~text
runtime\python.exe -X utf8 -B scripts\monatsabgleich315.py --standort Nord --monat 2026-12 --virtuagym probe\alt.csv --shapemygym probe\neu.csv
~~~

Für Sued eigene Journale mit `Sued` in jeder Zeile und dem passenden Argument `--standort Sued` verwenden. Der Vergleich weist fremde Standorte und Monate zurück. Er filtert sie nicht stillschweigend heraus.

## Normalisierung vor dem Vergleich

Die beiden Quellen müssen bereits in das oben gezeigte Format überführt sein. Die Zuordnung zu den Originalexporten ist noch fachlich zu prüfen. Auch der [ShapeMyGym-Journalexport](finance.md) braucht diesen Zwischenschritt. Seine Uhrzeiten liegen in UTC vor. Den Buchungstag zuerst in Berliner Ortszeit bestimmen, dann den Monat auswählen. Eine Kontrollsummenzeile separat prüfen und aus den Einzelbuchungen herauslassen.

| Feld | Vorgabe |
|---|---|
| `standort`, `buchungstag` | Nord oder Sued, gültiger Tag im Format JJJJ-MM-TT |
| `referenz` | Einmalig je Buchung und in beiden Dateien derselbe sachlich zugeordnete Schlüssel. Teilzahlungen und Korrekturen bekommen eigene Schlüssel. |
| `beleg` | Gemeinsamer Belegschlüssel für zugehörige Buchungen. Für beide Schlüssel 1 bis 64 ASCII-Buchstaben oder Ziffern, ab der zweiten Stelle zusätzlich Bindestrich und Unterstrich. Groß- und Kleinschreibung zählt. |
| `vorgang`, `betrag_cent` | Beiträge, Erstattungen und Rückbuchungen positiv als `beitrag`, `erstattung`, `rueckbuchung`. Zahlungen, Gutschriften und aufgehobene Rückbuchungen negativ als `zahlung`, `gutschrift`, `aufhebung`. |
| `gebuehr_cent` | Separater Betrag ab 0, nur bei Zahlungen bis zur Höhe der Zahlung, sonst 0 |
| `waehrung` | EUR |

Nur technische Ersatzschlüssel verwenden. Namen, Kontonummern, Kontaktdaten, Originalkennungen und Zuordnungstabellen gehören nicht in die Eingabe. Zwei verschiedene UTF-8-Dateien mit optionaler BOM, genau der angegebenen Kopfzeile, Semikolon als Trennzeichen und jeweils 1 bis 100.000 Buchungen bis 16 MiB. Geldwerte als ganze Cent mit bis zu zwölf Ziffern ohne Dezimalpunkt, Pluszeichen oder führende Nullen. Der Buchungsbetrag muss von null verschieden sein.

## Ergebnis prüfen

| Code | Bedeutung |
|---|---|
| 0 | Alle Buchungen stimmen unabhängig von ihrer Reihenfolge überein. |
| 1 | Mindestens eine Buchung fehlt oder unterscheidet sich. Auch gegenläufige Centfehler mit gleichem Gesamtsaldo fallen auf. |
| 2 | Aufruf oder Eingangsdaten prüfen, etwa eine doppelte Referenz, eine leere Datei oder ein falsches Vorzeichen. Es gibt keinen verwertbaren Vergleich. |

Die JSON-Ausgabe enthält Summen je Quelle und Vorgangsart, Anzahl und Saldo sowie Gebühren. `differenz` rechnet ShapeMyGym minus Virtuagym. `gruende` zählt alle Abweichungen. `details` nennt bei den ersten 50 Abweichungen die betroffenen Zeilen und Feldnamen. Zeile 1 ist die Kopfzeile. Dateipfade, Schlüssel und einzelne Buchungszeilen werden nicht ausgegeben. Auch Summen können bei wenigen Buchungen Rückschlüsse ermöglichen. Ergebnisse intern behandeln.

Ein übereinstimmendes Journal belegt nur Gleichheit der vorbereiteten Zeilen. Eine in beiden Dateien fehlende Buchung bleibt unerkannt. Anfangsbestände, vollständige Übernahme, Identitätszuordnung und Freigabe für echte Daten sind separat zu prüfen. Bei Abweichungen die Originalbelege im zuständigen System prüfen. Das Werkzeug erzeugt keine Korrekturen oder Zahlungsaufträge.

Die [acht Tests](../tests/test_monatsabgleich315.py) lassen sich mit `sh linux-python.sh -B -m unittest -v tests.test_monatsabgleich315` wiederholen.
