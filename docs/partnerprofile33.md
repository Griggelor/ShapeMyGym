# Partnerprofile im Manager 0.4.0

[Neue Abläufe und Protokollvergleich ab 3.4](protokolle34.md) · [Wellpass-Testkarten](wellpass34.md) · [Zahlungskorrekturen](mollie34.md) · [Kapri-Prüfstand](kapri34.md)

**Was lässt sich heute wechseln?** Ein und derselbe Manager kann die lokale Partnersimulation oder ausgewählte externe Testdienste ansprechen. Die Zahlung per Karte oder PayPal und die Wellpass-Verknüpfung samt Eintritt laufen in diesen beiden Profilen durch dieselben Fachadapter. Das Spiel hat zusätzlich eine eigene Steuerverbindung. Sie versorgt die Welt mit Zeit, Ausfällen, Musterkonten und Testfällen. Die Produktionsfreigabe steht aus.

## Start und Datenbestand

| Ziel | Windows 11 x64 | Linux x64 |
|---|---|---|
| Ganze Spielwelt mit Zeitraffer | Zuerst `08_Simulator_Server.cmd`, dann `09_Manager.cmd` | `sh Simulator_Server.sh` und `sh Manager.sh` |
| Eigenständiger Manager mit lokalem Partnerdienst | `11_Manager_Partnerprofil.cmd` | `sh Manager_Partnerprofil.sh` |
| Derselbe Manager mit externem Testzugang | `09_Manager.cmd --profil Anbindungen\Anbietertest.json` | `sh Manager.sh --profil Anbindungen/Anbietertest.json` |

Den lokalen Versuch kannst du direkt nach dem Entpacken starten. Die Auswahl erfolgt beim Programmstart. Zum Wechsel den Manager mit Strg+C beenden und mit dem gewünschten Profil neu starten. In der Oberfläche stehen der Modus und die am gewählten Standort aktiven Dienste. Die Anmeldungen, Zahlungsversuche und Zuordnungen bleiben je Umgebung getrennt. Das Labor kann keine HTTPS-Verbindung zu den Anbietern aktivieren.

**Lokal ausprobieren.** Mit 11 als Leitung in Nord anmelden. Unter Finanzen die offene Tageskarte über 9,90 € wählen. Zahlung per Karte starten und unter Zahlungen den Status abfragen. Die Forderung bleibt zunächst offen. **Testzahlung auslösen** veranlasst den Testdienst, die Zahlung zu bestätigen. Eine Rückmeldung mit der Zahlungs-ID stößt die erneute Abfrage an. Erst jetzt wird der Betrag gebucht. Am zweiten Standort den unveränderten Stand prüfen. Unter Zutritt mit Vertrag #6 die [Wellpass-Probe](wellpass34.md) durchführen.

**Welchen Test brauche ich?** Für Störungen, Mahnwesen nach Rückgabe, Videoereignisse, eigene Prüfsequenzen und automatische Regressionen mit allen 80 Standortläufen die Spielwelt verwenden. Für die Anbindung eines Managers ohne Spieluhr den Start mit Profil verwenden. Dieser nutzt die reale Ortszeit des Rechners in der Zeitzone Berlin. Die virtuelle Tür bleibt ein Testleser. Eine positive Entscheidung übermittelt keinen Schaltbefehl.

## Die Grenze zwischen Spiel und Partner

| Funktion | Im Studio-Labor | Im direkten Partnerprofil | Noch zu prüfen |
|---|---|---|---|
| [Wellpass](wellpass33.md) | Anmeldung, App-Nachweis, Zutritt, Störprofile | Konto, Zutritt, Kartenabgleich und Leistungsenden über denselben Client lokal oder per HTTPS an EGYM Test. Extern keine Simulation des App-Check-ins. | Freigeschaltete Studios, TAN, Test-App und Fallprüfung beim Anbieter |
| [Mollie](mollie33.md) | Testzahlungen, Wiederzustellung, Ausfall, Erstattung und Rückgabe | Auftrag, Checkout, Status, klassische Rückmeldung, Korrekturabgleich und lesende Mandatsprüfung. Externe Testzahlungen nur per PayPal oder Kreditkarte. | Tatsächlicher Checkout, Webhook-Zustellung und vollständiger Finanzabgleich |
| Epassi / Hansefit | Lokale Regeln, Modellnachweis und Monatsvergleich | Lokal mit Magicline-Referenzformat, extern gesperrt | Zugelassener deutscher Integrationsweg mit Spezifikation und Zugang |
| [Kimaldi Kapri Online](kapri33.md) | Synthetisches Lesegerät | Testnachrichten im dokumentierten CLOUD-Format. HTTP-Empfang separat geprüft. | Konkretes Modell, Firmware, Kontaktbelegung, Antwortverhalten und Geräteabnahme |
| SEPA, Video, Mahnung | Modellierte Rückgabe, Messsignal, fachliche Klärung und Mahnentwurf | Keine Bankausführung, Videoverarbeitung oder echte Zustellung | Bankformat und Vertrag, Messsystem und Versanddienst |
| Zeit und Ausfälle | Labornachrichten auf dem Rechner | Im lokalen Profil lassen sich Zahlungen auslösen und Testnachweise erzeugen. Das externe Profil verweigert diese Befehle. | Kein externer Dienst muss die Spielsteuerung kennen. |

