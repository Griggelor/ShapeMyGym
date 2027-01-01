# Separates lokales Profil für die Mitglieder-App

Dieses Prüfprofil startet auf Wunsch einen eigenen HTTPS-Dienst für zwei erfundene Mitglieder in Nord und Sued. Eine App kann dort einen Kurs buchen und die Quittung abfragen. Die Anmeldung und die Buchungen gelten nur für diesen Versuch. Beim Schließen entfallen die Testidentitäten und der temporäre Bestand.

Der normale Start der Verwaltung, des Simulators und der App bleibt unverändert. Das Profil nimmt weder deren Datenbankpfade und Zertifikate noch vorhandene Anmeldungen entgegen. Es erzeugt keine Startseite und öffnet keinen Verwaltungsport. Der Listener bindet ausschließlich an `127.0.0.1` auf einem automatisch gewählten Port. Eine Veröffentlichung im Netz ist nicht vorgesehen.

## Profil und Start prüfen

Im Quellprojekt mit Python 3.12 oder 3.13 ausführen. Für die temporären Zertifikate wird das lokale OpenSSL oder die unterstützte portable Windows-Laufzeit benötigt. Der erste Befehl überprüft die Konfiguration und die gegenseitige TLS-Verbindung im Speicher. Er öffnet keinen Port. Der zweite startet und beendet lokale Testinstanzen.

```sh
python -B scripts/mitgliederdienst352.py --check
python -B -m unittest -v tests.test_mitgliederdienst352
```

Eine eigene Konfiguration lässt sich mit `--check --stdin` über die Standardeingabe prüfen. Zulässig ist genau dieses JSON-Objekt mit maximal 4.096 Byte. Die Reihenfolge der Felder ist frei.

```json
{
  "format": "shapemygym.mitgliederdienst/1",
  "service": "members",
  "host": "127.0.0.1",
  "port": 0,
  "identity": "ephemeral-mtls",
  "storage": "temporary-demo",
  "workers": 4,
  "transportTimeoutSeconds": 8,
  "requestBytes": 32768
}
```

Fehlende, doppelte, unbekannte oder abweichende Felder beenden die Prüfung mit Fehlerstatus. Verwaltungs- und Laborprofile scheiden vor der Einrichtung aus. Die JSON-Eingabe erlaubt keinen Serverstart. Der lokale Test ruft dafür `serve(dict(PROFILE))` als Kontextmanager auf. Er stellt dem Testgerät Port, TLS-Kontext und zwei zufällig vergebene Kennwörter im Speicher bereit. Das Prüfprogramm gibt diese Angaben nicht aus.

Für jeden Versuch erstellt der Dienst eine eigene, kurzfristige Zertifizierungsstelle und genau ein Paar aus Server und Testgerät. Die Werkzeuge zur Profilerstellung werden mit dem bestehenden Teamtest geteilt. Das Profil verwendet keine Teamfreigabe. Beide Enden verlangen TLS 1.3 und prüfen ihre Gegenstelle vor dem Start im Speicher. Das Testgerät überprüft die Serveradresse. Fehlt die Identität, entfällt der Start. Es gibt keinen Wechsel auf HTTP.

## Sechs Fachwege

Alle Wege verwenden POST mit JSON nach dem [App-Vertrag](Mitglieder-App.openapi.json). Der Ursprung entspricht dem HTTPS-Dienst. Nach der Anmeldung überträgt das Gerät seine Kennung in `X-Device`. Standort und Mitglied ergeben sich aus der serverseitigen Sitzung.

| Pfad | Funktion |
| --- | --- |
| `/v1/signin` | Persönliche Anmeldung des Testmitglieds |
| `/v1/home` | Eigene Übersicht und Kurse am Standort |
| `/v1/booking` | Kursplatz oder Warteliste buchen und Buchung stornieren |
| `/v1/receipt` | Quittung eines eigenen Vorgangs abfragen |
| `/v1/privacy` | Stand der eigenen Datenschutzanfrage lesen |
| `/v1/logout` | Persönliche App-Sitzung beenden |

Die Auswahl ist ausdrücklich festgelegt. Weitere Wege im allgemeinen App-Vertrag werden nicht automatisch freigeschaltet. Die Tests wiederholen die Buchung mit gleicher Vorgangskennung in beiden Studios und prüfen die Quittungen getrennt. Verwaltung, Labor, Portal-Kopplung, Registrierung und statische Dateien stehen über diesen Dienst nicht bereit.

Gleichzeitig sind höchstens vier aktive Verbindungen zugelassen. Pro Verbindung wird ein Auftrag mit höchstens 32 KiB JSON verarbeitet. Für blockierende Socket-Operationen gelten acht Sekunden. Die [App-Sitzungsgrenzen](AppFreigaben343.md) gelten innerhalb des einzelnen Prozesses. Vor dem Löschen des Testordners beendet das Profil den Listener und wartet auf die laufenden Anfragen.

Im eigenständigen [Mitgliederverbund](Mitgliederverbund359.md) lässt sich zusätzlich der Prozesswechsel mit gemeinsamem Katalog erproben. Das hier beschriebene Einzelprofil behält seine sechs Wege und eigenen flüchtigen Anmeldungen.

## Abnahme vor einem anderen Einsatz

Das lokale Profil ist ein technischer Versuch. Die Kennungen und die Testdaten werden beim Neustart neu erzeugt. Eine dauerhafte Geräteanbindung, der Widerruf zwischen mehreren Instanzen und ein produktiver Zugriff sind offen.

Vor einer Netzfreigabe muss der Betreiber für den konkreten Stand und die Zielumgebung getrennt nachweisen und dokumentieren, wer Server- und Geräteidentitäten ausgibt, erneuert und sperrt, wie die Verwaltungswege getrennt bleiben, welche Verbindungs- und Lastgrenzen gelten und wie die Sperr- und Sitzungsentscheidungen beim Ausfall einer Instanz erhalten bleiben. Erforderlich sind außerdem eine unabhängige Sicherheitsprüfung, ein Wiederanlaufversuch und eine dokumentierte Freigabe mit Datum und Verantwortlichen. Für dieses Profil liegt eine solche Freigabe nicht vor.
