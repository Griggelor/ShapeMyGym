# ShapeMyGym · Lokale Testschnittstelle 1.0

**Zwei Zugänge in 3.2.** Beim [getrennten Start](kopplung32.md) gehen Spielbefehle an den Simulator und Verwaltungsbefehle an den separat gestarteten Manager. Jeder Zugang benötigt seinen eigenen Startschlüssel und seine eigene Sitzung. `link.status` auf dem jeweiligen lokalen Browserzugang gibt die Verbindung und die gemeldeten Versionen aus. Der darin enthaltene Sprunglink ist vertraulich. Der optionale JSON-Testkanal im Spiel ist eine andere Schnittstelle.

Der Testkanal verbindet eigene Prüfprogramme mit einem laufenden Spielstand. Er verwendet dieselben Mitglieder, Verträge, Zahlungen und Zutrittsereignisse wie die über die Spielwelt geöffnete Verwaltung. Ein Versuch kann Karten verbrauchen, Buchungen ändern und Prüfaufgaben auslösen. Nur erfundene Daten verwenden.

## Erster Durchlauf

1. Einen frischen Spielstand öffnen, beispielsweise mit `01_Simulator.cmd --slot 2`. Nord wählen. Den automatischen Besucherbetrieb während der Probe ausgeschaltet lassen.
2. In der Konfiguration den lokalen Testkanal aktivieren. Den Namen `test01` beibehalten, die Einstellungen speichern. Für den Rundgang den normalen Leserbetrieb wählen und vorhandene Alarme klären.
3. Im entpackten Projektordner eine zweite Eingabeaufforderung öffnen. Die Befehle unten nacheinander ausführen. Der Client fragt jedes Mal nach der vollständigen privaten Adresse aus dem Startfenster, einschließlich des Abschnitts hinter `#`. Die Eingabe bleibt beim Tippen unsichtbar.
4. Über **Verwaltung** die beiden Leseereignisse und die verbleibenden neun Einheiten der 10er-Karte prüfen. Nach dem letzten Befehl ist das Mitglied wieder ausgecheckt.
5. Anschließend den Testkanal deaktivieren. Der Spielstand bleibt einschließlich des Verbrauchs gespeichert.

```bat
runtime\python.exe -X utf8 -B scripts\sim_client.py state
runtime\python.exe -X utf8 -B scripts\sim_client.py --request-id probe-nord-01 replay contract_id=4 clock=14:00
runtime\python.exe -X utf8 -B scripts\sim_client.py --request-id probe-nord-01 replay contract_id=4 clock=14:00
runtime\python.exe -X utf8 -B scripts\sim_client.py move member_id=4 zone=cardio
runtime\python.exe -X utf8 -B scripts\sim_client.py exit member_id=4
```

| Aufruf | Erwartung im frischen Spielstand |
|---|---|
| `state` | `inside` ist 0 |
| Erster `replay` | Der Leser bestätigt den ersten Scan. `event.replay.decision` ist `denied`. `inside` ist 1. |
| Zweiter `replay` | `duplicate` ist `true`. Die erste Ereignisnummer bleibt erhalten. Keine weitere Abbuchung. |
| `move` | Der Gast trainiert im Cardiobereich. |
| `exit` | `inside` ist 0. Ein belegter Spind ist wieder frei. |

**Zwei verschiedene Wiederholungen.** `replay` führt zwei echte lokale Leseversuche mit demselben QR innerhalb eines Spielzugs aus. Die identische `request_id` im zweiten Aufruf prüft die erneute Zustellung des gesamten Spielzugs. Die Verwaltung erhält insgesamt zwei Leseereignisse.

Unter Linux `python3 -X utf8 -B scripts/sim_client.py` mit denselben Argumenten verwenden. Für einen zweiten Standort mit dort separat aktiviertem Kanal eignet sich `--site Sued --channel team2-02 state`. Der Client unterstützt ausschließlich lokale Adressen der Form `http://127.0.0.1:<Port>/spiel#<Startschlüssel>`. Bei Skriptbetrieb über eine private Eingabepipe steht die Adresse in Zeile 1 und bei `scan` der Test-QR in Zeile 2. Beides aus Befehlszeilen, Dateien und Protokollen heraushalten.

## Portalcode übernehmen

