# ShapeMyGym · Quellprojekt und Paketbau

Das Quellprojekt enthält die Programme, Tests, Dokumentation und die Build-Anleitungen. Die vorgefertigten Laufzeiten, Benutzerdaten, privaten Betreiberprofile und signierten Android-Pakete bleiben außerhalb von Git. Die öffentliche Historie beginnt mit einem eigenständigen Quellstand für ShapeMyGym 3.24.0. Die lokale Entwicklungsversion im bisherigen privaten Bundle hat eine eigene Historie. Für die Weiterentwicklung den aktuellen GitHub-Zweig verwenden. Die [Testanleitung](Tests.md) nennt die Abhängigkeiten für den Quellklon.

## Nutzungsrechte vor dem Bau prüfen

Die [Privatlizenz 1.0](../LICENSE.md) erlaubt den privaten Bau eigener Fassungen. Wer für ein Unternehmen oder im Auftrag eines Studios testet, braucht bereits vor dieser Erprobung eine gesonderte kostenpflichtige Lizenz. Der Bau eines Archivs oder einer APK erteilt keine Erlaubnis für deren Weitergabe.

Für die hier beschriebene Fassung gehören `LICENSE.md`, `DRITTKOMPONENTEN.md` und die dort verzeichneten Lizenztexte in die portable Ausgabe. Bei einem älteren Paket die zugehörigen Bedingungen prüfen. Der gleiche Versionsname allein ordnet frühere Fassungen keiner späteren Lizenz zu.

## Aus dem portablen Paket entwickeln

Die Datei `Quelle.bundle` enthält den Zweig `main` für eine lokale Entwicklungskopie. Für den Betrieb der portablen Ausgabe wird Git nicht benötigt. Im entpackten Projektordner mit installiertem Git und einem freien Zielpfad ausführen.

```powershell
git clone -b main .\Quelle.bundle ..\ShapeMyGym-Entwicklung
Set-Location ..\ShapeMyGym-Entwicklung
git remote remove origin
git fsck --full
git status --short --branch
git log -1 --oneline
```

Der lokale Verweis auf die Bundle-Datei ist damit entfernt. Das Quellprojekt kann mit einem eigenen Python 3.12 oder 3.13 ausgeführt werden. Für die [Verwaltungsdemo](Einstieg323.md) im Projektordner `python -X utf8 -B studio.py` aufrufen. Die Tests verwenden Wegwerfdatenbanken.

```sh
python -X utf8 -B scripts/check_portable.py
python -X utf8 -B -m unittest discover -s tests -v
python -X utf8 -B tests/browser/run.py
python -X utf8 -B scripts/mobile_assets311.py --check
python -X utf8 -B scripts/modulpruefung3223.py
```

Auf Systemen mit dem Befehlsnamen `python3` diesen anstelle von `python` verwenden. Der [Workflow](../.github/workflows/test.yml) prüft den Quellstand mit regulären Python-Installationen. Die native Abnahme des Windows-Pakets sowie Tests auf Android und iOS sind gesonderte Schritte. Die [Mobilprojekte](Mobil323.md) enthalten Anleitungen für die jeweiligen Entwicklungsumgebungen.

## Ein privates Testpaket erzeugen

1. Einen geprüften Stand auf dem Zweig `main` verwenden. Mit `git status --short --ignored` und `git ls-files` die Grenzen zwischen Quellen und privaten Daten prüfen. Auch die Historie des Zweigs gehört zur Bundle-Datei.
2. Die geprüften Verzeichnisse `runtime` und `runtime-linux` aus einem passenden privaten Paket in den Projektordner kopieren. Für die Pflege die Hinweise zu [Komponenten und Lizenzen](entwicklung.md) und zur [Linux-Laufzeit](linux.md) beachten. Bei fehlender Laufzeit bleibt die Entwicklung mit eigenem Python möglich.
3. Für das Handbuch Pandoc bereitstellen. Die Dateien vor dem Bau prüfen und den Build außerhalb einer laufenden Installation ausführen.
4. Eine private UTF-8-Liste mit je einem auszuschließenden Begriff pro Zeile außerhalb des Projekts bereitstellen, etwa als `../pruefliste.txt`. Begriffe müssen nach der Normalisierung mindestens vier Zeichen umfassen. Die Liste gehört weder in das Repository noch in das fertige Paket.
5. Die separat geprüfte Offline-APK nur für die private Ausgabe im Ordner `mobile` bereitstellen. Den Bau bei einer reinen Desktop-Ausgabe ohne `--apk` ausführen. Nur bei einer lokalen Historie mit einem einzigen Startcommit die zusätzliche Option `--initial` verwenden. Dieser Modus verlangt eine vollständige Git-Historie mit genau einem Commit.

```sh
python3 -B scripts/handbook.py
python3 -B scripts/release.py --begriffe ../pruefliste.txt --apk mobile/ShapeMyGym_3.27.0_Offline.apk
```

Für den allerersten Stand ersetzt dieser Aufruf den zweiten Befehl.

```sh
python3 -B scripts/release.py --initial --begriffe ../pruefliste.txt --apk mobile/ShapeMyGym_3.27.0_Offline.apk
```

Nach dem Bau den [Paketvergleich](Freigabe323.md) mit dem gerade erzeugten Archiv und der separat abgelegten App durchführen.

Die portable Ausgabe enthält die aktuelle Dokumentation, die kontrollierten Laufzeitdateien, die Quellkopie als Git-Bundle sowie eine Prüfsummenliste. Die SHA-256-Liste erkennt Abweichungen zur gepackten Fassung. Sie ist keine digitale Signatur. Den erzeugten Ordner frisch entpacken und die Tests dort erneut ausführen. Für einen Versionsvergleich einen zweiten geprüften Quellstand separat bereitstellen. Die Standardprobe vergleicht zwei voneinander getrennte Instanzen derselben Fassung.
