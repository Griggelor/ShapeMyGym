# Wenn der Ersatzserver zwei Zusagen noch nicht kennt

Eine Wartelistenanmeldung soll nach dem Wechsel auf eine andere Instanz erhalten bleiben. Die [PostgreSQL-Dokumentation zur Replikation](https://www.postgresql.org/docs/current/warm-standby.html) erläutert, wie sich bei asynchroner Übertragung die Bestätigung auf der Quelle und die Verfügbarkeit auf der Kopie zeitlich unterscheiden können.

Der [Prüfablauf](../scripts/pgabstand333.py) erzeugt dafür einen dritten, vollständig eigenen Cluster im [Linux-Prüfjob](../.github/workflows/extended.yml). Die beiden PostgreSQL-Prozesse auf diesem Rechner verwenden ausschließlich private lokale Sockets und synthetische Daten.

## Reihenfolge

1. **Gemeinsamer Ausgangsstand.** In Nord und Sued wird je ein Platz vergeben. Beide Datenbanken müssen die zwei bestätigten Buchungen und dieselbe Belegung ausweisen. Ein zusätzlicher WAL-Marker belegt den laufenden Empfang.
2. **Kopie anhalten.** Der Prüfprozess stoppt ausschließlich seine eigene, anhand der Prozess- und Datenbankkennung bestätigte Lesekopie. Danach bestätigt die Quelle zwei Anmeldungen zur Warteliste. Der Auftraggeber merkt sich alle vier Antworten unabhängig vom späteren Datenbankvergleich im Arbeitsspeicher.
3. **Quelle anhalten.** Der Prüfprozess liest die bestätigte Protokollposition und den vollständigen Stand der beiden Kurse, beendet die Quelle geordnet und startet ausschließlich die alte Lesekopie.
4. **Übernahme sperren.** Der Vergleich muss eine fehlende Quittung je Standort sowie einen positiven Abstand zur bestätigten WAL-Position feststellen. Auch jedes der beiden Merkmale für sich blockiert im Vergleich die Freigabe. Die Instanz muss lesend bleiben und beide fachlich gültigen Wartelistenaufträge mit SQLSTATE `25006` abweisen. Es gibt keine Hochstufung.
5. **Quelle zurückholen.** Erst nach Prüfung des ursprünglichen Datenverzeichnisses und der früheren Rolle startet die Quelle neu. Der vollständige Stand, die vier Auftragsbestätigungen und die Belegung müssen nach dem Aufholen übereinstimmen. Beide Wiederholungen müssen die frühere Quittung liefern. Die Schreibgeneration bleibt unverändert.

Der Job bricht ab, wenn der Prozessbeleg, die Rollen, der Datenbestand oder die Quittungen widersprüchlich sind. Die [portablen Tests](../tests/test_pgabstand333.py) prüfen die einzelnen Entscheidungen mit vorgegebenen Zuständen.

## Was offen bleibt

Die Kopie ist für diesen Versuch planmäßig angehalten. Bei der [separaten abrupten Unterbrechung](PGAusfall332.md) hatte sie bereits alle bestätigten Änderungen erhalten. Beide Versuche für sich belegen keinen sicheren gemeinsamen Betrieb bei unterbrochenem Netz. Die Verschiedenheit der Stromversorgung und der Speicher, ein von beiden Servern unabhängiger und dauerhafter Bestätigungsstand sowie die Entscheidung über Schreibrechte bei widersprüchlichen Netzsichten sind noch zu prüfen.

Für einen Einsatz im Studio müssen zusätzlich der Weg vom Client zur aktiven Instanz, die Wiederanmeldung und der Widerruf von Berechtigungen bei der Übernahme abgenommen werden. Ein erfolgreiches Skript im Labor schaltet keinen Produktionsdienst frei.
