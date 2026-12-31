# ShapeMyGym 3.20 · Zentrale nach einem Ausfall wieder starten

**Für eine bereits eingerichtete Testzentrale** unter Windows 11 x64 den Starter **60_Wiederanlauf.cmd** öffnen. Unter Linux x64 im entpackten ShapeMyGym-Ordner ausführen.

```sh
sh linux-python.sh -B zentrale318.py --resume-only
```

Der Start erwartet dasselbe private Profil wie bisher. Standardmäßig liegt es unter `daten/Zentrale318`. Bei einem anderen Verzeichnis allen Aufrufen denselben Parameter `--root` mitgeben. Den Start nur einmal ausführen und das Fenster offen lassen. Die Verwaltung lässt sich über **50a** erneut öffnen. Die Anmeldungen aus der vorherigen Sitzung sind ungültig.

## Vor dem ersten automatischen Start

1. **49_Einrichtung.cmd** oder **sh Einrichtung.sh** öffnen. Zentrale und private Testprofile [einrichten](einrichtung318.md). Den ersten Start mit **50_Zentrale.cmd** oder **sh Zentrale.sh** durchführen und die Studioleitung anlegen.
2. Unter **Serverstatus** die vier Dienste, eine frische Sicherung, die Rückspielprobe und den unabhängigen Prüfplatz kontrollieren. Den Sicherungsschlüssel getrennt verwahren. Für das optionale Zweitziel die [Zuordnung des Mediums](archiv317.md) prüfen.
3. Den Testbetrieb mit **Strg+C** beenden. Erst dann den Wiederanlauf proben. Bei einem ungeklärten Bestand, verlorenen Dateien oder einem abweichenden Datenträger die [Notfallhilfe](notfall318.md) verwenden. Keine Ersatzdateien unter dem ursprünglichen Namen anlegen.

## Bereitschaft überprüfen

Nach dem Wiederanlauf im Manager **Serverstatus → Betriebsprüfung** öffnen. Die Konsole kann den Stand auch ohne Anmeldung prüfen. In einem zweiten Fenster unter Linux den folgenden Aufruf verwenden.

```sh
sh linux-python.sh -B zentrale318.py --check
```

Unter Windows gilt der entsprechende Paketaufruf.

```bat
runtime\python.exe -X utf8 -B zentrale318.py --check
```

Die Prüfung liefert bei Bereitschaft den Rückgabewert 0. Bei ausstehender oder fehlender Bereitschaft ist der Wert 1, bei einer ungültigen Einrichtung oder einem unzulässigen Aufruf 2. Die Statusdaten sind für die technische Prüfung bestimmt und enthalten keine Anmeldewerte, Adressen oder Pfade. `--status` bleibt die Auskunft über die Zertifikate.

| Prüfung | Was muss vorliegen? |
| --- | --- |
| Zentrale | Aktuelles Programm- und Zertifikatssignal der gestarteten Zentrale |
| Verwaltung | Erfolgreiche Antwort der lokalen Verwaltung auf die Bereitschaftsprüfung, einschließlich erstem Sicherungslauf |
| Aufsicht | Aktuelle, gesunde Meldung für Verwaltung, Alarmempfänger, Nord und Sued |
| Sicherungsbetrieb | Laufende Überwachung der Rückspielprobe und eines konfigurierten Zweitziels ohne gemeldeten Fehler |
| Prüfdienst | Lokaler Meldedienst für die unabhängige Kontrollstelle sendet Lebenszeichen |
| Bestand | Vorhandene Profilkennung, Sicherungsschlüssel, aktive Sicherung, beide Datenbanken, Alarmjournal und passende Konfiguration |

Ein aktueller Startbericht gilt zwölf Sekunden. Die Zentrale prüft den Manager selbst. Die Oberfläche liest nur die lokalen Meldungen, der Konsolenaufruf prüft zusätzlich die aktuelle Antwort des Managers. Ein fehlender oder veralteter Bericht kann keine Bereitschaft bestätigen.

Die unabhängige Kontrollstelle darf sich später verbinden. **Den letzten Kontakt und die Entwarnung auf dem zweiten Gerät gesondert prüfen.** Bei einem unterbrochenen Zutritt den letzten Scan und den tatsächlichen Türkontakt klären. Vor einer erneuten Buchung die Beleglage prüfen. Nord und Sued jeweils einzeln kontrollieren.

## Was passiert bei Fehlern?

