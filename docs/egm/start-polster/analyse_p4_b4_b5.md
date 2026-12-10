# Analyse P4-B4 und P4-B5 (S3 Schritt 6, 10.12.)

Stand: 10.12. Nur Analyse, kein Code und keine Verträge geändert. Grundlage: Journal der Box (Ausschnitt 15:50 bis 15:57:52), Quellcode in `box/src/tobibox/`, Tests in `box/tests/`, Designs `start-polster.md`, `luecke-ohne-netz.md`, `spielen-waehrend-sync.md`, `schneller-start.md`, Vertrag `docs/protocol/core-interface.md`.

Kurzfassung:

- **A (B4):** Der Code tut, was der Vertrag sagt (Entscheidung F, 05.11.). Die Regel ist aber älter als alle Lücken-Designs und passt nicht mehr zu ihnen. Kleiner, klarer Fehler im Entwurf, nicht im Code.
- **B und C (B5a, B5b):** Aus dem Journal allein nicht endgültig zu klären. Belegt ist: Der Kern startet, sobald das zweite Stück in der Bibliothek steht (Nachbau im Test). Die Ursache liegt also **vor dem Kern** (Bibliothek, Sync oder Zustand auf der Platte). Zwei Kandidaten und die Messung, die entscheidet, stehen in 2.
- **D (B5c):** Ein echter Entwurfsfehler, unabhängig von B und C. Nach dem Ende der Ziel-Phase kommt in die stille Lücke keine Nachricht mehr, wenn Dateien erst im Hauptteil eintreffen.
- **E:** B4 ist nur Testaufbau. Der Weg zu B5 (halbe Kopie aus einem abgebrochenen Hintergrund-Sync, dann Auflegen) ist alltäglich.

---

## 0. Ablauf im Journal (nur Uhrzeiten und Ereignisse)

| Zeit | Ereignis |
|---|---|
| 15:54:11 | Auflegen: `session spielt` Track 1 / 155,9 s; `player_fehler datei_fehlt`; `pausiert`; Ansage Fehler |
| 15:54:11,89 | `store zeiger_gespeichert` Track 0 / 0,0 s, Grund `pause` (Lesezeichen verloren) |
| 15:54:51 | `auswahl_neu`: Sync bricht ab und beginnt neu; Bibliothek neu geladen (73 Serien), Elmer fehlt |
| 15:56:03 bis 06 | Dienst neu gestartet; `folge_fehlt` für Elmer; 15:56:07,7 `start_lader`-Sync |
| 15:56:27,9 | Auflegen: `medien_warten beginn serie_fehlt`; `ziel_fehlt` angefordert |
| 15:56:28,3 / 28,4 | Hintergrund-Sync bricht ab (Grund `ziel`); Ziel-Sync beginnt, `lesezeichen_track 0` |
| 15:56:30,0 | Voll-Laden (74 Serien) |
| 15:56:31,7 | erstes `teil_geladen`; `polster_wartet` 8 von 45 s (Track 0, Position 0) |
| 15:56:33,9 / 36,0 / 42,0 / 48,0 / 54,0 / 57,2 | weitere `teil_geladen`; **keine weitere** `polster_wartet`-Zeile |
| 15:57:01,58 | `sync ziel ende` (neu 7); `medien_warten ende`; `spielt` Track 0 / 0 s |
| 15:57:09,9 | `folge_zu_ende` (nach Track 0, etwa 8 s); `medien_warten am_ende` Track 1 (ohne Holen); `idle sync ignoriert zu_frueh`; `luecke_still beginn`; Zeiger Track 1 / 0 s |
| 15:57:52 | abgehoben; `offen_vorgemerkt_weg` |

Auffällig: Die `teil_geladen`-Zeiten ab 15:56:36 liegen im Abstand von genau 6 s. Das passt zu einem Stück (4 bis 5 MB) je 6 s bei etwa 0,75 MB/s. Aus der Abnahme Schritt 6 (sauberer Lauf) kommt dieselbe Rate (49 MB in etwa 1 min). Die Bibliothek wurde also immer dann neu gelesen, wenn ein neues Stück eintraf.

