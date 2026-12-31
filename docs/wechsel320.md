# ShapeMyGym 3.20 · Geräteprofile vorab verteilen

**Die Leitung kann den nächsten Zertifikatswechsel bis zu 72 Stunden vorher vorbereiten.** Die Zentrale akzeptiert jeweils genau einen Zertifikatssatz. Team-01, Team-02 und die Kontrollstelle behalten bis zum Wechsel ihre bisherigen Profile. Der Wechsel selbst erfordert einen geordneten Stopp und unterbricht den Testbetrieb.

Für die erste Einrichtung die [Zentrale](einrichtung318.md) starten und die Geräte wie in der [Netzanleitung](netz318.md) verbinden. Das Folgeprofil benötigt am Zielrechner ein bereits importiertes Profil derselben Zentrale für dieselbe Aufgabe. Den [Mitgliederzugang](app319.md) je Testplatz separat freigeben. Nur erfundene Daten verwenden.

## Vor dem Stopp

1. **Uhren und Zuständigkeit prüfen.** Eine betreute Schicht einplanen. Den aktuellen Stand der beiden Standorte, offene Störungen und die letzte Sicherung prüfen. Den Zeitpunkt mit genügend Abstand zum Ablauf wählen.
2. **An der Zentrale** in Starter 49 **Profil ausgeben → Profilwechsel** öffnen. Als Frist 1, 24 oder 72 Stunden wählen und **Wechsel vorbereiten** anklicken. Die Frist endet spätestens mit dem bisher frühesten Zertifikatsablauf. Die angezeigte Uhrzeit gilt für Berlin. Sie schließt die spätere Übernahme auf den Geräten ein.
3. **Pro Gerät** unter **Ausgabe** das vorgemerkte Folgeprofil auswählen. Die verschlüsselte Datei und den Übergabecode auf getrennten privaten Wegen an den vorgesehenen Testplatz übermitteln. Den angezeigten Stand und die vollständige Gerätekennung vergleichen. Niemals den Zentralenordner oder dessen Serverzertifikat mit privatem Schlüssel verteilen.
4. **Am Testplatz** unter **Gerät verbinden** die Datei und den Code prüfen. Die Kennung vergleichen und **Folgeprofil vormerken** wählen. Die laufende Anwendung kann bis zum Stopp weiterarbeiten. Erst fortfahren, wenn alle verwendeten Geräte den vorgesehenen neuen Stand zeigen.
5. Nord und Sued unabhängig prüfen. Die Kontrollstelle hat ein separates Profil. Bei einem fehlenden Gerät die Leitung informieren. Vor dem Wechsel kann die Vormerkung an der Zentrale und anschließend auf den Geräten verworfen werden.

Solange eine Vormerkung besteht, warten die bisherige automatische Erneuerung und das Wartungsfenster. Eine Änderung der Netzkonfiguration ist gesperrt. **Auch abgelaufene Vormerkungen prüfen und verwerfen.** Eine überfällige Vormerkung verlängert keine Zertifikatslaufzeit. Ohne gültigen aktiven Zertifikatssatz kann der Verbund nicht wieder anlaufen.

## Wechsel und Prüfung

1. **Clients und Zentrale geordnet beenden.** Bei Verwendung eines Dienststarters sicherstellen, dass der Verbund während der Umschaltung gestoppt bleibt. In Starter 49 **Profil ausgeben → Stand aktualisieren** wählen. Die Kennung des vorbereiteten Stands kontrollieren.
2. **Nach Stopp einsetzen** wählen. Die Verteilung bestätigen und **Folgeprofile einsetzen** anklicken. Das bestehende [Wechseljournal](erneuerung318.md) schaltet beide Zertifikatssätze gemeinsam um. Der bestätigte Wechsel wird bei einem Abbruch nach Beginn des Journals beim nächsten Start fertiggestellt. Ein Rückwechsel über die alte Übergabedatei ist ausgeschlossen.
3. **Zentrale starten.** Die Verwaltung und die Dienste prüfen. Am Zielrechner in Starter 49 unter **Gerät verbinden → Auf diesem Gerät** den neuen Stand abgleichen und **Verbindung prüfen und übernehmen** wählen. Der Testplatz prüft die tatsächliche Verbindung mit dem neuen Zertifikat und der gespeicherten Serverkennung. Erst nach beidseitiger Prüfung wechselt die aktive Zuordnung auf diesem Gerät. Bei einer fehlenden Verbindung bleibt die Vormerkung sichtbar.
4. **Kontrollstelle starten.** Die Profilprüfung meldet keinen betrieblichen Erfolg an die Zentrale. Den Prüfplatz mit Starter 51 öffnen und zwei erfolgreiche Prüfungen sowie offene Störungen kontrollieren. Die frühere lokale Historie ist dem bisherigen Geräteprofil zugeordnet.
5. **Teamfreigaben neu erteilen.** Als Leitung zuerst in Nord und anschließend in Sued die vollständigen Gerätekennungen vergleichen. Alte Zuordnungen entfernen. Konto, Standort, Freigabezeit und bei Bedarf **Mitglieder-App am Testplatz zulassen** neu festlegen. Starter 51 bzw. 56 öffnen und die Berechtigung am jeweils anderen Standort kontrollieren. Alte Sitzungen gelten nach dem Wechsel nicht mehr.

