# ShapeMyGym 3.20 · Aufbewahrung vorab prüfen

**Welche Sicherungen haben zuletzt beide Studios gestartet, welche liegen nur an einem Ort und wie viel Platz fehlt für die Zweitkopie?** Die Vorschau beantwortet diese Fragen für ein bereits eingerichtetes Serverprofil. Sie lässt die Zentrale und das Zweitziel unverändert. „Zur Prüfung“ bedeutet, dass das Team diese älteren Stände fachlich beurteilen kann. Es gibt keine Löschfunktion oder automatische Freigabe.

## Vorschau öffnen

1. Ausschließlich ein eigenes Testprofil verwenden. Die Voreinstellung ist `daten/Zentrale318`. Bei einem anderen Profil dessen Ordner mit `--root` angeben. Er enthält `profil.id`, `server.key` und den Unterordner `sicherungen`. Der laufende Geschäftsbestand wird nicht geöffnet.
2. Für den Vergleich das bereits [zugeordnete Zweitziel](archiv317.md) anschließen und über `--target` angeben. Ohne diese Option wird nur der Zentralenordner geprüft. Die Vorschau kann kein Medium zuordnen oder neu anlegen. Im Browser gibt es keine Pfadauswahl.
3. **Prüfung starten** wählen. Das lokale Fenster ist höchstens 30 Minuten aktiv. Die Dauer hängt von der Anzahl und Größe der Dateien sowie von der Zahl der Startproben ab. Ein ruhiger Zeitpunkt zwischen zwei Sicherungen erleichtert die Prüfung. Für große Bestände die Konsolenausgabe verwenden.
4. In beiden Ablagen die Zeitpunkte und die Anzahl der geschützten Stände prüfen. Sind die letzten erwarteten Vorgänge enthalten? Bei einer Lücke zuerst die Ursache klären. Ein erfolgreicher Start bestätigt die technische Wiederherstellung. Die Prüfung einzelner Zahlungen, Zugänge oder Vertragsänderungen bleibt beim Team.
5. Mit **Bericht speichern** kann die Leitung eine bereinigte JSON-Datei herunterladen. Dafür einen eigenen Ablageort außerhalb der Sicherungsordner wählen. **Erneut prüfen** startet einen neuen Durchlauf. **Fenster beenden** stoppt die lokale Vorschau. Die Zentrale läuft weiter.

Unter Windows 11 den Starter **58_Archivvorschau.cmd** öffnen. Für den Vergleich mit einem bereits eingerichteten Ziel den Starter im entpackten ShapeMyGym-Ordner aufrufen. Die Beispielpfade durch die eigenen privaten Testordner ersetzen.

~~~bat
58_Archivvorschau.cmd --root "D:\ShapeMyGym-Test\Zentrale" --target "E:\ShapeMyGym-Archive"
runtime\python.exe -X utf8 -B archiv320.py --root "D:\ShapeMyGym-Test\Zentrale" --target "E:\ShapeMyGym-Archive" --json
~~~

Unter Linux x64 mit der Paketlaufzeit aufrufen. Die erste Zeile öffnet die lokale Vorschau, die zweite gibt den Kurzbericht im Terminal aus. Ohne `--open` und ohne `--json` erscheint eine knappe Textzusammenfassung.

~~~sh
sh linux-python.sh -B archiv320.py --open
sh linux-python.sh -B archiv320.py --root "$HOME/ShapeMyGym-Test/Zentrale" --target /mnt/shapemygym/Archive --json
~~~

### Abbruch und Wiederholung

Der Abbruch wird zwischen Inventur, Prüfung einzelner Archive und den Schritten der isolierten Startprobe berücksichtigt. Eine bereits laufende Dateioperation oder ein Managerstart kann noch zu Ende laufen. Bei einem regulären Abbruch entfernt das Programm den temporären Prüfbestand. Die Konsole kann mit Strg+C abgebrochen werden. Ein abgebrochener Lauf liefert keine brauchbaren Teilzahlen. Danach erneut starten.

