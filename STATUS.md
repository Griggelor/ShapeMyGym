# ShapeMyGym 3.27.0 · Manager 0.26.0

**Stand 1. Januar 2027.** Lokale Testausgabe mit getrennten Beständen für Demo, Übung und leere Einrichtung.

| Bereich | Was sich aus dem Quellprojekt testen lässt |
| --- | --- |
| [Verwaltung und Mitgliederportal](docs/Funktionen.md) | Zwei Studios, standortgebundene Rechte, Verträge, Beiträge, Kurse, Zutritt, Nachrichten, Hinweise und Wartung. |
| [Studio und Simulation](docs/Systemaufbau.md) | Spielwelt, lokale Partner, Störungen und Bearbeitung im gekoppelten Manager. Der digitale Zwilling zeigt aufgenommene Ereignisse. |
| [Mitglieder-App](docs/Mobil323.md) | Lokale Vorschau, Android- und iOS-Quellprojekte sowie ein separater Bauweg für die Android-Demo. |
| [Eigenbetrieb](docs/Architektur_Eigenbetrieb.md) | Überwachung, Sicherung und Wiederanlauf im Testverbund. Mehrere gleichzeitig schreibende Server sind ein Entwicklungsziel. |

## Entwicklungsstand 3.27.0 R8d

