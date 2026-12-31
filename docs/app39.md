# Mitglieder-App · Gerätezugang im lokalen Test

**3.9 und Manager 0.8.0 · Stand 27. Dezember 2026**

Der Manager bietet zwei Zugänge zur gleichen fachlichen Mitgliedersicht. Die **App-Vorschau** läuft innerhalb des Mitgliederportals. **Geräte koppeln** startet den engeren App-Dienst auf einem eigenen lokalen Port. Der zweite Weg eignet sich zum Testen eines späteren Mobilclients. Die Verwaltung prüft Mitglied, Standort und Berechtigungen. Die App erhält weder die Manager-Anmeldung noch eine Steuerung für die Spielwelt.

[Rundgang](studio39.md) · [Maschinenlesbarer Testvertrag](Mitglieder-App.openapi.json) · [Fachvorgänge v1](mitglied38.md) · [Produktplan für Android und iOS](app-roadmap38.md)

## Koppeln und trennen

Im getrennt gestarteten Manager als Mitglied **Geräte koppeln** wählen. Der Name dient zur Wiedererkennung im Portal und darf nur Testangaben enthalten. **Einmalcode erstellen** öffnet die lokale Schnittstelle. Den Link in einem neuen Fenster auf demselben Rechner öffnen und den zehnstelligen Code dort eintippen. Für den zweiten Zugang einen weiteren Code erzeugen. Das Portal kann die Liste aktualisieren, eine einzelne Verbindung trennen, einen offenen Code verwerfen oder alle Verbindungen der aktuellen Anmeldung beenden.

| Vorgang | Wirkung |
|---|---|
| Erneute Codeausgabe | Der vorige offene Code dieser Anmeldung verfällt. Eine bestehende Verbindung bleibt aktiv. |
| Code bestätigen | Einmalig, bis drei Minuten nach Ausgabe. Fünf Fehlversuche innerhalb einer Minute lösen eine gemeinsame Wartefrist am lokalen Dienst aus. |
| App-Fenster schließen | Die Kennung liegt im Sitzungsspeicher des Browsers. Für ein sicheres Testende ausdrücklich **Abmelden** oder im Portal **Trennen** wählen. |
| App abmelden | Nur diese Verbindung endet. Die Anmeldung im Portal und die übrigen Testfenster bleiben bestehen. |
| Im Portal abmelden | Alle über diese Anmeldung erteilten Sitzungen und offenen Codes verfallen. Ein neues Portal-Login zeigt nur dessen eigene Verbindungen. |
| Manager beenden | Alle Verknüpfungen verfallen. Erfasste Trainings, Buchungen und Nachrichten bleiben im jeweiligen Testbestand erhalten. |
| Konto sperren oder Gerät trennen | Die nächste Anfrage wird abgewiesen. Bereits angezeigte Inhalte werden nicht aus der Ferne gelöscht. Ein zuvor ausgegebener QR-Code behält seine eigene Restlaufzeit von höchstens 60 Sekunden. |

Maximal fünf aktive Geräte je Portal-Anmeldung. Eine Verbindung gilt höchstens eine Stunde und nur solange die Portal-Anmeldung gültig bleibt. Code und Gerätesitzung laufen nach realer Zeit ab. Training und Termine folgen dagegen der Zeit des Managers. Das Pausieren und Beschleunigen der Spielzeit beeinflusst die Dauer eines Trainings im Labor. Ein „Gerät“ ist in dieser Ausbaustufe eine Sitzung. Physische Geräte werden nicht identifiziert.

## Schnittstelle für die Entwicklung

Nur `127.0.0.1` am vom Manager vergebenen Port verwenden. Die URL aus der Geräteliste enthält keinen Code. Kein Dienst im WLAN, keine Portfreigabe und keine externen Aufrufe. Die Transportart HTTP ist für den lokalen Test vorgesehen. Der Client schickt JSON per POST mit passendem Origin, `Content-Type: application/json` und nach der Kopplung `X-Device`. Die maximale Anfragegröße beträgt 32 KiB. Der Client setzt weder Standort noch Rolle oder Mitgliedsnummer. Dateien werden ausschließlich aus einer festen Liste unter `/static/` ausgeliefert. Das Portal nutzt separat `devices.list`, `devices.pair` und `devices.revoke`.

