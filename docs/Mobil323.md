# ShapeMyGym 3.27.0 · Mitglieder-App

## Ausprobieren

Für den ersten Rundgang genügt [die Vorschau](../mobile/Vorschau/index.html) oder unter Windows `29_App_Vorschau.cmd`. Die Demo zeigt synthetische Daten aus Studio Nord. Nachrichten, Fotos und Zutrittscodes werden in der Demo nicht an einen Server geschickt. Der verbundene Modus ist auf die lokalen Testprojekte beschränkt.

| Ausgabe | Kennung | Stand |
|---|---|---|
| Android-Demo | `de.shapemygym.club.offline` | Im portablen Paket liegt `mobile/ShapeMyGym_3.27.0_Offline.apk`. Im Quellprojekt ist der Bau lokal möglich. |
| [Android-Pilot](android311.md) | `de.shapemygym.club.pilot` | Gradle-Projekt mit Java, Demo und lokalem Testzugang |
| [iOS-Pilot](ios311.md) | `de.shapemygym.labor.club` | Xcode-Projekt mit Swift, Demo und lokalem Testzugang |

Alle drei verwenden Version 3.27.0 und Build 32700. Die Testkennungen sind eigenständig. Wer bereits eine andere Ausgabe verwendet, sollte für die Abnahme ein separates Testgerät oder ein separates Profil wählen. Eine automatische Datenübernahme ist nicht vorgesehen.

## Verbindung und Abmeldung

Der [Zugangsplan](../SECURITY.md) erklärt, wo eine Verbindung entstehen kann. Die Test-App erhält eine eigene, höchstens einstündige Sitzung. Nach 15 Minuten ohne erfolgreiche Fachanfrage beendet der Server die Sitzung. Das gilt auch bei geöffneter Ansicht. Für eine Pause auf einem gemeinsam genutzten Gerät ausdrücklich abmelden. Die native Freigabe eines Exports prüft beim Bestätigen nochmals die ursprüngliche lokale Sitzung und ihre Frist. Bereits exportierte Kopien verbleiben am gewählten Ziel.

Für eine HTTPS-Verbindung muss der Testclient TLS 1.3 unterstützen. Auf älteren Android-Geräten kann der lokale Testzugang dadurch entfallen. Die Offline-Demo benötigt keinen TLS-Zugang. Die Test-APK trägt eine neu erzeugte Signatur. Für die Erprobung ein separates Profil verwenden und vor einem Wechsel den Inhalt einer vorhandenen Testinstallation prüfen.

## App-Kopien und Nutzung im Studio

Die [Privatlizenz](../LICENSE.md) erlaubt die private Erprobung und eigene Anpassungen für den persönlichen Gebrauch. Die Veröffentlichung eines App-Pakets oder seine Weitergabe an Dritte ist dadurch nicht gestattet. Eine gesonderte Betreiberlizenz kann die Installation und Nutzung durch Mitglieder einschließen. Maßgeblich ist der vereinbarte Umfang. Die App-Projekte der Version 3.27.0 bleiben Testausgaben.

## Oberfläche prüfen und neu erzeugen

Die verbindlichen Webdateien liegen unter `web/`. Der Generator erstellt die Beispieldaten aus einer frischen temporären Datenbank. Die Vorschau und die beiden Plattformprojekte erhalten jeweils 18 identische Dateien. Die Android-Demo bettet diese Oberfläche in eine einzelne HTML-Datei ein. Sie fordert im Manifest keine Berechtigungen an.

Im Projektordner unter Linux oder mit der entsprechenden Python-Laufzeit ausführen. Die erste Zeile prüft nur. Zum Aktualisieren nach einer Änderung am Webprojekt diesen ersten Befehl einmal ohne `--check` ausführen und danach die Prüfungen wiederholen.

```sh
python3 -B scripts/mobile_assets311.py --check
python3 -B mobile/android-offline/check_host.py
python3 -B -m unittest tests.test_android311 tests.test_ios311 tests.test_host312 tests.test_apk312
```

