# Zahlungen mit dem gemeinsamen Mollie-Adapter

> Stand der Version 3.3. [Änderungen und Grenzen ab 3.4](mollie34.md).

Der Manager verwendet für das lokale Partnerprofil und das externe Testprofil denselben Adapter in `app/mollie_api.py`. Er erstellt die fachliche Nachricht, prüft die Antwort und ordnet sie dem ursprünglichen Auftrag zu. Der Transport wählt Ziel, standortgebundene Zugangsdaten und Verbindungsart. Die Oberfläche kennt keinen API-Schlüssel. Der Adapter startet selbst keine Verbindung.

## Tageskarte in beiden Profilen prüfen

1. Im gewählten Partnerprofil als Leitung oder Finanzteam einen offenen privaten Beleg in Nord öffnen. **Bezahlen** wählen, Testbetrag und PayPal oder Kreditkarte prüfen und die Testzahlung anlegen. Nur synthetische Daten verwenden.
2. **Lokal** erscheint der Versuch unter **Zahlungen**. **Testzahlung auslösen** veranlasst den simulierten Dienst, den Auftrag zu bestätigen. Mit **Ablehnen** lässt sich bei einem weiteren offenen Versuch der Fehlerpfad testen. Die anschließende Statusabfrage liefert das Ergebnis.
3. **Im externen Testprofil** die Übertragung an Mollie ausdrücklich bestätigen. Falls angeboten, **Zum Test-Checkout** öffnen, den Test bei Mollie abschließen und im Manager **Status abrufen** wählen. Nur einen freigegebenen Händler-Testzugang einsetzen. Die Rückkehr vom Checkout löst keine Buchung aus.
4. Bei einem unklaren Versuch die erneute Abfrage verwenden. Wenn die erste Antwort ausblieb und die Zahlungs-ID fehlt, im externen Testkonto die zugehörige Kennung ermitteln und über **Status abrufen** eingeben. Die Abfrage muss Betrag, Beleg, Referenz, Methode, ID und Modus bestätigen. Vor der Klärung keinen weiteren Auftrag anlegen.
5. Zahlungsjournal und Restforderung kontrollieren. Für den zweiten Standort separat prüfen. Bei deaktiviertem Zahlungsdienst oder einem Mitgliedskonto steht die Testzahlung im Partnerprofil nicht zur Verfügung.

Im **Spielmodus** bleiben Lastschriften, Erstattungen und Rückgaben als lokale Proben verfügbar. Der frühere eigenständige Testclient in `app/finance_mollie.py` dient weiterhin gesonderten Diagnosen. Die Profilansicht des Managers verbucht keine echten Zahlungen und schaltet den automatischen Einzug nicht frei.

## Welche Nachrichten sind gleich?

| Vorgang | HTTP-Profil und fachliche Prüfung | Reichweite in dieser Fassung |
|---|---|---|
| Auftrag | `POST /v2/payments`, HTTP 201. Betrag als EUR-Dezimalzeichenfolge, Beschreibung, Beleg und technische Referenz in `metadata`, `webhookUrl`, Zahlart und `redirectUrl`. | Kreditkarte und PayPal im lokalen und externen Testprofil. |
| Zahlung abrufen | `GET /v2/payments/{paymentId}`, HTTP 200. Geprüfte Zuordnung und Status erforderlich. | In beiden Profilen. Die vom Dienst gelieferte Zahlungs-ID ist ein eigener Schlüssel. |
| Klassische Rückmeldung | Formular mit einem Feld `id=tr_…`. Die Meldung liefert die Kennung für eine neue Statusabfrage. | Im Spiel mit lokalem Empfänger und zusätzlichem Testschlüssel. In beiden Partnerprofilen gibt es einen eigenen [lokalen Rückmeldeeingang](partnerprofile33.md). Extern optional per --webhook-port hinter einem eigenen HTTPS-Eingang. Automatische Verarbeitung nur für bekannte offene Vorgänge. |
| Folgeeinzug | `POST /v2/payments` mit `sequenceType=recurring`, `customerId` und `mandateId`. | Im Spiel mit Testkennungen. Vor Einsatz mit einer Bank sind Einwilligung, Kunden- und Mandatszuordnung und Freigabe gesondert nachzuweisen. |
| Vollständige Erstattung | `POST /v2/payments/{paymentId}/refunds` mit Betrag, HTTP 201. | Im Spiel bestätigt der simulierte Dienst sofort. Im externen Testprofil ist der Befehl gesperrt. |
| Erstattungsstatus | `GET /v2/payments/{paymentId}/refunds/{refundId}`, HTTP 200. | Funktion im Adapter mit künstlichen Antworten geprüft. Dieser Pfad gehört noch nicht zum lokalen Partnerprozess oder zur externen Bedienung. |

