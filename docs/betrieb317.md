# ShapeMyGym 3.17 · Ausfälle erkennen und Sicherungen prüfen

**Lokale Testversion für Nord und Sued.** Die Leitung sieht im Manager pro Dienst die Anzahl der Neustarts und den aktuellen Prüfstand. Der gesonderte Prüfplatz behält bei einem Serverstopp den Überblick. Das Rückspiel startet einen isolierten Testmanager mit den beiden gesicherten Standorten. Es gibt keinen automatischen Austausch der Arbeitsdaten.

## In fünf Minuten ausprobieren

1. Komplettes ZIP neu und privat entpacken. **43_Betrieb.cmd** unter Windows 11 x64 oder **sh Leitstelle.sh** unter Linux x64 öffnen. Ein Kennwort für admin einrichten. Nur Testdaten verwenden. Das Startfenster offen lassen. Das neue Profil `daten/Betrieb317` liest keine Daten aus 3.15 oder 3.16 ein.
2. In Nord als Leitung **Serverstatus → Betriebsprüfung** öffnen. Nach den ersten Sekunden sollten Verwaltung, Alarmempfänger und beide Leser laufen. Die erste Sicherung nach der Einrichtung löst eine Probe aus. Die Kontrollstelle braucht einen separaten Start. Die Zweitkopie ist optional.
3. **44_Kontrollstelle.cmd** öffnen, den Ton auf Wunsch einschalten und die Verbindung abwarten. Für die Linux-Befehle und die Überwachung von einem zweiten Rechner die [Kontrollstelle](monitor317.md) aufrufen.
4. Eine Testmeldung in Nord anlegen und den Unterschied in Sued prüfen. Unter **Serverstatus → Jetzt sichern** den neuen Stand anfordern. Zwischen manuellen Anforderungen mindestens 30 Sekunden warten. Unter **Prüfdetails** Zeitpunkt, Ergebnis und etwaige Warnungen vergleichen.
5. Mit **Strg+C** den Server in seiner Konsole beenden. Im Kontrollfenster die Störung abwarten, den Empfang bestätigen und 43 erneut starten. Die Bestätigung dokumentiert die Kenntnisnahme. Erst zwei erfolgreiche Proben in Folge geben Entwarnung. Die Kontrollstelle anschließend separat mit Strg+C beenden.

Die [Prozessaufsicht](aufsicht317.md) startet nur einen ausgefallenen Dienst neu. Nach drei Versuchen in fünf Minuten ist eine manuelle Prüfung nötig. Bei einem Managerneustart neu anmelden. Der Alarmempfänger und die Kontrollstelle haben eigene Aufgaben. Der Empfänger führt den Fallablauf des Servers fort. Die Kontrollstelle kann ein fehlendes Serversignal selbständig erkennen. Beide laufen in der lokalen Übung auf demselben Rechner.

## Sicherungen beurteilen

Der Verbund sichert bei der Einrichtung und im Regelfall alle 15 Minuten. Der Prüfprozess reagiert auf geänderte Archive und wiederholt die Prüfung spätestens nach einer Stunde bei freiem Prüfprozess. Die Wiederherstellung und gegebenenfalls das Kopieren laufen nacheinander in eigenen Hilfsprozessen. Die Leitung kann den Bericht im Browser lesen. Bei mehr als 75 Minuten alten Prüfberichten, einem Rückfall auf einen älteren Stand, fehlerhaften Berichten oder einem ausgefallenen zugeordneten Kopierziel wird eine Prüfung fällig. Ein leerer Prüfstand ist nur vor der Einrichtung des Leitungskontos und ohne bereits erfolgreichen Parallelbericht zulässig. Die Anzeige trennt das Alter des Berichts vom Alter des geprüften Stands. Bei einem regulären Sicherungsintervall von 15 Minuten darf dieser Stand höchstens 30 Minuten alt sein. Das gilt getrennt für Quelle und zugeordnetes Zweitziel. Ein gerade erzeugter Bericht über ein zu altes Archiv lässt die Störung bestehen.

Eine vor der Einrichtung gestartete Leerprobe kann erst nach dem Anlegen des Leitungskontos enden. Sobald die Wiederholungsprobe mit einem gültigen, aktuellen Bericht über die erste echte Sicherung gelingt, hebt der Prüfprozess die Fehlermeldung für diese Aufgabe auf. Ein Fehler der Zweitkopie bleibt davon unabhängig. Die Kontrollstelle übernimmt den neuen Stand beim nächsten Abruf.