## Unterbrechung und Verlust

| Beobachtung | Vorgehen |
|---|---|
| Vorbereitung abgebrochen | Den Stand erneut lesen. Eine unvollständige Vormerkung vor der nächsten Vorbereitung verwerfen. Der aktive Satz bleibt unverändert. |
| Frist abgelaufen, Zentrale noch nicht umgestellt | Die Vormerkung an der Zentrale und den Geräten verwerfen. Den Wechsel neu planen. Bei abgelaufenen aktiven Zertifikaten nach dem Stopp regulär erneuern. |
| Zentrale bereits umgestellt, Gerät zu spät | Auf diesem Gerät die alte Vormerkung verwerfen. Ein aktuelles reguläres Profil anfordern und mit Starter 49 übernehmen. Die Zentrale muss für die Prüfung erreichbar sein. |
| Uhren weichen ab | Beide Uhren kontrollieren. Eine Übernahme vor Ausgabe oder ab dem Fristende wird abgewiesen. Die Zeit der Zentrale wird bei der Verbindungsprüfung erneut kontrolliert. |
| Zertifikat oder Konfiguration beschädigt | Betroffene Originale geschützt verwahren. Die Ursache prüfen. Keine Dateien oder Prüfmerkmale von Hand ersetzen. |
| Gerät, Übergabedatei oder Schlüssel verloren | Gerätefreigabe sofort sperren. Betroffene App-Verbindungen im Portal trennen. Den verlorenen Platz von der Neuverteilung ausschließen. Nach geordnetem Stopp **alle** Profile mit dem bestätigten [vorzeitigen Wechsel](erneuerung318.md) neu erzeugen. Das verwirft auch bereits vorbereitete Profile. |

Die Frist begrenzt die reguläre Übernahme durch ShapeMyGym. Ein rechtzeitig übernommenes Zertifikat bleibt bis zu seinem eigenen Ablauf oder bis zum nächsten Wechsel gültig. Übergaben und private Schlüssel sind kopierbar. Der Ablauf einer Vormerkung löscht bereits verteilte Dateien nicht. Frühere Profilordner bleiben auf dem Gerät erhalten. Die Benutzerkonten und Datenträger des Betriebssystems müssen geschützt sein. Bei Verlust ist ein vollständiger Wechsel besonders für die Kontrollstelle erforderlich.

## Starter 59

Ohne Parameter zeigt **59_Profilwechsel.cmd** den aktuellen und den vorgemerkten Stand an. Die im Browser angezeigte Generation identifiziert den Zertifikatssatz. Für einen Befehl die Wechselkennung aus dem Feld `id` verwenden. Der Aufruf mit `--commit` setzt den eingegebenen Plan nach dem Stopp verbindlich ein. Zum Verwerfen vor dem Wechsel stattdessen `--cancel KENNUNG` aufrufen. Bei einer eigenen Datenablage jeweils `--root ORDNER` ergänzen.

~~~sh
sh linux-python.sh -B wechsel320.py --status
sh linux-python.sh -B wechsel320.py --prepare 24
~~~

Nach der Verteilung über Starter 49 und dem Stopp der Zentrale

~~~sh
sh linux-python.sh -B wechsel320.py --commit KENNUNG
~~~

Unter Windows dieselben Optionen an Starter 59 übergeben. Ein erfolgreicher Aufruf endet mit 0. Bei einem Fehler oder einer unvollständigen Vormerkung meldet die Statusabfrage 2. Der Stand `due` bezeichnet einen fälligen Wechsel. Für die Dienstbereitschaft die separate Prüfung der Zentrale verwenden.

## Technische Prüfung

Zwölf Wechseltests prüfen beide Standorte, den getrennten Prüfplatz, alte App-Sitzungen, fehlende Freigaben, Vorverteilung im laufenden Verbund, Fristgrenzen, geänderte Konfiguration, gleichzeitige oder spätere Alt-Exporte und beschädigte Profile. Die Wiederanlaufprobe unterbricht alle vier Umbenennungen einzeln. Eine weitere Probe stoppt die lokale Aktivierung nach der Speicherung und vor dem Entfernen der Vormerkung.

~~~sh
sh linux-python.sh -B -m unittest -v tests.test_wechsel320
python3 -B -m unittest -v tests.test_wechsel320
~~~

Die Browserprobe auf Linux verwendet 320, 390, 768 und 1440 Pixel Breite. Sie umfasst Vorbereitung, verdeckte Dateiübergabe mit Testdaten, Ablehnung vor dem Wechsel, Übernahme und Verwerfen. Zwei physische Rechner, ein echter Stromausfall, die Bedienung auf Windows und die Aufbewahrung auf einem zweiten Medium bleiben eigenständige Abnahmen.