| Weg unter `/v1/` | Felder und Ergebnis |
|---|---|
| `link` | Nur `code` als zehnstellige Zeichenfolge, auch mit führenden Nullen. Ergebnis mit `device` und `ttl` in Sekunden. |
| `home` | `version` als Zahl 1. Aktueller eigener Status mit Kursen, Plan, Zutritten und erster Seite des Postfachs. |
| `booking` | Version 1, Kurs-ID, Stand, Vorgang und einmalige Vorgangskennung. Festplatz, Warteliste und Absage sind getrennte Absichten. |
| `calendar` | Version 1, `id` und `revision` eines aktuellen bestätigten Kurses. `content` enthält einen iCalendar-Termin mit UTC-Beginn und ohne erfundene Dauer. Kein Kalenderabgleich. |
| `ticket` | Nur `contract_id` des eigenen Vertrags. QR-Matrix und Gültigkeit. Ein Leser entscheidet separat über den Zutritt. |
| `workout`, `logWorkout` | Version 1, [Trainingsstand und Änderungen](training39.md). |
| `inbox`, `message`, `read`, `followup` | Version 1, [Vorgänge im Postfach](dialog39.md). |
| `logout` | Leeres JSON-Objekt. Beendet die aktuelle Gerätesitzung. |

Bei einer alten Revision den aktuellen Stand laden und die Auswahl erneut prüfen. Nach einem Verbindungsabbruch bei einer Buchung, Nachricht oder Trainingsänderung zuerst den Stand lesen. Dieselbe beabsichtigte Änderung mit identischem Inhalt und derselben `request_id` wiederholen, wenn das Ergebnis unklar ist. Bei HTTP 401 ist eine Anmeldung erforderlich. Ungültige Eingaben führen üblicherweise zu HTTP 400, fehlende Rechte zu 403, unbekannte Wege zu 404 und zu viele Codeversuche zu 429. Codes und Sitzungskennungen gehören weder in URLs noch in Diagnoseberichte.

## Wiederholbare Abnahme

**25_App_Integrationstest.cmd** oder `sh linux-python.sh -B scripts/mobileprobe39.py` startet getrennte Prozesse auf einem temporären Bestand. Zwei Konten bewerben sich gleichzeitig um einen Platz. Nach einer Absage rückt der Wartende nach. Die Probe kontrolliert den Kalenderbeginn und die Fortsetzung eines Trainings auf dem Ersatzgerät sowie Widerruf, Portalabmeldung und Einzelabmeldung. Die Vorlagen enthalten ausschließlich synthetische Daten.

## Android und iOS

Die erste Hälfte von **M1** ist im Labor umgesetzt. Für den Gerätepiloten steht als nächster Schritt ein getrennter Testdienst mit HTTPS und eigener Identitätsprüfung an. Er braucht eine verifizierte Kontozuordnung, eine kontoweite Geräteliste, Geräteverlust und Wiederherstellung, geregelte Aufbewahrung und Löschung sowie getrennte Test- und Betriebskennungen. Den lokalen HTTP-Dienst dafür nicht ins Netz stellen. Demo-Logins und lokale Startschlüssel sind für die spätere App ungeeignet.

Im Anschluss einen gemeinsamen mobilen Client gegen die freigegebenen Verträge erproben. Auf echten Android- und iOS-Geräten Kaltstart, sichere Ablage, Schriftgrößen, Screenreader, Offline-Verhalten, Kalenderimport, QR-Anzeige und Wechsel des Netzwerks prüfen. Erst danach folgen signierte Betas über geschlossene Testkanäle und die Freigabe zur Store-Einreichung. Das Paket enthält weder APK noch IPA. Die Entscheidung über das mobile Framework bleibt bis zum Gerätevergleich offen.
