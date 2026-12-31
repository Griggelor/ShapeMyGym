# Die erste Schicht

Der Simulator verbindet eine animierte Studiokarte mit der mitgelieferten ShapeMyGym-Verwaltung. **01_Simulator.cmd** öffnet die Spielwelt auf einem Windows-11-x64-Rechner. Für Linux im entpackten Ordner **sh Simulator.sh** verwenden. Zum gemeinsamen Test das Verwaltungsfenster aus der laufenden Spielwelt öffnen. Der separate Verwaltungsstarter arbeitet mit einem eigenen Bestand.

## Die Karte bedienen

Wähle unter **Besuch** das Porträt. Es öffnet sich die Vertragsliste mit Suche. Bei Personen mit mehreren Verträgen bestimmt die ausgewählte Zeile den Test. **Besuch starten** bereitet ein Einmalticket vor und liest es am virtuellen Eingang. Die Animation veranschaulicht das bereits ermittelte Ergebnis. Die Zahl im Studio beschreibt eingecheckte Testpersonen. Die trainierenden Figuren im Hintergrund und die Passanten gehören zur Kulisse.

| Ziel auf der Karte | Was du ausprobieren kannst |
|---|---|
| Eingang, QR-Leser | Eine Vertragskarte auswählen. Für einen von der Verwaltung erstellten QR **QR einlesen** wählen und den Testinhalt innerhalb von 60 Sekunden einfügen. |
| Studiotür, Nottaster | Türmodelle vergleichen, Zustände verändern und Rückmeldungen prüfen. Die Nottaste erfordert einen zweiten Klick im Dialog. |
| Empfang | Über **Vertrag** ein Testmitglied erzeugen. Das System übernimmt die neueste aktivierte Tarifversion und erfindet die Testadresse. |
| Cardio, Kraft, Kursraum | Eine eingecheckte Person auswählen, anschließend im Reiter Studio den Zielraum drücken. Ein Besuch im Kursraum und die Buchung eines Kursplatzes sind getrennte Vorgänge. |
| Umkleide | Einen Spind nehmen, zurückgeben oder bei vollständig belegten Spinden die Meldung prüfen. |
| EXIT | Eine Person auswählen und auschecken. Ihre Spindnummer wird frei. **EXIT testen** im Reiter Tür simuliert einen Ausgang ohne Mitgliederbuchung. |

Die Pfeiltasten wechseln nach dem Fokussieren der Karte den Zielbereich. Enter öffnet die entsprechende Bedienung. Plus und Minus vergrößern oder verkleinern die Ansicht. Zum Verschieben bei Vergrößerung die Karte ziehen. Die Taste 0 setzt den Ausschnitt zurück. Mit dem Rahmensymbol lässt sich die Karte allein anzeigen. Escape bringt die Werkzeuge zurück.

**Neun Schichtziele** leiten durch die wichtigsten Aufgaben. Über **Alle Ziele** siehst du die offenen Schritte. Die Ziele sind eine Spielhilfe. Die fachlichen Soll-Ist-Vergleiche befinden sich im Prüfstand.

## In fünf Minuten beide Module prüfen

1. Starte im ersten Spielstand in Nord. Wähle **Mara Neumann · 12 Monate** und starte einen Besuch. Die Tür öffnet im Modell. Im Live-Protokoll erscheint die Vorgangsnummer.
2. Öffne rechts oben **Verwaltung** und dort **Zutritt**. Suche dieselbe Nummer. Beide Browserfenster verwenden getrennte Sitzungen. Die Verwaltung verarbeitet den Scan in ihrer eigenen Datenbank. Nach Änderungen in der Spielwelt die Verwaltungsansicht bei Bedarf neu laden. Die Spielwelt aktualisiert sich bei Rückkehr und regelmäßig im sichtbaren Tab.
3. Wähle unter **Studio** die eingecheckte Mara, gib ihr einen Spind, schicke sie zum Krafttraining und buche einen Kurs. Kontrolliere die Buchung in der Verwaltung. Beim Auschecken wird der Spind frei. Eine zukünftige Kursbuchung bleibt bestehen.
4. Wähle **Jan Petersen** und probiere den Zutritt vor Zahlung. Die fehlende Erstzahlung verhindert schon die QR-Ausgabe. Ein abgelehnter Ausgabeversuch erscheint im Spielprotokoll und im Verwaltungsverlauf. Ein realer Scanvorgang entsteht erst beim Einlesen.
5. Bezahle in der Verwaltung unter **Finanzen** den offenen Flex-Erstbeleg mit 44,90 € Testgeld oder verwende die Abkürzung **Zur Zahlung** im Spiel. Kehre zur Karte zurück und starte einen neuen Besuch. Bei einer Testantwort „unklar“ erst das Ergebnis nachtragen.
6. Wechsle oben links zu Sued. Dort findest du andere Personen und separate Einstellungen. Die Prüfungen kannst du pro Standort wiederholen.

