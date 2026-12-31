# Prüfkatalog für das virtuelle Studio

**40 Szenarien je Standort** durchlaufen in Nord und Sued jeweils 180 einzelne Vergleiche. Der Katalog startet über die Bedienoberfläche und die Kommandozeile je Fall ein eigenes Labor mit drei Prozessen. Die Option `--kurz` wählt für die Entwicklung den internen Fachtest ohne Prozessgrenzen. Zehn Szenarien prüfen den Datenaustausch mit der Spielwelt. Weitere fünf prüfen das virtuelle Türmodell. Die übrigen 25 prüfen den Verwaltungsdienst unmittelbar.

## Ein erster Durchlauf

1. **Vom Tresen aufs Laufband** ausführen. Ein neues Mitglied hat zuerst 64,80 € offen. Vor der Zahlung scheitert der Besuch. Nach der Zahlung im Büro erscheint genau ein Scan mit derselben Vorgangsnummer in der Verwaltung. Der Gast wechselt in den Cardiobereich.
2. **Offenalarm in beiden Fenstern** wählen. Der Service simuliert einen Besuch um 17:45 Uhr. Die Spielwelt übernimmt Zeit und Türzustand. Die Klärung muss in beiden Modulen gesperrt bleiben, bis sich die virtuelle Tür schließt. Nach Bestätigung bleiben neun Karteneinheiten.
3. **Öffnungszeiten im Vergleich** einmal für Nord und einmal für Sued starten. Um 23 Uhr fallen die Entscheidungen aufgrund der hinterlegten Testtarife unterschiedlich aus. Beide Durchläufe können erfolgreich sein.
4. Den vollständigen Katalog für beide Standorte prüfen. Für einen fehlerhaften Fall die Kennung und den ersten abweichenden Schritt festhalten. Den Einzelfall mit dem unten beschriebenen Befehl wiederholen.

**Spielstand und Prüflauf sind getrennt.** Jede Prüfung erzeugt einen temporären Ordner mit einem frisch initialisierten Teststudio und eigenen Sitzungen. Nach dem Durchlauf löscht die Anwendung den Ordner. Eigene Gäste, veränderte Preise oder Störungen im laufenden Spiel beeinflussen die Ergebnisse nicht. Zum Ausprobieren einer persönlichen Konfiguration die Spielwelt verwenden. Den Katalog zum reproduzierbaren Vergleich verschiedener Programmstände verwenden.

## Was wird gezählt?

| Gruppe | Szenarien je Standort | Vergleiche je Standort |
|---|---:|---:|
| Kopplung | 10 | 53 |
| Zutritt | 7 | 24 |
| Firmenfitness | 5 | 24 |
| Beiträge | 4 | 18 |
| Empfang | 4 | 15 |
| Türtechnik | 5 | 23 |
| Rechte & KI | 5 | 23 |
| **Summe** | **40** | **180** |

Ein Durchlauf gilt als bestanden, wenn alle vorgesehenen Vergleiche übereinstimmen und der Test ohne Ausnahme endet. Eine korrekte Ablehnung zählt dabei als Erfolg. Bei der ersten Abweichung stoppt das betreffende Szenario. Die anderen Szenarien sind davon unabhängig. Der Bericht weist nur tatsächlich ausgeführte Vergleiche aus.

**80 von 80** bedeutet, dass der definierte Katalog für beide Standorte bestanden ist. Daraus folgt keine vollständige Abdeckung aller Programmzweige, individuellen Tarifkombinationen oder Gerätevarianten. Die Prüfschritte laufen im Anwendungsdienst ohne echten Browser und ohne Netzwerkdienst eines Partners. HTTP, Browserdarstellung, Betriebssystem, reale Zahlungswege und reale Türtechnik brauchen eigene Nachweise. Die Türtechnikfälle prüfen Annahmen des virtuellen Modells. Sie erteilen keine Freigabe für eine Anlage.

