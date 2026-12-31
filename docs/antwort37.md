# Antwortentwürfe im Posteingang

**Ab 0.7.0** · Nur App-Anfragen haben zusätzlich die Aktion **Im Konto freigeben**. Sie setzt einen geprüften Entwurf und eine ausdrückliche Bestätigung voraus. Der Text erscheint dann im Mitgliedskonto. Eine gewöhnliche E-Mail bleibt von dieser Aktion ausgeschlossen. [Bedienung](studio38.md)

Der Manager 0.6.0 speichert pro zugeordneter E-Mail einen internen Antwortentwurf mit Verlauf. Weder das Speichern noch das Prüfen oder Abschließen verschickt eine Nachricht. Es gibt keinen Versandauftrag, kein externes Postfach und keinen externen Textdienst. Eine Änderung am Vertrag, eine Zahlung oder eine technische Freigabe erfordert einen eigenen fachlichen Vorgang.

## Eine Anfrage bearbeiten

1. **Studiobetrieb → Posteingang** öffnen. Eine Testnachricht aus dem Simulator, dem [Dateieingang](eingang37.md) oder der [manuellen Erfassung](betrieb36.md) auswählen. Nur erfundene Daten verwenden.
2. **Prüfen und zuordnen** wählen, die Kategorie prüfen und eine Aufgabe anlegen. Ein Anliegen kann ohne Mitgliedszuordnung bearbeitet werden. Vor einer Verknüpfung mit einem Mitglied dessen Identität gesondert prüfen und bestätigen.
3. **Entwurf anlegen** öffnen. Einen eigenen Text schreiben oder **Eingang**, **Rückfrage**, **Rückruf** und **Gruß** an der Schreibposition einfügen. Für Geräteanliegen gibt es zusätzlich **Gerätehinweis** zur Nachfrage nach Gerät und Zeitpunkt. Alle Bausteine sind lokal und frei bearbeitbar. Die Eingangsbestätigung enthält beispielsweise keine Zusage über eine beantragte Ruhezeit.
4. Über **Entwurf speichern** die erste Version anlegen. Bis zum Speichern bleibt der Text im Formular. **Abbrechen** verwirft die aktuelle Eingabe. Über **Bearbeiten** eine Änderung vornehmen und erneut speichern. Unter **Verlauf** lassen sich Versionen mit Zeitpunkt, Konto und Prüfstatus einzeln aufklappen.
5. Optional **Intern prüfen** aufrufen, die angezeigte Version vollständig lesen, das Häkchen setzen und **Prüfung vermerken** wählen. Das erzeugt eine weitere Version mit identischem Text. Die nächste Textänderung setzt den aktuellen Prüfstatus zurück. Dieselbe Person darf prüfen und schreiben. Für ein Vier-Augen-Verfahren wäre eine zusätzliche Regel erforderlich.
6. **Bearbeitung abschließen** dokumentiert die Erledigung und beendet die Aufgabe. Das geht auch ohne Entwurf oder Prüfung. Ein vorhandener Entwurf bleibt danach samt Verlauf lesbar und schreibgeschützt. Ein Häkchen an der allgemeinen Aufgabe allein schließt die Nachricht nicht ab.

## Zugriffsrechte und Aufbewahrung

| Situation | Zugriff auf den Entwurf und seinen Verlauf |
|---|---|
| Keine zugeordnete Aufgabe | Kein Entwurf möglich |
| Aufgabe noch ohne zuständige Person | Service und Leitung des ausgewählten Standorts |
| Aufgabe übernommen | Zuständiges Konto mit Posteingangsrecht sowie die Leitung des Standorts |
| Aufgabe fehlt oder passt nicht zur Nachricht bzw. zum Mitglied | Kein Zugriff |
| Technik, Finanzen, Mitglied oder anderer Standort | Kein Zugriff |

Die Rechte beziehen sich auf den Antworttext. Wer im Service eine Nachricht lesen darf, kann auch nach einer Übergabe weiterhin den ursprünglichen Eingang sehen. Die Verwaltung prüft die aktuelle Zuständigkeit bei jeder Abfrage und beim Speichern erneut. Bereits gelesene Fassungen werden dadurch nicht aus einem geöffneten Fenster entfernt. Nach einer Übergabe den Posteingang aktualisieren.

