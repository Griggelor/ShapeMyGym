# ShapeMyGym · Betreiber und Standort einrichten

ShapeMyGym ist der Produktname. In jedem Standortprofil lässt sich ein eigener öffentlicher Auftritt hinterlegen. In der Demo verwenden beide Studios zunächst die Produktmarke. Das fiktive **Beispielstudio** mit dem Betreiber **Musterbetrieb** lässt sich zum Vergleich nur in Studio Süd einrichten.

Ein Wechsel des Studiologos ändert die [Nutzungsrechte](../LICENSE.md) an der Software nicht. Name und Adlerlogo dürfen als Bestandteil der erlaubten Nutzung angezeigt werden. Die Privatlizenz erlaubt keine Vermarktung eigener Angebote unter den Kennzeichen von ShapeMyGym.

## In wenigen Schritten zum eigenen Logo

1. Im Manager als **Studioleitung** anmelden und oben den gewünschten Standort wählen. Das Paket enthält die zwei Standortkennungen `Nord` und `Sued`.
2. Unter **Einstellungen** im **Standortprofil** bei Bedarf den Anzeigenamen ändern, etwa in „Kursstudio“. Mit **Standort speichern** abschließen. Standortprofil und Marke nacheinander bearbeiten, da jede Speicherung die Seite aktualisiert.
3. Im Abschnitt **Betreiber & Marke** den Markennamen, optional die Betreiberfirma und eine Akzentfarbe eintragen. Das Team und angemeldete Mitglieder können diese Angaben sehen. Nur für die Veröffentlichung vorgesehene Inhalte verwenden.
4. Über **Logo auswählen** ein PNG-, JPEG- oder WebP-Bild bis 5 MiB und höchstens 4096 Pixel pro Seite öffnen. Ein quadratisches Symbol mit gutem Kontrast auf Weiß funktioniert auch in der schmalen Navigationsleiste. Die Vorschau zeigt das Ergebnis.
5. Mit **Marke speichern** übernehmen. Im verbundenen Simulator beim nächsten Abruf des Spielstands prüfen. In der verbundenen Mitglieder-App die Startseite aktualisieren. Beim Wechsel auf den anderen Standort bleibt dessen bisherige Marke bestehen.

**Logo entfernen** stellt in der Vorschau das ShapeMyGym-Symbol wieder her. **ShapeMyGym als Vorlage** setzt außerdem Markenname, Betreiberfirma und Akzentfarbe auf die Standardwerte zurück. Beides erst mit **Marke speichern** übernehmen. Der Anzeigename des Standorts bleibt erhalten.

## Übernehmen und sichern

Die Datei `Beispiele/Marke-Sued.json` enthält eine vollständige Testmarke einschließlich Wellenlogo. Sie ist für den Import in Studio Süd vorbereitet.

Mit **Gespeicherte Marke exportieren** die zuletzt gespeicherte Fassung als JSON-Datei sichern. Über **Marke einlesen** an einem Manager mit derselben Standortkennung in der Vorschau prüfen und anschließend speichern. Dieses Beispiel verwendet das Standardsymbol von ShapeMyGym.

```json
{
  "format": "shapemygym.brand/1",
  "site": "Sued",
  "name": "Beispielstudio",
  "operator": "Musterbetrieb",
  "accent": "#007976",
  "logo": ""
}
```

Die Datei umfasst ausschließlich diese sechs Felder. Sie enthält weder Zugangsdaten noch Personalregeln oder Mitgliederdaten. Anzeigename, Betriebsart und Zeiten haben einen eigenen Standortprofil-Export. Eine vollständige Sicherung der verbundenen Laborumgebung enthält auch die gespeicherten Marken. Die Wiederherstellung setzt den gesamten gesicherten Stand zurück. Für eine einzelne Marke genügt der JSON-Import.

## Was sich ändert

