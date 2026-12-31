# Die erste Schicht in 3.7

Eine Trainingsgruppe trifft ein, eine E-Mail meldet einen ruckelnden Laufgurt, und gleichzeitig steht eine Prüfung an. Ob die Trainierenden ausweichen können, siehst du auf der Karte. Wer die Meldung bearbeitet und wann die Technik den Platz wieder freigibt, hält der Manager fest.

## Start in zwei Fenstern

1. Die ZIP vollständig in einen neuen, beschreibbaren Ordner entpacken. Unter Windows 11 x64 `08_Simulator_Server.cmd` und dann `09_Manager.cmd` öffnen. Unter Linux x64 in zwei Terminals `sh Simulator_Server.sh` und `sh Manager.sh` ausführen. Beide Fenster geöffnet lassen. Die Browseransichten verwenden lokale Startadressen. Diese Adressen wie Passwörter behandeln.
2. **Studio Nord** und einen freien Testspielstand wählen. In der Spielwelt die angezeigte Manager-Version prüfen. Die ursprüngliche Übung verwendete Manager 0.6.0. Simulator und Partnerdienst starten zusammen. Der Manager bleibt austauschbar. Die optionale Eingangsbrücke ist nur für die Dateiprobe erforderlich.
3. **Ereignisse** öffnen und zunächst die Spieluhr pausieren. Für genau einen kontrollierten Fall **Einzeltest** verwenden. Für eine gewertete Mission **Spielbetrieb** wählen. Geräteübertragung und Belegungsmessung einschalten, wenn du Rückmeldungen und Zahlen im Manager sehen möchtest. Den angezeigten Einstellungen zustimmen. Bereits laufende Vorgänge vor Beginn prüfen.
4. Zum Wiederholen den Ausgangsstand sichern. Seed, Standort, Uhrzeit, Version, Eingriffe und Reihenfolge festhalten. Der Seed allein setzt frühere Entscheidungen oder einen bereits belegten Trainingsraum nicht zurück.

## Spielen und prüfen

Starte **Missionen → Feierabendwelle** und anschließend eine Stoßzeit mit zehn Gästen. Nach 20 Spielminuten ist die Gruppe angekommen. Gehe zurück zur Karte, beobachte Warteschlangen, weise bei besetzter Schicht eine Alternative zu oder erweitere den Gerätepark. Nach drei Stunden zählt die Zahl der abgeschlossenen Pläne. Es gibt fünf [Missionen](kampagne37.md) und bis zu 15 Sterne pro Standort. Übungen werden separat gewertet. Eine Übung arbeitet auf dem aktuellen Spielstand und kann Testverträge und Testbelege erzeugen.

## Einen Gerätehinweis bearbeiten

1. Im Simulator unter **Ereignisse** eine einzelne Kundenmail zum Gerät auslösen. Im Manager unter **Studiobetrieb → Posteingang** aktualisieren. Die Anfrage lesen, dem korrekten Inventarplatz zuordnen und als Aufgabe übernehmen. Die Zuordnung einer Mail allein sperrt das Gerät nicht.
2. Über **Entwurf anlegen** einen Textbaustein wählen oder selbst formulieren. Änderungen speichern, Verlauf ansehen und bei Bedarf **Intern prüfen** verwenden. Alle Schritte bleiben intern. Ein Beispiel und die Grenzen der Prüfung stehen unter [Antwortentwürfe](antwort37.md).
3. Für eine Störung im Simulator ein Gerät anklicken und einen Defekt auslösen. Den Unterschied zwischen einer Kundenbehauptung, einer technischen Zustandsmeldung und einer Freigabe prüfen. Bei eingeschalteter Geräteübertragung wirken wirksame Sperren der Verwaltung auf die Karte zurück.
4. In der Verwaltung unter **Geräte** eine Akte mit Seriennummer anlegen und einen Prüftermin mit Vorlauf und Zuständigkeit eintragen. Im Kalender den Termin öffnen. Einen Mangel und die Kosten des Einsatzes dokumentieren. Auch ein abgeschlossener Termin mit Mangel kann einen offenen technischen Auftrag hinterlassen.
5. Die simulierte Reparatur durchführen. Die positive Zustandsmeldung hebt die Sperre nicht automatisch auf. Erst nach fachlicher Prüfung die Freigabe mit einem Vermerk erfassen. Den Mailvorgang gesondert abschließen. Unter **Berichte & Verlauf** den Befund und die damalige Seriennummer kontrollieren.

Die [Geräteakte](geraete37.md) beschreibt Seriennummernwechsel und Rechte. Intervalle und Vorläufe sind frei wählbare Testwerte. Der Betreiber legt die notwendigen Prüfungen selbst fest. Ein automatisch erzeugter Prüfauftrag ist kein Nachweis einer durchgeführten Prüfung.

## Monat auswerten

In **Studiobetrieb → Monatsanalyse** den Wochenplan und einzelne Ausnahmen einstellen. Im Beispiel wurde erst ab 9 Uhr gemessen, obwohl das Studio bereits um 6 Uhr öffnete. Die ersten drei Stunden erscheinen als Lücke. In sieben Spieltagen erreichte dieser Beispieldatensatz 97,1 % Messabdeckung. Die [Definitionen und Rechenprobe](analyse37.md) helfen beim Vergleich. Für aufgezeichnete Eingangsdaten kann alternativ der [Dateieingang](eingang37.md) mit synthetischen EML- und JSON-Dateien gestartet werden.

## Kleine Bildschirme

Die Browserproben prüfen auch eine schmale Ansicht mit 395 Pixeln. Der geöffnete Browser und die lokalen Dienste laufen auf demselben Rechner. Der Test gibt den Dienst nicht im Netzwerk frei.

## Wechsel von 3.6 und Grenzen

Den alten Ordner erhalten. Vor jedem Wechsel alle Prozesse beenden und eine getrennte [Sicherung](sicherung.md) anlegen. Neue Version zunächst auf einem leeren Teststand ausprobieren. Für den Wechsel nur mit Kopien arbeiten. Ein alter Manager kennt die neuen Ansichten und Aktionen nicht. Einen bereits aktualisierten Bestand nicht ungesichert mit einem älteren Programm weiterführen. Die Wechselproben prüfen definierte Laborabläufe und ersetzen keine allgemeine Freigabe für beliebige Datenstände.

Für diese Übung ausschließlich synthetische Daten verwenden. Den Einstieg über das öffentliche Quellprojekt und das portable Paket beschreibt die [aktuelle Anleitung](Einstieg323.md). Echte Postfächer, Zustellung von Antworten, Hardwareabnahmen, Bankverkehr und ein durchgehender Produktionswechsel zu allen Partnern bleiben offen.
