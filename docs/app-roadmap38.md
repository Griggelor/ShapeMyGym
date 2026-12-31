# ShapeMyGym · Mitglieder-App für Android und iOS

**Fortschreibung 3.11** · Für beide Plattformen liegen inzwischen Quellprojekte und vorbereitete Gerätetests vor. [Aktueller App-Stand](app311.md) · [Android](android311.md) · [iOS](ios311.md). Die nachfolgende Beschreibung dokumentiert den Ausgangsstand.

**Produktplan vom 27. Dezember 2026 · Studio-Simulator 3.8 und Manager 0.7.0**

Ein Mitglied sieht zu Hause, ob es im Kurs einen festen Platz hat. Am Eingang ruft es seinen Ausweis auf. Während des Trainings meldet es ein defektes Laufband. Der Service erhält die Nachricht in der Studioverwaltung, die Technik sperrt das Gerät und das Mitglied bekommt eine bestätigte Antwort. Dieses Szenario dient als durchgehende Abnahme für beide Plattformen.

Die erste Ausbaustufe richtet sich an Mitglieder. Einen separaten Zugang für Mitarbeitende prüfen wir später. Verwaltung, Partnerzugänge, Simulator und die Möglichkeit, eine Tür zu steuern, gehören in die jeweils zuständigen Systeme. In der Mitgliedervorschau liegt dafür keine Berechtigung vor.

## Was heute ausprobiert werden kann

Im portablen Paket den Simulator und den Manager starten. Im Manager **Mitglied · privat** wählen, **Studio öffnen** und **App-Vorschau** anklicken. Zum Testen eignen sich die unter „Mitglied“ hinterlegten synthetischen Daten. Das Paket enthält eine lokale Browseransicht. Sie ist an den Rechner gebunden, auf dem die Anwendung läuft. Es gibt noch keinen Installationslink und keinen öffentlichen Dienst.

| Funktion | Im Paket 3.8 | Nächste Abnahme auf dem Telefon |
|---|---|---|
| Start | Eigene Zutritte der letzten sieben Tage und nächster Kurs | Große Schrift, Screenreader, Unterbrechung durch Telefonanruf und Tageswechsel |
| Studioausweis | QR-Testcode mit bestehender Zutrittsprüfung. Höchstens 60 Sekunden gültig, einmal verwendbar | Display im Sonnenlicht, verschiedene Scanner, gesperrtes Konto, zweiter Scan, abgelaufener Code und kein Empfang |
| Kurse | Platz buchen, absagen, Warteliste, Nachrücken und Kontrolle zwischenzeitlicher Änderungen | Zwei Telefone konkurrieren um den letzten Platz, App verliert vor Bestätigung die Verbindung, danach erneuter Abruf |
| Training | Letzter hinterlegter Trainingsplan | Einwilligung und Umfang einer optionalen Offline-Ansicht prüfen. Aktuelle Freigabe und Löschung testen |
| Postfach | Eigene Meldungen, Status und eine ausdrücklich freigegebene Studioantwort | Hinweise bei neuen Antworten und Nachrücken. Benachrichtigungen ausschaltbar, ohne Inhalt im Sperrbildschirm |
| Mitgliedschaft | Der vorhandene Manager bietet das bisherige Portal für Verträge, Belege und Service | Vertragsarten, Vertretungsrechte, Zahlarten, Kontolöschung und Kündigung einzeln abnehmen |

## Architekturentscheidung

**Vorschlag für den Gerätepiloten** ist eine gemeinsame mobile Codebasis, zunächst mit einem kleinen Flutter-Prototyp für Android und iOS. Die Wahl bleibt offen, bis Kamera, QR-Darstellung, Bedienung mit Hilfstechniken und Geräteverwaltung auf beiden Zielplattformen gemessen wurden. Ein einzelner ausführbarer Build für beide Betriebssysteme ist nicht vorgesehen. Wir planen zwei signierte Apps mit gemeinsamem Fachvertrag. Die Webvorschau legt die Abläufe und Beispieldaten fest.

1. Das Mobilgerät kommuniziert ausschließlich mit einem für Mitglieder freigegebenen HTTPS-Dienst. Er stellt nur die vorgesehenen Vorgänge bereit. Anmeldedaten von Studioteams, Partnerzugänge und lokale Startadressen verlassen die jeweilige Betriebsumgebung nicht.
2. Der Manager prüft Standort, Mitglied, Vertragsstand und Berechtigungen bei jedem Vorgang. Er hält die verbindlichen Daten zu Kursen, Zahlung und Zutritt. Die App zeigt den bestätigten Stand. Sie darf keine eigene Zutrittsfreigabe berechnen.
3. Der Simulator liefert im geschlossenen Labor dieselben fachlichen Anlässe wie später Leser und Anbieter. Die App muss keine Spielzeit, Mission oder simulierte Firma kennen. Test- und Produktionszugänge erhalten getrennte Kennungen, Serverziele und Schlüssel. Der Endnutzer bekommt keinen Umschalter auf das Labor.
4. Eine neue App-Version wird gegen den aktuellen und den vorherigen freigegebenen Mobilvertrag geprüft. Alte Installationen dürfen einen neuen Server nicht zu einem unbekannten Schreibvorgang veranlassen. Ein veralteter Client erhält einen verständlichen Aktualisierungshinweis.
5. Die bisherigen lokalen Managerdienste bleiben an den eigenen Rechner gebunden. Portweiterleitung, Freigabe im WLAN und Verteilung eines Manager-Startlinks sind für den Mobilbetrieb ausgeschlossen. Für die spätere Betriebsumgebung sind Hosting, Betreiberzuständigkeit und Erreichbarkeit bei Internetausfall zu klären.

