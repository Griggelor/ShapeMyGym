# Linux · Offline-Start und Laufzeit

**Protokolle 3.4.** `sh linux-python.sh -B scripts/partnercheck.py --json` vergleicht die Partneraufrufe offline. [Kapri, Browser und vollständiger Testablauf](protokolle34.md).

Den eigenständigen Manager mit lokalen Testpartnern über `sh Manager_Partnerprofil.sh` starten. Die [Testprofile](partnerprofile33.md) verwenden von der Spielwelt getrennte Daten.

**Getrennte Programme.** In zwei Terminals im entpackten Ordner zunächst `sh Simulator_Server.sh` und dann `sh Manager.sh` ausführen. Für einen Versionsvergleich aus demselben Referenzordner `sh linux-python.sh -B scripts/generationstest.py --manager "../Kandidat/ShapeMyGym" --katalog --json` mit dem tatsächlichen Kandidatenpfad aufrufen. [Bedienung](ansichten32.md) und [Generationstest](generationstest.md).

## Start

Das vollständige private ZIP in einen beschreibbaren Ordner entpacken. Im Ordner `ShapeMyGym` ein Terminal öffnen. Für die Spielwelt genügt `sh Simulator.sh`. Diese verwendet den ersten der neun Spielstände. Die Schaltfläche **Verwaltung** in der Spielwelt öffnet das zugehörige Studio.

| Zweck | Aufruf aus dem Projektordner |
|---|---|
| Simulator mit gekoppelt arbeitender Verwaltung | `sh Simulator.sh` |
| Zusätzlicher Spielstand | `sh Simulator.sh --slot 2` |
| Lokale Adresse anzeigen, Browser selbst öffnen | `sh Simulator.sh --no-browser` |
| Unabhängige Verwaltungsdemo | `sh Start_Linux.sh` |
| Unabhängiger leerer Arbeitsbestand | `sh Start_Linux.sh --empty` |
| Integritätsprüfung, Startprobe und Fachtests | `sh Test_Linux.sh` |
| Spielstand zurückspielen | `sh linux-python.sh -B labor_restore.py` |
| Ferndienst im Browser | `sh linux-python.sh -B tests/browser/run.py --night` |
| Schichttest | `sh linux-python.sh -B scripts/schichttest.py` |
| Monatslauf im Testnetz | `sh linux-python.sh -B scripts/spielmonat.py` |
| Beispielclient zum eingeschalteten Testkanal | `sh ./linux-python.sh -X utf8 -B scripts/sim_client.py state` |
| Verwendete Laufzeit kontrollieren | `sh ./linux-python.sh -B -c "import sys; print(sys.executable)"` |

Auch bei fehlender Desktop-Integration lässt sich die komplette angezeigte Startadresse in einen aktuellen Browser auf demselben Rechner kopieren. Die Adresse einschließlich Startschlüssel privat halten. Zum Beenden im Terminal **Strg+C** drücken.

## Wie die Laufzeit gewählt wird

`linux-python.sh` prüft zuerst die mitgelieferte x86-64-Laufzeit. Der Pfad endet dann auf `runtime-linux/python3.13`. Die Anwendung benötigt auf diesem Weg weder ein installiertes Python noch eine Paketinstallation, Netzverbindung oder Administratorrechte. Die Distribution muss passende Systembibliotheken bereitstellen.

Bei ungeeigneter Architektur, fehlenden Ausführungsrechten oder einem fehlgeschlagenen Importtest versucht der Starter das vorhandene `python3` mit SQLite, SSL und Zeitzonenunterstützung. Ein Hinweis im Terminal macht diesen Wechsel sichtbar. Der Starter prüft auf mindestens Python 3.10. Getestet wurden 3.12 und 3.13. Die unabhängige Systemversion lässt sich mit `SHAPEMYGYM_SYSTEM_PYTHON=1 sh Simulator.sh` gezielt wählen. Der Startversuch wird nach einer bereits begonnenen Ausführung der Anwendung nicht mit einem anderen Interpreter wiederholt.

Werden beim Entpacken Dateirechte verworfen, hilft bei einer vertrauenswürdigen Paketkopie `chmod u+x runtime-linux/python3.13`. Auf einem mit `noexec` eingebundenen Datenträger einen lokalen Ordner mit Ausführungsrechten wählen.