Im Verwaltungsfenster über **Zutritt** für einen zugelassenen Vertrag einen frischen Testcode erzeugen. Innerhalb von 60 Sekunden in einem zweiten Fenster den folgenden Befehl ausführen und auf Aufforderung zuerst die private Spieladresse, danach den vollständigen QR-Inhalt einfügen.

```bat
runtime\python.exe -X utf8 -B scripts\sim_client.py scan
```

Der Server bestimmt den Vertrag aus dem Ticket. Die Partnerprüfung setzt bei `scan` ein bereits verknüpftes Konto und einen gültigen App-Check-in voraus. Die Angabe einer fremden Vertragsnummer ändert die Zuordnung des Tickets nicht.

## Transport und Sitzung

Die Spielwelt bindet den lokalen HTTP-Server an `127.0.0.1`. Die private Startadresse erlaubt im Demo-Modus auch den Einstieg als Leitung. Nur eigenen Testprogrammen anvertrauen. Der abschaltbare Kanal begrenzt die über seinen Pfad verfügbaren Operationen. Er stellt keine getrennte Benutzerrolle dar. Programme mit Kenntnis des Startschlüssels können auch die interne Demo-API ansprechen.

1. Adresse am Fragment trennen. Als HTTP-Ziel nur `http://127.0.0.1:<Port>` verwenden. Das Fragment bleibt lokal.
2. Alle Anfragen als `POST` mit `Content-Type: application/json`, `Origin: http://127.0.0.1:<Port>`, passendem `Host` und `X-Start: <Startschlüssel>` senden.
3. Über `/api` zuerst `{"op":"info"}` senden und `simulator=true` prüfen. Danach über `/api` mit `{"op":"login","login":"admin"}` eine Testsitzung anfordern.
4. Das zurückgegebene Feld `session` bei weiteren Anfragen unter `X-Session` mitsenden. Die Sitzung läuft nach sechs Stunden ab. Ein Neustart verlangt eine neue Startadresse und Anmeldung.
5. Den aktuellen Kanal am gewählten Standort über `/labor/<Kanalname>` ansprechen. Nur `sim.state` und `sim.action` sind dort verfügbar. Die Konfiguration erfolgt über die Spieloberfläche oder den internen Verwaltungspfad.
6. Im Abschlussblock des Clients über `/api` mit `{"op":"logout"}` abmelden. Die mitgelieferte Klasse `LabClient` übernimmt diese Schritte in einem `with`-Block.

Der lokale Server akzeptiert JSON-Nachrichten bis 1.500.000 Byte. Die Standortangabe `_site` lautet `Nord` oder `Sued`. Bei gesperrtem Kanal, falscher Zuordnung, veralteter Konfiguration oder ungültigen Werten antwortet er mit HTTP 400. HTTP 401 weist auf eine fehlende Sitzung hin, 403 auf abweichende Start- oder Anfragedaten. Eine Datenbankkollision kann HTTP 409 liefern. Eine fachliche Ablehnung nach gültigem Scan hat HTTP 200 und `event.decision="denied"`.

## Nachrichten

**Status lesen**

```json
{"op":"sim.state","_site":"Nord"}
```

Die Antwort enthält den aktuellen Spielstand. `people` enthält eine Zeile pro Vertrag. `people[].id` ist die Vertragsnummer. `member_id` bezeichnet die trainierende Person. Mehrere Verträge können dieselbe Person betreffen. `balance` ist der Saldo des Erstbelegs in Cent. `visits=-1` steht für eine Mitgliedschaft ohne Kartenlimit, `proof` für einen gültigen lokalen App-Nachweis. `pending` nennt einen offenen Zutrittsfall am Vertrag. `courses[].bookings` enthält Mitgliedsnummern in Reihenfolge, die ersten `capacity` sind gebucht.

`inside` beschreibt die tatsächlich eingecheckten Personen einschließlich Raum und Spind. `events` liefert die letzten 150 Spielereignisse, neueste zuerst. `seq` zählt Spielereignisse pro Standort. `stats.granted` zählt positive Leserentscheidungen, auch bei fehlendem Kontakt. `inside` wächst erst nach bestätigter Öffnung. Zur Anzeige des Gerätemodells dienen `door`, `config` und `revision`. Der Client fasst die Antwort zusammen und gibt für `inside` nur die Anzahl aus.

**Spielzug ausführen**

