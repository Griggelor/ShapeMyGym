# ShapeMyGym 3.14 · Ein Produkt, zwei Auftritte

Ein Laufband bleibt stehen. Im unbesetzten Studio sieht das Mitglied, an wen es sich wenden kann. Das Team am anderen Ende sieht den Standort, das Gerät und auf Wunsch ein Foto der Anzeige. Im Beispiel ist „Beispielstudio“ eine fiktive Marke. Die Website und das Studiogebäude zeigen denselben Auftritt.

## In fünf Minuten ausprobieren

1. **Starten.** ZIP vollständig in einen neuen, beschreibbaren Ordner entpacken. Unter Windows 11 x64 zuerst **08_Simulator_Server.cmd**, dann **09_Manager.cmd** öffnen. Unter Linux x64 laufen `sh Simulator_Server.sh` und `sh Manager.sh` in zwei Terminals. Für die Beispiele beide Fenster offen lassen und nur Übungsdaten verwenden.
2. **Standort gestalten.** Als **Studioleitung** in der Verwaltung **Studio Süd** wählen. In **Einstellungen → Betreiber & Marke → Marke einlesen** die Datei `Beispiele/Marke-Sued.json` auswählen. Name, Firma, Farbe und Wellenlogo in der Vorschau prüfen. **Marke speichern** wählen. Wer ein eigenes Logo einsetzen möchte, kann es über **Logo auswählen** vor dem Speichern austauschen.
3. **Standorte wechseln.** Im Simulator nach **Studio Süd** wechseln und das Schild über dem Kursraum betrachten. Bei **Studio Nord** bleibt auf einem frischen Stand das G1-Zeichen sichtbar. Die Betriebsart und den Anzeigenamen legt die Leitung separat im **Standortprofil** fest.
4. **Eine Störung melden.** Zurück im Manager mit dem Demokonto **Mitglied · privat** anmelden. Die App-Vorschau öffnen. Den angezeigten Standort prüfen. Unter **Hinweis → Gerät** das Beispiel „Laufband 1“ wählen oder eintragen. Zu „Das Gerät startet nicht“ den Text „E 04 beim Start“ ergänzen. Eine eigene Zeichnung der Anzeige per **Kamera** oder **Bild wählen** hinzufügen. **Nachricht prüfen**, Foto und Empfänger kontrollieren und den Versand bestätigen.
5. **Im Ferndienst prüfen.** Als **Service** oder **Studioleitung** am Standort der Meldung **Studiobetrieb → Posteingang** öffnen. Am Vorgang **Foto ansehen** wählen. Die zuständige Person entscheidet, ob ein Werkstattauftrag nötig ist. Danach die Antwort im Mitgliederpostfach prüfen.
6. **Zurücksetzen.** Im Markeneditor **ShapeMyGym als Vorlage** wählen und speichern. Dadurch bleibt der Standort erhalten. Ein Bild am Hinweis lässt sich unabhängig davon über **Foto löschen** entfernen. Die Nachricht bleibt im Verlauf.

## So sieht der Wechsel aus

Die Spielwelt erhält das Logo aus dem Standortprofil im Manager. Die Simulation bestimmt Besucher, Auslastung und Tageszeit unabhängig davon.

## Welche Version ist für welchen Test gedacht?

| Ziel | Einstieg | Ergebnis |
| --- | --- | --- |
| Marke und echten Eingang gemeinsam prüfen | **08** und **09**, danach Mitglied im Manager | Das Profil und die bestätigte Nachricht einschließlich freigegebenem Bild landen im lokalen Testbestand. |
| Oberfläche ohne Server ansehen | **29_App_Vorschau.cmd** oder `mobile/Vorschau/index.html` | Mit **Beispielbild testen** den Ablauf ohne Kamera ansehen. Keine Übertragung. |
| Kamera am Android-Gerät erproben | `mobile/ShapeMyGym_3.26.0_Offline.apk` | Die Systemkamera soll ein kleines Vorschaubild zurückgeben. Die Android-Demo arbeitet ohne Manager und ohne Galerie. |
| Native Anbindung weiterentwickeln | `mobile/android` und `mobile/ios` | Projekte für die verbundene App. SDK-Bau, Signierung und Gerätetests stehen aus. |
| Rechte, Wiederholung, Sicherung und Löschen automatisch prüfen | **34_Hinweis_pruefen.cmd** oder `sh linux-python.sh -B scripts/hinweis314.py` | Temporärer Testbestand mit separatem Server und Manager. Die laufende Studioinstanz bleibt unberührt. |

**Umgang mit Bildern.** Keine Personen, Ausweise, Zutrittscodes oder privaten Angaben abbilden. In Umkleiden und Duschen ausschließlich Text verwenden. Die Testdatenbank und vollständige Sicherungen enthalten die Bildpixel unverschlüsselt. Ältere Sicherungen können entfernte Aufnahmen zurückbringen.

**Produktgrenzen.** Die zwei vorhandenen Standorte lassen sich getrennt gestalten. Es gibt keine freie Mandantenanlage. Das installierte App-Symbol bleibt das ShapeMyGym-Logo. Die Offline-Ausgabe bezieht keine aktuellen Studioprofile. Stabile Kennungen aus ShapeMyGym bleiben unter anderem für die App-Pakete, Importformate und Partner-Testprofile bestehen. Frühere Dokumente und Bilder beschreiben ihren jeweiligen Versionsstand.

[Betreiberprofil](marke314.md) · [Hinweise](hinweis314.md) · [Fotozugriff](foto314.md) · [APK prüfen](host312.md) · [Digitaler Zwilling](zwilling313.md)
