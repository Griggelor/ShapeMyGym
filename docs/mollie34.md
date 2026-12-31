# Mollie Payments v2 · Korrekturen nach einer Zahlung

Im Partnerprofil kann der Manager auch bereits bezahlte Vorgänge abgleichen. Eine eingehende Meldung oder die Schaltfläche **Abgleichen** löst das Abrufen der Zahlung aus. Bei einer Erstattung oder Rückbuchung prüft die Verwaltung zusätzlich die zugehörigen Listen und Einzelbeträge. Die Prüfung verwendet lokal und im Anbietertest denselben Adapter. Der Manager kann im externen Testprofil Korrekturen lesen. Das Auslösen einer Korrektur über diese Oberfläche ist auf die lokale Probe beschränkt.

## Teilrückbuchung selbst prüfen

1. **11_Manager_Partnerprofil.cmd** oder unter Linux **sh Manager_Partnerprofil.sh** starten. Als Leitung oder Finanzteam in Nord anmelden.
2. Unter **Finanzen** die offene Tageskarte über 9,90 € per Karte oder PayPal bezahlen. Unter **Zahlungen** die **Testzahlung auslösen**. Der Beleg ist jetzt bezahlt.
3. **Rückbuchung** wählen und **301** Cent eingeben. Die Rückmeldung enthält ausschließlich die Zahlungskennung. Die Verwaltung ruft danach Testzahlung, Rückbuchungsliste und Rückbuchungsdetail ab. Der Tageskarte bleiben 6,89 € gutgeschrieben, 3,01 € sind offen. Die Forderung liegt zur Prüfung vor.
4. **Abgleichen** wiederholen und den Manager bei Bedarf mit demselben Datenordner neu starten. Die Korrektur steht genau einmal im Journal. Der zweite Standort ist unverändert.
5. **Rückbuchung aufheben** wählen. Die Gegenbuchung gleicht 3,01 € aus. Wurde die Forderung zwischenzeitlich freigegeben und bereits erneut bezahlt, erscheint ein zu prüfendes Guthaben.
6. Eine weitere Zahlung mit **Erstatten** prüfen. Eine bestätigte Erstattung lässt sich über diese Funktion weder zurücknehmen noch ein zweites Mal auslösen.

**Prüffall für das Mahnwesen.** Nach einer Rückbuchung die Berechtigung und Höhe der offenen Forderung prüfen. Solange der Beleg zur Prüfung vorliegt, werden neue Zahlungsversuche und Mahnungen gesperrt. Erst nach manueller Freigabe und Ablauf der eingestellten Fristen kann der Beitragslauf einen Mahnentwurf anlegen. Beim Abgleich storniert die Verwaltung veraltete Entwürfe. Der direkte Profilbetrieb verwendet die Rechnerzeit. Für einen Zeitsprung mit einer simulierten SEPA-Rücklastschrift den Spielmodus starten.

## Geprüfte Nachrichten

| HTTP-Aufruf | Kontrolle |
|---|---|
| `POST /payments/webhook/{Standort}` | Lokaler Empfang des klassischen Formulars `id=tr_…`. Eine gültige Zuordnung zum Standort ist erforderlich. Das Meldungsformular kann keinen Status und keinen Buchungsbetrag setzen. |
| `GET /v2/payments/{paymentId}` | Testmodus, Kennung, Zahlart, Originalbetrag in EUR, technische Referenz und Beleg. Derselbe Testschlüssel gilt für alle folgenden Anfragen. |
| `GET /v2/payments/{paymentId}/refunds` | `count`, `_embedded.refunds`, Seitenfolge, eindeutige Erstattungskennungen, Status und Summe der abgeschlossenen Erstattungen. |
| `GET /v2/payments/{paymentId}/refunds/{refundId}` | Einzelprüfung einer gebuchten Erstattung. Nur `refunded` mindert die Zahlung. `queued`, `pending`, `processing`, `canceled` und `failed` lösen keine Erstattungsbuchung aus. |
| `GET /v2/payments/{paymentId}/chargebacks` | `_embedded.chargebacks`, Seitenfolge und Summe der aktiven Rückbuchungen. |
| `GET /v2/payments/{paymentId}/chargebacks/{chargebackId}` | Kennung, zugeordnete Zahlung, Betrag sowie Erstellungs- und gegebenenfalls Aufhebungszeit. Ein gesetztes `reversedAt` kennzeichnet die Aufhebung. |

