# Meine Daten · Mitglieder-App 3.11

Im Mitgliederportal mit dem Testkonto **mitglied** anmelden und die Mitglieder-App öffnen. Auf **Start → Meine Daten** zeigt die App die Anzahl deiner gespeicherten Einträge am angemeldeten Standort. Derselbe Weg steht nach der lokalen Gerätekopplung zur Verfügung. Die Offline-Vorschau erklärt, dass dafür eine Verbindung erforderlich ist.

## Eigene Daten exportieren

1. Einen oder mehrere Bereiche auswählen. Nach dem Öffnen sind alle Kästchen leer. Bereiche ohne Einträge bleiben deaktiviert.
2. Beim Trainingsbuch optional den Abschlussmonat eintragen. Das Feld bezieht sich nur auf das Training. Ohne Monatsangabe umfasst die Auswahl alle abgeschlossenen Einheiten.
3. **Export prüfen** öffnet die Zusammenfassung. **Auswahl ändern** kehrt ohne Abruf der Datensätze zurück. **JSON-Datei speichern** fordert die Daten aus dem aktuellen Bestand an. Die Datei enthält persönliche Angaben im Klartext. Einen privaten Speicherort wählen und nur mit Testdaten arbeiten.

| Bereich | Felder in `ShapeMyGym-Daten.json` | Bedeutung |
|---|---|---|
| Profil | `profile` mit `name, email, birth` | Name, E-Mail, Geburtsdatum |
| Verträge | `contracts[]` mit `title, start, end, visits` | Tarif, Vertragszeitraum und Restbesuche. Leeres Ende bedeutet unbefristet, −1 bedeutet unbegrenzte Besuche. |
| Kursbuchungen | `bookings[]` mit `title, starts` | Gespeicherte eigene Buchungen einschließlich Warteliste. Ohne Stornos, Angaben zu Anderen oder eine Zusage für einen festen Platz. |
| Trainingsbuch | `training[]` mit `started, finished, elapsed, entries` | Berliner Zeitstempel mit Versatz, aktive Sekunden und Einträge. Kraft enthält `reps, grams`, Ausdauer `seconds, meters`, beide enthalten `name, kind`. |

Die Datei enthält zusätzlich Version, Standort, Erstellungszeit und gegebenenfalls den Trainingsmonat. Der Export deckt die ausgewählten App-Bereiche ab. Er umfasst beispielsweise keine Zahlungsunterlagen, externen Partnerdaten, Postfachinhalte oder aktiven Trainingseinheiten. Er ist keine vollständige Auskunft über alle Datenbestände. Die Übersicht und der tatsächliche Export lesen zu unterschiedlichen Zeitpunkten. Inzwischen können sich die Zahlen ändern.

## Zusammengehörige Teile speichern

Jede Datei enthält höchstens 1,5 MiB (1.572.864 Byte kompaktes UTF-8). Bei größeren Auswahlen bietet die App nach jeder Datei den nächsten Teil an, auch innerhalb eines Trainingsmonats. Die Ansicht zeigt die bisher übergebenen und gesamten Einträge je Bereich. Jeden Teil einzeln speichern und auf dem Gerät unterschiedliche Dateinamen wählen, falls der Speicherdialog denselben Namen vorschlägt.

Alle Teile einer Auswahl enthalten denselben Auskunftsstand (`snapshot`), die Inhaltsübersicht (`counts`), ihre laufende Nummer (`part`) und den Hinweis auf weitere Teile (`more`). Die Erstellungszeit `at` gilt für den einzelnen Abruf. Die Reihen eines Bereichs in Reihenfolge der Teile zusammenführen. Ein ausgewähltes Profil steht in Teil 1, danach steht dort `null`. Erst wenn `more` falsch ist und Anzahl sowie Nummern stimmen, ist die Auswahl vollständig.

Der Server prüft pro Abruf die freigegebenen Felder für dasselbe Mitglied, den Standort, die Reihenfolge der Bereiche und den Trainingsmonat. Er speichert keine Kopie des Exports. Verändert sich die Auswahl etwa durch eine neue Kursbuchung, meldet der Server HTTP 409. Dann alle bisherigen Teile verwerfen und ab Teil 1 neu beginnen. Nach einem Verbindungsabbruch kann ein unveränderter Teil erneut angefragt werden.

## Löschung beantragen

