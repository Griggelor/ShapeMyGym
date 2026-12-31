# Reparaturauftrag und Abnahme

**Manager 0.7.0** · Unter **Studiobetrieb → Geräte** können Leitung und Technik eine Reparatur von der ersten Sperre bis zur Freigabe dokumentieren. Eine Meldung „Bereit“ oder der Hinweis eines Dienstleisters allein hebt die Sperre nicht auf. Bei aktivierter Geräteübertragung bleibt der Platz auf der Studiokarte für das Training blockiert. Ein physischer Defekt in der Spielwelt muss dort tatsächlich behoben werden.

## Probelauf mit einem Laufband

1. **Defekt melden.** Das Laufband auswählen und unter **Zustand melden** einen Defekt dokumentieren. Der Manager sperrt das Gerät und legt eine Prüfaufgabe an. Alternativ einen Kalendereintrag mit **Mangel festgestellt** abschließen. Für einen späteren Seriennummernnachweis vor der Beauftragung die [Geräteakte](geraete37.md) pflegen.
2. **Reparatur beauftragen.** Dienstleister oder internes Team, Reparaturfrist und Arbeiten eintragen. Das Formular schlägt die Firma aus der Geräteakte vor. Beispiel „Nord Service“, Frist in zwei Tagen, „Antrieb prüfen und Lager ersetzen“. Auftrag und Prüfsperre sind jetzt miteinander verknüpft. Die Schaltfläche für die direkte Freigabe entfällt.
3. **Frist nachsehen.** Im Kalender zum Tag der Reparaturfrist wechseln und den Eintrag **Reparatur** öffnen. Er führt zur betroffenen Maschine. Die bisherige **Aufgabe** dient der technischen Prüfung und kann ein anderes Fälligkeitsdatum haben. Die Reparaturfrist steht selbstständig im Kalender. Sie verschiebt keine Wartungsserie und verändert die Kennzahl für laufende Regelprüfungen nicht.
4. **Rückmeldung erfassen.** Beispielsweise „Lager getauscht und Probelauf durchgeführt“ und die Belegreferenz `NS-1042` eintragen. Sobald die Rückmeldung vorliegt, steht die Abnahme aus. Der bisherige Störungsstatus und die aktuelle Meldung sind getrennt sichtbar.
5. **Nacharbeit prüfen.** Bleibt ein Problem, über **Nacharbeit anfordern** den Grund vermerken. Eine neue Störungsmeldung nach der Rückmeldung löst diesen Schritt auch automatisch aus. Die nächste Rückmeldung benötigt eine neue Belegreferenz, etwa `NS-1042-B`. Der erste Nachweis bleibt im Verlauf.
6. **Abnahme prüfen.** Die aktuelle Zustandsmeldung vor Ort überprüfen, das Ergebnis eintragen und die Freigabe ausdrücklich bestätigen. Steht die Meldung noch auf Störung, setzt die Bestätigung voraus, dass die Störung vor Ort geprüft und korrigiert wurde. Bei Zweifeln den Auftrag zur Nacharbeit zurückgeben. Eine erfolgreiche Abnahme beendet Auftrag, Prüfaufgabe und Sperre gemeinsam.
7. **Nachlesen.** Unter **Berichte & Verlauf** erscheinen die einzelnen Fassungen mit Dienstleister, damaliger Seriennummer, Frist, Nachweis, Vermerk, bearbeitendem Konto und Zeit. Der jüngste Schritt steht oben. Nach dem Abschluss entfällt die offene Reparaturfrist im Kalender. Die Historie bleibt am Gerät.

### Sonderfälle

| Situation | Verhalten |
|---|---|
| Zwei Mitarbeitende beauftragen gleichzeitig | Pro Standort und Inventarplatz kann nur ein Auftrag offen sein. Der zweite Versuch wird zurückgewiesen. |
| Der Sensor meldet „Bereit“ | Die Meldung aktualisiert den Gerätestand. Bei offenem Auftrag ist weiterhin eine Rückmeldung mit Abnahme erforderlich. Ein bereits geöffnetes Formular mit veraltetem Stand muss neu geöffnet werden. |
| Nach einer Rückmeldung trifft eine neue Störung ein | Die Freigabe ist blockiert. Derselbe Auftrag geht zur Nacharbeit zurück. Wiederholte Zustellungen mit identischer Vorgangskennung erzeugen keine weitere Nacharbeit. |
| Die Belegreferenz wurde schon verwendet | Innerhalb desselben Standorts und Dienstleisters ist eine Referenz nur einmal zulässig. Groß- und Kleinschreibung werden ignoriert. Für Nacharbeit eine neue Referenz verwenden. |
| Eine Firma fällt aus | **Auftrag stornieren** verlangt Begründung und Bestätigung. Sperre und Prüfaufgabe bleiben. Bei Bedarf einen neuen Auftrag mit einer anderen Firma anlegen. |
| Seriennummer oder Maschine wechseln | Den offenen Auftrag zuerst klären. Der Wechsel der Seriennummer ist während des Auftrags gesperrt. Die bisherigen Versionen und Nachweise bleiben danach unverändert. |
| Neuer Defekt nach der Abnahme | Der Manager beginnt einen neuen Sperrvorgang mit eigener Aufgabe. Eine verspätete Wiederholung der alten Abnahme gibt das Gerät nicht frei. |
| Reinigung oder Hilfe direkt vor Ort | Ohne offenen Auftrag bleibt der bisherige Weg **Freigabe prüfen** mit Prüfvermerk verfügbar. Die allgemeine Aufgabenliste allein kann keine Gerätesperre aufheben. |

