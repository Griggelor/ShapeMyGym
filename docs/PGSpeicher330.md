# PostgreSQL-Labor für parallele Aufträge

Der [optionale Speicheradapter](../app/pgspeicher330.py) prüft, wie zwei Serveraufträge denselben Datenbestand ändern können. Das Grundschema zählt synthetische Einheiten an den Standorten Nord und Sued. Im selben Labor arbeitet ein [zweites Schema für die Kursvergabe](PGKurse331.md). Die Verwaltung, der Simulator und die Mitglieder-App verwenden weiterhin den bisherigen Speicher. Im portablen Paket ist keine zusätzliche Installation erforderlich.

## Prüfung starten

Der [erweiterte Workflow](../.github/workflows/extended.yml) enthält den Job **PostgreSQL · Schreibwechsel und parallele Aufträge**. Nur dieser Job installiert psycopg 3 und richtet auf seinem Linux-Runner einen separaten Cluster ein. Die Datenbank heißt `smg_labor`. Sie lauscht ausschließlich auf einem Unix-Socket im privaten temporären Verzeichnis des Prüfprozesses. Nach der Prüfung stoppt der Job den Server.

| Aufruf | Bedeutung |
| --- | --- |
| `python -B -m unittest -v tests.test_pgspeicher330` | Prüft Eingaben, Standortrechte und die Reihenfolge der Quittungen. Ohne Labor sind die vier Datenbanktests als übersprungen gekennzeichnet. |
| `python -B scripts/pgprobe330.py` | Startet im eingerichteten Job die vollständige Parallel- und Abbruchprobe. Fehlt der private Cluster, endet der Aufruf mit Fehler. |

Die Variable `SMG_PG_LAB` bezeichnet ausschließlich das vom Job neu erzeugte Verzeichnis. Eine Datenbank-URL, ein fremder Pfad ohne den privaten Socket oder ein Server mit TCP-Zugang werden abgewiesen. Der Adapter prüft Datenbank, Benutzer, Socket und Datenverzeichnis. Weder ein Benutzerkennwort noch Inhalte aus der Studioverwaltung sind erforderlich.

## Welcher Auftrag wird übernommen?

Ein Arbeitsplatz ist an eine Laborkennung, eine Schreibgeneration, einen Standort und eine Rolle gebunden. Die Leitung legt die Probe an, wechselt die Generation und führt die Rückspielprüfung aus. Leitung und Service dürfen am jeweils zugewiesenen Standort Testeinheiten buchen. Die Rollen kommen aus dem festen Prüfprogramm. Eine Anbindung an die Benutzerverwaltung des Studios oder eine eigene PostgreSQL-Rollenverwaltung gehört nicht zu diesem Versuch.

Ein Auftrag enthält Standort, Vorgangskennung, erwartete Standortrevision und eine ganze Zahl von 1 bis 1.000 Testeinheiten. Die Funktion `smg330.submit` prüft die Generation in PostgreSQL. Die Transaktion hält eine gemeinsame Sperre auf der Generationszeile und eine exklusive Sperre auf dem Standort bis zum Commit. So können Nord und Sued gleichzeitig schreiben. Aufträge desselben Standorts werden nacheinander abgeglichen.

| Situation | Erwartetes Ergebnis |
| --- | --- |
| Dieselbe Kennung, Revision und Anzahl werden am selben Standort wiederholt | Die ursprüngliche Quittung enthält weiterhin ihre damalige Summe, Revision und Generation. Die Antwort markiert die Wiederholung. |
| Dieselbe Kennung am anderen Standort | Eigener Auftrag mit eigener Quittung |
| Eine Kennung erhält einen anderen Inhalt oder zwei neue Aufträge erwarten dieselbe Revision | Konflikt 409. Es gibt keine zusätzliche Wirkung für den abgelehnten Auftrag. |
| Wechsel während einer offenen Schreibtransaktion | Der Wechsel wird wegen der Sperre abgelehnt. Die laufende Generation bleibt gültig. |
| Zwei Leitungsprozesse bestätigen denselben Wechsel | Genau eine Bestätigung ändert die Generationsnummer. |
| Der alte Arbeitsplatz meldet sich wieder | Sowohl ein neuer Auftrag als auch eine Wiederholung werden mit `STALE_WRITER` abgewiesen. Ein neuer Arbeitsplatz kann die ursprüngliche Quittung abfragen, indem er denselben Auftrag erneut einreicht. |

## Abbrüche vor und nach dem Commit

Die [Verbundprobe für PostgreSQL](../scripts/pgprobe330.py) startet je Standort zwei kurzlebige Python-Prozesse. Der erste beendet sich mit Prüfcode 73 bei bereits geschriebenen, noch unbestätigten Änderungen. Vor dem erneuten Einreichen muss der Zustand vollständig dem vorherigen Stand entsprechen. Der zweite beendet sich mit Prüfcode 74 nach dem Commit, bevor die Quittung zurückgegeben wird. In beiden Fällen ist die Datenbankverbindung beim Prozessabbruch noch offen.

Die Probe bearbeitet zuerst Nord und dann Sued. Anschließend hält sie zwei Transaktionen gleichzeitig an, eine je Standort. Erst wenn beide ihre Änderungen ausgeführt haben, versucht die Steuerung den Wechsel. Nach der Ablehnung lässt sie beide Aufträge abschließen und prüft konkurrierende Wechsel erneut.

Die Erfolgsmeldung erfordert je Standort **sechs Quittungen mit insgesamt 16 Einheiten**, vier Prozessabbrüche über beide Standorte, zwei gleichzeitig geöffnete Schreibtransaktionen, Generation 2, gesperrte Altschreiber und ein geprüftes Rückspiel. Diese Zahlen sind Sollwerte für den CI-Lauf.

## Schema und Rückweg

Die erste Migration legt bei leerem Labor das Schema `smg330` mit Versionsnummer 2, Generationszeilen einschließlich Dienstkennung für die [kontrollierte Übergabe](Schreibwechsel357.md), Standortständen und Quittungen an. Unbekannte Versionen werden abgelehnt. Jede Probe erhält eine neue Kennung. Keine Migration greift auf eine vorhandene SQLite-Datei zu.

Für eine logische Sicherung sperrt der Adapter die Generationszeile, liest die Quittungen und gleicht Revisionen, Summen und Kennungen ab. Beim Rückspiel läuft dieselbe Buchungsfunktion in einer Transaktion unter einer neuen Laborkennung. Die Probe vergleicht den vollständigen Rückspielstand mit der Sicherung. Der vorherige Laborbestand bleibt erhalten. Die Kopie besteht ausschließlich im Arbeitsspeicher der Probe und wird nicht als dauerhaftes Archiv angeboten.

**Grenze des Nachweises.** Hier läuft eine einzige PostgreSQL-Instanz. Die Schreibgeneration wechselt innerhalb dieses Servers. Der Ausfall eines Datenbankservers, Replikationsrückstand, Netztrennung, Wahl einer neuen Primärinstanz, Schutz gegen zwei gleichzeitig aktive Primärinstanzen und ein unabhängiges Sicherungsziel bleiben gesonderte [Abnahmen](Architektur_Eigenbetrieb.md).
