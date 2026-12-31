# ShapeMyGym · Betriebskonzept für die Studioverwaltung

**Entwicklungsstand vom 27. Dezember 2026** · Simulator 3.6 und Manager 0.5.0. Fachliches Ziel ist eine Verwaltung für betreute und unbetreute Standorte. Die Version liefert einen lokal testbaren Kern. Die Betriebsfreigabe für konkrete Studios steht aus.

## Welche Fragen beantwortet das System?

- **Beim Öffnen** sieht die Leitung im Kalender fällige Prüfungen, überfällige Arbeiten, offene E-Mails und gesperrte Geräte. Der Monatswechsel zeigt zukünftige Fälligkeiten und unverbindliche Vorschauen.
- **Im laufenden Betrieb** bearbeitet der Service Kundennachrichten, Aufgaben und Zutrittsfälle. Die Technik protokolliert Störungen und Prüfungen. Die Leitung kann den Vorgang anhand der Aufträge und Freigaben nachvollziehen.
- **Bei der Planung** vergleicht die Leitung Stunden mit hoher gleichzeitiger Belegung, Eintrittswellen und Kursbuchungen. Im Simulator kann sie mit zusätzlicher Ausstattung ausprobieren, ob die Warteschlangen kürzer werden.
- **Bei der Softwareabnahme** steuert die Entwicklung genau den zu untersuchenden Eingang und vergleicht zwei Managergenerationen mit demselben Anfangsbestand.

## Rollen der Komponenten

| Baustein | Heute in 3.6 | Perspektive im Studio |
|---|---|---|
| Spielwelt | Besuche, Bewegungen, Gerätedefekte, unberechtigte Personen, Testnachrichten und Zeitsteuerung | Gäste, Personal und tatsächliche Vorfälle |
| Partnerlabor und lokale Eingänge | Partnerantworten, Zustellfehler und Zahlungsabläufe. Die neuen Testquellen rufen die freigegebenen Fachoperationen des Managers auf. | Je Eingang ein austauschbarer Adapter mit eigener Berechtigung und dokumentierter Zustellung |
| Manager | Mitglieder, Verträge, Zugang, Forderungen, Mahnwesen, Posteingang, Aufgaben, technische Sperren, Freigaben, Kalender und Berichte | Dieselben fachlichen Entscheidungen, nach Abnahme der jeweiligen realen Verbindung |
| Darstellung | Retro-Karte und getrennte Verwaltungsansicht | Der Manager lässt sich ohne Karte einsetzen. Für seine Kennzahlen benötigt er fachliche Daten und Messungen. |

Die Trennung hat eine praktische Konsequenz. Ein defektes Gerät blockiert im Spiel einen Trainingsplatz. Steht die Geräteverbindung, kennt die Verwaltung die Störung und eröffnet einen Prüfauftrag. Nach der Reparatur kann ein positiver Sensorwert vorliegen, während der Prüfauftrag offen ist. Erst eine bestätigte Freigabe hebt die betriebliche Sperre auf. Der Simulator berücksichtigt diese Freigabe bei der Belegung. Ein physisches Gerät benötigt eine eigene technische Anbindung und Sicherung.

## Drei durchgängige Prozesse

### 1 · Vom Anliegen zur Entscheidung

Eine Nachricht gelangt per Texteingabe, EML-Import oder Testquelle in den Posteingang. Der Manager prüft Dubletten, schlägt eine Kategorie vor und zeigt mögliche Treffer zur Absenderadresse. Der Service prüft die Identität vor jeder Zuordnung. Ohne bestätigte Zuordnung kann weiterhin eine Aufgabe angelegt werden. Eine E-Mail über ein ruckelndes Laufband lässt sich dem Inventar zuordnen. Der Service öffnet von dort das Gerät und meldet den geprüften Zustand. Der Mailabschluss und die technische Freigabe bleiben getrennt.

Bei einer Kündigung entscheidet eine berechtigte Person über den Vertrag. Eine Zahlungsfrage geht in die Prüfung des Belegs. Eine Rücklastschrift kommt über den Zahlungskanal. Mahnregeln und Freigaben bleiben beim Manager. Eine Mail ist für sich weder Zahlungsbeleg noch Identitätsnachweis. Ein externer Versand findet in diesem Stand nicht statt.

### 2 · Technik, Fristen und Folgetermine

Die Inventarkennung ist je Standort eindeutig. Der technische Eingang liefert Zustand und Meldezeit. Eine negative Meldung eröffnet eine Sperre. Folgealarme aktualisieren diese Sperre. Die Freigabe erfordert einen Vermerk und die aktuelle Geräteversion. Parallel plant die Leitung einmalige oder monatlich wiederkehrende Prüfungen und Wartungen für ein Gerät oder den Standort. Serien können mit Begründung beendet werden. Eine offene Frist bleibt als solche sichtbar, bis die Bearbeitung erfolgt. Zeitablauf erzeugt keinen Prüfbeleg.

Prüfintervalle werden von den Verantwortlichen anhand des konkreten Geräts und der freigegebenen Betriebsunterlagen festgelegt. Die Software liefert dafür Kalenderfunktionen. Sie ermittelt keine allgemeinverbindlichen Prüffristen und führt keine technische Prüfung durch.

### 3 · Studio ohne Personal

Ein zweiter Gast passiert die Tür ohne eigenen Scan. Der anonyme Belegungszähler kann eine zusätzliche Person melden. Dieser Wert benennt niemanden. Für den Zutrittsfall zählen die zeitlich zugeordneten Zutritts- und Passageereignisse, die Evidenz und die anschließende Klärung. Bestehende fachliche Prüfungen für Auskunft, Zuordnung und Forderung bleiben im Manager. Eine Zählerdifferenz darf keine Forderung gegen ein Mitglied auslösen.

