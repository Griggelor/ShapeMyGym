# Einen neuen Manager am selben Simulator prüfen

**Beispiel aus Version 3.3.** Die Proben mit Simulator 3.2.0 und Manager 0.3.0 sowie mit Simulator 3.3.0 und Manager 0.2.0 bestanden jeweils 9 von 9 Vergleichswerten und 80 von 80 Standortläufen. Externe Anbieter werden im Generationstest nie gestartet.

Der Generationstest prüft zwei Dinge. Kann eine neu gestartete Verwaltung die laufende Arbeit übernehmen? Liefert sie bei denselben Eingaben dieselben fachlichen Ergebnisse wie die bisherige Version? Beide Fragen werden getrennt geprüft. Der Ablauf startet Konsolenprozesse mit eigenen HTTP-Adressen und spricht ausschließlich deren lokale Schnittstellen an. Er öffnet keinen Browser und verwendet keinen vorhandenen Spielstand.

## So startest du den Vergleich

**Windows 11 x64.** Für eine Wiederholungsprobe im entpackten Ordner `ShapeMyGym` auf **10_Generationstest.cmd** doppelklicken. Zum Vergleich mit einem anderen Manager dessen entpackten Ordner mit `studio.py` auf diese Startdatei ziehen. In PowerShell kannst du stattdessen den Befehl für einen JSON-Bericht verwenden.

```powershell
.\runtime\python.exe -X utf8 -B scripts\generationstest.py --manager "D:\Test\NeuerManager\ShapeMyGym" --json
```

**Linux x64.** Im Ordner der Referenzversion ausführen.

```sh
sh linux-python.sh -B scripts/generationstest.py
sh linux-python.sh -B scripts/generationstest.py --manager "../NeuerManager/ShapeMyGym" --json
```

Nur eine vertrauenswürdige lokale Testinstallation auswählen. Der Befehl startet Programmcode und die verfügbare Laufzeit des ausgewählten Ordners. Der Kandidat muss die getrennte Betriebsart `--lab-manager`, den Teststart ohne Browser, das Beenden über die Standardeingabe und die Schnittstelle 1 unterstützen. Das separate Originalpaket 0.1.1 gehört zu einer älteren Architektur.

Ohne `--manager` starten beide Manager aus demselben Paket. Dies prüft eine erneute Verbindung und die Wiederholbarkeit. Zwei tatsächlich verschiedene Versionen werden erst mit einem entsprechend anderen Kandidaten verglichen. Das Feld `externalPackage` beschreibt einen anderen Installationspfad. Die beiden gemeldeten Versionsnummern stehen daneben. Eine Versionsnummer ist kein Nachweis für eine bestimmte Implementierung.

## Was während des Tests geschieht

1. Ein frischer temporärer Spielstand mit beiden Studios wird eingerichtet und geschlossen. Der Test kopiert die drei geschlossenen Datenbanken für zwei unabhängige Durchläufe. Die Verbindungsdatei wird für jeden Start neu erzeugt.
2. In Nord stellt der Referenzmanager einen QR-Code für die 10er-Karte aus. Der virtuelle Leser löst ihn ein. Die identische Auftragswiederholung darf kein Guthaben verbrauchen, ein neuer Scan desselben Codes wird abgelehnt. Ein Besuch vor der Erstzahlung scheitert. Epassi und Wellpass bestätigen je einen Besuch über die Testdienste.
3. Ein weiterer Gast lässt eine zweite Person mitgehen. Die Verwaltung erhält das simulierte Videosignal, fordert Auskunft an und verarbeitet die verweigerte Auskunft. Der Prüfclient bestätigt ausdrücklich eine Nachberechnung mit fiktiven Daten. Eine wiederholte Freigabe darf keinen zweiten Beleg anlegen. Nach einem Spieltag muss ein Mahnentwurf über 9,90 € bestehen. Am zweiten Standort darf kein fremder Fall auftauchen.
4. Eine andere Testzahlung über 44,90 € bleibt wegen der ausgebliebenen Bestätigung offen. Die Spieluhr läuft, der erste Manager beendet sich regulär. Der Simulator bleibt gestartet, wartet auf eine neue Verbindung und darf weder fortschreiten noch Spielzüge annehmen.
5. Der Kandidat verbindet sich mit diesem noch laufenden Simulator. Uhrzeit, Zutrittsfall und Saldo müssen erhalten bleiben. Beim Abgleich der offenen Zahlung wird genau eine Zahlung übernommen, beim zweiten Abgleich keine. Der neue Manager bezahlt die nachberechnete Tageskarte im Testnetz. Die Spielwelt muss den geänderten Belegstatus sehen.
6. In einer zweiten Instanz desselben Simulators erhält der Kandidat die unberührte Kopie des Ausgangsstands. Nun werden die Schritte bis zur ausbleibenden Zahlungsbestätigung mit denselben Aufträgen wiederholt. Verglichen werden neun Werte. Dazu zählen Öffnungen, Partnerbesuche, Kartenrest, Belegung, Fallzahl, Tageskartenbetrag, Mahnentwurf, unbestätigter Zahlungsbetrag und Gesamtsaldo. Geldbeträge stehen in Cent.

