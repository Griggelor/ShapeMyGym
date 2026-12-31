# Vom Testeinzug zum Mahnentwurf

Die Spieluhr stößt den Beitragslauf der Verwaltung beim Start und an jedem folgenden Tageswechsel an. Der getrennte Zahlungsdienst bestätigt Testzahlungen und bestimmt den Zeitpunkt von Rückgaben. Die Verwaltung führt die Belege, prüft die Mandate und entscheidet nach ihren Finanzregeln, wann der nächste Entwurf fällig ist. Alle Beträge bleiben Testwerte. Es gibt keine Übermittlung an eine Bank oder an Mitglieder.

## Eine Rücklastschrift in zwei Spieltagen

1. Einen freien Spielstand in Nord öffnen. Unter **Spielmodus → Spielregeln** den **SEPA-Musterfall** aktiv lassen. Wer nur den Finanzlauf sehen möchte, setzt die Ankünfte auf 0. Die Standardregeln unter **Verwaltung → Finanzen → Regeln** unverändert lassen.
2. **+ 1 Tag** wählen und den Sprung bestätigen. Dabei verarbeitet die Spieluhr sowohl den ersten Einzug als auch die Rückmeldung am Folgetag. Danach steht die Uhr. Für eine Zwischenkontrolle zuerst nur **+ 1 Stunde** wählen.
3. Im Feld **Musterfall SEPA** die Belegnummer ablesen. **Im Protokoll** zeigt die zugehörigen Ereignisse. Die übrigen Mahnentwürfe stammen gegebenenfalls aus älteren Belegen im Demobestand.
4. Über **Verwaltung öffnen** in die gekoppelte Verwaltung wechseln. Unter **Finanzen → Zahlungen** steht am passenden Beleg eine zurückgegebene Lastschrift. Im Finanzbereich wird zum Beispiel Beleg #11 als RE-00011 dargestellt. Die tatsächliche Nummer hängt vom Spielstand ab.
5. Unter **Finanzen → Mahnwesen** die Erinnerung zu diesem Beleg **Ansehen** und über **Beleg öffnen** den Saldo prüfen. Wer die nächste Mahnstufe testen will, gibt ausschließlich die Erinnerung dieses Falls mit **Ins Testpostfach** frei. Eine Freigabe ist nur mit Leitungs- oder Finanzrechten möglich.
6. Im Spiel **+ 7 Tage** wählen und die Verwaltungsansicht neu laden. Die erste Mahnung liegt zur Freigabe vor. Nach deren Freigabe und einem weiteren Siebentagessprung erscheint die letzte Mahnung. Ohne Freigabe bleibt der bisherige Entwurf stehen.

| Zeitpunkt mit Werkseinstellungen | Ergebnis für den Musterbeleg |
|---|---|
| 14 Tage vor Spielbeginn | Prüfaufbau mit fiktivem Mitglied „Musterfall SEPA“, Vertrag ab Spieltag 1, Testmandat und Vorinformation. Die gespeicherten Regeln bleiben unverändert. |
| Spieltag 1 | Der Flex-Erstbeleg über 44,90 € wird eingezogen. Saldo 0,00 €. |
| Spieltag 2 | Der Testdienst meldet die Rückgabe. Die Verwaltung bucht 44,90 € zurück und bereitet die Erinnerung vor. |
| Frühestens Spieltag 8 und 15 | Die Mahnungen folgen ab 7 und 14 Tagen nach Fälligkeit. Jede Stufe setzt die Freigabe der vorherigen an einem früheren Kalendertag voraus. |
| Bei vollständiger Zahlung | Saldo 0,00 €. Noch offene Entwürfe werden storniert. Ein beim nächsten Spieltageslauf erkannter Ausgleich erscheint im Ablaufprotokoll. |

**Ausgleich prüfen.** Beim offenen Musterbeleg **Bezahlen** wählen und im Normalbetrieb eine Kreditkarten-Testzahlung über 20,00 € bestätigen. Nach dem nächsten Tageslauf lautet der verbleibende Betrag 24,90 €. Mit einer PayPal-Testzahlung über den Rest ausgleichen. Über **CSV-Export** lassen sich die Buchungen des Belegs kontrollieren. Die Folge in Cent ist +4490, −4490, +4490, −2000 und −2490. Die Summe ist null. Bei einem Widerspruch, einer laufenden Prüfung oder einem unklaren Zahlungsversuch hält die Verwaltung das Mahnverfahren für den betroffenen Beleg an.

