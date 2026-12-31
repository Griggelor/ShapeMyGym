# Beiträge und Zahlungsverkehr

Diese Fassung führt ein lokales Nebenbuch für private Verträge. Die Standardstarter arbeiten mit simulierten Zahlungen. Das [direkte Partnerprofil](partnerprofile33.md) kann nach Konfiguration einen [Mollie-Testauftrag](mollie33.md) per HTTPS anlegen. Der getrennte Mollie-Testclient arbeitet nur nach bewusstem Aufruf mit einem Testschlüssel. Keine echten Kontodaten oder Mitgliedsdaten eingeben.

## In fünf Minuten ausprobieren

1. Im Demobestand als Leitung oder Finanzen für Nord anmelden. Unter „Belege“ stehen eine offene Tageskarte über 9,90 € und eine zurückgegebene Flex-Lastschrift über 44,90 €.
2. Beim Tageskartenbeleg „Bezahlen“ öffnen und PayPal oder Kreditkarte auswählen. Die Bestätigung bucht im Testjournal. Für das Mitglied mit dem ersten Konto funktioniert die Zahlung ebenfalls über das eigene Portal.
3. Am Flex-Beleg 20,00 € als Teilzahlung erfassen. Es bleiben 24,90 € offen. „Beitragslauf“ starten, unter „Mahnwesen“ die Erinnerung ansehen. In den Beleg wechseln und Widerspruch setzen. Der Entwurf wird storniert.
4. Den Widerspruch aufheben und den Rest bezahlen. Die Forderung ist ausgeglichen. Der Finanzbereich führt keine pauschalen Zugangssperren bei offenen Folgebeiträgen aus. Für den ersten Zutritt prüft die Software gesondert die Bezahlung des Erstbelegs.
5. „CSV-Export“ lädt das Buchungsjournal des aktiven Standorts mit Beleg-, Vertrags- und Zahlungshinweisen. Geldwerte sind ganzzahlige Cent. Zahlungsdienst und PayPal werden unterschieden. Beiträge und Erstattungen zählen positiv, Zahlungen und Gutschriften negativ. Die Schlusszeile summiert den Saldo und separat die erfassten Gebühren.

### SEPA mit Soforttest

In den **Regeln** der Leitung den Vorlauf im Test auf 0 setzen. Damit wird ausschließlich für den Versuch eine fällige Vorankündigung am selben Tag simuliert. Für ein neues, heute startendes Abo unter „Lastschrift“ ein Testmandat erteilen und den Beitragslauf starten. Im Testpostfach erscheinen Vorinformation und Einzug, unter „Zahlungen“ der bestätigte Testbetrag. Für das historische Flex-Beispiel blockiert die bisherige Rückgabe einen automatischen Neuversuch. Nach der erneuten Mandatserteilung deshalb „SEPA ankündigen“ im Beleg gezielt auswählen. Nach dem Test die Ausgangseinstellung wiederherstellen.

Unter „Zahlungen“ lässt sich eine bestätigte Lastschrift zurückgeben. Weitere automatische Versuche für diese Forderung bleiben ausgesetzt. Für eine simulierte Störung beim Bezahlen einen Versuch offen lassen, anschließend „Unklar“ wählen. Bis zur Klärung bleibt die Forderung für weitere Versuche und den Mahnlauf gesperrt. Die Schaltflächen „Bestätigt“ und „Fehler“ spielen verschiedene Anbieterantworten nach.

## Automatischer Tageslauf

Die Leitung aktiviert unter **Finanzen → Regeln → Tageslauf** die Automatik für den ausgewählten Standort. Die Voreinstellung ist „Manuell“. Für den zweiten Standort die Auswahl getrennt vornehmen. Ein eingeschalteter Testlauf prüft Folgeraten, simuliert Vorabinformationen und fällige Einzüge und erstellt Mahnentwürfe. Er arbeitet ausschließlich in der lokalen Datenbank. Freigaben für Mahnungen bleiben beim Team.

Das Studio prüft beim Start und anschließend alle 60 Sekunden, welche Standorte fällig sind. Dazu darf der Browser geschlossen bleiben. Auch ein Aufruf der Verwaltung mit Finanzrechten kann die Tagesprüfung auslösen. Beide Wege verwenden denselben gespeicherten Stand pro Berliner Kalendertag. Pro Standort gibt es höchstens einen erfolgreichen automatischen Lauf am Tag, auch bei Neustart oder parallelen Zugriffen. **Beitragslauf** lässt sich jederzeit manuell auslösen. Ein bereits für heute durchgeführter manueller Lauf bei gespeicherten Regeln zählt für die Tagesprüfung mit.