---

## 1. Befund P4-B4 (Frage A und Teil von F)

### 1.1 Warum 0 / 0?

`session.py:1609-1631` (`_player_fehler`): Bei `datei_fehlt` oder `datei_unlesbar` und einer Serie mit Folgen setzt der Kern den Zeiger zurück und speichert ihn:

- Folgen-Tobie (`z.ziel == "folge"`, `session.py:1624-1625`): dieselbe Folge, **Track 0, Position 0**.
- Serien-Tobie (`session.py:1626-1628`): nächste Folge (oder die fehlende, wenn sie geholt wird), Track 0, Position 0.
- danach `_speichern(z, "pause", jetzt)` (`session.py:1629`).

Das passt zum Journal: `zeiger_gespeichert` Track 0 / 0,0, Grund `pause`, Zähler 8.

### 1.2 Welche Regel gilt?

- Vertrag `docs/protocol/core-interface.md:1394-1397`: „Bei `datei_fehlt` oder `datei_unlesbar` geht der Zeiger auf die nächste Folge (Track 0, Position 0; bei einem Folgen-Zeiger bleibt es dieselbe Folge, Track 0, Position 0), sonst bleibt er (Entscheidung F, 05.11.)“.
- Die Tests zementieren es: `box/tests/unit/test_session.py:1820` (`..._ziel_folge_dieselbe_folge_track_0_position_0`), `:1832` (Serie), `box/tests/unit/test_session_medien.py:818` (geholt: Zeiger auf die fehlende Folge).

Der Code folgt dem Vertrag. Der Vertrag stammt vom 05.11. Der Zweck damals: Eine kaputte oder fehlende Datei darf die Box nicht festhalten (nächstes Mal wieder dieselbe Stelle, wieder Fehler). Das ist für `datei_unlesbar` richtig.

Seitdem sind Regeln dazugekommen, die dem widersprechen:

- `luecke-ohne-netz.md` Zeile 17: „Das Lesezeichen bleibt“, wenn etwas fehlt.
- `start-polster.md` / `schneller-start.md`: Der Zeiger steht „immer im Original“ und wird nur durch Spielen verändert.
- `luecke-ohne-netz.md` 4.4: Liegt der Zeiger auf einem fehlenden Teil, wartet die Box dort, statt weiterzurücken.

### 1.3 Ist es ein Fehler im Code?

Nein, aber ein Fehler der Regel für `datei_fehlt`. Die Datei, die „fehlt“, kann ein Sync gerade löschen und neu holen, oder sie kommt wieder. Dann ist das Lesezeichen der wertvollste Besitz des Kindes (hier: 2 Minuten 36 Sekunden in Track 2), und der Fehler überschreibt es durch einen reinen Technik-Zustand.

Der Auslöser im Test war ein Testfehler (Ordner bei laufendem Dienst weggeschoben): Die Bibliothek im Kern zeigte Elmer noch, MPD kannte die Datei nicht mehr, `player.py:199` meldet `datei_fehlt`. Die Bibliothek wurde erst 40 s später neu geladen (`auswahl_neu`).

### 1.4 Alltag?

Selten, aber möglich:

- Ein Sync mit `--delete` entfernt eine Folge (Änderung am NAS), die Bibliothek ist noch nicht neu gelesen (Lücke zwischen Löschen und Neuladen).
- MPD-Datenbank veraltet oder SD-Karte meldet Lesefehler.
- Datei ist da, MPD kennt sie noch nicht (Update läuft).

`datei_unlesbar` (kaputte Datei) ist ein anderer Fall: Dort ist Weiterrücken sinnvoll.

### 1.5 Vorschlag

