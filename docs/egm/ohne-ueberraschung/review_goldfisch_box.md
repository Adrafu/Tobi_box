# Review Goldfisch: Ohne Überraschung, Box-Seite

Prüfung von `design_draft.md` Rev. 1, Schwerpunkt Box (Abschnitte 4, 5, 8; Wechselwirkung mit W1 Rev. 3).
Belege: `box/src/tobibox/session.py` (S.), `core.py`, `idle.py`, `led.py`, `status.py`, `nachfuehrung.py`, `zielvermittlung.py`, `fakten.md`,
`docs/designs/spielen-waehrend-sync.md` (W1), `docs/protocol/core-interface.md` (CI), `docs/protocol/mqtt-v1.md`.
Stufen: **blockierend** (so nicht baubar oder führt zu totem Zustand/Fehlerton), **wichtig**, **klein**.

Zählung: blockierend 2, wichtig 9, klein 5 (zusammen 16).

---

## OB1 · blockierend · Reste des Rückfalls auf die Überraschung in Stumm, Lernmodus, Herunterfahren und Neustart (Abschnitt 5.2, letzte Absätze)

Der Entwurf streicht „alle Zeilen mit Überraschung“, nennt aber diese Code-Stellen nicht. Sie setzen die Überraschung als stilles Ziel, wenn das Ziel fehlt:

- `_ziel_still_vorbereiten` (S. 798-814, Zeile 809-810 „fehlt → `_ueberraschung(z)`“). Aufrufer: `_stumm_beginnt` im Warten (S. 1506-1513), `_lernen` (S. 1481-1485), `_warten_beenden_still` für `HerunterfahrenAngefordert` und `DienstEndet` (S. 1497-1503, 1535, 1550).
- `_auflegen` unter „stumm“ und beim Neustart (S. 641-665): Felder `ziel/serie_id` werden nur gesetzt, wenn `serie is not None` (S. 648). Fehlt das Ziel, bleibt die Sitzung ohne Ziel. Danach ist der Hauptknopf tot: `_ziel_start` gibt `None` zurück (S. 546-551, 1205).
- Beim Neustart mit fehlendem Ziel fällt `_auflegen` (Neustart-Zweig ohne `serie`) auf S. 667-670 und spielt den Fehlerton („Da ist etwas schiefgegangen“) mit `ueberraschung_fehlt`.

Der Entwurf sagt nur „Ziel fehlt → `pausiert` mit Ziel, kein Warten“ (5.2 letzter Absatz) und „unter stumm sofort `still` (`fehlt`)“. „pausiert mit Ziel“ ist nicht herstellbar, weil das Ziel ja fehlt. Es fehlen die Zeilen:

| Zustand | Ereignis | Vorschlag |
|---|---|---|
| Warten | `StummBeginnt` | `still` (`fehlt`) mit gemerktem Ziel, kein Ton |
| Warten | `LernenGeaendert(aktiv)` | dasselbe |
| Warten | `HerunterfahrenAngefordert`, `DienstEndet` | dasselbe (nichts zu speichern) |
| `leer`/`pausiert` | `PLACED`, Ziel fehlt, unter „stumm“ oder Neustart/Strom-Start | `still` (`fehlt`), Ton nur `hinweis` unter „stumm“, sonst keiner; **kein** Fehlerton |

Vorschlag: eine einzige Regel. Jedes Ende des Wartens ohne Spielen (Stumm, Lernmodus, Herunterfahren, Dienstende, Neustart, Strom-Start) endet in `still` (`fehlt`) mit `still_ziel`. `_ziel_still_vorbereiten` und der Fehlerton-Zweig S. 667-670 entfallen ganz. Dazu eine Hauptknopf-Regel (siehe OB16): Hauptknopf in `still` (`fehlt`) stellt die Anfrage neu (`SyncBedarf("ziel_fehlt", ziel)`, dann Warten wie beim Auflegen). Sonst ist ein Tobie nach Neustart, „stumm“ oder Netzverlust bis zum Abheben tot, weil das offene Ziel nach Neustart weg ist (W1 6.3, K19).

