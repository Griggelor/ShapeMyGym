# ShapeMyGym 3.17 · Unabhängige Kontrollstelle

**Die Kontrollstelle kann einen Ausfall der gesamten Gegenseite erkennen.** Sie führt die Prüfungen, die Uhr und die Störungshistorie in einem eigenen Prozess und einem eigenen Ordner. Auf einem zweiten Rechner kann dieser Prozess weiterlaufen, wenn der Server ausfällt. Für die lokale Übung laufen beide Seiten auf demselben Rechner. Ein Stromausfall dieses Rechners würde dann auch die Kontrollstelle beenden.

## Die erste Probe

1. Den Testbetrieb mit **43_Betrieb.cmd** öffnen. In der Verwaltung unter **Serverstatus** die Dienste abwarten. Der Prüfdienst wird zusammen mit dem Verbund gestartet. Die Kontrollstelle läuft separat.
2. **44_Kontrollstelle.cmd** öffnen. Nach den ersten erfolgreichen Prüfungen erscheint **Verbund bereit**. Bei Bedarf **Ton einschalten** drücken. Das Alarmfenster des Servers und die Kontrollstelle haben unabhängige Tonschalter.
3. Das Fenster der Kontrollstelle geöffnet lassen. Für einen Ausfallversuch ausschließlich im entbehrlichen Testverbund **Strg+C** in der Konsole von Starter 43 drücken. Ohne erreichbaren Prüfdienst erscheint nach drei fehlgeschlagenen Proben **Prüfdienst nicht erreichbar**. Serverrechner, Prüfdienst und Verbindungsweg separat prüfen. Die Anzeige kann die Ursachen dieser Unterbrechung nicht unterscheiden.
4. **Empfang bestätigen** drücken. Die Störung bleibt offen. Der Ton am Prüfplatz verstummt. Den Prozess der Kontrollstelle beenden und mit Starter 44 erneut starten. Die Bestätigung muss weiterhin sichtbar sein.
5. Starter 43 erneut öffnen. Sobald der Dienst stabil ist, schließt die Kontrollstelle die Störung automatisch. Unter **Behobene Störungen** stehen die Zeitpunkte für Erkennung, Bestätigung und Entwarnung. Mit **44a_Kontrollstelle_oeffnen.cmd** ein geschlossenes Fenster der laufenden Kontrollstelle erneut öffnen.

Unter Linux x64 die ersten beiden Aufrufe im entpackten ShapeMyGym-Ordner in eigenen Terminals starten. Die letzten beiden Aufrufe prüfen oder öffnen die laufende Kontrollstelle.

~~~sh
sh linux-python.sh -B betrieb317.py --open
sh linux-python.sh -B monitor317.py --root daten/Kontrollstelle317 --profile daten/Betrieb317/Pruefprofile/Team-01 --open
sh linux-python.sh -B monitor317.py --root daten/Kontrollstelle317 --check
sh linux-python.sh -B monitor317.py --root daten/Kontrollstelle317 --open-only
~~~

Bei `--check` bedeutet Code 0 eine erfolgreiche letzte Probe ohne offene Störung. Code 1 verlangt eine Prüfung. Code 2 meldet einen Fehler beim Zugriff oder Aufruf. Das Beenden der Kontrollstelle erfolgt mit **Strg+C** in ihrer eigenen Konsole.

## Einordnung einer Störung

| Anzeige | Was zu prüfen ist |
|---|---|
| Prüfdienst nicht erreichbar | Stromversorgung und Verbindung der beiden Rechner, Ende des freigegebenen Tunnels, laufender Prüfdienst |
| Zertifikat oder Freigabe prüfen | Gültigkeit beider Prüfprofile, Gerätezuordnung, Uhrzeiten und Zielport |
| Unerwartete Antwort | Port und Version des antwortenden Dienstes |
| Signal vom Alarmempfänger fehlt | Der lokale Alarmempfänger fehlt, ist gestört oder liefert keinen frischen Prüfstand. Den lokalen Alarmweg kontrollieren. |
| Manager nicht erreichbar | Der Alarmempfänger meldet, dass der Manager aus seinem eigenen Netzbereich nicht erreichbar ist. |
| Testverbund meldet eine Störung | Im Serverstatus Prozesse, Leser, Datensicherung, Speicherplatz und Alarmweg prüfen. Wenn eine Prozessaufsicht aktiv ist, muss sie aktuell sein und jeder Dienst laufen. |
| Kein aktueller Prüfstand | Das Browserfenster erreicht die eigene Kontrollstelle nicht. Den lokalen Prüfprozess und den privaten Datenordner kontrollieren. |

