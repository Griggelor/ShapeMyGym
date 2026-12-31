# Digitaler Zwilling · Beobachten, zurückspulen, vergleichen

**Zweck.** Eine Testleitung kann eine Studioschicht aus Sicht mehrerer Schnittstellen verfolgen. Die Anzeige führt Zeitpunkte, Tarife und Entscheidungen zusammen. Eine Freigabe am Leser, ein beobachteter Durchgang und eine Personenzählung sind drei unterschiedliche Messgrößen. Eine Zuordnung bleibt eine Prüfaufgabe. Aus einem QR-Scan entsteht weder eine tatsächliche Anwesenheit noch eine Forderung.

## Schnelltest ohne externe Dienste

1. Server und Manager über **08** und **09** starten. Im Simulator **Zwilling ↗** aufrufen. Das neue Fenster zeigt den gewählten Standort. Die Umschaltung im Fenster wirkt nur hier.
2. **Beispieltag laden** und Vorschau bestätigen. Bei vorhandenem Archiv **Archiv & Sicherung → Beispieltag prüfen** nutzen. Die Beispieldaten umfassen je Standort 40 synthetische Ereignisse vom 27. Dezember. Zur Trennung von anderen Quellen **Beispieltag** wählen. Das erneute Einlesen derselben IDs ist unschädlich.
3. Auf **Anfang** und **Abspielen** drücken. Die Geschwindigkeit reicht von 1× bis 8×. Ein Schritt entspricht einem Signal. Die Darstellung verdichtet lange Pausen. Die Uhr zeigt die Originalzeit in Berlin. Der Stundenbalken zeigt den ganzen gewählten Tag. Gold kennzeichnet Stunden mit Auffälligkeiten. Ein Klick springt zum letzten Signal dieser Stunde. Der Schieber und die Liste erlauben Einzelschritte.
4. Bei Ereignis 27 sind um 17.40 Uhr eine Freigabe und ein Doppelsignal zu sehen. Bis dorthin gibt es sieben Freigaben, eine Ablehnung und ein Doppelsignal. Die letzte Messung von acht Personen stammt von 16.35 Uhr. Der Zähler ist kein hochgerechneter aktueller Wert. Ein leeres Messfeld bedeutet unbekannt.
5. Mit **Zum Ende** aufholen und **Vergleich starten**. Die beiden Instanzen verarbeiten die Tarifproben im Hintergrund. Das Ergebnis enthält beobachtete Entscheidungen, A, B und deren Übereinstimmung. **Bericht speichern** exportiert diesen Prüfauftrag. Details und alternative Managerpfade stehen im [Vergleich](vergleich313.md).

## Standortwechsel und Beobachtung

Bei einem Standortwechsel leert der Zwilling Zeit, Zählwerte und Bericht. Wiedergabe, Archiv und Vergleich werden nach einer bestätigten Antwort für das gewählte Studio wieder verfügbar. Der Bericht gehört zum letzten abgeschlossenen Prüfauftrag dieses Standorts. `node tests/browser/standort347.js` prüft die Anzeige isoliert mit synthetischen Antworten.

Im Labor zählt erst die tatsächliche Leserprüfung. Scheitert bereits die Kartenausgabe, bleibt das im Spielverlauf sichtbar und erzeugt keine Leserablehnung. Bei `foreign` gilt ausschließlich die Aufnahmeeinstellung am prüfenden Leser. Eine dort unbekannte Karte erscheint ohne Alias und mit unbekanntem Profil. Weder der Tarif noch das Pseudonym des anderen Studios werden übernommen.

Die Kursfolge unterscheidet bestätigte Plätze, Wartelistenanmeldungen und Absagen. Für ältere Spielantworten ohne eindeutiges Buchungsergebnis zeigt der Zwilling eine Aktualisierung. Bei mehr als 2.000 lokalen Eingängen bleiben die jüngsten 2.000 in Eingangsreihenfolge erhalten, auch wenn ein Zeitsprung die Grenze in einer einzigen Gruppe überschreitet.

## Aufzeichnung

