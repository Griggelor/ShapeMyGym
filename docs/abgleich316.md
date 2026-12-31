# Monatsabgleich vorbereiten · ShapeMyGym 3.16

**Zuerst Nord prüfen, anschließend Sued separat.** Die Probe verwendet echte ShapeMyGym-Exportdateien aus einem ausschließlich synthetischen Testbestand. Für die Gegenseite gibt es ein frei gewähltes Muster mit anpassbarem Spaltenprofil. Die Felder eines tatsächlichen Virtuagym-Exports müssen noch im freigegebenen Verfahren geprüft werden. Der Abgleich mit echten Daten steht aus.

## In zwei Minuten ausprobieren

**Windows** · Im entpackten Paket `41_Abgleich.cmd` öffnen. Die Eingabetaste prüft beide Beispiele. Mit **2** absichtliche Fehler anzeigen. Mit **3** eigene lokale Testdateien auswählen. Die Pfade lassen sich einzeln ins Fenster ziehen. Ein nativer Windows-Test steht aus.

**Linux** · Im Paketordner die beiden Aufrufe getrennt ausführen.

~~~sh
sh linux-python.sh -B scripts/abgleich316.py --beispiel
sh linux-python.sh -B scripts/abgleich316.py --beispiel --abweichung
~~~

| Oktober 2026 | Studio Nord | Studio Süd |
|---|---:|---:|
| Buchungen je Quelle | 65 | 65 |
| Anfangssaldo | 9,90 € | 9,90 € |
| Monatliche Veränderung | +42,50 € | +42,50 € |
| Endsaldo | 52,40 € | 52,40 € |
| Gebühren separat | 0,19 € | 0,19 € |
| Abweichende Buchungen im ersten Lauf | 0 | 0 |
| Abweichende Buchungen im Fehlerbeispiel | 2 | 2 |

Am 4. Oktober stehen zwei Teilzahlungen über 4,00 und 5,90 Euro. Im Fehlerbeispiel lauten sie 4,01 und 5,89 Euro. Beide Salden bleiben gleich. Die Zeilen 10 und 11 in ShapeMyGym sowie 9 und 10 im Vergleichsjournal zeigen die Fehler. Das Programm ändert dazu nur seine Kopie im Speicher.

Der Filialcode `N` steht für Studio Nord, `S` für Studio Süd. Die Beispiele umfassen alle 31 Tage. Am 7. gibt es eine Gutschrift, am 8. eine Erstattung und am 9. eine teilweise Rückbuchung mit Aufhebung. Eine Teilzahlung am 10. lässt 2,90 Euro offen. Ein fehlgeschlagener Versuch am 15. erzeugt keinen Zahlungseingang. Am 20. kommt eine vollständige Rückbuchung hinzu. Die beiden Berliner Uhrzeiten 02.30 Uhr am 25. sind im Export durch verschiedene UTC-Zeiten unterscheidbar. Die Zahlung für den 31. erfolgt am 1. November.

## Welche Virtuagym-Exporte helfen