Zwischen zwei Prüfungen liegen etwa zwei Sekunden zuzüglich der Antwortzeiten. Die dritte Fehlprobe in Folge eröffnet eine Störung. Die erste Ursache bleibt vermerkt, die Kopfzeile zeigt den aktuellen Befund. Bis zu zwei einzelne Fehlproben erzeugen keine dauerhafte Meldung. Bei einem offenen Fall sind zwei erfolgreiche Prüfungen in Folge zur Entwarnung nötig.

Ohne Bestätigung erscheint ab 20 Sekunden bei weiterem Fehler die Aufforderung **Leitung informieren**. Die Wartezeit läuft auf einer monotonen Uhr. Änderungen der Systemzeit verschieben die Eskalation eines laufenden Falls nicht. Bei einer offenen, unbestätigten Störung nach einem Neustart ist die bereits verstrichene Wartezeit ungewiss. Dann löst der nächste bestätigte Fehler die Eskalation aus. Für diese neue Stufe ist nur eine aktuelle Bestätigung gültig. Mehrfaches Bestätigen erhält die ursprüngliche Uhrzeit. Eine Bestätigung an der Kontrollstelle dient ausschließlich der eigenen Kenntnisnahme. Zuständigkeit und Quittungen im [Alarmempfänger](alarm316.md) und im [Ferndienst](ferndienst315.md) bleiben unverändert.

Der Ton wiederholt sich bei unbestätigter Störung ungefähr alle zehn Sekunden, wenn das offene Browserfenster die Wiedergabe erlaubt. Eine menschliche Benachrichtigung über einen externen Dienst ist an dieser Kontrollstelle nicht eingerichtet. Die [optionale HTTPS-Weiterleitung des Servers](melder316.md) kann bei vollständigem Ausfall des Servers ebenfalls ausfallen. Für eine belastbare Bereitschaft bleiben eine ständig besetzte oder separat alarmierte Gegenstelle und eine Rückmeldung durch eine zuständige Person erforderlich.

## Vorbereitung für einen zweiten Testrechner

Der Prüfdienst lauscht ausschließlich auf 127.0.0.1, standardmäßig Port 18737. Für die getrennte Probe muss ein freigegebener, außerhalb von ShapeMyGym eingerichteter TCP-Tunnel den gleichnamigen lokalen Port der Kontrollstelle zum lokalen Prüfport des Servers weiterleiten. Nur den Prüfport einbeziehen. Die beiden Enden prüfen sich zusätzlich per TLS 1.3. Den tatsächlichen Tunnel, die Rechner und den Ausfall ihrer Verbindung getrennt abnehmen.

1. Beim ersten Verbundstart entsteht ein eigener Satz unter `daten/Betrieb317/Pruefprofile`. Die [Testzertifikate](testcert316.md) gelten standardmäßig sieben Tage. Das Unterverzeichnis `Server` bleibt beim Prüfdienst. Der Katalog enthält genau ein zugelassenes Gerät. Die Zertifikate für den Ferndienst werden separat geführt.
2. Auf dem zweiten Rechner ein frisch entpacktes Programmpaket ohne Serverdaten bereitstellen. Aus dem **Prüfprofil** nur `Team-01` über einen zugelassenen privaten Weg übertragen. Die Dateien `station.key`, `station.crt` und `ca.crt` genügen. Die Gerätekennung mit dem Katalog am Server vergleichen. Den privaten Schlüssel nur dem vorgesehenen Betriebssystemkonto zugänglich machen.
3. Im zweiten Paket die Kontrollstelle unter einem eigenen Konto starten. Unter Linux den privaten Speicherordner mit Rechten 0700 und die Schlüsseldatei mit 0600 verwenden. Den Speicherordner genau einer überwachten Gegenstelle zuordnen. Bei einem Zielwechsel einen neuen Ordner verwenden. Die gespeicherten Quittungen beziehen sich auf das bisherige Ziel.
4. Die Trennung des Tunnels, einen vollständigen Serverstopp und eine absichtlich unterbrochene Bestätigung im geplanten Prüfprotokoll getrennt erfassen. Vor Ablauf der Testzertifikate eine geplante Pause für den Wechsel des ganzen Prüfpaares vorsehen. Nach dem Wechsel die gegenseitige Prüfung auf beiden Seiten erneut bestätigen.

