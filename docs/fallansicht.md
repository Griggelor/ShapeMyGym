# Zutrittsfälle im Labor 3.1

Die Fallakte gehört zur Studioverwaltung. Das Spiel bildet den tatsächlichen Besuch ab. Der Testdienst liefert einen Hinweis zum Durchgang. Auch bei einem hohen Modellwert kann ein Fehlalarm vorliegen. Die Videooption simuliert eine Zählung und arbeitet ohne Kamera, Bilder oder Namen. Die Zuordnung zur möglichen einlassenden Person entsteht erst in der Verwaltung.

## Probe ab Nord

1. Im Simulator unter **Schicht → Regeln** das **Studio ohne Personal** einschalten. **Videoauswertung** oder **Zählsensor** mit normalem Signal wählen und speichern. Die genaue Bedienung des Ferndienstes beschreibt die Spielanleitung.
2. Unter **Einlass testen** einen berechtigten Vertrag auswählen. **Eine Karte, zwei Personen** auslösen. Über **Fälle prüfen** die Verwaltung desselben Spielstands öffnen. War die Verwaltung schon offen, unter **Zutrittsfälle** neu laden. Die Fallnummer beginnt mit ZF.
3. Quelle, Uhrzeit und Leser mit den bestätigten Türöffnungen vergleichen. Die Zeiten sind sekundengenau in Berliner Zeit angegeben. Das Suchfenster gilt vor und nach der Meldung. Ein Treffer ist ein möglicher Zusammenhang. Auch bei nur einem Treffer muss die Leitung die Öffnung selbst markieren. Bei unklarer Richtung oder fehlender bestätigter Öffnung ist keine Anfrage möglich.
4. Eine Wartefrist von 1 bis 30 Kalendertagen wählen und **Auskunft anfragen**. Die Verwaltung speichert die Nachricht im lokalen Testpostfach des zugeordneten Mitglieds. Es wird keine externe Nachricht verschickt.
5. Die Leitung kann die Antwort im Fall simulieren. Für eine getrennte Rollenprobe mit Vertrag #1 in Nord die Verwaltung desselben Spielstands in einem zweiten Fenster öffnen. Dort die Leitung abmelden und **Mitglied · privat** wählen. Im **Testpostfach** sieht das Mitglied nur seine offenen Anfragen. Nach der Antwort die Ansicht der Leitung neu laden.
6. Bei einer Abrechnung zuerst Empfänger, Betrag und Grundlage prüfen, dann die Freigabe ankreuzen und **Tageskarte berechnen**. Die Verwaltung erzeugt einen lokalen Beleg für den vergangenen Besuch, ohne weiteres Besuchsguthaben oder ein neues Mandat. Ein Gastname erzeugt dafür einen separaten Testdatensatz. Ausschließlich erfundene Namen einsetzen.

## Entscheidung und Nachverfolgung

| Situation | Verhalten in der Verwaltung |
|---|---|
| Mehrere passende Öffnungen | Keine Vorauswahl. Nur bei begründeter Zuordnung fortfahren. |
| Fehlalarm oder keine tragfähige Zuordnung | Offen lassen oder **Ohne Rechnung einstellen** bestätigen. Der Verlauf bleibt sichtbar. |
| Gast benannt | Nach Prüfung kann der Beleg an den Gast gehen. |
| Keine Auskunft oder Frist abgelaufen | Die einlassende Person erscheint als vorgeschlagener Empfänger. Eine Zahlungspflicht ergibt sich aus der Simulation nicht. Die Leitung entscheidet über den Testbeleg. |
| Einlass bestritten | Die Abrechnung ist gesperrt. Die Leitung kann den Vorgang ohne Rechnung einstellen. |
| Rechnung bereits erstellt | Unter **Beleg öffnen** Testzahlung, Gutschrift oder Widerspruch bearbeiten. Ein aktiver Widerspruch stoppt das Mahnverfahren für diese Rechnung. |
| Zweites Fenster hat den Stand geändert | Neu laden und die Entscheidung anhand des aktuellen Verlaufs prüfen. |

Für die Frist zählt der Spielkalender. Eine Anfrage am Montag mit zwei Tagen Wartefrist wechselt am Mittwoch um 00:00 Uhr Berliner Zeit auf **Frist abgelaufen**. Eine verspätete Antwort bleibt bis zur Entscheidung möglich. Weder der Zeitablauf noch ein Sensorwert löst eine Rechnung aus.

**Mahnwesen** öffnet die Finanzansicht mit dem aktuellen Beleg als Filter. **Alle Hinweise** hebt den Filter auf. Für den ersten Entwurf die Spieluhr bis zur eingestellten Mahnfrist nach Fälligkeit vorlaufen lassen. Danach die Verwaltung aktualisieren und bei Bedarf **Beitragslauf** ausführen. **Ansehen → Ins Testpostfach** gibt einen Entwurf lokal frei. Der Ablauf im [Finanzhandbuch](finance.md) gilt auch für diese Tageskarte.

Die Leitung sieht alle Fälle am gewählten Standort. Die Übersicht unter **Zutrittsfälle** zählt offene Vorgänge einschließlich ausstehender Antworten. Über **Mit Rechnung** bleiben abgeschlossene Fälle mit dem aktuellen Zahlungssaldo auffindbar. Die Finanzrolle arbeitet ausschließlich an den Belegen. Service und Technik erhalten keine Fallakten. Der separate Verwaltungsstart außerhalb des Spielstands hat kein Postfach für diese Vorfälle.

## Wiederholbarer Browsertest

Im entpackten Laborordner unter Linux `sh linux-python.sh -B tests/browser/run.py --night` aufrufen. Der Lauf öffnet eine eigene temporäre Datenbank mit den lokalen Diensten. Das Testskript wechselt für den Direktlink im selben Browserfenster zur Verwaltung. Die vorherige Spielwelt darf im getrennten Fenster geöffnet bleiben.

Auf Linux wurden im eingebetteten Chromium die neun Prüfungen bei 1460 × 1000 und 385 × 810 Pixeln bestanden. Geprüft wurden der Betrieb ohne Personal, ein Fehlalarm, zwei Durchgänge mit zusätzlichen Personen, die Direktnavigation, die freie Auswahl bei mehreren Öffnungen, die Rechnung bei verweigerter Auskunft, die Antwort des Mitglieds, der Gastbeleg einschließlich Standortwechsel nach Sued und der Mahnentwurf nach einem Spieltag. Das ist eine lokale Funktionsprobe. Native Windows-Tests und echte Partnerfreigaben sind davon unabhängig.
