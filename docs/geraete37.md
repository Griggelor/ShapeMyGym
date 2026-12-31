# Geräteakten und Prüfberichte

**Manager 0.6.0** · Dieser Bereich ergänzt das [Geräteverzeichnis und den Kalender](betrieb36.md) in der Verwaltung. Leitung und Technik können ein Gerät dokumentieren, Zuständigkeiten vergeben, Ergebnisse festhalten und die bisherigen Berichte nachlesen. Alle Eingaben bleiben am gewählten Standort. Für dieses Paket ausschließlich fiktive Daten verwenden.

## Ein Ergometer vom ersten Termin bis zum Bericht begleiten

1. **Studiobetrieb → Geräte** öffnen. Bei gekoppelter Geräteübertragung das vorhandene Ergometer wählen. Im eigenständigen Manager lässt sich ein Gerät mit einer eindeutigen Kennung erfassen. Die Kennung muss zur jeweiligen Meldequelle passen.
2. **Akte anlegen** wählen. Trage beispielsweise Seriennummer `EG-8021`, Verantwortlichkeit „Team Technik“ und Dienstleister „Nord Service“ ein. Hinweise wie „Ergometer am Fenster im Obergeschoss“ helfen bei der Zuordnung vor Ort.
3. Am Gerät **Termin** wählen. Art, Bezeichnung, Fälligkeit, Rhythmus, Verantwortlichkeit und Vorlauf festlegen. Ein Vorlauf von sieben Tagen ist ein Beispiel für die Anzeige. Der Betreiber legt die Fristen selbst fest. Beim Anlegen mit Gerätebezug schlägt die Oberfläche die Zuständigkeit aus der Akte vor.
4. Im **Kalender** den Hinweis oberhalb des Monatsrasters öffnen. Er führt zur Liste aller Termine im Vorlauf, am heutigen Tag und mit überschrittener Frist. Die erste Zeile nennt den frühesten offenen Termin und die zugeordnete Person oder Gruppe. In der Terminansicht kann die Leitung oder Technik **Zuständigkeit & Vorlauf** auch für eine laufende Serie ändern.
5. Nach Durchführung den Termin öffnen, Ergebnis auswählen, die ausführende Person oder Firma, gegebenenfalls die Kosten und die Arbeiten angeben. Prüfe Seriennummer und Datum, bevor du den Abschluss bestätigst. Beispielsweise ergeben „Ohne Befund“, „Nord Service“, `125,50` und „Lager kontrolliert und Probelauf abgeschlossen“ einen Bericht mit 12.550 Cent Kosten.
6. Unter **Geräte → Berichte & Verlauf** den Eintrag erneut aufrufen. Der Kalender führt ihn am tatsächlichen Abschlusstag. Die nächste Fälligkeit einer Serie berechnet sich nach dem ursprünglichen Rhythmus.

### Was die drei Ergebnisse auslösen

| Ergebnis | Folge |
|---|---|
| Ohne Befund | Bericht wird abgelegt. Eine bereits bestehende Gerätesperre bleibt wirksam. |
| Mit Hinweis | Bericht mit dem genannten Hinweis. Der Vorgang selbst eröffnet keinen Prüfauftrag. Nacharbeiten bei Bedarf als separaten Termin planen. |
| Mangel festgestellt | Bei einem Gerät werden technische Sperre und Prüfaufgabe ausgelöst. Ist bereits eine Prüfaufgabe für das Gerät offen, bleibt es bei diesem Auftrag. Ohne Gerätebezug entsteht ein Prüfauftrag für das Studio. |

Ein dokumentierter Termin zählt unabhängig vom Befund als durchgeführt. Für einen Mangel bleibt der technische Auftrag offen. Bei aktiver Geräteverbindung folgt die Studiokarte der Sperre auch dann, wenn der Gerätesensor selbst noch „bereit“ meldet. Rückmeldung nach einer Reparatur und betriebliche Freigabe bleiben getrennt. Nur die bestätigte Freigabe durch Leitung oder Technik hebt eine Sperre auf. Der Vorgang dokumentiert die Arbeit und schaltet keine reale Maschine ab.

## Vorlauf und Verantwortlichkeit

Der Vorlauf ist eine ganze Zahl zwischen 0 und 365 Tagen. Bei einer Fälligkeit am 31. Dezember und einem Vorlauf von vier Tagen erscheint der Termin ab dem 27. Dezember in der Fristenliste. Am 31. Dezember ist er heute fällig, ab dem 1. Januar überfällig. Die Berechnung verwendet Kalendertage in Berlin. Die Liste richtet sich immer nach dem aktuellen Betriebstag, auch beim Blättern zwischen Monaten. Der Monatsplan und die Folgetermin-Vorschau bleiben davon getrennt.

Die Zuständigkeit ist ein beschreibender Eintrag. Sie kann ein Team, eine beauftragte Firma oder eine Person benennen. Sie ändert keine Zugriffsrechte. Für einen offenen Plan kann sie zusammen mit dem Vorlauf neu gesetzt werden. Eine geänderte Geräteakte überschreibt keine bereits vergebenen Termine. Der Hinweis im Kalender verschickt keine Nachricht an Dritte. Automatische Benachrichtigungen, Vertretungsregeln und externe Auftragsvergabe bleiben offen.

## Gerätewechsel und Nachweise

