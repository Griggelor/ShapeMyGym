# Simulator und Manager in zwei Fenstern

Im **Verbund** startest du beide Programme unabhängig voneinander auf demselben Rechner. Der Simulator hält den Spielstand bereit. Die Verwaltung erledigt die fachliche Arbeit, zum Beispiel die Klärung eines Zutrittsfalls und das Mahnwesen. Verwende ausschließlich Testdaten. Die Studiohardware, Zahlungen und Partnerantworten werden simuliert.

## Das erste Mal verbinden

1. Öffne im entpackten Ordner `ShapeMyGym` den Simulator. Das Browserfenster zeigt ein animiertes Studio mit dem Hinweis **Warte auf Verbindung**. Die Animation ist eine Vorschau. Die Spielzeit steht.
2. Lass das Startfenster geöffnet und starte den Manager in einem zweiten Fenster. Für den ersten Versuch nimm beide Starter aus demselben Paket.
3. Sobald die Verbindung steht, lädt der Simulator die Spielwelt. Neben dem Standort stehen Spielstand und Manager-Version. Auf schmalen Bildschirmen findest du die Version auch unten auf der Seite. Die Verwaltung zeigt **Verbund** und die Nummer des Spielstands.

| Start aus demselben Ordner | Windows | Linux |
|---|---|---|
| 1. Simulator | `08_Simulator_Server.cmd` | `sh Simulator_Server.sh` |
| 2. Manager | `09_Manager.cmd` | `sh Manager.sh` |

Ohne Zusatz öffnen beide Programme Spielstand 1. Für einen anderen der neun Spielstände ergänze bei **beiden** Befehlen beispielsweise `--slot 2`. Der gemeinsame Start über `01_Simulator.cmd` oder `sh Simulator.sh` bleibt für das bisherige Labor verfügbar. Verwende dazu einen freien Spielstand.

**Zugänge privat halten.** Beide Programme haben eigene lokale Adressen. Wenn sich der Browser nicht öffnet, verwende jeweils die vollständige Adresse aus dem passenden Startfenster. Sie enthält einen privaten Zugang. Die Seite entfernt den Schlüssel aus der Adresszeile und merkt ihn sich im Tab. Weder Startadressen noch die Verbindungsdatei weitergeben oder in einem Fehlerbericht speichern.

## Zwischen Spielwelt und Verwaltung wechseln

- **Verwaltung** öffnet aus der Spielwelt die verbundene Testverwaltung als Studioleitung am gewählten Standort. Der Direktlink aus einer Zutrittsmeldung wählt zusätzlich die zugehörige Akte. **Mahnwesen öffnen** springt zur Bearbeitung in den Finanzen.
- **Spielwelt** neben der Standortwahl der Studioleitung führt zum selben Studio im Simulator. Die Schaltflächen öffnen jeweils einen neuen Tab oder ein neues Fenster. Wenn sich nichts öffnet, prüfe die Pop-up-Einstellungen für diese lokale Adresse.
- Um eine andere Rolle zu prüfen, verwende die Anmeldung im eigenen Managerfenster. Das Testprofil der Studioleitung hat die vollständige Verwaltungsansicht.

### Einen Fall durchspielen

1. Öffne in der Spielwelt **Schicht** und **Regeln**. Aktiviere **Studio ohne Personal**, wähle **Videoauswertung** und speichere. Das Videosignal ist synthetisch. Es gibt keine Kameraübertragung.
2. Wähle **Einlass testen** und einen gültigen Vertrag einer Person, die noch nicht im Studio ist. Simuliere zwei Personen mit einer Karte. Öffne über **Meldungen** die zugehörige Akte.
3. Prüfe in der Verwaltung die Türöffnungen und fordere bei einem passenden Treffer Auskunft an. Spiele die verweigerte Auskunft durch und prüfe den Empfänger. Erst nach ausdrücklicher Freigabe soll ein Beleg für die Tageskarte entstehen. [Weitere Schritte im Ferndienst](nachtschicht.md).
4. Wechsle im Manager den Standort zwischen Nord und Sued und prüfe, ob die Akte nur am betroffenen Standort erscheint.

## Einen anderen Manager ausprobieren

Beende den Manager mit **Strg+C** in seinem Startfenster. Das Schließen des Browser-Tabs allein beendet den Prozess nicht. Der Simulator bleibt geöffnet. Er meldet **Manager getrennt** und wartet. Die Spieluhr pausiert. Je Spielstand kann sich ein Manager verbinden.

Für den Wechsel zu einer anderen Paketkopie brauchst du einen Manager, der die getrennte Betriebsart und die Laborschnittstelle 1 unterstützt. Der frühere eigenständige Manager 0.1.1 hat diesen Anschluss noch nicht. Verwende nur vertrauenswürdige lokale Pakete.

- **Windows** — Ziehe aus dem Simulator-Ordner die Datei `daten\Labor3\spiel-1\Manager.fitlink` auf `09_Manager.cmd` in der gewünschten Manager-Kopie.
- **Linux** — Führe im Ordner der gewünschten Manager-Kopie `sh Manager.sh --link '/Pfad/zum/Simulator/ShapeMyGym/daten/Labor3/spiel-1/Manager.fitlink'` mit dem tatsächlichen Pfad aus.

Für Spielstand 2 heißt der Unterordner `spiel-2` und entsprechend weiter. Die aktive Verbindungsdatei liegt beim Simulator. Lass sie dort. Nach dem Wechsel lädt der Spiel-Tab den Standort aus dem aktuellen Spielstand neu. Verwende für die Verwaltung das neue Managerfenster. Prüfe die Spieluhr und starte sie bei Bedarf wieder.

**Nach einer Unterbrechung** prüfe zuerst Protokoll und Belegstatus. Die Spielwelt wiederholt offene Eingaben und Bestätigungen im Verbund nicht automatisch. Nicht gespeicherte Formulare gehen beim Neuladen verloren. Falls auch der Simulator beendet wurde, beginne mit dessen Starter und den neuen lokalen Adressen.

Für einen reproduzierbaren Vergleich verschiedener Manager gibt es zusätzlich den [Generationstest mit temporären Daten](generationstest.md).

## Prüfumfang der Oberfläche

Unter Linux mit Qt WebEngine wurden Simulator 3.2.0 und Manager 0.2.0 aus zwei frisch entpackten Kopien mit temporärem Spielstand 2 geprüft. In zwei gleichzeitig geöffneten Browserfenstern stimmten beide Sprungziele mit den getrennten lokalen Startadressen und dem gewählten Standort überein. Das Serviceprofil hatte keinen Sprung in die Spielwelt.

Der Durchlauf in einem Prüftab folgte den Zieladressen direkt. Er umfasste den Wechsel von Nord nach Sued, die Videomeldung, den Sprung zum Einzelfall, die verweigerte Auskunft, die ausdrücklich bestätigte Tageskarte, den offenen Beleg bei der einlassenden Person und den Sprung ins Mahnwesen. Zwei Managerwechsel, darunter einer bei laufender Spieluhr, und das Beenden des Simulators wurden ebenfalls geprüft.

In gesonderten Fehlerproben erkannte die Spielwelt einen neuen Manager auch ohne sichtbare Zwischenmeldung. Bei einem abgelehnten Spiel-Login und einem simulierten Netzfehler beim Speichern der Schichtregeln wurde jeweils genau ein Versuch gezählt. Im bisherigen Labor bestanden 17 von 17 Simulatorprüfungen, 5 von 5 Verwaltungsprüfungen und 9 von 9 Ferndienstprüfungen. Native Windows-Tests und Freigaben echter Partner stehen aus.
