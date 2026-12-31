# Zutrittsfälle im Studio ohne Personal

Die Testleitung ordnet eine Meldung einem möglichen Einlass zu und klärt den Sachverhalt im lokalen Testpostfach. Die Verwaltung entscheidet über eine Testrechnung. Der Simulator kennt den Ablauf im Studio und der Partnerdienst liefert auf Wunsch einen anonymen Zählimpuls. Keiner der beiden darf eine Forderung auslösen.

Diese Funktion gibt es nur in einem geschlossenen Demo-Spielstand. Alle Namen und Abläufe sind fiktiv. Die Simulation prüft weder eine rechtliche Zahlungspflicht noch die Identität eines Gastes. Es gibt keine Kameraverbindung, Gesichtserkennung, externe Nachricht oder echte Zahlung.

## Erster Durchlauf

1. Im frischen Spielstand als **admin** den Standort **Studio Nord** wählen. Über **Schicht → Regeln** das **Studio ohne Personal** aktivieren. Türsensor oder Videoanalyse mit normalem Signal auswählen. Das Suchfenster steht anfangs auf ±45 Sekunden.
2. Unter **Ferndienst → Einlass testen** den Vertrag **#1** wählen und **Eine Karte, zwei Personen** auslösen. Der Testleser muss die Tür tatsächlich öffnen. Die erste Probe kann die Spieluhr auf 09:00 Uhr stellen. Bei pausierter Uhr bleibt die Wartefrist ebenfalls stehen.
3. Über **Fälle prüfen** die **Zutrittsfälle** der Verwaltung öffnen. Leser, Zeitpunkt und mögliche Öffnungen abgleichen. Auch bei einem einzigen Treffer muss die Leitung eine Öffnung ausdrücklich auswählen. Wenn die Zuordnung unklar bleibt, den Fall offen lassen oder ohne Rechnung einstellen.
4. Eine **Auskunft anfragen**. Als Testleitung die Antwort simulieren oder in Nord das zum Vertrag #1 gehörende Demokonto **mitglied** öffnen und im **Testpostfach** antworten. Die Leitung kann auch einen Fall ohne eigenes Anmeldekonto des angeschriebenen Testmitglieds durchspielen.
5. Als Leitung nach der Antwort **Neu laden**, Empfänger, Grundlage und Betrag prüfen. Die Bestätigung anklicken und erst dann **Tageskarte berechnen**. Im unveränderten Demobestand beträgt sie 9,90 €.
6. Über **Beleg öffnen** eine Testzahlung buchen oder einen Widerspruch setzen. Für eine Mahnprobe den Posten offen lassen und die Spielzeit über die erste Mahnfrist hinaus laufen lassen. Unter **Finanzen → Beitragslauf** lässt sich der Lauf auch von Hand anstoßen. Den Entwurf unter **Mahnwesen** prüfen und einzeln für das Testpostfach freigeben.

Für einen zweiten Standort denselben Ablauf in **Studio Süd** mit Vertrag **#11** innerhalb der Öffnungszeit wiederholen. Die Leitung simuliert dort die Antwort. Beim Standortwechsel werden nur die Fälle und Belege des gewählten Studios geladen.

## Welche Entscheidung ist möglich?

| Situation | Verhalten der Verwaltung |
| --- | --- |
| Richtung unbekannt oder keine bestätigte Öffnung | Keine Zuordnung, Anfrage oder Rechnung. Die Leitung kann den Hinweis einstellen. |
| Mehrere passende Öffnungen | Alle freien Treffer mit Zeitabstand anzeigen. Keine Vorauswahl. |
| Anfrage offen | Keine Rechnung. Die Wartefrist beträgt 1 bis 30 Kalendertage, voreingestellt sind 2. |
| Gast benannt | Nach Freigabe eine eigene fiktive Gastakte mit einer Adresse unter `example.invalid` anlegen. Ein namensgleiches Mitglied wird nicht belastet. |
| Auskunft ausdrücklich verweigert | Die Leitung darf die ausgewählte einlassende Person als Rechnungsempfänger prüfen. |
| Keine Antwort bis Fristende | Dieselbe Prüfmöglichkeit. Eine verspätete Antwort wird bis zur Freigabe akzeptiert und entwertet den bisherigen Bearbeitungsstand. |
| Einlass bestritten | Rechnung gesperrt. Selbst nach Einstellung bleibt die Öffnung für weitere Fälle gesperrt. |
| Fehlalarm | Über **Ohne Rechnung einstellen** schließen. Die Anfrage verschwindet aus dem Testpostfach. |
| Beleg ausgestellt | Nur der Finanzbereich bearbeitet Zahlung, Erstattung, Gutschrift, Widerspruch und Mahnung. Der Fall zeigt den aktuellen Stand. |

Für eine Anfrage am 24. Oktober mit zwei Tagen Frist gilt der 26. Oktober ab 00:00 Uhr Berliner Zeit als Fristablauf. Es zählen Kalendertage, auch bei einer Zeitumstellung. Ein Fristablauf erzeugt für sich allein keine Rechnung. Für einen verspäteten Hinweis zählt beim Leserabgleich der ursprüngliche Durchgang, bei der Wartefrist der Tag der Anfrage.

## Technische Trennung und Wiederanlauf