## Meilensteine

| Stufe | Lieferumfang | Freigabekriterium |
|---|---|---|
| M0 · in 3.8 | Browserprototyp, Mitgliedervorgänge v1, lokale Testabläufe und Bildschirmfotos | Rollen, Standorte, doppelte Eingaben, geheime Entwürfe und Änderungen der Kursbelegung automatisch geprüft |
| M1 · Mobile Schnittstelle | Getrenntes Testsystem, Anmeldung mit verifizierter Mitgliedszuordnung, Gerätewechsel, Widerruf, zeitlich begrenzte Sitzung, dokumentierter API-Vertrag und Löschprozess | Alle Szenarien mit zwei Konten, beiden Standorten, einem gesperrten Gerät und ohne gültige Sitzung durchlaufen. Kein Zugriff auf die Verwaltung |
| M2 · Gerätepilot | Android- und iOS-Build, natives Navigationsverhalten, schnelle Ausweisanzeige, Kalenderübergabe und optionale Benachrichtigungen | Test auf älteren und aktuellen Geräten beider Systeme, am vorgesehenen Zutrittsleser und mit wechselnder Verbindung |
| M3 · Private Beta | TestFlight und interner bzw. geschlossener Google-Play-Test. Eigene Testkonten für die Prüfung, synthetische Studiowelt und Supportablauf | Stabiler Start, tolerierbare Latenz am Eingang, vollständige Störungsdiagnose ohne Inhalte und erfolgreicher Widerruf auf dem zweiten Gerät |
| M4 · Stores | Betreiberfreigabe, signierte Produktionspakete, Store-Texte und Screenshots, Datenschutz, Altersangaben, Support, Testzugang und schrittweise Einführung | Freigabe durch den Betreiber, Prüfung durch Apple und Google, vorhandener Rückfallplan für Server und ältere App-Versionen |

## Drei Entscheidungen vor der Beta

- **Zutritt bei Ausfall.** Der erste Pilot gibt bei fehlender Verbindung keinen neuen digitalen Ausweis aus. Eine alternative Zugangskarte oder ein anderer geprüfter betrieblicher Ersatzweg ist speziell für unbesetzte Studios einzuplanen. Eine Bildkopie eines alten Codes wird kein Ersatzverfahren.
- **Mitgliedschaft und Zahlungen.** Eine im Studio eingelöste Mitgliedschaft und eine Tageskarte werden als vor Ort erbrachte Leistungen geplant. Die jeweiligen Store-Regeln trennen solche Leistungen von rein digitalen Inhalten. Ein späteres digitales Trainingsabo oder ein gemischtes Paket erfordert vor Verkauf eine eigene Prüfung je Plattform und Markt. Der erste Gerätepilot enthält keinen Bezahlvorgang.
- **Daten und Konto.** Kontolöschung ist von Kündigung, Mitgliedschaft, noch offenen Rechnungen und den dafür festzulegenden Aufbewahrungsregeln zu trennen. Bei Kontoerstellung innerhalb der App sind ein auffindbarer Löschweg in der App und für Google ein zusätzlicher Webweg einzuplanen. Minderjährige und Vertretung werden vor der Freischaltung separat getestet. Im ersten Piloten sind weder Gesundheitsplattformen noch Standortverfolgung vorgesehen.

## Voraussetzungen für die Veröffentlichung

Der Betreiber sollte Inhaber der Konten, App-Kennungen und Signaturschlüssel bleiben. Der iOS-Build ist in einer kontrollierten macOS-Umgebung mit Xcode vorgesehen, Android als signiertes App Bundle. Vor Einreichung die aktuellen Anforderungen an SDK, Zielversion, Testumfang und Kontoart erneut abgleichen. Eine bloße Verpackung der vorhandenen Website wäre für die Zielsetzung zu wenig. Die eigenständige mobile Bedienung und der konkret geprüfte Nutzen am Eingang sind zentrale Kriterien.

Es wurden keine Entwicklerkonten angelegt, Gebühren ausgelöst, Anmeldedaten erhoben, Apps hochgeladen oder externe Partner kontaktiert. Eine Freigabe durch die Stores lässt sich vor der Prüfung nicht zusichern.

## Offizielle Grundlagen

Stand der Prüfung am 27. Dezember 2026. Plattformvorgaben können sich vor der Einreichung ändern.

- [Apple App Review Guidelines](https://developer.apple.com/app-store/review/guidelines/) mit den Abschnitten 3.1.3(e), 4.2 und 5.1.1(v) zu Leistungen außerhalb der App, eigenständigem Nutzen und Kontolöschung
- [Apple TestFlight](https://developer.apple.com/testflight/) und [Einreichung im App Store](https://developer.apple.com/app-store/submitting/)
- [Google Play · App anlegen und bereitstellen](https://support.google.com/googleplay/android-developer/answer/9859152?hl=de) sowie [interne und geschlossene Tests](https://support.google.com/googleplay/android-developer/answer/9845334?hl=de)
- [Google Play · Zahlungsregeln](https://support.google.com/googleplay/android-developer/answer/9858738?hl=de) und [Löschung des App-Kontos](https://support.google.com/googleplay/android-developer/answer/13327111?hl=de)
