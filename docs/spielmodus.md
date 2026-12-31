# Eine Schicht bis zum Monatsabschluss

[Version 3.5 mit Training und Bilanz](spielwelt35.md) · Die Anleitung beschreibt die Abläufe im Spielmodus.

Im Spielmodus arbeiten die animierte Karte, die Verwaltung und das lokale Testnetz zusammen. Die Schaltfläche **Verwaltung** öffnet die enthaltene Verwaltung 0.1.1 mit den Erweiterungen für den Spielbetrieb. Die Fenster gehören zum selben Spielstand. Drei Prozesse führen drei getrennte Datenbanken. Der getrennte Zahlungs- und Firmenfitnessprozess besitzt keine Verbindung zur Studio-Datenbank. Starte für jede Versuchsreihe einen freien Spielstand. Die Beispielmitglieder, deren Verträge und offene Belege sind dort bereits vorhanden.

## Der schnellste Nachweis

1. **01_Simulator.cmd** oder unter Linux **sh Simulator.sh** starten. Nord wählen. Im Reiter **Spielmodus** den Schalter **+ 1 Tag** drücken und den Sprung bestätigen. Der Sprung kann auch ohne vorherigen Start ausgeführt werden.
2. Unter **Musterfall SEPA** erscheinen Vertrags- und Belegnummer. Mit den Standardtarifen kostet der Flex-Beitrag 44,90 €. Das Testnetz bestätigt zunächst den Einzug und gibt ihn am Folgetag zurück. Die Verwaltung öffnet die Forderung und erzeugt nach der voreingestellten Frist den Entwurf einer Erinnerung.
3. **Im Protokoll** zeigt die Ereignisse dieses Belegs. Über **Mahnwesen öffnen** in die Verwaltung wechseln. Der Musterfall wird dort als solcher gekennzeichnet und vor den früheren Demo-Belegen angezeigt.
4. Über **Ansehen** den Entwurf kontrollieren. Für den weiteren Mahnlauf den Entwurf ausdrücklich ins **Testpostfach** geben. Sieben Tage vorspulen und die Ansicht über den runden Pfeil aktualisieren. Für die letzte Stufe erneut freigeben und weitere sieben Tage vorspulen. Kein Schreiben verlässt das Testsystem.
5. Als Alternative die offene Rechnung in der Verwaltung begleichen. Über **Beleg öffnen** gelangst du zur Zahlung. Zur Spielwelt zurückkehren. Die Anzeige wechselt auf **Ausgeglichen**. Der nächste Tageslauf protokolliert den Ausgleich. Widerspruch, Teilzahlung und unklare Versuche lassen sich am gleichen Beleg ausprobieren.

## Zuschauen und eingreifen

Auf der Karte startet **Start** unten die erste Schicht um 09:00 Uhr. Solange mindestens ein Besuch eingestellt ist, kommt der erste Gast eine Spielminute später. Danach plant der Server den Tag mit mehr Betrieb am Morgen und am frühen Abend. Die Uhr läuft weiter, wenn das Verwaltungsfenster im Vordergrund steht oder alle Browserfenster geschlossen sind. **Pause** hält die Geschäftsuhr an. Die Pause direkt am Zoom stoppt nur die Animation. Zum Beenden im Startfenster Strg+C drücken.

| Steuerung | Wirkung |
|---|---|
| 1, 5, 15, 60 min/s | Pro Takt etwa eine reale Sekunde. Bei 60 min/s dauert ein gewöhnlicher Spieltag mindestens 24 Sekunden. Verarbeitung und Rechnerlast kommen hinzu. |
| + 1 Stunde | 60 weitere Spielminuten mit allen geplanten Aktionen, anschließend Pause. |
| + 1 Tag, + 7 Tage | Bis zur gleichen Berliner Ortszeit am Zieldatum. Die Tagesläufe dazwischen werden in der richtigen Reihenfolge ausgeführt. Eine fehlende Stunde beim Sommerzeitwechsel wird übersprungen. |
| Standort wechseln | Beide Orte behalten ihre eigene Uhr. Ein aktives zweites Studio läuft weiter. Bei Bedarf beide einzeln pausieren. |
| Neustart oder Rückspiel | Die Uhr steht auf dem gespeicherten Stand. Ausfallzeit wird nicht nachgeholt. Mit **Weiter** fortsetzen. |

