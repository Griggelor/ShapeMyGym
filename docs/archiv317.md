# ShapeMyGym 3.17 · Eine Zweitkopie einrichten

Eine Sicherung im Serverordner geht beim Verlust des Datenträgers mit verloren. Für die Übung ein eigenes, angeschlossenes Medium und dort einen **leeren, privaten Ordner** wählen. Nur Testdaten verwenden. Ein anderer Ordner auf derselben Platte genügt für eine Funktionsprobe. ShapeMyGym meldet, wenn das Betriebssystem dieselbe Gerätekennung liefert. Zwei verschiedene Kennungen belegen keine physische Trennung.

## Einmal zuordnen und beim nächsten Start aktivieren

1. Mit Starter 43 das Profil einrichten. Die erste Sicherung nach der Einrichtung und unter **Serverstatus → Prüfdetails** den Start beider Studios abwarten. Dann den Verbund mit Strg+C beenden.
2. **server.key** und **profil.id** aus `daten/Betrieb317` auf einem eigenen geschützten Weg getrennt vom Archiv sichern. Den Schlüssel vor fremdem Zugriff schützen. Bei Verlust dieser Dateien reicht die Zweitkopie für den vorgesehenen Wiederanlauf nicht aus.
3. Im Beispiel ist `E:\ShapeMyGym-Archive` bereits angelegt und nur für das Testkonto zugänglich. Unter Linux einen privaten Ordner mit Modus 0700 verwenden. Den Beispielpfad an die eigene Umgebung anpassen. Verzeichnisverknüpfungen werden abgelehnt. Alle Aufrufe erfolgen im entpackten ShapeMyGym-Ordner.

~~~bat
48_Zweitkopie.cmd --target "E:\ShapeMyGym-Archive" --bind
48_Zweitkopie.cmd --target "E:\ShapeMyGym-Archive"
43_Betrieb.cmd --mirror "E:\ShapeMyGym-Archive"
~~~

~~~sh
sh linux-python.sh -B archiv317.py --target /mnt/shapemygym-zweitkopie/Archive --bind
sh linux-python.sh -B archiv317.py --target /mnt/shapemygym-zweitkopie/Archive
sh Leitstelle.sh --open --mirror /mnt/shapemygym-zweitkopie/Archive
~~~

Die erste Zeile ist einmalig. Die zweite prüft und kopiert sofort. Die dritte gilt bei **jedem Start** mit automatischer Zweitkopie. `--bind` legt eine zufällige Zuordnung in beiden Ordnern als `ziel317.id` ab. Pro Profil ist genau eine Bindung vorgesehen. Startet der Verbund danach ohne `--mirror`, warnt die Betriebsprüfung. Wenn das Medium fehlt, wird der Zielordner nicht neu angelegt. Den ursprünglichen Datenträger und seine Zuordnung prüfen. Ein geplanter Medienwechsel braucht einen getrennten Versuch mit eigenem Profil. Es gibt keine automatische Neuzuordnung.

## Was kopiert wurde

Kopierprüfung, Rückspiel und Vorschau erkennen die Endung .studioarchiv unabhängig von der Großschreibung, auch auf Linux. Vor Veröffentlichung auf dem Ziel prüft sie die verschlüsselten Daten, die Profilkennung, den Zeitstempel und das Leitungskonto. Eine bereits vorhandene Datei mit gleichem Inhaltsnamen muss bytegleich und erneut lesbar sein. Bestehende Dateien werden weder überschrieben noch automatisch gelöscht. Pro Archiv sind zusätzlich mindestens 64 MiB freier Platz vorgesehen. Die Zweitkopie enthält keine Schlüssel, Prüfprofile, Kontrollstellenhistorie oder Hinweisfotos.

| Status | Nächster Schritt |
|---|---|
| OK | Zeitpunkt, Anzahl und Zielgerät prüfen. Zusätzlich eine [Wiederherstellung vom Ziel](rueckspiel317.md) mit getrenntem Schlüssel durchführen. |
| EMPTY | Nach Einrichtung der Leitung eine neue Sicherung abwarten. Das erste Archiv ohne Leitung wird separat gezählt. |
| REJECTED | Abgewiesene Archive prüfen. Auch ein Konflikt mit einer bestehenden Datei löst diese Meldung aus. Übrige geprüfte Kopien bleiben bestehen. |
| TARGET | Zuordnung, Rechte, Medium, privaten Serverordner und Erreichbarkeit prüfen. |
| SPACE | Genügend freien Speicher schaffen und Prüflauf wiederholen. Keine ungeprüfte Sicherung entfernen. |

In `archiv317.json` stehen die Summen des letzten Aufrufs. Die Aufbewahrungszahl ist ein Vorschlag für die **jetzt verifizierten Quellstände**. Er berücksichtigt alle Stände der letzten 24 Stunden, danach einen pro Berliner Kalendertag bis Tag 30 und einen pro Kalenderwoche bis Tag 84. Soweit vorhanden bleiben die zwei neuesten Stände im Vorschlag. Die Zahl erfasst keine nur noch am Ziel vorhandenen Dateien. Eine automatische Bereinigung ist deaktiviert. Speicherverbrauch und Dauer der Prüfungen steigen mit der Anzahl der Archive. Unter **Serverstatus → Prüfdetails** stehen Anzahl, freier Platz und geschätzte Zeit bis 4.096 Dateien. Die Quelle stammt aus der laufenden Aufsicht, das Zweitziel aus der letzten Kopierprüfung. Die Schätzung gilt bei einer Datei alle 15 Minuten. Zusätzliche Sicherungen oder geringer freier Platz können die Zeit verkürzen.

Ab 3.687 Dateien erscheint eine Warnung. Bei 4.096 ist die Grenze erreicht, ab 4.097 ist die vollständige Prüfung gesperrt. Vorher mit der Leitung eine Aufteilung planen. In einer Betriebspause ältere Stände nach Zeitraum in einen getrennten privaten Archivordner kopieren, Vollständigkeit und Rückspiel dort prüfen. Neueste geprüfte Stände in beiden aktiven Ablagen behalten. Erst nach dokumentierter Entscheidung über die Aufbewahrung die geprüften älteren Stände aus der aktiven Gruppe herausnehmen. Bindungsdateien und Schlüssel dabei unverändert lassen. Anschließend beide aktiven Gruppen erneut prüfen. Keine automatische Löschung. Für die Freigabe auf einem echten Zweitrechner bleibt der vollständige Rückspielversuch erforderlich.