```json
{
  "op": "sim.action",
  "_site": "Nord",
  "request_id": "probe-nord-01",
  "action": "replay",
  "params": {"contract_id": 4, "clock": "14:00"}
}
```

Jeder neue Spielzug erhält eine neue `request_id` mit 12 bis 64 ASCII-Buchstaben, Ziffern, Bindestrichen oder Unterstrichen. Nach Verbindungsabbruch mit derselben Kennung, Aktion und denselben Parametern erneut anfragen. Der Wiederholschutz gilt je Spielstand und Standort auch über Neustarts und Kanalwechsel hinweg. Eine andere Aktion oder ein abweichender Inhalt mit derselben Kennung wird abgewiesen. Der Beispielclient schreibt die Kennung vor dem Senden auf die Fehlerausgabe.

Die Antwort enthält `event`, `state` und `duplicate`. Eine Wiederholung enthält das ursprüngliche Ereignis und den aktuellen Stand. `event.event_id` verweist bei Scans auf das Zutrittsprotokoll am Standort `event_site`. Bei einer Ablehnung vor der QR-Ausgabe bleibt die Nummer leer. `event.pending=1` fordert Klärung. `allowed` wird nur bei positiver Entscheidung mit beobachteter Öffnung wahr. Bei Zahlungen ist das Feld `status` maßgeblich. `decision="ok"` bedeutet hier, dass der Testvorgang bearbeitet wurde. Der einzelne Zahlungsausgang kann beispielsweise `failed` sein.

## Aktionen und Felder von `params`

| Aktion | Eingabe und Wirkung |
|---|---|
| `new` | Optional `name` und `kind`. Erstellt ein synthetisches Mitglied mit der neuesten aktiven Tarifversion. Standard `monthly`. Weitere Arten sind `flex`, `u18`, `ten`, `day`, `week`, `epassi`, `wellpass`. |
| `visit`, `replay`, `expired`, `foreign` | `contract_id`. Frisches Ticket, Doppelscan, gealtertes Testticket oder Lesung am anderen Teststandort. Bei `foreign` steht der Lesereintrag am anderen Standort. Die Trainingsdaten bleiben am ursprünglichen Standort. |
| `scan` | `qr` als vollständiger Testcode aus der Verwaltung. Beim CLI nur über die private Eingabe. |
| `link`, `checkin` | `contract_id` für Firmenfitness. Testverknüpfung oder zehn Minuten gültiger App-Nachweis. |
| `resolve` | `contract_id`, `resolution` als `used` oder `failed`. Nach Möglichkeit zusätzlich `event_id` zur Prüfung des konkreten Vorgangs senden. Beim Offenalarm zuerst `close` und dann `used`. |
| `pay` | `contract_id` und optional `amount` als positive ganze Cent. Standard ist der offene Betrag des Erstbelegs. |
| `confirm`, `fail` | `contract_id`. Aktuellen offenen oder unklaren Zahlungsversuch bestätigen oder abschließen. |
| `refund`, `clear_payment` | `contract_id`. Letzte gebuchte Zahlung auf dem Erstbeleg zurückgeben, bei SEPA Rücklastschrift. Einen entstandenen Prüfvermerk nach Sichtung mit `clear_payment` freigeben. |
| `book`, `unbook` | `contract_id` und optional `course_id`. Ohne Angabe gilt der nächste verfügbare Termin. Eine Person hat pro Kurs nur eine Buchung. |
| `move` | `member_id` eines eingecheckten Gasts und `zone` aus `desk`, `cardio`, `weights`, `course`, `lockers`. |
| `locker`, `exit` | `member_id`. Spind belegen oder zurückgeben bzw. auschecken. `exit` ohne Mitglied simuliert einen reinen Ausgangszyklus. |
| `hold`, `close`, `advance` | Tür offen halten, schließen oder den Meldezeitgeber mit `seconds` um 1 bis 3.600 Sekunden vorstellen. |
| `emergency`, `release`, `fire`, `clear_fire`, `reset` | Nottaste betätigen, entriegeln, Brandmeldung setzen, aufheben und Sperre zurückstellen. Alle Aktionen betreffen das vereinfachte Modell. |
| `power_off`, `psu_off`, `relay_off`, `bond_off`, `sensor_off`, `wifi_off` | Versorgung, Netzteil, Relais, Haftkontakt, Meldekontakt oder Meldeweg im Modell stören. Wiederherstellung jeweils mit `_on` statt `_off`. |

