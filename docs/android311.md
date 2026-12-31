# Android-Pilot für ShapeMyGym

Stand 3.26.0 mit Manager 0.25.0. Das [Android-Projekt](../mobile/android/) enthält Java-Quellcode, Gradle-Dateien, die gemeinsame Mitgliederansicht, ein adaptives App-Symbol und einen Gerätetest. Der Paketname lautet `de.shapemygym.club.pilot`. Das Repository enthält den verbundenen Piloten als Quellprojekt ohne APK, Store-Signatur, Gradle-Wrapper oder eigene Zugangsdaten. Die separat gebaute [Offline-APK](host312.md) hat eine andere Paketkennung.

Die [Anleitung zu den Mobilprojekten](Mobil323.md) beschreibt den aktuellen Bau und seine Grenzen. Der [GitHub-Test](ErweiterteTests.md) baut die Debug-APK und die Instrumentierungs-APK, prüft beide Signaturen und vergleicht die 18 Webdateien mit der Vorschau. Lint lässt sich separat aktivieren. Der [Emulator-Workflow](Androidprobe330.md) führt die Bedienprobe in einer Android-WebView aus. Der jeweilige Jobstatus zeigt, welche Prüfungen für den Stand erfolgreich waren. TLS über USB und die Bedienung am physischen Gerät stehen aus. Die [Vorschau](../mobile/Vorschau/index.html) lässt sich direkt im Browser öffnen.

## Bedienung

- **Demo starten** zeigt das vorbereitete Studio mit Beispieldaten. Die Android-App erzeugt in diesem Modus keinen Serverclient. Die Ausweisansicht erzeugt keinen Zutrittscode. Änderungen und Exporte bleiben gesperrt.
- **Lokaler Test** öffnet die Eingabe des App-Ports. Nach **Verbinden** erscheinen die Anmeldeformulare. Erst die Anmeldung oder Kopplung kontaktiert den App-Server. Ein Anmeldeformular allein bestätigt noch keine Verbindung.
- **Zurück** schließt zuerst ein geöffnetes Dialogfenster oder führt aus einem anderen Bereich zur Übersicht. Auf der Übersicht folgt eine Rückfrage vor dem Wechsel ins Startmenü.
- **Abmelden** sendet `logout` an den Manager und verwirft den lokalen Schlüssel auch bei einem Transportfehler. Ein Abbruch über die Android-Zurück-Taste oder ein Prozessende löscht nur die lokale Sitzung. Beim Manager kann die Sitzung bis zum Ablauf bestehen bleiben. Im Mitgliederportal bei Bedarf unter **Geräte koppeln → Alle Geräte** widerrufen.
- Im Hintergrund blendet die App die Mitgliederansicht aus und weist die Oberfläche an, einen sichtbaren Zutrittscode zu entfernen. Bei Rückkehr prüft sie die Sitzungsfrist. Die Android-Fenstersicherung ist aktiv. Bildschirmaufnahmen der nativen Ansicht können dadurch leer bleiben.
- **Kalender und Datenexport** öffnen den Android-Dateidialog mit einem Vorschlag für eine ICS- oder JSON-Datei. Der Android-Client fordert ein lokales Ziel an. Den Speicherort bewusst auswählen. Die erste Bestätigung signalisiert den gestarteten Dialog. Der Android-Hinweis meldet anschließend Erfolg, Abbruch oder einen Schreibfehler. Bei einem Fehler eine mögliche Teildatei entfernen. Der Export ist auf 2 MiB UTF-8 begrenzt.

## Hinweis mit Kamera oder Datei prüfen

1. Im verbundenen Pilot oder seiner Demo **Hinweis** und einen Bereich auswählen. Mit **Kamera** öffnet sich die externe Kamera-App. Der Pilot erhält nur ein Vorschaubild, falls die Kamera eines zurückgibt. Kein Ausgabepfad wird vorgegeben. Manche Kameras liefern beim Abbruch oder ohne Unterstützung dieser Funktion kein Bild.
2. **Bild wählen** öffnet den Systemdialog für genau eine lokale Bilddatei. Das Programm akzeptiert JPEG, PNG oder WebP mit einer vorübergehenden Lesefreigabe. Die App fordert keine eigene Kamera- oder Medienbibliotheksberechtigung an. Es gibt keine dauerhafte Freigabe für den ausgewählten Speicherort.
3. Im Test ein synthetisches Motiv verwenden, zunächst entfernen, dann neu auswählen. Erst das Prüfen und Bestätigen im verbundenen Pilot übergibt den [Hinweis](foto314.md) an den Manager. Die Demo zeigt nur das Ergebnis. Die eigenständige Offline-APK hat einen anderen Programmaufbau und kann abweichende Optionen anbieten.