Die [Partnerbedingungen von Epassi, Abschnitt 9.3](https://epassi.de/partner/avb/) nennen Daten für den personallosen Zugang. Daraus ergeben sich noch keine für dieses Studio freigegebenen API-Aufrufe. Die eigenen Laboradressen `/v1/exchange`, `/v1/outcome` und `/v1/prepare` gehören ausschließlich zur Simulation. Die [OpenAPI-Datei](Partner-Labor.openapi.json) beschreibt die lokalen Testprofile.

## Einen autorisierten Anbietertest vorbereiten

Die mitgelieferte Datei `Anbindungen/Anbietertest.json` aktiviert beide Testdienste für Nord. Sued ist absichtlich deaktiviert. Erstelle für einen eigenen Versuch eine Kopie. Nur tatsächlich freigeschaltete Testanbieter eintragen. Im Beispiel wird allein Mollie für Nord angefordert.

```json
{
  "version": 1,
  "mode": "sandbox",
  "sites": {
    "Nord": ["mollie"],
    "Sued": []
  }
}
```

Schlüssel stehen ausschließlich in den Umgebungsvariablen des gestarteten Prozesses. Die JSON-Datei enthält keine Geheimnisse. Schlüssel, Startadressen und Test-TANs weder in Berichte noch in Git übernehmen. Die folgenden Werte für jeden aktivierten Standort separat setzen. Für Sued `NORD` durch `SUED` ersetzen.

| Variable | Bedeutung |
|---|---|
| `SHAPEMYGYM_NORD_MOLLIE_TEST_KEY` | Mollie-Schlüssel für das Testkonto mit Präfix `test_` |
| `SHAPEMYGYM_NORD_MOLLIE_REDIRECT_URL` | Eigene HTTPS-Rückkehrseite des Betreibers |
| `SHAPEMYGYM_NORD_MOLLIE_WEBHOOK_URL` | Eigene HTTPS-Adresse für klassische Zahlungsrückmeldungen. Der Betreiber stellt den öffentlichen Eingang bereit. |
| `SHAPEMYGYM_NORD_WELLPASS_TEST_KEY` | Eigener freigeschalteter Testschlüssel für diesen EGYM-Standort |

Für deaktivierte Anbieter wird keine Variable benötigt. Fehlende Schlüssel und ungültige Einstellungen führen zum Startabbruch. Die Adressen der Test-APIs sind fest auf `api.mollie.com` und `mms.api.ed.ts.egym.coffee` begrenzt. Es erfolgt keine automatische Umleitung oder Wiederholung. Für Mollie werden Testschlüssel und die Modusangabe der Antwort geprüft. Bei EGYM bestimmt die gewählte Testumgebung den Zielserver. Die lokale Formatprüfung kann die Berechtigung eines Schlüssels nicht feststellen.

Der Manager legt im externen Profil einen leeren, separaten Testbestand an. Beim ersten Start als Leitung ein Kennwort festlegen. Danach ausschließlich freigegebene synthetische Testpersonen und Verträge anlegen. Ein lokaler Test braucht keine Schlüssel. Im externen Test können freigegebene Anfragen das Testsystem des Anbieters verändern. Eine EGYM-Zutrittsprüfung kann dort einen Testbesuch auslösen. Dazu sind die Bedienhinweise in [Wellpass](wellpass33.md) und [Mollie](mollie33.md) zu beachten.

## Eingang für klassische Zahlungsrückmeldungen

Ohne Zusatzoption erfolgt der externe Abgleich über **Status abrufen**. Für eine Prüfung hinter einem eigenen HTTPS-Eingang kann der Betreiber im Testprofil einen dedizierten lokalen Empfangsport aktivieren. Beispiel in PowerShell im entpackten Ordner.

```powershell
.\09_Manager.cmd --profil Anbindungen\Anbietertest.json --webhook-port 18731
```

Der Empfänger bindet ausschließlich an `127.0.0.1`. Für Nord ist das lokale Ziel `POST /payments/webhook/Nord`, für Sued entsprechend `/payments/webhook/Sued`. Der vorgeschaltete Dienst muss den festen Ziel-Host einschließlich Port setzen, die Formularlänge mitgeben und nur die zugehörige Route weiterreichen. Die Browseroberfläche und die Laborverbindung bleiben privat. Das Paket stellt keinen öffentlichen HTTPS-Server bereit. Ein vorgeschalteter Dienst muss die Anfragerate begrenzen.

Das Formular enthält genau ein Feld `id=tr_…`. Eine Meldung kann keine Buchung vorgeben. Nur bei einer bekannten Zuordnung am richtigen Standort folgt für offene oder bezahlte Vorgänge eine Abfrage des zuständigen Anbieterkontos. Das Ergebnis muss zu Zahlungs-ID, Währung, Betrag, Beleg, Referenz, Methode und Testmodus passen. Der Anschluss antwortet bei Erfolg mit 200, bei ungültiger Nachricht mit 400, bei unbekannter Zuordnung mit 404 und bei gescheitertem Abgleich mit 503. Eine Wiederholung für eine bereits verbuchte Zahlung löst keine weitere Buchung aus. Bei nachträglichen Korrekturen prüft der Manager [Liste und Einzelbeträge](mollie34.md).

**Unterbrechung.** Der Auftrag wird vor dem POST lokal gespeichert. Bei einem Verbindungsverlust keine neue Zahlung auslösen. Die letzte Antwort prüfen. Falls die Kennung fehlt, im Anbietertest die Zahlungs-ID aus dem Test-Dashboard eingeben. Nur eine passende GET-Antwort kann die offene Zuordnung herstellen. Wenn der POST nie beim Anbieter ankam, kann die Nachprüfung ohne Kennung eine manuelle Klärung erfordern. Die Testversion besitzt keine dauerhafte Zustellwarteschlange. Beim Wellpass-Check-in kann ein Prozessabbruch nach externer Bestätigung die manuelle Abstimmung erfordern.

## Daten, Nachweise und Freigabe

- Das Spiel liegt unverändert unter `daten/Labor3`. Der direkte Start verwendet `daten/Partnerprofile/local` oder `daten/Partnerprofile/sandbox`. Vor einer Sicherung die Anwendung schließen. Im lokalen Profil den gesamten Ordner mit beiden SQLite-Dateien kopieren. Für den Rückweg eine getrennte Kopie mit identischer Konfiguration verwenden. Das Datenbankmerkmal `profile.v1` verhindert einen Wechsel zwischen diesen Profilen innerhalb einer Datenbank.
- `tests/test_partner_equivalence.py` vergleicht vier Anfragen mit echten lokalen Antworten und vor der Netzwerkübertragung abgefangenen Testanfragen. Geprüft werden Methode, Pfad, Name des Authentifizierungsheaders, Idempotenzkennung und strukturierter Inhalt. Betreiberadressen und geheime Werte unterscheiden sich. Der Test belegt die Gleichheit dieser ausgewählten Anfragen. Es gab keinen Kontakt mit einem echten Partnerkonto.
- `tests/test_partner_manager.py` prüft Rollen, gleichzeitige Aufträge, Wiederanlauf, extern vergebene Kennungen, Widerruf eines Checkout-Links, Profiltrennung, Webhook-Wiederholung und Zuordnungsfehler. `tests/test_partner_https.py` verwendet lokale Antworten für die Transportschicht.
- Für den nächsten Manager-Entwicklungsstand die Adapter und die getrennten Profile beibehalten. Eine Produktionsfreigabe braucht je Dienst nachgewiesene Vertrags- und Fehlerfälle, reale Abnahmen, geschützte Schlüsselverwaltung, verlässliche Wiederanläufe sowie eine unabhängige Prüfung von Zugriff, Datensicherung und Betrieb. Das Hinzufügen einer Live-URL genügt nicht.
