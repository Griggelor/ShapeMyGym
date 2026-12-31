# ShapeMyGym 3.18 · Team und Kontrollstelle auf weiteren Rechnern

Die Zentrale kann zwei begrenzte Dienste über eine ausgewählte private IPv4-Adresse anbieten. Ohne entsprechende Einrichtung bleiben alle Dienste auf dem jeweiligen Rechner. Für jeden Arbeitsplatz ist eine eigene Installation des portablen Pakets in einem privaten Ordner vorgesehen. Nur erfundene Daten verwenden.

## Beispiel für ein freigegebenes Testnetz

| Gerät | Beispieladresse | Aufgabe |
|---|---|---|
| Zentrale in Nord | `192.168.10.10` | Verwaltung, Alarmempfänger, beide Testleser und Sicherungen bleiben lokal |
| Teamplatz | `192.168.10.21` | Über TCP 18736 an der Zentrale den [Ferndienst](team316.md) des freigegebenen Standorts öffnen |
| Unabhängige Kontrollstelle | `192.168.10.22` | Über TCP 18737 den [technischen Prüfstand](monitor317.md) abfragen |

1. Auf dem Server **49_Einrichtung.cmd** oder unter Linux **sh Einrichtung.sh** starten. Die tatsächliche IPv4-Adresse des Servers und die festen Adressen der zugelassenen Gegenstellen eintragen. Im Beispiel ist die Zentrale auf `192.168.10.10` erreichbar. Die beiden Einträge für die Gegenstellen sind `192.168.10.21` und `192.168.10.22`. Die Konfiguration prüfen und die Netzfreigabe bestätigen.
2. **50_Zentrale.cmd** oder **sh Zentrale.sh** startet die eingerichtete Zentrale. Bei bereits laufender Zentrale entfällt dieser Schritt. Das lokale Leitungskonto einrichten. Für den Teamplatz ein persönliches Testkonto mit der passenden Rolle und Zuordnung zu Nord anlegen.
3. Mit Starter 49 je eine verschlüsselte Übergabedatei für **Team-01** und **Kontrolle** erstellen. Die Datei ihrem Zielgerät zuordnen und den Übergabecode auf einem getrennten, privaten Weg übermitteln. Die Serverordner, Sicherungen und das Leitungspasswort bleiben am Server.
4. Am jeweiligen Zielrechner Starter 49 öffnen. Das zugehörige Profil mit dem Code prüfen, Gerätekennung und Serveradresse abgleichen und das Profil übernehmen. Anschließend **51_Geraet.cmd** oder **sh Geraet.sh** starten. Die Starter 50c und 50f am Server sind für die lokale Übung vorgesehen.
5. Die Leitung vergleicht unter **Serverstatus → Geräte verwalten** die vollständige Gerätekennung und gibt das Teamgerät zeitlich befristet für Nord frei. Die Anmeldung am Teamplatz erfolgt mit dem persönlichen Testkonto. Für Sued bei Bedarf **Team-02** mit eigener Zuordnung verwenden. Die Kontrollstelle benötigt ausschließlich ihr eigenes Prüfprofil.
6. Erst **Verbund bereit** abwarten. Dann eine Testmeldung in Nord anlegen und am Teamplatz bearbeiten. Beim Wechsel nach Sued prüfen, dass die Meldung dort fehlt. Den Ferndienstzugang sperren und am Teamgerät die Ablehnung der nächsten Anfrage kontrollieren.

Die Prüfung bei der Einrichtung erkennt etwa eine fehlende lokale Adresse oder einen belegten Port. Die tatsächliche Verbindung von den weiteren Rechnern muss anschließend separat gelingen. Routing und Firewall bleiben unverändert. Die vorgesehenen TCP-Verbindungen im freigegebenen Testnetz auf die jeweiligen Endgeräte beschränken. Die Zentrale benötigt keine öffentliche Adresse und keine Weiterleitung vom Internet. Über Standortgrenzen ist ein vorhandenes freigegebenes privates Netz erforderlich. Die früheren Dienstvorlagen für 3.17 erlauben ausschließlich lokale Verbindungen.

## Unterstützte Adressen und Berechtigungen