Bei einem Fehler werden die Änderungen dieses Standorts zurückgenommen. Die Konsole zeigt den betroffenen Standort und die Fehlerart. Die nächste Prüfung versucht den Lauf erneut. Die anderen Standorte bleiben davon unabhängig. Erfolgreiche automatische Läufe erscheinen als `finance.daily` im Verlauf. Das Hintergrundprogramm verwendet dort den Namen „Tageslauf“.

Mit Strg+C im Studio-Fenster endet die Hintergrundprüfung. Bei ausgeschaltetem Rechner oder beendetem Studio findet kein Lauf statt. Beim nächsten Start prüft die Software den aktuellen Tag einschließlich noch fehlender Folgeraten. Sie spielt keine Kette versäumter Mahnstufen ab. Nach einer Wiederherstellung muss die Leitung die Automatik nach Prüfung erneut aktivieren. Für den Echtbetrieb wäre ein unabhängig überwachter Dienst mit belastbarem Zahlungsabgleich erforderlich.

## Regelwerk

- Pro Vertrag und Stichtag entsteht höchstens ein Beleg. Monatliche Fälligkeit am ursprünglichen Starttag, bei fehlendem Kalendertag am Monatsende. Der Beginn 31. Januar führt im Schaltjahr zum 29. Februar und dann zum 31. März. Die Startgebühr steht ausschließlich auf dem Erstbeleg.
- Der Lauf plant bis einschließlich des eingestellten Vorlaufs. Er berücksichtigt die zum Stichtag gespeicherte Vertragslaufzeit und Pause. Die Vorschau zeigt noch nicht erstellte Raten bis 95 Tage voraus. Entstehende Teilmonate werden im Prototyp nicht anteilig verrechnet. Bereits gebuchte Beiträge in betroffenen Zeiträumen können zur manuellen Prüfung vorgelegt werden.
- Ein Testmandat gilt für einen Vertrag. Ein Widerruf entwertet anstehende Vorankündigungen. Für den Einzug müssen Betrag, aktives Mandat und geplanter Termin stimmen. Eine nachträglich erteilte Autorisierung verschiebt gegebenenfalls den Einzug gegenüber dem Beitragsdatum.
- Standard im Test sind 14 Tage Vorlauf und Erinnerungsstufen nach 1, 7 und 14 Tagen. Der Lauf erzeugt höchstens den nächsten Entwurf. Die Freigabe ins lokale Testpostfach prüft Fälligkeit, offenen Betrag, Belegversion, laufende Versuche und Widerspruch erneut. Für denselben Beleg höchstens eine Mahnstufe pro Kalendertag. Keine tatsächliche E-Mail, keine Mahngebühren und keine Inkassoübergabe.
- Eine Gutschrift hebt die gesamte Forderung auf. Bei einer bereits bezahlten Rechnung bleibt ein Guthaben zur manuellen Erstattungsprüfung. Eine Erstattung gibt genau eine abgeschlossene Zahlung vollständig zurück. Ohne Gutschrift verbleibt die Forderung zur Klärung. Gebühren sind optionale Testwerte je Zahlung. Rückerstattete Gebühren und Teilrückgaben derselben Anbietertransaktion sind noch nicht modelliert.
- Der Belegbetrag einer Firma oder eines Fitnessnetzwerks erzeugt keine private Mahnung. Partnerberichte laufen separat.
- Das Journal unterstützt eine technische Kontrollrechnung, keinen vollständigen steuerlichen Abschluss. Für einen Produktivstart fehlen unter anderem Mandatsnachweis mit tatsächlicher Autorisierung, Zahlungssynchronisation mit externen Auszügen und Auszahlungen, verbindliche Beleg- und Kontenzuordnung sowie die fachliche Freigabe der Texte und Fristen.

## Technische Tests

Im entpackten Windows-Projektordner mit dem mitgelieferten Interpreter ausführen. In einer Entwicklungsumgebung kann stattdessen Python 3.12 verwendet werden. Für die automatischen Tests sind weder Internet noch ein API-Schlüssel erforderlich.

