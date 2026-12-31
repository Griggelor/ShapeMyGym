# ShapeMyGym · Verarbeitung von Hinweisfotos

Ein Mitglied möchte melden, dass die linke Pedale am Ergometer wackelt. Über **Hinweis** schickt es die Gerätebezeichnung, eine kurze Beobachtung und auf Wunsch ein Bild an sein Studio. Die Meldung landet im Posteingang des Managers, auch im personalfreien Betrieb. Die Zuständigen prüfen sie und entscheiden über Aufgabe, Gerätesperre und Antwort. Das Bild löst keine dieser Aktionen von selbst aus.

Die [Anleitung für Mitglieder und Studioteam](hinweis314.md) beschreibt die Bedienung und die Unterschiede zwischen Offline-Demo, Browser, [Android-Pilot](android311.md) und [iOS-Pilot](ios311.md). Im Labor nur synthetische Testbilder verwenden. Ein Beispiel für eine Kameraprobe ist eine auf Papier gezeichnete Pedale.

## Zugriff und Aufbewahrung

| Wer oder was | Welche Daten sichtbar sind |
| --- | --- |
| Mitglied | Nur im eigenen Konto und nur für die gewählte Meldung. Dieselbe E-Mail-Adresse in einem anderen Konto genügt nicht. |
| Studioleitung | Lesen und Löschen im berechtigten Standort. |
| Service | Lesen und Löschen bei neuen Eingängen sowie bei unbesetzten oder selbst übernommenen Aufgaben. Nach einer Übergabe prüft der Manager die Zuständigkeit bei jeder Anfrage erneut. |
| Technik, Finanzen und andere Mitglieder | Kein Fotozugriff über die jeweiligen Konten. |
| Listen und Postfachübersicht | Nur ein Vermerk am berechtigten Eintrag. Der Einzelabruf ist separat geschützt. |
| Digitaler Zwilling | Bei aktivem App-Kanal ein Meldungssignal, ohne Bild oder Nachrichtentext. Ein identischer erneuter Sendeversuch erzeugt kein zweites Signal. |
| Diagnose und Änderungsprotokoll | Keine Fotodaten. Das Änderungsprotokoll vermerkt unter anderem Konto, Standort, Zeitpunkt, Aktion und Eintragsnummer. |
| Persönliche Datenauswahl der App | Die vorhandenen Bereiche Profil, Verträge, Buchungen und Training enthalten keine Postfachfotos. |
| Vollständige Sicherung des Managers | Enthält gespeicherte Bilder und Betreiberprofile. Ein älterer Sicherungsstand kann entfernte Bilder wiederherstellen. |

Der Manager speichert Bild und Nachricht in einer Transaktion. Die Bilddaten liegen getrennt vom Nachrichtentext in der lokalen SQLite-Datenbank. Das Paket verschlüsselt sie auf dem Datenträger nicht selbst. Zugriff auf Datenordner und Sicherungen entsprechend beschränken. Die Obergrenzen im Labor gelten für gleichzeitig gespeicherte Bilder. Pro Mitglied sind acht, pro Standort insgesamt 24 möglich. Ist eine Grenze erreicht, wird der gesamte Sendeversuch zurückgewiesen. Das Mitglied kann das Bild entfernen und den Text einreichen.

Die Löschung entfernt die Bilddaten aus dem aktiven Bestand und gibt den Platz im Kontingent frei. Bereits geladene Ansichten, Kopien, Datenbankreste und alte Sicherungen können das Motiv weiterhin enthalten. Es gibt keine automatische Löschfrist oder garantierte Vernichtung aller Kopien. Für echte Kundendaten sind ein eigenes Schutz- und Löschkonzept sowie eine Betriebsfreigabe erforderlich.

## Schnittstelle

[Mitglieder-App.openapi.json](Mitglieder-App.openapi.json) beschreibt die 18 bisherigen Wege in Version 1.3.0. Der Protokollwert im JSON bleibt `version=1`. Die Erweiterungen für [Betreiberprofile](marke314.md) und Bilder sind optional. Streng nach Schema 1.2.0 prüfende Clients vor der Nutzung dieser Felder aktualisieren. Die bisherige Standardantwort ohne Sonderprofil und ohne Bilder bleibt erhalten.

