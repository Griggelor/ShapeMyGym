# ShapeMyGym 3.18 · Beide Studios auf einem Ersatzserver wiederherstellen

**Die Leitung wählt den Stand und entscheidet über den Wechsel.** Die Notfallhilfe startet dafür zunächst eine private Wegwerfkopie von Nord und Sued. Erst nach Freigabe entsteht ein neuer Serverordner mit eigener Sicherung. Der bisherige Datenbestand wird weder überschrieben noch automatisch gestartet. Diese Anleitung gilt für den lokalen Testbetrieb mit erfundenen Daten.

## Vor dem Wechsel

1. **Den bisherigen Server abschalten.** Auch Aufsicht und automatischen Systemstart anhalten. Einen ausgefallenen Rechner gegen einen unerwarteten Neustart sichern. Empfang und Team über den Wechsel informieren. Ein getrenntes Ersatzgerät kann den tatsächlichen Stillstand des alten Rechners nicht selbst prüfen.
2. **Den Stand festhalten.** Letzten bekannten Sicherungszeitpunkt, ungeklärte Türkontakte, Zahlungsversuche, ausstehende Löschungen und offene Meldungen je Standort notieren. Hinweisfotos fehlen in den Sicherungen. Für jedes Studio separat entscheiden, welche Änderungen seit dem gewählten Stand nachzuholen sind.
3. **Den Ersatzrechner vorbereiten.** ShapeMyGym 3.18 frisch entpacken. Einen geschützten Hauptordner anlegen. Unter Windows nur das vorgesehene Konto zulassen. Unter Linux für sämtliche privaten Ordner 0700 und für die Schlüsseldatei 0600 verwenden. Ein lokales Dateisystem mit harten Verknüpfungen und freiem Speicher für die beiden Datenbanken, Arbeitskopien und die erste verschlüsselte Sicherung wählen.
4. **Drei getrennte Quellen bereitstellen.** Unter `Quelle` die bisherige Datei `profil.id` ablegen. Unter `Archive` die eigenen verschlüsselten .studioarchiv-Dateien sichern, beispielsweise aus der [Zweitkopie](archiv317.md). Im separaten Ordner `Schluessel` die passende `server.key` bereitstellen. Der Schlüssel darf nicht im Archivordner liegen. Die bisherige Kennung und der alte Schlüssel bleiben für frühere Sicherungen erforderlich.
5. **Einen freien Zielnamen wählen.** Beispielsweise `Ersatz-01` im geschützten Hauptordner. Der Zielordner darf noch nicht existieren, selbst ein leerer Ordner wird abgewiesen. Keine symbolischen Links und keine Verzeichnisverknüpfungen verwenden. Beim Versuch auf demselben Rechner kann auch der gestoppte ursprüngliche Serverordner mit seinen lokalen Sicherungen als Quelle dienen.

## Geführter Ablauf

Unter Windows **52_Notfall.cmd** öffnen. Unter Linux im ShapeMyGym-Ordner **sh linux-python.sh -B notfall318.py --assist** ausführen. Die Konsole benötigt für Kennwörter eine verdeckte Eingabe.

1. Option **1** auswählen. Den vollständigen Pfad zum Quellordner eingeben. Für die Zweitkopie Option **2** wählen. Archivordner, Schlüsseldatei und noch freien Zielpfad einzeln angeben.
2. Die Probe ermittelt die Reihenfolge aus den verschlüsselten Archivzeitpunkten. Sie prüft beide Datenbanken, die Sperren früherer Rechte, die Serverbereitschaft und den Tageslauf beider Standorte. Die Ausgabe zeigt den Stand in UTC sowie pro Studio die Zahl der Mitglieder, offenen Fälle, ungeklärten Türkontakte und offenen Zahlungsversuche. Die Zahlen beziehen sich auf den geprüften Archivstand.
3. **Jetzt lässt sich mit der Eingabetaste nach der Probe beenden.** Für eine dauerhafte Übernahme die Angaben prüfen. Nur wenn der alte Rechner abgeschaltet bleibt, die angezeigte Freigabenummer eintragen. Bei einer Warnung über einen Rückfall oder mehr als 30 Minuten Alter zusätzlich `GEPRUEFT` eingeben. Die 30 Minuten sind die Warnschwelle für die Übung.
4. Ein neues, eigenes Kennwort für **admin** zweimal verdeckt eingeben. ShapeMyGym prüft das gewählte Archiv und den Start erneut. Die Freigabenummer ist an den Archivinhalt, das Profil, die Pfade und die geprüften Warnungen gebunden. Ein anderer Inhalt mit demselben Zeitstempel verlangt eine neue Probe. Erst **NOTFALL_CREATED** bestätigt den neuen Bestand.
5. **Neue server.key und profil.id getrennt von den Archiven sichern.** Die bisherige Profilkennung bleibt erhalten, damit frühere Zahlungen beim Abgleich dieselben Zuordnungen haben. Der neue Schlüssel gilt nur für die Sicherungen des Ersatzsystems. Die erste geprüfte Sicherung liegt unter `sicherungen/Notfall-318.studioarchiv`. Die laufenden Datenbanken im privaten Ordner sind lesbar.

