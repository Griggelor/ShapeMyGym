# ShapeMyGym 3.27 · Standorte einrichten

Die Anmeldung zeigt ShapeMyGym als Softwaremarke. Die Studioleitung kann für zwei Standorte eigene Anzeigenamen einrichten. Die Standardnamen lauten **Studio Nord** und **Studio Süd**.

## Einen neuen Testbestand anlegen

1. Im portablen Paket unter Windows `Start_Leer.cmd` oder unter Linux `sh Start_Linux.sh --empty` starten. Im Quellprojekt mit passender Python-Laufzeit `python -B studio.py --empty` aufrufen.
2. Beim ersten Start ein Kennwort für die Studioleitung wählen und wiederholen.
3. Beide Standortnamen prüfen. Für einen Test beispielsweise **Halle 1** und **Kursstudio** eintragen. Beide Namen sind in der Standortauswahl bei der Registrierung sichtbar. Dort nur öffentliche Bezeichnungen verwenden.
4. **Einrichten** wählen. Über die Standortauswahl oben das zweite Studio öffnen. In **Standorte** die beiden Namen und die getrennten Kennzahlen prüfen.

Gültige Namen enthalten 1 bis 40 Zeichen und beginnen mit einem Buchstaben oder einer Ziffer. Beide müssen sich auch ohne Berücksichtigung von Großschreibung und mehrfachen Leerzeichen unterscheiden. Bei einem Eingabefehler bleiben Leitungskonto und beide Standortprofile unverändert.

Der leere Testbestand enthält Tarifvorlagen für zwei Studios und bei der Einrichtung keine Mitglieder. Zusätzliche Studios lassen sich in dieser Version noch nicht anlegen. Für Testläufe ausschließlich erfundene Daten verwenden.

## Anzeigenamen und Betreiber ändern

Unter **Übersicht → Standort einrichten** das Profil des gewählten Studios öffnen. Den Anzeigenamen ändern, die Vorschau prüfen und **Standort speichern** wählen. **Werte, Speicher und Verlauf** zeigt die gespeicherte Version. Ein früherer Name lässt sich dort als Entwurf laden und erneut speichern.

Im Bereich **Betreiber & Marke** können pro Standort Name, Betreiber, Farbe und Logo angepasst werden. Die Softwaremarke bei der Anmeldung bleibt ShapeMyGym. Die für Mitglieder vorgesehene Darstellung des Studios wird nach dem Speichern beim nächsten Abruf aktualisiert.

## Datenzuordnung und API

| Bereich | Verhalten |
| --- | --- |
| Technische Schlüssel | `Nord` und `Sued` bleiben bei einer Umbenennung unverändert. Sie ordnen Mitglieder, Kurse, Tarife und Belege zu. |
| `info` | `siteLabels` enthält die beiden öffentlichen Anzeigenamen. `siteLabelMax` ist die zulässige Länge. Betreiberangaben, Bilder und Profilverläufe fehlen in dieser Antwort. |
| `setup` | Das optionale Feld `siteLabels` ordnet beiden Schlüsseln einen Namen zu. Ohne dieses Feld gelten die Vorgaben. Die Anwendung speichert das Konto und beide Namen zusammen in einer Transaktion. |
| `state` | `sites` enthält die berechtigten Schlüssel und `siteLabels` die passenden Namen. |
| `leitung.board` | `sites[].label` ist der jeweilige Anzeigename. Aktionen verwenden weiterhin `sites[].site`. |

Eine eigene Bezeichnung bei der Einrichtung ergibt die erste gespeicherte Version des jeweiligen Standorts. Unveränderte Vorgaben bleiben auf Version 0. Die vorhandenen Abfragen für die Mitglieder-App behalten beim Standardauftritt ihr bisheriges Datenformat.

## Bestehende Daten

Erkennt die Verwaltung unbekannte Standortkennungen in ihren Tabellen oder den geprüften Profilschlüsseln, bricht der Start vor der Einrichtung des Schemas ab. Die Meldung empfiehlt, den bisherigen Bestand mit der passenden Version zu sichern und eine geprüfte Kopie zu verwenden. Die Anwendung benennt bestehende Standorte beim Start nicht automatisch um.

Für die gezielte Prüfung im Quellprojekt `python -B -m unittest tests.test_standorte323` ausführen. Die Tests legen eigene temporäre Bestände an.
