# ShapeMyGym 3.15 · Ferndienst üben

Der lokale Testserver verfolgt, wer eine Meldung übernimmt und was bei ausbleibender Quittung passiert. **Die Meldung erscheint im Testverbund.** Ab 3.16 kann der [separate Testempfänger](alarm316.md) auch den Ausfall des Servers anzeigen. Seine Empfangsquittung übernimmt keinen Fall. Es gibt keinen Notruf, keine Nachricht an ein Telefon, keine Türsteuerung und keine Rechnung. Auch der Fall „Zusätzlicher Durchgang“ erfordert eine menschliche Prüfung. Ausschließlich erfundene Daten verwenden.

## Eine Schicht in Nord durchspielen

1. Im entpackten ShapeMyGym-Ordner unter Linux `sh Server.sh` oder unter Windows `35_Server.cmd` starten. Ein eigenes Kennwort für die Leitung einrichten. Das Dienstfenster während der Übung geöffnet lassen.
2. **Studio Nord** auswählen. Unter **Einstellungen → Lokale Benutzer** zwei Testkonten mit eigenen Kennwörtern anlegen, etwa `fruehdienst` für den Service und `nachtdienst` für die Technik.
3. **Ferndienst → Bereitschaft → Einrichten** öffnen. Erstkontakt `fruehdienst`, Ersatzkontakt `nachtdienst` und für den kurzen Test 10 Sekunden je Stufe speichern. Der Plan gilt ab der nächsten Meldung.
4. Über **Testmeldung** die Option **Hilfe am Eingang** wählen. Die erste Frist ohne Quittung verstreichen lassen. Die Karte nennt nun den Ersatzkontakt. Nach der zweiten Frist sieht das Team **Leitung erforderlich**. Die Meldung bleibt offen, bis jemand mit Leitungsrechten sie übernimmt.
5. Als Leitung **Übernehmen** bestätigen. Für die Übergabe **Übergeben** öffnen und `nachtdienst` auswählen. Erst wenn sich das Zielkonto anmeldet und **Übergabe annehmen** bestätigt, wechselt die Zuständigkeit. Für eine längere Anmeldepause vorher eine neue Übung mit 60 Sekunden beginnen.
6. Als zuständiges Konto **Abschließen** wählen, ein Prüfergebnis festhalten und den **Verlauf** kontrollieren. Zurück als Leitung nach **Studio Süd** wechseln. Dort bleiben Dienstplan und Meldungen von Nord unsichtbar. Für Sued eigene Testkonten einrichten.

## Wer darf was?

| Aufgabe | Berechtigung am ausgewählten Standort |
| --- | --- |
| Testmeldung erstellen, Fälle und Verlauf ansehen | Aktive Konten für Service, Technik und Leitung |
| Bereitschaft einrichten | Leitung |
| Übernehmen | Angezeigter Kontakt oder Leitung. Auf der letzten Stufe nur die Leitung |
| Übergabe anfragen, Prüfergebnis festhalten | Zuständiges Konto oder Leitung, nach bestätigter Übernahme |
| Serverstatus und Sicherung | Leitung |

Ein aktives Konto kann eine Meldung auch dann übernehmen, wenn es bei der Erstellung selbst angemeldet war. Wer eine Übergabe anbietet, kann sie nicht als nächste Schicht selbst quittieren. Bleibt auf der letzten Stufe nur die bisherige Leitung zuständig, kann sie die Verantwortung ausdrücklich wieder übernehmen. Eine ausstehende Übergabe blockiert den Abschluss. Wird das zuständige Konto gesperrt, öffnet der Dienst die Zuständigkeit erneut und prüft den Ersatzkontakt.

## Frist und Ersatz

- Vor dem ersten gespeicherten Plan zeigt ShapeMyGym einen Vorschlag aus den aktiven Konten an. Die Reihenfolge ist Service, Leitung und Technik, innerhalb einer Rolle nach Anmeldename. Die ersten beiden Einträge bilden die vorläufige Bereitschaft. Ein einzelnes Leitungskonto kann den Ablauf bereits ausprobieren. Für einen eigenen Plan braucht es zwei verschiedene aktive Konten.
- Standard sind 60 Sekunden je Annahme. Der Plan erlaubt ganze Werte von 10 bis 3.600 Sekunden. Jede Meldung behält den Ersatzkontakt und die Frist aus ihrem Plan. Die Frist für die **Übernahme** endet mit der Quittung. Es gibt keine automatische Erledigung. Eine Schichtübergabe startet eine neue Annahmefrist.
- Bei Fristablauf oder gesperrtem Kontakt wechselt eine offene Meldung zum verfügbaren Ersatz. Ist dieser bereits angesprochen oder selbst zuständig, fehlt er oder ist er inzwischen gesperrt, geht die Meldung direkt an die Leitung. Eine fehlende Besetzung wird angezeigt. Die Kontenliste sagt nichts über die tatsächliche Erreichbarkeit aus.
- Der Server prüft beide Standorte ungefähr alle fünf Sekunden, auch bei geschlossenem Browser. Die geöffnete Ferndienstansicht gleicht regelmäßig ab. Während eines Dialogs und im verborgenen Fenster pausiert die automatische Anzeige. Der Server prüft den aktuellen Stand nochmals bei der Bearbeitung. Nach einem Konflikt den Dialog schließen, **Aktualisieren** wählen und den Verlauf lesen.
- Die Dauer wird in UTC-Sekunden berechnet. Die Anzeige verwendet Berliner Ortszeit. Bei einem Serverausfall erfolgt keine Bearbeitung. Der nächste Prüflauf berücksichtigt abgelaufene Fristen seit der ursprünglichen Meldung. Sind bereits beide Stufen verstrichen, wartet die Meldung sofort auf die Leitung. Der Verlauf zeigt den Zeitpunkt der nachgeholten Prüfung.

