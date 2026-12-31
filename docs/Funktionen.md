# Funktionen und Praxisbeispiele

ShapeMyGym 3.27.0 enthält den Manager 0.26.0. Mit der Verwaltungsdemo kannst du den Arbeitsablauf eines Studios testen. Die Spielwelt fügt Gäste, eine steuerbare Uhr und lokale Testpartner hinzu. Alle Beispiele hier verwenden erfundene Daten.

[Projektübersicht](../README.md) · [Systemaufbau](Systemaufbau.md) · [Testanleitung](Tests.md) · [Aktueller Stand](../STATUS.md)

## Wo fange ich an?

| Ziel | Im Quellprojekt mit Python 3.12 oder 3.13 | Windows im portablen Paket |
| --- | --- | --- |
| Verwaltung mit Beispielkonten und Mitgliederportal | `python -B studio.py` | `Start_Windows.cmd` |
| Eigenen Testbestand ohne Demomitglieder einrichten | `python -B studio.py --empty` | `Start_Leer.cmd` |
| Spielwelt und zugehörigen Manager gemeinsam öffnen | `python -B studio.py --simulator` | `01_Simulator.cmd` |
| Spielwelt separat starten | `python -B studio.py --lab-server` | `08_Simulator_Server.cmd` |
| Manager anschließend im zweiten Terminal verbinden | `python -B studio.py --lab-manager` | `09_Manager.cmd` |
| App ohne Dienst ausprobieren | [Vorschau](../mobile/Vorschau/index.html) lokal öffnen | `29_App_Vorschau.cmd` |
| Wiederanlauf mit temporären Daten prüfen | `python -B scripts/betriebsprobe320.py` | `61_Betriebsprobe.cmd` |

Unter Linux kannst du für die ersten drei Varianten auch `sh Start_Linux.sh`, `sh Start_Linux.sh --empty` und `sh Simulator.sh` verwenden. Der [Start in zwei Fenstern](ansichten32.md) erfolgt mit `sh Simulator_Server.sh` und anschließend `sh Manager.sh`. Lasse beide Terminals geöffnet. Verwende für einen anderen Spielstand bei beiden Befehlen dieselbe Ergänzung, etwa `--slot 2`. Die Nummern 1 bis 9 sind möglich. Starte jeden Spielstand nur einmal.

**Der Startmodus bestimmt den Datenbestand.** Änderungen bleiben beim nächsten Start erhalten. Die leere Einrichtung hat einen eigenen Bestand mit Tarifvorlagen. Beim ersten Start legst du ein Leitungskonto und die beiden öffentlichen Studionamen fest. Die [Standortanleitung](Standorte323.md) erklärt, wie du die Namen später änderst. Für die Betriebsprobe im Quellprojekt gelten zusätzliche [Testvoraussetzungen](Tests.md).

## Wer sieht was?

Die folgenden Beispiele beziehen sich auf die [Verwaltungsdemo](Einstieg323.md). Die Auswahl der Testprofile umfasst fünf Rollen. Berechtigungen hängen zusätzlich vom Standort, vom Betriebsmodus und bei Mitgliedern vom eigenen Konto ab.

| Rolle | Typische Arbeitsschritte | Gegenprobe |
| --- | --- | --- |
| **Studioleitung** | [Standorte vergleichen](leitung319.md), Aufgaben zuweisen, [Betreiberauftritt](marke314.md) und Konten verwalten | In Studio Süd erscheinen für die Zuweisung die dort verfügbaren Konten. |
| **Service** | Mitglieder aufnehmen, [Verträge und Pausen](vertrag319.md) bearbeiten, Kurse pflegen und [Post](dialog39.md) beantworten | Die Finanzverwaltung bleibt ausgeblendet. **Service · zweites Studio** öffnet die andere Standortansicht. |
| **Finanzen** | [Belege und Zahlungen](finance.md) abgleichen, Mahnstopp setzen und offene Aufgaben prüfen | Die Mitgliederverwaltung und die technischen Einstellungen stehen dieser Rolle nicht zur Verfügung. |
| **Technik** | [Zutritt](access.md) und [Geräte](geraete37.md) prüfen, Störungen im Studiobetrieb verfolgen | Die Navigation der Einzelplatzdemo beschränkt sich auf Zutritt und Studiobetrieb. |
| **Mitglied** | Eigenen Ausweis anzeigen, Kurse buchen, Trainingsverlauf und [Post](mitglied38.md) öffnen | Die Profile **privat**, **Epassi** und **Wellpass** zeigen unterschiedliche Mitgliedschaften. Interne Entwürfe bleiben im Studio. |

Die [Assistenz](ai.md) unterstützt je nach Freigabe Leitung, Service und Finanzen mit Auswertungen und Vorschlägen. Die lokale Stichwortsuche funktioniert ohne Sprachmodell. Eine vorgeschlagene Prüfaufgabe muss ein Mensch freigeben. Die Auswahl der freigegebenen Werkzeuge gilt auch für den optionalen MCP-Zugang.

## Am Empfang

Eine angezeigte Mitgliedsnummer wie `M-0001` lässt sich direkt in die Suche kopieren. Der vollständige Präfix mit Nummer sucht genau dieses Mitglied im aktuellen Studio. Die Suche nach Namen, E-Mail und einem Teil der Ziffern bleibt verfügbar.

