# Kurzlebige Zertifikate für den Teamversuch

Der [lokale Erzeuger](../app/testcert316.py) erstellt für den Übungsbetrieb ein Serverprofil für `127.0.0.1` und je ein Profil für 1 bis 32 Teamgeräte. Die gewählte Laufzeit beträgt 1 bis 30 Tage. Der Zielordner muss neu sein. Die Erzeugung installiert keine Zertifikate im Betriebssystem.

Unter Windows ist der Adapter an die mitgelieferte Python-Laufzeit und `runtime/libcrypto-3.dll` gebunden. Unter Linux lässt sich dieselbe Bindung mit einem System-Python mit `ctypes` und `libcrypto.so.3` prüfen. Der portable Linux-Interpreter enthält kein `_ctypes`. Für den normalen Linux-Start steht der separate Aufruf von OpenSSL im [Profilskript](../scripts/teamprofil316.py) zur Verfügung.

## Umgang mit den Dateien

- Einen privaten lokalen Testordner wählen. `Server` bleibt beim Manager. Für jedes Gerät genau einen Ordner `Team-01`, `Team-02` usw. verwenden. Die Kennung steht in `Kennung.txt` und im Katalog `Server/geraete.json`. Die Freigabe des Kontos im Ferndienst ist separat erforderlich.
- Der Schlüssel der kurzlebigen Zertifizierungsstelle verbleibt im Speicher der OpenSSL-Bindung. Nur das öffentliche Zertifikat `ca.crt` kommt in die Profile. Die einzelnen `station.key` sind unverschlüsselte private Testschlüssel. Die Ordner unter Linux sind mit 0700 und Dateien mit 0600 angelegt. Unter Windows die Zugriffsrechte des privaten Profilordners am Zielgerät prüfen.
- Nach dem Versuch alle Kopien der Übungsprofile entfernen. Bei einem neuen Durchlauf entsteht eine unabhängige Zertifizierungsstelle. Für einen Austausch muss der ganze Satz gemeinsam erneuert werden. Die Geräte erneut zuordnen.

Die Bindung verwendet OpenSSL 3 für [EC-Schlüsselerzeugung](https://docs.openssl.org/3.0/man3/EVP_PKEY_keygen/), [Zertifikatszwecke und IP-Adresse](https://docs.openssl.org/3.0/man5/x509v3_config/), Signatur und [PEM-Ausgabe](https://docs.openssl.org/3.0/man3/PEM_read_bio_PrivateKey/). Der Server besitzt ausschließlich den Serverzweck, die Geräte jeweils den Clientzweck.

## Nachweis unter Linux x64

~~~sh
sh linux-python.sh -B -m unittest -v tests.test_testcert316
python3 -B -m unittest -v tests.test_testcert316
~~~

Die [drei Prüfungen](../tests/test_testcert316.py) bestanden bei beiden Aufrufen. Für den dynamischen Teil des Paketaufrufs lief das installierte `/usr/bin/python3 -I -B` mit Python 3.13.5. Der zweite Aufruf verwendete Python 3.12.16. Zwei Teamgeräte bauten jeweils eine gegenseitig authentisierte TLS-1.3-Verbindung über ein lokales Socketpaar auf. Beide Seiten prüften die Zertifikate der Gegenstelle und tauschten Testdaten aus. Falsche Zieladresse, fremde Zertifizierungsstelle und ein Serverzertifikat in der Clientrolle wurden abgewiesen.

Alle 33 benötigten Funktionsnamen waren in der Exporttabelle der mitgelieferten Windows-x64-DLL vorhanden. Prüfung unter Windows 11 mit `runtime\python.exe -X utf8 -B -m unittest -v tests.test_testcert316` und Kontrolle der Ordnerrechte stehen aus.
