# EGYM Wellpass im Anbietertest

> Stand der Version 3.3. [Änderungen und Grenzen ab 3.4](wellpass34.md).

Die lokale Gegenstelle und der externe Testzugang nutzen für die Kontoverknüpfung und die Eintrittsprüfung denselben Client in `app/wellpass_api.py`. Der ausgewählte Transport bestimmt Zielserver und Standortschlüssel. Bei einem Fehler bleibt die gewählte Umgebung bestehen. Eine erfolgreiche lokale Probe belegt weder die Freischaltung bei EGYM noch die Zulässigkeit eines unbetreuten Erstbesuchs.

## Lokalen Ablauf prüfen

1. Im lokalen Partnerprofil in Nord als Studioleitung **Zutritt** öffnen. Den Wellpass-Vertrag **#6** wählen. Im normalen Labor ist die entsprechende Probe ebenfalls verfügbar.
2. Als Test-TAN `123456789` verwenden und das Testkonto verknüpfen. **App-Check-in simulieren** wählen, danach den einmaligen QR-Code anzeigen und im gültigen Tarifzeitraum prüfen.
3. Der erste bestätigte Besuch ist ein Erstbesuch. Ein erneuter Versuch mit demselben Code darf keine zweite Freigabe erzeugen. Das Partnerprofil bietet keine künstliche Uhrzeit und keine Fehlerauswahl.
4. Zum zweiten Standort wechseln. Der Wellpass-Vertrag **#16** in Sued hat eine eigene Verknüpfung. Bei getrennten Profilen ist Epassi gesperrt. Die lokale Epassi-Prüfung bleibt im dreiteiligen Labor verfügbar.

## Externer Test mit Freigabe des Betreibers und von EGYM