- **Kleinste Änderung:** In `_player_fehler` bei `art == "datei_fehlt"` den Zeiger **nicht** verändern und **nicht** speichern (`session.py:1623-1631` nur für `datei_unlesbar`). Der Rest bleibt: Ton `fehler`, Pause, `pausiert`. Beim nächsten Auflegen spielt die Box wieder am Lesezeichen; fehlt die Datei dann noch, greift der normale Weg (Bibliothek zeigt sie nicht, Warten am Anfang oder Ende, `luecke-ohne-netz.md` 4.4).
- Rückfall, wenn `datei_fehlt` jedes Mal wiederkehrt: Das ist ein Fehler der Bibliothek, nicht des Zeigers. Eine Bibliothek-Neulesung nach `datei_fehlt` (App stößt `_lade_voll` an) wäre die saubere Ergänzung (zweite, größere Stufe, nicht nötig für die Korrektur).
- **Schwere:** mittel. Das Lesezeichen geht verloren, die Box bleibt bedienbar. Wegen der Tobies der Kinder (Lesezeichen sind der Kern der Folgen-Tobies) nicht niedrig.
- **Vertrag berührt:** ja. `core-interface.md` 6.x Punkt 10 (Zeilen 1394-1397) und `box-software.md` (Entscheidung F, Zeiger bei `datei_fehlt`). Ändern nur mit Tobias. Zu ändern sind außerdem die drei Tests oben.
- **Roter Test zuerst:** `box/tests/unit/test_session.py` neu: Folgen-Tobie spielt Track 1 bei 155,9 s, `PlayerFehler("s3","cd","datei_fehlt","x")`. Erwartet: Ausgabe enthält **kein** `ZeigerSpeichern`, `h.z.zeiger[...]` bleibt Track 1 / 155,9 (heute: `zeiger_speichern(..., 0.0, "pause", track=0, art="folge")`). Dasselbe für Serien-Tobie (Zeiger bleibt auf der Folge). `datei_unlesbar` bleibt wie heute.

---

## 2. Befund P4-B5a und P4-B5b: Start erst bei `ziel ende`, nur Track 0 (Fragen B und C)

### 2.1 Was ausgeschlossen ist

1. **rsync-Temp-Dateien und halbe Stücke, die die Bibliothek verwirren:** Nein. `sync.py:16-22` und `:893`: `--partial-dir` und `--temp-dir` liegen **außerhalb** des Medienordners; ein Stück steht erst fertig im Ordner (`sync.py:1666`, „Eine Datei am Zielort ist immer ganz“). `--delay-updates` wird nicht benutzt (`sync.py:1626`).
2. **Das Polster rechnet falsch:** Nein. `pointer.py:217-236` (`polster_s`) zählt Rest des Start-Tracks plus folgende Tracks bis zum ersten fehlenden. `polster_wartet` 8 s ist genau Track 0 (8 s) allein.
3. **Der Kern ignoriert neue Stücke:** Nein. Nachbau (nur im Scratchpad, nichts im Repo): Harnisch wie in `test_session_polster.py`, Folgen-Tobie auf eine Box-Kopie der Art `tracks` mit 14 Stücken, Serie fehlt beim Auflegen, `ZielHolen(laeuft)`. Bibliothek mit Stück 1 allein: kein Start, `polster_wartet`. Bibliothek mit Stück 1 und 2: sofort `Abspielen` (Track 0, gekürzt auf zwei Stücke). Die Kern-Logik (`session.py:997-1023`, `1935-1982`) ist in Ordnung.
4. **Die Bibliothek liest eine saubere halbe Kopie falsch:** Nein. Nachbau mit den Testhelfern aus `test_kopie_tracks.py` (Original weg, 1, 2, 3 von 6 Stücken da): `fehlende_tracks` und Polster wachsen wie erwartet (120, 420, 720 s).

Damit ist der Fehler **nicht** in der Kern-Logik, und eine saubere Kopie wird richtig gelesen. Es muss ein Zustand vorgelegen haben, den die Nachbauten nicht abdecken.

### 2.2 Was das Journal zeigt, und was es nicht zeigt

