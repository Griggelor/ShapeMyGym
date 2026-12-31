# Vom Posteingang zum Werkstattauftrag

**Manager 0.9.0 · Lokaler Übungsbetrieb.** In **Studiobetrieb → Posteingang** kann das Team eine eingegangene Geräteanfrage mit einer konkreten technischen Prüfaufgabe verbinden. Rückfragen und Reparaturstand sind zusammen sichtbar. Das Mitglied erhält nur Texte, die das Studio nach Prüfung ausdrücklich im Konto freigibt.

## Beispiel mit einem ruckelnden Laufband

1. **Eingang prüfen.** Das Mitglied schreibt in der App unter **Post**. Im Manager als Service oder Leitung die Nachricht öffnen. **Prüfen und zuordnen** wählen, Kategorie **Gerät** und das richtige Mitglied bestätigen. Eine optionale Geräteauswahl bei diesem Schritt dient der Orientierung. Sie sperrt das Gerät noch nicht.
2. **Nachfragen.** Im Zweifelsfall zuerst einen Entwurf schreiben, intern prüfen und im Konto freigeben. Wenn das Mitglied antwortet, steht die Folgemeldung im selben Vorgang. Sie lässt sich auch nachträglich einer Störung zuordnen.
3. **Gerät und Sperre prüfen.** Das Gerät am Standort ermitteln. Bei einer offenen Sperre die Nummer der Prüfaufgabe und letzte Meldung abgleichen, Grund dokumentieren und **Sperre verknüpfen** wählen. Besteht noch keine Sperre, kann das Team nach Überprüfung eine Störung als Defekt, Reinigung oder Offline melden. **Melden und sperren** legt die Sperre und die Zuordnung gemeinsam an. Weder Posttext noch interne Zuordnungsnotiz werden in die Gerätemeldung kopiert.
4. **Reparatur begleiten.** Die Leitung kann im Posteingang die Reparatur beauftragen, die Rückmeldung aufnehmen und die Abnahme prüfen. **Gerät öffnen** führt zur vollständigen Geräteansicht für Nacharbeit, Stornierung und direkte Freigabe ohne offenen Auftrag. Die Technik arbeitet weiterhin in der Geräteansicht. Der Service sieht die Phase, aber keine Werkstattnotiz, Firma oder Belegreferenz.
5. **Antwort prüfen.** Ändern sich zwischen interner Prüfung und Freigabe die Sperre, der Auftragsstand oder die Zuordnung, wird die Freigabe blockiert. Den Posteingang aktualisieren, den Entwurf bei Bedarf bearbeiten und erneut prüfen. Eine technische Freigabe veröffentlicht keine Nachricht. Eine bereits veröffentlichte Antwort wird nie automatisch umgeschrieben.
6. **Bearbeitung abschließen.** Der Abschluss betrifft die Nachricht und ihre Serviceaufgabe. Eine weiterhin notwendige Sperre und der technische Auftrag bleiben bestehen. Die Zeitpunkte und Ergebnisse einer Reparatur stehen in der [Geräteakte](geraete37.md).

## Fehlerfälle

| Situation | Verhalten |
|---|---|
| Zwei Meldungen betreffen denselben Defekt | Beide Gespräche können ausdrücklich dieselbe Prüfaufgabe referenzieren. Keine weitere Sperre notwendig. |
| Ein falsches Gerät wurde zugeordnet | **Zuordnung lösen** mit Begründung und Bestätigung. Anschließend den richtigen Vorgang wählen. Die bisherige Sperre muss gesondert geprüft werden. Der ursprüngliche Hinweis aus der Erstzuordnung bleibt in der Serviceaufgabe erhalten. |
| Neue Störung nach Freigabe | Die ursprüngliche Prüfnummer und ihr Abschluss bleiben erhalten. Die Karte warnt bei einer anderen offenen Sperre. Ein neuer Auftrag wird dem alten Anliegen nicht automatisch zugerechnet. |
| Neue Meldung nach Werkstattrückmeldung | Die reguläre Nacharbeit blockiert die Abnahme. Eine zuvor geprüfte, noch nicht veröffentlichte Antwort muss erneut geprüft werden. |
| Zuständigkeit wechselt | Der bisherige Bearbeiter verliert bei der nächsten Abfrage den Zugriff auf die vertrauliche Verbindung und Folgebeiträge. |
| Doppelter Auftrag oder Antwortverlust | Identischen Auftrag im selben Konto mit derselben Vorgangskennung wiederholen. Die reguläre Quittung enthält dann `duplicate=true`. Bei geändertem Inhalt den Stand aktualisieren und die Auswahl erneut treffen. |

