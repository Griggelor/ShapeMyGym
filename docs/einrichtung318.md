# ShapeMyGym 3.18 · Zentrale einrichten

**Erster Versuch auf einem Rechner.** Das Paket für Windows 11 x64 oder Linux x64 vollständig in einen neuen, privaten Ordner entpacken. Dieses Paket ist für erfundene Testdaten vorgesehen. Die Einrichtung ändert keine Firewall, installiert keine Dienste und veröffentlicht keine Internetadresse.

## Die ersten fünf Schritte

1. **49_Einrichtung.cmd** oder **sh Einrichtung.sh** öffnet die lokale Einrichtung für höchstens 30 Minuten. Die Adresse im Browser enthält zunächst einen privaten Startcode. Das Konsolenfenster offen lassen. Die Einrichtung gehört auf ein geschütztes Betriebssystemkonto der Leitung.
2. **Nur dieser Rechner** belassen. **Einstellungen prüfen** testet die lokale Adressbindung, beide Ports, die verfügbare Sicherungsfunktion und mindestens 256 MiB freien Speicher. Die laufende Zentrale muss für diese Prüfung und für Konfigurationsänderungen gestoppt sein. Für den ersten Versuch den automatischen Neustart ausgeschaltet lassen.
3. **Speichern** erzeugt im eigenen Ordner `daten/Zentrale318` die Konfiguration, zwei Teamprofile und ein Profil für die Kontrollstelle. Die Einstellungen anderer Versionen bleiben getrennt. Zurücksetzen durch Löschen einzelner Profilteile wird nicht unterstützt.
4. **Zentrale starten** beendet die Einrichtung und öffnet die Verwaltung und den Alarmempfänger. Das Konto **admin** mit eigenem Kennwort einrichten. Für den nächsten Start direkt **50_Zentrale.cmd** oder **sh Zentrale.sh** verwenden. Bei einer eigenen Datenablage überall dieselbe Option `--root` angeben.
5. Mit **50f_Kontrolle.cmd** den lokalen Prüfplatz öffnen. In der Verwaltung unter **Serverstatus** die vier Dienste, den Prüfplatz und die Wiederherstellung kontrollieren. Für die Standorte zunächst Nord und dann Sued ausprobieren. Die Konsolen einzeln mit Strg+C beenden.

Beim regulären Start kontrolliert die Zentrale die gespeicherten Werte, Gültigkeit und Zuordnung der Zertifikate, freie lokale Ports, die Sicherungsfunktion und den Speicher. Sind diese Prüfungen nicht erfolgreich, den Platz und das Profil kontrollieren. Ein freier Port allein bestätigt keine funktionierende Gegenstelle. Die Datenbanken und Firmenschnittstellen arbeiten mit Testpartnern. Echte Zahlungen, Türöffnungen und externe Meldungen sind nicht Bestandteil dieser Übung.

| Ziel | Windows | Linux im ShapeMyGym-Ordner |
|---|---|---|
| Einrichtung und Ausgabe | 49_Einrichtung.cmd | `sh Einrichtung.sh` |
| Gespeicherte Zentrale | 50_Zentrale.cmd | `sh Zentrale.sh` |
| Verwaltung wieder öffnen | 50a_Verwaltung.cmd | `sh Zentrale.sh --again Manager` |
| Alarmempfänger wieder öffnen | 50b_Alarm.cmd | `sh Zentrale.sh --again Alarm` |
| Lokaler Teamplatz | 50c_Team.cmd | `sh Zentrale.sh --join Team-01` |
| Leser für Nord | 50d_Leser_Nord.cmd | `sh Zentrale.sh --reader Nord` |
| Leser für Sued | 50e_Leser_Sued.cmd | `sh Zentrale.sh --reader Sued` |
| Lokaler Prüfplatz | 50f_Kontrolle.cmd | `sh Zentrale.sh --join Kontrolle` |
| Übernommenes Gerät | 51_Geraet.cmd | `sh Geraet.sh` |
| Geführte Notfallhilfe | 52_Notfall.cmd | `sh linux-python.sh -B notfall318.py --assist` |
| Unabhängige Verbundprobe | 53_Verbundprobe.cmd | `sh linux-python.sh -B scripts/verbundprobe318.py` |
| Zertifikate anzeigen | 54_Zertifikate.cmd | `sh Zentrale.sh --status` |

Mit Optionen öffnet `sh Zentrale.sh` nur auf ausdrückliche Anforderung die beiden Browserfenster. Dazu `--open` ergänzen. `--local-init` erstellt eine fehlende lokale Standardkonfiguration und startet den headless Testbetrieb. Ein vorhandenes Netzprofil wird dabei abgewiesen.

## Zwei oder drei Rechner verbinden

