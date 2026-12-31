# Finanzen 3.19 · Monatsprüfung und Mahnstopp

Für Leitung und Finanzen im gewählten Studio. Alle beschriebenen Buchungen erfolgen im Testbestand. Für die Beispiele reichen erfundene Angaben. Keine Kontodaten oder echten Personenangaben eingeben.

## Einen manuellen Testeingang erfassen

1. Im lokalen Studio mit Demodaten **Nord → Finanzen → Belege** öffnen. Bei der Tageskarte über 9,90 € auf **Bezahlen** und **Manueller Eingang** gehen.
2. **Bar** wählen, 3,51 € und eine eindeutige Testreferenz wie `KASSE-000001` angeben. Betrag prüfen, Bestätigung setzen und buchen. Offen bleiben 6,39 €. Die Referenz steht im Zahlungsprotokoll des Teams.
3. Bei unterbrochener Bestätigung das Protokoll prüfen. Dieselbe Referenz mit demselben Beleg, Betrag und Zahlweg führt höchstens einmal zu einem Eingang. Eine abweichende Wiederholung wird gesperrt. Die Referenz gilt pro Studio, unabhängig von Groß- und Kleinschreibung. Sie umfasst 6 bis 40 Zeichen aus Buchstaben A–Z, Ziffern, Bindestrich und Unterstrich und beginnt alphanumerisch.
4. Eine Fehlbuchung über **Zahlungen → Manuell erstatten** vollständig gegenbuchen. Der ursprüngliche Eingang bleibt nachvollziehbar. Eine offene Forderung nach Erstattung erfordert die Prüfung im Beleg. Für die korrigierte Buchung nach Klärung eine neue Referenz verwenden.

Das lokale Studio und die lokale Serverzentrale mit Profil `server-local` unterstützen Barzahlung und Überweisung. Die Spielwelt sowie die getrennten Partnerprofile `local` und `sandbox` bleiben davon ausgenommen. Offene oder unklare Zahlversuche, aktive SEPA-Ankündigungen, Widerspruch, Prüfung und Überzahlung sperren einen neuen manuellen Eingang. Die Erstattung ist bei laufender Zahlung oder SEPA-Ankündigung gesperrt. Alle manuellen Vorgänge bleiben lokal. Sie lösen weder Bankverkehr noch einen Partneraufruf aus.

## Eine Mahnung zurückstellen

Im offenen Beleg **Mahnstopp setzen** wählen und Zahlungszusage, Rücksprache oder Kulanz mit einer Wiedervorlage innerhalb der nächsten 365 Tage erfassen. Der heutige Tag ist möglich. Offene Mahnentwürfe verfallen sofort. **Mahnwesen → Wiedervorlagen** zeigt fällige Fälle zuerst.

- Die Wiedervorlage erinnert das Team. Bis zur persönlichen Aufhebung oder zum vollständigen Ausgleich bleibt der Mahnstopp aktiv. Teilzahlungen ändern daran nichts.
- Für SEPA, Zahlungsaufträge und Mandate gelten weiter die bisherigen Regeln. Der Mahnstopp unterbricht einen angekündigten Einzug nicht.
- Nach einer Freigabe beurteilt erst der nächste Beitragslauf die Fälligkeit. Jede Zustellung ins lokale Testpostfach braucht die bestehende manuelle Freigabe. Der Dienst kontrolliert auch dann nochmals Belegversion, offenen Betrag, Mahnstufe, Termin, Sperren und die vorherige Zustellung am selben Berliner Kalendertag.
- Änderungen an den Mahnfristen entwerten vorhandene Entwürfe im jeweiligen Studio. Ein neuer Beitragslauf erzeugt passende Vorlagen.

## Ein Monatsjournal abgleichen

