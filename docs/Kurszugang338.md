# Gemeinsame Kursfreigaben für zwei Anmeldedienste

Ein Mitglied meldet sich an einem Testportal an und bucht über ein zweites. Beide Portale verwenden getrennte lokale Anmeldedatenbanken. Im [Prüfprogramm](../scripts/kurszugang338.py) verwaltet PostgreSQL die Kursfreigaben und die [Kursplätze](PGKurse331.md) gemeinsam. Der Versuch läuft zuerst für Nord und danach für Sued.

## Wann gilt eine Freigabe?

- Das lokale Portal prüft die Sitzung und den Standort. PostgreSQL ordnet die Freigabe einem Konto, einem Mitglied, dem Standort und der aktuellen Schreibgeneration zu.
- Pro Konto und Standort sind in einem gleitenden Zeitfenster von 60 Sekunden höchstens fünf neue Freigaben zulässig. Ein Widerruf gibt keinen Versuch vorzeitig zurück. Nach genau 60 Sekunden fällt die betreffende Vergabe aus der Zählung.
- Eine Freigabe endet nach 15 Minuten ohne erfolgreiche Buchungsanfrage, spätestens eine Stunde nach Ausstellung. Sie endet früher, wenn die ausstellende Portalsitzung abläuft. Die Abmeldung widerruft alle aus dieser Sitzung abgeleiteten Freigaben. Eine zweite Anmeldung desselben Mitglieds bleibt nutzbar. Maßgeblich sind ganze Sekunden der Datenbankuhr. Eine Statusabfrage oder eine abgelehnte Buchung verlängert die Frist nicht.
- Nach dem Warten auf die Kontosperre prüft der Dienst die Zuordnung erneut. Unmittelbar nach der Buchung prüft er die Frist ein zweites Mal. Ist sie inzwischen abgelaufen, nimmt dieselbe Transaktion die Belegung, die Quittung und die Kursrevision zurück.

## Prüfablauf und Grenzen

Die [portablen Tests](../tests/test_kurszugang338.py) laufen mit `python -B -m unittest -v tests.test_kurszugang338`. Sie verwenden eine vorgegebene Uhr und SQLite-Transaktionen im Arbeitsspeicher. Damit prüfen sie Fristgrenzen, den Kursbeginn in Berliner Ortszeit, geänderte Zuordnungen und die Rücknahme bereits ausgeführter Änderungen.

Im eingerichteten [PostgreSQL-Labor](PGSpeicher330.md) startet `python -B scripts/kurszugang338.py` die Prüfung mit echten Zeilensperren. Zwei gleichzeitige Anfragen für denselben Auftrag müssen je Standort genau eine Buchung ergeben. Nur eine von zwei konkurrierenden Freigaben darf den letzten Platz im Zeitfenster erhalten. Der Widerruf muss am anderen Portal wirken. Nach einer Kontosperre bleiben frühere Freigaben auch nach der Entsperrung ungültig.

Nach dem Wechsel zur zweiten Schreibgeneration benötigt das Mitglied eine neue Freigabe. Die Wiederholung derselben Buchung muss die ursprüngliche Quittung liefern. Erwartet werden zwei Quittungen und zwei belegte Plätze über beide Standorte.

Das Schema `smg338` in Version 1 entsteht ausschließlich im privaten Wegwerfcluster. Nach der Prüfung entfällt der gesamte Laborbestand. Die reguläre Studioverwaltung und die App verwenden weiterhin ihre bisherigen Anmeldewege. Eine gemeinsame produktive Identitätsverwaltung und die Wiederherstellung der Freigaben auf einem getrennten Rechner bleiben offen.
