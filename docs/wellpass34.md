# Wellpass im Partnerprofil ab Version 3.4

**Ergänzung im Paket 3.5** · Das direkte Partnerprofil ordnet Karten- und Kontenaufrufe je laufender Verwaltungsinstanz vor dem Öffnen der Datenbanktransaktion. Damit gerät ein zweiter Auftrag nicht zwischen die gespeicherte Vormerkung und den Aufruf des Partners. Ein verlorener Rückkanal bleibt weiterhin ein ungeklärter Vorgang. Es erfolgt kein automatischer erneuter Schreibversuch. Die Änderung betrifft beide Verbindungsarten dieses Profils. Sie führt keine Spielregeln ein und ersetzt keine Koordination mehrerer unabhängiger Verwaltungsserver.

Der eigenständig gestartete Manager kann Wellpass-Mitgliedschaften prüfen, Testkarten verwalten und auslaufende Leistungen abfragen. Die lokale Gegenstelle und der EGYM-Testserver nutzen dieselben sieben Aufrufarten. Der Simulator kennt zusätzlich eigene Steuerbefehle für Testfälle. Der Livebetrieb bleibt gesperrt.

## Lokal ausprobieren

1. Unter Windows `11_Manager_Partnerprofil.cmd` oder unter Linux `sh Manager_Partnerprofil.sh` starten. Als Studioleitung oder Service in Nord **Zutritt** öffnen. Den Wellpass-Vertrag **#6** mit der fiktiven TAN `123456789` verknüpfen.
2. **Wellpass-Konto und Testkarte** öffnen und den Kontostatus abrufen. Ist die Liste leer, kann die erste Testkarte zugeordnet werden. Beispiel `MIFARE` mit der fiktiven Kennung `0x00AB1234`. Nach der Bestätigung liest der Manager die Zuordnung erneut vom Testpartner. Die Kennung erscheint weder im Audit noch im Ergebnis. Die lokale Partnerdatenbank enthält die künstliche Karte im Klartext.
3. Unter **Leistungsstatus simulieren** den Fall **Endet in 14 Tagen** wählen und übernehmen. In der Suche nach auslaufenden Leistungen für den Zeitraum von heute bis in drei Wochen erscheint Vertrag #6. Das Datum bezieht sich auf die Wellpass-Leistung. Der Studiovertrag bleibt unverändert. Ein leerer Beginn bedeutet, dass der Anbieter keinen zukünftigen Leistungsbeginn gemeldet hat.
4. **Gestern abgelaufen** einstellen. App-Check-in simulieren und einen neuen QR-Code innerhalb der Tarifzeiten prüfen. Die Anzeige nennt den Ablehnungsgrund. Auch ein zukünftiger Beginn, ein fehlender Wellpass-Netzwerkanschluss oder fehlendes Plus1 sperren den Testzugang. Die Auswahl **Aktiv** hebt das Testhindernis wieder auf. Ein frischer App-Check-in und ein neuer QR-Code ermöglichen die Gegenprobe.
5. In Sued als Leitung den Vertrag **#16** prüfen. Testkonten, Zuordnungen und Leistungsdaten sind nach Standort getrennt. Das lokale Partnerprofil arbeitet mit der Systemzeit in Berlin. Die animierte Spielwelt führt ihre eigene Uhr und ihre bisherigen Störprofile.

Die Zusatzfunktionen sind im direkten Partnerprofil für Leitung und Service verfügbar. Das lokale Mitgliedskonto kann weiterhin seine eigene fiktive Verknüpfung anlegen. Ein erfolgreiches Lesen der Karte oder der Laufzeit erteilt keine Zutrittsberechtigung. Der Testleser verwendet für den Eintritt weiterhin einen Einmalcode und fordert die Wellpass-Entscheidung separat an.

## Welche Aufrufe verwendet werden

Bei allen Aufrufen lautet der Pfadbeginn `/api/v2/accounts`. Der Client sendet den standortgebundenen Schlüssel als `x-api-key`. Bei JSON-Nutzdaten setzt der Transport `Content-Type: application/json`.