Der Zwilling ist anfangs ausgeschaltet. Unter **Kanäle & Eingang** eine Auswahl speichern und anschließend **Spiegelung starten**. Ohne einen gesonderten externen Schlüssel werden Ereignisse aus dem lokalen Spielverbund beobachtet. Die Anzeige aktualisiert sich etwa alle 1,8 Sekunden. Im Schalter **Nur Eingang & Zähler** sind Zutritt, Durchgang und Personenzähler enthalten. Auch den Sensor bzw. den Zähler selbst im Spiel aktivieren. Der Filter im Zwilling aktiviert keine Spielereignisse.

Das Schließen eines Fensters stoppt die Aufzeichnung im Server nicht. Mit **Spiegelung stoppen** wird sie für diesen Standort beendet. Während der Wiedergabe bleiben Neuzugänge im Hintergrund. **Zum Ende** aktualisiert den Ausschnitt. Bei einer zwischenzeitlichen Änderung kann der Server die Übernahme eines alten Entwurfs ablehnen. In diesem Fall erneut öffnen und prüfen. Nach dem Serverneustart bleiben Verlauf und Kanalauswahl erhalten, Aufnahme und externer Schlüssel sind aus.

### Kanalübersicht

Jeder dieser 16 Kanäle ist einzeln je Standort schaltbar. Der lokale Beobachter erfasst ausgewählte bestätigte Abläufe. Der Eingang akzeptiert dieselben Kategorien von vorbereiteten Testquellen. Die Liste beschreibt den Datenvertrag. Für proprietäre Gegenstellen wird ein geeigneter Übersetzer benötigt.

| Kennung | Beispiele für Signale |
| --- | --- |
| `access` | Leserfreigabe, Ablehnung, offene Prüfung |
| `passage` | Ein- oder Ausgang, Doppeldurchgang, unsicherer Hinweis |
| `counter` | Personenmessung mit Erfassungszeit |
| `epassi`, `wellpass` | Verknüpfung, Check-in und Partnerergebnis. Mehrere Antworten pro Besuch sind möglich |
| `payment`, `sepa` | Bezahlstatus, Erstattung, Mandat, Lastschrift, Rückgabe |
| `finance` | Entwurf, Mitteilung und Ausgleich |
| `mail`, `app` | Eingang, Antwort, Mitgliederanfrage, Training, Datenschutzvorgang |
| `equipment` | Defekt, Verschmutzung, Sperre und Freigabe |
| `case` | Meldung, Überprüfung und Abschluss |
| `courses` | Buchung, Warteliste, Storno |
| `studio` | Mitglied und Vertrag |
| `world` | Ankunft, Bereichswechsel, Umkleide und Ausgang der simulierten Gäste |
| `other` | Weitere normierte Statusmeldungen |

Die Aufnahmeauswahl gilt für neue Ereignisse aus Labor und Eingang. Beim Import kann eine archivierte Schicht auch bei abgeschalteter Aufnahme komplett eingelesen werden. Anzeige und Vergleich können unabhängig nach Quelle und Kanal gefiltert werden. Der Export enthält immer das gesamte Standortarchiv. Quellen sind **lab** für den Verbund, **feed** für lokale Adapter und **demo** für die Beispieltage.

## Lokalen Adapter ausprobieren

Der Server lauscht auf der numerischen Loopback-Adresse. Nach dem Start unter **Kanäle & Eingang** einen Schlüssel erzeugen. Das Fenster zeigt Adresse und einmalig den Schlüssel. Die Berechtigung gilt für genau einen Standort in diesem Serverprozess. Ein neuer Schlüssel, Widerruf, Speichern der Auswahl, Stoppen oder Neustart entzieht den alten Zugang. Den Schlüssel von Startadresse und Manageranmeldung getrennt halten.

Beim Test für Nord **Zutritt** und **Durchgang** aktivieren. In den folgenden Beispielen die Zahl 12345 durch die im Fenster angezeigte Portnummer ersetzen. Der Schlüssel wird im Terminal abgefragt. Er gehört nicht in die Befehlszeile oder die Protokolle.