Für die neun Vergleichswerte startet der frische Testbestand am 27. Dezember 2026 mit einer festen Folge von Spielzeitsprüngen. Nur beim Anlegen des Ausgangsstands bekommt der Simulator die Option `--lab-date 2026-12-27`. Die Kopien übernehmen die gespeicherte Spielzeit. Bei der Vergleichsprobe bleiben Zeitausgabe, Portnummern, Sitzungsschlüssel und individuelle Vorgangsnummern außen vor. Einschließlich der getrennten Arbeitsordner werden alle temporären Daten bei regulärem Testende gelöscht.

## Zusätzlich 80 Fälle am gewählten Manager prüfen

Unter Windows akzeptiert der Starter auch `10_Generationstest.cmd --katalog` oder `10_Generationstest.cmd --katalog --manager "D:\Test\NeuerManager\ShapeMyGym"` in der Eingabeaufforderung.

Mit `--katalog` folgt nach dem erfolgreichen Vergleich eine weitere temporäre Instanz mit eigener Verbindung zum Kandidaten. Der Test fragt über `sim.catalog` die 40 Fallkennungen ab und führt über `sim.case` alle Fälle zuerst in Nord und danach in Sued aus. Jeder Fall verwendet eigene Testdaten. Die [Fallbeschreibungen](sim_cases.md) erläutern die fachlichen Erwartungen.

**PowerShell**

```powershell
.\runtime\python.exe -X utf8 -B scripts\generationstest.py --manager "D:\Test\NeuerManager\ShapeMyGym" --katalog --json
```

**Linux**

```sh
sh linux-python.sh -B scripts/generationstest.py --manager "../NeuerManager/ShapeMyGym" --katalog --json
```

Jede Antwort muss die angeforderte Fallkennung und den Standort bestätigen. Manager-Version und Verbindungsnummer müssen mit `link.status` übereinstimmen. Der Test kontrolliert das Ergebnis jedes Falls und aller Einzelschritte. Pro Standort müssen 40 Fälle mit insgesamt 180 Schritten bestehen. Ohne `--katalog` bleibt es beim Managerwechsel und den neun Vergleichswerten.

Im erfolgreichen JSON-Bericht stehen unter `catalog` die Werte `total = 80`, `passed = 80`, `checks = 360` und eine leere Liste `failures`. Bei einem fehlgeschlagenen Fall erscheinen dort nur Fallkennung, Standort, Anzahl ausgeführter Schritte und `linkMismatch`. Die Zahl 1 bedeutet, dass die Zuordnung zur verbundenen Manager-Version oder Generation fehlte oder abwich. Der Prüfclient führt nach einem fachlichen Fehler auch die übrigen Fälle aus.

## Ergebnis für Entwicklung und Automatisierung

Mit `--json` schreibt das Skript einen Bericht auf die Standardausgabe. `passed` muss wahr sein und der Prozess mit Code 0 enden. Bei einem Fehler endet der Befehl mit Code 1, `phase` und `error` grenzen die betroffene Stelle ein. Fehlerhafte Aufrufparameter meldet die Kommandozeile mit Code 2. `differences` nennt abweichende Felder, sofern beide fachlichen Durchläufe abgeschlossen wurden. Unter `handover` stehen die Prüfungen beim Managerwechsel. Bei einem vorzeitigen Abbruch können spätere Abschnitte fehlen.

Der Bericht enthält weder Namen, Codes der Zutrittskarten, Dateipfade noch Startadressen. Die Probe prüft den Laborvertrag und ausgewählte Geschäftsregeln. Geänderte Produktanforderungen, neue Datenbankformate, echte Partner und die grafische Bedienung benötigen eigene Abnahmetests. Die beteiligten Programme laufen auf demselben vertrauenswürdigen Rechner.

## Kontrollproben der Version 3.2

In einer lokalen Prüfumgebung unter Linux x64 mit der beiliegenden Python-Laufzeit 3.13.5 ergaben sich folgende Resultate. Die Varianten lagen jeweils in temporären Kopien. Sie sind keine weiteren Produktversionen.

| Probe | Ergebnis |
| --- | --- |
| Referenz und zweiter Start desselben Managers 0.2.0 | Neun gleiche Vergleichswerte. Managerwechsel und Zahlungsabgleich erfolgreich. |
| Separate Paketkopie mit geänderter Versionsmeldung 0.2.1-qa | Neun gleiche Werte. 80 von 80 Fällen mit 360 Schritten bestanden. Jeder Fall bestätigte die erwartete Version und Verbindungsnummer. |
| Nur der Kandidat ließ im Test um 05:59 Uhr den Jugendtarif zu früh zu | Alle neun Standardwerte stimmten überein. Mit `--katalog` scheiterte genau der Fall `u18` an beiden Standorten im ersten Schritt. 78 von 80 Fällen bestanden, 354 Schritte wurden ausgeführt. Der Prozess endete mit Code 1. |
| Kandidat mit absichtlich abweichender Protokollversion 2 | Anschluss abgelehnt. Der Generationstest meldete den Fehler beim Managerwechsel. |
| Kandidat mit absichtlich um einen Cent erhöhter Saldenanzeige | Der Test scheiterte mit Code 1 und markierte genau das Feld `openCent`. 6.470 Cent der Referenz standen 6.471 Cent im Kandidaten gegenüber. Die Buchungen selbst blieben gleich. |

Diese Ergebnisse belegen den getesteten Versionswechsel und die Erkennung der eingebauten Abweichung. Sie ersetzen keine Probe mit einer künftigen, fachlich weiterentwickelten Manager-Version. Ein nativer Windows-Test steht noch aus.
