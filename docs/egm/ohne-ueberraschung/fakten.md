# Fakten: Die Überraschungs-Serie (Ist-Stand)

Stand: Repo-Stand bei der Erhebung (Branch `claude/beautiful-sagan-mg11gf`, letzter Commit `929fd2f`). Nur Lesen, keine Vorschläge.

Alle Angaben: Datei und Zeile im Repo. Wo Doku und Code sich widersprechen, stehen beide Stellen (Abschnitt 9).

Begriff: „Überraschung“ = die Überraschungs-Serie (`typ = "ueberraschung"`). Im Code heißt ein Tobie aus historischen Gründen `figur`.

---

## 1. Was sie ist

### 1.1 Definition

- Es gibt **keine feste ID**. Eine Serie ist Überraschung, wenn in ihrer `serie.json` `typ` = `"ueberraschung"` steht (`docs/data-model.md:704`, `docs/data-model.md:794`).
- Die Box erkennt sie nur am `typ`, nie am Ordnernamen (`box/src/tobibox/library.py:199` „nur über `typ`“, `box/src/tobibox/session.py:292-298`).
- `serie.json` erlaubt `typ` nur als `normal` oder `ueberraschung` (`box/src/tobibox/library.py:159`, `homeassistant/custom_components/tobibox/media.py:257` und `:985`).
- Sie hat dieselben Felder wie jede Serie (Name, Folgen, `angelegt_am`) (`docs/data-model.md:790-800`).

### 1.2 Genau eine, nicht leer

- **Box, Spielregel:** Es gilt nur, wenn genau **eine** Serie mit `typ=ueberraschung` da ist **und** sie mindestens eine Folge hat. Sonst liefert `_ueberraschung()` `None` (`box/src/tobibox/session.py:292-298`).
- **Box, Statuswerte** (`box/src/tobibox/library.py:189-196`): `keine` (keine Serie), `mehrere`, `leer` (keine Folge), `ok`.
- **HA, Statuswerte** (`homeassistant/custom_components/tobibox/media.py:1190-1195`): `fehlt`, `mehrere`, `leer`, `ok`. Die Box nennt den Fall „keine“, HA „fehlt“. Beides steht nebeneinander (Abschnitt 9).
- Die Box protokolliert `ueberraschung_ungueltig` als ERROR, wenn der Status nicht `ok` ist (`box/src/tobibox/library.py:493-495`).
- Die Prüfung beim Start (`box/src/tobibox/selftest.py:58-60`) meldet `Überraschungs-Serie: <status>` als nicht bestanden. Ausgabe der CLI: `box/src/tobibox/cli.py:176` und `:262`.

### 1.3 Ordner

- Ein fester Ordnername ist **nicht** vorgeschrieben. HA legt den Ordner aus dem Namen an (`homeassistant/custom_components/tobibox/media.py:1280-1300`, `_lege_ordner_an`).
- Der Ordnername `ueberraschung` taucht nur in Beispielen und Testdaten auf: `box/medien-beispiel/ueberraschung/serie.json:4-5`, `box/medien-sprache/ueberraschung/serie.json:4-5`, `.gitignore:19` und `:27`, `box/lautheit.json:37`, `box/tools/lautheit.py:94`, `docs/betrieb/pi-installation.md:76` und `:83`.
- Alte Doku spricht vom „Überraschungs-Ordner“ (vor Entscheidung F): `docs/plan/uebergabe.md:84`, `:91`; `docs/plan/stueckliste-und-psp.md:265`, `:282`, `:286`, `:622`.

### 1.4 Wer legt sie an oder wählt sie

- **Es gibt keine Auswahl „welche Serie ist die Überraschung“.** Die Eigenschaft steht in der Serie selbst (`typ`).
- **Anlegen in HA:**
  - Befehl `serie/create` mit `typ` (`homeassistant/custom_components/tobibox/websocket_api.py:289`, Recht `admin`).
  - Dienst `serie_anlegen` mit `typ` (`homeassistant/custom_components/tobibox/services.py:218`, Auswahl in `services.yaml:84`).
  - Panel: Knopf „Überraschungs-Serie anlegen“ (`homeassistant/custom_components/tobibox/frontend/tobibox-panel.js:474-478`, `:1250-1251`, `:1626-1627`).
  - Man kann nur **eine** anlegen: `ueberraschung_existiert` (`homeassistant/custom_components/tobibox/media.py:1277-1278`).
- **Die Box hat dazu keine Einstellung** in `config` oder `config.toml` für den Namen oder die ID (das Gerät liest nur `typ`).
- **Die Box-Konfiguration** (`box/src/tobibox/store.py:446-504`) prüft Zuordnungen, nicht die Überraschung.

### 1.5 Speicherung

- Auf dem NAS im Serienordner, Datei `serie.json` (`docs/data-model.md:790-800`). HA schreibt sie atomar (`docs/data-model.md:801-803`).
- Ungültige `serie.json` gilt als fehlend (`docs/data-model.md:797-799`; `box/src/tobibox/library.py:150-160`; `homeassistant/custom_components/tobibox/media.py:257`).
- **Eigener Zeiger:** Die Überraschung hat einen Serien-Zeiger in `resume.json` wie jede Serie (`docs/data-model.md:566`, `box/src/tobibox/session.py:1348` Kommentar „Zeiger der Überraschung speichern“). Schlüssel: `box/src/tobibox/pointer.py:35-38` (`("serie", <id>, "")`).

### 1.6 Zuordnungen und Protokolle

- **Zuordnungen enthalten die Überraschung nicht.** Gesperrte Tonies und unbekannte Tonies stehen nicht in `zuordnungen` (`docs/data-model.md:513-514`).
- **Ein Ziel „Überraschung“ ist in HA verboten:** `homeassistant/custom_components/tobibox/hub.py:879-893`, Fehler `ziel_ungueltig` bei `hub.py:890`. Gleiche Regel für den Lernmodus (`homeassistant/custom_components/tobibox/lernmodus.py:163-168`, Aufruf `_pruefe_ziel`).
- **Die Box prüft das nicht:** `box/src/tobibox/store.py:501-504` prüft nur, ob die Serie-ID eine Zeichenkette ist.
- **MQTT:** Im Auswahl-Thema (`tobibox/<box>/auswahl`) ist die Überraschung mit `grund = "immer"` drin (`docs/protocol/mqtt-v1.md:606`, `:625`). Mehr zum Auswahl-Inhalt in Abschnitt 4.
- **HA-WebSocket:**
  - Befehl `serie/create` mit `typ` (Admin) (`homeassistant/custom_components/tobibox/websocket_api.py:289`).
  - Fehlercode `ueberraschung_immer` und `nichts_wartet` (`docs/protocol/ha-websocket-v1.md:15`).
  - Ziel „Überraschungs-Serie“ bei `folge/verschieben` nur für Administratoren (`docs/protocol/ha-websocket-v1.md:110`).