**Windows im entpackten Hauptordner**

```powershell
.\runtime\python.exe -B scripts\twin_feed.py --port 12345 Beispiele\Eingang-Nord.json
```

**Linux x64 im entpackten Hauptordner**

```sh
sh linux-python.sh -B scripts/twin_feed.py --port 12345 Beispiele/Eingang-Nord.json
```

Die erste Lieferung übernimmt drei Signale. Die Wiederholung derselben Datei meldet drei Dubletten. Der Simulator bucht dabei keinen Gast ein. Für einen fortlaufenden Test den Dateinamen durch `-` ersetzen und je Zeile ein vollständiges JSON-Paket einspeisen. Den Schlüssel ausschließlich im kurzlebigen Adapterprozess über `SHAPEMYGYM_TWIN_KEY` setzen. Der Helfer beendet sich bei einem Fehler. Die Quelle muss unbestätigte Pakete selbst mit unveränderten Ereignis-IDs vorhalten.

### HTTP-Vertrag

`POST /twin/v1/events` mit `Authorization: Bearer <Schlüssel>` und `Content-Type: application/json`. Nur über den angegebenen lokalen Port, mit passendem Host, ohne Browser-Origin, mit genau einer Inhaltslänge und ohne Transfer-Encoding. Kein Zugriff aus der eigenständigen Verwaltung. Je Paket 1 bis 100 verschiedene Signale, insgesamt höchstens 65.536 Byte. Der vollständige Vertrag steht in **docs/Zwilling-Eingang.schema.json** und der Validator in **app/twin.py**. Beispiel mit einem Signal folgt.

```json
{
  "format": "shapemygym.stream/1",
  "site": "Nord",
  "events": [{
    "id": "00000000000000000000000000000139",
    "at": "2026-12-27T06:02:00Z",
    "channel": "access",
    "event": "granted",
    "profile": "monthly",
    "alias": "51b38820b13cb4438372ee66",
    "value": 0,
    "source": "feed"
  }]
}
```

- **id** umfasst 32 kleine Hexzeichen. Für jedes neue Ereignis eine zufällige Kennung erzeugen und bei Wiederholungen beibehalten. Im Archiv gelten identische Einträge nur einmal. Dieselbe Kennung mit anderem Inhalt wird abgelehnt. Die Grenze der Dublettenprüfung ist der vorhandene Archivbestand.
- **at** ist ein gültiger UTC-Zeitpunkt im Sekundenraster mit Z. Bei manuellen Lesertests ist die eingestellte Tarifzeit des Lesers maßgeblich. Automatische Besuche verwenden die simulierte Spielzeit. Gleichzeitige Ereignisse behalten ihre Eingangsreihenfolge.
- **profile** kann unknown, monthly, flex, u18, ten, epassi, wellpass, day oder week sein. **alias** bleibt leer oder enthält 24 kleine Hexzeichen. Ein vorgelagerter Adapter erzeugt zweckgebundene Pseudonyme. Keine Mitgliedsnummern einsetzen. Die Spielwelt verwendet je Start und Standort einen eigenen Zufallswert zur Pseudonymbildung.
- **value** ist normalerweise die Zahl 0. Nur bei einem Personenzähler ist eine ganze Zahl zwischen 0 und 5.000 zulässig. Keine Geldbeträge, Nachrichteninhalte oder Kameradaten. Zusätzliche Felder, unbekannte Zustände und doppelte JSON-Schlüssel führen zur Ablehnung. Das Eingangsformat erwartet **feed**.
- Bei Erfolg liefert HTTP 200 die Zahlen `inserted` und `duplicates`. Bei 400 Daten, Kanal oder Archivfüllung prüfen. 403 bedeutet fehlende Berechtigung, 409 einen Konflikt, 413 eine unzulässige Länge und 415 den falschen Inhaltstyp. Die Annahme eines Pakets ist keine Zutrittsentscheidung.

## Speicher und Rückweg

