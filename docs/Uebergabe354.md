# Übergabe vorbereiten und Archivreserve prüfen

Die beiden Übungen verwenden nur kurzlebige Testdaten. Die Speicherplanung liest den zusammengefassten Bericht der [Archivvorschau](archiv320.md). Alle drei Werkzeuge laufen lokal mit Python 3.12 oder 3.13. Die Beispiele beginnen im Projektordner. In einer portablen Kopie unter Windows kann `runtime\python.exe` anstelle von `python` verwendet werden, unter Linux `sh linux-python.sh`.

## Welches System führt während der Umstellung?

Im Übungsplan bleibt der bisherige Bestand bis zur bestätigten Übergabe führend. Die Studioleitung setzt vor dem Wechsel einen Zeitpunkt in Berliner Ortszeit und stoppt die Eingaben. Sie hält den letzten angenommenen Vorgang je Bereich fest. Eine zweite Person vergleicht die Zuordnungen und Originalbelege. Bei einer Abweichung bleibt der Zielbestand gesperrt. Nach Bestätigung wird je Bereich **genau eine** schreibende Quelle geführt. Die Zuordnung gilt je Studio.

| Bereich | Was beim Wechsel übereinstimmen muss | Wer die Übernahme im Übungsplan bestätigt |
| --- | --- | --- |
| Mitglieder | Quellkennung, Zielkennung, Stammdaten und Studio | Mitgliederverwaltung |
| Verträge | Vertragskennung, Mitglied, Tarif, Preis, Laufzeit und Status | Vertragsverwaltung |
| Zutritt | Ereignis, Tag, Vertrag, Entscheidung und offener Ausgang | Dienstleitung |
| Zahlungen | Originalbeleg, Auftrag, Betrag, Gebühr und Status | Buchhaltung mit Gegenbeleg des Anbieters |
| Monat | Beleg, Buchungszeit, Periode, Buchungsart und Centbetrag | Buchhaltung mit bestätigtem Abschluss |

Für die Rückkehr gilt dasselbe Verfahren in Gegenrichtung. Wurden nach dem Wechsel neue Vorgänge gebucht, zuerst alle neuen Belege abgleichen. Eine ältere Sicherung allein reicht dann nicht aus. Ein offener Zahlungs- oder Zutrittsausgang löst keine Wiederholung beim Anbieter aus.

Mit `python -B scripts/pilotprobe354.py` entstehen zwei gesonderte Rückspiele. Die Übung vergleicht 64 Positionen mit festen Testkennungen. Pro Richtung, Standort und Bereich bringt sie im Speicher jeweils eine Abweichung und je eine einseitig fehlende Position ein. Alle 60 Zuordnungsprobleme müssen erkannt werden. Die Datenbank bleibt dabei unverändert. Zwei Buchungen und 8.980 Cent Testzahlungen müssen auch nach Wiederholung gleich bleiben. Der Vergleich prüft ausgewählte Felder und die neun Tabellen der [Rechnerwechselprobe](Rechnerwechsel329.md). Ein echter Fremdimport, die Zuordnung unterschiedlicher Kennungen und die Bestätigung durch den Betreiber stehen noch aus.

## Wie verhindern wir die Rückkehr gelöschter Hinweise?

Mit `python -B scripts/loeschprobe354.py` wird je Studio ein Hinweis mit Foto nach der Sicherung im Wegwerfbestand entfernt. Die Übung bewahrt die bestätigte Liste getrennt von der Rückspielkopie auf. Für deren Prüfung kennt der Testaufbau den erwarteten Stand. Eine fehlende, leere, veraltete, verkürzte oder unbestätigte Liste sperrt den Start im Test. Eine Unterbrechung nach dem ersten Studio muss alle Änderungen zurückrollen. Erst nach vollständigem Abgleich werden die App-Abrufe und die Fotoansicht der Verwaltung geprüft. Dieselben Anfragen dürfen weder die entfernten Inhalte neu anlegen noch das andere Konto verändern.

Das Verfahren gilt nur für neue, unbearbeitete Hinweise ohne zugeordnete Aufgabe oder Antwort. Es gibt keinen Aufruf für beliebige Datenbankpfade. Die normale Wiederherstellung wird dadurch noch nicht gesperrt. Vor dem Praxiseinsatz fehlen eine unabhängige verbindliche Entscheidungsquelle, die Regeln für bearbeitete Nachrichten und Folgeaufgaben sowie die Einbindung in alle Start- und Rückspielwege. Die Übung beweist keine physische Löschung historischer Sicherungen.

## Reicht der Platz für beide Kopien?

Die Leitung legt die erwartete Größe eines neuen Archivs und den gewünschten Restplatz je Medium fest. Die Beispielwerte 128 und 512 MiB sind frei gewählte Planungsgrößen. Für den Restplatz verwendet das Werkzeug mindestens die bestehende Grenze von 64 MiB. Bereits vorgemerkte Prüfbestände zählen weiterhin als belegt.

Unter Windows in der Eingabeaufforderung den vorhandenen Testordner und das bereits eingerichtete Zweitziel angeben.

~~~bat
runtime\python.exe -B archiv320.py --root "D:\Test\Zentrale" --target "E:\Test\Archiv" --json | runtime\python.exe -B scripts\archivreserve354.py --archiv-mib 128 --reserve-mib 512
~~~

Unter Linux gilt die gleiche Reihenfolge.

~~~sh
sh linux-python.sh -B archiv320.py --root "$HOME/Test/Zentrale" --target /mnt/test/Archiv --json | sh linux-python.sh -B scripts/archivreserve354.py --archiv-mib 128 --reserve-mib 512
~~~

Die Planung gibt für Zentrale und Zweitziel die geschützte Anzahl, zwei Rückspielzeitpunkte, freie Dateiplätze und den Fehlbetrag in Byte aus. Auf gemeinsamem Speicher erfordert die Rechnung Platz für beide neuen Kopien. Fehlende ältere Kopien kommen hinzu. Ein gemeinsames Medium bleibt als unabhängiges Zweitziel ungeeignet. Eine nicht abgeschlossene Inventur erlaubt keine positive Aussage.

- Rückgabewert 0 bedeutet, dass die Momentaufnahme unter diesen Annahmen ausreicht. Das Ergebnis bestätigt keine neue Sicherung.
- Rückgabewert 1 bedeutet Prüfbedarf. Bei Platzmangel einen getrennten zusätzlichen Datenträger bereitstellen, eine neue Kopie kontrollieren und beide Startproben wiederholen.
- Rückgabewert 2 bedeutet, dass sich Eingabe oder Vorgaben nicht auswerten lassen.

Die Planung liest ausschließlich die Standardeingabe. Weder der Abbruch noch ein vollständiger Lauf löscht ein Archiv. Ein bestätigtes Bereinigungsverfahren und verbindliche Reserven je Standort bleiben offen.
