# ShapeMyGym 3.16 · Den Eingang am Standort testen

Der Standortdienst läuft für Nord und Sued jeweils in einem eigenen Prozess. Beide erreichen denselben lokalen Manager. Jeder Leser erhält eigene Zugangsdaten und verarbeitet nur Scans seines Standorts. **Der Türkontakt ist simuliert.** Es gibt keinen Geräteanschluss, keine Fernöffnung und keine Freigabe für echte Türen. Ausschließlich erfundene Konten, Verträge und lokale Testzahlungen verwenden.

## Start

**Schnellstart unter Windows** · Das Paket vollständig entpacken und **38_Testverbund.cmd** ausführen. Nach dem Start **40a_Leser_Nord.cmd** und **40b_Leser_Sued.cmd** öffnen. Der Testverbund startet beide Leserprozesse selbst und verwendet den eigenen Datenordner `daten/Betrieb316`. Die folgenden Einzelstarts dafür auslassen.

### Einzelstart für eine Ausfallprobe

Im ShapeMyGym-Ordner erst den Manager und danach je einen Leser in getrennten Fenstern starten. Alle Prozesse laufen auf demselben Rechner. Im Beispiel wird der Standardordner `daten/Server315` verwendet. Bei einem eigenen Testordner allen Befehlen dasselbe `--root` mit absolutem Pfad mitgeben. Für einen bestehenden Server die bisherigen Optionen für Schlüssel und Sicherungsziel beibehalten.

**Linux x64** · Die drei Befehle in getrennten Terminals ausführen.

~~~sh
sh Server.sh --edge --auto-backup --watch --open
sh linux-python.sh -B standort316.py --site Nord --open
sh linux-python.sh -B standort316.py --site Sued --open
~~~

**Windows 11 x64** · Die drei Befehle in getrennten Eingabeaufforderungen ausführen. Die native Abnahme steht noch aus.

~~~bat
runtime\python.exe -B server315.py --edge --auto-backup --watch --open
runtime\python.exe -B standort316.py --site Nord --open
runtime\python.exe -B standort316.py --site Sued --open
~~~

- Im Manager das Leitungskonto einrichten. Die [Sicherung](sicherung315.md) muss für `--auto-backup` verfügbar sein. Für den optionalen lokalen Alarmempfänger beim Einzelstart zusätzlich `--alarm` am Server angeben und `alarm316.py` mit demselben Serverordner starten.
- Im Leserfenster Standort und **Verbunden** prüfen. Nach dem Schließen des Browsers läuft der Dienst weiter. Den jeweiligen Leserbefehl mit `--open-only` anstelle von `--open` ausführen, um das Fenster wieder zu öffnen. Ein zweiter Leserprozess für denselben Standort wird abgewiesen.
- Zum Beenden im jeweiligen Terminal **Strg+C** drücken. Ein gestoppter, zuvor verbundener Leser löst bei laufendem Manager eine Ausfallmeldung aus. Für eine gemeinsame geplante Pause zuerst den Manager beenden. Nach dem Neustart verbinden sich die laufenden Leser selbstständig wieder.

## Einlass in Nord

1. Im Manager **Studio Nord** wählen. Ein erwachsenes Testmitglied mit 10er-Karte anlegen. Die Erstzahlung über den lokalen Testpartner abschließen und den Zahlungseingang prüfen. Der Standardtarif in Nord hat für diese Karte ein ganztägiges Zeitfenster.
2. Unter **Zutritt** den passenden Vertrag auswählen. **QR-Code anzeigen** und **Kopieren** verwenden. **Jetzt testen** würde denselben Code bereits intern einlösen.
3. Im Leserfenster Nord den QR-Inhalt einfügen. Möglich ist auch ein Testscanner mit Tastatureingabe. **Öffnet und schließt** auswählen und **Einlass testen** drücken. Das Eingabefeld wird geleert. Bei Erfolg erscheinen **Einlass bestätigt**, die Zutrittsnummer und ein zusätzlicher Testimpuls.
4. Im Manager unter Zutritt das Ergebnis und das verbleibende Guthaben prüfen. Derselbe QR-Code darf beim erneuten Einfügen keine zweite Freigabe oder Abbuchung erzeugen. Einen neu erzeugten Nord-Code in Sued testen. Dort muss dieser abgewiesen werden.
5. Für Sued ein eigenes Testmitglied und einen eigenen Vertrag anlegen. Die Standardkarte erlaubt Einlass von **06:00 bis vor 22:00 Uhr Berliner Zeit**. Ab 22 Uhr ist eine Ablehnung zu erwarten. Der Leser hat keine Möglichkeit, Zeit, Rolle oder Standort der Prüfung vorzugeben.

