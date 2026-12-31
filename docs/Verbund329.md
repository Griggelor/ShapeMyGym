# Wenn die Antwort nach dem Speichern ausbleibt

Die [Verbundprobe](../scripts/verbundprobe329.py) unterbricht einen lokalen Verwaltungsdienst genau zwischen der abgeschlossenen Kursbuchung und seiner HTTP-Antwort. Ein zweiter, bereits laufender Prozess muss die ursprüngliche Quittung finden. Beide Prozesse verwenden echte Fachfunktionen mit erfundenen Testdaten. Die Probe ändert weder die Startdateien noch einen eingerichteten Server.

## Durchführen

```sh
python -B -m unittest -v tests.test_verbund329
python -B scripts/verbundprobe329.py
```

Der zweite Befehl erzeugt ein eigenes Arbeitsverzeichnis. Am Ende steht genau eine Ergebniszeile im JSON-Format. Der fiktive Berliner Geschäftstag ist in allen Diensten fest vorgegeben. Die monotone Uhr misst die tatsächlich verstrichene Zeit. Die Zeiten umfassen lokale Arbeitsschritte und variieren je nach Rechner. Der Rückgabewert ist nur bei bestandener Prüfung null.

| Schritt | Verhalten in Nord und anschließend Sued |
| --- | --- |
| Parallelstart | Zwei Prozesse melden die Studioleitung an und starten den Tageslauf. Genau ein Lauf ändert den jeweiligen Standort. |
| Eintritt | Die gleiche Kennung erreicht beide Dienste. Ein virtueller Leser prüft einen erfundenen Monatsvertrag. Eine zweite Anfrage erhält dieselbe Entscheidung und Ereignisnummer. Es gibt keinen Geräte- oder Partneraufruf. |
| Kursbuchung | Der erste Prozess stoppt nach dem Speichern mit Prüfcode 73. Derselbe Auftrag an den zweiten Dienst muss die ursprüngliche Revision und das Kennzeichen `duplicate` liefern. |
| Übernahme | Die Steuerung stoppt weitere Änderungen und prüft das Abbild. Nach einem Neustart der Steuerung ist der alte Datenpfad nicht verfügbar. Die neue Generation beginnt ausschließlich mit der geprüften Kopie. |
| Rückkehr | Auch bei wieder vorhandenem Datenpfad erhält der alte Prozess HTTP 503. Eine alte Anmeldung funktioniert am neuen Dienst nicht. Nach neuer Anmeldung bleiben die Fachquittungen erhalten. |

Der Prüflauf vergleicht pro Standort die Buchung und den Tageslauf mit den gespeicherten Zeilen. Er prüft die Eintrittsanzahl und alle Rechnungskennungen, Beträge, Zahlungen, Gutschriften, Mahnstufen und Revisionen vor und nach der Übernahme. `abbruch_bis_quittung_ms` beginnt beim Absenden der Buchung und endet mit der erfolgreichen Wiederholung. `wechsel_bis_nachpruefung_ms` enthält Kopie, Umschalten, Start, Anmeldungen und Wiederholungsprüfungen. Beide Werte sind lokale Testzeiten. Für die spätere Betriebsabnahme müssen Unterbrechung und Datenverlust auf getrennten Rechnern gemessen werden.

## Wie die Sperre funktioniert

[Die Steuerung](../app/verbund329.py) akzeptiert ausschließlich einen frisch erzeugten Laborbestand mit passender Installationskennung. Ein lokaler SQLite-Katalog verwaltet Generation, Dateinamen und Ablauf der Sitzungen. Jede Anfrage prüft die Generation unter derselben Schreibsperre. Erst dann beginnt die Fachtransaktion. Rollen, Standortrechte und Kontoversionen prüft die Verwaltung erneut. Im Fachbestand stehen Auftrag und Ergebnis in derselben Transaktion. Die beiden Datenbanken bilden keine gemeinsame verteilte Transaktion.

Bei einer Übernahme vergleicht die Steuerung Anwendungskennung, Integrität, Standortschlüssel, Fremdschlüssel und den logischen Inhalt beider Stände. Erst nach dem Abgleich erhält die Kopie eine eigene Kennung. Ist am neuen Pfad versehentlich der alte Bestand eingespielt worden, verweigert der Dienst den Start und alle weiteren Fachanfragen. Eine ältere Sicherung mit derselben Bestandskennung benötigt weiterhin ein unabhängiges Journal, um fehlende Aufträge nachzuweisen. Nach der Vorbereitung bleiben alle Schreibvorgänge bis zur Entscheidung gesperrt. Wurde die Kopie verändert, kann nur der erneut geprüfte Ausgangsstand in einer neuen Generation fortgesetzt werden. Sind beide Stände unklar, bleibt der Dienst gesperrt. Zwei konkurrierende Bestätigungen können dieselbe Übernahme nur einmal aktivieren.

## Geltungsbereich

Ein Rechner, ein lokaler Datenträger und serialisierte Anfragen. Die Anmeldung ist im Labor prozessübergreifend, der Anmeldeversuchszähler bleibt lokal. Die Probe deckt ausgewählte Verwaltungsaufrufe und Testeintritte ab. Sie ersetzt weder den regulären Server noch eine Replikation. Die Dateien gehören auf keine Netzwerkfreigabe. Ein Ausfall des Rechners oder des Katalogs, echte Geräte, automatische Wahl eines Primärservers und Netztrennungen gehören zu den [offenen Abnahmen](Architektur_Eigenbetrieb.md).
