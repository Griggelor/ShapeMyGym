# ShapeMyGym 3.14 · Hinweis mit Foto

## Der kürzeste Weg zur Meldung

Im unteren Menü der Mitglieder-App **Hinweis** öffnen. Das funktioniert auch ohne vor Ort anwesendes Personal. Die Studiohilfe auf der Startseite, am Ausweis und im Postfach führt zum selben Formular.

1. **Zutritt**, **Gerät** oder **Räume** auswählen. Bei Zutritt zeigt die App Hinweise zum gewählten Tarif. Bei Gerät und Räumen zusätzlich eine Bezeichnung oder einen Bereich eintragen.
2. Beobachtung auswählen und bei Bedarf ergänzen. Ein Beispiel ist „Laufband 1 ruckelt beim Start“. Keine Namen, Karten- oder Zugangscodes eintragen.
3. Auf Wunsch **Kamera** oder **Bild wählen** benutzen. Die Vorschau lässt sich ersetzen oder mit **Entfernen** verwerfen. Ein Hinweis ohne Bild funktioniert auch bei verweigertem Kamerazugriff.
4. In der verbundenen Testumgebung **Nachricht prüfen** wählen. Betreff, Text und Empfänger prüfen. Ein ähnlicher offener Betreff führt auf Wunsch ins Postfach. Mit Bild ist eine zusätzliche Bestätigung erforderlich. Erst **Im Studio einreichen** legt die Nachricht an.
5. Über **Post** den Vorgang öffnen. **Foto ansehen** ruft das Bild einzeln ab. **Foto ausblenden** entfernt es aus der Ansicht. Antworten des Teams erscheinen im selben Gespräch.

In der Offline-Demo stattdessen **Beispielbild testen** und **Demo-Vorschau** wählen. Die App zeichnet lokal eine fiktive Laufbandanzeige. Sie verschickt und speichert keinen Hinweis. Solange der Reiter offen ist, hat jede Kategorie ihren eigenen Entwurf. Beim Verlassen des Reiters gehen die Entwürfe verloren.

**Nur Übungsdaten und künstliche Motive verwenden.** Keine Personen, Ausweise, QR-Codes oder privaten Daten aufnehmen. In Duschen und Umkleiden ausschließlich Text verwenden. Die App erkennt sensible Bildinhalte nicht automatisch. Das Postfach wird nicht ständig überwacht. Bei akuter Gefahr den örtlichen Notruf nutzen.

## Was das Studio sieht

Die Meldung landet im Posteingang des gewählten Standorts. Dort kennzeichnet **Foto zum Hinweis** eine vorhandene Aufnahme. Die Liste enthält keine Bilddaten. Ein berechtigtes Teammitglied kann mit **Foto ansehen** das Bild zum ausgewählten Vorgang abrufen. Eine Zuweisung schränkt die Sicht des Service auf die jeweilige Zuständigkeit ein. Die Administration des Standorts behält Zugriff. Mitglieder können nur ihre eigene Meldung einsehen.

Die vorhandenen Arbeitsabläufe für Zuordnung, Aufgabe, Gerätestörung, Antwortentwurf, Prüfung, Freigabe und Abschluss bleiben zuständig. Ein Foto ist eine Beobachtung. Es sperrt weder ein Gerät noch eine Tür und ändert keinen Vertrag.

**Foto löschen** erfordert eine Bestätigung. Dabei bleibt der Text samt Verlauf erhalten. Nach dem Aktualisieren ist das Bild auch im Mitgliederpostfach nicht mehr verfügbar. Bereits geöffnete Ansichten, frühere Sicherungen und das Original auf dem Aufnahmegerät können es weiterhin enthalten. Der Abschluss eines Vorgangs löscht das Bild nicht. Im Testbetrieb sind acht Bilder pro Mitglied und 24 pro Standort möglich. Bei vollem Speicher das Bild im Entwurf entfernen und nur den Text einreichen oder das Team um Prüfung des Bestands bitten.

## Unterschiede zwischen den Geräten

| Umgebung | Eingabe | Verhalten |
|---|---|---|
| Browser mit Kamerafreigabe | Kamera mit Live-Vorschau, Aufnahme oder Abbruch. Alternativ Dateiauswahl | Die App fragt erst beim Antippen nach der Kamera, bevorzugt die Rückkamera und fordert kein Mikrofon an. Abbruch, Tabwechsel oder Ausblenden der Seite beenden den Videostream. |
| Browser ohne Live-Kamera-API | Systemauswahl mit Aufnahmewunsch, alternativ Datei | Je nach Gerät führt auch **Kamera** zur Dateiauswahl. |
| Offline-APK | Systemkamera und lokales Beispielbild | Verwendet das kleine Kameravorschaubild. Kein Galerieimport und kein Versand in dieser APK. |
| Android-Pilot mit Gerätebrücke | Systemkamera und Android-Bildauswahl | Die App wartet auf die Rückgabe des Systemdialogs. Erst das Prüfen und Bestätigen in der App ermöglicht das Einreichen. |
| iOS-Pilot | Dateiauswahl mit `capture="environment"` oder Bildauswahl | Das konkrete Auswahlmenü und die Freigabe hängen vom Betriebssystem ab. Gerätetest erforderlich. |

