# Spielstände von Version 3 sichern

**Ab 3.13.** Der [digitale Zwilling](zwilling313.md) hat pro Standort eine separate Datei. Diese Dateien sind im Datenbank-ZIP nicht enthalten. Vor einer Wiederherstellung an beiden Standorten die Spiegelung stoppen und jeweils unter **Archiv & Sicherung → Zwilling sichern** eine Kopie herunterladen. Diese Kopien außerhalb des Spielstandordners aufbewahren. Nach dem Datenbank-Rückspiel die beiden Sicherungen in der jeweiligen Standortansicht separat prüfen und übernehmen. Die Aufnahme bleibt aus.

Der folgende Ablauf gilt für das Spiel. Beim [direkten Partnerprofil](partnerprofile33.md) den Manager vor dem Kopieren beenden und den vollständigen Profilordner aufbewahren. Die lokale Gegenstelle hat eine eigene Datenbank. Die Daten externer Testdienste lassen sich durch ein Rückspiel des Managers nicht zurücksetzen.

**Wechsel auf 3.2.** Bei 3.1 zunächst die gemeinsame Sicherung im bisherigen Paket erstellen. Original behalten. Die Sicherung in eine neue 3.2-Kopie zurückspielen und dann den Simulator über 08 und den Manager über 09 starten. Vor jedem Wechsel zu einem Kandidaten mit geänderter Datenbank eine neue Sicherung anlegen. Den bisherigen Stand jederzeit aus der unveränderten Kopie nutzen. Die temporäre `Manager.fitlink` gehört weder ins Backup noch in einen Bericht. Für das Rückspiel beide Prozesse beenden.

1. **Verwaltung** aus der Spielwelt öffnen. In den Einstellungen unter Datensicherung **Sicherung erstellen** wählen. Das ZIP enthält die drei SQLite-Dateien beider Standorte und ein Manifest mit Dateinamen, Spielstandnummer, Version und SHA-256-Prüfsummen. Der laufende Spielstand bleibt bestehen. Für eine Sicherung ohne Fortschritt die Uhr an beiden Standorten pausieren.
2. Das ZIP liegt unter `daten/Labor3/Sicherungen`. Es ist unverschlüsselt. Nur eigene Testdateien verwenden. Die Prüfsummen erkennen Beschädigungen, sie garantieren keine Herkunft. Die Höchstgröße beträgt 128 MiB je Datenbank. Die separate technische Diagnose ist ausgenommen.
3. Vor dem Rückspiel alle Fenster schließen und im Startfenster Strg+C drücken. Die Sicherung bei Bedarf in einer neuen Paketkopie im selben Sicherungsordner ablegen. Unter Windows **05_Spielstand_wiederherstellen.cmd** oder unter Linux `sh linux-python.sh -B labor_restore.py` aufrufen. Dieselbe Spielstandnummer eingeben, für ZIP die Eingabetaste drücken, Sicherung wählen und mit **JA** bestätigen.
4. Das Werkzeug prüft die Komponenten in einem Zwischenordner und bewahrt den bisherigen Ordner als `vorher-spiel-N-…` auf. Es deaktiviert Spielbetrieb, Zusatzkanal, automatische Beitragsläufe, MCP-Zugänge und offene KI-Vorschläge. Bereits erstellte QR-Tickets und App-Nachweise sind nicht mehr einlösbar. Die gespeicherten Zahlungen und der Zustand der Aufgaben bleiben erhalten. Nach dem Start die offenen Vorgänge abgleichen. Nur wenn nötig über **Webhooks abgleichen** ausstehende Bestätigungen nachholen.
5. Scheitert die Auswahl, die Nummer und den Zielordner prüfen. Niemals einzelne Dateien aus unterschiedlichen Ständen kombinieren. Das alte Verzeichnis aufbewahren. Bei einem Stromausfall genau während des Ordnerwechsels vor erneuter Nutzung den markierten Vorzustand sichern und den geprüften ZIP-Import wiederholen.

**Ab R8** muss die Leitung nach einem Rückspiel mit App-Nachrichten die [Postfächer beider Standorte abgleichen](Wiederanlauf356.md). Bis zur Bestätigung lässt sich dieser Bestand nicht öffnen.

## Von 3.0 auf 3.1 wechseln

