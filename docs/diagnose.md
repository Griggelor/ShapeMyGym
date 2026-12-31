# Technische Diagnose und Fehlermeldungen

## Einen konkreten Fehler untersuchen

1. Im betroffenen Dialog den Korrekturhinweis lesen. Die Eingaben bleiben bei Validierungsfehlern im Formular. Bei einem unklaren Zahlungs- oder Zutrittsstatus zuerst den gespeicherten Stand abgleichen.
2. Die Support-ID im Format `SMG-0123456789AB` markieren und kopieren. Pro Anfrage erzeugt die Anwendung eine neue Zufallskennung. Eine Support-ID erteilt keine Berechtigung.
3. Als **Studioleitung** in demselben Bestand **Einstellungen → Technische Diagnose → Diagnose öffnen** wählen. Die Suche zeigt Ereignisse beider Studios. Ohne ID erscheinen zunächst die neuesten Probleme. Über „Ablauf anzeigen“ oder die Suche nach der ID werden die zusammengehörigen Schritte in zeitlicher Reihenfolge sichtbar.
4. Zum Weitergeben möglichst genau diesen Vorgang auswählen und **JSON speichern** wählen. Die Anwendung lädt eine Datei in den lokalen Downloadordner. Es gibt keinen automatischen Versand. Bei Bedarf separat Betriebssystem, Browser, betroffene Funktion und Schritte mit erfundenen Daten beschreiben.
5. Die Korrektur mit denselben künstlichen Eingaben in einem Testbestand prüfen. Bei einem Erfolg ohne Warnung die Option „Nur Hinweise und Fehler“ ausschalten.

**Probe in zwei Minuten.** Unter Einstellungen die Importvorlage für Mitglieder öffnen. In der zweiten Zeile eine ungültige E-Mail-Adresse wie `test` eintragen. In der Vorschau erscheint „Zeile 2“ mit einem Beispiel. In der Diagnose erscheinen für diese ID der Beginn, die Rücknahme der Datenbanktransaktion und der Fehler `MEMBER_EMAIL` mit Feld `email` und Zeile 2. Die Adresse selbst fehlt im Bericht. Die Datei korrigieren und die Vorschau wiederholen.

## Welche Datei gehört zum Support?

| Bereich | Inhalt und Zweck |
|---|---|
| Technische Diagnose | Version, UTC-Zeit, zufällige Support-ID, technischer Vorgang, Komponente, Schritt, Stufe, Code und Laufzeit. Je nach Fall HTTP-Status, SQLite-Fehlernummer, Feldname, Zeile, Ausnahmeklasse und interne Modulzeilen. Der Bericht ergänzt Plattform und Python-Version des auslesenden Systems. |
| Geschäftsverlauf, Finanzjournal, KI-Verlauf, Zutrittsfälle | Fachliche Informationen einschließlich Konten, Referenzen und Vorgängen. Sie dienen dem Studiobetrieb. Diese Daten sind von der technischen Diagnose getrennt. |
| Sicherungen und Datenbank | Enthalten Geschäftsdaten beider Standorte. Keine dieser Dateien für technische Fehlermeldungen versenden. |
| Startfenster, Browser und Fremddienste | Die Startadresse enthält einen Schlüssel. Auch Bildschirmfotos, eigene Browserprotokolle, Modellserver und Zahlungsdienste können vertrauliche Informationen enthalten. Diese Inhalte gehören nicht in einen Supportbericht. |

Der technische Speicher akzeptiert nur vorgegebene Kategorien und begrenzte numerische Angaben. Der Export baut die Felder erneut aus einer Positivliste auf. Namen, Anmeldekennungen, Mitglieds- und Vertragsnummern, Zahlungsbeträge, Fragen und Antworten, freie Texte, Dateinamen, URLs, Schlüssel, QR-Inhalte, TANs, HTTP-Header, IP-Adressen und SQL-Anweisungen sind keine Diagnosefelder. Ein Feldname wie `password` oder `email` bezeichnet die betroffene Eingabe. Feldwerte werden nicht übertragen. Zeitpunkte und Ereignisfolgen können indirekte Rückschlüsse ermöglichen. Berichte vertraulich behandeln und nach Abschluss entfernen.

Im Labor werden die Diagnosen von Spielwelt und Verwaltung für die Anzeige zusammengeführt. Bei einem Rückspiel in Version 3 bleiben die bisherigen Diagnosen im aufbewahrten Vorgängerordner. Die Diagnose liegt im Unterordner `Diagnose` neben der jeweiligen Studio-Datenbank. Jeder Bestand hat eine separate Diagnose-Datenbank. Beim nächsten Lese- oder Schreibzugriff entfallen Ereignisse, die älter als sieben Tage sind. Bei neuen Einträgen gilt zusätzlich eine Obergrenze von 5.000 Ereignissen pro Bestand. Die Anzeige lädt bis zu 60, die lokale JSON-Datei bis zu 500 passende Ereignisse, jeweils die neuesten zuerst im Export. Bei mindestens einem weiteren passenden Eintrag erscheint ein Hinweis und der Export enthält `truncated: true`. Das gilt auch beim Zusammenführen beider Laborbestände. Die Prüfung berücksichtigt den gewählten Filter einschließlich der Support-ID. `skipped` zählt separat die beim Lesen bis zur Abbruchgrenze verworfenen Datensätze. Die gesondert gespeicherten Downloads bleiben bestehen. Die Diagnosedaten sind lokal unverschlüsselt, werden bei der Studiosicherung nicht kopiert und beim Rückspiel der eigenständigen Verwaltung nicht zurückgesetzt. Die Versionsnummer des Geschäftsdatenschemas bleibt 1.