Einen zweiten Rechner nur im vorgesehenen privaten Testnetz einsetzen. Unter **Privates Netz** die tatsächliche Serveradresse sowie die einzelnen freigegebenen Geräteadressen eintragen. Im Beispielbild sind beide Adressen absichtlich nur auf dem Testrechner erreichbar. Die [Netzanleitung](netz318.md) zeigt eine Zuordnung für mehrere Rechner. Die maximale Liste von acht IP-Adressen ist eine Zugangsbeschränkung. Pro Testzentrale sind zwei unterschiedliche Teamgeräte und eine Kontrollstelle vorgesehen.

**An der Zentrale.** Mit Starter 49 nach dem Speichern oder bei laufender Zentrale **Profil ausgeben** wählen. Nur für das jeweilige Gerät eine Datei erzeugen. Den Link **Verschlüsselte Datei speichern** verwenden. Das Profil enthält das Ziel, die Portnummer, ein Clientzertifikat mit privatem Schlüssel, das zugehörige Ausstellerzertifikat und die Kennung des Serverzertifikats. Die Verschlüsselung verwendet den vorhandenen AES-GCM-Anbieter und einen zufälligen Schlüssel pro Export. Die .studioprofil-Datei und den 43-stelligen Übergabecode auf getrennten privaten Wegen übermitteln. Bei Verlassen der Ansicht wird der angezeigte Code entfernt. Bei Verlust einen neuen Export anlegen.

**Am Zielgerät.** Auf einer frischen Kopie ohne Serverdaten mit Starter 49 **Gerät verbinden** wählen. Übergabedatei und Code einlesen. Aufgabe, Zieladresse und Gerätekennung direkt mit der Leitung vergleichen. Bei Wechsel zuerst das bisherige Fenster und den zugehörigen Prozess schließen. **Profil übernehmen** legt im privaten Geräteordner `daten/Geraete318` eine lokale Zuordnung an. Starter 51 öffnet das zugeordnete Gerät. Bei mehreren übernommenen Profilen über die angezeigte Nummer auswählen. Der Aufruf `sh Geraet.sh --device Kontrolle --headless` startet die Überwachung ohne Browser.

**Im Manager.** Teamplätze benötigen eine Freigabe für ein persönliches Konto und einen Standort. In **Serverstatus → Geräte verwalten** die vollständige Kennung vergleichen und die Dauer wählen. Nach der Anmeldung einen Vorgang in Nord und die getrennten Berechtigungen in Sued prüfen. Der Prüfplatz erhält nur technische Zustände. Für einen Ausfallversuch eine Person am Prüfplatz vorsehen. Eine technische Empfangsbestätigung informiert keine externe Bereitschaft.

**Wichtig bei Verlust.** Die Datei samt Code ist bis zum Ablauf oder Austausch wiederverwendbar. Ein neuer Export desselben Profils sperrt frühere Kopien nicht. Verlorene Teamfreigaben sofort widerrufen. Den [Zertifikatswechsel](erneuerung318.md) veranlassen, Geräte neu zuordnen und die alten Kopien geschützt entsorgen. Frühere Geräteordner bleiben für die Kontrolle des bisherigen Stands erhalten. Die Kontrollstelle verwahrt ihre lokale Historie je Gerätekennung. Den offenen Störungsstand vor einem Wechsel dokumentieren und abgleichen.

## Wartung, Sicherung und Ersatz

Die Zertifikate gelten standardmäßig 14 Tage. Ab drei Tagen Restlaufzeit erfolgt die Erneuerung beim Speichern oder zum nächsten Start. Mit bewusst aktiviertem Wartungsfenster darf der laufende Verbund zusätzlich zwischen 03:00 und 03:15 Uhr Berliner Zeit zum Wechsel neu starten. Dabei werden bestehende Sitzungen beendet. **Vor Aktivierung eine betreute Schicht für die erneute Geräteausgabe und Freigabe einplanen.** Ohne freigegebenen Neustart rechtzeitig einen manuellen Stopp einplanen. Bei weniger als einem vollen Tag Restlaufzeit meldet die technische Kontrolle eine Störung.

Die [Zweitkopie](archiv317.md) mit dem richtigen Serverordner einrichten. Die ältere Standardvorgabe des Starters 48 zeigt auf 3.17. **Für 3.18 beim Zuordnen und Kopieren immer `--root` mitgeben.** Ein bereits bestehendes, leeres privates Ziel auf einem geeigneten zweiten Medium wählen. Beim Start mit Zweitziel die Option `--mirror` bei jedem Aufruf wieder angeben. Zum Beispiel im entpackten ShapeMyGym-Ordner nach Einrichtung und geordnetem Stopp unter Windows

~~~bat
48_Zweitkopie.cmd --root "daten\Zentrale318" --target "E:\ShapeMyGym-Archive" --bind
50_Zentrale.cmd --mirror "E:\ShapeMyGym-Archive"
~~~

Unter Linux mit dem passenden Ziel

~~~sh
sh linux-python.sh -B archiv317.py --root daten/Zentrale318 --target /mnt/shapemygym-zweitkopie/Archive --bind
sh Zentrale.sh --open --mirror /mnt/shapemygym-zweitkopie/Archive
~~~

