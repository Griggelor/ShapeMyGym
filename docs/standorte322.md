# ShapeMyGym 3.22 · Standorteinstellungen und Zusammenarbeit

Die [Ersteinrichtung](Standorte323.md) vergibt zwei Anzeigenamen. Die Studioleitung sieht im Standortprofil die gespeicherten Werte, den Standard und frühere Fassungen. Die Mitglieder-App hat keinen Zugang zu dieser Ansicht. Alle Beispiele sind für den lokalen Testbetrieb mit erfundenen Daten gedacht.

## Ein Profil ändern und zurücknehmen

1. **Start_Windows.cmd** oder unter Linux **sh Start_Linux.sh** öffnen. In der Demo als Studioleitung anmelden, oben **Studio Nord** wählen und auf der Übersicht **Standort einrichten** öffnen.
2. **Werte, Speicher und Verlauf** aufklappen. Standort, Version, Betriebsart, Suchfenster und Antwortfrist prüfen. Im gekoppelten Labor kann die Spielwelt ihre Einstellungen abgleichen.
3. Das Suchfenster beispielsweise von 45 auf 60 Sekunden ändern. Über den Schaltflächen zeigt die Vorschau, was sich im Studio Nord ändert. Erst **Standort speichern** legt die Version an.
4. Zum Vergleich zu **Studio Süd** wechseln und das lokale Profil prüfen. Soll dort ebenfalls ein Wert geändert werden, den Vorgang für Studio Süd gesondert ausführen.
5. Zurück im Studio Nord im Verlauf die gewünschte Fassung über **Als Entwurf laden** übernehmen. Der Entwurf ersetzt auch noch ungespeicherte Eingaben im Formular. Prüfen und **Standort speichern** wählen. Aus der Rückkehr zur Version 0 wird nach der ersten Änderung die Version 2. Die dazwischenliegende Fassung bleibt erhalten.
6. Bei einem Konflikt die Einstellungen erneut öffnen und die eigene Änderung anhand des aktuellen Wertes neu entscheiden. Kein automatischer zweiter Schreibversuch. Im Labor zuerst offene Vorfälle klären.

## Bedeutung der Angaben

| Feld | Vorgabe | Grenze | Wirkung |
| --- | --- | --- | --- |
| Anzeigename | Studio Nord oder Studio Süd | 1 bis 40 Zeichen | Name auf der Übersicht. Die feste Zuordnung der Daten bleibt erhalten. |
| Betriebsart | Besetzter Empfang | Besetzt oder Ferndienst | Hinweise auf der Übersicht und Verhalten der gekoppelten Spielwelt |
| Suchfenster | 45 Sekunden | 1 bis 300 Sekunden | Prüfung neuer Zutrittsmeldungen im Testverbund |
| Antwortfrist | 2 Tage | 1 bis 30 Tage | Vorgabe für neue Namensauskünfte |

**Standard** kennzeichnet das Ausgangsprofil. **Altbestand** bedeutet, dass nur der letzte bekannte Stand aus der alten Version vorliegt. Beim ersten Speichern übernimmt ShapeMyGym diesen als Ausgangspunkt ohne erfundenes Änderungsdatum. **Standort** bezeichnet die gespeicherte Fassung. Der Verlauf zeigt acht frühere Versionen je Seite. Die Anzeigen für Verträge und Altbelege ändern sich durch die Profilpflege nicht.

**Speicher** zeigt die Belegung für den gewählten Standort. Die [Aufschlüsselung](module3223.md) umfasst unter anderem Verträge, Kurse, Buchungen und Hinweisfotos. Die Bytezahl der Profile umfasst die gespeicherten JSON-Werte der Historie einschließlich ihrer aktuellen Kopie, ohne Indexseiten und Quittungen. Die Datenbankgröße ist die logische Größe beider Standorte zusammen. Freie Seiten innerhalb der Datenbank stehen SQLite zur Wiederverwendung zur Verfügung. Freier Platz auf dem Laufwerk, Journaldateien, Archive und Prozessspeicher werden hier nicht gemessen.

## Schnittstellen und Speicherorte

