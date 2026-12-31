# Partnerprotokolle prüfen · Simulator 3.4 und Manager 0.4.0

**Ziel der Prüfung** ist ein verlässlicher Wechsel des Partners bei unveränderter Verwaltungslogik. Drei Dinge lassen sich bereits unabhängig prüfen. Der Generationstest wechselt den Manager am laufenden Simulator. Der Protokollvergleich prüft die Anfragen des Managers an lokale Gegenstellen und an einen abgefangenen Testtransport. Erst der anschließende Test beim jeweiligen Anbieter kann dessen tatsächliche Antworten, Berechtigungen und Fehlerfälle bestätigen. Dieser letzte Nachweis steht aus.

## In fünf Minuten ausprobieren

Das vollständige Archiv in einen neuen Ordner entpacken. Alle hier aufgeführten Prüfungen funktionieren ohne Kundenkonten und ohne Internet. Für die automatischen Tests werden eigene temporäre Daten angelegt. Beim manuellen Einstieg mit 11 bleiben Änderungen im lokalen Partnerprofil erhalten.

| Versuch | Windows 11 x64 | Linux x64 | Erwartung |
|---|---|---|---|
| Manager selbst bedienen | `11_Manager_Partnerprofil.cmd` | `sh Manager_Partnerprofil.sh` | Manager und ein eigener lokaler Partnerprozess, Rechnerzeit in Berlin |
| Lesegerät | `12_Kapri_Pruefstand.cmd` | `sh linux-python.sh -B scripts/kapri_probe.py` | 15 Prüfpunkte pro Standort |
| Manager im Browser | `13_Partner_Browsertest.cmd` | `sh linux-python.sh -B tests/browser/run.py --partner` | 8 von 8 im Browser |
| Protokolle | `14_Protokollvergleich.cmd --json` | `sh linux-python.sh -B scripts/partnercheck.py --json` | `passed` ist wahr, 48 Tests in acht Gruppen, `external` ist falsch |

Für das Spiel mit veränderlicher Zeit zuerst den Simulator über 08 und dann die Verwaltung über 09 starten. Hier laufen Spielwelt, Partnerdienst und Verwaltung getrennt. Aufgaben und Mahnwesen bleiben beim Manager. Für eine [eigene Testkonfiguration](partnerprofile33.md) werden Profile beim Start gewählt. Eine Änderung der Umgebung erfordert einen Neustart mit dem entsprechenden getrennten Datenbestand.

## Wie weit stimmen die Nachrichten überein?

| Bereich | Gemeinsames Format für lokales Profil und Anbietertest | Freigabegrenze |
|---|---|---|
| [EGYM Wellpass](wellpass34.md) | 7 Aufrufarten für Anlage, Kontoabfrage, Kartenliste, Ergänzung, Ersetzung, Eintritt und Leistungsenden | Kartenersetzung nur als Adaptertest. Test-App, reale Berechtigungen und Zeitgrenzen mit EGYM prüfen. |
| [Mollie Payments](mollie34.md) | 6 Aufrufarten für Zahlung anlegen und lesen sowie Listen und Einzelabfragen für Erstattung und Rückbuchung | Der externe Test liest Korrekturen. Nur der lokale Partner simuliert das Auslösen der Korrektur. |
| Mollie-Mandat | Ein lesender Abruf je Kunde und Mandat | Keine Mandatserstellung, Einreichung oder Bankbestätigung. |
| Epassi und Hansefit | Lokal zwei Prüfungen nach dem Magicline-Referenzformat | Direkter Anbieterzugang gesperrt. Kein Nachweis der deutschen Partner-API. |
| [Kapri Online](kapri34.md) | Lokaler CLOUD-Empfänger mit sieben Ereignisarten, Abfrage der Gerätezeit und digitaler Eingänge | QR-Prüfung mit virtuellem Leser. Keine Firmwareabnahme und keine Schaltung. |

Die 14 Aufrufarten in den ersten drei Zeilen werden auf Anwendungsebene verglichen. Dazu zählen Methode, Pfad, Nutzdaten und die jeweilige Form der Anmeldung. Zieladresse, Testgeheimnisse und betreiberspezifische Rücksprungadressen unterscheiden sich. Der Vergleich erfordert keine Gleichheit von TLS-Verkehr oder zufällig vergebenen Kennungen. Weitere Tests prüfen das Verhalten bei Abbrüchen und widersprüchlichen Antworten.

**Anbietertest ohne Außenverbindung.** `tests/test_wellpass_dynamic.py` und `tests/test_mollie_roundtrip.py` starten den regulären Manager mit dem Anbietertestprofil. Nur im Testprozess wird der Verbindungsaufbau zum lokalen Partner umgeleitet. Der Partner verarbeitet die Anfragen selbst. Die Mollie-Probe umfasst 24 Zahlungs- und Korrekturabfragen bzw. Aufträge in zwei Abläufen. Die Wellpass-Probe prüft auch einen verweigerten Eintritt und den Folgebesuch mit frischem App-Nachweis. Weder die Erreichbarkeit externer Server noch deren Zertifikate, Konten oder tatsächliche Webhook-Zustellung sind damit geprüft. Das reguläre Anbietertestprofil kann externe Testsysteme verändern.

## SEPA-Mandate

