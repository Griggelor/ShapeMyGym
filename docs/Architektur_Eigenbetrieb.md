# ShapeMyGym · Architektur und Eigenbetrieb

**Fortgeschriebener Plan für den Eigenbetrieb.** Die [Übersicht zu Modulen und Speicher](module3223.md) beschreibt den Stand von 3.27.0. Die folgenden Abnahmekriterien betreffen die weitere Entwicklung. Es gibt noch keinen Nachweis für automatischen Ausweichbetrieb oder gleichzeitig schreibende Server.

### Geprüfte Teilfunktionen

Der [Verwaltungsvertrag](Verwaltungsvertrag325.md) gilt für beide Prozessvarianten. Die [Simulatorprobe](Simulatorprobe325.md) prüft die Trennung im Fehlerfall. [Konfiguration](Konfiguration326.md), [Finanzlisten](Listen327.md) und [Standortzuordnung](Standortprobe326.md) behandeln gleichzeitig änderbare Bestände. Die [Verbundprobe](Verbund329.md) setzt für zwei Testprozesse einen gemeinsamen lokalen Katalog vor die Fachtransaktionen. Der reguläre Server verwendet diesen Prüfaufbau nicht. Die [Dauerprobe](Dauerprobe329.md) beobachtet einen einzelnen Server über einen zusammenhängenden Zeitraum.

### Zwei verschiedene Arten der Wiederherstellung

Das [Kontrolljournal](Kontrolljournal330.md) wiederholt Anwendungsaufträge aus dem normalen Fachcode auf einer älteren SQLite-Kopie. Die [PostgreSQL-Probe](PGWechsel330.md) repliziert dagegen Änderungen der Datenbank in einen zweiten Prozess und schaltet diesen nach dem Stoppen der ersten Instanz zum Schreiben frei. Die beiden Versuche sind voneinander getrennt. Das PostgreSQL-Labor überträgt zusätzlich [Kursbelegung, Warteliste, Kontofreigaben und Quittungen](PGKurse331.md). Im Test bleiben die zwei Anmeldedienste getrennt. Ihre [Zugriffsgrenzen](../SECURITY.md) müssen bei einem künftigen Wechsel auch instanzübergreifend gelten. Die [Unterbrechung einer offenen Transaktion](PGAusfall332.md) und die [Sperre bei fehlenden Bestätigungen](PGAbstand333.md) sind getrennte Versuche. Kein Manager startet dadurch automatisch einen Ersatzserver.

## Was bereits vorhanden ist

| Bereich | Befund im Projekt | Noch zu klären |
| --- | --- | --- |
| Anwendungen | [Spielwelt, Verwaltung und Testpartner](labor3.md) haben getrennte Zuständigkeiten und Datenbanken. [Die Kopplung](kopplung32.md) erlaubt separate Programmstarts. | Das Verwaltungsprogramm liefert auch seine Oberfläche aus. Der gemeinsame Modus kennt die Simulationslogik. Diese Abhängigkeiten systematisch abbauen. |
| Daten und Variablen | `app/db.py` bündelt Verbindung und Einrichtung. `app/common.py` enthält Standorte und Geschäftsuhr. `app/operations.py` legt weitere Werte mit Standortschlüsseln in `meta` ab. | Das erste [Modulverzeichnis](MODULVERZEICHNIS3223.json) um weitere Speichertypen, Lebensdauer und erlaubte Änderungen ergänzen. |
| Einstellungen | `app/facility.py` prüft Standortprofile mit Revision und Auftragskennung. `app/zentrale318.py` validiert die Einrichtung und speichert eine eigene Revision. | Werte, Geltungsbereiche und Änderungsverfahren sind noch über mehrere Module verteilt. |
| App und Sitzungen | Die [Mitglieder-App am Testplatz](app319.md) nutzt eine eigene Schnittstelle. `app/server.py` und `app/team316.py` halten Sitzungszustand im jeweiligen Prozess. | Ein Wechsel zwischen zwei Backend-Prozessen erfordert einen gemeinsamen Mechanismus für Anmeldung, Ablauf und Widerruf. |
| Server | Die [Betriebsprobe](betrieb320.md) prüft Neustart und Sicherungen. Die [Notfallhilfe](notfall318.md) unterstützt den Ersatzbetrieb. | Eine lokale Prozessprobe beweist keinen Ausfall eines ganzen Rechners. Ein zweiter Server und die Ausfallsicherheit des Zugangs und der Datenbank bleiben offen. |

