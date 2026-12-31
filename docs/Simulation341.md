# ShapeMyGym · Studio-Simulation und digitaler Zwilling

Das Übungslabor startet auf dem eigenen Rechner. Es braucht keinen laufenden
Verwaltungsserver. Jede neue Kopie beginnt ohne übernommene Spielstände.
Nur erfundene Daten verwenden und die lokale Startadresse privat halten.

## Schnellstart aus dem privaten ZIP

Das geprüfte Archiv in einen neuen, beschreibbaren Ordner entpacken. Im Ordner
`ShapeMyGym-Simulator` zuerst die Startprobe ausführen. Sie prüft die Dateiliste
und verwendet für zwei Starts ein eigenes, anschließend gelöschtes Labor.

| System | Prüfung vor dem ersten Start | Start |
| --- | --- | --- |
| Windows 11 x64 | `runtime\python.exe -B scripts\simulation341.py --pruefen --vollstaendig` | `Start_Windows.cmd` |
| Linux x64 | `sh linux-python.sh -B scripts/simulation341.py --pruefen --vollstaendig` | `sh Start_Linux.sh` |

Nach der ersten Nutzung die Startprobe ohne `--vollstaendig` wiederholen.
Der vollständige Vergleich weist auch neue Spielstände als Zusatzdateien aus.

1. Im Browser in **Nord** beginnen. Über **Zwilling** ein zweites Fenster öffnen.
   **Beispieltag laden** wählen und die Vorschau bestätigen. Die Zeitachse
   enthält 40 synthetische Ereignisse. Eine Wiederholung legt sie kein zweites Mal an.
2. Im Zwilling auf **Sued** wechseln. Dort ist die Zeitachse anfangs leer. Bei Bedarf
   den eigenen Beispieltag laden. Die Fenster wechseln den Standort unabhängig.
3. Über **Verwaltung** die Spielverträge und die Auswirkungen der Schicht ansehen.
   Dieses Fenster arbeitet mit dem gewählten Spielstand.
4. Zum Beenden im Startfenster **Strg+C** drücken. Nach einem Neustart bleiben
   Spielstand und Zeitachsen erhalten. Beide Spieluhren und die
   Spiegelung beginnen pausiert. Alte Zugänge zum Ereigniseingang verfallen.

## Start mit eigenem Python

Für die Quellausgabe Python 3.12 oder 3.13 mit SQLite und SSL verwenden.
Die Befehle im exportierten Ordner ausführen. Unter Windows ist auch
`py -3.13` möglich.

```sh
python3 -B scripts/simulation341.py --pruefen --vollstaendig
python3 -B scripts/simulation341.py --daten Spielstaende
python3 -B scripts/simulation341.py --daten Spielstaende --slot 2
```

Der zweite Startbefehl zeigt die Wahl eines anderen Spielstands. Ohne
`--slot` wird Platz 1 verwendet. Plätze 1 bis 9 sind möglich.
`--no-browser` zeigt nur die lokale Adresse an. Der Prüflauf ist von
`--daten` getrennt und verwendet immer einen eigenen temporären Ordner.

## Speicherorte und Grenzen

Die privaten Starter verwenden `Spielstaende` im eigenen entpackten Ordner.
Für `--daten` einen neuen oder leeren Ordner unter einem bestehenden
Elternverzeichnis angeben. Bei erneutem Start erkennt das Programm den Ordner
an `Simulation.txt`. Keine fremden Bestände, Sicherungen oder Verknüpfungen
dort ablegen. Ein belegter Platz kann nicht gleichzeitig ein zweites Mal starten.

Unter `Spielstaende/daten/Labor3/spiel-1` gehören die Datenbanken der
Spielwelt, der Übungsverwaltung und der Testpartner zusammen. Die
Zeitachsen liegen pro Standort in eigenen Dateien neben diesen Datenbanken.
Ein weiterer Übungsordner hat auch bei gleicher Platznummer einen eigenen
Stand. Die Einstellung `SHAPEMYGYM_DB` der regulären Verwaltung wählt
keinen Spielstand aus.

Das Paket enthält die Spielwelt, den Zwilling, die lokalen Testpartner und
die für den Spielbetrieb erforderlichen Bibliotheken der Verwaltung. Beim
Start arbeiten drei lokale Prozesse zusammen. Die gemeinsame Weboberfläche
bringt Rezeption, Verwaltung und Mitgliederansicht mit. Für den Tarifvergleich
im Zwilling starten `scripts/twin_compare.py` und `scripts/generationstest.py`
über `studio.py` zwei unabhängige Übungsinstanzen derselben Version. Sie
verwenden temporäre Vergleichsbestände. Die Ereigniswiedergabe ist eine
Simulation. Sie steuert keine Tür und löst keine echte Zahlung aus.

Berliner Zeitzonendaten, QR-Encoder und die Schriften DM Mono, DM Sans und
Space Grotesk sind mit ihren Lizenztexten enthalten. Das private Archiv
enthält zusätzlich die geprüften Windows- und Linux-Laufzeiten. Es gelten
`LICENSE.md` und `DRITTKOMPONENTEN.md`. Private Nutzung ist kostenlos,
gewerbliche und produktive Nutzung erfordert vorab eine kostenpflichtige Lizenz.

## Export aus dem vollständigen Projekt

Ein geprüftes Quellprojekt und einen neuen Zielpfad außerhalb des Projekts
verwenden. Vorhandene Ziele bleiben unangetastet.

```sh
python3 -B scripts/modulpruefung3223.py
python3 -B scripts/modulpaket335.py simulator --ziel ../Simulator
python3 -B scripts/modulpaket335.py simulator --ziel ../Simulator --pruefen
python3 -B -m unittest -q tests.test_simulation341
```

Für das private Archiv werden zusätzlich die freigegebenen Laufzeiten und
eine private Prüfliste außerhalb des Quellprojekts benötigt.

```sh
python3 -B scripts/modularchiv339.py simulator --ziel ../Simulator.zip --begriffe ../pruefliste.txt
python3 -B scripts/modularchiv339.py simulator --ziel ../Simulator.zip --begriffe ../pruefliste.txt --pruefen
```

Beide Ausgaben verwenden eine feste Quellauswahl. Für die zwei Beispieltage
werden vor der Übernahme die erwarteten SHA-256-Werte geprüft.
`SHA256SUMS.txt` erfasst alle übrigen Dateien. Die Prüfliste allein
bestätigt die Herkunft des Archivs nicht.
