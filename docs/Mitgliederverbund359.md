# Zwei App-Dienste mit gemeinsamen Gerätefreigaben

Im [lokalen Prüfverbund](../scripts/mitgliederverbund359.py) verwenden zwei selbstständige HTTPS-Prozesse auf demselben Rechner einen gemeinsamen Katalog. Ein Mitglied meldet sich an einem Dienst an, bucht über den anderen und kann die Quittung nach dem Prozesswechsel wieder abrufen. Vorher beendete der zweite Prozess den Aufruf mit abgelaufener Sitzung. Die bisherigen Einzelzugänge bleiben unverändert.

## Was wird ausgeführt?

Mit Python 3.12 oder 3.13 und OpenSSL im Projektordner oder mit der portablen Laufzeit starten.

~~~sh
python -B -m unittest -v tests.test_mitgliederverbund359 tests.test_mitgliederdienst352
~~~

Die [Prüfung](../tests/test_mitgliederverbund359.py) legt für Nord und Sued synthetische Mitglieder und drei kurzlebige Testgeräte an. Der Aussteller gilt nur im Prüfverzeichnis. Die Zertifikatswerkzeuge tragen intern die bisherigen Dateinamen des Testlabors. Es gibt keine Freigabe am Verwaltungsplatz. Ein Dienst akzeptiert ausschließlich den lokalen Rechner und gegenseitig geprüfte TLS-Verbindungen. Die sechs [Mitgliederwege](Mitgliederdienst352.md) bleiben auf diese Fachfunktionen beschränkt. Nur das zusätzliche Prüfprofil bietet die Geräteliste über POST auf `/v1/devices` an. Es hat keine eigene Verwaltungsoberfläche.

| Entscheidung | Nachweis |
| --- | --- |
| Sitzung | Der Katalog ordnet jede aktive Sitzung dem Testgerät, Mitglied, Standort und der Generation zu. Die Fachlogik prüft Kontoversion und Zuordnung. Der Dienst legt keinen dauerhaften lokalen Sitzungsvorrat an. |
| Ersatz und Rücknahme | Eine Anmeldung mit Ersatzreferenz entzieht genau den aktiven Vorgänger und erteilt dem neuen Gerät die Freigabe in einer Transaktion. Die Geräteliste kann ein anderes aktives Gerät trennen. Dessen Übungszertifikat bleibt für das Konto gesperrt. Abmelden erlaubt spätere Neuanmeldung. Ein abgelaufenes Gerät verschwindet aus der Liste und kann danach nicht über seine frühere Referenz zurückgenommen werden. |
| Grenzen | Höchstens fünf aktive Geräte und fünf Ausgaben je Konto und Standort in 60 Sekunden. Ablehnungen zählen pro Anmeldename und für das Profil insgesamt. Namen sind im Testbestand global eindeutig. Eine abgewiesene Ersetzung behält das bisherige Gerät. Die Probe vergleicht 59,999 mit 60 Sekunden und die Konkurrenz um die letzte Freigabe. |
| Buchung | Nach 15 Minuten Inaktivität oder spätestens einer Stunde erlischt die Sitzung. Die Geräteliste verlängert die Frist nicht. Bei Ablauf während der Buchung bleiben Platz und Quittung unverändert. Ein erneuter Auftrag mit derselben Kennung wirkt nur einmal. |
| Wiederanlauf | Start und Fachzugriff verlangen den vorhandenen Katalog. Ein Dienstneustart behält das Zeitfenster und die aktiven Freigaben. Während der Übernahme ist der Bestand gesperrt. Nach Generationswechsel ist eine neue Anmeldung erforderlich. |

## Grenzen vor einer Freigabe

Der Katalog serialisiert die Anfragen beider Prozesse. Erst nach dem Fachabschluss endet die Katalogtransaktion. Beide Datenbanken bilden keine gemeinsame verteilte Transaktion. Bei unklarer Antwort den Beleg abfragen. Die monotone Uhr gilt für Prozesse auf demselben laufenden Rechner. Der Testordner wird verworfen. Ein Betrieb über Rechnerneustarts, kopierte Kataloge oder Netzlaufwerke ist nicht vorgesehen.

SEC-01 bis SEC-03 bleiben für reguläre Dienste, eine dauerhafte persönliche Geräteverwaltung einschließlich inaktiver Geräte, die Integration der Mobiloberfläche und die unabhängige Betriebsabnahme offen. Diese Tests aktivieren keine Verbindung der Offline-App und keinen öffentlichen Dienst.