1. **Finanzen → Monatsprüfung** öffnen. Der obere Bereich zeigt den aktuellen Stand. Im Monatsbereich Monat wählen und **Anzeigen** drücken. Die Buchungszeit in Berlin bestimmt den Monat. Eine April-Erstattung verändert den Zahlungsfluss im April und lässt den März-Eingang stehen.
2. **Monats-CSV** lädt ein normalisiertes Buchungsjournal des gewählten Studios. Der allgemeine **CSV-Export** bleibt das vollständige Beitragsjournal mit UTC-Zeit und Zahlweg. Die beiden Dateien haben unterschiedliche Formate.
3. Ein unabhängiges, normalisiertes Gegenjournal als UTF-8-CSV mit Semikolon auswählen. Pro Monat sind bis zu **100.000 Buchungen und 16.777.216 Byte** einschließlich Kopfzeile, Zeilenenden und optionaler UTF-8-Kennung möglich. Die Spaltenfolge ist `standort;buchungstag;referenz;beleg;vorgang;betrag_cent;gebuehr_cent;waehrung`. Der Buchungstag folgt dem Muster `2026-03-15`, die Währung ist EUR. Die Referenz entspricht genau einer Journalzeile wie `J1`. Ein Beleg wie `RE-00001` kann mehrere Buchungen enthalten. Für die Zuordnung fremder Schlüssel ist vorab eine geprüfte Zuordnungstabelle erforderlich. Siehe [Monatsvergleich 3.15](monatsabgleich315.md) und [Quellformate und Zuordnung 3.16](abgleich316.md).
4. **Abgleichen** prüft jede Referenz, auch wenn beide Salden identisch sind. Die Ansicht zeigt die Zahl der Unterschiede und bis zu 50 Fundstellen mit Zeilennummern beider Dateien und betroffenen Feldern. Fremde Referenzen und Einzelbeträge aus dem Gegenjournal werden in der Diagnose nicht wiedergegeben. Der Vergleich bucht nichts. Eine Kopie der eigenen Monats-CSV eignet sich nur für einen technischen Funktionstest. Die Unabhängigkeit und Vollständigkeit der Gegenquelle muss die Leitung fachlich prüfen.
5. Die Leitung kann ab dem Folgemonat einen Prüfstand festhalten. Voraussetzungen sind ein Monat mit Buchungen, ein vollständiger Treffer, die bestätigte Herkunft und keine offenen Klärfälle. Der Dienst liest die Buchungen in derselben Transaktion nochmals, vergleicht die Datei erneut und prüft Version und Prüfsummen. Eine weitere Freigabe desselben Standes ist gesperrt.
6. Unter **Prüfverlauf** bleiben frühere Versionen mit Zeitpunkt, Konto, Summen und Prüfsummen einsehbar. Das JSON-Protokoll kann separat abgelegt werden. Eine nachträgliche Änderung im geprüften Zeitraum oder im Übertrag löst den Hinweis **Seit Prüfung geändert** aus. Nach neuem Vergleich entsteht eine weitere Version. Die Gegen-CSV wird im Anwendungsbestand nicht abgelegt.

### Große Dateien und unterbrochene Vergleiche

Die Monatsprüfung zeigt vor der Auswahl die Grenzen des laufenden Dienstes an. Größere Monate bis zur genannten Grenze prüft die Anwendung zusammenhängend. Die Datei bitte vollständig auswählen. Manuelles Aufteilen, Weglassen oder getrenntes Freigeben einzelner Teile ist unzulässig. Mehr als 100.000 eigene Buchungen sperren die Monatsprüfung. Der Export bleibt zur lokalen Auswertung verfügbar.

Bis 1.000.000 Byte nutzt die Oberfläche die bisherige Direktübertragung. Darüber übermittelt sie jeweils bis zu 196.608 Byte als Base64 in einem eigenen JSON-Auftrag. Die bestehende Obergrenze von 1,5 MB je Verwaltungsanfrage bleibt erhalten. Der Dienst verarbeitet alle Abschnitte als eine CSV mit einer Kopfzeile und prüft Referenzen über Abschnittsgrenzen hinweg. Die Leitung bestätigt die Herkunft erst nach dem Vergleich. Für die Freigabe überträgt das Fenster die ganze Datei erneut. Der Dienst prüft Datei, aktuellen Buchungsstand und Version innerhalb der Schreibtransaktion.

Die Aufträge `finanz.chunk` und `finanz.abort` sind an Sitzung, Rolle, Studio, Monat und Buchungsstand gebunden. Der erste Abschnitt beginnt mit leerer Kennung und Byteposition null. Die Folgeteile verwenden dieselbe vom Dienst vergebene Kennung, Dateigröße und die jeweils bestätigte nächste Byteposition. `finanz.compare` und `finanz.close` verbrauchen die Kennung jeweils einmal. Lücken, doppelte Abschnitte, fehlerhaftes UTF-8, abweichende Dateigrößen und doppelte Referenzen verhindern die Freigabe.

