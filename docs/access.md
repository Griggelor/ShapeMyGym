# Zutritt und Firmenfitness

Für den getrennten Anbietertest siehe [Partnerprofile](partnerprofile33.md). Ausschließlich das gewählte HTTPS-Testprofil kann Wellpass-Testkonten registrieren und einen Testbesuch anfragen. Der [Kapri-Empfänger](kapri33.md) sendet keine Relaisbefehle. Die folgenden Bedienwege beschreiben das Labor.

## Grenzen des Testbetriebs

Die Anmeldung, Standorttrennung, Vertrags- und Saldenprüfung, QR-Erzeugung, Sperren, Verbrauchsbuchungen und Monatsabgleiche arbeiten auf der lokalen Studio-Datenbank. Ein Scan kann im Testbestand Guthaben verbrauchen.

**Im Studio-Labor werden keine echten Türbefehle oder Check-ins an Partner gesendet.** Kapri, Epassi und Wellpass werden mit Beispieldaten nachgebildet. Der lokale Leser erzeugt ein protokolliertes Testergebnis. Ein echter App-Check-in, die Zulassung für unbetreute Erstbesuche, eine Geräteabnahme und eine echte Gutschrift stehen aus. Keine echten Zugangsdaten, TANs oder Mitgliedsunterlagen einsetzen.

## Erste Probe unter Windows und Linux

1. Im Demobetrieb als Leitung oder Service in Nord anmelden. Den Bereich für Zutritt öffnen. Zum Start Vertrag #1 mit bereits bestätigter Erstzahlung wählen.
2. **QR-Code anzeigen** aufrufen. Der Code gilt 60 Sekunden. **Jetzt testen** liest denselben Code über den virtuellen Eingang. Der Dialog zeigt die Entscheidung, Türbewegung und Vorgangsnummer.
3. **Doppelscan testen** wählen. Der zweite Versuch darf keine Freigabe und keinen erneuten Verbrauch hervorrufen.
4. Zum Test einer externen Lesequelle den QR-Inhalt mit einem USB-Scanner mit Tastatureingabe im Feld „QR-Inhalt vom Scanner“ erfassen. Alternativ den Code kopieren und dort einfügen. Kameralesen steht nur bei Browsern mit BarcodeDetector, QR-Unterstützung und Kameraberechtigung zur Verfügung. Beim Betrieb auf 127.0.0.1 kann kein zweites Gerät direkt auf den lokalen Webserver zugreifen.
5. Als Mitglied im Portal die eigenen Rechte und letzten fünf Scans prüfen. Eine offene Erstzahlung oder ein beendeter Vertrag sperrt die QR-Ausgabe. Vor dem Scan werden die Regeln erneut geprüft.

### Testkonten und Sonderfälle in Nord

| Vertrag | Fall | Was zu prüfen ist |
|---|---|---|
| #1 | Monatsvertrag | Erste Zahlung erfolgt. Die Testtür öffnet einmal. |
| #2 | Flex | Offene Erstzahlung nach Rückgabe verhindert die Ausgabe. |
| #3 | U18 | Mit der Tarifzeitprobe um 05:59 und 22:00 ablehnen, um 06:00 zulassen. |
| #4 | 10er-Karte | Normaler Einlass verbraucht eine Einheit. Bei fehlendem Türkontakt ist ein Abgleich nötig. |
| #5 | Epassi | Als Testnachweis nur `TEST-EP` eingeben, dann den App-Check-in simulieren. |
| #6 | Wellpass | Die feste Test-TAN `123456789` verwenden. Der App-Check-in ist bei jedem Besuch gesondert nachzubilden. |
| #7 | Tageskarte | Erst nach Testzahlung freigeben. Einmaliger Verbrauch. |

In Sued erhöhen sich die Demo-Vertragsnummern um zehn. Zugangszeiten sind im Vertrag hinterlegt. In der Simulation sind Epassi, Wellpass und U18 in Nord von 06:00 bis vor 22:00 Uhr zulässig. Die tatsächlichen Zeiten der Partner müssen bestätigt werden. Die Tarifzeitprobe ist nur in den Rollen Service und Leitung verfügbar. Sie ändert ausschließlich die simulierte Tageszeit der Zugangskontrolle, keine Laufzeit und keine Zahlungsdaten. Das gewählte Zeitfenster wird im Prüfprotokoll des Systems erfasst. Nach der Prüfung steht der Leser wieder auf Echtzeit.

### Partneranbindung im Versuch

