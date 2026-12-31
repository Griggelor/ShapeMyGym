# Ein Studio ohne Empfang betreiben und testen

**ShapeMyGym 3.13 · 29. Dezember 2026**
Beispiel für einen Abend in Nord. Der Eingang ist unbesetzt, die Leitung arbeitet aus der Ferne. In Sued ist der Empfang besetzt. Für den Rundgang reichen das entpackte Paket und der lokale Browser. Bitte ausschließlich synthetische Daten verwenden.

## In fünf Schritten durch den Abend

1. **Starten.** Unter Windows 11 x64 zuerst **08_Simulator_Server.cmd**, dann **09_Manager.cmd** aufrufen. Unter Linux x64 je ein Terminal für `sh Simulator_Server.sh` und `sh Manager.sh` verwenden. Bei beiden Starts denselben Spielstand wählen. Beide Prozesse offen lassen. Die Leitung im Manager öffnen.
2. **Studio einrichten.** Im Manager oben Nord wählen. Auf der Übersicht **Standort einrichten** öffnen und **Ohne Personal** speichern. Im Spiel steht jetzt **Ferndienst**. Das Einstiegsprofil alter und neuer Spielstände bleibt aus Kompatibilitätsgründen erhalten. Auch im Spiel gibt es **Ohne Personal starten**. Für Sued einen besetzten Empfang einstellen. Das Profil eines Standorts lässt sich im Manager als JSON übertragen.
3. **Eine Störung bearbeiten.** In der verbundenen App-Vorschau eines Testmitglieds die Studiohilfe öffnen. Ein Problem an Laufband 1 melden. Im Manager den Posteingang prüfen und antworten. In der Spielwelt eine Station auswählen und einen Defekt auslösen. Bei aktivierter Gerätetelemetrie die Meldung in der Verwaltung prüfen. Ein Mitgliederhinweis allein belegt keinen Defekt. Reparatur und Freigabe getrennt nachvollziehen.
4. **Doppelzutritt prüfen.** Unter **Schicht** einen zusätzlichen Durchgang auslösen. Den Hinweis im Manager bei **Zutrittsfälle** über Zeit, Leser und mögliche Einlasser prüfen. Die Leitung verantwortet Rückfrage, Zuordnung und gegebenenfalls Tageskartenrechnung. Prüffristen und offene Forderungen bleiben im Manager. Die Videofunktion erzeugt Testmeldungen. Es wird keine Kamera angesprochen.
5. **Beobachten.** Im Simulator oben **Zwilling ↗** öffnen und **Spiegelung starten**. In der Spielwelt **Stoßzeit** wählen, die Zeit fortschalten und im Zwillingsfenster **Spielwelt & Manager** filtern. Die Spiegelung wieder stoppen. Alternativ den Beispieltag laden und bei 17.40 Uhr die Freigabe und das Doppelsignal nebeneinander prüfen. Der Zeitregler ändert nur die Ansicht. Zum vollständigen Vergleich der Beispielzutritte **Beispieltag**, **Alle Kanäle** und **Zum Ende** wählen.

## Was gehört wohin?

| Bereich | Verantwortung | Grenze |
| --- | --- | --- |
| Spielwelt | Gäste, Uhr, Warteschlangen, Geräte, Beschwerden und Sensormeldungen | Erzeugt Übungen und zeigt die Folgen |
| Partnersimulation | Testantworten für Leser, Firmenfitness und Zahlungsdienste | Keine echten Zahlungsvorgänge |
| Separater Manager 0.12.0 | Standortregeln, Mitglieder, Post, Wartungen, Fallbearbeitung, Forderungen und Auswertungen | Echte Partnerverträge und Betriebsfreigaben stehen aus |
| Digitaler Zwilling | Wahlweise Ereignisse übernehmen, wiedergeben und Tarifentscheidungen in zwei isolierten Testläufen vergleichen | Kann keine reale Tür oder Abrechnung ansteuern |
| App | Mitgliederhilfe, Trainings- und Servicefunktionen | Die beiliegende APK läuft offline. Nachrichtenversand über die verbundene Vorschau testen |

## Daten übernehmen und sichern

| Ziel | Bedienung | Inhalt |
| --- | --- | --- |
| Studio konfigurieren | Manager → Standort einrichten → Profil exportieren oder einlesen | Ein Standort mit seinem Regelstand |
| Spielweise übertragen | Simulator → Ereignisse → Konfiguration | Ereignisprofil und Simulationseinstellungen |
| Aufzeichnung teilen | Zwilling → Archiv & Sicherung → Ereignisse exportieren | Gesamter Verlauf des gewählten Standorts im Austauschformat |
| Aufzeichnung sichern | Zwilling → Archiv & Sicherung → Zwilling sichern | Verlauf und Kanalauswahl mit Prüfsumme |
| Fachlichen Stand sichern | Manager → Einstellungen → Datensicherung → Sicherung erstellen | ZIP der drei Datenbanken beider Standorte mit Manifest |
| Gesamten Versuch wiederholen | Spieluhr beider Standorte pausieren, Eingänge stoppen, Fachstand und beide Zwillinge getrennt sichern | Beim Rückspiel zuerst die drei Datenbanken in einer neuen Paketkopie wiederherstellen, dann je Standort seine Zwillingssicherung einlesen |

Die drei Datenbanken werden gemeinsam gesichert. Die getrennten Spiegeldateien sind vom Datenbank-ZIP ausgenommen. Das Rückspielen des Datenbank-ZIP kann den Spielstandordner ersetzen. Zuerst eigene Kopien der benötigten Spiegel exportieren. Für den Wechsel von 3.12 die alte Fassung unverändert behalten und **05_Spielstand_wiederherstellen.cmd** in einer freien Kopie der neuen Fassung verwenden. Bei echten Zugangsdaten, Zahlungsdaten und Kundendaten die Tests abbrechen.

## Weiterführende Anleitungen

- [Standortprofile und Betriebsarten](standorte313.md)
- [Live-Spiegelung, Datenvertrag und Sicherung](zwilling313.md)
- [Vergleich der Manager-Versionen](vergleich313.md)
- [Spielwelt, Steuerung und Grafik](grafik313.md)
- [Studiohilfe und Mitglieder-App](app313.md)
- [Android-Demo und Prüfsumme](host312.md)
- [Spielstand wiederherstellen](sicherung.md)

Die [Anleitung zum Ferndienst](ferndienst315.md) enthält den Prüfablauf. Im Ordner **Beispiele** liegen die Testaufnahmen. Zwei getrennte Instanzen ermöglichen einen Vergleich ohne zusätzliche Software.
