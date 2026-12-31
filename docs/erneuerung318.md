# ShapeMyGym 3.18 · Zertifikate rechtzeitig wechseln

Die Testzentrale hält je einen Satz für Team und Kontrollstelle bereit. Die beiden Teamgeräte erhalten je einen eigenen Schlüssel. Die Kontrollstelle nutzt eine getrennte Zertifizierungsstelle. Die normale Laufzeit beträgt 14 Tage. Sobald bei einem der Geräte, einem der beiden Serverzertifikate oder der zuständigen Zertifizierungsstelle höchstens 72 Stunden verbleiben, ist der Wechsel beider Sätze fällig.

**Eine neue Gerätezuordnung braucht einen Menschen.** Nach dem Wechsel müssen die Geräteprofile neu übertragen werden. Die Freigaben der bisherigen Teamgeräte gelten für die alten Zertifikate. Die Leitung prüft die neuen Kennungen und gibt die benötigten Geräte einzeln für Nord oder Sued frei. Die Kontrollstelle braucht ebenfalls das neue Profil. Bis dahin kann der externe Prüfplatz das neue Serversignal nicht bestätigen.

## Den Zeitpunkt festlegen

- Beim Speichern der Einrichtung und vor jedem Start der Zentrale werden fällige Zertifikate automatisch ersetzt. Vor einem geplanten Neustart den Zeitpunkt unter **Serverstatus** prüfen und bei Bedarf den neuen Geräteexport einplanen.
- Bei laufender Zentrale wird das Ablaufdatum etwa alle fünf Minuten kontrolliert. Standardmäßig gibt es keinen automatischen Neustart im laufenden Betrieb. Den Wechsel vor Ablauf bei einem geplanten Stopp durchführen.
- Die optionale Einstellung für einen Wechsel im laufenden Betrieb erlaubt einen geordneten Neustart zwischen 03:00 und 03:15 Uhr Berliner Zeit. Der Wechsel beginnt bei einer fälligen Prüfung in diesem Fenster. Alle vier Dienste werden dazu gestoppt. Eine Schicht mit erreichbarer Leitung wählen. Der Betrieb wird unterbrochen und die Kontrollstelle kann einen Ausfall melden.
- Bei Verlust eines Geräts sofort die betroffene Freigabe sperren. Falls alle bisherigen Zertifikate gemeinsam ersetzt werden sollen, die Zentrale geordnet beenden und den Wechsel über den bestätigten Aufruf auslösen.

Im ShapeMyGym-Ordner lassen sich unter Windows der Stand abfragen und nach dem Stopp ein vorzeitiger Wechsel veranlassen. Die zweite Zeile ersetzt **alle** Geräteprofile.

~~~bat
runtime\python.exe -X utf8 -B zentrale318.py --status
runtime\python.exe -X utf8 -B zentrale318.py --renew --confirm-renew
~~~

Unter Linux x64 entsprechend vorgehen.

~~~sh
sh linux-python.sh -B zentrale318.py --status
sh linux-python.sh -B zentrale318.py --renew --confirm-renew
~~~

Bei einem individuellen Profilordner überall denselben Parameter `--root` angeben. Der Aufruf mit `--status` ist lesend. `expiresAt` gibt den frühesten Ablauf in UTC an. `daysLeft` zählt ganze verbleibende Tage, daher können direkt nach der Erstellung 13 Tage stehen. Das kurze Merkmal `generation` bezeichnet den gemeinsamen Stand. Für eine Gerätefreigabe die vollständige Gerätekennung verwenden.

## Nach dem Neustart

1. Im Manager als Leitung neu anmelden, die vier Dienste und die letzte Sicherung prüfen. Nach einem unterbrochenen Zutritt den letzten Vorgang und die Rückmeldung des Kontakts kontrollieren.
2. Für jeden benutzten Teamplatz und für die Kontrollstelle ein eigenes [Übergabepaket](netz318.md) erstellen. Die Datei und den Übergabecode auf getrennten privaten Wegen übertragen. Den Wechsel am jeweiligen Gerät bestätigen. Die vollständigen Ursprungsprofile müssen im privaten Ordner der Zentrale verbleiben.
3. Für jedes Teamgerät den Fingerabdruck mit dem Manager vergleichen. Alte Zuordnungen entfernen und je Gerät das Konto, den Standort und die Freigabezeit neu wählen. Die Teamfunktion an beiden Standorten mit Testmeldungen prüfen.
4. Die Kontrollstelle mit dem neuen Profil starten. Entwarnung und letzten Kontakt prüfen. Meldungen aus der Unterbrechung sowie offene Vorgänge in Nord und Sued einzeln abgleichen.

## Wenn der Wechsel hängen bleibt

| Zustand | Vorgehen |
|---|---|
| new | Noch keine Zertifikate eingerichtet. Nur beim ersten Start eines neuen Testprofils erwartet. |
| ready | Die geprüften Sätze liegen außerhalb der Wechselgrenze. |
| due | Drei Tage oder weniger verbleiben, eventuell ist das Ablaufdatum bereits erreicht. Die Zentrale geordnet neu starten und danach die Geräte neu zuordnen. |
| recovery | Ein früherer Wechsel steht noch im Journal. Andere lokale Dienste beenden und die Zentrale erneut starten. |
| invalid | Vollständigkeit, Rechte, Uhrzeit und Zuordnung der ursprünglichen Profile prüfen. Das gilt auch bei fehlenden Schlüsseln. Kein automatischer Ersatz beschädigter Dateien. |

