# Postfach nach dem lokalen Rückspiel prüfen

**DAT-02 · Teilabnahme für synthetische Daten.** Beim [Offline-Rückspiel](sicherung.md) von Demo und Arbeitsbereich prüft `restore.py` die App-Nachrichten beider Studios. Eine unklare Zuordnung zwischen Mitglied, Studio, Postfach und Bild stoppt den Austausch. Enthält die Kopie App-Nachrichten, erhält sie vor dem Dateitausch eine eigene Sperre in der Datenbank. Die Startprüfung in `app/db.py` verhindert die Bereitstellung im regulären Studio und in `Service`. Bestände ohne solche Nachrichten behalten den bisherigen Ablauf.

## Vorgehen für die Studioleitung

1. Nur eigene Testdaten verwenden. Original, Sicherung und die aktuellen bestätigten Entscheidungen für beide Studios getrennt aufbewahren. Studio und MCP beenden. Im Wiederherstellungsdialog die Sicherung wie bisher auswählen und den Austausch bestätigen. Der frühere Zielbestand wird bei vorhandenem Ziel separat gesichert.
2. `Wiederherstellen.cmd` oder `sh linux-python.sh -B restore.py` erneut starten. Für Demo **PD**, für Arbeitsbereich **PA** wählen. Die Datei `Postfach-<Vorgang>.json` im Datenverzeichnis enthält die offenen Entscheidungen nach Standort und Nachrichtenkennung. Enter vertagt den Abgleich. Diese Datei privat halten. Sie enthält Mitgliedsnummern und Prüfsummen, keine Texte oder Bilddaten.
3. Die Leitung prüft **jeden Eintrag** anhand der separat aufbewahrten, aktuellen Entscheidungen. Im Feld `entscheidung` bedeutet `behalten` die komplette Übernahme, `foto` das Entfernen nur des Bildes und `entfernen` das Entfernen der gesamten neuen Einzelmeldung samt Foto und Postfachindex. Letzteres ist bei Antrag, Bearbeitung, Aufgabe oder Antwort gesperrt. Quittungen, Buchungen und Finanzbelege bleiben erhalten. Bei fehlender Grundlage die Freigabe offenlassen. Ein geschlossener Dialog oder ein bearbeiteter Antrag reicht als Nachweis nicht aus.
4. Erst nach vollständiger Prüfung `bestaetigt` auf `true` setzen und die bestätigte Liste separat verwahren. Die Leitung ermittelt den SHA-256-Wert der freigegebenen Datei, z. B. mit `sha256sum DATEI` oder `Get-FileHash DATEI` in PowerShell, und übergibt ihn getrennt. Im Dialog **PD** oder **PA** diesen Wert eingeben. Die Liste muss bytegleich mit der bestätigten Fassung sein. Bei Abweichung oder Abbruch bleibt die Sperre bestehen. Nach Korrektur denselben Abgleich wiederholen.
5. Nach erfolgreichem Abgleich beide Studios kontrollieren. Die frühere Sicherung bleibt unverändert. Für eine Rückkehr den separat gesicherten Vorzustand im Offline-Dialog auswählen. Jedes Rückspiel mit App-Nachrichten erhält eine neue Vorgangskennung und verlangt eine eigene Prüfung.

Die Liste ist an Vorgang, Ziel und Postfachbestand gebunden. Studio- und MCP-Sperre, gemeinsame SQLite-Transaktion, erneute Inventur und Audit je Studio schützen den Abschluss. Das Verfahren setzt einen vertrauenswürdigen lokalen Bediener voraus. Die Prüfsumme belegt weder die Rolle der freigebenden Person noch die Aktualität der externen Entscheidung. Eine unabhängige verbindliche Entscheidungsquelle, verbindliche Aufbewahrungsfristen, Löschung bearbeiteter Verläufe und Folgeaufgaben sowie Serverarchive, Spielstände und direkte Dateikopien bleiben offen. Keine physische Löschung früherer Sicherungen oder freier SQLite-Seiten.

## Prüfpfad

```sh
sh linux-python.sh -B scripts/loeschprobe354.py
sh linux-python.sh -B -m unittest tests.test_wiederanlauf356 tests.test_uebergabe354 tests.test_restore tests.test_bestand346 tests.test_reply37 tests.test_operations36
```

Die [Übung](Uebergabe354.md) nutzt jetzt den Offline-Abgleich. Ein separater synthetischer Ausgangsbestand liefert den Sollzustand. Zwei entfernte und zwei erhaltene Hinweise, Belegwiederholung, Fotoabruf durch Mitglieder und Leitung, fünf gesperrte Versuche sowie ein provozierter Abbruch nach Nord werden geprüft. Die zusätzliche Testklasse prüft unter anderem den blockierten Prozessstart über `studio.py`, den Freigabedialog, eine veraltete Freigabe nach erneutem Rückspiel, Betriebssperren, den separaten Bildentzug und den anschließenden lokalen Serverstart.

Am lokalen Entwicklungsstand auf Basis von R7a bestanden unter Linux x64 mit der portablen Python-3.13-Laufzeit 52 von 52 Prüfungen in 21,926 Sekunden, ohne Auslassungen. Am Ausgangsstand öffnete der Dienst die Kopie ohne Freigabe. Ein anfänglicher Bytevergleich zweier unabhängig erstellter Sicherungen erfasste auch unterschiedliche SQLite-Kopfzeilen. Die Prüfung vergleicht nun die unveränderte Originaldatei bytegenau und die beiden Sicherungen auf Fachzeilenebene. Windows und ein eigenständiges Zielgerät wurden in dieser Teilprüfung nicht ausgeführt.