Die empfohlene Übernahme nutzt die oben beschriebene gemeinsame ZIP-Sicherung. Alternativ beide Anwendungen sauber beenden und den vollständigen Spielstandordner `daten/Labor3/spiel-N` in ein neues, bisher unbenutztes Ziel mit gleicher Nummer kopieren. Der Ferndienst bleibt zunächst ausgeschaltet. Bestehende Schichtvorfälle, offene Forderungen und die Zuordnung zu den Partnerdaten bleiben bestehen. Die neuen Regeln werden beim Speichern ergänzt. Nach der Übernahme zunächst die beiden Standorte, laufende Vorfälle und das Finanzjournal prüfen. Der Rückweg führt immer über die getrennt aufbewahrte Originalkopie 3.0. Einen in 3.1 bearbeiteten Bestand nicht in der älteren Programmversion öffnen.

## Einen Spielstand aus 2.0 übernehmen

Die Vorgängerversion sauber beenden. Im neuen Paket den Ordner `daten` anlegen und eine **Kopie** der geschlossenen Datei `spiel-N.sqlite3` aus dem alten Ordner `daten` hineinlegen. Bei offenen WAL-Dateien zuerst den Altbestand mit dem alten Starter öffnen und regulär beenden. Keine Begleitdateien von Hand löschen. Das Original und das alte Paket getrennt behalten. Das Ziel `daten/Labor3/spiel-N` muss frei sein.

**05_Spielstand_wiederherstellen.cmd** starten, dieselbe Spielstandnummer wählen, anschließend für die Übernahme **2** und **JA** eingeben. Die Übernahme teilt den früheren Bestand in Spielwelt und Verwaltung und initialisiert das Partnerjournal aus den nachvollziehbaren Daten der Kopie. Die frühere Gegenstelle hatte keinen dauerhaften Speicher. Nicht dokumentierte Nachrichten und unbekannte Zahlentscheidungen können daher fehlen. Offene Vorgänge prüfen. Das Zurückgehen auf 2.0 erfolgt ausschließlich mit der unveränderten alten Kopie.

## Eigenständige Verwaltung und alte Spielstände bis Version 2

Die folgenden Schritte mit **Wiederherstellen.cmd** gelten nur für einzelne Datenbanken der eigenständigen Verwaltung und für den Altbestand. Für Version 3 ist der gemeinsame ZIP-Import vorgesehen.

Eine Sicherung umfasst **beide Standorte im ausgewählten Bestand**, einschließlich Konten, Mitgliedern, Verträgen, Belegen, Buchungen und Zugriffsprotokollen. Programmdateien, externe CSV-Exporte und Einstellungen anderer Programme gehören nicht dazu. Die Dateien liegen unverschlüsselt im entpackten Projekt. Für diese Version ausschließlich Testdaten verwenden. Nur vertrauenswürdige eigene Sicherungen öffnen. Den Ordner auf einem lokalen Laufwerk mit beschränkten Zugriffsrechten halten. Sicherungen separat aufbewahren und von Git, Freigaben und Cloud-Synchronisation ausschließen.

| Bestand | Datenbank | Dateiname in `daten\Sicherungen` |
| --- | --- | --- |
| Demo | `daten\studio.sqlite3` | `studio-….sqlite3` |
| Arbeitsbereich | `daten\arbeitsbereich.sqlite3` | `arbeitsbereich-….sqlite3` |
| Altstände 1–9 | `daten\spiel-N.sqlite3` | `spiel-N-….sqlite3` |

Für Spielstände ist N durch eine Zahl von 1 bis 9 zu ersetzen. Der Offline-Dialog nimmt S1 bis S9 zum Sichern an. Die Auswahl der nummerierten Sicherung für eine Rückspielprobe bleibt gleich. Die interne Kennung verhindert das Laden einer Spielstandsicherung als Demo oder in einen fremden Spielstand. Die Wiederherstellung deaktiviert zusätzlich den JSON-Testkanal.

## Sichern

Im laufenden Studio als Leitung unter **Einstellungen** im Abschnitt **Datensicherung** auf **Sicherung erstellen** klicken. Die Bestätigung enthält den Dateinamen. SQLite erstellt eine Momentaufnahme. Den laufenden Datenbankbestand nicht mit dem Explorer kopieren, weil jüngste Änderungen in Begleitdateien stehen können.

Für eine Sicherung im geschlossenen Zustand das Studio im Konsolenfenster mit Strg+C beenden und alle MCP-Clients schließen. Das Schließen des Browserfensters allein beendet den Prozess nicht. Im entpackten Ordner **Wiederherstellen.cmd** öffnen. **D** sichert die Demo, **A** den Arbeitsbereich. Mit Enter bestätigen. Der gewählte Bestand muss zuvor mindestens einmal gestartet worden sein. Das Skript nutzt die mitgelieferte Laufzeit und benötigt kein Internet.

## Einen Stand zurückholen

