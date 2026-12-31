# ShapeMyGym als 24/7-Dienst

**Entscheidungsvorschlag vom 29.12.2026**

Den vorhandenen Manager als dauerhaft laufenden Dienst entwickeln. Die portable Ausgabe bleibt zum Ausprobieren und für reproduzierbare Tests erhalten. Beide verwenden dieselben fachlichen Regeln und getrennte Daten. Das aktuelle Paket 3.14.1 startet weiterhin lokale Versuche mit Testdaten. Es wurde kein Hosting eingerichtet.

## Was wir weiterverwenden können

- Der Manager bildet private Verträge, Guthaben, Firmenfitness, Belegjournal, Kurse, Geräte, Wartung und Aufgaben ab. Die Testfälle und der Versionsvergleich eignen sich als Prüfkatalog für eine spätere Serverausgabe.
- Das Partnerlabor bleibt eine eigenständige Gegenstelle für verzögerte, fehlende und doppelte Antworten. Die Spielwelt steuert Zeiten und Fälle. Jede Produktivkonfiguration muss diese Eingänge ausschließen.
- Der optionale Zwilling kann Entscheidungen nachspielen. Seine begrenzte Historie von 2.000 Ereignissen pro Standort und die ausdrücklich aktivierte Aufnahme in `app/twin.py` reichen für die Betriebsüberwachung nicht aus.
- Ein Zeitablauf oder eine KI-Empfehlung darf keine Zahlungsbestätigung, Türbewegung oder menschliche Freigabe erfinden. Für MCP dieselben Rollen, Standortrechte und fachlichen Prüfungen wie in der Oberfläche anwenden. Unabhängige Grundfunktionen bei ausgefallenem Modell oder Zwilling sicherstellen.

## Messung und erste technische Änderung

Zwei getrennte Konten im lokalen Partnerprofil. Eine Kartenzahlung über 9,90 Euro in Nord bekommt eine künstlich verzögerte Antwort. Direkt beim Start der Verzögerung prüft die zweite Sitzung in Sued eine eigene, zuvor ausgestellte Zutrittsberechtigung. Die Uhr misst den Aufruf des Managers bis zur Entscheidung. Keine Übertragung zum Studio, kein Browser und keine Schaltzeit. Pro Bedingung fünf neue Testbestände unter Linux x64 mit Python 3.13.5 und SQLite 3.46.1.

| Zusätzliches Warten in Nord | Median Sued 3.14 | Median Sued 3.14.1 |
|---|---:|---:|
| Keine Zahlung | 2,37 ms | 2,83 ms |
| Parallele Zahlung, 0 ms | 2,66 ms | 4,94 ms |
| 250 ms | 333,90 ms | 337,65 ms |
| 750 ms | 837,79 ms | 853,21 ms |
| 1.500 ms | 1.544,75 ms | 1.581,67 ms |

Die zwei Reihen zeigen dasselbe Warteverhalten. Kleine Zeitunterschiede zwischen den Versionen sind keine belastbare Leistungsaussage. Bei beiden Reihen war in allen 15 verzögerten Fällen die Zahlungsantwort vor dem unabhängigen Scan freigegeben. Der wiederholte Testauftrag erzeugte keinen zweiten Aufruf. Er blieb offen. Der zweite Einsatz des bereits verwendeten Codes wurde abgewiesen.

