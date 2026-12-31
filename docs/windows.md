# Windows-Prüfung der Spielwelt

**Prüfungen 3.4.** Die Starter 12, 13 und 14 prüfen nacheinander Lesegerät, Oberfläche und Partnerprotokolle mit temporären Daten. Jeden einzeln ausführen und das Ergebnis vor dem Schließen des Fensters prüfen. [Ablauf und erwartete Ergebnisse](protokolle34.md).

**Partnerprofile 3.4.** `11_Manager_Partnerprofil.cmd` ohne Internet starten. Status der Tageskarte vor und nach der simulierten Zahlung vergleichen. Dann den Manager schließen. Die optionalen Testzugänge erst nach Freigabe gemäß [Anleitung](partnerprofile33.md) verwenden.

**Verbund 3.4 separat abnehmen.** In einem neuen Ordner erst `08_Simulator_Server.cmd`, danach `09_Manager.cmd` starten. Eine offene Rechnung anlegen, den Manager mit Strg+C beenden und die Pause kontrollieren. Die aktive `Manager.fitlink` auf `09_Manager.cmd` einer zweiten entpackten Kopie ziehen. Standort, Betrag, Versionsanzeige und Wiederanmeldung kontrollieren. `10_Generationstest.cmd --katalog` in der Eingabeaufforderung starten und 9 Vergleichswerte, Übernahme und 80 bestandene Standortläufe prüfen. [Anleitung](ansichten32.md).

Im entpackten privaten Paket unter Windows 11 x64 als Standardbenutzer arbeiten. Die folgenden Prüfschritte sind noch vor Ort auszuführen.

1. `01_Simulator.cmd` öffnen. Spielstand 1 und Nord erwarten. Die vollständige Startadresse bleibt privat.
2. Über **Verwaltung** den gekoppelten Bestand öffnen. Nach einem Besuch die Ereignisnummer in beiden Ansichten abgleichen.
3. `02_Pruefstand.cmd` sollte 80 erfolgreiche Durchläufe und 360 Vergleiche melden. `03_Simulator_Browsertest.cmd` sollte 17 erfolgreiche Prüfungen melden. Den jeweiligen Browsertab im Vordergrund lassen.
4. Nach Beendigung mit Strg+C über `Spielstand_waehlen.cmd` Nummer 2 starten. Leere Belegung und ursprüngliches Kartenguthaben prüfen. Zu Nummer 1 zurückkehren.
5. Im gekoppelten Verwaltungsfenster den ersten Bestand sichern. Nach einer Teständerung den Simulator beenden und mit `05_Spielstand_wiederherstellen.cmd` wiederherstellen. Der Zusatzkanal bleibt anschließend aus.

6. `07_Ferndienst_Browsertest.cmd` prüft neun Stationen vom Einschalten des Ferndienstes bis zum ersten Mahnentwurf. Den Tab bis zum Ergebnis im Vordergrund lassen.

Die nachfolgende Checkliste ergänzt die eigenständige Verwaltungsdemo.

# Windows 11 x64 prüfen

Das ZIP enthält eine private Laufzeit. Den ersten Versuch als Standardbenutzer auf einem lokalen Laufwerk durchführen. Keine Serverinstallation, Administratorrechte, virtuelle Umgebung oder Netzfreigabe erforderlich. Ein vorhandener aktueller Browser mit JavaScript wird gebraucht. Windows ARM64 und 32-Bit-Windows sind keine abgenommenen Zielgeräte.

## Protokoll für einen frischen Arbeitsplatz

Datum, Windows-Build, Browser, Paketversion, Ergebnis und Abweichung je Schritt festhalten. Alle Schritte sind auf echtem Windows noch offen.

