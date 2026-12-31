# ShapeMyGym 3.16 · Geräte im Ferndienst zulassen

**Die Leitung verwaltet Geräte und Einsatzplan lokal.** Über den Teamzugang kann ein freigegebenes Konto an genau einem Standort Meldungen ansehen, erstellen, übernehmen, übergeben und abschließen. Durch die Anmeldung entstehen keine Sitzung für die gesamte Verwaltung und kein Zugriff auf den Mitgliederbestand, Finanzen, Sicherung oder Türbefehle.

## Erster Teamplatz im Testverbund

1. Im [Testverbund](verbund316.md) als Leitung **Studio Nord** wählen. Ein persönliches Testkonto mit Rolle Service oder Technik einrichten. Für den Übungsfall den Erstkontakt im Dienstplan prüfen. Auch ein Leitungskonto kann für den begrenzten Zugang zugelassen werden.
2. **39_Team.cmd** öffnen. Unter **Gerätekennung anzeigen** zeigt der Anmeldebildschirm den SHA-256-Fingerabdruck des Gerätezertifikats. Im Manager unter **Serverstatus → Geräte verwalten** den Eintrag **Team-01** wählen. Alle 64 Zeichen vergleichen. Andere Geräte können mit ihrer vollständigen Kennung eingetragen werden.
3. Das Konto und eine Freigabe von einer, acht oder 24 Stunden auswählen. Nach der Freigabe mit dem zugeordneten Kennwort am Teamplatz anmelden. Eine Gerätefreigabe ersetzt keine Anmeldung. Für Sued einen anderen Eintrag verwenden, etwa **Team-02** mit `sh Betrieb.sh --join Team-02` oder `runtime\python.exe -X utf8 -B betrieb316.py --join Team-02`.
4. Pro Gerät gilt eine Sitzung für 15 Minuten. Danach erneut anmelden. Eine Neuanmeldung entwertet die alte Sitzung dieses Geräts. Nach fünf Fehlversuchen in einer Minute zunächst warten. Eine kurze Verbindungsunterbrechung kann die laufende Sitzung überstehen. Vor einer Wiederholung den Fallstand prüfen. Es gibt keine automatische Nachholung eines Klicks.
5. Mit **Sperren** im Manager die Zuordnung aufheben. Ab der nächsten Serveranfrage ist die Sitzung abgewiesen. Ein bereits geöffneter Bildschirm kann bis zur nächsten Abfrage noch die alte Anzeige enthalten. Kennwort- und Kontowechsel, abgelaufene Freigabe und Wechsel der ausstellenden Zertifizierungsstelle erfordern eine neue Freigabe. Alte Zuordnungen zunächst sperren.

## Abgegrenzter Versuch mit zweitem Gerät

Die Teamverbindung verwendet TLS 1.3 mit Zertifikatsprüfung in beiden Richtungen. Der Dienst und das lokale Browserfenster binden sich ausschließlich an 127.0.0.1. Die Browserstrecke auf dem Teamrechner läuft lokal über HTTP. Die Geräteidentität beruht auf einer kopierbaren Schlüsseldatei. Ein geschütztes Betriebssystemkonto ist Voraussetzung. Einen privaten Schlüssel niemals per E-Mail oder zusammen mit dem Kennwort verteilen.

Ein freigegebener, transparenter TCP-Tunnel kann die lokale Adresse 127.0.0.1 und Port 18736 des Teamrechners mit 127.0.0.1 und demselben Port des Servers verbinden. Der Tunnel muss außerhalb von ShapeMyGym eingerichtet und geprüft sein. Ausschließlich den Teamdienst einbeziehen. Verwaltung, Alarmfenster, Leser und deren Startadressen bleiben lokal.

Auf dem Teamrechner ein frisch entpacktes Programmpaket ohne Serverdaten und nur das zugeordnete Geräteprofil ablegen. Die eigenen Dateien `station.key`, `station.crt` und `ca.crt` genügen. Das Teamfenster separat aufrufen. Der Starter 39 ist für die Übung auf einem gemeinsamen Rechner gedacht.

~~~sh
sh linux-python.sh -B team316.py --profile "$HOME/ShapeMyGym-Team/Team-01" --port 18736
~~~

~~~bat
runtime\python.exe -X utf8 -B team316.py --profile "%USERPROFILE%\ShapeMyGym-Team\Team-01" --port 18736
~~~

Die [lokale Tunnelprobe](../scripts/tunnelprobe316.py) startet einen getrennten Clientprozess mit genau drei Profildateien. Sie prüft Berechtigung, Trennung der Standorte, unterbrochene Verbindung, Wiederanmeldung, doppelte Aufträge und Widerruf auf demselben Rechner. Eine echte Standortverbindung, Netzwerkverzögerungen und zwei physische Geräte stehen aus.

## Profile erneuern

Der Schnellstart erstellt im privaten Verzeichnis `daten/Betrieb316/Teamprofile` einmalig zwei Geräteprofile für sieben Tage. Vor jedem Verbundstart erfolgt eine Probe mit Server und Team-01. Abgelaufene oder widersprüchliche Zertifikate deaktivieren diesen Zugang. Im laufenden Dienst prüft jede neue TLS-Verbindung die Zertifikate. „TLS aktiv“ zeigt den gestarteten Dienst an. Die erfolgreiche Anmeldung am konkreten Gerät ist separat zu prüfen.

Für den Wechsel zuerst die alten Gerätefreigaben beider Studios sperren. Teamfenster und Verbund geordnet stoppen. Nur den bisherigen Ordner `Teamprofile` in einen geschützten Bereich verschieben und beim Neustart einen neuen Satz erzeugen lassen. Den restlichen Datenordner unverändert lassen. Neue Kennungen vergleichen und Geräte einzeln freigeben. Bei Verwendung des Einzelstarts `server315.py --team` nur den Serverordner angeben. Dann findet die beidseitige Prüfung erst beim Verbindungsaufbau statt.

Für einen unabhängigen Versuch liefert `sh linux-python.sh -B scripts/teamprofil316.py --target "$HOME/ShapeMyGym-Testprofile" --devices 2 --days 7` einen neuen Satz. Unter Linux nutzt das Skript kurzzeitig einen privaten CA-Schlüssel im temporären Verzeichnis. Nach regulärem Ende bleibt in den Profilen nur der öffentliche Teil der CA. Unter Windows verwendet es die [mitgelieferte OpenSSL-Bibliothek](testcert316.md). Die privaten Geräteschlüssel bleiben unverschlüsselt im jeweiligen Profil. Das ZIP enthält keine ausgestellten Schlüssel.

Technische Grundlagen · [Python SSLContext](https://docs.python.org/3/library/ssl.html) · [TLS-Konfiguration](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html) · [X.509-Profile](https://docs.openssl.org/3.0/man5/x509v3_config/)