Der Adapter prüft die Summen `amountRefunded` und `amountChargedBack` gegen die Listen. Bereits festgeschriebene Korrekturen bleiben an ihre Kennungen und Beträge gebunden. Wird eine neue Zahlung samt Rückbuchung erst verspätet gemeldet, schreibt der Manager beide Buchungen in derselben Transaktion. Ist die Rückbuchung beim ersten Abruf schon aufgehoben, entsteht zusätzlich die Gegenbuchung. Dieselbe Rückmeldung kann erneut eintreffen, ohne den Saldo nochmals zu verändern.

Bei Widersprüchen, fehlenden Folgeseiten, abweichender Zahlungskennung oder fehlerhaftem Detail wird der Abgleich zurückgenommen. Der Empfänger meldet 503. Eine unbekannte Zahlung am Standort erhält 404. Erst nach Klärung erneut **Abgleichen**. Über die Spielsteuerung lässt sich im externen Profil keine Nachricht senden. Ein öffentlicher HTTPS-Eingang für externe Rückmeldungen ist separat bereitzustellen.

## Grenzen dieser Fassung

- Die lokale Oberfläche simuliert eine Korrektur je Zahlung und kann eine Rückbuchung einmal aufheben. Das lokale Steuersignal `/v1/correction` ist intern. Der Abgleich selbst nutzt ausschließlich die dokumentierten GET-Pfade und den klassischen ID-Webhook.
- Die Testprofile verwenden EUR-Beträge in ganzen Cent. Der Adapter akzeptiert höchstens vier Seiten pro Liste und insgesamt acht endgültige oder aufgehobene Einzelkorrekturen je Zahlung. Übersteigt der aktive Korrekturbetrag den ursprünglichen Zahlbetrag, ist fachliche Klärung erforderlich. Keine automatische Verrechnung von Rücksendegebühren oder Auszahlungen.
- Bei übernommenen synthetischen Spielbuchungen ohne eigenen Korrekturzeitpunkt verwendet der Simulator den 1. Januar 2026 als fiktiven Zeitpunkt. Die aktuelle Version speichert den Zeitpunkt neuer Korrekturen im Partnerjournal. Die Verwaltung speichert die fachlichen Kennungen und Beträge in der bestehenden Datenbankstruktur. Zur Sicherung des lokalen Profils bei geschlossenem Programm den gesamten Profilordner einschließlich beider Datenbanken kopieren.
- Die automatisierten Proben verwenden synthetische Antworten und lokale HTTP-Verbindungen. Ein Abgleich mit einem freigeschalteten Händler-Testkonto, die tatsächliche HTTPS-Zustellung und der Auszahlungsabgleich stehen aus. Die allgemeine Studio-Simulation behält ihren eigenen Ablauf für vollständige Erstattungen und SEPA-Rückgaben.

## Nachweise

Die Tests in `tests/test_mollie34.py` prüfen unter anderem Teilbeträge, zwei Zahlungen auf denselben Beleg, Überzahlung nach einer Aufhebung, parallele Webhooks, erneute Meldungen nach einem Neustart, Verwechslungen zwischen Standorten, falsche Beträge und unvollständige Antworten. Die Vergleichsprobe zeichnet für Erstattung und Rückbuchung je drei lokale GET-Aufrufe auf und vergleicht Methode, Pfad, Authentifizierungsart und fehlenden Anfragekörper mit der abgefangenen HTTPS-Teststrecke.

Öffentliche Herstellerdokumentation, geprüft am 27. Dezember 2026.

- [Klassische Webhooks](https://docs.mollie.com/reference/webhooks) und [Zahlungsstatus](https://docs.mollie.com/reference/get-payment)
- [Erstattungsliste](https://docs.mollie.com/reference/list-refunds) und [Erstattungsdetail](https://docs.mollie.com/reference/get-refund)
- [Rückbuchungsliste](https://docs.mollie.com/reference/list-payment-chargebacks) und [Rückbuchungsdetail](https://docs.mollie.com/reference/get-chargeback)
- [Seitennavigation mit Cursor](https://docs.mollie.com/reference/pagination)
