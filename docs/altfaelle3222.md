# Ältere Vertragsabschlüsse prüfen

ShapeMyGym 3.22.2 · Manager 0.21.2 · Lokaler Testbetrieb für Nord und Sued

## Wann eine Prüfung nötig ist

Ein Altfall ist ein Vertrag mit Auftragsreferenz, dem der vollständige technische Nachweis für die Wiederholung dieses Auftrags fehlt. Die vorinstallierten Beispielverträge ohne ursprüngliche Referenz gehören nicht dazu. Ein neuer Abschluss mit intaktem Nachweis erscheint hier ebenfalls nicht.

Die fachliche Prüfung klärt die Zuordnung vor einer Übernahme. Sie erzeugt keinen technischen Ersatznachweis und berechtigt nicht dazu, den alten Auftrag erneut abzuschicken. Der Vertrag, seine Unterlagen und die Buchungen bleiben unverändert.

## Einen Fall bearbeiten

1. Als Studioleitung im lokalen Manager oder an der lokalen Zentrale anmelden. Zuerst Nord wählen. Unter **Verträge & Tarife → Altfälle** die offenen Fälle durchsehen. Die Ansicht zeigt maximal 15 Fälle pro Seite. **Heute fällig oder ohne Termin** umfasst auch überfällige Fälle.
2. Die Vertragsnummer öffnen. Eine aktive Leitung dieses Studios und einen Termin von heute bis 365 Tage im Voraus wählen. Maßgeblich ist der Kalendertag in Berlin. Nur die zugewiesene Leitung kann die Wiedervorlage verschieben oder die Prüfung abschließen. Jede Leitung mit Standortzugriff kann die Zuständigkeit übernehmen oder weitergeben.
3. Mitglied, Vertragspartner, zahlende Person, Beginn und Tarif mit dem Originaldokument abgleichen. Beitrag und Startgebühr mit dem Erstbeleg vergleichen. Bei einem vollständig kostenlosen Vertrag entfällt der Erstbeleg. Bei Unklarheiten den Fall offen lassen und einen neuen Termin wählen.
4. Erst nach fachlicher Prüfung die Übereinstimmung bestätigen und **Prüfung abschließen** wählen. Die Ansicht zeigt den neuen Stand, den Bearbeiter und die vorangegangenen Schritte.
5. Über **Geprüft** kann die Leitung den Fall wieder öffnen und einen neuen Termin setzen. Ändert sich die geprüfte Grundlage, etwa eine Vertragspartei, der Dokumentinhalt oder der Stand des Erstbelegs, fällt der Fall automatisch wieder unter **Offen**. Die ursprüngliche Prüfung bleibt im Verlauf.
6. Eine **neue Sicherung** erstellen und diese gegen ihre Rückspielkopie vergleichen. Danach dasselbe in Sued ausführen. Beim Vergleich eines älteren mit einem neueren Archiv sind Änderungen und offene Fälle des älteren Stands weiterhin sichtbar.

## Was offen bleiben muss

| Beobachtung | Weiteres Vorgehen |
| --- | --- |
| Mehrere oder fehlende Abschlussdokumente, falsche Zuordnung | Originalunterlagen und Quelle prüfen. Die Kläransicht ändert keine Dokumente. |
| Vertragspartner oder zahlende Person fehlen | Berechtigte Korrektur im Vertrag vornehmen und danach neu prüfen. |
| Erstbeleg, Betrag oder Journal weichen ab | Im Finanzbereich prüfen. Bei einer offenen Zahlungsrückmeldung keinen weiteren Auftrag auslösen. |
| Gespeicherter technischer Nachweis ist fehlerhaft | Bestand untersuchen. Dieser Sonderfall bleibt gesperrt. |
| Zwei Leitungen ändern gleichzeitig denselben Stand | Die erste gültige Änderung zählt. Die andere Leitung öffnet den aktuellen Fall erneut. |
| Keine Rückmeldung oder unterbrochene Verbindung | Ansicht neu öffnen und den Verlauf prüfen. Die erneute Einreichung desselben unveränderten Auftrags mit derselben Vorgangsnummer liefert die ursprüngliche Quittung. |

## Vergleich und Speicherung