Die QR-Codes sind höchstens 60 Sekunden gültig. Der Manager prüft beim Scan erneut unter anderem Standort, Vertragslaufzeit, Pausen, Zeitfenster, Erstzahlung, Guthaben und offene Vorgänge. Bei einer privaten 10er-Karte wird bei Genehmigung ein Besuch verbraucht. Die Testbuchung bleibt bei unklarem Türkontakt bis zur menschlichen Prüfung offen. Ein neues Ticket desselben Mitglieds kann innerhalb von zehn Sekunden als Doppelscan abgewiesen werden.

## Störungen nachvollziehen

| Auswahl im Leser | Erwartetes Ergebnis |
| --- | --- |
| Öffnet und schließt | Bei Genehmigung ein simulierter Impuls von 750 Millisekunden. Der Leser quittiert den Kontakt. |
| Tür bleibt geschlossen | Kein Impuls. Offene Türprüfung sowie Kontaktmeldung im Ferndienst. |
| Kontakt fehlt | Der Durchgang bleibt ungeklärt. Vor dem nächsten Scan am Standort muss das Team den Zutritt prüfen. |
| Tür bleibt zu lange offen | Der Offenalarm wird simuliert. Der Impuls bleibt zeitlich begrenzt. Den Türschluss nach Prüfung im Manager bestätigen. |
| Antwort geht verloren | Die Lesersoftware verwirft die Genehmigung. Kein Impuls und kein automatisches Wiederholen. Der Manager meldet die fehlende Rückmeldung nach Ablauf der Kontaktfrist. |

Im Manager den offenen **Zutritt** als Leitung oder Service prüfen. **Besuch bestätigt** erhält den Verbrauch. **Kein Besuch** schreibt einen abgezogenen Kartenbesuch wieder gut. Beim Offenalarm ist nur **Türschluss bestätigt** vorgesehen.

Den zugehörigen Fall im [Ferndienst](ferndienst315.md) übernehmen. **Der Abschluss ist erst möglich, wenn die technische Ursache behoben ist.** Bei Leserausfall muss der Leser wieder verbunden sein. Bei einer offenen Türprüfung muss das Team den Vorgang unter Zutritt manuell klären. Anschließend den nächsten Hintergrundlauf abwarten, im normalen Betrieb bis zu fünf Sekunden. Den Ferndienst aktualisieren und den Fall schließen. Bei aktiviertem lokalen Alarmweg werden neue Fälle auch für den Testempfänger vorgemerkt.

Für eine Ausfallprobe nur das Terminal des nördlichen Lesers beenden. Die Verbindung wird alle drei Sekunden geprüft. Ab zwölf Sekunden ohne Signal erzeugt der nächste Serverprüflauf eine Lesermeldung. Der Dienst prüft etwa alle fünf Sekunden. Pro durchgehendem Ausfall wird eine Meldung angelegt. Bei 64 offenen Fällen speichert der Server die erkannte Unterbrechung je Standort auch ohne freien Platz und zeigt sie in der Betriebsansicht und im Ferndienst an. Ein Neustart ohne neues Lesersignal beendet den Ausfall nicht. Meldet sich der Leser vor einem freien Platz zurück, erscheint die Störung mit Beginn und Ende zur Nachsicht. Die Nachsicht löst keine externe Meldung aus. Noch aktive Störungen haben Vorrang. Die Zeitspanne beginnt bei der Feststellung durch den Dienst. Die Überwachung eines Standorts beginnt mit seiner ersten erfolgreichen Verbindung. Sued kann unabhängig weiterarbeiten.