- **Datenmodell in der Box:** `ev.Serie.typ` (`box/src/tobibox/events.py:34-45`).

---

## 2. Wann die Box die Überraschung spielt

Die Logik steht in `box/src/tobibox/session.py`. Kurz vorab: **Die Überraschung ist ein Ziel wie eine Serie** (`docs/protocol/core-interface.md:691-692`, `docs/data-model.md:514`). Eigene Ausnahmen gibt es nur bei Ton und Protokoll.

### A. Unbekannte Kennung (Tonie hat keine Zuordnung)

- **Auslöser:** Aufgelegt, Kennung da, aber `zuo is None` (`session.py:608-609`, `elif zuo is None`).
- **Warten?** Nein. Ohne Zuordnung gibt es kein Ziel, das man holen könnte (`session.py:213-214`).
- **Was die Sitzung tut:**
  1. `Melden("unbekannt")` an die Box-Meldung (`session.py:610-611`). Das schreibt `unknown.json` (`box/src/tobibox/outbox.py:25`).
  2. Ziel wird `_ueberraschung(z)` (`session.py:612`).
  3. Protokoll `zugeordnet` mit `ergebnis` `ueberraschung` (`session.py:633-637`).
  4. Ton `unbekannt` (`session.py:672-673`).
  5. Start der Überraschung am Serien-Zeiger (`_start`, `session.py:675-676`).
- **Fehlt die Überraschung:** Fehlerton `fehler` und `ueberraschung_fehlt` (`session.py:667-670`). Die Meldung (`Melden`) ist trotzdem schon raus.
- **Unter „stumm“:** Kein Start. Nur ein Hinweiston `hinweis` (`session.py:641-660`, `:659`). Der Ton `unbekannt` wird zu `hinweis` (`box/src/tobibox/core.py:44` `_TOENE_UNTER_STUMM`, `core.py:128-131`). Die Meldung `Melden` läuft vorher (`session.py:610`), also auch unter „stumm“.
- **Im Lernmodus:** Nichts spielt, auch nicht die Überraschung (`session.py:857-870`, `box/src/tobibox/learn.py:53-96`). Bei Ablehnung durch HA: Überraschung mit Ton `unbekannt` und erneutem `Melden` (`docs/protocol/core-interface.md:1193-1197`, Code `session.py:870`).
- **Ende:** Die Sitzung spielt die Überraschung weiter, bis der Tonie abgehoben wird oder HA zuordnet. Dann Umschalten (Abschnitt 2 G).

### B. Gesperrter Tonie (keine Kennung, `uid` ist `None`)

- **Auslöser:** `Gesperrt`-Ereignis (`session.py:952-955`), dann `_auflegen(uid=None)`.
- **Was passiert:** Ziel = Überraschung, Art `gesperrt` (`session.py:605-607`). **Keine** Meldung an HA (`session.py:608-611`: `Melden` nur im `elif`-Zweig für unbekannte Kennungen).
- **Ton:** kein eigener Ton (`session.py:672` gilt nur für `art == "unbekannt"`).
- **Doku:** `docs/designs/box-software.md:1479` („`LOCKED`: Überraschungs-Serie abspielen“); `docs/timing.md:58`; `docs/betrieb/mac-prototyp.md:210-211`.
- **Entsperrt:** Kennung liegt, statt gesperrt. Die Box beendet die Überraschung und startet die Serie der Figur (`docs/protocol/reader-v1.md:447-449`, „Das ist gewollt“).

### C. Zuordnung zeigt auf eine Serie, die die Box nicht hat (`serie_fehlt`)

Hier gibt es zwei Fälle, je nach dem Zustand der Bibliothek.

**C1. Bibliothek noch nicht geladen** (`z.bibliothek_da` ist `False`, z. B. direkt nach dem Start):
- `_ziel_fehlt_art` gibt `None` zurück, solange die Bibliothek nicht da ist (`session.py:213-214`).
- Dann Warnung `serie_fehlt` (`session.py:617`), **ohne** `SyncBedarf` (`session.py:615-620`, der Aufruf steht nur unter `if z.bibliothek_da`).
- Ziel = Überraschung (`session.py:620`). Ton keiner, Start der Überraschung.

**C2. Bibliothek da** (der normale Fall nach dem Start, Ziel fehlt tatsächlich; seit W1, 04.12.):
- Die Sitzung **wartet** zuerst (kein Ton, kein Ring): `_warten_beginnen` (`session.py:597-599`, `:678-692`). Sie sendet `SyncBedarf("ziel_fehlt", ziel)` (`session.py:692`).
- Antwortfrist `MEDIEN_ANTWORT_FRIST_S` = 5 s (`session.py:69`). Ohne Holen-Start: Rückfall „antwortfrist“ (`session.py:1572-1573`).
- Holen läuft (`ZielHolen(laeuft)`): Frist `MEDIEN_WARTEN_S` = 120 s ab dem ersten `laeuft` (`session.py:73`, `:695-709`). Ist die Frist um: Rückfall „frist“ (`session.py:702-704`).
- Holen wird abgelehnt oder endet mit `ende`: sofort Rückfall „ende“ (`session.py:1406`).
- **Rückfall** (`_rueckfall`, `session.py:725-762`): Warnung `serie_fehlt` (`session.py:752`), Protokoll `zugeordnet` mit `ueberraschung` (`session.py:753-755`), Ton keiner, Start der Überraschung (`session.py:761`).
- Ist die Überraschung auch weg: Fehlerton und `ueberraschung_fehlt` (`session.py:757-759`).
- Kommt das Ziel später, während die Überraschung läuft: Umschalten (S3), Abschnitt 2 G.

**Sonderfälle bei C:**
- Serie ist da, hat aber **keine Folge** und kein `soll`: `_ziel_fehlt_art` sagt „fehlt“ nur bei `soll` (`session.py:232`). Ohne `soll` gilt die Serie als da, und `_start` spielt nichts: `serie_leer` mit Fehlerton, **keine** Überraschung (`session.py:470-478`).
- Serie hat `soll`, aber keine Folge da: `serie_fehlt` (`session.py:232-233`).
- **Dienst-Neustart oder Start durch Strom** mit liegendem Tonie: die Überraschung wird nur als stilles Ziel gesetzt, `pausiert`, kein Ton (`session.py:641-656`, `neustart and serie is not None`).