Die aktuelle [EGYM-Referenz](https://developer.egym.com/mms-api-v2/apis/mms-v2) nennt `https://mms.api.ed.ts.egym.coffee` für Tests und `https://mms.api.egym.com` für den Betrieb. Das Profil `sandbox` lässt ausschließlich den Testhost für EGYM zu. Die ältere Detailseite zur Kontosuche nennt noch einen anderen Testhost. Maßgeblich für dieses Paket sind die aktuelle Serverliste und der [Wellpass-Leitfaden](https://developer.egym.com/wellpass/admission/get-started). Es gibt keinen automatischen Versuch mit einer alternativen Adresse.

- Vor dem externen Test je Studio eigenen Zugang, freigeschaltete Operationen und synthetische Testkonten klären. Der [Standortschlüssel](https://developer.egym.com/mms-api-v2/authentication) gehört in die freigegebene Laufzeitumgebung des Managers. Die Variablen heißen `SHAPEMYGYM_NORD_WELLPASS_TEST_KEY` und `SHAPEMYGYM_SUED_WELLPASS_TEST_KEY`. Keine Schlüssel ins Profil, in einen Fehlerbericht oder auf die Kommandozeile schreiben.
- Studioleitung oder Service geben für das externe Konto Testvorname, Testnachname, Test-E-Mail, Geschlecht und neunstellige Test-TAN ein. Die Anwendung ergänzt die Mitgliedsnummer und den Vertragsbeginn. Das Profil verwendet die Mitgliedsart `CORPORATE_FITNESS`. Die Mitgliedsnummer und die E-Mail müssen innerhalb der Kette eindeutig sein. Vor dem Versand den Standort, den Vertrag und die Berechtigung für dieses Testkonto prüfen.
- Der Client übermittelt die TAN als Zeichenfolge, auch wenn sie mit Null beginnt. Er gibt ausschließlich die geprüfte `accountId` weiter. Die Oberfläche leert das TAN-Feld beim Versand. Die Zuordnung muss zum selben Standort und zur selben Umgebung gehören. Bei einem Konflikt die Zuordnung mit dem Betreiber klären.
- Falls der Partner einen App-Check-in verlangt, die für diesen Test bereitgestellte externe App verwenden. Die Schaltfläche für den simulierten App-Check-in fehlt in diesem Profil. Die physische Tür bleibt virtuell. Der externe Testserver kann dennoch einen Besuch protokollieren.

## Nachrichten und Rückmeldungen

| Aufgabe | HTTP-Auftrag mit `x-api-key` | Erwartetes Ergebnis |
|---|---|---|
| Konto anlegen | `POST /api/v2/accounts` mit JSON und einmaliger TAN | HTTP 201. Mitgliedsdaten, Mitgliedsart, Mitgliedsnummer und Vertragsbeginn müssen zum Antrag passen. Die fremdvergebene ID wird aus der Antwort übernommen. |
| Eintritt prüfen | `POST /api/v2/accounts/{accountId}/admissions` ohne Inhalt | HTTP 200 und ein echtes boolesches Feld `firstAdmission`. Sowohl `true` als auch `false` bestätigen eine erfolgreiche Prüfung. `false` kennzeichnet einen Folgebesuch. |
| Konto abgleichen | `GET /api/v2/accounts/membership/{membershipId}` ohne TAN | Die Funktion `Client.lookup` ist mit Testantworten vorbereitet. Der Anbietertest gibt diesen Abruf derzeit nicht frei. |

Die lokale Gegenstelle akzeptiert nur ein festgelegtes Testprofil und erzeugt ihre eigenen Testkennungen. Die Steuerbefehle für Störungen und Nachweise im bisherigen Spielbetrieb bleiben außerhalb des Fachclients. Die lokale Abfrage `/v1/linked` im alten Labor dient ausschließlich dem Abgleich eines bereits vorhandenen Testkontos.

**Fehler und Unterbrechungen.** Eine fehlende App-Freigabe, eine abgelaufene Mitgliedschaft oder ein unpassendes Netzwerk führen zu keiner Einlassfreigabe. Ein generisches `forbiddenAction` ist im externen Profil kein Nachweis für eine bestimmte fachliche Ablehnung. Bei HTTP 409 niemals aus der Fehlermeldung automatisch eine Kontoverknüpfung herstellen. Bei HTTP 429, Zeitüberschreitung, Serverfehlern oder unklaren Antworten den Vorgang prüfen. Der Client wiederholt keine Eintrittsprüfung selbstständig. Ein erfolgreich verarbeiteter Auftrag kann bereits beim Partner erfasst sein.

## Prüfumfang und offene Nachweise

Die zehn Tests in `tests/test_wellpass_api.py` verwenden künstliche Antworten und einen lokalen Partnerprozess. Sie prüfen insbesondere Profilzuordnung, frei vergebene Kennungen, Feldtypen, Statuscodes, abweichende Identitäten, Geheimnisse in Fehlermeldungen, fehlende automatische Wiederholungen und die Trennung von Nord und Sued. Beide Linux-Interpreter bestanden die zehn Prüfungen. Die Gegenprobe mit einem autorisierten Anbieterzugang steht aus. Änderungen der Konten, RFID-Schreibvorgänge, Vergütung, monatlicher Partnerabgleich und die Geräteabnahme gehören zu weiteren Prüfschritten.

**Browserprobe unter Linux.** Bei 1.460 und 395 Pixeln Fensterbreite wurde der lokale Ablauf einschließlich Doppelscan und Standortwechsel geprüft. Beim zweiten Durchgang mit dem externen Profil ersetzte ein Testmodul den HTTPS-Transport. Ausgehende Netzwerkverbindungen des Managers waren dabei gesperrt. Die Probe startete mit leerem Bestand und prüfte sowohl Abbruch als auch Bestätigung von Verknüpfung und Eintritt. Nur die bestätigten Eingaben erreichten das Testmodul. Das Profil bot keine simulierte App-Freigabe an.

Weitere Primärquellen von EGYM, geprüft am 27. Dezember 2026

- [Konto anlegen](https://developer.egym.com/mms-api-v2/apis/mms-v2/member-account/publishaccount) und [Konto nach Mitgliedsnummer suchen](https://developer.egym.com/mms-api-v2/apis/mms-v2/member-account/retrieveaccountbymembershipid)
- [Eintritt prüfen](https://developer.egym.com/mms-api-v2/apis/mms-v2/gym-visit/checkadmission) und [Wellpass-Mitgliedschaft](https://developer.egym.com/wellpass/admission/overview)
- [Fehlercodes](https://developer.egym.com/mms-api-v2/errors), [Konflikte](https://developer.egym.com/mms-api-v2/tutorials/conflicts-resolution) und [Abfragelimits](https://developer.egym.com/mms-api-v2/rate-limits)