## OB2 · blockierend · P5 „wartet auf Bibliothek“ ist kein definierter Zustand; gleiche Lücke bei der Konfiguration (Abschnitt 3 P5, Zeile 68)

- Der Entwurf legt weder Modus noch Feld, Frist oder Ausgänge fest. Gebraucht werden: (a) Ziel da → Start; (b) Serie oder Folgen-Ziel fehlt → `_warten_beginnen` mit `SyncBedarf`; (c) nur Lesezeichen fehlt → Warten mit K3; (d) Serie da, aber leer (`serie_leer`, S. 470-478) → heute Fehlerton, im Entwurf nicht behandelt (`fakten.md` 9, Punkt 9); (e) `BibliothekGeladen` kommt nie (Medienordner nicht lesbar). Dann bliebe die Box für immer stumm, ohne Ton und ohne Ring.
- `_bibliothek` (S. 1326-1342) und `_start_nach_warten` wirken nur bei gesetztem `medien_ziel`. Ein neuer Zustand braucht seinen eigenen Zweig. Das Abheben (`_abgehoben`, S. 960) und `_auflegen` müssen ihn löschen.
- **Gleiche Lücke bei `konfig is None`:** `_auflegen` setzt `zuo = None`, wenn `z.konfig is None` (S. 574). Ein bekannter Tobie, der vor `KonfigGeladen` gemeldet wird (Neustart, Start durch Strom, Leser meldet schnell), wird dann als **unbekannt** behandelt: Ansage „Diesen Tobie kenne ich noch nicht“, `Melden("unbekannt")` (S. 610-611, erzeugt einen falschen Eintrag in `unknown.json`) und `still` (`unbekannt`). Heute wird es durch die Überraschung nur nicht so deutlich. Die Reihenfolge Konfiguration/Bibliothek/Leser beim Start habe ich nicht in `app.py` verifiziert; der Entwurf muss sie festlegen oder P5 auf die Konfiguration ausdehnen.

Vorschlag: P5 gilt für Konfiguration **und** Bibliothek. Feld `wartet_daten: bool` (Tobie liegt, `figur` gesetzt, Modus `pausiert`, nichts gemeldet, kein Ton, kein Ring). Ausgang bei jedem der beiden Ereignisse, wenn dann beide da sind: wie `PLACED`. Sicherheitsnetz (Takt, z. B. 10 s nach `Bereit`): entscheiden mit dem, was da ist (ohne Bibliothek: Ziel fehlt → `SyncBedarf` und Warten). Tests je Ausgang (a) bis (e).

## OB3 · wichtig · Neuer Modus `still` statt Feld: viele Stellen schlüsseln auf `modus` (Abschnitt 5.1)

Der Entwurf führt `still` als neuen Wert von `Modus` ein und meldet ihn „als `pausiert`“ nach außen. An diesen Stellen fehlt `still` im Entwurf und im Code:

- `kennzeichen` (S. 158) gibt `zustand.modus` unverändert aus und speist `ZustandMelden.sitzung` (`core.py:99`) und damit `status.py:157` und `led.py`. Dasselbe in `step` (S. 1670): `SitzungGeaendert(neu.modus, …)`. Ohne Abbildung an **zwei** Stellen sieht HA den Wert `still`, den `mqtt-v1.md` nicht kennt, und der Ring fällt in den Zweig `AUS` (`led.py:577-591`).
- `_abgehoben` (S. 956-969) hat keinen Zweig für `still`: Die Figur wird gelöscht, der Modus bleibt `still`. Der Entwurf (Zeile 78) will `leer`. Das widerspricht dem Bestand: `pausiert` bleibt nach dem Abheben `pausiert` (S. 968-969), und der Ring zeigt danach noch 10 s Pause (`led.py:593-599`).
- `_stumm_endet` (S. 1522) und `_springen` (S. 1224) kennen nur ihre Modi. Der Stand der Ereignisse in `still` ist dort zufällig „nichts“.
- Der Hilfsname `_still(z)` (S. 166) heißt schon „wartet still auf die Antwort“ (Antwortfrist). Zwei Bedeutungen derselben Vokabel.

