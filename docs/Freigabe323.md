# ShapeMyGym · Prüfung vor einer Veröffentlichung

Der zur Prüfung vorbereitete lokale Quellstand enthält Code, synthetische Beispiele, Dokumentation und die zugehörigen Lizenzhinweise. Die bisherige Entwicklungshistorie, private Prüfliste, Benutzerdaten, Zugangsdaten, Laufzeiten und vorgefertigte Apps bleiben außerhalb des öffentlichen Repositorys.

## Lokale Prüfung vor der ersten Übertragung

Auf einem getrennten lokalen Zweig mit genau einem eigenständigen Startcommit arbeiten. Die private Prüfliste außerhalb des Git-Verzeichnisses führen. Eine Zeile pro gesuchtem Namen einschließlich abweichender Schreibweisen und Betreiberangaben. Leere Zeilen und mit `#` beginnende Kommentare werden übersprungen.

```sh
python -B scripts/freigabe323.py --initial --begriffe ../pruefliste.txt
python -B scripts/modulpruefung3223.py
python -B scripts/mobile_assets311.py --check
python -B scripts/check_portable.py
python -B -m unittest discover -s tests -v
```

Die Prüfung liest Git-Dateinamen, Inhalte und Commitangaben. Sie normalisiert Großschreibung, Trennzeichen und gebräuchliche Zeichenvarianten. Sie weist unerwartete Archive, Datenbanken, lokale Schlüsseldateien und bekannte Muster privater Schlüssel zurück. Ohne Prüfliste kontrolliert die automatisierte Git-Prüfung nur die Struktur und allgemeine Ausschlussmuster. Eine private Liste ist für den ersten Commit und jeden Bau des portablen Pakets erforderlich. Bei späteren Änderungen die gesamte zusätzlich veröffentlichte Historie prüfen.

Bei einem bestehenden Git-Klon mit mehreren Commits entfällt `--initial`. Für die erste Übertragung in ein leeres GitHub-Projekt kann ein separater Startcommit ausschließlich die Dateiregeln enthalten. Dann den vollständigen Dateibaum des nächsten Commits mit dem lokal geprüften Baum vergleichen und beide Commitangaben kontrollieren. Die frühere private Entwicklungshistorie wird dabei nicht übertragen.

## Unabhängige Gegenprobe

1. Den freizugebenden Stand in einem frischen Verzeichnis auschecken. Commitanzahl und Zweige kontrollieren. Alle Inhalte mit der privaten Liste unabhängig durchsuchen.
2. Grafiken einschließlich des App-Symbols getrennt ansehen. Standort- und Personenbezüge in Grafiken lassen sich mit einer Textsuche allein nicht ausschließen.
3. Anmeldung, Ersteinrichtung ohne Demo, Verwaltung, Standortwechsel, Simulation und App mit einem temporären Bestand öffnen.
4. App-Manifest, eingebettete App-Dateien, Signatur und Paketinhalt kontrollieren. Das Git-Bundle aus dem fertigen Archiv nochmals separat klonen und testen. Den Prüfsummenabgleich auf der entpackten Kopie ausführen.
5. Erst nach fachlicher Prüfung der Fundstellen, Rechte und Tests den freigegebenen Zweig in ein leeres Ziel übertragen. Keine privaten Zweige oder alten Tags übertragen. Die öffentliche Quellfreigabe ersetzt keine Betriebsfreigabe.

Der [Paketbau](git.md) erzeugt die portable Ausgabe separat. Die genaue Plattform und die noch offenen Nachweise gehören in das jeweilige Prüfprotokoll.
