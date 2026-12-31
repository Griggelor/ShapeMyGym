# ShapeMyGym 3.26.0 · Manager 0.25.0

**Stand 31. Dezember 2026.** Lokale Testausgabe mit getrennten Beständen für Demo, Übung und leere Einrichtung.

| Bereich | Was sich aus dem Quellprojekt testen lässt |
| --- | --- |
| [Verwaltung und Mitgliederportal](docs/Funktionen.md) | Zwei Studios, standortgebundene Rechte, Verträge, Beiträge, Kurse, Zutritt, Nachrichten, Hinweise und Wartung. |
| [Studio und Simulation](docs/Systemaufbau.md) | Spielwelt, lokale Partner, Störungen und Bearbeitung im gekoppelten Manager. Der digitale Zwilling zeigt aufgenommene Ereignisse. |
| [Mitglieder-App](docs/Mobil323.md) | Lokale Vorschau, Android- und iOS-Quellprojekte sowie ein separater Bauweg für die Android-Demo. |
| [Eigenbetrieb](docs/Architektur_Eigenbetrieb.md) | Überwachung, Sicherung und Wiederanlauf im Testverbund. Mehrere gleichzeitig schreibende Server sind ein Entwicklungsziel. |

## Was der neue Stand leistet

Im [Kontrolljournal](docs/Kontrolljournal330.md) können fehlende Testbuchungen, Profiländerungen und simulierte Kartenzahlungen seit einer Sicherung nachgeführt werden. Die [Mandatsprobe](docs/Mandate330.md) gleicht je Standort 1.800 simulierte Lastschriften und den Buchungsexport ab. Die [Speicherprobe mit PostgreSQL](docs/PGSpeicher330.md) und der [Wechsel zur zweiten Datenbank](docs/PGWechsel330.md) verwenden einen eigenen synthetischen Bestand.

## Weiterhin geprüfte Schnittstellen

Die [Verwaltungsschnittstelle](docs/Verwaltungsvertrag325.md) ist versioniert. Die Studioleitung erhält einen erweiterten [Konfigurationskatalog](docs/Konfiguration326.md). Bei der [Listenprobe](docs/Listen327.md) wurden je Standort 243 Seiten mit 2.005 Belegen, 2.005 Zahlungsversuchen und 2.001 Mahneinträgen abgeglichen. Der [Simulator](docs/Simulatorprobe325.md) wurde in beiden Studios vor und nach einer Bestätigung beendet. Die unabhängige Verwaltung blieb benutzbar.

Die [Verbundprobe](docs/Verbund329.md) bestätigte je Standort eine Buchung nach Verlust der ersten Antwort, einen Tageslauf und ein zusätzliches virtuelles Eintrittsereignis. Alle zehn Belege blieben beim Wechsel erhalten. Die [Standortprobe](docs/Standortprobe326.md) prüft einen dritten Standort ausschließlich in einer separaten Kopie. Diese Ergebnisse beschreiben synthetische Versuche. Für einen stabilen Release fehlen unter anderem reale Geräte, getrennte Ausfallbereiche und der ununterbrochene [Dauertest](docs/Dauerprobe329.md). Der [Abnahmeplan](ROADMAP.md) führt die Restarbeiten.

## Nutzungsrahmen

Die [Privatlizenz 1.0](LICENSE.md) gilt für die Fassung mit diesem Lizenztext. Private Nutzung ist kostenlos. Gewerbliche oder produktive Nutzung setzt vorab eine gesonderte kostenpflichtige Lizenz voraus. Für 3.26.0 gilt auch mit einer solchen Vereinbarung weiterhin der technische Teststand. Die Erprobung erfolgt ausschließlich mit erfundenen Daten. Hinweise zu den [Drittkomponenten](DRITTKOMPONENTEN.md) gelten unabhängig davon.

## Hinweise zur Ausgabe