Die lokale Auswahl liest bis zu 12 MiB. Animierte Dateien, Bilder über 36 Millionen Pixel oder mit einer Kante über 12.288 Pixel werden verworfen. Der Android-Bilddecoder berücksichtigt die Ausrichtung und verkleinert vor der Übergabe an die Webansicht. Die Kamera-Vorschau darf maximal 2.048 Pixel je Seite und 16 MiB im Bildspeicher belegen. Beide Wege erzeugen ein neues kleines JPEG ohne die ursprünglichen Dateiinformationen. Die Webansicht erhält nur dieses Vorschaubild oder eine Rückmeldung ohne Foto. Die Datenübertragung zum Manager verwendet die gemeinsamen RGB-Felder der Mitglieder-App.

## Portabel prüfen

Aus dem Paketstamm unter Linux ausführen. Die Anweisungen schreiben weder in den Arbeitsbestand noch in produktive Datenbanken.

```sh
sh linux-python.sh -B scripts/mobile_assets311.py --check
sh linux-python.sh -B -m unittest -v tests.test_android311
```

Unter Windows jeweils `runtime\python.exe -X utf8 -B` anstelle von `sh linux-python.sh -B` verwenden. Bei beabsichtigten Änderungen an der gemeinsamen Weboberfläche erzeugt `scripts/mobile_assets311.py` ohne `--check` die drei Pakete neu. Die Kopien unter `assets/club` bleiben generiert.

Die portablen Tests prüfen unter anderem die Fotoauswahl, Manifest, Ressourcenverweise, Serverrouten, virtuelle Origin, Exportvorgaben und die Einbindung der Testklasse. Der Java-Test kompiliert und führt die plattformunabhängige Klasse `PilotPolicy` aus. Bei den Android-Klassen prüft er nur die Syntax. Typprüfung gegen das Android-SDK und Verhalten auf dem Gerät folgen beim nativen Bau.

### Optionale Java-Probe

Mit vorhandenem JDK ab Version 17 in einer POSIX-Shell ausführen. Die Klassendateien liegen anschließend im angezeigten temporären Verzeichnis.

```sh
cd mobile/android
out=$(mktemp -d)
printf '%s\n' "$out"
javac -source 17 -target 17 -proc:none -d "$out" \
    app/src/main/java/de/shapemygym/club/PilotPolicy.java checks/PilotCheck.java
java -cp "$out" de.shapemygym.club.PilotCheck
```

Beim hier geprüften Lauf kam für `javac` der gleichwertige Modulaufruf `java -m jdk.compiler/com.sun.tools.javac.Main` zum Einsatz. JDK 21 wies darauf hin, dass bei `-source 17` die Systemmodule aus dem installierten JDK stammen.

## Native Test-APKs bauen

Der Pilot verwendet Android Gradle Plugin 8.13.2, Gradle 8.13, JDK 17 und Android-SDK-Plattform 36. Build Tools 35.0.0, Plattformwerkzeuge, SDK-Lizenzen und Gradle-Artefakte müssen auf dem Entwicklungsrechner vorhanden sein. Das Ziel ist API 36, die Untergrenze API 28. Auch auf älteren Geräten ist ein aktuelles Android System WebView erforderlich. Die App hat keine zusätzlichen Laufzeitbibliotheken.

1. Das gemeinsame Paket entpacken und den Asset-Abgleich im Paketstamm ausführen.
2. `mobile/android` als vorhandenes Projekt in Android Studio öffnen. Als Gradle-Verteilung die lokale Installation und als Gradle-JDK die Version 17 wählen. Den Android-SDK-Pfad über die IDE oder `ANDROID_HOME` bereitstellen.
3. Alternativ aus dem Paketstamm in einer Shell mit den lokalen Werkzeugen im Suchpfad bauen. Der Offline-Modus benötigt einen vorbereiteten Gradle-Cache. Fehlende Bauteile führen zum Abbruch. Der Manager und die Vorschau bleiben unabhängig vom Android-Bau benutzbar.

