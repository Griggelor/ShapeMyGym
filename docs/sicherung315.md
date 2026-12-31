# Den Server-Testbestand sichern und wiederherstellen

**Nur für den lokalen Testdienst von ShapeMyGym ab 3.15 mit erfundenen Daten.** Eine `.studioarchiv`-Datei enthält den gemeinsamen Stand der Verwaltung und des lokalen Partnerdienstes für Nord und Sued. Der Dienst verarbeitet nur das Profil `server-local`. Für die anderen Betriebsarten gelten die [bisherigen Sicherungswege](sicherung.md).

**Hinweisfotos fehlen bewusst in jeder Serversicherung.** Wenn ein Mitglied in Nord um 10 Uhr einen Defekt mit Foto meldet, um 10:15 Uhr gesichert wird und der Service um 11 Uhr das Foto löscht, kommt um 12 Uhr beim Rückspiel nur der Meldungstext zurück. Das gilt auch für Bilder, die noch im Postfach sichtbar sind. Die Sicherung verändert das Original nicht. Ein gelöschter Text oder ein gesperrtes Konto kann dagegen aus einer älteren Sicherung wiederkehren. Löschungen und Sperren vor erneuter Nutzung abgleichen.

## Speicherorte und Schlüssel

- Für einen ersten Versuch richtet `sh Server.sh --auto-backup --watch --open` die Datei `server.key` und den Ordner `sicherungen` im Serverordner ein. Den Schlüssel anschließend getrennt vom Archiv geschützt verwahren. Alles auf derselben Festplatte geht bei deren Ausfall gemeinsam verloren.
- Für wiederholte Proben empfehlen sich eigene private Ordner wie unten. Nur das Dienstkonto erhält Zugriff. Unter Linux gilt `0700` für die Ordner und `0600` für den Schlüssel. Windows braucht entsprechend eingeschränkte NTFS-Berechtigungen. Ein lokales Dateisystem mit Unterstützung für harte Links verwenden.
- Schlüsselinhalt und Startadresse gehören weder in Protokolle noch in Tickets. Ohne den passenden Schlüssel lässt sich das Archiv nicht öffnen. Bei einem Wechsel mit `keygen` einen neuen Dateinamen wählen und die alten Schlüssel so lange geschützt behalten wie die zugehörigen Archive. Der Testdienst verwaltet keine externen Kopien und entfernt keine alten Archive. Freien Platz und Aufbewahrung selbst prüfen.
- Die Verschlüsselung gilt für `.studioarchiv`. Die laufenden SQLite-Dateien und das wiederhergestellte Profil liegen lesbar im geschützten Arbeitsordner. Die Sicherung umfasst weder Programmdateien noch Konfiguration, Schlüssel, Startadresse oder Diagnoseprotokolle.

## Linux

Im entpackten ShapeMyGym-Ordner ausführen. `keygen` erzeugt den Schlüssel einmal. Bei späteren Starts nur den Startbefehl mit demselben Schlüssel wiederholen.

~~~sh
umask 077
basis="$HOME/ShapeMyGym-Versuch"
mkdir -p "$basis/schluessel" "$basis/archive"
sh linux-python.sh -B scripts/server_backup.py keygen --key "$basis/schluessel/server.key"
sh Server.sh --root "$basis/server" --key "$basis/schluessel/server.key" --vault "$basis/archive" --watch --open
~~~

Bei aktiviertem Schutz sichert der Dienst erstmals nach dem Start, danach standardmäßig alle 900 Sekunden. `--interval` akzeptiert 60 bis 86.400 Sekunden. Die Leitung kann im Serverstatus eine zusätzliche Sicherung anfordern. Nach der Einrichtung des Leitungskontos und einer Testmeldung in Nord eine neue Sicherung abwarten. Die allererste Datei kann noch einen leeren Bestand enthalten. Maßgeblich sind der Zeitstempel im geprüften Archiv und der letzte Erfolg im Serverstatus. Ein Intervall garantiert keinen maximalen Datenverlust.

### Rückspielprobe

1. Im Serverstatus den letzten Erfolg prüfen. Den Dienst samt Prozessaufsicht mit **Strg+C** beenden. Den alten Datenordner unverändert aufbewahren. Für das Rückspiel eine zweite Kopie derselben Programmversion auf einem getrennten Testsystem verwenden.
2. Archiv und zugehörigen Schlüssel getrennt dorthin übertragen. Nur eigene vertrauenswürdige Archivdateien verwenden. Im folgenden Beispiel den Dateinamen `AUSWAHL.studioarchiv` ersetzen.
3. `verify` muss `"ok": true` melden. `createdAt` gibt den Stand in UTC an. `bytes` nennt die Archivgröße und `photosExcluded` die Zahl ausgelassener Hinweisfotos. Bei einem Fehler anhalten.
4. Nur den übergeordneten Ordner `probe` erstellen. **`probe/bestand` darf vor dem Rückspiel nicht existieren.** Für weitere Proben jeweils einen neuen Namen verwenden. Den Startbefehl erst nach einem erfolgreichen `restore` ausführen. Ein Start mit leerem Ziel würde einen neuen Bestand anlegen.

