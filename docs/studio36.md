# Spielen oder einen Vorgang gezielt prüfen

**Empfohlener Start** · ZIP in einen neuen, beschreibbaren Ordner entpacken. Unter Windows `08_Simulator_Server.cmd`, danach `09_Manager.cmd` öffnen. Unter Linux zwei Terminals mit `sh Simulator_Server.sh` und `sh Manager.sh` verwenden. Beide Dienste geöffnet lassen. Standort Nord wählen. Bei einem Update den alten Ordner behalten und vor einer Übernahme des Spielstands die [Sicherung](sicherung.md) beachten. Nur Testdaten verwenden.

## Das erste Experiment

1. **Ereignisse → Post & Technik → Übernehmen → Jetzt übernehmen** wählen. Bei laufender Uhr zunächst pausieren. Die Einstellung gilt für den ausgewählten Standort im aktiven Spielstand.
2. Im Feld **Einzelereignis** die Nachricht „Laufband 1 ruckelt“ wählen und sofort auslösen. Über den Link **Posteingang** in die Verwaltung wechseln. Bei einem bereits offenen Tab dessen Daten aktualisieren. Die Nachricht prüfen, Kategorie Gerät und Laufband 1 auswählen und eine Aufgabe erzeugen. Das öffnet den Bearbeitungsweg. Die technische Sperre ist eine eigene Entscheidung.
3. Im Simulator zur Karte zurückkehren. Unter **Training → Geräte** das Laufband wählen und den Defekt auslösen. Jetzt ist der Platz blockiert. Im Manager unter **Studiobetrieb → Geräte** gibt es eine Meldung und eine Störungsaufgabe. Reparatur im Simulator ausführen. Die positive Meldung allein gibt das Laufband noch nicht frei.
4. Im Manager **Freigabe prüfen** öffnen, den Vermerk eintragen und bestätigen. Nach Aktualisierung steht die Station wieder zur Verfügung. Den Mailvorgang separat abschließen.
5. Am Gerät eine monatliche Prüfung mit erstem Termin anlegen. Im **Kalender** auf **Nächster Monat** wechseln. Verbindliche offene Termine und die Vorschau unterscheiden. Nach dokumentiertem Abschluss rückt die nächste Fälligkeit nach.
6. Im Simulator unter **Training → Stoßzeit** eine Gruppe einladen. Unter **Kennzahlen** im Manager die belegten Zeiträume, Spitzen und bestätigten Eintritte vergleichen. Ohne laufende Spielzeit entsteht keine zusätzliche Messdauer.

## Vier Ausgangsprofile

| Vorlage | Automatische Ankünfte und Vorfälle | Zusätzliche Quellen mit Manager 0.5.0 |
|---|---|---|
| Spielbetrieb | Basis 20 Besuche, Vorfallquote 12 %, soziale Effekte | Personenzähler, eine Mail pro Tag, Zahlungsbeispiel |
| Einzeltest | Keine neuen Zufallsbesuche oder automatischen Studiovorfälle | Manuelle Auslöser. Zähler und automatische Geräteübertragung sind zunächst aus. |
| Post & Technik | Keine automatischen Ankünfte oder zufälligen Studiovorfälle | Drei Mails pro Tag, Zustand der Geräte und Personenzähler |
| Stresstest | Basis 60 Besuche, Vorfallquote 65 %, Störungen beim Einlass mit 30 % | Personenzähler, eine Mail pro Tag, erhöhte Rückgabequote |

Die Vorlage erstellt einen Entwurf. Die Änderung wird mit **Übernehmen** verbindlich. **Exportieren** speichert nur die Einstellungen des Entwurfs als JSON. **Importieren** lädt sie zur Prüfung. Ohne Übernahme bleibt der Standort unverändert. Ein Seitenwechsel verwirft den Entwurf. Der Startwert bleibt beim Wechsel der Vorlage erhalten.

