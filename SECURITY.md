# ShapeMyGym sicher erproben

**3.27.0 ist für lokale Tests mit erfundenen Daten vorgesehen.** Die Veröffentlichung des Quellcodes auf GitHub öffnet keinen Serverport. Welche Dienste ein Rechner anbietet, hängt von der gestarteten Anwendung und der lokalen Einrichtung ab.

## Welcher Zugang ist wofür gedacht?

| Zugang | Erreichbarkeit | Schutz und Grenze |
| --- | --- | --- |
| Verwaltung, Simulator, Einrichtungsfenster und lokale Mitgliederansicht | Auf dem eigenen Rechner über `127.0.0.1` | Lokale Browserfenster. Eine Startadresse mit Kennung vertraulich behandeln. Auch der lokale Rechner und das Browserprofil müssen vertrauenswürdig sein. |
| Android-Offline-APK | Kein Netzwerkzugang im Manifest | Ausschließlich Beispieldaten. Die App hat eine eigene Testsignatur. |
| Android- und iOS-Pilot | Im verbundenen Testmodus HTTPS an `127.0.0.1` | Der App-Server verlangt TLS 1.3. Ein passendes Testprofil und der lokale Testweg müssen eingerichtet sein. Das Gerät erhält kein Verwaltungsprofil. |
| App-Zugang im Browser | Lokaler eigener Port | Einmalcode für drei Minuten. Kennwortanmeldung nur mit aktiviertem HTTPS. Ein gekoppeltes Gerät hängt an der ausstellenden Portalsitzung. |
| [Mitglieder-App am Testplatz](docs/app319.md) | Browser lokal, Verbindung zur Zentrale über den zugelassenen Teamkanal | Gegenseitige Zertifikatsprüfung und ausdrückliche App-Berechtigung für den Platz. Persönliches Mitgliedskonto und Standort werden separat geprüft. |
| [Team und Kontrollstelle](docs/netz318.md) | Voreinstellung lokal. Optional einzelne Adressen im privaten Testnetz | Feste Gegenstellen, TLS 1.3 und getrennte Zertifikatsprofile. Der Prüfplatz erhält nur den technischen Status. |
| [PostgreSQL-Prüfcluster](docs/PGKurse331.md) | Temporärer lokaler Socket auf dem Linux-Prüfrechner | Synthetische Daten, kein TCP-Zugang und keine Konfiguration für einen Studioanschluss. |

## Vor dem ersten Test

1. Einen privaten Ordner und ein eigenes Betriebssystemkonto für den Versuch verwenden. Installationsordner, Geräteprofile und Sicherungen aus geteilten Verzeichnissen und automatischen Cloud-Synchronisierungen heraushalten.
2. Bei einer frischen portablen Ausgabe zuerst die Prüfsumme des gesamten Archivs mit der separat erhaltenen Prüfsumme vergleichen. Nach dem Entpacken unter Linux `sh linux-python.sh -B scripts/check_portable.py --vollstaendig` oder unter Windows `.\runtime\python.exe -B scripts\check_portable.py --vollstaendig` ausführen. Die vollständige Prüfung erwartet den Auslieferungszustand. Nach dem ersten Einsatz die normale Prüfung ohne Zusatzoption verwenden. Ein internes Dateiverzeichnis allein belegt keine Herkunft.
3. Ohne Bedarf für einen zweiten Rechner alle Dienste lokal lassen. Für einen freigegebenen Testplatz ausschließlich die [Einrichtung im privaten Netz](docs/netz318.md) verwenden. Netzwerkzugriff auch in der lokalen Firewall auf die vorgesehenen Geräte beschränken. Keine Portweiterleitung aus dem Internet einrichten und keinen Browserport über einen Proxy veröffentlichen.
4. Zugriffsrechte der bestehenden Verzeichnisse kontrollieren. Unter POSIX legt die Anwendung neue geschützte Betriebsordner mit höchstens `0700` und die zugehörigen sensiblen Dateien mit höchstens `0600` an. Bestehende Rechte bleiben erhalten. Unter Windows gelten die Rechte des Zielordners und die lokalen Zugriffslisten.
5. Für jede Rolle ein separates Testkonto und nur die benötigten Freigaben verwenden. Eine Profilübergabe und ihren Code getrennt behandeln. Keine Schlüssel, Startadressen, Kennwörter oder echten Mitgliederdaten in GitHub einstellen.

## Wann endet der Zugriff?

Die App-Sitzung endet nach höchstens 60 Minuten, bei früherem Ablauf der Gerätefreigabe entsprechend früher. Der Server beendet den Zugriff bereits nach **15 Minuten ohne erfolgreiche Fachanfrage**. Die automatische Statusabfrage des Testplatzes setzt diese Frist nicht zurück. Auch ein erneuter Login erzeugt eine eigene Sitzung. Eine bestätigte Abmeldung, der Widerruf oder ein Serverneustart erfordern eine neue Verbindung. Eine direkte Kennwortanmeldung bleibt von der Portalsitzung unabhängig.