## Voraussetzungen der beigefügten Laufzeit

| Baustein | Geprüfte Anforderung oder Voraussetzung |
|---|---|
| Architektur | GNU/Linux x86-64, dynamischer Lader `/lib64/ld-linux-x86-64.so.2`. Für ARM oder musl-Systeme kommt nur die vorhandene kompatible Systemversion infrage. |
| C-Laufzeit | `libc.so.6` und `libm.so.6` mit Symbolen bis `GLIBC_2.38` |
| Kryptobibliotheken der Distribution | `libssl.so.3` und `libcrypto.so.3`. Die beigefügten Python-Module benötigen unter anderem `OPENSSL_3.3.0` und `OPENSSL_3.4.0`. |
| Speicherung, XML und Kompression | `libsqlite3.so.0`, `libexpat.so.1`, `libz.so.1`, `libbz2.so.1.0` und `liblzma.so.5`. Weitere Abhängigkeiten ergeben sich aus der Distribution. Auf dem Testsystem gehört `libzstd.so.1` dazu. |
| Bedienung | POSIX-Shell mit `dirname` und `uname`. Ein aktueller Browser dient als Oberfläche. Ausreichende Rechte zum Schreiben im lokalen Datenordner. |

Die Systembibliotheken werden aus dem Betriebssystem geladen. Die Prüfung deckt das getestete Debian-System ab. Die angegebenen Symbolversionen allein garantieren keine Kompatibilität mit anderen Distributionen.

## Aufbau und Nachbau

Der private Ordner `runtime-linux` enthält den lokal übernommenen Debian-Interpreter CPython 3.13.5, acht zugehörige Erweiterungsmodule, eine relative Suchpfaddatei und Hinweise zu Herkunft und Lizenz. Der Lizenztext steht in `runtime-linux/COPYRIGHT-Debian-Python.txt`. Beide Systeme teilen sich die reduzierte Python-Standardbibliothek `runtime/python313.zip` mit demselben Python-Quellstand 3.13.5. Den Ordner `runtime` auch auf Linux beibehalten.

Der Pfad in `runtime-linux/python3.13._pth` begrenzt die Modulsuche auf die gemeinsame ZIP-Bibliothek, die Linux-Module und den Projektordner. Für den verpackten Interpreter setzt der Starter `PYTHONTZPATH` auf eine leere Zeichenfolge. Dadurch entfällt die Abfrage lokaler Python-Baueinstellungen für die Zeitzonensuche. Die Anwendung lädt die Berliner Ortszeit aus `app/Berlin.tzif`. Für den normalen Betrieb stets den Starter verwenden.

Der Nachbau ist nur für die Paketpflege gedacht. In einer frischen Projektkopie mit passender `runtime/python313.zip` und ohne `runtime-linux` auf dem passenden Debian-x86-64-System `python3 -B scripts/build_linux.py` ausführen. Das Skript verwendet ausschließlich den lokal vorliegenden Interpreter `/usr/bin/python3.13`, ausgewählte Erweiterungen unter `/usr/lib/python3.13/lib-dynload` und den dazugehörigen Lizenztext. Vor der Übernahme prüft es Importe, Suchpfad und SQLite. Es lädt keine Dateien herunter. Der normale Quellstand enthält den Starter und das Bauskript. Die Laufzeitdateien gehören in das private Paket.

## Durchgeführte Prüfungen

- Debian 13 x86-64 mit glibc 2.41, OpenSSL 3.5.10 und SQLite 3.46.1. Der Start mit relativem Suchpfad und mitgelieferter Laufzeit bestand alle 385 Tests des Gesamtstands.
- Eine separate Kopie in einem Ordner mit Umlauten und Leerzeichen enthielt im Suchpfad des Betriebssystems nur `dirname` und `uname`. Ohne erreichbares System-Python gelangen der Start der Verwaltungsdemo und der Spielwelt mit Spielstand 5, HTTP-Abruf, Anmeldung, ein akzeptierter Scan, die Ablehnung der Wiederholung und das reguläre Beenden. Ein Browserfenster war bei dieser Serverprobe deaktiviert.
- In einer weiteren Probe mit entzogenen Ausführungsrechten am kopierten Interpreter wechselte der Starter auf das verfügbare System-Python. Der Umgebungswert zum gezielten Wechsel wurde ebenfalls geprüft.