| Bereich | Wirkung |
| --- | --- |
| Manager | Nach der Anmeldung zeigt die Navigation die aktive Marke. Der Standortwähler verwendet für den aktiven Standort den eingestellten Anzeigenamen. |
| Monatsanalyse | Der Druckkopf zeigt beim Drucken auch älterer Berichte das aktuell geladene Logo, die Marke, ggf. den Firmennamen und den Standort. Archiv, Kennzahlen, Prüfsumme und JSON-Export bleiben unverändert. |
| Simulator | Der verbundene Manager liefert den passenden Auftritt. Die Darstellung ändert keine Trainingsdaten, Zutrittsregeln oder Zufallsfolgen. |
| Mitglieder-App | Nach der Anmeldung kommen die öffentlichen Angaben über die Startseite vom Manager des Standorts. Die separate Offline-Demo hat keine Verbindung zu diesem Profil. |
| Software und Schnittstellen | ShapeMyGym bleibt die Produktbezeichnung. Eine Änderung löst weder ein Update des installierten App-Symbols noch Änderungen an Store-Einträgen, Verträgen, Rechnungsdaten, Zugangsdaten, Standortkennungen oder Partnerkonten aus. |

Die Akzentfarbe erscheint auf Zierlinien und dem Studioschild. Für Navigation, Schaltflächen und Links in Manager und App verwendet ShapeMyGym abgeleitete hellere oder dunklere Töne. So bleiben auch sehr helle Betreiberfarben auf weißen Flächen lesbar. Für den Standardwert `#18675F` gilt die ShapeMyGym-Farbpalette.

Die Konfiguration gilt pro Standort im jeweiligen Datenbestand. Sie erstellt keine neuen Standorte oder getrennten Mandanten. Für denselben Auftritt an beiden Standorten die Angaben je Standort hinterlegen.

## Schnittstelle und Prüfung

Die Markendatei verwendet UTF-8 und hat maximal 56 KiB. Jedes Feld kommt genau einmal vor. Der Markenname hat 1 bis 40 Zeichen, der optionale Firmenname bis 60. Beide beginnen mit einer Zahl oder einem Buchstaben und lassen gebräuchliche Satzzeichen wie `&`, `-`, `/` und Klammern zu. Die Akzentfarbe wird als sechsstelliger Hexwert mit `#` gespeichert.

Der Browser passt das lokale Bild proportional in ein transparentes Quadrat von 96 × 96 Pixeln ein. Das Profil enthält nur die resultierenden Pixel, weder Originaldatei noch Dateinamen oder EXIF-Metadaten. `logo` ist leer oder enthält genau 49 152 Base64-Zeichen für 36 864 RGBA-Bytes in Zeilenreihenfolge. Der Manager prüft Länge, Zeichensatz und sichtbare Pixel. Es gibt keine externen Bildquellen, SVG-Dateien oder unmittelbar eingebettetes HTML.

| Manager-Operation | Ein- und Ausgabe |
| --- | --- |
| `studio.brandRead` | Ohne Parameter. Liefert den gespeicherten Auftritt mit zusätzlicher Standortanzeige `label` und Versionsnummer `revision`, anfangs 0. |
| `studio.brandPreview` | `source` enthält die Markendatei als Text. Liefert das geprüfte `profile`, ohne Änderungen zu speichern. |
| `studio.brandSet` | Erwartet `profile` mit den sechs Feldern, `confirmed=true`, die gelesene `revision` und eine neue `request_id` aus 12 bis 72 lateinischen Buchstaben, Ziffern, Bindestrichen oder Unterstrichen. Antwort mit `brand` und `repeat`. |

Diese drei Operationen erfordern die Rolle `admin`. Bei konkurrierenden Änderungen schützt Fehler 409 vor dem Überschreiben eines neueren Standes. Dieselbe Anfrage mit gleicher Kennung liefert die aktuelle Marke mit `repeat=true`. Eine Wiederholung stellt keine alte Fassung wieder her. Das Änderungsprotokoll nennt die Version und die Logoart. Der digitale Zwilling zeichnet Lese- und Vorschauaufrufe nicht auf und verarbeitet eine Aktualisierung ohne Logo oder Firmennamen.

