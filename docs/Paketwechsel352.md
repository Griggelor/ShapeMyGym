# Testpaket prüfen, wechseln und zurückkehren

**Geltung** · Private Testausgaben für Windows und Linux x64 mit synthetischen Daten. Ein ZIP enthält die Programme und eine Quellkopie. Der Herkunftsnachweis ist eine getrennte JSON-Datei. Ein Prüfsummenvergleich belegt die Übereinstimmung mit dieser Datei. Eine unabhängige Bestätigung des Herausgebers oder eine Paketunterschrift gibt es derzeit nicht.

## Den Stand vergleichen

1. ZIP und JSON aus der vorgesehenen Quelle beziehen. Den separat angegebenen SHA-256-Wert des ZIP vor dem Start mit einem vorhandenen Werkzeug vergleichen, unter Windows zum Beispiel mit `Get-FileHash -Algorithm SHA256 .\Paket.zip`. Die Namen in den Beispielen anpassen. Nur eine bereits als vertrauenswürdig bekannte Laufzeit verwenden.
2. In einem leeren Verzeichnis entpacken. Eine freigegebene Prüfkopie mit der passenden Referenz für die Laufzeit verwenden. Das ZIP unverändert aufbewahren. Vom Projektordner der Prüfkopie aus die getrennt aufbewahrten Dateien vergleichen. Die Gegenprüfung benötigt kein Git, keine Installation und keine Netzverbindung.
3. Das Ergebnis muss die Übereinstimmung bestätigen. Bei einer Abweichung die bisherige Ausgabe bestehen lassen und die Herkunft der beiden Dateien prüfen.

Windows mit der bereits geprüften portablen Laufzeit

```powershell
.\runtime\python.exe -B scripts\herkunft352.py ..\Paket.zip --bericht ..\Herkunft.json
```

Linux mit der geprüften Laufzeit

```sh
sh linux-python.sh -B scripts/herkunft352.py ../Paket.zip --bericht ../Herkunft.json
```

Der Bericht enthält die Kennung des lokalen Baucommits aus der eingebetteten Quellkopie, die Prüfsummen für Paket, Quellmanifest und Laufzeiten, die Komponentenliste sowie den Signaturstatus. Bei verschiedenen Git-Objektformaten ist das normalisierte Quellmanifest mit dem öffentlichen Projekt vergleichbar. Die 40 Laufzeitdateien gehören zu einem festgelegten privaten Testbestand. Für Windows ist die native Bibliothek 3.13.17 mit einer kompakten Standardbibliothek 3.13.5 kombiniert. Unter Linux läuft Python 3.13.5. Die [Hinweise zur Weitergabe](entwicklung.md) gelten weiterhin. Die enthaltene Android-Demo trägt eine einmalige Testsignatur.

Beim Bau auf einem unveränderten Quellstand zuerst das Handbuch erzeugen und das Gesamtpaket prüfen. Mit Git und der zum Paket gehörenden APK den Bericht erstellen. Fehlt die APK im Paket, die Option weglassen.

```sh
python3 -B scripts/herkunft352.py ../Paket.zip --erzeugen --apk ../ShapeMyGym_3.27.0_Offline.apk > ../Herkunft.json
```

## Ein Wechsel ohne Überschreiben des Altbestands

1. Die alte Ausgabe beenden und deren Übungsbestand samt Sicherung separat aufbewahren. Neue und alte Ausgabe in zwei weitere, leere Verzeichnisse entpacken und beide prüfen. Nur eigene Paketkopien verwenden. Das Skript startet die Programme beider Kopien.
2. Den Vergleich auf frischen Kopien ohne Datenordner starten. In der alten Version erzeugt die Probe einen Wegwerfbestand mit je einer Profiländerung, einer Buchung und einer Testzahlung pro Studio. Sie prüft die Sicherung in der neuen Version und anschließend wieder in der alten. Dabei werden Quittungen, Wiederholungen und die Inhalte von neun Tabellen verglichen.
3. Für eine eigene Übung nur eine Kopie der Ausgangssicherung in der neuen Version öffnen. Bei einem Abbruch die neue Version beenden und den unveränderten Altstand mit der bisherigen Software öffnen. Spätere Änderungen müssen getrennt geklärt werden. Die Rückkehr übernimmt keine nach dem Wechsel erzeugten Vorgänge. Kein gleichzeitiger Schreibbetrieb und kein Rückimport einer neueren Datenbank in die frühere Anwendung.

```sh
sh linux-python.sh -B scripts/paketwechsel352.py ../Alt/ShapeMyGym ../Neu/ShapeMyGym
```

Auf Windows statt `sh linux-python.sh` den Starter `.\runtime\python.exe` verwenden. Der Wechselversuch von R3 auf R5 und zurück bestand unter Linux mit je zwei Buchungen und 8.980 Cent Testzahlungen. Beide Paketverzeichnisse blieben unverändert.

## Vertragsgenerationen

`python3 -B scripts/altstand352.py ../Referenz` startet den Code der benannten eigenen Referenzfassung mit System-Python in einem frischen Testbestand. Jede der beiden Filialen hat 18 offene Fälle. Nach einem Seitenkonflikt und einer Wiederherstellung müssen die verbliebenen Fälle und der originale Klärverlauf zusammenpassen. Aufträge und historische Pausen bleiben unverändert. Im lokalen Vergleich von 3.24, 3.25, 3.26, 3.27 und den Revisionen R1 bis R4 waren das 288 Fälle mit 16 Konflikten und 16 Rückspielen. Das ist eine Prüfung der unterstützten öffentlichen Projektstände. Andere Bestände benötigen eine gesonderte Prüfung.