Der Archivbericht zählt alle Abschlüsse ohne technischen Nachweis und separat die davon fachlich geprüften Fälle. Die Differenz ergibt die noch offenen Fälle. Ein offener Fall auf einer der beiden Seiten hält den Hinweis LEGACY aufrecht. Weitere Prüfhindernisse für Zahlungen, Vertragsparteien, Zuordnungen oder Partner bleiben unabhängig davon bestehen. Der Summenbericht enthält keine Namen, Dokumenttexte, Auftrags- oder Belegnummern. Ein erfolgreicher Vergleich allein erteilt keine Betriebsfreigabe.

| Bereich | Verantwortung und Schnittstelle |
| --- | --- |
| Verwaltungsfrontend | web/altfaelle3222.js und eigene Stile. Bei Dialog-, Konto- und Standortwechsel werden überholte Antworten verworfen. |
| Backend | app/altfaelle3222.py verantwortet vertrag.legacyList, vertrag.legacyDetail und vertrag.legacySave. Die Sitzungsprüfung bindet jeden Aufruf an Konto und Standort. |
| Speicher | Der vorhandene Managerbestand enthält den Klärverlauf im Namensraum altfall3222 je Standort in meta. Jeder Schritt erhält eine eigene Auftragskennung und einen Prüfwert im Journal. Beide werden in einer Transaktion gespeichert. Keine Schemaänderung. |
| Übernahme | app/abgleich321.py prüft beide Archivseiten. restore.py prüft den Verlauf beim Rückspiel. Inkonsistenzen zwischen Verlauf und Journal brechen die Prüfung ab. Beide liegen in derselben Datenbank. Ein unabhängiges Gegenjournal bleibt offen. |
| Simulation, Partnerlabor, Mitglieder-App | Kein Zugriff auf die Klärfunktion. Die gebündelte Offline-App bleibt unverändert. |

## Reproduzieren

**65_Altfallprobe.cmd** öffnet eine isolierte Browserprobe mit 16 Fällen in Nord und einem Fall in Sued. Unter Linux startet `sh linux-python.sh -B tests/browser/run.py --altfaelle` denselben Test. Der eigene Bestand wird nicht verwendet.

Die Fachtests starten unter Linux mit `sh linux-python.sh -B -m unittest discover -s tests -p test_altfaelle3222.py -v`. Sie prüfen unter anderem die konkurrierende Bearbeitung über zwei Dienstobjekte auf demselben Rechner, den Abbruch eines Schreibvorgangs und das Rückspiel in einer temporären Kopie. [aktueller Prüfstand](../STATUS.md)

Die Fallliste wird bei jedem Abruf aus dem aktuellen Standortbestand abgeleitet. Beim Blättern sendet der Manager den Auskunftsstand (`snapshot`) mit. Haben sich Standort, Filter, Zähler oder die angezeigten Fälle geändert, meldet der Server HTTP 409. Über **Liste neu laden** auf Seite 1 beginnen. Die Prüfung umfasst keine nachträgliche Rekonstruktion früherer Pausen oder Verträge ohne ursprüngliche Referenz. Große Bestände, eine unabhängige Zweitablage und die Übernahme auf einen zweiten physischen Rechner bleiben eigene Prüfpunkte.

### Lastprobe mit vielen Altfällen

`sh linux-python.sh -B scripts/altfallprobe3222.py` erzeugt 500 ungeklärte Verträge in Nord und einen in Sued. Die Probe prüft im unveränderten Bestand jede Seite auf Vollständigkeit und doppelte Nummern. Danach misst sie sieben Abrufe der ersten Seite einschließlich JSON-Erzeugung. Netztransport und Bildschirmausgabe sind ausgenommen.

| Studio | Fälle | Seiten | Erste Seite | Median |
| --- | ---: | ---: | ---: | ---: |
| Nord | 500 | 34 | 1.977 Byte | 35,81 ms |
| Sued | 1 | 1 | 250 Byte | 1,46 ms |

Die Werte stammen aus einem lokalen Linux-Testlauf mit weiteren parallelen Tests. Sie sind keine zugesicherte Antwortzeit. Bei sehr großen Beständen bleibt die Auswertung der Unterlagen für sämtliche Fälle pro Listenabruf ein möglicher Engpass.

Der Fachtest für die Übernahme enthält 18 offene Fälle pro Studio vor der Migration des älteren Schemas ohne Standortverknüpfungen. Nach der Prüfung eines Nord-Falls, einem veralteten Seitenwechsel und dem Rückspiel sind alle 17 offenen Fälle in Nord und alle 18 in Sued genau einmal vorhanden. Der Klärverlauf bleibt erhalten. Vertragsreferenzen und Pausendaten stimmen mit dem Ausgangsbestand überein.