| Schritt | Sollzustand |
|---|---|
| 1 · Vollständig in einen kurzen Ordner mit Leerzeichen entpacken | `runtime\python.exe`, `app` und `web` liegen neben den Startdateien. |
| 2 · `Selbsttest.cmd` ohne Internet | Prüfsummen korrekt, Testserver startet und beendet sich, 385 Tests mit OK. |
| 3 · `Browsertest.cmd` | Der Standardbrowser öffnet sich einmal. Fünf Abläufe bestehen. Eine temporäre Datenbank wird entfernt. |
| 4 · `Start_Windows.cmd` | Übersicht Nord, sechs Personen und 54,80 € offene Beträge im frischen Demobestand. |
| 5 · Dasselbe Startskript ein zweites Mal starten | Die Sperre verhindert eine zweite Instanz desselben Datenbestands. Erstes Fenster bleibt benutzbar. |
| 6 · `Start_Leer.cmd` | Eigenes Kennwort für admin einrichten. Keine Demokonten sichtbar, eigene Testperson anlegen und nach Neustart wiederfinden. |
| 7 · Backup | Im Demo-Studio unter Einstellungen sichern, danach eine Aufgabe ändern und Studio mit Strg+C beenden. |
| 8 · Rückspielprobe | MCP-Hosts schließen. In einer zweiten Kopie mit `Wiederherstellen.cmd` den gesicherten Stand laden. Aufgabenzustand und deaktivierte Automatik prüfen. |
| 9 · USB-Leser und optional Kamera | Erst einen Testcode mit Tastatureingabe erfassen, anschließend Kameraunterstützung feststellen. Nur virtuellen Eingang verwenden. |
| 10 · Optionaler Modelltest | Gespeichertes lokales Modell prüfen und eine Kontrollfrage mit dem direkten Werkzeugergebnis vergleichen. Token widerrufen und erneuten MCP-Aufruf prüfen. |
| 11 · Fehlerdialog | Eine ungültige E-Mail angeben. Meldung am Feld und Support-ID bei erreichbarem Diagnosespeicher prüfen. |
| 12 · Diagnose | Als Leitung nach der ID suchen und „JSON speichern“ wählen. Datei auf lokale Ablage und fehlende Eingabewerte prüfen. |

## Zusätzliche Abnahme des Spielmodus

1. **Spielmodus** öffnen. Unter **Spielregeln** ein Profil aus dem Ordner **Profile** laden. Auf drei aktive lokale Prozesse achten. Beim Anhalten des Startfensters müssen die Kindprozesse ebenfalls enden.
2. In einem neuen Spielstand **+ 1 Tag** ausführen. Musterbeleg und Entwurf im verknüpften Mahnwesen vergleichen. Der Ablaufexport enthält keine QR-Inhalte oder Test-TANs.
3. **04_Monatslauf.cmd** starten. Fünf erfolgreiche Wochen je Standort erwarten. Die Prüfung darf den aktiven Spielstand nicht verändern.
4. Eine Schicht starten und das Fenster schließen. Nach einem Neustart steht die Uhr. Eine Wiederherstellung muss die Automatik ebenfalls anhalten.

## Wenn der Start stockt

- **Windows-Hinweis zur ausführbaren Datei.** Der kleine Starter ist unsigniert. Herkunft und Freigabe prüfen, keine Warnungen pauschal übergehen. Keine Ausnahmen für Schutzsoftware anlegen.
- **Das Startfenster bleibt ohne Browser offen.** Angezeigte Adresse einschließlich `#` in den Browser kopieren. Ein alter Tab besitzt nach einem Neustart einen abgelaufenen Schlüssel.
- **Ein Modul oder eine DLL fehlt.** ZIP erneut in einen gesonderten leeren Ordner entpacken und Selbsttest ausführen. Fehlende DLLs nicht aus unklaren Downloadquellen ergänzen.
- **Falscher Bestand.** Verwendeten Starter und den im Fenster angezeigten Datenbankpfad prüfen. Für eigene Tests ohne Pfadüberschreibung darf `SHAPEMYGYM_DB` nicht gesetzt sein.
- **Änderung im Selbsttest erkannt.** Das Paket über eine neue Extraktion vergleichen. Absichtlich geänderte Entwicklungsdateien werden über die unveränderte Prüfsummenliste ebenfalls erkannt. Für Entwicklung eine separate Git-Arbeitskopie nutzen.
- **Entwicklung mit bereits vorhandenem Python.** In PowerShell im Projektordner `py -3.13 -X utf8 -B studio.py` verwenden, sofern eine vertrauenswürdige Python-3.13-Installation mit SQLite vorhanden ist. Das ist ein optionaler Diagnoseweg.

Für Fehlerberichte nur die Programmversion, die betreffenden Schritte, den letzten Fehlertext und die Umgebung erfassen. Lokale URLs mit Startschlüssel, Zugangscodes, personenbezogene Daten und Datenbankdateien aus Berichten entfernen.
