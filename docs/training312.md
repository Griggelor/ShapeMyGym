# Intervalltraining in der Mitglieder-App · 3.12

**Schnelltest ohne Anmeldung.** Öffne [die lokale Vorschau](../mobile/Vorschau/index.html) oder die Android-Offline-Demo. Tippe auf **Intervalltraining** oder auf **Training → Intervalle**. Die Uhr und die Auswertung funktionieren auch ohne Studioverbindung. Der Übungsverlauf der Demo enthält weiterhin ausschließlich Beispieldaten.

Die Aufnahmen zeigen die lokale Vorschau im Desktop-Browser bei 395 Pixeln Fensterbreite. Eine kontrollierte Uhr im Test steuert die Aufnahmen. Das Beispiel dient der Bedienprobe mit erfundenen Daten.

## Eine Runde testen

1. Wähle **Laufband**, zwei Runden, 10 Sekunden Aktivzeit und 5 Sekunden Pause. Die geplante Gesamtzeit beträgt 25 Sekunden. Es gibt keine Pause nach der letzten Runde.
2. Tippe **Timer starten**. Die Uhr zeigt die Restzeit, der Balken unter **Deine Runden** die bereits verstrichene Zeit. **Anhalten** unterbricht, **Fortsetzen** startet wieder. Wechsle zur Startseite und tippe **Timer fortsetzen**. Die Uhr wartet auf deine Freigabe.
3. Lass die erste Runde auslaufen. Prüfe die gemessene Zeit und wähle **Runde bestätigen**. Du kannst sie auch neu starten oder auslassen. Nur bestätigte Runden zählen.
4. Die Erholung beginnt nach der Bestätigung. Warte fünf Sekunden oder wähle **Pause beenden**. Die nächste Runde startet erst auf deinen Tipp.
5. Beende die zweite Runde nach gut zwei Sekunden und vor der dritten vollen Sekunde. Nach der Bestätigung zeigt die Auswertung **00:12**. Jede bestätigte Runde zählt mit vollen Sekunden, Erholung und angehaltene Zeit entfallen. **Neu planen** löscht die lokale Auswertung nach Rückfrage.

Zur Wahl stehen Ergometer, Laufband und Rudergerät mit einer bis acht Runden, vorgegebenen Aktivzeiten von 10 bis 180 Sekunden und Pausen von 0 bis 90 Sekunden. Die Uhr nutzt die monotone Zeit des Fensters. Die Anzeige im Vordergrund aktualisiert sich etwa alle 100 Millisekunden. Der Zeitraffer des Simulators hat darauf keinen Einfluss.

**Grenze der Sitzung.** Beim Wechsel aus der Timeransicht, beim Verbergen der Seite oder bei gemeldeter App-Pause hält der Timer an. Solange dasselbe Fenster lebt, kannst du in der App zurückkehren. Neuladen, Prozessende, Abmeldung und erneute Anmeldung löschen die lokalen Werte. Es gibt keinen Hintergrunddienst, keine automatische Fortsetzung, keine Sensormessung und keinen späteren Versand aus der Offline-Demo.

## Mit dem Testmanager arbeiten

Nutze für diesen Ablauf die [verbundene Mitglieder-App](app39.md) am lokalen Testmanager mit einem synthetischen Testkonto. Die Offline-APK bleibt eigenständig.

1. Wähle **Training im Tagebuch starten** oder setze eine vorhandene Einheit fort. Dieser ausdrückliche Schritt öffnet die Einheit beim Manager. Ohne laufende Einheit bleibt ein neu gestarteter Timer lokal.
2. Starte den Timer und bestätige Runden. Sieh im Tagebuch nach, dass bislang kein Ausdauerabschnitt angelegt wurde. Auch ein alleiniger Wechsel zur Auswertung löst keine Speicherung aus.
3. Wähle **Übernahme prüfen** und kontrolliere das Gerät, die Aktivsekunden und die Zielzeit des offenen Trainings. **Zurück** ändert das Tagebuch nicht. Erst **Im Tagebuch speichern** legt einen einzigen Ausdauerabschnitt an.
4. Öffne **Tagebuch**. Du kannst den Abschnitt korrigieren, eine weitere Übung ergänzen oder die Einheit abschließen. Erst der Abschluss zählt für den [Fortschritt](training310.md). Das Verwerfen des lokalen Ergebnisses löscht keinen gespeicherten Abschnitt.