| Aufruf | Verhalten |
| --- | --- |
| `POST /v1/message` beziehungsweise `member.message` | Zusätzlich zu `version`, `topic`, `subject`, `body` und `request_id` ist ein Objekt `photo` möglich. Für Zutritt gilt `other`, für Gerät `device`, für Räume `complaint`. Folgemeldungen enthalten nur Text. |
| `POST /v1/home` und `POST /v1/inbox` | Ein Eintrag mit Bild enthält `photo=true`. Ohne Bild fehlt das Feld. Abrufe ohne Bildanforderung enthalten keine Hinweisfotos. |
| `POST /v1/inbox` beziehungsweise `member.inbox` | Mit `{"version":1,"id":42,"photo":true}` zur eigenen Meldung Nummer 42 liefert die App-Schnittstelle zusätzlich `image` als PNG-Datenadresse. |
| `ops.photo` | Mit `{"id":42}` erhält das berechtigte Team `id` und `image`. Es gibt keine öffentlich abrufbare Datei. |
| `ops.removePhoto` | Mit `{"id":42,"confirmed":true,"request_id":"beispiel-314-entfernen"}` löscht das berechtigte Team nur das Bild. |

Für jede neue schreibende Aktion eine neue Vorgangskennung verwenden. Bei einer Wiederholung dieselbe Kennung und denselben Inhalt verwenden. Ein erfolgreicher zweiter Versuch liefert die ursprüngliche Quittung mit `duplicate=true`. Ein abweichender Inhalt mit derselben Kennung wird abgelehnt. Selbst nach der Löschung stellt eine Wiederholung der ursprünglichen Nachricht das Bild nicht wieder her.

Das kleine Testbild im folgenden Beispiel enthält genau zwei Pixel, rot und grün.

~~~json
{
  "version": 1,
  "topic": "device",
  "subject": "Ergometer 2",
  "body": "Die linke Pedale wackelt.",
  "request_id": "beispiel-314-hinweis",
  "photo": {"width": 2, "height": 1, "rgb": "_wAAAP8A"}
}
~~~

Der Client passt das Motiv proportional in 320 × 240 oder 240 × 320 Pixel ein. `width` und `height` sind positive Ganzzahlen. `rgb` enthält je Pixel drei Bytes für Rot, Grün, Blau in Zeilenreihenfolge, kodiert als URL-sicheres oder klassisches Base64. Die Länge ist exakt `width × height × 4` Zeichen. Für die App empfiehlt sich URL-sicheres Base64, damit JSON-Encoder Schrägstriche nicht zusätzlich maskieren. Der Manager akzeptiert ausschließlich die drei Bildfelder. Er erhält weder die ursprüngliche Bilddatei noch einen Dateipfad und erzeugt das angezeigte PNG selbst.

Am separaten App-Port darf `/v1/message` insgesamt maximal 344.064 Byte UTF-8-JSON umfassen. Für die übrigen Anfragen bleiben es 32.768 Byte. Fehler 413 meldet eine unzulässige Anfragelänge. Fehler 403 verweigert fremde Postfächer. Fehler 400 kann unter anderem ein ungültiges Bild, erschöpften Speicherplatz oder ein zwischenzeitlich entferntes Foto anzeigen.

## Reproduzierbar prüfen

Im entpackten Paket von dessen Stammverzeichnis aus starten.

~~~sh
sh linux-python.sh -B -m unittest -v tests.test_message_photo314
sh linux-python.sh -B scripts/hinweis314.py
~~~

Unter Windows anstelle von `sh linux-python.sh -B` die mitgelieferte `runtime\python.exe -X utf8 -B` verwenden.

Die sieben Modultests prüfen unter anderem ungültige Formate, Hochformat, PNG-Inhalt, Rollenwechsel, Quoten, gleichzeitige Wiederholungen und die Trennung von Diagnose und Bild. Die zweite Probe startet Simulator und Manager lokal in einem temporären Verzeichnis. Sie überträgt 230.400 synthetische RGB-Bytes, prüft das öffentliche Betreiberprofil, Zugriffsgrenzen, Postfächer und den Zwilling, spielt eine Sicherung zurück und wiederholt die Löschung. Es sind weder externe Partnerzugänge noch Kamerageräte erforderlich.

Für das [lokale HTTPS-Profil](app310.md) kann die zweite Probe zusätzlich `--trust PFAD_ZUM_TESTZERTIFIKAT` verwenden. `--schema` aktiviert eine weitere Prüfung in einer Entwicklungsumgebung mit `jsonschema`. Diese Tests decken den Weg zum Manager ab. Kamerafreigaben, Systemdialoge, Abbruch, erneute Aufnahme und die Vorschau auf einem echten Gerät separat prüfen.