Bei den fünf Leseraktionen überschreiben `clock` und `scenario` optional die eingestellte Tarifzeit und Störung für genau einen Spielzug. Die Uhrzeit ändert weder das Berliner Vertragsdatum noch die Frist der Einmalcodes oder den 10-Sekunden-Schutz gegen mehrfachen Einlass. Ein offener Vorgang kann weitere Eintritte bis zur Klärung blockieren.

## Konfiguration und Grenzen

Die Spieloberfläche schreibt Änderungen über den internen Pfad `/api`. Dort akzeptiert `sim.config` eine Teilmenge von `config` sowie die zuletzt gelesene `revision`. Für konkurrierende Fenster die Revision immer mitsenden. Bei Konflikt den Stand neu lesen und die beabsichtigte Änderung erneut prüfen. Der Testkanal selbst kann seine Freigabe und Zuordnung nicht ändern.

| Feld | Auswahl, Einheit oder Grenzwert |
|---|---|
| `bridge`, `channel` | Anfangs aus. Name aus 3 bis 30 Kleinbuchstaben, Zahlen und Bindestrichen. Anfangswert `test01`. |
| `reader`, `protocol`, `alias` | `Eingang` oder `Zweitleser`, `kapri` oder `qr`. Der Anzeigename ändert keine Geräteidentität. |
| `clock`, `scenario` | Tarifprobe von `00:00` bis `23:59`. Normalbetrieb, `offline`, `stuck`, `no_contact`, `open_alarm` oder eine Partnerstörung. Der Schlüssel für Normalbetrieb lautet `normal`. |
| `autoCheckin` | Bei automatischem Besuch und Doppelscan die fiktive Verknüpfung und einen App-Nachweis vorbereiten. |
| `epassi`, `wellpass` | Separate Antworten bei globalem Normalbetrieb. `normal`, `lost`, `late`, `malformed`, `interrupted`, `denied`, `wrong_site`, `wrong_account` oder `wrong_net`. |
| `payment`, `method` | `paid`, `failed`, `pending` oder `unknown`. Wahlweise `card` oder `paypal`. Mandat und SEPA-Testlauf über die Verwaltung vorbereiten. |
| `capacity`, `lockerCount` | Jeweils 1 bis 500. Belegte Plätze und vergebene Spindnummern begrenzen das Verkleinern. |
| `doorType`, `alarmSeconds` | `Bestand`, `827HA` oder `828`. Schwelle 1 bis 600 Sekunden, voreingestellt 90 Sekunden. |
| `remote`, `monitorBackup` | Lokale Testmeldung und simulierte Ersatzversorgung des Meldewegs. Eine überfällige Meldung wird bei der nächsten Statusabfrage oder Aktion ausgewertet. |
| `interval`, `pollMs` | Altes Intervall der Version 1 bleibt beim Import lesbar, ist im Spielmodus wirkungslos. Oberflächenabfrage von 1.000 bis 30.000 Millisekunden. |

Die simulierten Schnittstellen führen keine Echtzahlungen, externen Partner-Check-ins, Fernmeldungen oder physischen Türbefehle aus. Das Türmodell beschreibt Testzustände. Eine Hardware- oder Sicherheitsabnahme ist damit nicht möglich.

## Reproduzierbare Prüfung

```bat
runtime\python.exe -X utf8 -B -m unittest tests.test_sim_actions tests.test_simulator -v
```

Die Tests verwenden temporäre Datenbanken, den lokalen HTTP-Server und den Beispielclient als getrennten Prozess. Sie prüfen unter anderem doppelte und gleichzeitige Anfragen, Kanalwechsel, gesperrte Rollen, Alarmschwellen, die QR-Übernahme und den Übergang zwischen Verwaltung und Spielwelt. Sie verändern keinen gespeicherten Spielstand.

## Spieluhr und Ablaufprotokoll

Version 3 ergänzt `sim.life` für die [Schichtbefehle](leben.md), `sim.play` mit `cmd=replay` zum Abgleich und die Spielregel `webhook` mit `normal`, `late`, `lost` oder `duplicate`. Die Antwort enthält danach `game.replay` mit `checked`, `booked` und `pending`. Die physische Belegung steht unter `life.physical`. Den technischen Ablauf erklärt [Drei Anwendungen](labor3.md).

