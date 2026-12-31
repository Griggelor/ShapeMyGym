# Android-Demo 3.26.0 · Einsatz und Prüfplan

**ShapeMyGym Demo** ist die eigenständige Offline-Ausgabe der Mitgliederoberfläche für einen ersten Android-Test. Sie enthält ein synthetisches Mitglied des Studios Nord. Für den Rundgang werden weder eine Anmeldung noch ein laufender Rechner benötigt. Bitte keine persönlichen Angaben eingeben.

## Was die APK kann

| Bereich | Erwartetes Verhalten |
|---|---|
| Start | Die Startseite und die Kennzeichnung **Offline-Demo** erscheinen mit den mitgelieferten Beispieldaten. |
| Hinweis | Probleme mit Zutritt, Geräten oder Räumen ansehen und einen Meldetext als Demo-Vorschau prüfen. Kein Versand. |
| Training | Den Verlauf öffnen, Zeitraum wechseln und Übungen vergleichen. |
| Kurse und Post | Die vorbereitete Buchung und den Beispielverlauf lesen. |
| Ausweis und Daten | In der Demo wird kein gültiger Zutrittscode ausgestellt. Ein persönlicher Export oder Löschantrag erfordert eine echte Testverbindung. |
| Systemtaste oder Geste „Zurück“ | Einen offenen Dialog schließen, zur Übersicht zurückkehren oder auf der Startseite die Aktivität beenden. |

Unter **Hinweis → Gerät → Kamera** eine selbst gezeichnete Testanzeige aufnehmen. Eine externe Kamera-App liefert ihr kleines Vorschaubild. Wird kein kompatibles Bild übergeben, funktioniert die Demo weiterhin über **Beispielbild testen**. Die APK hat keine Galerieauswahl und legt selbst keine Datei an. Die gewählte Kamera-App kann eigene Kopien erzeugen. Das Bild kann in der Vorschau entfernt werden. Keine Personen oder Zugangsdaten aufnehmen.

Die APK enthält keinen Managerzugang. Im Manifest stehen keine Berechtigungsanforderungen, auch keine für Internet, Dateien oder Kamera. Die Oberfläche wird aus einer einzigen lokalen HTML-Datei geladen. Das Android-Projekt für den [verbundenen Laborbetrieb](android311.md) bleibt separat im Paket. Es hat eine andere App-Kennung und benötigt noch den regulären SDK-Build und die Geräteabnahme.

## Auf einem Testgerät ausprobieren

1. Ausschließlich das für diesen Test bereitgestellte Original verwenden. Die SHA-256-Prüfsumme der APK vor der Übertragung mit der Angabe im Freigabeprotokoll vergleichen. Die Datei unverändert auf ein eigenes, freigegebenes Android-Testgerät kopieren.
2. Die APK im Dateimanager öffnen. Die Android-Prüfung abwarten, App-Name und angezeigte Angaben prüfen. Wenn eine Geräte- oder Sicherheitsrichtlinie die Installation untersagt, abbrechen und die Meldung festhalten. Keine Schutzfunktion abschalten.
3. **ShapeMyGym Demo** im Flugmodus starten. Die obigen Bereiche testen. Das volle Fenster, die untere Navigationsleiste und die Zurück-Geste auch nach einer Drehung, dem Wechsel zu einer anderen App und der Rückkehr prüfen.
4. Zum Abschluss die Demo regulär über die Android-App-Verwaltung entfernen. Jeder Bau verwendet eine neue Testidentität. Vor der Installation einer anderen Fassung kann deshalb eine Deinstallation dieser Demo erforderlich sein.

Die Testkennung lautet `de.shapemygym.club.offline`. Die erste Zielumgebung ist ein Android-12-Testgerät mit aktuellem Android System WebView. Die technische Untergrenze im Manifest ist API 28. Das Ziel ist API 34. Das sind Vorgaben für die Installation, noch kein Nachweis funktionierender Geräteversionen. Ältere WebViews können benötigte JavaScript- oder Dialogfunktionen vermissen.

**Fehler eingrenzen.** Falls die Installation scheitert, Hersteller, Android-Version, Wortlaut der Fehlermeldung und eine etwaige frühere Installation der Demo festhalten. Bei einem leeren Fenster zusätzlich die Version und den Anbieter von System WebView sowie den letzten erfolgreichen Schritt notieren. Wenn die Startmeldung stehen bleibt, mit der Browser-Demo am Rechner gegenprüfen. Für eine Fehlermeldung reichen diese Angaben und gegebenenfalls ein zugeschnittener Screenshot der reinen Demo. Keine Kontodaten, Identifikationsnummern oder vollständigen Gerätelogs weitergeben.

## Technischer Aufbau