## Fachlicher Umfang

Die Dokumentation läuft im lokalen Manager. Dienstleister werden weder kontaktiert noch bezahlt. Ein Nachweis ist eine Referenz zu einem getrennt aufzubewahrenden Beleg. Das Programm lädt keine Anlage hoch und bewertet die fachliche Eignung des Belegs nicht. Reparaturkosten gegebenenfalls einmal im zugehörigen Prüf- oder Wartungsbericht erfassen. Die automatische Abrechnung einer Reparatur ist nicht eingerichtet.

Die manuelle Bestätigung ist keine erzwungene Vier-Augen-Prüfung. Die Funktion kann keine Maschine physisch abschalten, eine Prüfung durchführen oder eine Freigabe im realen Betrieb ersetzen. Nur synthetische Eingaben verwenden. Der lokale Datenbestand und [Sicherungen](sicherung.md) enthalten die Vermerke im Klartext.

## Manager-Schnittstelle

Alle Schritte laufen über `ops.repair` in der standortgebundenen Manager-Sitzung. Pro Schreibauftrag eine eigene `request_id` benutzen. Eine identische Wiederholung im selben Konto und Standort liefert die ursprüngliche Quittung mit `duplicate=true`. Eine Wiederholung mit geänderten Angaben oder einem anderen Konto führt zum Konflikt. Nach einer unklaren Antwort dieselbe Kennung wiederholen und den aktuellen Zustand erneut lesen.

- **Lesen.** `ops.view` liefert in `devices` die Geräte. Leitung und Technik erhalten bei einem offenen Reparaturauftrag zusätzlich `repair` mit `id`, `revision`, `state`, `scope`, `note`, `proof` und weiteren Angaben. Die aktuelle Geräterevision steht direkt unter `device.revision`. `device.repair.deviceRevision` bezeichnet den Gerätestand beim letzten Auftragsschritt. `ops.devices` für die Gerätekopplung bleibt unverändert. Der Service sieht keine Auftragsdetails.
- **Schreiben.** Alle Schritte benötigen `_site`, `request_id`, `code`, `step`, `deviceRevision` und einen nicht leeren `note` mit höchstens 600 Zeichen. Nach der Anlage zusätzlich `id` und `revision` des Auftrags angeben. Zahlen als Ganzzahlen, Bestätigungen als echte Wahrheitswerte übermitteln.
- **Historie.** `ops.dossier` liefert Einträge mit `entry="repair"`. `repairId` ist die stabile Auftragskennung, `id` die eindeutige Kennung des einzelnen Verlaufseintrags. `step="fault"` kennzeichnet einen automatisch erfassten Rückfall. Die Sortierung folgt der Schreibreihenfolge, auch wenn zwei Änderungen in derselben Minute eintreffen. `fold` unterscheidet die doppelte Berliner Herbststunde.

| Schritt in `step` | Zusätzliche Angaben | Ergebnis |
|---|---|---|
| `assign` | `task_id` der aktuellen Sperre, `assetRevision` der Akte oder 0, `contractor` bis 100 Zeichen, `due` als lokaler Kalendertag ab heute | `assigned` |
| `report` | `proof` bis 100 Zeichen | `reported` |
| `rework` | Begründung in `note` | `rework` |
| `accept` | `inspected=true` nach vorliegender Rückmeldung | `accepted` und Freigabe |
| `cancel` | `confirmed=true` und Begründung | `cancelled` bei bestehender Sperre |

Die Antwort enthält `id`, `revision`, `state`, `deviceRevision`, `recordId` und `duplicate`. Der Auftrag nutzt denselben transaktionalen Verwaltungsbestand wie die Gerätesperre. Der technische Sperrvermerk enthält nur die Referenz auf den Auftrag. Der interne Abnahmetext bleibt in der Geräteakte. Für bestehende Daten sind keine neuen Tabellen erforderlich. Vor einem Update sichern. Ein älterer Manager kennt die Regeln offener Reparaturen nicht. Daher keine aktiven Aufträge mit älteren Versionen weiterbearbeiten.

## Tests

```sh
sh linux-python.sh -B -m unittest -v tests.test_repairs38 tests.test_operations36 tests.test_assets37
sh linux-python.sh -B tests/browser/run.py --operations
```

Die 15 Reparaturtests prüfen unter anderem Rollen, getrennte Standorte, parallele Beauftragungen, Nacharbeit, Ablehnung einer doppelten Referenz, Störung nach dem Bericht, Abbruch während der Abnahme, Wiederanlauf, Rücksicherung und die Geräteanzeige im verbundenen Studio. Die erweiterte Browserprobe führt den Weg von der Beauftragung über den Kalender und zwei Rückmeldungen zur Abnahme und prüft die Historie.
