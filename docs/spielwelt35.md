# Die erste Trainingsrunde

**Ziel für die erste Schicht** · Bringe zehn zusätzliche Besucher durch die Zutrittskontrolle, unterstütze einen wartenden Gast und prüfe, ob die Warteschlange danach kürzer wird. Im zweiten Durchlauf lässt du die Gruppe unter denselben Bedingungen ohne Eingriff trainieren.

## In fünf Minuten durchs Studio

1. Starte unter Windows zuerst **08_Simulator_Server.cmd**, dann **09_Manager.cmd**. Unter Linux laufen `sh Simulator_Server.sh` und `sh Manager.sh` in zwei Terminals. Lass beide Prozesse geöffnet. Die Spielwelt wartet bei einer Trennung auf die Verwaltung. Für eine gemeinsame Runde genügt auch **01_Simulator.cmd**.
2. Öffne in Nord **Training → Stoßzeit starten → +10**. Die Uhr läuft 20 Spielminuten vor und hält anschließend an. Reguläre Ankünfte laufen parallel. Die Zahl der Freigaben hängt von der Zutrittsprüfung ab. Dabei entstehen Testverträge und gegebenenfalls Zahlungsbelege.
3. Klicke einen Gast auf der Karte oder in der Liste an. Vergleiche Trainingsziel, Wartezeit, Motivation und den letzten Grund für eine Veränderung. **Verlauf** zeigt die aktuelle Phase und bis zu 16 vorangegangene Abschnitte mit Dauer und Motivation. Die kleine Zeittaste rückt um die angezeigte Minutenzahl vor. Der gesamte Standort läuft mit.
4. Öffne das Gerät aus dem Trainingsplan und löse einen Defekt aus. Verfolge, wer den Satz unterbricht, eine andere Station wählt oder auf den nächsten Kurs wartet. Repariere die Station. Im Ferndienst entfallen persönliche Hilfe, Pausenangebot und Umleitung.
5. Drücke **Weiter** mit 1 oder 5 Spielminuten pro Sekunde. Für längere Läufe gibt es 15 und 60. Unter **Spielmodus** kannst du ganze Tage vorziehen. Vergleiche anschließend in **Bilanz** die abgeschlossenen Besuche, die Rückkehrquote und die Wartezeiten der neun Stationen. Eine Säule wählt einen Spieltag aus. Ein Klick auf eine Station bringt dich zurück zur Karte.

## Standort wechseln

Während des Wechsels zeigt die Auswahl weiter das bestätigte Studio. Aktionen und der Aufruf des Zwillings warten auf die neue Standortantwort. Schlägt das Laden fehl, nennt die Meldung den weiterhin aktiven Standort. Erst nach erfolgreichem Wechsel gehören Auswahl, Marke, Gastliste und Verweis zum Zwilling zusammen zum neuen Studio.

## Spielzeit und Bewegung

Die Uhr gehört zum Standort und läuft auch bei geschlossenem Browser weiter, solange die Simulation gestartet ist. Mit **Pause** in der Zeitleiste hältst du die Spielzeit an. Das kleine Pausensymbol neben dem Zoom stoppt nur die Animation. Im Zeitraffer kann die Karte mehrere Zwischenschritte überspringen. Ab einem Sprung von mehr als zwölf Minuten zeichnet sie direkt den bestätigten Zustand. Die Simulation bearbeitet weiterhin jede fällige Phase.

| Bedienung | Wirkung |
|---|---|
| Klick auf Person, Gerät oder Vorfall | Details und passende Aktionen öffnen |
| Mausrad oder Plus und Minus | Karte vergrößern oder verkleinern |
| Ziehen in der vergrößerten Karte | Ausschnitt verschieben und Kameranachführung lösen |
| Ganzer Kartenausschnitt oder Taste 0 | Zoom zurückstellen |
| F oder Vollbildsymbol | Große Karte öffnen. Erlaubt der Browser kein Vollbild, vergrößert sich die Ansicht innerhalb der Seite. Escape beendet die Großansicht. |
| Tab bis zur Karte, dann G oder T | Gäste oder Trainingsstationen durchgehen. Umschalt kehrt die Richtung um. |
| Pfeiltasten, Enter oder I | Bereiche wählen, öffnen oder zum Vorfall gehen |

Auf der Straße laufen Passanten. Die Rezeption zeigt Personal in besetzten Schichten. Die trainierenden Personen entsprechen den Besuchen. Pro Raum erscheinen bis zu zwölf reguläre Gäste einzeln, darüber die Zahl weiterer Personen. Die Auswahl der Person hat Vorrang. Für zusätzliche Personen ohne Check-in gibt es eigene Vorfallsmarker. Alle regulären Besuche bleiben in der Liste abrufbar.