`state.brand` enthält den aktiven Auftritt für die Oberfläche. Über das optionale Merkmal `brand.v1` teilt der getrennt gestartete Manager dem Labor mit, dass es dieses Profil abrufen darf. Im Simulator erscheint es unter `sim.state.brand` und nach Aktionen im zurückgegebenen Zustand. Ohne dieses Merkmal benötigt der Simulator keine zusätzliche Operation. Der Vertrag `facility.v1` bleibt unverändert.

In `member.home` ist `brand` optional. Ohne angepasste Marke und mit ursprünglichem Standortnamen bleibt die bisherige Antwort unverändert. Die App kann dann den ShapeMyGym-Standard verwenden. Der angemeldete Benutzer bestimmt den sichtbaren Standort über seine Berechtigung.

## Produktname und Betreiberlogo getrennt pflegen

Für eine Umgestaltung eines Studios genügt das Profil des Standorts. Die technischen Kennungen bleiben dabei erhalten. Der Produktname und der Aufbau der Wortmarke sind unabhängig von diesen Einstellungen.

Für eine spätere Änderung des Produktnamens sind vier Stellen wichtig.

1. Den Standard in `app/branding.py` und die Texte der Anwendungen, Starter und Anleitungen abgleichen. Bereits gespeicherte Betreiberangaben gehören zum Standort.
2. Die Buchstabenkonturen und Abmessungen in `scripts/adler.mjs` anpassen. Mit `node scripts/adler.mjs --web-only` die Webgrafiken erzeugen und das Schild in der Simulation prüfen. Die Pfade für Adler und Kreis bleiben eigenständig.
3. Die [Mobilansichten](Mobil323.md) aus den Webdateien neu erstellen. Änderungen an Paketkennungen, Dateiformaten und Umgebungsvariablen separat planen. Sie können einen eigenen Umstieg für vorhandene Installationen erfordern.
4. Mit `python -B -m unittest tests.test_produkt324 tests.test_wordmark324 tests.test_brand314` die Standardansicht, die Kennungen und die Wortmarke prüfen. Die [Freigabeprüfung](Freigabe323.md) mit einer privaten Liste früherer Namen wiederholen.

## Lokal nachprüfen

Die fünf Tests in `tests/test_brand314.py` prüfen Rollen, Standorttrennung, Vorschau, Dateigrenzen, konkurrierende Schreibvorgänge, Wiederholungen, getrennte Manager- und Laborverbindungen sowie die Wiederherstellung aus einer Sicherung.

```sh
sh linux-python.sh -B -m unittest -v tests.test_brand314
```

Für eine Sichtprüfung in der Testumgebung eine Marke in Nord einrichten, den anderen Standort aufrufen, den unveränderten Auftritt prüfen und anschließend die gespeicherte Datei in Nord wieder einlesen. Vor **Marke speichern** muss der bisherige Stand im Simulator sichtbar bleiben.

Für die Ausgabe 3.14 wurde der Wechsel am selben temporären Simulator auch über getrennt gestartete Prozesse geprüft. Nach dem Speichern der Marke mit Manager 0.13 zeigten die Vergleichsmanager 0.12 und 0.11 weiterhin ihre gewohnte Ansicht ohne Markenfeld. Nach der Rückkehr zu 0.13 waren Name, Firma, Logo und Revision erhalten. Bei der Browserprüfung mit 1440, 390 und 320 Pixeln Breite wurden Logoauswahl, Vorschau, Import und erneutes Speichern mit einem Testbild geprüft. Die verbundene App-Vorschau behielt Marke, Farbe und Logo auf den Ansichten „Start“ und „Hinweis“ bei 320 und 390 Pixeln Breite. Beim Aufruf von `window.print` wurde der Druckkopf der ersten Monatsberichtsversion im Browser geprüft. Das Archiv enthielt weiterhin keine Markenfelder. Ein physischer Ausdruck war nicht Teil der Prüfung.