Nur der Leitungszugang im Simulator kann über den internen Pfad `/api` den Spielmodus steuern. Die Anforderungen an Startschlüssel, Sitzung, JSON und Origin bleiben gleich. Der optionale Laborpfad ist auf die bisherigen zwei Aktionen begrenzt. Die gekoppelten Managementfunktionen verbleiben unter `/api`. Produktive Zieladressen sind in dieser Auslieferung gesperrt.

Jede der folgenden Zeilen ist ein eigener JSON-Request. Für jede neue Steueraktion eine neue Vorgangskennung wählen. Bei einer fehlenden Antwort dieselbe Kennung und denselben Inhalt erneut senden. Damit wird ein bereits ausgeführter Sprung nicht wiederholt. Der aktuelle Stand kommt als Antwort zurück.

```json
{"op":"sim.play","_site":"Nord","cmd":"settings","request_id":"beispiel-0001","settings":{"visits":20,"speed":15,"returnRate":15,"incidentRate":5,"seed":42,"pilot":true,"discrepancy":true}}
{"op":"sim.play","_site":"Nord","cmd":"start","request_id":"beispiel-0002"}
{"op":"sim.play","_site":"Nord","cmd":"pause","request_id":"beispiel-0003"}
{"op":"sim.play","_site":"Nord","cmd":"advance","request_id":"beispiel-0004","minutes":1440}
{"op":"sim.trace","_site":"Nord"}
```

Die zulässigen Geschwindigkeiten sind 1, 5, 15 und 60 Spielminuten pro Takt. Der Aufruf `advance` akzeptiert 1 bis 10.080 Minuten. Ganze Tage werden in Berliner Ortszeit berechnet, andere Abstände in verstrichenen Minuten. Für die Mischungsgewichte ein vollständiges Feld `mix` wie in den vier Dateien im Ordner Profile übergeben. Die restlichen Einstellungen können einzeln geändert werden. `sim.state` enthält den Abschnitt `game` mit Zeit, Status, Kennzahlen und den letzten 80 Abläufen. `sim.trace` liefert Standort, Obergrenze, laufende Nummer und bis zu 3.000 Einträge. Die Felder `at` und `utc` bezeichnen lokale Spielzeit und tatsächliche UTC-Protokollzeit. Die Spieluhr kann andere Kalendertage anzeigen als die technische Diagnose.

## Ferndienst ab 3.1

Nur innerhalb eines angemeldeten Laborleitungszugangs über `POST /api`. Der Zusatzkanal für Geräte hat keine Berechtigung für `sim.life` oder Rechnungen. Jeder schreibende Befehl erhält eine neue Vorgangskennung. Für eine technische Wiederholung muss der vollständige Auftrag identisch bleiben. Eine neue Probe kann einen weiteren Kartenbesuch verbrauchen.

```json
{"op":"sim.life","_site":"Nord","cmd":"settings","request_id":"nacht-regeln-001","settings":{"unstaffed":true,"detection":"video","signal":"normal","window":45,"followRate":5}}
```

```json
{"op":"sim.life","_site":"Nord","cmd":"passage","request_id":"nacht-besuch-001","contract_id":1}
```

`detection` akzeptiert `witness`, `sensor` und `video`. Das technische Signal `signal` ist `normal`, `missed`, `uncertain`, `late` oder `offline`. Das beidseitige Zeitfenster `window` beträgt 1 bis 300 Sekunden. Die Mitgehquote `followRate` liegt zwischen 0 und 100 und greift bei aktiver Schichtautomatik nach einer erfolgreichen automatischen Ankunft. Die Probe `false_alarm` erzeugt einen Hinweis ohne zusätzlichen Besucher bei Sensor oder Video. `inspect` löst im Ferndienst einen Gästehinweis für die noch unentdeckten Personen aus. Unter `life.reports` stehen die letzten 20 Meldungen des Standorts. Der Schlüssel `incident_id` entspricht dem Fall in der Verwaltung. Bei einem Kameratest fließen ausschließlich synthetische Zählerwerte.

Die [Fallaktionen](faelle.md) unterliegen separaten Rollen- und Versionsprüfungen. Die internen Nachrichten an den Messdienst und an den Eingang der Fallverwaltung sind keine öffentlichen Befehle. Die [lokale OpenAPI-Datei](Partner-Labor.openapi.json) dokumentiert die nachgebildeten HTTP-Teilprofile und die interne Durchgangsprobe.
