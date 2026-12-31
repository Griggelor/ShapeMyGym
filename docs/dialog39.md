# Mitgliederpostfach · Gespräche mit dem Studioteam

Seit Manager 0.8.0 kann ein Mitglied im selben Vorgang auf eine freigegebene Studioantwort zurückschreiben. Alle Beiträge bleiben im lokalen Testbestand. Es gibt keinen Mailversand, keinen externen Abruf und keine Push-Nachrichten. Nur erfundene Daten verwenden.

[Mitgliederschnittstelle v1](mitglied38.md) · [Interne Entwürfe](antwort37.md)

## Ein Gespräch ausprobieren

1. Im Manager **Mitglied · privat → Studio öffnen → App-Vorschau → Post** auswählen. Unter **Nachricht schreiben** eine Störung an Laufband 1 melden.
2. Als **Service** am selben Standort **Studiobetrieb → Posteingang** öffnen. Unter **Prüfen und zuordnen** die feste Mitgliedsnummer prüfen und bestätigen. In **Entwurf anlegen** beispielsweise fragen, wann das Band ruckelt. Entwurf speichern, **Intern prüfen** und **Im Konto freigeben** jeweils ausdrücklich bestätigen. Die Bearbeitung offen lassen.
3. Im Mitgliedskonto die Vorschau aktualisieren. **Neue Antwort** erscheint beim Gespräch. Weder die Startkarte noch das Ansehen der Liste quittiert die Antwort. Erst den einzelnen Verlauf öffnen. Das Studio sieht beim nächsten Laden **Im Konto geöffnet** mit Berliner Ortszeit. Dieser Zeitpunkt bestätigt das Öffnen im Konto. Ob der Text vollständig gelesen oder verstanden wurde, lässt sich daraus nicht ableiten.
4. Über **Deine Antwort** den Hinweis „Nur beim Start, etwa zehn Sekunden.“ eintragen und **Antwort senden** wählen. Die Ansicht zeigt den eigenen Beitrag und **Beim Studio**. Ein weiterer Beitrag ist nach der nächsten Studioantwort möglich.
5. Als Service den Eingang aktualisieren. **Folgemeldung erhalten** steht beim bisherigen Vorgang. Die zuständige Person kann auf Basis des sichtbaren Verlaufs einen neuen Entwurf schreiben. Wer freigeben will, muss die neue Fassung erneut prüfen. Eine Gerätesperre oder Reparatur ist ein separater fachlicher Vorgang.
6. **Bearbeitung abschließen** beendet auch die Aufgabe. Die App zeigt **Erledigt**. Der Verlauf und bisher ungeöffnete Antworten bleiben lesbar. Für ein weiteres Anliegen **Nachricht schreiben** verwenden. Der interne Abschlussvermerk bleibt im Studio.

## Zustände und Rechte

| Situation | Sicht des Mitglieds | Nächster Schritt im Studio |
|---|---|---|
| Neue App-Anfrage | Eingegangen | Feste Zuordnung bestätigen |
| Aufgabe angelegt, noch keine Freigabe | In Arbeit | Entwurf schreiben und prüfen |
| Antwort freigegeben | Beantwortet, bis zum Öffnen zusätzlich Neue Antwort | Öffnungsstatus bei Bedarf aktualisieren |
| Mitglied hat geantwortet | Beim Studio | Folgemeldung lesen und neue Antwort erarbeiten |
| Vorgang geschlossen | Erledigt | Verlauf bleibt lesbar |

Die Aufgabe behält Nummer, Standort, Mitglied und Zuständigkeit. Falls das Team die Aufgabe unabhängig vom Eingang bereits abgehakt hat, öffnet eine Folgemeldung diese wieder. Ein im Posteingang abgeschlossener Vorgang bleibt geschlossen. Ein Gespräch zählt bei den Eingangskennzahlen als eine Anfrage. Die einzelnen Beiträge erhöhen die Anzahl der Anfragen nicht.

Nur das ursprüngliche Mitglied sieht das Gespräch in seiner App. Das Konto und der Standort kommen aus der authentifizierten Sitzung. Auch eine identische Mailadresse, eine manuelle Verknüpfung oder eine importierte Nachricht verschaffen keinen Zugang. Nach Übergabe der Aufgabe an eine andere Person sieht ein unzuständiges Servicekonto beim nächsten Abruf weiterhin die ursprüngliche Anfrage. Antworten, Folgemeldungen und Entwürfe sind für die zuständige Person und die Standortleitung reserviert. Wenn noch niemand die Aufgabe übernommen hat, gilt das bestehende Zugriffsrecht für den Service am Standort.

## Lokale Schnittstelle