Beim Abschluss eines App-Vorgangs prüft auch der getrennte lokale Übungsmanager die Gültigkeit. Dafür müssen beide Module den [aktuellen Laboranschluss](docs/AppFreigaben343.md) unterstützen. Der Prüfzustand lebt im Managerprozess. Eine gemeinsame Sperrentscheidung für mehrere Rechner und ein öffentlich zugänglicher App-Dienst sind weiterhin offene Punkte.

Für eine Pause auf einem gemeinsam genutzten Testgerät ausdrücklich abmelden und den Bildschirm sperren. Der Server prüft die Frist bei der nächsten Anfrage. Bereits sichtbare Inhalte, heruntergeladene Dokumente und Kopien außerhalb der App verschwinden dadurch nicht automatisch.

- Bei Verlust eines Mitgliedergeräts unter **Geräte koppeln → Verlust absichern** offene Codes, App-Zugänge und ungenutzte Testausweise des Kontos sperren. Danach die Geräteübersicht kontrollieren.
- Bei Verlust des Teamprofils die Freigabe des Platzes in der Zentrale entziehen und den [Profilwechsel](docs/erneuerung318.md) durchführen. Eine neue Gerätekennung erneut vergleichen.
- Bei unklarem Buchungsstand zuerst die Quittung oder den Kursplan abrufen. Eine unterbrochene Verbindung kann auch nach einer erfolgreichen Buchung auftreten.

## Wie viele App-Verbindungen sind möglich?

Der Einzelserver erlaubt je Mitglied und Standort höchstens fünf neu bestätigte App-Verbindungen in 60 Sekunden. Eine Abmeldung oder ein Widerruf gibt den Platz im Zeitfenster nicht vorzeitig zurück. Parallel dürfen je Konto höchstens fünf aktive Verbindungen und offene Codes zusammen bestehen. Die Begrenzung der Anmeldeversuche ist davon unabhängig. Die [Regeln und Prüfungen](docs/AppFreigaben343.md) gelten für die laufende Instanz. Ein Neustart beendet die Sitzungen und setzt die Zähler zurück.

## Was wird automatisch geprüft?

Die lokalen Browserdienste begrenzen die Anzahl gleichzeitig bearbeiteter Verbindungen pro Fensterdienst auf 32. Für den separaten App-Port sind es 12. App-Aufträge müssen ein vollständiges JSON-Dokument enthalten. Pro Auftrag sind 32 KiB erlaubt, für Nachrichten mit Bild 336 KiB. Der Server prüft unter anderem die erlaubten Felder und die Zuordnung zum Konto. Die Antworten der Verwaltung und App verbieten Zwischenspeicherung und das Einbetten in fremde Seiten. Die Kamera bleibt für Empfang und Mitgliederhinweise verfügbar.

Die [Testanleitung](docs/Tests.md) führt die Prüfungen für TLS, Sitzungen, Dateirechte, App-Dialoge und Browser auf. Diese Prüfungen kontrollieren definierte Anforderungen im Testbetrieb. Eine unabhängige Sicherheitsabnahme, ein produktionsfähiger Netzzugang, Geräte- und Wiederanlaufprüfungen stehen aus. Der eingesetzte [Python-HTTP-Server](https://docs.python.org/3/library/http.server.html) ist für eine öffentliche Produktivbereitstellung ungeeignet. Hinweise zur Behandlung von API-Antworten und Eingabegrößen bietet der [OWASP-Leitfaden](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html).

## Grenzen der zusätzlichen Werkzeuge

[Verwaltung und Offline-Vorschau](docs/Modulpaket335.md) lassen sich getrennt und ohne Datenbestand ausgeben. Die [Speicherübersicht](docs/Betriebsplan336.md) wertet eine eigene Testzentrale lokal aus. Sie öffnet keinen Serverport. Auch zusammengefasste Belegungsdaten nur im berechtigten Team verwenden.

Der zusätzliche [Kurszugang](docs/Kurszugang338.md) gilt ausschließlich im Datenbanklabor. Eine Abmeldung sperrt dort die verknüpften Freigaben an beiden Diensten. Die Begrenzung neuer Freigaben zählt pro Konto und Standort. Sie ersetzt keine übergreifende Kontrolle fehlgeschlagener Anmeldeversuche. Die lokale Mitglieder-App hat weiterhin ihren eigenen Zugang.

## Vertrauliche Hinweise

Für einen vertraulichen Hinweis die private Meldefunktion des Repositorys verwenden, sofern sie verfügbar ist. Andernfalls zunächst über einen bereits bekannten privaten Kontaktweg einen geschützten Austausch vereinbaren. Keine persönlichen Daten, Geräteprofile, Datenbanken, Sitzungskennungen, Bildschirmfotos oder vertraulichen Einzelheiten in öffentliche Issues eintragen.
