# Ein Kursplatz in zwei Verwaltungsdiensten

**Die normale portable Installation bleibt bei SQLite.** Der [Kursadapter](../app/pgkurse331.py) läuft im separaten [PostgreSQL-Labor](PGSpeicher330.md). Er ermöglicht eine Prüfung der fachlichen Platzvergabe über mehrere Verbindungen zu einer gemeinsamen Datenbank. Die Anmeldung findet in zwei eigens erzeugten lokalen Demo-Datenbanken statt. Sie erhalten je sechs synthetische Testkonten. Nur der Prüfcode verbindet diese Anmeldungen mit der Kursdatenbank.

## Was muss bei zwei gleichzeitigen Buchungen passieren?

Zwei Mitglieder sehen den letzten freien Platz und bestätigen gleichzeitig dieselbe Kursrevision. Eine Buchung gelingt. Das andere Mitglied erhält die Aufforderung, den aktuellen Plan erneut anzusehen. Die Anmeldung auf der Warteliste erfordert eine neue Entscheidung. Beide Speicherwege verwenden dafür [dieselbe Entscheidungsfunktion](../app/member.py).

| Schritt je Standort | Erwarteter Stand |
| --- | --- |
| Zwei Mitglieder buchen den letzten Platz | Eine Zusage, eine Ablehnung und keine automatische Warteliste |
| Beide Portale senden denselben Wartelistenauftrag des zweiten Mitglieds | Eine neue Quittung und eine Wiederholung |
| Ein drittes Mitglied meldet sich an | Zwei Wartende |
| Die erste wartende Person storniert und meldet sich erneut an | Sie steht wieder am Ende der Warteliste |
| Das Mitglied mit dem festen Platz storniert | Das dritte Mitglied rückt auf den festen Platz nach |
| Eine frühere Zusage wird erneut abgefragt | Die frühere Quittung bleibt erhalten. Der Platz wird nicht nochmals vergeben. |

Der [Vergleichstest](../tests/test_pgkurse331.py) führt die Reihenfolge mit der lokalen Mitgliederschnittstelle und dem Prüfadapter aus. Der [Paralleltest](../scripts/pgkursprobe331.py) verwendet getrennte Instanzen von `Service` im selben Prozess und unabhängige Datenbankverbindungen. Die Aufrufe gehen direkt an die Dienstmethode. Die [Architekturprobe](../scripts/architekturprobe.py) prüft den HTTP-Weg im normalen Einzelbetrieb separat.

## Regeln beim Festschreiben

1. Der Anmeldedienst bestimmt Mitglied, Konto und Standort aus der Sitzung. Der Auftrag enthält Kurs, Version, Absicht, Revision und Vorgangskennung.
2. Der Datenbankadapter sperrt die aktuelle Schreibgeneration gemeinsam und das zugehörige freigegebene Konto exklusiv. Ein gesperrtes Konto oder ein abgelöster Dienst erhält auch keine frühere Quittung zurück.
3. Pro Standort, Konto, Mitglied und Vorgangskennung gibt es höchstens eine Quittung. Ein abweichender Auftrag mit derselben Kennung scheitert. Für neue Aufträge prüft der Adapter unter der Kurssperre den Beginn und die aktuelle Belegung.
4. Quittung, Belegung und Kursrevision ändern sich in einer Transaktion. Die Reihenfolge bestätigter Anmeldungen bestimmt die Warteliste. Die Standprüfung rekonstruiert aus den Quittungen alle Plätze und vergleicht das Ergebnis mit den gespeicherten Zeilen.

Beim blockierten Abschluss in Nord muss der Generationswechsel warten, während Sued weiterarbeiten kann. Nach dem Wechsel verliert die alte Instanz ihr Schreibrecht. Die Probe beendet je Standort einen Kindprozess vor der Bestätigung und einen nach der Bestätigung vor Auslieferung der Antwort. Im ersten Fall muss der Stand unverändert bleiben. Im zweiten muss eine Wiederholung genau die bestätigte Buchung erkennen. Der Sollstand beträgt 16 Quittungen und acht Einträge einschließlich der Wartelisten.

## Wechsel und Grenzen

Die [physische Replikationsprobe](PGWechsel330.md) verwendet einen weiteren, unabhängigen Kursbestand. Sie vergleicht die Nutzerzuordnung, Kontofreigaben, Anmeldereihenfolge und Quittungen vor der Übergabe, nach der Hochstufung und beim Aufbau einer neuen lesenden Kopie. Die neue Kopie muss einen Stornoversuch mit dem PostgreSQL-Status `25006` abweisen. Erst nach Storno auf dem aktiven Server darf sich ihre Belegung durch Replikation verändern.

Die [GitHub-Prüfung](../.github/workflows/extended.yml) richtet für diese Tests einen privaten Cluster ein. Außerhalb dieses Clusters überspringt der portable Testlauf die beiden Datenbankvergleiche, die [kontrollierte Übergabe mit Rückwechsel](Schreibwechsel357.md) und die vier früheren Zählertests. Sie zählen erst mit einem eigenen Ergebnis im Datenbankjob.

**Offen bleiben** eine gemeinsame produktive Identitätsverwaltung, ein vollständiger Umstieg des Studio-Datenbestands, Netzwerkpartitionen, ein unerwarteter Ausfall der Primärinstanz und zwei unabhängig versorgte Rechner. Die Rückspielfunktion für die synthetischen Zähler erfasst keine Kurse. Für den Kursvergleich wird im Labor die physische Replikation verwendet.