Das Modul [Erneuerung](../app/erneuerung318.py) prüft Geräteverzeichnis und Katalog, Schlüssel, Zertifikatsketten, TLS-Rollen und die getrennten Aussteller. Auch vor dem ersten Wechsel ist die gegenseitige Prüfung aller Geräte mit TLS 1.3 erforderlich. Unter Linux wird der lokale OpenSSL-Aufruf verwendet, das Windows-Paket nutzt die mitgelieferte Bibliothek. Der [Erzeuger der Testzertifikate](testcert316.md) muss auf dem System verfügbar sein.

`zertifikate318.json` enthält lokal die Prüfsummen und Ablaufdaten des aktuellen sowie des vorangegangenen Satzes. Eine bereits abgelaufene Verbindung wird abgewiesen. Ein abgelaufener Satz kann erneuert werden, wenn er vorher erfolgreich geprüft wurde und die Dateien unverändert vorliegen. Für die erstmalige Übernahme älterer Übungsprofile ohne bisherige Prüfdatei müssen die vorhandenen Zertifikate noch gültig sein. Ist die Zentrale bereits eingerichtet und diese Prüfdatei fehlt, wird die Neuvergabe auch nach Verlust beider Profilordner gesperrt.

Die Zentrale hält beim Wechsel die Sperren für Verbund, Manager, Prüfdienst und Geräteausgabe. Sie erzeugt die neuen Sätze zuerst in einem geschützten Zwischenordner und prüft beide vollständig. Nach einem Abbruch entscheidet `wechsel318.json` beim nächsten Start über das Verwerfen des unvollständigen Entwurfs oder das Fertigstellen der vorbereiteten Generation. Die einzelnen Umbenennungen haben ein gemeinsames Journal. Während dieser Zeit keine anderen Starter für denselben Ordner verwenden. Bei widersprüchlichem Bestand den bisherigen Ordner geschützt verwahren und die Ursache klären. Der Zwischenordner kann private Schlüssel enthalten. Nach erfolgreichem Abschluss entfernt die Zentrale die alten Schlüssel aus ihrem Wechselordner. Die lokalen Prüfdateien ersetzen keine getrennte Datensicherung.

## Nachweise unter Linux x64

Die [14 automatisierten Prüfungen](../tests/test_erneuerung318.py) liefen mit der mitgelieferten und der vorhandenen Python-Laufzeit. Sie prüfen unter anderem die erneute Freigabe am Teamplatz, den Ausschluss beider alten Gerätearten, beschädigte Schlüssel, Sperren, einen fehlgeschlagenen Erzeugungsvorgang und die Fortsetzung nach einem erzwungenen Abbruch an jeder der vier Umbenennungen. Die Versuche verwenden eigene temporäre Ordner.

~~~sh
sh linux-python.sh -B -m unittest -v tests.test_erneuerung318
python3 -B -m unittest -v tests.test_erneuerung318
~~~

In einem zusätzlichen Wartungsversuch lagen die Ablaufzeiten bei Testbeginn drei Tage und etwa 30 Sekunden in der Zukunft. Die Zertifikate erreichten die Wechselgrenze tatsächlich. Für die Terminentscheidung wurden 02:59 und anschließend 03:00 Uhr Berliner Zeit vorgegeben. Die Prüfungen erfolgten im Abstand von etwa einer halben Sekunde. Im normalen Betrieb beträgt das Intervall fünf Minuten.

| Laufzeit | Vom Eintritt ins Testfenster bis zur erfolgreichen Prüfung der neuen Verbindung | Beobachtete Neustarts |
|---|---:|---:|
| Paket-Python 3.13.5 | 21,133 s | 1 |
| System-Python 3.12.16 | 7,701 s | 1 |

Vor dem Zeitfenster blieb die ursprüngliche Verbindung gültig. Nach dem Wechsel blieben die offenen Testmeldungen in Nord und Sued jeweils einmal erhalten. Die ursprüngliche Anmeldung, der alte Teamplatz und das alte Prüfgerät wurden abgewiesen. Der neue Teamplatz brauchte eine eigene Freigabe. Die Zeitwerte sind Einzelmessungen unter paralleler Testlast. Sie umfassen die Prüfung über das auf demselben Rechner erzeugte neue Profil. Eine Übergabe auf einen anderen Rechner und die menschliche Bearbeitungszeit kommen hinzu.

Ein weiterer Versuch ließ die ausgestellten Endzertifikate nach etwa 16 Sekunden tatsächlich ablaufen. Beide Laufzeiten lehnten den TLS-Aufbau ab. Die folgenden Startprüfungen tauschten die abgelaufenen, zuvor geprüften Sätze erfolgreich aus. Die native Abnahme unter Windows 11, ein echter Stromausfall während der Umbenennungen und ein Gerätewechsel zwischen getrennten Rechnern stehen aus.
