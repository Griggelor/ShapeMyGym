# ShapeMyGym 3.21 · Aufgaben am Standort

Unter **Übersicht** zeigen die Kachel und der Zähler im Menü alle offenen Aufgaben am gewählten Standort. Die Vorschau enthält die ersten fünf offenen Einträge nach Fälligkeit. **Bis heute fällig** schließt den laufenden Berliner Kalendertag ein. Als **überfällig** gelten offene Aufgaben erst ab dem Folgetag.

## Liste verwenden

1. **Aufgaben** oder **Alle anzeigen** öffnen. Die Liste beginnt mit den offenen Aufgaben. Darauf folgen die erledigten Einträge. Innerhalb beider Gruppen bestimmen Fälligkeit und bei gleichem Termin die Aufgabennummer die Reihenfolge.
2. Unter **Ansicht** eine Gruppe wählen. **Meine offenen** zeigt die dem angemeldeten Konto zugeordneten Aufgaben. **Ohne Zuständigkeit** berücksichtigt auch deaktivierte oder ungeeignete Konten. Bei einer veralteten Zuordnung kann die Leitung die Aufgabe freigeben oder unter **Standorte** neu verteilen.
3. In der Suche einen Teil des Titels oder des zuständigen Anmeldenamens eingeben und **Suchen** wählen. Die Suche prüft alle Treffer des Filters am Standort. Groß- und Kleinschreibung sind gleichwertig. Prozent- und Unterstrichzeichen gelten als normaler Text. **Zurücksetzen** entfernt beide Einschränkungen.
4. Über **Weiter** und **Zurück** die jeweils nächsten 20 Treffer aufrufen. Ändert sich der Bestand, zeigt die Liste beim nächsten Abruf den aktuellen Stand. Entfällt die letzte Seite, wechselt die Ansicht zur letzten verfügbaren Seite.
5. Über die Verknüpfungen in Kalender, Posteingang oder Gerätebuch öffnet sich die passende Seite mit der markierten Aufgabe. Eine bestehende Gerätesperre kann weiterhin nur im Studiobetrieb aufgehoben werden.

Leitung, Service und Finanzen arbeiten am jeweils freigegebenen Standort. Mitglieder können Anfragen aufgeben. Die Aufgabenliste bleibt für Mitglieder, die Mitglieder-App und Technik gesperrt. Beim Standortwechsel und bei der Abmeldung verwirft der Manager die frühere Auswahl und die geladene Seite. Alte Antworten können laufende Filterabfragen nicht überschreiben.

## Im Team arbeiten

**Übernehmen**, **Freigeben**, **Erledigen** und **Wieder öffnen** prüfen den angezeigten Versionsstand. Bei mehreren Bearbeitungen desselben Stands gelingt nur die erste Änderung. Im Konfliktfall über das Symbol **Aktualisieren** oben rechts den aktuellen Stand prüfen. Die zweite Änderung erfolgt erst nach einer erneuten Entscheidung. Nach einer fehlenden Schreibantwort zuerst die Liste kontrollieren.

Eine Seite und ihre Trefferzahl stammen aus demselben Datenbankstand. Zwischen zwei Abrufen können andere Konten Einträge ergänzen oder umsortieren. Dabei kann sich ein Eintrag über eine Seitengrenze verschieben. Die Liste ist eine Momentaufnahme. Sie aktualisiert sich beim Seitenwechsel, beim erneuten Laden und nach eigener Bearbeitung. Nach 15 Sekunden ohne Antwort bietet der Seitenabruf **Erneut laden** an.

## Schnittstelle und Kompatibilität

| Aufruf | Verhalten |
| --- | --- |
| `state` ohne Zusatz | Bisheriger vollständiger Aufgabenbestand für berechtigte Rollen, einschließlich der Erledigten. |
| `state` mit `taskView="summary"` | Der Manager erhält in `tasks` bis zu fünf offene Aufgaben und in `taskSummary321` die exakten Werte `open`, `due`, `total`, `shown` sowie `partial`. Alle übrigen Fachbereiche bleiben unverändert. |
| `studio.task_page` | `page` beginnt bei 0. `filter` ist einer der Werte `all`, `open`, `late`, `mine`, `free`, `urgent`, `closed`. `query` umfasst höchstens 100 Zeichen. Der Server liefert `site`, `today`, `filter`, `query`, `summary`, `page`, `pageSize`, `count` und `tasks`. |
| `studio.task_page` mit `focusId` | Ohne weitere Filter und von Seite 0 aus liefert der Server die Seite der verknüpften Aufgabe am freigegebenen Standort. Eine fehlende oder standortfremde Nummer liefert dieselbe erste Seite wie der Aufruf ohne Nummer. |
| `studio.task_claim` und `studio.task_toggle` | Der Manager sendet `id` und `revision` aus der geladenen Zeile. Eine überholte Revision ergibt `DB_CONFLICT` mit HTTP 409. |

