# Historischer Stand des Testnetzes 2.0

Für Version 3 gelten [Partner im Labor](partner3.md) und [Drei Anwendungen](labor3.md). Die folgende Beschreibung dokumentiert den Vorgänger.

**Ein Spielstand braucht keine Konten bei Zahlungsdiensten oder Firmenfitness-Anbietern.** Der Simulator startet auf demselben Rechner einen eigenen Prozess für Karte, PayPal, SEPA, Epassi (Hansefit im Testmodell) und Wellpass. Seine Antworten lösen dieselben Geschäftsregeln aus wie Eingaben im gekoppelten Verwaltungsfenster. Der separate Verwaltungsstarter und die isolierten Katalogfälle bleiben beim internen Testmodell.

## Ablauf zum Nachspielen

1. Einen frischen Spielstand starten. In den Einstellungen für Epassi eine abgelehnte Antwort und für Wellpass den Normalfall wählen. Die automatische Verknüpfung und den App-Check-in einschalten. Für die Tarifprobe 12 Uhr einstellen.
2. Je eine Person mit Epassi und Wellpass zum Eingang schicken. In der Verwaltung die unterschiedlichen Leserentscheidungen prüfen. Beim abgelehnten Besuch wird kein privates Kartenrecht verbraucht.
3. Für Zahlungen „unklar“ wählen und die offene Tageskarte mit Karte oder PayPal bezahlen. In der Verwaltung bleibt der Versuch in Klärung. Ein zweiter Versuch ist gesperrt. Unter Zahlungen den ersten Versuch bestätigen. Erst jetzt ist der Ausgleich im Journal sichtbar.
4. Den Spielmodus mit SEPA-Musterfall starten. Am Folgetag die Rücklastschrift, die offene Forderung und bei Standardfristen den Erinnerungsentwurf prüfen. Die Freigabe des Entwurfs bleibt beim Team. Ein neuer Versuch oder eine Erstattung erfordert den passenden Status.
5. Über einen Monatswechsel spielen und die Partnerberichte vergleichen. Bei eingeschalteter Abweichung fehlt je Netz mit bestätigten Besuchen eine Einheit. Die Differenz bleibt als Partnerfall offen. Es entsteht keine private Mahnung.

## Wer entscheidet worüber?

| Schritt | Aufgabe der Verwaltung | Aufgabe des Testnetzes |
|---|---|---|
| Verknüpfen und Check-in | Prüft Standort, Rolle, Vertrag, Testbestätigung und Gültigkeit. Erzeugt den lokalen Besuchsnachweis. | Bestätigt die Verknüpfung und merkt sich den aktuellen Nachweis je Netz, Standort, Mitglied und Vertrag. |
| Leser | Prüft Einmalcode, Zeit, Wiederholung, Berechtigung und Partnerantwort. Speichert die Entscheidung und bei Bedarf einen Prüffall. | Liefert Freigabe, fehlenden Check-in, Ablehnung, falsche Zuordnung oder Störsignal. Ein verbrauchter Nachweis bleibt im eigenen Journal gesperrt. |
| Karte oder PayPal | Prüft Berechtigung und Saldo. Reserviert den Versuch und verbucht nur bestätigte Zahlungen. | Prüft Statusübergang und Transaktionsdaten. Bestätigt die eingestellte Testantwort. Eine manuelle Klärung kann einen offenen Versuch abschließen. |
| SEPA | Prüft Mandat, Vorabinformation und Fälligkeit. Führt den Beitragslauf aus. | Bestätigt den Einzug und entscheidet mit Startwert, Standort, Einzugsnummer und Quote, ob nach ein bis drei Spieltagen eine Rückgabe folgt. Der aktivierte Musterfall erzwingt die erste Rückgabe nach einem Spieltag. |
| Rückgabe oder Erstattung | Verknüpft die Nachricht mit der ursprünglichen Zahlung. Korrigiert das Journal und berechnet offene Beträge sowie mögliche Mahnstufen. | Prüft die vorangegangene Bestätigung und liefert die modellierte Rückmeldung. |
| Monatsende | Zählt geöffnete Testtüren und als genutzt geklärte Besuche. Importiert die beiden Berichte über den normalen CSV-Weg. | Erzeugt aus den übermittelten Mengen synthetische Gutschriften zu 500 Cent pro Einheit und optional eine Fehlmenge. |

Die Beträge und Fristen sind Übungswerte. Die Monatsberichte beruhen auf den lokalen Besuchsmengen. Sie bilden keinen unabhängigen externen Kontoauszug ab. Der Zahlungsdienst erhält Testvorgaben für die Antwort. Zeitüberschreitungen und Formatfehler werden als Testfälle nachgebildet. Die geplanten Rückgaben werden durch die Spieluhr zugestellt. Ein eigener Webhook ist dafür nicht nötig.

## Prozess und Übergabepunkt

