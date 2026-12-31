# ShapeMyGym 3.22.1 · Finanzlisten und Post

Die Übersicht der Studioleitung lädt den Finanzsaldo des gewählten Standorts. Belege und Zahlungen kommen hinzu, sobald die entsprechende Ansicht geöffnet wird. Der Zahlungseingang, die offenen Beiträge und die Zahl der Mahnentwürfe beziehen sich auch auf späteren Seiten auf den gesamten Standort.

## Fünf Schritte zum Ausprobieren

1. **Start_Windows.cmd** oder **sh Start_Linux.sh** öffnen. In der Demo die Studioleitung und **Studio Nord** wählen. Die Übersicht zeigt die offenen Beiträge und die Zahl der überfälligen Belege.
2. Unter **Finanzen → Belege** zwischen allen Belegen, offenen Beträgen und Klärungsfällen wechseln. Der Filter startet auf der ersten Seite. Bei mehr als 25 Treffern blättern. Ein einzelner Beleg öffnet sein eigenes Zahlungsprotokoll, auch über die Monatsprüfung, die Mitgliedsakte oder eine Mahnung.
3. Unter **Zahlungen** die Liste der Zahlungsversuche prüfen. Unter **Mahnwesen** lassen sich Wiedervorlagen und Mahnungen unabhängig voneinander durchblättern. In der Laborübung hat der ausgewählte Musterbeleg bei der Sortierung Vorrang. Der CSV-Export gilt weiterhin für das ganze Journal des gewählten Studios.
4. Unter **Studiobetrieb → Posteingang** nach dem Bearbeitungsstand filtern. Die Zahl der Treffer umfasst den gesamten Posteingang. Die Liste zeigt maximal 50 Nachrichten pro Seite. Ein inzwischen bearbeitetes Anliegen kann jetzt auf einer anderen Seite stehen. Nach einer Änderung sucht die Verwaltung die passende Seite zur Nachricht. Beim Wechsel nach **Studio Süd** gelten dessen Daten und Zugriffsrechte.
5. Als Testmitglied die Mitglieder-App öffnen. Falls ältere ungelesene Antworten außerhalb der ersten 30 Einträge liegen, zeigt die Startseite die Anzahl. Unter **Nachrichten → Ungelesene Antworten** die betroffene Unterhaltung öffnen. Die Lesebestätigung entsteht erst beim Öffnen, auch bei abgeschlossenen Vorgängen. Über **Alle Nachrichten** zurückkehren.

**Isolierte Prüfung mit langen Listen** · Im entpackten Ordner unter Windows **64_Listenprobe.cmd** starten, unter Linux **sh linux-python.sh -B tests/browser/run.py --listen**. Die Probe öffnet eine eigene Wegwerfdatenbank. Sie verwendet einen synthetischen Testbestand mit 65 Belegen in Nord und einer beantworteten Anfrage hinter 56 neueren Nachrichten. Die kleine reguläre Demo bleibt davon unberührt.

## Messung mit 2.000 Zusatzbelegen je Studio

Aufruf im Paketordner mit **sh linux-python.sh -B scripts/lastprobe322.py**. Je Standort kommen 2.000 Testbelege, 2.000 Testzahlungen und 2.000 neue Nachrichten mit jeweils 500 Zeichen zum Demobestand hinzu. Gemessen werden sieben lokale Dienstaufrufe je Variante einschließlich JSON-Erzeugung. Die Tageszeit ist im Test festgelegt. Die künstlichen Zeitreihen dienen ausschließlich der Größenmessung.

| Abruf | Nord, Byte | Median | Sued, Byte | Median |
| --- | ---: | ---: | ---: | ---: |
| Vollständiger Verwaltungsstand | 1.138.662 | 49,47 ms | 1.147.380 | 47,99 ms |
| Übersicht mit kompakter Aufgaben- und Finanzansicht | 12.138 | 6,98 ms | 11.583 | 6,96 ms |
| Verwaltung mit erster Belegseite | 21.628 | 10,03 ms | 21.149 | 10,39 ms |
| Verwaltung mit Zahlungen ab Eintrag 1.976 | 26.103 | 10,37 ms | 25.774 | 10,49 ms |
| Einzelbeleg über die Finanzschnittstelle | 1.012 | 4,93 ms | 1.017 | 5,34 ms |
| Betrieb mit erster Postseite | 35.974 | 15,06 ms | 36.025 | 14,96 ms |
| Betrieb mit Filter auf erledigte Nachrichten, hier ohne Treffer | 1.018 | 13,88 ms | 1.019 | 12,50 ms |