Die Dateien `profil.id` und `server.key` getrennt vom Archiv schützen. Die technische Probe unter **Serverstatus** arbeitet mit der lokalen Sicherung. Ein vollständiger [Notfallwechsel](notfall318.md) benötigt eine gesonderte Prüfung der tatsächlich verfügbaren Zweitkopie, eine Freigabe und einen neuen privaten Zielordner. Die ursprüngliche Zentrale ausgeschaltet lassen. Den ursprünglichen Schlüssel und den Ersatzschlüssel getrennt zuordnen. Eine automatische Zusammenführung beider Stände ist ausgeschlossen.

## Dienstvorlagen für Linux

Unter `deploy/betrieb318` liegen zwei getrennte systemd-Vorlagen für ein Paket in `/opt/shapemygym`. Die Vorlagen installieren keine Dienste. Die Zentrale mit dem vorgesehenen Konto shapemygym und `sh Einrichtung.sh --root /var/lib/shapemygym318` vorbereiten. Für das Konto shapemygymcontrol auf dem Prüfgerät `sh Einrichtung.sh --devices /var/lib/kontrolle318` verwenden. Die jeweiligen privaten Ordner vorab mit den passenden Eigentümern und Rechten 0700 bereitstellen. Die Dienste erst nach geordnetem Beenden der manuellen Prozesse einsetzen.

Beide Vorlagen beschränken die Verbindung zunächst auf localhost. Im freigegebenen Netzmodus muss die zuständige Administration zusätzlich genau die vorgesehenen Adressen unter IPAddressAllow und die gewählten Ports in der Testumgebung zulassen. Das optionale Beispiel für den zweiten Datenträger verlangt die vorherige Zuordnung des richtigen Zielordners. Start als Systemdienst, Wiederanlauf nach Rechnerneustart und Beobachtung von einem physischen Zweitrechner bleiben offen.

## Was die Verbundprobe zeigt

Starter 53 verwendet ausschließlich temporäre Testordner und getrennte lokale Adressen. Er prüft zwei Durchläufe mit verschlüsselter Geräteübergabe und bestätigter Anmeldung, sperrt den Zugriff des nördlichen Geräts auf Sued, wechselt die Zertifikate und stellt die Zentrale nach Freigabe in einem frischen Verzeichnis wieder her. Die beiden ursprünglichen Fälle müssen genau einmal vorhanden sein. Das Testprogramm prüft den neuen Sicherungsschlüssel, die Ablehnung alter Sitzungen und die unveränderte ursprüngliche Datenbank.

**47_Dauertest_72h.cmd** bleibt der synthetische Dauertest des Verbunds aus 3.17. Eine dreitägige Prüfung der neuen Rechnerverbindung und die tatsächliche Abnahme vor Ort fehlen weiterhin.

## 72 Stunden am tatsächlichen Prüfplatz beobachten

Die **55_Netztest_72h.cmd** läuft auf dem Rechner der unabhängigen Kontrollstelle. Die Zentrale mit 50 und die übernommene Kontrollstelle mit 51 starten. Auf zwei erfolgreiche Verbindungsprüfungen warten. Die Konsole von 55 und den Prüfplatz durchlaufen lassen. Der Test benötigt keine Verwaltungsanmeldung. Er führt keine Aktionen im Studio aus. Bei einer offenen Störung, geänderter Störungshistorie, Unterbrechung des Beobachters oder Verlust des überprüften Zustands wird der Versuch abgebrochen. Die regelmäßige Beobachtung erfolgt ungefähr alle zwei Sekunden und das dauerhafte Protokoll ungefähr alle 30 Sekunden. Während der Messung weder Kopplung noch Geräteprofil ändern. Ein Zertifikatswechsel erfordert eine neue Messung.

Die Berichte liegen unter `daten/Netzproben318`. Bei einem abweichenden Geräteordner auch beim Test `--devices` angeben. Für die spätere Prüfung den tatsächlichen Dateinamen einsetzen.

~~~bat
55_Netztest_72h.cmd --read "daten\Netzproben318\DATEINAME.jsonl"
~~~

~~~sh
sh linux-python.sh -B scripts/netzprobe318.py
sh linux-python.sh -B scripts/netzprobe318.py --read "daten/Netzproben318/DATEINAME.jsonl"
~~~

Nur bei `passed` und `continuous72h` jeweils gleich `true` ist der aufgezeichnete 72-Stunden-Versuch abgeschlossen. Ein Kurztest mit `--seconds 65` prüft die Funktion. Der Bericht bestätigt beobachtete Prüfzustände und hat keinen Manipulationsschutz. Kurze Ereignisse zwischen Stichproben können unbemerkt bleiben. Die Beobachtung kann nicht feststellen, ob die Rechner physisch getrennt sind oder ob Hilfe eingetroffen ist. Die tatsächliche Aufstellung, Person und Reaktion bei einem begleiteten Ausfallversuch separat dokumentieren.
