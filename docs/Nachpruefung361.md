# R8c · Gerätewechsel und Abschaltung des lokalen Servers

Am 1. Januar 2027 zeigten die zusätzlichen Läufe nach dem [R8b-Prüfbericht](Pruefstand360.md) zwei weitere Befunde. Der dort verlinkte Programmstand und die Wiederholungen mit nachgeführter Dokumentation sind getrennte Läufe. Für eine stabile Ausgabe bleiben die [offenen Abnahmen](BACKLOG.md) maßgeblich.

## Gerätewechsel nach einer Minute

Der [Windows-Lauf mit Python 3.13 auf main](https://github.com/Griggelor/ShapeMyGym/actions/runs/53136817019/job/164545438412) verweigerte im App-Labor einen Wechsel genau am Ende des Zeitfensters. Beim ursprünglichen Vergleich kann die Rechnung `(1.001 + 60) - 60` den Wert `1.0009999999999977` liefern. Die Rückrechnung lag vor dem gespeicherten Beginn. Die Uhrzeit des ursprünglichen Prüfrechners ist unbekannt.

Die neue Abfrage vergleicht den Ablaufzeitpunkt des einzelnen Eintrags unmittelbar mit der aktuellen Uhr. Keine Toleranz und keine Verkürzung der Minute. Bei sechs festen Startwerten scheiterten vor der Korrektur alle sechs Abnahmen. Jetzt ist der Eintrag nach 59,999 Sekunden noch vorhanden und nach 60 Sekunden entfernt. Die Prüfung umfasst zusätzlich den vollständigen Gerätewechsel für beide Studios. Die fünf Tests im Modul bestanden mit Python 3.12 und der portablen Laufzeit 3.13 unter Linux. Diese Funktion gehört zum [App-Prüfverbund](Mitgliederverbund359.md).

## Laufende Simulatoraufträge abschließen

Im [Zusatzlauf des Entwicklungszweigs](https://github.com/Griggelor/ShapeMyGym/actions/runs/53136797378/job/164545377458) überschritten eine Anmeldung und die Konfiguration des zweiten Standorts die fünf Sekunden des Testclients. Beim Aufräumen war die Diagnosedatei noch offen. Das erste Problem ist weiter unter [SIM-07](BACKLOG.md#sim-07) erfasst.

Ein unabhängiger lokaler Versuch hielt eine Diagnosetransaktion offen. Der alte Server beendete das Backend, obwohl beide Testfälle noch einen laufenden HTTP-Auftrag hatten. Die Spielkonfiguration wurde zurückgerollt. Ein Versuch mit bloßem Warten auf die Verarbeitung hielt den Server bei einer untätigen Browser-Verbindung länger als acht Sekunden auf.

R8c gibt den lokalen Verbindungen beim Beenden kurz Gelegenheit zum Abschluss. Nach 250 ms beendet der Server die Leserichtung noch offener Verbindungen. Unvollständige Aufträge dürfen nicht ausgeführt werden. Der Server wartet auf die Verarbeitung bereits empfangener Aufträge, bevor er Spieluhr, Geräteverwaltung und Backend schließt. Bei blockiertem Datenträger kann ein laufender Vorgang weiterhin länger dauern.

Die neue Prüfung mit einer untätigen Verbindung und angehaltener Anmeldung scheiterte vor der Änderung. Danach bestanden sie und die vier bisherigen Testkanalprüfungen unter Linux mit Python 3.12 und portabel 3.13. In der zusätzlichen Gegenprobe schloss der untätige Server in 468 ms. Die beiden absichtlich verzögerten Anfragen überschritten die unveränderte Clientfrist. Nach Freigabe wurde jeweils der fachliche Abschluss und die verlorene Antwort aufgezeichnet. Die Konfiguration wurde bestätigt und die Datenbank war nach dem Stopp exklusiv verfügbar. Nach einer fehlenden Antwort zuerst den aktuellen Stand prüfen.

## Nachvollziehen

~~~sh
python -B -m unittest -v tests.test_mitgliederverbund359 tests.test_simulator.Kanalende tests.test_simulator.Testkanal
python -B scripts/modulpruefung3223.py
python -B scripts/check_portable.py --parallel --durchlaeufe 50
~~~

Die [Dauerprobe](Dauerprobe329.md) ist an den neuen Dienstprüfwert `793f2364c8f0f5a81a1f42475353a2509a3a0cdb077b9554f02b30a4b981c2d8` gebunden. R8b-Protokolle dürfen nicht angerechnet werden.