Die Gerätekennung bezeichnet einen Inventarplatz am Standort. Die Seriennummer identifiziert das dort eingetragene Gerät. Eine aktuell verwendete Seriennummer darf am selben Standort nicht doppelt vergeben werden. Groß- und Kleinschreibung werden beim Vergleich der Seriennummer ignoriert. Für die Änderung einer Seriennummer ist eine Begründung erforderlich.

- Beim Tausch bleiben offene Termine und Sperren an der Kennung bestehen. Die Verantwortlichen prüfen, ob sie für das Ersatzgerät passen, und korrigieren oder beenden sie gegebenenfalls.
- Ein Prüfbericht hält unter anderem Seriennummer, Aktenversion, Dienstleister, Verantwortlichkeit und Kosten zum Zeitpunkt des Abschlusses fest. Spätere Änderungen schreiben diesen Stand nicht um.
- Der Verlauf am Gerät zeigt Aktenversionen, Neuzuweisungen, Prüfberichte und Stornierungen. **Ältere Einträge laden** ruft jeweils bis zu 20 weitere Datensätze ab. Zustandsmeldungen und Freigaben stehen separat am Gerät.
- **Kosten leer** bedeutet unbekannt. **0,00 €** bedeutet ausdrücklich kostenfrei. Der Manager erfasst die Beträge als ganze Cent. Sie fließen in die Kostenauswertung ein. Eine Mitgliederrechnung, eine Überweisung oder eine Buchung im Zahlungsjournal entsteht daraus nicht.

## Zugriffsgrenzen und Übernahme

Leitung und Technik können Akten und Berichte bearbeiten oder lesen. Der Service kann weiterhin einen Zustand melden und den Kalender nutzen. Akten, Seriennummern, Dienstleister, Ausführende und Beträge werden für diese Rolle aus den dafür vorgesehenen Feldern der Betriebsansicht entfernt. Freitexte zu Arbeiten und Zuständen sind im Betrieb weiterhin sichtbar. Vertrauliche Informationen gehören nicht in diese Felder. Für die Geräteverbindung enthält `ops.devices` weiterhin nur die bisher freigegebene Projektion. Die Rollen Mitglied und Finanzen erhalten über diese Vorgänge keinen zusätzlichen Zugriff.

Die Datensätze verwenden weiterhin den Manager-Speicher `ops.v1.`. Es gibt keine Änderung der SQLite-Tabellen. Alte Geräte beginnen ohne Akte. Frühere Pläne werden mit null Tagen Vorlauf und ohne benannte Zuständigkeit gelesen. Ein älterer Abschluss ohne strukturiertes Ergebnis ist ein Vermerk ohne Einstufung. Daraus wird weder eine bestandene Prüfung noch ein Kostenwert abgeleitet. Zur Übernahme vorher die [Sicherung](sicherung.md) beachten. Die Funktion ersetzt keine externe Dokumentenablage, keine signierten Nachweise und keine Ermittlung gerätespezifischer Pflichten.

## Fachschnittstelle und Prüfungen

Alle Aufrufe verwenden die authentifizierte Manager-Sitzung, die Standortauswahl `_site` und für schreibende Aufträge eine eigene `request_id`. Bei unveränderter Wiederholung wird die gespeicherte Quittung geliefert. Geänderte Angaben mit derselben Auftragskennung werden abgelehnt.

| Vorgang | Felder |
|---|---|
| `ops.asset` | `code`, `revision` der Geräteakte, `serial`, `responsible`, optional `contractor`, `note` und `reason`. Bei einem Seriennummernwechsel ist `reason` erforderlich. Bei Neuanlage ist die Revision 0. |
| `ops.dossier` | `code` und optional `before` aus der vorherigen Antwort. Nur lesend, ohne `request_id`. Liefert den aktuellen Aktenstand, `records` und gegebenenfalls die nächste Seitengrenze. |
| `ops.plan` | Die bisherigen Felder plus optional `responsible` und `leadDays`. |
| `ops.assign` | `id`, `revision` des Plans, `responsible` und `leadDays`. Schreibt eine neue Planversion und behält die bisherige Fälligkeit bei. |
| `ops.complete` | `id`, `revision` des Plans, `note`. Für einen strukturierten Bericht zusätzlich `result` aus `passed`, `advisory` oder `failed`, `performedBy` und bei vorhandener Akte `assetRevision`. Optional `costCent` als ganze Zahl von 0 bis 9.999.999 oder `null`. |

Geräteakte, Zustand und Termin besitzen getrennte Versionsnummern. Ein neuer Sensorwert verwirft keine Aktenänderung. Eine geänderte Aktenversion verhindert einen veralteten strukturierten Bericht. Bei einer geänderten Planversion muss der Termin vor der Bearbeitung erneut geöffnet werden. Der Abschluss schreibt den Bericht, die nächste Fälligkeit und gegebenenfalls die Gerätesperre samt Prüfaufgabe in derselben Manager-Transaktion.

```sh
sh linux-python.sh -B -m unittest -v tests.test_assets37 tests.test_operations36
sh linux-python.sh -B tests/browser/run.py --operations
```

Die zwölf zusätzlichen Fachtests prüfen unter anderem Dubletten, gleichzeitige Aufträge, Seriennummernwechsel, Standort und Rollen, Sicherung und Wiederanlauf, Kalendergrenzen, fehlende und kostenlose Beträge sowie die Rückwirkung eines Mangels auf das Training. Die Browserprobe enthält Aktenanlage, neue Zuständigkeit, Kosten in deutscher Schreibweise und den Aufruf des Verlaufs.