**Zugangsprobe.** Der Musterfall betrifft den Erstbeleg. Nach der Rückgabe fehlt die Erstzahlung für die QR-Ausgabe. Nach dem Ausgleich kann die Ausgabe wieder gelingen. Eine offene Folgerate führt im aktuellen Regelwerk zu keiner pauschalen Zugangssperre.

## Einen normalen Abrechnungsmonat durchspielen

Den Musterfall in einem frischen Spielstand vor dem ersten Start deaktivieren. Die Gewichte für selbst zahlende Abos erhöhen. Eine Rückgabequote von 100 % macht Rückgaben sichtbar, 0 % lässt normale Einzüge bestehen. Mehrere Wochen vorspulen und unter **Finanzen → Lastschrift** die Vorschau sowie unter **Mahnwesen** die Vorinformationen kontrollieren. Die erste monatliche Rate folgt jeweils dem Vertragsbeginn. Bei einem Abschluss am 31. Januar 2028 liegt sie auf dem 29. Februar.

- Die Spielwelt bezahlt neue private Verträge zunächst über die gewählte Testzahlart. Für automatisch erzeugte, erfolgreich bezahlte Abos mit laufendem Beitrag richtet sie einmalig ein Testmandat ein. Das gilt auch für den Young-Tarif. Widerrufene Mandate bleiben widerrufen. Tages-, Wochen- und 10er-Karten erhalten kein solches Folgemandat. Firmenfitness wird separat abgerechnet.
- Die Spieluhr verwendet den regulären **Beitragslauf** der Verwaltung. Der Schalter für die tägliche Automatik der eigenständigen Verwaltung braucht dafür keine Änderung. Weitere manuelle Beitragsläufe bleiben möglich.
- Über die Rückgabe regulärer bestätigter SEPA-Einzüge entscheidet der lokale Testdienst anhand von Standort, Startwert, laufender Einzugsnummer und Quote. Die Quote ist eine Wahrscheinlichkeit pro Vorgang. Eine kleine Stichprobe kann davon abweichen. Bei einer Rückgabe vergehen ein bis drei Spieltage. Spätere Änderungen der Quote wirken auf neue Entscheidungen.
- Der einmalige Musterfall erzwingt die erste Rückgabe am Folgetag auch bei 0 %. Ausschalten löscht bereits angelegte Verträge und vorgemerkte Vorgänge nicht. Spätere Monatsraten des Mustervertrags unterliegen der normalen Quote. Bei archiviertem Flex-Tarif kann der Musterfall auf einen aktiven Monatstarif ausweichen. Preis, Vorlauf und Erinnerungsfristen folgen den aktuellen Testregeln.
- Bei unklarem Zahlungsstatus den Vorgang in **Finanzen → Zahlungen** abgleichen. Nur ein bestätigter Einzug kommt für eine Rückgabe infrage. Nach einer Rückgabe bleibt der automatische Wiederholungseinzug desselben Belegs ausgesetzt.

## Wenn ein Gast auf Testpost reagiert

Die Verwaltung erstellt den Mahnentwurf und prüft die Freigabe. Ohne Freigabe gibt es keine Antwort. Bei aktiven sozialen Effekten kann die Simulation auf ein freigegebenes Schreiben zu einem generierten Vertrag mit Vollzahlung, Teilzahlung, Widerspruch oder Schweigen reagieren. Der nächste Tageslauf berücksichtigt bisher ungelesene Testpost. Nur die Verwaltung ändert nach ihren Regeln Zahlungen und Forderungen. Im Ablaufprotokoll erscheint `mail.reaction`. Für unveränderte Fristentests die sozialen Effekte ausgeschaltet lassen.

## Die Spur im Ablaufprotokoll lesen