**Löschung beantragen** betrifft die persönlichen Daten beim angezeigten Studio, unabhängig von der Exportauswahl. Den Hinweis lesen, das Kästchen aktivieren und **Antrag ans Studio senden** drücken. Die App eröffnet eine Anfrage im Manager. Beim Absenden bleiben Mitgliedskonto, Vertrag, Beiträge und Trainingsdaten unverändert. Es gibt keine automatische Löschung. Eine verbindliche Rechtsprüfung, Aufbewahrungskonzept und operative Löschung bleiben offen.

Das Team öffnet im Manager den Posteingang und prüft das Anliegen **Nachfrage · Löschantrag**. Die App bindet den Vorgang an das ursprüngliche Mitglied. Im Manager die Zuordnung ausdrücklich prüfen und bestätigen, eine Aufgabe anlegen und den Sachverhalt separat bearbeiten. Die Rückmeldung läuft über [Entwurf, Prüfung und Freigabe](dialog39.md). Erst das Öffnen des Gesprächs quittiert eine neue Antwort. Interne Entwürfe, Notizen und Abschlussgründe werden dem Mitglied dabei nicht angezeigt.

Unter **Meine Daten** lässt sich der jüngste Antrag aktualisieren. **Eingegangen** steht für den Eingang, **In Bearbeitung** für die zugeordnete Aufgabe, **Gespräch geschlossen** für das Ende des Austauschs mit dem Team. Ein Abschluss belegt keine Löschung. Zwischen Eingang und Abschluss ist ein zweiter Antrag gesperrt. Ältere Vorgänge bleiben im Postfach.

## Entscheidungen je Bereich

1. Im Manager unter **Studiobetrieb → Posteingang** den Antrag und das Mitglied prüfen. Service oder Leitung bestätigen die Zuordnung und legen die Aufgabe an.
2. Die Studioleitung öffnet den zugeordneten Antrag und wählt unter **Entscheidungen zum Löschantrag** den jeweiligen Bereich. Auch nach Gesprächsschluss kann sie die Prüfung fortsetzen. Dann den Filter **Alle** oder **Erledigt** verwenden.
3. Ergebnis und Begründung auswählen, bei einer Rückstellung die nächste Prüfung eintragen. Das Datum muss zwischen morgen und dem 365. Folgetag einschließlich liegen. Maßgeblich ist die Berliner Geschäftszeit.
4. Erst mit der Bestätigung und **Entscheidung freigeben** veröffentlicht die Leitung die Entscheidung im ursprünglichen Mitgliedskonto. Die übrigen Bereiche bleiben unverändert.

Unter **Meine Daten → Entscheidungen des Studios** zeigt die App je Antrag den aktuellen Stand für Profil, Verträge, Buchungen, Training, Postfach, Hinweisfotos und Finanzbelege. Ältere Anträge lassen sich in Gruppen von fünf nachladen.

| Stand | Bedeutung |
|---|---|
| Noch offen | Die Leitung hat noch keine Entscheidung erfasst. |
| Bearbeitet | Die Leitung bestätigt die manuelle Bearbeitung oder meldet, dass keine zu löschenden Daten vorliegen. |
| Zurückgestellt | Die Leitung prüft Zuordnung oder Aufbewahrung zum angegebenen Termin erneut. |
| Abgelehnt | Die Leitung begründet den weiteren Bedarf mit laufendem Vertrag oder Nachweis. |

Die Auswahl dokumentiert eine Entscheidung. Sie führt keine Löschung aus und prüft eine außerhalb der Software erfolgte Bearbeitung nicht selbstständig nach. Auch ein abgelaufener Termin löscht keine Daten. Der Posteingang kennzeichnet fällige Wiedervorlagen im jeweiligen Antrag. Ein zurückgestellter Bereich kann erneut geprüft werden. Eine abschließende Entscheidung bleibt für diesen Antrag bestehen. Der Gesprächsabschluss bleibt davon unabhängig.

## Schnittstelle und Nachweise

Die App verwendet die Mitglieder-API v1 und den angemeldeten Standort. Das gekoppelte Gerät verwendet POST unter `/v1/`. Alle drei Aufrufe erwarten `version: 1`.