- **Doppelstart oder noch belegter Anschluss.** Ein bereits laufender Verbund behält seine Sperre. Sind Anschlüsse beim Booten vorübergehend belegt, fehlt die konfigurierte Adresse oder laufen alte Sperren der Kinder aus, wartet der Wiederanlauf standardmäßig bis zu 60 Sekunden. Mit `--wait-seconds 0` entfällt das Warten. Höchstens 180 Sekunden sind möglich. Die ersten Abstände betragen eine, zwei und vier Sekunden, danach höchstens fünf Sekunden.
- **Bestand fehlt oder gehört zu einer anderen Zentrale.** Der Wiederanlauf erwartet eine aktive Studioleitung, intakte Datenbanken und ein vorhandenes Alarmjournal. Er prüft den Schlüssel gegen die bis zu zwölf letzten lokalen Archive in der Reihenfolge der Dateinamen. Eine frühere lesbare Sicherung mit passender Profilkennung genügt für den Schlüsselnachweis. Die laufende Datenbank bleibt maßgeblich. Eine Rücksicherung erfordert weiterhin die ausdrückliche Entscheidung der Studioleitung.
- **Zertifikate sind bald fällig.** Beim automatischen Kaltstart bleiben die noch gültigen Profile erhalten. Ein bereits begonnener Wechsel kann anhand seines Journals beendet werden. Bei ungültigen oder abgelaufenen Profilen bleibt der Start gesperrt. Die bestätigte Wartung und die Geräteübernahme separat planen.
- **Ein Leser fällt aus.** Die [Prozessaufsicht](aufsicht317.md) behandelt die betroffene Komponente einzeln. Eine Sperre in Nord soll keinen Neustart des funktionierenden Lesers in Sued auslösen. Über den Wiederanlauf wird keine Zahlung, Türfreigabe oder Alarmquittierung ausgelöst.

## Dienstvorlagen für einen späteren Linux-Test

Die [Zentrale](../deploy/betrieb320/shapemygym320.service) und die [Kontrollstelle](../deploy/betrieb320/kontrolle320.service) verwenden getrennte Konten und bereits eingerichtete private Verzeichnisse. Die Vorlagen erwarten das Paket in `/opt/shapemygym`, das Profil der Zentrale unter `/var/lib/shapemygym318` und das der Kontrollstelle unter `/var/lib/kontrolle318`. Der jeweilige Benutzer muss Eigentümer des zugehörigen privaten Ordners mit Rechten 0700 sein. Für den Kontrollplatz zuerst das Geräteprofil mit 49 übernehmen und mit 51 prüfen. Die Vorlagen und der Starter installieren keinen Dienst. Für dieselben Profile darf jeweils nur ein Starter oder Dienst zuständig sein.

Die Netzwerkfreigabe ist auf localhost begrenzt. Die freigegebenen Adressen der Gegenstellen müssen für einen Versuch auf getrennten Rechnern auch in der Dienstumgebung zugelassen werden. Die [optionale Zweitkopie](../deploy/betrieb320/zweitkopie.conf.example) setzt das vorab zugeordnete Medium und dessen richtigen Einhängepunkt voraus.

Die Zentrale sendet `READY=1` nach erfolgreicher lokaler Prüfung. Der Watchdog überwacht den Fortschritt von Hauptschleife, Prozessaufsicht, Sicherungsüberwachung und Prüfdienst. Bei Ausfall eines einzelnen Lesers kann die Aufsicht weiterarbeiten, während `--check` eine Störung meldet. Der Kontrollplatz meldet seine eigene Bereitschaft nach einer aufgezeichneten Beobachtung. So kann er auch den Ausfall der Zentrale erfassen. Beim geordneten Ende wird `STOPPING=1` gemeldet. Die Zentrale hat 300 Sekunden Startzeit und 180 Sekunden Watchdog-Frist, die Kontrollstelle 60 und 30 Sekunden. Mehr als vier Starts in zehn Minuten werden begrenzt. Konfigurationsfehler mit Rückgabewert 2 erfordern eine Prüfung.

## Prüfgrenzen

Die [Wiederanlauftests](../tests/test_anlauf320.py) nutzen ausschließlich temporäre Testbestände. Die Prozessprobe beendet die übergeordnete Zentrale abrupt und startet sie erneut. Sie vergleicht beide Fälle und die Zertifikatsgeneration, prüft die Ablehnung alter Anmeldungen und verbindet die Kontrollstelle erst danach.

```sh
sh linux-python.sh -B -m unittest -v tests.test_anlauf320
systemd-analyze verify deploy/betrieb320/*.service
```

Die Linux-Vorlagen wurden syntaktisch geprüft. Das Versenden der systemd-Meldungen wurde mit einem Testempfänger im Programm geprüft. Die Entwicklungsumgebung sperrt lokale Unix-Datagrammsockets. Ein echter systemd-Empfang, ein Rechnerneustart, ein Stromausfall, die native Windows-Abnahme und ein mehrtägiger Betrieb auf getrennten Rechnern stehen aus.