## A1 · Vier Bereiche mit klaren Schnittstellen

| Bereich | Aufgabe | Grenze |
| --- | --- | --- |
| Verwaltungsfrontend | Mitglieder, Studioleitung, Finanzen und Aufgaben darstellen. Eingaben erfassen, Vorschauen zeigen und Bestätigungen einholen. | Nur die freigegebene Verwaltungs-API verwenden. Keine lokalen Buchungsentscheidungen oder Datenbankzugriffe. |
| Backend | Identität, Rollen, Standortrechte, Verträge, Zahlungen, Kurse, Zutrittsentscheidungen und Journal verantworten. Hintergrundaufträge auch ohne geöffneten Browser ausführen. | Keine Abhängigkeit von Ansichtslogik oder Spieluhr im Serverprofil. Partner über getrennte Adapter ansprechen. |
| Studio und Simulation | Das reale Studio über einen lokalen Dienst für Geräte und Ereignisse anbinden. Im Labor übernehmen Spielwelt und Testpartner diese Rollen mit synthetischen Daten. | Reale Anbindung und Labor erhalten getrennte Profile, Adressen, Schlüssel und Datenbestände. Die Spielwelt darf keine echten Aufträge senden. |
| Mitglieder-App | Android, iOS und Webansicht verwenden eine begrenzte Mitglieder-API für die eigenen Daten, Kurse und Nachrichten. Die Offline-Demo bleibt eigenständig. | Kein Verwaltungsprofil auf dem Telefon. Keine Wiederverwendung einer Teamsitzung. Identität und Standort auf dem Server prüfen. |

**Umsetzung.** Zuerst eine Liste aller Aufrufe, Imports, Dateien und direkten Datenbankzugriffe erstellen. Für jede Grenze einen Verantwortlichen im Code und einen versionierten Vertrag festhalten. Die vorhandenen Verträge für Labor und Mitglieder-App als Ausgangspunkt verwenden. Gemeinsame Datenformate, Prüfbeispiele und Darstellungselemente getrennt von den fachlichen Entscheidungen pflegen. Neue direkte Zugriffe über die Bereichsgrenzen im automatisierten Build abweisen.

**Erste durchgehende Probe.** Ein Testmitglied bucht den letzten Kursplatz in Nord. Der Manager zeigt genau eine Buchung. Die Spielwelt darf nur ihren getrennten Testkurs verändern. Eine parallele Buchung erhält die korrekte Wartelistenposition. Dasselbe Mitglied kann den fremden Bestand in Sued nicht lesen. Danach die Rollen und Standorte mit separaten Testkonten tauschen.

**Abnahme.** Alle vier Bereiche einzeln starten oder bauen. Jeweils die aktuelle und die unmittelbar vorherige freigegebene Schnittstellenversion prüfen. Ein nicht unterstützter Stand erhält eine verständliche Fehlermeldung. Das Komplettpaket bleibt als gemeinsamer Starter möglich.

## A2 · Zentrale Speicher- und Variablenverwaltung

Zentral bedeutet, dass Herkunft, Zuständigkeit und Zugriff für jeden Wert feststehen. Fachmodule behalten die Verantwortung für ihre Regeln. Lokale Berechnungen und kurzfristige Anzeigezustände bleiben dort, wo sie entstehen.