Vorschlag: **keinen neuen Modus.** `modus` bleibt `pausiert`, dazu die Felder `still_grund` (`unbekannt` | `fehlt` | `None`) und `still_ziel`. Dann bleiben LED, `idle`, `status`, `_abgehoben`, `_stumm_endet`, `_springen` und die Pausen-Abbildung unverändert richtig, MQTT bleibt automatisch unverändert. Nur `_hauptknopf`, `_konfig_figur`, `_bibliothek`, `_ziel_holen`, `_auflegen` und `_ruhe` bekommen Zweige. Ein Test „`ZustandMelden.sitzung` ist nie `still`“ entfällt dann als Pflicht.

## OB4 · wichtig · Ring im Stillsein: „schwaches Glühen wie in der Pause“ gibt es nicht (Abschnitt 3 P4, 5.3)

- Die Pause ist **bernstein** und geht nach `PAUSE_ANZEIGE_S` = 10 s aus (`led.py:66`, `:587-590`, Entscheidung V). Das „schwache Glühen“ ist `LAEUFT_GLUEHEN`, **grün**, der Ring für „läuft“ (`led.py:38`, `:193-194`, `:583-585`). Ein Kind sähe „es läuft“, obwohl nichts spielt.
- Mit „als `pausiert` melden“ (OB3) ist `still` nach 10 s dunkel. P4 („Ring zeigt, dass die Box wach ist und den Tobie gesehen hat“) wird so nicht erreicht.
- `_pause_pruefen` (`led.py:482-490`) startet die 10 s nur beim Wechsel **in** eine Pause. Wird der Tobie in `pausiert` aufgelegt (Alt `pausiert`, Neu `pausiert`), bleibt `_pause_ab` alt, und der Ring ist sofort dunkel.
- Magenta kommt nur aus `Melden("unbekannt")` (`nachfuehrung.py:38-39`). Ein gesperrter Tobie (P1: keine Meldung) bekommt **kein** Magenta, anders als Zeile 67 („Ring magenta“) suggeriert.

Vorschlag: Tobias entscheidet: (a) Ring dunkel nach 10 s wie jede Pause (billig, der Ton ist die Rückmeldung), oder (b) neuer Ring-Zustand `still` (gedämpft, dauerhaft, Vorrang unter `laedt`, über „stumm“-aus, auch im Leerlauf mit liegendem Tobie). Bei (b) in `led.py` `ZUSTAENDE`, Priorität, Test; `ZustandMelden` braucht dafür ein Feld (`still: bool`). Bei (a) den Satz in 3 P4 und 5.3 streichen und die Pausen-Startzeit beim Eintritt in `still` neu setzen (Feld in `ZustandMelden` oder Wechsel erkennen).

## OB5 · wichtig · Frist, Art des Fehlens und Endlos-Warten (Zeilen 70-71, 74, Abschnitt 3 Ü2/P2, R1)

- Die Frist (`MEDIEN_WARTEN_S`) steckt in `_holen_laeuft_warten` (S. 701-704) und `_medien_takt` (S. 1572-1573) und gilt für alle Arten. `medien_ziel` kennt die Art nicht. Der Entwurf verlangt: Frist nur für K3 (Lesezeichen), keine für `serie_fehlt`/`folge_fehlt`. Die Art muss bei jeder Prüfung neu aus `_ziel_fehlt_art` kommen.
- **Die Art kann sich im Warten ändern.** Ziel-Phase: erst Liste, dann `serie.json`, dann Lesezeichen-Folge. Nach `serie.json` wechselt „Serie fehlt“ zu „nur Lesezeichen fehlt“. Zählt die K3-Frist ab dem ersten `laeuft` (S. 701, `holen[1]`), kann sie schon über 120 s alt sein, und die Box fällt sofort auf die „nächste vorhandene Folge“, obwohl die Lesezeichen-Folge Sekunden später kommt. Vorschlag: K3-Frist beginnt, wenn die Art zu `lesezeichen` wechselt (Prüfung in `_bibliothek`), nicht beim ersten `laeuft`.
- **Kein Sicherheitsnetz ohne Frist.** Hängt rsync oder `ZielHolen(ende)` kommt nicht, sieht das Kind den Kometen ohne Ende. Das S4-Warten hat `MEDIEN_NETZ_S` = 600 s ohne neue Datei (S. 77, 1569). Für das Warten am Anfang fehlt es. Vorschlag: gleiches Netz (10 min ohne neue Datei des Ziels über `letzte_datei`) → `still` (`fehlt`).
- **Wiederholte Ansage.** Zeile 69 spielt bei **jedem** Ende des Wartens ohne Ziel den Ton `fehlt`. Das offene Ziel (W1 6.3) startet nach `regel`/Netz weg/Akku bei jedem Takt oder Netzgewinn neu. `still` (`fehlt`) → `ZielHolen(laeuft)` → Warten → `ende` ohne Ziel → Ton `fehlt`, so oft der Lauf scheitert, auch nachts. Vorschlag: Ton `fehlt` nur einmal je Auflegen (Merker `still_angesagt`); spätere Wechsel Warten → `still` still. Der Hauptknopf (P3) wiederholt.
- Zeile 74: Läuft die Ziel-Phase an, wenn das Ziel schon teilweise da ist (Serie da, nur Lesezeichen fehlt), kommt kein `BibliothekGeladen`, bis eine neue Datei da ist. Dann steht der Komet bis `ende`. Beim Wechsel `still` → Warten sofort `_start_nach_warten` prüfen.

