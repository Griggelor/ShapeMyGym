# ShapeMyGym 3.17 · Ein Rückspiel selbst prüfen

**Können wir den gesicherten Stand beider Studios wieder starten?** Die Probe sucht ein passendes verschlüsseltes Archiv, stellt die zwei Datenbanken in einem privaten Arbeitsordner wieder her und startet dort kurz einen eigenen lokalen Manager. Er prüft beide Standorte und seinen Bereitschaftsstatus. Danach beendet sich die Testinstanz. Der laufende Server behält seinen bisherigen Bestand.

## Erste Probe

1. Im Verbund für 3.17 die Leitung einrichten. Eine Testmeldung für Nord anlegen und kontrollieren, dass Sued keine solche Meldung anzeigt. Nach der Einrichtung eine neue Sicherung anfordern und im Serverstatus deren Abschluss abwarten. Die erste Sicherung kann vor dem Anlegen des Leitungskontos entstanden sein.
2. Unter Windows 11 x64 **45_Rueckspiel_pruefen.cmd** im entpackten Paket öffnen. Unter Linux x64 im ShapeMyGym-Ordner **sh linux-python.sh -B rueckspiel317.py** ausführen. Standardmäßig wird `daten/Betrieb317` geprüft. Alle Beispiele sind für private Testdaten bestimmt.
3. Zeitpunkt und Ergebnis mit dem letzten erwarteten Sicherungsstand vergleichen. Der Zeitstempel im Kommandozeilenbericht ist UTC. Ein technisch startfähiges Archiv kann jünger erfasste Anmeldungen, Beiträge oder Sperren noch nicht enthalten.
4. Eine zweite gleichzeitige Probe wird mit **BACKUP_BUSY** abgewiesen. Die bereits laufende Probe schreibt nach Abschluss ihren Bericht. Für getrennte Testordner den passenden absoluten Pfad über `--root` angeben.

~~~sh
sh linux-python.sh -B rueckspiel317.py --root "$HOME/ShapeMyGym-Versuch" --json
~~~

Die Standardprobe hinterlässt den knappen Status `rueckspiel317.json` und die Sperrdatei `rueckspiel317.run`. Der Bericht wird atomar ausgetauscht und an die Profilkennung gebunden. Die Ausgabe enthält keine Kennwörter, Kontaktdaten, Dateinamen oder persönlichen Einträge. Nach regulärem Ende wird das temporäre Rückspiel entfernt. Bei einem harten Abbruch können im privaten Serverordner unter `.probe317-*` lesbare Kopien verbleiben. Nach einem Abbruch den Ordner und den Zeitpunkt des letzten Berichts prüfen.

## Ergebnis bewerten

| Ergebnis | Bedeutung und nächster Schritt |
|---|---|
| BACKUP_OK | Start und Sperren geprüft. Den angezeigten Stand mit dem erwarteten Sicherungszeitpunkt abgleichen. |
| BACKUP_FALLBACK | Ein Stand ist startfähig. Mindestens eine Datei war unbrauchbar, stammte von einem anderen Profil oder eine neuere Sicherung ließ sich nicht starten. Den gewählten Stand fachlich prüfen und die Ursache klären. Bei beschädigter Datei kann ihr Alter unbekannt sein. |
| BACKUP_EMPTY | Kein Archiv mit aktivem Leitungskonto vorhanden. Nach der Einrichtung erneut sichern. |
| BACKUP_PROFILE, BACKUP_INVALID | Profil, Rechneruhr, Zuordnung des Schlüssels und Unversehrtheit des Archivs prüfen. |
| BACKUP_KEY, BACKUP_LIBRARY, BACKUP_SQLITE | [Voraussetzungen der Serversicherung](sicherung315.md) prüfen. |
| BACKUP_START, BACKUP_REVOKE | Wiederanlauf oder Entwertung alter Rechte fehlgeschlagen. Keine Umschaltung. |
| BACKUP_TARGET, BACKUP_EXISTS | Freien Zielnamen in einem eigenen privaten Ordner außerhalb von Server und Archiv wählen. |
| BACKUP_REPORT, BACKUP_IO, BACKUP_LIMIT | Verzeichnisrechte, freien Speicher, Berichtsdatei und Zahl der Archive prüfen. |

Für automatisierte Prüfungen liefert `--json` ein einzelnes Objekt. `ok` gibt den technischen Erfolg an. `fallback` ist bei einem Rückfall wahr. Beide Erfolgsfälle liefern Rückgabewert 0. Für ein unauffälliges Ergebnis müssen zusätzlich `code` gleich `BACKUP_OK` und der Archivstand aktuell sein. Bei einem Fehler gilt Rückgabewert 1. `at` bezeichnet den Prüfzeitpunkt und `createdAt` den gewählten Archivstand. `checked` und `rejected` zählen geprüfte und ausgeschlossene Dateien. Eine ältere leere Sicherung allein löst keine Rückfallwarnung aus. `ready` bestätigt den Start, `retained` den ausdrücklich angeforderten zweiten Bestand und `durationMs` die Prüfdauer in Millisekunden. Bei einem geschützten oder fehlenden Berichtsordner kann die vorherige Statusdatei bestehen bleiben.

## Ein Rückspiel auf einem zweiten Testsystem vorhalten

Die Probe lässt sich mit dem Programmstand, der getrennt verwahrten Datei `profil.id`, dem Schlüssel und dem Archivordner auch ohne laufende Originaldatenbank ausführen. Die Profilkennung gehört zur erwarteten Installation. Sie muss unabhängig vom zu prüfenden Archiv vorliegen. Nur eigene vertrauenswürdige Sicherungen verwenden.