### D. Folgen-Ziel fehlt (`folge_fehlt`)

- Zuordnung `typ = "folge"`, Folge nicht in der Serie (`session.py:234-235`, `_ziel_fehlt_art`).
- **Bibliothek nicht da (C1):** Warnung `folge_fehlt` (`session.py:626`), dann Überraschung (`session.py:630`).
- **Bibliothek da (C2):** wie C2, Rückfall mit `folge_fehlt` (`session.py:752`, Parameter `folge` in `session.py:752`).
- **Feinheit im Code:** Bei einem **Folgen-Tobie**, dessen Lesezeichen-Track fehlt und es danach im Ordner keinen weiteren vorhandenen Track gibt, wird aus `lesezeichen` ein `folge_fehlt` und die Überraschung spielt (`session.py:741-748`, Kommentar `:739-740`: „Gibt es keinen, gilt ‚Folgen-Ziel fehlt‘ (Überraschung, S3 später)“).

### E. Lesezeichen-Folge fehlt (Serie da)

- Die Lesezeichen-Folge (`zeiger.datei`) steht nicht in `folgen` (oder nicht in `soll`) → `_ziel_fehlt_art` gibt Art `lesezeichen` (`session.py:236-246`, Kürzel „lesezeichen“).
- **Warten:** wie C2 (Ziel-Phase, `session.py:597-599`).
- **Rückfall:** **keine** Überraschung. Die Sitzung startet die Serie des Tonies ab der nächsten vorhandenen Folge (`session.py:750-752`: `if art == "lesezeichen" and serie is not None: _start(...)`). Protokoll `zeiger_folge_fehlt` (`session.py:494`, `pointer.py:148-170` `ort_am_zeiger`).
- Doku: `docs/designs/spielen-waehrend-sync.md:49-50` (K3: „Keine Überraschung und kein späteres Umschalten“), `:263-266`, `docs/protocol/core-interface.md:1557`.
- **Hinweis:** Die Review-Notiz `docs/egm/spielen-waehrend-sync/review_goldfisch_kern.md:54-58` hat genau das als „Rückschritt“ benannt. Die Design-Fassung (K3) hat es geschlossen.

### F. Lesezeichen-Track fehlt (Serie da)

- Wie E. Art `lesezeichen` über `fehlende_tracks` (`session.py:244-246`).
- Ausnahme wie in D: Folgen-Tobie ohne weiteren Track → `folge_fehlt` → Überraschung (`session.py:741-748`).
- Zeiger-Track ist außerhalb der Liste → Track 0 (`pointer.py:118-139`, `:172-181`; Protokoll `zeiger_track_fehlt`, `session.py:496`).

### G. W1-Rückfall und Umschalten (S3)

- **Rückfall-Trigger:** Antwortfrist (`session.py:1572-1573`), Frist (`session.py:702-704`, `:1573`), `ZielHolen(ende)` (`session.py:1406`). Der Rückfall spielt die Überraschung **nur** bei `serie_fehlt` oder `folge_fehlt` (`session.py:752`).
- **Umschalten (S3):** Ist das Ziel später da, während die Überraschung läuft oder pausiert, schaltet die Sitzung um (`session.py:1326-1343` `_bibliothek`, `:1345-1375` `_umschalten`).
  - `spielt`: Zeiger der Überraschung speichern, Ton `holen`, Start des Ziels ab Lesezeichen (`session.py:1369-1374`, `ev.TonSpielen("holen")`).
  - `beendet`: dasselbe ohne Speichern (Code `session.py:1357-1374`).
  - `pausiert`: still tauschen, nicht spielen (`session.py:1361-1366`).
  - Unter „stumm“: kein Umschalten (`session.py:1348`, `z.stumm`).
- **Kein Umschalten:** Wenn die Überraschung schon im Ende-Warten (S4) steht, startet nichts von selbst (`session.py:771-796`, `_warten_ende_am_ende`).
- **Doku:** `docs/designs/spielen-waehrend-sync.md:25`, `:62`, `:251-252`; `docs/protocol/core-interface.md:701-702`, `:1543-1544`.

### H. Start ohne Medien oder ohne brauchbare Überraschung

- **Keine Überraschung in der Bibliothek** (Status `keine`, `mehrere`, `leer`): `_ueberraschung()` liefert `None` (`session.py:292-298`), dann Fehlerton und `ueberraschung_fehlt` (`session.py:667-670` bzw. `:757-759`).
- **Bibliothek noch nicht geladen** (Start): wie C1. Ist auch danach keine Überraschung da, gilt der Fehlerton (`session.py:667-670`).
- **Medienordner nicht lesbar** (`selftest.py:54`, Meldung „Medienordner nicht lesbar“) → leere Bibliothek → Fehlerton, wie oben.
- **Keine Serie mit Folge:** `selftest.py:57` („keine Serie mit Folge“).

### I. Fehlerfälle und `ueberraschung_fehlt`

| Fall | Code | Ton | Protokoll |
|---|---|---|---|
| Auflegen, keine Überraschung | `session.py:667-670` | `fehler` | ERROR `ueberraschung_fehlt` |
| Rückfall, keine Überraschung | `session.py:757-759` | `fehler` | ERROR `ueberraschung_fehlt` |
| Serie ohne Folge (kein `soll`) | `session.py:470-478` | `fehler` | ERROR `serie_leer` |
| Mehr als eine Überraschung | `session.py:294-297`, `library.py:493-495` | `fehler` | ERROR `ueberraschung_fehlt` / `ueberraschung_ungueltig` |
| Leere Überraschung | `session.py:296` | `fehler` | ERROR `ueberraschung_fehlt` |

Nach dem Fehlerton bleibt die Sitzung `pausiert` (`session.py:670`, `:760`).

### J. Bewusst auf die Überraschung gesetzt

