# Mitgliederschnittstelle v1 · Manager 0.7.0

**Zweck.** In der [lokalen Mitgliedervorschau](studio38.md) lassen sich Studioausweis, Kurse, Trainingsplan und Nachrichten im selben Testbestand verwenden wie im Manager. Die Ansicht unter `/mitglied` lädt eine eng begrenzte Projektion. Das bestehende Portal verwendet für seine eigenen Funktionen weiterhin den umfassenderen, rollenabhängigen `state`. Die mobilen Aktionen rufen keine Simulatorbefehle auf.

## Vertrag im Labor

Der lokale Transport bleibt die vorhandene authentifizierte POST-Schnittstelle `/api` des Managers. Ein Aufruf enthält `op`, `_site` und die unten genannten Felder. Für die Aktionen `member.*` ist `version` als Ganzzahl 1 erforderlich. Die Sitzung bestimmt Konto, Mitglied und erlaubten Standort. Eine zusätzliche Mitgliedsnummer, Rolle oder Absenderadresse wird dort abgewiesen. Die Demo-Anmeldung ist ausschließlich für den abgeschlossenen Testrechner gedacht. Der Transport ist kein öffentlicher Serververtrag für Telefone.

| Aufruf | Eingabe neben Standort und Operation | Wirkung |
|---|---|---|
| `member.home` | `version` | Vorname, Berliner Standzeit, eigener Standort, eigene Ausweise, bestätigte Besuche je Tag, kommende Kurse, jüngster Trainingsplan und erste Postfachseite |
| `member.inbox` | `version` und optional `before` | Bis zu 30 eigene Meldungen, neueste zuerst, mit nächster Seitenmarke `next`. Nur ausdrücklich freigegebene Antworttexte |
| `member.booking` | `version`, `id` des Kurses, `revision`, `intent` und `request_id` | Mit `book` reservieren, mit `wait` auf die Warteliste setzen oder mit `cancel` austragen |
| `member.message` | `version`, `topic`, `subject`, `body` und `request_id` | Nachricht mit neuer ID und fester Kontozuordnung im Posteingang. Themen sind `device`, `course`, `payment`, `complaint` oder `other`. Betreff bis 100 Zeichen, Text bis 2.000 |
| `access.issue` | `contract_id` aus dem eigenen Vertragsbestand | Unveränderter Zutrittsvorgang. Die Vorschau zeigt nur die QR-Matrix und einen Timer. Die Rohantwort ist vertraulich, keine Speicherung im Protokoll |
| `ops.postReply` | `id` der Anfrage, `task_id`, aktuelle geprüfte `revision`, `confirmed` als boolescher Wert true und `request_id` | Interne Serviceaktion. Die freigegebene Antwort erscheint dauerhaft im betreffenden Konto. Keine Zusendung per Mail |

**Lokaler Beispielauftrag** für einen Kurs, dessen zuletzt gelesene Revision 3 beträgt

```json
{"op":"member.booking","_site":"Nord","version":1,"id":1,"intent":"book","revision":3,"request_id":"kurs-probe-0001"}
```

Ein identischer bestätigter Auftrag mit derselben Kennung wird innerhalb von Standort und Konto als Wiederholung behandelt. Nach einem Verbindungsabbruch zuerst den Stand lesen. Bei unveränderter Absicht mit derselben Kennung erneut übergeben. Neue Eingaben brauchen neue Kennungen. Das Browserformular hält die Kennung während des Versuchs im Arbeitsspeicher. Nach einem Neustart steht keine lokale Offline-Warteschlange zur Verfügung. Beim QR-Code gelten die bestehenden Einmal- und Zeitregeln, jede neue Anforderung ist ein neuer Code.

## Rollen und Zustände

**Kurse.** Eine positive `position` bis einschließlich `capacity` ist ein fester Platz. Eine größere Position ergibt den Warteplatz `position − capacity`. Wer keine Buchung hat, sieht Position 0. Die Revision steigt auch bei Buchungen aus dem bisherigen Portal oder durch das Team. Eine leere Abmeldung ändert den Stand nicht. Zwischenzeitliche Änderungen erfordern eine neue Auswahl. Die Prüfung erhält die bisherigen Teilnahmebedingungen der Verwaltung und ergänzt keine neue Vertragsprüfung für Kurse.

**Postfach.** Die App legt beim Eingang einen Index für das angemeldete Mitglied an. Gleiche Mailadressen und manuelle Verknüpfungen machen importierte Nachrichten nicht im Konto sichtbar. Die Aufgabe erfordert eine Bestätigung der festen Identität. Vor Veröffentlichung müssen Aufgabe, Empfänger, Zuständigkeit und genau die intern geprüfte Entwurfsfassung noch übereinstimmen. Bei mehreren Bearbeitern gilt die Zuständigkeit der Aufgabe oder der Zugriff der Leitung. Eine zweite Person ist nicht vorgeschrieben. Interne Kommentare, abweichende Entwürfe und Abschlussnotizen bleiben beim Team.

**Ausweis.** Der gewählte Vertrag wird serverseitig kontrolliert. Firmenfitness kann weitere Nachweise verlangen. Die Anzeige allein öffnet keine Tür. Die App speichert QR-Codes nicht im Browser-Speicher. Eine Telefonkamera, biometrische Anmeldung oder ein mobiler Offline-Ausweis sind nicht implementiert.

**Speicher.** Der bestehende versionierte Betriebsspeicher enthält Anfragen, freigegebene Texte, Indizes, Kursrevisionen und Quittungen. Kein neues SQL-Schema. Die Nachrichten sind im Testbestand und in Sicherungen lesbar. Keine Echtdaten verwenden. Die Mitgliederansicht hat keine Zugriffsmöglichkeit auf andere Mitglieder über die neuen Funktionen. Die endgültige mobile Schnittstelle erfordert eine eigene Zugriffsschicht mit engerer Sitzung und eigener Rechteprüfung.

## Prüfen

`tests/test_member38.py` umfasst 18 Fachtests. `tests/browser/member_test.js` wechselt von der Mitgliedssicht in den Service und zurück. `scripts/mitgliedsprobe38.py` startet getrennte Prozesse und prüft zusätzlich den Gerätezustand auf der Karte, die Freigabe und den Wiederanlauf. Die [App-Roadmap](app-roadmap38.md) beschreibt den Weg auf die Geräte und in die Stores.
