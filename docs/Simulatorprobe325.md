# Wiederanlauf nach einem Simulatorabbruch

Kann die unabhängige Studioverwaltung noch eine Zahlung annehmen, wenn mitten in einem Laborbesuch der Simulator ausfällt? Die [Simulatorprobe](../scripts/simulatorprobe325.py) prüft das mit einer durchgehend laufenden Verwaltung und vier frischen Spielständen. In Nord und Sued bricht der Simulator jeweils einmal unmittelbar vor und einmal nach der Bestätigung des Labormanagers ab.

## Ausführen

Aus dem Projektordner mit Python 3.12 oder 3.13 ausführen. Die Probe benötigt freie lokale Ports und eine Testumgebung ohne hinterlegtes App-Zertifikat.

```sh
python -B scripts/simulatorprobe325.py
python -B -m unittest -q tests.test_link_recovery
```

Das erste Kommando erzeugt eine temporäre Verwaltungsdatenbank und je Durchlauf einen eigenen temporären Laborordner mit Spielwelt, Labormanager und Testpartner. Es öffnet keinen bestehenden Spielstand. Der separate [Fachtest](../tests/test_link_recovery.py) beendet den Labormanager bei laufendem Simulator. Die beiden Abläufe prüfen unterschiedliche Ausfälle im [Laborverbund](labor3.md).

## Ablauf und Abnahmekriterien

1. Der Simulator bucht einen Kurs. Der [digitale Zwilling](zwilling313.md) zeichnet genau dieses Ereignis auf. Die unabhängige Verwaltung führt den Kurs weiterhin ohne Buchung.
2. Beim Eintritt mit einer Zehnerkarte speichert die Spielwelt den vorbereiteten Besuch. Ausschließlich der gestartete Testprozess enthält einen Abbruchpunkt am Aufruf für die Bestätigung. Er beendet den Prozess ohne reguläres Herunterfahren und ohne HTTP-Antwort. Der Labormanager erkennt das Verbindungsende und stoppt. Die Spielwelt enthält genau einen offenen Vorgang.
3. Während der Simulator ausgefallen ist, bucht die unabhängige Verwaltung mit der bereits angemeldeten Sitzung 100 Cent auf einen Testbeleg. Der offene Betrag sinkt um genau 100 Cent. Der Besuch erscheint nur im Labor.
4. Simulator und Labormanager starten aus demselben Laborordner mit dem regulären Startprogramm. Der Test sendet den unterbrochenen Besuch zweimal mit unveränderter Auftragskennung. Die Quittung bestimmt die erwartete Reaktion.

| Zeitpunkt des Abbruchs | Nach dem Wiederanlauf | Erste Wiederholung | Zweite Wiederholung |
| --- | --- | --- | --- |
| Vor der Bestätigung | Niemand im Studio, zehn Einheiten | Eintritt wird gebucht | Bereits gebucht |
| Nach der Bestätigung | Eine Person im Studio, neun Einheiten | Bereits gebucht | Bereits gebucht |

Am Ende muss genau eine Leserfreigabe zur Besuchsnummer vorliegen. Die Spieluhr bleibt am bisherigen Zeitpunkt stehen. Die bestätigte Kursbuchung und ihr archiviertes Signal bleiben erhalten, die Aufzeichnung ist ausgeschaltet. Die Zahlung der unabhängigen Verwaltung fehlt im Labor. Die Wiederholung derselben Zahlung in der Verwaltung darf den offenen Betrag kein zweites Mal verändern. Die Probe kontrolliert den Gegenstandort und prüft nach regulärem Ende alle drei Labordatenbanken auf Integrität, Fremdschlüssel und offene Spielzüge.

## Messung und Grenzen

Die Sekundenangabe beginnt mit dem regulären Neustart des Simulators. Sie endet nach Verbindung, Anmeldung und erster erfolgreicher Zustandsabfrage der Spielwelt. Die Zeit für die Erkennung des Ausfalls und die manuelle Entscheidung über den Neustart liegt außerhalb dieser Messung.

Die Probe läuft lokal mit synthetischen Konten, simulierter Zahlung und virtueller Tür. Sie prüft die Trennung von Prozessen, Datenbeständen und Vorgängen auf einem Rechner. Ein Stromausfall, die Übernahme auf einen zweiten Rechner, ein unabhängiger Speicherausfall und ein mehrtägiger Dauerlauf bleiben eigene Prüfungen im [Architekturplan](Architektur_Eigenbetrieb.md).