## Störungen reproduzieren

| Fragestellung | Versuch | Beobachtung |
|---|---|---|
| Doppelte Einlösung | Lina Kühn auswählen, unter **Sonderfälle** einen Doppelscan starten | Einmaliger Zugang, zweite Lesung abgelehnt, neun Einheiten übrig. |
| Keine Türbewegung | In einem frischen Bestand die Zehnerkarte und **Türkontakt fehlt** wählen. Dann **Jetzt prüfen** und **Kein Besuch** wählen. | Die Freigabe und der Eintritt haben unterschiedliche Zähler. Die Klärung gibt die reservierte Einheit zurück. |
| Jugendtarif | Auf die Uhr klicken, 05:59 einstellen und Emil prüfen. Auf 06:00 wechseln und erneut testen. | Der erste Versuch scheitert am Zeitfenster, der zweite ist im Testtarif zulässig. |
| Firmenfitness | Epassi oder Wellpass wählen. Unter Einstellungen eine späte Antwort für genau ein Netz wählen. Globale Bedingung auf Normalbetrieb stellen. | Die verspätete Antwort führt zu einem Prüffall. Die Klärung erfordert eine Entscheidung. Das andere Netz bleibt unabhängig. |
| Kurssperre | In der Verwaltung einen künftigen Kurs mit nur einem Platz anlegen. Über die Spielwelt zwei Personen buchen. Die erste abmelden. | Die zweite Person rückt von der Warteliste auf den freigewordenen Platz. |
| Offline-Meldung | In Tür das WLAN abschalten, die Tür aufhalten und die Meldezeit um 90 Sekunden vorstellen. Anschließend WLAN an und Tür schließen. | Bei aktivierter Meldung erscheint nach Rückkehr des Meldewegs genau ein lokaler Testeintrag. Der Türschluss setzt den Zyklus zurück. |

## Türmodell Nord

Die Planung 4.0 vom 26.12.2026 ist die fachliche Vorlage für die virtuellen Zustände. 827HA ist als erste Magnetvariante gewählt. Für 828 wird dieselbe Logik benutzt. Die Variante **Bestand** arbeitet ohne Zusatzmagnet. Ein Fallwechsel ist bei aktiver Notentriegelung oder blockierter Tür gesperrt.

- Ein bestätigter Besuch protokolliert im Magnetmodell die gemeinsame Freigabe Y1 und Y2. EXIT betrifft nur den Ausgang. Bei einer Nottaste werden Freigabe und Alarm gespeichert. Stromrückkehr genügt im Modell nicht zum Wiederverriegeln.
- Bei aktiver Nottaste zuerst **Entriegeln** wählen. Eine Brandmeldung unter **Weitere Störungen** separat beenden. Die Rückstellung benötigt geschlossene Tür, behobene Ursache und wieder verfügbare Modellversorgung.
- **Weitere Störungen** trennt K1, Netzteil N1, Haftkontakt und Meldekontakt B2. Die Überwachung wertet die Offenzeit bei einer Aktion oder Statusabfrage aus. Das Vorstellen der Meldezeit erlaubt einen schnellen Test. Eine tatsächlich geschlossene Tür kann durch die Leitungsstörung an B2 weiterhin als offen gemeldet werden.
- Ein aktiver Schutz- oder Kapazitätsstopp verhindert die simulierte Einlassaktion bereits vor einem Scan. EXIT bleibt verfügbar. Ein zuvor positiv geprüfter Scan mit Offenalarm kann erst nach Türschluss abgeschlossen werden.

