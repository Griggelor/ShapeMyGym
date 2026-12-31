# KI-Verwaltung und lokaler MCP-Zugang

Der Teststand stellt fünf Werkzeuge bereit. Direkte Schaltflächen, eine lokale Stichwortsuche, ein optionales Sprachmodell und ein externer MCP-Client verwenden dieselben Lesefunktionen. Ein Sprachmodell, dessen Gewichte und eine Cloud-Verbindung werden für die Offlinefunktionen nicht benötigt. Im Paket sind weder ein Sprachmodell noch Online-Zugangsdaten enthalten.

## Erster Durchlauf im Demomodus

1. Als Leitung in Nord anmelden und den Assistenten öffnen.
2. **Partnergutschriften** anklicken. Der vorgegebene offene Bericht enthält 97 erwartete und 96 bestätigte Einheiten. Die angezeigte Differenz stammt aus der Anwendung.
3. **Prüfaufgabe vorschlagen** wählen. Der Vorschlag ist 15 Minuten gültig. Vor einer Übernahme sind Bericht und Quelle sichtbar. Im ersten Test kann die Leitung selbst die Freigabe erteilen. Es gibt keine vorgeschriebene zweite Person.
4. Unter **Freigaben** die Aufgabe übernehmen. In der Aufgabenliste erscheint genau ein interner Prüfauftrag. Es wird keine Forderung angelegt, keine Nachricht verschickt und kein Zahlungsvorgang ausgelöst.
5. Als Service anmelden. Nun stehen Standortbericht und Einlassprüfung zur Verfügung. Beim Grund einer Ablehnung wird ein gespeicherter Scan gelesen, ohne den Partner erneut nach Zutritt zu fragen.
6. Als Leitung unter **KI-Verwaltung** die Werkzeuge pro Rolle und Standort auf „Gesperrt“, „Nur lesen“ oder „Lesen + vorschlagen“ stellen. Änderungen deaktivieren bisherige MCP-Schlüssel und lassen offene Vorschläge dieses Standorts verfallen. Bei Abschaltung bleiben Verträge, Zahlungen und Zutrittslogik unabhängig verfügbar.

Die Stichwortsuche erkennt Themen wie „Wie lief der Tag?“, „Welche Gutschrift fehlt?“, „Einlass abgelehnt“ oder „Offene Beiträge“. Sie zeigt pro Frage eine Auswertung. Einlass bezieht sich auf den letzten abgelehnten oder unklaren Vorgang unter den letzten 100 sichtbaren Scans. Bei Beiträgen erscheint der am frühesten fällige offene Posten. Die Assistenz im Mitgliederfenster filtert diese Auswertungen auf die aktuelle Akte. Die Stichwortfunktion ist keine generative KI.

### Zusammenfassung und Kosten

Der geplante Tagesbericht wird als interner Entwurf beim ersten Aufruf des Standorts durch die Leitung ab der konfigurierten Berliner Stunde erstellt. Bei ausgeschalteter Anwendung gibt es keinen Hintergrunddienst. Ein Bericht zeigt einen Zwischenstand und wird am selben Tag nicht erneut erzeugt. Die Aufrufe zählen für alle Benutzer eines Standorts gemeinsam. Der Tagesbericht verwendet feste Kennzahlen und verbraucht kein Modellbudget.

Je Frage ist höchstens ein Werkzeug zulässig. Direktabfragen, Vorschläge und MCP-Werkzeugaufrufe zählen für das Tages- und Monatslimit. Modellanfragen einschließlich Verbindungstest reservieren vorab eine Einheit und den konfigurierten kalkulatorischen Centbetrag. Fehlversuche verbrauchen diese Reservierung ebenfalls. Die Kosten dienen der internen Planung. Es erfolgt keine externe Kostenabfrage oder Abrechnung.

## Optionales lokales Sprachmodell

1. Einen vertrauenswürdigen, rein lokalen Dienst mit OpenAI-kompatiblem Chat-Endpunkt und Funktionsaufrufen starten. Als Kandidaten lassen sich Gufo oder Lemonade mit einem werkzeugfähigen Modell testen. Die Kompatibilität der konkreten Kombination ist separat zu prüfen.
2. Unter **KI-Verwaltung** Modell-ID, Port und Zeitlimit eintragen. Das Ziel ist fest auf `http://127.0.0.1:<Port>/v1/chat/completions` eingestellt. Keine externen Weiterleitungen, Proxys oder authentifizierungspflichtigen Ziele verwenden.
3. Speichern und **Gespeichertes Modell testen** anklicken. Der Test erwartet genau einen erlaubten Funktionsaufruf ohne Parameter. Ein leeres Modellfeld aktiviert den reinen Offlinebetrieb.
4. Im Assistenten eine kurze Frage ohne personenbezogene Angaben stellen. Die Software sendet nur die eingegebene Frage, die Systemanweisung und die freigegebenen Namen und Beschreibungen der Lesewerkzeuge. Die Geschäftsdaten und Ergebnisse der Werkzeuge bleiben im Fachsystem. Der Modellserver darf die Frage selbst nicht an einen Cloud-Dienst weiterleiten. Das kann die Studioverwaltung nicht überprüfen.
5. Modellantworten mit mehreren Aufrufen, freien Parametern, ungeeigneten Werkzeugen oder ohne Werkzeugwahl führen zu keiner Ausführung. Das Ergebnis wird aus dem Fachsystem formuliert. Der Modelltext ist keine Entscheidungsgrundlage. Bei fehlendem Modell bleibt die direkte Abfrage über Schaltflächen möglich.