```console
runtime\python.exe -B -m unittest discover -s tests -p test_finance.py -v
runtime\python.exe -B -m unittest discover -s tests -p test_scheduler.py -v
```

Die Tests decken unter anderem den Sonderfall 34,90 € Folgeeinzug mit Rückgabe und 20 € Teilzahlung ab. Dann bleiben 14,90 € offen. Bei fünf gleichzeitigen Versuchen auf die Tageskarte entsteht eine bestätigte Zahlung. Mehrfach gemeldete Bestätigungen, Rückgaben und Erstattungen ändern den Saldo jeweils nur einmal. Die Tests des Tageslaufs prüfen zusätzlich die Ausführung ohne Browser, den Neustart am selben Tag, manuelle Läufe, parallele Prüfungen und den getrennten Wiederanlauf nach einem Standortfehler.

## Optionaler Mollie-Testclient

Der Testclient in `app/finance_mollie.py` ist vom Studiojournal getrennt. Er wird von der Oberfläche nie aufgerufen. Die HTTP-Anfragen richten sich bei ausdrücklichem Start an die Mollie-API. Mit einem freigeschalteten Profil die Variable `SHAPEMYGYM_MOLLIE_TEST_KEY` ausschließlich in einer privaten lokalen Sitzung setzen. Zugangsdaten nicht in Dateien, Git, Logs oder Chat übernehmen. Der Client akzeptiert nur einen Schlüssel mit Präfix `test_`. Jede Referenz ist pro Testauftrag eindeutig und muss mit `TEST-` beginnen. Wiederholungen nach unklarer Antwort erst im Testprofil prüfen.

Beispiel mit fiktiven Kennungen. Für die Weiterleitung eine eigene, zulässige HTTPS-Adresse konfigurieren, keine echten Mitgliederangaben verwenden. Die zurückgegebenen Testkennungen anstelle der Beispielwerte einsetzen. Je Profil verfügbare Zahlarten und Berechtigungen prüfen.

```console
runtime\python.exe -m app.finance_mollie customer --ref TEST-K01
runtime\python.exe -m app.finance_mollie payment --ref TEST-P01 --method paybybank --customer cst_ID --cents 100 --redirect https://studio.example/test
runtime\python.exe -m app.finance_mollie verify --ref TEST-P01 --payment tr_ID --cents 100
runtime\python.exe -m app.finance_mollie mandates --customer cst_ID
runtime\python.exe -m app.finance_mollie payment --ref TEST-P02 --method sepa --customer cst_ID --mandate mdt_ID --cents 3490
runtime\python.exe -m app.finance_mollie verify --ref TEST-P02 --payment tr_ID2 --cents 3490
```

- Einen Test-Checkout bei Mollie abschließen. Für einen direkten Einzelkauf anstelle von `paybybank` die Methode `paypal` oder `creditcard` wählen und `--customer` weglassen.
- Die erste Zahlung mit einer hierfür geeigneten Zahlart und Kunden-ID dient der simulierten Mandatserteilung. Nur ein gültiges Mandat mit Methode `directdebit` erlaubt den SEPA-Folgeauftrag. Bei einem wiederkehrenden Testauftrag kann Mollie einen Link `changePaymentState` liefern.
- Der Befehl `verify` ruft einen Testdatensatz neu ab und prüft Zahlungskennung, Modus, Währung, Betrag und Referenz. Den ausgegebenen Zahlungsstatus und etwaige Rückgaben getrennt auswerten. Kein Rücksprung vom Checkout bucht einen Betrag.
- Die mitgelieferten Tests prüfen die Adapterlogik gegen künstliche Antworten. Ohne bestätigten Testschlüssel ist keine Aussage über die freigeschalteten Zahlarten dieses Studios möglich. Noch ausstehend sind ein echter Testkontolauf, die dauerhafte externe Auftragszuordnung, Webhook-Empfang mit Statusabgleich und die betriebliche Freigabe.

**Anbieterreferenzen**

- [Testmodus](https://docs.mollie.com/reference/testing)
- [Zahlung anlegen](https://docs.mollie.com/reference/create-payment)
- [Folgezahlungen und Mandate](https://docs.mollie.com/docs/recurring-payments)
- [Zahlungsstatus abfragen](https://docs.mollie.com/reference/get-payment)
- [Doppelte Anfragen](https://docs.mollie.com/reference/api-idempotency)
