# Partner im Labor 3

**Im Spiel laufen die Gegenstellen lokal.** Die Verwaltung prüft Verträge, bucht Geld, verwaltet Mahnstufen und entscheidet über den Zutritt. Die Partnersimulation führt ihre eigenen Konten, Nachweise, Zahlungsstände und Wiederholungen in einer dritten Datenbank. Beide Programme sprechen per HTTP über die Loopback-Adresse des Rechners. Kein Test ruft eine externe Partner-API auf.

## Eine verlorene Bestätigung nachspielen

1. Einen frischen Spielstand in Nord öffnen. Die offene Tageskarte wählen. Bei „Zahlungsantwort“ die Einstellung „Bestätigt“ und bei „Webhook · Rückmeldung“ die Einstellung „Verloren“ wählen.
2. Die Tageskarte einmal per Karte bezahlen. In der Verwaltung bleiben Beleg und Versuch in Klärung. Ein zweiter Zahlungsversuch ist gesperrt. Der Partner hat die Zahlung bereits gespeichert.
3. Das Spiel schließen und denselben Stand wieder öffnen. „Webhooks abgleichen“ wählen. Die Verwaltung bekommt die technische Zahlungs-ID erneut, ruft den Partnerstatus ab und verbucht die Bestätigung.
4. Den Abgleich wiederholen. Die Zahlung erscheint genau einmal im Journal. Auf Sued umschalten und die Standorttrennung kontrollieren.

| Rückmeldung | Wirkung bei bestätigtem Erfolg oder Fehlschlag |
|---|---|
| Normal | Die Gegenstelle sendet eine ID. Die Verwaltung prüft den aktuellen Stand. |
| Doppelt | Zwei HTTP-Aufrufe melden dieselbe ID. Die Verwaltung gleicht einmal ab. In der Spielspur steht `duplicate=true`. |
| Verspätet | Der Versuch bleibt zunächst unklar. Solange diese Einstellung gilt, gleicht die Spieluhr beim nächsten Tageslauf offene Versuche ab. |
| Verloren | Die erste Zustellung entfällt. „Webhooks abgleichen“ stößt die Wiederzustellung an. |

Der Abgleich prüft alle offenen Versuche des aktiven Standorts. „Gebucht“ zählt übernommene abschließende Ergebnisse, darunter endgültige Ablehnungen. Nur eine erfolgreiche Zahlung mindert die Forderung. „Offen“ bezeichnet Versuche ohne abschließende Partnerantwort. Dazu gehören die separaten Testfälle „ausstehend“ und „unklar“. Das Team legt bei Bedarf den Ausgang über die Zahlungsfunktion fest. Erst die geprüfte Antwort ändert den Saldo. Bei Erstattung und Rücklastschrift wartet die Verwaltung immer auf den bestätigten Status.

## Die verwendeten Schnittstellen

Im gekoppelten Spiel nutzen `access` und `finance` die Managementadapter in `app/providers.py` und `app/providers_http.py`. Der eigenständige Partnerprozess in `app/providers_local.py` führt die Tests aus. `app/providers_wire.py` beschreibt die erlaubten Testdaten. Die Tabelle unterscheidet dokumentierte Operationen und lokale Modellentscheidungen.