- Der Projektname ist **ShapeMyGym**. Die Wortmarke mit dem kreisenden Adler lässt sich vom Auftritt des einzelnen Studios trennen. [Betreiberprofil und Logo](docs/marke314.md) sind je Standort einstellbar.
- Neue Ausweise und Support-IDs beginnen mit `SMG-`. Die Einrichtung liefert `.studioprofil`, die Serversicherung `.studioarchiv`. Frühere Serverprofile und Archive benötigen die zugehörige ältere Installation.
- Die beiden Standortplätze heißen standardmäßig Studio Nord und Studio Süd. Die Namen können bei der Ersteinrichtung und später im jeweiligen Profil gesetzt werden.
- Die Software nutzt eigene Kennungen für die Konfiguration, App-Projekte, Datenaustausch, QR-Codes und Diagnose. Vorhandene Installationen separat aufbewahren. [Hinweise zur Übernahme](docs/Migration323.md).
- Verwaltung, Spielwelt und Mitglieder-App haben eigene Auslieferungslisten. Das [Modulverzeichnis](docs/MODULVERZEICHNIS3223.json) beschreibt die Speicherorte. Der Profilbereich zeigt die Belegung nach Inhaltsgruppe und Standort.
- Die portable Ausgabe enthält ein neu erzeugtes Handbuch. Die Android-Testausgabe verwendet eine eigene Offline-Signatur. Plattformen und Grenzen sind in der [App-Anleitung](docs/Mobil323.md) beschrieben.
- Das Quellprojekt startet mit einer eigenen Historie. Tests, Beispielreihen und Journale sind auf die neuen Standortschlüssel abgestimmt.

## Wie wird geprüft?

Die [Testanleitung](docs/Tests.md) erklärt die Prüfungen im Quellklon, die Browsergruppen und den Ablauf auf GitHub. Eine erfolgreiche lokale Paketprobe deckt einen anderen Umfang ab als ein Lauf auf einem GitHub-Runner. Die portable Ausgabe 3.25.0 bestand unter Linux x64 1.501 Fachtests. In der früheren portablen Referenzausgabe 3.24.0 wurden unter Linux x64 1.433 Fachtests, 244 Browserprüfungen in 19 Gruppen und 80 gekoppelte Szenarien bestanden. Die Ergebnisse neuer Änderungen sind im jeweiligen Workflow-Lauf zu prüfen.

Die bisherigen [erweiterten Prüfungen](docs/ErweiterteTests.md) haben die Start- und Buchungsprobe aus dem Quellarchiv auf Linux ARM64, Windows 11 ARM64 und macOS 26 Intel bestanden. Die Android-Prüfung hat beide Debug-Pakete gebaut. Xcode 26.6 hat die iOS-Simulator-App und das UI-Testziel kompiliert. Beide Plattformen bestätigten die 18 Webdateien des Piloten. Die separaten Bedienläufe für [iOS](docs/iOSprobe330.md) und [Android](docs/Androidprobe330.md) werden je Quellstand ausgewertet. Der Test mit je 2.000 zusätzlichen Rechnungen pro Standort bestätigte identische Finanzsummen. Die kompakte Übersicht übertrug dabei rund 99 Prozent weniger Daten als die Vollansicht. Dieser Wert beschreibt die Antwortgröße, nicht die Zahl gleichzeitig möglicher Zugriffe.

Im öffentlichen Quellstand verwenden auch E-Mail-Platzhalter der Mitgliedereingabe reservierte Beispieladressen. Die mitgelieferten Beispieldaten, Nachrichten und Personen sind erfunden. In den Drittkomponenten bleiben die Angaben zu Herkunft, Urhebern und Lizenzen erhalten. Der Quellstand enthält keine vorgefertigte App, private Prüfliste oder Datenbank.

## Noch ausstehende Abnahmen

Offen bleiben insbesondere die native Abnahme unter Windows 11, Android und iOS, die Prüfung realer Partner und Geräte sowie die Übernahme auf mehreren physischen Servern. Dieser Stand ist für lokale Funktionsprüfungen bestimmt. Die [Roadmap](ROADMAP.md) beschreibt die nächste Abnahme.