## OB6 · wichtig · Start von selbst aus `still` (Zeilen 75, 76, 72) widerspricht W1 und Entscheidung G, und es fehlen Bedingungen (Abschnitt 5.2)

- W1 hat „`pausiert`: still tauschen, nächster Hauptknopf spielt“ (W1 Zeile 252, CI 1544, Tobias 04.12.). Zeile 75 startet dagegen aus dem Stillsein von selbst. Das ist durch Ü2 gewollt, aber der Entwurf sagt nirgends, dass Zeile 252/1544 entfallen und `still` bewusst anders ist als `pausiert`. Dazu W1 7.4 (Neustart: Warten und offenes Ziel weg) und Entscheidung G (nach Neustart startet nichts von selbst): Zeile 75 muss nach Neustart/Strom-Start ausgenommen sein. Ein Merker `kein_selbststart` fehlt.
- Bedingungen für den Selbststart, die in Zeile 75 nicht stehen: nicht „stumm“ (steht da), **nicht Lernmodus** (`z.lernt`, der Lernmodus verspricht „spielt nichts“, CI 1149), nicht während Gute Nacht (`bedtime` ist der Sitzung nicht sichtbar; Abspielen wäre nur durch `core._konflikte` regelbar), nicht in Leise-/Ruhezeiten. `session` kennt `ruhe` nicht. Nachts um 3 Uhr kann ein Hörspiel mit Ton `holen` starten, wenn das Netz zurückkommt.
- Hauptknopf `kurz` während `still` (`fehlt`) und gleichzeitig `BibliothekGeladen`: Reihenfolge klar, aber Tests fehlen.

Vorschlag: Tobias entscheidet die Selbststart-Bedingungen ausdrücklich (nur `ruhe == normal`? nur bei `strom != leerlauf`?). Mindestens: nicht Lernmodus, nicht nach Neustart/Strom-Start, nicht stumm. Bedingungen als Spalte in Zeile 75 und im Test.

## OB7 · wichtig · Fehlende Zeilen in der Tabelle 5.2 (zusammengefasst)

Alle genannten Situationen berühren heute die Überraschung (`fakten.md` 2 und 9) oder entstehen durch das Stillsein:

1. `KonfigGeladen` **ohne Änderung** für den liegenden Tobie in `still` (beide Gründe): nichts, kein zweiter Ton, kein zweites `Melden`. Das braucht den Vergleich mit `still_ziel` wie S. 1454-1458 beim Warten. Ohne ihn lösen alle Konfig-Änderungen von HA (auch für andere Tobies) in `still` ein neues Auflegen aus.
2. Warten + `KonfigGeladen`, Zuordnung **entfernt**: S. 1451-1459 ruft `_auflegen(melden=False)` → `still` (`unbekannt`) mit Ton `unbekannt`, aber ohne `Melden`. HA kennt den Tobie dann nicht als „neu“. Entscheiden: `melden=True`.
3. Lernmodus: (a) `LernenGeaendert(aktiv)` in `still`: nichts; Hauptknopf im Lernmodus ignorieren (CI 9.x „ignoriert“ gilt nur für `lern_wartet_bis`, S. 1187). (b) Ende des Lernmodus-Wartens (Frist, „abgelehnt“, S. 880-899) → bekannter Tobie mit fehlendem Ziel: Warten; unbekannter: `still` (`unbekannt`), Ton `unbekannt`, `Melden` nur bei „abgelehnt“. Der Entwurf (Zeile 67) sagt nur „nicht Lernmodus“.
4. Hauptknopf: in `still` unter „stumm“ → `hinweis` (S. 1201); `Weiter`/`Zurueck` in `still`: heute `modus not in …` → nichts (S. 1224). Entscheiden: ignorieren oder `hinweis`.
5. Anderer Tobie in `still` aufgelegt: geht über `_figur_gemeldet` → `_auflegen` (S. 932). Zeile muss sagen, dass `still_grund`/`still_ziel` dabei gelöscht werden (OB9). Gleicher Tobie, neue Vorgangs-ID (verlorenes `REMOVED`): löst heute erneutes `_auflegen` aus (S. 905-933), also zweite Ansage und zweites `Melden`. Entscheiden, ob gewollt.
6. `FolgeZuEnde`, `TrackWechsel`, `PlayerFehler`, `PlayerPosition` in `still`: werden durch `modus in ("spielt","unbekannt")` verworfen (S. 1017, 1032, 1054, 1114). Das ist richtig, steht aber nicht als Zeile. Nach einem Start aus `still` (Zeile 75) gilt der normale Weg: `_start` setzt `gen+1`, S3/S4 laufen über `_holt(z, …)`. Eine Lücke gibt es nicht, aber der Test „Folgenende nach Start aus `still` mit laufendem Holen (S4)“ fehlt in Abschnitt 8.
7. `HerunterfahrenAngefordert`, `DienstEndet`, `GuteNachtEnde`, `Kopfhoerer`, `KopfhoererLesbar`, `Weiter`/`Zurueck`: in `still` ohne Wirkung. Als eine Sammelzeile aufnehmen. Kopfhörer: kein Handlungsbedarf, der Selbststart (Zeile 75) steht unter derselben Grenze.
8. `ZielHolen(vorgemerkt)` und `ZielHolen(ende)` in `still`: `vorgemerkt` ignorieren; `ende` löscht nur `holen` (S. 1396). Zeile 74 muss sagen, dass `ZielHolen(laeuft)` nur für `still_ziel` wirkt (sonst holt jeder Lauf für ein anderes Ziel die Box aus dem Stillsein).
9. `BibliothekGeladen` in `still` (`fehlt`) mit „Serie da, aber Lesezeichen-Folge oder -Track fehlt“ (der Hauptteil des Syncs liefert Dateien nacheinander, ohne `ZielHolen`): Zeile 75 deckt nur „Ziel jetzt da“. Vorschlag: in diesem Fall wie `PLACED` mit K3 (Warten, `SyncBedarf`), nicht stillbleiben.
10. `BibliothekGeladen` in `still` (`unbekannt`): nichts.

## OB8 · wichtig · „stumm“: Zeilen 79-80 verwenden `pausiert` statt `gehalten`; Ende von „stumm“ fehlt (Zeilen 79, 80, Absatz „Unter stumm“)

- Unter „stumm“ ist der Modus bisher `gehalten` (S. 646-647, 1513); `_stumm_endet` macht daraus `pausiert` (S. 1524-1525). Zeile 80 setzt `pausiert` bei weiter laufendem „stumm“. Dort gibt der Hauptknopf `hinweis` (S. 1201). Harmlos, aber uneinheitlich. Vorschlag: `gehalten` mit `still_ziel`, nach `StummEndet` `still` (`fehlt`) bzw. `pausiert` mit Ziel, je nach Zustand der Bibliothek.
- „Stumm“ endet, während `still` (`fehlt`) liegt: Es gibt keine Zeile. Wurde das Ziel in der Zwischenzeit geholt (Zeile 80), spielt der nächste Hauptknopf. War es nicht da, fragt der Hauptknopf neu (OB1, OB16). Das als Zeile festhalten.
- Absatz „Unter stumm“ sagt „ohne `SyncBedarf` mit Ziel“: dann fragt nach „stumm“ nichts mehr (offenes Ziel nicht gesetzt, W1 E8). Mit der Hauptknopf-Regel aus OB1 ist das heilbar. Ohne sie ist der Tobie tot.
- `core._TOENE_UNTER_STUMM` (`core.py:44`) muss `fehlt` bekommen; der Entwurf nennt das, aber nicht den Test.

