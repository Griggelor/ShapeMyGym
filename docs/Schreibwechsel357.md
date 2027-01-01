# Kontrollierte Übergabe des Schreibdiensts im PostgreSQL-Labor

BET-12 bleibt offen. Der Versuch prüft zwei Bewerber und die Rückkehr des ursprünglichen Diensts an einer gemeinsamen Datenbank. Die portable Verwaltung läuft weiterhin mit SQLite.

## Ablauf

Die Laborleitung legt mit `Lab.create("admin", writer_id=...)` eine eigene Kennung für den ersten Dienst fest. Jeder Dienst erhält eine eigene Folge von 32 hexadezimalen Kleinbuchstaben oder Ziffern. Diese Kennungen dienen der Zuordnung kooperierender Dienste im Test. Eine Authentifizierung unabhängiger Server fehlt noch.

1. Bei jedem Kursauftrag, jeder Kontosperre, Kursfreigabe und Zählerbuchung prüft die Transaktion Lauf, Generation und Dienstkennung unter gemeinsamer Zeilensperre. Das gilt auch beim Abruf einer alten Quittung. Fehlt die Entscheidung, bleibt der Zugriff gesperrt.
2. Die Leitung liest mit [checkpoint](../app/pgkurse331.py) die geprüften Zählerstände, Kurse, Konten, Plätze und Originalquittungen beider Standorte unter einer gemeinsamen exklusiven Sperre. Der Bewerber muss diesen Stand zur Übergabe vorlegen.
3. [handover](../app/pgkurse331.py) fordert dieselbe Zeile exklusiv und ohne Wartezeit an. Eine offene Buchung verhindert die Freigabe mit `LAB_LOCKED`. Bei einem inzwischen geänderten Bestand folgt `CHECKPOINT_MISMATCH`. Dann ist ein neuer Abgleich erforderlich. Ein fehlgeschlagener Versuch bei intakter Entscheidung belässt das Schreibrecht beim bisherigen Dienst.
4. Eine einzige Transaktion setzt Generation und Dienstkennung. Der Gewinner darf erst nach bestätigtem Commit starten. Ein verlorener Bescheid erfordert eine Klärung an der gemeinsamen Stelle. Das bloße Hochzählen der lokalen Generation oder ein Aufruf der alten Wechselmethode genügt nicht.
5. Beim Rückwechsel gilt dieselbe Prüfung. Auch bei gleicher Dienstkennung ist die alte Generation ungültig. Eine frühere Kursfreigabe lässt sich nach dem Wechsel nicht weiterverwenden.

## Nachweise

`python -B -m unittest -v tests.test_kurszugang338 tests.test_pgkurse331 tests.test_pgspeicher330` läuft ohne Zusatzpakete. Der portable Versuch verwendet eine SQLite-Datenbank im Speicher mit übersetzten Platzhaltern und ohne PostgreSQL-Zeilensperren. Er entfernt die Kontrollzeile, unterbricht einen Wechsel nach der Änderung vor dem Commit und prüft einen veralteten Rückwechsel nach Kontosperre. Eine isolierte Gegenprobe ohne Prüfung der Dienstkennung ließ den Test wie erwartet scheitern.

Im [PostgreSQL-Job](../.github/workflows/extended.yml) führt derselbe Befehl zusätzlich sieben Datenbankfälle aus. Der neue [Konkurrenztest](../tests/test_pgkurse331.py) hält je eine Buchung für Nord und Sued vor dem Commit an. Beide Bewerber müssen zunächst an den Sperren und danach am veralteten Stand scheitern. Mit dem nachgeführten Stand darf genau einer gewinnen. Der unterlegene Dienst bleibt auch mit der gültigen Generationsnummer gesperrt. Vor dem Rückwechsel prüft der Test zusätzlich einen Rückstand nur bei den Zählern.

Soll je Standort nach Rückkehr in Generation 3 sind drei Kursquittungen für Buchung, Storno und erneute Buchung, genau ein Platz und eine Zählerquittung über sieben Einheiten aus Generation 2. Wiederholungen müssen die Originalquittungen erhalten. Die echte Konkurrenzprüfung benötigt den privaten Wegwerfcluster mit psycopg 3. Im lokalen Entwicklungslauf fehlten Server und Treiber.

## Daten und Grenzen

Die Erstinstallation von [smg330](../app/pgspeicher330.py) legt Version 2 im frischen Labor an. Frühere Laborversionen werden abgewiesen. Für den Rückweg den früheren Code mit einem eigenen frischen Wegwerfcluster starten. Der bestehende logische Rückspieltest prüft Zähler unter einer neuen Laufkennung. Für Kursdaten gibt es die getrennte [physische Replikationsprobe](PGWechsel330.md). Beide Verfahren erteilen keine Schreibfreigabe für einen vorhandenen Lauf.

Die Bewerber verwenden unabhängige Verbindungen auf einem Rechner. Der Vergleichsstand liegt im Speicher. Es gibt noch keine unabhängige Belegablage, keinen Nachweis bei Verlust der Steuerungsmaschine, Netztrennung oder mehreren Primärdatenbanken und keine automatische Übernahme im Studio. Für BET-12 fehlen die dauerhafte externe Entscheidung, die Anbindung an alle Schreibwege des Servers und der Versuch auf getrennten Rechnern.
