# ShapeMyGym 3.19 · Ein Arbeitstag mit zwei Studios

Die Leitung sieht unter **Standorte** beide Studios in einer Ansicht. Der Standort oben links bestimmt, in welchem Studio der Manager arbeitet. Die Übersicht zeigt die aktuellen Anzeigenamen beider Studios. Ein Klick auf eine Kennzahl öffnet den passenden Arbeitsbereich am gewählten Standort. Die Summen sind eine Momentaufnahme. Über die Uhrzeit oben rechts lässt sich die Übersicht aktualisieren.

## In fünf Minuten ausprobieren

1. **Start_Windows.cmd** oder **sh Start_Linux.sh** im entpackten Ordner öffnen. In der Demo **Studioleitung** wählen. Über **Standorte** die Summen mit den Einzelwerten vergleichen. In der leeren Zentrale über Starter 49 liegen zunächst keine Mitglieder vor.
2. **Aufgabe anlegen** wählen, zu Studio Süd wechseln und im Testbestand dem Konto **team2** eine Aufgabe zuweisen. Die für Studio Nord angelegten Servicekonten stehen hier nicht zur Wahl.
3. **Dringend** setzen und speichern. Die Liste zeigt dringende Fälle zuerst und sortiert innerhalb der Gruppen nach Fälligkeit. Filter für eigene, unbesetzte, überfällige und erledigte Aufgaben stehen zur Verfügung.
4. Über **Offene Aufgaben** in der Karte für Studio Süd die lokale Liste öffnen. Die gleiche Aufgabe ist dort sichtbar. Als zugewiesene Person oder Leitung den Stand ändern. Bei einer offenen Gerätesperre ist der Abschluss an die Freigabe im Studiobetrieb gebunden.
5. Zur Standortübersicht zurückkehren, **Erledigt** filtern und bei Bedarf **Bearbeiten → Offen** wählen. Bei widersprüchlichen Änderungen in zwei Fenstern zuerst den aktuellen Stand laden und die Entscheidung erneut prüfen.

Eine offene Nachricht bleibt im Posteingang bearbeitbar, selbst wenn eine dazu erstellte Aufgabe abgehakt wurde. Ein erneuter Beitrag kann die Aufgabe wieder öffnen. Die technische Sperre eines Geräts lässt sich durch den Aufgabenstatus nicht aufheben. Im Ferndienst werden Annahme, Übergabe und Abschluss weiterhin im eigenen Vorgang dokumentiert.

## Was die Zahlen bedeuten

| Anzeige | Zählweise |
| --- | --- |
| Aktive Mitglieder | Je Standort genau ein Konto je Mitglied mit mindestens einem zeitlich gültigen Vertrag, ohne aktuelle Pause und mit verbleibendem oder unbegrenztem Kontingent. Eine Erstzahlung oder der Partnernachweis kann trotzdem ausstehen. |
| Vertragsenden | Verträge mit letztem Tag zwischen heute und heute plus 29 Tage, jeweils einschließlich. Mehrere Vertragsenden können dasselbe Konto betreffen. |
| Zutritte | Freigaben mit gemeldeter Öffnung, Offenalarm oder bestätigter Nutzung. Ein Offenalarm ist zugleich eine offene technische Prüfung. Abgelehnte oder ungeklärte Freigaben ohne Öffnungsnachweis bleiben außen vor. |
| Sieben Tage | Berliner Kalendertage einschließlich des laufenden Tages, verglichen mit den sieben Tagen unmittelbar davor. Die beiden Diagramme verwenden dieselbe Skala. |
| Offene Forderungen | Summe der positiven Restbeträge pro Beleg nach Zahlung und Gutschrift, einschließlich künftiger Fälligkeiten. Ein Erstattungsguthaben verringert keine fremde Forderung. |
| Überfällig und zu prüfen | Überfällig ab dem Tag nach Fälligkeit. Prüfposten umfassen Widersprüche, Prüfvermerke und unbekannte Zahlungsstände. Ein Beleg kann in beiden Zahlen vorkommen. |
| Geräte und Post | Offene Gerätestörungen und offene Postvorgänge je Standort. Die beiden Zähler sind fachliche Vorgänge und können mit Aufgaben verknüpft sein. |
| Ohne Zuständigkeit | Offen mit leerer Zuordnung oder mit einem inzwischen deaktivierten oder ungeeigneten Konto. Die Leitung kann neu zuweisen. |

## Verhalten bei Wiederholung

Die Leitung vergibt pro Auftrag eine zufällige Kennung. Eine identische Wiederholung liefert dieselbe Aufgabennummer. Die Anwendung weist geänderte Nutzdaten zur gleichen Kennung zurück. Der Versionsvergleich berücksichtigt Titel, Status, Termin, Zuständigkeit und Gerätesperre. Bei verlorener Antwort erst die Liste prüfen, bevor eine Aufgabe erneut angelegt wird. Der Verlauf der Leitung enthält Aufgabennummer und Vorgangsart, der Titel steht nur an der Aufgabe selbst.

Ein Standortwechsel verschiebt keine Aufgabe. Für neue Zuordnungen sind aktive Leitungs-, Service- und Finanzkonten mit Aufgabenrechten am Zielstandort zulässig. Mitglieder, Technik und die App erhalten keinen Zugriff auf die gemeinsame Übersicht. Die bisherigen Rollen bleiben an ihren Fachbereichen und Standorten gebunden.

## Wiederholbare Proben

- **57_Studioprobe.cmd** oder **sh linux-python.sh -B tests/browser/run.py --leitung** öffnet eine eigene temporäre Demo. Zwölf Prüfschritte umfassen Standortwechsel, gemeinsamen Aufgabenstatus, Vorschau, Bestätigung und einen manuellen Testeingang. Nach Ende wird diese Demo verworfen.
- **sh linux-python.sh -B scripts/aufgabenprobe319.py** oder **runtime\python.exe -B scripts\aufgabenprobe319.py** erzeugt 20.002 Aufgaben in einem temporären Ordner und misst je Filter sieben Wiederholungen nach einem Aufwärmlauf.
- **sh linux-python.sh -B -m unittest discover -s tests -p "test_*319.py" -v** prüft die neuen Funktionen einschließlich Mitgliedersitzung, Beitrag und Neustart. Serverproben benötigen die mitgelieferte oder eine verfügbare lokale Zertifikatsfunktion.

### Messung am 29. Dezember 2026

| Erste Seite | Treffer | Ausgangsstand 3.19 | Optimiert |
| --- | ---: | ---: | ---: |
| Erledigt | 18.000 | 331,90 ms | 17,04 ms |
| Offen | 2.002 | 66,86 ms | 14,74 ms |
| Dringend | 333 | 61,27 ms | 13,71 ms |

Median je Filter auf demselben Linux-Rechner mit Paket-Python 3.13.5. Die zwölf zurückgegebenen Aufgabennummern, ihre Reihenfolge und die Trefferzahlen blieben gleich. Erfasst ist ausschließlich die Abfrage `leitung.board` mit lokaler SQLite-Datenbank. Der vorherige Abruf des gesamten Managerzustands, Netzwerk und Browserdarstellung kommen hinzu. Diese Messung erlaubt keine Zusage für Windows oder einen echten Mehrplatzbetrieb.
