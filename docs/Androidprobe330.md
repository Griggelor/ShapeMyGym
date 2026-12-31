# Android-Bedienprobe im Emulator

Der [Workflow Android-Bedienprobe](../.github/workflows/android-ui.yml) baut den Android-Piloten mit dem Gerätetest und führt ihn auf einem temporären Android-Gerät aus. Beide APKs sind Debug-Bauten für diesen Job. Die [eigenständige Offline-APK](host312.md) hat eine andere Paketkennung und bleibt außerhalb dieser Prüfung.

## Lauf starten und Ergebnis lesen

1. In GitHub unter **Actions → Android-Bedienprobe → Run workflow** den gewünschten Stand auswählen. Bei einem Push mit Änderungen am App-Quellordner, an dessen Buildskript, am Testhelfer oder an der Workflowdatei startet die Probe automatisch.
2. Im Job **Offline-Demo, Moduswechsel und Trainingspause** zuerst die Paketprüfung kontrollieren. Die App muss alle 18 Dateien der gemeinsamen Vorschau unverändert enthalten. Beide Testpakete müssen die Signaturprüfung bestehen.
3. Im letzten Schritt auf **ShapeMyGym Android-Pilot OK · Emulator beendet** und den grünen Jobstatus achten. Nur ein erfolgreicher Lauf des betreffenden Commits belegt die Ausführung. Ein erfolgreicher Bau allein sagt nichts über die Bedienung aus.

Der [Testhelfer](../scripts/androidprobe330.py) wertet den Status der Instrumentierung und den Android-Ergebniscode gemeinsam aus. Erwartet werden einmal `smgStatus=ok` und einmal `INSTRUMENTATION_CODE: -1`. Ein fehlender oder widersprüchlicher Status, ein Abbruch oder eine Zeitüberschreitung lässt den Lauf scheitern.

## Prüfablauf

Die [Instrumentierung](../mobile/android/app/src/androidTest/java/de/shapemygym/club/PilotInstrumentation.java) bedient die native Auswahl und die im Pilotprojekt enthaltene WebView. Sie öffnet keine echte Kamera und sendet weder eine Anmeldung noch eine Kopplungsanfrage.

| Schritt | Erwartung |
| --- | --- |
| Start und Portwahl | Der Sichtschutz ist aktiv. Port 65536 erzeugt einen Eingabefehler. |
| Offline-Demo | Die Startseite erscheint mit den lokalen Beispieldaten. Netzwerk-, Datei- und Inhaltszugriffe der WebView sind gesperrt. |
| Hinweis und Ausweis | Ein künstliches Bild lässt sich anzeigen und entfernen. Die Fotoverarbeitung verwirft die Test-Dateiadresse. Der Ausweis enthält keinen verwendbaren Zutrittscode. Zurück führt zur Startseite. |
| Training starten | Die WebView ist sichtbar. Startseite und Trainingsbuch haben das Laden beendet. Nach „Timer starten“ zeigt die Uhr „Aktiv“, zählt rückwärts und gibt die Schaltfläche für das Rundenende frei. |
| Training unterbrechen | Ein laufender Timer bleibt im ersten Fenster. Eine zweite Android-Activity überdeckt es mit dem nativen Auswahlmenü. Die erste WebView wird unsichtbar. |
| Zum Training zurückkehren | Nach dem Schließen des zweiten Fensters ist dieselbe WebView wieder sichtbar. Der Timer zeigt „Angehalten“ und behält seinen Wert mindestens 1,2 Sekunden. Er läuft erst nach „Fortsetzen“ weiter. |
| Profil wechseln und abbrechen | In der lokalen Auswahl für Port 1024 wird nur ein Test-Gerätename eingetragen. Nach dem Abbruch öffnet Port 65535 ein frisches Formular ohne alte Eingaben. |
| Demo erneut starten | Die lokale Anmeldung ist verschwunden. Das Training zeigt einen neuen, ungestarteten Timer. |

Die zweite Activity löst den tatsächlichen Android-Wechsel zwischen Pause und Wiederaufnahme aus. Beide Fenster gehören zur selben App. Ein vollständiger Prozessabbruch, eine Anmeldung mit Gerätebindung, echte Kamera-Hardware, verschiedene Herstelleroberflächen und der Wechsel zu einer fremden App bleiben eigene [Geräteprüfungen](android311.md).

Der Test weckt die Emulatoranzeige vor dem Start und hält sie für die erste Activity eingeschaltet. Er wartet auf den Fensterfokus und die freigegebenen Bedienelemente. Ein unsichtbares Dokument hält den Timer automatisch an. Die Instrumentierung verwendet die unveränderte Uhr der App. Der Fehlerabschnitt unterscheidet den Wechsel zur Trainingsseite, das Laden des Trainingsbuchs, den Start und das Abzählen vor und nach der Pause. Zusätzlich zeigt der Testhelfer an, ob ein Fenster, ein Zustand der Oberfläche oder die Antwort der WebView ausblieb.

## Umgebung und Grenzen

Der Job verwendet einen von GitHub bereitgestellten Linux-Runner, Java 17, Gradle 8.13 mit Prüfsummenvergleich und das Android-SDK. Das Systemabbild ist für Android 35, Google APIs und x86-64 ausgelegt. Der Build benötigt SDK-Plattform 36. Werkzeuge und Systemabbild werden vor dem Gerätetest geladen.

Der Emulator benötigt Hardwarebeschleunigung. Wenn der Runner keinen Lese- und Schreibzugriff auf `/dev/kvm` besitzt, erhält ausschließlich das Runner-Konto eine temporäre Zugriffsregel. Beim Verlassen des Schritts entfernt die Shell diese Regel wieder. Fehlt das Gerät oder die Beschleunigung, bricht der Job ab.

Zu Beginn darf kein Gerät per ADB verbunden sein. Vor der Installation prüft der Helfer die reservierte Emulatoradresse, den Gerätenamen, den Emulatorstatus, die Android-Version und den aktivierten Flugmodus. Beide virtuellen Kameras sind ausgeschaltet. Es gibt keine Portweiterleitung zum Manager. Der Job speichert weder vollständige Geräteausgaben noch Bildschirmaufnahmen oder APKs als Artefakte.

Ein einzelner Aufruf der WebView wartet höchstens 20 Sekunden auf seine eigene Antwort. Die Probe löst einen Klick bei ausbleibender Antwort kein zweites Mal aus. Öffnen des Hinweises, Bildauswahl, Laden, Entfernen und native Bildverarbeitung haben getrennte Fehlermeldungen.

Der gesamte Job endet spätestens nach 40 Minuten. Der Schritt für die Bedienprobe hat 15 Minuten, davon höchstens sechs Minuten für den Systemstart und vier für die Instrumentierung. Bei einem Fehler zuerst den betroffenen Schritt und gegebenenfalls den gemeldeten Abschnitt der Bedienprobe prüfen.

Technische Referenzen sind die [Android-Instrumentierung](https://developer.android.com/reference/android/app/Instrumentation), die [Optionen des Android-Emulators](https://developer.android.com/studio/run/emulator-commandline) und die [Hardwarebeschleunigung auf GitHub-Runnern](https://github.blog/changelog/2024-04-02-github-actions-hardware-accelerated-android-virtualization-now-available/).
