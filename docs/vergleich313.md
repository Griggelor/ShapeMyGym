# Zwei Manager mit derselben Zutrittsfolge vergleichen

Im digitalen Zwilling einen Standort und den gewünschten Ausschnitt wählen, dann den Vergleich starten. Die Spalten A und B zeigen die Entscheidungen zweier unabhängig gestarteter Instanzen des Managers. In der Standardprobe verwenden beide dieselbe Version. **Aufnahme** zeigt das beobachtete Ergebnis. Zwei Manager können übereinstimmen und dennoch von der Aufnahme abweichen.

## Was die Probe misst

Der Vergleich prüft bis zu 24 Zutrittsentscheidungen in zeitlicher Reihenfolge. Unterstützt sind Monatsvertrag, Flex, U18, Zehnerkarte, Epassi, Wellpass und Tageskarte. Andere Kanäle, unbekannte Profile, Wochenkarten und weitere Zutritte zählen als ausgelassen. Bei gleichem Zeitstempel entscheidet die Eingabereihenfolge. Identische Ereigniskennungen werden nur einmal verarbeitet, widersprüchliche Einträge abgelehnt.

Ein separater Testlauf erzeugt einen leeren Studiobetrieb mit Demo-Verträgen am 27.12.2026. Der Vergleich kopiert die drei geschlossenen Datenbanken zweimal und startet je Kopie einen eigenen Simulator und einen eigenen Manager. Die HTTP-Anfragen bleiben lokal. Nach jedem erfolgreichen Besuch wird der Testgast ausgecheckt. Zwischen zwei Prüfungen vergeht eine Spielminute, damit die kurze Doppelscansperre unabhängig vom Tempo des Rechners abläuft.

Die Tarifprüfung nutzt die Berliner Uhrzeit des Originalereignisses mit Sommer- oder Winterzeit. Je Tarif wird derselbe Demo-Vertrag des Standorts verwendet. Guthaben und bereits erfolgte Besuche wirken innerhalb eines Durchlaufs weiter. Weder der Personenalias noch der beobachtete Ausgang steuern den Test. Vertragsgeschichte, Zahlungsstand, originale Zeitabstände und Partnerstörungen lassen sich aus einem Zutrittssignal allein nicht rekonstruieren. Laufende Spielstände bleiben unverändert.

## Wiederholung im entpackten Paket

Unter Linux im Ordner `ShapeMyGym` ausführen.

```sh
sh linux-python.sh -B scripts/twin_compare.py Beispiele/Zwilling-Nord.json
sh linux-python.sh -B scripts/twin_compare.py Beispiele/Zwilling-Sued.json
sh linux-python.sh -B scripts/generationstest.py --manager . --json
```

Unter Windows ist die vorgesehene Befehlszeile

```bat
runtime\python.exe -B scripts\twin_compare.py Beispiele\Zwilling-Nord.json
```

Nur an der Konsole lässt sich mit `--manager` ein anderer vertrauenswürdiger Paketordner mit `studio.py` wählen. Dieser Code wird lokal ausgeführt. Die Weboberfläche akzeptiert keinen Programmpfad. Ein schlankes Referenzpaket verwendet die Laufzeit des Hauptpakets und lädt seine eigenen Manager-Module. Bei Start- oder Protokollfehlern schlägt die Probe fehl.

Das JSON enthält `versions`, `results`, `skipped` und `different`. Je Ergebnis stehen die Ereigniskennung, der Tarif, UTC-Zeit und Berliner Uhrzeit sowie `observed`, `first`, `second` und `same` zur Verfügung. `different` zählt ausschließlich abweichende Entscheidungen zwischen beiden Managern. Ein erfolgreicher Programmlauf kann daher Unterschiede melden.

## Geprüft unter Linux mit gebündelter Laufzeit

- Nord und Sued jeweils 11 verglichene Zutritte aus 40 Ereignissen, 29 ausgelassen. Beide Manager trafen dieselben Entscheidungen. Bei Tageskarte, Wellpass und U18 wich das Ergebnis jeweils von der Aufnahme ab.
- Grenzprobe mit 29 Zeilen und 24 Prüfungen. Die späte U18-Probe um 23.59 Uhr Ortszeit wurde abgewiesen. Die Zehnerkarte erlaubte zehn Eintritte. Weitere Eintritte wurden abgewiesen. Sommer- und Winterzeit sowie die Behandlung doppelter Kennungen wurden geprüft.
- Der [Generationstest](generationstest.md) mit laufendem Managerwechsel ergab neun gleiche Vergleichswerte. Ein nativer Windows-Lauf ist noch offen.
