# Eigene Testfolgen

Mit **Eigene Testfolge** lassen sich bis zu 30 Schritte und ihre erwarteten Ergebnisse kombinieren. Der Editor stellt 42 Aktionen bereit. Er übernimmt die aktuellen Einstellungen des ausgewählten Standorts. Dazu gehören die Testzeit, der Leser, die Partnerantworten, die Zahlart, die Türvariante, die Meldezeit und die Kapazitäten.

Jeder Start erzeugt ein frisches virtuelles Studio mit sieben Musterverträgen. Der Testkanal bleibt für diesen Lauf abgeschaltet. Gäste, Spinde, Buchungen, Salden, Alarmzustände und einzelne Störungen der laufenden Spielwelt werden nicht kopiert. Nach Abschluss wird die temporäre Datenbank entfernt.

## Eine Folge zusammenstellen und wiederverwenden

1. Im Prüfkatalog **Eigene Testfolge** öffnen. Unter **Vorlagen** ein Beispiel wählen und **Vorlage laden** anklicken. Das ersetzt die augenblicklichen Schritte. Eine eigene Folge vorher über **JSON speichern** sichern.
2. Mit **Bearbeiten** oder **Schritt hinzufügen** die Aktion, den Testvertrag und das erwartete Ergebnis auswählen. Bei Besuchen die Bedingung auf „Wie konfiguriert“ lassen oder genau für diesen Schritt eine Störung festlegen.
3. Mit den Pfeilen die Reihenfolge anpassen und **Testfolge starten** wählen. Das Ergebnis zeigt zu jeder ausgeführten Zeile den Soll- und Istwert.
4. Zum Weitergeben der Testdefinition **JSON speichern** wählen. Mit **JSON laden** lässt sich diese Datei wieder öffnen. Die Definition enthält nur die Schritte. Zum Dokumentieren eines Durchlaufs **Prüfbericht speichern** wählen. Dieser Bericht enthält zusätzlich Ergebnis, Standort und verwendete Einstellungen.

Die vier eingebauten Vorlagen prüfen eine Flex-Zahlung mit Besuch, die Rückgabe einer Karteneinheit nach fehlendem Türkontakt, die Netzwiederkehr nach einer Notöffnung und die Zeitgrenze des Jugendtarifs. Die Standardeinstellungen der jeweiligen Teststudios entsprechen diesen Vorlagen. Eine geänderte Konfiguration kann zu einer beabsichtigten Abweichung führen.

## Musterverträge

| Auswahl im Editor | Nord | Sued | Ausgangslage |
|---|---:|---:|---|
| 1 | 1 | 11 | Jahresabo bezahlt |
| 2 | 2 | 12 | Flex mit 44,90 € offen |
| 3 | 3 | 13 | Jugendtarif von 06:00 bis vor 22:00 Uhr |
| 4 | 4 | 14 | Zehnerkarte mit vollem Guthaben |
| 5 | 5 | 15 | Epassi |
| 6 | 6 | 16 | Wellpass |
| 7 | 7 | 17 | Tageskarte, 9,90 € offen, dieselbe Person wie bei Vertrag 1 |

Bei Schritten zum Bewegen, Auschecken und Belegen eines Spinds zählt die Person. Vertrag 1 und 7 können dadurch keinen zweiten Platz für dieselbe Person belegen.

## Beispiel 1 · Karte bei fehlendem Türkontakt

Mit normalen Geräteeinstellungen und einer Testzeit von 14:00 Uhr ausprobieren.

| Schritt | Aktion | Vertrag | Gewünschtes Ergebnis |
|---|---|---|---|
| 1 | Besuch mit Störung „Türkontakt fehlt“ | 4 | Türkontakt fehlt |
| 2 | Kein Besuch | 4 | 10 Einheiten übrig |

Die Freigabe reserviert eine Einheit. Die Klärung muss den Prüfvermerk entfernen und die Einheit zurückgeben. Für eine Prüfung des Zwischenstands im ersten Schritt stattdessen „9 Einheiten übrig“ wählen. Dieselbe Erwartung lässt sich auch bei einem Doppelscan einsetzen.

## Beispiel 2 · Unklare Zahlung

In den Einstellungen die Zahlungsantwort auf „unklar“ setzen. Bei normalem Leser und Tageszeit die folgende Folge starten.

| Schritt | Aktion | Vertrag | Gewünschtes Ergebnis |
|---|---|---|---|
| 1 | Bezahlen | 7 | Zahlung unklar |
| 2 | Bezahlen | 7 | Aktion gesperrt |
| 3 | Zahlung bestätigen | 7 | Zahlung bestätigt |
| 4 | Besuch | 7 | Türöffnung bestätigt |
| 5 | Zum Cardio-Bereich | 7 | Ausgeführt |
| 6 | Auschecken | 7 | Ausgeführt |
| 7 | Besuch | 7 | Ablehnung |

