# ShapeMyGym 3.21 · Archiv auswählen und Rückspiel prüfen

**Für den ersten Rundgang** die ZIP vollständig in einen neuen, privaten Ordner entpacken. Unter Windows 11 x64 **63_Uebernahmeprobe.cmd** öffnen. Unter Linux x64 im ShapeMyGym-Ordner **sh linux-python.sh -B uebernahme321.py --demo --open** aufrufen. **Prüfung starten** wählen. Die Übung legt beide Studios in einem temporären Verzeichnis neu an. Der vorherige separate Zusatztest wird nicht benötigt.

1. **Studio Nord** zeigt eine Teilzahlung von 11,75 €. Der offene Betrag sinkt auf 33,15 €. Unter **Kennzahlen** den Filter „Nur Unterschiede“ abschalten, um auch unveränderte Summen zu prüfen.
2. **Studio Süd** zeigt vor und nach dem Test 89,80 € offen. Trotzdem gibt es eine neue Pause, einen Mahnstopp und einen unbestätigten Kartenauftrag. Die 44,90 € des Kartenauftrags gehören bereits zum offenen Gesamtbetrag. Keinen weiteren Auftrag auslösen.
3. **Einzelvergleich** zeigt, in welchen Bereichen Einträge hinzugekommen, entfallen oder geändert worden sind. Bei Änderungen werden Feldnamen und Anzahlen aufgeführt. Unter **Vor der Übernahme** die offenen Punkte beider Studios durchgehen. Die Übung endet absichtlich mit Abweichungen.
4. Über **Bericht speichern** kann die Leitung den bereinigten Vergleich als JSON ablegen. Er enthält betriebliche Kennzahlen. Ausschließlich privat und außerhalb der Sicherungsablagen speichern. Keine Namen, Schlüssel, Dateipfade oder Freitexte werden für die Anzeige und den Export benötigt.

## Den eigenen Testbestand prüfen

**62_Uebernahme.cmd** vergleicht die jüngste verwendbare Sicherung der eingerichteten Zentrale im Standardordner `daten/Zentrale318` mit einer neuen, isolierten Rückspielkopie. Der Abgleich liest die Fachwerte aus dem verschlüsselten Archiv und der zurückgespielten Datenbank. Die Originaldatenbanken werden dafür nicht geöffnet. Die Entwertung alter Zutrittsnachweise und Rechte gehört zur Prüfung. Den tatsächlichen Start beider Studios anschließend separat mit der [Archivvorschau](archiv320.md) testen.

Im Fenster sind keine Ordner oder Schlüssel wählbar. Bei abweichender Ablage die Prüfung mit den jeweiligen Argumenten auf dem Rechner der Studioleitung starten. Die folgenden Beispiele beziehen sich auf dafür angelegte private Testordner. Die Pfade vor dem Aufruf ersetzen.

| Option | Auswahl |
| --- | --- |
| `--root` | Ursprünglicher Serverordner mit `profil.id`. Ohne explizite Auswahl werden die Archive unter `sicherungen` und der Schlüssel `server.key` verwendet. |
| `--archive` | Genaue .studioarchiv-Datei, beispielsweise auf einem Zweitmedium. |
| `--key` | Gesonderte Schlüsseldatei der Quelle. Der Schlüssel gehört in einen anderen Ordner als das Archiv. |
| `--against` | Ordner der übernommenen Zentrale mit identischer Profilkennung und gegebenenfalls neuem Sicherungsschlüssel. |
| `--other-archive` | Gezielte Wahl des zweiten Archivstands. Ohne `--against` gelten Profil und Schlüssel der Quelle. |
| `--other-key` | Separater Schlüssel zum zweiten Archiv. Nur zusammen mit der zweiten Auswahl gültig. |
| `--json` | Konsolenbericht mit vollständigen Zählern und stabilen Codes. Der Windows-Starter öffnet die grafische Ansicht, für JSON den direkten Aufruf verwenden. |

### Windows

~~~bat
62_Uebernahme.cmd --root "D:\ShapeMyGym-Test\Alt" --against "D:\ShapeMyGym-Test\Ersatz"
62_Uebernahme.cmd --root "D:\ShapeMyGym-Test\Alt" --archive "E:\Archiv\A.studioarchiv" --other-archive "E:\Archiv\B.studioarchiv"
runtime\python.exe -X utf8 -B uebernahme321.py --root "D:\ShapeMyGym-Test\Alt" --key "F:\Privat\server.key" --archive "E:\Archiv\A.studioarchiv" --json
~~~

