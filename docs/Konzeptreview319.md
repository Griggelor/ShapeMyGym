# Gesamtprüfung 3.19 · Was vor dem Pilotbetrieb fehlt

**Historische Prüfung der Version 3.19.** [Gesamtreview 3.27.0 R3](Gesamtreview345.md) · [Backlog](BACKLOG.md)

**Entscheidung am 29. Dezember 2026.** ShapeMyGym kann jetzt mit erfundenen Daten einen durchgehenden Studioablauf von der Anmeldung bis zur Erstattung proben. Der erste beaufsichtigte Praxistest ist für Nord vorgesehen. Sued folgt mit eigenem Standortprofil. Das bisherige Verwaltungssystem bleibt bis zu einer ausdrücklich freigegebenen Umstellung führend. Ein unbeaufsichtigter Start ist offen.

## Was zusammen funktionieren muss

Im neuen [Durchlauf](../tests/test_ablauf319.py) verwenden beide Standorte denselben laufenden Dienst. Ein Testmitglied erhält in Nord einen Vertrag. Vor der ersten Zahlung lehnt die App den Ausweis ab. Eine Testüberweisung über 44,90 € gleicht den Betrag aus und ermöglicht den Ausweis. Während der Pause sind neue Ausweise gesperrt. Die Aufhebung stellt den Zugang wieder her. Eine veraltete Erstattung wird abgewiesen. Mit aktuellem Prüfstand öffnet die Erstattung die Forderung erneut. In Sued bleibt der Betrag null. Nach Neustart ist die alte App-Sitzung ungültig. Die Aufgabe in Sued bleibt erhalten. Eine erneut eingereichte Zahlungsreferenz erzeugt keinen weiteren Eingang.

## Prüfung nach Modulen

Die Übersicht verbindet die Prüfpunkte aus SW-Review.txt mit dem Testverzeichnis. Die Spalte rechts enthält die verbleibende Arbeit. Die Ergebnisse beziehen sich auf lokale Prüfungen, einschließlich der Testadapter.

| Bereich | Geprüft oder in 3.19 geändert | Noch offen |
| --- | --- | --- |
| Leitung und Rechte | Alle Rollen, beide Standorte, zwei gleichzeitige Bearbeiter, Wiederholung nach Neustart, Rückspiel, Gerätesperre und fremde Aufgaben. | Bei großen Beständen den ganzen Seitenaufbau messen und die älteren Listen seitenweise laden. |
| Marke und Sprache | Standortwechsel, Markenprofile, eingebettetes Adlerlogo, App-Fenster und schmale Browserfenster. | Betrieb mit zwei freigegebenen Marken auf echten Endgeräten, Tastatur- und Bildschirmleserprüfung. |
| Mitglied und Vertrag | Geburtsdatum, gesetzliche Vertretung, Familienadresse, Tarifbindung, Pausenfolge, Widerruf, Kündigungsrücknahme und Doppelauftrag. | Altbestand vor Übernahme auf Lücken in schon früher überschriebenen Pausen und fehlende Referenzen prüfen. Änderungsgründe und Korrekturen von Vertragspartnern gesondert ausarbeiten. |
| Zahlungen und Mahnungen | Centbeträge, Teileingang, Erstattung, Rückgabe, Mahnstopp, Wiedervorlage, konkurrierende und unklare Versuche, Prüfstände je Monat. | Unabhängige Belege aus einem freigegebenen Monat, Zuordnung der Referenzen, Kassendifferenzen sowie Überleitung in das tatsächliche Buchhaltungssystem. |
| Firmenfitness und Anbieter | Lokale Adapter, Wiederholungen, Zeitüberschreitung und Standortzuordnung. Private Karten werden bei Partnerproblemen nicht als Ersatz verbraucht. | Verträge, Endpunkte und Anbieterkennungen für Hansefit, Epassi und Wellpass einzeln bestätigen. Ein erfolgreicher Adaptertest belegt keine 1:1-Kompatibilität. |
| Zutritt und Ferndienst | Doppelscan, unbekannte Zustände, technische Sperren, Übergabe, Leser- und Kontaktmeldungen, simulierte Nachberechnung und Ausfall der Gegenstelle. | Tatsächlichen Controller, Türkontakte, Alarmempfang und personell besetzte Reaktion vor Ort abnehmen. Getrennte Freigabe für jeden Standort. |
| Kurse, App und Training | Code und Kennwort, Widerruf, Buchung, Warteliste, Trainingsfortschritt, Nachrichten, Intervalltraining und Quittungen. | Eigenständige Mitgliedergeräte mit eigenem Vertrauensmodell. Native Online-Versionen auf Android und iOS samt signierten Builds und Systemberechtigungen testen. |
| Nachrichten und Bilder | Einzelabruf, Kontentrennung, Abbruch, Doppelklick, Beschränkung, Löschen, erneute Anfrage, Auskunft und Sichtbarkeit im Zwilling. | Geregelte Aufbewahrung alter Sicherungen, Ablauf der Löschaufträge nach einem Rückspiel und Prüfung mit dem künftigen Betriebsprozess. |
| Geräte, Wartung und Post | Störungsmeldung, Werkstattauftrag, Abnahme, Posteingang, Antwort und erneute Öffnung. Fachliche Sperren bleiben wirksam. | Personenbezogene Übergabe an externe Dienstleister bleibt deaktiviert. Verantwortungen, Rückmeldetermine und Eskalation vor Pilotierung proben. |
| Spielwelt und Partnerlabor | Spielabläufe, Kampagne, Ereignisse, Wiederholung, Monatslauf, getrennte Partnerdienste, digitaler Zwilling und Vergleich. | Verhalten und Auslastung mit freigegebenen anonymen Vergleichswerten abgleichen. Reale Geräte und Partner bleiben vom Spiel getrennt. |
| KI, MCP und Diagnose | Freigabeschritte, Widerruf, Eingabefehler, Duplikate, geheimnisarme Diagnose, Rechtewechsel sowie CSV-Felder. Neue Leitungs- und Geldaktionen sind keine Modellwerkzeuge. | Modelle und Rechte mit eigenen Beispielen abnehmen. Keine echten Kundendaten in Diagnose oder Modellkontext übernehmen. |
| Zentrale und Sicherung | Prozessaufsicht, Kontrollstelle, temporäre Zertifikate, Schlüsselwechsel, Zweitkopie, Notfallübernahme, Betrieb nach Neustart. | Vorabverteilung neuer Geräteprofile, Aufbewahrung, Start nach Stromverlust, 72 Stunden auf getrennter Hardware und Abnahme von Windows 11. |
| Paket und Aktualisierung | Eigene Laufzeiten, Prüfsummen, lokale Git-Historie, Startskripte, unveränderte Offline-APK und Handbuch. Neue Datensätze verwenden den vorhandenen Metadatenspeicher. | Windows ohne Entwicklungswerkzeuge, Update und Rückweg mit einem realistischen anonymen Altbestand, Signierung und Betriebshandbuch für das Personal. |

