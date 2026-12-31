# ShapeMyGym 3.24.0 · Manager 0.23.0

**Stand 31. Dezember 2026.** Lokale Testausgabe mit getrennten Beständen für Demo, Übung und leere Einrichtung.

| Bereich | Was sich aus dem Quellprojekt testen lässt |
| --- | --- |
| [Verwaltung und Mitgliederportal](docs/Funktionen.md) | Zwei Studios, standortgebundene Rechte, Verträge, Beiträge, Kurse, Zutritt, Nachrichten, Hinweise und Wartung. |
| [Studio und Simulation](docs/Systemaufbau.md) | Spielwelt, lokale Partner, Störungen und Bearbeitung im gekoppelten Manager. Der digitale Zwilling zeigt aufgenommene Ereignisse. |
| [Mitglieder-App](docs/Mobil323.md) | Lokale Vorschau, Android- und iOS-Quellprojekte sowie ein separater Bauweg für die Android-Demo. |
| [Eigenbetrieb](docs/Architektur_Eigenbetrieb.md) | Überwachung, Sicherung und Wiederanlauf im Testverbund. Mehrere gleichzeitig schreibende Server sind ein Entwicklungsziel. |

## Nutzungsrahmen

Die [Privatlizenz 1.0](LICENSE.md) gilt für die Fassung mit diesem Lizenztext. Private Nutzung ist kostenlos. Gewerbliche oder produktive Nutzung setzt vorab eine gesonderte kostenpflichtige Lizenz voraus. Für 3.24.0 gilt auch mit einer solchen Vereinbarung weiterhin der technische Teststand. Die Erprobung erfolgt ausschließlich mit erfundenen Daten. Hinweise zu den [Drittkomponenten](DRITTKOMPONENTEN.md) gelten unabhängig davon.

## Hinweise zur Ausgabe

- Der Projektname ist **ShapeMyGym**. Die Wortmarke mit dem kreisenden Adler lässt sich vom Auftritt des einzelnen Studios trennen. [Betreiberprofil und Logo](docs/marke314.md) sind je Standort einstellbar.
- Neue Ausweise und Support-IDs beginnen mit `SMG-`. Die Einrichtung liefert `.studioprofil`, die Serversicherung `.studioarchiv`. Frühere Serverprofile und Archive benötigen die zugehörige ältere Installation.
- Die beiden Standortplätze heißen standardmäßig Studio Nord und Studio Süd. Die Namen können bei der Ersteinrichtung und später im jeweiligen Profil gesetzt werden.
- Die Software nutzt eigene Kennungen für die Konfiguration, App-Projekte, Datenaustausch, QR-Codes und Diagnose. Vorhandene Installationen separat aufbewahren. [Hinweise zur Übernahme](docs/Migration323.md).
- Verwaltung, Spielwelt und Mitglieder-App haben eigene Auslieferungslisten. Das [Modulverzeichnis](docs/MODULVERZEICHNIS3223.json) beschreibt die Speicherorte. Der Profilbereich zeigt die Belegung nach Inhaltsgruppe und Standort.
- Die portable Ausgabe enthält ein neu erzeugtes Handbuch. Die Android-Testausgabe verwendet eine eigene Offline-Signatur. Plattformen und Grenzen sind in der [App-Anleitung](docs/Mobil323.md) beschrieben.
- Das Quellprojekt startet mit einer eigenen Historie. Tests, Beispielreihen und Journale sind auf die neuen Standortschlüssel abgestimmt.

## Wie wird geprüft?

Die [Testanleitung](docs/Tests.md) erklärt die Prüfungen im Quellklon, die Browsergruppen und den Ablauf auf GitHub. Eine erfolgreiche lokale Paketprobe deckt einen anderen Umfang ab als ein Lauf auf einem GitHub-Runner. In der portablen Referenzausgabe wurden unter Linux x64 1.433 Fachtests, 244 Browserprüfungen in 19 Gruppen und 80 gekoppelte Szenarien bestanden. Die Ergebnisse neuer Änderungen sind im jeweiligen Workflow-Lauf zu prüfen.

Die [erweiterten Prüfungen](docs/ErweiterteTests.md) haben die Start- und Buchungsprobe aus dem Quellarchiv auf Linux ARM64, Windows 11 ARM64 und macOS 26 Intel bestanden. Die Android-Prüfung hat beide Debug-Pakete gebaut. Xcode 26.6 hat die iOS-Simulator-App und das UI-Testziel kompiliert. Beide Plattformen bestätigten die 18 Webdateien des Piloten. Die Ausführung der iOS-Bedientests steht aus. Der Test mit je 2.000 zusätzlichen Rechnungen pro Standort bestätigte identische Finanzsummen. Die kompakte Übersicht übertrug dabei rund 99 Prozent weniger Daten als die Vollansicht. Dieser Wert beschreibt die Antwortgröße, nicht die Zahl gleichzeitig möglicher Zugriffe.

Im öffentlichen Quellstand verwenden auch E-Mail-Platzhalter der Mitgliedereingabe reservierte Beispieladressen. Die mitgelieferten Beispieldaten, Nachrichten und Personen sind erfunden. In den Drittkomponenten bleiben die Angaben zu Herkunft, Urhebern und Lizenzen erhalten. Der Quellstand enthält keine vorgefertigte App, private Prüfliste oder Datenbank.

## Noch ausstehende Abnahmen

Offen bleiben insbesondere die native Abnahme unter Windows 11, Android und iOS, die Prüfung realer Partner und Geräte sowie die Übernahme auf mehreren physischen Servern. Dieser Stand ist für lokale Funktionsprüfungen bestimmt. Die [Roadmap](ROADMAP.md) beschreibt die nächste Abnahme.