## OB9 · wichtig · Felder und Zeiger: `still` muss `ziel`, `serie_id`, `datei` löschen (Abschnitt 5.1 „kein Zeiger“)

`still` meldet „kein Zeiger“, sagt aber nicht, dass die Felder des vorigen Tobies gelöscht werden. Heute räumen nur `_warten_beginnen` (S. 684-688) und der Fehlerton-Zweig (S. 670) so auf. Bleiben bei einem `pausiert`-Tobie A (Felder gesetzt), A abgehoben, B unbekannt aufgelegt, die Felder von A stehen, dann:

- `_speichern` (S. 432-447; periodisch, `DienstEndet`, `_pausiere`) schreibt A erneut und erneuert den Zeitstempel (`stempel_faellig`). Das Lesezeichen von A verfällt dann nie (Entscheidung N, 14 Tage).
- `ZustandMelden.serie_id/folge/track` (`core.py:99-111`) und der Status in HA zeigen A, obwohl B liegt.
- Hauptknopf `_ziel_start` (S. 1205) würde A starten.

Vorschlag: `still` setzt `ziel=None, serie_id=None, datei=None, index=0, track=0, position_s=0.0` (wie `_warten_beginnen`), und `_ruhe`/`_auflegen` löschen `still_grund`, `still_ziel`. Test: A pausiert, B unbekannt, `ZeigerSpeichern` darf nicht mehr ausgegeben werden. „Gehört“ selbst ist nicht betroffen (keine `Abspielen`, keine Sitzung). `Pausieren("abgehoben")` kommt weiter aus `_figur_gemeldet` (S. 929-930) und beendet eine offene Gehört-Sitzung von A.

## OB10 · wichtig · Abschnitt 7 (Verträge) ist unvollständig

Der Entwurf nennt `core-interface.md`, `data-model.md`, `mqtt-v1.md`, `ha-websocket-v1.md`, `reader-v1.md` und vier Designs. Es fehlen Fundstellen und Dateien:

- `core-interface.md`: Zustandsliste der Sitzung (Zeile 426, falls neuer Modus statt Feld, OB3), `Serie.typ` (Zeile 314), Zuordnungsregeln 691-703 (kommt vor), Lernen-Ablehnung 1186-1206 (Überraschung mit Ton `unbekannt`), „`Gesperrt` im Warten spielt die Überraschung“ 1233, Prüfung `medien` „genau eine Überraschungs-Serie“ 1716, 1805, 1822, 1837, 1885 (Tonlisten-Text). Neuer Ton `fehlt` in der Tonliste und in `events.TonSpielen`-Typ (`events.py:704-718`).
- `mqtt-v1.md`: nicht nur Grund `immer` (Zeilen 606, 625), sondern auch 234 („Überraschungs-Serien“ bei `uebersprungen`), 586 (Lern-Aktion: „dann spielt die Box die Überraschung“), 680, 723, 733 (Abschnitt 4.1: Unbekannter Tobie, Ablehnung, Lernmodus). Diese beschreiben das Verhalten der Box direkt.
- Außerhalb von `docs/protocol`: `docs/timing.md:58`, `docs/betrieb/mac-prototyp.md:210-211`, `docs/betrieb/toene-liste.md:22,27`, `docs/betrieb/pi-installation.md:76,83`, `docs/betrieb/auswahl-je-box.md`, `box/sounds/sprache/README.md`, `box/lautheit.json:37`, `box/tools/lautheit.py:94`, `box/tools/make_sprache.py:63,340`, `.gitignore:19,27`, Beispiel-Medien `box/medien-beispiel/ueberraschung/`.
- `docs/plan/`: Ü1 bis Ü3 und die Festlegungen P1 bis P7 gehören nach CLAUDE.md in `docs/plan/` (Entscheidungen und Revisionsstand), nicht nur in den Entwurf.
- Neue und entfallende Protokoll-Ereignisse (`ueberraschung_fehlt`, `serie_fehlt` mit Ergebnis `ueberraschung`, S. 617, 752) sind Teil der Protokoll-Tests und des Verhaltens `cli`/`eventlog`; neues Ereignis für `still` (Eintritt, Grund) festlegen.
- `W1`: Der Entwurf nennt Rev. 4 mit „Rückfall, S3, S5, 2 Minuten nur für K3, R5 entfällt“. Dazu gehören auch E8 (Zeile 63), W1 7.4 („Neustart … Entscheidung G“), CI Zeile 17, 1543-1544 und 1556-1559.