Der [Programmstand und das private Paket](docs/Nachpruefung361.md#nachweise-zum-paket-r8d) bestanden die 24 GitHub-Jobs beziehungsweise 1.823 lokal ausführbare Tests. Neun Fälle waren in der entpackten Linux-Ausgabe plattform- oder datenbankabhängig ausgelassen. Die private Windows-Ausgabe und der durchgehende 72-Stunden-Betrieb müssen separat abgenommen werden.

Die [Nachprüfung](docs/Nachpruefung361.md) beschreibt den korrigierten Gerätewechsel an der Minutengrenze und den Abschluss laufender Simulatoraufträge. Die ursprünglichen Zeitüberschreitungen bleiben offen. Im [Backlog](docs/BACKLOG.md) sind 55 von 88 Karten erledigt. Von den 33 offenen Aufgaben haben 16 die erste Priorität. Eine stabile Ausgabe ist nicht freigegeben.

## Entwicklungsstand 3.27.0 R8b

[Prüfergebnisse, Paketvergleich und Nachweise auf GitHub](docs/Pruefstand360.md) · Im [Backlog](docs/BACKLOG.md) sind 55 von 87 Karten erledigt. Von den 32 offenen Punkten haben 16 die erste Priorität. QS-14 ist abgenommen. Bei QS-08 überschritt die Windows-Kurzprobe unter Python 3.12 die Messfrist. Der 72-Stunden-Nachweis und die reale Umschaltung auf getrennten Rechnern stehen aus. Keine stabile Freigabe.

Eine Wiederholungsprüfung unter Windows 3.12 scheiterte bei R8a trotz zuvor bestandener Fachgruppe. Der Dienst verarbeitet gleichzeitig eintreffende [Diagnoseaufträge](docs/Kurzpruefung358.md) für dieselbe Datei jetzt gemeinsam. Die Änderung erfordert eine neue Dauerprobe.

## Entwicklungsstand 3.27.0 R8a

[Die neue Paketprüfung](docs/Paketwechsel352.md) prüft in einer frisch entpackten Kopie alle 50 Abschaltungen, die Datenbank und die Paketdateien. In R8 scheiterte ein älterer Test für wiederhergestellte Reparaturaufträge an der neuen Postfachsperre. Beim lokalen Vergleich aller 29 unmittelbar betroffenen Rückspieltests war dies der einzige Fehler. Auch [Windows 3.12](https://github.com/Griggelor/ShapeMyGym/actions/runs/53132828229/job/164532980497) und [Windows 3.13](https://github.com/Griggelor/ShapeMyGym/actions/runs/53132828229/job/164532980516) meldeten ihn. R8a prüft die Startsperre, die Ablehnung einer unzulässigen Entfernung, die ausdrückliche Freigabe und den unveränderten Auftragsverlauf. Der Dienststand bleibt identisch.

## Entwicklungsstand 3.27.0 R8

Nach der Wiederherstellung prüft die lokale Verwaltung [App-Hinweise und Fotos](docs/Wiederanlauf356.md) vor dem regulären Start. Im [Mitgliederverbund](docs/Mitgliederverbund359.md) teilen sich zwei echte HTTPS-Prozesse den Gerätebestand. Die [PostgreSQL-Übergabe](docs/Schreibwechsel357.md) verlangt einen vollständigen Abgleich beider Studios. [Kurzläufe und parallele Diagnose](docs/Kurzpruefung358.md) erfassen auch Fehler vor dem ersten Messpunkt. Die reguläre App, der Serverbetrieb auf getrennten Rechnern und die automatische Übernahme sind nicht freigegeben.

### Ausgangsstand R7 und R7a

Am 1. Januar 2027 bestand das entpackte R7-Paket unter Linux x64 mit CPython 3.13.5 1.804 von 1.812 Prüfungen, sechs PostgreSQL- und zwei Windows-Fälle wurden ausgelassen. In R7a änderte sich nur das Lastwerkzeug samt Quellkopie und Prüfsummen. Der Median stimmte in 200 Vergleichsfällen mit der Standardbibliothek überein. 33 gezielte Tests, 320 Aufrufe und der Paketstart bestanden. SHA-256 des privaten R7a-Archivs `38d66b6ddc426c78dfb7b2b447bde158537f00bd4af8380fe9a326bec9e5ad5e`.

Für [R7a](https://github.com/Griggelor/ShapeMyGym/commit/0555bbedf59a88ed986f51d6c7e61097b4ded5444dfa6fe2baa1ef505c6422be) bestanden vor der Übernahme [15 Fach- und Browserjobs](https://github.com/Griggelor/ShapeMyGym/actions/runs/53129539529) und [neun weitere Jobs](https://github.com/Griggelor/ShapeMyGym/actions/runs/53129539589). Chrome und das Windows-Partnerjournal benötigten je einen zweiten Versuch. Der separate Hauptzweiglauf erreichte [14 von 15](https://github.com/Griggelor/ShapeMyGym/actions/runs/53131175205) und [neun von neun](https://github.com/Griggelor/ShapeMyGym/actions/runs/53131175282). Der Windows-Kurzlauf auf Python 3.12 brach in der Einrichtung ab. R8 protokolliert dafür die erreichten Schritte. Die Browserprobe nennt bei einem Zeitablauf die letzte Breite und Phase. Der 72-Stunden-Versuch mit dem R7-Dienststand ersetzt keine Messung der geänderten Dienste.

## Entwicklungsversuch nach R6

Die [Diagnoseablage](docs/Dauerprobe329.md#schreibvorgänge-der-diagnose) fasst bei unveränderten Abfragen zwei Einträge in einer Transaktion zusammen. Pro Datei verhindert eine begrenzte Warteschlange, dass lokale Schreibvorgänge unkoordiniert um dieselbe Datei konkurrieren. Die Änderungen gehören nicht zum R6-Paket. QS-08 und QS-14 blieben damals für die erneute Abnahme offen.

## Entwicklungsstand 3.27.0 R6

Im [Backlog](docs/BACKLOG.md) waren bei R6 54 von 87 Karten erledigt. Nach dem Paketbau kam QS-14 zur getrennten Prüfung paralleler Diagnoseeinträge hinzu. 16 offene Punkte der ersten Priorität stehen einer Freigabe in den betroffenen Betriebsarten entgegen. R6 trennt die Auslieferung von Frontend und Backend, erweitert die App um den Stand einzelner Löschentscheidungen und prüft einen eigenen lokalen Mitgliederdienst. Die [Testgrenzen](docs/Stabilisierung349.md) bleiben bestehen.

Nach dem Paketbau bestanden beide alten Spielschichten je dreimal unter beiden Windows-Laufzeiten. Die Frist der Kurzprobe wurde unter Windows mit Python 3.12 überschritten. Der [Vergleich gleichzeitiger Rollen](docs/ErweiterteTests.md#gleichzeitige-rollen) ist jetzt Teil der erweiterten Tests.

Die private Linux-Ausgabe von R6 bestand 1.792 der 1.800 Prüfungen, sechs PostgreSQL- und zwei Windows-Fälle wurden dort ausgelassen. Die zugehörigen separaten Prüfjobs bestanden. In den vier Abläufen für den Paketquellstand waren 25 von 26 Jobs erfolgreich, einschließlich beider mobilen Bedienproben. Die [neuen Übergabeübungen](docs/Uebergabe354.md) und die Reserveplanung folgten nach dem Paketbau. Sie ändern weder den Server noch die Oberfläche.

Bei R5 bestanden lokal 1.772 von 1.780 Tests der entpackten Ausgabe. Acht waren plattform- oder datenbankabhängig ausgelassen. Chrome bestand die neue Startseite mit 390, 768 und 1.366 Pixeln. Die Wiederholung einer alten Schicht wich in einem Windows-Job ab. R5 wurde deshalb nicht als stabile Ausgabe übernommen. Das separate 72-Stunden-Protokoll von R5 ist nicht auf den geänderten Dienst von R6 übertragbar.

## Entwicklungsstand 3.27.0 R5

Die [neue Startseite](site/index.html#schicht) verbindet ein kurzes Spiel mit der Erklärung von Simulation, digitalem Zwilling, Mitglieder-App, Schnittstellen und Ersatzbetrieb. Die [Stabilisierungsrunde](docs/Stabilisierung349.md) dokumentiert die Änderungen seit R4. Die aktuelle Zahl der noch ausstehenden Abnahmen und Korrekturen steht im [Backlog](docs/BACKLOG.md).

Die R4-Prüfungen auf GitHub lieferten 13 erfolgreiche Jobs von 24. R5 korrigiert die Behandlung alter Simulationen, die Reihenfolge der Eingabeprüfung, die Testzeit beim Jahreswechsel und einen veralteten Fehlerstatus der Kontrollstelle. Die Windows-Zeitgrenze bleibt unverändert. Für die früher gestartete Langzeitmessung liegt kein vollständiges Abschlussprotokoll vor.

## Entwicklungsstand 3.27.0 R4

Die [Stabilisierungsrunde](docs/Stabilisierung349.md) bearbeitet die 21 ursprünglich priorisierten Fachbefunde aus R3. Im [Backlog](docs/BACKLOG.md) waren bei R4 45 von 85 Karten erledigt. Von den 40 offenen Punkten betrafen 17 die höchste Priorität. Die Zuordnung bezieht sich auf den jeweiligen Testumfang der Karte. Für 3.28 gibt es noch keine stabile Ausgabe.

Zusätzlich zu Fachtests und Browserläufen prüft ein [Kandidatenbericht](scripts/kandidat349.py) die Identität und den Start des konkreten Gesamtpakets. Der [Betriebsnachweis](docs/Dauerstand344.md) unterscheidet den Quellstand der laufenden Messung vom aktuellen Code. Frühere Messungen zählen ausschließlich für die jeweilige Ausgabe.

## Entwicklungsstand 3.27.0 R3

[Gesamtreview](docs/Gesamtreview345.md) · [Backlog](docs/BACKLOG.md) · Die lokale Testausgabe bleibt auf neue synthetische Bestände beschränkt. Keine stabile Freigabe. Die offenen fachlichen Befunde und fehlenden Abnahmen werden getrennt geführt.

Die korrigierten Einzelpakete führen den Monatsabgleich mit. Zwei Testserien mit je 20 regulären Abschaltungen gelangen nach der Umstellung auf geordnetes Beenden. Ein zuvor aufgetretener Zeitablauf und ein gesonderter Windows-Kurzlauf bleiben bis zur Klärung unter QS-02 und QS-08 offen.

Der [Einzelserver](docs/AppFreigaben343.md) verwaltet die Fristen und Anzahl neuer App-Verbindungen für die lokalen Zugangswege und die freigegebenen Teamplätze gemeinsam. Die Zähler gelten innerhalb eines Prozesses. [Simulator und digitaler Zwilling](docs/Simulation341.md) haben einen eigenen Export und starten mit lokalen Testdiensten. Die [Speicherübersicht](docs/Betriebsplan336.md) prüft laufende SQLite-Bestände in einer temporären Kopie.

Im [PostgreSQL-Prüfjob](https://github.com/Griggelor/ShapeMyGym/actions/runs/53033375229/job/164215046172) brach die Buchungssteuerung zwischen erfolgreicher Datenbanktransaktion und Ablage des Abschlussbelegs ab. Die neue Steuerung verweigerte die Übernahme, klärte zwei offene Aufträge und glich vier Quittungen ab. [Der Versuch](docs/PGAbsicht342.md) setzt voraus, dass das lokale Auftragsjournal erhalten bleibt.

Im [ersten Fachtestlauf](https://github.com/Griggelor/ShapeMyGym/actions/runs/53033375182) erkannte die Zeitstempelprüfung einen vom Test selbst angelegten Ordner. Der Prüffall verwendet jetzt eine unabhängige Ablage. Das Anlegen und Löschen der Kopie darf am Original keine Änderung hinterlassen.

Nach Verlust der Ausführungsumgebung liegt für R1 kein vollständiges Dauerprotokoll vor. Der neue Einzelserverlauf mit geändertem Quellstand begann am 31.12.2026 um 21:36 Uhr MEZ. Das [Abschlussprotokoll](docs/Dauerprobe329.md) steht aus. Die Zwischenstände verschiedener Läufe werden getrennt behandelt.

## Entwicklungsstand 3.27.0 R2

Für R2 bestanden [15 reguläre](https://github.com/Griggelor/ShapeMyGym/actions/runs/53029623556) und [neun erweiterte Jobs](https://github.com/Griggelor/ShapeMyGym/actions/runs/53029623566). Lokal bestanden 1.659 von 1.667 Tests der entpackten Linux-Ausgabe. Sechs Datenbankfälle und zwei Windows-Fälle waren dort übersprungen.

Die [Verwaltung und die Browser-Vorschau](docs/Modulpaket335.md) lassen sich getrennt exportieren. Bei der lokalen Prüfung startete die Verwaltung ohne Simulator mit der eingebetteten Linux-Laufzeit. Der [Betriebsplan](docs/Betriebsplan336.md) prüft Speicherplatz, Inhaltsgruppen und Zuordnung der Archivkopie ohne neue Netzwerkverbindung.

In der [Übergabeprobe](docs/Journalwahl337.md) konkurrierten zwei getrennte Kopien um die sechs nachzuführenden Aufträge. Ein Ziel durfte übernehmen. Das andere blieb gesperrt. Die lokale SQLite-Probe endete mit zehn Quittungen. Im PostgreSQL-Job prüfen wir zusätzlich die Auswahl, die [Kursfreigabe](docs/Kurszugang338.md) über zwei Anmeldedienste und den [Nachweis fehlender Belege](docs/PGBeleg334.md) nach dem Abbruch beider bestätigenden Prozesse.

Für R1 bestanden alle 15 [regulären Jobs](https://github.com/Griggelor/ShapeMyGym/actions/runs/53026830903) und neun [Plattform- und Lastjobs](https://github.com/Griggelor/ShapeMyGym/actions/runs/53026830926), einschließlich sechs zusätzlicher Wiederanläufe in Windows. Je Python-Version bestanden unter Linux 1.607 und unter Windows 1.597 von 1.617 Fachtests. Die übrigen Fälle waren jeweils übersprungen. In der entpackten Linux-Ausgabe bestanden 1.609, acht waren übersprungen.

Die R2-Werkzeuge ändern weder den Servercode noch die mobile Anwendung. Die [Dauerprobe](docs/Dauerprobe329.md) bindet das Ergebnis an den geprüften Dienst und die Messprogramme. Der Versuch für den R1-Dienst begann am 31.12.2026 um 20:39 Uhr MEZ und lieferte keinen vollständigen Nachweis. Die neuen Werkzeuge waren nicht Teil des damaligen Tests.

## Neu in 3.27.0

Die [Schutzmaßnahmen](SECURITY.md) grenzen die App-Verbindungen, die Zeit ohne erfolgreiche Fachanfrage und die Verwendung lokaler Dateien ein. Der [Kursadapter](docs/PGKurse331.md) prüft die Vergabe des letzten Platzes bei getrennten Anmeldedatenbanken. Der [neue Windows-Job](docs/ErweiterteTests.md) startet eine isolierte Laufzeit und eine unabhängige Kopie des Projekts.

Die lokale HTTPS-Probe prüfte beide Standorte, einen Neustart, vier Widerrufe und vier Profilauskünfte. Die Offline-APK bestand die Java-Prüfung mit JAR v1 und APK v2. Eine Freigabe für öffentliche Netze, reale Daten und produktive Geräte steht aus.

## Nachprüfung der portablen Ausgabe 3.27.0 R1

In einem [Windows-Lauf mit Python 3.12](https://github.com/Griggelor/ShapeMyGym/actions/runs/53025150498/job/164187691266) endete die Wiederanlaufprobe vor dem vorgesehenen Prozessabbruch mit einem Zeitlimit. Das damalige Protokoll verrät die Ursache nicht. Die [neue Probe](docs/Tests.md) erkennt das Ende der Zentrale unmittelbar und benennt die noch fehlenden Dienste. Die Zentrale berücksichtigt kurze Dateisperren beim Austausch ihrer Statusmeldungen.

Die PostgreSQL-Übung mit [abruptem Ausfall](docs/PGAusfall332.md) erhielt alle vier bestätigten Vorgänge. Bei [angehaltener Replikation](docs/PGAbstand333.md) fehlten der Kopie zwei Bestätigungen. Die Übernahme wurde verweigert, nach Rückkehr der Quelle waren wieder alle vier Vorgänge nachweisbar. Die Datenbanken liefen auf einem Prüfrechner. Die veränderten Dienstdateien benötigen einen eigenen ununterbrochenen Langzeittest.

## Bisheriger Funktionsumfang

Im [Kontrolljournal](docs/Kontrolljournal330.md) können fehlende Testbuchungen, Profiländerungen und simulierte Kartenzahlungen seit einer Sicherung nachgeführt werden. Die [Mandatsprobe](docs/Mandate330.md) gleicht je Standort 1.800 simulierte Lastschriften und den Buchungsexport ab. Die [Speicherprobe mit PostgreSQL](docs/PGSpeicher330.md) und der [Wechsel zur zweiten Datenbank](docs/PGWechsel330.md) verwenden einen eigenen synthetischen Bestand.

## Weiterhin geprüfte Schnittstellen

Die [Verwaltungsschnittstelle](docs/Verwaltungsvertrag325.md) ist versioniert. Die Studioleitung erhält einen erweiterten [Konfigurationskatalog](docs/Konfiguration326.md). Bei der [Listenprobe](docs/Listen327.md) wurden je Standort 243 Seiten mit 2.005 Belegen, 2.005 Zahlungsversuchen und 2.001 Mahneinträgen abgeglichen. Der [Simulator](docs/Simulatorprobe325.md) wurde in beiden Studios vor und nach einer Bestätigung beendet. Die unabhängige Verwaltung blieb benutzbar.

Die [Verbundprobe](docs/Verbund329.md) bestätigte je Standort eine Buchung nach Verlust der ersten Antwort, einen Tageslauf und ein zusätzliches virtuelles Eintrittsereignis. Alle zehn Belege blieben beim Wechsel erhalten. Die [Standortprobe](docs/Standortprobe326.md) prüft einen dritten Standort ausschließlich in einer separaten Kopie. Diese Ergebnisse beschreiben synthetische Versuche. Für einen stabilen Release fehlen unter anderem reale Geräte, getrennte Ausfallbereiche und der ununterbrochene [Dauertest](docs/Dauerprobe329.md). Der [Abnahmeplan](ROADMAP.md) führt die Restarbeiten.

## Nutzungsrahmen

Die [Privatlizenz 1.0](LICENSE.md) gilt für die Fassung mit diesem Lizenztext. Private Nutzung ist kostenlos. Gewerbliche oder produktive Nutzung setzt vorab eine gesonderte kostenpflichtige Lizenz voraus. Für 3.27.0 gilt auch mit einer solchen Vereinbarung weiterhin der technische Teststand. Die Erprobung erfolgt ausschließlich mit erfundenen Daten. Hinweise zu den [Drittkomponenten](DRITTKOMPONENTEN.md) gelten unabhängig davon.

## Hinweise zur Ausgabe

- Der Projektname ist **ShapeMyGym**. Die Wortmarke mit dem kreisenden Adler lässt sich vom Auftritt des einzelnen Studios trennen. [Betreiberprofil und Logo](docs/marke314.md) sind je Standort einstellbar.
- Neue Ausweise und Support-IDs beginnen mit `SMG-`. Die Einrichtung liefert `.studioprofil`, die Serversicherung `.studioarchiv`. Frühere Serverprofile und Archive benötigen die zugehörige ältere Installation.
- Die beiden Standortplätze heißen standardmäßig Studio Nord und Studio Süd. Die Namen können bei der Ersteinrichtung und später im jeweiligen Profil gesetzt werden.
- Die Software nutzt eigene Kennungen für die Konfiguration, App-Projekte, Datenaustausch, QR-Codes und Diagnose. Vorhandene Installationen separat aufbewahren. [Hinweise zur Übernahme](docs/Migration323.md).
- Verwaltung, Spielwelt und Mitglieder-App haben eigene Auslieferungslisten. Das [Modulverzeichnis](docs/MODULVERZEICHNIS3223.json) beschreibt die Speicherorte. Der Profilbereich zeigt die Belegung nach Inhaltsgruppe und Standort.
- Die portable Ausgabe enthält ein neu erzeugtes Handbuch. Die Android-Testausgabe verwendet eine eigene Offline-Signatur. Plattformen und Grenzen sind in der [App-Anleitung](docs/Mobil323.md) beschrieben.
- Das Quellprojekt startet mit einer eigenen Historie. Tests, Beispielreihen und Journale sind auf die neuen Standortschlüssel abgestimmt.

## Prüfergebnisse der Testausgabe 3.27.0

Am 31. Dezember 2026 bestanden für den [Quellstand 23618d37](https://github.com/Griggelor/ShapeMyGym/commit/23618d37d96f47d1c9f6a9a1f3b92210b256d3d267c8d310b76e03c1aeaaf1b9) alle 13 Jobs der [regulären Prüfung](https://github.com/Griggelor/ShapeMyGym/actions/runs/53023054326) und alle neun Jobs der [erweiterten Prüfung](https://github.com/Griggelor/ShapeMyGym/actions/runs/53023054332).

| Umgebung | Je Python-Version erfasst | Bestanden | Übersprungen |
| --- | ---: | ---: | ---: |
| Linux, Python 3.12 und 3.13 | 1.590 | 1.581 | 9 |
| Windows, Python 3.12 und 3.13 | 1.590 | 1.570 | 20 |

- **Plattformen.** Der [neue Windows-x64-Test](https://github.com/Griggelor/ShapeMyGym/actions/runs/53023054332/job/164180719311) verwendete eine isolierte CPython-3.13.17-Kopie. Nach dem Start samt Kindprozess und der Buchungsprobe waren alle 965 Dateien unverändert. Der separate Verwaltungsdienst startete aus 146 Dateien ohne Spielwelt auf Linux ARM64, Windows 11 ARM64 und macOS Intel.
- **Oberflächen.** Die 19 Browsergruppen bestätigten 244 Prüfungen. Die Spielwelt bestand 80 Szenarien mit 360 Prüfschritten und zwei simulierte 35-Tage-Läufe. Der [Android-Pilot](https://github.com/Griggelor/ShapeMyGym/actions/runs/53023054346) bestand die Bedienprobe im Emulator im Flugmodus. Alle vier [iOS-Bedienprüfungen](https://github.com/Griggelor/ShapeMyGym/actions/runs/53023054327) liefen im iPhone-Simulator ohne Ausfall.
- **Kursvergabe.** Die sechs im normalen Lauf übersprungenen Datenbankfälle liefen im [PostgreSQL-Job](https://github.com/Griggelor/ShapeMyGym/actions/runs/53023054332/job/164180718902). Es gab zwei Anmeldedienste, vier Prozessabbrüche, 16 Kursquittungen, acht Einträge und je Standort einen Nachrücker. Bei der separaten geplanten Übergabe betrug die Zeit vom Quellenstopp bis zur Nachprüfung 388,3 ms. Die neue Lesekopie wies zwei Stornierungen ab und erreichte nach der Replikation acht Quittungen bei leeren Kursen.
- **Paket.** Der [Dateiabgleich](docs/Freigabe323.md) der privaten Testausgabe ergab 932 Quell- und 40 Laufzeitdateien. Inklusive Handbuch, Quellkopie und Offline-APK umfasst das Manifest 975 Dateien. Der SHA-256-Wert des Quellmanifests lautet `ce0441e288224ccab84c3aa4930ef574b022ad5d366df72066bc931e612f3885`. Der öffentliche Projektstand enthält keine privaten Installationspakete.
- **Betriebsgrenzen.** Die Aufhol- und Wiederanlaufzeiten auf einem Prüfrechner sind Einzelmessungen. Die [Abnahme auf getrennten Rechnern](docs/Abnahme332.md), die Geräteversuche und die [vollständige Dauerprüfung](docs/Dauerprobe329.md) bleiben offen. Diese Ausgabe ist keine stabile Veröffentlichung.

### Ergänzende Prüfungen nach dem Paketbau

Die [Quellprüfung auf GitHub](https://github.com/Griggelor/ShapeMyGym/actions/runs/53024249927/job/164184730497) bestätigte das Dateimanifest des Paketstands. Unter Linux mit der enthaltenen Laufzeit 3.13.5 bestanden 1.583 von 1.590 Prüfungen, sieben wurden plattformbedingt oder wegen des gesonderten PostgreSQL-Clusters ausgelassen. Nach dem vollständigen Lauf stimmten erneut alle 975 Prüfsummen. Eine frische Kopie aus dem mitgelieferten Git-Bundle startete erfolgreich und erzeugte das identische Handbuch mit 159 Kapiteln.

Im [zusätzlichen Datenbankjob](https://github.com/Griggelor/ShapeMyGym/actions/runs/53024250006/job/164184730502) blieben alle vier bestätigten Kursanmeldungen nach dem abrupten Ende der Primärinstanz erhalten. Die zwei offenen Absagen wirkten bei erneuter Einreichung jeweils einmal. Bis zur Nachprüfung auf der Ersatzinstanz vergingen in diesem Durchlauf 468,9 ms. Die neue Lesekopie wies zwei Stornierungen ab und erreichte nach der Replikation acht Quittungen und null verbliebene Plätze.

Die [Rückstandsprobe](docs/PGAbstand333.md) ergänzt die Prüfungen im Quellprojekt. Die Programmlogik der laufenden Serverprobe ist seit dem Paketbau unverändert. Die Abnahme über 72 Stunden und die [Versuche an physischen Geräten](docs/Abnahme332.md) bleiben offen.

## Vorherige Testausgabe 3.26.0

Am 31. Dezember 2026 bestanden für den [Quellstand 24218208](https://github.com/Griggelor/ShapeMyGym/commit/242182085589917dcc7f9be2b00c6438615ff2521924a6894263b37f9b07f528) alle 13 Jobs der [regulären Prüfung](https://github.com/Griggelor/ShapeMyGym/actions/runs/53017368616) und alle acht Jobs für [Plattformen und Last](https://github.com/Griggelor/ShapeMyGym/actions/runs/53017368585). Die beiden Bedienprüfungen liefen auf den jeweils letzten Änderungen der Mobilprojekte. Alle Messungen verwendeten synthetische Daten.

| Umgebung | Je Python-Version erfasst | Bestanden | Übersprungen |
| --- | ---: | ---: | ---: |
| Linux, Python 3.12 und 3.13 | 1.547 | 1.541 | 6 |
| Windows, Python 3.12 und 3.13 | 1.547 | 1.530 | 17 |

Die Windows-Zahlen summieren die vier Gruppen jeder Python-Version. Zu den Auslassungen gehören plattform- und laufzeitabhängige Fälle sowie vier PostgreSQL-Integrationstests. Diese vier wurden im eigenen Datenbankjob ausgeführt. Eine übersprungene Prüfung zählt nicht als bestanden. Die [Testanleitung](docs/Tests.md) erklärt, wie sich die einzelnen Prüfungen wiederholen lassen.

### Anwendungen und Daten

- **Verwaltung und Simulator.** Auf Linux ARM64, Windows 11 ARM64 und macOS Intel genügten 144 Dateien für den [isolierten Verwaltungstest](scripts/ci_archiv.py). Je ein Platz in Nord und Sued blieb nach einem Prozesswechsel genau einmal belegt. Auch manuelle Zahlung, erneute Anfrage und Storno bestanden. Der gemischte Betrieb von 3.25.0 und 3.26.0 erreichte in beiden Richtungen neun von neun Vergleichswerten.
- **Oberflächen.** Die 19 Browsergruppen bestanden 244 Prüfungen. In der Spielwelt liefen 80 Szenarien mit 360 Prüfschritten und zwei simulierte 35-Tage-Läufe.
- **Mobilgeräte.** Die [Android-Bedienprobe auf 86b65166](https://github.com/Griggelor/ShapeMyGym/actions/runs/53014417963) bestätigte im Android-35-Emulator Bildvorschau, Ausweis, Timer, Unterbrechung und Profilwechsel. Die [iOS-Bedienprobe auf 6407b1fe](https://github.com/Griggelor/ShapeMyGym/actions/runs/53016621957) bestand alle vier Tests im iPhone-Simulator. Beide Paketprüfungen verglichen jeweils 18 Webdateien. Die separate Offline-APK und die reale Kamera wurden dabei nicht auf Geräten abgenommen.
- **Finanzen.** Pro Standort wurden 2.000 zusätzliche Mitglieder, 4.000 Mandatsdatensätze, 1.800 simulierte Lastschriften und 3.811 exportierte Buchungszeilen geprüft. Die Abfrage früherer Lastschriftfehler erfolgt einmal pro Standort.
- **Wiederherstellung.** Der [Wechsel von Linux auf Windows](https://github.com/Griggelor/ShapeMyGym/actions/runs/53017368585/job/164162078176) bestätigte zunächst neun Tabellen. In einer zweiten Probe ergänzte das Journal sechs nach der Sicherung erfasste Aufträge. Nach acht Wiederholungen blieben zwei Buchungen und insgesamt 89,80 Euro an simulierten Zahlungen. Das gemessene Rückspiel von 389 Millisekunden umfasst weder Datenübertragung noch Auswahl und Start eines Ersatzrechners.

### Was der Datenbankwechsel belegt

Das [PostgreSQL-Labor](https://github.com/Griggelor/ShapeMyGym/actions/runs/53017368585/job/164161781754) bestätigte zwei parallele Transaktionen und jeweils zwei Prozessabbrüche vor und nach dem Festschreiben. Die Bereitschaftsinstanz holte 21.064 Byte Rückstand auf. Die Quelle wurde vor der Schreibfreigabe der nächsten Generation gestoppt. Vom Stopp bis zum Ende der Nachprüfung vergingen in diesem Lauf 261,1 Millisekunden. Die anschließend neu aufgebaute Lesekopie wies zwei Schreibversuche ab und bestätigte nach Aufholung alle acht Quittungen.

Der Versuch verwendete Testeinheiten auf **einem Rechner**. Er belegt weder die Replikation der gesamten Studioverwaltung noch eine garantierte Ausfallzeit. Getrennte Journaldateien können derzeit getrennte Schreibfreigaben ermöglichen. Dafür fehlt die gemeinsame Entscheidung bei einer unterbrochenen Verbindung.

### Freigabeentscheidung

Die Version bleibt eine **Testausgabe**. Die [Dauerprobe](docs/Dauerprobe329.md) lieferte auf GitHub 19 fehlerfreie Messpunkte in 18 Sekunden. Die Auswertung wies diesen Kurzlauf als 72-Stunden-Nachweis zurück. Ein vollständiger Lauf über 8.641 Messpunkte mit demselben Dienststand, die Abnahme des endgültigen portablen Pakets sowie die verbleibenden [Betriebs- und Geräteprüfungen](ROADMAP.md) stehen aus.

Im öffentlichen Quellstand verwenden auch E-Mail-Platzhalter der Mitgliedereingabe reservierte Beispieladressen. Die mitgelieferten Beispieldaten, Nachrichten und Personen sind erfunden. In den Drittkomponenten bleiben die Angaben zu Herkunft, Urhebern und Lizenzen erhalten. Der Quellstand enthält keine vorgefertigte App, private Prüfliste oder Datenbank.

## Noch ausstehende Abnahmen

Offen bleiben insbesondere die native Abnahme unter Windows 11, Android und iOS, die Prüfung realer Partner und Geräte sowie die Übernahme auf mehreren physischen Servern. Dieser Stand ist für lokale Funktionsprüfungen bestimmt. Die [Roadmap](ROADMAP.md) beschreibt die nächste Abnahme.