| Datengruppe | Maßgebliche Quelle | Lebensdauer und Verhalten bei Ausfall |
| --- | --- | --- |
| Mitglieder, Belege, Buchungen | Fachmodul im Backend, transaktionaler Datenzugriff | Dauerhaft. Kein Rückgriff auf veraltete Kopien für schreibende Entscheidungen. |
| Einstellungen und Schalter | Versionierter Katalog mit geprüften Werten | Wirksame Version pro Standort ausweisen. Ungültige Änderungen ablehnen und vorherige gültige Fassung erhalten. |
| Sitzungen, Widerrufe und Aufträge | Gemeinsam erreichbarer Dienst oder transaktionale Tabellen | Ablauf, Zuständigkeit und Wiederholungskennung festlegen. Bei unklarer Berechtigung geschützte Aktion aussetzen. |
| Fotos, Dokumente und Archive | Eigener verwalteter Speicher mit Referenz im zuständigen Modul | Größe, Standortrechte, Aufbewahrung, Löschung und Wiederherstellung zusammen prüfen. Sicherung getrennt vom laufenden Bestand halten. |
| Cache, Arbeitsspeicher und Oberfläche | Begrenzter Zwischenspeicher pro Instanz oder Client | Entbehrlich und neu aufbaubar. Grenzen, Ablauf und Freigabe bei Abmeldung oder Standortwechsel testen. |
| Schlüssel und Zugangsdaten | Gesonderte geschützte Ablage | Im Katalog steht nur eine Referenz. Keine Klarwerte in UI, Export, Diagnose oder Testkopien. |
| Spielstand und Spieluhr | Eigenes Laborprofil je Spielstand und Standort | Getrennt sichern, zurücksetzen und löschen. Eine simulierte Zeitänderung darf keine reale Fälligkeit verändern. |

**Katalog je Einstellung.** Name, Zweck, Datentyp, Einheit, Standardwert, zulässige Grenzen, zuständiges Modul, erlaubte Ebenen, Leserecht, Änderungsrecht, Revision, Wirksamkeit und Neustartbedarf erfassen. Neben dem aktuell wirksamen Wert muss seine Herkunft sichtbar sein. Ein lokaler Gerätewert darf nur ausdrücklich freigegebene Einstellungen überschreiben. Berechtigungen bleiben serverseitig verbindlich.

**Standortprofil.** `app/settings322.py` enthält die zentralen Feldregeln. Für weitere Einstellungen gilt die gleiche Trennung. Reihenfolge für zulässige Überschreibungen ist Standard, Betreiber, Standort und gegebenenfalls Gerät. Betrieb und Labor bilden getrennte Konfigurationsräume. Vor dem Speichern die Änderung und ihre Reichweite anzeigen, die erwartete Revision prüfen, den Vorgang protokollieren und alle Instanzen aktualisieren. Die Rückkehr zu einer früheren Einstellung erzeugt eine neue Revision. Sie ändert keine alten Verträge oder Belege.

**Speicherübersicht.** Je Standort die Belegung durch Datenbank, Anhänge, Protokolle und Sicherungen sowie freien Platz und Wachstum anzeigen. Je Instanz Arbeitsspeicher, Cache, offene Aufträge und Wartezeiten messen. Warn- und Eingriffsgrenzen nach dem Lasttest festlegen. Bei Platzmangel einen kontrollierten Fehler melden und laufende Änderungen vollständig zurückrollen. Keine ungeprüfte automatische Löschung.

**Abnahme.** Zwei Personen ändern dieselbe Profilversion. Genau eine Änderung wird übernommen. Den zweiten Stand ausdrücklich neu prüfen. Nach Neustart, Rückspiel und Cache-Ausfall haben alle berechtigten Instanzen dieselbe Revision. Eine Änderung im Studio Nord bleibt in Sued wirkungslos. Altwerte, fehlende Schlüssel, falsche Einheiten und überfüllte Speicher getrennt testen.

## A3 · Kontrollierte Übernahme auf dem zweiten Server

