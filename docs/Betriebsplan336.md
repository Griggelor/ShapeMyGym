# Speicher und Einstellungen der Testzentrale

Die Studioleitung sieht in einem lokalen Bericht, wie viele Fotos je Standort noch möglich sind, welche Inhaltsgruppen Platz belegen und ob die letzte Kopierprüfung zum angeschlossenen Zweitziel passt. **Die physische Trennung der Medien muss vor Ort geprüft werden.** Das Programm erteilt keine Betriebsfreigabe.

## Aufruf

Im privaten Betriebssystemkonto der Zentrale mit Zugriff auf beide Standorte arbeiten. Nur die eigene [eingerichtete Testzentrale](einrichtung318.md) mit erfundenen Daten und ein bereits [zugeordnetes Zweitziel](archiv317.md) verwenden. In den Beispielen die beiden Ordner durch die eigenen privaten Testordner ersetzen.

Unter Windows im entpackten portablen Paket ausführen.

```bat
runtime\python.exe -X utf8 -B scripts\betriebsplan336.py --root "daten\Zentrale318" --target "E:\ShapeMyGym-Archive"
```

Unter Linux im Projektordner mit System-Python ausführen. Die Zusatzoption `--json` liefert die Werte für eine lokale Auswertung.

```sh
python3 -B scripts/betriebsplan336.py --root daten/Zentrale318 --target /mnt/zweitziel/Archive --json
```

Die Vorgabe für `--root` ist die Zentrale aus Starter 49. Ohne `--target` bleibt die Zweitkopie ungeprüft. Der Standardaufruf startet keine Dienste, nimmt keine Netzverbindung auf, erstellt keine Ordner und ändert weder Datenbanken noch Archive. Die Ausgabe enthält keine Pfade, Standortnamen aus Formularen, Kennungen von Geräten, Schlüssel oder Variableninhalte. Das Betriebssystem entscheidet über den lokalen Dateizugriff. Die CLI hat keine eigene Rollenprüfung.

## Laufende Testzentrale

Ohne `--live` bleibt die Prüfung strikt offline. Für eine Momentaufnahme im laufenden WAL-Betrieb den Befehl als **eigenen Prozess** auf demselben Rechner ausführen. Nur lokale, private Testverzeichnisse verwenden. Den Aufruf nicht in den Serverprozess einbetten.

```sh
python3 -B scripts/betriebsplan336.py --root daten/Zentrale318 --target /mnt/zweitziel/Archive --live --json
```

Der Dienst muss ein aktuelles Betriebssignal liefern. Die Prüfung erwartet einen bestätigten Eintrag im SQLite-Schreibjournal (WAL). Ohne verlässliche Bestätigung bleiben beide Standortzahlen leer. Es gibt keinen automatischen Wechsel in den Offline-Modus.

**Was der Zeitpunkt bedeutet.** `snapshot.sampledAt` gibt den Messbeginn in UTC an. `ageMs` misst den Zeitbedarf bis zur Freigabe der Standortzahlen. Obergrenze sind derzeit 5.000 ms (`maxAgeMs`). Ein gespeicherter Bericht altert nach der Messung weiter. Das Alter der letzten fachlichen Änderung lässt sich daraus nicht ableiten. `commitFrame` bezeichnet den letzten bestätigten Frame innerhalb einer WAL-Generation. Nach einem Neustart kann seine Nummer wieder kleiner sein. Für den fachlichen Vergleich die Profilrevisionen heranziehen. `newerCommits` zeigt, ob bis zur Schlusskontrolle weitere Änderungen derselben Generation bestätigt wurden.

**Was die Prüfung kopiert.** Der Prozess liest Hauptdatei und WAL der Verwaltung mit passender Profilkennung und unveränderten Dateimerkmalen ein. Dafür gibt es höchstens drei Versuche. Beide Dateien und der logische SQLite-Bestand dürfen jeweils höchstens 64 MiB groß sein. Der private temporäre Ordner muss außerhalb von Zentrale und Zweitziel liegen und Platz für die beiden Dateien samt Archivreserve bieten. Dort entstehen kurzzeitig **unverschlüsselte Kopien mit Testinhalten**. Die Prüfung entfernt sie vor der Ausgabe und bei regulären Fehlern. Ein Prozessabbruch kann Reste hinterlassen.

SQLite öffnet ausschließlich die Kopie der Verwaltung, erstellt dort selbst den WAL-Index und prüft das Abbild. Die Commitmarke muss mit beiden veröffentlichten Indexköpfen des Originals übereinstimmen. Andere Indexformate als 3007000 bleiben ungeprüft. Ein Generationswechsel, ein unklarer Dateistand oder ein überschrittenes Zeitfenster verwirft beide Standortzahlen. Archiv, Zweitziel, Prozessvariablen und freie Laufwerksgrößen werden separat gemessen. `walBytes` ist die Dateigröße einschließlich möglicher unbestätigter Seiten. `shared.diagnosticsBytes` bleibt in dieser Ansicht unbekannt.

## Was zuerst prüfen?