## Alle Fälle im Überblick

### Kopplung

| Kennung | Ablauf | Erwartetes Ergebnis |
|---|---|---|
| `new-visit` | Vom Tresen aufs Laufband | Ein Vertrag, 64,80 € Erstbeleg, Eintritt erst nach Zahlung und ein Scan in der Verwaltung. |
| `card-retry` | Doppelklick am Leser | Eine Spielaktion mit gleicher Referenz verbraucht auch nach Neustart nur eine Einheit. |
| `portal-scan` | Portalcode am Zweitleser | Der Kapri-Testleser akzeptiert den Verwaltungs-QR genau einmal. |
| `checkout` | Abbruch beim Bezahlen | Unklarer Zahlungsausgang blockiert weitere Zahlungen. Bestätigung im Büro hebt die Sperre auf. |
| `studio-contact` | Türkontakt fehlt | Freigabe ohne Bewegungsnachweis bleibt offen. Klärung im Büro gibt die Karteneinheit zurück. |
| `booking` | Kurs an zwei Schaltern | Eine Buchung aus dem Spiel erscheint im Kursplan. Die Abmeldung im Büro gibt den Platz frei. |
| `inside` | Volles Studio und letzter Spind | Kapazität gilt auch am Verwaltungsleser. Der Ausgang gibt Platz und Spind frei. |
| `providers` | Getrennte Partnerprofile | Epassi meldet einen Fehler. Wellpass funktioniert weiter, ohne eine private Forderung auszulösen. |
| `channel` | Testkanal wechseln | Der benannte Kanal funktioniert nur am aktivierten Standort. Alte Konfigurationsstände werden zurückgewiesen. |
| `alarm-sync` | Offenalarm in beiden Fenstern | Ein Offenalarm im Verwaltungsfenster erreicht das Spiel. Erst nach Türschluss kann der Service ihn quittieren. |

### Zutritt

| Kennung | Ablauf | Erwartetes Ergebnis |
|---|---|---|
| `u18` | Jugendtarif an der Zeitgrenze | 05:59 und 22:00 gesperrt, 06:00 zugelassen. Die Prüfung verwendet die Tarifzeit. |
| `offhours` | Öffnungszeiten im Vergleich | Um 23:00 Uhr öffnet ein bezahltes Jahresabo in Nord. In Sued bleibt die Tür zu. |
| `paused` | Ruhezeit nach QR-Ausgabe | Bestätigt der Service eine Pause, sperrt sie auch einen zuvor ausgestellten QR-Code. |
| `cross-site` | Richtiger Code am falschen Standort | Der fremde Leser lehnt ab. Der eigene Leser kann den Code weiterhin einmal einlösen. |
| `parallel` | Zwei Leser zur selben Zeit | Zwei parallele Einlösungen desselben Tagespasses erzeugen nur eine Öffnung. |
| `offline` | Leser verliert die Verbindung | Nichts wird nachgeholt. Nach Neustart ist nur ein neu ausgestellter Code gültig. |
| `open-alarm` | Tür bleibt offen | Die Freigabe bleibt als Alarm sichtbar. Eine Rückbuchung ist gesperrt, Türschluss zählt als Besuch. |

### Firmenfitness

| Kennung | Ablauf | Erwartetes Ergebnis |
|---|---|---|
| `epassi` | Erster Epassi-Besuch | Ein Link allein reicht nicht aus. Ein App-Check-in ermöglicht genau eine Freigabe. |
| `mixed` | Wellpass neben privater Karte | Eine Partnerablehnung verbraucht kein privates Guthaben. Ein separater Kartenscan bleibt möglich. |
| `timeout` | Verspätete Wellpass-Antwort | Eine ungeklärte Antwort sperrt weitere Versuche auch nach Neustart. Klärung und neuer App-Nachweis sind nötig. |
| `proof` | Falscher Besuchsnachweis | Falsches Konto oder Studio wird abgelehnt. Ein falsches Netz bleibt zur Prüfung offen. |
| `report` | Differenz bei der Auszahlung | Auch bei passenden Besuchszahlen fällt ein fehlender Cent auf. Kein doppelter Import oder privater Beleg. |