Die Suche nach der Belegnummer verbindet die Spielereignisse mit den Finanzdaten. `pilot=1` markiert den Musterbeleg. `attempt_id` verbindet die ursprüngliche Zahlung mit der Rückgabe. Die Nummer der Nachricht steht in `message_id`. Beträge unter `amount` sind Cent. Die Einträge zeigen, wann der Spieltageslauf einen Vorgang erkannt hat. Der Originalzeitpunkt des Vorgangs steht im Journal der Verwaltung. Das Finanzjournal bewahrt die fachlichen Buchungen auch dann, wenn ältere Einträge im begrenzten Spielprotokoll entfallen.

| Eintrag | Bedeutung und Vorgehen |
|---|---|
| `billing.pilot`, `billing.mandate`, `billing.notice` | Vertrag des Musterfalls, Testmandat und SEPA-Vorinformation. |
| `billing.debit`, `billing.scheduled`, `billing.return` | Bestätigter Einzug, geplante Rückgabe mit Spieltag und schließlich Gegenbuchung. |
| `billing.draft` | Neuer Entwurf. Stufe 1 ist die Erinnerung, Stufen 2 und 3 sind erste und letzte Mahnung. |
| `billing.settled` | Die Verwaltung hat den zurückgegebenen Beleg vollständig ausgeglichen. Der angegebene Betrag ist die letzte Zahlung. |
| `billing.run` | Bilanz des Spieltageslaufs. Auch zwischenzeitlich bestätigte SEPA-Versuche können hier als Einzug erscheinen. |
| `billing.skipped` mit `PLAN_RETRY`, `RETURN_RETRY` oder `RUN_RETRY` | Ausstehende Entscheidung, Rückmeldung oder blockierter Beitragslauf. Für jeden offenen Auftrag erfolgt am nächsten Spieltag ein neuer Versuch. Bei einer verspäteten Entscheidung gilt weiterhin der ursprüngliche Termin. |
| `ALREADY_CLOSED` | Der Vorgang wurde bereits anderweitig abgeschlossen. Es folgt keine zweite Rückgabe. |
| `NO_TARIFF`, `PILOT_BLOCKED`, `MANDATE_BLOCKED` | Aktive kostenpflichtige Tarife, Vertragszustand und bestehende Mandate prüfen. |

Der Ablaufexport enthält betriebliche Testreferenzen und Beträge. Für eine technische Fehlermeldung die separate Diagnose der Verwaltung verwenden. Im Testbetrieb keine echten Mitglieds- oder Bankdaten hinterlegen.

## Prüfprotokoll

Die zehn Tests in `tests/test_sim_billing.py` verwenden neue temporäre Datenbanken. Sie prüfen beide Standorte, Neustart, wiederholte Tagesläufe, Eingabe- und Rollenfehler, Schaltjahr, widerrufene Mandate, Teilzahlung, Widerspruch und die drei Freigabestufen. Zusätzlich geprüft wurden die Rücknahme einer gescheiterten Buchung, eine verzögerte Entscheidung mit unveränderten Parametern sowie eine zunächst unklare Zahlung mit späterer Bestätigung über den separaten Prozess.

Eine weitere Probe lief unter Linux über die lokale Anwendung mit dem separaten Testdienst. Der Zeitraum umfasste pro Standort fünf Sprünge von je sieben Tagen vom 27.12.2026 um 09:00 bis zum 31.01.2027 um 09:00. Startwert 42, täglich 20 geplante Ankünfte, Standardgewichte, Störquote 0 %, Rückgabequote 100 % und aktiver Musterfall. Die zusätzlichen Ankünfte gegenüber 700 stammen aus dem bereits begonnenen nächsten Spieltag.

| Standort | Ankünfte | Neue Kundenverträge aus Ankünften | SEPA-Einzüge | Rückgaben gebucht | Rückgaben vorgemerkt | Mahnentwürfe insgesamt |
|---|---:|---:|---:|---:|---:|---:|
| Nord | 707 | 259 | 21 | 17 | 4 | 22 |
| Sued | 702 | 267 | 22 | 16 | 6 | 21 |

Nach jedem Sprung stimmte der Saldo jedes Belegs mit der Summe seiner Journalbuchungen überein. Alle Einzüge ließen sich den gebuchten oder noch vorgemerkten Rückgaben zuordnen. Das Ergebnis gilt für den lokalen Übungsbestand und die genannten Einstellungen.