## Beispiel 3 · Alarm und Rückstellung

Eine Magnetvariante auswählen. Im Modell löst die Nottaste einen Alarm aus. Ein Leserbesuch bleibt gesperrt. Die erste Rückstellung muss scheitern, solange die Taste gedrückt ist. Nach dem Entriegeln bleibt der Magnet bis zur Rückstellung stromlos.

| Aktion | Gewünschtes Ergebnis |
|---|---|
| Nottaste drücken | Alarm aktiv |
| Besuch mit Vertrag 1 | Aktion gesperrt |
| Alarm zurückstellen | Aktion gesperrt |
| Nottaste entriegeln | Entriegelt |
| Alarm zurückstellen | Verriegelt |

## Ergebnisse richtig lesen

- **Freigabe** prüft die fachliche Entscheidung. **Türöffnung bestätigt** prüft den gemeldeten Türzustand. Die Anwendung kann einen Besuch freigeben, obwohl der Türkontakt fehlt.
- **Ablehnung** ist eine negative Entscheidung der Zutrittsprüfung. **Aktion gesperrt** verlangt eine bekannte fachliche Sperre, etwa wegen einer offenen Tür oder eines bereits laufenden Zahlungsversuchs. Der Bericht zeigt den konkreten Grund.
- **Zweiter Scan abgelehnt** verlangt eine bestätigte erste Öffnung und keine weitere Freigabe mit demselben Code. Fehlt wegen einer unbezahlten Rechnung schon der erste QR, schlägt diese Erwartung fehl.
- **Ausgeführt** bestätigt eine erfolgreiche Aktion. Für eine strengere Prüfung den gewünschten Zustand wählen, etwa „Alarm aktiv“, „Entriegelt“ oder „Spind belegt“.
- Die Folge stoppt bei der ersten Abweichung. Nach einer Änderung der Einstellungen die aktuelle Ansicht laden und die Folge von Beginn an wiederholen. Die Uhrzeit betrifft die Tarifzeitprobe. Die Fristen für QR-Codes und Doppelscans verwenden die reale Laufzeit.

## Dateiformat für den Editor

Der Editor liest eine JSON-Datei mit der Versionsnummer 1 und maximal 40.000 Byte. Zur Wiederverwendung des ersten Beispiels genügt folgender Inhalt.

```json
{
  "version": 1,
  "steps": [
    {"action": "visit", "number": 4, "scenario": "no_contact", "clock": "14:00", "expect": "no_contact"},
    {"action": "resolve_failed", "number": 4, "expect": "visits_10"}
  ]
}
```

## Lokale Schnittstelle

`sim.custom_catalog` liefert Aktionsnamen, erlaubte Erwartungen je Aktion, Vertragsbezug, Störungen und die Höchstzahl der Schritte. `sim.custom` verwendet dieselbe authentifizierte lokale Leitungssitzung wie das Spiel. Die aktuelle `revision` aus `sim.state` einsetzen. Der folgende Aufruf setzt als Beispiel die Anfangsversion 0 voraus.

```json
{
  "op": "sim.custom",
  "_site": "Nord",
  "revision": 0,
  "steps": [
    {"action": "visit", "number": 4, "scenario": "no_contact", "clock": "14:00", "expect": "no_contact"},
    {"action": "resolve_failed", "number": 4, "expect": "visits_10"}
  ]
}
```

Jeder Schritt benötigt `action` und `expect`. Die relative Nummer `number` liegt zwischen 1 und 7 und hat den Standardwert 1. Für Besuchsaktionen gelten ohne `clock` und `scenario` die Studioeinstellungen. Ein ausdrücklich gesetztes `scenario` überschreibt die Voreinstellung für diesen Schritt. `pay` kann mit `amount` einen Teilbetrag in ganzen Cent verwenden. Ohne Betrag wird der Rest des Erstbelegs angesetzt. `advance` akzeptiert `seconds` von 1 bis 3600 und verwendet sonst die eingestellte Meldezeit.

Das Ergebnis enthält Standort, Versionsnummer, Gesamterfolg, Zahl der ausgeführten Vergleiche und pro Schritt die Felder `label`, `expected`, `actual` und `passed`. Der Server prüft sämtliche Schrittdefinitionen vor dem ersten Spielzug. Eigene Programmaufrufe, QR-Rohdaten, Adressen und Dateipfade gehören nicht zur Schnittstelle.
