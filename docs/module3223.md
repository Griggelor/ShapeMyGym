# ShapeMyGym 3.27.0 · Anwendungen und Speicher prüfen

## Was sich für die Studioleitung ändert

Unter **Einstellungen → Werte, Speicher und Verlauf** steht die Belegung für den gewählten Standort. Die Darstellung enthält nur Zahlen und feste Bezeichnungen. Sie ruft keine Fotos ab und zeigt weder Namen noch Texte an. Für die Zählung gilt die Standortberechtigung der angemeldeten Leitung.

1. In Nord als Studioleitung anmelden und den Bereich aufklappen. Die Felder zeigen die gespeicherte Version, die Vorgaben und die Grenzen der Eingabe. Die numerischen Grenzen sowie die maximale Länge des Anzeigenamens kommen aus dem Regelwerk des Servers.
2. Unter **Speicher** Mitglieder, Belege, Aufgaben, Verträge, Kurse und Buchungen vergleichen. Die sechs Inhaltsgruppen zeigen jeweils Anzahl und Größe.
3. Auf Sued wechseln und die Anzeige erneut öffnen. Die Inhalte beziehen sich auf Sued. Die Größe der Datenbank darunter gilt für beide Standorte zusammen.
4. Eine frühere Profilfassung kann als Entwurf geladen werden. Die Übernahme erfordert weiterhin eine Bestätigung und erzeugt eine neue Version.

| Anzeige | Was gezählt wird |
| --- | --- |
| Vertragstexte | Inhalt des Textfeldes in den zugeordneten Dokumenten |
| Posteingänge | Gespeicherte Einträge des Postfachs einschließlich ihrer Metadaten |
| Hinweisfotos | Separat abgelegte Bilddatensätze einschließlich Kodierung, höchstens 24 pro Standort und acht pro Mitglied |
| Profilverlauf | Gespeicherte Fassungen des Standortprofils |
| Klärvermerke | Einzelne Bearbeitungsschritte zu alten Vertragsabschlüssen |
| Journaltexte | Detailtext der zugeordneten Journalzeilen, einschließlich des Vermerks beim Rückspiel |

**Erfasste Inhalte** summiert die angegebenen Felder in gespeicherten Bytes. Den Wert nicht zur Datenbankgröße addieren. Die Größe der gesamten SQLite-Datenbank ergibt sich aus der Seitenzahl und Seitengröße. Intern wiederverwendbare Seiten sind darin bereits enthalten. Die Anzeige sagt nichts über freien Speicherplatz auf dem Laufwerk aus. Separate Protokolldateien, Sicherungen, Datenbank-Nebendateien und Arbeitsspeicher sind noch nicht einbezogen.

## Welche Anwendung welche Dateien erhält

| Bereich | Aktueller Stand |
| --- | --- |
| Verwaltung | 34 Dateien für die Verwaltungsoberfläche. Empfang, Scanner und Abrechnung liegen in reception.js. Die Verwaltung bietet am Einzelplatz zusätzlich die Mitgliedervorschau. |
| Backend | Der Dienst lädt beim Start nur ausdrücklich benannte Webdateien. Der Fachservice lässt sich unabhängig davon mit einer Testdatenbank verwenden. Er entscheidet weiterhin über Rollen und Standorte. |
| Studio und Simulation | Das separat gestartete Labor erhält nur die 30 Dateien der Spielwelt. Der kombinierte Übungsmodus hat weiterhin auch die Verwaltungs- und Mitgliederansicht. |
| Mitglieder-App | 16 Dateien für die lokale Webansicht, davon vier gemeinsam mit der Verwaltung. Beim Start erhält der eigene App-Port eine eigene Dateiliste. Der geschützte Testplatz ergänzt seine beiden Startdateien. |

Die Mitgliederansicht benötigt für den Ausweis nur den QR-Zeichner. Die bisherige Webdatei war 31.526 Byte groß. Die gemeinsame Datei enthält jetzt ausschließlich den 491 Byte großen Zeichner. Die zusätzlichen Empfangsfunktionen werden in der Verwaltungsoberfläche geladen. Die vorhandenen Dateinamen der gebündelten App bleiben erhalten. Die APK ist unverändert. Die Trennung der Dateien ersetzt keine Berechtigungsprüfung am Dienst.

## Modulprüfung wiederholen

**66_Modulpruefung.cmd** prüft unter Windows das mitgelieferte Verzeichnis. Unter Linux dient dazu `sh linux-python.sh -B scripts/modulpruefung3223.py`. Die Prüfung braucht weder Studiokonten noch einen laufenden Server.

Das [Modulverzeichnis](MODULVERZEICHNIS3223.json) erfasst die Quelltexte der Python-Startprogramme und des Anwendungspakets, die HTML-, CSS- und JavaScript-Dateien unter web sowie die Android- und iOS-Anwendungsquellen. Tests, Hilfsskripte, generierte Kopien, Laufzeiten, Schriftdateien und Binärprogramme gehören nicht zur Quelltextzählung. Die Dateilisten der Dienste enthalten die benötigten Schriften.