- Das Polster blieb von 15:56:31,7 bis zum Ende bei 8 s (keine neue `polster_wartet`-Zeile, denn sie erscheint nur bei geändertem Wert, `session.py:1984-1998`). Es gab aber 6 weitere Bibliotheks-Neulesungen.
- Beim Start um 15:57:01,6 hatte die Wiedergabe nur Track 0 (MPD meldete nach 8,3 s `folge_zu_ende`). Die Warteschlange ist immer vor dem ersten fehlenden Track abgeschnitten (`_abspielen_ort`, `session.py:549-562`). Also zeigte die Bibliothek im Kern auch bei `ziel ende` das zweite Stück (oder den zweiten Track) als fehlend.
- Nach 15:57:01 gab es keine weitere Neulesung. `ziel ende` kommt erst nach dem letzten Teilladen (`zielvermittlung.py:405-422`, `app.py:1003-1020`). Die Bibliothek im Kern hatte also den Stand der letzten Neulesung von 15:56:57,2.
- Die `ls`-Liste am Ende zeigt alle 14 Stücke (dazu `stuecke.json`) mit Datum 15:32 (rsync erhält die Zeit der Quelle). Das Verzeichnis selbst hat 15:57 (spätestens eine Datei wurde ab 15:57:00 eingesetzt). Aus der Liste lässt sich **nicht** erkennen, wann welches Stück eintraf und was **vor** dem Test schon dalag.
- Es gibt **kein** Journal-Ereignis, das den Stand der Bibliothek für die Elmer-Folge zeigt (Anzahl gültiger Stücke, Fassung Original oder Kopie, erstes fehlendes Stück). Das ist die eigentliche Lücke: Wir sehen nur „Polster 8“.

### 2.3 Kandidaten

**K-1: Halbes Original schlägt halbe Kopie.** `library.py:396-430`: Die Kopie gilt nur, wenn sie vollständig ist **oder** das Original lokal nicht da ist; „lokal“ heißt: mindestens ein Track da (`original_lokal`, Zeile 408). Test dazu: `box/tests/unit/test_kopie_tracks.py` `test_bibliothek_original_halb_und_kopie_halb_gilt_das_original`. Wenn ein Hintergrund-Sync (Haupt-Teil, 15:54:51 und 15:56:07) vom **Original** der Folge schon den ersten Track (0,33 MB, 8 s) geholt hat, liegt ein halbes Original vor. Dann zeigt die Bibliothek das **Original** (Track 0 da, Track 1 fehlt), und das Polster bleibt bei 8 s, egal wie viele Stücke der Ziel-Phase eintreffen. Sie erscheinen erst, wenn die Kopie **vollständig** ist. Das passt zu „Polster bleibt bei 8 s“ und zu „Warteschlange nur Track 0, danach Track 1 fehlt“. Gegen K-1 spricht: Die Kopie wäre kurz vor 15:57:01 vollständig geworden und die Bibliothek hätte dann auf die Kopie gewechselt. Ob das vor dem Start sichtbar wurde, ist offen. Außerdem sollte der Hauptteil das Original einer aktiven Kopie gar nicht holen (`auswahl.py:791-811`, `kopie_regeln`); K-1 braucht also einen Lauf, in dem die Kopie nicht „aktiv“ war (P29: `stuecke.json` noch nicht in der Quellenliste).

**K-2: Das zweite Stück war bis zum Ende nicht gültig.** `library.py:402`: Ein Stück zählt nur mit genau der Größe aus `stuecke.json` (`kopie.py:250-252`). Ein altes oder halbes Stück gleichen Namens aus dem Hintergrund-Sync (anderer Stand der Kopie, Größe weicht ab) bleibt „fehlt“, bis rsync es ersetzt hat. Ob die Ziel-Phase es zuerst ersetzt hat, hängt vom Plan ab (Gruppe Stück k und k+1, `sync.py:1600`). Gegen K-2 spricht der 6-s-Takt der Neulesungen: Er zeigt, dass Stücke nacheinander eintrafen.