| Vorgang | HTTP-Methode und Pfad ab dem gemeinsamen Beginn | Prüfung |
|---|---|---|
| Verknüpfung mit neunstelliger TAN | `POST` auf den Pfadbeginn | 201, Kontoprofil und zugewiesene ID |
| Abruf nach Mitgliedsnummer | `GET /membership/{membershipId}` | 200, Mitgliedsart, Mitgliedsnummer, Startdatum und Kontokennung. Bei Wiederherstellung zusätzlicher Identitätsvergleich |
| Karten des Verwaltungssystems | `GET /{accountId}/rfids` | 200, JSON-Liste einschließlich leerer Listen |
| Eine Karte ergänzen | `POST /{accountId}/rfids` | 200, Rückvergleich von Kennung und Kartentyp, erneuter GET im Manager |
| Liste ersetzen | `PUT /{accountId}/rfids` | 200 oder 204 mit leerer Antwort. Ausschließlich als Adapterfunktion für gezielte Protokolltests verfügbar |
| Zutritt | `POST /{accountId}/admissions` | 200, boolesches `firstAdmission`. Ablehnungen melden die dokumentierten Fehler für App-Nachweis, Laufzeit, Standort und Plus1 |
| Enddaten abrufen | `GET /corporate-fitness?endDateFrom=JJJJ-MM-TT&endDateTo=JJJJ-MM-TT` | 200, JSON-Liste mit Leistungsende je Mitgliedschaft |

**Testkarte zuordnen.** Der EGYM-Leitfaden zeigt die Ersetzung aller MMS-Karten per PUT. Eine leere Liste entfernt dabei die bisherigen MMS-Karten. Der Bedienweg in ShapeMyGym verwendet daher die ebenfalls dokumentierte Ergänzung einer einzelnen Karte per POST. Die Funktion ist nur bei leerer Ausgangsliste verfügbar. Wiederholungen mit identischer Karte ergeben keinen zweiten Schreibauftrag. Erlaubt sind `HITAG1`, `MIFARE` und `LEGIC`, eine Kennung beginnt mit `0x` und enthält 1 bis 64 Hexadezimalpaare. Die Längenbegrenzung und höchstens 64 Karten pro Antwort sind lokale Beschränkungen. Der Test verwendet die MMS-Karten des Kontos. Weitere Quellen an EGYM-Geräten bleiben außen vor.

**Leistungszeitraum.** Die Antwortfelder `membership.corporateFitness.startTimestamp` und `endTimestamp` werden bei Vorliegen mit Zeitzone geprüft und auf Berliner Kalendertage umgerechnet. Die lokale Probe schließt beide Grenztage ein. Die genaue Grenzbehandlung und der Datumsbezug müssen am freigeschalteten Anbieterzugang bestätigt werden. Doppelte IDs, widersprüchliche Laufzeiten, außerhalb des Fensters liegende Enddaten und nicht lesbare Einträge stoppen die Übernahme der gesamten Liste. Die Ausgabe nennt ausschließlich eindeutige Verträge des aktiven Standorts. Bei ungeklärten Einträgen erscheint die Anzahl. Es gibt keine automatische Kündigung, Mahnung oder Umstellung auf einen privaten Tarif.

## Abbruch und Wiederanlauf

**Unterbrochener Eintritt.** Der Manager schreibt den benutzten QR-Code und einen offenen Prüffall vor dem extern wirksamen Zutrittsauftrag dauerhaft fest. Bei einer eindeutigen Antwort schließt er diesen Eintrag ab. Bei einem Abbruch nach dem Versand bleibt der Zutritt auch nach dem Neustart bis zur Prüfung gesperrt. Vor einer Freigabe den Besuch beim Partner abgleichen. Ein neuer Code allein hebt diese Sperre nicht auf.

Vor dem Anlegen des Kontos und vor einer Kartenzuordnung merkt sich die Verwaltung den betroffenen Vertrag im vorhandenen `meta`-Speicher. Die Markierung überlebt einen Neustart. TAN und Kartenkennung werden dort nicht abgelegt. Weder der Client noch die Verwaltung wiederholen eine unklare Anlage automatisch.

- Nach einer unterbrochenen Kontoanlage beim ursprünglichen Vertrag **Konto schon beim Partner angelegt?** und **Zuordnung prüfen** wählen. Im externen Testprofil die ursprünglichen Testdaten ohne TAN eingeben. Die Abfrage sendet nur die Mitgliedsnummer im Pfad. Die Zuordnung wird nach Bestätigung und erfolgreichem Vergleich von Identität und Mitgliedschaft übernommen. Eine fremde Kennung in einer Fehlermeldung reicht nie als Nachweis.
- Bei einer unterbrochenen Kartenzuordnung zuerst den Kontostatus abrufen. Bleibt die Kartenliste trotz ungeklärtem Auftrag leer, ist eine Klärung mit dem Betreiber erforderlich. Das gilt auch bei fehlendem Konto nach unbestätigter Anlage. Keine zweite Karte auf Verdacht senden. Der Teststand bietet keine automatische Entsperrung ungeklärter Aufträge.
- Vor einem Versionswechsel die Anwendung schließen und beide Datenbanken des lokalen Profils gemeinsam sichern. Das Datenbankschema bleibt unverändert. Die Partnerdaten für Karten und Laufzeiten verwenden eigene Einträge im vorhandenen Journal. Für einen Rückweg die ältere Programmversion gemeinsam mit der vorherigen Sicherung in einer getrennten Kopie starten. Offene Vorgänge zuerst klären, da 3.3 die neuen Markierungen nicht kennt.

