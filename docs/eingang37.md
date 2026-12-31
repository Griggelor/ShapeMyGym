# Dateieingang · Kundenpost, Geräte und Personenzähler

Der zusätzliche lokale Prozess liest synthetische Dateien ein und liefert sie über die regulären Managementvorgänge `ops.mail`, `ops.signal` und `ops.occupancy` aus. Er schreibt weder in die Verwaltungsdatenbank noch in den Spielzustand. Die fachliche Entscheidung über einen Vorgang bleibt in der Verwaltung. Ein Mailabruf per IMAP, Versand und Verbindungen zu realen Geräten sind hier nicht eingerichtet.

## Erste Runde mit drei Beispielen

1. Einen neuen Testspielstand verwenden. Für die Zählerdatei muss die Studiozeit mindestens den 1. Dezember 2026 um 05:40 Uhr in Berlin erreicht haben. Zuerst `08_Simulator_Server.cmd`, dann `09_Manager.cmd` starten. Unter Linux entsprechend `sh Simulator_Server.sh` und `sh Manager.sh` verwenden.
2. `18_Eingang.cmd` oder `sh Eingang.sh` öffnen. Mit zwei Eingaben der Enter-Taste Studio Nord und Spielstand 1 wählen. Im Menü **3** eingeben. Drei Testdateien liegen jetzt in `daten/Eingang/spiel-1/Nord/Neu`. Es wurde noch nichts übertragen.
3. Den Eingang wieder starten, denselben Standort und Spielstand wählen und mit **1** einmalig übernehmen. Die vollständige Startadresse **aus dem Konsolenfenster des Managers** in die verdeckte Abfrage einfügen. Beim Tippen oder Einfügen bleibt die Zeile leer. Enter drücken. Die Adresszeile im Browser kann den Startschlüssel bereits entfernt haben. Adresse und Zwischenablage vertraulich behandeln.
4. Im Manager **Studiobetrieb** aktualisieren. Im **Posteingang** liegt die Frage nach einer Trainingspause. Unter **Geräte** steht das gesperrte Testgerät 37 mit Prüfauftrag. **Kennzahlen** zeigt für Dezember 2026 zehn zusätzliche Messminuten bei drei Personen und 30 Plätzen. In einem leeren Monat entspricht das 10 % Auslastung für die erfasste Zeit. Messungen an bereits belegten Minuten müssen widerspruchsfrei sein.
5. Die Testdateien erneut ablegen und wieder übernehmen. Drei Duplikate sind zu erwarten. Das Inventar enthält weiterhin dieselbe Sperre. Testgerät 37 ist ein eigenständiger Inventareintrag und hat keinen Platz auf der Studiokarte.

Für die Rückwirkung auf die Karte im Simulator **Post & Technik** aktivieren. Dann die Kennung eines vorhandenen Geräts wie `bike` mit einer neuen Fehlerkennung und ohne Namensangabe melden. Bei aktivierter Geräteübertragung erscheint die Sperre am Ergometer. Eine positive Meldung allein hebt eine Sperre nicht auf. Die zuständige Person prüft die Freigabe mit einem Vermerk. Die [Bedienung des Managers](betrieb36.md) beschreibt die weitere Bearbeitung.

## Bedienung ohne Menü

Beispiele im Terminal unter Linux. Unter Windows `sh Eingang.sh` jeweils durch `18_Eingang.cmd` ersetzen.

```sh
sh Eingang.sh --standort Sued --slot 2 --init
sh Eingang.sh --standort Sued --slot 2 --beispiele
sh Eingang.sh --standort Sued --slot 2
sh Eingang.sh --standort Sued --slot 2 --watch
```

| Option | Wirkung |
|---|---|
| Keine Argumente am Starter | Auswahlmenü, auch ohne geöffneten Browser bedienbar |
| `--standort` und `--slot` | Nord oder Sued und Spielstand 1 bis 9. Ohne Modus erfolgt ein einzelner Durchlauf. |
| `--init` | Nur Verzeichnisse einrichten |
| `--beispiele` | Drei Muster aus dem Standortordner unter `Beispiele/Eingang` kopieren. Vorhandene gleichnamige Dateien bleiben erhalten. |
| `--watch` | Alle drei Sekunden prüfen. Neue Dateien müssen bei zwei aufeinanderfolgenden Prüfungen gleich groß sein und dieselbe Änderungszeit sowie Dateikennung haben. Mit Strg+C anhalten. |
| `--ordner` | Eigenes lokales Basisverzeichnis anstelle von `daten/Eingang`. Standort und Spielstand werden immer darunter angelegt. |

