# ShapeMyGym 3.15 · Zutritt während einer Testzahlung

**In allen 15 verzögerten Fällen entschied der Manager in Sued vor der Zahlungsantwort für Nord.** Bei 750 ms zusätzlicher Wartezeit lag der Median der fünf Scans bei 2,012 ms. In der Vergleichsreihe aus 3.14.1 waren es 853,209 ms.

## Standortprobe

Zwei getrennte Sitzungen verwenden dieselbe Verwaltung. In Nord geht eine Kartenzahlung über 990 Cent an den lokalen Testpartner. Sobald dessen Antwort vorliegt, hält das [Prüfskript](../scripts/standortprobe.py) sie zurück und startet in Sued den Scan einer bereits ausgestellten privaten Berechtigung. Die Verzögerung beginnt mit dem Scan. Die Uhr misst den Aufruf von `PartnerService.request` bis zur Entscheidung.

| Zusatzzeit in Nord | Median 3.14.1 | Median 3.15 | Scans vor Freigabe 3.15 |
|---|---:|---:|---:|
| Ohne Zahlung | 2,834 ms | 4,000 ms | entfällt |
| 0 ms | 4,937 ms | 3,196 ms | 0 von 5 |
| 250 ms | 337,647 ms | 1,609 ms | 5 von 5 |
| 750 ms | 853,209 ms | 2,012 ms | 5 von 5 |
| 1.500 ms | 1.581,668 ms | 1,781 ms | 5 von 5 |

Die Einzelmessungen stammen aus 25 frischen Wegwerfbeständen unter Linux x64 mit Paket-Python 3.13.5, SQLite 3.46.1 und Manager 0.14.0. Alle ersten Scans erhielten eine Freigabe, alle zweiten eine Ablehnung. Bei jeder parallelen Zahlung blieb der Auftrag offen. Eine Wiederholung mit gleicher Kennung löste keinen zweiten Versand aus.

Mit `--strict` muss bei **jeder positiven Verzögerung jeder Scan vor der Freigabe der Antwort** abgeschlossen sein. Ein Verstoß ergibt einen Fehlercode. Der Lauf braucht mindestens eine positive Verzögerung. Die Reihe mit 0 ms dient der Kontrolle. Die Reihenfolge zählt, da kurze lokale Zeiten mit der Rechnerauslastung schwanken.

### Linux

~~~sh
sh linux-python.sh -B scripts/standortprobe.py --runs 5 --delay-ms 0 250 750 1500 --strict
sh linux-python.sh -B -m unittest -v tests.test_payment315
~~~

### Windows

~~~text
runtime\python.exe -X utf8 -B scripts\standortprobe.py --runs 5 --delay-ms 0 250 750 1500 --strict
runtime\python.exe -X utf8 -B -m unittest -v tests.test_payment315
~~~

Die Messung betrifft die lokale Verwaltungslogik. Browser, Leser, Tür, öffentlicher Server, externe Zahlungsdienste und gleichzeitige Anfragen an Firmenfitnesspartner sind separat zu prüfen. Ein nativer Windows-Lauf steht aus.

## Ablauf und Wiederanlauf

1. Der Manager prüft Standort, Rolle, Beleg und Betrag in Cent. Er speichert den offenen Versuch mit eindeutiger Vorgangsnummer. Nur die Anfrage, die ihn angelegt hat, darf ihn senden. Ein zweiter Versuch für denselben Beleg bleibt bei offenem oder unklarem Status gesperrt.
2. Der Manager beendet seine Schreibtransaktion, bevor er auf den Zahlungsanbieter wartet. Das gilt auch für Statusabgleich, Korrekturlisten, Detailabrufe, Testmandat und simulierte Rückmeldung.
3. Die geprüfte Zahlungskennung wird dem gesendeten Auftrag dauerhaft zugeordnet. Sie bleibt auch bei zwischenzeitlicher Abmeldung für spätere Meldungen verfügbar. Vor einer manuellen Buchung oder Ausgabe prüft der Manager die Sitzung, Kontoversion, Rolle und Standortfreigabe erneut.
4. Eine Meldung für eine bekannte Kennung am richtigen Standort stößt einen eigenen Statusabruf an. Erst die geprüfte Antwort kann eine Zahlung bestätigen. In der neuen Schreibtransaktion liest der Manager Auftrag und Korrekturen erneut. Ein überholter Zwischenstand kann eine bestätigte Zahlung nicht zurücksetzen. Bei überlappenden Korrekturen liest der Manager den Anbieterstatus bei Bedarf einmal nach. Bleibt ein Konflikt bestehen, ist ein neuer Abgleich nötig.

**Nach einem Verbindungsverlust oder Prozessabbruch** beim bisherigen Vorgang den Status abrufen. Fehlt die Zahlungskennung, kann das lokale Labor sie aus der Referenz bestimmen. Für ein zugelassenes externes Testprofil die zum Auftrag gehörige Kennung aus dem Test-Dashboard eingeben. Ein nicht zuordenbarer Auftrag bleibt zur Klärung offen. Auch wenn der Abbruch vor dem Versand lag, erfolgt kein automatischer zweiter Einzug. Eine zu frühe Meldung ohne gespeicherte Zuordnung erhält HTTP 404. Dann den bisherigen Auftrag erneut abgleichen.

Die [acht Fachtests](../tests/test_payment315.py) prüfen unter anderem eine zweite schreibfähige Verbindung während des Wartens, Doppelaufrufe, Abmeldung und Kontosperre, verspätete Meldungen sowie eine teilweise Rückbuchung mit anschließender Aufhebung. Der Abbruchtest beendet einen separaten Prozess unmittelbar nach der Annahme durch den lokalen Zahlungsanbieter. Beim Neustart bleibt ein einziger Versuch erhalten. Nach dem Abgleich und einer weiteren Meldung enthält das Journal genau eine Zahlung.