- **HA verbietet es** als Ziel für Zuordnung und Lernmodus (`hub.py:890`, `lernmodus.py:163-168`). Das gilt für Nicht-Admins und Admins.
- **Ausnahme:** Ein Administrator kann eine **Folge** in die Überraschung verschieben (`homeassistant/custom_components/tobibox/media.py:1507-1509`, `folge/verschieben`). Nicht-Admins bekommen `ziel_ungueltig` (`media.py:1508-1509`).
- **Box prüft das nicht** (`store.py:501-504`). Eine Zuordnung mit der Überraschungs-ID wäre technisch eine normale `serie`-Zuordnung und spielt die Überraschung als Serie.
- **Zuordnung lösen:** Der Tonie spielt danach die Überraschung und erscheint wieder unter „Neue Tobies“ (Text `homeassistant/custom_components/tobibox/frontend/tobibox-panel.js:753`).

### K. Was nicht auslöst

- Start-Ton, Gute-Nacht-Karte, Aktionskarten, Lernmodus-Start, leerer Auflegen: keine Überraschung (`docs/protocol/core-interface.md:1146-1150` für Lernmodus).
- Ein Leser-Ausfall oder „Leser unterbrochen“ ist ein anderer Zustand (Abschnitt 6 Hinweis).

---

## 3. Lesezeichen und „Gehört“

### 3.1 Eigener Zeiger

- Die Überraschung hat einen **eigenen Serien-Zeiger** (`docs/data-model.md:566`; `box/src/tobibox/pointer.py:35-38`).
- Sie wird wie jede Serie gespeichert, wenn der Tonie abgehoben wird oder umschaltet (`session.py:432-450` `_speichern`; Umschalten `session.py:1361-1374`).
- Der Ablauf des Lesezeichens (`lesezeichen_tage`, Standard 14, `session.py:67`) gilt auch für sie (`session.py:363-393` `_lesezeichen`, nicht nach Serientyp unterschieden).
- Im Zustand steht das Ziel der letzten Wiedergabe unter `ziel` und `serie_id` (`session.py:96`, Kommentar „auch Überraschungs-Serie“).

### 3.2 „Gehört“

- **Kein Filter im Code gefunden.** Weder in `box/src/tobibox/gehoert.py` noch in `homeassistant/custom_components/tobibox/gehoert*.py` wird `typ` geprüft. Die Sitzung trägt `serie` und `folge` (`docs/designs/gehoert.md:164`).
- **Design:** `docs/designs/spielen-waehrend-sync.md:366` („Die kurze Überraschung im Rückfall kann als eigene Sitzung in ‚Gehört‘ landen“).
- **Offen:** `docs/designs/gehoert.md` sagt nichts zur Überraschung. Ob die Gehört-Seite sie zeigt, habe ich nicht in der Oberfläche geprüft (Abschnitt 9).

---

## 4. Sync und Auswahl

### 4.1 Immer dabei

- **HA** setzt die Überraschung an den Anfang der Auswahl mit dem Grund `immer` (`homeassistant/custom_components/tobibox/auswahl.py:179-181`). Sind mehrere da, alle (`auswahl.py:180`).
- Die Überraschung wird aus der Auswahl **nie** wegen Häkchen, Altersfilter oder Neu ausgeschlossen. Ausnahmen in `auswahl.py:200`, `:208`, `:225` (Häkchen), `:233` (Alter), `:244` (Neu).
- **Box:** Grund `immer` ist in `box/src/tobibox/auswahl.py:37` (`GRUENDE`) und `:39` (`UEBERSPRINGEN`, Stufen `immer` und `tobie` werden übersprungen, wenn sie nicht passen).
- **Kein Platz:** Passt schon die Überraschung nicht (`immer_passt_nicht`), bricht der Sync mit `kein_platz` ab (`box/src/tobibox/auswahl.py:515-516`, `box/src/tobibox/sync.py:1116-1117`).
- **Warten auf Bestätigung (Löschgrenze):** Die Ziele der Stufen `immer` und `tobie` werden trotzdem geholt (`box/src/tobibox/sync.py:1203`).
- **Ohne Auswahl** (Box ohne Auswahl): Die Box spiegelt alles (`box/src/tobibox/sync.py:367`), also auch die Überraschung.

### 4.2 Holen bleibt an die Netz-Regel gebunden

- „Immer in der Auswahl“ heißt nicht „immer geholt“. Die Netz-Regel gilt auch hier: `home` immer, `hotspot` nur am Lader oder über 50 %, `offline` nie (`box/src/tobibox/sync.py:10`, `:183`; `box/src/tobibox/syncregel.py`).

### 4.3 Design

- `docs/designs/auswahl-je-box.md:39` (Grund `immer`), `:82` (P4: „Die Überraschungs-Serie ist immer dabei“), `:95` (Stufe 1), `:182` (Beispiel), `:218` (Häkchen sinnlos), `:261` (Überspringen), `:364` (`kein_platz`), `:463` (O1).
- Nutzerdoku: `docs/betrieb/auswahl-je-box.md:15`, `:32`, `:52`.
- Trockenlauf/Platz: `docs/designs/auswahl-je-box.md:417`.

### 4.4 Ist sie „immer geholt“?

- Ja, wenn HA eine Auswahl schickt und die Überraschung darin ist (das ist der Normalfall, `auswahl.py:179-181`).
- Ob der Sync die Datei tatsächlich holt, hängt an der Netz-Regel (4.2) und an einem Platz (4.1).

---

## 5. HA-Seite: Texte, Panel, Dienste

### 5.1 Was Eltern sehen

- **Marke** „Überraschung“ in der Serienliste: `homeassistant/custom_components/tobibox/frontend/tobibox-panel.js:1261`.
- **Banner:**
  - „Es gibt noch keine Überraschungs-Serie. Die Box spielt sonst bei unbekannten Tobies einen Fehlerton.“ mit Knopf „Überraschungs-Serie anlegen“ (`tobibox-panel.js:1250-1251`, `:1626-1627`).
  - „Es gibt mehr als eine Überraschungs-Serie.“ (`:1252`, `:1628`).
  - „Die Überraschungs-Serie ist noch leer.“ (`:1253`, `:1629`).
- **Warnung beim Papierkorb** eines Tonies mit Zuordnung: „Die Box spielt bis zur Wiederherstellung die Überraschung.“ (`tobibox-panel.js:549`). Der Papierkorb-Befehl liefert den Status `ueberraschung` zurück (`media.py:1491`).
- **Meldung nach Papierkorb einer Folge** (`folge/delete`, nicht Verschieben; berichtigt nach `review_goldfisch_ha.md` OH1; `tobibox-panel.js:558`, alte Seite): „Tobie spielt jetzt die Überraschung, bis die Folge zurück ist.“
- **Fehlertexte:** `tobibox-panel.js:40` (`ziel_ungueltig`), `:49` (`ueberraschung_existiert`), `frontend/texte.js:100` (`ueberraschung_immer`), `:128`.
- **Übersetzungen:** `homeassistant/custom_components/tobibox/strings.json:136-140`, `:490`, `translations/de.json:136-140`, `:490`.
- **Fehlercodes:** `homeassistant/custom_components/tobibox/fehler.py:34` (`ueberraschung_existiert`, 409), `:65` (`ueberraschung_immer`, 409).