### Beiträge

| Kennung | Ablauf | Erwartetes Ergebnis |
|---|---|---|
| `split` | Zwei Zahlarten für eine Karte | 400 Cent per PayPal und 590 Cent per Karte gleichen den Beleg aus. Der erneute Zahlungsaufruf zählt einmal. |
| `return` | Rücklastschrift vor dem Scan | Eine doppelte Rückgabe belastet nur einmal. Der zuvor erzeugte QR-Code verliert seine Freigabe. |
| `cancel` | Widerruf während des Checkouts | Eine verspätete Zahlung führt zur Erstattungsprüfung. Ein doppelter Erstattungsaufruf gleicht nur einmal aus. |
| `reminder` | Widerspruch gegen eine Mahnung | Der Widerspruch blockiert den Entwurf. Nach dem Ausgleich ist keine alte Mahnung freigabefähig. |

### Empfang

| Kennung | Ablauf | Erwartetes Ergebnis |
|---|---|---|
| `rate` | Gutschein und Tarifwechsel | Ein Gutschein senkt den Wochenpreis auf 9,95 €. Nach Archivierung bleibt die gekaufte Woche gültig. |
| `trial` | Vom Probetraining zur Mitgliedschaft | Die Übernahme erfolgt einmal. Ein Jahresvertrag legt 64,80 € für den Start und 34,90 € je Folgerate fest. |
| `waitlist` | Warteliste mit drei Personen | Eine Abmeldung rückt die nächste Person vor. Eine erneute Anmeldung landet am Ende der Warteliste. |
| `import` | Familie mit gemeinsamer E-Mail | Zwei Personen mit gleicher E-Mail bleiben getrennt. Nur das echte Duplikat entfällt. |

### Türtechnik

| Kennung | Ablauf | Erwartetes Ergebnis |
|---|---|---|
| `emergency` | Nottaste bei Netzausfall | Im Magnetmodell bleibt die Entriegelung nach Netzwiederkehr gespeichert, bis vor Ort zurückgestellt wird. |
| `fire` | Brandmeldung und Ausgang | Bei Brandmeldung bleibt der Ausgang nutzbar. Neue Eintritte werden bis zur Rückstellung ausgesetzt. |
| `notification` | Offenalarm ohne WLAN | Nach Überschreiten der Meldezeit ist der lokale Alarm sichtbar. WLAN-Rückkehr erzeugt eine Testmeldung. |
| `sensor` | Defekter Meldekontakt | Nach Ausfall von B2 meldet die Überwachung einen Fehler. Das Magnetmodell bleibt unabhängig verriegelt. |
| `variants` | Bestand und Magnet im Vergleich | Die Bestandsvariante verwendet den mechanischen Ausgang. Im Magnetmodell sperrt ein Relaisfehler den Leser. |

### Rechte & KI

| Kennung | Ablauf | Erwartetes Ergebnis |
|---|---|---|
| `service` | Standortgrenzen im Service | Der Service sieht keine Finanzübersicht. Fremde Konten, Berichte und Journalexport bleiben gesperrt. |
| `member` | Trainingsplan im Mitgliederportal | Das Mitglied sieht nur den eigenen Plan. Interne Notizen und ein fremder QR bleiben geschützt. |
| `ai-read` | Ablehnung im Assistenten erklären | Die Leseabfrage zitiert denselben Zutrittsvorgang. Sie löst keine weitere Partnerabfrage aus. |
| `ai-stale` | Zahlung vor KI-Freigabe | Nach einer Teilzahlung ist der alte Vorschlag gesperrt. Die aktualisierte Abfrage zeigt 24,90 €. |
| `ai-task` | Von der Gutschrift zur Aufgabe | 97 erwartete und 96 bestätigte Einheiten erzeugen nach Freigabe eine Aufgabe. Der Service schließt sie ab. |