| Vorgang | HTTP im Spiel | Umfang und Grenze |
|---|---|---|
| Zugang zählen | `POST /v1/passage` | Privater, lokaler Testdienst. Synthetische Messung über Sensor oder Video einschließlich Fehlalarm, verspätetem Empfang und Ausfall. Keine Anbieter-API. |
| Wellpass verknüpfen | `POST /api/v2/accounts` mit `x-api-key` | `CORPORATE_FITNESS`, neunstellige Test-TAN, erfundene Stammdaten und festes Musterdatum. Bei HTTP 201 prüft der Adapter die Zuordnung. Belegter Konflikt `membershipExists` erfordert einen zusätzlichen lokalen Identitätsabgleich. |
| Wellpass prüfen | `POST /api/v2/accounts/{accountId}/admissions` ohne Inhalt | HTTP 200 mit `firstAdmission` als Wahrheitswert. Der Dienst speichert Erstbesuch und verbrauchten Nachweis. Fehlender App-Check-in und abgelaufene Mitgliedschaft liefern HTTP 403 mit `errorCode`. Diese Umgebung verlangt einen App-Check-in. |
| Karte, PayPal oder SEPA anlegen | `POST /v2/payments`, `Authorization: Bearer test_…`, `Idempotency-Key` | EUR-Betrag als Dezimalzeichenfolge, Beschreibung, technische Referenz, Belegnummer und Test-URLs. Bei SEPA stehen synthetische Kunden- und Mandatskennungen für einen wiederkehrenden Einzug. Keine Bankdaten. |
| Klassischer Mollie-Webhook | `POST /payments/webhook`, `application/x-www-form-urlencoded` | Einziges Formularfeld `id=tr_…`. Eine zusätzliche lokale Zugangsprüfung beschränkt den Test auf die erwartete Kennung des passenden Standorts. Die HTTP-Bestätigung quittiert den Empfang. |
| Status ermitteln | `GET /v2/payments/{paymentId}` | Erst nach Testmodus-, Referenz-, Beleg-, Betrags-, Währungs- und Zahlartprüfung erhält das Management das Ergebnis. Die Meldung allein kann keine Zahlung bestätigen. |
| Vollständige Erstattung | `POST /v2/payments/{paymentId}/refunds` | Einmalige Testerstattung in voller Höhe. Der abschließende Zahlungsabruf prüft `amountRefunded`. |
| SEPA-Rücklastschrift | Teststeuerung, Webhook und Zahlungsabruf | Den Rückgabetag bestimmt die Test-Bank aus Standort, Startwert, Einzugsnummer und Quote. Der Abruf weist `amountChargedBack` aus. Die Verwaltung öffnet die Forderung und führt das Mahnwesen. |
| Epassi Sports / Hansefit | Lokales Protokoll `POST /v1/exchange` | Nachgebildet sind Kontoverknüpfung, App-Nachweis, Prüfung, Verbrauch und Monatsbericht. Die öffentlichen Partnerinformationen beschreiben QR-Check-ins und eine Integrationsmöglichkeit für personallosen Zutritt. Ein vollständiger technischer Vertrag für diesen deutschen Studioablauf lag nicht vor. |
| Monatsabgleich | Lokales Protokoll und CSV-Import der Verwaltung | Die Verwaltung liefert Besuchsmengen. Die Gegenstelle rechnet mit 500 Test-Cent pro Einheit und kann eine Fehlmenge einbauen. Das sind synthetische Vergleichswerte. |

Die absichtlich eingeschränkten Testprofile akzeptieren ausschließlich die in der Anwendung erzeugten Datensätze. Wellpass-Konto- und Mollie-Zahlungskennungen werden reproduzierbar aus technischen Testreferenzen abgeleitet. Falsche Zuordnung und Zeitüberschreitung sind gezielte Fehlersimulationen. Die öffentliche Wellpass-Erfolgsantwort enthält ausschließlich das Erstbesuchsmerkmal. Standort, Vertrag und Nachweis verknüpft der lokale Adapter.

## Konfiguration und Diagnose

- Die Spieloberfläche legt Zahlungsausgang, Zustellart, Rückgabequote, Fehlerszenarien der Partner, Besuchsmix und Monatsabweichung fest. Die Einstellungen gelten je Standort.
- Für Entwicklertests kapselt `providers.use(backend, site, callback, config)` eine Managementanfrage. `config["webhook"]` akzeptiert `normal`, `duplicate`, `late` oder `lost`. Innerhalb der Schreibtransaktion fragt `providers.replay_webhooks(db, ctx)` die offenen Versuche ab. Erforderlich sind die aktive Testumgebung und die Rolle `admin` oder `finance`.
- Die Spur `provider` enthält Anbieter, Aktion, geprüften Status, Dauer, Dublettenmerkmal und gekürzte Referenz. Bei gestörter Zustellung steht der Modus in `scenario`. `replay` beschreibt den einzelnen Abgleich. `webhook.replay` fasst geprüfte, übernommene und offene Versuche zusammen.
- Der lokale Steuerkanal `/v1/…` bereitet Testdaten vor, legt Ergebnisse fest, veranlasst Wiederzustellungen und überträgt Sicherungen. Diese Pfade sind Eigenentwicklungen. Das Programm wählt Ports und temporäre Zugangswerte beim Start. Der Browser erhält keine Schlüssel. Das Testnetz folgt keinen Weiterleitungen und kontaktiert keine eingereichten URLs. Die Testadressen unter `.invalid` sind Platzhalter.
- Für die echten Partner sind Freigaben, Verbindungsdaten, HTTPS, Zugriffsschutz, reale Konto- und Mandatsverwaltung, Abgleich offener Fälle und Abnahmetests separat umzusetzen. Das Spiel startet auch den eigenständigen Mollie-Testclient aus `app/finance_mollie.py` nie. Eine Umschaltung auf echte Zahlungen oder Türen ist im Labor ausgeschlossen.

## Speicherung, Neustart und Rückspiel

