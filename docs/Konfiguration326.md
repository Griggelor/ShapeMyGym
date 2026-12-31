# Standortprofil, Fotogrenzen und Speicher

Die Studioleitung öffnet **Einstellungen → Standortprofil**. Die Kennung und die wirksame Version stehen direkt über dem Formular. Unter **Werte, Speicher und Verlauf** stehen gespeicherte Werte, Quellen, Grenzen und frühere Fassungen. Die Mitglieder-App erhält keine Profilverwaltung.

## Fotogrenzen ändern

1. Standort und gespeicherte Version prüfen. Die Höchstzahl je Mitglied muss kleiner oder gleich der Standortgrenze sein.
2. Beide Grenzen eintragen. Im Entwurf die geänderten Werte und den betroffenen Standort prüfen.
3. **Standort speichern** legt eine neue Version an. Die nächste neue Bildbeilage wird in derselben Schreibtransaktion wie der Hinweis gegen beide Grenzen geprüft.

| Regel | Standard | Zulässig | Einheit |
| --- | ---: | ---: | --- |
| Alle Hinweisfotos am Standort | 24 | 1–24 | gespeicherte Fotos |
| Hinweisfotos eines Mitglieds am Standort | 8 | 1–8 | gespeicherte Fotos |

Sind bereits sechs Fotos gespeichert und die Leitung senkt die Standortgrenze auf vier, bleiben alle sechs abrufbar. Neue Hinweise ohne Bild sind weiterhin möglich. Ein weiteres Foto wird wieder zugelassen, wenn beide Grenzen Platz lassen. Keine dieser Änderungen entfernt Dateien, Verträge oder Belege.

Speichern zwei Arbeitsplätze dieselbe Version, erhält der zweite nach der ersten erfolgreichen Übernahme den Konflikt `409 DB_CONFLICT`. Einstellungen neu öffnen, die bestätigten Werte vergleichen und einen neuen Entwurf prüfen. Die Wiederholung eines bestätigten Auftrags mit identischer Kennung und identischem Inhalt erzeugt keine weitere Version. **Als Entwurf laden** holt alte Werte ins Formular. Erst die Bestätigung erstellt eine neue Revision.

## Schnittstelle und Herkunft

`state.facility` meldet der Leitung die unterstützte `catalogVersion`, `photoRules`, `limits` und die maximalen `profileBytes`. `studio.profileCatalog` liefert auf Anforderung den erweiterten Katalog.

```json
{"_site":"Nord","catalogVersion":2}
```

Der Server prüft Standort und Rolle. Ohne Versionsangabe bleibt die bisherige Katalogansicht mit ihren vier Profilfeldern verfügbar. `before` blättert durch frühere Versionen. `entries` in Version 2 enthält je Einstellung folgende Angaben.

| Felder | Bedeutung |
| --- | --- |
| `key`, `title`, `owner`, `purpose` | Kennung, sichtbarer Name, zuständiges Modul und Zweck |
| `kind`, `unit`, `minimum`, `maximum`, `default`, `value` | Typ, Einheit, Grenzen, Standard und wirksamer Wert. Bei Wahrheitswerten entfallen die Zahlengrenzen. |
| `scope`, `levels`, `origin`, `revision` | Gültigkeitsbereich, zugelassene Ebenen und Quelle. Für den Standort gilt die Profilrevision, für feste Vorgaben die Softwareversion. Prozessreferenzen haben keine gespeicherte Revision. |
| `readRole`, `writeRole`, `change` | Wer sehen und ändern darf und auf welchem Weg. `admin:*` setzt eine Leitung mit allen Standorten voraus. |
| `lifetime`, `effective`, `restart` | Gültigkeitsdauer, Zeitpunkt der Wirkung und Neustartbedarf |

