# Testpartner bei getrenntem Start

Im Labor 3.2 können Simulator und Manager aus unterschiedlichen Programmordnern gestartet werden. Der Simulator bestimmt, welche Testpartner zum Spielstand gehören. Der Manager enthält die Adapter für die eigenen Geschäftsprozesse. So kann eine neuere Managerfassung ihre tatsächlichen Anfragen und Rückmeldungen am vorhandenen Simulator prüfen.

## Verbindung im Profil `partners.v1`

1. Die Verwaltung öffnet über `LinkedBackend()` ihren lokalen Empfänger für Zahlungsrückmeldungen. Sie meldet dessen Port im geschützten Verbindungsaufbau an den Simulator.
2. Der Simulator startet für die Sitzung über `PartnerHost` den separaten Partnerprozess mit dem Partnerjournal des gewählten Spielstands und dem Rückrufport. Der Dienst wählt einen freien Port und einen neuen temporären Schlüssel.
3. Über `attach(port, key)` prüft die Verwaltung am Dienst die Version und den vereinbarten Rückrufport. Der erste erfolgreiche Anschluss bindet den Adapter an eine Instanz. Ein zweiter Anschluss mit demselben Adapter ist gesperrt.
4. Die Verwaltung schickt Fachanfragen direkt an den Partnerprozess. Zahlungsbenachrichtigungen erreichen den Empfänger im laufenden Manager. Er prüft die Zuordnung und fordert den tatsächlichen Zahlungsstatus an.
5. Beim Wechsel der Verwaltung schließt der Manager den eigenen Rückrufempfänger und der Simulator den bisherigen Partnerprozess. Die nächste Verbindung nutzt neue Zugangswerte und das gespeicherte Journal desselben Spielstands.

Beim gemeinsamen Start über `Backend` bleiben der vertraute Ablauf und dieselben Testprofile verfügbar. Beide Varianten verwenden dieselben HTTP-Adapter. Die [Testschnittstellen und ihre Grenzen](partner3.md) beschreiben Wellpass, Epassi, Testzahlungen, Erstattungen und Rückgaben. Der gesamte Transport bleibt auf `127.0.0.1` beschränkt.

## Bereitschaftsprüfung

Die interne Route `POST /v1/ready` akzeptiert ausschließlich ein leeres JSON-Objekt mit `Content-Type: application/json` und dem temporären Zugangswert in `X-Test-Key`. Eine erfolgreiche Antwort enthält genau die ganzzahligen Felder `v` und `callback`. Der folgende Beispielport ist frei gewählt.

```json
{"v":1,"callback":45321}
```

Der Aufruf ändert keine fachlichen Daten. Fremde Zugangswerte und Browseranfragen mit Origin werden zurückgewiesen. Die Verwaltung weist unbekannte Versionen, abweichende Rückrufports und zusätzliche Antwortfelder ab. Der Adapter akzeptiert keinen frei wählbaren Servernamen. Die temporären Schlüssel gehören weder in die Browseroberfläche noch ins Diagnoseprotokoll.

## Gegenprobe beim Versionswechsel

Eine Tageskarte unter **Studio Nord** mit der Rückmeldung **Verloren** bezahlen. Den Stand sichern und dieselbe Testinstanz mit dem nächsten kompatiblen Manager öffnen. **Webhooks abgleichen** auslösen. Im passenden Spielstand sollte die Verwaltung den noch ungeklärten Versuch genau einmal übernehmen. Den Abgleich wiederholen und die Buchung in der Verwaltung kontrollieren. Für einen unabhängigen Versionsvergleich vor beiden Versuchen denselben gesicherten Ausgangsstand in getrennten Testordnern verwenden.

Bei einem abgebrochenen Auftrag kann der Testpartner den Vorgang bereits gespeichert haben. Vor einem erneuten Zahlungsauftrag den Status im Manager prüfen. Fehlt der Verwaltungsversuch, ist ein manueller Abgleich nötig. Für eine Wiederherstellung alle drei Komponenten gemeinsam zurückspielen.

## Automatisierte Nachweise

Die sieben Prüfungen in `tests/test_attach_provider.py` verwenden ausschließlich temporäre Bestände. Sie decken getrennte Lebenszyklen, den Anschlussvertrag, fehlende und ungültige Verbindungsdaten, den Ausfall des Partnerprozesses, Firmenfitness beider Standorte, Durchgangssignale und die Zahlungsabwicklung über zwei Managerinstanzen ab. Der Zahlungsfall umfasst eine verlorene Antwort, erneuten Abgleich, Erstattung, manuelle Freigabe und doppelte Rückmeldung.

Zusammen mit den bisherigen Partner- und Beitragstests bestanden 43 von 43 Prüfungen unter Linux x64 mit Python 3.12.16 und dieselben 43 Prüfungen mit der portablen Laufzeit 3.13.5. Windows und echte Anbieter waren an diesen Prüfungen nicht beteiligt.

```sh
sh linux-python.sh -B -m unittest -v tests.test_providers tests.test_partner3 tests.test_attach_provider tests.test_sim_billing
```