Der Server prüft `_site` und das Konto je Abruf. Die neue Listenabfrage reserviert im normalen Manager keine Schreibsperre. Der Simulator behält seine eigenen Transaktionen für die Spielwelt. Die standortübergreifende Ansicht [Standorte](leitung319.md) verwendet weiterhin ihr eigenes Leitungsboard. Die Datenbankstruktur bleibt unverändert.

## Lastmessung

`sh linux-python.sh -B scripts/aufgabenprobe321.py` oder `runtime\python.exe -B scripts\aufgabenprobe321.py` erstellt eine Wegwerfdatenbank. Sie enthält pro Standort 1.001 offene und 9.000 erledigte Aufgaben, zusammen 20.002. Der Schalter `--legacy` beschränkt den Lauf auf den vollständigen Zustand. Alle Varianten verwenden dasselbe Leitungskonto und dieselbe Datenbank. Nach einem Aufwärmlauf folgen je sieben Messungen. Die Probe vergleicht die Vorschau und die beiden ersten Seiten mit den entsprechenden Zeilen der vollständigen Antwort.

| Standort | Abruf | Zeilen | UTF-8-Byte | Median | Maximum |
| --- | --- | ---: | ---: | ---: | ---: |
| Nord | Vollständig | 10.001 | 2.909.020 | 162,00 ms | 300,55 ms |
| Nord | Vorschau | 5 | 17.134 | 10,68 ms | 11,32 ms |
| Nord | Offen, erste Seite | 20 | 5.926 | 6,63 ms | 6,89 ms |
| Nord | Erledigt, erste Seite | 20 | 5.884 | 9,78 ms | 10,12 ms |
| Sued | Vollständig | 10.001 | 2.929.598 | 160,95 ms | 191,15 ms |
| Sued | Vorschau | 5 | 16.622 | 10,27 ms | 10,55 ms |
| Sued | Offen, erste Seite | 20 | 5.967 | 6,72 ms | 7,01 ms |
| Sued | Erledigt, erste Seite | 20 | 5.972 | 9,84 ms | 10,13 ms |

Ein weiterer Durchlauf prüfte die gemeinsame Liste mit offenen und erledigten Aufgaben. Für Seite 1 lagen die Mediane bei 8,32 ms in Nord und 10,85 ms in Sued. Auf Seite 501 blieb jeweils der korrekte letzte Eintrag übrig, bei 13,19 ms und 15,50 ms. Die Suche nach `KONTROLLFALL 999` fand je elf Treffer in 18,49 ms und 19,51 ms.

Gemessen wurde auf Linux x86-64 mit der beiliegenden Python-Laufzeit 3.13.5. Erfasst sind der lokale Dienstaufruf einschließlich SQLite-Zugriff und das Erzeugen der JSON-Antwort. Die Bytezahl bezieht sich auf den Antwortinhalt ohne HTTP-Kopfzeilen. Die vollständige Antwort wurde bereits vor der Änderung separat gemessen. Sie hatte dieselbe Größe und bei damals anderer Systemlast 130,00 ms beziehungsweise 143,08 ms Median. Die Vergleichstabelle verwendet daher den gemeinsamen Lauf. Netzwerk, Darstellung im Browser, viele Mitglieder und lange Suchbegriffe sind keine Bestandteile dieser Messung. Die Werte erlauben keine Laufzeitzusage für Windows oder den späteren Echtbetrieb.

Der abschließende Paketmesslauf wiederholt die Messung mit demselben Bestand. Die Laufzeiten schwanken je nach verfügbarer Rechenzeit. Bei gleichem Seitenumfang blieben die Antwortgrößen identisch.

## Prüfungen

- `sh linux-python.sh -B -m unittest -v tests.test_aufgaben321 tests.test_leitung319` prüft unter anderem die Seitenfolge, Filter, Standorttrennung, Berliner Datumsgrenze, Kontosperren, Neustart und einen gleichzeitigen Zugriff mit drei Lesern, zwei konkurrierenden Übernahmen und einer SQLite-Sicherung. Die Sicherung durchläuft die Integritätsprüfung.
- `sh linux-python.sh -B tests/browser/run.py --operations` prüft den Weg vom Posteingang zur verknüpften Aufgabe. `--leitung` prüft die gemeinsame Bearbeitung über beide Standorte. Beide Läufe arbeiten mit separaten temporären Datenbanken.
- Eine zusätzliche Qt-Browserprobe auf Linux hat die Vorschau und den Seitenwechsel, den direkten Sprung zur zweiten Seite, Änderungen bei gleichem Stand, verspätete Antworten nach Filter- und Standortwechsel sowie nach Rechteentzug und Neuanmeldung geprüft. Ein ausbleibender Seitenabruf wurde nach 15 Sekunden wiederholbar. Geprüfte Breiten waren 320, 390, 768 und 1.440 Pixel.
- Aus einer frisch entpackten Testkopie bestanden je 62 Fachtests unter Linux mit Python 3.13.5 und 3.12.16. Der Browser bestand die fünf regulären Prüfläufe mit 69 Einzelschritten für Grundfunktionen, Leitung, Betrieb, Mitglieder und die simulierte eingebettete App. Das ist ein Linux-Browsernachweis. Ein nativer Windows- oder Android-Lauf stand hierfür aus.
