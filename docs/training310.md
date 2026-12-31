# Trainingsfortschritt und eigene Vorlagen · Manager 0.9.0

Öffne in der [Mitglieder-App](app39.md) **Training**. Unter **Tagebuch** führst du eine Einheit durch. **Fortschritt** vergleicht abgeschlossene Einheiten über mehrere Tage. Im gekoppelten Fenster und in der Portalvorschau stammen die Daten vom selben Manager. Für die Probe nur erfundene Angaben verwenden.

## Von der ersten Einheit zur Vorlage

1. Starte im Tagebuch ein Training. Erfasse beispielsweise drei Sätze Seilzug, einen Satz Beinpresse und einen Abschnitt auf dem Ergometer. Schließe die Einheit ab. [Einträge und Korrekturen](training39.md)
2. Öffne unter **Dein Verlauf** eine abgeschlossene Einheit. Mit **Ältere Einheiten** kannst du auch weiter zurückblättern. Solange kein Training offen ist, bietet jede Einheit **Als Vorlage starten** an.
3. Prüfe die Vorschau und wähle **Mit Vorlage starten**. Es beginnt eine leere Einheit mit eigener Startzeit. Der frühere Verlauf und der vom Studio hinterlegte Trainingsplan bleiben erhalten.
4. Tippe auf den ersten Vorschlag oder klappe **Weitere Vorschläge** auf. Überprüfe die Werte und passe beispielsweise das Gewicht an. Erst **Satz speichern** oder **Abschnitt speichern** zählt den Eintrag. Gleiche Sätze werden einzeln angeboten. Die Reihenfolge ist frei.
5. Zum Testen die App aktualisieren oder das gleiche Konto in einem zweiten gekoppelten Fenster laden. Der Manager kennt die offenen Vorschläge. Eine Korrektur lässt den gewählten Vorschlag erledigt. Entfernst du den Eintrag, erscheint sein Vorschlag wieder.
6. Ergänze bei Bedarf eigene Übungen. Die Schaltfläche **Letzten Eintrag wiederholen** erstellt einen zusätzlichen Eintrag unabhängig von den Vorschlägen. Offene Vorschläge dürfen beim Abschluss übrig bleiben. Eine leere Einheit lässt sich nur verwerfen. Nach Abschluss oder Verwerfen endet die Zuordnung zur Vorlage.

## Den Fortschritt lesen

| Anzeige | Berechnung |
|---|---|
| 7, 28 oder 84 Tage | Einschließlich des heutigen Berliner Kalendertags bis zur aktuellen Managerzeit. Das ältere Vergleichsfenster enthält die gleiche Anzahl vollständiger Kalendertage unmittelbar davor. |
| Einheiten | Jede abgeschlossene Einheit zählt am Tag des Abschlusses einmal. Die Differenz zur Vorperiode vergleicht die Anzahl der Einheiten. Ein noch laufender Tag kann den Vergleich beeinflussen. |
| Aktivzeit und Trainingstage | Aktivzeit zwischen Start und Abschluss abzüglich Pausen. Zwei Trainings am selben Datum sind zwei Einheiten und ein Trainingstag. Manuelle Ausdauerzeiten fließen separat in die Übungswerte ein. |
| Balken | Bei sieben Tagen je ein Balken pro Tag. Bei 28 und 84 Tagen je ein Balken für sieben aufeinanderfolgende Tage ab Fensterbeginn. Orange markiert den jüngsten Abschnitt. |
| Kraft | Summe der Wiederholungen oder höchstes Zusatzgewicht dieser Übung je Trainingstag. Das Gewicht wird weder summiert noch mit der Anzahl multipliziert. |
| Ausdauer | Summe der manuell eingetragenen Dauer oder Strecke dieser Übung je Trainingstag. Bei fehlender Strecke gehen null Meter in die Summe ein. |
| Linie | Nur Tage mit bestätigten Einträgen dieser Übung erhalten einen Wert. Der Abstand auf der Zeitachse entspricht dem Abstand der Kalendertage. Die Verbindung zwischen Punkten enthält keine Messwerte. |