Der Systemdialog kann eigene Kopien auf dem Gerät anlegen. Eine App-Vorschau gibt darüber keine Auskunft. Auf Android bleibt die Rückgabe nach einer kurzen Pause für die Systemaufnahme möglich, solange dasselbe Formular geöffnet ist. Nach dem Verlassen des Formulars verwirft die App verspätete Antworten. Im iOS-Pilot beendet ein echter Wechsel der App in den Hintergrund die Sitzung. Der Entwurf geht dabei verloren.

## Bildaufbereitung

- Eine Bildbeilage pro Meldung. Die Browserauswahl unterstützt JPEG, PNG und WebP bis 12 MiB. Die App prüft die Dateisignatur. Sie verwirft dekodierte Bilder mit mehr als 36 Millionen Pixeln oder mehr als 12.288 Pixeln auf einer Seite.
- Die App verkleinert proportional auf höchstens 320 × 240 Pixel bzw. 240 × 320 Pixel im Hochformat. Kleine Vorlagen behalten ihre Maße. Die Vorschau zeigt die neu erzeugte Pixelkopie. Dateiname, Pfad, EXIF und GPS-Felder des Originals gehen nicht ans Studio. Informationen im sichtbaren Motiv bleiben erkennbar.

Die [technische Dokumentation](foto314.md) erläutert Transport, Zugriff, Speicherung und Sicherung. Die Felddefinitionen stehen in [Mitglieder-App.openapi.json](Mitglieder-App.openapi.json).

## Vom Testbild zur Meldung

Die beiden Bildschirmaufnahmen zeigen denselben lokalen Vorgang. Ein Testprogramm zeichnete eine fiktive Laufbandanzeige als 960 × 576-Pixel-JPEG. Die Mitglieder-App öffnete es über die Dateiauswahl und übermittelte 320 × 192 Pixel an den lokalen Testmanager. Im Posteingang des Service wurde die Aufnahme über den Einzelabruf geöffnet. Das Kennzeichen „Vorschau“ im Mitgliederportal bezeichnet die Browseransicht. Dort werden bestätigte Meldungen in der Testdatenbank gespeichert. Nur „Offline-Demo“ erzeugt ausschließlich eine lokale Vorschau.

## Wiederholbare Prüfung

Die Browserläufe verwenden temporäre Übungsdatenbanken. Unter Linux aus dem Paketverzeichnis einzeln ausführen und die angezeigte lokale Adresse öffnen, wenn kein Browserfenster startet.

```sh
sh linux-python.sh -B tests/browser/run.py --member
sh linux-python.sh -B tests/browser/run.py --device
sh linux-python.sh -B tests/browser/run.py --operations
sh linux-python.sh -B tests/browser/run.py --dialog
sh linux-python.sh -B tests/browser/run.py --pilot
```

Der Mitgliedertest verweigert zuerst die Kamerafreigabe und stellt dann nach Abbruch eine verspätete Freigabe nach. Er verwirft eine ungültige Bilddatei, skaliert ein künstliches 640 × 480-Pixel-Muster auf 320 × 240, entfernt und ersetzt es. Er prüft die Bestätigung, den Doppelklickschutz, die Einzelabrufe im Mitgliedskonto und Service sowie das Entfernen nach der Antwortfreigabe.

Der Gerätetest koppelt das mobile Browserfenster per Einmalcode, lädt ein synthetisches JPEG in die echte lokale Nachrichtenschnittstelle und liest das zurückgegebene PNG über das eigene Postfach. Der Pilotlauf prüft die Offline-Vorschau ohne Netz und Webspeicher, getrennte Entwürfe, Android-Rückgabe nach Pause, Abbruch, verspätete Antwort beim Kategorienwechsel und den Aufnahmewunsch des iOS-Formulars. Die beiden nachgebildeten Gerätebrücken übernehmen zusätzlich ein Hochformat aus der Bildauswahl. Der Test kontrolliert die Freigabe und den Nachrichteninhalt einschließlich 307.200 URL-sicherer Base64-Zeichen für 240 × 320 Pixel.

In Qt WebEngine unter Linux liefen die fünf Prüfgruppen mit 320, 395 und 1.440 Pixeln Fensterbreite. Pro Breite bestanden je 12 von 12 Prüfungen für Mitgliederkonto, gekoppelten Mobilbrowser, Studiobetrieb und Dialog sowie 28 von 28 für den gebündelten Pilot. Das sind 76 Prüfpunkte pro Breite. Für die Pilotläufe wurde das App-Bündel in einer separaten Arbeitskopie neu erzeugt.

Diese automatisierten Prüfungen ersetzen keine Tests mit physischen Android- und iOS-Geräten. Vor der Freigabe auf jedem Zielgerät die Freigabe erstmals erteilen, verweigern und widerrufen, Kamera und Bilderauswahl abbrechen, ein synthetisches Motiv im Hoch- und Querformat aufnehmen und die angezeigte Beilage im jeweiligen Testkonto vergleichen. Bei der Offline-APK entfällt der Versandtest.