### 5.2 Was Eltern nicht sehen oder setzen können

- **Häkchen „Auf die Boxen“** ist bei der Überraschung ausgeblendet (`frontend/seiten/serie.js:312`, `:384`, `:567`); im Code erzwingt `media.py:1167-1173` `ueberraschung_immer`.
- **Zielwahl** (Verschieben, Zusammenführen): Nicht-Admins sehen die Überraschung nicht (`frontend/seiten/serie.js:231-240`, Kommentar „Vertrag 26“).
- **Online-Suche** schließt sie aus (`frontend/seiten/online.js:50`).
- **Technik-Serienliste** filtert sie aus (`frontend/seiten/technik.js:278`, `filter(s => s.typ !== 'ueberraschung')`).
- **Suche in der Zuordnung** filtert sie aus (`frontend/seiten/tobies.js:357`).
- **Lernmodus** nur für Admins (`frontend/seiten/tobies.js:13`).
- **Auswahl im Lernmodus-Ziel:** verboten (`lernmodus.py:163-168`).

### 5.3 Was Eltern setzen können

- Anlegen (einmal), umbenennen, in den Papierkorb legen. Für den Papierkorb gibt es im Code keine Sperre für den Typ `ueberraschung` (`media.py:1484-1491`: nur die Antwort trägt den Status). Ob die Oberfläche es verhindert, habe ich nicht geprüft.
- Folge in die Überraschung verschieben: nur Administratoren (`media.py:1508-1509`).

### 5.4 Dienste

- `serie_anlegen` mit `typ` (`services.py:218`, `services.yaml:84`).
- `serie/create` mit `typ` (`websocket_api.py:289`).
- `homeassistant/README.md:62`: Regel „immer (Überraschungs-Serie) vor tobie“ in der Auswahl.

---

## 6. Lernmodus und unbekannte Karten

### 6.1 Zwei Wege, wie HA einen neuen Tonie kennt

- **Weg A (Box meldet):** Die Box legt die unbekannte Kennung in `unknown.json` ab (`box/src/tobibox/outbox.py:25`, `:3`) und veröffentlicht sie retained auf `tobibox/<box>/unknown/<uid>` (`box/src/tobibox/ha.py:778-790`; `docs/protocol/mqtt-v1.md:677-701`, Abschnitt 4.1). HA nimmt die Kennung in „Neue Tobies“ auf (`homeassistant/custom_components/tobibox/hub.py:833-855`, `neue_kennung`; Ereignis `neue_tobies`).
- **Weg B (Lernmodus):** HA startet den Lernmodus mit Box und Ziel (Befehl `lernmodus/start`, Admin, `homeassistant/custom_components/tobibox/lernmodus.py:1-10`, `docs/protocol/mqtt-v1.md:580-590`). Die Box geht in `lernt` (`box/src/tobibox/learn.py:64-80`), 120 s Frist (`learn.py:20`). Der nächste aufgelegte Tonie wird gemeldet (`learn.py:96`, `Melden("gelernt")`).
- **Warteschlange „nächster neuer Tonie“:** HA merkt sich ein Ziel vorab. Meldet die Box danach eine unbekannte Kennung, ordnet HA sie selbst zu (`homeassistant/custom_components/tobibox/warteschlange.py:1-15`, `:201-222`; `hub.py:843`).

### 6.2 Muss der Tonie vorher auf die Box?

- **Ja.** Die Box liest die Kennung nur am Leser. HA kennt nur gemeldete Kennungen (`hub.py:833-855`). Die Warteschlange und der Lernmodus wirken erst, wenn die Box die Kennung meldet.
- **Eine Eingabe „Kennung von Hand“** (ohne Box) habe ich im Code nicht gefunden. Der Kommentar `tobibox-panel.js:1587` erwähnt sie, aber im `frontend/seiten/tobies.js` steht sie nicht (Abschnitt 9).

### 6.3 Was die Box spielt, solange die Kennung unbekannt ist

- Die Überraschung mit dem Ton `unbekannt` (Abschnitt 2 A).
- Im Lernmodus **nichts** außer dem Lernton (Abschnitt 2 A, `docs/protocol/core-interface.md:1146-1150`).
- Nach der Ablehnung durch HA: Überraschung wie beim ersten Auflegen (`core-interface.md:1193-1197`).

### 6.4 Ablauf für Eltern: neuer Tonie (Schritt für Schritt, aus Code und Doku)

1. **Tonie auflegen.** Die Box spielt „Diesen Tobie kenne ich noch nicht. Hier ist eine Überraschung.“ (`docs/betrieb/toene-liste.md:22`, `box/tools/make_sprache.py:63`), danach die Überraschung (`session.py:672-676`). Der Ring blinkt magenta, 1 s (`box/src/tobibox/led.py:41`, `:67`, `:217-219`).
2. **Kennung wird gemeldet.** Die Box schreibt `unknown.json` und veröffentlicht es, sobald sie mit HA verbunden ist (`mqtt-v1.md:677-701`). Es kann Tage dauern (`mqtt-v1.md:681`, „auch nach Tagen offline“).
3. **Eintrag in „Neue Tobies“.** Die Oberfläche zeigt „Neuer Tobie erkannt“ (`homeassistant/custom_components/tobibox/frontend/seiten/tobies.js:8`, Route `#neu-ziel-<kennung>`; Name, Zielwahl, „Das war ein Versehen“ = Verwerfen, `websocket_api.py:508`).
4. **Ziel wählen.** Ein Tap auf ein Ergebnis setzt `zuordnung/set` (`frontend/seiten/tobies.js:228-235`). Name ist optional (`docs/data-model.md:455`).
5. **Konfiguration vor Bestätigung.** HA veröffentlicht zuerst die Konfiguration, dann `ack` mit `grund="zugeordnet"` (`mqtt-v1.md:4.1`, Schritte 5 und 6). Die Box löscht den Eintrag erst nach dem `ack` (`box/src/tobibox/outbox.py:3`, `:145`).
6. **Tonie erneut auflegen.** Jetzt spielt die Box das Ziel. Liegt der Tonie während der Zuordnung schon auf der Box, startet das Ziel sofort (`session.py:1440-1478` `_konfig_figur`; Lernmodus-Fall: `docs/protocol/mqtt-v1.md`, Abschnitt 4.1, Schritt 5 und die Regeln unter „Ablauf aus Sicht der Box“).
7. **Ist das Ziel nicht auf der Box**, wartet die Box (W1) und holt es, sonst Rückfall auf die Überraschung (Abschnitt 2 C2).