| Befund | Bedeutung und nächster Schritt |
| --- | --- |
| `ROOT`, `CONFIG`, `TLS`, `FILES` | Privaten Ordner, gespeicherte Einstellungen, Restlaufzeit und Profilsätze sowie Vollständigkeit des Betriebsbestands prüfen. Einen anstehenden [Profilwechsel](wechsel320.md) gesondert klären. |
| `BUSY`, `DATABASE`, `CHANGED` | Die Standortzahlen fehlen bei offenen SQLite-Begleitdateien oder unklarer Zuordnung. Nach geordnetem Stopp nochmals messen. Begleitdateien niemals von Hand entfernen. |
| `WAL`, `STALE` | Im laufenden Testbetrieb Signal, private Arbeitsfläche und aktuelle Änderungen prüfen. Später erneut messen oder nach geordnetem Stopp ohne `--live` prüfen. |
| `PHOTOS` | Die Standortgrenze ist erreicht. Die [Fotogrenzen](Konfiguration326.md) prüfen. Die Grenze pro Mitglied kann früher greifen. |
| `SPACE`, `SIZE` | Freiraum unbekannt oder zu knapp, oder eine Datenbank oder das WAL ist größer als die Messgrenze. Bei Übergröße entfallen die Inhaltsmessungen. Vor Aufräumarbeiten eine geprüfte Wiederherstellung planen. |
| `ARCHIVE`, `RECOVERY` | Lokale Archive oder ein aktuelles erfolgreiches Rückspiel ohne Rückfall fehlen. In der Verwaltung unter **Serverstatus → Prüfdetails** nachsehen. |
| `MISSING`, `OVERLAP`, `TARGET`, `BINDING` | Separaten privaten Zielordner und Zuordnung prüfen. Fehlende, verknüpfte oder überlappende Ordner bleiben ungeprüft. Keine neue Zuordnung auf Verdacht. |
| `SAME`, `COPY` | Das Ziel teilt ein Dateisystem mit Betriebsdaten oder Archiv, oder die laufende Kopierüberwachung bestätigt den Bestand nicht. Für die tatsächlichen Rückspielpunkte die [Archivvorschau](archiv320.md) verwenden. |

`BLOCKED` und Rückgabewert 1 zeigen mindestens einen Befund. `ON_SITE` und 0 bedeuten, dass die automatischen Prüfungen keinen Einwand melden. Auch dann bleibt `accepted` auf `false`. Unterschiedliche Dateisysteme können dasselbe Gerät, dieselbe Stromversorgung oder denselben Ausfallbereich nutzen. Bei ungültigem Aufruf ist der Rückgabewert 2.

## Kennzahlen richtig lesen

- **Standorte.** Nord und Sued werden gemeinsam in einer SQLite-Lesetransaktion ausgewertet. Profilversion, Herkunft, Anzahl und Größe der [Inhaltsgruppen](module3223.md) stammen aus dem Standortkatalog. Die logischen Datenbankseiten enthalten bereits die Inhalte und wiederverwendbaren Seiten. Diese Größen nicht addieren. Die Anzeige ersetzt keine Buchhaltungsprüfung.
- **Einstellungen.** `catalog.fields` nennt Ort, zuständiges Modul, Änderungsweg und Lebensdauer. Bei Prozessvariablen bedeutet `presentHere` ausschließlich, dass die Referenz im aktuellen Prüfprozess existiert. Die Startkonfiguration wird auf gültige Felder geprüft. Geräteprofile prüft die bestehende Profilverwaltung lokal im Speicher.
- **Platzbedarf.** Für Zentrale und Daten gelten die Mindestwerte der Einrichtung und des Dienstes. Der Bericht plant beim Alarmjournal dieselbe Reserve wie bei den Betriebsdaten ein, im lokalen Archiv Platz für eine maximal zulässige Archivdatei. Für das Zweitziel veranschlagt er die Kopierreserve plus die größte aktuell gezählte Quelldatei. `shortfallBytes` meldet die Differenz, bei unbekanntem Freiraum `null`. Mehrere ausstehende Kopien können mehr Platz erfordern. Freiraum auf demselben Laufwerk steht allen dortigen Ordnern gemeinsam zur Verfügung.
- **Archivstatus.** Der Bericht zählt lesbar zu öffnende Archivdateien und ihre Größe. Er entschlüsselt sie nicht. `recoveryCurrent` und `copyCurrent` beruhen auf den vorhandenen Betriebsberichten. Bei gestoppter Zentrale fehlt das aktive Signal für die Zweitkopie. Auch passende Summen beweisen weder Inhaltsgleichheit noch Wiederherstellbarkeit. Hinweisfotos sind von der [Serversicherung](sicherung315.md) ausgenommen.

## Prüfen

`python3 -B -m unittest -v tests.test_betriebsplan336` verwendet ausschließlich temporäre Testbestände. Die Tests vergleichen Inhalte und Änderungszeiten vor und nach der Messung. Die verschlüsselte Kopierprobe und die lokalen Testzertifikate benötigen die jeweils vorhandene Laufzeitunterstützung. Die Prüfung unterschiedlicher Gerätekennungen wird simuliert. Die Live-Tests schreiben in einem separaten Prozess paarweise nach Nord und Sued. Sie prüfen unbestätigte Seiten, spätere Bestätigungen, einen Generationswechsel, eine unvollständige Kopie, Platzmangel und den Ablauf der Messfrist.