- Wer den Partnervertrag wählt, braucht eine einmalige Testverknüpfung. Es wird nur eine lokal erzeugte Zuordnung gespeichert. Eine Portalanzeige löst keine Zutrittsabfrage aus.
- **App-Check-in simulieren** erzeugt für zehn Minuten eine einmalige Bestätigung für den gewählten Vertrag am aktiven Standort. Dieses Zeitfenster ist eine konservative Testannahme. Im Echtbetrieb gilt die jeweilige Partnerspezifikation.
- Für jeden neuen Versuch einen frischen QR-Code anzeigen. Bei fehlendem App-Check-in zuerst die App-Freigabe nachbilden und erneut scannen. Andere private Guthaben werden bei einer Partnerablehnung nicht verwendet.
- Eingestellte Störfälle für die Partnerantwort greifen ausschließlich bei Partnerverträgen. Im Testnetz gibt es keine externen HTTP-Aufrufe. Die Prüfung kontrolliert, ob Mitglied, Standort, Netz und Besuch zusammenpassen. Eine positive Zulassung liefert zusätzlich die Information zu Erst- bzw. Folgebesuch.
- Einmal freigegebene Besuche erzeugen zehn Sekunden lang keine zweite Freigabe für dieselbe Person. Ein offener Vorgang sperrt weitere Versuche bis zur manuellen Klärung. Ein App-Nachweis wird bei neuer Freigabe oder Klärung entwertet.
- Das Zeitlimit von zwei Sekunden ist intern gewählt. Die Simulation überschreitet es bei „Partner antwortet zu spät“ mit einem Testwert. Die Laufzeit liefert keine Aussage über echte Partnerlatenz.
- Der Test „Partner antwortet nicht“ hinterlässt einen offenen Vorgang. **Prüfen** und das Ergebnis des Abgleichs bestätigen. Es gibt keinen verspäteten Öffnungsimpuls. Ein erneuter Versuch erfordert einen neuen Code.
- Bei einer fehlenden Türbewegung wird ein reserviertes Kartenrecht erst bei nachgewiesen ausgebliebenem Besuch über **Kein Besuch** einmalig zurückgegeben. Beim Offenalarm muss der Türschluss bestätigt werden. Diese Simulation ersetzt keine Überwachung vor Ort.

## Kapri-Online-Testnachricht

Im virtuellen Leser einen gültigen Testcode einfügen, den Eingang wählen und **Kapri-JSON** öffnen. Das Formular erzeugt eine synthetische Nachricht mit dem Testcode. Beispiel ohne nutzbaren Code

```json
{
  "msgType": "on_uart_receive",
  "msgArg": {
    "sEUI64": "0200000000000101",
    "sPosition": "main",
    "sToken": "nur-test-Nord-1",
    "sData": "SMG-…"
  }
}
```

Der Empfänger akzeptiert nur vollständige QR-Inhalte und zwei fiktive Leser je Standort. Unbekannte Absender, falsche Nachrichtentypen, doppelte JSON-Felder und nicht belegte Standortzuordnungen scheitern vor einer Partnerprüfung. Der Beispielwert für das Gerätetoken ist öffentlich und ausschließlich für die Simulation vorgesehen.

## Monatsabgleich mit CSV

Leitung und Finanzen können das Format über **Berichte importieren → Vorlage** herunterladen. Service sieht die Mengen ohne Geldbeträge. Für beide Anbieter gilt das eigene Austauschformat im UTF-8-Zeichensatz mit Semikolons. Das Beispiel lässt sich direkt in das Importfeld kopieren.

```csv
standort;partner;monat;besuche;ausgeschlossen;gutgeschrieben;satz_cent;gutschrift_cent;auszahlung_cent
Nord;wellpass;2026-11;87;2;85;500;42500;42500
Nord;epassi;2026-11;100;3;96;500;48000;48000
```

**Vorschau** prüft Spaltenfolge, Standort, Netzwerk, Monat, nichtnegative Ganzzahlen und Höchstmenge. Werte für den Satz, die Gutschrift und die Auszahlung sind Eurocent. Das Beispiel verwendet einen rein fiktiven Satz von 5,00 € pro Einheit. Pro Standort, Netzwerk und Monat ist ein Bericht vorgesehen. Wiederholungen mit identischen Werten bleiben ohne weitere Buchung. Abweichende Werte für denselben Monat stoppen den Import, damit frühere Nachweise erhalten bleiben.

