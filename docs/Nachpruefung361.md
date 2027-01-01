# R8c und R8d · Gerätewechsel und Abschaltung des lokalen Servers

Am 1. Januar 2027 zeigten die zusätzlichen Läufe nach dem [R8b-Prüfbericht](Pruefstand360.md) zwei weitere Befunde. Der dort verlinkte Programmstand und die Wiederholungen mit nachgeführter Dokumentation sind getrennte Läufe. Für eine stabile Ausgabe bleiben die [offenen Abnahmen](BACKLOG.md) maßgeblich.

## Gerätewechsel nach einer Minute

Der [Windows-Lauf mit Python 3.13 auf main](https://github.com/Griggelor/ShapeMyGym/actions/runs/53136817019/job/164545438412) verweigerte im App-Labor einen Wechsel genau am Ende des Zeitfensters. Beim ursprünglichen Vergleich kann die Rechnung `(1.001 + 60) - 60` den Wert `1.0009999999999977` liefern. Die Rückrechnung lag vor dem gespeicherten Beginn. Die Uhrzeit des ursprünglichen Prüfrechners ist unbekannt.

Die neue Abfrage vergleicht den Ablaufzeitpunkt des einzelnen Eintrags unmittelbar mit der aktuellen Uhr. Keine Toleranz und keine Verkürzung der Minute. Bei sechs festen Startwerten scheiterten vor der Korrektur alle sechs Abnahmen. Jetzt ist der Eintrag nach 59,999 Sekunden noch vorhanden und nach 60 Sekunden entfernt. Die Prüfung umfasst zusätzlich den vollständigen Gerätewechsel für beide Studios. Die fünf Tests im Modul bestanden mit Python 3.12 und der portablen Laufzeit 3.13 unter Linux. Diese Funktion gehört zum [App-Prüfverbund](Mitgliederverbund359.md).

## Laufende Simulatoraufträge abschließen

Im [Zusatzlauf des Entwicklungszweigs](https://github.com/Griggelor/ShapeMyGym/actions/runs/53136797378/job/164545377458) überschritten eine Anmeldung und die Konfiguration des zweiten Standorts die fünf Sekunden des Testclients. Beim Aufräumen war die Diagnosedatei noch offen. Das erste Problem ist weiter unter [SIM-07](BACKLOG.md#sim-07) erfasst.

Ein unabhängiger lokaler Versuch hielt eine Diagnosetransaktion offen. Der alte Server beendete das Backend, obwohl beide Testfälle noch einen laufenden HTTP-Auftrag hatten. Die Spielkonfiguration wurde zurückgerollt. Ein Versuch mit bloßem Warten auf die Verarbeitung hielt den Server bei einer untätigen Browser-Verbindung länger als acht Sekunden auf.

R8c gibt den lokalen Verbindungen beim Beenden kurz Gelegenheit zum Abschluss. Nach 250 ms beendet der Server die Leserichtung noch offener Verbindungen. Unvollständige Aufträge dürfen nicht ausgeführt werden. Der Server wartet auf die Verarbeitung bereits empfangener Aufträge, bevor er Spieluhr, Geräteverwaltung und Backend schließt. Bei blockiertem Datenträger kann ein laufender Vorgang weiterhin länger dauern.

Die neue Prüfung mit einer untätigen Verbindung und angehaltener Anmeldung scheiterte vor der Änderung. Danach bestanden sie und die vier bisherigen Testkanalprüfungen unter Linux mit Python 3.12 und portabel 3.13. In der zusätzlichen Gegenprobe schloss der untätige Server in 468 ms. Die beiden absichtlich verzögerten Anfragen überschritten die unveränderte Clientfrist. Nach Freigabe wurde jeweils der fachliche Abschluss und die verlorene Antwort aufgezeichnet. Die Konfiguration wurde bestätigt und die Datenbank war nach dem Stopp exklusiv verfügbar. Nach einer fehlenden Antwort zuerst den aktuellen Stand prüfen.

## R8d · Lesevorgang beim Beenden unter Windows

Beide Windows-Prüfungen mit [Python 3.12](https://github.com/Griggelor/ShapeMyGym/actions/runs/53138062860/job/164549334207) und [Python 3.13](https://github.com/Griggelor/ShapeMyGym/actions/runs/53138062860/job/164549334493) meldeten unter R8c denselben Fehler. Die angehaltene Anmeldung lieferte ihre vollständige Antwort, doch der Server beendete sich bei weiter geöffneter untätiger Verbindung nicht innerhalb von fünf Sekunden. Beide Linux-Laufzeiten hatten diese Probe bestanden. Auf das Beenden der Leserichtung über den Socket allein war somit kein Verlass.

R8d prüft im lokalen HTTP-Leser beim Warten auf weitere Daten spätestens nach 100 ms erneut das Stoppsignal. Die normale Lesefrist bleibt bei 20 Sekunden. Eine Abbruchanforderung beendet das Warten auf weitere Daten nach der kurzen Frist des Servers. Die Verarbeitung einer bereits vollständig eingelesenen Anfrage und ihre Antwort bleiben möglich. Die Tests verwenden dieselben Fristen wie im fehlgeschlagenen Lauf. Der Dienstprüfwert ändert sich auf `a15f79c7b353682ca09c01e9078871a2979b25ccf75d28e889d86e37c5c5df0a`. Die vorangegangene Dauerprobe gehört nur zu R8c.

## Nachvollziehen

~~~sh
python -B -m unittest -v tests.test_mitgliederverbund359 tests.test_simulator.Kanalende tests.test_simulator.Testkanal
python -B scripts/modulpruefung3223.py
python -B scripts/check_portable.py --parallel --durchlaeufe 50
~~~

Die [Dauerprobe](Dauerprobe329.md) für R8c war an den Dienstprüfwert `793f2364c8f0f5a81a1f42475353a2509a3a0cdb077b9554f02b30a4b981c2d8` gebunden. R8b-Protokolle dürfen nicht angerechnet werden.

## Nachweise zum Paket R8d

[Geprüfter Programmstand](https://github.com/Griggelor/ShapeMyGym/commit/3971b367339643bd97d37de377e69b56d82541962bd55e4cf0173d0ce6d623b7) · [Fachprüfungen](https://github.com/Griggelor/ShapeMyGym/actions/runs/53139074618) · [Plattformen und Last](https://github.com/Griggelor/ShapeMyGym/actions/runs/53139074639)

Der Programmstand bestand alle 24 GitHub-Jobs im ersten Durchlauf. Die erneute Prüfreihe enthält alle vier Diagnosefolgen mit je drei Serien zu zehn Tests sowie 200 Abschaltungen unter Last. Die 120 Diagnoseausführungen sind Wiederholungen von zehn verschiedenen Prüfungen. Die Paketkennungen und Ergebnisse wurden nach dem Bau als Dokumentation nachgeführt.

| Prüfumgebung | Bestanden | Ausgelassen | Fehler |
| --- | ---: | ---: | ---: |
| Linux 3.12 · GitHub | 1.821 | 11 | 0 |
| Linux 3.13 · GitHub | 1.821 | 11 | 0 |
| Windows 3.12 · GitHub | 1.811 | 21 | 0 |
| Windows 3.13 · GitHub | 1.811 | 21 | 0 |
| Linux x64 · private Paketlaufzeit 3.13.5 | 1.823 | 9 | 0 |

Pro Kombination umfasst die vollständige Sammlung 1.832 Fälle. Unter Windows laufen vier Gruppen mit 424, 442, 558 und 408 Tests. Auslassungen betreffen die Plattform, die Paketlaufzeit und den [separaten PostgreSQL-Lauf](https://github.com/Griggelor/ShapeMyGym/actions/runs/53139074639/job/164552467226). Wiederholungen und Zusatzserien zählen getrennt.

Die unveränderte Abschaltprüfung mit gehaltener Anmeldung und untätiger Verbindung lief auf [Windows 3.12](https://github.com/Griggelor/ShapeMyGym/actions/runs/53139074618/job/164552467132) und [Windows 3.13](https://github.com/Griggelor/ShapeMyGym/actions/runs/53139074618/job/164552467288). Beide Jobs bestanden die Prüfung und die zwei ursprünglich von der Zeitüberschreitung betroffenen Simulatorabläufe. Die Wiederholungen bestanden ebenfalls unter Linux. Die separaten Kurzläufe erreichten in je zehn Starts und zwanzig Messungen maximal [1.156 ms unter 3.12](https://github.com/Griggelor/ShapeMyGym/actions/runs/53139074618/job/164552467204) und [1.192 ms unter 3.13](https://github.com/Griggelor/ShapeMyGym/actions/runs/53139074618/job/164552467123). Je ein kontrollierter Abbruch und zehn Teilprotokolle wurden abgewiesen. Die früheren sporadischen Windows-Zeiten bleiben unter QS-08 und SIM-07 offen.

Die [Windows-Paketprüfung](https://github.com/Griggelor/ShapeMyGym/actions/runs/53139074639/job/164552467449) verwendet einen isolierten Nachbau. Er bestand 50 Durchläufe mit einer maximalen Abschaltzeit von 202 ms. Die private Linux-Ausgabe bestand ebenfalls 50 Durchläufe mit maximal 933 ms. Der Paketprüfer wies den unvollständigen Dauernachweis erwartungsgemäß ab. Für die Abnahme auf Windows 11 x64 die [separate Paketprüfung](Paketwechsel352.md) in einer frisch entpackten Kopie mit `67_Paketpruefung.cmd` ausführen. Maßgeblich sind `bestanden=true`, `durchlaeufe=50` und das Manifest des tatsächlich ausgelieferten ZIP.

Auf dem unveränderten Linux-Paket bestätigte der Vergleich R8b → R8d → R8b jeweils neun Tabellen beider Studios, zwei Buchungen und insgesamt 8.980 Cent Testzahlungen. Rückspiel und Abgleich dauerten 142 und 239 ms. Spätere Änderungen werden bei der Rückkehr nicht übernommen. Die Architekturprobe bestätigte je Standort einen letzten Kursplatz, einen Konflikt, das Nachrücken und ein unabhängiges Laborsignal. Der Postfachabgleich im Arbeitsbereich hielt über je zwei Neustarts je Standort und ließ die Originalbestände unverändert.

### Herkunft der privaten Testausgabe

Der [Quellvergleich auf GitHub](https://github.com/Griggelor/ShapeMyGym/actions/runs/53139074618/job/164552466902) und der lokale Baucommit `d49aed6e7377064af5f1871f4651ad1338f6e3a8` ergeben dasselbe normalisierte Quellmanifest. Die Zahlen in diesem Abschnitt wurden nach dem Paketbau ergänzt. Die private Ausgabe ist nicht als Gesamtpaket signiert. Die Offline-APK trägt eine Testsignatur. Die Prüfsummen dienen dem Inhaltsvergleich.

| Bestand | SHA-256 |
| --- | --- |
| ShapeMyGym_3.27.0_R8d_Portabel_x64.zip | `a985d5ce867e9f0667750a2162b7223e7307b88737b21d6f14171ff5277cffc4` |
| ShapeMyGym_3.27.0_R8d_Herkunft.json | `1cced8750632ce211664b89127b7130f01cb2838a50f095443888b2a58944bb5` |
| Paketmanifest für 1.056 Dateien | `fefd41c84d97f83d7cf859c34494467438161f2caf77c6a8f939ca096ab1e1ee` |
| Quellmanifest für 1.013 Dateien | `c71c9274660c8244ba1e4d6e09fc01efb7df6bae2a27d79adef5b46039f6e27a` |

### Offene Abnahme

Am 1. Januar 2027 um 13:34:48 Uhr MEZ startete der Dienst in einer getrennt entpackten R8d-Kopie mit automatischen Sicherungen. Ein Abschluss ist frühestens am 4. Januar um 13:34:48 Uhr MEZ möglich. Die Fortdauer der Umgebung und ein vollständiger Nachweis sind offen. Die [Auswertung](Paketwechsel352.md) benötigt 8.641 lückenlose Messpunkte und zwei übereinstimmende Prüfungen desselben Dienststands. Ein abgeschlossener lokaler Lauf belegt noch keine Übernahme auf einen zweiten Rechner. Für die weiteren Freigaben gelten die Kriterien aus dem [Backlog](BACKLOG.md).