### 6.5 Lernmodus-Ablauf (Weg B)

- HA-Aktion „Lernmodus starten“ (Box, Typ, Serie, Folge) (`mqtt-v1.md:580-590`).
- Box: `lernen_beginn` (`learn.py:79`).
- Nächster Tonie: `lernen_ende` (`learn.py:47`), Melden `gelernt` (`learn.py:96`). Die Sitzung wartet bis zu 10 s auf HA (`session.py:45`, `LERN_ANTWORT_FRIST_S`, `:857-870`). Keine Überraschung in dieser Zeit (`core-interface.md:1146-1150`).

### 6.6 Hinweis: „unbekannt“ hat zwei Bedeutungen

- `unbekannt` als Modus der Sitzung heißt: Der Leser ist ausgefallen (`session.py:80`, `Modus` Literal; Pause mit Grund `leser_unbekannt` bei `session.py:916` und `:1590`).
- Der Ring `LESER_UNTERBROCHEN` (gelb) ist für diesen Zustand (`led.py:46`, `:565-566`).
- Der magentafarbene Ring `UNBEKANNTE_KARTE` ist für den unbekannten Tonie (`led.py:41`, `:217-219`).

---

## 7. Töne und Ring, die an diese Fälle hängen

| Fall | Ton/Ring | Code |
|---|---|---|
| Unbekannter Tonie liegt auf | Ton `unbekannt` (Text „Diesen Tobie kenne ich noch nicht. Hier ist eine Überraschung.“) | `session.py:672-673`; `box/tools/make_sprache.py:63`; `box/sounds/unbekannt.wav`, `box/sounds/sprache/unbekannt.wav`; `docs/betrieb/toene-liste.md:22` |
| Unbekannter Tonie liegt auf (Ring) | Magenta blinkend, 1 s | `led.py:41`, `:67`, `:217-219`; `docs/designs/box-software.md:970`, `:985` |
| Ziel fehlt (Ziel-Phase) | Ton `holen` beim Warten (Abstand 10 s), Ring `laedt` | `session.py:69-77`, `:695-709` (`HOLEN_TON_ABSTAND_S` steht bei `session.py:75`); `box/sounds/sprache/README.md:18` |
| Umschalten aus der Überraschung | Ton `holen` | `session.py:1369-1374` |
| Fehlende Überraschung oder Fehler | Ton `fehler` (Text „Da ist etwas schiefgegangen.“) | `session.py:667-670`, `:757-759`; `docs/betrieb/toene-liste.md:27`; `box/sounds/fehler.wav` |
| Unter „stumm“ | Ton `unbekannt`, `holen`, `fehler` werden zu `hinweis` | `box/src/tobibox/core.py:44`, `:128-131`; `session.py:641-660`, `:659` |
| Gesperrter Tonie | kein eigener Ton, die Überraschung spielt | `session.py:605-607` |
| Lernmodus | Ton `lernen_beginn` / `lernen_ende` (nicht die Überraschung) | `learn.py:47`, `:79` |
| Hinweis unter „stumm“ beim Auflegen | Ton `hinweis` | `session.py:659`; `docs/betrieb/toene-liste.md:28` |

**Die Überraschungs-Hörspiel-Datei** ist kein Ton, sondern eine Folge `ton-01` (Beispiel `box/medien-beispiel/ueberraschung/ton-01.wav`; Test-Medien `box/medien-sprache/ueberraschung/ton-01.mp3`). Ihr Text „Überraschung! Das ist die Überraschungs-Serie.“ steht nur im Testmaterial (`box/tools/make_sprache.py:340`, `:341` Länge `UEBERRASCHUNG_MIN_S = 4.0` bei `:99`).

---

## 8. Tests

Anzahl „Treffer“: Zeilen mit `ueberraschung`, `Überraschung`, `serie_fehlt`, `folge_fehlt`, `ueberraschung_fehlt`. Testfunktionen: grob, gezählt mit `def test_` (ohne Gewähr).

### 8.1 Box, Einheiten (`box/tests/unit`)

| Datei | Treffer | Testfunktionen (ca.) | Thema |
|---|---|---|---|
| `test_session_medien.py` | 18 | 81 | W1: Warten, Rückfall, Umschalten (S3), Frist |
| `test_session.py` | 16 | 187 | Auflegen, unbekannt, serie_fehlt, Start |
| `test_session_lesezeichen.py` | 3 | 37 | Lesezeichen-Fälle |
| `test_session_lernwarten.py` | 4 | 50 | Lernmodus, Ablehnung |
| `test_session_restregel.py` | 4 | 28 | Restregel bei Überraschung |
| `test_library.py` | 30 | 48 | Status keine/mehrere/leer/ok, Laden |
| `test_selftest.py` | 6 | 15 | Prüfpunkt `medien` |
| `test_pointer.py` | 6 | 40 | Lesezeichen-Zeiger, fehlende Folgen |
| `test_auswahl.py` | 4 | 66 | Grund `immer` |
| `test_sync_auswahl.py` | 1 | — | `kein_platz` |
| `test_core.py`, `test_cli.py`, `test_sprache.py`, `test_audiodauer.py`, `test_eventlog.py` | 1 bis 4 | je ca. 10 bis 56 | Ton, CLI, Protokoll |

### 8.2 Box, CUJ (`box/tests/cuj`)