Die Spielzeit bestimmt unter anderem Vertragsbeginn, Kurszugang, Beitragsfälligkeit, die Mahnfristen und die Zeit der automatisch erzeugten Scans. Die manuelle Tarifprobe hat eine eigene Uhrzeit. QR-Ablauf, App-Nachweise und Anmeldung verwenden weiterhin die reale Zeit. Die Doppelscansperre und der Türmelder berücksichtigen zusätzlich die vergangene Spielzeit. Ein Zeitraffer kann mehrere Vorgänge zwischen zwei Bildern ausführen. Die Karte animiert eine Auswahl der jüngsten Durchgänge. Das Fachjournal enthält die Entscheidungen.

## Kundenprofile

Über **Spielmodus → Spielregeln → Profil laden** eine Datei aus dem Ordner **Profile** öffnen und die Vorschau prüfen. Erst **Spielregeln speichern** übernimmt die Werte. Eigene Profile lassen sich als JSON exportieren. Die separate Importfunktion unter **Einstellungen** gilt für Leser, Tür, Partnerantworten, Testzahlart und Testkanal. Verträge und Finanzregeln verwaltet die Leitung im Fenster **Verwaltung**.

| Profil | Schwerpunkt |
|---|---|
| 01 Studioalltag | 20 Besuche je Tag, alle acht Tarife, 5 % zufällige Störungen und 15 % Rückgabequote für reguläre Lastschriften |
| 02 Firmenfitness | 35 Ankünfte je Tag, nur Hansefit/Epassi und Wellpass, 15 % Störungen, kein neuer Musterfall |
| 03 Kassentest | Tages-, Wochen- und Zehnerkarten sowie Flex mit 20 % Störungen |
| 04 SEPA Monatslauf | 20 Besuche je Tag, ohne Zufallsstörungen, 100 % Rückgaben für die Belastungsprobe |

**Anzahl und Mischung.** Es sind 0 bis 80 Ankünfte je Spieltag möglich. Der Startwert und die Gewichte bestimmen die Auswahl. Ein Gewicht von null schließt einen Tarif aus. Eine Gewichtung von 15 % garantiert keine exakte Anzahl an einem einzelnen Tag. Änderungen an einer bereits geplanten Besuchsfolge greifen beim nächsten Tageslauf. Bei einer Kopie desselben Ausgangsstands lassen sich Auswahl und Zeitplan reproduzieren. Technische Kennungen, Testadressen, Sitzungen und reale Laufzeiten dürfen dabei abweichen.

**Schicht.** Über [Schicht und Karte](spiel-ui.md) automatische Vorfälle, Häufigkeit und soziale Effekte einstellen. Die vier Profile unter **Spielregeln** verändern diese separaten Schichtregeln nicht. Für reine Finanzproben die automatischen Vorfälle und sozialen Effekte ausschalten. Die Einstellung **Webhook** steuert die simulierte Zahlungsrückmeldung.

**Verhalten.** Der Generator verwendet neue und wiederkehrende Gäste. Er lässt Testverträge und Erstbelege durch die Verwaltung erstellen. Tageskarten werden neu gekauft. Bei Abos werden nach einer bestätigten Erstzahlung Testmandate für Folgebeträge vorbereitet. Firmenfitness läuft über Verknüpfung, Check-in und Einlassprüfung. Eingecheckte Personen können einen Spind belegen und an mehreren Stationen trainieren. Trainingsziel, Wartezeiten, Pausen, persönliche Frist und Störungen bestimmen den tatsächlichen Aufenthalt. Ein früherer manueller Ausgang beendet diesen Weg. Der Generator trifft keine Entscheidung über zweifelhafte Eintritte. Manuell betätigte Notöffnung, Kapazitätsgrenze und defekte Verriegelung wirken auch auf automatische Besuche.

**Fehlerprofil.** Die Störungsquote erzeugt unter anderem Leserfehler, fehlende Türkontakte, abgelehnte Kartenzahlungen oder gestörte Firmenfitness-Antworten. Manuelle Partnerfehler haben Vorrang. Die Quote bestimmt ausgewählte Testsituationen, keine garantierte Ablehnungsrate. Die Kopfzeile zählt auch manuelle Prüfungen. Die Kennzahlen im Spielmodus beziehen sich auf die Automatik. Ein fehlender Türkontakt kann trotz einer Freigabe zu einem Besuch ohne Eintritt führen. Entwürfe werden über alle offenen Belege des Standorts gezählt.