## Erprobter Wechsel von 3.18 auf 3.19

Die Übung startete in der tatsächlich ausgelieferten 3.18 mit einem neuen Demobestand. Hinzu kamen eine Pause, ein weiterer Vertrag und eine Aufgabe. In einer getrennten Kopie wurden mit 3.19 Mitglieder- und Vertragszahlen, Pausendaten, Aufgabenstände, Zuständigkeiten sowie die Einzelwerte der Belege verglichen.

| Standort | Mitglieder | Verträge | Aufgaben | Rechnungen | Offen vorher und nachher |
| --- | ---: | ---: | ---: | ---: | ---: |
| Nord | 6 | 8 | 2 | 6 | 144,70 € |
| Sued | 6 | 7 | 1 | 5 | 54,80 € |

Eine alte Abschlussreferenz ohne gespeicherten Prüfwert wurde mit dem Hinweis auf die Bestandsprüfung abgewiesen. Eine neue Aufgabe in der 3.19-Kopie änderte die Originaldatei nicht. Deren Prüfsumme blieb gleich. Mit 3.18 lieferte das Original wieder die Ausgangswerte. Dieser Versuch betrifft eine lokale Demodatenbank und lässt die Übernahme eines echten Serverbestands offen.

### Zwei verschlüsselte Serverarchive im Wechsel

Eine getrennte Probe begann mit zwei Testverträgen zu je 44,90 € und je einer Aufgabe in der lokalen Serverausgabe 3.18. Die gestoppte Zentrale wurde verschlüsselt gesichert, das Archiv geprüft und unter 3.19 in einen neuen Ordner zurückgespielt. Alle 89,80 € und beide Aufgaben kamen an.

Anschließend erhielt Nord einen Testeingang über 11,75 €. Für Sued wurden ein Mahnstopp und eine dringende Aufgabe erfasst. Nach der zweiten verschlüsselten Sicherung und Wiederherstellung in einen weiteren leeren Ordner waren 33,15 € und 44,90 € offen. Mahnstopp, drei Aufgaben und die Sperre gegen doppelte Zahlung blieben wirksam. Beide ursprünglichen Datenbankdateien blieben bytegleich. Die Datenbankprüfung und die Prüfung auf fehlende Verknüpfungen waren erfolgreich.

Die Probe erfolgte mit zwei erfundenen Mitgliedern und ohne externe Buchung. Eine unabhängige Hardware und ein Abgleich realer Altbelege sind weiter offen.

## Daten und Rückweg

Die Programmdateien in einen neuen Ordner entpacken. Keine bestehende Zentrale überschreiben. Bei einer Übernahme zuerst alle schreibenden Dienste stoppen, eine vollständige Sicherung und einen Rückspielversuch mit getrennt verwahrten Schlüsseln erstellen. Dann die neue Ausgabe mit einer isolierten Kopie prüfen. Die alte und die neue Zentrale dürfen nie gleichzeitig denselben Bestand verwalten.

Für den Rückweg den Originalstand vor dem Update und das dazugehörige Programm verwenden. Ältere Programme kennen die ergänzten Pausenzeiträume, manuellen Zahlarten, Mahnsperren und Prüfstände nicht. Ein Start mit einem bereits von 3.19 geänderten Bestand kann zu falschen Ergebnissen führen. Später erfasste Änderungen vor einer Rückkehr separat abgleichen.

## Grenzen der Auswertung

Die Monatsprüfung umfasst das Nebenbuch des Managers. Ein exportiertes Journal eignet sich zum Prüfen des Dateiformats. Inhaltliche Unabhängigkeit erfordert separat erstellte Gegenbelege. Der Prüfstand dokumentiert die Bestätigung der Leitung. Eine Finanzbuchhaltung für den Jahresabschluss, eine Bankanbindung oder ein echter Zahlungsverkehr sind damit nicht freigegeben.

Die Verbindung der Mitglieder-App ist eine Übung auf einem autorisierten Teamrechner. Der private Geräteschlüssel bleibt dort. Die [Offline-APK](host312.md) ist eine eigenständige Demo. Die öffentliche Bereitstellung, echte Türbefehle, Partnerverkehr, der Versand von Mahnungen und jede automatische Auswertung von Kamerabildern sind nicht Bestandteil des Versuchs.
