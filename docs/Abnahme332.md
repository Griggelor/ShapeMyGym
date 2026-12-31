# Windows 11 und privater Testverbund

Siehe [Zugangsplan](../SECURITY.md), [Netzeinrichtung](netz318.md) und [Wiederanlauf](anlauf320.md).

**Ausgangsstand 3.27.0 · vor Ort noch offen.** Lokale Proben belegen Widerruf und Wiederanlauf mit Testdaten. Die folgenden Fristen sind vorgeschlagene Prüfziele.

## Aufbau

| Platz | Aufgabe | Verbindung zur Zentrale A |
|---|---|---|
| A | Zentrale und lokale Leitung | Feste private IPv4-Adresse |
| B | Team-01 für Nord, Team-02 für Sued | TCP 18736 |
| C | Besetzte Kontrollstelle, eigene Uhr für alle Messungen | TCP 18737 |

Bei zwei Rechnern läuft die Kontrolle auf B und kann nur A unabhängig beobachten. Alle Testrechner brauchen Windows 11 x64, dieselbe portable Ausgabe, eigene Standardkonten, aktuelle Browser, übereinstimmende Uhren und ein bereits freigegebenes isoliertes Netz. A muss vollständig ohne Schnellstart herunterfahren können. Keine System- oder Netzänderungen. Nur erfundene Daten verwenden. Keine Türen, Zutrittsgeräte, Partner oder Alarmweiterleitungen anbinden.

1. Auf jedem Rechner die ZIP-Prüfsumme mit der getrennt erhaltenen Angabe vergleichen. Als Standardbenutzer ohne Entwicklungsinstallation lokal in einen neuen privaten Ordner entpacken. In der Eingabeaufforderung dieses Ordners vor der ersten Nutzung `runtime\python.exe -X utf8 -B scripts\check_portable.py --vollstaendig` ausführen. Nur bei Erfolg fortfahren.
2. Auf A in `49_Einrichtung.cmd` **Privates Netz** wählen. Eigene Adresse und als Gegenstellen nur B und ggf. C eintragen, Ports wie oben belassen. Netzfreigabe bestätigen, automatischen Neustart deaktiviert lassen. **Einstellungen prüfen → Speichern**.
3. Unter **Profil ausgeben** die drei verschlüsselten Übergabedateien einzeln erstellen. Datei und Code getrennt privat übergeben. Am Ziel mit Starter 49 unter **Gerät verbinden** Adresse, Aufgabe und vollständige Kennung vergleichen und Profil übernehmen. Einrichtung beenden. Serverdaten bleiben auf A.
4. Auf A `50_Zentrale.cmd` einmal starten, Leitung einrichten. Unter **Einstellungen → Lokale Benutzer** je Standort ein Servicekonto anlegen. Am Prüfplatz `51_Geraet.cmd --device Kontrolle` öffnen. Auf B `51_Geraet.cmd --device Team-01` und `51_Geraet.cmd --device Team-02` in getrennten Fenstern starten.
5. Auf A unter **Serverstatus → Geräte verwalten** Kennungen abgleichen und je Konto und Standort eine Stunde freigeben. Unter **Serverstatus → Jetzt sichern** ein aktuelles Archiv anfordern. Auf A **Start bestätigt** bei der Wiederherstellung und **Alle vier Dienste aktiv** abwarten, am Prüfplatz **Verbund bereit**.

## Durchlauf je Standort

Zuerst Nord sperren und Sued als Vergleich verwenden. Danach Nord neu freigeben und im zweiten Durchlauf Sued sperren. Die Team-Sitzung dauert 15 Minuten. Beide Durchläufe getrennt protokollieren.

1. An beiden Teamplätzen frisch anmelden. Je eine **Testmeldung** erstellen, in Nord **Hilfe am Eingang**, in Sued **Gerät gestört**. Die Leitung übernimmt beide im **Ferndienst** und schließt sie mit **Situation vor Ort geklärt** ab. Je Standort Fallnummer, Art, Abschlusszeit und Verlauf auf A und B vergleichen. Jede neue Meldung erscheint genau einmal und nur am eigenen Standort.
2. Auf A unter **Geräte verwalten → Sperren** die Bestätigung **Zugang gesperrt** abwarten. Auf B sofort **Aktualisieren** wählen, sofern die automatische Aktualisierung den Zugang noch nicht beendet hat. Die erste neue Anfrage muss abgewiesen werden. Für die sichtbare Reaktion höchstens 30 Sekunden ansetzen. Am Vergleichsplatz muss der frische Abruf gelingen. Eine Netzstörung zählt nicht als Sperrnachweis.
3. Bei laufender Kontrolle A mit **Strg+C** in der Zentralenkonsole geordnet stoppen. Ab jetzt laufen die Fristen. Die dritte Fehlprobe muss binnen 30 Sekunden eine Störung auslösen. Binnen 15 Sekunden nach Anzeige **Empfang bestätigen**. Nach Prozessende A regulär herunterfahren, den ausgeschalteten Zustand abwarten und A wieder einschalten. Stromversorgung und Kabel bleiben unberührt.
4. Auf A im ursprünglichen Testkonto und Ordner einmal `60_Wiederanlauf.cmd` starten. In einem zweiten Fenster `runtime\python.exe -X utf8 -B zentrale318.py --check` ausführen. Bei Rückgabewert 1 alle fünf Sekunden erneut prüfen, bei 2 abbrechen. Binnen 120 Sekunden ab Starter muss 0 mit `ready` und `resume` jeweils `true` vorliegen. Nach zwei erfolgreichen Kontrollproben **Verbund bereit**, Verlauf und Quittung prüfen.
5. Über `50a_Verwaltung.cmd` neu anmelden. Auf B darf die frühere Sitzung des Vergleichsplatzes keine Daten mehr abrufen. Frisch angemeldet muss der Platz funktionieren. Am gesperrten Platz muss eine reguläre Anmeldung weiter abgewiesen werden. Auf A beide Fälle und ihre Verläufe mit dem Protokoll abgleichen. Ziel sind **null fehlende, doppelte oder falsch zugeordnete bestätigte Meldungen**. Vom Stopp bis zum vollständigen Abgleich einschließlich Entwarnung höchstens **zehn Minuten** ansetzen.

## Ergebnis und Abbruch

Je Durchlauf Paketprüfsumme, Windows-Build, Browser, Rollenverteilung, Uhrzeiten für Sperre, Ablehnung, Stopp, Störung, Quittung, Einschalten, Starter, Bereitschaft, Entwarnung und Abgleich festhalten. Keine Startadressen, Kennwörter, Profile oder Übergabecodes protokollieren.

Bei fehlender Voraussetzung, unerwarteter Warnung, Fristüberschreitung, unklarem Zugriff oder abweichendem Datenstand abbrechen. Testdienste geordnet beenden und den Testbestand geschützt erhalten. Keine Wiederholung oder Rücksicherung auf Verdacht. Windows-Aufgabenplanung, unabhängiges Archivziel, Ersatzserver und 72-Stunden-Betrieb benötigen eigene Abnahmen.