Wähle die Übung und die Messgröße. Die große Zahl bleibt der letzte Tageswert. Die kleine Anzeige daneben vergleicht ihn mit dem ersten erfassten Tag im Zeitraum. Tippe die Linie an oder blättere mit den Pfeilen, um den orange markierten Tageswert darunter abzulesen. Bei nur einem Trainingstag entfällt der Vergleich. Die Reihenfolge der Übungen richtet sich zuerst nach der Anzahl beteiligter Einheiten, danach nach dem letzten Trainingstag. Wenn mehr als 120 Übungen vorkommen, zeigt die Auswahl die ersten 120 an. Die Gesamtzahlen berücksichtigen weiterhin alle Einheiten.

**Beispiel aus dem Bild.** Vom 30. November bis 27. Dezember wurden elf Einheiten an elf Tagen mit insgesamt fünf Stunden und 20 Minuten Aktivzeit abgeschlossen. In den 28 Tagen davor waren es sechs Einheiten. Am Seilzug ergeben drei Sätze zu 13, 12 und 11 Wiederholungen zusammen 36. Am 1. Dezember waren es 21. Die Differenz von 15 bezieht sich nur auf diese Übung und Messgröße. Die Anzeige dient der Dokumentation und gibt keine Trainingsempfehlung.

## Schnittstelle und Prüfung

Der [App-Vertrag](Mitglieder-App.openapi.json) enthält die Eingaben und Antworten. Alle Aufrufe verwenden `version` als Ganzzahl 1 und das angemeldete Mitglied am zugeordneten Standort. Das Portal verwendet `member.` mit dem jeweiligen Vorgangsnamen. Das gekoppelte Fenster nutzt die folgenden lokalen POST-Wege.

| Weg | Ergänzung |
|---|---|
| `/v1/progress` | `days` als 7, 28 oder 84. Optional `exercise` mit dem `key` aus `exercises` der Antwort im selben Zeitraum. `daily` enthält alle Tage, `previous` die vorherigen Summen und `points` die ausgewählten Übungstage. `truncated` kennzeichnet eine begrenzte Übungsauswahl. |
| `/v1/workout` | Optional `withTemplate: true` senden, um bei einer aktiven Vorlage `active.template` mit offenen Einträgen unter `pending` zu erhalten. Ohne die Option behält die Antwort das bisherige Format. |
| `/v1/logWorkout` | Bei `step=start` optional `template_id` einer eigenen abgeschlossenen Einheit. Bei `step=add` optional `suggestion` mit der früheren `number` aus `pending`. Die Übungsart muss passen. Der neue Eintrag hat eine eigene Nummer. Die Regeln für `request_id` und `revision` gelten unverändert. |

Die Zuordnung und verwendete Vorschläge liegen nur während der aktiven Einheit im bisherigen Managerbestand. Ein fremdes Konto kann die Referenzen nicht übernehmen. Bei konkurrierenden Änderungen den aktuellen Stand erneut laden. Eine identische Wiederholung mit gleicher Vorgangskennung erhält denselben Beleg.

- Fachprüfung unter Linux mit `sh linux-python.sh -B -m unittest tests.test_training310 tests.test_workout39`. 13 neue und 17 bisherige Fälle decken beide Standorte, parallele Eingaben, Wiederanlauf, Zeitgrenzen, Zeitumstellung, Vergleich und Vorlagen ab.
- Die zwölf Browsergruppen unter `22_Workout_Browsertest.cmd` oder `sh linux-python.sh -B tests/browser/run.py --workout` enthalten auch Zeitraum, Messgröße, Vorschläge und Verwerfen. In Qt WebEngine unter Linux wurden 320, 395 und 1.400 Pixel Breite geprüft.