Beide Kandidaten brauchen dasselbe: Beim Start der Ziel-Phase lag schon etwas aus dem Hintergrund-Sync auf der Platte. Das deckt sich mit der Aussage des Testers („halbe Kopie lag schon da“). Es erklärt auch, warum der saubere Lauf in Schritt 6 nach 9 s startete.

### 2.4 Was entscheidet (eine Messung, ohne Code)

Am Gerät, vor dem Wiederholen und gleich danach (`ls -l --time-style=full-iso` je Ordner, nichts löschen):

1. Zustand vor dem Auflegen: `medien/Elmer/` (liegt das Original, auch halb?), `medien/Elmer/.box/<folge>/` (welche Stücke, welche Größen, ist `stuecke.json` da), `var/teilfolgen.json`.
2. Journal der Ziel-Phase: je rsync-Aufruf die `-i`-Zeilen (welche Dateien kamen `>f`).
3. Ergebnis: Stand der Bibliothek zum Zeitpunkt der `polster_wartet`-Zeile.

Für die Zukunft braucht es eine kleine Diagnose-Verbesserung (nur Protokoll, kein Vertrag): `polster_wartet` und `teil_geladen` sollen für die Zielfolge `kopie_art`, Zahl gültiger Stücke, Zahl fehlender Stücke und das erste fehlende Stück nennen. Ohne das ist B/C im Betrieb nicht zu klären.

### 2.5 Vorschlag je nach Ergebnis

- **K-1 (Original halb gewinnt):** In `library.py:408` das Original nur dann als „lokal“ gelten lassen, wenn es **vollständig** ist (Soll-Liste bekannt und nichts fehlt); ein halbes Original einer Folge mit Kopie zählt nicht. Alternativ: halbes Original und Kopie mit mehr Spielzeit gewinnt die Kopie. Schwere: hoch (stille Verzögerung bis zu mehreren Minuten, genau der Alltagsfall „Hintergrund-Sync lief“). Berührt `schneller-start.md` 6.3 / `start-polster.md` (GB-10), also Designänderung mit Tobias.
- **K-2 (Stück ungültig bis spät):** Nach dem Abbruch eines Syncs ein Stück mit falscher Größe nicht als „fehlt“ in Ruhe lassen, sondern in der Ziel-Phase zuerst ersetzen (Reihenfolge: Start-Stück zuerst). Schwere: mittel. Vertrag: nein (nur `sync.py`).
- **Roter Test zuerst (K-1):** `box/tests/unit/test_library_kopien.py` neu: Serie mit Ordner-Folge, Kopie 14 Stücke Art `tracks`, vom Original nur Track 0 lokal (8 s), von der Kopie Stück 1 und 2 da. Erwartet: Bibliothek zeigt die Kopie, `polster_s(serie, folge, 0, 0.0) >= 45`. Heute: Original gilt, `fehlende_tracks` enthält Track 1, Polster 8 s.
- **Roter Test (K-2):** `box/tests/unit/test_sync_kopien.py`: lokal `001.mp3` richtige Größe, `002.mp3` mit falscher Größe, `stuecke.json` neu. Erwartet: Plan der Ziel-Phase holt 002 vor allen anderen, `bei_datei_da` meldet 002 (`_ziel_gemeldet` zählt falsche Größe nicht, CB-5 deckt es schon ab; Prüfung auf Reihenfolge).

---

## 3. Befund P4-B5c: stilles Warten endet nie (Frage D)

### 3.1 Der Ablauf