## Kennzahlen und Aussagegrenzen

| Fragestellung | Quelle und Rechnung | Konsequenz für die Leitung |
|---|---|---|
| Wann kommen Gäste? | Bestätigte Zutritte pro Berliner Stunde. Verschiedene bekannte Mitgliedsnummern separat zählen. | Einlass und Erreichbarkeit planen. Ein Tagesbesuch kann mehrere Stunden dauern. |
| Wann ist es wirklich voll? | Über gemessene Zeiträume die Personenzahl mit der Dauer multiplizieren. Personenminuten durch Platzminuten teilen. Die Kapazität gilt je Messintervall. | Für Engpässe zusätzlich Spitzenwert, Messdauer, Stundenprofil und Minuten über Kapazität prüfen. |
| Wie gut sind Kurse gebucht? | Buchungen aller Kurse des Monats geteilt durch deren angebotene Plätze. | Buchungsnachfrage erkennen. Tatsächliche Teilnahme und Nichterscheinen sind getrennt zu erheben. |
| Welche Arbeit bleibt liegen? | Aktuell offene Nachrichten, Sperren und überfällige Pläne. Eingang und dokumentierte Abschlüsse separat für den gewählten Monat. | Rückstände bearbeiten und fristgerechte Erledigung später gesondert messen. |
| Lohnt sich ein zusätzliches Gerät? | In der Simulation Wartezeit, abgeschlossene Pläne, Belegungszeit und Spielsaldo aus demselben Startbestand vergleichen. | Das Ergebnis ist eine Modellrechnung. Investitionsentscheidungen erfordern reale Anschaffungs-, Ausfall- und Betriebskosten. |

**Rechenbeispiel aus dem Testlauf** · 4.998 Personenminuten bei 29.700 Platzminuten ergeben 16,8 % Auslastung über 990 Messminuten. Im zeitlichen Mittel waren 5,05 Personen gleichzeitig anwesend, in der Spitze 19. Zwischen 17 und 18 Uhr lag die Quote bei 50,4 %. Aus dem Gesamtmittel allein wäre dieser Engpass kaum ersichtlich. Das Beispiel ist ein synthetischer Testtag mit mehreren Ankunftswellen. Der Zeitraum reicht bis in den nächsten Kalendertag.

Messlücken bleiben offen. Gemessene Nullbelegung geht als null ein. Ein Wechsel der Kapazität wird nach Zeit gewichtet. Überbelegung kann mehr als 100 % ergeben. Kollisionen widersprüchlicher Messintervalle werden abgelehnt. Die Berechnung verwendet verstrichene Minuten und gruppiert nach Berliner Ortszeit, auch an Tagen der Zeitumstellung. Identitäten sind für den Personenzähler entbehrlich.

## Von der Testversion zur Vollverwaltung

| Nächste Ausbaustufe | Arbeit | Abnahmekriterium |
|---|---|---|
| 1 · Eingänge | Postfachadapter mit Empfangsbestätigung, Wiederholungen, Quarantäne, Zuordnungsprotokoll und getrenntem Antwortentwurf. Technik- und Zähleradapter mit Zeitprüfung und Standortbindung. | Unterbrechung und Neustart verlieren keinen Eingang. Duplikate erzeugen keinen zweiten Auftrag. Kein Versand ohne Berechtigung. |
| 2 · Betriebskalender | Geräteakten mit Seriennummern, Unterlagen, Verantwortlichen, Auftragsvergabe, Vorlauf, Eskalation, Kosten und dokumentierter Außerbetriebnahme. | Eine fällige Prüfung hat eine zuständige Person. Eine überfällige Prüfung bleibt sichtbar. Ein Gerätetausch erhält die alte Historie. |
| 3 · Betriebsanalyse | Vergleichszeiträume, Öffnungszeit und Messabdeckung. Ausfallstunden je Gerät, mittlere Reparaturdauer, Fristtreue, Antwortzeit, Teilnahme und Kündigungsquote mit nachvollziehbarer Grundgesamtheit. | Jede Zahl führt zur Quelle. Fehlende Messzeiten und noch laufende Fälle sind gekennzeichnet. |
| 4 · Wirtschaftlichkeit | Erlöse und Zahlungseingänge periodengerecht getrennt ausweisen. Offene Forderungen, Rücklastschriftquote, Erlös je aktivem Vertrag und Kosten pro Gerät. | Summen über Stichproben bis auf Beleg, Gegenbuchung und Zeitraum abstimmbar. Spielwerte bleiben außerhalb der Buchhaltung. |
| 5 · Pilotbetrieb | Je Partner Originalvertrag, zugelassene Testdaten und echte Testgegenstelle abnehmen. Rollen, Sicherung und Wiederanlauf, Löschung, Monitoring, Last und Betriebsprozesse am Zielstandort prüfen. | Dokumentierte Freigabe pro Verbindung. Getrennter Produktivbestand, überwachte Inbetriebnahme und geprobter Rückweg. |

**Entscheidung zur Architektur** · Den Simulator langfristig als unabhängige Referenzumgebung betreiben. Ein neuer Adapter muss seine Eingänge in dieselben Managementvorgänge überführen. Das lokale Laborprotokoll verbindet die Testprozesse. Es garantiert keine vollständige Übereinstimmung mit einem fremden Anbieterprotokoll. Ein bloßer Wechsel der Serveradresse reicht für den Produktivgang noch nicht aus.