## Ohne Browser starten

Im Projektordner eine Eingabeaufforderung öffnen. Unter Windows verwendet der folgende Befehl die mitgelieferte Laufzeit und führt beide Standorte aus.

```bat
runtime\python.exe -X utf8 -B -m app.sim_cases
```

Der zweite Befehl zeigt einen einzigen Fall aus Sued mit allen Soll- und Istwerten an.

```bat
runtime\python.exe -X utf8 -B -m app.sim_cases --site Sued --case alarm-sync --json
```

Unter Linux mit Python und SQLite gilt derselbe Aufruf mit `python3`. Der folgende Befehl schreibt einen vollständigen Bericht in eine neue Datei. Bei Wiederholung einen freien Dateinamen wählen.

```sh
python3 -X utf8 -B -m app.sim_cases --json > prueflauf.json
```

Die Rückgabewerte sind 0 bei vollständig bestandenem Lauf, 1 bei einem oder mehreren fehlgeschlagenen Szenarien und 2 bei ungültigen Kommandozeilenargumenten. Die JSON-Ausgabe enthält die Felder `total`, `passed`, `checks` und `results`. Jeder Eintrag enthält Standort, Kennung, Kurzbeschreibung, Prüfschritte, Gesamtergebnis und lokale Dauer in Millisekunden. Die Dauer schließt den Aufbau und das Aufräumen des Prüfstudios ein.

## Hinweise für die Weiterentwicklung

- `app/sim_cases.py` führt pro Szenario die Aufrufe über `Gateway.request` oder im Kurztest über `Service.request` aus. Die Katalogfunktionen akzeptieren nur eine registrierte Kennung und einen vorhandenen Standort. Die Spieloberfläche verwendet `sim.catalog` und `sim.case` mit der Demo-Leitungsrolle.
- Die Fälle verwenden die vorgegebenen Testverträge 1 bis 7 in Nord und 11 bis 17 in Sued. Beim Anlegen eigener Verträge innerhalb der Prüfung werden die tatsächlich zurückgelieferten Kennungen verwendet. Tarifzeiten werden als Testwert an den Leser übergeben. Kalenderdaten richten sich nach dem Berliner Datum der Anwendung.
- `card-retry` und `offline` öffnen dieselbe temporäre Datenbank mit einem neuen Anwendungsdienst und neuen Sitzungen. Das prüft den gespeicherten Zustand nach Neustart des Dienstes. Ein harter Rechnerausfall während einer externen Wirkung ist damit nicht abgedeckt.
- `channel` prüft die Standort- und Kanalbindung nach der HTTP-Verarbeitung. Die gesonderten Servertests prüfen den HTTP-Zugang. `parallel` verwendet zwei konkurrierende Aufrufer. Der Verbund serialisiert die Anfragen am Spielstand.
- `tests/test_sim_cases.py` prüft beide Standortläufe, fehlgeschlagene Vergleiche, unerwartete Ausnahmen, Eingabeprüfung, Rollen und Isolation. Die Szenarien sind in den beiden Standorttests enthalten. Für die Zählung der automatisierten Tests die 80 Durchläufe nicht noch einmal addieren.
- Für einen neuen Ablauf eine Funktion mit `@_case` registrieren. Geschäftsvorgänge über `p.call` oder `p.sim` auslösen. Mit `p.check` und `p.reject` fachliche Ergebnisse prüfen. Nur die benötigten einzelnen Statuswerte, Zahlen und kurzen Beschreibungen in den Bericht übernehmen. Keine Rohcodes, Sitzungen oder vollständigen Antwortobjekte ausgeben. Beide Standorttests und die Katalogübersicht aktualisieren.