Technisch verhindert eine lokale Sperre parallele Zugriffe des Servers, der Aufsicht und der Sicherungsprüfungen. Auch bei einer bloßen Probe können Sperrdateien mit der Endung .run entstehen. Die Freigabenummer dient der eindeutigen Auswahl des geprüften Stands. Sie ersetzt keinen Zugriffsschutz für den Rechner, die Kennung und die Schlüssel.

## Anlauf und fachliche Abnahme

In den folgenden Beispielen `ZIEL` durch den geprüften vollständigen Pfad von `Ersatz-01` ersetzen. Die Starter ohne diese Pfadangabe öffnen das jeweilige Standardprofil.

~~~bat
49_Einrichtung.cmd --root "ZIEL"
50_Zentrale.cmd --root "ZIEL"
~~~

~~~sh
sh linux-python.sh -B einrichtung318.py --root "ZIEL"
sh linux-python.sh -B zentrale318.py --root "ZIEL" --open
~~~

- Zunächst lokal einrichten. Mit **admin** und dem neuen Kennwort anmelden. Wenn stattdessen eine leere Ersteinrichtung des Leitungskontos erscheint, sofort stoppen und den Zielpfad prüfen.
- In Nord und anschließend Sued die Stammdaten, offenen Meldungen, Zahlungen und Zutrittsfälle mit der Probe und den neueren Aufzeichnungen abgleichen. Bereits übermittelte Zahlungen über die vorhandene Vorgangsnummer abfragen. Keine zweite Zahlung wegen einer unklaren Antwort auslösen. Keine automatische Wiederholung eines Zutrittsversuchs. Der Start kann reguläre Tagesläufe für beide Studios ausführen.
- Die gespeicherten Meldungen stehen im Ferndienst. Frühere Alarmaufträge werden nicht erneut versandt. Zuständigkeiten und Bereitschaft neu prüfen. Für jeden Standort eine neue Testmeldung bis zur Reaktion verfolgen.
- Nur das Leitungskonto **admin** ist aktiv. Bisherige Kennwörter, Teamfreigaben, alte Sitzungen, Testausweise, Besuchsnachweise, Firmenfitness-Verknüpfungen und KI-Schlüssel berechtigen nicht mehr zum Zugriff. Die Beitragsautomatik bleibt aus. Geräteprofile neu verteilen und einzeln zuordnen. Weitere Hinweise unter [Zertifikatswechsel](erneuerung318.md) und [Netzwerk](netz318.md).
- Nach dem Wechsel in **Serverstatus** die erste neue laufende Sicherung und den erfolgreichen [Rückspielversuch](rueckspiel317.md) abwarten. Eine neue Zweitkopie in einem getrennten leeren Ziel einrichten. Alte und neue Archive getrennt aufbewahren. Alte Geräteprofile und alte Serverkonfiguration nicht auf den neuen Rechner kopieren.

## Ein einzelnes Konto neu freigeben

Zuerst die aktuelle Berechtigung und die Rolle des früheren Kontos kontrollieren. Danach den Ersatzserver geordnet stoppen. In **52_Notfall.cmd** Option **2** wählen, den Pfad zum neuen Server und Nord oder Sued eingeben. Anmeldename des gesperrten Kontos und das aktuelle Kennwort von **admin** werden verdeckt abgefragt. Für das ausgewählte Konto ein neues Kennwort zweimal eingeben. Keine früheren Kennwörter wiederverwenden. Vorherige Kontokennwörter sind im Ersatzbestand gelöscht und damit für einen Vergleich nicht mehr verfügbar.

Der Vorgang beschränkt sich auf ein gesperrtes Konto ohne Kennwort aus dem Ersatzbestand. Die alte Rolle wird übernommen. Ein weiteres Leitungskonto gilt für beide Standorte. Der Schalter zum Aktivieren eines Kontos im Manager setzt kein neues Kennwort. Den Ersatzserver wieder starten und Anmeldung, Standortbindung und neue Sicherung prüfen.

## Fehlermeldungen und Rückweg