1. Zwei getrennte Rechner mit unabhängiger Überwachung vorbereiten. Stromversorgung, Netzwerk, Namensauflösung, Speicher und Abhängigkeiten inventarisieren. Einen Ausfall eines ganzen Standorts getrennt vom Ausfall eines Prozesses betrachten.
2. Als erste Stufe den bestehenden [Wiederanlauf](anlauf320.md) und die [Übernahmeprüfung](uebernahme321.md) auf dem Ersatzgerät wiederholen. Sicherungszeitpunkt, letztes bestätigtes Journalereignis, Lücke und offene Aufträge vor dem Wechsel anzeigen. Ein Rückspiel aus einer Sicherung kann seitdem bestätigte Vorgänge vermissen.
3. Das bisherige System nachweislich von Schreibzugriffen und ausgehenden Aufträgen trennen. Ist diese Sperre unklar, bleibt der Ersatz im Prüfmodus. Erst nach fachlichem Abgleich und Freigabe den Ersatz aktivieren.
4. Beim Rückweg den früheren Rechner aus dem jetzt maßgeblichen Bestand neu aufbauen. Seine veraltete Kopie nie ungeprüft wieder zuschalten. Übernahme und Rückkehr mit denselben Prüfschritten protokollieren.

**Abnahme.** Nach der Übernahme ist nur eine Instanz für Änderungen zuständig. Beide Standorte, offene Zahlungen, Kursteilnahmen, Gerätesperren, Widerrufe und Auftragsquittungen stimmen mit dem freigegebenen Stand überein. Das Verfahren ist zunächst manuell.

## A4 · Mehrere Backend-Instanzen parallel betreiben

**Zielbild für die eigene Infrastruktur.** Eine stabile Adresse verteilt Anfragen auf mindestens zwei betriebsbereite Backend-Instanzen auf unterschiedlichen Rechnern. Die Zugangsverteilung selbst braucht einen Ersatzweg. Bereitschaft, Erreichbarkeit und fachliche Schreibberechtigung werden getrennt geprüft. Eine Instanz darf nach einem Update erst wieder Anfragen erhalten, wenn Datenstand und Schnittstellenversion passen.

- **Datenbank.** Den portablen Einzelbetrieb mit SQLite erhalten. Für den Server einen getrennten Datenbankadapter mit Transaktionen und Replikation erproben, beispielsweise mit PostgreSQL. Die Wahl bleibt offen. Keine gemeinsame SQLite-Datei auf einer Netzwerkfreigabe als Cluster vorsehen. Erst Datenmodell, Migration, Rückspiel, Schreibkonflikte und vollständigen Cent-Abgleich prüfen.
- **Schreibrecht.** Beide Anwendungen dürfen Anfragen bearbeiten. Für die replizierte Datenbank zunächst genau eine schreibende Primärinstanz vorsehen. Bei einer Netztrennung müssen Mehrheitsentscheidung und wirksame Sperre der bisherigen Primärinstanz ein gleichzeitiges Schreiben verhindern. Für zwei Rechner eine unabhängig erreichbare dritte Entscheidungsstelle prüfen. Ohne eindeutige Entscheidung kein automatischer Wechsel.
- **Sitzungen.** Anmeldung, Ablauf, Gerätefreigabe und Widerruf auf beiden Instanzen durchsetzen. Der Wechsel zwischen Instanzen darf keine Rolle erweitern. Ein gesperrtes Gerät bleibt auch nach Neustart gesperrt.
- **Aufträge.** Anfragen erhalten eine stabile Vorgangskennung. Änderung, Auftragsstatus und Quittung zusammen verbuchen. Für Tageslauf, Mahnwesen, Sicherung und Zustellung die Zuständigkeit atomar vergeben und bei Übernahme alte Auftragsrechte entwerten. Nach einem Verbindungsabbruch zuerst den gespeicherten Stand und die Gegenstelle prüfen. Wenn eine externe Wirkung unklar bleibt, den Fall sichtbar sperren und zur Klärung vorlegen.
- **Studio vor Ort.** Bei Leitungsunterbrechung den Zustand und das Alter der letzten Bestätigung anzeigen. Nur vorab freigegebene lokale Funktionen zulassen. Keine verspätete Türöffnung nach Wiederverbindung. Keine ungeklärte Zahlung erneut anstoßen. Gerätespezifische Freigaben bleiben gesonderte Abnahmen.
- **Betriebsführung.** Gemeinsame, datensparsame Protokolle mit Vorgangskennung und Instanz, Alarm bei Replikationsrückstand oder fehlender Zuständigkeit, dokumentierter Bereitschaftsdienst und schrittweise Updates. Sicherungen und deren Rückspiel auch bei funktionierender Replikation eigenständig prüfen.

