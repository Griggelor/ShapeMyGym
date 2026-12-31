# ShapeMyGym · Prüfung vor einer Veröffentlichung

Der zur Prüfung vorbereitete lokale Quellstand enthält Code, synthetische Beispiele, Dokumentation und die zugehörigen Lizenzhinweise. Die frühere private Entwicklungshistorie, die private Prüfliste, Benutzerdaten, Zugangsdaten, Laufzeiten und vorgefertigte Apps bleiben außerhalb des öffentlichen Repositorys.

## Lizenz und Auslieferung abgleichen

1. Im freizugebenden Quellstand die [Privatlizenz](../LICENSE.md) mit der freigegebenen Vorlage vergleichen. Hinweise in der [Projektübersicht](../README.md), auf der [Produktseite](../site/index.html) und im [Projektstand](../STATUS.md) auf Übereinstimmung prüfen.
2. Für die verwendeten [Drittkomponenten](../DRITTKOMPONENTEN.md) prüfen, ob alle verlinkten Texte vorhanden sind. Beim portablen Paket die zusätzlichen Hinweise beider Laufzeiten einbeziehen.
3. Im entpackten Testpaket die Lizenzdatei öffnen und die beiden Handbuchkapitel zur Privatlizenz und zu Drittkomponenten prüfen. Eigenständig verteilte Apps und andere Ausgaben getrennt auf enthaltene Hinweise und Weitergaberechte prüfen. Individuelle Vertragsunterlagen bleiben privat.

## Lokale Prüfung vor einer Veröffentlichung

Den freizugebenden Stand aus einem sauberen Git-Klon prüfen. Die private Prüfliste außerhalb des Git-Verzeichnisses führen. Eine Zeile pro gesuchtem Namen einschließlich abweichender Schreibweisen und Betreiberangaben. Leere Zeilen und mit `#` beginnende Kommentare werden übersprungen. Für das Handbuch wird Pandoc benötigt.

```sh
python -B scripts/freigabe323.py --begriffe ../pruefliste.txt
python -B scripts/handbook.py
python -B scripts/modulpruefung3223.py
python -B scripts/mobile_assets311.py --check
python -B scripts/check_portable.py
python -B -m unittest discover -s tests -v
```

Die Prüfung liest Git-Dateinamen, Inhalte und Commitangaben. Sie normalisiert Großschreibung, Trennzeichen und gebräuchliche Zeichenvarianten. Sie weist unerwartete Archive, Datenbanken, lokale Schlüsseldateien und bekannte Muster privater Schlüssel zurück. Ohne Prüfliste kontrolliert die automatisierte Git-Prüfung nur die Struktur und allgemeine Ausschlussmuster. Eine private Liste ist für den ersten Commit und jeden Bau des portablen Pakets erforderlich. Bei späteren Änderungen die gesamte zusätzlich veröffentlichte Historie prüfen.

Nur bei einem neuen lokalen Quellstand mit genau einem eigenständigen Startcommit die Option `--initial` ergänzen. Für die erste Übertragung in ein leeres GitHub-Projekt kann ein separater Startcommit ausschließlich die Dateiregeln enthalten. Dann den vollständigen Dateibaum des nächsten Commits mit dem lokal geprüften Baum vergleichen und beide Commitangaben kontrollieren. Die frühere private Entwicklungshistorie wird dabei nicht übertragen.

## Unabhängige Gegenprobe

1. Den freizugebenden Stand in einem frischen Verzeichnis auschecken. Commitanzahl und Zweige kontrollieren. Alle Inhalte mit der privaten Liste unabhängig durchsuchen.
2. Grafiken einschließlich des App-Symbols getrennt ansehen. Standort- und Personenbezüge in Grafiken lassen sich mit einer Textsuche allein nicht ausschließen.
3. Anmeldung, Ersteinrichtung ohne Demo, Verwaltung, Standortwechsel, Simulation und App mit einem temporären Bestand öffnen.
4. App-Manifest, eingebettete App-Dateien, Signatur und Paketinhalt kontrollieren. Das Git-Bundle aus dem fertigen Archiv nochmals separat klonen und testen. Den Prüfsummenabgleich auf der entpackten Kopie ausführen.
5. Erst nach fachlicher Prüfung der Fundstellen, Rechte und Tests den freigegebenen Stand veröffentlichen. Bei einer Aktualisierung vorher den aktuellen Zielzweig mit dem Ausgangsstand abgleichen. Keine privaten Zweige oder alten Tags übertragen. Die öffentliche Quellfreigabe ersetzt keine Betriebsfreigabe.

Der [Paketbau](git.md) erzeugt die portable Ausgabe separat. Die genaue Plattform und die noch offenen Nachweise gehören in das jeweilige Prüfprotokoll.