Die [bisherige Schnittstelle](mitglied38.md) bleibt nutzbar. Neue Aktionen verwenden denselben authentifizierten Aufruf über `POST /api`, den erlaubten Standort `_site` und bei `member.*` die Ganzzahl `version=1`. Jeder Schreibauftrag benötigt eine eindeutige `request_id`. Eine unveränderte Wiederholung mit derselben Kennung im selben Konto ergibt dieselbe Quittung mit `duplicate=true`. Der Text gehört weder in die Auftragskennung noch ins Auditprotokoll.

| Aufruf | Ergänzung ab Version 0.8.0 |
|---|---|
| `member.home` und `member.inbox` | Im Postfacheintrag bleibt `reply` die letzte freigegebene Studioantwort mit `at` und `body`. Ab der ersten Antwort hinzu kommen `revision`, `unread`, `waiting` und `lastAt`. Bei `waiting=true` stammt der jüngste Beitrag vom Mitglied. `state=closed` hat Vorrang. |
| `member.inbox` mit `id` | Ein eigener Vorgang in `items`, dazu `next=null`. Die zusätzliche Liste `history` enthält chronologisch die früheren Paare aus Studioantwort `reply` und Folgemeldung `body`, `at`. Den Verlauf mit dem ursprünglichen `body` beginnen. Nach den Paaren die aktuelle `reply` nur bei `waiting=false` anhängen. Kein gemeinsamer Aufruf mit `before`. |
| `member.read` mit `id`, `revision` | Quittiert die aktuell freigegebene Antwort. Eine weitere Öffnung mit neuer Kennung verändert den ersten Zeitpunkt nicht. |
| `member.followup` mit `id`, `revision`, `body` | Bis 2.000 Zeichen Klartext auf eine geöffnete Antwort im laufenden Vorgang. Bei konkurrierenden Meldungen zur selben Antwort wird nur eine gespeichert. |
| `ops.view` | Bei Berechtigung enthält `published.opened` den ersten Öffnungszeitpunkt. Nach einer Folgemeldung liegt die frühere Freigabe in `history`. `draftBase` enthält dann deren interne Entwurfsversion. |
| `ops.draft` und `ops.postReply` | Für die nächste Fassung die aktuelle interne Entwurfsversion verwenden. Bei leerem Entwurf nach einer Folgemeldung mit `draftBase` fortsetzen. Freigabe erfordert einen neuen geprüften Entwurf und ausdrückliche Bestätigung. |
| `ops.close` | Ab der ersten Folgemeldung zusätzlich `followups` mit der zuletzt gesehenen Anzahl von Paaren aus `history` angeben. Ein veralteter Abschluss nach einer neuen Rückmeldung scheitert. |

Die öffentliche `revision` zählt ausschließlich freigegebene Studioantworten, beginnend bei 1. Die interne Versionsnummer steigt auch beim Bearbeiten und Prüfen. Eine Vertauschung kann zu einer Ablehnung führen. Nach einem Konflikt den Verlauf aktualisieren und die neue Situation prüfen.

**Beispiel für eine Rückmeldung auf die erste Studioantwort** nach dem Öffnen von Vorgang 17

```json
{"op":"member.followup","_site":"Nord","version":1,"id":17,"revision":1,"request_id":"dialog-test-39-0001","body":"Nur beim Start, etwa zehn Sekunden."}
```

**Grenzen.** Die App priorisiert ungelesene Antworten auf den bisher geladenen Seiten. Die erste Seite enthält die 30 zuletzt angelegten Anfragen. Ältere Vorgänge bei Bedarf über **Ältere Nachrichten** laden. Der Verlauf eines einzelnen Gesprächs wird vollständig abgerufen. Die Verwaltung speichert ihn im vorhandenen Betriebsspeicher. Eine SQL-Migration ist nicht erforderlich. Frühere Freigaben ohne Öffnungszeitpunkt gelten als ungeöffnet. Vorhandene Texte und Sicherungen liegen lesbar vor. Offline-Versand, Echtzeitaktualisierung und rechtsverbindliche Zustellnachweise sind nicht eingerichtet.

## Prüfen

```sh
sh linux-python.sh -B -m unittest -v tests.test_dialog39 tests.test_member38 tests.test_reply37 tests.test_operations36
sh linux-python.sh -B tests/browser/run.py --dialog
sh linux-python.sh -B tests/browser/run.py --member
```

Die zwölf neuen Fachtests verwenden Wegwerfdatenbanken für Nord und Sued. Sie prüfen unter anderem Rechtewechsel, falsche Konten, eine bereits abgehakte Aufgabe, veraltete Freigaben, parallele Antworten, einen Neustart und die zweite Berliner Herbststunde. Die zwölf neuen Browserprüfungen durchlaufen zwei Studiofreigaben mit einem Rollenwechsel für jede Antwort. Die Vorschau läuft lokal im Browser. Native Mobilgeräte und App-Stores sind separate Prüfziele.
