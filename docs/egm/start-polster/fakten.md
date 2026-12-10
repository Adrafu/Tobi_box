# Start mit Polster: Fakten aus dem Bestand

Stand 09.12. · gesammelt von einem Agenten (nur lesend), geprüft von der PL. Pfade relativ zum Repo, `B/` = `box/src/tobibox/`, `HA/` = `homeassistant/custom_components/tobibox/`.

## 1. Sitzung (Box)

- Takt: `_takt` (`B/session.py:1885`), alle 0,1 s (`B/app.py:90`, `TAKT_S`). Warten auf Medien läuft über `_medien_takt` (`session.py:1860-1882`).
  Fristen im Zustand: `medien_wartet_bis` (162), `medien_seit`, `holen_seit`, `letzte_datei`, `k3_seit`. Konstanten `session.py:75-88`
  (`MEDIEN_ANTWORT_FRIST_S` 5, `MEDIEN_VORGEMERKT_FRIST_S` 30, `MEDIEN_WARTEN_S` 120, `HOLEN_TON_ABSTAND_S` 10, `MEDIEN_NETZ_S` 600).
- Start nach dem Warten am Anfang: `BibliothekGeladen` → `_bibliothek` (1598) → `_start_nach_warten` (838). Entscheidend ist nur, ob der Start-Track da ist
  (`pointer.track_fehlt`, `_ziel_fehlt_art` 268-310). Eine Dauer spielt keine Rolle (K14).
- Warten mitten in der Folge (W1-S4): `_folge_zu_ende` (1261), Zweig `teil` ab 1282. Fehlt der nächste Track und wird geholt, folgt in 1306
  `_warten_am_ende(..., ton=True, frist=False, pausieren=True)`. `_warten_am_ende` (598-620) spielt `TonSpielen("holen")` (612-614) und setzt
  `holen_ton_zuletzt` (616). Dasselbe gilt für eine fehlende nächste Folge (1310, 1469).
- Weiter nach dem Warten am Ende: `_warten_am_ende_bereit` (892) prüft nur `track_fehlt(z.track)`, dann `_start(..., auto=True)`.
- Ring: `wartet_medien(z)` (200) ist wahr bei Warten auf Medien **und** laufendem Holen. Der Ton kommt zusätzlich alle 10 s aus `_holen_laeuft_warten` (822-828).

## 2. Dauer eines Tracks

- `Serie.dauern` je Track parallel zu `tracks` (`B/events.py:51`). Gefüllt in `library._dauern` (`B/library.py:281-303`), fehlende Tracks mit `None`.
- Neue Tracks misst `audiodauer.dauer_s` (nur Kopfdaten, Standardbibliothek; ohne Xing-Kopf bis 256 KB gelesen), zwischengespeichert in `var/dauern.json`.
- Beim Teilladen (`B/app.py:972`) ist die Dauer eines eben angekommenen Tracks **vor** `BibliothekGeladen` bekannt. Das Teilladen ist gedrosselt
  (`TEILLADEN_ABSTAND_S`, `app.py:135`). Eine gemessene Zeit für das Lesen der Dauer gibt es nicht.
- Bei VBR ohne Kopf ist die Dauer eine Schätzung (`audiodauer.py:8`).

## 3. Gekürzte Liste

- `session._abspielen_ort` (463-486): Solange geholt wird, schneidet die Sitzung die Track-Liste vor dem ersten fehlenden Track ab (`gekuerzt=True`).
  Der Player meldet am Ende `FolgeZuEnde(teil=True)`. Das ist die Stelle, an der sich das Polster ab der Startstelle berechnen lässt.

## 4. Box-Kopie in HA

- Grenze `BOXKOPIE_AB_BYTES = 20 * 1000**2` (`HA/const.py:348`), auch in `ha-websocket-v1.md` als „20 MB“.
- Kandidat: `HA/boxkopie.py:762-777` (`_ist_kandidat`): Folgen-Objekt mit `art == "datei"`, Endung mp3, Größe ab der Grenze. **Ordner-Folgen sind
  ausgeschlossen** (`art != "datei"`, 768). Ein `BoxAuftrag` hat genau eine Quelldatei. Ob das Folgen-Objekt (`media.py:1243ff`) Größen je Track kennt,
  ist nicht geprüft.
- Bau (`HA/boxkopie.py:312-445`): `ffprobe` → nur mp3 → CBR-Prüfung → Bitrate (neu kodieren mit 128 kbit/s, Mono-Wert, oder Copy-Zweig bis etwa 160 kbit/s)
  → `silencedetect`, wenn nötig → `plane_schnitte` (`HA/boxkopie_plan.py:309`) → **ein** ffmpeg-Lauf `-f segment` → `ffprobe` je Stück → Prüfung →
  Ablage `.box/<folge>@<kennung>/`, `stuecke.json` zuletzt (ab 448).