Beim Einlass zeigt die Entscheidung Standort und Leser. „Doppelscan testen“ übernimmt Leser, Testfall und Tarifzeit des ersten Versuchs. Ein Standort- oder Ansichtswechsel verwirft überholte Dialoge. Eine bereits verarbeitete Lesung bleibt im Protokoll. Wird die Kamera vor der Erkennung geschlossen, löst eine verspätete Rückmeldung keine Lesung aus.

Die [Kursvergabe](Verwaltungsvertrag325.md) unterscheidet Festplatz und Warteliste. Bei gleichzeitigen Änderungen den aktualisierten Kursplan prüfen und die gewünschte Teilnahme neu auswählen.

## Drei Abläufe mit überprüfbarem Ergebnis

### 1. Vom defekten Laufband zur Antwort im Mitgliedskonto

Verwende die **Verwaltungsdemo**. Die eigenständige Offline-App hat keine Verbindung zum Posteingang.

1. Wähle **Mitglied · privat → Studio öffnen → App-Vorschau → Post → Nachricht schreiben**. Melde „Laufband 1 ruckelt beim Start“. Über **Hinweis** kannst du alternativ ein Gerät auswählen und ein [Testfoto](hinweis314.md) ergänzen.
2. Melde dich ab und öffne als **Service** in Studio Nord **Studiobetrieb → Posteingang**. Wähle **Prüfen und zuordnen**. Kontrolliere das Mitglied und speichere einen Antwortentwurf.
3. Wähle **Intern prüfen** und anschließend **Im Konto freigeben**. Öffne als Mitglied das Gespräch und antworte auf die Rückfrage.

**Ergebnis.** Die Folgemeldung gehört zum selben Gespräch. Das Team sieht, wann das Mitglied den Verlauf geöffnet hat. Eine [Gerätesperre oder Reparatur](reparatur38.md) muss das Team gesondert veranlassen. Eine externe E-Mail wird dabei nicht verschickt.

### 2. Einen Teilbetrag buchen und die Zuordnung prüfen

Verwende eine **frische Verwaltungsdemo**. Frühere Buchungen verändern den offenen Betrag.

1. Öffne als **Finanzen** in Studio Nord **Finanzen → Belege**. Wähle bei der Tageskarte über **9,90 €** den Weg **Bezahlen → Manueller Eingang**.
2. Wähle **Bar**, erfasse **3,51 €** mit einer neuen Testreferenz wie `KASSE-000001` und bestätige den geprüften Betrag.
3. Prüfe den Beleg und das Zahlungsprotokoll. Falls eine Bestätigung ausbleibt, gleiche zuerst den gespeicherten Stand ab. Behalte bei einer Wiederholung dieselbe Referenz und dieselben Angaben bei.

**Ergebnis.** Auf dem Beleg bleiben **6,39 €** offen. Eine identische Wiederholung mit derselben Referenz im selben Studio darf keinen zweiten Eingang erzeugen. Die [Monatsprüfung](finanz319.md) beschreibt Abgleich und Korrekturen.

### 3. Eine Stoßzeit auslösen und Engpässe erkennen

Verwende die **Spielwelt** mit einem freien Spielstand. Die verknüpfte Verwaltung erreichst du über **Verwaltung** oben in der Spielwelt.

1. Wähle Studio Nord und halte die Spieluhr an. Öffne **Training → Stoßzeit starten → +10**.
2. Beobachte die nächsten 20 Spielminuten. Der Manager prüft die zusätzlichen Gäste einzeln. Reguläre Ankünfte laufen parallel.
3. Wähle einen Gast und öffne den Verlauf. Prüfe den nächsten Trainingsplatz und die Wartezeit. Vergleiche die Belegung nach einem simulierten Defekt und nach der Reparatur.

**Ergebnis.** Die Zahl zusätzlicher Gäste und die Zahl der Freigaben können voneinander abweichen. Die [Trainingsrunde](spielwelt35.md) zeigt den Zusammenhang zwischen Zutrittsentscheidung, Anwesenheit und Wartezeit. Wer eine ausbleibende Zahlungsbestätigung nachstellen möchte, findet den vollständigen Ablauf im [Laborhandbuch](labor3.md).

## Was lässt sich zusätzlich erproben?

| Bereich | Heute im Testbetrieb | Ausstehender Nachweis |
| --- | --- | --- |
| Mitglieder-App | [Intervalltraining](training312.md) in der Offline-Vorschau, Mitgliedersitzung im Portal, [Kopplung und Widerruf](app311.md) im lokalen Test | Vollständige Builds und Abläufe auf physischen [Android- und iOS-Geräten](Mobil323.md) |
| Spielwelt und Testpartner | [Schichten vergleichen](schichten310.md), [Ereignisse wiedergeben](zwilling313.md), Testmeldungen und Zahlungsstatus abgleichen | Reale Türhardware, Partnerkonten und Zahlungswege brauchen eigene Prüfungen und Freigaben. |
| Testzentrale | [Geräteprofile einrichten](einrichtung318.md), [Prozesse überwachen](aufsicht317.md), [Archive prüfen](uebernahme321.md) und [Wiederanlauf üben](betrieb320.md) | Ausfall und automatische Übernahme zwischen unabhängigen Rechnern sowie Dauerbetrieb unter Last |

Die [Testanleitung](Tests.md) nennt die ausführbaren Prüfungen. Der [Projektstand](../STATUS.md) dokumentiert die aktuellen Nachweise. Ältere Kapitel enthalten Messwerte ihrer jeweiligen Version. Die [Roadmap](../ROADMAP.md) beschreibt, welche Abnahmen noch ausstehen.
