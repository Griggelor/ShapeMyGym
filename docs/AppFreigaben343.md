# Wenn ein Mitglied mehrere App-Zugänge nutzt

Ein Mitglied kann sich im Portal einen Einmalcode holen oder sich direkt am freigegebenen App-Zugang anmelden. Seit 3.27.0 R3 berücksichtigen der lokale App-Zugang und die App am Teamplatz gemeinsam, wie viele Verbindungen ein Mitglied beim selben Server gerade erhält.

## Welche Grenze gilt?

| Vorgang | Verhalten im Einzelserver |
| --- | --- |
| App-Geräte koppeln | Je Konto höchstens fünf aktive Geräte und offene Einmalcodes zusammen. Ein neuer Code derselben Portalsitzung ersetzt den vorherigen. |
| App-Verbindung bestätigen | Je Mitglied und Standort höchstens fünf erfolgreiche Vergaben innerhalb der jeweils letzten 60 Sekunden. Eine Abmeldung oder ein Widerruf entfernt die frühere Vergabe erst nach Ablauf der Frist aus der Zählung. |
| Anmeldedaten prüfen | Pro Mitgliedskonto und Standort zählen laufende und abgelehnte persönliche Anmeldungen im Portal, am lokalen App-Zugang und am App-Testplatz gemeinsam. Nach fünf solchen Anfragen ist ein neuer Versuch erst möglich, wenn wieder ein Platz frei ist. Ein erfolgreicher Versuch gibt nur seinen eigenen Platz zurück. |
| Am Teamplatz anmelden | Die Zentrale begrenzt die Team-Anmeldung sowohl pro Gerät als auch für das zugeordnete Teamkonto am Standort. Der Teamzugang und die Mitglieder-App haben getrennte Zähler. |
| Konto bei Geräteverlust trennen | Die bestätigte Verlustmeldung widerruft offene Einmalcodes, bestehende App-Zugänge und noch in Prüfung befindliche Direktanmeldungen am Teamplatz. Bereits verwendete Testausweise bleiben im Verlauf erhalten. Eine Wiederholung derselben Meldung sperrt keine später neu ausgestellte Verbindung. |

Für den App-Testplatz gilt daneben eine eigene Grenze von fünf laufenden oder abgelehnten Anfragen je Zertifikat innerhalb einer Minute. Das lokale Verwaltungsfenster hat weiterhin eine zusätzliche Gesamtgrenze von zehn fehlerhaften Anmeldungen pro Minute. Pro Zählergruppe werden höchstens 1.024 Einträge vorgehalten. Bei ausgeschöpfter Kapazität lautet die Antwort HTTP 429. Die Zähler werden nicht im Mitgliederprofil gespeichert. Sie gelten im laufenden Prozess und sind nach einem Neustart leer.

## Beispiel für eine Wartefrist

Eine Person stellt innerhalb einer Minute fünf Verbindungen her und meldet sich jeweils ab. In der Geräteliste sind alle Plätze frei. Eine sechste Verbindung wartet trotzdem, bis die erste Bestätigung mindestens 60 Sekunden zurückliegt. Ein wegen der Wartefrist noch nicht eingelöster Code bleibt bis zum regulären Ablauf verwendbar. Die Statusabfrage und eine normale Kursbuchung sind keine neuen Verbindungen.

## Frist während einer Buchung

Der Server prüft am Eingang und unmittelbar vor Abschluss der App-Transaktion, ob die Sitzung noch gilt. Endet die Frist während einer Buchung, nimmt die Transaktion die Buchung und deren Quittung zurück. Der Zugriff endet. Eine erfolgreiche Fachanfrage verlängert die Inaktivitätsfrist nach dem Speichern. Bei einer zwischenzeitlich beendeten Portalsitzung wird der davon abhängige Geräteplatz ebenfalls freigegeben.

Die zweite Prüfung gilt auch im getrennten Übungsmanager. Die Verwaltung prüft die lokale App-Frist und die übergeordnete Sitzung unmittelbar vor ihrem Datenbankabschluss. Zwischen Simulator und Manager wird nur eine kurzlebige Vorgangszuordnung für diese Zusatzprüfung übertragen. Die App kann keine Frist setzen. Meldet das Labor die Unterstützung beim Verbindungsaufbau nicht, bleiben solche App-Aufträge gesperrt. Beide Module aktualisieren. Bei einem Verbindungsabbruch kann ein bereits bestätigter Auftrag gespeichert sein. Vor einer Wiederholung den Buchungsstand und die Quittung prüfen.

## Nachvollziehen

Im Quellprojekt mit temporären Testdaten und den [Testvoraussetzungen](Tests.md) ausführen.

```sh
python -B -m unittest -v tests.test_app319 tests.test_mobile39 tests.test_signin311 tests.test_team316
python -B scripts/appschutz331.py
```

Die Prüffälle verwenden zwei freigegebene Arbeitsplätze, parallele Anfragen auf die letzte Vergabe, eine Verlustmeldung während der Bestätigung, den Ablauf der Portalsitzung und einen abgebrochenen Datenbankabschluss. Der [PostgreSQL-Versuch mit zwei Diensten](Kurszugang338.md) bleibt vom Einzelserver getrennt. Für einen Verbund fehlen noch ein gemeinsamer Dienst für Identitäten, dauerhafte Zeitfenster und der Nachweis auf getrennten Rechnern.