## Nachweis und Grenzen

Die [Profilanleitung](partnerprofile33.md) beschreibt den isolierten Start mit Testschlüsseln. Der [bisherige Ablauf](wellpass33.md) für Kontoanlage und Einlass bleibt erhalten. Ab 3.4 ist zusätzlich die Kontosuche im Testprofil freigeschaltet. Für eine externe Testkarte, die Anlage eines Testkontos und den Testbesuch müssen die jeweiligen EGYM-Berechtigungen vorliegen. Die Schaltfläche für simulierte Leistungsänderungen entfällt außerhalb des lokalen Profils. Der Steuerbefehl `/v1/wpBenefit` ist ausschließlich intern für den Testpartner bestimmt.

Die Prüfungen in `tests/test_wellpass34.py` verwenden Wegwerfdatenbanken. Sie vergleichen die fünf zusätzlichen Aufrufarten vor dem HTTPS-Versand mit einer echten Loopback-Verbindung, prüfen Konkurrenz, zwei Standorte, Rollen, Identitätskonflikte, Neustart nach Antwortverlust, Zeitumstellung und verweigerte Eintritte. Seine Zuordnungs- und Datumsregeln sind Testannahmen. Belastbarkeit, Partnerfreigabe, Test-App, reale Kartenhardware und Vergütung sind separat abzunehmen. Ein unbetreuter Erstbesuch bedarf weiterhin einer eigenen Klärung.

## Gegenprobe mit dynamischen Testkonten

Die lokale Gegenstelle akzeptiert neben den bisherigen `WP-…`-Konten die Mitgliedsnummer des Sandbox-Managers im Format `SMG-<Instanz>-<Standort>-<Mitglied>`. Die Instanz enthält 16 kleine Hexadezimalzeichen. Die fiktive E-Mail muss mit `.invalid` enden. Vor- oder Nachname enthalten ein Testmerkmal wie „Test“, „Demo“ oder „Muster“. Das lokale Modell prüft die neunstellige Test-TAN auf ihr Format und entfernt sie vor dem Speichern. Es prüft keine echten TANs. Das Testprofil speichert die fiktiven Kontodaten im Partnerjournal. Nur künstliche Daten verwenden. Bereits verwendete Mitgliedsnummern und doppelte Testadressen lösen einen Konflikt aus.

`tests/test_wellpass_dynamic.py` startet den regulären Manager mit Sandboxprofil und einen separaten lokalen Partnerprozess. Ausschließlich während dieser Prüfung ersetzt eine lokale Verbindung den Verbindungsaufbau zum HTTPS-Server. Der Partner erhält die regulären Anfragen und liefert selbst die Antworten. Die Prüfung umfasst Kontoanlage, Kartenabgleich, Enddatum, Ablehnung ohne App-Check-in und den erfolgreichen QR-Ersteintritt nach einem lokalen Nachweis. Die Teststeuerung erzeugt diesen Einmalnachweis im Partnerprozess über `/v1/wpBenefit` mit dem Szenario `appProof`. Er bleibt höchstens zehn Minuten gültig und erlischt beim Neustart. Das Verfahren ist nur für dynamische Testkonten vorgesehen. Es gibt im ausgelieferten Manager keine Umleitung des Anbietertests.

## Herstellerunterlagen

- [Wellpass Admission • API-Übersicht](https://developer.egym.com/wellpass/admission/api-reference) und [Ablauf](https://developer.egym.com/wellpass/admission/get-started)
- [Mitgliedschaft und Leistungszeiten](https://developer.egym.com/wellpass/admission/overview)
- [MMS API v2](https://developer.egym.com/mms-api-v2/apis/mms-v2) und [OpenAPI-Spezifikation](https://developer.egym.com/_bundle/mms-api-v2/apis/mms-v2.json?download=)
- [RFID-Zuordnungen](https://developer.egym.com/mms-api-v2/apis/mms-v2/member-rfids) und [Ersetzen der Liste](https://developer.egym.com/mms-api-v2/apis/mms-v2/member-rfids/updateusersrfids)
- [Fehlercodes](https://developer.egym.com/mms-api-v2/errors)