## Welche Entscheidungen haben Folgen?

- **Warten** kostet Zeit und kann die Motivation senken. Ein früher Wechsel kann helfen. Wer anderen Gästen ausweicht, landet möglicherweise weiter hinten in einer neuen Schlange. Einen begonnenen Gerätesatz setzt die Person nach einer Pause mit der Restzeit fort. Ein Kurs folgt seinem gemeinsamen Zeitfenster.
- **Störungen** kannst du an der Station oder über die Schicht auslösen. Eine Meldung aus der Schicht wird dort bearbeitet. Bei starkem Andrang zeigen die Warteschlangen, welche Bereiche knapp werden. Unter **Bilanz** zählt die Wartezeit jeder Person einzeln, auch beim Warten auf den Kursbeginn.
- **Ohne Check-in** zählt als zusätzliche Person vor Ort. Öffne das Fragezeichen und mache einen Rundgang. Für ein unbesetztes Studio aktiviere unter **Schicht** den Ferndienst. Testsignale können widersprüchlich sein. Zuordnung, Auskunft, Rechnungsfreigabe und Mahnwesen bleiben in der Verwaltung. Siehe [Ferndienst](nachtschicht.md).
- **Soziale Effekte** sind unter **Schicht → Regeln** einschaltbar. Gemeinsames Training, Gespräche, Beschwerden, Empfehlungen und persönliche Erlebnisse können die Entwicklung verändern. Bei aktiver Automatik schreibt ein Teil der Gäste eine Bewertung. Schichtstimmung, Ruf und persönliche Motivation sind verschiedene Größen. Eine gut trainierende Gruppe kann auf ein Team mit vielen versäumten Schichtaufgaben treffen.
- **Entwicklung** zeigt die Bilanz über sechs Stufen, wechselnde Wochenziele, Stammgäste, vier Tageszeiten und die letzten 14 Spieltage. Die Uhr unterstützt bis zu 366 × 1.440 vergangene Minuten je Spielstand. Die Kosten der Eingriffe und der Besuchswert ergeben einen Modellbetrag ausschließlich fürs Spiel. [So wird gerechnet](saison35.md).

## Den Manager gezielt testen

**Einzelprobe** · Starte einen Besuch im Reiter **Besuch**. Manuelle Gäste bleiben kontrollierbar, bis du sie auscheckst oder in **Training** den Plan startest. Bedienung von Raum oder Spind während der Automatik gibt dir wieder die Kontrolle. Ein schon laufender Besuch aus 3.4 behält seine alte Abreiseplanung bis zur Übernahme oder zum manuellen Wechsel. Eine abgelehnte Person erhält keinen Trainingsplan. Die drei Kursmatten bilden lokale Gruppentermine ab. Verbindliche Kursbuchungen in der Verwaltung werden separat im Studio geprüft.

**A/B-Vergleich** · Beginne mit derselben geschlossenen Sicherung in zwei getrennten Laborordnern. Verwende dieselbe Version, Startzeit, denselben Standort und dieselben Einstellungen. Stelle für einen isolierten Versuch vor dem ersten Start die täglichen Besuche auf 0, den Startwert auf 42 und die Störungsquote auf 0. Deaktiviere automatische Vorfälle. Starte jeweils +10. Löse in B einen Defekt an einem belegten Gerät aus, repariere es nach fünf Minuten und gehe weitere 175 Minuten vor. In A gehe ebenfalls 180 Minuten vor. Vergleiche die JSON-Exporte der Bilanz, das Standortprotokoll und die Belege im Manager. Ein Startwert allein setzt einen fortgeschrittenen Spielstand nicht zurück.

[Zwei ausführbare Vergleiche mit Beispielergebnissen](vergleich35.md)

**Schnittstellen** · Welt, Zeit und Trainingsmodell laufen auf der Serverseite. Die Karte sendet nur bewusste Befehle. Öffnen, Zoomen und Aktualisieren treffen keine Zugangsentscheidung. `sim.state` ergänzt `training` und `season`. `sim.life` mit `cmd=wave` und `count=4`, `10` oder `16` verlangt eine pausierte Uhr. `cmd=training` verwendet `intervention` und `target`. Dies sind lokale Steuerbefehle der Testleitung. Der separat laufende Manager und das Partnerprofil benötigen keine dieser Erweiterungen. Der [Vertrag zur Kopplung](kopplung32.md) bleibt bei Version 1. [Trainingsmodell und Befehle](training35.md) · [Partnergrenzen](protokolle34.md).
