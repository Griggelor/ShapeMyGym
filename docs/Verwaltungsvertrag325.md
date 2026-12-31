# Lokale Verwaltungsschnittstelle

Verwaltung, Portal, Teamfenster und Simulation senden ihre Aufträge über `POST /api/v1` an den jeweiligen lokalen Dienst. Der [Vertrag im Code](../app/verwaltung325.py) legt die unterstützten Pfade fest. Die [Verwaltung](../app/server.py) und das [Teamfenster](../team316.py) prüfen die Version vor dem ersten Fachaufruf. Der Zugriff bleibt auf den vorgesehenen lokalen Start beschränkt.

## Kompatibilität

| Anfrage | Antwortheader `X-ShapeMyGym-API` | Bedeutung |
| --- | --- | --- |
| `POST /api/v1` | `1` | Aktueller Vertrag. |
| `POST /api` | `0` | Kompatibler Aufruf älterer Fenster. Die bisherige Adresse bleibt unverändert. |
| Andere Pfade mit `/api/v`, etwa `/api/v2` oder `/api/v0` | entfällt | Bei gültigem Zugang und gültiger Übertragungsform folgt HTTP 400 mit `code` gleich `API_VERSION`. Der Auftrag wird verworfen. |

Die Pfade gelten exakt, ohne Schrägstrich am Ende oder Abfrageparameter. Nach erfolgreicher Versionsprüfung nennt `X-ShapeMyGym-API-Supported` beide Stände als `0, 1`. Das gilt auch bei einem späteren fachlichen Fehler. Der Pfad bestimmt die Version. Fachfelder wie `version` und `revision` behalten ihre eigene Bedeutung.

Die lokalen Fenster verwenden den aktuellen Pfad direkt. Bei einem Versionsfehler die Oberfläche aus dem aktuellen Projektordner neu öffnen. Der [Dateieingang](../app/intake.py) kann auch einen älteren getrennten Testmanager ansprechen. Beim Verbinden liest er einmal `link.status` über `/api`. Kündigt der Dienst Version 1 an, verwendet er danach `/api/v1`. Ohne diese Ankündigung bleibt er bei `/api`. Ein missglückter Schreibauftrag löst keinen Wechsel zum anderen Pfad aus.

## Beispiel für die Verwaltung

Die Startadresse liefert den lokalen Ursprung und den privaten Startschlüssel. Der Browser sendet den passenden `Origin`, `X-Start` und `Content-Type: application/json`. Nach der Anmeldung enthält `X-Session` die Sitzung. Keine Schlüssel in Adressparameter, Beispiele oder Fehlermeldungen übernehmen.

Eine angemeldete Studioleitung liest mit folgendem JSON das Standortprofil.

```json
{"op":"studio.profileRead","_site":"Nord"}
```

Die Antwort enthält `revision` und `profile`. Bei einem neuen Demobestand kann die Leitung nach Prüfung und Bestätigung beispielsweise folgenden Auftrag senden.

```json
{
  "op": "studio.profileSet",
  "_site": "Nord",
  "request_id": "beispiel-325-nord",
  "revision": 0,
  "confirmed": true,
  "profile": {
    "format": "shapemygym.standort/1",
    "site": "Nord",
    "label": "Trainingsraum Nord",
    "unstaffed": false,
    "window": 45,
    "days": 2
  }
}
```

Der Dienst antwortet bei Erfolg mit HTTP 200, Profil, neuer Revision und `repeat: false`. Wird derselbe Auftrag derselben Leitung am selben Standort mit derselben Kennung über den anderen Pfad wiederholt, meldet er `repeat: true`. Profil, Quittung und Journal bleiben unverändert. Das gilt auch nach Neustart und erneuter Anmeldung. Eine geänderte Nutzlast unter derselben Kennung wird abgelehnt. Ein neuer Auftrag mit veralteter Profilrevision ergibt HTTP 409 und `DB_CONFLICT`.

Bei `studio.profileSet` und `studio.brandSet` benennt `confirmedRevision` die ursprünglich bestätigte Fassung. `revision` beziehungsweise `brand.revision` und die Profildaten zeigen den aktuellen Stand. Wird nach einer zweiten Änderung der erste Auftrag wiederholt, erhält die Oberfläche die bestätigte Revision 1 neben dem aktuellen Stand 2. Bei alten Quittungen ohne gespeicherte Revision ist `confirmedRevision` gleich `null`. Der Abgleich des Auftrags bleibt erforderlich.

Die Quittungsregeln liegen bei der jeweiligen [Fachfunktion](../app/facility.py). Für Aufträge ohne solche Quittung gibt es keine allgemeine Zusage zur Wiederholbarkeit. Bei unklarer Bestätigung zuerst den aktuellen Stand prüfen.

## Kursentscheidung in Portal und Verwaltung

