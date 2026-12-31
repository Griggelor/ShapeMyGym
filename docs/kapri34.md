# Kimaldi Kapri Online · Leser und Kontakte prüfen

**Was wird geprüft?** Ein virtueller Leser sendet 14 lokale HTTP-Anfragen an einen vorübergehend eingerichteten CLOUD-Empfänger. Die Verwaltung prüft gültige, abgelaufene, standortfremde und doppelt gelesene QR-Codes. Am Ende muss die Zehnerkarte des gewählten Teststudios genau neun Besuche und die Karte des Vergleichsstudios zehn Besuche haben. Alle 15 Prüfergebnisse erscheinen einzeln.

## Start

Als Studioleitung oder Technik im Manager **Zutritt → Kapri-Prüfstand** wählen. Die Probe bezieht sich auf den aktiven Standort. Die Leitung kann zwischen Nord und Sued wechseln. Jede Probe legt eine frische temporäre Verwaltung mit erfundenen Daten an und entfernt sie anschließend. Das gilt auch beim Aufruf aus der Spielwelt oder dem Anbietertest.

Für eine Prüfung ohne laufende Oberfläche das vollständige Paket entpacken und den entsprechenden Befehl aus dem Paketordner ausführen.

| Ziel | Windows 11 | Linux x64 |
|---|---|---|
| Beide Studios prüfen | `12_Kapri_Pruefstand.cmd` | `sh linux-python.sh -B scripts/kapri_probe.py` |
| Sued mit JSON-Bericht | `12_Kapri_Pruefstand.cmd --standort Sued --json` | `sh linux-python.sh -B scripts/kapri_probe.py --standort Sued --json` |

Bei Erfolg endet das Skript mit Rückgabewert 0. Die JSON-Ausgabe enthält pro Standort den Status, die Anzahl der HTTP-Anfragen und die einzelnen Ergebnisse. Der aktive Spielstand, die Geschäftsbelege und die Partnerdatenbanken bleiben unverändert. **Kapri-JSON** im virtuellen Leser führt dagegen einen Scan im aktuellen Testbestand aus und kann eine Einheit verbrauchen.

## Nachrichten und Wirkung