~~~sh
umask 077
basis="$HOME/ShapeMyGym-Versuch"
datei="$basis/archive/AUSWAHL.studioarchiv"
schluessel="$basis/schluessel/server.key"
sh linux-python.sh -B scripts/server_backup.py verify --key "$schluessel" --archive "$datei"
mkdir "$basis/probe"
sh linux-python.sh -B scripts/server_backup.py restore --key "$schluessel" --archive "$datei" --target "$basis/probe/bestand"
~~~

Der neue Start verwendet den übergeordneten Ordner als `--root` und ein eigenes Archivziel.

~~~sh
sh Server.sh --root "$basis/probe" --key "$schluessel" --vault "$basis/proben" --watch --open
~~~

In einem zweiten Terminal lässt sich die Bereitschaft mit `sh Server.sh --root "$HOME/ShapeMyGym-Versuch/probe" --check` prüfen. Danach mit dem Leitungskonto des gesicherten Stands anmelden. Wenn die Einrichtung unerwartet erneut erscheint, den Dienst stoppen und Pfad sowie Sicherungszeit prüfen.

## Windows

Für Windows 11 x64 sind Python und OpenSSL 3 im Paket enthalten. Der Schnellstart über `35_Server.cmd` prüft die Verfügbarkeit und öffnet den Server. Im Serverstatus den ersten Sicherungserfolg kontrollieren. Für die Probe mit getrennten Speicherorten in der Eingabeaufforderung im entpackten ShapeMyGym-Ordner arbeiten. Ein nativer Windows-Test steht noch aus.

~~~bat
set "basis=%USERPROFILE%\ShapeMyGym-Versuch"
mkdir "%basis%\schluessel"
mkdir "%basis%\archive"
runtime\python.exe -B scripts\server_backup.py keygen --key "%basis%\schluessel\server.key"
runtime\python.exe -B server315.py --root "%basis%\server" --key "%basis%\schluessel\server.key" --vault "%basis%\archive" --watch --open
~~~

Nach dem Stopp wie unter Linux die geprüfte Datei wählen. Auch hier nur `probe` erstellen und `bestand` dem Rückspiel überlassen. Nach jedem Befehl die Erfolgsmeldung abwarten.

~~~bat
set "datei=%basis%\archive\AUSWAHL.studioarchiv"
runtime\python.exe -B scripts\server_backup.py verify --key "%basis%\schluessel\server.key" --archive "%datei%"
mkdir "%basis%\probe"
runtime\python.exe -B scripts\server_backup.py restore --key "%basis%\schluessel\server.key" --archive "%datei%" --target "%basis%\probe\bestand"
runtime\python.exe -B server315.py --root "%basis%\probe" --key "%basis%\schluessel\server.key" --vault "%basis%\proben" --watch --open
~~~

## Vor der Freigabe des Teststands

- Für Nord zuerst offene Vorgänge, Ferndienst, Testzahlungen, Stand der Partnerbelege, Benutzerrechte und seit der Sicherung erfolgte Löschungen abgleichen. Für Sued getrennt wiederholen. Neue Vorgänge nach dem Sicherungszeitpunkt fehlen. Die bisherige und die zurückgespielte Kopie tragen dieselbe Studio-Kennung und dürfen nicht parallel weitergeführt werden.
- Alte Sitzungen gelten nach dem Neustart nicht mehr. Die Wiederherstellung entwertet MCP-Schlüssel, offene KI-Freigaben, QR-Tickets und Besuchsnachweise, entfernt die aktuellen Check-in-Nachweise beim lokalen Partner und schaltet die Beitragsautomatik aus. Für beide Standorte entsteht je ein Protokolleintrag. Der Sicherungsauftrag aus dem alten Lauf wird verworfen. Ab 3.16 entfallen außerdem die Teamfreigaben und der ausstehende Alarmversand. Empfängerbestand und Lieferjournal werden separat geführt. Offene Fälle nach dem Rückspiel von Hand prüfen.
- Einen vorbereiteten Ferndienstfall in Nord öffnen. Die gleiche Vorgangsnummer darf keinen zweiten Fall erzeugen. Die andere Filiale darf den Fall nicht anzeigen. Sicherungszeit, Rückspielzeit, Ergebnis beider Standorte und Abweichungen ohne Zugangsdaten dokumentieren.

## Technik und Fehlerbehebung