Nur vertrauenswürdige lokale Ordner verwenden. Keine Zugangsdaten als Argument, in Konfigurationen, in Eingangsdateien oder in Protokollen hinterlegen. Die Adresse wird im Terminal verdeckt bzw. für eine automatisierte Testprobe über eine kurzlebige Eingabepipe gelesen. Der Client akzeptiert die lokale Manageradresse auf 127.0.0.1, prüft die aktive Kopplung, den gewählten Spielstand und den Demo-Modus. Er eröffnet eine eigene Sitzung der Testleitung. Bei Sitzungsende, einem Managerwechsel oder nach Neustart den Eingang mit der aktuellen Startadresse neu starten. Eine bereits laufende Überwachung ist an ihre Sitzung gebunden. Die Verbindung wird bei Inaktivität nicht von sich aus geprüft.

Pro Paket und Spielstand einen eigenen Eingangsbestand verwenden. Die Spielstandnummer allein unterscheidet zwei Kopien desselben Pakets nicht. Der Zugang zur lokalen Demo setzt einen vertrauenswürdigen Rechner voraus. Ein eigener technischer Dienstnutzer mit eingeschränkten Berechtigungen ist vor einem realen Betrieb noch einzurichten.

## Welche Dateien werden angenommen?

Die Quelle sollte zunächst in eine Datei mit der Endung `.part` schreiben, die Datei schließen und innerhalb desselben Verzeichnisses auf `.eml` oder `.json` umbenennen. Bei einem einmaligen Durchlauf müssen alle Eingänge fertig geschrieben sein. Bei mehreren Meldungen Dateinamen mit aufsteigender Nummer verwenden. Die Verarbeitung erfolgt in Sortierfolge der Namen. Die Quelle bleibt für die Reihenfolge der Geräteereignisse verantwortlich.

**Kundenpost** · Eine EML-Datei bis 40.000 Byte in UTF-8 mit einem eindeutigen Absender unter `.invalid`, Betreff und auslesbarem Klartextteil. Eine Message-ID verbessert die Dublettenprüfung. Wenn das optionale Feld `X-ShapeMyGym-Standort` vorhanden ist, muss es genau dem gewählten Standort entsprechen. Fehlt es, entscheidet der Standortordner. Die Adresse allein beweist keine Identität. Der Eingang löst keine Vertragsänderung und keine Zahlung aus.

**Geräte und Zähler** · Eine UTF-8-JSON-Datei pro Meldung bis 128.000 Byte. Die Hülle enthält genau fünf Felder. `eventId` ist je Standort und Meldungstyp eine eindeutige fachliche Kennung mit 1 bis 80 Buchstaben aus A bis Z bzw. a bis z, Ziffern, Punkt, Unterstrich, Doppelpunkt oder Bindestrich. Dieselbe Meldung behält ihre Kennung bei jeder Wiederholung. Eine neue Zustandsänderung braucht eine neue Kennung. Eine bereits verarbeitete Kennung mit verändertem Inhalt führt zu einem Konflikt.

```json
{
  "format": "shapemygym.input/1",
  "site": "Nord",
  "eventId": "werkstatt-2026-001",
  "type": "signal",
  "data": {"code": "bike", "status": "broken", "note": "Unruhiger Lauf"}
}
```

Für ein bisher unbekanntes Gerät ist zusätzlich `name` im Datenobjekt erforderlich. Zulässige Zustände sind `ok`, `dirty`, `broken` und `offline`. Ein vorhandener Inventarname muss bei erneuter Angabe exakt passen. Die Gerätemeldung wird zum Empfangszeitpunkt im Manager verarbeitet. Eine verspätet gelieferte neue Meldung hat keine automatische Vorrangprüfung nach externem Messzeitpunkt.

```json
{
  "format": "shapemygym.input/1",
  "site": "Nord",
  "eventId": "zaehler-2026-001",
  "type": "occupancy",
  "data": {
    "samples": [
      {"start": "2026-12-01T05:30+01:00", "minutes": 10, "people": 3, "capacity": 30}
    ]
  }
}
```

