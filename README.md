<p align="center"><img src="Marke/ShapeMyGym-Petrol.svg" alt="ShapeMyGym" width="344"></p>

# ShapeMyGym 3.24.0

**Studioverwaltung, Simulation und Mitglieder-App für den Eigenbetrieb.** Wie wirkt sich eine ausstehende Zahlung auf den Zutritt aus? Wer kümmert sich um ein defektes Laufband? Mit ShapeMyGym kannst du solche Fälle aus Sicht der Mitglieder, des Teams und der Studioleitung durchspielen.

[Funktionsüberblick](docs/Funktionen.md) · [Systemaufbau](docs/Systemaufbau.md) · [Tests](docs/Tests.md) · [Projektstand](STATUS.md) · [Roadmap](ROADMAP.md)

> **Lokaler Testbetrieb mit erfundenen Daten.** Echte Mitgliederdaten, Zahlungen, Partnermeldungen, Türsteuerungen und ein öffentlicher Serverbetrieb sind für diese Ausgabe nicht freigegeben.

## Die erste Schicht starten

Für die Verwaltungsdemo aus dem Quellprojekt brauchst du Python 3.12 oder 3.13 mit SQLite und SSL sowie einen aktuellen Browser. Öffne ein Terminal im Projektordner. Unter Linux heißt der Python-Befehl häufig `python3`.

```sh
python -X utf8 -B studio.py
```

1. Wähle **Studioleitung → Studio öffnen**. Die Demo beginnt in **Studio Nord**.
2. Öffne **Standorte** und vergleiche die offenen Aufgaben beider Studios. Wähle in der Karte für **Studio Süd** die Zahl unter **Offene Aufgaben**, um zur passenden Liste zu wechseln.
3. Wechsle zurück nach Nord. Unter **Übersicht → Standort einrichten** kannst du den Anzeigenamen ändern. Die Zuordnung von Mitgliedern und Belegen bleibt erhalten.

Der Dienst läuft auf `127.0.0.1`. Falls sich der Browser nicht öffnet, verwende die vollständige Adresse aus dem Terminal auf demselben Rechner. Die Adresse enthält eine private Startkennung. Beende den Dienst mit **Strg+C**. Beim nächsten Start findest du deine Änderungen wieder.

## Den passenden Einstieg wählen

| Das möchtest du ausprobieren | Start im Quellprojekt | Anleitung |
| --- | --- | --- |
| Verwaltung mit Demokonten | `python -B studio.py` | [Erste Schritte](docs/Einstieg323.md) |
| Zwei Studios ohne Demomitglieder einrichten | `python -B studio.py --empty` | [Standorte](docs/Standorte323.md) |
| Eine Schicht mit Gästen und Störungen simulieren | `python -B studio.py --simulator` | [Trainingsrunde](docs/spielwelt35.md) |
| Die Mitglieder-App ohne Server ansehen | [Vorschau](mobile/Vorschau/index.html) lokal im Browser öffnen | [App und Plattformen](docs/Mobil323.md) |
| Den Wiederanlauf einer Testzentrale üben | `python -B scripts/betriebsprobe320.py` | [Betriebsprobe](docs/betrieb320.md) |

**Welche Daten gehören zusammen?** In der Verwaltungsdemo teilen sich Portal und Team denselben Bestand. Die leere Einrichtung und jeder Spielstand haben eigene Datenbanken. Um die Folgen eines simulierten Besuchs nachzuvollziehen, öffne **Verwaltung** direkt aus der Spielwelt. Die Offline-Vorschau arbeitet mit festen Beispieldaten.

**Portables Paket.** Das Quellprojekt enthält weder eine mitgelieferte Python-Laufzeit noch eine fertige APK. Wenn du die separate portable Ausgabe hast, entpacke sie in einen neuen Ordner und starte mit `Start_Windows.cmd` oder `sh Start_Linux.sh`. Weitere Starter stehen in [START_HIER.txt](START_HIER.txt).

## Was ist schon möglich?

- **Verwaltung und App** verbinden Verträge, Beiträge, Kurse, Trainingspläne und Mitgliederpost. Die [Praxisbeispiele](docs/Funktionen.md) zeigen, wie ein Mitglied eine Störung meldet und wie das Team antwortet.
- **Simulation und Testpartner** bilden Zutritt, Warteschlangen, Geräteausfälle und verzögerte Zahlungsantworten nach. Der [digitale Zwilling](docs/zwilling313.md) macht ausgewählte Ereignisse im Zeitverlauf sichtbar.
- **Eigenbetrieb** lässt sich mit einer [Testzentrale](docs/einrichtung318.md), getrennten Geräteprofilen, Überwachung und Rückspielproben erproben. Automatische Übernahme und parallele Schreibzugriffe mehrerer Server sind [Entwicklungsziele](docs/Architektur_Eigenbetrieb.md).

## Hinweise zur Version und zur Entwicklung

Mit 3.24.0 trägt das Projekt den Namen **ShapeMyGym**. Der kreisende Adler bleibt erhalten. Der Auftritt jedes Studios lässt sich [separat gestalten](docs/marke314.md). Die Prüfung von Marken und Domains bleibt offen.

Bewahre frühere Installationen samt Daten getrennt auf. Für geeignete Testkopien aus 3.23.0 gibt es eine [Anleitung zur Übernahme](docs/Migration323.md). Ältere Serverarchive und Spielstände benötigen die zugehörige Ausgabe.

Zum ersten Funktionstest im Quellprojekt genügt `python -B scripts/check_portable.py`. Prüfe vor der Betriebsprobe und den vollständigen Tests die [Testvoraussetzungen](docs/Tests.md) für Zertifikate und verschlüsselte Sicherungen.

Für Änderungen am Code führen [Systemaufbau](docs/Systemaufbau.md) und [Modulverzeichnis](docs/MODULVERZEICHNIS3223.json) zu den zuständigen Dateien. Weitere Hinweise stehen unter [Paketbau](docs/git.md), [Veröffentlichungsprüfung](docs/Freigabe323.md) und [Komponenten und Nutzungsbedingungen](DRITTKOMPONENTEN.md).