1. Auf dem zweiten Testsystem vier eigene private Ordner unter `ShapeMyGym-Probe` anlegen. Unter Linux Rechte 0700 und Schlüsseldatei 0600 verwenden. Unter Windows die Berechtigungen auf das Testkonto begrenzen. Keine symbolischen Links oder Verzeichnisverknüpfungen verwenden.
2. Unter `quelle` nur die ursprüngliche `profil.id` ablegen. Unter `archive` die verschlüsselten .studioarchiv-Dateien übertragen, etwa die separat erstellten Zweitkopien. Die Schlüsseldatei über einen getrennten Weg in `schluessel` bereitstellen. Unter `ziel` den Unterordner `Probe-01` noch nicht anlegen.
3. Den Befehl für das Zielsystem ausführen. Ohne `--target` bleibt nach der Probe kein nutzbarer zweiter Datenbestand zurück.

~~~sh
basis="$HOME/ShapeMyGym-Probe"
sh linux-python.sh -B rueckspiel317.py --root "$basis/quelle" \
  --key "$basis/schluessel/server.key" --vault "$basis/archive" \
  --target "$basis/ziel/Probe-01" --json
~~~

~~~bat
set "basis=%USERPROFILE%\ShapeMyGym-Probe"
45_Rueckspiel_pruefen.cmd --root "%basis%\quelle" --key "%basis%\schluessel\server.key" --vault "%basis%\archive" --target "%basis%\ziel\Probe-01" --json
~~~

Bei Erfolg liegen unter `Probe-01/bestand` die wiederhergestellte Verwaltung und die Partnerdatenbank, unter `Probe-01/profil.id` die passende Kennung. Das Ziel erhält die gesperrte Offline-Kopie ohne die Änderungen des kurz gestarteten Prüfmanagers. Es gibt keinen automatischen Start dieses Bestands. Er liegt lesbar im privaten Ordner. Ein vorhandener Ordner wird auch dann abgewiesen, wenn er leer ist. Nach einem Schreibabbruch ein eventuell unvollständiges Ziel getrennt lassen und für eine neue Probe einen neuen Namen wählen.

Vor einem manuellen Wechsel sicherstellen, dass der frühere Server samt Aufsicht gestoppt ist. Meldungen, Benutzerrechte, Löschungen, Zutritte, Zahlungen und alle Änderungen seit der Sicherung in Nord und Sued einzeln abgleichen. Ein alter Stand kann zwischenzeitlich entfernte Konten oder Daten wieder enthalten. Die [Hinweise zum Rückspiel](sicherung315.md) gelten weiterhin. Die fachliche Freigabe und das neue Sicherungsziel liegen bei der Leitung.

## Was die Prüfung abdeckt

Der [Prüfablauf](../app/recovery317.py) liest bis zu 4.096 Archive im angegebenen Verzeichnis. Bei mehr Dateien wird abgebrochen. Die Suchreihenfolge folgt der authentisierten Erstellungszeit. Nur bei gleicher Sekunde entscheidet die Änderungszeit der Datei und dann die Prüfsumme. Der Dateiname bestimmt die Auswahl nicht. Die geprüften verschlüsselten Bytes müssen beim eigentlichen Rückspiel unverändert sein. Eine gültige fremde Installation mit demselben Schlüssel scheidet durch den Abgleich der internen Profilkennung aus.

Alte Teamfreigaben, Alarmaufträge, KI-Zugänge, offene KI-Freigaben, QR-Tickets und Besuchsnachweise werden beim Rückspiel entfernt oder entwertet. Die Beitragsautomatik bleibt ausgeschaltet. Beide Datenbanken, die Auslassung der Hinweisfotos und die Sperren werden vor dem Start geprüft. Der Prüfmanager verwendet nur seine lokalen Testpartner, einen freien Loopback-Port und keinen Browser, externen Versand, Teamzugang oder Leser. Er muss den Tageslauf für beide Standorte und eine HTTP-Abfrage von `/health/ready` bestehen. Der echte Start kann innerhalb der Wegwerfkopie Testdaten ändern. Das ursprüngliche Studio wird dabei nicht geöffnet.

Die [automatischen Tests](../tests/test_recovery317.py) prüfen unter anderem ein beschädigtes jüngstes Archiv, einen trotz gültiger Verschlüsselung nicht startfähigen Tageslauf, eine falsche Zeit, ein fremdes Profil, falsche Schlüssel, parallele Aufrufe, alte Rechte, Verzeichnisverknüpfungen und die erneute Anmeldung an einem eigenen Rückspiel. Die Prüfung mit einer getrennten Ordnerstruktur lief auf demselben Linux-Rechner. Ein unabhängiger physischer Rechner, eine native Windows-Abnahme und ein vollständiger Rechnerausfall bleiben offen.

~~~sh
sh linux-python.sh -B -m unittest -v tests.test_recovery317 tests.test_server_backup315
~~~

Unter Linux x64 bestanden alle 11 neuen Rückspieltests und die 9 bisherigen Sicherungstests mit beiden Laufzeiten. Der gemeinsame Lauf benötigte 11,424 Sekunden mit System-Python und 53,530 Sekunden mit der Paketlaufzeit. Das sind lokale Einzelmessungen unter paralleler Testlast. Bei einem isolierten Versuch mit einer einzelnen 282.688 Byte großen Sicherung brauchte die Rückspielprobe 383 bzw. 1.093 Millisekunden. Der Start des Prüfprogramms selbst und die Übertragung auf ein anderes Gerät sind in diesen Einzelzeiten nicht enthalten.