## Prüfpfad und Grenzen

Nur das Profil `server-local` nimmt Ferndienstaufträge an. Die [Fachlogik](../app/remote315.py) prüft Konto, Rolle und Standort auf dem Server. Sie verwaltet pro Standort höchstens 64 offene Fälle. Für einen erkannten Leser- oder Kontaktfehler hält der Standortdienst Beginn und Ende unabhängig von der Zahl freier Plätze fest. Bei voller Liste stehen ausstehende aktuelle und bereits behobene Fälle getrennt über der Liste. Für eine nachträglich eingereihte Nachsicht gibt es keinen neuen Alarmversand. Die Ansicht zeigt die letzten acht Abschlüsse und je Fall die jüngsten 20 Schritte. Es gibt feste Meldungsarten und drei Prüfergebnisse. Freitexte, Fotos oder Kontaktdaten sind dafür nicht erforderlich.

Jeder Schreibauftrag erhält eine Vorgangskennung. Ein identischer Auftrag mit derselben Kennung am selben Standort liefert den aktuellen Stand zum ursprünglichen Vorgang. Ein anderes Konto oder veränderter Inhalt unter dieser Kennung erzeugt einen Konflikt. Die Versionsnummer verhindert, dass zwei gleichzeitig geöffnete Ansichten denselben Stand überschreiben. Bei unklarer Antwort zuerst den Verlauf prüfen. Öffnet man ein neues Formular, entsteht eine neue Kennung.

Dienstplan, Fälle und Vorgangsbelege stehen unter `remote.1.` in der bestehenden Tabelle `meta` der `manager.sqlite3`. Fallnummer, Bearbeitungsschritt und Verantwortung werden im selben Datenbankvorgang protokolliert. Die Anzeigelimits löschen keine Daten. Ältere abgeschlossene Testfälle und Vorgangsbelege bleiben gespeichert. Die [Serversicherung](sicherung315.md) enthält diesen Stand. Vor einem realen Einsatz bleiben unter anderem Löschfristen, Vertretung, Erreichbarkeitsprüfung, ein unabhängiger Meldeweg bei Ausfall und die fachliche Abnahme vor Ort zu klären.

## Prüfung wiederholen

Die [zwölf Fachtests](../tests/test_remote315.py) erstellen eigene temporäre Bestände. Vier gleichzeitige Aufträge mit identischer Kennung ergeben eine Meldung und drei Wiederholungsbestätigungen. Zwei konkurrierende Quittungen führen zu einer Annahme und einem Versionskonflikt. Geprüft werden auch Rücknahme vor dem Speichern, Wiederanlauf nach verstrichenen Fristen, Kontosperren, Rollen, Standortwechsel, Übergaben sowie zehn Sekunden über beide Berliner Zeitumstellungen 2026.

Unter Linux im entpackten Programmordner ausführen.

~~~sh
sh linux-python.sh -B -m unittest -v tests.test_remote315
~~~

Für die noch offene native Windows-Prüfung ist folgender Aufruf vorgesehen.

~~~text
runtime\python.exe -X utf8 -B -m unittest -v tests.test_remote315
~~~

Unter Linux bestanden alle zwölf Fachtests. Im lokalen Qt-Browser ließen sich die Bereitschaft einrichten, zwei Meldungen parallel bearbeiten, beide Eskalationsstufen beobachten und die Schicht an ein Technikkonto übergeben. Nach bestätigter Übernahme und Abschluss blieben die Fälle in Nord. In Sued war die Liste leer. Ferndienst und Serverstatus wurden bei 320, 390, 768 und 1.440 Pixeln Breite ohne horizontales Scrollen angezeigt. Diese Probe umfasst weder eine Internetverbindung zum Studio noch eine tatsächliche Rufbereitschaft.