## Entwicklung und Abnahme

Die neue Aktion `ops.serviceLink` gehört ausschließlich zur Verwaltung. Die lokale Mitglieder-API bleibt unverändert. Ein optionaler Gerätehinweis aus der Erstzuordnung allein erzeugt keine Verbindung. Die konkrete Zuordnung speichert das System pro Standort im vorhandenen Betriebsspeicher. Ein Versionswechsel der Datenbank ist dafür nicht nötig. Ältere Manager kennen die zusätzlichen Freigabeprüfungen nicht. Für Versionsvergleiche getrennte Testkopien verwenden.

- **Lesen.** `ops.view` liefert für berechtigte Personen in `mail[].service` die Zuordnungsrevision, `code`, Prüfaufgabe `hold`, Phase `phase` und Versionswert `version`. Für bestehende Verbindungen unterscheiden `current` und `anotherHold` die zugehörige Sperre von einer anderen offenen Sperre. Die Leitung erhält bei einem Auftrag zusätzlich `repairId`. Die acht jüngsten Änderungen stehen unter `history`. Der Verlauf der Reparatur bleibt in `ops.dossier`.
- **Schreiben.** Bei `ops.serviceLink` werden `id` der Nachricht, `task_id` der Serviceaufgabe, `code`, `deviceRevision`, Anzahl `followups` der bisherigen Folgemeldungen, `confirmed=true`, ein interner Grund in `note` und eine eigene `request_id` benötigt. Bei vorhandener Zuordnung oder nach einer Auflösung zusätzlich `serviceVersion` aus der letzten Ansicht übergeben. `action=report` benötigt `status` mit `broken`, `dirty` oder `offline`. `action=attach` und `action=detach` benötigen stattdessen `hold` als Nummer der technischen Prüfaufgabe.
- **Überprüfung.** Bei vorhandener Zuordnungshistorie den aktuellen Wert `serviceVersion` für die interne Prüfung über `ops.draft` mit `reviewed=true` sowie beim Abschluss über `ops.close` mitsenden. `needsReview=true` kennzeichnet einen bereits geprüften Entwurf mit veraltetem Stand. `ops.postReply` überprüft serverseitig die zum Prüfzeitpunkt gespeicherte Version. Bei unverbundenen Altvorgängen gelten die bisherigen Felder.

Die Karte zeigt den letzten abgerufenen Stand. Andere parallele Änderungen werden nach Aktualisierung sichtbar. Vertrauliche Hinweise und Sicherungen bleiben lokal lesbar. Keine automatische Geräteerkennung aus Text, keine externe Beauftragung, keine physische Abschaltung und kein externer Mailversand. Nur erfundene Daten verwenden.

Die elf Fachtests in `tests/test_service310.py` prüfen unter anderem Zuständigkeit, Standort, Verwechslung mit einem späteren Defekt, Widerruf, veraltete Freigaben, parallele Änderungen, Rücksicherung und die Geräteübertragung im Labor. In den Browserprüfungen `--operations` und `--dialog` werden die Wege aus Sicht von Studioleitung, Service und Mitglied getestet. Beide Browserabläufe enthalten jeweils zwölf Prüfgruppen.

```sh
sh linux-python.sh -B -m unittest tests.test_service310 tests.test_repairs38 tests.test_operations36 tests.test_member38 tests.test_dialog39 tests.test_reply37
sh linux-python.sh -B tests/browser/run.py --operations
sh linux-python.sh -B tests/browser/run.py --dialog
```

Weiterlesen im [Gesprächsablauf](dialog39.md) und zu [Reparatur und Abnahme](reparatur38.md).
