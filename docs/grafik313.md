# Die Spielwelt in 3.13

## Stoßzeit im unbesetzten Studio

Oben trainieren die Gäste. Unten wechseln sie die Kleidung, checken ein oder verlassen das Studio. In diesem Beispiel siehst du **13 Gäste**. Die vier mintfarbenen Zähler verteilen sie auf Cardio (5), Kraft (5), Kursraum (2) und Umkleide (1). Zwei davon warten auf einen Platz. Ihre Sprechblasen zeigen die Position in der jeweiligen Schlange.

1. Wähle im Simulator oben links den Standort. Öffne **Einstellungen → Betrieb** und wähle **Ohne Personal starten** oder **Empfang besetzen**. Die Betriebsart gilt für diesen Standort. Achte beim Wechsel auf die Leuchtschrift links, auf den Dachstreifen und auf den Empfang.
2. Gehe zu **Spielwelt → Training**. Mit **Stoßzeit** entsteht eine Besuchergruppe. Lass mit **+ 5 min** Zeit vergehen. Wer Zutritt erhält und welche Station frei ist, entscheidet der jeweilige Spielstand.
3. Klicke einen Gast an und vergleiche seine Phase mit der Bewegung in der Karte. Am Laufband bewegt sich die Lauffläche, am Ergometer folgen die Pedale den Füßen. Wer wartet, schaut aufs Handy. Klicke ein Gerät an, um Belegung und Warteschlange zu prüfen.
4. Zum Vergrößern verwende das Mausrad oder die Schaltflächen **+** und **−**. Verschiebe die vergrößerte Karte durch Ziehen. Mit Tastaturfokus auf der Karte wechselt **G** zwischen Gästen, **T** zwischen Trainingsgeräten, jeweils mit **Umschalt** rückwärts. **0** zeigt das ganze Studio, **F** öffnet die große Ansicht und **Esc** schließt sie.
5. Die beiden Pausenfunktionen sind getrennt. Auf der Karte hält das Pausensymbol unten rechts die Bewegungen an. In der Zeitleiste unter der Karte steuerst du die Spielzeit. Halte auch die Spielzeit an, wenn du einen unveränderten Stand betrachten möchtest. Bei Fokus auf der Karte schaltet die Leertaste die Spielzeit um.

## Nacht und Ferndienst

Das mintfarbene Schild **FERN** und das Terminal mit **SELF CHECK-IN** kennzeichnen den Betrieb ohne Personal. Der Monitor zeigt die gewählte Quelle für Hinweise. **SENSOR**, **VIDEO** und **MELDEN** stehen für simulierte Erkennung und manuelle Meldung. Die Anzeige selbst greift auf keine Kamera zu. Die Uhr über dem Aufzug folgt der Studiozeit.

Im Spiel gelten feste Lichtphasen. Von 6 bis 8 Uhr und von 19 bis 22 Uhr herrscht Dämmerung, von 8 bis 19 Uhr Tageslicht, sonst Nacht. Die Fenster wechseln Reflexe und Lichtfarbe, die Fassade und der Gehweg leuchten abends. Öffnungszeiten und Zugangsrechte bleiben unabhängig davon.

## Empfang mit Personal

Bei **TEAM** steht eine Empfangskraft an der Theke. Die Außenwelt dient der Orientierung. Die beiden Studios unterscheiden sich durch Hintergrund und Dekoration. Die Motive sind frei gestaltet. Die Empfangskraft und die Passanten vor dem Studio zählen nicht zur Belegung.

## Was die Karte prüfbar macht

Die Gäste in den Räumen stammen aus dem Besuchs- und Trainingszustand. Zusätzliche Personen ohne Check-in erscheinen, wenn die Simulation einen entsprechenden Vorfall erzeugt. Die Ansicht trifft keine Entscheidungen über Zutritt, Rechnung oder Mahnung. Ein Pixelbild belegt auch keine Identität.

Der Renderer in `web/sim/world.js` arbeitet mit 640 × 388 Bildpunkten. Er berechnet die Kulissen bei Änderung von Standort, Stundenstand, Lichtphase, Betriebsart oder Geräteanordnung neu. Die Vordergrundanimation verwendet eine eigene Zeitbasis. Das hält die Bewegung vom Zufallsgenerator der Simulation getrennt. Bei wiederholten Tests vergleiche die Gäste, die Belegung und das Protokoll. Die genaue Position eines vorbeifahrenden Autos kann dabei abweichen.

## Browserproben

Im Paketverzeichnis einzeln ausführen und das Testfenster bis zum Ergebnis im Vordergrund lassen. Die Proben verwenden temporäre Daten.

| Bereich | Windows | Linux |
| --- | --- | --- |
| Karte, Bedienelemente, Kopplung | `03_Simulator_Browsertest.cmd` | `sh linux-python.sh -B tests/browser/run.py --simulator` |
| Trainingsabläufe | `15_Training_Browsertest.cmd` | `sh linux-python.sh -B tests/browser/run.py --training` |
| Ferndienst und Fallbearbeitung | `07_Ferndienst_Browsertest.cmd` | `sh linux-python.sh -B tests/browser/run.py --night` |

Die Kartenprobe in `tests/browser/world.js` prüft zusätzlich die Uhr bei belegtem Empfang, den Wechsel zwischen beiden Betriebsarten, die Beleuchtung bei Nacht sowie Bewegung und Stillstand von Laufband und Schwungrad. Der Test vergleicht Bildausschnitte innerhalb desselben Browsers. Für die optische Beurteilung bleiben die drei Aufnahmen oben die Referenz.

## Prüfergebnis dieser Runde

Auf Linux mit Qt WebEngine bestanden die drei Browserläufe mit **17/17**, **12/12** und **9/9** Prüfgruppen. Die Kartenprüfungen sind Teil der 17 Gruppen. Beide Standorte wurden geprüft.

Eine lokale Zeitmessung ergab bei neun besetzten Stationen im Ferndienst in Nord um 22 Uhr durchschnittlich 8,02, 6,37 und 5,17 Millisekunden pro Neuzeichnung in drei Durchläufen. Jeder Durchlauf umfasste 80 synchrone Aufrufe von `world.update({minute:i%60})` mit anschließendem Auslesen eines Bildpunkts. Hintergrund und Geräteplan blieben gleich. Das ist eine Stichprobe für eine einzelne Browserumgebung. Die Bildrate auf anderen Rechnern und die Kosten eines Standortwechsels lassen sich daraus nicht ableiten. Eine native Windows-Prüfung bleibt offen.