- 15:57:09,9: `folge_zu_ende` mit `teil=True` (`session.py:1557-1580`). Die Sitzung entscheidet an Hand von `z.serien`, dass Track 1 (das zweite Stück oder der zweite Track) fehlt, und geht ins Warten am Ende. Ein Holen läuft nicht mehr (die Ziel-Phase ist seit 15:57:01 vorbei, `ZielHolen(ende)` hat `holen` gelöscht, `session.py:2029`): `ohne_holen true`.
- Die Sitzung fordert sofort `SyncBedarf("ziel_fehlt")` an. `idle.py:327-328`: Der letzte Versuch für dieses Ziel war 15:56:27,9, die Sperre `ZIEL_FEHLT_SPERRE_S` (`idle.py:101`) beträgt 60 s: abgelehnt mit `zu_frueh` (42 s).
- `ZielHolen(ende, zu_frueh)` ist ein „später“-Grund (`luecke-ohne-netz.md` 4.3): stilles Warten. `app` merkt das Ziel als offen (`zielvermittlung.py:137-154`, Ereignis `offen_vorgemerkt`).

### 3.2 Was `offen_vorgemerkt` und `offen_vorgemerkt_weg` bedeuten

- `offen_vorgemerkt`: `idle` hat die Anfrage selbst abgelehnt (`offline`, `regel`, `zu_frueh`). Damit sie nicht verloren geht, wird das Ziel zum **offenen Ziel**: Der nächste **erlaubte** Lauf beginnt mit der Ziel-Phase für dieses Ziel (`zielvermittlung.py:137-154`).
- `offen_vorgemerkt_weg`: Der Tobie wurde abgehoben oder ein anderer aufgelegt; ein nur vorgemerktes offenes Ziel gilt nicht mehr (`zielvermittlung.py:156-163`). Hier um 15:57:52 beim Abheben.

### 3.3 Was weckt die Box laut Design aus der stillen Lücke?

`luecke-ohne-netz.md` 4.2 und 5:

1. `BibliothekGeladen` mit „Teil da“ (setzt `selbststart_erlaubt` voraus, `session.py:1950-1956`).
2. Hauptknopf kurz: Ansage und neue Anfrage (`session.py:1690-1702`). Es gibt dabei **keine** lokale Prüfung der Bibliothek.
3. `ZielHolen(laeuft)` für dasselbe Ziel (Sync holt wieder).
4. Takt-Wiederholung mit Netz alle 5 min (`app.py:1097-1103`, `LUECKE_WIEDERHOLUNG_S`), erst wenn der laufende Lauf zu Ende ist (Sync-Takt, `sync.takt`).
5. „Teilladen ohne Drosselung, solange `luecke_still`“ (Abschnitt 5): Gemeint ist die Drosselung der Ziel-Phase-Neulesungen. Teilladen **beginnt** aber nur mit `bei_datei_da` aus der Ziel-Phase (`app.py:946-953`). Für den Hauptteil gibt es keine Teilladen.

### 3.4 Die Lücke

Zum Zeitpunkt 15:57:09,9 war die Ziel-Phase **schon vorbei**. Alles, was danach eintrifft, kommt im Hauptteil des laufenden Syncs (Bestand, mehrere Stunden Hochrechnung laut Abnahme P4 Schritt 11). Der Hauptteil meldet keine Dateien an die Bibliothek; sie wird erst bei `SyncFertig` (oder `SyncAbgebrochen` mit Holen) neu gelesen (`app.py:692-699`). Bis dahin:

- keine Neulesung, kein `BibliothekGeladen`, also kein Selbststart (1);
- der Takt (4) startet keinen neuen Lauf, solange der alte läuft;
- der Hauptknopf (2) fragt nur wieder an und trifft auf die 60-s-Sperre oder den laufenden Lauf.

Selbst wenn alle Stücke inzwischen auf der Platte liegen (laut `ls` am Ende der Fall), bleibt die Box in der stillen Lücke, bis der ganze Hauptteil fertig ist. Das ist **unabhängig von B und C** ein Fehler: Die Lücke kann durch jede Datei geschlossen werden, die der Hauptteil nebenbei holt, und niemand merkt es.

### 3.5 Alltag?