Der [Prüfbericht der Referenz-APK](../mobile/Android-Pilot324.json) beschreibt den lokalen Testbau aus diesem Quellstand. Die vorangegangene portable Ausgabe hat eine eigene Referenzdatei. Prüfsummen und Signatur immer gegen den zum Paket gehörenden Stand prüfen. Das öffentliche Quellprojekt enthält weder APK noch Signaturschlüssel. Die Kürzel der beiden JAR-Signaturdateien lauten `SMG.SF` und `SMG.RSA`. Bei einem eigenen Build ändern sich Signatur und Prüfsumme. Die mitgelieferten Prüfdaten gelten weiterhin für die ursprüngliche Referenzdatei.

## Eigene Android-Demo bauen

Der lokale Testbau benötigt eine Entwicklungsumgebung mit Python und dem Paket `cryptography`. Der Builder erzeugt eine einmalige Testidentität im Arbeitsspeicher. Er beendet den Vorgang, wenn der Zieldateiname bereits existiert. Für die unabhängige Java-Prüfung ist ein JDK ab 17 vorgesehen.

```sh
python3 -B mobile/android-offline/build_demo.py --out ShapeMyGym-Test.apk
python3 -B scripts/check_apk312.py --own-build ShapeMyGym-Test.apk
java mobile/android-offline/VerifyDemo.java ShapeMyGym-Test.apk
jarsigner -verify ShapeMyGym-Test.apk
```

Für die Referenzdatei im portablen Paket genügt `python3 -B scripts/check_apk312.py`. Bei separat heruntergeladener APK den Dateipfad anfügen, etwa `python3 -B scripts/check_apk312.py ShapeMyGym_3.27.0_Offline.apk`. Der Prüfer vergleicht den Paketinhalt mit dem aktuellen Quellstand und den Kennwerten der Referenzausgabe. Die separate Java-Prüfung kontrolliert die Signaturen über JAR v1 und APK v2. Bei der selbst signierten Laboridentität ohne Zeitstempel gibt der JDK-Prüfer entsprechende Hinweise aus.

## Verbundene App und Abnahme

Für die Laufzeit verwenden die Plattformprojekte die [lokale HTTPS-Schnittstelle](app311.md) und synthetische Testkonten. Die iOS-Webansicht lädt ihre Oberfläche über `shapemygymapp://local/index.html`. Ihr Nachrichtenkanal heißt `shapemygym`. Die Brücke unterstützt auf beiden Plattformen dieselben 18 App-Vorgänge.

Den Android-Piloten aus `mobile/android` mit einem eingerichteten Android-SDK und Gradle über `gradle :app:assembleDebug :app:assembleDebugAndroidTest` bauen. Für iOS auf einem Mac `mobile/ios/ShapeMyGym.xcodeproj` öffnen und das gemeinsame Schema `ShapeMyGym` verwenden. Die jeweiligen Geräteprüfungen stehen in den verlinkten Plattformanleitungen.

Unter Linux bestätigte die Java-Prüfung für die Referenz-APK 3.27.0 beide Signaturen über fünf Nutzdateien. Der Offline-Host bestand die Modellprüfung mit 90 nachgebildeten Android-Aufrufen und zwölf Kamerafällen. Die [Vertragsprüfung](Verwaltungsvertrag325.md) verbindet beide Portalversionen mit dem eigenen App-Port. Sie prüft auch den Widerruf des gekoppelten Zugangs bei Abmeldung im Portal.

Der [zusätzliche GitHub-Workflow](ErweiterteTests.md) prüft den verbundenen Android-Piloten mit dem Android-SDK und das iOS-Projekt mit Xcode. Die [Android-Bedienprobe](Androidprobe330.md) läuft in einem eigenen Emulator-Job im Flugmodus. Im jeweiligen Jobprotokoll stehen Bau und Paketvergleich getrennt von den Bedienprüfungen. Die Installation und die Abläufe auf echten Geräten einschließlich Kamera, Zurück-Geste und App-Wechsel stehen aus.