Über **Finanzen → Zahlungen → SEPA-Mandat prüfen** die Varianten gültig, ausstehend, ungültig, andere Zahlart, fehlend und eingeschränkt ausprobieren. Der Manager verwendet `GET /v2/customers/{customerId}/mandates/{mandateId}`. Er prüft unter anderem Kennungen, Testmodus, Status und Zahlart. Bei mitgelieferten Berechtigungen muss `customer-not-present` enthalten sein. Nur ein gültiges Lastschriftmandat mit stimmiger Antwort besteht die Prüfung. Für einen externen Test sind die Testkennungen des zugehörigen Mollie-Kontos erforderlich. Die Mandatsprüfung löst keine Zahlung aus.

Im Spiel legt der Partnerdienst ein fiktives Mandat an und prüft es vor dem simulierten Einzug. Das Anlegen ist Teil der internen Teststeuerung. Bei Kopplung an den alten Simulator ohne diese Steuerfunktion bleibt der bisherige Spielablauf verfügbar. Für wiederkehrende echte Zahlungen fehlen insbesondere die produktive Autorisierung, die Erstzahlung und ein geprüfter Einzugs- und Rückgabepfad.

Grundlagen bei Mollie sind der [Mandatsabruf](https://docs.mollie.com/reference/get-mandate) und die [wiederkehrenden Zahlungen](https://docs.mollie.com/docs/recurring-payments).

## Epassi und Hansefit im lokalen Profil

Die [deutschen Partnerbedingungen, Abschnitt 9.3](https://epassi.de/partner/avb/) ersetzen keine API-Spezifikation. Als prüfbares Referenzformat dient die veröffentlichte [Aggregator Client API von Sport Alliance](https://developer.sportalliance.com/apis/magicline/aggregator/aggregator-client). ShapeMyGym übernimmt bei dieser Probe die Rolle der anfragenden Studioverwaltung. Der lokale Partner beantwortet die Anfragen. Es gibt keine Verbindung zu Magicline oder Epassi.

1. Im Profil `Anbindungen/Lokal.json` aktiviert `"aggregator": "magicline"` diese Funktion. Ohne die Option bleiben bestehende direkte Profile unverändert. Im externen Profil ist diese Einstellung gesperrt.
2. Unter **Zutritt** in Nord als Leitung Vertrag **#5** auswählen und `TEST-EP` zur Verknüpfung verwenden. Bei [POST /member-validation](https://developer.sportalliance.com/apis/magicline/aggregator/member-validation) sendet der Manager die vorläufige Kennung `aggregatorId`. Die Antwort muss eine dauerhafte Kennung sowie Vor- und Nachnamen enthalten. Aus der Antwort übernimmt die Zuordnung nur die dauerhafte Kennung.
3. Einen App-Check-in simulieren und innerhalb der Vertragszeiten einen frischen QR-Code ausstellen und prüfen. [POST /checkin-validation](https://developer.sportalliance.com/apis/magicline/aggregator/checkin-validation) verwendet die dauerhafte Kennung und eine ganzzahlige `customerId`. Beide Aufrufe verwenden `X-API-Key` und JSON in UTF-8.
4. Eine positive Antwort auf die zweite Anfrage ist HTTP 200 mit leerem Inhalt. Ablehnung, unbekannte Kennung oder ein unklarer Ausgang geben die Tür nicht frei. Der lokale Client verwirft auch Antworten ab 750 Millisekunden. Den Test mit demselben QR-Code wiederholen. Es darf kein zweiter Besuch entstehen.

Für eine Produktionsanbindung sind Integrationsweg, Rollenverteilung, freigegebene Zugangsdaten, Standortbezug, Fehlerfälle und Abrechnung mit dem konkreten Partner zu klären. Der lokale Nachweis über eine fiktive App und die im Spiel modellierte Abrechnung bleiben getrennt.

## Übergabe an die Manager-Entwicklung

Für die Weiterarbeit das [Quellprojekt](git.md) verwenden. Die hier beschriebenen Adapter und die Kopplung kamen mit Manager 0.4.0 hinzu. Der Austausch des Managers im Spiel nutzt weiterhin den lokalen Laborvertrag v1. Die Dateien unter `Anbindungen` enthalten Profile für die separaten Partnerdienste. Die [OpenAPI-Datei](Partner-Labor.openapi.json) beschreibt das Labor einschließlich der internen Steuerbefehle. Diese Steuerbefehle gehören zu keinem externen Anbieter.

Vor einem Versionswechsel die [Generationstests](generationstest.md) und die Partnerprüfungen wiederholen. Kritische Fälle sind verlorene Bestätigungen, doppelte Eingänge, falscher Standort und ein Neustart zwischen Auftrag und Buchung. Im Diagnoseprotokoll nach der Supportkennung suchen. Die neuen Partnerprotokolle erfassen Arbeitsschritt, Ergebnis und Laufzeit ohne Anfrageinhalt, Kartenkennung, Schlüssel oder Zahlungsbetrag. Echte Personendaten gehören weder in Testfälle noch in Fehlerberichte.

**Abnahme vor echtem Betrieb.** Jeden Partner separat mit freigeschaltetem Testzugang und tatsächlichen Rückmeldungen prüfen. Den ausgehenden und eingehenden Netzwerkweg, Schlüsselverwaltung, Zustellwiederholung, Sicherungsrückspiel und Standorttrennung abnehmen. Am Leser zusätzlich Geräteuhr, Kontaktsignale und Verhalten bei Ausfall prüfen. Die Videofunktion verarbeitet im Spiel synthetische Hinweise. Ein echter Videodienst ist nicht angebunden. Ein Produktivprofil ist nicht enthalten.