Die Arbeitskopien liegen im privaten Unterordner `.shapemygym-archiv320-…` des temporären Systemverzeichnisses. Darin können kurzzeitig lesbare Testdatenbanken liegen. Bei einem harten Prozessabbruch oder Stromausfall den temporären Speicher auf Restbestände prüfen und den Zugriff auf das Gerät schützen. Das temporäre Verzeichnis muss außerhalb der Zentrale und des Zweitziels liegen. Unter Linux private Ordner mit Modus 0700 und Schlüssel mit Modus 0600 verwenden. Unter Windows die Berechtigungen auf das vorgesehene Konto begrenzen.

## Was als geschützt zählt

Die Prüfung zählt bis zu 4.096 Dateien mit der Endung `.studioarchiv` je Ablage, unabhängig von der Großschreibung. Sie untersucht beide Verzeichnisse einzeln. Der bisherige Aufbewahrungsvorschlag der Kopierprüfung in 3.17 zählte nur die aktuell geprüften Quelldateien. Die neue Vorschau bezieht auch ausschließlich am Zweitziel vorhandene Stände ein.

- Je verschlüsseltem Inhalt zählt pro Ablage höchstens ein Stand. Bytegleiche Duplikate bleiben geschützt. Verschiedene Archive mit derselben Erstellungssekunde zählen für die beiden Rückspielpunkte als ein Zeitpunkt.
- Der maßgebliche Zeitstempel liegt im geschützten Archiv. Der Dateiname und das Änderungsdatum bestimmen die Reihenfolge nicht. Auf dem Zweitziel muss der Inhaltsname der [Zweitkopie](archiv317.md) zur tatsächlichen Datei passen.
- Die Prüfung kontrolliert die Lesbarkeit beider Datenbanken, die Profilkennung, das Leitungskonto und die Zeit. Ein falsch zugeordnetes Archiv mit demselben Schlüssel scheidet aus. Ein leeres Erstarchiv vor der Einrichtung zählt separat.
- Die zwei jüngsten **tatsächlich startfähigen Zeitpunkte pro Ablage** sind unabhängig vom Alter geschützt. Für jede ausgewählte Probe kontrolliert der lokale [Rückspielablauf](rueckspiel317.md) die Entwertung bisheriger Rechte, den Tageslauf für Nord und Sued und die Bereitschaft des Testmanagers. Ein defekter oder nicht startfähiger jüngerer Stand kann den letzten funktionierenden Stand nicht verdrängen.
- Alle Stände der letzten 24 Stunden bleiben erhalten, einschließlich der exakten 24-Stunden-Grenze. Danach bleibt bis einschließlich Tag 30 ein geprüfter Stand je Berliner Kalendertag, von Tag 31 bis einschließlich Tag 84 ein geprüfter Stand je ISO-Kalenderwoche. Pro Gruppe wird absteigend nach dem ersten erfolgreich startenden Stand gesucht. Zeitgleiche Dateien bleiben gemeinsam geschützt. Der Wechsel zwischen Sommer- und Winterzeit verändert das 24-Stunden-Fenster nicht.
- Ein nur einseitig vorhandener Stand bleibt geschützt. Das gilt auch für alle Dateien einer rein lokalen Prüfung. Benötigt eine Ablage einen Rückspielpunkt, bleibt sein Gegenstück ebenfalls geschützt. Warnungen sperren die gesamte Vorschlagsliste. Die Bedienoberfläche zeigt nur Summen.
- „Zur Prüfung“ umfasst übereinstimmende ältere Stände außerhalb der Schutzregeln. Derselbe Inhalt kann in beiden Ablagen erscheinen. Die angezeigten Bytewerte sind **kein zugesicherter Speichergewinn**. Die Auswahl ersetzt weder Aufbewahrungsentscheidungen des Studios noch einen Wiederanlauf auf einem zweiten Rechner.

### Speicherbedarf und Aussagekraft

**Fehlende Archive** entspricht der Summe der einmal gezählten, gültigen verschlüsselten Quelldateien ohne passendes Exemplar im Zweitziel. **Bedarf mit Reserve** enthält zusätzlich 64 MiB. **Fehlender Speicher** ist die positive Differenz zwischen diesem Bedarf und dem verfügbaren Platz am Ziel. Die Rechnung unterstellt keine Löschung und keine Kompression. Zusätzlich muss der temporäre Prüfbereich für die Rückspielprobe mindestens die dreifache Größe der jeweiligen Archivdatei zuzüglich 64 MiB frei haben. Während der Prüfung kann sich der freie Platz ändern.