Für das Archivformat `shapemygym.server/1` verwendet ShapeMyGym AES-GCM mit einem zufällig erzeugten 256-Bit-Schlüssel. Die Windows-Paketlaufzeit bindet die [EVP-Funktionen von OpenSSL 3](https://docs.openssl.org/3.0/man3/EVP_EncryptInit/) direkt aus der zugehörigen `runtime\libcrypto-3.dll` ein. Die Datei wird über ihren absoluten Pfad neben der Paketlaufzeit geladen. Ein Selbsttest prüft Verschlüsseln und Entschlüsseln.

Reguläres Python und das Linux-Paket nutzen [AES-GCM aus cryptography](https://cryptography.io/en/latest/hazmat/primitives/aead/). Wenn die Bibliothek in der laufenden Python-Umgebung fehlt, versucht das Linux-Paket `/usr/bin/python3`. Auf beiden Systemen hat die optionale Variable `SHAPEMYGYM_BACKUP_PYTHON` Vorrang. Sie muss den absoluten Pfad zu einem vertrauenswürdigen Interpreter mit `cryptography` enthalten. Dieser läuft isoliert mit `-I -B` und erhält Schlüssel sowie Daten über anonyme Prozesskanäle. Es gibt keinen unverschlüsselten Ersatz für die Serversicherung.

Der Dienst pausiert die Verarbeitung während der [SQLite-Kopien](https://docs.python.org/de/3.13/library/sqlite3.html#sqlite3.Connection.backup) im Arbeitsspeicher. Danach entfernt er die Bilder aus der Kopie, verdichtet die Datenbanken, verschlüsselt das Paar und liest das Archiv zur Prüfung erneut ein. Erst nach bestandener Prüfung wird es als `.studioarchiv` sichtbar. Beim Rückspiel werden die beiden Dateien zunächst in einem privaten Zwischenordner erstellt und geprüft. Ein harter Prozessabbruch kann dort lesbare temporäre Daten hinterlassen. Den privaten Elternordner nach einem solchen Abbruch prüfen.

| Fehlermeldung | Nächster Schritt |
| --- | --- |
| `BACKUP_LIBRARY`, `BACKUP_SQLITE` | Unter Windows die Vollständigkeit des Pakets prüfen. Unter Linux oder bei explizit gewähltem Helfer Python mit `cryptography` im isolierten Modus prüfen. Die ShapeMyGym-Laufzeit selbst benötigt `sqlite3.Connection.serialize` und `deserialize`. |
| `BACKUP_KEY` | Ursprünglichen Schlüssel und Leserechte prüfen. Unter Linux muss die Datei dem Dienstkonto gehören, ohne Gruppen- oder Fremdzugriff und ohne weitere harte Links. |
| `BACKUP_INVALID`, `BACKUP_PROFILE` | Schlüsselzuordnung, vollständige Übertragung, Programmversion und Betriebsart prüfen. Bei Zweifel eine andere eigene Sicherung wählen. |
| `BACKUP_EXISTS` | Neues, unbenutztes Ziel wählen. Das Werkzeug überschreibt keine vorhandene Zieldatei. |
| `BACKUP_BUSY`, `BACKUP_IO` | Schreibpause abwarten, Dateisystem, freien Platz und Berechtigungen prüfen. Den nächsten Erfolg kontrollieren. |
| `BACKUP_LIMIT` | Die Probe ist auf 64 MiB je Datenbank begrenzt. Für Verarbeitung und Prüfung entstehen mehrere Kopien im Arbeitsspeicher. Bestand und verfügbaren Speicher prüfen. |

## Nachweis unter Linux

`sh linux-python.sh -B -m unittest -v tests.test_server_backup315` prüft neun Fälle in Wegwerfverzeichnissen. Alle neun bestanden mit der Paketlaufzeit und mit regulärem Python. Fehlt die optionale Bibliothek, laufen die zwei Tests der Fehlerbehandlung und die übrigen sieben werden übersprungen.

`python3 -B -m unittest -v tests.test_backup_openssl315` prüft zusätzlich die acht benötigten Exporte der Windows-DLL und die gemeinsame OpenSSL-Bindung unter Linux mit `libcrypto.so.3`. Für sieben Nutzdatenlängen von 0 bis 282.624 Byte stimmen Chiffretext und Authentifizierungscode mit `cryptography` überein. Veränderte Schlüssel, Nonces, Zusatzdaten, Chiffretexte und Authentifizierungscodes wurden abgewiesen. Das Laden der Windows-DLL auf einem Windows-Rechner bleibt separat nachzuweisen.

Bei einer zusätzlichen Probe mit leerem Testbestand waren vor und nach dem Rückspiel über `Server.sh --watch` beide Bereitschaftsprüfungen erfolgreich. Das Rückspiel des 282.688 Byte großen Archivs dauerte einschließlich Programmstart 3,938 Sekunden. Ein separat mit Python 3.12.16 erzeugtes Archiv ließ sich mit der Linux-Paketlaufzeit 3.13 zurückspielen. Diese Einzelmessungen umfassen weder eine Übertragung auf fremde Hardware noch den fachlichen Abgleich oder einen Langzeitbetrieb.
