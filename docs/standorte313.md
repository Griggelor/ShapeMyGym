# Standortprofile · Manager 0.12.0 und Simulator 3.13

## Studio Nord ohne Personal einrichten

1. Im Verbund den Simulator und den separaten Manager starten. Als Studioleitung im Manager oben **Studio Nord** auswählen und auf der Übersicht **Standort einrichten** öffnen.
2. **Ohne Personal** markieren. Zum Beispiel den Anzeigenamen „Trainingshalle“, 45 Sekunden und zwei Tage wählen. **Standort speichern** drücken. Das Profil zeigt jetzt die neue Version.
3. In der Spielwelt unter **Einstellungen** den Ferndienst kontrollieren. Bei einer offenen älteren Ansicht aktualisieren. Über **Schicht** einen zusätzlichen Durchgang testen. Im Manager unter **Zutrittsfälle** die Meldung, den Leser und mögliche Einlasser prüfen.
4. Zum Vergleich oben zu **Studio Süd** wechseln und dort **Besetzter Empfang** beibehalten. Die Zuordnung von Mitgliedern, Lesern und Belegen bleibt an der ursprünglichen Standortkennung hängen. Der Anzeigename gilt für das Profil und die Übersicht der Leitung.
5. Alternativ direkt im Spiel unter **Einstellungen** oder vor der ersten Trainingsrunde **Ohne Personal starten** wählen. Das wirkt sofort. Für die Rückkehr **Empfang besetzen** wählen. Vorher zusätzliche Personen und blockierende Vorfälle klären.

## Was sich ändert

| Einstellung | Wirkung |
| --- | --- |
| Ohne Personal | Der Simulator wechselt zu Fernmeldungen und lässt zusätzliche Durchgänge prüfen. Die Übersicht der Leitung verlinkt bei verfügbarer Fallverwaltung direkt zu den Zutrittsfällen. |
| Besetzter Empfang | Vor-Ort-Aktionen und Rundgänge sind wieder möglich. Die Übersicht verlinkt zu den Aufgaben. |
| Zeitfenster | 1 bis 300 Sekunden zum Abgleich am Leser für neu erzeugte Meldungen. Alte Meldungen behalten das erfasste Fenster. |
| Antwortfrist | 1 bis 30 Tage als Vorschlag des Managers für eine neue Namensauskunft. Bereits terminierte Anfragen behalten ihr Datum. |

Die Entscheidung über Einlasser und Tageskarte bleibt beim Menschen. Ein Profilwechsel löst weder Forderungen noch Türbefehle aus. Details unter [Nachtschicht](nachtschicht.md) und [Zutrittsfälle](faelle.md).

## Austausch und Sicherung

**Gespeichertes Profil exportieren** liefert die gespeicherten Werte eines Standorts. **Profil einlesen** prüft die Datei zuerst und zeigt die Werte im Formular. Erst **Standort speichern** übernimmt den Entwurf. Zum Verwerfen die Ansicht neu laden. Im Spiel betreffen die bisherigen Import- und Exportknöpfe weiterhin die Simulationskonfiguration. Das Standortprofil wird im Manager übertragen.

```json
{
  "format": "shapemygym.standort/1",
  "site": "Nord",
  "label": "Trainingshalle",
  "unstaffed": true,
  "window": 45,
  "days": 2
}
```

UTF-8, maximal 4096 Byte. Standortkennung und Dateiformat müssen passen. Doppelte und fremde Felder werden abgewiesen. Die Datei enthält keine Konten, Mitgliederdaten oder Spielstände. Unter **Einstellungen → Datensicherung** eine vollständige Sicherung des jeweiligen Datenbestands anlegen. Das Profil liegt in der bestehenden Metadatentabelle des Managers. Eigenständige Verwaltung und Verbund haben getrennte Datenbestände.

## Trennung und Kompatibilität

Nur die Studioleitung darf über `studio.profileRead`, `studio.profilePreview` und `studio.profileSet` auf das Standortprofil zugreifen. Die Schreiboperation verlangt eine Bestätigung, die aktuelle Versionsnummer und eine Vorgangskennung. Wiederholungen derselben Anfrage ändern den Zustand kein zweites Mal. Parallel geänderte Profile erfordern ein Neuladen. Im Verbund vermittelt das optionale Merkmal `facility.v1` zwischen den Diensten. Das Spiel prüft, ob die Betriebsart gewechselt werden kann. Blockiert ein offener Vorfall, bleiben beide Seiten unverändert. Der Manager enthält keine Spielregeln.

Die beiden vorgegebenen Standorte sind getrennt konfigurierbar. Weitere Standortkennungen, Personaleinsatzzeiten und automatische Dienstpläne sind offen. Aus Gründen der Reproduzierbarkeit startet ein neuer Spielstand weiterhin mit besetztem Empfang. Ältere Spielstände behalten ihre aktiven Schichtregeln. Ältere Manager ohne Profilunterstützung nutzen die bisherigen Schichtregeln im Simulator. Die eigenständige Verwaltung zeigt die Betriebsart und Aufgaben an. Die Fallbearbeitung bleibt im lokalen Testverbund. Es gibt keine Freigabe für echte Türsteuerung, Videoanalyse oder automatische Abrechnung.

## Nachweis

`python3 -B -m unittest -v tests.test_facility313 tests.test_unstaffed tests.test_link tests.test_link_contract`

Auf Linux bestanden 27 von 27 Tests in 13,857 Sekunden. Die vier neuen Tests prüfen die Standortgrenze, Importprüfung und Rolle, Konflikte und Wiederholung, die Rücknahme bei einem blockierten Wechsel sowie beide Richtungen im getrennten Verbund einschließlich Neustart. Die Browserprobe mit temporärem Spielstand prüft das Speichern durch die Leitung und den unverbindlichen Importentwurf. Sie wechselte in der getrennt gestarteten Spielwelt zum besetzten Empfang und zurück zum Ferndienst.