| Datei | Treffer | Testfunktionen (ca.) | CUJ |
|---|---|---|---|
| `test_cuj06_gesperrter_tonie.py` | 11 | 7 | CUJ 6, gesperrter Tonie und Überraschung |
| `test_cuj07a_unbekannte_figur.py` | 6 | 11 | CUJ 7a, unbekannter Tonie, `unknown.json`, Umschalten nach Zuordnung |
| `test_cuj07b_lernmodus.py` | 12 | 30 | CUJ 7b, Lernmodus (ohne HA) |
| `test_cuj07b_app.py` | 7 | 19 | CUJ 7b gegen die App |
| `test_cuj07_ha.py` | 9 | 20 | CUJ 7 mit HA |
| `test_cuj20_figur_beim_start.py` | 14 | 38 | CUJ 20, Start mit liegendem Tonie |
| `test_cuj01_folgen_tobie.py` | 4 | 9 | Folgen-Tobie, fehlende Folge |
| `test_cuj09b_konfig_neu.py` | 3 | 9 | Neue Konfiguration |
| `test_konflikte.py` | 2 | 22 | Konflikte |
| weitere CUJ (`test_cuj01_bekannte_figur`, `_folge_mit_tracks`, `_abheben`, `_resume`, `_nfc_karte`, `_figur_verrutscht`, `_leerlauf`, u. a.) | 1 bis 4 | je ca. 4 bis 38 | Randfälle |

### 8.3 Box, Integration und Fixtures

- `box/tests/integration/test_resume_gesperrt.py` (2), `test_toene_mpd.py` (5), `test_ton_abstand_mpd.py` (1), `test_sim_cli.py` (2), `test_gui.py` (1).
- `box/tests/conftest.py:75` (Fixture `UEB`), `:624-631` (Überraschungs-Serie, 2 s), `box/tests/fixtures/audio.py` (3), `box/tests/fixtures/dienst.py` (1), `box/tests/fixtures/stufe4.py` (2).

### 8.4 Home Assistant (`homeassistant/tests`)

| Datei | Treffer | Testfunktionen (ca.) | Thema |
|---|---|---|---|
| `test_media.py` | 8 | 41 | Anlegen, Häkchen-Verbot, Status |
| `test_auswahl.py` | 6 | 90 | Grund `immer`, Ausschluss |
| `test_websocket_api.py` | 8 | 40 | Befehl `serie/create`, Fehlercodes |
| `test_lernmodus.py` | 2 | 31 | Ziel-Verbot im Lernmodus |
| `test_warteschlange.py` | 3 | 56 | Warteschlange, unbekannte Kennung |
| `test_rechte_schutz.py` | 3 | 35 | Admin-Rechte (Verschieben in die Überraschung) |
| `test_bibliothek.py` | 1 | 43 | Bibliothek |
| `test_altersfilter.py` | 4 | 38 | Alter, Ausschluss |
| `test_eingang.py` | 3 | 73 | Eingang |
| `tests/frontend/serie.test.mjs` | 14 | — | Zielwahl, Häkchen |
| `tests/frontend/panel.test.mjs` | 5 | — | Panel-Texte |
| `tests/frontend/mock-hass.mjs` | 10 | — | Testdaten |
| `tests/frontend/tobies.test.mjs`, `technik.test.mjs`, `texte.test.mjs`, `online_suche.test.mjs` | 1 bis 3 | — | Randfälle |

Hinweis: Die Zahlen aus `def test_` sind grob. Asynchrone Tests (`async def test_`) habe ich mitgezählt, aber nicht jeden Testfall auf die Überraschung geprüft.

---

## 9. Offene Fakten und Widersprüche

1. **Veralteter Text: „gilt beim nächsten Auflegen“.** `docs/data-model.md:457` und `docs/data-model.md:1274-1276` (Punkt 14) beschreiben das alte Verhalten (Zuordnung wirkt erst beim nächsten Auflegen). Die neue Regel (Umschalten, S3) steht in `docs/protocol/core-interface.md:701-702`, `docs/designs/spielen-waehrend-sync.md:25`, `:326-327` und im Code (`session.py:1345-1375`). Die data-model-Stellen sind nicht nachgeführt.
2. **„Folge fehlt“ offen.** `docs/data-model.md:1319` (Punkt 25) sagt „von Tobias noch nicht bestätigt“. Der Code setzt es um (`session.py:234-235`, `:626`, `:752`).
3. **Zwei Wörter für denselben Status.** Box: `keine` (`library.py:189-196`). HA: `fehlt` (`media.py:1190-1195`, Panel `tobibox-panel.js:1250`). Der Code vergleicht nicht zwischen beiden, die Begriffe weichen aber ab.
4. **Zuordnung auf die Überraschung.** HA verbietet es (`hub.py:890`; `docs/protocol/ha-websocket-v1.md:110`; `docs/designs/ha-oberflaeche.md:909`, `:936`). Die Box prüft es nicht (`store.py:501-504`). `docs/data-model.md` sagt dazu nichts (Verbot nur für HA).
5. **Verschieben einer Folge in die Überraschung.** Admin darf es (`media.py:1508-1509`). Dokumentiert in `docs/designs/ha-oberflaeche.md:936` („Rev. 5, G23“). Die Folgen-Logik in der Box ist dann eine normale Serie.
6. **Mehrere Überraschungen.** HA schickt alle in die Auswahl (`auswahl.py:180`, `docs/designs/auswahl-je-box.md:82`). Die Box spielt keine (`session.py:294-297`). `data-model.md:794-797` sagt Fehlerton. Übereinstimmend, aber der Zustand „alle drauf, keine spielbar“ ist im Alltag möglich.
7. **Gehört.** Design sagt, eine kurze Überraschung im Rückfall kann in „Gehört“ landen (`spielen-waehrend-sync.md:366`). `docs/designs/gehoert.md` erwähnt die Überraschung nicht. Kein Filter im Code gefunden. Ob die Oberfläche sie zeigt: nicht geprüft.
8. **Folgen-Tobie ohne weiteren Track.** Code macht daraus `folge_fehlt` und spielt die Überraschung (`session.py:741-748`). Das Design (K3, `spielen-waehrend-sync.md:263-266`) nennt nur den Fall „Serie da, nur Lesezeichen-Folge oder -Track fehlt“ und sagt „kein S3“, ohne diesen Sonderfall zu erwähnen.
9. **Leere Serie ohne `soll`.** Code: `serie_leer`, Fehlerton, keine Überraschung (`session.py:470-478`, `:232`). Die Doku sagt nur, eine leere **Überraschung** gibt Fehlerton (`data-model.md:794-797`). Für eine normale leere Serie fand ich keine ausdrückliche Regel.
10. **Dienst-Neustart mit unbekanntem Tonie.** Code setzt die Überraschung als stilles Ziel (`session.py:641-656`). Der Hauptknopf spielt sie dann. Ob das so gewollt ist, steht nicht ausdrücklich in der Doku (`core-interface.md`, Dienst-Neustart `pausiert` nur allgemein).
11. **„Kennung von Hand“.** `tobibox-panel.js:1587` nennt die Eingabe. Im Code und in `tobies.js` fand ich keine solche Funktion (Abschnitt 6.2).
12. **Alte Begriffe.** „Überraschungs-Ordner“ in `docs/plan/uebergabe.md:84`, `:91` und `docs/plan/stueckliste-und-psp.md:265`, `:282`, `:286`, `:622`. Der Code kennt keinen Ordner dieses Namens mehr (nur `typ`).
13. **Name „unbekannt“ mehrfach belegt** (Abschnitt 6.6). Nicht falsch, aber leicht zu verwechseln.
14. **Ordnernamen in Beispielen** (`ueberraschung`) passen zur Beispiel-ID `e2a8b6d0c397` (`docs/betrieb/pi-installation.md:76`, `docs/designs/auswahl-je-box.md:182`). Die Doku sagt, die ID ist in der Beispiel-Serie anders (`pi-installation.md:83`). Das ist kein Widerspruch zur Regel „keine feste ID“, aber die ID taucht in Beispielen als fest auf.
15. **Stumm und Melden.** Der Code meldet einen unbekannten Tonie auch unter „stumm“ (`session.py:610`, vor der Stumm-Prüfung `:641`). Ob das die Doku so vorsieht, habe ich nicht gegen `core-interface.md` geprüft.
16. **HA-Anlegen mit `typ`.** Der Dienst und der Websocket-Befehl erlauben `typ` ohne Prüfung, ob schon eine Überraschung existiert, außer bei `serie_anlegen` (`media.py:1277-1278`). Nicht geprüft: Der Websocket-Pfad (`websocket_api.py:289`) ruft dieselbe Funktion auf.