Der Offline-Host besitzt genau eine Aktivität. Das Manifest und die [lesbare Java-Referenz](../mobile/android-offline/OfflineActivity.java) liegen in `mobile/android-offline`. Der reguläre SDK-Bau war in dieser Umgebung nicht verfügbar. [host.py](../mobile/android-offline/host.py) übersetzt das [Manifest](../mobile/android-offline/AndroidManifest.xml) in Androids binäres XML und erzeugt eine kleine Ressourcentabelle für das vorhandene App-Symbol. Es setzt die sieben Methoden der Aktivität direkt im DEX-Format 035 zusammen. Die Java-Datei ist eine lesbare Entsprechung. Änderungen an ihr allein ändern die APK nicht.

Die Startmethode richtet die WebView ein. Sie deaktiviert Netzwerkladevorgänge sowie allgemeinen Datei- und Inhaltszugriff. JavaScript ist ausschließlich für die Bedienung der eingebetteten Seite vorgesehen. Es gibt keine JavaScript-Schnittstelle für Zugangs- oder Managerbefehle. Die Aktivität verwendet immer `file:///android_asset/club/index.html` und übernimmt keine Adresse aus einem Intent. Die 18 gemeinsamen Webdateien werden beim Paketbau in diese eine Seite integriert. Eine feste Inhaltsrichtlinie lässt die eingebetteten Skripte anhand ihrer SHA-256-Prüfsummen zu und sperrt Verbindungsaufbau, Formulardispatch und eingebettete Fenster. Relative Unteranfragen werden nicht benötigt.

Die einzige für JavaScript freigegebene Methode der Aktivität ist `GymCamera.takePhoto()`. Sie wechselt zum UI-Thread. Vor dem Start der Systemkamera und bei der Rückgabe muss die lokale Einstiegsadresse aktiv sein. Die App übernimmt nur das Bitmap-Extra der Anfrage 314 mit maximal 2 MiB Pixelumfang. Die Übergabe nutzt JPEG und ein festes Skript mit Base64-Daten. Die Weboberfläche erzeugt daraus ihre verkleinerte Vorschau. Fehler und Abbruch liefern keinen Fotoanhang.

Der Zurück-Befehl fragt die gemeinsame Oberfläche über `shapemygymNativeBack()` ab. Nur wenn die Oberfläche das Ereignis verarbeitet hat, bleibt die Aktivität geöffnet. Auf dem Gerät sind auch Kombinationen mit Tastatur, Dialogen und Gestennavigation zu prüfen.

## So prüfst du den Offline-Host

Im Paketstamm unter Linux ausführen. Für Windows die ersten beiden Wörter durch `runtime\python.exe -X utf8` ersetzen.

~~~sh
sh linux-python.sh -B mobile/android-offline/check_host.py
sh linux-python.sh -B -m unittest -v tests.test_host312
~~~

Der [Ablaufprüfer](../mobile/android-offline/check_host.py) liest die Index- und Klassenstruktur sowie die Befehle aus den tatsächlichen DEX-Bytes. Er interpretiert die begrenzte Befehlsauswahl mit Stellvertretern für Android-Objekte und prüft 90 modellierte Aufrufe einschließlich der neun WebView-Optionen und beider Zurück-Ergebnisse. Zwölf Kamerafälle decken Rückgabe, Abbruch, fehlende Kamera, fehlerhafte Extras, Größenlimit, fremde Seite und fremde Anfragen ab. Negativproben erkennen unter anderem eine abweichende Kamerafreigabe.

Die Prüfung bildet weder den Android-Paketinstaller noch die Android Runtime oder System WebView nach. Auf dem Gerät ausstehend sind die Installation, der Start, die Darstellung, die Navigation, das Verhalten bei Rotation und Speicherknappheit sowie die Bedienung mit TalkBack. Diese APK ist für einen privaten Versuch vorgesehen. Es gibt keine Store-Freigabe.

## Technische Referenzen

[DEX-Format](https://source.android.com/docs/core/runtime/dex-format) · [Dalvik-Befehle](https://source.android.com/docs/core/runtime/dalvik-bytecode) · [Ressourcenstrukturen](https://android.googlesource.com/platform/frameworks/base/+/refs/heads/main/libs/androidfw/include/androidfw/ResourceTypes.h) · [Öffentliche Android-IDs](https://android.googlesource.com/platform/frameworks/base/+/refs/heads/main/core/res/res/values/public-final.xml) · [WebSettings](https://developer.android.com/reference/android/webkit/WebSettings)

## Datei prüfen und selbst bauen

Der Quellstand enthält den [Demo-Host](../mobile/android-offline/host.py) und die Webansicht. Die vorbereitete Testdatei liegt bei einer Ausgabe mit Android-Demo unter `mobile/ShapeMyGym_3.26.0_Offline.apk`. Zum Prüfen der Signatur, zum Vergleichen der Prüfsummen und für den eigenen Bau die [Anleitung zu den Mobilprojekten](Mobil323.md) verwenden. Die Signatur einer lokal gebauten Testdatei kann von der vorbereiteten Ausgabe abweichen. Für einen eigenen Bau ein separates Testprofil verwenden.
