# ShapeMyGym · Rundgang durch 3.12

**Am Telefon** · Das optionale Android-Paket enthält die Testdatei `mobile/ShapeMyGym_3.24.0_Offline.apk`. Sie ist für den ersten Android-Gerätetest vorgesehen. Die Installation und der Start auf einem echten Gerät stehen noch aus. Die [Android-Anleitung](host312.md) enthält den Prüfplan und die Grenzen der Demo. Alternativ öffnet [die Browser-Vorschau](../mobile/Vorschau/index.html) denselben Beispieldatensatz ohne Installation.

**Am Rechner** · In einen neuen Ordner entpacken. Die bestehenden Spielstände im bisherigen Ordner belassen. Unter Windows 11 x64 zuerst `08_Simulator_Server.cmd`, danach `09_Manager.cmd` starten. Unter Linux x64 entsprechend `sh Simulator_Server.sh` und `sh Manager.sh` in zwei Terminals öffnen. Die Fenster während der Prüfung geöffnet lassen. Für eine rein lokale Spielrunde reicht `01_Simulator.cmd`.

| Was willst du prüfen? | Schnellster Weg | Beobachtung |
|---|---|---|
| Timer auf dem Smartphone | [Intervalltraining](training312.md) mit 2 Runden, 10 s Aktivzeit und 5 s Pause | Geplant sind 25 s. Nach vollständiger Bestätigung zählen 20 s Aktivzeit. |
| Speicherung beim Manager | Verbundene App am Testmanager, Tagebuch öffnen, Timer starten, Übernahme prüfen, speichern | Ein einziger Ausdauerabschnitt, auch bei Doppelklick. |
| Engpass erkennen | [Stoßzeit und Wartezeiten](warten312.md), Stand merken und fünf Minuten vorspulen | Wer inzwischen trainiert und wer neu wartet. |
| Eine Entscheidung erproben | [Schichtstudio](simulator312.md) mit `Beispiele/Reihe-Nord.json` | Streit um die Hantelbank einzeln anders lösen und die Zielwerte vergleichen. |
| Regression erkennen | `31_Schichtreihe.cmd` oder `scripts/sammlung312.py` mit derselben Sammlung | Abweichungen je Durchlauf herausfinden, ohne den Spielstand zu verändern. |

## Welche Verbindung gehört wohin?

- Die Offline-APK und die lokale Vorschau arbeiten mit vorbereiteten Daten. Die Intervallzeit bleibt dort im aktuellen Fenster. Ein gültiger Zutrittscode, eine Kopplung oder ein nachträglicher Upload sind in dieser Demo ausgeschlossen.
- Im verbundenen Mitgliederbereich des Managers sind Buchung, Nachrichten und Tagebuch mit Testkonten prüfbar. Die gemeinsamen App-Dateien liegen auch in den regulären [Android-](android311.md) und [iOS-Projekten](ios311.md). Geräte-Builds dieser beiden Projekte stehen noch aus.
- Der Simulator erzeugt Besuche und Vorfälle. Der Partnerdienst stellt lokale Gegenstellen bereit. Der separat gestartete Manager verarbeitet seine Fachvorgänge. Die Messung im Spiel und das Schichtstudio benötigen keine spielbezogenen Regeln im Manager.
- Alle Prüfungen verwenden synthetische Daten. Es gab keine echten Türen, Partnerkonten, Bankaufträge oder Veröffentlichungen. [Prüfergebnisse und Grenzen](../STATUS.md)