## A5 · Nachweise vor einer Freigabe

Vor dem Versuch pro Vorgangsart festlegen, wie lange eine Unterbrechung dauern darf (RTO) und welcher bestätigte Datenverlust höchstens toleriert wird (RPO). Für bestätigte Buchungen und lokale Zahlungseinträge ist **kein Verlust** das vorgeschlagene Ziel. Festlegen, welche dauerhafte Speicherung dafür vor einer Erfolgsantwort erforderlich ist. Diese Zielsetzung ist noch keine gemessene Leistung.

| Störung im Test | Erwartung | Nachweis |
| --- | --- | --- |
| Anwendung fällt nach dem Speichern vor der Antwort aus | Wiederholung auf Instanz B ergibt dieselbe Quittung. | Eine Buchung, ein Journalvorgang, unveränderter Saldo |
| Letzter Kursplatz wird zeitgleich angefragt | Ein Platz vergeben, nächster berechtigter Gast auf der Warteliste. | Übereinstimmung in App und Verwaltung |
| Tageslauf startet auf beiden Rechnern | Pro Standort und Abrechnungszeitraum entsteht nur ein wirksamer Lauf. | Belegnummern, Beträge und Auftragsprotokoll |
| Datenbank fällt aus oder Standorte verlieren Kontakt | Höchstens eine schreibende Seite. Unklarer Zustand blockiert neue Änderungen. | Zeitachse der Schreibrechte und Abgleich nach Rückkehr |
| Standortverbindung bricht während eines Testauftrags ab | Keine doppelte Wirkung und kein verspäteter Gerätebefehl. | Abgleich mit unabhängigem Testjournal |
| Sitzungswiderruf während des Wechsels | Zweite Instanz verweigert weitere geschützte Aktionen. | Rollenprobe je Gerät an beiden Standorten |
| Speicher voll, Ersatzstart oder fehlerhaftes Update | Kontrollierter Abbruch und Rückkehr auf einen konsistenten Stand. | Rückspiel auf separater Hardware und dokumentierter Rückweg |
| Stromausfall oder Ausfall des gemeinsamen Zugangs | Unabhängige Kontrollstelle meldet den Ausfall. Übernahme folgt der freigegebenen Reihenfolge. | Gemessene Unterbrechung, Differenz der Datenstände und Alarmannahme |

**Reihenfolge der Abnahme.** Je Standort die Grenzwerte und verantwortlichen Personen dokumentieren. Mit synthetischen Testdaten zuerst Nord, dann Sued separat und anschließend beide gemeinsam belasten. Einen ununterbrochenen 72-Stunden-Lauf und gesonderte Ausfallversuche protokollieren. Für jedes Szenario Beginn, Erkennung, Übernahme, erste erfolgreiche Fachaktion, fehlende oder doppelte Einträge und Rückkehr erfassen. Hardware, Partner und organisatorische Bereitschaft bleiben bis zum eigenen Nachweis offen.

**Offene Betreiberentscheidungen.** Aufstellorte und unabhängige Strom- und Netzwerkwege, mögliche dritte Entscheidungsstelle, Datenbankprodukt, gewünschte Erreichbarkeit je Dienst, tolerierbare Wiederanlaufzeiten und das Verhalten bei fehlender Standortverbindung. Eine externe Veröffentlichung ist kein Bestandteil dieser Roadmap.