Die aktuelle Oberfläche liest in `state.courses` zu jedem Kurs die `revision`. Das Portal verwendet denselben [Mitgliederauftrag](mitglied38.md) wie die App. `member.booking` mit `version=1` bleibt unverändert. Kurs, angemeldetes Mitglied und die gelesene Revision bestimmen gemeinsam, auf welche Teilnahme sich eine Absage bezieht.

Für Leitung und Service gelten die folgenden Felder zusätzlich zu `op` und `_site`.

| Auftrag | Pflichtfelder |
| --- | --- |
| `studio.book` | `id` des Kurses, `member_id`, `revision`, `intent` mit `book` für einen festen Platz oder `wait` für die Warteliste und eine eindeutige `request_id` |
| `studio.unbook` | Dieselben Nummern, `revision`, `intent` mit `cancel`, `request_id` und die `booking_id` der ausgewählten Zeile aus `bookings` |

Die Nummern und die Revision als ganze Zahlen senden. Eine ausdrücklich leere Auswahl mit `booking_id=null` kann nur bei weiterhin fehlender Teilnahme und unveränderter Revision als unverändert bestätigt werden. Die Absage einer bestehenden Teilnahme verlangt die passende Nummer und Revision. SQLite kann Zeilennummern erneut vergeben.

Bei veraltetem Kursstand, veränderter Platzart oder fehlenden Pflichtfeldern den Kursplan neu laden und die Entscheidung erneut einholen. Ein älteres Fenster mit ausschließlich Kurs- und Mitgliedsnummer muss aktualisiert werden. Das gilt für beide HTTP-Pfade. Bei fehlender Bestätigung den unveränderten Auftrag im selben Konto und Standort mit derselben Kennung wiederholen. Die gespeicherte Quittung enthält dann `duplicate=true` und die ursprüngliche Revision des Ergebnisses. Die heutige Belegung separat abrufen. Eine wiederholte Absage löscht keine spätere Anmeldung.

Die lokale Probe `python3 -B -m unittest -q tests.test_buchung347` verwendet eigene Testverzeichnisse. Die sichtbaren Portal- und Empfangswege sind Teil der Standardgruppe von `tests/browser/headless.py`.

## Eingaben und Dienstgrenzen

- Die Verwaltung nimmt ein UTF-8-JSON-Objekt mit dem Textfeld `op` bis 1.500.000 Byte an. Doppelte JSON-Schlüssel sind ungültig. Standortgebundene Aufträge führen `_site` mit. Die Verbindungsabfrage lautet ausschließlich `{"op":"link.status"}`.
- Beide Pfade desselben Dienstes verwenden dieselbe Sitzungs- und Rechteprüfung. Fehler der Verwaltung enthalten `error`, `code`, `ref` und `logged`. Zum Beispiel steht HTTP 401 für eine fehlende oder abgelaufene Sitzung, HTTP 403 für einen verweigerten Zugriff und HTTP 400 mit `OP_UNKNOWN` für eine unbekannte Verwaltungsaktion.
- Im [Teamfenster](../app/team316.py) gelten weiterhin die kleinere Grenze von 8.192 Byte, die Pflichtfelder `op` und `_site` und die eingeschränkten Teamaktionen. Die Verbindung vom Teamfenster zur Zentrale bleibt bei TLS und `/v1/team`. Das Fenster verwendet seine eigenen Sitzungen und seine reduzierte Fehlermeldung. Auch hier enthält der Versionsfehler `API_VERSION`.
- Im [getrennten Betrieb](kopplung32.md) gehören Spielbefehle zum Simulator und Verwaltungsaufträge zum Manager. Beide Dienste besitzen eigene Startschlüssel und getrennte Sitzungen. Die Laboreingänge `/labor/…` und `/twin/v1/events` sowie die [Mitglieder-App](Mitglieder-App.openapi.json) behalten ihre eigenen Verträge.

## Prüfung vor Änderungen

`python -B -m unittest -v tests.test_verwaltungsvertrag325` startet echte lokale HTTP-Dienste mit temporären Daten. Die [Tests](../tests/test_verwaltungsvertrag325.py) wechseln die Reihenfolge der Clients zwischen Nord und Sued, wiederholen bestätigte Aufträge nach Neustart, prüfen Rechte und Fehlermeldungen und trennen Manager, Labor und Team. Bei einer gleichzeitigen Buchung über beide Portalversionen und `/v1/booking` der App muss derselbe Auftrag je Standort genau einen Platz belegen. Zwei Anfragen erhalten eine Wiederholungsbestätigung.

Die Teamprobe benötigt die Unterstützung für temporäre Testzertifikate. Die ältere Serverantwort für den Dateieingang wird mit einem lokal begrenzten Handler nachgebildet.

Bei einer inkompatiblen Änderung einen neuen Pfad einführen. Den bisherigen Vertrag parallel prüfen, einschließlich Auftragskennung, Fehlerfall und Neustart. Keine zusätzlichen Pflichtfelder unter einer bereits freigegebenen Version einführen.