- **45_Rueckspiel_pruefen.cmd** prüft die Sicherungen auch auf Anforderung. [Rückspiel und Ersatzordner](rueckspiel317.md) beschreiben den Ablauf von einem zweiten Medium aus. Der aktive Bestand bleibt unverändert. Welche Änderungen nachzuholen sind, muss die Leitung vor einem Wechsel prüfen.
- **48_Zweitkopie.cmd** dient zum einmaligen Zuordnen und zum manuellen Kopieren. [Medium und Bindung](archiv317.md) erklären die Parameter. Schlüssel und Profilkennung getrennt sichern. Die Prüfung des lokalen Bestands ersetzt keinen Start aus der Zweitkopie.

## Ausfallversuch und Bericht

**46_Betriebsprobe.cmd** fährt einen eigenen temporären Verbund mit unabhängiger Kontrollstelle herunter, startet ihn erneut und prüft je einen offenen Fall in Nord und Sued nach der Wiederherstellung aus dem zweiten Ordner. **47_Dauertest_72h.cmd** startet einen eigenen Verbund in Echtzeit mit Wegwerfdaten. Rechner und Konsole müssen durchlaufen. Energiesparpausen, Unterbrechungen oder Neustarts können die Probe ungültig machen. Ein fehlender Abschluss bedeutet, dass der Nachweis aussteht.

~~~sh
sh linux-python.sh -B scripts/betriebsprobe317.py
sh linux-python.sh -B scripts/aufsichtprobe317.py --haenger
sh linux-python.sh -B scripts/dauerlauf317.py --hours 72
sh linux-python.sh -B scripts/dauerlauf317.py --read "daten/Pruefungen317/DATEINAME.jsonl"
~~~

Unter Windows lässt sich der gespeicherte Bericht im ShapeMyGym-Ordner so prüfen. DATEINAME durch den wirklichen Namen der Datei ersetzen.

~~~bat
runtime\python.exe -X utf8 -B scripts\dauerlauf317.py --read "daten\Pruefungen317\DATEINAME.jsonl"
~~~

Die lokale Datei enthält etwa alle 30 Sekunden einen Eintrag. Geprüft werden beide Standorte, Alarmwege im Testverbund, Sicherungsstatus, der getrennte Prüfprozess, Prüfberichte und Neustarts. Erst `passed: true` **und** `continuous72h: true` belegen in diesem Protokoll den vollständigen Lauf. Die Auswertung prüft Reihenfolge, Dauer und Lücken. Die lokale Datei hat keinen Manipulationsschutz. Der kurze Lauf mit `--seconds 91` prüft nur das Verfahren. Ein separater Test mit erzeugten Zeitstempeln prüft die Berichtsauswertung. Keiner davon zählt als dreitägiger Betrieb.

## Linux als Dienst vorbereiten

Die Vorlagen unter `deploy/betrieb317` sind für getrennte Testrechner gedacht. Das Paket liegt unter `/opt/shapemygym`, der Dienst verwendet ein eigenes Konto mit Schreibrecht nur im jeweiligen privaten Zustandspfad. Für shapemygym317 ist das `/var/lib/shapemygym317`, für kontrolle317 `/var/lib/kontrolle317`. Im Beispiel liegt das übertragene Prüfprofil der Kontrollstelle in `/var/lib/kontrolle317/Geraet`. Die Vorlagen öffnen keine Browser. Zum Einrichten am Server als dasselbe Testkonto im lokalen Desktop aus dem Paket `sh Leitstelle.sh --root /var/lib/shapemygym317 --again Manager` ausführen. Für die Kontrollstelle den Parameter `--open-only` mit ihrem eigenen Pfad verwenden.

Beide Dienste erreichen nur lokale Anschlüsse. Für den getrennten Test muss ein freigegebener Tunnel außerhalb der Dienste bestehen. Team und Kontrollstelle verwenden unterschiedliche Testzertifikate mit standardmäßig sieben Tagen Laufzeit. Vor dem Ablauf Wechsel einplanen. Den optionalen Zusatz für die Zweitkopie nur nach Zuordnung des tatsächlichen Mediums verwenden. Ein fehlendes Medium soll den Serverstart weiter zulassen. Die Vorlagen wurden auf Syntax geprüft. Installation, Betrieb nach Rechnerneustart und Ausfall der realen Verbindung stehen aus.

## Stand der Abnahme

Kein Test öffnet eine echte Tür, verschickt externe Meldungen oder löst Zahlungen aus. Für einen unbesetzten Betrieb fehlen insbesondere ein durchgehender Lauf, die getrennte Gegenstelle samt menschlicher Reaktion, das Rückspiel auf unabhängiger Hardware, die native Windows-Abnahme, echte Türtests und der freigegebene Monatsvergleich. Virtuagym bleibt führend.
