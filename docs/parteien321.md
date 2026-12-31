# ShapeMyGym 3.21 · Vertragsparteien korrigieren

Die Studioleitung kann **Vertragspartner** und **zahlende Person** einzeln oder gemeinsam ändern. Die Zuordnung gilt ab dem Speichern für den ausgewählten Vertrag und seine neu erstellten Belege. Mitglied, gesetzliche Vertretung, Zutritt, Tarif und frühere Unterlagen bleiben unverändert.

Der Ablauf ist im lokalen Teststudio und in der lokalen Serverzentrale verfügbar. Nur erfundene Testdaten verwenden. Diese Funktion bearbeitet die im Testvertrag hinterlegten Namen. Sie prüft keine Identität oder Vertretungsbefugnis und führt keinen rechtsverbindlichen Vertragswechsel durch. Es findet kein Bankverkehr statt.

## Im Manager ausprobieren

1. **Nord → Verträge & Tarife → Details** öffnen. Im Demobestand eignet sich der bezahlte Vertrag **V-0001**. **Vertragsparteien prüfen** wählen.
2. Standort, Vertragsnummer und Mitglied kontrollieren. **Belegzuordnung** zeigt je Rechnung die beiden zugehörigen Namen und deren Version. Bei vorhandenen Mandaten erscheint zusätzlich **SEPA-Mandate**. Fehlt im Beispielbestand das Abschlussdokument, zeigt die Ansicht einen Hinweis. Die Ausgangsangaben dann anhand der verfügbaren Unterlagen prüfen.
3. Beispielsweise nur die zahlende Person ändern und **Zuordnung korrigiert** wählen. Daneben stehen **Schreibfehler** und **Namensänderung** zur Auswahl. Beide Namen sind Pflichtfelder mit höchstens 100 Zeichen. Eine unveränderte Eingabe speichert keine neue Version.
4. Über **Vorschau prüfen** beide Namen und die Anzahl unveränderter Unterlagen prüfen. **Zurück zur Eingabe** behält den Entwurf. Die Bestätigung setzen und **Korrektur speichern** wählen.
5. Die Details erneut öffnen. Die neuen Angaben erscheinen am Vertrag. **Verlauf** innerhalb der Parteienansicht zeigt die Änderungen mit vorherigem und neuem Stand, Grund, Zeitpunkt und bearbeitendem Konto. Die bisherigen Belege behalten die alte Zuordnung. **Studio Süd** führt einen eigenen Bestand.

Bei einer zwischenzeitlichen Änderung **Gespeicherten Stand neu laden** wählen. Dies verwirft den Entwurf und liest die aktuellen Angaben ein. Nach einem Verbindungsabbruch zuerst den Verlauf prüfen. Dieselbe bestätigte Anfrage kann auch nach einem Neustart höchstens eine Version anlegen.

## Wann sperrt das Studio die Änderung?

| Befund | Weiteres Vorgehen |
| --- | --- |
| Rechnung offen, überzahlt, strittig oder in Prüfung | Markierte Belege unter **Finanzen** prüfen. Auch ein fehlender Erstbeleg bei einem kostenpflichtigen Abschluss, eine offene Zahlung, Vorankündigung, Mahnsperre oder ein Entwurf verhindern die Änderung. |
| Beleg und Nebenbuch weichen voneinander ab | Das Journal je Beleg und Zahlung prüfen. Ein ausgeglichener Gesamtsaldo allein reicht nicht aus. |
| Aktives Testmandat | Unter **Finanzen → Lastschrift** prüfen und gegebenenfalls getrennt widerrufen. Kein Mandat wird automatisch übertragen oder neu angelegt. |
| Beendeter, widerrufener oder verbrauchter Vertrag oder Partnerzugang | Die Zuordnung kann eingesehen werden. Eine Korrektur ist für laufende oder geplante private Verträge vorgesehen, bei Kündigung bis einschließlich des letzten Vertragstags. |
| Fehlende Vertragsparteien oder lückenhafter Verlauf | Bestand und Sicherung prüfen. Unbekannte Zuordnungen werden nicht aus dem aktuellen Mitgliedsnamen abgeleitet. |
| U18 | Die Oberfläche erinnert an die gesonderte Prüfung der Zustimmung der gesetzlichen Vertretung. Die Mitgliederakte bleibt bestehen. |