Die zwei Archive liegen neben der jeweiligen Spielstanddatei, beispielsweise **spiel-1.Nord.mirror.json**. Beschädigte Archivdateien sperren die Spiegelansicht, bis die Datei geprüft ist. Bei geschlossenem Server die defekte Datei separat aufbewahren und eine geprüfte Sicherung über die Oberfläche einlesen. Nur die Testleitung soll Zugriff auf den lokalen Rechner haben. JSON-Dateien und heruntergeladene Berichte sind unverschlüsselt. Zeit und Pseudonym können zusammen Personenbezug haben.

1. **Ereignisse exportieren** erzeugt `shapemygym.stream/1`. Vor dem Einlesen erfolgt eine Vorschau mit Anzahl neuer und vorhandener Kennungen. Widersprüche verwerfen den gesamten Import.
2. **Zwilling sichern** erzeugt `shapemygym.mirror/1` mit Standort, Verlauf, Kanälen und SHA-256 über den kanonischen JSON-Inhalt. Die Prüfsumme dient der Beschädigungserkennung. Zugangsschlüssel, aktive Aufnahme, Vergleichsergebnis und Rücksprung werden ausgelassen.
3. Für eine Wiederherstellung Spiegelung stoppen und **JSON wählen**. Standort und Prüfsumme müssen stimmen. Erst nach Bestätigung ersetzt die Sicherung den Bestand. Die Aufnahme bleibt aus. Beim Leeren und Ersetzen entsteht ein eigener Rücksprung unter **.mirror.before**. **Vorigen Stand holen** tauscht den letzten Rücksprung mit dem Archiv. **Restlos löschen** entfernt den Rücksprung und leert das aktive Archiv. Manuelle Kopien und Downloads müssen separat verwaltet werden. Die Funktion ist keine forensische Datenlöschung.
4. Maximal 2.000 Ereignisse je Standort. Die Laboraufzeichnung verdrängt die ältesten Eingänge. Überläufe und Speicherfehler erscheinen während der aktuellen Sitzung als Verlustzähler. Import und externer Eingang lehnen Überfüllung ab. Der Verlauf eignet sich für begrenzte Testreihen. Die Datenbanksicherung der drei Kernmodule enthält den Spiegel nicht.

## Ausbau zur realen Schnittstelle

Für Kimaldi und jede weitere Gegenstelle ist eine einzige autoritative Verarbeitung vorgesehen. Die bestehende Freigabe oder Zahlungsantwort bleibt vollständig beim zuständigen Dienst. Ein separater, berechtigter Adapter übernimmt nur bestätigte Signale, entfernt Personenbezug so weit möglich, vergibt stabile Ereigniskennungen und liefert eine Kopie an den lokalen Eingang. Keine echten QR-Inhalte, Ausweisnummern, Namen, E-Mails, Zahlungsbelege oder Videobilder übertragen. Die Testquelle steuert weder die Tür noch Partnersysteme. Das Konzept setzt keine zweite Zieladresse im Leser voraus.

Für produktive Daten fehlen unter anderem geräte- und firmwarebezogene Freigaben, kundenseitig geprüfte Datenzuordnungen, ein abgestimmtes Löschkonzept, belastbare Nachlieferung und ein kontrollierter Betrieb des Adapters. Das Paket enthält einen lauffähigen lokalen Empfänger, einen Dateisender und einen fortlaufenden Zeileneingang. Die reale Partneranbindung ist offen. Der Zwilling stellt einen Ereignisverlauf dar. Er rekonstruiert aus Zutritten keine Wege oder Trainingsübungen realer Gäste.

## Abnahme wiederholen

```sh
sh linux-python.sh -B -m unittest -v tests.test_twin313 tests.test_facility313
sh linux-python.sh -B scripts/twinprobe313.py
sh linux-python.sh -B scripts/twin_compare.py Beispiele/Zwilling-Nord.json
```

Alle Proben starten lokal. Automatische Prüfläufe verwenden temporäre Testdaten. Die Referenz läuft standardmäßig in einer weiteren Instanz derselben Version. Für eigene Vergleiche gelten die Hinweise im Kapitel [Zwei Manager](vergleich313.md).
