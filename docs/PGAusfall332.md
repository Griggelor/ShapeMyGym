# Datenbankunterbrechung während zwei Kursabsagen

Die [Ausfallprobe](../scripts/pgausfall332.py) ergänzt die [geplante Übergabe](PGWechsel330.md) im [Linux-Prüfjob](../.github/workflows/extended.yml). Ein Mitglied je Standort sagt einen gebuchten Platz ab. Der Prüfserver endet, während beide Änderungen in derselben offenen Transaktion sichtbar sind. Es gibt noch keine Bestätigung der Absagen.

Der Job erzeugt ein eigenes Wegwerflabor ohne TCP-Zugang und mit einem privaten Unterverzeichnis je PostgreSQL-Instanz. Eine bereits gesetzte Laborzuordnung führt zum Abbruch. Das Programm hat keine Parameter für vorhandene Datenbanken und akzeptiert keine externe Zieladresse.

## Was muss der Versuch zeigen?

| Zeitpunkt | Erforderlicher Nachweis |
| --- | --- |
| Vor den Absagen | Vier bestätigte Kursquittungen, je Standort ein fester Platz und ein Wartelistenplatz. Die Lesekopie hat den bestätigten Protokollstand erreicht. |
| Unmittelbar vor der Unterbrechung | Die beiden unbestätigten Absagen erscheinen in der offenen Schreibtransaktion. Die zweite Datenbank zeigt weiterhin vier Quittungen und die bisherige Belegung. |
| Abruptes Ende | Nur die eigens gestartete Quelle wird nach Abgleich der Prozesszuordnung mit dem PostgreSQL-Modus `immediate` beendet. Die offene Verbindung fällt aus. Prozessstatus, Socket und Kontrolldaten müssen einen Stillstand ohne regulären Abschluss belegen. |
| Vor der Übernahme | Die Kopie ist noch lesend, gehört zum selben Cluster und hat alle zuvor bestätigten Aufträge einschließlich Plätze und Kontorechte. Keine der unbestätigten Änderungen darf auftauchen. Unmittelbar vor dem Rollenwechsel wird der Stillstand der Quelle nochmals geprüft. |
| Nach der Übernahme | Die alte Schreibgeneration wird abgewiesen. Die beiden Absagen werden erneut eingereicht und erstmals bestätigt. Zwei Mitglieder rücken nach, sechs Kursquittungen liegen vor. |
| Neue Lesekopie | Der beschädigungsanfällige alte Stand bleibt unangetastet. Eine frische Basiskopie weist zwei weitere Stornierungen im Nur-Lese-Betrieb ab. Nach ihrer Bestätigung auf der aktiven Datenbank gleichen beide Instanzen acht Kursquittungen und zwei leere Kurse ab. |

Die [portablen Tests](../tests/test_pgausfall332.py) prüfen mit vorgegebenen Zuständen die Abbruchentscheidungen. Nur der getrennte GitHub-Datenbankjob verwendet echte PostgreSQL-Prozesse. Die gemessene Zeit beginnt unmittelbar vor der Unterbrechung und endet nach dem Belegvergleich auf der neuen Primärinstanz. Sie enthält keine Umschaltung eines externen Clients.

## Grenzen

Die [Rückstandsprobe](PGAbstand333.md) prüft in einem weiteren Cluster die Ablehnung bei fehlenden Buchungen. Der [PostgreSQL-Leitfaden](https://www.postgresql.org/docs/current/app-pg-ctl.html) erläutert den Unterschied zwischen sofortigem und geordnetem Herunterfahren.

Der Prüfcode wählt den Zeitpunkt absichtlich **nach** dem Aufholen der bestätigten Änderungen. Der Ablauf deckt den Verlust einer Primärinstanz bei noch ausstehenden Replikationsdaten nicht ab. Das Labor prüft die Datenbank auf einem Rechner. Es gibt noch keine unabhängige Entscheidung bei Netztrennung, keine automatische Wahl des schreibenden Knotens, keine Messung bei getrennten Ausfallbereichen und keine Zusicherung einer maximalen Unterbrechungszeit.