```sh
cd mobile/android
gradle --offline :app:assembleDebug :app:assembleDebugAndroidTest :app:lintDebug
```

Bei erfolgreichem Bau liegen die Testdateien unter `app/build/outputs/apk/`. Die Debug-Signatur entsteht lokal im Android-Entwicklungsprofil. Für die Weitergabe des Quellprojekts weder Build-Verzeichnisse noch lokale Einstellungen, Schlüssel oder Testartefakte übernehmen.

## Instrumentation auf einem Testgerät

Ein isoliertes Android-Testgerät über USB oder einen lokalen Emulator auswählen. Die Anleitung setzt genau ein freigegebenes ADB-Ziel voraus. Bei mehreren Geräten in jedem Befehl eine ausdrückliche Auswahl über `adb -s SERIENNUMMER` treffen. Die Installation mit `-r` aktualisiert gegebenenfalls einen vorhandenen Pilot-Build auf diesem Ziel. Die Probe leert beim Start den Aufgabenstapel der Pilot-App.

```sh
adb devices
adb install -r -t app/build/outputs/apk/debug/app-debug.apk
adb install -r -t app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk
adb shell am instrument -w -r de.shapemygym.club.pilot.test/de.shapemygym.club.PilotInstrumentation
```

Die [Geräteprobe](../mobile/android/app/src/androidTest/java/de/shapemygym/club/PilotInstrumentation.java) startet ohne Zugangsdaten und ohne App-Server. Sie prüft Sichtschutz, Portgrenzen, Offline-Demo, Seitenadresse und WebView-Einstellungen, Hinweisvorschau, Fotoverarbeitung, Ausweis ohne verwendbaren Code und Zurück. Anschließend prüft sie die Trainingspause beim Fensterwechsel, das ausdrückliche Fortsetzen, den Abbruch eines Anmeldeentwurfs und einen frischen Demostart. Erwartet werden `ShapeMyGym Android-Pilot OK`, `smgStatus=ok` und der Android-Ergebniscode `-1`. Ein Fehler benennt den Abschnitt und die Fehlerklasse.

## Lokalen Manager über USB anbinden

1. Einen isolierten Testmanager mit den beiden Variablen `SHAPEMYGYM_APP_CERT` und `SHAPEMYGYM_APP_KEY` gemäß [HTTPS-Anleitung](app310.md) starten. Private Schlüssel bleiben außerhalb des Pakets.
2. Das Zertifikat muss für die IP-Adresse `127.0.0.1` ausgestellt sein und vom Android-System des Laborgeräts als vertrauenswürdig akzeptiert werden. Ein allein im Benutzerspeicher installiertes Zertifikat genügt für diese Konfiguration nicht. Ein gewöhnliches Gerät ohne passende Laborvertrauenskette kann die Offline-Demo nutzen. Zertifikatsprüfung und Hostnamenprüfung bleiben aktiv.
3. Als Testmitglied unter **Geräte koppeln** einen Code erzeugen und den HTTPS-App-Port aus der angezeigten Adresse ablesen. Das Beispiel nimmt Port 53421 an. Die Portangabe auf beiden Seiten durch den tatsächlich angezeigten Wert ersetzen. Der Portal-Port ist ein anderer Dienst.

```sh
adb reverse tcp:53421 tcp:53421
```

4. Auf Android **Lokaler Test** wählen, denselben Port eintragen und verbinden. Den aktuellen Einmalcode innerhalb von drei Minuten eingeben oder ein registriertes Testkonto verwenden. Für die Kopplung bleibt die zugehörige Portalanmeldung offen. Die direkte Kennwortanmeldung erzeugt eine eigene Gerätesitzung.
5. Mit Testdaten abmelden, bei unklarem Ergebnis im Portal die Sitzungen prüfen und die Weiterleitung wieder entfernen.

```sh
adb reverse --remove tcp:53421
```

Der Test verwendet dieselbe Portnummer für die Zieladresse, den Host und den Origin-Header. Der Android-Client erlaubt keinen frei eingegebenen Servernamen, keine WLAN-Adresse, keine Weiterleitungen, keinen Proxy und keinen Rückfall auf HTTP.

## Technische Grenzen und weitere Abnahme