Die Verwaltung ruft Funktionen in `app/providers.py` auf. `providers.use(backend, site, callback, config)` grenzt die Auswahl pro Serveranfrage und Standort ein. Der Adapter stellt ein versioniertes Nachrichtenformat für die Gegenstelle `app/providers_local.py` bereit. Ein laufender Spielstand verwendet hierfür einen eigenen Prozess mit dynamischem Port auf `127.0.0.1`. Das Programm verwendet den mitgelieferten Interpreter. Die Zahlungs- und Partnergegenstelle liest keine Studio-Datenbank. Das Ende der Steuerpipe beendet auch den Kindprozess.

Der interne Kanal akzeptiert nur `POST /v1/exchange` mit einem bei jedem Start neuen Schlüssel. Die Übergabe erfolgt über eine private Pipe. Der Schlüssel gehört weder in die URL noch in den Verlauf. Nachrichten dürfen höchstens 4.096 Byte groß sein. Der Client folgt keinen Weiterleitungen und fragt keinen frei eingebbaren Zielhost an. Die Schnittstelle dient dem internen Datenaustausch. Für eigene Prüfanwendungen bleibt der [lokale Testkanal](simulator-api.md) vorgesehen.

Jede Nachricht enthält Protokollversion, Standort, Vorgangsart, Anbieter, Nachrichtenkennung und die zulässigen Fachwerte. Die Antwort muss zur gesamten Anfrage passen. Für Zahlungsantworten werden zusätzlich Buchungsreferenz, Belegnummer, Betrag, Gebühr, Währung und Teststatus geprüft. Eine identische Wiederholung liefert dieselbe Antwort. Abweichende Inhalte unter derselben Kennung führen zu einem Konflikt.

Die Gegenstelle verwaltet je bis zu 8.192 Antworten, Zahlungszustände und Check-ins im Arbeitsspeicher. Bei einem Neustart oder nach Verdrängung eines Eintrags dient der belegte Stand der Verwaltung wieder als Ausgangspunkt. Dauerhafte Meldungen, Sperren, Einmalcodes, Belege und geplante Rückgaben verbleiben im Spielstand. Die zwei Prozesse bilden keine verteilte Transaktion. Bei einer abgebrochenen lokalen Buchung kann die Gegenstelle bereits eine Antwort gespeichert haben.

## Fehler und Protokoll

Die Spielspur enthält Ereignisse vom Typ `provider` mit dem Anbieter, der Aktion, dem geprüften Status, der Dauer in Millisekunden, einer gekürzten Referenz und einem Merkmal für wiederholte Antworten. Die Rückgabeplanung ergänzt die Wartezeit in Spieltagen. Rohdaten, Test-TAN, QR-Inhalt und Schlüssel fehlen. Der übrige Spielverlauf kann lokale Testnummern und Centbeträge enthalten. Für die technische Fehlersuche nach dem Zurückrollen einer Buchung dient die [Diagnose](diagnose.md) mit Support-ID.

| Ereignis | Bedeutung und nächster Schritt |
|---|---|
| `link`, `checkin`, `admission` | Zuordnung, Nachweis und Leserentscheidung vergleichen. `stale` kennzeichnet einen bereits eingelösten oder ersetzten Nachweis. In der Verwaltung klären. |
| `start`, `finish` | Zahlungsversuch und Ergebnis prüfen. `pending` und `unknown` sperren weitere Versuche für den Beleg. |
| `return_plan` | `cleared` bedeutet keine geplante Rückgabe. Bei `scheduled` bestimmt die Verzögerung den Rückgabetag. Eine ausstehende Entscheidung wird erneut angefragt. |
| `return`, `refund` | Rücklastschrift oder Erstattung. Ohne Bestätigung bleibt die bisherige Buchung erhalten. |
| `statement` | Partnerbericht. Bei `difference` die fehlende Einheit im Bericht prüfen. Vorhandene Monatsberichte werden übersprungen. |
| `offline` oder `PROVIDER_UNAVAILABLE` | Der lokale Dienst ist nicht erreichbar. Offene Vorgänge prüfen und den Simulator neu starten. |
| `mismatch` oder `PROVIDER_MISMATCH` | Antwort oder Bezug ist ungültig. Zahlungsversuch und Beleg vergleichen. Es erfolgt keine automatische Erfolgsbuchung. |

## Grenzen des Betriebs

Ein ausgefallener Prozess löst keine Umschaltung auf einen anderen Anbieter aus. Eine ungeklärte Partnerantwort öffnet die virtuelle Tür nicht. Ein privates, bereits bezahltes Kartenrecht kann weiterhin lokal geprüft werden. Der eigenständig aufrufbare Mollie-Testclient gehört nicht zum Spielbetrieb.

Für einen Produktivanschluss fehlen je Anbieter die freigegebenen Protokolle, Konten und Zustellwege, die Prüfung der Gegenstelle, ein dauerhafter Nachrichtenversand mit Abgleich nach Abbrüchen und die fachliche Abnahme. Eine URL-Änderung genügt dafür nicht. Die interne Schnittstelle ist ein eigenes Testformat. Der Simulator bietet keinen Schalter für echte Buchungen, Türen oder Partneranfragen.

Die Prozessprüfungen laufen aus dem Projektordner mit `sh linux-python.sh -B -m unittest tests.test_providers -v` oder `runtime\python.exe -B -m unittest tests.test_providers -v`. Sie verwenden ausschließlich Wegwerfdaten.
