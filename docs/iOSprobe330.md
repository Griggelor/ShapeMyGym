# iOS-Bedienprobe im iPhone-Simulator

Der eigene [Workflow iOS-Bedienprobe](../.github/workflows/ios-ui.yml) führt die vier [Bedienprüfungen](../mobile/ios/UITests/ClubUITests.swift) mit Xcode aus. Er arbeitet ohne laufenden Manager, Konto, Zertifikat oder Zugriff auf eine echte Kamera. Die beiden lokalen Anmeldeformulare werden nur geöffnet und wieder geschlossen. Es wird keine Anmeldung abgeschickt.

## Lauf starten und kontrollieren

1. In GitHub unter **Actions → iOS-Bedienprobe → Run workflow** den gewünschten Stand auswählen. Der Lauf startet bei einem Push auch automatisch, wenn sich das iOS-Projekt, die Webvorschau, die Paketprüfung, das Packskript, der Testhelfer, dessen Tests oder die Workflowdatei ändern.
2. Im Protokoll die Xcode-Version, das gewählte iPhone-Modell und die iOS-Version prüfen. Der [Testhelfer](../scripts/iosprobe330.py) wählt einen verfügbaren, ausgeschalteten iPhone-Simulator ab iOS 16. Bei mehreren Geräten mit der neuesten installierten iOS-Version bevorzugt er ein großes Modell.
3. Die vier Ergebnisse und den [Paketvergleich](../scripts/ci_mobil.py) kontrollieren. Die Zusammenfassung von Xcode muss vier bestandene Tests ohne Fehler und ohne übersprungene Fälle ausweisen. Anschließend werden die App-Kennung, das ausführbare Programm und die Webdateien der tatsächlich getesteten App mit der Vorschau abgeglichen.

Der Job verwendet einen von GitHub bereitgestellten Mac und endet nach spätestens 25 Minuten. Die Bedienprobe einschließlich Build hat 20 Minuten. Der Job wartet vor dem Test auf den vollständigen Start des Simulators. Die Demo muss erst eine Webansicht und dann innerhalb von 60 Sekunden deren Offline-Kennzeichnung anzeigen. Die App überwacht den Kaltstart des WebKit-Prozesses und das Laden der lokalen Seite bis zu 45 Sekunden lang. Nach Abschluss der Navigation hat die lokale Seite höchstens zwölf Sekunden Zeit für die Startmeldung. Liegt diese bereits vor, beginnt keine weitere Frist. Die Zeitgrenzen gelten ausschließlich für die lokale Oberfläche. Xcode führt die Tests nacheinander aus. Der Job beendet den ausgewählten Simulator beim Verlassen des Testschritts. Er lädt keine App-Pakete, Bilder oder Xcode-Ergebnisdateien als Artefakte hoch.

## Erwartete Ergebnisse

| Test | Prüfkriterium |
| --- | --- |
| Demo erneut öffnen | Die Offline-Kennzeichnung erscheint beim ersten Start und nach Beenden und erneutem Öffnen. |
| Hinweis mit Beispielbild | Die Bildvorschau erscheint nach Auswahl des Beispiels. Nach dem Entfernen verschwindet sie und die Bestätigung erscheint. |
| Ungültige Ports | Bei 443, 1023 und 65536 erscheint die konkrete Warnung zum zulässigen Bereich. Es öffnet sich keine Webansicht. |
| Abbruch und Hintergrund | Port 1024 öffnet die Anmeldung, die sich über **Beenden** schließen lässt. Nach dem Hintergrundwechsel bei Port 65535 erscheint die Startseite ohne Formular und ohne Fehler. Der eingegebene Port bleibt bestehen. Die Demo lässt sich wieder öffnen. |

Die Auswahl und die Auswertung lassen sich mit `python3 -B -m unittest -v tests.test_iosprobe330` auch ohne Xcode prüfen. Als Nachweis der Bedienung gilt ein erfolgreicher Simulatorlauf des betreffenden Commits. Die [Plattformanleitung](ios311.md) beschreibt die getrennten Prüfungen auf dem iPad, am physischen Gerät und mit einem lokalen Manager über HTTPS.