---

## Was ohne Überraschung eine neue Antwort braucht

Jede Zeile ist eine Situation aus Abschnitt 2. Es steht nur, was heute davon betroffen ist. Lösungen stehen hier nicht.

1. **Unbekannte Kennung (A):** Ton `unbekannt`, magenta Ring, Meldung an HA (`unknown.json`), Start der Überraschung am Serien-Zeiger, Verhalten unter „stumm“ (Hinweis), Lernmodus-Ablehnung (zweites Auflegen mit Meldung). Betroffen: Ton, LED, Meldung, Zeiger.
2. **Gesperrter Tonie (B):** Start der Überraschung ohne Meldung, Übergang bei Entsperrung (`reader-v1.md:447-449`). Betroffen: Start, Übergang.
3. **Serie fehlt, Bibliothek noch nicht geladen (C1):** sofortige Überraschung ohne Warten, Warnung `serie_fehlt`. Betroffen: Start-Verhalten.
4. **Serie fehlt, Bibliothek da (C2):** Warten, Ring `laedt`, Rückfall nach Antwortfrist, Frist oder Ende. Betroffen: Rückfallpunkt, Frist, Warnung, Ton `holen`.
5. **Folge fehlt, Folgen-Tobie (D):** Warnung `folge_fehlt`, Rückfall, auch im Sonderfall „kein weiterer Track“ (`session.py:741-748`). Betroffen: Rückfallpunkt, Warnung.
6. **Lesezeichen-Folge oder -Track fehlt (E, F):** heute **keine** Überraschung, aber der Sonderfall unter D. Betroffen: nur der Sonderfall D.
7. **Umschalten aus der Überraschung (G, S3):** Ton `holen`, Zeiger der Überraschung wird gespeichert, Start des Ziels. Betroffen: Zeiger, Ton, Gehört-Sitzungen (Abschnitt 3.2).
8. **Start ohne Medien, keine, mehrere oder leere Überraschung (H, I):** Fehlerton `fehler`, Protokoll `ueberraschung_fehlt`, Zustand `pausiert`, Prüfpunkt `medien` (`selftest.py:58-60`), CLI-Ausgabe (`cli.py:262`). Betroffen: Start, Fehlerton, Prüfpunkt, Fehlermeldungen.
9. **Dienst-Neustart oder Start durch Strom mit unbekanntem Tonie (C, letzter Punkt):** Überraschung als stilles Ziel, `pausiert`, Hauptknopf spielt sie. Betroffen: Zustand nach Neustart.
10. **Stumm (Abschnitt 2 A und G):** Ziel still gesetzt (`session.py:798-814`), Hinweis statt Ton. Betroffen: Ton, Ziel nach dem Hauptknopf.
11. **Lernmodus (Abschnitt 6.5):** Ablehnung führt zur Überraschung und erneuter Meldung. Betroffen: Ablehnungspfad.
12. **Zuordnung lösen, Papierkorb eines Tonies (J, Abschnitt 5.1):** Tonie spielt danach die Überraschung, Hinweistexte in der Oberfläche. Betroffen: Hinweistexte, Zielverhalten.
13. **Auswahl je Box (Abschnitt 4):** Grund `immer` in MQTT und in der Auswahl-Stufe, `kein_platz` bei fehlendem Platz, Ausnahme von Häkchen, Alter und Neu, Befehl 67 (`ueberraschung_immer`). Betroffen: Auswahl, Sync, Platzrechnung, Fehlercode.
14. **HA-Oberfläche (Abschnitt 5):** Banner (fehlt, mehrere, leer), Anlegen-Knopf, Marke, Ausschluss bei Zielwahl, Suche, Technik-Liste, Häkchen, Lernmodus-Ziel, Verschieben nur für Admins. Betroffen: Anzeige, Auswahl der Ziele, Knöpfe.
15. **Dienste und Befehle (Abschnitt 5.4):** `serie_anlegen`, `serie/create` mit `typ`, Fehlercodes `ueberraschung_existiert` und `ueberraschung_immer`, Übersetzungen. Betroffen: Anlegen, Fehlermeldungen.
16. **Töne (Abschnitt 7):** `unbekannt`, `fehler` (Fehlerfall), `holen` (Umschalten und Warten), Sprach-Dateien `box/sounds/sprache/`. Betroffen: Töne, Sprachtexte, Ton-Zuordnung unter „stumm“.
17. **LED (Abschnitt 7):** magenta blinkender Ring für den unbekannten Tonie (`UNBEKANNTE_KARTE`). Betroffen: LED-Zustand.
18. **Gehört (Abschnitt 3.2):** Sitzungen der Überraschung. Betroffen: Auswertung, falls sie drin ist.
19. **Tests (Abschnitt 8):** die Dateien aus Abschnitt 8 mit Überraschungs-Fällen (Box rund 30 Dateien, HA rund 10 Dateien, Frontend-Tests). Betroffen: alle diese Tests.