- Bauzeit: etwa 1,5 min je 30 min Hörspiel (Abnahme S3), eine Datei zugleich, `nice 10`. Zeitgrenzen je Schritt aus der Dauer (`const.py:377-378`).
- Zur Box: `kopien` je Auswahl-Eintrag (`mqtt-v1.md` 3.9), gebündelt höchstens alle 15 min, Gebrauchtes sofort (`boxkopie_plan.py:573`).
- Kontingent für `.box`: `BOXKOPIE_KONTINGENT_BYTES` 30 GB (`schneller-start.md` 4.1).

## 5. Stellen, die „Original = eine Datei“ annehmen

- `B/library.py:410`: Eine Kopie wird für eine Ordner-Folge **nie** gelesen (`f not in ordner_tracks`). Dazu `:412` (`start_s`) und `:424-426` (`kopie_art`, Kapitel).
- `B/pointer.py:150-157` (`uebertrage_zeiger`): Übertrag nur von Track 0 mit Position ab `start_s[1]`; Rückweg nur bei genau einem Track im Original.
- `B/sync.py:1398-1405`, `1543-1603` (`_ziel_kopie_start`): Start-Stück aus `stueck_am_zeiger(start_s, lesezeichen_track, lesezeichen_position_s)` (1580),
  also Sekunden in einer einzigen Datei.
- `session._fassung` (355), `_uebertragen` (362), `_fassung_halten` (1571-1593).
- HA: `stuecke.json` `quelle` beschreibt **eine** Datei (Größe, mtime, Dauer); „Original veraltet“ vergleicht `stat` einer Datei (`HA/media.py:940`);
  `medieninfo.boxkopie`, `folge_weg`, `anstossen`, `serie_weg` (`HA/media.py:1447-1886`).
- `docs/designs/schneller-start.md` 1: „Ordner-Folgen und kurze Einzeldateien bleiben, wie sie sind.“

## 6. Betroffene Verträge

- `core-interface.md`: 3.8 `Serie` (`kopie_art`, `start_s`, `tracks`, `dauern`, `fehlende_tracks`), 6.3 Zeiger und Übertrag, Sitzungstabelle und
  9 Punkt 16 (W1), 4 `ZustandMelden.wartet_medien`.
- `mqtt-v1.md` 3.9 `kopien` (gilt dann auch für Ordner-Folgen), `bytes`.
- `data-model.md` 5 `stuecke.json` (`quelle` bei Ordner-Folgen, neue Kopie-Art), 5a Store `boxkopie`, 3 `resume.json` (Übertrag), Abgrenzung `var/teilfolgen.json`.
- `ha-websocket-v1.md` (Grenze 20 MB, Folgen-Objekt).

## F3a Platz (gemessen 10.12. an Box 1, `messung_erste_tracks.py --f3a`, nur Lesen)

| Größe | Wert |
|---|---|
| Kandidaten (alle Tracks mp3, ein Track ab 10 MB) | 403 Ordner-Folgen, 95 Einzeldateien |
| Originalgröße der Kandidaten, ganze Folge | 65,74 GB |
| davon nur Tracks ab 10 MB | 46,05 GB |
| alle Audio-Dateien auf dem NAS (ohne `.box`) | 94,54 GB |
| vorhandene Box-Kopien (`.box`) | 89 Folgen, 1034 Dateien, 5,33 GB |

Einordnung der PL: Die Messung zählt Bytes der Originale, nicht Dauern. Kopien entstehen mit höchstens 128 kbit/s (`BOXKOPIE_KBIT`), bis 160 kbit/s wird nur geschnitten (`BOXKOPIE_NUR_SCHNEIDEN_KBIT`), also ungefähr so groß wie das Original. Die 65,74 GB sind darum die obere Grenze für die Ordner-Kopien; mit den vorhandenen Kopien zusammen höchstens etwa 71 GB. Das heutige Kontingent von 30 GB (`BOXKOPIE_KONTINGENT_BYTES`) reicht nicht für den ganzen Bestand. Vorschlag PL: 75 GB, dann 100 GB wie die Hörkopien. **Entscheidung Tobias 10.12.: 500 GB** (der NAS hat genug Platz; die Grenze ist nur eine Sicherung gegen einen Fehler, der den NAS vollschreibt). Die Konstante in `ha/const.py` ändert P2. F3b (Bauzeit) steht aus.