### Linux

~~~sh
sh linux-python.sh -B uebernahme321.py --open
sh linux-python.sh -B uebernahme321.py --root "$HOME/Alt" --against "$HOME/Ersatz" --open
sh linux-python.sh -B uebernahme321.py --root "$HOME/Alt" --key "$HOME/Privat/server.key" --archive /mnt/Archiv/A.studioarchiv --json
~~~

Ohne Fenster bedeutet Rückgabewert 0 ein übereinstimmendes Ergebnis oder die erwartete Abweichung der Übung. 1 kennzeichnet einen fehlgeschlagenen Lauf, 2 einen unzulässigen Aufruf und 3 ein lesbares Ergebnis mit offenen Punkten oder Unterschieden. Das Schließen des Fensters bescheinigt keinen fachlichen Erfolg.

## Wann die Prüfung stehen bleibt

- Beim automatischen Lauf gilt die geschützte Erstellungszeit. Ein leeres Erstarchiv vor dem Leitungskonto wird übersprungen. Eine jüngere leere Sicherung, ein unlesbares Archiv, fremde Profile, unklare Zeitreihen oder eine laufende Änderung verhindern eine stillschweigende Auswahl. Bei mehreren unterschiedlichen Kandidaten aus derselben letzten Sekunde gezielt eine Datei angeben. Bytegleiche Kopien zählen als ein Stand.
- Private lokale Ordner verwenden. Unter Linux sind die Rechte für Ordner auf 0700 und für den Schlüssel auf 0600 zu begrenzen. Verknüpfungen, ein vertauschtes Profil und Archivwechsel während der Prüfung werden zurückgewiesen. Die automatische Auswahl ist auf 4.096 Archive pro Ablage begrenzt.
- Die Prüfung benötigt Platz für die ausgewählten verschlüsselten Arbeitskopien und das entpackte Rückspiel sowie mindestens 64 MiB Reserve. Im temporären Systemordner können während des Laufs lesbare Datenbanken liegen. Nach einem harten Abbruch den privaten Ordner `.shapemygym-vergleich321-…` kontrollieren.
- Beim normalen Abbruch ist eine laufende Datenbank- oder Dateioperation gegebenenfalls noch abzuwarten. Eine abgebrochene Prüfung liefert keine Teilsummen. Das Fenster läuft lokal für bis zu 30 Minuten. Nach dem Schließen ist für eine weitere Prüfung ein neuer Start erforderlich.

## Grenzen und Rückweg

Die Prüfung vergleicht die [aufgeführten Fachdaten und Vorgänge](abgleich321.md) zweier Stände derselben Zentrale. Das Journal des lokalen Partnersimulators wird zusätzlich über beide Studios hinweg auf Inhaltsgleichheit geprüft. Die beim Rückspiel absichtlich gelöschten Besuchsnachweise sind ausgenommen. Für eine solche Abweichung lässt sich ohne eigene Belege kein bestimmter Standort behaupten. Die Zahl der ausgeschlossenen Fotos wird gesondert ausgewiesen.

Der Test erkennt keine Vorgänge, die in beiden verglichenen Ständen fehlen. Gelöschte Fotos, frühere überschriebene Pausen und die Identität eines ungeklärten Zahlungsauftrags können aus einem fehlenden Nachweis nicht rekonstruiert werden. Die letzte tatsächliche Buchung, ein unabhängiges Monatsjournal und den Stand der Wiederherstellung vor einer Übernahme getrennt bestätigen.

Die Prüfung schaltet keinen Server um. Für einen isolierten Ersatzserver die [Notfallanleitung](notfall318.md) verwenden. Vor jedem Wechsel die bisherige Ausgabe mitsamt zusammengehörigem Bestand, Kennung und Schlüssel getrennt sichern. Die 3.21-Fachfunktionen verwenden bestehende Tabellen und neue Metadaten. Eine frühere Programmversion kennt die Historie der Vertragsparteien und die zugehörigen Mandatssperren nicht. Zurück nur mit der getrennten Ausgangskopie wechseln, alle späteren Änderungen zuerst abgleichen. Alte und neue Ausgabe dürfen nicht denselben Arbeitsbestand verwenden.
