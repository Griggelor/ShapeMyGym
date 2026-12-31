# ShapeMyGym 3.16 · Optionale HTTPS-Testmeldungen

**Standardmäßig aus.** Der [Alarmempfänger](alarm316.md) bleibt im Testverbund aktiv. Die zusätzliche Weiterleitung läuft als eigener Prozess und benötigt ein ausdrücklich freigegebenes HTTPS-Testziel. Der Verbund startet sie nie automatisch. Die vorliegende Probe hat nur einen temporären Empfänger auf demselben Linux-Rechner angesprochen. Ein externer Dienst, ein Telefon oder eine echte Bereitschaft wurden nicht erreicht.

## Voraussetzungen

1. Den Testverbund starten und die Verbindung des lokalen Alarmfensters überprüfen. Ausschließlich erfundene Testfälle verwenden. Wer die Weiterleitung einschaltet, sendet auch bereits offene Meldungen beider Übungsstandorte und des Servers.
2. Für den Test einen eigenen privaten Ordner außerhalb des entpackten Programms anlegen. Unter Linux den Ordner auf `0700` und die Datei auf `0600` setzen. Unter Windows nur dem vorgesehenen Dienstkonto Zugriff geben. Verknüpfungen vermeiden. Zugangsdaten gehören ausschließlich in die private Datei.
3. Das Ziel muss HTTPS mit gültigem Zertifikat, den beschriebenen JSON-Vertrag, einen Bearer-Token und den HTTP-Header `Idempotency-Key` unterstützen. Vor dem Versuch die Berechtigung und die Behandlung von Wiederholungen mit dem Betreiber des Testziels klären. Keine Produktivzugänge verwenden.

Die private Datei `melder.json` nach diesem Muster einrichten. Die Platzhalter funktionieren absichtlich nicht. Beide Werte nur durch die für den Versuch freigegebenen Angaben ersetzen.

~~~json
{
  "test": true,
  "url": "https://beispiel.invalid/test",
  "token": "ERSETZEN"
}
~~~

Die Adresse besteht aus HTTPS, Hostname, optionalem Port und festem Pfad. Benutzerangaben, Abfrageparameter und Fragmente sind gesperrt. Der Token umfasst 20 bis 512 Zeichen vor optionalen abschließenden Gleichheitszeichen. Zulässig sind Buchstaben des englischen Alphabets, Ziffern und `._~+/-`. Normalerweise gelten die Vertrauensanker der Laufzeit. Für einen privaten Testempfänger kann zusätzlich `ca` auf eine absolute PEM-Datei mit der freigegebenen Test-CA verweisen. Dann wird nur diese Zertifikatskette akzeptiert. Die Prüfung von Zielname und Zertifikat bleibt aktiv.

## Erst lokal prüfen

Im entpackten ShapeMyGym-Ordner ausführen. `--root` muss zum laufenden Alarmempfänger gehören. Der Testverbund verwendet `daten/Betrieb316`. Für die Konfiguration einen absoluten Pfad angeben.

~~~sh
sh linux-python.sh -B melder316.py --root daten/Betrieb316 --config "$HOME/ShapeMyGym-Testziel/melder.json"
~~~

~~~bat
runtime\python.exe -B melder316.py --root daten\Betrieb316 --config "%USERPROFILE%\ShapeMyGym-Testziel\melder.json"
~~~

Ohne `--send` liest das Werkzeug nur die Einstellungen und das lokale Alarmfenster. Die angezeigte Zahl umfasst aktuelle offene Testmeldungen, auch wenn sie schon übertragen wurden. Erreichbarkeit und Berechtigung am HTTPS-Ziel werden dabei nicht geprüft.

## Bewusst aktivieren

Nach Freigabe am Ende des passenden Befehls folgende Optionen ergänzen.

| Option | Wirkung |
| --- | --- |
| `--send --once` | Ein Durchgang mit höchstens acht fälligen Meldungen. Bei ausstehender Übertragung endet der Prozess mit Rückgabewert 1. |
| `--send` | Wiederholte Abfrage des lokalen Empfängers mit fünf Sekunden Pause. Mit **Strg+C** beenden. |

Nur einen Melder je Serverordner starten. Zum Wechseln von Ziel oder Schlüssel den laufenden Prozess beenden und die Konfiguration erneut prüfen. Für ein unabhängiges neues Ziel einen eigenen Testbestand verwenden.

## Daten und Zustellung

- Der Melder liest den aktuellen Stand über die geschützte lokale Schnittstelle `/board`. Er ruft keine Fallübernahme, Empfangsquittung oder Abschlussfunktion auf. Das Team bearbeitet den Fall weiterhin im Ferndienst.
- Nur Änderungen an wartenden Fällen und anstehenden Übergaben werden übertragen. Die lokale Kenntnisnahme im Alarmfenster ersetzt die Fallübernahme nicht. Eine inzwischen übernommene oder geschlossene Meldung wird beim nächsten Durchgang nicht mehr versendet. Zwischenstände können bei einer Unterbrechung entfallen.
- Jede Nachricht enthält nur `type` mit dem Wert `shapemygym.test.v1`, die pseudonyme Ereigniskennung `event`, den Standortcode `unit`, die feste Meldungsart `kind` und die Eskalationsstufe `level` von 0 bis 2. Die Codes A, B und S stehen für Nord, Sued und Server. Namen, Kontaktdaten, Originalfallnummern, Freitexte, Fotos, QR-Codes und lokale Startadressen fehlen.
- Die Ereigniskennung ergibt sich aus Standortcode, Fallkennung und Revisionsnummer. Sie wird auch als `Idempotency-Key` übermittelt. Nur HTTP-Antworten von 200 bis 299 zählen als technisch angenommen. Das belegt keine menschliche Kenntnisnahme. Ein Redirect wird nicht verfolgt.
- Das eigene Versandjournal `alarm/melder316.sqlite3` enthält Ereigniskennungen, Versuchszahlen und Wiederholungszeitpunkte. Eine bestätigte Revision bleibt nach einem Neustart erledigt. Nach einem Fehler steigt die Pause von fünf auf höchstens 300 Sekunden. Bei Antwortverlust oder Absturz zwischen Annahme und Speicherung kann dieselbe Nachricht nochmals eintreffen. Das Ziel muss Wiederholungen mit derselben Kennung zusammenführen.
- Das Journal gehört nicht zum Serverarchiv. Bei Verlust des Journals ist eine Wiederholung möglich. Bei Ausfall des lokalen Alarmempfängers gibt es keine neue Übersicht. Bei Ausfall des gesamten Rechners kann auch der Melder nicht senden. Für eine belastbare Bereitschaft bleiben unabhängige Überwachung, externe Zustellprobe und eine menschliche Reaktion erforderlich.

## Testnachweis

`sh linux-python.sh -B -m unittest -v tests.test_melder316` verwendet ausschließlich Wegwerfordner und HTTPS auf `127.0.0.1`. Die Probe prüft die explizite Aktivierung, die erlaubten Datenfelder, eine eigene Zertifikatskette, die Ablehnung einer falschen CA, eine nicht verfolgte Weiterleitung, HTTP 503, identische Wiederholungskennungen, Neustart und einen inzwischen geschlossenen Fall. Die lokale Kenntnisnahme bleibt unverändert.
