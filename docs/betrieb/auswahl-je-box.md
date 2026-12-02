# Tobi Box: Auswahl je Box (für Eltern und Administrator)

Was auf die beiden Boxen kommt, wie du das steuerst und was die Hinweise unter den Box-Karten bedeuten. Die Anleitung gilt für Administratoren und für alle, die ein Häkchen setzen dürfen. Die kurze Fassung für den Alltag steht in `ha-seite-alltag.md` (Abschnitt „Auf den Boxen“).

Stand: Design Rev. 3 (`docs/designs/auswahl-je-box.md`, angenommen am 01.12.), Entscheidungen bis Runde 5 (`docs/egm/auswahl-je-box/resolve.md`). Gebaut bis AW4 (Seite in Home Assistant). Die Abnahme mit Tobias (AW5) steht noch aus. Beschriftungen unten stehen so auf der Seite.

## 1. Was auf die Boxen kommt

Die Bibliothek ist größer als die SD-Karte einer Box. Deshalb holt jede Box nur eine **Auswahl**. Beide Boxen bekommen dieselbe Auswahl.

Ein Eintrag kommt aus einem dieser Gründe:

| Grund | Was dazugehört | Plakette auf der Seite |
|---|---|---|
| Überraschungs-Serie | Die Überraschungs-Serie ist immer dabei. | „Auf Box: immer“ |
| Tobie | Ein Tobie, dem eine Serie oder eine Folge zugeordnet ist. Bei einer einzelnen Folge kommt nur diese Folge (plus die Angaben zur Serie). | „Auf Box: Tobie“ |
| Häkchen | Eine Serie mit dem Häkchen „Auf die Boxen“. | „Auf Box: Häkchen“ |
| Altersgrenze | Einträge bis zu der Altersgrenze, die der Administrator einstellt. Einträge ohne Altersangabe passen dabei nicht. | „Auf Box: Alter“ |
| Neu | Einträge, die in den letzten 30 Tagen eingegangen sind. | „Auf Box: neu“ |

**Zu „Neu“:** Gezählt wird erst ab dem Tag der Freigabe der Auswahl. Was vorher in der Bibliothek war, gilt nicht als neu. Kommt eine neue Folge zu einer alten Serie, gilt die ganze Serie als neu. Der Filter „Neu (letzte 14 Tage)“ in der Bibliothek ist etwas anderes. Er bleibt bei 14 Tagen.

## 2. Wenn der Platz nicht reicht

Die Reihenfolge ist fest:

1.  Tobie
2.  Häkchen
3.  Altersgrenze
4.  Neu

Die Überraschungs-Serie kommt davor. Ein höherer Grund verdrängt einen niedrigeren. Braucht ein Eintrag Platz, der bei einem niedrigeren Grund liegt, löscht die Box den niedrigeren.

Innerhalb eines Grundes gilt:

- **Tobie:** die jüngste Zuordnung zuerst.
- **Häkchen** und **Altersgrenze:** die älteren Einträge zuerst.
- **Neu:** die neuesten zuerst.

Passt ein großer Tobie nicht, wird er übersprungen, und kleinere Tobies danach kommen trotzdem. Bei Häkchen, Altersgrenze und Neu gilt es streng: Passt ein Eintrag nicht, fällt er und alles danach weg. Kleinere Einträge rutschen dann nicht nach vorn.

Hat ein Eintrag mehrere Gründe, steht er nur einmal, an der Stelle des stärksten Grundes.

## 3. Wo du das einstellst

### Häkchen „Auf die Boxen“ (Seite einer Serie)

1.  Öffne die Serie.
2.  Öffne das Menü der Serie und tippe auf „Auf die Boxen“. Vor dem Punkt steht ein Häkchen, wenn die Serie auf den Boxen ist.
3.  Tippe noch einmal darauf, um das Häkchen wegzunehmen.

Das Häkchen dürfen alle setzen, die die Alltags-Rechte haben. Bei der Überraschungs-Serie braucht es kein Häkchen, sie ist ohnehin immer dabei.

### Filter in der Bibliothek

Öffne in der Bibliothek „Sortieren und Filter“. Dort gibt es zwei Filter:

- **„Auf den Boxen“:** Zeigt alle Einträge der Auswahl. Jeder hat eine Plakette mit dem Grund, zum Beispiel „Auf Box: Tobie“. Bei einer einzelnen Folge steht „· nur Folge“ dabei.
- **„Weggelassen“:** Zeigt die Einträge, die auf mindestens einer Box nicht drauf sind, weil der Platz nicht reicht.

### Altersgrenze und Übersicht unter „Geräte“

- Das Feld **„Altersgrenze“** steht entweder auf „Aus“ oder auf eine Zahl von 0 bis 18 Jahren. Nur der Administrator sieht es und kann es ändern.
- Vor dem Speichern prüft Home Assistant, was wegfällt. Fällt ab 10 % der Einträge der Auswahl weg, fragt die Seite nach: „Das nimmt N Einträge (X GB) von den Boxen.“ Mit „Trotzdem speichern“ wird die neue Grenze gespeichert, mit „Abbrechen“ nicht.
- Darunter steht die Zeile „Auswahl: N Einträge, X GB“. Je Box steht „passt“ oder „es fehlen X GB, N Einträge weggelassen“.

## 4. Die Hinweise unter einer Box-Karte

Unter der Karte einer Box in „Geräte“ können Hinweise stehen. Die Hinweise zur Auswahl sagen dir, was los ist und was zu tun ist.