| Aufruf | Nutzdaten und Ergebnis |
|---|---|
| `member.privacy` · `/v1/privacy` | Ohne Zusatzfelder wie bisher Zähler und Angaben zum jüngsten Gespräch. Mit `reviews=true` zusätzlich `reviews.items` und `reviews.next`. Den Wert von `next` für die Folgeseite als `before` senden. Keine internen Kontonamen oder Sachbearbeitungsvermerke. |
| `member.exportData` · `/v1/exportData` | `sections` mit ein bis vier unterschiedlichen Bereichsschlüsseln und `confirmed: true`, optional `month` im Format JJJJ-MM bei Training. Mit `part` 1 beginnen, danach die nächste Nummer und `snapshot` aus der Antwort mitsenden. Die Auswahl steht unter `data`. Ältere Clients ohne `part` erhalten wie bisher eine vollständige Datei oder einen Größenfehler. |
| `member.deletion` · `/v1/deletion` | `confirmed: true`, `request_id` und `previous` mit 0 oder der ID des zuletzt geschlossenen Antrags. Liefert Vorgangsnummer und Version. Bei identischer Wiederholung zusätzlich `duplicate: true`. |

Der Manager schreibt Nachricht mit `requestType=deletion`, Postfachindex, letzten Antragsverweis, Beleg und Audit in einer Transaktion. Er prüft für den Status zusätzlich die Kontobindung und den Postfachindex. Ein gleicher Betreff allein zählt nicht. Bei einer Verbindungsunterbrechung über **Speicherstand prüfen** den Beleg mit `member.receipt` abrufen. Das Audit vermerkt die Erstellung der Auswahl bzw. die Antragsnummer. Es enthält keine Dateiinhalte und bescheinigt keinen erfolgreichen Speichervorgang auf dem Endgerät.

Die Mitglieder-API bleibt auf Version 1. Der OpenAPI-Vertrag 1.5.0 beschreibt die optionale Erweiterung. Im Manager zeigt `ops.view` nur der Studioleitung zu einem zugeordneten Löschantrag die internen Bearbeitungsangaben unter `deletionReview`. Die Freigabe über `ops.deletionDecision` benötigt `id`, `task_id`, `revision`, `area`, `reason`, `confirmed=true`, `request_id` und nur bei Rückstellung `due`. Die zulässigen Werte und Datumsgrenzen liefert die Ansicht. Eine fremde Zuordnung, eine normale Nachricht mit gleichem Betreff und ein veralteter Stand bleiben gesperrt.

Jeder Schritt wird mit Studio, Mitglied, Aufgabe, Antrag, Leitungskonto, Zeitpunkt und fortlaufender Nummer im bestehenden Standortbestand gespeichert. Prüfverlauf, Auftragsquittung und Journal gehören zur selben Transaktion. Eine unveränderte Wiederholung derselben Kennung liefert die Quittung erneut. Ein unabhängiger Abgleich nach Rückspiel einer älteren Sicherung bleibt offen.

### Wiederholbare Prüfungen

- `sh linux-python.sh -B -m unittest tests.test_decisions` prüft je zwei Konten in Nord und Sued, Gesprächsschluss, parallele Wiederholung, veraltete Entscheidungen, Wiedervorlagen, Wiederanlauf, Rollen, zusätzliche Anträge, unveränderte Vertrags- und Belegdaten sowie einen abgebrochenen Journaleintrag.

- `sh linux-python.sh -B -m unittest tests.test_privacy311` lief mit 14 von 14 Testfällen erfolgreich. Getestet wurden unter anderem Nord und Sued mit gleicher E-Mail, Rollengrenzen, ein Jahreswechsel, 1.572.863, 1.572.864 und 1.572.865 UTF-8-Bytes mit 260 abgeschlossenen Einheiten, eine zusätzliche Buchung zwischen Abrufen, vier gleichzeitige Aufträge, ein erzwungener Datenbankfehler, Wiederanlauf, Freigabe und ein gekoppelter lokaler HTTP-Client einschließlich Widerruf.
- `sh linux-python.sh -B tests/browser/run.py --privacy` prüft 12 Gruppen. Unter Linux mit Qt WebEngine bestanden alle 12 bei 320, 395 und 1.400 Pixeln Breite. Die Probe erfasst den Download im Arbeitsspeicher, verwirft nach der Antragsspeicherung gezielt die erste Antwort und prüft den Wiederanlauf per Beleg.
- Die Prüfungen belegen weder ein Speichern auf physischen Android- oder iOS-Geräten noch eine Store-Freigabe.