Feste Vorgaben betreffen unter anderem die 4096 Byte große Importgrenze und acht frühere Versionen pro Seite. Die Leitung aller Standorte sieht zusätzlich Diagnosegrenzen und die Angabe von vier Startvariablen für Datenbank, App-Zertifikat, App-Schlüssel und Sicherungshilfe. `referenceOnly` kennzeichnet bei diesen Einträgen ausschließlich die Existenz der Variable im Prozess. Das sagt nichts über ihren Inhalt, ihre Funktion oder die tatsächlich gewählte Datenbank aus. Es gibt keinen freien Variablenzugriff. Die Profil-Exportdatei enthält weder Betriebsangaben noch Schlüssel.

## Datenformat und Rückweg

Die Standortdatei behält das Format `shapemygym.standort/1`. Ein angepasstes Profil kann zusätzlich `"photoLimits":{"site":12,"member":3}` enthalten. Es gelten ganze Zahlen. Ein unvollständiges Objekt oder angehängte Einheiten führen zur Ablehnung. Ohne den Abschnitt gelten in gespeicherten Altprofilen die bisherigen Grenzen. Das Datenbankschema bleibt unverändert.

Ein alter Client, der beim Speichern den Abschnitt auslässt, bewahrt die aktuellen Grenzen. Die neue Oberfläche setzt beim Laden einer älteren Profilversion oder Datei ohne Abschnitt die damaligen Standardwerte in den Entwurf ein. Zur ausdrücklichen Rückkehr zum Standard beide Werte mit 24 und 8 übergeben. Die Speicherung lässt dann den Zusatz im aktiven Profil weg.

**Vor einer Umstellung eine geprüfte Sicherung anlegen.** Ältere Server mit strenger Feldliste können auch eine frühere Version mit ergänzten Grenzen im Verlauf ablehnen. Für einen Rückweg zur alten Software die passende Sicherung vor der Umstellung in einer getrennten Umgebung prüfen. Später entstandene Daten bleiben im neueren Bestand und müssen vor einem produktiven Wechsel abgeglichen werden.

## Speicher richtig lesen

- Die aufgeführten Inhaltsgrößen beziehen sich nur auf den ausgewählten Standort. **Erneut messen** vergleicht die Summe dieser Gruppen mit der vorherigen Messung im geöffneten Formular. Ein Standortwechsel verwirft den Vergleich.
- Im Katalog der Version 2 sieht nur die Leitung aller Standorte die gemeinsame SQLite-Größe, wiederverwendbare Seiten, freien Laufwerksplatz, WAL-Datei, Diagnosedatei und lokalen Kopien. Die Werte überschneiden sich teilweise und lassen sich nicht zu einem Gesamtverbrauch addieren.
- Gezählt werden abgeschlossene lokale SQLite-Kopien mit passendem Bestandsnamen und Zeitstempel im Ordner `Sicherungen`. Die Verwaltung schreibt zunächst eine private Arbeitsdatei. Erst nach Integritäts- und Verweisprüfung erhält die Kopie einen endgültigen Namen. Eine Namenskollision lässt die vorhandene Sicherung unangetastet. Externe Archive, temporäre Dateien und alte Null-Byte-Dateien bleiben außen vor. Bei mehr als 512 Verzeichniseinträgen, einem nicht lesbaren Verzeichnis oder einer Verzeichnisverknüpfung bleibt die Summe unbekannt. Die Messung prüft keine Wiederherstellbarkeit.
- Dateigrößen sind Momentaufnahmen außerhalb der Datenbanktransaktion. Cache-Ziel und Sperrwartezeit sind SQLite-Vorgaben für die aktuelle Verbindung. Tatsächlicher Arbeitsspeicher, Wartezeiten, Warteschlangentiefe, dauerhafte Wachstumskurven und belastbare Warnschwellen bleiben offene Betriebsaufgaben.

## Nachweis

`python -B -m unittest tests.test_konfiguration326 tests.test_settings322 tests.test_message_photo314` prüft temporäre Bestände, Rechte und Typen, parallele Änderungen je Standort, Neustart, Rückspiel, Platzmangel in SQLite und den letzten freien Fotoplatz. Mehrere lokale Dienstobjekte prüfen den Konfliktfall. Das ist keine Freigabe für parallele produktive SQLite-Server.