Die Mitgliederansicht lädt über `https://appassets.androidplatform.net/index.html` aus dem APK. `ClubPage` beantwortet nur die Hauptseite und flache Dateien unter `/static/` aus `assets/club`. Sonstige Anforderungen erhalten eine Sperrantwort. Die Webansicht darf keine Netzwerkanfragen ausführen. Die Methode `AndroidBridge.send` erhält eine nummerierte Nachricht. Daneben starten `GymCamera.takePhoto()` und `GymCamera.choosePhoto()` ausschließlich die lokalen Bilddialoge. Der Rückruf `window.gymPhotoTaken` ist an das aktuelle Startdokument, dieselbe App-Sitzung und die jeweilige Auswahl gebunden. Die App zeigt Bilder erst wieder im Vordergrund. `ClubBridge` trennt die drei lokalen Vorgänge `boot`, `file` und `exit` von den 18 zugelassenen Serverwegen. `AppServer` verwendet HTTPS-POST an `127.0.0.1`. Erst der Server entscheidet über Mitglied, Standort und Berechtigungen.

Die native Sitzung hält den Geräteschlüssel im Arbeitsspeicher. Ihre Frist läuft ab Beginn der Anmeldung höchstens 3.600 Sekunden, einschließlich Ruhezeiten des Geräts. JavaScript erhält nur die Bestätigung und Laufzeit. 401, Abmeldung und Schließen der Ansicht verwerfen den Schlüssel. Die App sendet ab 3.14 maximal 344.064 Byte für eine Nachricht mit optionalem Hinweisfoto und sonst maximal 32.768 Byte je API-Aufruf, verarbeitet Antworten bis 4 MiB und wiederholt unklare Aufträge nicht automatisch. Nach einer unterbrochenen Übertragung zuerst den letzten Stand prüfen.

| Offener Gerätetest | Erwartetes Ergebnis |
| --- | --- |
| API 28 und API 36 mit aktueller WebView, Rotation, große Schrift, Bildschirmtastatur, Gesten, TalkBack | Karte, Formulare und Navigation bleiben erreichbar |
| Testmanager Nord und Sued nacheinander | Nur die eigenen Daten des aktuellen Testkontos werden sichtbar |
| Ungültige Zertifikatskette, falsche IP, falscher Port und unterbrochene USB-Verbindung | Keine Klartextverbindung und keine unbemerkte Wiederholung |
| Kopplung, direkte Anmeldung, Portalabmeldung, Widerruf, Ablauf und Prozessneustart | Gültigkeit entsprechend dem gewählten Anmeldeweg, keine Wiederherstellung aus dem Gerätespeicher |
| Zutrittscode während App-Wechsel und Gerätesperre | Nach Rückkehr kein alter Code sichtbar |
| Kalender und Datenauskunft, Abbruch, Speicherfehler und Prozessende im Dateidialog | Keine Erfolgsmeldung bei fehlgeschlagenem Schreiben, Inhalte nur am ausgewählten Ziel |
| Kamera abbrechen, verweigern, dann Diagramm als Bild wählen | Testhinweis bleibt als Text einreichbar. Ausgewähltes Bild sichtbar und entfernbar |
| Hochformat, EXIF-Drehung, sehr große Datei, abgelaufene Sitzung während der Auswahl | Gültige Bilder richtig ausgerichtet. Keine Dateien über dem Limit. Keine Übernahme in eine neue Sitzung |
| Buchung oder Nachricht bei Verbindungsverlust | Bestehenden Vorgang anhand seiner Referenz prüfen, keine automatische Doppelbuchung |

Vor einer Store-Freigabe bleiben unter anderem Geräteabnahme, freigegebene Serverumgebung, Datenschutzprüfung, Prüfung der Store-Anforderungen und die Signatur durch den Herausgeber offen.

## Technische Referenzen

[Android Gradle Plugin 8.13](https://developer.android.com/build/releases/agp-8-13-0-release-notes) · [Lokale WebView-Inhalte](https://developer.android.com/develop/ui/views/layout/webapps/load-local-content) · [JavaScript-Brücke](https://developer.android.com/develop/ui/views/layout/webapps/native-api-access-jsbridge) · [Vertrauensanker](https://developer.android.com/privacy-and-security/security-config) · [Portweiterleitung](https://developer.android.com/develop/ui/views/layout/webapps/access-local-server) · [Android-Dateidialog](https://developer.android.com/training/data-storage/shared/documents-files) · [Instrumentation](https://developer.android.com/studio/test/command-line)