| Hinweis | Was er heißt | Was du tust |
|---|---|---|
| „Auf Box 1 ist nicht genug Platz: N Einträge fehlen.“ mit dem Link „Weggelassene ansehen“ | Die Box hat nicht Platz für alles. Die Liste zeigt, was fehlt. | Tippe auf den Link, dann siehst du den Filter „Weggelassen“. Weniger Häkchen machen Platz. Die Altersgrenze ändert nur der Administrator. |
| „Box 1 wartet auf Bestätigung“ mit dem Knopf „Bestätigen“ und der Zeile „Box 1 will X GB (N Einträge) löschen.“ | Die Box würde viel auf einmal löschen, mehr als 25 % der Musik auf der Box. Sie löscht deshalb erst nach einer Bestätigung. Was sie ohne Löschen passt, holt sie trotzdem. | Nur der Administrator tippt auf „Bestätigen“. Alle anderen lesen: „Das kann nur ein Administrator bestätigen.“ Nach dem Tippen steht dort „Bestätigt, die Box löscht gleich“. |
| Zusatz „Uhr der Box unsicher“ | Die Uhr der Box ist nicht sicher. Die Box löscht dann keine Teil-Dateien nach ihrem Alter. | Die Box ins WLAN bringen und einschalten lassen, dann stellt sie ihre Uhr selbst. Bis dahin gilt die 24-Stunden-Grenze nicht; „Bestätigen“ geht trotzdem. Bleibt der Hinweis, sag es dem Administrator. |
| „Auswahl wartet auf passende Konfiguration.“ | Die Box hat die neue Auswahl nicht übernommen, weil Liste und Auswahl nicht zusammenpassen. Sie bleibt beim alten Stand. | Meist nichts: Das kommt kurz nach „Liste neu ausrollen“ vor, und Home Assistant schickt gleich eine passende Auswahl. Bleibt der Hinweis länger als ein paar Minuten, sag es dem Administrator. |
| „Box 1 hat die Auswahl abgelehnt: Ihr Stand wirkt neuer. Uhr von Home Assistant prüfen.“ | Die Box hat eine ältere Auswahl bekommen als die, die sie schon hat. Meist geht die Uhr von Home Assistant falsch. | Der Administrator prüft die Uhr von Home Assistant. Bleibt der Hinweis, sag es dem Administrator. |

### Auswahl gekürzt (unter „Geräte“, im Abschnitt „Auf den Boxen“)

Die Seite zeigt „Auswahl gekürzt“, wenn die Auswahl zu lang für die Nachricht an die Boxen ist. Dann fehlen die letzten Einträge. Sag es dem Administrator; weniger Häkchen oder eine niedrigere Altersgrenze helfen.

### Auswahl gesperrt (unter „Geräte“, nicht unter einer Box-Karte)

Die Seite zeigt „Auswahl gesperrt“ bei der Altersgrenze. Das passiert, wenn Home Assistant seine Datei mit der Auswahl verloren hat. Dann rechnet Home Assistant nichts mehr und schickt nichts an die Boxen. Die Boxen behalten ihren Stand.

- **Für den Administrator:** Wähle bei der Altersgrenze den Wert, den du willst (auch „Aus“). Die Seite fragt: „Altersgrenze: 6 Jahre. Damit hebst du die Sperre auf.“ Mit „Sperre aufheben“ rechnet Home Assistant neu. Als „neu“ gilt dann, was in den letzten 30 Tagen dazukam.
- **Für alle anderen:** „Bitte dem Administrator Bescheid sagen.“

## 5. Abwählen und Löschen

- **Abwählen** (Häkchen weg, Tobie entfernt, Altersgrenze gesenkt): Beim nächsten Sync löscht die Box den Eintrag. Die Serie, die gerade läuft, wird nie gelöscht.
- **Große Löschungen brauchen eine Bestätigung.** Löscht ein Lauf mehr als 25 % der Musik auf der Box, wartet die Box (siehe Abschnitt 4). Dasselbe gilt, wenn in 24 Stunden insgesamt mehr als 25 % zusammenkommen; das gilt nur bei stimmiger Uhr der Box. Liegen weniger als 1 GB Musik auf der Box, gibt es keine solche Grenze.
- **Viele Dateien:** Löscht ein Sync mehr als 20 % der Dateien in den betroffenen Ordnern, wartet die Box ebenfalls. Die Zeile heißt dann „Box 1 will viele Dateien löschen“. Auch hier bestätigt nur der Administrator.

## 6. Lesezeichen und „Gehört“

Wenn ein Tobie abgewählt ist, bleibt sein Lesezeichen nicht unbegrenzt erhalten. Lesezeichen laufen nach `lesezeichen_tage` (Vorgabe 14 Tage) auch für Abgewähltes aus. Wer ein Tobie zwei Wochen abwählt, verliert sein Lesezeichen.

„Gehört“ hängt an Serie und Folge, nicht an den Dateien auf der Box. Es bleibt erhalten, auch wenn ein Eintrag abgewählt ist.

## 7. Wer darf was

| Was | Wer |
|---|---|
| Häkchen „Auf die Boxen“ setzen | Alle mit Alltags-Rechten |
| Altersgrenze ändern | Nur der Administrator, mit Vorschau |
| „Bestätigen“ bei einer Box, die wartet | Nur der Administrator |
| „Sperre aufheben“ | Nur der Administrator, über die Altersgrenze |

Die genauen Regeln stehen im Design: `docs/designs/auswahl-je-box.md`. Den Ablauf der Entscheidungen zeigt `docs/egm/auswahl-je-box/resolve.md`.