Die Gesamtzeit der Tagebucheinheit folgt der Studiozeit abzüglich der im **Tagebuch** gesetzten Pausen. Die Dauer des Ausdauerabschnitts entspricht dagegen der Summe der bestätigten Timersekunden. Beide Werte können sich unterscheiden, besonders bei Zeitraffer.

### Schnittstellen und Fehlerfälle

- `web/interval.js` verwaltet Auswahl, Laufzeit und Ergebnis ausschließlich im Speicher. `web/member.js` bindet die Navigation und die Meldungen zum Lebenszyklus an. `web/workout.js` stellt die Tagebuchaktionen bereit. `app/mobile.py` liefert die beiden neuen statischen Dateien auch im gekoppelten Fenster aus.
- Die verbundene Ansicht nutzt die bestehende Mitglieder-API v1. Vor dem Bestätigungsdialog liest sie `member.workout` erneut. Die Zieleinheit muss dieselbe Kennung wie beim Timerstart haben, laufen und weniger als 60 Einträge enthalten. Nach einem Wechsel der Einheit bleibt die Auswertung lokal. Bei pausiertem Training zuerst im Tagebuch fortsetzen.
- Der Auftrag `member.logWorkout` mit `step=add` enthält Kennung und Revision, `kind=cardio`, Gerätenamen, volle Aktivsekunden, `meters=0` und eine eigene `request_id`. Einzelrunden und Pausen bleiben im Fenster. Berechtigungen, Standort, Revision und Duplikate prüft der Manager wie bei manuellen Einträgen.
- Bei unklarer Antwort den Beleg über die **offene Bestätigung** prüfen. Eine dort angebotene Wiederholung verwendet dieselbe Vorgangskennung. **Beleg prüfen** in der Auswertung ruft nur `member.receipt` ab. Wer ohne Wiederholung zum Stand zurückkehrt, sollte zuerst das Tagebuch kontrollieren. Für den unklaren Vorgang bietet der Timer keinen zweiten eigenständigen Auftrag an.

## Prüfprotokoll der App

Die Browserläufe verwenden temporäre Demodatenbanken. Die Anweisungen unten starten im Paketverzeichnis unter Linux jeweils einen eigenen Testlauf.

```sh
sh linux-python.sh -B scripts/mobile_assets311.py --check
sh linux-python.sh -B tests/browser/run.py --pilot
sh linux-python.sh -B tests/browser/run.py --workout
sh linux-python.sh -B tests/browser/run.py --device
sh linux-python.sh -B tests/browser/run.py --member
sh linux-python.sh -B tests/browser/run.py --privacy
sh linux-python.sh -B tests/browser/run.py --recovery
sh linux-python.sh -B -m unittest tests.test_signin311 tests.test_android311 tests.test_ios311 tests.test_workout39 tests.test_training310
```

| Prüfung | Ergebnis in der Entwicklungsumgebung |
|---|---|
| Vorschau, Android- und iOS-Ressourcen | Je 18 Dateien stimmen mit dem Generator überein. |
| Pilot im Qt WebEngine Browser | Je 28/28 Gruppen bei 320, 395 und 1400 Pixeln. Der Offline-Teil sperrt `fetch`, `sessionStorage` und `localStorage` für die App. Geprüft wurden unter anderem Restzeit, Wechsel in den Hintergrund, Wiedereinstieg, eine Teilrunde, Auslassen, die Auswertung und die Lage der Uhr. Die Gerätebrücken der Folgeteile sind nachgebildet. |
| Tagebuch am lokalen Manager | Je 12/12 Gruppen bei denselben drei Breiten. Zusätzlich geprüft wurden Abbruch vor dem Speichern, Pause, Fortsetzen, Doppelklick, verworfenes Training und neue Zieleinheit. |
| Gerätezugang, Mitgliederansicht, Datenschutz und Wiederanlauf | Je 12/12 Gruppen bei 395 Pixeln. |
| Fünf oben genannte Python-Testmodule | 56 Tests erfolgreich. |

Die Browsergruppen enthalten mehrere Einzelprüfungen. Diese Ergebnisse gelten für die Weboberfläche und die getesteten Schnittstellen. Tests auf einem physischen Android-Gerät und iPhone bleiben separat erforderlich. Dort insbesondere die Uhr bei Display-Sperre, App-Wechsel, Drehung und Prozessende kontrollieren.