Service, Finanzen, Technik, Mitglieder und entfernte Teamzugänge können diese Änderung nicht durchführen. Auch in der Spielwelt und den getrennten Partnerprofilen ist die Funktion gesperrt. Die bisherigen Leserechte am aktuellen Vertrag bleiben erhalten.

## Beispiel für eine spätere Erstattung

Ein bezahlter Erstbeitrag vom 31. Januar gehört zum Ausgangsstand. Nach der Korrektur erhält der Vertrag Version 1. Im lokalen Studio wird ein neues Testmandat erfasst. Eine Erstattung im Februar öffnet den Erstbeleg wieder. Das Studio verhindert für diesen Altbeleg sowohl die SEPA-Ankündigung als auch einen Einzug mit dem neuen Mandat. Nach Klärung bleibt ein manueller Eingang für die alte Rechnung möglich. Der danach neu erstellte Februar-Beitrag kann das neue Mandat verwenden. Bei einer Rücklastschrift gilt dieselbe Trennung.

Die Zuordnung folgt der Reihenfolge der Belegerstellung. Ein vorab ausgestellter Beleg für einen späteren Monat bleibt beim früheren Stand. Frühere Dokumente und Finanzexporte werden nicht umgeschrieben. Die Finanzansicht verwendet weiterhin die Mitgliedszuordnung. Für die damaligen Vertragsparteien dient **Belegzuordnung**. Bei Altbeständen ohne frühere Versionen ist der erste gespeicherte Zuordnungsstand der Ausgangspunkt. Davor liegende Änderungen lassen sich aus ihm allein nicht rekonstruieren.

## Technische Prüfung

`vertrag.parties` liest den Vertrag am gewählten Standort. Für `vertrag.preview` und `vertrag.apply` gilt die Aktion `parties`. Die Bestätigung ist an Konto, Standort, Eingaben, Vorgangsnummer, Vertragsstand, Version, Unterlagen, Zahlungsstand und Berliner Geschäftstag gebunden. Ein Neustart des Prozesses erfordert eine neue Vorschau für noch offene Aufträge.

Aktuelle Angaben, neue Verlaufsversion, Geschäftseintrag und Quittung werden gemeinsam gespeichert oder vollständig zurückgenommen. Die Versionsdaten liegen getrennt vom allgemeinen Protokoll im vorhandenen Datenbestand. Sie enthalten beide Namenspaare und je eine Obergrenze für Rechnungs- und Mandatsnummern des Vertrags. Der allgemeine Geschäftseintrag enthält neben Zeitpunkt, Standort und bearbeitendem Konto nur Aktion, Vertragsnummer und Version. Der Archivvergleich kontrolliert die Versionsfolge und ihre Zuordnungen. Sicherungen enthalten die historischen Namen und sind entsprechend vertraulich zu behandeln.

Die [Fachtests](../tests/test_parteien321.py) nutzen ausschließlich temporäre Testdaten. Sie prüfen beide Standorte, Rollen, getrennte Namen, unveränderte Altunterlagen, elf Versionen innerhalb einer Sekunde, Parallelzugriff, Fehler während der Buchung, Neustart, Schaltjahr, manuelle Eingänge, Erstattung und Rücklastschrift.

```sh
sh linux-python.sh -B -m unittest -v tests.test_parteien321
```

Ergänzend siehe [Mitglieder und Verträge](vertrag319.md) sowie [Finanzen und Monatsprüfung](finanz319.md).