- Die Voreinstellung `127.0.0.1` erwartet eine leere Liste von Gegenstellen. Für eine lokale Übung mit mehreren Adressen können etwa `127.0.0.2` als Server und `127.0.0.1` als Gegenstelle dienen. Diese Adressen verlassen den Testrechner nicht.
- Im privaten Netz sind einzelne Adressen aus `10.0.0.0/8`, `172.16.0.0/12` und `192.168.0.0/16` vorgesehen. Die Eingabe akzeptiert die übliche Schreibweise mit vier Dezimalzahlen. Adressen mit Endung .0 oder .255, ganze Netze, öffentliche Adressen, Rechnernamen und IPv6 werden abgewiesen. Die Liste enthält eine bis acht unterschiedliche Gegenstellen, jeweils verschieden von der Serveradresse.
- Beide TLS-Dienste nutzen dieselbe Adressliste. Die Prüfung der Quelladresse erfolgt vor dem TLS-Aufbau. Die Profile von Team und Kontrollstelle haben unterschiedliche Zertifizierungsstellen. Nur mit dem Prüfprofil ist der technische Prüfstand abrufbar. Am Teamdienst gelten zusätzlich die Gerätefreigabe, das zugeordnete Konto und die Standortbeschränkung.
- Die Dienste prüfen die Zertifikate in beiden Richtungen mit TLS 1.3. Für die verwendete Zertifikatskette muss die mit dem Profil ausgelieferte Zertifizierungsstelle gelten. Das TCP-Ziel ist die eingestellte Serveradresse. Als feste Dienstkennung wird weiterhin `127.0.0.1` im Zertifikat geprüft. Importierte Geräteprofile prüfen vor der ersten HTTP-Anfrage zusätzlich das genaue Serverzertifikat anhand von `server.sha256`. Die früheren rein lokalen Testprofile funktionieren ohne diese Datei.
- Die lokalen Browserfenster der Team- und Kontrollrechner verwenden jeweils eine eigene Adresse auf `127.0.0.1`. Die Verwaltung und die Einrichtungsoberfläche bleiben ebenfalls nur auf dem jeweiligen Rechner erreichbar. Für entfernte Leser ist kein Netzwerkdienst freigegeben.

## Wenn die Verbindung ausfällt

| Beobachtung | Prüfung |
|---|---|
| Zentrale startet im Netzmodus nicht | Verfügbarkeit der ausgewählten Schnittstelle, unterschiedliche freie Ports, gültige Team- und Prüfprofile sowie Zugriffsrechte der privaten Ordner prüfen. |
| Team und Kontrollstelle erreichen den Server nicht | Serverstatus lokal prüfen. Zieladresse, Port, freigegebene Quelladresse, Netzweg und Firewall abgleichen. Nach einer Änderung der Serveradresse oder Ports die exportierten Profile aktualisieren. |
| Zertifikat wird abgewiesen | Rechnerzeit, Gerätetyp und Datum des letzten Profilwechsels vergleichen. Nach Erneuerung die neue Übergabe vom Server beziehen, den Geräteprozess beenden und mit dem neuen Profil starten. Die zugehörigen Kennungen erneut vergleichen. |
| Teamgerät erhält keine Freigabe | Am passenden Standort persönliche Zuordnung, Ablauf der Gerätefreigabe und Konto prüfen. Bei einem Zertifikatswechsel ist eine neue Gerätefreigabe nötig. |
| Kontrollstelle bleibt nach der Störung aktiv | Zwei erfolgreiche Prüfungen abwarten. Eine Empfangsbestätigung dokumentiert die Kenntnisnahme. Ein Stopp der Gegenstelle oder ein unterbrochener Netzweg können dieselbe Meldung auslösen. |

## Nachweis und Grenzen

Die [Netztests](../tests/test_netz318.py) verwenden nur vorübergehende Ordner und lokale Adressen. Auf einem Linux-Rechner wurden der Manager, beide Leser, Alarmempfänger und ein eigener Kontrollprozess gestartet. Der Prüfplatz lief mit eigenem Datenordner und kopiertem Prüfprofil auch nach erneutem Start. Teamfreigabe, Standorttrennung, Sperrung, eine nicht zugelassene Quelladresse, vertauschte Zertifikate, eine zusätzlich vertraute fremde Zertifizierungsstelle sowie eine falsche oder verlinkte Serverkennung gehören zu den Prüffällen. Mit `sh linux-python.sh -B -m unittest -v tests.test_netz318` lässt sich die Probe aus dem ShapeMyGym-Ordner wiederholen.

Alle 13 Netztests bestanden unter Linux x64 mit der Paketlaufzeit in 23,231 Sekunden und mit System-Python in 12,981 Sekunden. Dies sind lokale Einzelmessungen. Die gesonderte [Tunnelprobe](../scripts/tunnelprobe316.py) aus 3.16 bestand ebenfalls mit 16 TLS-Anfragen. In einem weiteren Versuch starteten Zentrale und Kontrollstelle als getrennte Programme auf demselben Rechner. Nach einer erzwungenen Erneuerung wies der Server das alte Profil ab. Die beiden neuen verschlüsselten Übergaben wurden übernommen. Erst nach erneuter Freigabe kam das Teamgerät wieder in Nord zum Einsatz. Sued blieb diesem Gerät verwehrt. Dieser Ablauf gelang mit beiden Linux-Laufzeiten.

Für die Abnahme fehlen zwei physisch getrennte Rechner, der vorgesehene Netzweg, das Verhalten der Firewall, Windows 11 sowie Stromausfall und Wiederanlauf unter realen Bedingungen. Im eigenen Testnetz getrennt die Standortverbindung unterbrechen und den Server ausschalten. Jeweils Uhrzeit der Störung, menschliche Rückmeldung, Wiederkehr der Dienste und Entwarnung am unabhängigen Prüfplatz festhalten.