## Ergebnis richtig lesen

| Signal | Bedeutung und nächster Schritt |
|---|---|
| BEGIN → ROLLBACK → Fehlercode | Die laufende Transaktion wurde zurückgenommen. Feld, Zeile und genaue Regel am Ende des Ablaufs prüfen. |
| COMMIT | Die zugehörige lokale Transaktion wurde bestätigt. Bei einer Sicherung kann das zunächst nur die Registrierung der Anforderung sein. Bei einer Zahlung das Journal prüfen. |
| HANDLED | Die Anfrage wurde beantwortet, ein fachlicher Hinweis bleibt bestehen. Auch ein HTTP-Erfolg kann eine Ablehnung oder eine offene Klärung enthalten. |
| REPLY_LOST oder fehlender Abschluss | Der Empfänger hat eventuell keine Antwort erhalten. Vor einer Wiederholung den gespeicherten Stand prüfen. |
| PAYMENT_UNKNOWN, PARTNER_TIMEOUT, CONTACT_MISSING | Zahlungsabgleich oder offene Zutrittsfälle öffnen. Keine zweite Zahlung und keine nachträgliche Freigabe auf Verdacht. |
| MODEL_REFUSED, MODEL_TIMEOUT, MODEL_SCHEMA | Dienst und Port, Zeitlimit oder Antwortformat prüfen. Eine reservierte Modellanfrage kann auch bei Fehlern auf das Testbudget angerechnet werden. |
| MCP_PARAMS, MCP_ACCESS, MCP_DB | Werkzeugparameter, Freigabe oder Datenbankzugriff prüfen. Fehler im Protokoll und Fehler eines Werkzeugs sind getrennt. |
| MOLLIE_HTTP, MOLLIE_NETWORK, MOLLIE_MISMATCH | Den Testauftrag vor einer Wiederholung im Testprofil prüfen. Der separate Client kontaktiert den Testdienst nur bei bewusstem Aufruf. |
| SLOW | Lokaler API-Vorgang länger als 1.500 ms. Nach weiteren Einträgen mit derselben ID suchen. Die Zeit allein beweist keinen Fehler. |
| RULE, FORMAT, UNEXPECTED | Vorgang, Feld, Ausnahmeklasse und interne Modulzeilen mit dem Quellstand der angegebenen Version abgleichen. Eine einzelne Zeilennummer ist nur innerhalb dieser Version aussagekräftig. |
| UI_SCRIPT, UI_PROMISE, UI_OFFLINE | Betroffene Ansicht erneut prüfen. Bei Skriptfehlern werden nur bekannte Skriptnamen und Zeilen übernommen. Ein Verbindungsverlust kann erst nach Wiederverbindung im selben Tab gemeldet werden. |

Die technische Zeit in `ms` bezeichnet die seit Beginn verstrichene Zeit oder die gemessene Dauer eines Schnittstellenaufrufs. Die Anzeige verwendet die lokale Browserzeit. Bei JSON- oder CSV-Fehlern bezieht sich `line` auf die Eingabe, bei einem Skriptfehler auf das zugelassene Skript. `frames` zeigt nur Modulnamen und Zeilennummern aus dem Programm. Der Tageslauf zeigt die betroffene Filiale ausschließlich im lokalen Startfenster. Eine fehlerhafte Ausführung behindert die andere Filiale nicht.

## Grenzen

- Der Diagnosepfad ist von der Geschäftsverarbeitung getrennt. Ein Ausfall des Protokollspeichers darf eine erfolgreiche Buchung nicht in einen vermeintlichen Fehlschlag verwandeln. Bei fehlender Diagnose Schreibrechte und Speicherplatz prüfen. Ereignisse können dann fehlen.
- Ein früher Prozessabbruch, eine fehlende Laufzeit, ein Stromausfall oder ein blockierter Browser können die Erzeugung einer Support-ID verhindern. Bei Startproblemen zuerst den Selbsttest ausführen. Nach einem erfolgreichen Start die Diagnose im selben Bestand öffnen. Keine Startadresse weiterleiten.
- Bei Fehlern außerhalb der Anwendung liefert der Bericht die lokal sichtbaren Symptome. Der Zustand eines realen Fremdsystems erfordert einen getrennten, autorisierten Abgleich. Eine vollständige Ursachenbestimmung allein aus dem Bericht ist nicht garantiert.
- Eine ausgewählte ID gruppiert eine Anfrage. Die Übersicht und weitere Abrufe, etwa nach einem Speichern, haben eigene IDs. Eine automatische Verknüpfung über ein Mitglied, ein Konto oder einen ganzen Bedienverlauf findet nicht statt.
- Ausschließlich Testbetrieb. Die frei wählbare Demo-Leitung besitzt dieselben Diagnosefunktionen. Zugriffsschutz für den lokalen Rechner, Freigabe der Aufbewahrung, Prüfung mit tatsächlichen Geräten und Abnahme der produktiven Abläufe stehen aus.