~~~sh
sh linux-python.sh -B monitor317.py --root "$HOME/ShapeMyGym-Kontrolle" --profile "$HOME/ShapeMyGym-Pruefung/Team-01" --port 18737 --open
~~~

~~~bat
runtime\python.exe -X utf8 -B monitor317.py --root "%USERPROFILE%\ShapeMyGym-Kontrolle" --profile "%USERPROFILE%\ShapeMyGym-Pruefung\Team-01" --port 18737 --open
~~~

Für einen separat eingerichteten Verbund ohne Starter 43 kann der Prüfdienst mit `sh linux-python.sh -B monitor317.py --sender --root daten/Betrieb317 --profile daten/Betrieb317/Pruefprofile/Server --port 18737` gestartet werden. Dazu müssen Manager und Alarmempfänger im selben Serverordner laufen. Ein eigener Zertifikatsatz mit genau einem Client wird über das [Profilskript](../scripts/teamprofil316.py) mit `--devices 1` erzeugt. Doppelstarts für dasselbe Ziel werden abgewiesen.

## Speicherung und Nachweis

Der Prüfdienst fragt den lokalen Alarmempfänger über dessen geschützten Kanal ab. Dieser prüft den Manager über `/health/ready` und den Eingang des regelmäßigen Sendersignals. Bei veraltetem Prüfstand gibt der Prüfdienst eine Störung weiter. In 3.17 werden auch Prozessaufsicht und Betriebsprüfung berücksichtigt. Fehlgeschlagene oder veraltete Prüfberichte, ein Rückfall und eine nicht aktivierte zugeordnete Zweitkopie verlangen eine Prüfung. Über TLS liefert `GET /v1/status` nur ein Zustandsfeld. Es werden keine Benutzer, Studiofälle, Zugangsdaten, Standortnamen oder sonstigen Daten der Verwaltung übertragen. Über den Prüfport sind keine Steuerbefehle verfügbar.

Die lokale Datei `pruefdienst317.json` enthält den Zeitstempel des Prüfdienstes und den letzten gegenseitig authentifizierten Abruf. Im Manager bedeutet „Verbunden“, dass ein solcher Kontakt vor weniger als 15 Sekunden stattfand. Das ist keine menschliche Quittung. Die Kontrollstelle verwahrt Störungen und Bestätigungen in `kontrolle.sqlite3`, hält bis zu 100 abgeschlossene Vorgänge vor und zeigt die jüngsten acht. Diese Ablage gehört nicht zur Serversicherung. Der Verlust der eingerichteten Datenbank stoppt einen Neustart, bis der Bestand geklärt wurde. Die Datei `laufend.json` enthält private Zugänge und darf nicht weitergegeben werden.

Die [zwölf Fachtests](../tests/test_monitor317.py) liefen unter Linux x64 mit beiden Laufzeiten. Sie prüfen unter anderem Zertifikatsbindung, zulässige Antworten, veraltete Aufsicht, einen dauerhaft blockierten Leser, Quittung nach Wiederanlauf, wiederholte Bestätigung und fehlenden Speicher. Aufruf mit `sh linux-python.sh -B -m unittest -v tests.test_monitor317`.

In einer lokalen Browserprobe wurden Prüfdienst, Alarmempfänger und Manager als getrennte Prozesse beendet. Nach 5,81 Sekunden war die Meldung sichtbar. Die Quittung blieb nach dem Neustart der Kontrollstelle erhalten. Nach Wiederanlauf des Managers und Alarmempfängers sowie anschließendem Start des Prüfdienstes vergingen 4,68 Sekunden bis zur Entwarnung. Das sind Einzelmessungen. Die Anzeige wurde bei Breiten von 320, 390, 768 und 1.440 Pixeln sowie mit aktiviertem Tonschalter geprüft. Die hörbare Ausgabe am Zielgerät, zwei physische Rechner, ein echter Tunnel, Stromausfall und der native Windows-Start stehen aus.