Gleiche Gerätekennungen lösen einen Hinweis aus. Verschiedene Kennungen beweisen keine physische Trennung. Schlüssel und Profilkennung müssen weiterhin getrennt vom Archiv gesichert sein. Nach einer [Notfallübernahme](notfall318.md) sind die vorherige und die neue Schlüsselgeneration getrennt zu behandeln. Die Vorschau ändert diese Zuordnung nicht.

## Ergebnis bewerten

| Code | Bedeutung und nächster Schritt |
| --- | --- |
| OK | Beide Ablagen geprüft. Zeitpunkte, Vollständigkeit und Gerätestandorte vergleichen. |
| LOCAL | Zwei lokale Rückspielzeitpunkte bestätigt. Eine Zweitkopie ist damit nicht nachgewiesen. |
| LIMITED | Es fehlen etwa ein zweiter Startzeitpunkt, ein angegebenes zugeordnetes Ziel oder aktuelle Kopien. Auch ein jüngeres Archiv ohne Leitungskonto verlangt Prüfung. |
| REJECTED | Mindestens eine Datei oder ein Start wurde abgewiesen. Namen am Ziel, Profil, Schlüsselgeneration, Zeit und Rückspiel prüfen. Vorhandene Stände aufbewahren. |
| EMPTY | In der Zentrale fehlt eine verwendbare Sicherung mit Leitungskonto. Nach Einrichtung eine Sicherung abwarten. |
| TARGET | Zuordnung, Pfad, Anschluss und Berechtigungen des Mediums prüfen. Keine Neuzuordnung vornehmen. |
| SPACE | Freien Platz am Zweitziel und im temporären Arbeitsbereich prüfen. |
| CHANGED | Dateien, Profil, Schlüssel oder Medium haben sich während des Laufs verändert oder eine Sicherung wird gerade veröffentlicht. Erneut prüfen. |
| CANCELLED | Prüfung abgebrochen. Bei Bedarf neu starten. |
| LIMIT | Prüfumfang überschritten. Aufteilung getrennt planen und vollständige Sicherung bewahren. |
| KEY | Schlüsseldatei und Dateischutz prüfen. Ein gültiger, aber unpassender Schlüssel kann auch zu REJECTED führen. |
| IO | Private Verzeichnisse, Laufzeit, Leserechte und temporären Speicher prüfen. |

Der Kurzbericht enthält UTC-Zeiten, Summen, Zeitbedarf und feste Statuscodes. `latest` und `older` bezeichnen bestätigte Archivzeitpunkte, `tested` erfolgreiche Einzelstarts. `valid` zählt eindeutige technisch lesbare Archive mit Leitungskonto. Darunter können später gescheiterte Startproben sein. `failedStarts` zeigt diese gesondert an. „Geschützt“ umfasst bei Warnungen auch die abgewiesenen Dateien. Eine abgebrochene Inventur liefert leere Platzhalter, keinen Nachweis eines leeren Archivs. Der Konsolenbefehl gibt nur bei OK und LOCAL den Rückgabewert 0 zurück. Bei fehlendem Zweitziel ist `target` leer. Das Kurzformat gibt weder Pfade und Archivnamen noch Profilkennungen, Schlüssel, Konten oder persönliche Daten aus.

## Reproduzierbare Prüfung

Die [Fachtests](../tests/test_archiv320.py) verwenden Wegwerfprofile mit beiden Studios und verschlüsselten Sicherungen. Sie prüfen insbesondere den Rückfall nach einer beschädigten Datei und nach einem technisch gültigen, in Sued nicht startfähigen Stand. Weitere Fälle betreffen vertauschte Medien, fehlenden Speicher bis auf ein Byte, Verknüpfungen, Archivgrenzen, Abbruch, erneuten Start sowie die Berliner Zeitgrenzen. Die Tests vergleichen Inhalte und Änderungszeiten der ursprünglichen Verzeichnisse vor und nach dem Durchlauf.

~~~sh
python3 -B -m unittest discover -s tests -p test_archiv320.py -v
sh linux-python.sh -B -m unittest discover -s tests -p test_archiv320.py -v
~~~

Die Prüfungen auf demselben Linux-Rechner ersetzen keine native Windows-Abnahme, kein physisch getrenntes Sicherungsmedium und keine Probe nach Stromausfall auf einem Ersatzgerät.
