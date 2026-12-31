# Kursbestätigungen nach Verlust des Prüfprozesses

Eine Buchung je Standort ist auf beiden Datenbanken sichtbar. Danach fällt die Replikation aus. Die Quelle bestätigt noch je eine Anmeldung zur Warteliste in Nord und Sued. Der Prozess, der diese Antworten empfangen hat, endet abrupt. Anschließend fällt auch die Quelle aus. Woran erkennt ein neuer Prüfprozess, dass der lesenden Kopie zwei Zusagen fehlen?

Die [Belegprobe](../scripts/pgbeleg334.py) verbindet den [Ausfall der Quelle](PGAusfall332.md) mit dem [Replikationsrückstand](PGAbstand333.md). Sie vergleicht den Datenbankstand mit zwei Dateien außerhalb beider PostgreSQL-Verzeichnisse. Alle Aufträge verwenden synthetische Daten.

## Was in den Belegen steht

Der erste Beleg enthält beide Festplätze. Der zweite enthält zusätzlich die zwei Wartelistenanmeldungen. Der Buchungsprozess vergleicht für jeden Auftrag die tatsächlich empfangene Antwort mit den gespeicherten Quittungen. Unter der gemeinsamen Sperre liest er auch die dauerhaft geschriebene Position im Änderungsprotokoll der Quelle (WAL).

Jeder Beleg bindet die PostgreSQL-Systemkennung, die Kennung des Versuchslaufs, die Schreibgeneration, den Kursbeginn und die WAL-Position an die bestätigten Aufträge. Pro Auftrag enthält er Standort, Kurs, Mitglied, Konto, Vorgangskennung, Entscheidung, Revision, Schreibgeneration und Bestätigungszeit in UTC.

Die [Dateifunktion des Sicherungsmoduls](../app/server_backup.py) schreibt zunächst eine private temporäre Datei und synchronisiert sie. Die Veröffentlichung legt den endgültigen Namen atomar an. Ein bereits vorhandener Beleg bleibt unverändert. Unter Linux wird anschließend das Verzeichnis synchronisiert. Die Hilfsprozesse erhalten den einmaligen Prüfwert für HMAC-SHA-256 über eine interne Leitung. Die Steuerung hält diesen Wert und die Laufzuordnung im Speicher. Sie erhält keine Kopie der Buchungsantworten.

## Abnahmekriterien

| Phase | Was der Versuch belegen muss |
| --- | --- |
| Festplätze | Der erste Buchungsprozess endet nach der Veröffentlichung mit Code 74. Ein neuer Prozess bestätigt den ersten Beleg auf der Kopie. |
| Rückstand | Bei gestoppter Kopie bestätigt die Quelle beide Wartelistenplätze. Der zweite Buchungsprozess endet nach der Veröffentlichung mit Code 75. Ein neuer Leser verlangt beide Dateien, unveränderte frühere Quittungen und eine höhere WAL-Position. |
| Ausfall | Die Steuerung unterbricht ausschließlich die eigene Quelle mit `pg_ctl -m immediate`. Sie prüft den Stillstand und den fehlenden regulären Abschluss. Nur die alte Lesekopie startet wieder. |
| Verweigerung | Ein neuer Prozess muss einen positiven WAL-Abstand, den unveränderten ersten Stand und genau eine fehlende Wartelistenquittung je Standort feststellen. PostgreSQL muss beide gültigen Schreibversuche mit SQLSTATE `25006` abweisen. Die Kopie bleibt lesend. |
| Wiederanlauf | Die ursprüngliche Quelle startet nach erneuter Zuordnungsprüfung. Nach der WAL-Aufholung liest ein weiterer Prozess beide Belege erneut. Vier Quittungen, die Kursplätze, die Kontofreigaben und die Schreibgeneration 1 müssen übereinstimmen. Alle vier Wiederholungen müssen als Duplikate erkannt werden. |

Ein einzelner älterer Beleg genügt nicht. Fehlende, unvollständige, widersprüchliche oder einem anderen Lauf zugeordnete Dateien beenden die Prüfung mit Fehler. Ein solcher Fehler zählt auch während der Verweigerungsprobe nicht als erfolgreicher Rückstandsnachweis.

## Ausführen

Die [portablen Tests](../tests/test_pgbeleg334.py) verwenden echte Dateien und eigene kurzlebige Python-Prozesse mit vorgegebenen Datenbankantworten.

```sh
python -B -m unittest -v tests.test_pgbeleg334
```

Der [PostgreSQL-Prüfjob](../.github/workflows/extended.yml) stellt die Programme von PostgreSQL und psycopg 3 bereit. Für die zusätzliche Probe muss die Zuordnung zum früheren Cluster entfernt sein. Das Skript erzeugt selbst einen neuen privaten Cluster und ein zweites temporäres Verzeichnis für die Belege. Beide Server verwenden lokale Unix-Sockets.

```sh
env -u SMG_PG_LAB python -B scripts/pgbeleg334.py
```

Bei Erfolg gibt das Skript eine JSON-Zeile mit Zählern und dem beobachteten WAL-Rückstand in Byte aus. Auch technische Protokolleinträge tragen zu diesem Abstand bei. Die Belege werden nach dem Versuch gelöscht.

## Grenzen

Die beiden Datenbankprozesse und der Belegordner liegen auf einem Rechner. Die Steuerung überlebt die Abbrüche der beiden Buchungsprozesse. Der Versuch setzt die erfolgreiche Veröffentlichung vor dem jeweiligen Abbruch voraus. Zwischen dem Commit und der Ablage des Belegs besteht noch ein Zeitfenster. Eine verlorene Bestätigung in diesem Fenster, der Verlust der Steuerung samt Prüfwert, eine Netztrennung, ein eigener Speicher auf einem unabhängigen Rechner und eine automatische Wahl der Primärinstanz bleiben offen. Die portable Studioverwaltung arbeitet weiterhin mit SQLite.
