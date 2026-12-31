# 3.8 · Vom Mitglied bis zur Werkstatt

Ein Mitglied meldet ein ruckelndes Laufband. Der Service ordnet die Nachricht zu, die Technik sperrt das Gerät und die Trainierenden müssen ausweichen. Nach Reparatur und Abnahme steht das Laufband wieder zur Verfügung. Am Monatsende ist erkennbar, wie lange es während der Öffnungszeit ausgefallen ist. Dieses Beispiel verbindet den neuen Mitgliederbereich mit den getrennten Prozessen von Verwaltung, Studio und Partnerdienst.

## In fünf Minuten ausprobieren

1. **Starten.** Das private Paket vollständig in einen eigenen beschreibbaren Ordner entpacken. Unter Windows 11 x64 `08_Simulator_Server.cmd` öffnen und danach `09_Manager.cmd`. Unter Linux x64 in zwei Terminals `sh Simulator_Server.sh` und `sh Manager.sh` starten. Den Browser und beide Terminals geöffnet lassen.
2. **Stand auswählen.** Für einen ersten Durchgang Nord und einen leeren Testspielstand verwenden. Der Manager muss im Simulator als 0.7.0 verbunden sein. Die Steuerung der Spieluhr pausieren. Unter **Ereignisse** das Profil **Einzeltest** verwenden, Zählung und Geräteübertragung einschalten. Änderungen übernehmen.
3. **Serie starten.** Unter **Missionen → Schichtserien** die Folge **Der erste Ansturm** mit Startwert 42 wählen. Die Zeitsprünge über **Nächster Schritt** auslösen. In Minute 8 tritt ein Defekt auf. In Minute 11 folgt eine Testmail. Der Manager zeigt diese unter **Studiobetrieb → Posteingang** an.
4. **Rollen trennen.** Für die Mitgliedervorschau die ursprüngliche lokale Startadresse aus dem Managerfenster in einer zweiten, unabhängigen Browser-Sitzung öffnen. Das Konto **Mitglied · privat** wählen, **Studio öffnen** und **App-Vorschau** anklicken. Als Alternative nacheinander ab- und anmelden. Die Startadresse enthält einen temporären Schlüssel und bleibt auf dem Rechner.
5. **Eigene Nachricht einreichen.** Unter **Post** eine Meldung schreiben. In der Verwaltung aktualisieren. Die zusätzliche Nachricht ist mit **Mitglieder-App** gekennzeichnet. Die E-Mail aus Schritt 3 und die eigene Meldung sind zwei verschiedene Quellen. Auch bei identischer Adresse werden Nachrichten aus einem Mailimport nicht ins Mitgliedskonto kopiert.

## Was das Mitglied sieht

Das Konto zeigt bei der Anmeldung die eigenen Zutritte der letzten sieben Tage, verfügbare Ausweise und kommende Termine. Bei einer Testmitgliedschaft mit mehreren Verträgen den passenden Tarif wählen. Der einmalige Code ist höchstens 60 Sekunden gültig. Die Zutrittsentscheidung fällt beim Scan. Für Firmenfitness ist außerdem die passende Partnerfreigabe erforderlich. Beim Verlassen des Ausweises wird die Anzeige entfernt. Ein ausgeblendeter Code ist bis zur Verwendung oder zum Ablauf weiter gültig.

Unter **Kurse** einen Termin öffnen, Platz oder Warteliste ausdrücklich bestätigen und unter **Meine Buchungen** nachsehen. Die Absage einer anderen Person kann den eigenen Warteplatz zu einem festen Platz machen. Über die Aktualisierung oben rechts den Stand abrufen. Eine veraltete Auswahl muss erneut geprüft werden. Der **Plan** zeigt den zuletzt vom Studio hinterlegten Trainingsplan. **Zum Portal** führt zurück zur herkömmlichen Mitgliedersicht.

## Die Meldung bearbeiten

