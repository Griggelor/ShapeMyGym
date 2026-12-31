# Drei Anwendungen in einem lokalen Labor

**Getrennt ab 3.2.** [Simulator und Manager](ansichten32.md) lassen sich mit 08 und 09 aus unterschiedlichen Kopien auf demselben Rechner starten. Die Fachlogik und der Empfänger für Zahlungsnachrichten laufen im gewählten Manager. Der Simulator hält die Welt bei einem Wechsel offen und startet pro Verbindung einen eigenen Partnerdienst. Die folgenden Startangaben zu 01 beschreiben den gemeinsamen Modus.

## Wer entscheidet über welchen Vorgang?

| Baustein | Zuständigkeit | Dauerhafter Stand im Ordner eines Spiels |
|---|---|---|
| Studio-Simulator | Browserzugang, Uhr, Gäste, Räume, physische Anwesenheit, Geräte, Spielregeln, Vorfälle, Bewertungen, Ereigniswarteschlange | `spiel-N.sqlite3` |
| Studioverwaltung | Benutzer, Rechte, Mitglieder, Tarife, Verträge, QR, Entscheidung über den Einlass, Belege, Zahlungen, Mahnwesen, Aufgaben, Interessenten | `spiel-N.verwaltung.sqlite3` |
| Testpartner | Synthetische Konten und Nachweise, Zahlungsstatus, Fehlerrückmeldungen, Mehrfachzustellung, Rückgabeentscheidungen | `spiel-N.partner.sqlite3` |

Start über **01_Simulator.cmd** oder **sh Simulator.sh**. Die Prozesse starten zusammen. N steht für die gewählte Nummer von 1 bis 9. Ein Spielstand enthält Nord und Sued. Jedes Studio hat eine eigene Uhr und eigene Regeln. Beim Standortwechsel läuft das vorherige Studio weiter, sofern seine Uhr aktiv ist. Nach einem Neustart stehen beide Uhren.

**Verwaltung** oben rechts öffnet die Managementoberfläche derselben Installation in einer eigenen Sitzung. Der Simulator ist der lokale Eingang für beide Browserfenster. Deshalb schließt das Beenden des Startfensters auch die Verwaltungsanbindung und den Partnerprozess. Die eigenständige Verwaltungsdemo und der leere Testbestand sind weiterhin getrennt startbar. Die Fachmodule basieren auf dem enthaltenen Stand 0.1.1.

## Ferndienst ab 3.1

Die [neue Kopplung](kopplung31.md) nutzt dieselben Prozessgrenzen. Die Spielwelt verwaltet physische Anwesenheit und die letzten 20 Fernmeldungen pro Standort. Der Testpartner erzeugt auf Anforderung ein synthetisches Durchgangssignal. Die Verwaltung speichert Fall, bestätigte Öffnung, Antwort und Rechnungsnummer. Diese Aufteilung erlaubt das Beenden eines Besuchs, während die Namensauskunft noch aussteht. Für Bedienung und Gegenproben siehe [Studio ohne Personal](nachtschicht.md).

## Testablauf über alle drei Prozesse

1. Einen frischen Spielstand öffnen. Unter **Spielmodus → Spielregeln** die Rückmeldung **Verloren** wählen und die Spieluhr pausiert lassen.
2. Jan Petersen mit dem unbezahlten Vertrag 2 in Nord zum Eingang schicken. Die Verwaltung verweigert den Besuch.
3. Über **Schicht → Vorfall auslösen → Trotz Ablehnung im Studio** das Umgehen des Eingangs nachspielen. Die zusätzliche Person ist anonym. Die Schicht übernimmt keine Identität aus der Ablehnung. Das Verlassen der Fläche klärt den Vorfall. Die Forderung bleibt offen.
4. Über die Spielwelt per Testkarte bezahlen. Die Gegenstelle hat den Auftrag gespeichert. Der Verwaltung fehlt die Bestätigung. Solange die Zahlung in Klärung ist, bleibt der Beleg offen.
5. Über **Spielmodus → Webhooks abgleichen** die Zustellung wiederholen. Die Verwaltung liest den Zahlungsstatus beim Testpartner nach. Das Journal enthält genau eine wirksame Zahlung. Erneut abgleichen und den Besuch noch einmal starten.
6. Den Standort wechseln. In Sued bleibt Vertrag 12 von diesem Versuch unberührt. Für den SEPA-Musterfall einen freien Spielstand mit normaler Zustellung verwenden.

Weitere Anleitungen stehen in [Schicht und Karte](spiel-ui.md), [Spielregeln](leben.md), [Mahnwesen im Spiel](sim-billing.md) und [Partnerprofile](partner3.md).

## Entwicklung und Betrieb