## Lokalen MCP-Host verbinden

Unter **MCP-Zugänge** ein am Standort berechtigtes Konto und die Laufzeit von 1 bis 30 Tagen wählen. Mit möglichst wenigen Rechten beginnen. Ein Schlüssel ist an Konto, Benutzerstand, Standort und Rollenprofil gebunden. Der Schlüssel wird einmalig angezeigt. Er gehört in die Geheimnisverwaltung des lokalen Clients. Keine echten Schlüssel im Quellcode, in Git, in geteilten Konfigurationsdateien oder Gesprächsprotokollen speichern.

Der MCP-Host startet `mcp_stdio.py` als eigenen Prozess über den Interpreter im Paket. Die folgende Schablone setzt einen Entpackort C:\ShapeMyGym voraus. Pfade anpassen und die Variablen gemäß den Möglichkeiten des Hosts hinterlegen. Der Wert des Beispielschlüssels funktioniert absichtlich nicht.

```json
{
  "mcpServers": {
    "shapemygym": {
      "command": "C:\\ShapeMyGym\\runtime\\python.exe",
      "args": ["-B", "C:\\ShapeMyGym\\mcp_stdio.py"],
      "env": {
        "SHAPEMYGYM_MCP_TOKEN": "HIER_AUS_DER_HOST_GEHEIMNISVERWALTUNG_EINSETZEN",
        "SHAPEMYGYM_DB": "C:\\ShapeMyGym\\daten\\studio.sqlite3"
      }
    }
  }
}
```

Unter Linux das ausführbare Python und den absoluten Skriptpfad des Projekts verwenden. Die Datenbank muss bereits über die Studioanwendung angelegt sein. Für den leeren Arbeitsbereich den entsprechenden Datenbankpfad aus dem Startfenster übernehmen. Für jede Umgebung eigene Schlüssel erstellen.

Der Server öffnet keinen Netzwerkport. Er verarbeitet UTF-8-JSON-RPC über stdio mit einer Nachricht je Zeile bis 64 KiB. Unterstützt werden Initialisierung, Ping, Werkzeugliste und Aufrufe im sitzungsbasierten MCP-Format bis einschließlich 2025-11-25. Kein Remote-MCP, kein OAuth und keine Zusage für neuere Protokollstände. Bei Widerruf, Ablauf, deaktiviertem Konto oder geänderten Berechtigungen ist der nächste Aufruf gesperrt. Bereits erhaltene Daten bleiben beim Client. Die lokale Datenbank ist kein Sicherheitsbereich gegenüber demselben Betriebssystemkonto. Den Client nur auf einem vertrauenswürdigen Rechner betreiben.

| Werkzeug | Parameter | Ergebnis |
|---|---|---|
| studio_status | keine | Vertragsbestand, Vertragsstarts und Scans am Standort |
| zutritt_erklaeren | keine | Letzter sichtbarer Ablehnungsgrund mit Ereignisnummer |
| partner_abgleich | keine | Offene Abweichung je zugänglichem Bericht |
| offene_beitraege | keine | Ältester fälliger offener Testposten und Restsumme in Cent |
| aufgabe_vorschlagen | tool, ref, stamp aus einer Leseantwort | Interner Vorschlag zur Prüfung in der Software |

Die angezeigte Werkzeugliste hängt von den geltenden Rechten ab. Der Vorschlag benötigt eine gültige Vorgangsnummer und den unveränderten Datenstand. Kurze Zeit später eingegangene Zahlungen oder korrigierte Berichte verhindern die Übernahme eines überholten Entwurfs. Der Vorgang kann dann verworfen und die Abfrage wiederholt werden. Die Werkzeuge bieten weder allgemeine Datenbankabfragen noch Änderungen von Stammdaten, Türen, Kassen, Mandaten oder Verträgen. Das zentrale Protokoll zeigt die letzten 40 erfolgreichen Aufrufe und Modellereignisse. Es enthält keine vollständigen Fragen und keine Schlüssel. Für den Testbetrieb gibt es keine automatisierte Löschfrist für diese Daten.

## Nachweise und Grenzen

- Die reguläre Testsuite nutzt die Python-Standardbibliothek, testet einen getrennten stdio-Prozess und einen lokalen HTTP-Modellnachbau. Die Testdatenbanken liegen in temporären Ordnern.
- Für den unabhängigen MCP-Gegencheck außerhalb des portablen Pakets kann eine eigene Entwicklungsumgebung mit dem extern installierten Python-SDK 1.29.0 und `python scripts/check_mcp_sdk.py` verwendet werden. Die Anwendung selbst hat keine SDK-Abhängigkeit.
- Vor Echtbetrieb fehlen unter anderem die Verifikation des eingesetzten Modells und MCP-Hosts, eine Mehrbenutzer- und Datenschutzabnahme, Regelungen zu Datensicherung und Protokollaufbewahrung sowie eine Prüfung des Einsatzrechners. Für einen öffentlichen Endpunkt ist ein separates Systemkonzept nötig.