Die Erwartung ergibt sich aus den gemeldeten Besuchen abzüglich der laut Bericht ausgeschlossenen Besuche. Im Beispiel fehlt bei Epassi eine Einheit (97 − 96 = 1). Zusätzlich werden Gutschrift gegen die ausgewiesenen Einheiten und Auszahlung gegen den Gutschriftsbetrag geprüft. Eine Abweichung erzeugt einen Partnerfall, keine private Forderung. Eine manuelle Klärung dokumentiert das Ergebnis unter Beibehaltung der ursprünglichen Werte.

Lokale Freigaben und Türbewegungen stehen als eigene Monatssummen daneben. Eine Türbewegung beweist keinen abrechenbaren Besuch. Das Umwandeln von Originaldateien der Partner, individuelle Vergütungsregeln, Sonderpreise, personenbezogene Zuordnungen und der Bankabgleich erfordern gesonderte Abnahme. Die CSV-Schnittstelle nimmt keine Portal-Passwörter und keine individuellen Mitgliedslisten an.

## Technische Abnahme

Alle Tests nutzen temporäre SQLite-Datenbanken. Aus dem Projektverzeichnis mit dem mitgelieferten Interpreter unter Windows ausführen.

```bat
runtime\python.exe -B -m unittest discover -s tests -p test_access.py -v
```

Unter Linux mit dem vorhandenen Python 3.12 oder 3.13

```sh
python3 -B -m unittest discover -s tests -p test_access.py -v
```

Die ersten 21 Prüfungen übertragen die Fälle des isolierten Lesermodells. Weitere Prüfungen decken U18, konkurrierende letzte Karteneinheit, Kompensation, Standortrechte, CSV-Abgleich und QR-Erzeugung ab. Das Testverfahren mit acht parallelen Anfragen verwendet getrennte Verbindungen und je eine Schreibtransaktion pro Aufruf. Der Server stellt diese Transaktion vor jeder Zutrittsprüfung bereit.

Die QR-Codes enthalten 128 zufällige Bits, kodiert in Base32 mit einem Präfix. Das System speichert nur den Fingerabdruck der QR-Freigabe. Die Matrix wird durch die mitgelieferte reine Python-Datei `app/vendor/qrencoder.py` aus ReportLab 4.4.10 erzeugt. Hinweise und Lizenzen liegen daneben. Ein unabhängiger ZBar-Decoder hat bei der Entwicklung unter Linux 50 von 50 synthetischen Testmatrizen inklusive Referenzwert korrekt gelesen. Ein Fototest am vorgesehenen Monitor und am realen Leser steht noch aus.

Für eine echte Anbindung müssen vor dem ersten Netzwerkaufruf die Entscheidung und eine eindeutige Vorgangsnummer dauerhaft gespeichert werden. Die künstliche Antwort läuft in derselben SQLite-Transaktion wie der Scan. Sie bildet eine zurückgemeldete Unterbrechung und einen Neustart nach Speicherung ab. Ein Prozessabbruch unmittelbar nach einer externen Wirkung ist damit nicht abgenommen.

### Vor dem Echtbetrieb

1. Testgerät, konkrete Firmware, Adminrechte, gesicherte Geräteidentität und das Verhalten bei Verbindungsverlust prüfen.
2. Für beide Standorte jeweils freigegebene Partnerkonten, Erstverknüpfung, Check-in, Kontaktfeedback sowie Abrechnung abnehmen.
3. Auf der freigegebenen Hardware mindestens 95 von 100 gültigen Prüfvorgängen binnen zwei Sekunden als internes Ziel messen. Die Zeit bis zur tatsächlichen Türbewegung getrennt prüfen.
4. Zugriff des Fachbetriebs und unabhängig wirksame Fluchtweg- und Notöffnungstechnik dokumentieren. Diese Software besitzt keine Funktion zum Betätigen einer realen Tür.

## Dokumentation der Anbieter

- [Kapri Online, Protokollbeschreibung](https://www.kimaldi.com/documentos_kimaldi/Kimaldi/KapriOnline/Kapri-Guide-ES.pdf)
- [Wellpass Admission](https://developer.egym.com/wellpass/admission/get-started)
- [Zutrittsaufruf mit Protokollierung](https://developer.egym.com/mms-api-v2/apis/mms-v2/gym-visit/checkadmission)
- [Epassi-Partnerportal](https://epassi.de/partner/portal/)
- [Wellpass-Monatsberichte](https://support.egym-wellpass.com/de/articles/10945178-abrechnung-fur-partner)