**Ursache.** `app/server.py` beginnt in `Service.request` für die meisten Operationen eine Schreibtransaktion. In `app/partner_manager.py` speichert `_payment` vor dem Netzaufruf den Auftrag dauerhaft und öffnet unmittelbar danach erneut eine Schreibtransaktion. Beim Warten auf die Gegenstelle bleibt der gemeinsame Schreibzugriff belegt. [SQLite-Transaktionen](https://sqlite.org/lang_transaction.html)

**Änderung für die nächste Runde.** Einen Auftrag mit stabiler Vorgangskennung in einer kurzen Transaktion speichern. Einen fälligen Auftrag exklusiv für eine befristete Bearbeitung reservieren. Ohne offene Schreibtransaktion an den Anbieter übermitteln. Antwort oder Rückmeldung in einer neuen kurzen Transaktion abgleichen. Nach einem Abbruch zuerst anhand der bekannten Referenz den Anbieterstatus prüfen. Einen unklaren Auftrag ohne erneuten Einzug zur Klärung stellen. Derselbe Grundsatz gilt für Netzabfragen im Zutrittsweg. Die bestehenden Tests gegen Wiederholung und verspätete Rückmeldung beibehalten.

Abnahme bei 250, 750 und 1.500 ms Zusatzzeit mit jeweils fünf Wiederholungen. Jede unabhängige Zutrittsentscheidung muss vor der verzögerten Antwort vorliegen, weiterhin nur eine Testzahlung bestehen und der erneute Scan abgelehnt werden. Anschließend Lastversuche einschließlich echter Netzwerkgrenzen und mehrerer gleichzeitiger Leser getrennt planen.

**Aufruf unter Windows**

~~~text
runtime\python.exe -X utf8 -B scripts\standortprobe.py --runs 5 --delay-ms 0 250 750 1500
~~~

**Aufruf unter Linux**

~~~sh
sh linux-python.sh -B scripts/standortprobe.py --runs 5 --delay-ms 0 250 750 1500
~~~

[Skript](../scripts/standortprobe.py)

## Reihenfolge des Ausbaus

1. **Dauerbetrieb.** Separater Managerstart ohne Spieluhr, Laborverbindung und Demokonten. Die Kombination 08/09 ist an den Simulator gebunden. Beim klassischen Start gibt es bereits eine Beitragsplanung, im Partnerprofil bleiben Automatikfunktionen bewusst gesperrt. `app/studio.py` kann beim Lesen der Übersicht Berechnungen anstoßen. Fälligkeiten, Abruf von Rückmeldungen und Berichte durch dauerhaft protokollierte Aufträge ersetzen. Tagesgrenzen einschließlich Berliner Zeitumstellung, Wiederanlauf und doppelte Auftragsannahme prüfen.
2. **Hosting.** Ein überwachter Linux-Dienst mit eingeschränktem Dienstkonto, automatischem Start, überprüfbarer Konfiguration und Rückkehr zur vorherigen Version. Windows bleibt Bedienplatz und portable Testumgebung. PostgreSQL als Ziel prüfen. Zuerst Anwendungslogik von SQLite-spezifischen Operationen trennen, dann Schemaübernahme und identische Fachtests auf beiden Datenbanken nachweisen. Ein Datenbankwechsel alleine behebt die Wartezeit nicht. Ein einzelner Host hat ein Ausfallrisiko. Nach dem Pilot anhand der gemessenen Wiederanlaufzeit über eine zweite Instanz entscheiden.
3. **Zugang.** Getrennte Zugänge für Team, App und Partner. Verwaltung nur für autorisierte Teamgeräte und Mitarbeitende mit zweitem Faktor. Standortprüfung für jede Operation, auch nach Rollenwechsel. Individuelle Sitzungen, Widerruf, Begrenzung der Aufrufrate, verwaltete Zertifikate und Schlüsselwechsel. Externe Schnittstellen nur über eigens freigegebene HTTPS-Dienste. Keine Weiterleitung der lokalen Laborports. [Prüfkatalog OWASP ASVS](https://asvs.owasp.org/)
4. **Studio.** Je Standort einen lokalen Dienst für die Kommunikation mit Leser und Türkontakt vorsehen. Ob der konkrete Kimaldi-Leser diesen Weg unterstützt, mit Herstellerdaten, Firmware und isoliertem Gerät prüfen. Nur eine zuständige Stelle darf Türbefehle senden. Ausfälle mit lokaler Zustandsanzeige und erreichbarer Hilfe behandeln. Nur vorab genehmigte, befristete Berechtigungen bei Verbindungsverlust zulassen. Fehlende Partnerbestätigung nicht durch private Guthaben ersetzen. Keine nachgeholten Öffnungsimpulse. Fluchtweg und Notöffnung unabhängig von dieser Anwendung fachlich prüfen und vor Ort abnehmen.
5. **Ferndienst.** `app/incidents.py` bindet die Fallakte an Testkonten und Spielstand. Für den Betrieb einen eigenen Zugang mit Dienstplan, Annahmefrist, Quittung, Eskalation, Ersatzkontakt und Schichtübergabe vorsehen. Die heutigen Zeitfenster für Leserzuordnung und Namensauskunft erfüllen andere Zwecke. Beim Fall „eine Karte, zwei Personen“ Passage separat prüfen. Bei unklarer Zuordnung keine automatische Rechnung. Hilferuf und Ausfall der App separat testen.
6. **Finanzen.** In `app/finance.py` bestätigt der Testlauf eine fällige Lastschrift selbst. Das ist ausschließlich Testverhalten. Erst geprüfte Anbieterrückmeldung oder bestätigter Kontenabgleich darf den Zahlungseingang belegen. Offene Vorgänge vor Mahnung prüfen. Rückgaben, Erstattungen und Teilzahlungen in Cent abstimmen. Mollie und Wellpass einzeln in zugelassenen Testumgebungen prüfen. Epassi und Hansefit haben bisher lokale Modelle. Freigaben und Monatsberichte je Standort nachweisen.
7. **Überwachung.** Von außen Verfügbarkeit und je Standort Alter des letzten Lebenszeichens, letzte erfolgreiche Verarbeitung, Rückstand, ältesten unklaren Auftrag, Plattenplatz, Zertifikatsablauf und letzte rückspielbare Sicherung überwachen. Ausfall an eine erreichbare Bereitschaft melden. Fehlende Quittung eskalieren. Logeinträge über Vorgangsnummern verbinden. Keine Fotos, Zugangscodes, Kartendaten oder Freitexte in Protokollen.
8. **Datenschutz und Wiederanlauf.** Berechtigungen, Aufbewahrung, dokumentierte Löschung und Löschvermerke nach Wiederherstellung für Fotos und Nachrichten umsetzen. Derzeit enthalten Vollsicherungen unverschlüsselte Bilder. Verschlüsselte Sicherungen getrennt ablegen und auf leerem System zurückspielen. Alte Sitzungen widerrufen. Pilotvorschlag für maximal tolerierten Datenverlust 15 Minuten, Wiederanlauf 60 Minuten. Keine Messwerte oder zugesicherten Servicezeiten. [BSI zur Datensicherung](https://www.bsi.bund.de/SharedDocs/Downloads/DE/BSI/Grundschutz/IT-GS-Kompendium_Einzel_PDFs_2023/03_CON_Konzepte_und_Vorgehensweisen/CON_3_Datensicherungskonzept_Edition_2023.pdf?__blob=publicationFile&v=3)
9. **Übernahme.** Der vorhandene CSV-Import liest vier Stammdatenfelder. Im Probeimport Vertragsversionen, externe Zuordnungen, Kartenreste, Mandatsreferenzen, offene Posten, Gutschriften und verspätete Rückgaben mit Kontrollsummen prüfen. Virtuagym bleibt gemäß Projektplanung führend. Einen vollen Abrechnungsmonat in Nord nur vergleichend auswerten. Vor dem Wechsel alle Abweichungen klären und die Rückkehr zum Bestandssystem proben. Sued erst danach umstellen.

## Produktauftritt

ShapeMyGym erscheint auf dunkler Fläche in Weiß und Mint, auf heller Fläche in Petrol und Grün. Für das App-Symbol dient der Adler allein. Die Dateien unter `Marke` sind als SVG frei skalierbar. Der Zeichenweg ist in `scripts/adler.mjs` abgelegt. Für Änderungen am Logo im Projektstamm mit Node und Inkscape `node scripts/adler.mjs` aufrufen. Danach die App-Oberflächen mit `python3 -B scripts/mobile_assets311.py` aktualisieren und die neue Testdatei separat bauen und prüfen. Der normale Programmstart braucht diese Bauwerkzeuge nicht.

Die gespeicherten Betreiberprofile behalten den Vorrang. Beim Import eines eigenen Logos die quadratische PNG-Datei verwenden. Das Zeichen im App-Menü steht für die Software und wechselt nicht mit dem Studioprofil. Frühere Screenshots und Anleitungen zeigen teils den vorherigen Entwurf.

[Eine App mit gleichem Namen](https://play.google.com/store/apps/details?id=com.boss.sportivity.shapemygymapp) bietet bereits Mitgliedschaft, Kurse und Check-in an. Der Entwurf dient internen Tests. Namen und Zeichen vor einem Außenauftritt prüfen. [Hinweise zur Markenrecherche beim DPMA](https://www.dpma.de/recherchieren/schutzrechte-recherchieren/marken-recherchieren)