Pro Dienst stehen höchstens vier wartende Übertragungen und insgesamt 32 MiB reservierte Dateigröße für Abschnittspuffer im Arbeitsspeicher zur Verfügung. Für die Auswertung der CSV und der Buchungen benötigt der Dienst weiteren Arbeitsspeicher. Er legt keine temporäre Gegenjournaldatei an. Die Puffer verfallen zwei Minuten nach dem ersten Abschnitt. Abbruch, Abmeldung und Neustart verwerfen wartende Übertragungen, bei Verbindungsverlust greift die Zeitgrenze. Bei abgelaufener Übertragung den Monat neu anzeigen und die ganze Datei erneut prüfen. Bleibt die Bestätigung einer Freigabe aus, zuerst im Prüfverlauf den erreichten Stand kontrollieren.

### Kontrollrechnung

| Vorgang | Vorzeichen im Journal | Bedeutung |
| --- | ---: | --- |
| beitrag | + | Entstandene Forderung |
| gutschrift | − | Verminderung der Forderung, einschließlich Widerruf |
| zahlung | − | Zahlungseingang, auch manuell |
| erstattung | + | Rückzahlung |
| rueckbuchung | + | Rücklastschrift oder Rückbuchung |
| aufhebung | − | Aufgehobene Rückbuchung |

Alle Beträge sind ganzzahlige Cent. Zahlungsfluss ergibt sich aus Eingängen zuzüglich Aufhebungen abzüglich Erstattungen und Rückgaben. Der Endsaldo ist der Übertrag zuzüglich Beiträge abzüglich Gutschriften und Zahlungsfluss. Gebühren werden einmalig beim Eingang erfasst und getrennt vom Forderungssaldo ausgewiesen. Offene Beträge und Guthaben werden zuerst je Beleg berechnet, damit ein Guthaben keine fremde Forderung verdeckt.

Eine unbestrittene offene Forderung ist ein zulässiger Saldenvortrag. Zahlungen in Bearbeitung oder mit unklarem Ausgang, Widersprüche, offene Belegprüfungen und widersprüchliche Buchungen sperren die Freigabe. Die Klärliste nutzt den heutigen Bearbeitungsstand der bis Monatsende angelegten Belege und Versuche. Sie zeigt bis zu 50 Hinweise. Die Monatssummen selbst stammen aus dem Journal zum Stichtag.

### Nachweise und Grenzen

Die neuen Prüfstände und Mahnsperren liegen im vorhandenen Metadatenbestand. Manuelle Zahlungen und Gegenbuchungen nutzen die bestehenden Zahlungsvorgänge und das Nebenbuch. Eine Schemaänderung entfällt. Der Prüfstand dokumentiert die fachliche Entscheidung in der Anwendung. Er ist keine technische Buchungsperiodensperre und keine externe Beglaubigung. Für einen steuerlichen Abschluss, den echten Zahlungsabgleich und die Zustellung von Mahnungen stehen fachliche Abnahmen aus. Es wurde kein echter Virtuagym-Export verarbeitet.

Die 27 zusätzlichen Fälle in `tests/test_finanz319.py` wurden mit System-Python und der mitgelieferten Linux-Laufzeit auf temporären Beständen getestet. Dazu gehören die Berliner Monatsgrenze, Nord und Sued, fünf parallele Eingänge derselben Referenz, vier gleichzeitige Freigaben, Rücknahme bei fehlerhafter Protokollierung, Teilkorrekturen sowie der Neustart der lokalen Serverzentrale. Im Test mit fünf gleichen Anfragen entstand ein Eingang. Bei vier Freigaben entstand ein Prüfstand.

Zwei Browserabläufe unter Linux prüften das lokale Studio und die Serverzentrale bei 320, 390, 768 und 1.440 Pixeln. Geprüft wurden unter anderem der Teileingang, die Wiedervorlage, ein abweichendes sowie ein technisch übereinstimmendes Testjournal, die Freigabe, die Server-Erstattung und der direkte Aufruf des Klärfalls. Die native Windows-Bedienung und ein unabhängiges externes Gegenjournal bleiben offen.

```console
python3 -B -m unittest discover -s tests -p test_finanz319.py -v
sh linux-python.sh -B -m unittest discover -s tests -p test_finanz319.py -v
python3 -B -m unittest -v tests.test_finabschnitte348
sh linux-python.sh -B -m unittest -v tests.test_finabschnitte348
```