| Meldung | Empfohlene Prüfung |
|---|---|
| NOTFALL_REVIEW | Archiv älter als 30 Minuten oder Rückfall. Erst den zuletzt erwarteten Stand und die fehlenden Änderungen klären. |
| NOTFALL_CONFIRM, NOTFALL_RISK | Freigabenummer oder Warnhinweis erneut prüfen. Keine Übernahme mit einer früheren Freigabe erzwingen. |
| BACKUP_BUSY, NOTFALL_OFFLINE | Laufende Dienste stoppen. Nach einem Rechnerabsturz mit separater Kopie von Kennung, Archiven und Schlüssel in privaten Ordnern arbeiten. |
| BACKUP_KEY, BACKUP_INVALID, BACKUP_PROFILE | Profilzuordnung, Berechtigungen, getrennten Schlüssel und Archiv prüfen. Keine fremden Sicherungen verwenden. |
| BACKUP_EXISTS, BACKUP_TARGET | Einen neuen Zielnamen in einem vorhandenen privaten Hauptordner außerhalb von Quelle und Archiv wählen. |
| NOTFALL_PASSWORD, NOTFALL_ACCOUNT | Eigenständiges Kennwort mit 10 bis 200 Zeichen, Leitungszugang, Standort und gesperrtes Altkonto prüfen. |
| NOTFALL_PARTIAL, abgebrochene Übernahme | Einen begonnenen Ersatzordner gesperrt lassen. Nach einem harten Abbruch können unter `.notfall318-*` lesbare Arbeitskopien liegen. Vor Fremdzugriff schützen und für einen neuen Versuch ein anderes Ziel wählen. |

**Rückweg vor der ersten Nutzung.** Den Ersatzserver samt Aufsicht stoppen. Mit der Leitung klären, welcher vollständige Bestand aktuell und verwendbar ist. Nur einen Server mit seinem eigenen Schlüssel, seinen passenden Geräteeinstellungen und seinem eigenen Sicherungsziel starten. Einen Probelauf und den Alarmweg erneut prüfen.

**Rückweg nach neuen Vorgängen.** Zuerst eine getrennte Sicherung des Ersatzbestands anlegen. Neue Buchungen, Löschungen, Änderungen, Sperren, Eintritte und Meldungen beider Standorte gegen den ursprünglichen Stand abgleichen. Die beiden Systeme haben dieselbe fachliche Kennung. Sie dürfen nicht parallel betrieben werden. Eine automatische Zusammenführung gibt es nicht.

## Aufruf für wiederholbare Prüfungen

~~~sh
basis="$HOME/ShapeMyGym-Versuch"
sh linux-python.sh -B notfall318.py --root "$basis/Quelle" --vault "$basis/Archive" \
  --key "$basis/Schluessel/server.key" --target "$basis/Ersatz-01" --json
~~~

Die reine Probe schreibt bei Erfolg `ok` und `ready` als wahr, `promoted` als falsch. Nur für die bestätigte Übernahme denselben Aufruf um `--confirm FREIGABENUMMER --offline` ergänzen. Bei geprüfter Warnung zusätzlich `--accept-risk` angeben. Die Kennworteingabe bleibt interaktiv. Für die spätere Einzelaktivierung `--root ZIEL --renew-account --site Nord` verwenden. Das Kennwort gehört in keine Befehlszeile oder Protokolldatei.

[Zwölf Fachtests](../tests/test_notfall318.py) prüfen unter anderem ein ersetztes Archiv mit unverändertem Zeitstempel, einen defekten neuesten Stand, die Kontofreigabe, alte Zugänge und einen offenen Zahlungsversuch nach dem Neustart. Ausführbar mit `sh linux-python.sh -B -m unittest -v tests.test_notfall318`. Die lokale Übung nutzt getrennte Ordner auf einem Linux-Rechner. Die echte Umschaltung auf einen zweiten Rechner, ein physischer Datenträgerausfall und Windows 11 bleiben zu prüfen.

## Gemessene Probe unter Linux x64

Alle zwölf Fachtests bestanden mit der mitgelieferten und der Systemlaufzeit. In einer zusätzlichen Konsolenprobe wurden die Kennwörter verdeckt eingegeben. Der Quellordner enthielt ausschließlich die vorab getrennt verwahrte Kennung. Archive und Schlüssel kamen aus separaten Pfaden. Die Prüfung dauerte 4,01 Sekunden, die anschließende Übernahme einschließlich erneuter Probe und neuer Sicherung 3,74 Sekunden. Nach Einrichtung der Ersatzkonfiguration vergingen 7,34 Sekunden vom Start der Zentrale bis zum Nachweis beider Anmeldungen, je eines erhaltenen Falls pro Studio, der vollständigen Dienstmeldung und der nächsten Sicherung. Erst nach dieser Dienstmeldung wurde die Zentrale regulär gestoppt. Das sind Einzelmessungen ohne den manuellen Zeitbedarf für die fachliche Freigabe und den Transport der Dateien.

Im Zahlungstest befand sich ein einzelner noch offener Kartenversuch in Nord. Nach dem Wechsel konnte die bereits vorhandene Zahlung beim lokalen Testpartner bestätigt werden. Der erneute Abgleich nach einem zweiten Start ergab genau einen Versuch und einen Journaleintrag. Weder die Übernahme noch die Kontoerneuerung senden eine Zahlung an einen externen Anbieter.
