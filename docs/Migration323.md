# ShapeMyGym 3.24 · Wechsel aus einem älteren Stand

Das Werkzeug überträgt **einfache lokale Testkopien mit zwei Standorten** in eine neue SQLite-Datei. Nutze ausschließlich eigene, vertrauenswürdige Testdaten. Für die bisherige Installation bleibt der bisherige Programmordner zuständig.

**Getrennt installieren.** Verwende einen neuen Programmordner und neue Serverprofile. Der Wechsel ändert unter anderem die App-Kennungen, den Präfix `SMG-` von Zutrittscodes und Support-IDs sowie die Kennungen für den Datenaustausch. Neue Serverarchive enden auf `.studioarchiv`, neu ausgegebene Geräteprofile auf `.studioprofil`. Durch Umbenennen einer älteren Datei entsteht kein gültiges neues Archiv. Die bisherige Ausgabe mit ihren Schlüsseln getrennt aufbewahren.

## Vorbereitung

1. Alle Dienste der früheren Testinstallation beenden. Eine separate, konsistente Sicherung anlegen. Original, Sicherung und Testordner getrennt aufbewahren.
2. In einem privaten Arbeitsordner eine **weitere Kopie der Sicherung** verwenden. Es muss eine geschlossene, unverschlüsselte SQLite-Datei ohne Begleitdateien sein. Das Ziel muss neu sein und auf einem lokalen Dateisystem liegen, das harte Dateiverweise unterstützt.
3. Im Quellprojekt mit Python 3.12 oder 3.13 genau eine der folgenden Varianten auswählen. Pfade an die eigenen Ordner anpassen. Unter Linux kann der Python-Befehl auch `python3` heißen.

## Aus Version 3.23.0 mit Manager 0.22.0

Diese Variante erhält `Nord` und `Sued`, die Anzeigenamen und die Profilversionen. Sie passt die Formatkennung der Standortprofile einschließlich des gespeicherten Verlaufs an. Als ersten Pfad den **Programmordner der früheren Version** angeben, in dem das Verzeichnis `app` liegt.

```sh
python -B scripts/standortwechsel323.py --von-323 "../programm-323" "../privat/kopie.sqlite3" "../privat/neu.sqlite3"
```

Das Hilfsprogramm liest die Versionsangaben aus `app/link_protocol.py` und die frühere Profilkennung aus `app/settings322.py` als Text. Es führt keinen Programmcode aus dem angegebenen Ordner aus. Prüfe selbst, dass die Kopie aus genau dieser Installation stammt. Die Datenbank enthält nur eine Schemaversion. Bei Standardeinstellungen kann sogar die Profilkennung fehlen. Aus diesen Angaben allein lässt sich die Herkunft der Kopie nicht nachweisen.

## Aus einem älteren Bestand mit anderen Standortkennungen

Diese Variante eignet sich nur für ältere, passende Tabellenstrukturen mit zwei abweichenden Standortschlüsseln. Der erste alte Schlüssel wird `Nord`, der zweite `Sued` zugeordnet. Prüfe die Reihenfolge vorher im alten System. Ein falscher Platz ordnet auch Tarife und Rechte falsch zu.

```sh
python -B scripts/standortwechsel323.py "../privat/kopie.sqlite3" "../privat/neu.sqlite3"
```

Beide bisherigen Kennungen erst auf Nachfrage lokal eingeben. Sie gehören weder in das Repository noch in Prüfprotokolle.

## Prüfen und zurückkehren

Die Quelldatei wird ausschließlich lesend geöffnet. Vor dem Anlegen des Ziels prüft das Werkzeug unter anderem Schema, Tarife je Standort, Anzahl der Zeilen je Tabelle, Journalsumme, Datenverweise, Profilverlauf und Integrität. Bereits vorhandene Ziele bleiben unangetastet.

Nur die neue Kopie in einer isolierten Installation mit dem passenden Startmodus prüfen. Bei einem Arbeitsbestand beispielsweise `python -B studio.py --empty --db ../privat/neu.sqlite3` verwenden. Bei einer Demo entfällt `--empty`. Standorte, Rollen, Mitgliedschaften, Tarife und offene Posten einzeln mit der Quelle abgleichen. Auch Wiederanlauf und Rücksicherung ausprobieren. Bei Abweichungen die neue Kopie verwerfen und mit dem unveränderten alten Programmordner und dessen Daten fortfahren.

## Grenzen

Das Hilfsprogramm lehnt insbesondere unklare Zuordnungen, SQLite-Begleitdateien, Sperrdateien, fremde Schemata, Partner- und Serverprofile, Spielstände, bestimmte Zutritts- oder KI-Daten und unbekannte Metadaten ab. Individuelle Standortnamen aus der Ersteinrichtung werden unterstützt. Bereits eine spätere Änderung mit gespeicherter Vorgangsquittung oder ein eigener Betreiberauftritt kann eine gesondert geprüfte Migration erfordern. Bei einer Ablehnung keine Tabellen, Quittungen oder Begleitdateien manuell löschen.

Fachtexte, Namen und Belege bleiben privat und unverändert. Eine Datenbankmigration anonymisiert keine Nutzerdaten. Vorhandene Installationen, Sicherungen, Zertifikate, Geräte und Schlüssel dürfen nicht ins Quellprojekt kopiert werden. Für 3.24 Testgeräte neu koppeln und Testausweise neu erzeugen. Hinweise zum Android-Paket stehen in der [App-Anleitung](Mobil323.md).