- Unter **Studiowelt** lassen sich alle 30 Szenen einzeln für die automatische Auswahl aktivieren. Vorfälle haben Voraussetzungen. Beispiele sind Personal vor Ort, soziale Effekte und Mitgehen im unbesetzten Betrieb. Eine Störung kann auch die Folge von Handlungen oder einer bereits offenen Szene sein.
- **Technik & Zahlung** steuert sechs Störungen bei automatischen Besuchen, Rückgaben, Zustellverhalten, Monatsabgleich und die Verbindungen zum Geräteverzeichnis und zum Zähler. Feste Fehler in den allgemeinen Schnittstelleneinstellungen haben Vorrang. Ein abgeschalteter Gerätekanal lässt bestehende Sperren in der Verwaltung stehen. Die Karte folgt dann nur den lokalen Zuständen. Beim erneuten Verbinden werden Meldungen und Sperren abgeglichen. Vor dem Anlegen eigener Geräte die Kennungen prüfen. Gleiche Kennung mit anderem Namen führt zum Abbruch der Aktivierung.
- **Kundenpost** bietet Kündigung, Pause, Zahlungsfrage, Gerätemeldung, Beschwerde und Probetraining. Es kommen je nach gewählter Zahl um 10, 14 und 18 Uhr Spielzeit null bis drei Mails. Es gibt keine nachträgliche Zustellung für bereits verstrichene Zeiten.
- **Einzelereignis** ist unabhängig von der automatischen Auswahl. Vorfälle oder Nachrichten sofort oder bis zu 10.080 Spielminuten später auslösen. Bis zu 32 Einzeltermine lassen sich vormerken und vor der Ausführung entfernen. In der Pause bleibt die Warteschlange stehen. Termine folgen der simulierten Zeit. Bei gleichem Zeitpunkt entscheidet die Reihenfolge der Aufträge. Der Bereich zeigt die letzten 40 Rückmeldungen. Ein voller Vorfallsstapel oder ein inzwischen unbesetzter Standort kann eine Szene blockieren. Solche Termine und Mails ohne unterstützten Empfänger werden protokolliert und müssen bei Bedarf neu eingeplant werden.

**Wichtig für reproduzierbare Tests** · Beginne mit einem frischen Spielstand, gleichem Startdatum und denselben Versionen, Regeln, Öffnungszeiten, Tarifen, Besucheranteilen, Fehlerprofilen und Eingriffen. Der Startwert allein setzt keinen Bestand zurück. Ankünfte eines begonnenen Tages lassen sich beim Übernehmen entfernen. Ohne dieses Häkchen bleiben sie eingeplant. Eine neue Tagesplanung erfolgt zum Tageswechsel. Bereits laufende Besuche, Zahlungsfolgen, offene Fälle und gezielt geplante Termine bleiben bestehen. Die Besucherzahl ist ein Planwert. Der Spielverlauf kann die Nachfrage verändern. Für isolierte Prüfungen verwende den Prüfstand oder die unten genannte Prozessprobe.

## Beispiele zum Importieren

Im Paket unter `Beispiele` liegen `Post-und-Geraete.json` für **Ereignisse → Importieren** und `Laufband.eml` für den EML-Import des Managers. Das Profil schaltet den Zähler und die Geräteübertragung ein. Es erzeugt um 10 und 14 Uhr je eine Nachricht aus den Themen Zahlung und Gerät. Die Beispielmail hat eine feste Message-ID, damit sich die Dublettenprüfung ausprobieren lässt.

## Entscheidungen im Spiel

Das [Ausbaumenü](ausbau36.md) bietet drei zusätzliche Trainingsplätze, Platzwechsel, Spiegelung einer Reihe und ein Kassenbuch. Im Testmodus sind Investitionen mit negativem Budget möglich. Die Ausgaben bleiben nach einem Wechsel in den Spielbetrieb bestehen. Modellwerte und Warteschlangen werden im Simulator berechnet. Der Manager erhält über den Zähler nur aggregierte Belegungsintervalle. Ein Kursausfall durch einen fehlenden Trainer setzt keine technische Defektmeldung für die Matten ab.

## Abnahme auf einem leeren Testbestand

`scripts/betriebsprobe36.py` startet getrennte Prozesse im temporären Verzeichnis. Die Probe kontrolliert unter anderem genau einen Nachrichteneingang, einen eigenen Geräteauftrag, eine Sperre über Neustarts, Zählintervalle, den Kalender über den Februar und unveränderte Vertrags- und Finanzstände nach der Ausgangsbuchung. Rückgabewert 0 bedeutet Erfolg.

```sh
sh linux-python.sh -B scripts/betriebsprobe36.py
sh linux-python.sh -B scripts/betriebsprobe36.py --manager "../Vorversion/ShapeMyGym"
```

Unter Windows im entpackten Ordner `runtime\python.exe -B scripts\betriebsprobe36.py` aufrufen. Die zweite Variante erwartet für die Negativprobe einen älteren getrennt startbaren Manager ohne `operations.v1`, zum Beispiel aus Paket 3.5. Für Browserprüfungen stehen `16_Betrieb_Browsertest.cmd` und `17_Events_Browsertest.cmd` bzw. `sh linux-python.sh -B tests/browser/run.py --operations` und `--events` bereit.

Die [Bedienung der Verwaltung](betrieb36.md) beschreibt Rollen, Messdaten und die einzelnen Aufrufe. Das [Betriebskonzept](konzept36.md) enthält den Weg zum Pilotbetrieb.