Der Manager übergibt den API-Schlüssel im Transport über `Authorization: Bearer …`. Bei der API-Schlüsselauthentifizierung wählt der Testschlüssel den Testmodus. Der Adapter sendet keinen zusätzlichen Parameter `testmode`. Das Profil verlangt die erwartete Betriebsart der Antwort. Ein isolierter Test mit künstlichem `mode=live` prüft die Verwechslung beider Modi. Im Paket gibt es keine produktive Freischaltung.

## Status und Wiederholungen

- Bei `open`, `pending` und `authorized` gibt es keine bestätigte Zahlung. Die unveränderte Antwort steht am Adapterergebnis unter `provider_status`. Der bestehende Studioablauf behandelt `pending` von Mollie als unklar und `open` sowie `authorized` als offen.
- `paid` gilt erst nach Zuordnungsprüfung. `expired`, `canceled` und `failed` beenden den Zahlungsversuch ohne Zahlungseingang. Positive `amountRefunded` oder `amountChargedBack` erfordern in diesem Modell genau eine Korrektur in voller Höhe. Ein Korrekturbetrag von 0,00 EUR lässt die Zahlung unverändert. Teilkorrekturen sowie überlappende Korrekturen erfordern Klärung.
- Die Erstattung hat einen eigenen Status. Neben `refunded` können `queued`, `pending`, `processing`, `failed` und `canceled` zurückkommen. Eine angenommene Anforderung kann also noch offen sein.
- Anlegende Aufrufe verwenden einen `Idempotency-Key`. Der Adapter erkennt wiederholte Antworten am vom Transport ausgewerteten Header `Idempotent-Replayed`. Er wiederholt keinen Aufruf automatisch. Der dokumentierte Mollie-Cache gilt für eine Stunde und ist an die ursprünglichen Zugangsdaten gebunden. Das lokale Partnerjournal bewahrt Einträge länger auf. Bei unsicherem Ausgang zuerst mit dem Anbieter abgleichen.

## Geltungsbereich der Tests

Die zehn Tests in `tests/test_mollie_api.py` arbeiten vollständig im Speicher. Sie prüfen Anfragen, synthetische Antworten für zwei Betriebsarten, Weiterleitungsziele, Anbieterkennungen, Status, Korrekturen und die Trennung von Webhook und Bestätigung. Sie liefen unter Linux x64 mit System-Python und Paketlaufzeit. Weder ein externes Testkonto noch ein Live-Konto wurde dafür kontaktiert.

Der Adapter deckt die ausgewählten EUR-Vorgänge ab. Die Studioanforderungen beschränken Kennungen auf pfadsichere Zeichen und maximal 128 Zeichen nach dem Präfix. Test-Checkout-Links sind auf die vorgesehenen HTTPS-Ziele beschränkt. Der Simulator verwendet synthetische IDs, Test-URLs und eine eigene Steuerung für Ausfälle. Anbieterfristen, Bankabrechnung, reale Mandatsverwaltung, teilweise Rückzahlungen, weitere Zahlarten und alle Varianten der Mollie-API sind damit nicht vollständig abgebildet.

## Primärquellen

Öffentliche Mollie-Dokumentation, geprüft am 27. Dezember 2026.

- [Authentifizierung](https://docs.mollie.com/reference/authentication) und [Testbetrieb](https://docs.mollie.com/reference/testing)
- [Zahlung anlegen](https://docs.mollie.com/reference/create-payment), [Zahlung abrufen](https://docs.mollie.com/reference/get-payment) und [Zahlungsstatus](https://docs.mollie.com/docs/handling-payment-status)
- [Klassische Webhooks](https://docs.mollie.com/reference/webhooks), [Idempotenz](https://docs.mollie.com/reference/api-idempotency) und [Folgezahlungen](https://docs.mollie.com/docs/recurring-payments)
- [Erstattung anlegen](https://docs.mollie.com/reference/create-refund), [Erstattung abrufen](https://docs.mollie.com/reference/get-refund) und [Erstattungsstatus](https://docs.mollie.com/docs/refunds)