Zulässig sind abgeschlossene Messintervalle ohne Personenkennungen. Vorab die Zeit im Manager prüfen. Ein Intervall in der Zukunft wird abgelehnt. Die Details zu Kapazität, Zeitstempeln und überlappenden Intervallen stehen unter [Anonymer Personenzähler](betrieb36.md). Bei derselben Zeitreihe nur eine konsolidierte Quelle verwenden.

## Zustellzustände und Wiederanlauf

| Ordner | Bedeutung |
|---|---|
| `Neu` | Bereitgestellte Dateien. Andere Endungen und unveröffentlichte Teildateien bleiben liegen. |
| `InArbeit` | Original während der Zustellung. Nach Abbruch wird es beim nächsten Start zuerst bearbeitet. Nicht manuell verändern. |
| `Archiv` | Übernommene oder bereits bekannte Eingänge. |
| `Fehler` | Originale mit eindeutigem Formatfehler, Standortkonflikt oder fachlicher Ablehnung. |
| `Quittungen` | JSON je bearbeiteter Datei mit neutralem Dateischlüssel, Standort, Spielstand, Vorgang, UTC-Zeit und Status. Bei Erfolg ist die interne Nummer enthalten, bei Ablehnung der Grundcode und gegebenenfalls die Support-ID. |

Die Übernahme benennt jede Quelldatei mit einem neutralen Schlüssel um. Zu einer archivierten oder abgelehnten Datei gehört eine Quittung mit demselben Stammnamen. Der ursprüngliche Name, Mailtext und Absender stehen nicht in der Quittung. **Die Originaldateien bleiben lesbar erhalten**. Nur synthetische Testinhalte einsetzen, den Ordner schützen und nach Abschluss einer Probe bedarfsgerecht aufräumen. Das externe Eingangsverzeichnis ist unabhängig von der Spielstandsicherung. Es wird nicht automatisch mitgesichert oder zurückgesetzt.

Bei `FORMAT`, `GROESSE`, `TESTADRESSE`, `STANDORT` oder `NUTZDATEN` zuerst die Quelldatei prüfen. Bei `MANAGER` die Felder, Gerätekennung, Empfangszeit und mögliche Dubletten mit abweichenden Inhalten prüfen. Korrekturen als neue Datei nach `Neu` legen. Bleibt die Verbindung ungeklärt, stoppt die Reihenfolge vor den nächsten Dateien. Im Überwachungsbetrieb folgen bis zu drei Wiederholungen nach 2, 4 und 8 Sekunden. Im Einmallauf oder nach den Wiederholungen den Eingang neu starten. Bei falscher Startadresse oder abgelaufener Sitzung ist die erneute Anmeldung erforderlich.

Die Eingangsquelle leitet die `request_id` aus Standort, Vorgang und Ereigniskennung ab. Bei EML zählt der normalisierte Text. Der Manager prüft zusätzlich die Message-ID oder den Nachrichteninhalt. Geht die Bestätigung nach dem Speichern verloren, kann die Wiederholung im selben Bestand den bereits ausgeführten Vorgang erkennen. Nach Rücksetzen auf eine frühere Sicherung gilt nur der dort vorhandene Quittungsstand. Die Sperre des Verzeichnisses verhindert zwei parallele Übernahmen aus demselben Ordner.

**Rückgabewerte** · 0 für einen abgeschlossenen Lauf ohne Fehler oder die Ordneraktion, 2 für ungültige Optionen, 3 für abgelehnte Dateien im Einmallauf, 4 für einen blockierten Eingang und 130 bei manuellem Abbruch.

## Isolierte Abnahme

```sh
sh linux-python.sh -B -m unittest -v tests.test_intake37
sh linux-python.sh -B scripts/eingangsprobe37.py
```

Unter Windows `runtime\python.exe -B scripts\eingangsprobe37.py` verwenden. Die Prozessprobe legt einen temporären Spielstand an. Nach dem Speichern einer Nachricht wird die Bestätigung absichtlich verworfen. Ein neuer Manager und ein neuer Eingangsprozess übernehmen den Rest. Der Test prüft beide Standorte, Fehlertrennung, unveränderte Fachwerte bei Wiederholung und Konsolenausgaben ohne Startschlüssel oder Mailtext. Er prüft keine externen Dienste.