| Bereich | Verantwortung und Schnittstelle |
| --- | --- |
| Verwaltung | Das eigenständige Formular in `web/settings322.js` ruft den Katalog erst beim Aufklappen ab. Der Inhalt bleibt im Formular. Bei einem Standortwechsel oder einer neu aufgebauten Ansicht verwirft die Oberfläche verspätete Ergebnisse. |
| Backend | `app/settings322.py` beschreibt Typ, Vorgabe und Grenzen. `app/facility.py` verlangt die Rolle admin und den Standortkontext. `studio.profileCatalog` liefert Version 1 und optional eine Seite vor der Marke `before`. `studio.profileSet` prüft Bestätigung, Revision und Vorgangskennung in der Schreibtransaktion. |
| Datenspeicher | Das aktive Profil steht unter `facility.1.<Standort>`, die Quittung unter `facility.receipt.1.<Standort>.<Auftrag>`. `settings322.facility.<Standort>.<Revision>` ergänzt den Verlauf in der vorhandenen Tabelle meta. Profil, Verlauf, Quittung und Journal werden gemeinsam bestätigt oder zurückgerollt. Kein Schemawechsel. |
| Labor | Die Anbindung von Spieluhr, Spielwelt und Ereigniseingang läuft im Server über `app/lab_bridge322.py`. Ein Verwaltungsstart ohne Labor lädt den Adapter und die Spielwelt nicht. Bestehende Testpartneradapter und Präsentationsdateien im Komplettpaket werden weiterhin gemeinsam ausgeliefert. |
| Mitglieder | Die Kursbuchung verwendet weiter `member.home` und `member.booking` der Version 1. Bei geänderter Platzvergabe muss das Mitglied den Termin neu laden und die Warteliste ausdrücklich wählen. |

Bei **Übernahme** und Rückspiel werden Standort, Profilfelder und die Reihenfolge der vorhandenen Versionen geprüft. Der Fachvergleich weist Änderungen an Profil und Verlauf getrennt je Standort aus. Alte Ausgaben können diese Historie nicht fortschreiben. Für den Rückweg den früheren Programmsatz und seinen eigenen gesicherten Datenstand getrennt aufbewahren. Keinen 3.22-Bestand abwechselnd mit alten und neuen Programmen beschreiben.

## Zusätzliche Korrekturen

- Die neue Verwaltung prüft beim Abschluss eines Postvorgangs die zwischenzeitliche Bearbeitung eines Entwurfs und die Freigabe. Ein älterer Client ohne Versionsmarke behält die bisherigen Prüfungen. Die Mitgliederansicht zeigt keine Anzahl interner Mahnentwürfe.
- Für die Vertragsübersicht werden bezahlte Erstbelege und für die Kursübersicht die Buchungen jeweils gemeinsam abgefragt. Die Übersicht der Studioleitung ermittelt unklare Zahlungsversuche gemeinsam für die betroffenen Belege.

## Nachvollziehbare Prüfungen

- Unter Linux im Paketordner `sh linux-python.sh -B -m unittest discover -s tests -p "test_*322.py" -v` ausführen. Die Tests legen eigene temporäre Bestände an. Der Speichermangeltest begrenzt die Seitenzahl einer Wegwerfdatenbank und erzwingt beim Quittungsschritt den SQLite-Fehler für fehlenden Platz.
- **57_Studioprobe.cmd** oder `sh linux-python.sh -B tests/browser/run.py --leitung` führt 15 Schritte in einer eigenen Demo aus. Dazu gehören die Profilvorschau und die Rückkehr als neue Version.
- `sh linux-python.sh -B scripts/lastprobe322.py` erzeugt pro Standort 2.000 zusätzliche synthetische Belege mit Zahlung und 2.000 Nachrichten mit je 500 Zeichen. Die künstlichen Zeitreihen dienen nur der Mengenmessung. Pro Aufruf werden sieben lokale Dienstanfragen mit JSON-Erzeugung gemessen. Keine Netzwerk- oder Darstellungszeit.

| Aufruf | Studio Nord, Byte und Median | Studio Süd, Byte und Median |
| --- | --- | --- |
| Kompletter Verwaltungsstand | 1.138.662 B · 48,55 ms | 1.147.380 B · 49,71 ms |
| Post und Betrieb mit 50 Nachrichten | 35.974 B · 14,80 ms | 36.025 B · 14,65 ms |
| Standortkatalog ohne Änderungen | 1.080 B · 0,94 ms | 1.083 B · 1,09 ms |

Die Messwerte beschreiben den damaligen Stand 3.22 mit der Linux-Paketlaufzeit 3.13.5. Die drei Aufrufe liefern unterschiedliche Inhalte. Die [Finanzlisten](listen3221.md) unterstützen eine Seitenansicht. Der Posteingang lädt für die Anzeige 50 Nachrichten und durchsucht für die Reihenfolge noch den Gesamtbestand.

## Grenze des Parallelbetriebs

In Nord und Sued fordern zwei getrennte Backend-Prozesse auf demselben Rechner den letzten Kursplatz an. Die Anmeldungen sind unabhängig. Nach dem Konflikt prüft die Probe Warteliste, erneute Zustellung nach einem Neustart, Nachrücken, Standortrechte und einen getrennten Spielstand. Die Prüfung deckt den lokalen SQLite-Bestand ab. Sie belegt keine Übernahme von Sitzungen, keine Replikation und keinen Wechsel bei Ausfall eines ganzen Rechners.

Für den [Eigenbetrieb](Architektur_Eigenbetrieb.md) bleiben die weitere Pflege des [Modulverzeichnisses](module3223.md), die übrigen Einstellungen, Gerätespeicher und betriebliche Messwerte, die Wiederanlaufprobe auf zwei physischen Rechnern und eine mehrtägige Ausfallprüfung offen.