Ja. Szenario: Kind legt auf, während ein Hintergrund-Sync läuft oder eine halbe Kopie dalag (Hotspot-Fahrt, Neustart). Der Ziel-Sync holt das Start-Stück und das Polster, die Box spielt los, das Ende der geholten Teile kommt (hier: kurzer erster Track), der Rest kommt erst später im Hauptteil. Wenn die zweite Stufe bis dahin nicht geholt wurde, wartet die Box still. Bei langen Stücken (Minuten) ist die Chance größer, dass der Hauptteil die Lücke schließt, bevor die Box sie erreicht; bei kurzem ersten Track (hier 8 s) nicht.

### 3.6 Vorschlag

- **Kleinste Änderung** (nur `app.py`, kein Vertrag): Solange die Sitzung im stillen Warten ist (`session.wartet_auf_ziel`) und ein Sync läuft, die Bibliothek der Zielserie in einem festen Abstand (etwa 10 s) neu lesen (`_teil_offen.add(ordner)` aus dem Takt, mit der Teilladen-Drosselung). Gefunden ein Teil, kommt `BibliothekGeladen` und der Kern spielt (Zweig 1, `session.py:1950-1956`). Ohne Netz oder ohne Sync: nichts nötig, das Warten bleibt, bis der Hauptknopf oder das Netz kommt.
- Alternative im Kern: Beim Eintritt ins stille Warten prüft der Kern **sofort** `serien_neu` gegen den Zeiger. Das ist nur eine Hilfe, wenn die Bibliothek schon neuer ist als `z.serien` (Haltefall `_fassung_halten`). Den Fall hier (Hauptteil liefert später) löst es nicht.
- Zusätzlich: Die 60-s-Sperre `ZIEL_FEHLT_SPERRE_S` sollte nicht zählen, wenn die erste Anfrage durch ein früheres `ziel_fehlt` derselben Auflegung kam und der Lauf inzwischen die Ziel-Phase beendet hat. Heute rechnet sie ab dem **Auflegen**, nicht ab dem Ende der Phase (`idle.py:327-328`); 42 s nach dem Auflegen liegt innerhalb der Sperre. Schwere dieses Nebenpunkts: niedrig.
- **Schwere B5c:** hoch (Box spielt nie weiter, nur das Warten durch den Tester wurde unterbrochen).
- **Vertrag berührt:** nein für die App-Lösung (nur `app.py`). `luecke-ohne-netz.md` Abschnitt 5 („Teilladen“) sollte nachgezogen werden (kein Vertrag, Design).
- **Roter Test zuerst:** `box/tests/unit/test_app_*.py` oder CUJ (`box/tests/cuj/test_cuj26_spielen_waehrend_sync.py` als Muster): Ziel-Phase meldet ihr `ende`, danach Hauptteil legt das fehlende Stück auf die Platte ohne `bei_datei_da`; die Sitzung steht im stillen Warten. Erwartet: innerhalb 20 s `BibliothekGeladen` und `abspielen` (heute: nichts, bis `SyncFertig`). Für den Kern allein (rot): `test_session_luecke.py` neu, Bibliothek mit Teil da, kommt aber erst **nach** `idle sync ignoriert zu_frueh`; bestätigt, dass der Kern dann doch startet (heute grün) — also belegt der Test die Lücke in `app`, nicht im Kern.

---

## 4. Was ist Testaufbau, was Alltag (Frage E)

| Teil | Testaufbau | Alltag |
|---|---|---|
| Ordner bei laufendem Dienst weggeschoben | ja (Auslöser von B4) | nein; ähnlich: Sync löscht eine Folge vor dem Neuladen |
| `player_fehler datei_fehlt` löscht das Lesezeichen | nein, die Regel gilt immer | ja, jedes Mal wenn `datei_fehlt` kommt |
| Neustart des Dienstes mitten im Sync | ja (Test) | ja (Strom weg, Akku leer, Update) |
| Halber Bestand einer Folge aus einem abgebrochenen Hintergrund-Sync | ja, hier durch den Test | **ja, häufig**: Hotspot-Fahrt, Auswahl neu, Neustart |
| Auflegen während die Folge halb da ist | ja | **ja, Kern des Alltags** |
| Kurzer erster Track (8 s) | Auswahl der Test-Folge | ja, Hörspiele mit kurzen Intros kommen vor |
| Stille Lücke ohne Weckruf (B5c) | Auslöser ist die Kombination oben | **ja**, sobald eine Lücke nach der Ziel-Phase entsteht |