- **Browser zum Labor.** Der Einstieg nutzt eine dynamische lokale Adresse, Startschlüssel, JSON und eine Sitzung je Fenster. Die fachliche Anmeldung erfolgt in der Verwaltung. Bei jedem Befehl überprüft sie aktuelle Rolle, Kontoaktivierung, Benutzerrevision und Standort. Die optionale Schnittstelle für eigene Programme bleibt auf die beiden Vorgänge im [Testkanal](simulator-api.md) beschränkt.
- **Labor zur Verwaltung.** `app/lab.py` und `app/manager_node.py` sprechen über private Standard-Ein- und Ausgabe. Eine JSON-Nachricht pro Zeile mit Version 1, Operation, optionaler Support-ID, internem Verb und Daten. Nach der Anmeldung eröffnet `begin` den Kontext. Der Simulator übermittelt die Berliner Spielzeit, die verstrichene Zeit, das Testprofil und begrenzte Fachaufträge. Die Antwort enthält das Ergebnis und gefiltert zu protokollierende Ereignisse. Weder beliebige SQL-Abfragen noch ein freier Verbindungsaufbau sind Teil des Protokolls. Private Verben sind über HTTP gesperrt. Die Spieluhr hat einen eigenen internen Auftrag mit festem, geprüftem Demokonto.
- **Fachaufträge.** `dispatch` übergibt reguläre Verwaltungsaktionen an dieselben Module wie die eigenständige Anwendung. `access` meldet die Leserentscheidung an die Spielwelt. `perform` übersetzt einen Testbesuch oder Kauf über den Laboradapter. `daily` übergibt die Warteschlange an den Testtreiber des Beitragslaufs. Dieser verwendet den Finanzdienst. Die Spielwelt erhält die aktualisierte Warteschlange. `task`, `done` und `lead` nutzen die Verwaltungsfunktionen für Aufgaben und Interessenten.
- **Verwaltung zu Testpartnern.** Die Adapter nutzen lokales HTTP in beiden Richtungen. Der [maschinenlesbare Auszug](Partner-Labor.openapi.json) enthält die nachgebildeten Wellpass- und Mollie-Routen sowie den Rückruf. Der Port 0 ist ein Platzhalter für die beim Start vergebenen Ports. Diese Datei beschreibt das lokale Teilmodell. Verbindlich für die Testdaten sind zusätzlich die Prüfungen in `app/providers_wire.py`, `app/providers_http.py` und `app/providers_local.py`. Das interne Epassi-Protokoll und die private Fehlersteuerung sind in diesem Auszug ausgenommen.
- **Protokolle.** Je Standort bleiben 3.000 Vorgänge in der Ablaufspur, 150 Spielereignisse, 50 Schichtmeldungen und 40 aktuelle Bewertungen. Die Summen für Bewertungen bleiben erhalten. Die technische Diagnose beider Anwendungen ist über die Support-ID verknüpft. Im Labormodus liegen beide Diagnosebestände neben den Fachdaten im Unterordner `Diagnose`. Der bekannte Testpartner meldet Fehler über den Verwaltungsadapter. Spielstände, lokale Exporte und Sicherungen können fiktive Namen enthalten. Nur Testdaten verwenden.
- **Entwicklung.** Für eine neue Regel zunächst das fachlich zuständige Modul erweitern. Ein Beispiel für soziale Folgen ist `tests/test_lab3.py`. Für ein neues Partnerprofil sind erfolgreiche, wiederholte, falsch zugeordnete und ausgebliebene Antworten jeweils in einem eigenen Test zu prüfen. Die vorbereitete GitHub-Automatisierung ist im Paket enthalten. Es erfolgte keine Veröffentlichung.

## Bestätigung, Abbruch und Wiederanlauf

Spielzüge werden pro Spielstand seriell abgearbeitet. Die Verwaltung hält eine Transaktion über die Fachaufträge des Aufrufs. Die Spielwelt merkt sich vor ihrer Bestätigung die vorherigen Werte der veränderten Schlüssel und die letzte Nummer des Änderungsprotokolls. Die Verwaltung bestätigt ihre Änderungen zusammen mit einer Vorgangsquittung. Beim Wiederanlauf behält die Spielwelt einen vorbereiteten Schritt mit passender Quittung. Ohne passende Quittung stellt sie ihren vorherigen Stand wieder her. Eine wiederholte Anfrage mit derselben Vorgangskennung wird im selben Geltungsbereich nur einmal angewendet. Der identische Inhalt ist dafür erforderlich.

**Der Partner hat eine eigene Buchungshistorie.** Ein bereits gespeicherter Testpartnerauftrag kann eine abgebrochene Verwaltungstransaktion überleben. Ein unklarer Versuch mit passender Referenz lässt sich abgleichen. Fehlt der Verwaltungsversuch selbst, entsteht daraus keine automatische Buchung. Solche Unterbrechungen bleiben manuell zu prüfende Grenzfälle. Nach einem Prozessausfall die Anwendung neu starten, den betroffenen Auftrag prüfen und bei Bedarf den gemeinsamen Sicherungsstand in einer separaten Kopie testen.

Die Anwendungen laufen unter demselben Betriebssystemkonto. Die Trennung betrifft Fachzuständigkeiten, Prozesse und SQLite-Dateien. Sie bietet keine Abschottung gegenüber anderen Programmen mit denselben Dateirechten. Im Simulator ist keine produktive URL wählbar. Zugänge, Originalverträge und Endabnahme der jeweiligen Anbieter, tatsächliche Türtechnik und produktive Betriebsmaßnahmen bleiben offen.