## OB11 · wichtig · Testbarkeit (Abschnitt 8)

Gut: `session.step` ist rein und mit `Jetzt` zeitgesteuert, also gut testbar (Zeiten wie „alle 10 s“, Fristen). Lücken:

1. Der Abschnitt ist „Auszug“ und führt die Zeilen 5.2 nicht einzeln an. Vorschlag: eine Tabelle Zeile → Testname, damit die Prüfung „jede Zeile hat einen Test“ nachweisbar ist (Entwurf Zeile 147 sagt es nur pauschal).
2. Zustandsinvariante als Eigenschaftstest über zufällige Ereignisfolgen: `still` ⇒ `figur` gesetzt, `ziel/serie_id/datei` `None`, `medien_ziel` `None`, nie `Abspielen` mit einer Serie, die weder Ziel des Tobies noch K3-Folge ist, nie `TonSpielen("fehler")` aus `_auflegen`/`_rueckfall` (der Fehlerton bleibt nur für Player-Fehler und `serie_leer`).
3. Außen sichtbare Abbildung: Test, dass `ZustandMelden.sitzung` und `SitzungGeaendert.zustand` nie `still` sind (`core.py:99`, `status.py:157`), Test für den Ring (`led.py`) und für `idle` (kein „belegt“ in `still`, Abschaltung nach Leerlauf).
4. Zusammenspiel `session` ↔ `ZielVermittlung` (`zielvermittlung.py`): Das offene Ziel überlebt `regel`, `netz_weg`, `akku_tiefstand`, nicht `nicht_in_auswahl`/`weggelassen`/`nicht_auf_nas` (S. 290-292), `kein_platz` ruht (S. 293-295). Der CUJ „offline, dann Netz zurück“ (Entwurf Zeile 152-153) braucht einen Test auf der Ebene `app` mit echter Vermittlung. Ein Test mit von Hand gesendetem `ZielHolen` im Kern fängt Fehler im offenen Ziel nicht.
5. Fehlende Randfälle: Neustart/Strom-Start mit Ziel fehlt (OB1), Konfiguration noch nicht da (OB2), Frist-Wechsel im Warten (OB5), wiederholter Ton `fehlt` über mehrere Läufe, Lernmodus-Ende im Stillsein (OB7), Entfernen und Wiederauflegen in `still`.
6. Bestehende Tests: Rund 30 Dateien Box angepasst oder gelöscht (Zeile 154). Zusätzlich ein Such-Test (Kette in `box/src/tobibox`), dass `_ueberraschung`, `ueberraschung_fehlt` und `typ == "ueberraschung"` nur noch in `library.py` (P7) vorkommen.

## OB12 · klein · Namenskollision `unbekannt` und `still`

`Modus` enthält schon `unbekannt` für „Leser ausgefallen“ (S. 80, 906, 915; `idle.py:438` setzt `belegt` daraus, `led.py:565` gelb). Der Entwurf nennt den Grund des Stillseins ebenfalls `unbekannt` (und `fakten.md` 6.6 hat die Kollision schon notiert). Dazu `_still()` (OB3). Vorschlag: Gründe `ohne_zuordnung` und `fehlt`, Merker `still_grund`; Ton und Ring-Konstante `UNBEKANNTE_KARTE` bleiben.

