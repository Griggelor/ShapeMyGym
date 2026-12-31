# Kimaldi Kapri Online · Empfangsprofil CLOUD

> Stand der Version 3.3. [Änderungen und Grenzen ab 3.4](kapri34.md).

**Status vom 27.12.2026.** Der Adapter in `app/kapri_api.py` verarbeitet drei dokumentierte Ereignisse. Eine lokale HTTP-Probe verbindet einen künstlichen Leser mit der echten Zutrittslogik auf einer Wegwerfdatenbank. Hardware, Firmware und die reale Anschlussbelegung des Studios stehen zur Abnahme aus. Der HTTP-Prüfstand bleibt an 127.0.0.1 gebunden. Er wird nur für die Probe geöffnet.

## Was ankommt

Das Terminal initiiert im CLOUD-Modus einen POST an eine konfigurierte Adresse. Die JSON-Nachricht enthält `msgType` und `msgArg`. Die Zuordnung zu einem Studio und einem Leser kommt aus der serverseitigen Konfiguration. Der Adapter prüft dafür die 16-stellige hexadezimale Gerätekennung `sEUI64`, das fest vereinbarte `sToken` und je nach Ereignis die Position. Meldungen abweichender Form, mehrdeutige Zuordnungen oder wiederholte JSON-Schlüssel werden verworfen.

| Ereignis | Verarbeitung |
|---|---|
| `on_uart_receive` | `sPosition` wählt den konfigurierten Leser am Anschluss `main` oder `aux`. `sData` enthält genau einen vollständigen ShapeMyGym-QR-Code, optional mit CR, LF oder CRLF. |
| `on_inout_digital_input_get_echo` | Digitale Zustände in `bDinValueList`. Fünf Wahrheitswerte bei `main`, zwei bei `main_expansion` oder `aux`. Die Bedeutung eines einzelnen Eingangs hängt von der Installation ab. |
| `on_cloud_keep_alive` | Lebenszeichen ohne Besuch oder Zutrittsprüfung. |

Die dokumentierten Telegramme enthalten hier keinen Zeitstempel der Lesung. Der Adapter erfasst die Empfangszeit in UTC. Bei einer verspäteten Meldung oder mehreren Öffnungen kann die Zuordnung zu einem Einlasser unklar bleiben. Das digitale Signal beschreibt einen Zustand. Eine Aussage über die Zahl der Menschen oder deren Identität erfordert weitere Informationen.

## Wiederverwendung

Eine `Terminal`-Konfiguration verbindet einen Standort mit einer EUI64, einem Token und einer Zuordnung für `main` und optional `aux`. Dieselbe Kennung darf nur einmal registriert werden. `Cloud(terminals).decode(raw)` liest UTF-8-JSON und liefert ein internes `Event`. Erst die Verwaltung entscheidet anhand des QR-Codes, der Standortzuordnung und der Berechtigung. Einzelheiten des fachlichen Ablaufs stehen in [Zutritt](access.md).

Die Funktionen `fixture_payload` und `read_fixture` nutzen erfundene 16-stellige Kennungen und öffentliche Testwerte für zwei Geräte pro Standort. Sie dienen nur dem Labor. Der separate Prüfstand `loopback(cloud, receive, path="/kapri")` übergibt die geprüften Ereignisse an einen lokalen Empfänger. Pfad, Größenlimit von 8.192 Byte für das gesamte JSON und HTTP-Fehlercodes sind Festlegungen dieser Probe. Die dokumentierte UART-Grenze von 900 Byte pro Ereignis wird beachtet. Auf mehrere Ereignisse verteilte Inhalte unterstützt das QR-Profil nicht.

Die Testantwort enthält ein leeres `ins_cloud_batch` mit `bReply=false`. Sie bestätigt den Empfang auch bei fachlich verweigertem Eintritt. Die reale Firmware muss die leere Liste am Prüfstand bestätigen. Der Adapter kann keine Relais betätigen. Bei einem Fehler im Empfänger erhält die Gegenstelle HTTP 503 ohne Anwendungsdaten. Der Adapter speichert weder Token noch QR-Inhalt in einem Protokoll.

## Nachweis und offene Prüfungen

`sh linux-python.sh -B -m unittest -v tests.test_kapri_api` prüft elf Fälle. Im HTTP-Durchlauf bleiben die Lebenszeichen und Eingangszustände ohne Buchung. Die Verwaltung verweigert den fremden Standort, lässt den passenden Testbesuch zu und verweigert die Wiederholung am zweiten Anschluss. Die Zehnerkarte in Nord hat anschließend neun Einheiten, die Karte in Sued weiterhin zehn.

Vor dem Einsatz sind das konkrete Modell, Firmwarestand, geschützter HTTPS-Empfang, Gerätegeheimnisse, QR-Datenformat, Netzunterbrechung, Antwortzeiten und Kontaktbelegung am isolierten Prüfstand zu prüfen. Das Handbuch wechselt beim digitalen Eingang zwischen der Schreibweise des JSON-Beispiels und jener der Erläuterung. Der Adapter akzeptiert ausschließlich die Schreibweise des JSON-Beispiels. Das konkrete Gerät muss diese bestätigen.

**Herstellerquelle** [Kimaldi Kapri Online, Installations- und Konfigurationshandbuch v1.05](https://www.kimaldi.com/documentos_kimaldi/Kimaldi/KapriOnline/Kapri-Guide-ES.pdf), Abschnitte 3.2.4 und 3.3 auf S. 27–28, 5.1.31–32 auf S. 68, 6.6.9 auf S. 115, 6.9.2 auf S. 133 sowie 6.11.2–3 auf S. 149–150.