Die [offizielle Exportanleitung auf Spanisch](https://support.virtuagym.com/s/article/How-to-export-data-from-your-Virtuagym-portal?language=es) nennt für Kundenrechnungen im Finanzbereich Excel, CSV, PDF und ZIP. Für diese Probe eignet sich CSV als Ausgangspunkt. Die Anleitung beschreibt auch Verkaufsberichte. Die [AutoCollect-Hilfe](https://support.virtuagym.com/s/article/AutoCollect-Automated-Payment-Follow-up?language=en_US) weist darauf hin, dass Rechnungsexporte unter anderem E-Mail-Adressen, Gründe für Zahlungsfehler und Verwaltungskosten enthalten können. Kontaktdaten und Mahndetails vorab ausschließen. Verwaltungskosten und Zahlungsdienstgebühren getrennt prüfen.

Aus den genannten Hilfetexten ergibt sich kein verbindliches Spaltenschema für einzelne Zahlungseingänge, Teilzahlungen, Rückgaben und Aufhebungen. Zuerst anhand eines freigegebenen, anonymisierten Musters klären, welche Ereignisse einzeln erkennbar sind. Ist nur der aktuelle Rechnungsstatus sichtbar, für fehlende Buchungen einen zusätzlichen Journalnachweis einplanen. Keine Zahlung aus dem Rechnungsbetrag ableiten.

## Eine eigene Probe aufbauen

1. **ShapeMyGym.** Im ausgewählten Studio als Leitung oder Finanzen unter **Belege → CSV-Export** das vollständige Journal herunterladen. Die Kopfzeile und die letzte Zeile mit der Kontrollsumme erhalten. Keine Umwandlung in einer Tabellenkalkulation vornehmen.
2. **Vergleichsjournal.** Einen datensparsamen Testauszug für denselben Standort vorbereiten. Jede Zeile stellt genau eine Buchung dar. Beiträge, Zahlungen und nachträgliche Korrekturen getrennt halten. Für die spätere Virtuagym-Prüfung zunächst Spaltenüberschriften, Buchungszeit, Vorzeichen, Gebühren, Währung und verfügbare stabile Schlüssel mit dem Betreiber klären. Nur technische Ersatzschlüssel verwenden. Personen-, Konto-, Karten- oder Vertragsstammdaten weglassen.
3. **Profil.** Eine Kopie von [Profil.json](../Beispiele/Abgleich316/Profil.json) an den vorbereiteten Auszug anpassen. Die [synthetische Gegenseite für Nord](../Beispiele/Abgleich316/Muster-Nord.txt) zeigt die Spalten des Beispielprofils.
4. **Zuordnung.** Die zugehörigen Belege und Buchungen anhand nachvollziehbarer gemeinsamer Referenzen zuordnen und unabhängig kontrollieren. Es gibt keine automatische Zuordnung nach Betrag, Reihenfolge oder Name. Ein unklarer Fall bleibt offen.
5. **Salden.** Anfang, Ende, Anzahl und Gebühren möglichst aus unabhängigen Abschlussberichten übernehmen. Die Saldenprüfung ist optional. Ohne sie lassen sich nur die Buchungen des Monats vergleichen.
6. **Prüfen.** Die Abweichungen anhand der Originalzeilen klären. Danach dieselben Schritte getrennt in Sued durchführen. Die führende Quelle bleibt bis zu einer eigenen Betriebsfreigabe Virtuagym.

Der [lokale Aufruf](../scripts/abgleich316.py) akzeptiert auch CSV-Dateien mit der Endung `.txt`. Mit den mitgelieferten Beispielen lässt sich der vollständige Eingabeweg nachstellen.

~~~sh
sh linux-python.sh -B scripts/abgleich316.py --standort Nord --monat 2026-10 \
  --shapemygym Beispiele/Abgleich316/ShapeMyGym-Nord.txt \
  --virtuagym Beispiele/Abgleich316/Muster-Nord.txt \
  --profil Beispiele/Abgleich316/Profil.json \
  --zuordnung Beispiele/Abgleich316/Zuordnung-Nord.txt \
  --salden Beispiele/Abgleich316/Salden-Nord.txt --json
~~~

Unter Windows unterstützt `41_Abgleich.cmd` dieselben Optionen in einer Befehlszeile. Pfade mit Leerzeichen in doppelte Anführungszeichen setzen. Ohne `--json` erscheint eine Zusammenfassung im Fenster.

## Das lokale Spaltenprofil

Das Profil ist eine UTF-8-JSON-Datei bis 64 KiB mit `version` 1. Für jede Buchung werden genau acht Spalten benötigt. Die Reihenfolge darf variieren. Überzählige Spalten vorab weglassen. Die tatsächlichen Spaltennamen als Werte unter `spalten` eintragen. Das Werkzeug lehnt doppelte Feldnamen ab.

| Einstellung | Werte und Bedeutung |
|---|---|
| `trennzeichen` | Semikolon, Komma, senkrechter Strich oder Tabulator als JSON-Wert `"\t"` |
| `kodierung` | `utf-8-sig` für UTF-8 mit oder ohne BOM, alternativ `cp1252` für das Vergleichsjournal |
| `datum` | `TT.MM.JJJJ` oder `JJJJ-MM-TT` für Berliner Buchungstage, `UTC` für Zeiten wie `2026-09-30T22:15:00Z` |
| `einheit` | `cent`, `euro_komma` oder `euro_punkt`. Euro mit genau zwei Nachkommastellen, ohne Tausendertrennzeichen. |
| `vorzeichen` | `soll_minus_haben` wie im ShapeMyGym-Journal oder `haben_minus_soll` für umgekehrte Beträge. Die separate Gebühr bleibt positiv oder null. |
| `standorte` | Quellwert auf `Nord` oder `Sued` abbilden |
| `vorgaenge` | Quellwert auf `beitrag`, `zahlung`, `gutschrift`, `erstattung`, `rueckbuchung` oder `aufhebung` abbilden |
| `spalten` | Je ein eigener Spaltenname für `standort`, `buchungstag`, `referenz`, `beleg`, `vorgang`, `betrag_cent`, `gebuehr_cent` und `waehrung`. Die Einstellung `einheit` gilt für beide Geldfelder. |

In ShapeMyGym erhöhen Beitrag, Erstattung und Rückbuchung die Forderung. Zahlung, Gutschrift und Aufhebung einer Rückbuchung verringern sie. Gebühren werden nur bei Zahlungen bis zur Höhe des Zahlungsbetrags akzeptiert. Nur EUR verwenden. Fehlende Angaben wie eine nicht ausgewiesene Gebühr vorab fachlich klären. Eine fehlende Gebühr nicht pauschal auf null setzen.

Jede Quelldatei darf bis zu 16 MiB groß sein. Für den Vergleich bis 100.000 Buchungen je Quelle verwenden. Technische Schlüssel im Vergleichsjournal haben bis zu 64 ASCII-Buchstaben oder Ziffern, ab der zweiten Stelle auch Punkt, Unterstrich oder Bindestrich. Eine Buchungsreferenz darf in derselben Datei nur einmal vorkommen. ShapeMyGym-Schlüssel sind die positiven numerischen IDs aus dem Export. Die übrigen Tabellen verwenden UTF-8 und Semikolon.

## Zuordnung und Kontrollwerte

In der [Zuordnung](../Beispiele/Abgleich316/Zuordnung-Nord.txt) verbindet `beleg` die ShapeMyGym-Spalte **Rechnung** mit dem fremden Belegschlüssel. `buchung` verbindet **Buchung** mit der fremden Einzelreferenz. Jede Seite darf je Art nur einmal vorkommen. Beide Zuordnungen sind nötig, damit vertauschte Belege auch bei gleichen Summen auffallen.

~~~csv
standort;monat;art;shapemygym;virtuagym
Nord;2026-10;beleg;2;NR1
Nord;2026-10;buchung;2;NK1
Nord;2026-10;buchung;3;NK2
~~~

Die [Salden](../Beispiele/Abgleich316/Salden-Nord.txt) enthalten pro Quelle eine Zeile mit ganzen Cent. Es gilt Anfangssaldo plus Summe der Buchungen gleich Endsaldo. Gebühren werden separat geprüft. Der Anfangssaldo ist ein externer Kontrollwert und wird nicht aus einem möglicherweise unvollständigen Vormonat abgeleitet.

~~~csv
standort;monat;quelle;anfang_cent;ende_cent;buchungen;gebuehr_cent
Nord;2026-10;shapemygym;990;5240;65;19
Nord;2026-10;virtuagym;990;5240;65;19
~~~

## Ergebnisse lesen

- **Code 0** bedeutet Übereinstimmung der geprüften Angaben. Ohne Salden-Datei bleibt die Kontrolle von Anfang und Ende offen.
- **Code 1** meldet abweichende Buchungen, fehlende Zuordnungen oder widersprüchliche Kontrollwerte. Bei einer fehlenden Verbindung können beide Originalzeilen separat als ungepaart erscheinen. Der Bericht nennt bis zu 50 Abweichungen mit Originalzeilennummern, beginnend mit der Kopfzeile als Zeile 1.
- **Code 2** bedeutet ungültige Eingaben. Zuerst die genannte Zeile, das Profil oder die Dateiauswahl korrigieren. Ein falscher Standort, eine doppelte Zuordnung oder eine fehlerhafte ShapeMyGym-Kontrollsumme stoppt den Lauf.

Der vollständige ShapeMyGym-Export wird einschließlich aller Monate auf seine Kontrollsumme und Gebührensumme geprüft. Erst danach zählt der Berliner Buchungstag für die Auswahl. Im Beispiel bleiben eine September- und eine Novemberbuchung außerhalb des Vergleichs. Der JSON-Bericht nennt ausgeschlossene Zeilenanzahlen, Summen je Vorgangsart, fehlende Zuordnungen und Kontrollfehler. `differenz` bedeutet ShapeMyGym minus Vergleichsjournal. `saldo_cent` ist die Veränderung des Monats. Bei automatischer Auswertung `stimmt_ueberein` prüfen, da Saldenfehler auch bei null abweichenden Buchungen möglich sind.

Das Werkzeug liest lokal. Es versendet, importiert oder korrigiert keine Buchungen. Namen, Pfade, Schlüssel und Rohzeilen erscheinen nicht im Bericht. Auch Summen können Rückschlüsse ermöglichen. Eingaben und Ergebnisse privat halten. Ein übereinstimmendes Journal ersetzt weder die Überprüfung der Zuordnung noch die Prüfung von Mandaten, offenen Zahlungsversuchen, vertragsbezogenen Guthaben und Vollständigkeit beider Quellen. Gemeinsam fehlende Zeilen können nur mit zusätzlichen unabhängigen Kontrollen auffallen.

[Prüfungen des Imports](../tests/test_abgleich316.py) · [Wiederholbarer ShapeMyGym-Export](../tests/test_abgleich316_export.py) · [Vergleich bereits normalisierter Daten aus 3.15](monatsabgleich315.md)

~~~sh
sh linux-python.sh -B -m unittest -q tests.test_abgleich316 tests.test_abgleich316_export tests.test_monatsabgleich315
~~~