Die Übersicht überträgt in dieser Probe je Studio etwa 99 % weniger Daten als der Vollabruf. Das ist eine Messung des Antwortinhalts unter Linux x64 mit der Paketlaufzeit 3.13.5. Die Zahlen enthalten weder HTTP-Kopfzeilen noch Netzwerk- oder Darstellungszeiten. Der Einzelbeleg nutzt eine andere Schnittstelle. Beim Postfilter fällt trotz der kleinen Antwort weiter Aufwand für das Durchsuchen der Datensätze an. Mit vielen Mitgliedern, Dokumenten, Mandaten und langen Gesprächsverläufen stehen weitere Messungen aus.

## Vertrag zwischen Verwaltung und Backend

- Der bisherige Aufruf `state` ohne Auswahl liefert weiterhin den vollständigen Stand. Die Verwaltung übergibt zusätzlich `financeView` mit `version=1` und einer Ansicht. In der Übersicht ist das `summary`. Die Rollen Service und Technik erhalten keine Finanzlisten. Die bisherige eigene Beitragsansicht des Mitglieds bleibt getrennt.
- `finanz.page` liest ohne automatischen Beitragslauf in einer eigenen Transaktion außerhalb des Labors. `app/finanzlisten3221.py` prüft Rolle, Parameter und Standort. Die Modi heißen `summary`, `bills`, `payments`, `dunning`, `mandates`, `invoice` und `member`. Der Abruf der Mitgliedsakte ist der Leitung vorbehalten. Detail und Summen stammen jeweils aus demselben Datenbankstand. Aufrufe auf verschiedenen Seiten können zwischenzeitliche Änderungen sehen.
- Der Seitenanfang `offset` ist ein Vielfaches von 25. Wiedervorlagen verwenden zusätzlich `holdOffset`. Die Sortierung von Belegen erfolgt absteigend nach Fälligkeit und ID, bei Zahlungsversuchen absteigend nach ID. Die Auswertung offener Versuche und Mandate erfolgt unabhängig von der aktuellen Seite. Der Partneradapter berücksichtigt auch Teilkorrekturen außerhalb der angezeigten Zahlungsversuche.
- In `ops.view` schränkt `mailFilter` die Anzeige vor der Seitenauswahl ein. `mailTotal` zählt den Gesamtbestand und `mailMatches` die Treffer. `mailFocus` ermittelt die Seite einer bestimmten Nachricht. Die Monatszahlen bleiben unabhängig vom Filter.
- Die [Mitgliederschnittstelle](Mitglieder-App.openapi.json) ergänzt `unreadOnly` bei der Listenabfrage und gegebenenfalls `unreadTotal` in der ersten Postfachseite. Der Dienst prüft den standortgebundenen Postfachindex und beide Mitgliedszuordnungen. Interne Entwürfe und Fotos gelangen nicht in diese Antwort. Die Markierung eines vorhandenen Fotos ist weiterhin zulässig.
- Die Ansichten verwenden die bestehenden Tabellen und den Postfachindex in `meta`. Es gibt keine neue Datenbankmigration und keinen dauerhaften clientseitigen Datenbestand für Finanzlisten. Bei einem Wechsel von Sitzung oder Standort werden verspätete Antworten verworfen. Ein bereits abgesendeter Schreibauftrag kann trotzdem beim Server angekommen sein. Vor einer Wiederholung den Stand prüfen.

## Betrieb und Grenzen

Die Webansicht und die Quellstände für Android und iOS enthalten die neue Postansicht. Die Android-Offline-Demo bleibt eine eigenständige Übung. Die [Mobilanleitung](Mobil323.md) erläutert Aufbau und Prüfung des Pakets.

Die aktuelle Paketprüfung ist lokal. Echte Partnerverbindungen, Zahlungen und Türbefehle bleiben ausgeschlossen. Für den Rückweg den früheren Programmsatz mit seinem gesicherten Datenbestand behalten. Vor der Übernahme in eine Testzentrale die [Archivprüfung](uebernahme321.md) durchführen. Die Abnahme des [Eigenbetriebs](Architektur_Eigenbetrieb.md) bleibt offen.