Aufgabenliste und Audittext enthalten keinen Entwurf. Die Texte aller gespeicherten Versionen liegen im Klartext in der lokalen Manager-Datenbank und den [Sicherungen](sicherung.md). Datenordner und Sicherungen entsprechend schützen. Eine automatische Löschung, eine digitale Signatur oder ein manipulationssicheres Archiv sind nicht eingerichtet.

## Fachschnittstelle

Wie bei den übrigen Betriebsvorgängen gelten die authentifizierte Sitzung und der gewählte Standort `_site`. `id` ist die Eingangsnummer, `task_id` die zugehörige Aufgabennummer. Die Anwendung nimmt ausschließlich Klartext bis 6.000 Zeichen an und stellt ihn als Text dar. Unbekannte Felder wie `send` oder `recipient` werden abgelehnt.

| Aufruf | Bedeutung |
|---|---|
| `ops.view` | Auf der abgerufenen Posteingangsseite enthalten zugeordnete Nachrichten `canDraft`. Bei Berechtigung enthält `draft` die jüngste Fassung oder `null`. Bei `state: "closed"` ist nur Lesen möglich. Mit `includeMail: false` entfallen die Nachrichten. |
| `ops.draft` mit `id`, `task_id`, `revision`, `body`, `request_id` | Text speichern. Für die erste Fassung `revision` auf 0 setzen, danach die zuletzt gelesene Versionsnummer verwenden. Identische Texte ergeben keine neue Version. |
| `ops.draft` mit `id`, `task_id`, `revision`, `reviewed: true`, `request_id` | Den aktuellen gespeicherten Entwurf ausdrücklich als geprüft markieren. Kein `body` in diesem Vorgang. |
| `ops.drafts` mit `id`, `task_id` und optional `before` | Lesender Aufruf ohne `request_id`. `records` enthält bis zu zehn Fassungen absteigend mit `revision`, `actor`, `at`, `body` und `reviewed`. Die zurückgegebene Seitengrenze `before` unverändert für ältere Einträge übernehmen. Bei `null` ist das Ende erreicht. |

Für jeden neuen Schreibauftrag eine eigene `request_id` verwenden. Bei einer unveränderten Wiederholung mit demselben Konto liefert der Manager nach erneuter Rechteprüfung die Quittung mit `duplicate: true`. Die Quittung enthält keinen Text. Eine veraltete Versionsnummer verhindert das Überschreiben einer zwischenzeitlichen Änderung. In diesem Fall die eigene Eingabe sichern, den Posteingang aktualisieren und die Änderungen anhand des Verlaufs abgleichen.

Die aktuelle Fassung unter `ops.v1.<Standort>.draft.<id>` und die einzelnen Fassungen unter `ops.v1.<Standort>.draftlog.<id>.<revision>` werden gemeinsam mit der Quittung gespeichert. Frühere Nachrichten starten ohne Entwurf. Für neue Zeitstempel im Bearbeitungsverlauf unterscheiden `receivedFold`, `assignedFold` und `closedFold` bei der Umstellung auf Winterzeit die erste und die zweite gleichlautende Berliner Ortszeit. Frühere Zeitstempel bleiben unverändert.

## Prüfungen

```sh
sh linux-python.sh -B -m unittest -v tests.test_reply37 tests.test_operations36
sh linux-python.sh -B tests/browser/run.py --operations
```

Acht Fachtests prüfen unter anderem Rechtewechsel, Standortgrenzen, ungültige Eingaben, konkurrierende Wiederholungen, Versionskonflikte, blätterbaren Verlauf, Wiederherstellung aus einer Sicherung und die doppelte Herbststunde. Die Browserprobe umfasst Textbaustein, Bearbeitung, Anzeige von HTML-Zeichen als Klartext, ausdrückliche Prüfung, Verlauf und Schreibschutz nach dem Abschluss.