Der Testfehler (Ordner verschoben) hat die Kette gestartet. B5 selbst ist keine Folge des Testfehlers: Jeder halbe Stand, der beim Auflegen auf der Platte liegt, führt in denselben Weg.

---

## 5. Zusammenfassung der Vorschläge (Frage F)

| Befund | Kleinste Änderung | Schwere | Vertrag berührt | Roter Test zuerst |
|---|---|---|---|---|
| P4-B4 | `_player_fehler`: bei `datei_fehlt` Zeiger nicht ändern und nicht speichern (`session.py:1623-1631`) | mittel | ja: `core-interface.md` 1394-1397, `box-software.md`, 3 Tests | `test_session.py`: nach `PlayerFehler(datei_fehlt)` bleibt `h.z.zeiger` Track 1 / 155,9; kein `ZeigerSpeichern` |
| P4-B5a/b | erst messen (2.4), dann K-1 (`library.py:408`: nur vollständiges Original zählt als lokal) oder K-2 (Reihenfolge in der Ziel-Phase); davor `polster_wartet` und `teil_geladen` um Stück-Stand ergänzen | hoch | K-1: `schneller-start.md` 6.3 (Design); K-2: nein | `test_library_kopien.py`: halbes Original, halbe Kopie mit zwei Stücken: Polster ≥ 45 |
| P4-B5c | `app.py`: im stillen Warten mit laufendem Sync die Zielserie alle etwa 10 s neu lesen | hoch | nein (Design 5 nachziehen) | CUJ: Ziel-Phase vorbei, Hauptteil legt Stück hin, erwartet Start innerhalb 20 s |

Reihenfolge: B5c zuerst (unabhängig und klar), dann Messung für B5a/b, dann B4 (braucht Entscheidung von Tobias, weil Vertrag).

---

## 5a. Entscheidungen (Tobias, 10.12.)

- **P4-B5c:** bauen wie vorgeschlagen (`app.py`, im stillen Warten mit laufendem Sync die Zielserie etwa alle 10 s neu lesen), testgetrieben, ohne Vertragsänderung; Design-Text (Lücke ohne Netz 5) nachziehen. **Gebaut: 940ddf0** (`LUECKE_NACHLESEN_S`, `App._luecke_nachlesen`; Design nachgezogen).
- **P4-B4:** **wie heute.** Bei `datei_fehlt` beginnt die Folge wieder von vorn (Entscheidung F, 05.11., bleibt). Kein Umbau.
- **P4-B5a/b:** erst messen. Journal ergänzen (`polster_wartet` und `teil_geladen` mit Stück-Stand: gültig, fehlend, erstes fehlendes Stück), dann ein Messlauf an Box 1 nach 2.4. **Journal gebaut: 940ddf0** (`pointer.stueck_stand`: `fassung`, `stuecke_gueltig`, `stuecke_fehlend`, `erstes_fehlend`, `original_lokal`, `kopie_da`; in `polster_wartet` und `bibliothek teil_geladen`, dort mit `ziel_serie`, `ziel_folge`). Messlauf steht aus.

## 6. Offene Punkte

- B und C sind nicht endgültig belegt (Abschnitt 2.3). Die Messung (2.4) braucht einen Lauf an Box 1.
- Nachbauten für den Beleg liegen nur im Scratchpad, nichts im Repo. Der Kern-Nachbau lief mit Python 3.11 und `pytest` aus einem Scratch-Ordner (`PYTHONPATH=src:tests`).