Die Anzeigen sind logische Modellzustände. Die Software berechnet keine Kraft, Vorlast, Spannung, Toleranzen, Verdrahtung oder zeitliche Relaisüberdeckung. Sie gibt keine Montage-, Sicherheits- oder Betriebsfreigabe. Die Meldung bleibt im lokalen Journal.

## Zeit, Besucher und Belegung

Die Spieluhr unter der Karte steuert den serverseitigen Ablauf. Bei aktiviertem Spielmodus verwenden automatische Besuche und die gekoppelte Verwaltung dieselbe Berliner Geschäftszeit. Die manuelle Tarifzeit oben bei **Am Eingang** bleibt für gezielte Tests einstellbar. Der Zeitraffer betrifft den gesamten Standort. Der frühere Besucherstrom im Browser entfällt.

Die Automatik erzeugt eigene Kunden, wiederkehrende Besuche, Zahlungen und Folgeereignisse. Im getrennten Reiter **Spielmodus** stehen die Spielregeln, der Kundenmix, der Musterfall SEPA, das Partner-Backend und der Ablaufexport bereit. Die [Anleitung zum Spielmodus](spielmodus.md) erklärt Pause, Zeitsprünge, Monatslauf und Wiederanlauf.

Die eingecheckten Personen zählen jeweils einmal. **Im Studio** umfasst auch Gäste ohne Scan. Die Raumzähler zeigen reguläre Check-ins. Mit **Schicht → Rundgang** entdeckt das Team weitere Personen. Die [Anleitung zur Karte](spiel-ui.md) erklärt Symbole, Fristen und Bewertungen. Eine weitere manuelle Einlösung nach Ende der kurzen Sperrfrist kann nach der normalen Verwaltungsregel ein weiteres Kartenrecht verbrauchen. Dafür einen ausdrücklich gewünschten Wiedereintritt testen. Die Anzahl der Freigaben kann durch wiederholte Eintritte oder fehlende Kontaktmeldungen von der Belegung abweichen. Eine nachträgliche Klärung dient der Abrechnung. Sie setzt einen Gast nicht rückwirkend in die aktuelle Belegung.

## Eigene Einstellungen und Berichte

Im Reiter **Einstellungen** lassen sich Studio, Spinde, Zeit, Einlass, Testzahlart, Netzwerke, Störantworten, Gerätevariante, Meldung, Aktualisierungsintervall und zusätzlicher Testkanal ändern. **Speichern** übernimmt die Auswahl für den Standort. **Exportieren** speichert dessen letzten bestätigten Stand. Beim Import bleibt der optionale Kanal zunächst aus. Die Schaltfläche **Standardwerte** lädt nur die Vorgaben ins Formular. Erst Speichern verändert den Server.

Das Spielprotokoll enthält die letzten 150 Ereignisse pro Standort. Der JSON-Export umfasst auch die Testnamen, die ausgewählten Ausgänge und das letzte Spielziel-Ergebnis. Für die vollständigen Belege und Buchungen dient die Verwaltung. Im **Prüfstand** verwaltet der Browser die zuletzt erzeugten Ergebnisse des gewählten Standorts. Vor Standortwechsel oder Neuladen über **Bericht** speichern. Erwartete Ablehnungen zählen als bestandene Prüfungen.

## Spielstände sichern

Unter Windows öffnet **Spielstand_waehlen.cmd** neun getrennte Bestände. Der Schnellstart lädt immer Nummer 1. Alternativ funktionieren `01_Simulator.cmd --slot 2` oder `sh Simulator.sh --slot 2`. Das Programm speichert automatisch im lokalen Ordner `daten`. Ein vorhandenes Studio oder eine andere Paketkopie wird nicht eingelesen. Für einen unveränderten Versuch einen freien Spielstand auswählen.

In der Verwaltung unter Einstellungen die gemeinsame Sicherung erstellen. Nach dem Beenden das Programm **05_Spielstand_wiederherstellen.cmd** verwenden. Die [Sicherungsanleitung](sicherung.md) beschreibt Rückspiel und Übernahme aus 2.0.
