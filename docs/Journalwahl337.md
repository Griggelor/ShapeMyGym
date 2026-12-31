# Wenn zwei Ersatzdienste denselben letzten Stand haben

Beide Ersatzdienste erhalten eine Kopie derselben Sicherung und desselben gestoppten [Kontrolljournals](Kontrolljournal330.md). Die Dateien sind je Ziel eigenständig. Eine Sperre in einer der beiden Kopien erreicht die andere Kopie nicht. Die [neue Übung](../scripts/journalwahl337.py) führt deshalb vor der Übergabe eine gemeinsame Auswahl ein.

## Lokalen Versuch starten

```sh
python -B scripts/journalwahl337.py
python -B -m unittest -v tests.test_journalwahl337
```

Der lokale Versuch verwendet eine dritte SQLite-Datei für die Entscheidung. Der [PostgreSQL-Prüfjob](ErweiterteTests.md) startet mit `--postgres` denselben Ablauf gegen die gemeinsam verwendete PostgreSQL-Instanz über deren lokalen Unix-Socket. Beide Bewerber sind eigene Python-Prozesse auf demselben Rechner. Die üblichen Startprogramme verwenden weiter den bisherigen Einzelbetrieb.

## Wie die Übergabe abläuft

1. Die Leitung legt die Übergabe einmalig an. Laborkennung, Generation, Position und der Prüfwert der Auftragsfolge bestimmen den Ausgangsstand. Jedes Ziel erhält eine eigene, von der Sicherung getrennte Kennung. Beide lesen die Wiederherstellung und führen die sechs fehlenden Änderungen probeweise aus. Die Transaktion wird dabei verworfen.
2. Die gemeinsame Stelle reserviert die Übergabe in einer Transaktion für genau eine Kennung. Das unterlegene Ziel behält sein gesperrtes Journal. Es gibt keine automatische Neuvergabe durch eine Zeitüberschreitung.
3. Das gewählte Ziel prüft den vollständigen Fachstand erneut und übernimmt die Änderungen in einer neuen Generation. Die gemeinsame Stelle hält die neue lokale Eigentümerkennung und den bestätigten Fortschritt fest. Bei einem Abbruch nach der Reservierung darf nur der ausgewählte Platz fortsetzen.
4. Bei jedem Aufruf über diesen Prüfadapter müssen Ziel, Eigentümer, Auftragsnummer und Prüfwert mit der zentralen Entscheidung übereinstimmen. Änderungen werden erst nach deren Bestätigung beantwortet. Die Studioleitung kann die Auswahl endgültig schließen.

## Was die Probe nachweist

Nach der Übernahme müssen die beiden simulierten Zahlungen von jeweils 44,90 Euro weiterhin ihre alten Quittungen liefern. Je Standort wird anschließend die Fotoquote pro Mitglied von drei auf vier geändert und dieselbe Anfrage wiederholt. Am Ende erwartet der Test zehn Quittungen, zwei eigenständige Journale, einen aktiven und einen gesperrten Platz. Nach erneutem Start müssen die Zahlungen weiterhin eindeutig sein. Nach dem Schließen ist auch der gewählte Platz gesperrt.

Die [Einzeltests](../tests/test_journalwahl337.py) prüfen zusätzlich unpassende Übergaben, abgebrochene Umschaltungen, die Rückkehr einer älteren aktiven Kopie und den Verlust der Entscheidungsstelle. Die Übung legt die Tabelle `smg337_selection` ausschließlich in einer frischen Kontrolldatenbank oder im privaten PostgreSQL-Prüfcluster an. Format 1 erlaubt pro Laborkennung eine Übergabe. Ein unbekanntes Format erhält keine Freigabe. Die Wiederherstellung der Fachdaten erfolgt aus den separaten Testkopien. Die Kontrolle selbst wird nicht aus der Kopie eines Bewerbers erzeugt.

## Betriebsgrenze

Die zentrale Entscheidung muss verfügbar und eindeutig sein. Nach einem lokalen Commit ohne bestätigten Abgleich stellt der Adapter die Arbeit ein. Es gibt dafür noch keine automatische Auflösung. Der Prüfadapter koordiniert kooperierende Dienste. Er schützt nicht gegen eine zweite unabhängige Entscheidungsdatenbank oder den direkten Start des bisherigen Laborprogramms ohne diese Kontrolle. Die Prüfung umfasst keine getrennten Server, keine dauerhafte Anmeldung der Zielrechner und keine Netztrennung. Diese Abnahmen bleiben offen.