- **Posteingang.** Die App-Anfrage prüfen, das fest vorgegebene Mitglied bestätigen und eine Aufgabe anlegen. Eine bloße Meldung sperrt kein Gerät. Bei einer echten Störungsmeldung das Gerät prüfen und den Zustand gesondert erfassen.
- **Geräteakte.** Am gesperrten Gerät die Reparatur mit Auftrag und Frist erfassen. Nach dem Einsatz die Belegreferenz und die ausgeführten Arbeiten dokumentieren. Eine positive Meldung der Technik allein lässt das Gerät gesperrt. Bei einem neuen Fehler Nacharbeit verlangen. Die Abnahme erfordert eine Bestätigung. Sie kann von derselben berechtigten Person vorgenommen werden.
- **Antwort.** Für die App-Anfrage einen Entwurf anlegen, intern prüfen und mit **Im Konto freigeben** den genauen Text für das fest zugeordnete Mitglied bestätigen. Erst jetzt ist diese Antwort im Konto sichtbar. Eine freigegebene Antwort lässt sich in dieser Version nicht erneut versenden, ändern oder zurückziehen. Möglich ist eine Antwort je Anfrage. Der Abschluss des Vorgangs bleibt ein eigener Schritt. Ein Abschluss ohne vorherige Freigabe lässt den Entwurf intern und schreibgeschützt.
- **Kontrolle.** In der Vorschau das Postfach aktualisieren. Weder interne Notizen noch Entwürfe erscheinen dort. Der Dienst versendet keine E-Mail. Das Mitglied erhält den freigegebenen Text beim Abruf. Die Angaben zum konkreten Gerät und zur Werkstatt in der Beispielantwort wurden von Hand eingetragen.

## Auswerten und wiederholen

Unter **Studiobetrieb → Monatsanalyse** einen abgeschlossenen Monat auswählen. Der Bericht hält die damaligen Kennzahlen fest. Geänderte Öffnungszeiten oder spätere Zählermeldungen lassen sich mit der gespeicherten Version vergleichen. Im Bild steigt die Messabdeckung durch 48 nachgereichte Stunden von 90 auf 100 Prozent. Auch die Belegungsquote ändert sich. Die alte Version bleibt abrufbar.

Für das Labor gibt es drei geführte Zeitpläne. **Der zweite Gast** umfasst unberechtigten Zutritt. **Kurschaos** kombiniert Training, Überbuchung und Beschwerden. Zeitpläne setzen kontrolliert Vorfälle. Das tatsächliche Ergebnis hängt auch vom Ausgangsstand, anderen laufenden Regeln und den Eingriffen ab. Die Prüfprogramme arbeiten mit eigenen Wegwerfdaten.

```sh
sh linux-python.sh -B scripts/mitgliedsprobe38.py
sh linux-python.sh -B scripts/schichtvergleich38.py
sh linux-python.sh -B scripts/schichtvergleich38.py --abwarten
sh linux-python.sh -B tests/browser/run.py --member
```

Unter Windows `sh linux-python.sh` durch `runtime\python.exe` ersetzen. Die letzte Prüfung lässt sich auch über `21_Mitgliederapp_Browsertest.cmd` ausführen. Für eigene Wiederholungen zuerst alle Prozesse beenden und den Ausgangsstand samt Einstellungen sichern. Eine identische Zufallszahl allein ersetzt diese Sicherung nicht.

## Vor dem Wechsel

Den Ordner 3.7 aufbewahren. Beim Test einer Übernahme die ältere Installation schließen und ausschließlich auf einer getrennten Kopie arbeiten. Für ältere Manager gelten deren frühere Regeln. Sie kennen insbesondere keine offenen Reparaturaufträge und keine feste Zuordnung von App-Anfragen. Einen schon mit 0.7.0 bearbeiteten Datenbestand deshalb nicht mit einem früheren Manager fortschreiben. Der Generationenvergleich nutzt isolierte gemeinsame Anwendungsfälle.

Die Browseransicht läuft auf demselben Rechner wie der Manager. Die echte Mobil-App benötigt noch einen getrennt abgesicherten Dienst. Es bestehen keine produktiven Verbindungen zu Bank, Partnern, Wartungsfirmen, Handys oder realer Türtechnik. Die Datenbank und Sicherungen enthalten die synthetischen Inhalte im Klartext.

## Zum Nachschlagen

[Mitglieder-Schnittstelle](mitglied38.md) · [Android und iOS](app-roadmap38.md) · [Szenarien](schichten38.md) · [Reparaturen](reparatur38.md) · [Monatsberichte](berichte38.md)