## Grenzen und Wiederanlauf

- Ein Scanner erhält für einen Versuch höchstens zwei Sekunden ab Absendung. Das Ablaufdatum des QR-Codes kann die Frist weiter verkürzen. Alte Antworten, verlorene Rückmeldungen und Offline-Scans lösen später keine Öffnung aus. Es gibt keine lokale Liste von Mitgliedern, Zugangscodes oder nachzuholenden Freigaben.
- Nach einer Genehmigung lässt der Manager den Vorgang bis zur passenden Kontaktmeldung offen. Die Kontaktfrist beträgt sechs Sekunden. Bei fehlender Bestätigung meldet der nächste Prüflauf den Fehler. Ein offener Vorgang sperrt weitere Versuche dieses Standortdienstes. Bei verlorener Antwort daher vor einer Wiederholung den Manager prüfen. Nach einem Neustart offene Fälle ebenfalls prüfen.
- Der lokale Kanal `/edge/v1` ist nur mit `--edge` aktiv. Der Manager erzeugt für jeden Lauf zwei unabhängige Schlüssel. Anfragen und Antworten sind mit HMAC-SHA-256 authentifiziert und an den Standort, den Vorgang und die jeweilige Nachrichtenrichtung gebunden. Vor dem Senden eines QR-Codes prüft der Leser die Gegenstelle auf derselben Verbindung. Der Manager akzeptiert ausschließlich diese Verbindungsprüfung, Lebenszeichen, Scans und zugehörige Kontaktmeldungen. Der Browser erhält keinen Standortschlüssel. Die QR-Werte gehören in keine Protokolle oder Bildschirmfotos.
- Der lokale HTTP-Kanal ist unverschlüsselt und auf `127.0.0.1` begrenzt. Die Prozesse teilen sich ein vertrauenswürdiges Betriebssystemkonto. Den privaten Serverordner unter Linux mit Rechten `0700` und unter Windows mit entsprechend eingeschränkten Zugriffsrechten schützen. Die Dateien `edge-Nord.json`, `edge-Sued.json` und die beiden `-ui.json`-Dateien enthalten Zugänge. Sie werden bei regulärem Stopp entfernt und sind von der Datenbanksicherung ausgeschlossen. Keine Portweiterleitung und keine Übergabe dieser Dateien an andere Rechner.
- Das Signal bestätigt die Erreichbarkeit des lokalen Leserprozesses. Türstellung, freie Fluchtwege oder einen tatsächlich erfolgten Durchgang kann dieser Test nicht feststellen. Die Tests ersetzen keine Abnahme an einem realen Standort.

## Lokale Nachweise

`sh linux-python.sh -B -m unittest -v tests.test_edge316` verwendet Wegwerfdatenbanken, den lokalen Zahlungsadapter und neu ausgestellte Manager-QR-Codes. Alle neun Tests bestanden sowohl mit Paket-Python als auch mit dem regulären Linux-Python. Sie prüfen unter anderem die Filialtrennung, die Grenze um 22 Uhr, Doppelscans, verlorene Antworten, offene Türkontakte, Rückbuchung, die gesperrte Erledigung eines aktiven Fehlers und Ausfallmeldungen. Ein fremder lokaler Dienst am bisherigen Port erhielt weder den QR-Code noch den Schlüssel.

Die Linux-Probe mit zwei eigenständigen Leserprozessen zeigte beide Standorte 2,62 Sekunden nach Ende des Managers offline. 5,96 Sekunden nach dem Start der neuen Managerinstanz waren beide mit neuen Zugangsdaten verbunden. Die Werte stammen aus einem einzelnen lokalen Versuch. Die Leserseite wurde in Qt WebEngine bei 320, 390 und 1.440 Pixeln Breite geprüft. In Nord wurden die Bestätigung und der fehlende Kontakt durchgespielt, in Sued die getrennte Verbindung geprüft.