- **Studio und Partnerdienst** simulieren Beobachtung, Türsensor oder Videoauswertung. Der interne Meldekanal `incidents.report` akzeptiert ausschließlich Referenz, Quelle, UTC-Zeitstempel, Leser, Suchfenster von 1 bis 300 Sekunden und optionale Angaben zu Art, Richtung, Personenzahl und Signalqualität. Die Personenzahl umfasst beim Mitgehen beide Personen. Der Prozentwert bezieht sich nur auf das Signal.
- **Verwaltung** vergleicht die Zeit in `access_events.created` für denselben Standort und Leser einschließlich beider Grenzen. Sie berücksichtigt regulär bestätigte Öffnungen mit `decision=granted`, `door=opened` und `pending=0`. Der vorbefüllte Beispieldurchgang, offene Störungen und belegte Öffnungen entfallen. Eine gemeldete Richtung `unknown` sperrt die Zuordnung. Der Abgleich wird bei Auskunft und Freigabe wiederholt.
- **Berechtigungen** beschränken die vollständige Fallansicht und die Freigabe auf die Demo-Leitung. Das angeschriebene Demokonto sieht im Testpostfach nur seine noch offenen Anfragen. Es erhält weder die Trefferliste noch Angaben zur anderen Person. Die Finanzrolle arbeitet am regulären Beleg.
- **Beleg** verwendet den bei Meldung gültigen, zuletzt angelegten aktiven Tageskartentarif des Standorts einschließlich einer etwaigen Startgebühr. Bei Tarifwechsel, fehlendem Tarif oder Betrag null bleibt die Freigabe gesperrt. Die Buchungsposition `consumed` mit null Besuchen ist auch nach Zahlung nicht zutrittsberechtigt. Die Standardfunktion `finance.issue_initial` erstellt Rechnung und Nebenbucheintrag. Ein bestehendes Abo oder SEPA-Mandat wird nicht benutzt.
- **Widerspruch** über `finance.dispute` sperrt den offenen Beleg für weitere Zahlungsversuche und Mahnungen. Bereits vorgemerkte Entwürfe werden ungültig. Eine Gutschrift bleibt von einer Zahlung unterscheidbar. Nach Kartenerstattung muss das Team den offenen Betrag im Finanzbereich prüfen. Weitere Regeln stehen in [finance.md](finance.md).
- **Wiederanlauf** nutzt das bestehende Manager-Feld `meta` unter `incidents.v1.`. Fall, Bearbeitungsstand, Gastakte und Buchung werden in derselben Manager-Transaktion geschrieben. Eine wiederholte identische Meldung oder Aktion liefert das bisherige Ergebnis mit `duplicate=true`. Bei anderem Inhalt derselben Referenz, veralteter Revision oder bereits belegter Öffnung wird abgebrochen. Zwei unterschiedliche Leserereignisse zur selben Spielsekunde bleiben getrennt prüfbar.
- **Verlauf** zeigt Eingang, Anfrage, Antwort beziehungsweise Fristablauf und Abschluss. Der Ablauf wird aus dem gespeicherten Datum berechnet. Das Audit protokolliert Akteur, Zeitpunkt, Fallnummer, Bearbeitungsstand und gegebenenfalls Belegnummer. Gastnamen verbleiben in den fachlichen Testdaten. In den technischen Meldungen werden keine Namen, Tickets, Bilder oder Videos benötigt.

### Öffentliche Aktionen im Manager

Jede Aktion benötigt die aktuelle ganzzahlige `id` und `revision` aus `state.incidents.cases` sowie eine `request_id` mit 12 bis 64 ASCII-Buchstaben, Ziffern, Bindestrichen oder Unterstrichen. Nach einer Fachaktion die Ansicht neu laden. Bei einer technischen Wiederholung dieselbe Nachricht einschließlich Referenz senden.

| Aktion | Zusätzliche Felder |
| --- | --- |
| `incidents.ask` | `event_id` aus der Trefferliste, optional `days` als ganze Zahl |
| `incidents.reply` | `answer` mit `named`, `refused` oder `denied`. Nur bei `named` zusätzlich `name` mit 2 bis 80 Zeichen |
| `incidents.bill` | `target` mit `guest` oder `host`, `amount` als ganzer Centbetrag aus dem Fall und `confirm` mit `yes` |
| `incidents.close` | Keine weiteren Angaben |

Die Fallart `kind=refused` meint einen Zutritt trotz Ablehnung am Leser. Die Antwort `answer=refused` steht für eine verweigerte Namensauskunft.

## Fachtests

Die 16 Tests in `tests/test_incidents.py` verwenden ausschließlich Wegwerfdatenbanken. Sie prüfen unter anderem beide Standorte, doppelte Ortszeiten bei Zeitumstellung, unklare Signale, konkurrierende Freigaben, wiederholte Meldungen, verspätete Antworten, Wiederanlauf und einen simulierten Abbruch zwischen Gastanlage und Rechnung. Die Tests für Zahlungen, Widerspruch, Erstattung und Mahnung verwenden die bestehenden Finanzfunktionen.

Mit den angrenzenden Tests für Leser und Finanzen bestanden je 72 von 72 Fällen unter Linux mit Python 3.12.16 und mit der portablen Python-Laufzeit 3.13.5. Ein nativer Windows-Lauf und eine Prüfung gegen echte Partner gehören nicht zu diesem Fachtest.

```sh
python3 -B -m unittest tests.test_incidents tests.test_access tests.test_finance tests.test_acceptance_finance
sh linux-python.sh -B -m unittest tests.test_incidents tests.test_access tests.test_finance tests.test_acceptance_finance
```