## OB13 · klein · Zeilen 67 und 73: Ton für gesperrte Tobies, Ereignis „Entsperrt“

- Zeile 67 spielt für den gesperrten Tobie (P1) denselben Ton `unbekannt` („Diesen Tobie kenne ich noch nicht“). Heute hat er **keinen** Ton (S. 672: nur `art == "unbekannt"`). Für eine nicht lesbare Kennung ist der Satz falsch (der Tobie ist vielleicht bekannt). Vorschlag: kein Ton oder ein eigener Hinweis (`hinweis`), und im Entwurf „Ring magenta“ nur bei Meldung.
- Zeile 73 „`still` (`unbekannt`), `Entsperrt`“: Es gibt kein Ereignis `Entsperrt`. Laut `reader-v1.md` (Zeile 446-449) kommen `Entfernt` + `Platziert`, also `Abgehoben` + `Aufgelegt` (S. 956, 948). Zeile streichen oder umbenennen; die Zeile in Abschnitt 7 zu `reader-v1.md` bleibt als Textänderung.

## OB14 · klein · Zeile 78 und Zeile 82

- Zeile 78 (`still`, `REMOVED` → `leer`): `leer` ist nur der Startwert. Siehe OB3, `pausiert` ist richtig und liefert dem Ring die 10 s nach dem Abheben.
- Zeile 82 steht unter „beliebig, `PLACED`“, beschreibt aber den Fall in `_rueckfall` (S. 743-748: Lesezeichen-Track fehlt, kein weiterer Track, gilt als `folge_fehlt`). Das ist ein Ende des Wartens, kein Auflegen. Als Zeile „Warten, Ende: Folgen-Tobie, Lesezeichen-Track fehlt, kein weiterer Track da“ → `still` (`fehlt`) schreiben (der Warten-Zweig bleibt K3).

## OB15 · klein · `still` (`fehlt`) ohne Aussicht auf Besserung

- `bei_ziel_ende` löscht das offene Ziel bei `nicht_in_auswahl`, `weggelassen`, `nicht_auf_nas` (`zielvermittlung.py:290-292`, `:161-162`). Danach kommt das Hörspiel nie von selbst. Die Ansage „noch nicht auf der Box“ verspricht es aber (Wort „noch“). Vorschlag: Grund `ende` in der Sitzung protokollieren (`still` mit `grund`) und HA über `EreignisSenden` einen Hinweis geben („Tobie ohne Hörspiel auf der Box“). Sonst ist der häufigste Alltagsfall (Hörspiel nicht für die Box ausgewählt) für Eltern unsichtbar.
- Idle (R2): `still` zählt nicht als belegt (`idle.py:173`, nur `spielt`, `unbekannt`, `wartet_medien`). Die Box schaltet im Leerlauf ab; der Entwurf (R2) nennt das, schreibt aber „zählt wie `pausiert`“. Das ist richtig, hat aber zur Folge, dass „kommt es später, startet es von selbst“ nur am Strom oder in der Leerlaufzeit gilt (Ü2). In 4 Schritt 6 ausdrücklich so festhalten.

## OB16 · klein · Hauptknopf im Stillsein (P3)

- Es fehlt der Zeitstempel für „höchstens alle 10 s“. `holen_ton_zuletzt` (S. 150) gehört dem Warten. Neues Feld `still_ton_zuletzt`. Unklar ist auch, ob die erste Ansage beim Eintritt mitzählt (sinnvoll: ja, sonst wiederholt der erste Druck sofort).
- Ohne Wiederanfrage bleibt der Druck auf den Hauptknopf eine reine Wiederholung. Ein Elternteil, das „Netz ist jetzt da“ vermutet, hat keinen Weg, die Box zum Holen zu bringen. Vorschlag: in `still` (`fehlt`) löst der Druck zusätzlich `SyncBedarf("ziel_fehlt", ziel)` aus (die 60-s-Sperre je Ziel in `idle` bremst; Antwort `ZielHolen(ende, "regel")` führt zurück ohne zweiten Ton, wenn `still_angesagt` gesetzt ist, OB5).
- Hauptknopf in `still` während `z.lernt`: ignorieren (siehe OB7).