Jeder Spielstand besitzt neben Studio und Verwaltung die Datei `spiel-N.partner.sqlite3`. Der Dienst initialisiert eine neue Datei mit `application_id=1162231888`, `user_version=1` und Tabelle `journal`. Eine vorhandene fremde oder beschädigte Struktur wird abgewiesen. Labor 3 beginnt mit einem eigenen Bestand. Bereits bezahlte historische Musterbelege aus der Ersteinrichtung können für eine Rückbuchung einmalig im Testnetz angelegt werden.

Beim Offline-Import aus Version 2.0 liest `providers_state.migrate_legacy` ausschließlich die geprüfte Verwaltungskopie eines geschlossenen Teststands. Der Import übernimmt Zahlungszustände, Beträge, technische Zuordnungen und zu bezahlten Versuchen gespeicherte Gebühren. Offene Forderungen und unklare Versuche bleiben offen. Die ursprüngliche Partnerinstanz aus 2.0 hatte keinen dauerhaften Speicher. Deshalb kann der Import keine damals ausgebliebenen Bestätigungen oder unbekannten Zahlungsausgänge rekonstruieren. Offene Fälle in der Verwaltung prüfen und mit dem gewünschten Testausgang abschließen.

Die Übernahme rekonstruiert Wellpass-Zuordnungen und bestätigte Erstbesuche aus den gespeicherten Zutrittsereignissen. Alte QR-Tickets und App-Nachweise sind gesperrt. Auch beim Rückspiel einer aktuellen Sicherung entwertet das Labor die bisherigen Nachweise auf beiden Seiten. Für einen neuen Besuch erneut per App einchecken und einen neuen QR-Code ausstellen.

`Backend(path).snapshot()` liefert bei laufendem Dienst einen konsistenten Datenbankstand bis 128 MiB. Das Labor sichert alle drei Dateien zusammen. Für das Rückspiel die Prozesse beenden und die gemeinsame Sicherung verwenden. Verschiedene Stände zu mischen kann dazu führen, dass der Partner eine Zahlung bereits bestätigt oder einen Nachweis bereits verbraucht hat. `Backend()` ohne Pfad dient flüchtigen Proben und hat keine Dateisicherung.

Die Gegenstelle speichert das Ergebnis vor dem Rückruf. Ein Abbruch der Verwaltung rollt den Partnerstand daher nicht zurück. Ein vorhandener offener Versuch kann erneut abgeglichen werden. Fehlt im Management selbst der Versuch, erzeugt der Abgleich keine Buchung. Im Spiel werden Auftragskennungen über Neustarts behalten. Mollie dokumentiert für die echte API ein einstündiges Zeitfenster für den Idempotenz-Cache. Test-Wiederzustellung und Tageslauf modellieren keine vollständige externe Zustellwarteschlange. Weitere Grenzen sind Teilrückerstattungen, der echte Checkout, RFID-Schreibvorgänge und partnerseitige Vertragsänderungen.

## Prüfung und Primärquellen

Die 26 Fachprüfungen in `tests.test_providers` und `tests.test_partner3` bestanden mit dem mitgelieferten Linux-Interpreter. Die 13 neuen Prüfungen umfassen unter anderem direkte HTTP-Aufrufe, getrennte Standorte, doppelte Zustellung, abweichenden GET-Status, Neustart, Rückspiel, Migration mit offenem Versuch, QR-Sperre, Rollen und die Ablehnung fremder Datenbanken. Native Windows-Ausführung und Partnerabnahmen stehen aus.

```sh
sh linux-python.sh -B -m unittest -v tests.test_providers tests.test_partner3
```

```bat
runtime\python.exe -B -m unittest -v tests.test_providers tests.test_partner3
```

Öffentliche Referenzen für die implementierten Ausschnitte, geprüft am 27. Dezember 2026.

- EGYM [Wellpass-Ablauf](https://developer.egym.com/wellpass/admission/get-started), [Kontoverknüpfung](https://developer.egym.com/mms-api-v2/apis/mms-v2/member-account/publishaccount), [Zutrittsprüfung](https://developer.egym.com/mms-api-v2/apis/mms-v2/gym-visit/checkadmission), [Fehlercodes](https://developer.egym.com/mms-api-v2/errors) und [Authentifizierung](https://developer.egym.com/mms-api-v2/authentication).
- Mollie [Zahlung anlegen](https://docs.mollie.com/reference/create-payment), [Status abrufen](https://docs.mollie.com/reference/get-payment), [Webhooks](https://docs.mollie.com/reference/webhooks), [Idempotenz](https://docs.mollie.com/reference/api-idempotency) und [Erstattung](https://docs.mollie.com/reference/create-refund).
- Epassi [Partnerportal](https://epassi.de/partner/portal/), [Partnerbedingungen, Abschnitte 2.4 und 9.3](https://epassi.de/partner/avb/) und [Umstellung von Hansefit](https://epassi.de/faq-rebranding-kunden/).