- **files** ordnet die Quellen einem Bereich zu. Python-Einträge nennen erkannte Importe, Tabellen, Konstantennamen und Fundstellen für Datenbankzugriffe, Dateien und Umgebung. Bei den Webquellen sind unter anderem Dateiverweise und direkt erkennbare Aufrufe enthalten. Zusammengesetzte Aufrufe stehen zur Prüfung unter dynamicCall. Es werden keine Werte aus der Laufzeitumgebung eingelesen.
- **registry** enthält die Webdateien, Mitgliederwege, das Laborprotokoll, die bekannten Diagnosenamen, die Profilregeln und die erfassten Speichergruppen. Ein Diagnosename gewährt weder Zugriff noch die Zusicherung einer öffentlichen Schnittstelle.
- **counts** zählt jede erfasste Quelldatei einmal. Gemeinsam genutzte Darstellungsdateien, Betriebsoberflächen und Testpartner werden separat ausgewiesen.

Die Prüfung erkennt unter anderem direkte unerlaubte Python-Importe aus der Spielwelt, fremde Aufrufe im Mitgliederfrontend, Abweichungen zwischen Einstiegsseite und Dateiliste sowie unerwartete Browser-Speicherzugriffe. Sie arbeitet statisch. Indirekte Aufrufe, dynamisches SQL, gleichnamige Hilfsfunktionen und zusammengesetzte Umgebungsnamen erfordern weiterhin eine Sichtprüfung. Die Dateizählung der nativen Projekte ersetzt keinen Geräte-Build.

Bei einer beabsichtigten Änderung zuerst die betroffenen Grenzen und Berechtigungen prüfen. Nur im Entwicklungsstand das Verzeichnis mit `--write` erneuern und die Änderungen im Vergleich prüfen. Ein erneuter Lauf ohne Option muss anschließend erfolgreich sein. Die Tests unter tests/test_module3223.py prüfen unter anderem absichtlich abweichende Listen und Aufrufe.

## Speicherorte und Kompatibilität

[Die zentrale Speicherverwaltung](../app/storage3223.py) bündelt die Speicherpräfixe für aktuelle Profile, Profilhistorie, Quittungen, Betriebsdaten und Klärvermerke sowie die Fotoanzahlgrenzen. Die Fachmodule behalten die inhaltliche Prüfung. Unter `registry.storage.prefixes` stehen auch die Präfixe für Studioauftritt und dessen Quittung, Ferndienst, Standortgeräte und Kontrolljournal.

Seit R5 enthält `registry.profiles.fields` alle vier Grundfelder sowie die Fotogrenzen pro Standort und Mitglied. Die Startreferenzen in `registry.process` nennen Zuständigkeit und Geltungsbereich. Nur vier sind im Prozesskatalog der Leitung als Ja/Nein-Angabe sichtbar. Acht weitere sind intern. Die Prüfung gleicht die deklarierten Namen mit den Python-Anwendungen ab und erfasst zusätzlich Projektvariablen aus Hilfsskripten und Startdateien. Werte werden dafür nie abgefragt. Für neue Startschalter vollständige, feste Variablennamen verwenden und die Zuständigkeit in `app/settings322.py` ergänzen.

| Präfix | Geltungsbereich | Inhalt |
| --- | --- | --- |
| `remote.1.` | Standort | Meldungen, Zuständigkeiten und Quittungen des Ferndiensts |
| `edge.1.` | Standort | Status der Geräteanbindung, Alarme und ausstehende Bestätigungen |
| `journal330.` | Gesamte Laborinstallation | Kennung des Übungsbestands, zuständige Instanz, letzter übernommener Auftrag und Übergabevermerk |

Die ersten beiden Präfixe erhalten die Standortkennung, etwa `remote.1.Nord.` oder `edge.1.Sued.`. Im [Kontrolljournal](../app/kontrolljournal330.py) gelten die vier Schlüssel `journal330.lab`, `journal330.owner`, `journal330.position` und `journal330.transition` gemeinsam für beide Standorte. Sie liegen in der Tabelle `meta` des Übungsbestands. Eine separate Datenbank enthält den Journalstand in `head` und die Aufträge in `events`.

Die Modulprüfung vergleicht die im Quelltext deklarierten Schlüsselnamen mit der zentralen Liste und prüft die beiden Journal-Tabellennamen. Unter `registry.storage.journal` stehen ausschließlich Zuständigkeit, Geltungsbereich und Schlüsselnamen. Gespeicherte Kennungen und Auftragsinhalte erscheinen weder im Verzeichnis noch in der Standortbelegung. Die sechs Inhaltsgruppen und die Felder der Profilantwort bleiben unverändert.

Der getrennte Gerätezugang verwendet weiterhin die festgelegten v1-Aufrufe. Die Android-, iOS- und Vorschauverzeichnisse lassen sich über `sh linux-python.sh -B scripts/mobile_assets311.py --check` mit der Quelle vergleichen. Im Test werden ausschließlich lokale Übungsdaten verwendet.

## Grenzen des Eigenbetriebs

Die Sitzung und der Gerätezugang bleiben an den Prozess gebunden. Die getrennte Übernahme auf einen zweiten Rechner, eine replizierte Datenhaltung und ein Nachweis im mehrtägigen Betrieb stehen aus. Betreiber- und Gerätewerte, weitere Speicherorte und Grenzen für Zwischenspeicher bleiben Gegenstand der nächsten Ausbaustufen.

[Aktueller Prüfstand](../STATUS.md) · [Architektur und Abnahmekriterien](Architektur_Eigenbetrieb.md)
