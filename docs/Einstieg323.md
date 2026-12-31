# ShapeMyGym 3.27.0 · Erste Schritte

Die Demo verbindet eine Studioverwaltung, die Spielwelt und eine Mitgliederansicht mit simulierten Geschäftsvorgängen. Für den ersten Rundgang reichen ein lokaler Browser und die portable Ausgabe. Aus dem Quellprojekt kannst du die Verwaltung mit Python 3.12 oder 3.13 über `python -X utf8 -B studio.py` starten.

Die [Privatlizenz](../LICENSE.md) erlaubt die kostenlose private Erprobung. Ein Studio benötigt bereits für die interne Erprobung vorab eine kostenpflichtige Lizenz. Die Ausgabe 3.27.0 bleibt für lokale Tests bestimmt.

Alle Beispiele verwenden erfundene Daten. Verwende einen eigenen Testordner ohne bestehende Datenbank, private Schlüssel oder echte Mitgliederdaten. Schließe eine alte Installation vor dem Wechsel und bewahre deren Ordner samt Daten getrennt auf.

[Aktuelle Prüfung](Gesamtreview345.md) · [Offene Punkte](BACKLOG.md)

## Den passenden Start wählen

| Ziel | Windows im portablen Paket | Linux im Projektordner |
| --- | --- | --- |
| Verwaltung mit Demokonten | `Start_Windows.cmd` | `sh Start_Linux.sh` |
| Ersteinrichtung ohne Demomitglieder | `Start_Leer.cmd` | `sh Start_Linux.sh --empty` |
| Studio mit laufender Simulation | `01_Simulator.cmd` | `sh Simulator.sh` |
| Mitgliederansicht ohne Server | `29_App_Vorschau.cmd` | [Lokale Vorschau](../mobile/Vorschau/index.html) |
| Testzentrale einrichten | `49_Einrichtung.cmd` | `sh Einrichtung.sh` |

Im Quellprojekt ersetzt der Aufruf `python -X utf8 -B studio.py --empty` den Starter für die leere Einrichtung. Für die Spielwelt lautet das Argument `--simulator`. Die portable Ausgabe vor dem ersten Start vollständig entpacken. Falls sich kein Browser öffnet, die angezeigte Adresse im Browser desselben Rechners verwenden. Die Adresse einschließlich Startkennung bleibt vertraulich.

## Ein Studio umbenennen

1. Die Verwaltungsdemo starten. **Studioleitung** wählen und auf **Studio öffnen** klicken.
2. **Studio Nord** auswählen. Über **Standort einrichten** das Profil öffnen. Als Test einen anderen Anzeigenamen eingeben, etwa „Trainingsraum A“. Die Vorschau prüfen und **Standort speichern** wählen.
3. Zu **Studio Süd** wechseln. Dort sollen Anzeigename, Profil und Fachdaten unverändert sein. Wieder zu „Trainingsraum A“ wechseln und die Änderung im Verlauf nachvollziehen.
4. Über **Einstellungen → Betreiber & Marke** bei Bedarf ein eigenes Symbol und eine Akzentfarbe in der Vorschau ausprobieren. **ShapeMyGym als Vorlage** stellt die Standardmarke im Entwurf wieder her. Eine Änderung am Auftritt wird erst durch Speichern wirksam.

Die Kennungen `Nord` und `Sued` bleiben beim Umbenennen erhalten. Sie verbinden das Profil mit Verträgen, Buchungen und der Spielwelt. Die beiden Anzeigenamen lassen sich in der leeren Ersteinrichtung festlegen. Produktname, Studiobezeichnung und Betreiberangaben sind voneinander unabhängig.

[Standorte einrichten](Standorte323.md) · [Standortprofil und Verlauf](standorte322.md) · [Betreiber und Logo](marke314.md) · [Module und Speicher](module3223.md)

## Drei Abläufe zum Ausprobieren

| Ziel | Vorgehen | Ergebnis prüfen |
| --- | --- | --- |
| Eine Meldung verfolgen | In der Verwaltungsdemo als **Mitglied · privat** die App-Vorschau öffnen. Unter **Hinweis** eine Teststörung melden. Abmelden und als Service im selben Studio den [Posteingang](dialog39.md) öffnen. | Die Nachricht stammt vom richtigen Mitglied. Interne Entwürfe erscheinen erst nach Freigabe in dessen Postfach. |
| Einen Engpass nachstellen | Einen separaten [Spielstand](spielwelt35.md) öffnen und die Stoßzeit auslösen. Eine wartende Person auswählen und den nächsten freien Platz beobachten. | Die Belegung folgt dem Spielstand. Die Daten der eigenständigen Verwaltungsdemo bleiben getrennt. |
| Standorte vergleichen | Als Studioleitung die [Standortübersicht](leitung319.md) aufrufen. Eine Aufgabe prüfen und das Studio wechseln. | Zuständigkeit und Einträge lassen sich je Studio nachvollziehen. Das [Archiv](archiv320.md) wird durch die Ansicht nicht verändert. |

Die eigenständige Offline-Vorschau und die [Android-Demo](host312.md) arbeiten ohne Verbindung zum Manager. Verwende für die erste Tabellenzeile das angemeldete Mitgliederportal. Für gekoppelte Geräte gelten die [Anleitungen zur Mitglieder-App](Mobil323.md).

## Was gehört wohin?

- Die lokale Verwaltung speichert die Demo standardmäßig unter `daten/studio.sqlite3`. Der Starter für die leere Ersteinrichtung verwendet `daten/arbeitsbereich.sqlite3`. Ein erneuter Start öffnet jeweils den vorhandenen Bestand.
- Die Spielwelt hat eigene Spielstände und eine eigene [Sicherung](sicherung.md). Verbindest du die simulierte Verwaltung und die Spielwelt separat, beachte die [Startreihenfolge](ansichten32.md).
- Im [Serverversuch](einrichtung318.md) sind Geräteprofile, Datenbanken, Sicherungen und Schlüssel getrennt zu verwahren. Das [Rückspiel](uebernahme321.md) zuerst in einem isolierten Ordner prüfen. Der [Architekturplan](Architektur_Eigenbetrieb.md) zeigt die noch offenen Nachweise für mehrere Server.
- Die Prüfsummenliste im portablen Paket hilft beim Erkennen beschädigter Dateien. Informationen zum [Quellprojekt und Paketbau](git.md) sowie zum [aktuellen Teststand](../STATUS.md) ergänzen die Anleitung.

## Wenn etwas nicht klappt

Ein bereits verwendeter Testordner kann abweichende Anzeigenamen und Beispieldaten enthalten. Kontrolliere zuerst Startmodus und gewählten Standort. Brich eine unerwartete Neueinrichtung ab und prüfe den Datenpfad. Bei einem Fehler die [Support-ID](diagnose.md) und den letzten Arbeitsschritt festhalten. Keine Kennwörter, Zugangsadressen, Mitgliederdaten oder Fotos an einen Fehlerbericht anhängen.

Ältere Fachkapitel nennen die jeweilige Einführungsversion. Ihre Messbeispiele dokumentieren damalige Laborläufe. Den gegenwärtigen Umfang und die offenen Tests nennt der [Status](../STATUS.md). Die Tests geben keine echten Zahlungen, Türsteuerungen oder externen Partnerkonten frei.