**Rückgabe und Monatsbericht.** Der SEPA-Musterfall hat seine eigene feste Rückgabe. Bei einer Quote von 0 % für alle Einzüge daher auch den Musterfall vor der ersten Aktivierung abschalten. Bereits geplante Rückgaben bleiben erhalten. Am ersten Kalendertag nach einem Monatswechsel übernimmt die Verwaltung je Netz einen synthetischen Monatsbericht. Bei aktivierter Abweichung fehlt je besuchtem Netz eine Einheit. Die Klärung erfolgt in **Firmenfitness**.

## Fehlersuche

Unter **Spielmodus → Ablaufprotokoll** stehen die letzten 80 Einträge live zur Verfügung. **Verlauf laden** hält bis zu 3.000 Vorgänge je Standort zur Suche fest. Der JSON-Export liest den aktuellen Bestand erneut. Vor langen Sprüngen einen Zwischenstand sichern. Bei über 3.000 Einträgen werden die ältesten verdrängt. Der Zähler total im Export dokumentiert die höchste vergebene Nummer.

| Frage | Wo nachsehen |
|---|---|
| Wer hat entschieden? | Im Backendfilter nach Anbieter, Aktion, Status und gekürzter Referenz suchen. Ein Eintrag zeigt die Antwortdauer, eine Wiederholung und bei der Rückgabeplanung die Wartezeit. |
| Gehören Zahlung und Mahnung zusammen? | In der Suche „Beleg #11“ durch die angezeigte Nummer ersetzen. Der Betrag im JSON wird in Cent geführt. Vertrags-, Versuch-, Beleg- und Nachrichten-ID sind unterschiedliche Nummern. |
| Was ist technisch fehlgeschlagen? | Detail öffnen, Support-ID übernehmen. In der Verwaltung unter Einstellungen die technische Diagnose öffnen und nach dieser ID suchen. Die Diagnose hat eigene Grenzen von sieben Tagen und 5.000 Zeilen. |
| Warum ändert sich die Anzeige nicht? | Die gekoppelte Verwaltung aktualisieren. Im Simulator prüfen, ob der Zeitlauf pausiert ist, der Standort stimmt und der lokale Prozess aktiv ist. Nach Prozessfehlern das Startfenster schließen und neu starten. Zuerst offene Zahlungsversuche prüfen. |

Der Ablaufexport enthält synthetische Fachnummern, Centbeträge, Ergebniskennungen, Spielzeit und reale UTC-Zeit. Die getrennte technische Diagnose ist für Supportfälle vorgesehen. Das allgemeine Spielprotokoll und die Sicherungen enthalten darüber hinaus die eingegebenen Testnamen und weitere Stammdaten. Ausschließlich erfundene Daten verwenden. Aktivierte Zusatzkanäle und KI-Verbindungen bei unabhängigen Offline-Proben ausgeschaltet lassen.

## Wiederholbarer Monatslauf

**04_Monatslauf.cmd** oder unter Linux **sh linux-python.sh -B scripts/spielmonat.py** simuliert 35 Tage je Standort mit festem Testdatum 27.12.2026. Ein separater, temporärer Spielstand und das lokale Testnetz werden angelegt und danach geschlossen. Alle sieben Tage prüft das Skript jeden Rechnungssaldo gegen das Buchungsjournal. Es kontrolliert die Rückgaben, beide Partnerberichte, die acht Tarifarten und die Datenbankintegrität. Mit der Option `--json` steht ein maschinenlesbarer Bericht zur Verfügung.

Die Spieluhr begrenzt einen Durchlauf auf 366 Tage. Belege, Personen und abgeschlossene Geschäftsereignisse bleiben in der Datenbank. Große Testbestände erhöhen die Ladezeiten. Für eine neue Reihe einen neuen Spielstand verwenden. Der Monatslauf deaktiviert zufällige Schichtvorfälle und soziale Effekte für die Saldenprobe. Der getrennte Schichttest prüft die Entscheidungen. Aussagen zu tatsächlichen Vergütungen, Freigaben, Zustellwegen, Hardware oder einem Produktivsystem erfordern einen getrennten Nachweis.
