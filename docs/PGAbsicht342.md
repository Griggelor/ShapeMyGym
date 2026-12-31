# Kursaufträge nach Abbruch zwischen Commit und Beleg

Die [Absichtsprobe](../scripts/pgabsicht342.py) untersucht die Lücke der [Belegprobe](PGBeleg334.md). Eine alte Lesekopie kann alle abgeschlossenen Belege erfüllen, obwohl die Quelle bereits weitere Buchungen gespeichert hat. Die neue Steuerung muss diesen Fall ohne den Arbeitsspeicher der früheren Steuerung erkennen.

## Ablauf und Abnahmekriterien

1. Im privaten Labor entstehen je ein Festplatz für Nord und Sued. Die Kopie erreicht diesen ersten Abschluss und wird geordnet angehalten.
2. Unter der gemeinsamen Schreibsperre legt die Steuerung vor der ersten Änderung beide Wartelistenaufträge dauerhaft ab. Sie liest die Datei zurück und prüft Systemkennung, Lauf, Schreibgeneration, Kursbeginn, letzte WAL-Position sowie Standort, Konto, Mitglied und vollständigen Auftrag. Beide Änderungen laufen in derselben synchron bestätigten Transaktion.
3. Direkt nach dem Commit beendet sich die Steuerung mit Code 76. Es gibt noch keinen zweiten Abschlussbeleg. Der Versuchsleiter unterbricht ausschließlich die eigene Quelle und startet die alte Kopie.
4. Eine neue Steuerung findet eine vollständige zweite Absicht ohne Abschluss. Sie verweigert die Übernahme, obwohl die Kopie exakt den ersten Beleg erfüllt. PostgreSQL muss einen Schreibversuch je Standort mit SQLSTATE `25006` abweisen. Die Kopie bleibt unverändert.
5. Nur die ursprüngliche Quelle darf nach ihrem Wiederanlauf den offenen Stand klären. Alle vier Quittungen, die bisherigen Zeitstempel, Belegungen, Konten und die Schreibgeneration müssen zum Auftrag passen. Die dauerhaft geschriebene WAL-Position muss jenseits der Absicht liegen. Erst dann entsteht der zweite Abschluss. Zur Klärung wird kein Auftrag wiederholt.
6. Ein weiterer Prozess prüft beide Abschlüsse und die aufgeholte Lesekopie. Erst danach überprüft er mit vier Wiederholungen, dass alle als Duplikate erkannt werden und der Bestand gleich bleibt.

Pro Lauf gibt es einen privaten Ordner außerhalb beider Datenverzeichnisse. `lauf.json` enthält Zuordnung und Prüfwert der Belegprobe. `absicht-1.json` und `absicht-2.json` enthalten die Aufträge, `stand-1.json` und `stand-2.json` die Abschlüsse. Eine exklusive Prozesssperre ordnet die Zugriffe. Die [Dateiablage](../app/server_backup.py) synchronisiert jede Datei, veröffentlicht sie ohne Überschreiben und synchronisiert unter Linux das Verzeichnis.

Eine fehlende oder beschädigte Zuordnung, eine unvollständige Absicht oder ein widersprüchlicher Abschluss beenden die Prüfung mit Fehler. Ein Abbruch vor dem Commit kann ebenfalls eine offene Absicht hinterlassen. Ohne vollständigen Nachweis bleibt sie gesperrt. Es gibt weder eine automatische Stornierung noch eine Freigabe nach Zeitablauf.

## Ausführung

Die [portablen Tests](../tests/test_pgabsicht342.py) nutzen echte Dateien und kurzlebige Python-Prozesse mit vorgegebenen Datenbankantworten.

```sh
python -B -m unittest -v tests.test_pgabsicht342
```

Der isolierte Linux-Prüfjob benötigt PostgreSQL und psycopg 3. Er erzeugt einen neuen Cluster mit lokalen Unix-Sockets und gibt bei Erfolg eine JSON-Zeile mit den Ergebnissen aus.

```sh
env -u SMG_PG_LAB python -B scripts/pgabsicht342.py
```

## Grenzen

Der Versuchsleiter bleibt für die Prozessverwaltung aktiv. Die neue Steuerung erhält von ihm keine Aufträge, Quittungen oder Prüfwerte. Laufdatei und Belege teilen sich denselben privaten Speicher. Der Versuch setzt dessen Erhalt voraus. Quelle, Kopie und Journal liegen auf einem Rechner und werden nach der Probe entfernt. Der Nachweis umfasst weder einen Rechnerausfall noch eine automatische Wahl der Primärinstanz. Die portable Studioverwaltung bleibt bei SQLite.