Grundlage ist das [Installations- und Konfigurationshandbuch Kapri Online v1.05](https://www.kimaldi.com/documentos_kimaldi/Kimaldi/KapriOnline/Kapri-Guide-ES.pdf) von Kimaldi. Die Abschnitte 3.2.4, 3.3 und 4.11 beschreiben die Kommunikation mit der CLOUD. Die Abschnitte 5.1.31 bis 5.1.33 listen Gerätekennung, Ereignisfilter und Lebenszeichen. Der Empfänger prüft die EUI64 und die feste Geräteanmeldung gegen die registrierte Zuordnung. Der Standort wird ausschließlich aus dieser Zuordnung bestimmt.

| Ereignis im CLOUD-Profil | Geprüfte Wirkung | Abschnitt |
|---|---|---|
| `on_cloud_keep_alive` | Während der Probe fragt der Empfänger Verbindung, UTC und Eingänge ab. | 6.11.3 |
| `on_uart_receive` | Nur ein vollständiger ShapeMyGym-QR-Code an einem registrierten Anschluss führt zur fachlichen Prüfung. | 6.9.2 |
| `on_inout_digital_input_get_echo` | Fünf digitale Werte an `main`, zwei an `main_expansion` bzw. `aux`. | 6.6.9 |
| `on_mifare_track` | Format der Kartenmeldung einschließlich UID-Länge und Blocklänge prüfen. | 6.10.14 |
| `on_ttl_track` | Die Meldung einem Anschluss und dem gemeldeten Clock-and-Data- oder Wiegand-Format zuordnen. | 6.7.1 |
| `on_keyboard_echo` | Ein einzelner Tastendruck. | 6.5.1 |
| `on_fim_finger` | Ausschließlich das synthetische Signal zur Sensorpräsenz, keinerlei biometrische Daten. | 6.8.14 |

Kartendaten und Tasteninhalte werden bei der Prüfung verworfen. Keines dieser Signale erteilt ein Trainingsrecht. Für TTL und DESFire prüft das lokale Profil den Typ und eine nicht leere druckbare Zeichenfolge. Eine Zuordnung realer Karten zu Kunden ist offen. Der Simulator kann die Ereignisfilter und das Leerlaufintervall des virtuellen Lesers setzen. Ein Aufruf von `TestReader.tick` lässt virtuelle Sekunden vergehen. Der Standardlauf überspringt 300 ruhige Sekunden. Das Erzeugen einer zugelassenen Ereignismeldung setzt die Ruhezeit zurück.

## Auswertung im personallosen Studio

1. Der Leser sendet das Lebenszeichen. Der Empfänger antwortet mit `ins_cloud_batch`, `bReply=true` und einer numerischen `sMsgId`. Der Auftrag ist auf drei Abfragen begrenzt. Sie prüfen die Verbindung, die UTC-Gerätezeit und die digitalen Eingänge gemäß den Abschnitten 6.1.1, 6.3.1 und 6.6.8.
2. Der virtuelle Leser sendet ein neues POST mit `ans_cloud_batch`. Die Software prüft Gerät, offene Auftragsnummer, Reihenfolge, Datenfelder und Rückgabecodes. Der Empfang ohne Folgeauftrag wird gemäß Abschnitt 4.11 mit dem JSON-Wert `null` bestätigt. Die frühere [Probe aus 3.3](kapri33.md) ohne Diagnoseoption behält ihr bisheriges Antwortformat.
3. Der Bericht zeigt die Differenz zwischen der gemeldeten Gerätezeit und dem Eingang der Antwort in UTC. Ein positives Vorzeichen bedeutet, dass die Gerätezeit vorausliegt. Übertragung und Rundung auf Sekunden beeinflussen den Wert. Die Frist von fünf Sekunden für offene Aufträge und die Toleranz von fünf Sekunden für die Testuhr sind lokale Prüfvorgaben.
4. Eine gewöhnliche QR-Meldung enthält keinen eigenen Lesezeitpunkt. Für die spätere Zuordnung steht der Empfangszeitpunkt zur Verfügung. Ein Kontaktwechsel allein belegt weder die Personenzahl noch die Identität eines Einlassers. Zeitliche Unklarheiten erfordern eine Prüfung im [Ferndienst](nachtschicht.md). Die isolierte Probe eröffnet keinen Fall und erstellt keine Rechnung.

## Fehler und Grenzen

- HTTP 403 bedeutet hier eine abgewiesene Anmeldung oder einen unzulässigen HTTP-Absender. HTTP 409 kennzeichnet im Test eine veraltete, doppelte oder dem falschen Gerät zugeordnete Rückmeldung. Die Software liefert solche Antworten nicht an die Verwaltung aus.
- Bei einer abweichenden Feldstruktur oder ungültigen Uhrzeit wird die Messung verworfen. Laut Anhang A kennzeichnet `ucRet=0` einen Erfolg. Die Probe behandelt Fehler eines Einzelauftrags ohne zugehörigen Messwert und einen fehlerhaften Gesamtauftrag mit leerer Ergebnisliste. Das tatsächliche Fehlerformat der vorgesehenen Firmware ist zu bestätigen.
- Das Profil nutzt einen zufälligen lokalen Port auf `127.0.0.1`, temporäre Geräteschlüssel und maximal 8.192 Byte je Meldung. Es erteilt keine Relais-, Uhrstell- oder Konfigurationsbefehle. Es enthält keine Geräteverbindung, keine automatische Öffnung im Offlinebetrieb und keinen öffentlich erreichbaren HTTPS-Empfänger.
- Vor der Hardwareabnahme müssen exaktes Modell, Firmware, Netzwerkweg, Geräteanmeldung, eventuelles Anweisungskennwort, Kontaktbelegung, Zeitabweichung, Wiederanlauf und die Nachrichten bei Netzverlust getrennt geprüft werden.

## Automatisierte Nachweise

Die Linux-Prüfung mit `sh linux-python.sh -B -m unittest -v tests.test_kapri_api tests.test_kapri34` umfasst 33 Tests. Dazu gehören unabhängig erstellte Antwortdaten, gleichzeitige Wiederholungen, verspätete Meldungen, Rollen und Standorte sowie die unveränderten Vertrags-, Ticket- und Zutrittsdaten in eigenständiger Verwaltung, lokalem Partnerprofil und gekoppelter Spielwelt.
