# ShapeMyGym 3.19 · Mitglieder und Verträge

Service und Studioleitung können Stammdaten korrigieren, eine Pause aufheben und eine Kündigung bis einschließlich des letzten Vertragstags zurücknehmen. Alle Angaben gelten für den lokalen Testbestand am gewählten Standort. Die Termine folgen den hinterlegten Testregeln und dem Berliner Geschäftstag.

## Im Manager ausprobieren

1. **Mitglieder** öffnen und oben den Standort prüfen. **Fristen & Pausen** zeigt bei anstehenden Terminen Vertragsstarts, letzte Vertragstage und Pausengrenzen bis einschließlich heute plus 30 Tage. Der Name öffnet die Akte, die Vertragsnummer die Details.
2. In der Akte **Bearbeiten** wählen. Eine Testadresse ändern, **Vorschau prüfen** öffnen und die bisherigen und neuen Werte vergleichen. **Zurück zur Eingabe** erhält die Eingaben. Erst nach Bestätigung mit **Stammdaten speichern** übernimmt das Studio die Änderungen.
3. Unter **Verträge & Tarife → Details** ein Abo wählen. Mit **Pause eintragen** den ersten und letzten Pausentag festlegen. Die Vorschau zeigt die Auswirkung auf das heutige Zutrittsrecht und auf die Beiträge der nächsten zwölf Monate. Mit **Vertragsänderung speichern** entsteht ein Eintrag im Verlauf.
4. Eine geplante Pause lässt sich über **Pause aufheben** entfernen. Bei einer laufenden Pause ist das Abo ab dem heutigen Tag wieder nutzbar, soweit die übrigen Zutrittsbedingungen erfüllt sind.
5. Bei **Kündigen** das Enddatum leer lassen, um den frühesten Testtermin anzuzeigen. Der letzte Tag gehört zur Laufzeit. Bis einschließlich dieses Tages kann das Team über **Kündigung zurücknehmen** das bisherige Abo fortführen. Liegen gleichzeitig eine Pause und eine Kündigung vor, führt **Vertrag korrigieren** zur Auswahl.

## Was wird geprüft?

| Fall | Wirkung |
| --- | --- |
| Familienadresse | Mehrere Personen dürfen dieselbe Adresse verwenden. Identische Kombinationen aus Name, E-Mail und Geburtstag werden am selben Standort bei Eingabe, Bearbeitung und CSV-Import erkannt. |
| Geburtstag oder Vertretung | Laufende und geplante Verträge müssen zum Alter bei ihrem Beginn passen. Der U18-Tarif erfordert die gesetzliche Vertretung. Die offene Aufgabe zur Volljährigkeit zieht bei einer eindeutigen Zuordnung zum neuen Fälligkeitstag um. Fehlt sie, wird sie angelegt. Bei mehreren oder abweichenden offenen Terminen muss das Team zuerst die Aufgaben prüfen. |
| Änderung der Akte | Bestehende Dokumente, Vertragspartner, Zahlende und Anmeldedaten bleiben unverändert. Im Geschäftsverlauf stehen die Mitgliedsnummer und die geänderten Feldnamen. |
| Pause | Pro Abo kann eine Pause laufen oder geplant sein. Sie darf weder vor Vertragsbeginn starten noch nach dem letzten Vertragstag enden. Früher liegende Pausentage bleiben bei einer Verkürzung erhalten. |
| Anschlussvertrag | Eine Rücknahme scheitert, wenn bereits ein anderes Abo in den Zeitraum fällt. Eine abgelaufene Mitgliedschaft, ein Widerruf und eine verbrauchte Karte lassen sich darüber nicht reaktivieren. |
| Zwei geöffnete Ansichten | Ändern sich zwischenzeitlich die Akte, der Vertrag, relevante Belege oder der Berliner Geschäftstag, die Ansicht aktualisieren und die Vorschau wiederholen. |

## Beispiel für das Beitragskonto

Ein Monatsabo beginnt am 31. Januar 2024. Eine Pause vom 29. Februar bis zum 30. März nimmt den Stichtag 29. Februar aus der Planung. Der 31. März bleibt enthalten. Werden nacheinander weitere Pausen erfasst, behält der Beitragslauf die inzwischen abgelaufenen Pausenzeiträume ab dieser Version. Bereits vor dem Update überschriebene Zeiträume lassen sich aus den Vertragsfeldern allein nicht zuverlässig rekonstruieren.

Die Studioleitung sieht die geänderten, noch ungebuchten Folgetermine und Hinweise auf zu prüfende Belege. Service sieht die tariflichen Stichtage ohne Belegliste. Für vorhandene Rechnungen gilt die separate Klärung unter **Finanzen**. Prüfgründe bleiben beim Aufheben der Pause erhalten. Es gibt keine automatische Erstattung oder anteilige Neuberechnung. Die Vorschau erteilt keine Türfreigabe. Die üblichen Zahlungs-, Zeitfenster- und Kartenprüfungen gelten weiterhin.

## Technische Prüfung

Die Manageroberfläche verwendet `vertrag.preview` und `vertrag.apply`. Die Vorschau schreibt keine Geschäftsdaten. Die Bestätigung ist an Konto, Standort, Eingaben, Datensatzstand und Geschäftstag gebunden. Ein Neustart erfordert bei unbestätigten Vorgängen eine neue Vorschau. Die Quittung für eine bereits bestätigte Änderung bleibt im vorhandenen Datenbestand erhalten. Derselbe Auftrag löst bei einer Wiederholung keine zweite Buchung aus. Ein geänderter Auftrag mit derselben Referenz wird zurückgewiesen.

Für Stammkorrekturen über `studio.member` mit einer Mitgliedsnummer gilt ebenfalls die bestätigte Vorschau. Die Neuanlage bleibt unverändert erreichbar. Bei Abschluss und Tarifwechsel prüft der Dienst ab 3.19 die vollständige Anfrage. Für eine bereits belegte Abschlussreferenz älterer Bestände ohne gespeicherten Prüfwert ist der vorhandene Vertrag zu kontrollieren. Die frühere Bestätigung wird in diesem Fall nicht automatisch wiederholt.

Für den Mitgliederbereich und die bisherigen Testfälle bleibt `studio.change` mit den gemeinsamen Regeln für Pause, Kündigung und Widerruf bestehen. Über diesen älteren Aufruf lassen sich keine Pausen aufheben oder Kündigungen zurücknehmen. Kündigung und Widerruf erfordern eine ausdrückliche Bestätigung.

Die [Fachtests](../tests/test_vertrag319.py) verwenden Wegwerfdatenbanken für Nord und Sued und enthalten Monatsende, Schaltjahr, Tageswechsel, veraltete Vorschauen, Rollenwechsel, konkurrierende Wiederholungen, Rücknahme und Fehler mitten in der Buchung. Im entpackten Projekt unter Linux ausführen.

```sh
sh linux-python.sh -B -m unittest -v tests.test_vertrag319
```