1. Studio und MCP-Clients beenden. Für eine Probe einen frischen, separat entpackten Projektordner verwenden. Die gewünschte Sicherung mit unverändertem Namen nach `daten\Sicherungen` in diesem Ordner kopieren.
2. **Wiederherstellen.cmd** starten. Die nummerierte Liste zeigt die verfügbaren Bestände, nach Änderungszeit der Dateien sortiert. Die Nummer der gewünschten Sicherung eingeben und mit Enter bestätigen. Eine leere Eingabe bricht ab.
3. Quelle, Ziel und die angezeigten Anzahlen von Mitgliedern, Verträgen und Belegen prüfen. Nur die exakte Eingabe **WIEDERHERSTELLEN** mit Enter startet den Austausch. Beide Standorte des Zielbestands werden gemeinsam ersetzt. Alle Änderungen seit diesem Sicherungszeitpunkt fehlen danach im aktiven Bestand.
4. Existiert das Ziel, sichert das Programm den bisherigen Stand vor dem Austausch automatisch und zeigt seinen Pfad an. Über die entsprechende Nummer lässt sich auch dieser Stand wieder einspielen. Bei fehlendem Ziel wird der geprüfte Bestand neu angelegt.
5. Die passende Startdatei für Demo oder Arbeitsbereich öffnen. Unter **Einstellungen** den Verlauf und alle Konten prüfen. Passwörter, gesperrte Konten und Berechtigungen entsprechen wieder dem Sicherungszeitpunkt. Früher deaktivierte Nutzer können daher erneut Zugriff haben. Konten bei Bedarf sofort sperren.
6. In beiden Standorten Verträge, offene Zahlungen, Mahnentwürfe, Zutrittsfälle und Partnerlisten abgleichen. Bereits außerhalb der Software weitergegebene Informationen lassen sich mit der Sicherung nicht zurückrufen. In **Finanzen** unter **Regeln** den Tageslauf erst nach Prüfung wieder aktivieren.

Bei jedem Austausch deaktiviert das Programm die gespeicherten MCP-Zugänge und den automatischen Beitragslauf beider Standorte. Es lässt ausstehende KI-Vorschläge verfallen und entwertet QR-Zutrittstickets und Partnernachweise. Benötigte Zugänge und Codes neu ausstellen. Die unveränderte Sicherungsdatei bleibt erhalten.

## Prüfschritte und Fehler

- Studio und MCP halten Betriebssystemsperren. Mehrere MCP-Clients dürfen gleichzeitig arbeiten, unter Windows bis zu 64 je Bestand. Das Offline-Werkzeug benötigt beide Sperren exklusiv. Liegt eine Belegung vor, alle zugehörigen Anwendungen einschließlich MCP-Hosts schließen. Die verbleibenden `.run`-Dateien nicht löschen. Ihre bloße Existenz bedeutet keine laufende Sperre.
- Die Prüfung vergleicht Schema, Datenbankversion und Betriebsart. Zusätzlich prüft SQLite die Integrität und Fremdschlüssel. Die Prüfung kann die Herkunft und inhaltliche Richtigkeit der Daten nicht bestätigen. Das Werkzeug akzeptiert nur die Standardpfade einschließlich der neun Spielstände der passenden Programmversion. Eigene Datenbankpfade über `--db` oder `SHAPEMYGYM_DB` werden im Menü nicht berücksichtigt.
- Zuerst wird eine temporäre Kopie im Zielordner bearbeitet und erneut geprüft. Erst danach ersetzt sie die Zieldatei mit einem Dateisystemvorgang. Bei wenig Speicherplatz für die Kopie und die zusätzliche Sicherung kann die Wiederherstellung abbrechen. Speicherplatz schaffen und erneut prüfen.
- Bei beschädigter Zieldatei oder unerwarteten SQLite-Begleitdateien stoppt der Vorgang. Den gesamten bisherigen Datenordner einschließlich `-wal`, `-shm` oder `-journal` unverändert lassen. Eine intakte Sicherung in einer zweiten entpackten Kopie derselben Programmversion wiederherstellen und prüfen. Begleitdateien niemals einzeln entfernen.

## Automatische Prüfungen

Im entpackten Ordner mit der Eingabeaufforderung ausführen.

```bat
runtime\python.exe -B -m unittest discover -s tests -p test_restore.py -v
```

Die Tests erstellen eigene temporäre Bestände. Sie prüfen unter anderem den Austausch mit Sicherung des Iststands, den Abbruch vor dem Dateitausch, die Trennung von Demo und Arbeitsbereich, beschädigte Dateien, parallele Prozesse, MCP-Sperren und das Entwerten alter Zugänge.
