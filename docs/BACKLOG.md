# ShapeMyGym · Backlog

[Prüfbericht R8b](Pruefstand360.md) · [Stabilisierung 3.27.0 R6](Stabilisierung349.md) · [Erstaufnahme R3 vom 31.12.2026](Gesamtreview345.md) · [Roadmap](../ROADMAP.md) · [Testanleitung](Tests.md)

**33 offene und 55 erledigte Punkte.** Offen sind 3 konkrete Befunde, 9 Ausbauten, 16 Abnahmen und 5 Entscheidungen. Eine erledigte Fachkorrektur gilt für den beschriebenen Testbetrieb. Die externe Freigabe bleibt eine eigene Aufgabe.

**Als Nächstes** die [Gerätefreigaben](Mitgliederverbund359.md) für das dauerhafte App-Profil, die [Wiederherstellung](Wiederanlauf356.md) mit unabhängigem Entscheidungsstand und den [Schreibwechsel](Schreibwechsel357.md) auf getrennten Rechnern nachweisen. UX-09 und QS-08 behalten ihre ursprünglichen Abnahmekriterien. Ein Betriebsnachweis muss zum geprüften Quellstand passen.

## Zuständigkeiten

| Fachrolle | P1 offen | P2 offen | P3 offen | Erledigt |
| --- | ---: | ---: | ---: | ---: |
| Mitglieder, Empfang und Bedienbarkeit [UX](#ux) | 1 | 1 | 1 | 9 |
| Buchhaltung und Verträge [FIN](#fin) | 1 | 0 | 0 | 8 |
| Zutritt, Partner und unbesetzter Betrieb [ZUT](#zut) | 2 | 1 | 0 | 5 |
| Architektur, Daten und Schnittstellen [ARCH](#arch) | 0 | 0 | 1 | 11 |
| Verfügbarkeit, Betrieb und Freigabe [BET](#bet) | 5 | 1 | 0 | 8 |
| Server und Zugriffsrechte [SEC](#sec) | 4 | 0 | 0 | 1 |
| Datenschutz und Support [DAT](#dat) | 2 | 0 | 0 | 3 |
| Simulation und digitaler Zwilling [SIM](#sim) | 0 | 2 | 0 | 5 |
| Modellbetrieb und MCP [KI](#ki) | 0 | 2 | 0 | 0 |
| Qualität und Produktsteuerung [QS](#qs) | 1 | 7 | 1 | 5 |
| **Gesamt** | 16 | 14 | 3 | 55 |

**P1** sperrt die Freigabe des betroffenen Ablaufs oder der genannten Betriebsart. **P2** gehört vor deren Ausweitung in die nächste Qualitätsrunde. **P3** betrifft eine spätere Erweiterung oder Markteinführung. Das sind Prioritäten für dieses Projekt. Sie bewerten keine Angriffsschwere. Die Zeitwerte in den Abnahmen sind vorgeschlagene Prüfziele, sofern sie nicht bereits im Produkt festgelegt sind.

**Pflege** · Die Kennung bleibt dauerhaft erhalten. Für einen Abschluss den Status der Karte ändern, Test, Revision und Ergebnis ergänzen und die Summen aktualisieren. Der Test in `tests/test_review345.py` prüft Struktur, Verweise und Zählung. Bei externen Abnahmen genügt ein neutraler Vermerk zum freigegebenen Protokoll. Betriebsdaten, persönliche Angaben und Zugänge bleiben außerhalb des Projekts. Jede Karte hat eine federführende Fachrolle. Technische Abhängigkeiten wie ARCH-10 und UX-11 sind getrennt abnehmbar.

**Lesart** · Ein Befund ist eine nachgestellte oder unmittelbar am Code belegte Abweichung. Ein Ausbau ergänzt eine fehlende Funktion. Eine Abnahme verlangt einen konkreten Nachweis. Eine Entscheidung legt eine fachliche Regel fest. Bei Standortfällen jeweils Nord und dann Sued mit getrennten Übungsdaten prüfen.

## UX

**Mitglieder, Empfang und Bedienbarkeit**

### UX-01

**Eine Wartelistenanmeldung braucht eine eigene Entscheidung**

P1 · Befund · Erledigt

**Beleg und Folge** · `web/main.js` in `courses()`, `action('book')` und `run()` sendet den sichtbaren Portalbutton „Platz buchen“ an `studio.book`. `app/studio.py` in `handle()` fügt die Teilnahme ohne Prüfung der zuvor angezeigten Platzart ein. Die App verwendet dagegen `app/member.py::check_booking`. Die Portalspur in `scripts/architekturprobe.py::Member.send` testet ebenfalls `member.booking` und erfasst den sichtbaren Portalbutton dadurch nicht. In Nord und Sued sahen beide Konten zunächst einen freien Platz. Nach dessen Vergabe über `member.booking` bestätigte der Portalweg den zweiten Auftrag mit Erfolg. Das zweite Konto stand auf Position 2 und damit auf Warteplatz 1, obwohl es nur „Platz buchen“ gewählt hatte.

**Änderung** · Die Entscheidung „Buchen“ oder „Warten“ zusammen mit der gesehenen Kursfassung und einer Auftragskennung übertragen. Bei geänderter Platzart den aktuellen Stand laden und eine neue Entscheidung einholen. Die Prüfung auch für Eintragungen am Empfang verwenden.

**Abnahme** · In jedem Studio den letzten Platz abwechselnd über App und sichtbaren Portalbutton vergeben. Genau eine Festbuchung und zunächst null Wartende. Erst ein eigener Klick auf „Auf die Warteliste“ erzeugt genau eine Warteposition. Wiederholungen und die Eingabe am Empfang mitprüfen.

**Nachweis** · 3.27.0 R4 · tests/test_buchung347.py und tests/browser/regression.js · Eine Festbuchung, Konflikt und gesonderter Auftrag für die Warteliste.

### UX-02

**Eine alte Absage darf eine spätere Neuanmeldung nicht löschen**

P1 · Befund · Erledigt

**Beleg und Folge** · `web/main.js` in `action('unbook')` sendet nur Kurs- und Mitgliedsnummer. `app/studio.py::handle` löscht in `unbook` passend zu Standort, Mitglied und Kurs. Die konkrete Anmeldung ist kein Bestandteil des Auftrags. Die Versionszählung erfolgt nach der Löschung. In Nord und Sued wurde eine Buchung abgesagt und das Mitglied meldete sich erneut an. Nach dieser Neuanmeldung lag die Position jeweils bei 1, die Kursrevision bei 3. Eine identische Wiederholung der früheren Absage durch die Verwaltung löschte den neuen Platz. Ergebnis jeweils Position 0 und Revision 4.

**Änderung** · Absagen an die konkrete Buchung binden und die Auftragskennung mit der ursprünglichen Quittung speichern. Für geänderte Buchungen eine erneute Bestätigung verlangen. Eine verspätete Wiederholung darf kein weiteres Nachrücken auslösen.

**Abnahme** · In beiden Studios buchen, absagen, neu buchen, den ersten Absageauftrag im zweiten Fenster und nach Neustart wiederholen. Die neue Buchung, Reihenfolge und Revision bleiben erhalten. Mit einer weiteren wartenden Person und den Rollen Mitglied und Service wiederholen.

**Nachweis** · 3.27.0 R4 · tests/test_buchung347.py · Nach Storno und Neuanmeldung bleibt die neue Teilnahme bei Wiederholung und Neustart erhalten.

### UX-03

**Einlassentscheidung beim Standortwechsel im ursprünglichen Studio halten**

P1 · Befund · Erledigt

**Beleg und Folge** · `web/reception.js::check` wartet nach der Scanantwort auf `refresh()` und öffnet anschließend den Ergebnisdialog. `web/main.js::fitRefresh` kehrt bei einem überholten Ladevorgang ohne Aktualisierung zurück. Die Prüfung in `web/shell.js::call` schützt die einzelne Antwort. Für den nachfolgenden Dialog fehlt eine erneute Prüfung. Die JS-Probe hielt das Nachladen nach dem Scan an und wechselte den Standort. Nach dem Wechsel zu Sued erschien „Einlassprüfung“ mit der Freigabe aus Nord. Der Dialog nennt weder Standort noch Leser. Das Team kann die Entscheidung dem falschen Eingang zuordnen. Der Nachweis betrifft die Anzeige.

**Änderung** · Standort, Anmeldung, Leser und die aktive Zutrittsansicht bis zur letzten UI-Aktion prüfen. Einen überholten Rücklauf verwerfen und das aktuelle Fenster unangetastet lassen. Im gültigen Ergebnis Standort und Leser ausdrücklich nennen.

**Abnahme** · Zwischen Scanantwort und Nachladen in beide Richtungen wechseln, abmelden und in eine andere Ansicht navigieren. Kein alter Dialog, kein überschriebenes Auswahlfeld und kein neuer Scan im Zielstudio. Bei unveränderter Ansicht genau ein korrekt zugeordnetes Ergebnis. Das Muster für verzögerte Antworten aus `tests/browser/listen_test.js` übernehmen.

**Nachweis** · 3.27.0 R4 · tests/browser/regression.js · Verzögerte Leserantworten nach Standort- und Ansichtswechsel werden verworfen.

### UX-04

**Abgebrochene Kameraaufnahme darf keinen späteren Scan auslösen**

P1 · Befund · Erledigt

**Beleg und Folge** · `web/reception.js::camera` prüft nach Kamerafreigabe und Erkennung nur `modal.open`. `web/shell.js::dialog` verwendet dieselbe Dialoginstanz für alle Vorgänge. In der JS-Probe wurde das Kamerafenster während der ausstehenden Erkennung geschlossen und ein anderes Fenster geöffnet. Eine verspätete Testkennung löste trotzdem einen Aufruf von `check` aus. Bei verspäteter Kamerafreigabe ohne Videofeld wurde das Folgefenster geschlossen. Eine bewusst abgebrochene Bedienhandlung kann eine virtuelle Einlassprüfung auslösen oder eine neue Eingabe unterbrechen.

**Änderung** · Je Kameraöffnung eine eigene Kennung und das konkrete Videoelement binden. Bei Abbruch, Dialogwechsel und Standortwechsel die Kennung verwerfen. Nach jeder asynchronen Kameraoperation vor Weiterverarbeitung die Gültigkeit prüfen und nur die eigenen Videospuren schließen.

**Abnahme** · Kamerafreigabe und Erkennung getrennt verzögern, abbrechen und sofort einen anderen Dialog öffnen. Jeweils null Scanaufrufe, keine laufenden Videospuren, keine verlorene Folgeeingabe. Ein neuer gültiger Scan löst genau eine Prüfung aus.

**Nachweis** · 3.27.0 R4 · tests/browser/regression.js · Abbruch bei Freigabe und Erkennung bewahrt den Folgedialog und verhindert einen Scan.

### UX-05

**Nach einem fehlgeschlagenen Wechsel das richtige Simulationsstudio anzeigen**

P2 · Befund · Erledigt

**Beleg und Folge** · `web/sim/game.js` in `$('site').onchange`, `guard()`, `navigation()` und `refresh()`. Erst nach erfolgreichem `sim.state` wechselt der interne Standort. Bei einem Fehler gibt `guard` die bereits geänderte Auswahl wieder frei. Das übliche Nachladen ruft `navigation()` nicht durchgehend auf. Die JS-Probe zeigte die freigegebene Auswahl Sued bei intern weiterhin aktivem Nord. Die nächste Schichtaktion kann im zuvor gewählten Spielstudio ausgeführt werden. Der Fehler betrifft den Übungsbestand.

**Änderung** · Beim Fehlschlag die Auswahl auf den bestätigten Standort zurückstellen und den weiterhin aktiven Standort in der Meldung nennen. Bis zur Entscheidung auch Standortaktionen und Verweise zum Zwilling an denselben Stand binden.

**Abnahme** · Mit zwei unterschiedlichen Studiomarken jeweils eine fehlerhafte und eine verspätete Antwort beim Wechsel erzeugen. Danach stimmen Auswahl, Überschrift, Marke, Ziel des Zwillings und Standort des nächsten Spielzugs in allen Fällen überein.

**Nachweis** · 3.27.0 R4 · tests/browser/simulator.js · Der vorherige Standort bleibt bis zur Bestätigung maßgeblich. Fehler und verzögerte Antwort geprüft.

### UX-06

**Der Zwilling muss bei einem Ladefehler alte Anzeige und Bericht verwerfen**

P2 · Befund · Erledigt

**Beleg und Folge** · `web/sim/twin.js` in `$('site').onchange`, `refresh()`, `comparison()` und `bind('report', …)`. Beim Wechsel werden mehrere Bereiche geleert. Zeit, Zählstand, Fortschritt und der alte Downloadknopf bleiben bis zum erfolgreichen Laden bestehen. In der JS-Probe blieb nach einem Wechsel mit Ladefehler die alte Zeit stehen. Der weiterhin mögliche Bericht enthielt allein die neue Standortkennung. Die Leitung kann eine alte Uhrzeit dem anderen Archiv zuordnen und einen unvollständigen Vergleichsbericht speichern.

**Änderung** · Sämtliche standortbezogenen Anzeigen beim Wechsel gemeinsam zurücksetzen. Wiedergabe, Archivaktionen und Bericht erst nach gültiger Antwort aktivieren. Vor einem Download einen abgeschlossenen Vergleich des aktuellen Standorts verlangen.

**Abnahme** · Nach einem abgeschlossenen Vergleich in Nord das Laden von Sued scheitern lassen. Keine alten Zeit- oder Fortschrittsangaben, kein Download und kein Vergleich bis zum erfolgreichen Neuladen. Danach enthält ein neuer Bericht nur den gewählten Standort und das abgeschlossene Ergebnis. Gegenrichtung wiederholen.

**Nachweis** · 3.27.0 R4 · tests/browser/standort347.js · Ausfall, alte Antwort und falscher Standort in beiden Richtungen sperren die Ansicht und den Download.

### UX-07

**Doppelscan mit denselben Leserbedingungen wiederholen**

P2 · Befund · Erledigt

**Beleg und Folge** · `web/reception.js` in `reader()`, `args()` und `check()`. Nach `refresh()` wird die Vertragsauswahl wiederhergestellt. „Doppelscan testen“ liest die neu erzeugten Leserfelder aus. Die JS-Probe wechselte bei der Wiederholung von Zweitleser, blockierter Tür und 12 Uhr auf Eingang, Normalbetrieb und leere Tarifzeit. `tests/browser/regression.js` klickt die Wiederholung an, kontrolliert aber diese Parameter nicht. Die Gegenprobe ändert mehrere Bedingungen zugleich. Der Service kann ein anderes Ergebnis fälschlich der Wiederholung zuschreiben.

**Änderung** · Die geprüften Parameter für eine ausdrücklich gewählte Wiederholung im selben Standort festhalten und vor der Ausführung anzeigen. Weitere unabhängige Scans müssen ihre eigenen Einstellungen behalten.

**Abnahme** · Für beide Leser und beide Studios jeweils Normalbetrieb und einen Störfall mit gesetzter Tarifzeit testen. Original und Wiederholung verwenden denselben Leser, dieselbe Zeit und dasselbe Szenario. Das Protokoll weist höchstens einen wirksamen Eintritt aus.

**Nachweis** · 3.27.0 R4 · tests/browser/regression.js · Der Doppelscan wiederholt die Angaben des ursprünglichen Auftrags. Zusätzlich isolierter Vergleich der Leserparameter.

### UX-08

**Die angezeigte Mitgliedsnummer direkt suchen können**

P2 · Befund · Erledigt

**Beleg und Folge** · `web/main.js` in `ref()`, `memberRows()` und `people()`. Das Verzeichnis zeigt das Präfix `M-` an. Der Suchtext enthält nur den aufgefüllten Zahlenteil. Im JS-Test mit einem synthetischen Datensatz lieferte `0001` einen Treffer, `M-0001` und `m-0001` jeweils null. Der Empfang findet ein Mitglied durch Einfügen der gerade sichtbaren Nummer nicht zuverlässig.

**Änderung** · Vor und nach der Eingabe Leerzeichen entfernen. Eine vollständige Mitgliedsnummer mit Präfix als exakte Nummer auswerten, die bisherige Suche nach Namen, E-Mail und Ziffern beibehalten.

**Abnahme** · Die kopierte Nummer, die kleingeschriebene Variante und die Nummer mit Leerzeichen liefern jeweils genau denselben Datensatz. Eine längere Nummer mit gleichem Anfang bleibt ausgeschlossen. Die Suche liefert keine Einträge des anderen Standorts.

**Nachweis** · 3.27.0 R4 · tests/browser/regression.js · Vollständige Nummer, Großschreibung, Leerraum und Abgrenzung längerer Nummern geprüft.

### UX-09

**Dialogtitel für assistive Technik mit dem Fenster verknüpfen**

P2 · Befund · Offen

**Beleg und Folge** · `web/index.html` und `web/member.html` enthalten `dialog#modal`. `web/shell.js::dialog` setzt eine sichtbare Überschrift ohne Verknüpfung als Dialogname. Dasselbe Muster besteht in `web/sim/ui.js::popup` und den drei Dialogen in `web/sim/twin.html`. Damit sind sechs Dialogelemente betroffen. Die Produktseite zeigt mit `site/index.html#walk` bereits die Zuordnung über `aria-labelledby`. Bei der Bedienung per Bildschirmleseprogramm fehlt eine zuverlässige Zuordnung zwischen geöffnetem Fenster und Zweck, etwa beim Buchen, beim Senden eines Hinweises oder beim Löschen eines Archivs.

**Änderung** · Jedem Dialog eine eindeutige Titelreferenz geben und die Überschrift vor dem Öffnen aktualisieren. Bei wechselnden Inhalten den Fokus sinnvoll setzen und bei Abbruch zurückgeben.

**Abnahme** · Für alle sechs Elemente stimmt der programmatisch ermittelte Dialogname mit der aktuellen Überschrift überein. Je einen Ablauf in Verwaltung, App, Spielwelt und Zwilling mit Tastatur und Bildschirmleseprogramm abnehmen. Abbruch führt zurück zum Auslöser oder einem gleichwertigen Bedienelement.

**Zwischenstand** · 3.27.0 R4 · Alle sechs Dialoge verweisen auf eine Überschrift. Automatisierte Browserprüfungen ergänzt. Ausstehend sind der reale Bildschirmleser und die Fokusprüfung nach dem Schließen je Zieloberfläche.

### UX-10

**Mobilmenü der Produktseite in logischer Tastaturreihenfolge öffnen**

P2 · Befund · Erledigt

**Beleg und Folge** · `site/index.html` ordnet `#nav` vor dem Menüknopf an. `site/site.js::setMenu` blendet die davor liegenden Links ein, ohne den Fokus beim Öffnen zu versetzen. `tests/browser/produktseite.py` prüft Klick und Escape. Die Reihenfolge mit Tab nach dem Öffnen ist nicht abgedeckt. Wer den Menüknopf mit der Tastatur öffnet und vorwärts navigiert, überspringt die eingeblendeten Links.

**Änderung** · Beim Öffnen den Fokus auf den ersten sichtbaren Menüpunkt setzen oder den Schalter in der Dokumentreihenfolge vor das Menü stellen. Beim Verlassen des Menüs und bei Escape einen vorhersehbaren Fokus gewährleisten.

**Abnahme** · Bei 390 und 768 Pixeln Breite mit Enter und Leertaste öffnen. Alle vier Links sind ohne Rückwärtssprung in sichtbarer Reihenfolge erreichbar. Escape bringt den Fokus zum Schalter zurück. Bei 1366 Pixeln bleibt die normale Desktopnavigation erhalten.

**Nachweis** · 3.27.0 R4 · tests/browser/produktseite.py · Enter, Leertaste, Tab und Escape bei 390 und 768 Pixeln sowie Desktop bei 1.366 Pixeln.

### UX-11

**Ein drittes Studio in den Oberflächen durchgängig unterstützen**

P3 · Ausbau · Offen

**Beleg und Folge** · `ROADMAP.md` Abschnitt 2 und `docs/Standorte323.md` begrenzen den aktuellen Stand ausdrücklich auf zwei Studios. `app/common.py::SITES` enthält zwei Schlüssel. `web/sim/index.html`, `web/sim/twin.html` und die Startauswahl in `web/sim/twin.js` nennen beide fest. Eine weitere Betriebsstätte lässt sich trotz individueller Anzeigenamen derzeit nicht eigenständig einrichten und auswählen.

**Änderung** · Nach Einführung einer erweiterbaren Standortverwaltung die Oberfläche aus den jeweils zulässigen Einträgen aufbauen. Stabile Kennungen für Aufträge und eigene Anzeigenamen für die Bedienung verwenden. Keine automatische Rückkehr zu Nord bei einer unbekannten Kennung.

**Abnahme** · Drei synthetische Studios mit unterschiedlichen Marken einrichten. Leitung sieht drei erlaubte Ziele, ein auf ein Studio begrenztes Servicekonto genau eines. Umbenennung und Neustart erhalten die Zuordnungen. Verwaltung, App, Spielwelt und Zwilling zeigen die korrekte Marke und den zugeordneten Bestand.

### UX-12

**Mitgliederabläufe auf physischen Android- und iOS-Geräten abnehmen**

P1 · Abnahme · Offen

**Beleg und Folge** · `STATUS.md` unter „Noch ausstehende Abnahmen“, `ROADMAP.md` unter „Nächste Schritte“ sowie `docs/Androidprobe330.md` und `docs/iOSprobe330.md`. Die vorhandenen virtuellen Geräteprüfungen decken Teile der Bedienung ab. Der gerätespezifische Nachweis steht aus. Für die reale Kamera, Hintergrundwechsel, Ausweis und Geräteverlust ist die Alltagstauglichkeit am Empfang noch ungeklärt.

**Änderung** · Je Plattform in einer freigegebenen lokalen Testumgebung die Kopplung, den Fotoabbruch und das bestätigte Senden, Hintergrundwechsel mit aktivem Ausweis, Widerruf sowie ein App-Update nachstellen. Ausschließlich synthetische Inhalte und virtuelle Leser verwenden.

**Abnahme** · Mindestens ein physisches Gerät pro Plattform und je ein kompletter Ablauf pro Standort. Vier dokumentierte Durchläufe mit Build- und Betriebssystemversion, jeweils null Übertragungen nach Fotoabbruch, genau eine bestätigte Meldung beim Senden, kein alter QR-Code nach Rückkehr und keine erfolgreiche Fachanfrage der widerrufenen Verbindung. Eine parallele gültige Verbindung bleibt bei gezieltem Einzelwiderruf nutzbar.

## FIN

**Buchhaltung und Verträge**

### FIN-01

**Monatsprüfung fehlte in Einzelpaketen**

P1 · Befund · Erledigt

**Beleg und Folge** · Im Ausgangsstand von `scripts/modulpaket335.py:contents` fehlte `scripts/monatsabgleich315.py`, das `app/finanz319.py` importiert. Der Start gelang. Erst `app/server.py:execute` lud bei `finanz.summary` das unvollständige Modul. Die alten Verwaltungspakete mit 117 und Simulatorpakete mit 178 Dateien scheiterten in beiden Studios. Davon waren auch die übrigen Funktionen desselben Moduls betroffen.

**Änderung und Abnahme** · Die zwischenzeitliche Korrektur nimmt das Hilfsmodul in `RESOURCES` auf und prüft die Abhängigkeiten über `check_catalog`. Frische Pakete mit 118 bzw. 179 Dateien liefen ohne Zugriff auf den Quellbaum in allen vier Kombinationen aus Paket und Standort. Monatsübersicht, Export und technischer Rückvergleich ergaben je zehn Buchungen und null Differenzen. Zur Auslieferung die betroffenen Altarchive ersetzen und die isolierten Pakettests einschließlich `scripts/ci_archiv.py:BOOKING` beibehalten.

**Nachweis** · Die beiden bereinigten Einzelpakete enthalten das fehlende Modul. Der isolierte Vergleich ergab in beiden Studios je zehn Buchungen und null Differenzen. In der Automation enthalten sind Monatsübersicht und Abhängigkeitsprüfung. Siehe `tests/test_modulpaket335.py` und `tests/test_simulation341.py` in 2c0ea08f.

### FIN-02

**Erstattung trotz ungeklärter zweiter Teilzahlung**

P1 · Befund · Erledigt

**Beleg und Folge** · Auf 990 Cent folgten 351 Cent Kartenzahlung und ein zweiter Versuch über 639 Cent mit Status `unknown`. In beiden Studios bestätigte `finance.refund` die erste Erstattung. Die Monatsprüfung meldete danach den ungeklärten Versuch und einen Prüfbedarf am selben Beleg. `app/finance.py:_handle` und `_finish` prüfen hier nur den Erstattungsversuch. `web/finance.js:payments` bietet die Aktion an. Die manuelle Variante in `app/finanz319.py:_refund` prüft auch den Beleg. Siehe `SW-Review.txt`, Folgeaktionen bei unklarem Versuch.

**Änderung und Abnahme** · Bei einer neu ausgelösten Erstattung den Beleg innerhalb der Transaktion auf laufende oder unklare Versuche prüfen und die Bedienung angleichen. Eingehende Statusmeldungen und die erneute Bestätigung einer bereits gebuchten Erstattung müssen weiterhin möglich sein. In Nord und Sued jeweils bei `pending` und `unknown` keine Gegenbuchung, 351 Cent bezahlt und 639 Cent offen. Nach Klärung als `failed` führt eine doppelte Erstattungsanfrage zu genau einer Gegenbuchung.

**Nachweis** · 3.27.0 R4 · tests/test_finanzen348.py · Ungeklärte oder laufende Zweitzahlung sperrt Erstattung, nach Klärung genau eine Erstattung.

### FIN-03

**Geänderte Gebühr wird bei Wiederholung still übergangen**

P2 · Befund · Erledigt

**Beleg und Folge** · `app/finance.py:_handle` überspringt für einen bekannten Auftrag die Gebühr. `_create` vergleicht Beleg, Zahlweg und Betrag. In beiden Studios lieferte die Wiederholung von 351 Cent Kartenzahlung mit gleicher Auftragskennung und 25 statt 17 Cent Gebühr wieder Erfolg. Der Export enthielt weiterhin 17 Cent. Die einmalige Buchung war richtig, die Rückmeldung zum abweichenden Auftrag blieb irreführend.

**Änderung und Abnahme** · Eine erneut ausdrücklich übermittelte Gebühr gegen die bestätigte Gebühr prüfen und Abweichungen als Konflikt melden. Eine fehlende Gebührenangabe älterer Aufrufer gesondert behandeln. Je Studio nach Neustart mit 17, ohne Angabe und mit 25 Cent wiederholen. Die ersten beiden Aufrufe bestätigen denselben Vorgang, der dritte meldet den Konflikt. Es bleibt bei einer Zahlung und einmal 17 Cent im Export. Die Statusbestätigung über `finance.finish` gleichartig prüfen.

**Nachweis** · 3.27.0 R4 · tests/test_finanzen348.py · Abweichend wiederholte Gebühr abgewiesen, Auslassen und gleiche Angabe getrennt geprüft.

### FIN-04

**Neues Mandat nach Vertragsende**

P2 · Befund · Erledigt

**Beleg und Folge** · Laut `app/finance.py:_handle` gilt die Erteilung nur für laufende private Abos. Der Dienst und `web/finance.js:mandates` prüfen dafür Tarifart und Widerruf, jedoch kein Enddatum. Ein am 15. März gekündigter Flex-Vertrag mit Ende am 14. April erhielt in beiden Studios am 15. Juni ein neues aktives Testmandat.

**Änderung und Abnahme** · Die Gültigkeit für die Neuerteilung am Geschäftstag zentral bestimmen. Die mögliche Begleichung alter Forderungen gesondert regeln. Bestehende Mandate müssen widerrufbar bleiben. Je Standort letzten Vertragstag und Folgetag prüfen, außerdem Widerruf und einen Folgevertrag. Am Folgetag darf die normale Neuerteilung für den Altvertrag weder ein Mandat anlegen noch eine Ankündigung vorbereiten.

**Nachweis** · 3.27.0 R4 · tests/test_finanzen348.py · Endtag, Widerruf und vorab vereinbarter Folgevertrag in Berliner Geschäftszeit geprüft.

### FIN-05

**Der Monat lässt sich trotz Erstattung vor Zahlung freigeben**

P1 · Befund · Erledigt

**Beleg und Folge** · `app/finanz319.py:_month` prüft Betragssummen und Endstatus. Mit der Testuhr wurden zunächst Zahlung und Gutschrift über 990 Cent am 18. März erfasst und anschließend die Erstattung auf den 17. März datiert. In beiden Studios ergaben sich 13 Journalzeilen, null Klärfälle und am 4. April eine Freigabe mit Revision 1. Der technische Vergleich gegen dieselben Zeilen erkennt diesen inneren Widerspruch nicht. Siehe `docs/finanz319.md`, Kontrollrechnung.

**Änderung und Abnahme** · Je Zahlungsversuch die Zeitfolge des Eingangs und seiner Korrekturen prüfen. Eine vorangehende Erstattung oder Rückgabe als konkreten Klärfall ausweisen und `finanz.close` sperren. Je Studio muss der Rücksprung der Testuhr ohne Freigabe bleiben. Der Eingang im März mit Erstattung im April bleibt korrekt auf beide Monate verteilt. Bei identischen Sekunden entscheidet die Journalreihenfolge.

**Nachweis** · 3.27.0 R4 · tests/test_finanzen348.py · Rückgaben vor Eingang auch am Monatswechsel gesperrt. Gleiche Sekunde und reguläre Folge mitgeprüft.

### FIN-06

**Ein vollständiger Export kann für die Monatsprüfung zu groß sein**

P2 · Befund · Erledigt

**Beleg und Folge** · Bei 22.010 Buchungen im Dezember betrug die Monats-CSV inklusive UTF-8-Kennung 1.155.534 Byte in Nord und 1.166.580 Byte in Sued. `scripts/monatsabgleich315.py:compare` verarbeitete diese Testpaare ohne Differenzen. `web/finanz319.js` und `app/finanz319.py:_compare` begrenzen den Import wie dokumentiert auf 1.000.000 Byte. Auch `finanz.close` setzt diesen Import voraus. Der erfolgreiche separate Vergleich reicht damit für eine Freigabe in der Anwendung nicht aus.

**Änderung und Abnahme** · Die zulässigen Größen für Gegenjournal, Übertragung und Freigabe aufeinander abstimmen. Vor dem Vergleich erkennbare Grenzen anzeigen und größere Monate kontrolliert in begrenzten Abschnitten über alle Referenzen prüfen. Je Studio eine unabhängige synthetische Gegenquelle mit 22.010 Zeilen sowie Fälle direkt unter, auf und über der festgelegten Bytegrenze testen. Bei vollständigem Treffer genau eine Freigabe, bei einem Cent Differenz, fehlendem Abschnitt oder doppelter Referenz keine.

**Nachweis** · 3.27.0 R4 · tests/test_finabschnitte348.py · Je 22.010 Buchungen, bis zu 100.000 Referenzen und 16.777.216 Byte. Fehlende Teile, Duplikat und Centabweichung verhindern die Freigabe.

### FIN-07

**Die Monatsprüfung liest das Journal für jeden Beleg erneut**

P2 · Befund · Erledigt

**Beleg und Folge** · Beim letzten Belegabgleich in `app/finanz319.py:_month` zeigte der SQLite-Plan `SCAN l LEFT-JOIN` für `fin_ledger`. Beim Wechsel von 2.000 auf 4.000 zusätzliche Belege pro Studio stieg die Arbeit je Übersicht von rund 32,5 auf 129,1 Millionen SQLite-Schritte. `app/server.py:Service.request` reserviert dafür bereits bei `finanz.summary` und `finanz.compare` den Schreibzugriff. Auch das andere Studio kann in dieser Zeit auf das Schreiben warten.

**Änderung und Abnahme** · Belegbuchungen einmal gruppieren oder einen migrationsverträglichen Index auf `fin_ledger(invoice_id)` vorsehen. Der nur im Wegwerfbestand geprüfte Index ergab 335.000 bzw. 669.000 Schritte und identische vollständige Rückgaben in beiden Studios. Bei Verdopplung höchstens dreifache Arbeit je Standort verlangen. Summen, Referenzen, Klärfälle und Prüfsumme müssen identisch bleiben. Eine reine Übersicht soll eine unabhängige Buchung im anderen Studio zulassen. Die Freigabe muss den Stand weiterhin transaktional erneut prüfen.

**Nachweis** · 3.27.0 R4 · tests/test_finanzen348.py · Vollständige Rückgaben gleich, SQLite-Arbeit bei Verdopplung von 2.000 auf 4.000 Zusatzbelege etwa verdoppelt. Gleichzeitige Buchung am zweiten Standort gelungen.

### FIN-08

**Gegenjournal und Übergabe an die Buchhaltung nachweisen**

P1 · Abnahme · Offen

**Beleg und Folge** · Der technische Eigenvergleich in `docs/finanz319.md` belegt keine Übereinstimmung mit einer unabhängigen Quelle. `docs/monatsabgleich315.md` erwartet normalisierte Monatsdaten.

**Änderung** · Mit freigegebenen Vergleichsdateien Zahlungen, Kasse, Gebühren, Gutschriften und Rückgaben den Originalbelegen zuordnen. Übernahmeprotokoll der Buchhaltung auswerten.

**Abnahme** · In beiden Studios über einen Monatswechsel stimmen Summen und Belegzuordnung auf den Cent. Eine fehlende und eine doppelte Gegenposition bleiben als getrennte Klärfälle stehen. Kein automatischer Ausgleich bei fehlender Quelle.

### FIN-09

**Historische Vertragslücken vor einem Wechsel sichtbar machen**

P2 · Abnahme · Erledigt

**Beleg und Folge** · `docs/altfaelle3222.md` beschreibt abgeleitete Falllisten und fehlende Referenzen. Frühere Pausen und bereits überschriebene Daten lassen sich ohne Gegenquelle nicht verlässlich ergänzen.

**Änderung** · Je Vertragsgeneration einen Bestand mit bekannten Lücken und mehr als einer Ergebnisseite sichern. Bei paralleler Bearbeitung einen stabilen Stand anbieten oder die Ansicht zur Aktualisierung auffordern.

**Abnahme** · Nach Migration, Konflikt und Rückspiel bleibt jeder ungeklärte Altfall auffindbar. Null erfundene Pausen oder doppelte Aufträge. Geklärte Fälle behalten ihren Nachweis.

**Zwischenstand** · 3.27.0 R5 · Die vollständige Prüfung aller früheren Vertragsgenerationen steht aus. Migration eines Altbestands, je 18 Verträge in Nord und Sued, Seitenwechsel nach paralleler Klärung, Rückspiel und Abgleich der ursprünglichen Aufträge und Pausendaten in `tests/test_altfaelle3222.py`. Der betroffene Standort verlangt einen Neustart der Liste. Die andere Liste bleibt gültig. Historisch fehlende Angaben bleiben unbekannt.

**Nachweis** · 3.27.0 R6 · Die Generationsprobe `scripts/altstand352.py` lief mit 3.24, 3.25, 3.26, 3.27 und R1 bis R4. In acht synthetischen Beständen blieben insgesamt 288 Fälle nachweisbar. 16 Seitenkonflikte und 16 Rückspiele. Auftragskennungen und Pausen blieben unverändert. Keine Freigabe fremder oder unvollständiger Bestände.

## ZUT

**Zutritt, Partner und unbesetzter Betrieb**

### ZUT-01

**Folgebesuch nach verspäteter Erstbestätigung ermöglichen**

P1 · Befund · Erledigt

**Beleg und Folge** · `app/access.py` · `_scan`, `_resolve` und `app/providers_local.py` · `Engine.exchange`. Der lokale Wellpass-Dienst speicherte den ersten Besuch. Während der Antwort lief der QR-Code ab. Die Verwaltung behielt `unclear` und ermittelt den Erstbesuch nur aus `granted`. Nach manueller Klärung und Neustart landeten zwei frische Check-ins nacheinander wieder bei „Unklare Partnerantwort“. Das galt bei beiden Klärergebnissen.

**Änderung** · Das vom Partner bestätigte Erstbesuchsmerkmal getrennt vom tatsächlichen Eintritt führen. Einen Abgleich des bereits gespeicherten Partnerergebnisses zum ursprünglichen Vorgang ermöglichen. Bei ungeklärtem Widerspruch die Sperre und einen konkreten Klärhinweis erhalten. Keine erneute Besuchsanfrage für den alten Vorgang.

**Abnahme** · In `tests/test_partner3.py` die Zeitgrenze aus `tests/test_access.py` · `test_14_scan_waehrend_pruefung_verfallen` mit dauerhaftem Partnerjournal kombinieren. Nach Neustart und bestätigtem Abgleich muss ein neuer gültiger Check-in genau einmal als Folgebesuch gelingen. Kein nachträglicher Öffnungsimpuls. Ohne gespeicherten Erstbesuch bleibt der nächste gültige Besuch ein Erstbesuch.

**Nachweis** · 3.27.0 R4 · tests/test_partner3.py · Mit Auftragsbindung und lokaler Partnerquittung nach Neustart in beiden Studios genau ein Folgebesuch, keine nachträgliche Öffnung. Altfälle ohne Bindung bleiben in Klärung.

### ZUT-02

**Manuell bestätigten Besuch einheitlich ausweisen**

P1 · Befund · Erledigt

**Beleg und Folge** · `web/reception.js` · „Besuch bestätigt“, `app/access.py` · `view`, `app/operations.py` · `_kpi_access`, `app/member.py` · `_home` und `app/providers.py` · `settle_month`. Bei „Partner antwortet zu spät“ und anschließender Bestätigung `used` kamen in der Betriebsstatistik null Eintritte hinzu, die lokale Partnerübersicht blieb leer, der neu erzeugte Laborbericht zählte einen Besuch. Die ursprüngliche Scanentscheidung bleibt `unclear`.

**Änderung** · Die Entscheidung über den Scan, das tatsächlich gemeldete Türsignal und die manuelle Besuchsbestätigung getrennt auswerten. Festhalten, ob das Team einen tatsächlichen Besuch oder nur die Registrierung beim Partner bestätigt. Für denselben Sachverhalt eine gemeinsame Zählregel verwenden.

**Abnahme** · Für `late`, `no_contact`, `stuck` und `open_alarm` mit allen zulässigen Klärergebnissen die Zähler von Mitglied, Betrieb, Firmenfitness und Laborbericht gegenüberstellen. Ein bestätigter tatsächlicher Besuch zählt genau einmal, ein Fehlschlag nullmal. Keine fingierte Sensoröffnung, keine nachträgliche Belegung und keine automatische private Forderung.

**Nachweis** · 3.27.0 R4 · tests/test_besuche350.py · 28 Kombinationen mit zwei Testnetzen und zwei Studios. Bestätigter Besuch zählt einmal, ausgebliebener nullmal. Keine fingierte Sensoröffnung.

### ZUT-03

**Nachträgliche Klärung im bereits abgeschlossenen Monat sichtbar machen**

P1 · Befund · Erledigt

**Beleg und Folge** · `app/lab.py` · `World.daily`, `app/providers.py` · `settle_month`, `app/access.py` · `_resolve`, `_store_report`. Zum Monatswechsel lag eine Freigabe ohne Türkontakt vor. Der Bericht mit null Besuchen erhielt `ok`. Nach Bestätigung des Besuchs zeigte der lokale Monatswert eins. Ein neuer Abgleich übersprang den vorhandenen Bericht weiter als Duplikat, ohne einen Prüffall anzulegen.

**Änderung** · Bei offenen Vorgängen den Monatsstand als vorläufig ausweisen. Nach einer späteren Klärung den ursprünglichen Bericht erhalten und je Standort, Netz, Monat und geändertem Vorgang einen nachvollziehbaren Nachtrag zur Prüfung bilden. Ein bestätigter Eintritt allein begründet keinen Vergütungsanspruch.

**Abnahme** · In `tests/test_providers.py` je einen Fall unmittelbar vor und nach Monatsabschluss klären. Bei nachträglich bestätigtem Besuch genau ein Hinweis zum Vormonat, bei ausgebliebenem Besuch keine offene Differenz. Wiederholung und Neustart erzeugen weder weitere Hinweise noch neue Originalberichte.

**Nachweis** · 3.27.0 R4 · tests/test_providers.py und tests/test_besuche350.py · Ein Nachtrag je späterem zusätzlichen Besuch, getrennte Bestätigung. Ursprünglicher Bericht unverändert.

### ZUT-04

**Vorübergehenden Leserausfall bei belegtem Ferndienst festhalten**

P1 · Befund · Erledigt

**Beleg und Folge** · `app/edge316.py` · `EdgeHub._alarm`, `tick`, `status`, `app/remote315.py` · `MAX_OPEN` und `docs/standort316.md` · „Störungen nachvollziehen“. Bei 64 offenen Fällen und 15 Sekunden ohne Signal blieb der Leser offline mit `alarm=False`. Kehrte er vor dem Freiwerden eines Platzes zurück, blieb auch danach kein Leserfall. Die Gegenprobe mit 63 offenen Fällen erzeugte eine Meldung. Die angekündigte spätere Bearbeitung erfasst nur noch bestehende Störungen.

**Änderung** · Beginn und Ende einer erkannten Störung pro Standort unabhängig von freien Fallplätzen speichern. Ausstehende Meldungen sofort als solche anzeigen. Nach Freiwerden eines Platzes einen noch aktiven Ausfall melden oder einen bereits behobenen mit Zeitspanne zur Nachsicht vorlegen.

**Abnahme** · In `tests/test_edge316.py` 63 und 64 offene Fälle, Wiederkehr vor und nach Freiwerden sowie Neustart prüfen. Jeder erkannte Ausfall ergibt genau einen nachvollziehbaren Verlauf. Höchstens 64 gleichzeitig offene Fälle, keine erneute Alarmierung für einen behobenen Ausfall und keine Wirkung am anderen Standort.

**Nachweis** · 3.27.0 R4 · tests/test_edge316.py · 63 und 64 offene Fälle, Wiederkehr vor und nach freiem Platz und Neustart. Zwei kurze Ausfälle bleiben zwei Nachsichten ohne Alarmversand.

### ZUT-05

**Tarifwechsel zwischen Durchgang und verspäteter Meldung abfangen**

P1 · Befund · Erledigt

**Beleg und Folge** · `app/lab.py` · `World.observe`, `app/incidents.py` · `report`, `_tariff`, `_charge` und `app/studio.py` · `handle`. Beim Durchgang um 12 Uhr galt eine Tageskarte zu 990 Cent. Um 12.05 Uhr kam ein neuer Tarif zu 1.500 Cent plus 200 Cent Startgebühr für 15 bis 16 Uhr hinzu. Die Meldung um 12.10 Uhr zum ursprünglichen Durchgang erlaubte nach ausdrücklicher Bestätigung einen Beleg über 1.700 Cent. Die Tarifsicherung beginnt erst bei Meldungseingang.

**Änderung** · Den für die Nachberechnung maßgeblichen Tarif zum Durchgangszeitpunkt bestimmen. Die Gültigkeit und die Verwendung der Startgebühr nachvollziehbar ausweisen. Bei fehlender eindeutiger Grundlage oder zwischenzeitlichem Tarifwechsel die Berechnung wie in `docs/nachtschicht.md` vorgesehen sperren.

**Abnahme** · In `tests/test_incidents.py` eine sofortige und eine zehn Minuten verspätete Meldung mit identischem Durchgang vergleichen. Bei Tarifwechsel vor oder nach Meldungseingang null neue Belege bis zur Klärung. Bei unverändertem Tarif identischer Betrag, genau ein Beleg nach Bestätigung und kein neues Zutrittsrecht.

**Nachweis** · 3.27.0 R4 · tests/test_incidents.py · 990 Cent bei unverändertem Tarif. Wechsel vor oder nach Meldung, doppelte Gültigkeit und fehlende Zeitdeckung verhindern jeden neuen Beleg.

### ZUT-06

**Besuchstag und Fälligkeit der nachberechneten Tageskarte unterscheiden**

P2 · Entscheidung · Offen

**Beleg und Folge** · `app/incidents.py` · `_charge`, `app/finance.py` · `issue_initial`, `_issue`, `_export`. Bei einem Durchgang am 31. Oktober und Freigabe am 2. November standen Vertragsbeginn, Vertragsende, Belegperiode und Fälligkeit sämtlich auf dem 2. November. Der Fall enthält den ursprünglichen Zeitpunkt. Im Buchungsexport ist der tatsächliche Besuchstag nicht erkennbar. Eine verbindliche Periodenregel für Nachberechnungen fehlt.

**Änderung** · Festlegen, welche Periode der Buchungsexport abbildet. Den Berliner Besuchstag aus dem Durchgang separat am Beleg und im Export verfügbar machen. Die Fälligkeit nach der Freigaberegel bestimmen, damit die Auskunftsfrist keine rückwirkende Überfälligkeit erzeugt.

**Abnahme** · Mit Monatswechsel und einem Durchgang kurz nach Berliner Mitternacht prüfen. Besuchstag stimmt zwischen Fall, Beleg und Export überein. Buchungsdatum bleibt der Freigabetag. Keine Mahnstufe vor Fälligkeit, kein Restguthaben, kein zweiter Beleg bei Wiederholung.

### ZUT-07

**Jeden externen Anbieter separat freigeben**

P1 · Abnahme · Offen

**Beleg und Folge** · `docs/partnerprofile33.md` und `docs/Konzeptreview319.md` unterscheiden simulierte Anbieter von bestätigten Partnerverträgen. Der Laborerfolg gilt nur für die nachgebildeten Protokolle.

**Änderung** · Je Anbieter für Firmenfitness und Zahlungsverkehr ein freigegebenes Testprofil, Schnittstellenversion, Zuordnung und Rückmeldung dokumentieren. Unbestätigte Integrationen im Labor belassen.

**Abnahme** · Für jeden beanspruchten Anbieter und Standort liegen getrennte Protokolle zu Erfolg, Wiederholung, offenem Ausgang und Storno vor. Keine ersatzweise Belastung einer privaten Karte. Bei fehlender Anbieterabnahme keine Aktivierung.

### ZUT-08

**Unbesetzten Betrieb mit realer Meldekette abnehmen**

P1 · Abnahme · Offen

**Beleg und Folge** · Laut `docs/standort316.md` und `docs/Konzeptreview319.md` ersetzen die Laborzustände keine Abnahme von Controller, Türkontakt, Alarmempfang und personeller Übergabe.

**Änderung** · Separaten, beaufsichtigten Vor-Ort-Termin mit Betreiber und zuständigem Fachpersonal planen. Eskalationsfristen, Ersatzverfahren, Rückmeldung und Abbruchkriterien vorher festlegen.

**Abnahme** · Je Standort liegen bestätigte Sollwerte und unabhängige Messungen von Lesung bis Zuständigkeitsübernahme vor. Abweichungen bleiben offen. Ohne dokumentierte Abnahme kein unbeaufsichtigter Modus und keine Gerätesteuerung aus dem Labor.

## ARCH

**Architektur, Daten und Schnittstellen**

### ARCH-01

**Fremde SQLite-Datei wird initialisiert**

P1 · Befund · Erledigt

**Beleg und Folge** · `studio.py` erlaubt einen eigenen Datenbankpfad. `app/db.py`, `_check_sites` und `setup` behandeln eine vorhandene Datei ohne `meta` und ohne Anwendungskennung wie einen neuen Bestand. In zwei Wegwerfproben mit nur einer Mustertabelle entstanden beim Demo- und beim Leerstart jeweils 33 Tabellen. Die spätere Schemaprüfung lehnte diese Mischung ab.

**Änderung und Abnahme** · Vor der Initialisierung neue oder nachweislich leere Datenbanken von unbekannten Beständen unterscheiden. Für beide Startarten je eine Datei mit Fremdtabelle und eine mit unvollständiger Bestandskennung unverändert ablehnen. Bytevergleich, unveränderte Tabellen und keine neuen SQLite-Begleitdateien prüfen. Neuanlage und unterstützte Altbestände müssen weiter starten.

**Nachweis** · 3.27.0 R4 · tests/test_bestand346.py · Unbekannte Dateien bleiben unverändert. Neuaufbau und parallel startende Dienste getrennt geprüft.

### ARCH-02

**Versions- und Strukturprüfung kommt zu spät oder fehlt**

P1 · Befund · Erledigt

**Beleg und Folge** · `app/db.py:setup` schaltet vor der Versionskontrolle auf WAL um. Eine Prüffassung mit unbekannter Version wurde zwar abgelehnt, aber der Dateikopf änderte sich in vier Bytes und der Journalmodus von DELETE auf WAL. Eine zusätzliche Spalte bei unveränderter Version akzeptierte der Start, `restore.py:inspect_database` lehnte denselben Bestand ab.

**Änderung und Abnahme** · Für erkannte Studio-Datenbanken eine gemeinsame lesende Eingangskontrolle mit ausdrücklich unterstützten Schemaständen und Migrationsschritten verwenden. Schemaversion, Modus und Profil vor dem ersten Schreibzugriff prüfen. Unbekannte Version und abweichende Tabelle müssen unverändert scheitern. Die Nachrüstung der bekannten fehlenden Modultabelle aus `tests/test_standortintegritaet326.py:test_legacy_without_history_and_missing_module_table` bleibt erfolgreich und das Ergebnis besteht die Schemaprüfung.

**Nachweis** · 3.27.0 R4 · tests/test_bestand346.py · Prüfung vor WAL-Umschaltung, unbekannte Versionen und Teilstrukturen abgewiesen. Abbruch der Ergänzung lässt den Ausgangsstand unverändert.

### ARCH-03

**Ein fehlender Verweis übersteht den Start**

P1 · Befund · Erledigt

**Beleg und Folge** · `app/db.py:check_site_links` vergleicht vorhandene Elternzeilen über innere Joins. Bei einer Testbuchung mit fehlendem Mitglied lag in Nord und Sued jeweils ein SQLite-Fremdschlüsselfehler vor. `db.setup` öffnete den Bestand dennoch. `restore.py:inspect_database` wies ihn zurück.

**Änderung und Abnahme** · Die bestehende Verweisprüfung um die SQLite-Fremdschlüsselprüfung für das erkannte Schema ergänzen. Je Standort fehlendes Mitglied, fehlenden Kurs und fehlenden Vertragsbezug prüfen. Start und Vorschau müssen alle sechs Fälle ablehnen. Gültige optionale leere Verweise und dokumentierte Altbestände separat bestätigen.

**Nachweis** · 3.27.0 R4 · tests/test_bestand346.py · Fehlende Verweise auf Mitglied, Kurs und Vertrag werden in beiden Studios erkannt.

### ARCH-04

**Vertrag und Beleg können verschiedenen Mitgliedern desselben Standorts zugeordnet sein**

P1 · Befund · Erledigt

**Beleg und Folge** · `app/finance.py` übernimmt beim Einfügen in `fin_invoices` das Mitglied des Vertrags. `app/db.py:check_site_links` prüft für diese Beziehung nur den Standort. Eine abweichende Mitgliedszuordnung in je einem Testbeleg passierte Start und Vorschau mit null SQLite-Fremdschlüsselfehlern. So können Mitgliederlisten und Vertragsabrechnung auseinanderlaufen.

**Änderung und Abnahme** · Die Zuordnung von Rechnung und Vertrag bei der Übernahme prüfen, getrennte Zahlerangaben beibehalten und fachlich erlaubte Altfälle dokumentieren. Ergänzung zu `tests/test_standortintegritaet326.py` mit abweichender Mitgliedskennung in beiden Studios. Beide Fehler müssen erkannt werden, bei korrekten Daten bleiben Mitgliedszuordnung, Belegnummer und Centbeträge unverändert.

**Nachweis** · 3.27.0 R4 · tests/test_bestand346.py · Abweichendes Mitglied am Beleg wird verworfen. Ein separater Zahler bleibt erhalten.

### ARCH-05

**Unvollständige Markenprofile passieren die Bestandsprüfung**

P1 · Befund · Erledigt

**Beleg und Folge** · `app/branding.py:stored` prüft die Standortzuordnung, während `validate` das vollständige Format beim Import verlangt. Ein gespeichertes Objekt allein mit passendem Standort passierte in beiden Studios Start und Vorschau. `view` lieferte nur Standort und Anzeigenamen. `handle` benötigt zum Speichern zusätzlich die Revision.

**Änderung und Abnahme** · Gespeicherte Marke inklusive Revision gegen den gemeinsamen Feldvertrag prüfen und bekannte Altformate ausdrücklich konvertieren. Fehlende Revision, unbekanntes Format, fehlender Name und ungültige Rasterlänge müssen je Standort vor der Übernahme erkannt werden. Kein Markendatensatz bleibt ein zulässiger Standardfall. Einen gültigen Auftritt mit und ohne Logo importieren und nach Neustart unverändert exportieren.

**Nachweis** · 3.27.0 R4 · tests/test_bestand346.py · Start, Vorschau und Rückspiel lehnen unvollständige Markenprofile ab. Gültige Profile mit und ohne Logo geprüft.

### ARCH-06

**Speicherübersicht zählt abgebrochene lokale Kopien als fertig**

P2 · Befund · Erledigt

**Beleg und Folge** · `app/server.py:backup` reserviert zuerst den endgültigen Dateinamen. `app/storage3223.py:_copies` zählt jede reguläre Datei mit passendem Namen. Ein simulierter Schreibabbruch direkt nach der Reservierung änderte die Anzeige von null auf eine Kopie mit null Byte.

**Änderung und Abnahme** · Die Datenbank zunächst in eine private Arbeitsdatei schreiben und erst nach erfolgreicher Prüfung unter dem endgültigen Namen veröffentlichen. Altlasten mit null Byte nicht als abgeschlossene Kopie zählen. `tests/test_konfiguration326.py:test_local_files_without_names_or_creation` um Fehler vor dem Schreiben und während der Prüfung ergänzen. Zahl und Bytessumme bleiben bei beiden Fehlern unverändert, nach Erfolg steigen sie um genau ein Exemplar und dessen Länge.

**Nachweis** · 3.27.0 R4 · tests/test_konfiguration326.py und tests/test_schutz331.py · Abbruch vor dem Schreiben und bei Prüfung, Null-Byte-Datei und Namenskollision geprüft. Nur erfolgreiche Kopien erhöhen Anzahl und Summe.

### ARCH-07

**Wiederholungsantwort unterscheidet ursprüngliche und aktuelle Revision nicht**

P2 · Befund · Erledigt

**Beleg und Folge** · `app/facility.py:handle` und `app/branding.py:handle` speichern nur den Auftragsabgleich und liefern bei Wiederholung den aktuellen Datensatz. Im Profilversuch mit drei Tagen in Revision 1, danach vier Tagen in Revision 2, meldete die Wiederholung von Auftrag 1 in beiden Studios Revision 2 und vier Tage. Es entstand korrekt keine dritte Änderung. Die ursprüngliche Fassung ist aus dieser Antwort nicht ersichtlich.

**Änderung und Abnahme** · Die Antwortsemantik in `docs/Verwaltungsvertrag325.md` präzisieren und die bestätigte Auftragsrevision eindeutig vom aktuellen Stand trennen. Bestehende Quittungen ohne diese Angabe als unbekannt behandeln. Für Profil und Marke je Standort A speichern, B speichern, neu starten, A über den anderen API-Pfad wiederholen. Die Antwort muss A und den aktuellen Stand B unterscheidbar machen. Revision und Journal bleiben bei zwei Änderungen.

**Nachweis** · 3.27.0 R4 · tests/test_verwaltungsvertrag325.py · Zwei Änderungen je Studio und Typ, Neustart und Wiederholung über den anderen API-Pfad. Bestätigt 1, aktuell 2. Frühere Quittungen zeigen unbekannt.

### ARCH-08

**Konfigurationskatalog und Modulverzeichnis decken verschiedene Regeln ab**

P2 · Ausbau · Erledigt

**Beleg und Folge** · `scripts/modulpruefung3223.py:inspect` erfasst im Profilregister vier Grundfelder. `app/settings322.py:editor` liefert zusätzlich die zwei Fotogrenzen. Die Präfixe für Marke und Markenquittung stehen in `app/branding.py` und `app/db.py` außerhalb des zentralen Registers. Der Prozesskatalog nennt vier Referenzen, während etwa `app/monitor317.py` und `server315.py` weitere Startschalter verwenden. Eine grüne Modulprüfung belegt daher keine vollständige Inventur.

**Änderung und Abnahme** · In den zuständigen Modulen maschinenlesbare Feld- und Speicherbeschreibungen pflegen. Katalog und Verzeichnis daraus erzeugen. Jede Startvariable muss einer Zuständigkeit samt Geltungsbereich zugeordnet oder ausdrücklich als intern ausgenommen sein. Ein automatischer Vergleich muss beide Fotogrenzen und beide Markenpräfixe finden sowie absichtlich entfernte Einträge beanstanden. Keine privaten Werte in Verzeichnis oder UI übernehmen.

**Nachweis** · 3.27.0 R5 · Sechs Profilfelder, beide Markenpräfixe und zwölf Prozessreferenzen im Modulverzeichnis. `tests/test_module3223.py` entfernt Einträge und ergänzt unbekannte Startvariablen. Die Prüfung beanstandet alle Varianten. Der Katalog für die Leitung zeigt weiterhin ausschließlich vier Ja/Nein-Angaben zur Umgebung.

### ARCH-09

**Verwaltungsfrontend und Backend lassen sich noch nicht getrennt aktualisieren**

P2 · Ausbau · Erledigt

**Beleg und Folge** · `scripts/modulpaket335.py:contents` kombiniert für die Verwaltung Python-Dienst, Verwaltungsseiten und Mitgliederansicht. `app/webassets3223.py:load` lädt die Seiten beim Start. `docs/Modulpaket335.md` beschreibt diesen gemeinsamen Einzelplatz. Eine reine Oberflächenänderung erfordert weiter die gemeinsame Auslieferung.

**Änderung und Abnahme** · Zwei unabhängig prüfbare Pakete mit eigener Versionsangabe und deklarierter API-Kompatibilität ausgeben. Den bestehenden gemeinsamen Start erhalten. In `tests/test_modulpaket335.py` einen Backend-Start ohne Webdateien und einen separaten Austausch nur des Frontends prüfen. Beide Standorte müssen weiter nutzbar sein. Bei inkompatiblem Vertrag erfolgt vor dem ersten Schreibauftrag eine verständliche Meldung.

**Nachweis** · 3.27.0 R6 · `scripts/modulpaket335.py` und `tests/test_modulpaket335.py` trennen Backend und Frontend. Bei jedem Wechsel zwischen den beiden Oberflächen wurden 46 Dateien über HTTP verglichen. Beide Profile blieben erhalten. Ein inkompatibler Vertrag stoppte vor Datenbankanlage. Der gemeinsame Start bleibt bestehen.

### ARCH-10

**Die dritte Filiale bleibt auf die Kopierprobe beschränkt**

P3 · Ausbau · Offen

**Beleg und Folge** · `app/common.py:SITES`, `app/settings322.py:DEFAULT_LABELS` und `app/db.py:check_site_keys` verwenden den festen Zweierbestand. `scripts/standortprobe326.py` belegt die Erhaltung alter Daten und erwartet die Ablehnung des erweiterten Bestands in der laufenden Anwendung. Eine weitere Filiale ist damit noch nicht einrichtbar.

**Änderung und Abnahme** · Ein versioniertes Standortverzeichnis mit stabilen Kennungen und eigenem Einrichtungsweg ergänzen. Die bisherigen Sperren bis zur vollständigen Migration beibehalten. In einer Kopie die bisherigen 32 Tabellen zeilenweise vergleichen, einen dritten Standort ohne übernommene Kunden einrichten und je Standort eine getrennte Buchung in Verwaltung, App und Simulation prüfen. Unbekannte Kennungen werden weiter abgewiesen. Die unveränderte Ausgangskopie bleibt lesbar.

### ARCH-11

**Verschiedene Verwaltungsstände werden bisher über den alten Pfad verglichen**

P2 · Abnahme · Erledigt

**Beleg und Folge** · `scripts/generationstest.py:API.call` verwendet fest `/api`. Die aktuelle Oberfläche in `web/shell.js` sendet an `/api/v1`. `tests/test_verwaltungsvertrag325.py` prüft beide Pfade am gleichen Dienststand. Diese beiden Belege decken den gemischten Betrieb der aktuellen Oberfläche mit einem früheren Backend nur teilweise ab.

**Änderung und Abnahme** · Eine Referenzfassung und die aktuelle Fassung in beiden Richtungen prüfen. Den jeweils vorgesehenen Pfad verwenden und die Versionsheader kontrollieren. Für Nord und Sued Profiländerung, Kursbuchung, Wiederholung und Konflikt nach Neustart nachweisen. Pro Standort genau eine Buchung und eine Profilrevision je Auftrag. Unbekannte Versionen dürfen keine Änderung auslösen.

**Nachweis** · 3.27.0 R5 · `scripts/verwaltungsprobe.py` gegen 3.26.0. Beide Richtungen über den aus der jeweiligen Oberfläche ermittelten Pfad /api/v1 mit geprüftem Versionsheader. Je Standort und Richtung eine Profilrevision und eine Buchung nach Wiederanlauf. Abweichende Aufträge und unbekannte Version abgewiesen. Die Probe prüft den HTTP-Vertrag.

### ARCH-12

**Der App-Schemavergleich deckt nur erfolgreiche Antworten einer Standortkonfiguration ab**

P2 · Abnahme · Erledigt

**Beleg und Folge** · `scripts/appvertrag311.py:probe` und `compare` prüfen beim Schemaaufruf die Anfrage und die Antwort 200. Der Standort stammt über `scripts/mitgliedsprobe38.py` aus `scripts/betriebsprobe36.py` und ist Nord. Das Modulverzeichnis enthält 18 App-Wege. Erfolgreiche Aufrufe belegen keine Kompatibilität der Fehlermeldungen mit verschiedenen App-Generationen.

**Änderung und Abnahme** · Für beide Studios eigene synthetische Konten und dynamisch ermittelte Vertrags- und Mitgliedskennungen einsetzen. Mit aktivierter Schemaauswertung die gemeinsamen Wege des alten und neuen Vertrags je Standort prüfen. Zusätzlich Eingabefehler (400), Größenüberschreitung (413) und nicht unterstützten Inhaltstyp (415) gegen die jeweils deklarierte Fehlerantwort prüfen. Die Auswertung weist Erfolge und Fehlerfälle je Version und Standort getrennt aus.

**Nachweis** · 3.27.0 R5 · `scripts/appvertrag311.py` mit Schemaauswertung und echter Referenz aus 3.26.0 im lokalen HTTPS-Labor. Für Nord und Sued jeweils 18 Wege, 28 erfolgreiche Paare mit 1.3.0 und 29 mit 1.4.0. Jede Kombination prüft auch die drei deklarierten Fehlerantworten.

## BET

**Verfügbarkeit, Betrieb und Freigabe**

### BET-01

**Fehlenden aktuellen Sicherungsstand melden**

P1 · Befund · Erledigt

**Beleg und Folge** · `app/betrieb317.py` · `maintenance_fault`, `overview` und `betrieb317.py` · `Maintenance.tick`. Frische Meldungen mit `BACKUP_EMPTY` und `EMPTY` ergaben in der nachgestellten Statusprüfung ebenso `False` für eine Störung wie aktuelle Erfolgsberichte mit jahrealtem `createdAt` und `latest`. Die Ausnahme für den ersten Leerstand aus `docs/betrieb317.md` hat keine Bindung an die Einrichtungsphase. So kann der Kontrollplatz einen fehlenden Wiederherstellungsstand übersehen.

**Änderung** · Einrichtungsphase explizit erfassen. Nach dem ersten gültigen Stand weitere Leermeldungen als Störung behandeln. Aktualität von Prüfzeit und verwendbarem Archiv getrennt prüfen. Das zulässige Datenalter aus Sicherungsintervall und Prüftoleranz ableiten.

**Abnahme** · In `tests/test_betrieb317.py` vier Fälle abdecken. Erster Leerstand vor Einrichtung zulässig, späterer Leerstand gestört, neuer Bericht zu altem Archiv gestört, neuer verifizierter Stand wieder bereit. Für Quelle und gebundenes Zweitziel getrennt prüfen.

**Nachweis** · 3.27.0 R4 · tests/test_betrieb317.py · Ersteinrichtung, späterer Leerstand und Zeitgrenzen von Quelle und Zweitziel getrennt geprüft.

### BET-02

**Verspätete Schlussmessung einheitlich bewerten**

P1 · Befund · Erledigt

**Beleg und Folge** · `scripts/dauerprobe329.py` · `measure`, `run` und `scripts/dauernachweis330.py` · `verify`. Bei zwei Sekunden Sollzeit mit Messungen bei 0, 1.500 und 3.000 ms ergab die nachgestellte Steuerung Exitcode 0, `ok=true` und null Auslassungen. Der Prüfer lehnte Messpunkt 3 ab. Die Begrenzung auf die Gesamtdauer verdeckt ein vollständig verpasstes Schlussintervall.

**Änderung** · Für Erzeuger und Prüfer dieselbe Regel je Messzeitpunkt verwenden. Ein verstrichenes Schlussintervall muss den Erfolg bereits im Erzeuger verhindern.

**Abnahme** · `tests/test_dauerprobe329.py` prüft für den letzten Termin die Grenze eine Millisekunde vor, genau auf und eine Millisekunde nach Ende des Intervalls. Für 1 und 30 Sekunden Takt müssen Erzeuger und Prüfer übereinstimmen. Kein positiver Abschluss bei verpasstem Termin.

**Nachweis** · 3.27.0 R4 · tests/test_dauerprobe329.py · Letztes Intervall bei einer und 30 Sekunden jeweils eine Millisekunde vor, auf und nach der Grenze geprüft.

### BET-03

**Abschlusszeile und Abschlusszeit verbindlich prüfen**

P1 · Befund · Erledigt

**Beleg und Folge** · `scripts/dauernachweis330.py` · `read_row`, `verify` und `scripts/dauerstand344.py` · `_Rows.readline`, `_check`. Die synthetische Folge aus `tests/test_dauerstand344.py` mit einem um ein Jahr vorgerückten `endedUtc` ergab `VERIFIED`. Ohne abschließenden Zeilenumbruch bestätigte der Endprüfer den Lauf, während die Zwischenprüfung `INCOMPLETE` meldete.

**Änderung** · Vollständigen Zeilenabschluss als gemeinsame Voraussetzung definieren. Tatsächliche Endzeit gegen die Prüfuhr und gegen den erwarteten Zeitrahmen samt gemessener Einrichtungs- und Abschlussdauer prüfen. Die Prüfuhr für Tests vorgeben.

**Abnahme** · Bei gleicher Prüfuhr darf kein Prüfer einen Abschluss in ferner Zukunft oder eine unvollständige Schlusszeile bestätigen. Vollständig geschriebene aktuelle und ältere gültige Protokolle mit 8.641 Punkten bestehen. Ein Kurzlauf bleibt im Langmodus abgewiesen.

**Nachweis** · 3.27.0 R4 · tests/test_dauerstand344.py und tests/test_dauerprobe329.py · Unvollständige Zeile und unplausible Endzeit abgewiesen, blockierendes Schreiben der Schlussmessung mitgemessen. Synthetische Langprotokolle sind kein Betriebsnachweis.

### BET-04

**Alarmfrist unabhängig von Uhrkorrekturen messen**

P2 · Befund · Erledigt

**Beleg und Folge** · `app/monitor317.py` · `Inbox.watch`, `Inbox.sample`. Die 20 Sekunden bis zur Eskalation ergeben sich aus der Differenz zweier Systemzeiten. Im SQLite-Speichertest blieb eine unbestätigte Meldung nach zehn weiteren Prüfungen im Abstand von zwei Sekunden und einer Rückstellung um 60 Sekunden auf Stufe 0. Ein Uhrsprung nach vorn kann die Eskalation vorziehen.

**Änderung** · Während des Betriebs eine monotone Frist verwenden. Uhrzeiten für die Anzeige beibehalten und eine Regel für offene Meldungen beim Neustart festlegen.

**Abnahme** · `tests/test_monitor317.py` simuliert Sprünge von ±60 Sekunden. Bei fortgesetztem Fehler bleibt vor 20 Sekunden Stufe 0 und bei der ersten Probe ab 20 Sekunden gilt Stufe 1 mit genau einer Revisionserhöhung. Bestätigung und zwei erfolgreiche Entwarnungsproben bleiben wirksam.

**Nachweis** · 3.27.0 R4 · tests/test_monitor317.py · Uhrkorrekturen in beide Richtungen, einmalige Eskalation, Bestätigung und Entwarnung geprüft.

### BET-05

**Archivbestand plattformübergreifend gleich auswählen**

P1 · Befund · Erledigt

**Beleg und Folge** · `app/archiv317.py` · `inventory` verwendet `glob('*.studioarchiv')`. `app/recovery317.py` · `_candidates` und `app/archiv320.py` · `_inventory` normalisieren die Endung. Eine gültige `.STUDIOARCHIV`-Datei auf einem System mit Unterscheidung der Großschreibung kann beim Rückspiel erscheinen und zugleich bei Zweitkopie und Änderungserkennung fehlen.

**Änderung** · Einen gemeinsamen Filter für die Archivendung nutzen. Die bestehenden Prüfungen für Profil, Inhalt und Zieldatei erhalten.

**Abnahme** · Mit zwei gültigen synthetischen Ständen in gemischter Schreibweise unter Linux und Windows dieselben zwei Quelldateien erkennen. Die neuere Datei muss kopiert und beim Rückspiel ausgewählt werden. Ein zweiter Kopierlauf erzeugt null neue Exemplare.

**Nachweis** · 3.27.0 R4 · tests/test_archiv317.py · Gemeinsame Erkennung gemischter Schreibweisen bei Kopie, Rückspiel und Vorschau. Zweiter Kopierlauf ohne neue Kopie.

### BET-06

**Vor der Archivgrenze warnen**

P2 · Ausbau · Erledigt

**Beleg und Folge** · `server315.py` · `--interval`, `app/recovery317.py` · `LIMIT`, `_candidates`, `app/archiv320.py` · `_inventory`, `docs/archiv317.md`. Bei 15 Minuten Intervall entstehen rechnerisch 96 Archive je Tag. Ohne Aufteilung sind 4.096 Dateien nach rund 43 Tagen erreicht, mit zusätzlichen Sicherungen früher. Die nächste Datei blockiert die vollständige Prüfung. Die Aufbewahrung ist eine Empfehlung.

**Änderung** · Für beide Ablagen Zahl, freien Platz und geschätzte Zeit bis zur Grenze anzeigen. Frühwarnung und dokumentierte manuelle Archivaufteilung vorsehen. Keine automatische Löschung.

**Abnahme** · Vorgeschlagene Warnschwelle 90 Prozent. Eingespeiste Inventare mit 3.686, 3.687, 4.096 und 4.097 Dateien ergeben der Reihe nach normal, Warnung, Grenze und gesperrte Prüfung. Keine Datei wird verändert.

**Nachweis** · 3.27.0 R4 · tests/test_betrieb317.py · Bei 3.686, 3.687, 4.096 und 4.097 Archiven auf beiden Seiten vier Zustände ohne Dateiänderung.

### BET-07

**Erweiterte CI bei Änderungen gemeinsamer Abhängigkeiten auslösen**

P1 · Befund · Erledigt

**Beleg und Folge** · `.github/workflows/extended.yml` · beide `paths`-Listen und Job `postgres`. Änderungen allein an `app/common.py` oder `app/server_backup.py` treffen die Filter nicht. Beide Module werden vom Beleg- und Absichtsversuch verwendet. Die regulären Tests in `tests/test_pgspeicher330.py` und `tests/test_pgkurse331.py` überspringen die Integration ohne Labor. Ein grüner Standardlauf lässt den Datenbankpfad damit offen.

**Änderung** · Gemeinsam verwendete Module für Push und Pull Request abdecken. Die Filter mit einer kleinen Liste relevanter Änderungsszenarien prüfen. Den wöchentlichen Lauf als zusätzliche Kontrolle beibehalten.

**Abnahme** · Für jede einzeln geänderte Abhängigkeit und für `scripts/pgabsicht342.py` lösen beide Ereignistypen die erweiterte Prüfung für die vorgesehenen Zweige aus. Der PostgreSQL-Job führt die Laborfälle tatsächlich aus. Auslassungen gesondert ausweisen.

**Nachweis** · Die beiden Ereignisfilter erfassen seit 2c0ea08f ganze Verzeichnisse. `tests/test_workflows345.py` prüft die gemeinsamen Regeln. Der erweiterte Lauf 53036600796 gehört zur selben Revision.

### BET-08

**Freigaben an das tatsächlich getestete Paket binden**

P1 · Ausbau · Erledigt

**Beleg und Folge** · `.github/workflows/test.yml` · `checks` und `simulation`, `scripts/ci_portabel331.py` · `main`, `scripts/paketvergleich332.py` · `verify`. Die CI erzeugt das aktuelle Quellmanifest und prüft zusätzlich eine feste frühere Referenz. Der Windows-Job baut eine eigene Prüflaufzeit. Daraus ergibt sich keine automatische Aussage zum konkret ausgegebenen R3-Archiv.

**Änderung** · Historischen Vergleich beibehalten. Für jeden Kandidaten einen separaten lokalen Freigabebericht aus Quellrevision, Paketprüfung, Laufzeit, enthaltenen Modulen, Testergebnissen und offenen Abnahmen bilden. Nur neutrale Kennzahlen weitergeben.

**Abnahme** · Im unabhängigen Paketlauf müssen Quellmanifest, ZIP-Inhalt, Quellkopie und gegebenenfalls APK zur selben Ausgabe passen. Frisch entpackt starten. Ein abweichendes Modul, ein fremder Quellstand oder eine fehlende Pflichtabnahme verhindert die Kennzeichnung als stabil.

**Nachweis** · 3.27.0 R4 · scripts/kandidat349.py und tests/test_kandidat349.py · Prüft Quellkopie, Handbuch, Laufzeiten, APK und Start einer frischen Entpackung. Die vollständige Prüfung führt alle vier Gruppen selbst aus. Offene Abnahmen bleiben im Bericht, keine automatische stabile Kennzeichnung.

### BET-09

**Durchgehenden 72-Stunden-Lauf abschließen**

P1 · Abnahme · Offen

**Beleg und Folge** · `STATUS.md` · Entwicklungsstand R3, `docs/Dauerprobe329.md` und `.github/workflows/test.yml` · `simulation`. Der Abschluss des R3-Laufs war zum Review offen. Die CI prüft 18 Sekunden und die Abweisung des Kurzprotokolls im Langmodus.

**Änderung** · Den laufenden Versuch ungestört abschließen. Originalprotokoll, Dienststand, Laufzeit und Sicherungsmodus getrennt festhalten. Ergebnis mit beiden Prüfern auswerten. Bei verändertem Dienststand einen eigenen Lauf ansetzen.

**Abnahme** · Genau ein Lauf über mindestens 259.200 Sekunden, 8.641 Punkte, beide Standorte, null Fehler, null Auslassungen, maximal 60 Sekunden Messabstand, maximal 30 Sekunden Uhrabweichung und geordnetes Ende. Beide Prüfer stimmen überein. Bei deaktivierter Sicherung bleibt deren Dauerbetrieb offen.

**Zwischenstand** · Am 01.01.2027 um 12:54:15 Uhr MEZ begann ein eigener [R8b-Versuch](Pruefstand360.md) mit aktivierten Sicherungen. Nur das abgeschlossene Protokoll des passenden Dienststands darf zur Abnahme herangezogen werden.

**Zwischenstand** · Die [Serverkorrektur in R8c](Nachpruefung361.md) ändert den Dienststand. R8d erfordert durch den geänderten lokalen HTTP-Leser ebenfalls einen eigenen vollständigen Lauf.

**Messung** · Die neue [Dauerprobe für R8d](Nachpruefung361.md) mit Sicherungen startete am 01.01.2027 um 13:34:48 Uhr MEZ. Das unvollständige Protokoll wurde abgewiesen.

### BET-10

**Kaltstart mit unabhängiger Kontrollstelle abnehmen**

P1 · Abnahme · Offen

**Beleg und Folge** · `docs/Abnahme332.md` · Durchlauf je Standort, `tests/test_anlauf320.py` · `Restart`, `.github/workflows/test.yml` · `windows-restart`. Wiederholte Prozessneustarts lassen das Verhalten des ausgelieferten Windows-Pakets beim physischen Kaltstart mit getrennten Plätzen offen.

**Änderung** · Auf freigegebenen Übungsrechnern die dokumentierten Abläufe mit synthetischen Meldungen durchführen. Erst Nord sperren und Sued als Vergleich nutzen, dann tauschen.

**Abnahme** · Zwei Protokolle desselben Paketstands. Gemäß vorgeschlagenen Prüfzielen Störung binnen 30 Sekunden, Empfang binnen 15 Sekunden, Bereitschaft binnen 120 Sekunden ab Starter und vollständiger Abgleich binnen zehn Minuten ab Stopp. Null verlorene, doppelte oder standortfremde bestätigte Meldungen.

### BET-11

**Manuelle Übernahme auf dem Ersatzrechner messen**

P1 · Abnahme · Offen

**Beleg und Folge** · `scripts/rechnerwechsel329.py` · `consume`, `docs/Architektur_Eigenbetrieb.md` · A3 und A5. Der Zeitmesser beginnt auf dem Ziel nach Übergabe der Testkopie. Auswahl, Beschaffung und Transport eines unabhängigen Archivs, Stilllegung des bisherigen Schreibers und Rückkehr des ursprünglichen Rechners fehlen in der Gesamtmessung.

**Änderung** · Für eine getrennte Übungsumgebung Ausfallzeit und zulässigen Datenverlust vorab festlegen. Vom Ausfall bis zum ersten bestätigten Fachvorgang am Ersatz messen. Den alten Rechner erst nach Neuaufbau aus dem freigegebenen Stand wieder einbinden.

**Abnahme** · Zwei Standortprotokolle mit gemessener Wiederherstellungszeit und Datenlücke. Genau ein aktiver Schreiber, null verlorene oder doppelte bestätigte Testbuchungen und lokale Zahlungsbelege als Ziel. Beträge in Cent und Gerätesperren vor und nach dem Rückweg abgleichen. Abweichungen sperren die Abnahme.

### BET-12

**Gemeinsame Schreibentscheidung über Rechnergrenzen hinweg**

P1 · Ausbau · Offen

**Beleg und Folge** · `scripts/journalwahl337.py` · `Decision`, `Target`, `docs/Journalwahl337.md` · Betriebsgrenze und `docs/PGAbsicht342.md` · Grenzen. Die Laborprozesse nutzen eine erreichbare Entscheidung und einen erhaltenen lokalen Belegordner. Der reguläre Betrieb kann damit den Verlust der Steuerungsmaschine oder eine Netztrennung noch nicht automatisch auflösen.

**Änderung** · Eine gemeinsame, dauerhaft verfügbare Entscheidungsstelle und unabhängige Belegablage an den Serverpfad anbinden. Vor einer Übernahme die vorherige Schreibberechtigung wirksam entziehen. Bei unklarer Entscheidung Änderungen aussetzen.

**Abnahme** · Im isolierten Verbund konkurrieren zwei Ziele unter gleichzeitigen Buchungen. Bei fehlender eindeutiger Entscheidung erhält kein Ziel eine neue Freigabe. Danach schreibt genau eine Generation. Beide Standorte behalten alle bestätigten Quittungen, Wiederholungen wirken höchstens einmal und der zurückkehrende alte Knoten bleibt bis zur Nachführung gesperrt.

**Zwischenstand** · R8 · [Gemeinsame Übergabe](Schreibwechsel357.md) von Zähler- und Kursbestand mit Zielkennung. Der Versuch umfasst konkurrierende Bewerber und Rückwechsel. Rechnertrennung, Verlust der Entscheidungsstelle und weitere Fachwege fehlen.

### BET-13

**Dienststart und Archivziel auf den Zielsystemen abnehmen**

P1 · Abnahme · Offen

**Beleg und Folge** · `docs/ENTWICKLUNGSZIEL.md` nennt Windows-Aufgabenplanung und Linux-Dienste. Ein Prozessneustart erfasst weder das Verhalten ohne Anmeldung noch den Ausfall des separaten Datenträgers.

**Änderung** · Je Zielsystem Dienstkonto, Startreihenfolge und getrennte Archivablage einrichten. Geplante Unterbrechungen nur in einer unabhängigen Übungsumgebung testen.

**Abnahme** · Je ein Kaltstart ohne Anmeldung und eine getrennte Unterbrechungsprobe während Sicherung oder Vormerkung. Kein doppelter Dienst. Ein fehlendes Archivziel erzeugt eine erkennbare Meldung. Vollständige Sicherung und Wiederanlauf in beiden Studios dokumentieren.

### BET-14

**Aufbewahrung bei Platzmangel kontrolliert steuern**

P2 · Entscheidung · Offen

**Beleg und Folge** · `docs/archiv320.md` und `docs/ENTWICKLUNGSZIEL.md` sehen die Archivansicht als lesend vor. Die Warnung aus BET-06 ersetzt keine verbindliche Entscheidung bei voller Ablage.

**Änderung** · Verantwortung, geschützte Generationen und Mindestreserve pro Archiv festlegen. Eine Vorschau mit den Auswirkungen auf verfügbare Rückspielstände liefern. Bereinigung als gesonderten bestätigten Vorgang behandeln.

**Abnahme** · Bei voller Ablage weder stilles Löschen noch Erfolgsmeldung für fehlende Kopien. Die letzte nachweislich rückspielbare Generation bleibt verfügbar. Ein Abbruch der Vorschau verändert keine Datei.

**Zwischenstand** · [Archivreserve](Uebergabe354.md) berechnet die Lücke für zwei neue Kopien einschließlich freier Dateiplätze. Ein gemeinsamer Datenträger, fehlende Kopien oder zu wenig Platz bleiben sichtbar. Kein automatisches Löschen.

## SEC

**Server und Zugriffsrechte**

### SEC-01

**Öffentlichen App-Zugang als eigenes Betriebsprofil entwerfen**

P1 · Ausbau · Offen

**Beleg und Folge** · Die lokale Verwaltung basiert auf `app/server.py` und `app/loopback_http.py`. `SECURITY.md` unterscheidet lokale Browser, lokale native Piloten und gegenseitig geprüfte Teamgeräte. Es gibt keinen freigegebenen Internetzugang für Mitglieder.

**Änderung** · Einen eigenen Mitgliederdienst mit engem API-Vertrag, Serveridentität, Betriebsgrenzen für Verbindungen und Anfragen sowie separater Verwaltung vorsehen. Lokale Voreinstellungen beibehalten.

**Abnahme** · Die automatisierte Konfigurationsprüfung trennt Verwaltung, Testlabor und Mitgliederdienst. Im isolierten Zielprofil stehen ausschließlich die dokumentierten Mitgliedsfunktionen bereit. Eine unvollständige Einrichtung startet keinen externen Dienst. Vor Einsatz eigene Betriebsabnahme dokumentieren.

**Zwischenstand** · 3.27.0 R6 · Ein [getrenntes Übungsprofil](Mitgliederdienst352.md) prüft sechs Mitgliederwege mit kurzlebigen Identitäten auf dem eigenen Rechner. Sieben Tests je Linux-Laufzeit. Eine Betriebsabnahme für ein eigenständiges Zielsystem und der öffentliche Zugang stehen aus.

**Zwischenstand** · R8 · Die beiden App-Prozesse im [Verbund](Mitgliederverbund359.md) verwenden eine eigene Testidentität und ausschließlich Mitgliederwege. Eine unabhängige Betriebsabnahme des Zielprofils fehlt.

**Prüfhinweis** · Der [Ablauf des Zeitfensters](Nachpruefung361.md) wurde im lokalen App-Verbund korrigiert.

### SEC-02

**Sitzungen und Widerruf zwischen Servern vereinheitlichen**

P1 · Ausbau · Offen

**Beleg und Folge** · Die Zähler in `app/server.py` und die Freigaben in `app/mobile.py` und `app/app319.py` gelten für den laufenden Einzelserver. Das PostgreSQL-Labor ist getrennt. Damit fehlt der Nachweis gemeinsamer Entscheidungen bei einem Serverwechsel.

**Änderung** · Freigaben, Zeitfenster und Widerruf je Konto und Standort gemeinsam führen. Eine unklare Rechteentscheidung darf keinen neuen Geschäftsabschluss erlauben.

**Abnahme** · Beide Anwendungsinstanzen führen bei Wechsel und Neustart dieselben Fristen und Vergabegrenzen. Ein in A bestätigter Widerruf gilt auch in B. In Nord und Sued bleibt je eine unabhängige Verbindung funktionsfähig. Bei Unterbrechung des Rechtespeichers keine neue Freigabe.

**Zwischenstand** · R8 · Zwei lokale [HTTPS-Prozesse](Mitgliederverbund359.md) teilen Zeitfenster und Sperren. Prozesswechsel, letzter Platz im Vergabefenster, Buchungsabbruch und Katalogausfall werden im Wegwerfbestand geprüft. Der reguläre Server und getrennte Rechner stehen aus.

### SEC-03

**Gerätefreigabe unabhängig vom Teamplatz verwalten**

P1 · Ausbau · Offen

**Beleg und Folge** · `docs/Mobil323.md` und `docs/app319.md` beschreiben Testprofile und den zugelassenen Arbeitsplatz. Ausgabe, Ersatz und Rücknahme einer eigenen persönlichen Geräteberechtigung sind noch kein durchgängiger Produktablauf.

**Änderung** · Für das Mitglied Geräteübersicht, Ersatz, Einzelwiderruf und Rückmeldung über die verbleibenden Geräte anbieten. Lokalen Offline-Modus beibehalten.

**Abnahme** · In beiden Studios je zwei Testgeräte einrichten. Beim Ersatz erlischt genau die abgelöste Freigabe. Die andere bleibt nutzbar. Abmeldung, Neustart und Wiederherstellung verhalten sich wie dokumentiert. Kein Verwaltungsprofil auf dem Telefon.

**Zwischenstand** · R8 · [Geräteliste und Ersatz](Mitgliederverbund359.md) über die lokale Test-API mit drei kurzlebigen Geräten je Versuch. Geräte nach Sitzungsende, dauerhafte Ausgabe und native Oberfläche fehlen.

### SEC-04

**Fristentscheidung im getrennten Übungsmanager angleichen**

P2 · Ausbau · Erledigt

**Beleg und Folge** · `docs/AppFreigaben343.md` beschreibt die Prüfung vor dem Speichern im Einzelserver. Im getrennten Labor prüft der Manager die Frist am Eingang. Dadurch kann sich das Ergebnis einer langen Buchung zwischen den Betriebsarten unterscheiden.

**Änderung** · Die Gültigkeit vor dem Abschluss im zuständigen Prozess erneut bewerten. Nach einem Verbindungsabbruch den bestätigten Stand über die bestehende Auftragskennung abfragen.

**Abnahme** · Die gleiche Übungsbuchung vor und nach Fristende in beiden Varianten ausführen. Nach Ablauf vor dem Abschluss weder Buchung noch Erfolgsquittung. Nach bestätigtem Abschluss liefert eine Wiederholung denselben Beleg.

**Nachweis** · 3.27.0 R4 · tests/test_link.py und tests/test_mobile39.py · Ablauf während der Buchung ergibt im getrennten Manager und im Einzelserver keine Buchung und keine Erfolgsquittung. Bestätigter Auftrag über eine neue Verbindung wiederholbar.

### SEC-05

**Profilwechsel und Verlust eines Arbeitsplatzes proben**

P1 · Abnahme · Offen

**Beleg und Folge** · `docs/erneuerung318.md` verlangt die Übertragung neuer Geräteprofile und eine erneute Freigabe. Eine durchgeführte Übergabe mit unabhängigen Rechnern und einer währenddessen abwesenden Station ist offen.

**Änderung** · Wechselplan mit verantwortlicher Rolle, Ersatzplatz, Rückmeldung und Wiederanlauf im privaten Testverbund durchspielen.

**Abnahme** · Vor und nach einem Neustart für beide Standorte dokumentieren, welche Station bereit ist. Erst nach gültiger Zuordnung nimmt eine zurückkehrende Station ihre Rolle wieder auf. Die Kontrollstelle erhält keine Mitgliederdaten. Protokoll nur mit technischen Kennungen.

## DAT

**Datenschutz und Support**

### DAT-01

**Antragsstatus und tatsächlich erledigte Löschung trennen**

P1 · Ausbau · Erledigt

**Beleg und Folge** · `app/privacy.py` leitet den Status aus der Nachricht ab. Laut `docs/datenschutz311.md` bedeutet „Abgeschlossen“ ein geschlossenes Gespräch. Eine Verarbeitung der betroffenen Daten ist damit ungeklärt.

**Änderung** · Pro Datenbereich eine verantwortete Entscheidung mit Ergebnis und ggf. Folgetermin erfassen. Betroffenen die Entscheidung getrennt vom Gespräch anzeigen. Keine pauschale Löschautomatik für Finanzbelege.

**Abnahme** · Ein reines Schließen der Nachricht bestätigt keine Datenlöschung. Für zwei Testkonten je Standort bleiben erledigte, zurückgestellte und abgelehnte Bereiche unterscheidbar. Wiederholung erzeugt keine zweite Bearbeitung.

**Nachweis** · 3.27.0 R6 · `tests/test_decisions.py` mit vier Testkonten. Pro Bereich gibt es eine verantwortete Bearbeitung, Ablehnung oder Wiedervorlage. Schließen des Gesprächs und die Bearbeitungsstände sind getrennt. Keine automatische Löschung. Die Behandlung nach Rückspiel ist DAT-02.

### DAT-02

**Löschentscheidungen nach Rückspiel erneut anwenden**

P1 · Ausbau · Offen

**Beleg und Folge** · `docs/Konzeptreview319.md` und `docs/datenschutz311.md` lassen den Umgang mit älteren Sicherungen offen. Ein geprüftes Datenbankabbild kann älter als die letzte Bearbeitungsentscheidung sein.

**Änderung** · Aufbewahrung je Datenklasse, Verantwortliche und maßgebliche Entscheidungen außerhalb der zurückgesetzten Kopie festlegen. Vor Wiederaufnahme betroffene Bereiche abgleichen.

**Abnahme** · Eine Sicherung vor einer bestätigten Testlöschung von Foto und Nachricht zurückspielen. Bei fehlendem Abgleich bleibt die Bereitstellung gesperrt. Nach Abgleich ist der gelöschte Testinhalt nicht mehr abrufbar. Erhaltene Belege und das andere Konto bleiben unverändert.

**Zwischenstand** · [Rückspielübung](Uebergabe354.md) für neue Einzelmeldungen. Fünf unvollständige Freigaben sperren den Laborstart. Ein Abbruch nach Nord hinterlässt keine Teiländerung. Im normalen Rückspiel und für bearbeitete Verläufe weiterhin offen.

**Zwischenstand** · R8 · Der [reguläre Start](Wiederanlauf356.md) nach Offline-Rückspiel bleibt mit ungeklärten App-Nachrichten gesperrt. Fotoentzug und Entfernung neuer Einzelhinweise sind prüfbar. Externe Entscheidungsquelle, Verläufe und andere Archive bleiben offen.

### DAT-03

**Vollständige Teilauskunft auch bei großen Trainingseinheiten**

P2 · Ausbau · Erledigt

**Beleg und Folge** · `app/privacy.py` begrenzt die Ausgabe auf 1,5 MiB. `docs/datenschutz311.md` verweist bei einem zu großen Einzelbereich ans Studio. Getrennte Abrufe haben keinen gemeinsamen festgeschriebenen Stand.

**Änderung** · Einen standortgebundenen Auskunftsstand mit Teilnummer, Inhaltsübersicht und Fortsetzung innerhalb eines Monats anbieten. Den Umfang der vier Bereiche klar benennen.

**Abnahme** · Bei 1.572.863, 1.572.864 und 1.572.865 UTF-8-Bytes und gleichzeitiger neuer Buchung bleibt der Stand eindeutig. Alle Teile ergeben ohne Duplikate genau die freigegebenen Datensätze oder melden einen kontrollierten Neustart.

**Nachweis** · 3.27.0 R5 · `tests/test_privacy311.py` prüft die drei Byte-Grenzen, standortgebundene Folgeteile und eine neue Buchung. Eine Änderung erzwingt einen Neustart der Auskunft. Die vier Bereiche und ihre Zähler sind in `docs/datenschutz311.md` erläutert. App-Vertrag 1.4.0, Einzelabruf weiterhin möglich.

### DAT-04

**Abgeschnittenen Diagnosebericht kenntlich machen**

P2 · Befund · Erledigt

**Beleg und Folge** · `app/diagnostics.py` begrenzt den Bericht auf 500 Ereignisse. `web/shell.js` nennt die Grenze. Zwei synthetische Bestände mit 500 und 501 gleichartigen Einträgen lieferten identische Berichte einschließlich `skipped=0`. Das Supportteam erkennt weitere Treffer nicht.

**Änderung** · Bei gleicher Filterung einen weiteren zulässigen Eintrag prüfen und mehr Treffer im Bericht und in der Ansicht kennzeichnen. Ungültige Zeilen getrennt zählen.

**Abnahme** · Für 59, 60, 61 und 499, 500, 501 Treffer sind Anzeige und Export eindeutig. Prüfung auch mit Support-ID, Warnfilter und gemischtem Labor. Die Positivliste bleibt erhalten.

**Nachweis** · 3.27.0 R4 · tests/test_diagnostics.py · Je ein Treffer vor, auf und über 60 und 500. Passende und verworfene Einträge auch bei zwei Laborbeständen getrennt geprüft.

### DAT-05

**Zugriffsrechte lokaler Arbeits- und Sicherungsordner abnehmen**

P1 · Abnahme · Offen

**Beleg und Folge** · `SECURITY.md` beschreibt den Einfluss vorhandener Ordner und der Windows-Zugriffslisten. Dateirechte auf realen Geräten mit mehreren Betriebssystemkonten sind offen.

**Änderung** · Für Benutzer-, Dienst- und Archivkonto getrennte Verzeichnisse vorsehen und die effektive Zuordnung bei Einrichtung und Rückspiel dokumentieren.

**Abnahme** · Auf Windows 11 und Linux je einen leeren und bestehenden Zielordner prüfen. Ungeeignete Freigaben werden vor Inbetriebnahme gemeldet. Die freigegebenen Rollen können den vorgesehenen Ablauf und das Rückspiel ausführen. Keine sensiblen Pfade im Supportexport.

## SIM

**Simulation und digitaler Zwilling**

### SIM-01

**Eine Lesung am anderen Standort dem dortigen Leser zuordnen**

P1 · Befund · Erledigt

**Beleg und Folge** · Laut `docs/simulator-api.md` gehört bei `foreign` der Lesereintrag zum anderen Standort. In `app/sim_actions.py::_visit` war das Ergebnis für den Start in Nord korrekt mit `event_site=Sued` markiert. `app/lab.py::unit` bindet den Beobachter an den Startort. `app/twin.py::Batch.__call__` ignoriert das Leserfeld. Im Versuch landete die Ablehnung mit Tarif und Alias allein in Nord. In Gegenrichtung landete sie allein in Sued. Der Zwilling zählt eine Ablehnung beim falschen Leser. Ein Vergleich kann eine ortsfremde Karte als lokalen Tarifversuch werten.

**Änderung** · Die Spielhandlung am Ausgangsort erhalten. Die bestätigte Leserentscheidung im Archiv des tatsächlichen Lesers gemäß dessen Aufnahmeschalter und Kanalauswahl erfassen. Bei einer dort unbekannten Karte weder Alias noch Tarif vom Ausgangsort übernehmen.

**Abnahme** · In beiden Richtungen einen Fremdversuch ausführen. Bei aktiver Zielaufzeichnung genau eine Ablehnung dort, keine am Ausgangsort und keine aus dem Ausgangsort übernommenen Personenzuordnungen. Bei ausgeschalteter Zielaufzeichnung oder inaktivem Zielkanal kein Eintrag. Der ursprüngliche Testvertrag bleibt unverändert.

**Nachweis** · 3.27.0 R4 · tests/test_buchung347.py · Fremdlesung nur am Zielkanal und ohne Heimatalias. Wiederholung ohne zweiten Eintrag.

### SIM-02

**Eine fehlgeschlagene Kartenausgabe getrennt von einer Leserentscheidung erfassen**

P2 · Befund · Erledigt

**Beleg und Folge** · `app/sim_actions.py::_visit` unterscheidet die Stufen `issue` und `scan`. `tests/test_sim_actions.py::test_unpaid_contract_denied_before_reader` bestätigt den Fall ohne Lesereintrag. Die Probe mit dem unbezahlten Demo-Vertrag 2 in Nord lieferte `stage=issue` und keine Ereignisnummer. `app/twin.py::Batch.__call__` erzeugte dennoch ein Signal `access/denied` mit Profil `flex`. Die Zahl der Leserablehnungen steigt ohne Lesevorgang. `scripts/twin_compare.py::compare` kann diesen Eintrag als Tarifprüfung auswählen und dadurch zwei verschiedene Vorgänge miteinander vergleichen.

**Änderung** · Den Übergang zum Leser als eigenes Kriterium verwenden. Fehlgeschlagene Ausgaben im Spielprotokoll erhalten und vom Leserkanal ausschließen. Ältere Ereignisse ohne Stufenfeld gesondert berücksichtigen.

**Abnahme** · Vor Zahlung kein Leser- oder Ankunftssignal. Nach Zahlung und erfolgreicher Lesung jeweils genau eines. Ein tatsächlich am Leser abgewiesenes abgelaufenes Testticket muss weiterhin genau eine Ablehnung erzeugen. In beiden Studios den Vergleichsausschnitt und das Leserjournal abgleichen.

**Nachweis** · 3.27.0 R4 · tests/test_buchung347.py · Kartenausgabe ohne Scan getrennt von tatsächlichen Lesungen geprüft.

### SIM-03

**In der Spiegelung Kursplatz und Warteliste unterscheiden**

P2 · Befund · Erledigt

**Beleg und Folge** · Bei je einem neu angelegten Kurs mit einem Platz meldete `sim.action` in beiden Studios zuerst eine Buchung, dann Position 2 auf der Warteliste und anschließend die Abmeldung der ersten Person. Die Folge in `sim.twin` lautete jeweils `book, book, cancel`. `app/sim_actions.py::_book` kennt Kapazität und Position. `app/twin.py::Batch.__call__` übersetzt jede physische Buchungsaktion pauschal in `book`, obwohl der Kanal `courses` auch `wait` unterstützt. Die Wiedergabe zeigt zwei Platzbuchungen für einen einzigen Platz. Der Test einer Warteliste lässt sich aus dem beobachteten Verlauf nicht verlässlich nachvollziehen.

**Änderung** · Bei der fachlichen Bestätigung das Ergebnis als strukturiertes Merkmal zurückgeben und für die Spiegelung nutzen. Auf die Auswertung deutscher Meldungstexte verzichten.

**Abnahme** · In Nord und Sued jeweils ein Platz und zwei Anmeldungen. Vor der Abmeldung genau `book, wait`, anschließend genau ein `cancel` und im Kursbestand die nachgerückte Person auf Platz 1. Eine Wiederholung derselben Vorgangskennung erzeugt kein zweites Signal.

**Nachweis** · 3.27.0 R4 · tests/test_buchung347.py · Buchung, Warteliste und Absage ergeben getrennte Signale.

### SIM-04

**Beim Überlauf unabhängig von der Aufteilung dieselben letzten Signale behalten**

P2 · Befund · Erledigt

**Beleg und Folge** · `docs/zwilling313.md` beschreibt das Verdrängen der ältesten lokalen Eingänge. `app/twin.py::Batch.add` verwirft innerhalb einer Gruppe ab 2.000 Einträgen die neu eintreffenden Signale. `Mirror.append` behält dagegen die letzten 2.000. Die synthetische Zählerfolge 1 bis 2.001 ergab in beiden Studios bei einer Übergabe die Werte 1 bis 2.000, bei zwei Übergaben mit 2.000 und einem Signal die Werte 2 bis 2.001. Der Verlustzähler stand jeweils auf 1. `tests/test_twin313.py::test_limit_never_displaces_on_import` prüft die zweite Stufe. Der letzte Messwert hängt allein von der Aufteilung der Folge ab. Der Befund stammt aus einer Grenzprobe am Beobachter. Die Häufigkeit so großer Gruppen im normalen Spielbetrieb ist offen.

**Änderung** · Lokal schon in der Sammelphase die jüngsten Eingänge in Einlieferungsreihenfolge begrenzt puffern. Jede Verdrängung genau einmal zählen. Die bestehende Ablehnung zu großer externer Lieferungen beibehalten.

**Abnahme** · Dieselben 2.001 Signale als eine Gruppe, als 2.000 plus eins und als eins plus 2.000 übergeben. Jedes Ergebnis enthält die Werte 2 bis 2.001 in dieser Reihenfolge bei genau einem Verlust. Zusätzlich mit Vorbestand, erneutem Öffnen und abgewiesener externer Überfüllung prüfen.

**Nachweis** · 3.27.0 R4 · tests/test_buchung347.py · Gleiches Ergebnis für drei Aufteilungen von 2.001 Signalen, Abbruch und Wiederöffnung geprüft.

### SIM-05

**Gemeinsame Trainingspausen für beide Gäste gleich protokollieren**

P2 · Befund · Erledigt

**Beleg und Folge** · In `tests/test_training35.py::Studio` mit 30 Gästen, sozialen Effekten und Start um 9 Uhr begann das erste Gespräch in Nord bei Spielminute 21. Beim Beginn zeigte die zweite Person bereits eine Gesprächsminute. Nach dem Ende bei Minute 23 stand bei einer Person ein zweiminütiger Abschnitt `chat`, bei der anderen ausschließlich eine dreiminütige `rest`-Phase. In Sued zeigte der Verlauf drei Minuten Gespräch gegenüber fünf Minuten Pause. `app/sim_training.py::_Floor.social` wechselt die Phase ohne neue Startzeit. `_Floor.release` setzt den Gesprächspartner vor dessen eigener Verbuchung auf Pause. Zwei Gäste erhalten den sozialen Effekt, doch eine spätere Auswertung kann das gemeinsame Gespräch nur bei einer Person nachvollziehen. Die angezeigte Gesprächsdauer kann eine vorangegangene Einzelpause enthalten.

**Änderung** · Vorherige Einzelpause beim Eintritt in das Gespräch abschließen. Für beide Gäste dieselben Gesprächsgrenzen verwenden. Auch bei einer vorzeitigen Umleitung die Gesprächszeit für beide genau einmal verbuchen.

**Abnahme** · In Nord je zwei, in Sued je drei Gesprächsminuten für beide Teilnehmer und die vorherige Einzelpause separat. Für Minutenlauf, Zeitsprung und Wiederaufnahme während des Gesprächs identische Verläufe prüfen. Bei Abbruch keine doppelte Zeit oder erneute Motivationsgutschrift.

**Nachweis** · 3.27.0 R4 · tests/test_training35.py · Beide Gäste erhalten je zwei Gesprächsminuten in Nord und je drei in Sued. Einzelpause, Abbruch, Zeitsprung und Wiederaufnahme separat geprüft.

### SIM-06

**Auslastung und Wartezeiten kalibrieren**

P2 · Abnahme · Offen

**Beleg und Folge** · `docs/Konzeptreview319.md` nennt die Kalibrierung als offen. Eine reproduzierbare Spielschicht allein belegt keine realistischen Wartezeiten.

**Änderung** · Getrennte, freigegebene anonyme Vergleichsreihen für ruhige und stark belegte Zeiträume festlegen. Aussagen auf die gemessenen Szenarien beschränken.

**Abnahme** · Für beide Standorte Belegung, Aufenthaltsdauer und Wartezeit je Zeitfenster vergleichen. Toleranzen und Zahl der Wiederholungen vorab festlegen. Bericht zeigt Abweichungen und Ausreißer einschließlich einer unabhängigen Vergleichswoche.

### SIM-07

**Zeitüberschreitungen bei Anmeldung und Spielkonfiguration unter Windows klären**

P2 · Befund · Offen

**Beleg und Folge** · Der [Zusatzlauf mit Python 3.13](Nachpruefung361.md) meldete zwei Zeitüberschreitungen. Die anschließende Dateisperre ließ sich mit einer kontrolliert verzögerten Diagnose nachstellen. Die genaue Ursache der langen Antwortzeiten ist unbekannt.

**Änderung** · R8c wartet auf laufende Aufträge. R8d prüft das Beenden ungenutzter Leseverbindungen plattformübergreifend, nachdem der erste Versuch unter Windows scheiterte. Für die Latenz die Zeiten für Diagnose, Aufruf des Verwaltungsprozesses und Rückgabe getrennt erfassen.

**Abnahme** · Unter beiden Windows-Laufzeiten Anmeldung, Konfiguration und den Abbruch mit offener Anfrage wiederholt prüfen. Die fünf Sekunden für eine reguläre Anfrage bleiben bestehen. Die abgebrochene Verbindung darf keinen offenen Datenbankzugriff hinterlassen. Den fachlichen Ausgang nach dem Neustart abgleichen.

**Zwischenstand** · Die [R8d-Prüfungen](Nachpruefung361.md) zur Anmeldung und Spielkonfiguration einschließlich der Abschaltung bestanden unter Linux und Windows mit Python 3.12 und 3.13. Die ursprünglich gemessene Zeitüberschreitung ist weiter zu untersuchen.

## KI

**Modellbetrieb und MCP**

### KI-01

**Freigegebenes Modell und tatsächlichen MCP-Host prüfen**

P2 · Abnahme · Offen

**Beleg und Folge** · `app/ai.py` trennt Werkzeugauswahl, Vorschlag und Übernahme. `docs/ai.md` beschreibt die optionale Modellanbindung. Die eingegebene Frage geht an den Modellserver. Die Einstellungen des konkreten Hosts sind damit noch nicht abgenommen.

**Änderung** · Testprofil je Host mit synthetischen Fragen und freigegebenen Werkzeugen führen. Protokollumfang und Verantwortlichkeit für Freigaben festlegen. Bei unklarem Betriebsprofil Modellzugriff deaktiviert lassen.

**Abnahme** · Für alle fünf Rollen und beide Standorte stimmen Werkzeugliste und freigegebene Aktionen überein. Nach Rechtewechsel oder Ablauf keine Übernahme eines alten Vorschlags. Die Modellanfrage enthält keine Ergebnisdaten. Supportexport und freigegebene Hostprotokolle enthalten keine Inhalte der Testfrage oder Zugangswerte.

### KI-02

**Verantwortung für KI-Vorschläge ausdrücklich festlegen**

P2 · Entscheidung · Offen

**Beleg und Folge** · In `docs/ai.md` ist eine Freigabe eigener Vorschläge der Leitung im Test zulässig. `app/ai.py` erzeugt internen Prüfbedarf. Ein vorgeschriebenes Vier-Augen-Verfahren ist bisher kein Produktziel.

**Änderung** · Vor dem Pilotbetrieb pro Werkzeug entscheiden, welche Rolle vorschlagen und bestätigen darf und ob eine andere Person bestätigen muss. Den begrenzten Umfang im Freigabedialog zeigen.

**Abnahme** · Die beschlossene Matrix ist im Handbuch und im Rollentest identisch. Doppelbestätigung erzeugt genau eine Aufgabe. Zwischenzeitliche Änderungen machen den Vorschlag ungültig. Es gibt keine automatische Zahlung oder Mitteilung.

## QS

**Qualität und Produktsteuerung**

### QS-01

**Fachentscheidungen von der technischen Ablaufsteuerung lösen**

P2 · Ausbau · Offen

**Beleg und Folge** · Die AST-Auswertung der direkten Python-Module in `app` zeigt fünf Funktionen mit mehr als 100 Quellzeilen. Besonders umfangreich sind `app/access.py` mit `_scan` (152 Zeilen) und `app/partner_manager.py` mit `_payment` (142 Zeilen). Prüfungen und Fortschreibung sind dadurch schwieriger isoliert zu vergleichen.

**Änderung** · Zuerst die Entscheidungstabellen für Zutritt und Zahlung als Tests festhalten. Anschließend Berechnung, Zustandswechsel und Quittung schrittweise trennen, ohne die Transaktionsgrenze zu verlagern.

**Abnahme** · Entscheidungen und Quittungen stimmen vor und nach der Umstellung für beide Standorte bei Erfolg, Ablehnung, offenem Ausgang und Wiederholung überein. Ein Fehler vor Abschluss hinterlässt keine Teilbuchung.

### QS-02

**Beenden des portablen Servers unter Last verlässlich nachweisen**

P1 · Abnahme · Offen

**Beleg und Folge** · Bei R2 und einmal bei einer R3-Vorprobe aus der Quellkopie verstrichen acht Sekunden bis zum Abbruch der Prüfung. Die genaue Ursache ist offen. `studio.py` verarbeitet den Abbruch jetzt kooperativ. Zwei lokale Serien mit je 20 regulären Abschaltungen gelangen.

**Änderung** · In der Paketprüfung Start, laufende Abfrage, Beendigung und Aufräumen getrennt messen. Die neue Behandlung in `tests/test_paketstand331.py` mit wiederholtem Parallelbetrieb ergänzen.

**Abnahme** · Je Plattform und Startart 50 Durchläufe unter gleichzeitiger Fachlast. Kein verwaister Dienst, keine gesperrte Datenbank, kein Überschreiten der bisherigen Frist. Bei Abweichung die betroffene Phase ohne Betriebsdaten ausweisen.

**Zwischenstand** · 3.27.0 R5 · Zwei lokale Serien mit je 50 Abschaltungen bei gleichzeitig offenen Antworten aus Nord und Sued. Linux mit Python 3.12.16 und portabel 3.13.5. Größte Abschaltzeiten 517 und 595 ms. Alle Datenbanken waren sofort exklusiv prüfbar. Die Windows-Serien und der Abgleich mit dem fertigen Paket bleiben erforderlich.

**Zwischenstand** · 3.27.0 R6 · Aus der frisch entpackten R5-Ausgabe unter Linux kamen 50 von 50 weitere erfolgreiche Abschaltungen hinzu. Die Windows-Serie für 3.13 muss nach der Abweichung in der Schichtprobe noch vollständig durchlaufen.

**Messung** · R6 · Die vier Fachtestserien im [Paketquellstand](https://github.com/Griggelor/ShapeMyGym/actions/runs/53126096397) erreichten je 50 Abschaltungen. Unter Windows 3.12 und 3.13 lag das Maximum bei 234 und 207 ms, unter Linux bei jeweils 214 ms. Die entpackte private Linux-Ausgabe erreichte 50 von 50 mit höchstens 565 ms. Der zusätzliche Windows-Nachbau prüft nun fünf Gruppen zu zehn Starts. Ein Nachweis am konkreten privaten Windows-Paket bleibt offen.

**Zwischenstand** · R8b · [Paket- und Plattformprüfungen](Pruefstand360.md). Das konkrete Windows-Paket auf dem Zielgerät mit 67_Paketpruefung.cmd in einer unbenutzten Kopie prüfen. Die getrennte Windows-Laufzeit auf GitHub hat ein anderes Paketmanifest.

### QS-03

**Last aus mehreren Rollen gleichzeitig messen**

P2 · Abnahme · Offen

**Beleg und Folge** · `docs/ErweiterteTests.md` weist auf Einzelmessungen hin. `docs/ENTWICKLUNGSZIEL.md` fordert kombinierte Geschäftsabläufe. Aus vorhandenen Listenzeiten folgt keine Zahl gleichzeitiger Nutzer.

**Änderung** · Ein wiederholbares Lastprofil mit Mandaten, Buchungen, Nachrichten, Fotos, Exporten und laufender Sicherung je Standort vereinbaren. Antwortzeit und Wartedauer separat erfassen.

**Abnahme** · Bei gleicher Datenmenge einen und zwei Dienste vergleichen. Nutzerzahl, Hardware, Durchsatz, 95. und 99. Perzentil, Fehlerrate und vereinbarte Grenzwerte veröffentlichen. Keine fehlenden oder doppelten Quittungen. Alle vollständigen Exporte stimmen mit dem Ausgangsstand überein.

**Zwischenstand** · Die [Rollenprobe](ErweiterteTests.md#gleichzeitige-rollen) prüft in drei Serien 960 Vorgänge. Ein zweiter Dienst brachte keinen verlässlichen Durchsatzvorteil. Grenzwerte und ein Vergleich mit getrennten Servern auf Zielhardware sind offen.

### QS-04

**Wartung und Störungsübergabe bis zur Erledigung verfolgen**

P2 · Abnahme · Offen

**Beleg und Folge** · `docs/Konzeptreview319.md` nennt die Übergabe an Dienstleister als offen. `app/facility.py` deckt interne Vorgänge ab. Die Verantwortungsübernahme außerhalb des Studios ist nicht nachgewiesen.

**Änderung** · Im Labor je eine zuständige Person, Frist, Vertretung und Rückmeldung für Defekt und Gefahr definieren. Bis zur fachlichen Abnahme bleibt die betroffene Einrichtung im vorgesehenen Sperrzustand.

**Abnahme** · Je Standort einen überfälligen und einen rechtzeitig bearbeiteten Fall einschließlich Schichtwechsel und Wiederöffnung nachstellen. Genau eine Eskalation pro Friststufe. Ohne bestätigte Abnahme keine Freigabe und keine externe Nachricht.

### QS-05

**Führendes System beim Pilotwechsel pro Datenbereich festlegen**

P2 · Entscheidung · Offen

**Beleg und Folge** · `docs/Konzeptreview319.md` setzt historisch einen bestimmten Anbieter voraus. `docs/monatsabgleich315.md` und `docs/abgleich321.md` beschreiben Gegenquellen. Betreiber brauchen eine neutrale Entscheidung, welche Quelle während der Umstellung maßgeblich ist.

**Änderung** · Für Mitglied, Vertrag, Zutritt, Zahlung und Monatsabschluss die führende Quelle, Zuordnung, Übergabezeit und Rückkehrentscheidung dokumentieren. Frühere Annahmen als historisch kennzeichnen.

**Abnahme** · Bei widersprüchlichen Gegenbelegen übernimmt die Anwendung keinen Wert stillschweigend. Ein Übungslauf wechselt hin und zurück, erhält die Belege und weist alle nicht zugeordneten Fälle aus.

**Zwischenstand** · [Übergabeplan](Uebergabe354.md) und Hin- und Rückwechsel mit 64 Positionen und 60 erkannten Abweichungen. Die Zuordnung verschiedener Anbieterkennungen und die verbindliche Freigabe durch den Betreiber stehen aus.

### QS-06

**Marke und Vertriebsweg vor öffentlichem Produktstart bestätigen**

P3 · Entscheidung · Offen

**Beleg und Folge** · `README.md` beschreibt die noch offene Marken- und Domainprüfung. `LICENSE.md` und `DRITTKOMPONENTEN.md` trennen private Nutzung, Betrieb und Komponenten. Eine endgültige Produktfreigabe liegt nicht vor.

**Änderung** · Vor eigenständigem Vertrieb den gewählten Namen, Domainzuordnung, Lizenzkontakt, zulässige Paketbestandteile und Verantwortliche dokumentieren. Den Namen der Testausgabe beibehalten.

**Abnahme** · Freigabeentscheidung mit Datum und Verantwortlichkeit liegt für die jeweilige Ausgabe vor. README, Produktseite, Offline-Hilfe und Einzelpakete enthalten übereinstimmende Nutzungshinweise und aktuelle Hinweise zu Drittkomponenten.

### QS-07

**Durchgängige Bedienung mit Tastatur und Bildschirmleser nachweisen**

P2 · Abnahme · Offen

**Beleg und Folge** · `SW-Review.txt` und `docs/Konzeptreview319.md` verlangen die Prüfung in zwei Marken. Einzelne DOM-Prüfungen belegen keinen vollständigen Arbeitsablauf.

**Änderung** · Nach UX-09 und UX-10 den gesamten Weg von Anmeldung und Standortwechsel bis Kurs, Stornierung und Fotoabbruch mit Tastatur und Bildschirmleser prüfen.

**Abnahme** · Mit je einem dokumentierten Desktop- und Mobilprofil in beiden Studios jede Aktion erreichen, Ergebnis und Fehler zuordnen und den Fokus nach dem Schließen wiederfinden. Keine Bedienung allein über Farbe oder Zeigegerät.

### QS-08

**Kurzlauf unter Windows reproduzierbar auswerten**

P2 · Befund · Offen

**Beleg und Folge** · Ein Windows-Job mit Python 3.13 meldete bei `tests/test_dauerstand344.py` einen Rückgabewert 1 des einsekündigen Dienstlaufs. In anderen Läufen trat dies nicht auf. Die ursprüngliche Meldung enthielt keine Fehlerphase.

**Änderung** · Bei Fehlschlag die technische Phase und Zähler erfassen. Der Test enthält jetzt diese Diagnose. Die Ursache eingrenzen und bei Bedarf den Ablauf korrigieren. Zeitbedingungen unverändert lassen.

**Abnahme** · Für Windows 3.12 und 3.13 jeweils zehn erfolgreiche frische Dienststarts auch unter Last. Jeder absichtlich abgebrochene Kurzlauf bleibt ohne Dauerfreigabe. Ein erfolgreicher Wiederholungslauf allein schließt die Karte nicht.

**Zwischenstand** · 3.27.0 R4 · Die Windows-Startfolge enthält jetzt scripts/kurzlauf351.py für 3.12 und 3.13. Die lokale Vorprobe startete zehn Dienste in fünf Paaren mit zwanzig Messungen und verwarf alle zehn Teilprotokolle. Der frühere sporadische Abbruch bleibt ohne eindeutige Ursache.

**Zwischenstand** · 3.27.0 R5 · Die Diagnose trennt erste Abfragedauer und Pause zum zweiten Start. Zwei kontrollierte Überschreitungen mit 2.092 ms wurden abgewiesen. Die reale Windows-Ursache ist noch nicht geklärt.

**Zwischenstand** · 3.27.0 R6 · Bei R5 lieferten beide Windows-Laufzeiten je zehn Starts und zwanzig Messungen. Größter Abstand 1.469 ms mit 3.12 und 1.801 ms mit 3.13. Zehn Teilprotokolle je Laufzeit wurden abgewiesen. Die Ursache der früheren Überschreitung bleibt offen.

**Messung** · R6 · Bei 3.12 unter Windows dauerte die erste Abfragefolge 2.391 ms, die zweite 2.265 ms. Keine Pause zwischen beiden Folgen, null Fachfehler, ein verpasster Termin. Der Lauf unter 3.13 bestand mit maximal 1.695 ms Abstand. Die Kurzprobe misst jetzt die acht HTTP-Aufrufe separat. Fristen und Langzeitprotokoll bleiben unverändert.

**Messung** · Nach dem Paketbau bestanden [3.12](https://github.com/Griggelor/ShapeMyGym/actions/runs/53127129910/job/164515165702) und [3.13](https://github.com/Griggelor/ShapeMyGym/actions/runs/53127129910/job/164515165532) je zehn Parallelstarts mit höchstens 1.562 und 1.629 ms Abstand. Längste einzelne Abfrage 442 und 343 ms. Der zuvor zu langsame Einzellauf bleibt ungeklärt.

**Entwicklungsversuch** · Im [erneuten Lauf auf main](https://github.com/Griggelor/ShapeMyGym/actions/runs/53127978361/job/164517818218) verstrichen 2.327 ms unter Windows 3.12. Von den acht Aufrufen benötigten die Lebens- und Bereitschaftsprüfung je 1 ms. Die sechs Studioaufrufe lagen zwischen 253 und 650 ms. Der [Versuch zur Diagnoseablage](Dauerprobe329.md#schreibvorgänge-der-diagnose) senkt für diese Folge die Anzahl der Schreibtransaktionen von 18 auf 12. Der Anteil der Speicherlatenz auf dem betroffenen Windows-Rechner ist unbekannt. Die Karte bleibt bis zur wiederholten Abnahme offen.

**Zwischenstand** · R8 · Der erneute Windows-Versuch von R7a scheiterte vor der ersten Stichprobe. Der [Kurzlauf](Kurzpruefung358.md) unterscheidet nun sechs Einrichtungsschritte und prüft einen tatsächlichen Abbruch.

**Messung** · R8b · Im [Windows-Lauf mit 3.12](Pruefstand360.md) brauchten die erste und zweite Abfragefolge 2.827 und 1.344 ms. Ein verpasster Termin bei null Fachfehlern. Die Zeitanteile vor und nach dem protokollierten Abschluss der Fachtransaktion weiter aufschlüsseln. Die Frist bleibt unverändert.

### QS-09

**Herkunft und Aktualisierung der Testpakete nachvollziehbar machen**

P2 · Ausbau · Erledigt

**Beleg und Folge** · `SECURITY.md` erklärt die Grenze eines internen Manifests. Der Quellstand, die private Laufzeit und die separat signierte Android-Demo haben unterschiedliche Bauwege.

**Änderung** · Einen versionierten Herkunftsnachweis mit Commit, Paketprüfsummen, Laufzeitversionen, enthaltenen Drittkomponenten und Status des Signaturwegs erzeugen. Update und Rückkehr in frischer Kopie beschreiben.

**Abnahme** · Das Gegenprüfen eines unveränderten Pakets gelingt ohne Entwicklungsinstallation. Eine abweichende Laufzeit oder ein unpassender Herkunftsnachweis wird gemeldet. Die Offline-Demo bleibt als Testsignatur ausgewiesen. Eine Wechselprobe erhält Altbestand und Rückweg.

**Zwischenstand** · 3.27.0 R4 · Der lokale Kandidatenbericht verknüpft Inhalte und Prüfwerte der portablen Gesamtausgabe. Eine signierte Herkunftskette, die eigenständige Gegenprüfung ohne Git und ein vollständiger Paketwechsel stehen noch aus.

**Nachweis** · 3.27.0 R6 · `scripts/herkunft352.py` gleicht das ZIP mit einer separat aufbewahrten Beschreibung ohne Git ab. `tests/test_herkunft352.py` verwirft veränderte Berichte und abweichende Laufzeiten. `scripts/paketwechsel352.py` prüfte R3 zu R5 und zurück unter Linux mit je zwei Buchungen und 8.980 Cent Testzahlungen. Beide Paketkopien blieben unverändert. Es gibt keine Signatur der Gesamtausgabe.

### QS-10

**Fachliche Referenzfälle gemeinsam mit der Fehlerbehebung speichern**

P2 · Ausbau · Offen

**Beleg und Folge** · Die zusätzlichen Fachproben zu UX-01, UX-02, FIN-02 und ZUT-03 decken Abläufe ab, die trotz der erfolgreichen Bestandstests möglich waren. Die Liste in `SW-Review.txt` allein führt diese Folgen nicht automatisch aus.

**Änderung** · Für jeden bestätigten Codebefund einen negativen Test vor der Korrektur und einen positiven Abschluss nach der Korrektur festhalten. Exporte in einer unveränderten Quellkopie bauen, damit parallele Änderungen die Prüfung nicht verfälschen.

**Abnahme** · Der jeweilige Ausgangsstand zeigt die beanstandete Wirkung. Die korrigierte Ausgabe besteht den Test für Nord und Sued und die bestehende Suite. Jede geschlossene Karte nennt Test und Revision. Keine produktiven Daten in Testdateien.

**Zwischenstand** · 3.27.0 R4 · Die Stabilisierung ergänzt die Fachfälle direkt bei den jeweils zuständigen Tests. Für eine durchgängige Gegenprobe aller künftigen Änderungen fehlt noch die automatisierte Paarung jeder Ausgangsrevision mit dem korrigierten Stand.

### QS-11

**Betriebsdokumentation der aktuellen Prüfung zuordnen**

P2 · Befund · Erledigt

**Beleg und Folge** · Der Abschnitt „Gesamtprüfung“ im bisherigen Offline-Handbuch führt zum Stand 3.19. `docs/Konzeptreview319.md` und `docs/ENTWICKLUNGSZIEL.md` enthalten historische Annahmen. Frühere Nachweise sind leicht mit der jetzigen Entscheidung zu verwechseln.

**Änderung** · Die historische Prüfung kenntlich machen und aktuelle Freigabe, Roadmap sowie Backlog in Handbuch, Einstieg und Status verlinken.

**Abnahme** · Im gebauten Handbuch und aus dem README sind die aktuelle Entscheidung und alle Karten erreichbar. Das frühere Review behält eine eigene Versionsangabe.

**Nachweis** · Diese Reviewfassung enthält den aktualisierten Einstieg, die getrennten Handbuchkapitel und den Linktest in `tests/test_review345.py`.

### QS-12

**Testumgebung und Prüffunktionen angleichen**

P2 · Befund · Erledigt

**Beleg und Folge** · Der erste R3-Lauf erzeugte einen Ordner im geprüften Verzeichnis. Ein Folgelauf übergab Optionen in `tests/browser/run.py` unvollständig und verglich in `scripts/dauerstand344.py` Metadaten von Pfad und Dateideskriptor plattformübergreifend direkt.

**Änderung** · Temporäre Verzeichnisse unabhängig halten, Prüfoptionen durchreichen und die Stabilität von Pfad und geöffneten Dateien getrennt prüfen.

**Abnahme** · Die ursprünglichen Browserabläufe, Dateiprüfungen und Pakettests bestehen auf den vorgesehenen Plattformen. Die separate sporadische Störung des Windows-Kurzlaufs bleibt unter QS-08 offen.

**Nachweis** · Ab 6f342c7b liegt der unabhängige Testordner vor. In d1539c63 folgten die Weitergabe der Browseroptionen und der plattformspezifische Metadatenvergleich.

### QS-13

**Ältere Schicht unter Windows wiederholbar prüfen**

P2 · Befund · Erledigt

**Beleg und Folge** · Der [Windows-Lauf mit Python 3.13](https://github.com/Griggelor/ShapeMyGym/actions/runs/53124675105/job/164507545152) meldete bei einer alten Schicht abweichende Eintritte und Wartezeiten. Die Prüfdaten blieben unverändert. Im Wegwerflabor genügte eine um 2,1 Sekunden verzögerte lokale Partnerantwort, um ähnliche Abweichungen zu erzeugen. Das ursprüngliche Protokoll enthält keinen Beleg für die genaue Ursache.

**Änderung** · Nur die isolierte Wiederholung verwendet die vorgegebene Antwortzeit des Testpartners. Reguläre Vorgänge messen weiterhin die echte Antwortdauer. Eine absichtlich verspätete Antwort bleibt auch in der Probe zu spät. Bei Abweichung enthält der Test jetzt die betroffene Referenz und Kennzahlen.

**Abnahme** · Beide alten Referenzen mit unveränderten Kennzahlen in mindestens drei frischen Wiederholungen unter Windows 3.12 und 3.13 prüfen. Die Fehlerprobe mit verzögertem Laborprozess muss reproduzierbar bleiben. Abweichungen im normalen Betrieb weiterhin erkennen.

**Nachweis** · 3.27.0 R6 · Beide Aufnahmen bestanden je drei frische Prozesse unter Windows mit [Python 3.12](https://github.com/Griggelor/ShapeMyGym/actions/runs/53126096397/job/164511955569) und [Python 3.13](https://github.com/Griggelor/ShapeMyGym/actions/runs/53126096397/job/164511955493). Im ersten Job scheiterte anschließend der unabhängige Kurzlauf QS-08. Die lokale Verzögerungsprobe und 87 Schicht- und Partnerprüfungen bestanden.

### QS-14

**Diagnoseeinträge paralleler Anfragen erhalten**

P2 · Befund · Erledigt

**Beleg und Folge** · Im [Windows-Lauf mit Python 3.12](https://github.com/Griggelor/ShapeMyGym/actions/runs/53127978361/job/164517818335) war der Ereignisabruf zu einer Support-ID leer. Im isolierten Vergleich mit fünf parallelen Schreibzugriffen und zusätzlich 130 ms je geöffneter Transaktion blieben vor der Korrektur drei der fünf Einträge verfügbar. Die genaue Verzögerung auf dem Windows-Prüfrechner ist unbekannt.

**Änderung** · Die Diagnosezugriffe im Prozess pro Datei nacheinander ausführen. Die Wartefrist der lokalen Warteschlange beträgt 1,5 Sekunden. Für eine bereits durch einen anderen Prozess belegte Datei bleibt die SQLite-Frist unverändert. Unabhängige Diagnosedateien können gleichzeitig arbeiten. Bei Ablauf weiter eine nicht verfügbare Diagnose melden. Eine Fachbuchung wird wegen eines Diagnosefehlers nicht rückgängig gemacht.

**Abnahme** · Unter beiden Windows- und Linux-Laufzeiten die fünf konkurrierenden Schreibvorgänge sowie zwölf gleichzeitige HTTP-Aufträge in fünf Arbeitsthreads prüfen. Jede Support-ID ist nur dem zugehörigen Vorgang zugeordnet. Eine dauerhaft belegte Datei blockiert andere Dateien nicht. Nach einem Timeout darf kein Warteplatz belegt bleiben.

**Zwischenstand** · Die isolierte Wiederholung erhielt alle fünf Einträge. `tests/test_diagnose355.py` und `tests/test_diagnostics.py` prüfen den Wartefall und die Zuordnung. Wiederholte native Abnahme steht aus.

**Zwischenstand** · R8 · Die [Diagnoseprüfung](Kurzpruefung358.md) unterscheidet zwölf gleichartige Importanfragen anhand ihrer individuellen Fehlerzeile. Die Plattformserie läuft dreimal je Laufzeit und System.

**Zwischenstand** · R8a verlor im ersten zusätzlichen Windows-3.12-Lauf einen Eintrag. Der [Vergleich vor und nach R8b](Kurzpruefung358.md) ergab lokal bei 450 ms je Öffnen vier und danach fünf von fünf Einträgen. Die Wiederholungsprüfung umfasst nun auch den gemeinsamen Rollback und das rechtzeitige Ausscheiden eines wartenden Auftrags.

**Nachweis** · R8b · Unter Windows und Linux mit Python 3.12 und 3.13 je drei unabhängige Serien mit zehn Prüfungen. Alle [120 Ausführungen](Pruefstand360.md) bestanden. Die gemeinsame Transaktion, Fristablauf, getrennte Dateien und die Zuordnung zu den einzelnen Anfragen wurden geprüft. Ein dauerhaft blockierter Datenträger kann die bereits an SQLite übergebene Gruppe aufhalten.
