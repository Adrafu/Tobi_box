# Schneller Start: Fakten aus dem Stand des Repos

Stand 07.12. · Faktensammlung (kein Entwurf) zu `concepts_brief.md` · Nur gelesen, nichts geändert.
Verweise: `Pfad:Zeile`. Was nicht gefunden wurde, steht ausdrücklich als „nicht gefunden“.
Kurzformen: `dm` = `docs/data-model.md`, `ci` = `docs/protocol/core-interface.md`, `mqtt` = `docs/protocol/mqtt-v1.md`,
`ws` = `docs/protocol/ha-websocket-v1.md`, `bs` = `docs/designs/box-software.md`, `w1` = `docs/designs/spielen-waehrend-sync.md`,
`box/` = `box/src/tobibox/`, `ha/` = `homeassistant/custom_components/tobibox/`.

---

## A. Folge-Modell

1. **Was eine Folge ist.**
   - Eine Folge ist entweder **eine Audiodatei** im Serien-Ordner oder ein **Unterordner mit mehreren Tracks** (`dm:721`, Entscheidung F, 05.11.).
     Die Tracks sind die Dateien direkt im Unterordner, keine tiefere Verschachtelung (`dm:721`, `dm:741`).
   - Der **Name der Folge** ist bei einer Datei der **Dateiname mit Endung** (`dm:707`: „Dateiname (Folge aus einer Datei) oder Ordnername“;
     Beispiel `"folge-01.mp3"` in `dm:827`), bei einem Ordner der Ordnername. `resume.json` speichert denselben Namen (`dm:575`).
   - `serie.json` enthält nur die **Namen der Folgen** in Reihenfolge (`folgen`, `dm:707`). **Die Tracks eines Folgen-Ordners stehen nicht
     in `serie.json`**, die Box liest sie aus dem Ordner (`dm:707`; Beispiel `dm:838-852`). Weitere Felder zur Folge: `folgen_info.<Name>`
     (`anzeige`, `nummer`, `datum`, `eingang_am`, `pruefen`; nur HA schreibt, Box ignoriert, `dm:714`, `dm:786-790`).
   - **Wo die Box entscheidet:** `box/library.py:_serie_aus_ordner`. Mit `serie.json`: steht der Name aus `folgen` als **Datei** im Ordner
     (`if f in dateien`), ist es eine Datei-Folge mit genau einem Track `(f,)` (`box/library.py:374-376`). Sonst, wenn es einen Unterordner mit Tracks
     gibt, eine Ordner-Folge (`box/library.py:377-380`). **Die Datei hat Vorrang** vor dem Ordner. Ohne `serie.json`: natürliche Sortierung aus
     Dateien plus Ordnern (`box/library.py:350-361`). Der Typ `Serie` (`tracks`, `dauern`, `soll`, `fehlende_tracks`): `box/events.py:34-71`, `ci:320`.
   - **Wo der Sync entscheidet:** `box/sync.py:zerlege_folgen` (`box/sync.py:278-295`): Audiodatei direkt im Serien-Ordner = Datei-Folge,
     Unterordner mit Audio = Ordner-Folge, Tracks nach `library.audio_tracks`.
   - **HA:** `ha/media.py:liste_auf_platte` (`ha/media.py:346-363`): jede Audiodatei und **jeder Unterordner mit mindestens einem Track** (ohne Punkt am
     Anfang) zählt als Folge-Name; das Folge-Objekt trägt `art` (Datei oder Ordner), `tracks`, `groesse_bytes` (`ha/media.py:774-804`).
     Ein Ordner mit `.` am Anfang wird von HA und von der Box-Bibliothek nicht als Folge gelesen (`ha/media.py:354`; `box/library.py:93`, `box/library.py:187-194`).
2. **Sortierung der Tracks im Ordner.** Natürliche Sortierung nach Dateiname: Ziffernblöcke als Zahlen, Textblöcke ohne Groß/Klein, am Ende der rohe
   Byte-String (`dm:754-779`). Code: `box/library.py:64-91` (`natuerlicher_schluessel`, `sortiere_natuerlich`), `audio_tracks` (`box/library.py:122-127`).
   Box und HA benutzen dieselbe Regel (`dm:754`). Die Reihenfolge der **Folgen** einer Serie gibt `serie.json` vor (`dm:723-735`).

## B. Zeiger, Lesezeichen, Tasten

3. **Zeiger-Format auf der Box** (`resume.json`, nur Box, nie synchronisiert; `dm:564-566`).
   Ein Zeiger ist **(Folge, Track, Position)** (`dm:566`). Felder: `folge` (Name), `index` (Platz in der Serie, nur Hinweis), `track` (ab 0),
   `position_s` (Sekunden **im Track**, ohne den 3-s-Rücksprung, abgerundet auf 0,1 s), `zaehler`, `benutzt_am` (`dm:573-585`).
   **Serien-Zeiger** (ein Zeiger je Serie) und **Folgen-Zeiger** (je Serie und Folge) (`dm:566-567`).
   Bei einer Datei-Folge ist `track` immer 0 (`dm:577`). Typ im Kern: `box/events.py:90-101`. Speichergründe: `box/events.py:695-697`.
   Lesezeichen-Ablauf (Entscheidung N): nach `lesezeichen_tage` beginnt die Folge von vorn (`ci:638-644`). Rücksprung beim Abspielen:
   `box/pointer.py:97-99` (`RUECKSPRUNG_S` = 3 s, `box/pointer.py:22`).
4. **Was die Box an HA meldet (MQTT-Status).** `folge` = `{"name", "track"}` (`mqtt:188`; Code `box/status.py:156`). **`position_s` und die Folgendauer stehen
   nicht im Status.** Nur im Ereignis `gespielt` (Sitzungen): `folge` (Name), `folge_dauer_s` (optional), `gehoert_s` (Hörzeit) (`mqtt:355-365`).
   `folge_dauer_s` ist die Summe der Track-Dauern aus der Bibliothek, `None` bei unbekannter Dauer (`box/app.py:617-626`); HA nimmt bei Bedarf
   lieber den Wert aus der Medieninfo (`mqtt:359`, `mqtt:805`). Die Position selbst (`PlayerPosition`) ist **relativ zum Track** (`box/events.py:98`).
5. **Hörstellen und „Gehört“ in HA.**
   - **Hörstellen** (`tobibox.hoerstellen`, je Benutzer): `{"<user>": {"<serie>": {"zeit", "folge", "folgen": {"<Name>": {"p", "d", "t", "fertig", "track"}}}}}`
     (`ha/hoerstelle.py:6`). `p` = Position **im Track**, `d` = Dauer, `track` nur bei Ordner-Folgen (`ha/hoerstelle.py:43-54`, `ws:1481`,
     `ws:1496`). Für Ordner-Folgen rechnet HA mit `spuren_s` auf die ganze Folge um (`ha/hoerstelle.py:207-216`).
   - **Verbindung zum Lesezeichen der Box: keine.** „Die Hörstelle der Box (`resume.json`) ist ein anderes System und wird hier nie berührt“
     (`ha/hoerstelle.py:10`; ebenso `ws:264` zur Hörstelle). Nichts in HA liest den Zeiger der Box (der Status enthält keine Position, siehe 4).
   - **Gehört** (`gehoert.sqlite`, `dm:1076-1134`): je **Sitzung** Serie, Folge (Name), `folge_dauer_s`, `gehoert_s`, `fertig` usw. Schlüssel
     `(quelle, sitzung)` (`dm:1090-1092`); Quelle `box:<box>` oder `benutzer:<id>` (`dm:1086`). Gezählt wird Hörzeit aus dem **Zuwachs der Position**
     (`box/gehoert.py:12-14`), nicht die Position selbst. „fertig“ = Sitzung endet am Folgenende und die Hörzeit seit dem letzten „fertig“ ist mindestens
     **80 %** der Folgendauer (ohne Dauer: 60 s) (`ws:3277`, `ws:3310`). Track-Wechsel beenden keine Sitzung (`box/gehoert.py:22`).
     Verschieben und Zusammenführen schreiben `serie` und `folge` in `gehoert.sqlite` mit (`dm:1126`), Umbenennen ändert nichts.
6. **Tasten Vor / Zurück heute** (`bs:365-371` F6; `ci:268-269`; `ci:1424-1436`; `ci:1411` Punkt 12):
   - **Vor (`Weiter`):** nächster **Track** derselben Folge. Beim letzten Track: Ziel `serie` -> erster Track der **nächsten Folge** (zyklisch, nach der letzten
     wieder die erste, bei nur einer Folge also dieselbe von vorn); Ziel `folge` -> nur Hinweiston, nichts ändert sich (`ci:1429-1432`;
     Code `box/pointer.py:232-250`, `box/session.py:1427`). Bei einer **Datei-Folge** (ein Track) ist „Vor“ also gleich „nächste Folge“ bzw. Hinweiston.
   - **Zurück (`Zurueck`):** ist die zuletzt gemeldete Position im Track **kleiner als 3,0 s** (`ZURUECK_NEU_S`) **und** gibt es einen vorigen Track: voriger
     Track von vorn; sonst der **aktuelle Track von vorn** (auch im ersten Track) (`ci:1433-1436`; `box/pointer.py:253-258`; `box/pointer.py:23`;
     `box/session.py:1439`). **Nie ein Sprung in die vorige Folge** (`ci:1929-1932`, Punkt 24). Bei einer Datei-Folge startet Zurück die Datei neu.
   - Position nach dem Sprung ist immer 0; Speichergrund `trackwechsel` bzw. `folgenende` (`ci:1425-1428`; `box/pointer.py:222-229`).
   - In `beendet`: Vor = wie Hauptknopf kurz; Zurück spielt die eben beendete Folge neu ab Track 0 (`ci:1437-1445`; `box/session.py:1447`).
   - Ein Track, der noch fehlt (Teilfolge), wird bei Vor übersprungen; wird die Serie geholt, wartet die Sitzung darauf (S4) (`box/pointer.py:240-247`, `box/session.py:1429-1437`).
7. **Regeln mit Dauer: „Rest < 15 s = fertig“ (Entscheidung I, 09.11.)** (`ci:609-642`, Punkt 30 `ci:1960-1968`).
   - Gilt beim Auflegen, beim Hauptknopf kurz in `pausiert` und nach Dienst-Neustart (`ci:609-612`). Rest = **Dauer der ganzen Folge (Summe aller Tracks)
     minus (Dauer der Tracks vor `track` plus `position_s`)**, gemessen am gespeicherten Zeiger vor dem Rücksprung; `Rest < 15 s` gilt als fertig
     (`ci:614-616`; Konstanten `box/session.py:67`, `box/session.py:69`, `box/session.py:71`; Code `box/session.py:355-395`).
     Folgen-Zeiger: von vorn; Serien-Zeiger: nächste Folge von vorn (`ci:617-622`).
   - **Ausnahmen:** Folgen unter 60 s (`REST_REGEL_MIN_FOLGE_S`) und Folgen mit **unbekannter Dauer eines Tracks**; ebenso Position mehr als 2 s hinter der Trackdauer
     (`REST_TOLERANZ_S`) (`ci:623-640`; `box/session.py:370-386`). **Teilfolge** (Track fehlt noch): keine Restregel (`box/session.py:368-369`).
   - **Dauer-Quelle:** `Serie.dauern` aus den Kopfdaten (`box/audiodauer.py`: mp3, wav, m4a/m4b, flac; mp3 mit wechselnder Bitrate ohne Xing-Kopf = `None`,
     `ci:635-637`). **Zwischenspeicher `var/dauern.json`** (B14): je Track `[Größe, st_mtime_ns, Dauer|null]`, Treffer, wenn Größe und Änderungszeit
     stimmen; reiner Zwischenspeicher (`box/dauerspeicher.py:1-12`; `dm:306`; Verwendung `box/library.py:275-297`). Bei Teilfolgen werden fehlende Tracks nicht geöffnet,
     ihre Dauer ist `None` (`box/library.py:279-281`).
   - Auswirkung auf „Gehört“: `folge_dauer_s` ist `None`, solange eine Folge nicht vollständig ist (`box/app.py:617-626`).

## C. Wiedergabe

8. **MPD, Lückenlosigkeit, Warteschlange.**
   - **Warteschlange = alle Tracks der aktuellen Folge und nur diese**; MPD stoppt nach dem letzten Track, `repeat`, `single`, `consume` aus
     (`box/player.py:3-6`, `box/player.py:398-405`). `Abspielen` leert die Warteschlange, hängt **alle vorhandenen Tracks** der Folge an (`add`) und springt per
     `seek` auf Track und Position (`box/player.py:407-448`). Ein fehlender Track wird übersprungen (`datei_fehlt`) (`box/player.py:419-424`).
     MPD wechselt selbst zum nächsten Track; `player` meldet `TrackWechsel`, nach dem letzten `FolgeZuEnde` (`bs:354-358`, `bs:1388-1391`).
   - **Lückenlosigkeit:** Als Anforderung steht „Tracks spielen ohne Pause“ (`bs:354`, `bs:1388`, `bs:2551`). In `deploy/pi/mpd.conf` gibt es **keine**
     Einstellung zu `gapless`, `crossfade` oder `mixramp` (nur `audio_buffer_size 1024`, `buffer_time 100000`, `replaygain "track"`; `deploy/pi/mpd.conf:26-45`);
     es gilt die MPD-Vorgabe. Eine **Messung der Lückenlosigkeit auf dem Pi für mp3-Tracks: nicht gefunden.** (Im Brief steht „MPD lückenlos“ als Annahme, `concepts_brief.md:76`.)
   - Decoder auf dem Pi: mp3 (mad, mpg123), aac (faad), m4a/m4b/mp4 **nur über ffmpeg** (`deploy/pi/mpd.conf:51-54`).
   - **ReplayGain:** `replaygain "track"`, `replaygain_missing_preamp -6` (`deploy/pi/mpd.conf:41-45`). Die Lautheit schreibt `rsgain` auf dem NAS in neue
     Dateien (`bs:289-296`); der Sync verändert nie Tags (`box/sync.py:34-36`). Eine Datei ohne RG-Tag spielt also **6 dB leiser** als eine mit Tag.

## D. Sync und Holen

9. **Quelle, Pfade, Auswahl, Ziel-Phase.**
   - **Ein** rsync-Ziel: `rsync://<Konto>@<host>:<port>/<modul>/<pfad>/` (`box/sync.py:1590-1594`; Felder `host`, `port`, `modul`, `pfad`: `box/config.py:100-103`).
     Am QNAP gibt es keine eigenen Module: Modul = Freigabe `tobibox`, `pfad = "medien"`; die Box holt von `…/tobibox/medien/` (`docs/betrieb/tailscale-nas.md:52`;
     `box/config/tobibox.mac.example.toml:54-60`). Auf der Freigabe liegen daneben `export/`, `releases/`, `eingang/` und `hoerkopien/`
     (`docs/betrieb/tailscale-nas.md:57-58`, `dm:1065-1067`). **Die Box erreicht nur den Teilbaum `medien/`**; `hoerkopien/` liegt „außerhalb des rsync-Moduls“ (`dm:1067`).
   - **Ausschlüsse** an jeder Tiefe: `@*`, `._*`, `.@__*`, `#recycle`, `$RECYCLE.BIN`, `.DS_Store`, `Thumbs.db`, `desktop.ini`, `cover*.jpg`, `cover*.png`, `folder.jpg`
     (`box/sync.py:131-143`); am Anfang der Quelle `/_upload`, `/_papierkorb`, `/eingang` (`box/sync.py:144-148`). Ein Ordner mit `.` am Anfang wird **nicht** vom Sync
     ausgenommen (nur `._*`); die Bibliothek liest ihn aber nicht (`box/library.py:93`).
   - **Was geholt wird (Auswahl je Box):** HA schickt `tobibox/auswahl` (retained): Liste von Einträgen, Reihenfolge = Vorrang (`mqtt:592-624`). Die Box macht daraus **eine
     Filterdatei** `var/auswahl.filter`: je Serien-Ordner `+ /<ordner>/` und entweder `+ /<ordner>/***` (ganze Serie) oder `+ /<ordner>/serie.json` plus je Folge
     `+ /<ordner>/<folge>` und `+ /<ordner>/<folge>/***`, am Ende `- *` (`box/auswahl.py:616-642`). Ohne je gesehene Auswahl spiegelt die Box alles unter `medien/` (P7)
     (`box/sync.py:30-31`).
   - **Ziel-Phase (W1):** Beim Auflegen eines Tobies, dessen Hörspiel fehlt, holt `_ziel_phase` **zuerst nur dieses Hörspiel** (`box/sync.py:37-42`, `box/sync.py:1236-1260`).
     Schritte (`box/sync.py:1263-1385`): Z0 `--list-only` des Ordners, Z1 `serie.json`, dann:
     - **Datei-Folge: ein Schritt für die ganze Datei** (`box/sync.py:1350-1352`). Spielbar erst, wenn sie ganz da ist (rsync legt sie erst fertig an ihren Platz, `box/sync.py:15-19`,
       `w1:151`). Das ist das Problem aus dem Brief.
     - **Ordner-Folge:** je ein eigener rsync-Schritt für den **Start-Track** (Lesezeichen-Track `s`) und die **zwei folgenden** (`ZIEL_TRACKS_EINZELN = 3`, `box/sync.py:118`,
       `box/sync.py:1355-1365`), dann ein Schritt für den Rest der Folge, dann die nächsten **drei** fehlenden Folgen der Serie einzeln (`ZIEL_FOLGEN_EINZELN = 3`,
       `box/sync.py:120`), dann alles übrige. Reihenfolge der Tracks: natürlich, **nicht** die von rsync (`w1:135-137`, `w1:158-160`). Bekannte Grenze: Namen ohne führende Null
       (`1.mp3` … `100.mp3`) kommen nach den ersten drei in Byte-Reihenfolge (`w1:158-160`).
     - Jeder Schritt hat eine eigene Filterdatei `var/ziel.filter`, ohne `--delete` (`box/sync.py:1230-1233`, `box/sync.py:1404`).
   - **„Erster Track ist da, spiel los“:** Während eines Schritts prüft der Sync **alle 2 s** (`ZIEL_PRUEFEN_S`, `box/sync.py:116`) per `stat`, welche Soll-Dateien im Medienordner liegen,
     und meldet neue über `bei_datei_da` (`box/sync.py:1437-1451`). `app._datei_da` merkt den Ordner vor (`box/app.py:900-906`); `_teil_lauf` liest ihn per `library.lade_teil` neu, **höchstens einmal je
     5 s, das erste nach einem Warten sofort** (`box/app.py:113`, `box/app.py:908-927`), sagt MPD `update` für den Ordner und veröffentlicht `BibliothekGeladen` (`box/app.py:929-947`).
     Die Sitzung im Warten startet dann (W1-S4, `w1:28`, `w1:56`, `bs:1541`). Der Log-Name ist `teil_geladen` (`box/app.py:947`).
   - **Teilfolgen:** `var/teilfolgen.json` hält die **Soll-Liste** der Tracks einer Ordner-Folge, die noch nicht ganz da ist (`dm:326-335`; `box/library.py:225-263`). Für eine Teilfolge ist
     `Serie.tracks[folge]` die Soll-Liste, `fehlende_tracks[folge]` die fehlenden (`ci:320`, `box/library.py:335-345`). Die Soll-Liste kommt aus Z0, also aus den **Namen auf dem NAS**; ein
     Eintrag fällt weg, sobald alle Tracks da sind (`dm:333-334`). **Dieser Mechanismus gilt nur für Ordner-Folgen** (`box/sync.py:1293-1300`, `box/sync.py:1323-1334`).
   - **Setzt eine Ziel-Phase eine Auswahl voraus?** Ja: ohne Ordner oder ohne gespeicherte Auswahl gibt es keine Ziel-Phase, der Lauf bleibt „wie heute“ (`box/sync.py:1241-1247`).
10. **Gibt es einen Weg, dass HA der Box einen anderen Dateisatz gibt als das Original?** **Nein, nicht gefunden.**
    - Die Auswahl nennt nur `serie`, `ordner` (Name auf dem NAS), `grund`, `bytes` (nur Anzeige) und bei Folgen-Zielen `folgen` = **Dateinamen auf dem NAS**; beide sind „Dateinamen, keine Muster“
      (`mqtt:631`, `dm:792`). Es gibt keine Ausschluss-, Ersetzungs- oder Umbenennungsregel. Die Box vergleicht die Namen unverändert mit dem NAS und der SD-Karte (`mqtt:631`).
    - Die festen Ausschlüsse (Cover, Systemdateien, `_upload`/`_papierkorb`/`eingang`) sind in `sync.py` eingebaut (`box/sync.py:131-148`), nicht von HA steuerbar.
    - Der Sync läuft **nur lesend** und mit festem Quellpfad; `pruefe_nur_lesend` verbietet schreibende Optionen (`box/sync.py:194-218`).

## E. Seite von Home Assistant

11. **Hörkopien-Pipeline** (`ha/hoerkopie.py`; Vertrag `dm:1065-1067`, `ws:3197-3206`, Design `docs/designs/ha-oberflaeche.md:1188-1215`).
    - **Wofür sie heute da ist:** Browser-Wiedergabe („Reinhören“) von Formaten, die nicht jeder Browser spielt. **`mp3` und `aac` bekommen keine Hörkopie, das Original wird gespielt**
      (`ha/hoerkopie.py:63`, `ha/hoerkopie.py:78-81`; `ws:3200`). Die 89 langen Einzeldateien sind mp3; die bestehende Pipeline würde sie also **nie** anfassen. Eine Box-Kopie ist eine neue Art Auftrag.
    - **Wer löst aus:** (a) neu Einsortiertes sofort im Hintergrund (`hub.hoerkopie.neu_einsortiert`, `ha/eingang.py:1329`, `ha/hoerkopie.py:601-626`); (b) der Bestand erst beim ersten Reinhören
      (`audio/bereit` -> `anfordern`, `ha/audio.py:259`, `ha/hoerkopie.py:538-578`); (c) Befehl 45 `hoerkopie/neu_erzeugen` (`ha/hoerkopie.py:644-684`). **Kein Hintergrundlauf über den Bestand** (`ws:3200`).
    - **Ablauf:** eine Schlange im Arbeitsspeicher, **eine Datei zugleich** (`HOERKOPIE_PARALLEL = 1`, `ha/const.py:336`, `ha/hoerkopie.py:699-736`), jeder Auftrag über
      `hass.async_add_executor_job(erzeuge_kopie, …)` (`ha/hoerkopie.py:707-710`). Schlange höchstens 20 Dateien und 50 GB Quelle (`ha/const.py:332-333`).
    - **ffmpeg-Aufruf** (`ha/hoerkopie.py:113-147`): `-nostdin -v error -protocol_whitelist file -f <Format der Endung> -i file:<Pfad> -map 0:a:0 -vn -ac 2 -map_metadata -1 -t <Dauer+5> -fs <Grenze> -c:a aac -b:a 96k
      -movflags +faststart -f mp4 file:<Ziel>.part`, danach `os.replace` (`ha/hoerkopie.py:289-310`). Kindprozess mit `RLIMIT_AS` 2 GiB und `nice 10` (`ha/hoerkopie.py:219-227`, `ha/const.py:338-340`), **feste Zeitgrenze
      5400 s je Datei** (`ha/const.py:323`, `ha/hoerkopie.py:230-253`), Dauerdeckel 48 h (`ha/const.py:307`), Plausibilitätsprüfung Größe zu Dauer (`ha/hoerkopie.py:150-154`), Kontingent des Ordners 100 GB (`ha/const.py:334`).
    - **Ablage:** `hoerkopien/<serie_id>/<kennung>.m4a` neben `medien/` auf der NAS-Freigabe; `kennung` = erste 16 Zeichen `sha1(folge|track|größe|Änderungszeit)` (`dm:1067`, `ha/hoerkopie.py:84-86`).
      Zwischendateien `*.part`, beim Start gelöscht (`ha/hoerkopie.py:326-350`).
    - **Zustand:** im Store `tobibox.medieninfo`, je Track `{"zustand": "fertig"|"fehler", "kennung", "zeit", "grund"}` (`ha/hoerkopie.py:11-12`, `ha/medieninfo.py:163-217`); `wartet` nur im Arbeitsspeicher.
      Dokumentiert als `hoerkopie` mit `nicht_angelegt`/`wartet`/`fertig`/`fehler` (`dm:853-866`). **Ein Versuch je Datei und Start der Integration** (`ha/hoerkopie.py:12`, `ha/hoerkopie.py:566-568`).
    - **Reaktion auf Änderung des Originals:** Die Kennung enthält Größe und Änderungszeit; ändert sie sich, gilt die alte Kopie nicht mehr (`loesche_hoerkopie`) und eine neue wird bei Bedarf gebaut
      (`ha/hoerkopie.py:558-560`). **Löschen/Aufräumen:** `raeume_auf` löscht beim Start `*.part`, Kopien mit unbekannter Kennung und ganze Ordner gelöschter Serien; Serien im Papierkorb sind geschützt
      (`ha/hoerkopie.py:326-362`, `ha/hoerkopie.py:392-413`). **Es läuft nur beim Start der Integration** (einziger Aufruf `ha/hoerkopie.py:394`). Papierkorb und Umbenennen berühren Kopien nicht, Verschieben und Zusammenführen ändern sie mit (`ws:3205`).
    - **Aufwand/Zeit:** gemessen **40 x Echtzeit** mit dem Encoder `aac` (600 s in 15,0 s) mit ffmpeg 8.1.3 über die HA-ffmpeg-Integration „auf dem QNAP“ (`docs/plan/messungen-ha-testpanel.md:13`). Anderer Testrechner: 60 bis 90 x
      (`docs/designs/ha-oberflaeche.md:1185`). Die Wartezeit-Schätzung im Code rechnet vorsichtig mit 15 x (`ha/const.py:341-342`). **Für mp3 -> mp3 mit 128 kbit/s: nicht gemessen.**
12. **ffmpeg in HA, benutzte Funktionen, Kapitel.**
    - **Programm:** Erstwahl `get_ffmpeg_manager(hass).binary`, wenn die HA-Integration `ffmpeg` geladen ist, sonst `shutil.which("ffmpeg")` (`ha/hoerkopie.py:89-100`). Die Integration `tobibox` trägt `ffmpeg` **nicht** in
      `dependencies` (`ha/manifest.json:6-11`). Ohne ffmpeg gibt es keine Fähigkeit `hoerkopie` und keine Kopien (`ha/hoerkopie.py:388-390`; `ws:3205`).
    - **Benutzt:** `ffmpeg` mit `-c:a aac`, `-map 0:a:0`, `-ac 2`, `-t`, `-fs`, `-movflags +faststart` (`ha/hoerkopie.py:113-147`); `ffprobe` mit `-show_chapters` (`ha/ffprobe.py:98`) und Probedekodierung
      (`ha/ffprobe.py:103-120`, `ha/ffprobe.py:248`). **`silencedetect` und `-f segment`/`segment_times`: im ganzen Repo nicht gefunden** (Suche in `ha/` und `box/`). Dass sie im ffmpeg von HA vorhanden sind, ist nicht belegt
      (beide gehören zum Standardumfang von ffmpeg, aber das wurde hier nicht geprüft).
    - **Warum `aac` und nicht mp3:** „`aac` ist der in ffmpeg eingebaute Encoder (immer da, **`libmp3lame` nicht in jedem Bauplan**)“ (`docs/designs/ha-oberflaeche.md:1208`). Ob `libmp3lame` im ffmpeg des QNAP vorhanden ist: **nicht gefunden**
      (nur Testwerkzeuge der Box und der HA-Tests nutzen es: `box/tools/lautheit.py:137`, `homeassistant/tests/conftest.py:114`). Die Box spielt m4a nur über das ffmpeg-Plugin von MPD (`deploy/pi/mpd.conf:51-54`).
    - **Kapitel heute:** `ffprobe -show_chapters` (M4B-Kapitelspur, MP3 ID3v2 `CHAP`) liefert `(start_s, titel)` (`ha/ffprobe.py:58`, `ha/kapitel.py:5`); `_eingebettet` bereinigt (aufsteigend, `0 <= start < Ende`) (`ha/kapitel.py:43-56`);
      `baue_kapitel` gibt bei einer Datei nur eingebettete Kapitel zurück, bei Ordner-Folgen je Track einen Eintrag mit `track` und `start_s` **über die ganze Folge** (`ha/kapitel.py:78-95`). Im Store nur, wenn mindestens zwei (`dm:861`).
      Grenzen: höchstens 500 Kapitel (`ha/const.py:315`). **Messung F1: keine der 89 langen Einzeldateien hat Kapitel** (`concepts_brief.md:55`).
    - **Dauer/Kapitel/Codecs** holt der Hintergrunddienst `DauerDienst` nach (`ha/dauer.py:101-204`); `MEDIENINFO_ZEITGRENZE_S` = 20 s, `FFPROBE_ZEITLIMIT_S` = 30 s (`ws:3243`).
13. **Auswahl-Liste von HA zur Box.**
    - Einträge: `{"serie": <ID>, "ordner": <Ordnername auf dem NAS>, "grund", "bytes", "folgen"?: [Dateinamen]}` (`mqtt:620-631`; HA baut sie in `ha/auswahl.py:154-172`). Identifiziert wird ein Eintrag durch die **Serien-ID**; die Box
      geht über `ordner` (Name) und bei Folgen-Zielen über die **Dateinamen der Folgen** (`mqtt:631`).
    - **Größe:** `bytes` ist nur eine Schätzung zur Anzeige: Summe der `groesse_bytes` der Folgen (Original) plus `AUSWAHL_SERIE_JSON_BYTES`, bei Ordner-Folgen plus `tracks * AUSWAHL_TRACK_BYTES`
      (`ha/auswahl.py:163-171`, `ha/auswahl.py:610-614`). Die Box rechnet mit den echten Größen aus ihrem `--list-only` (`mqtt:628`; `box/sync.py:1262-1275`, `dm:792`).
      Plan, Platz, Schutzgrenzen (25 % je Lauf/24 h) und Löschen laufen über diese **Original-Größen und -Namen** (`box/auswahl.py:420-583`, `box/sync.py:30-31`).
    - **Abbildung auf rsync-Pfade:** siehe 9 (`baue_filter`, `box/auswahl.py:616-642`). Maximal 256 KiB je Nachricht (`mqtt:635`).

## F. Verträge und Dokumente, die bei „Ordner mit Stücken statt einer Datei“ berührt würden

(Nur Liste der Stellen; ob und wie sie geändert werden, entscheidet der Entwurf.)

- `docs/data-model.md`:
  - 5 `serie.json`: `folgen` (`dm:707`), „Folge auf der Platte“ (`dm:721-729`), „Dateifilter“ (`dm:741-753`), „Natürliche Sortierung“ (`dm:754-779`), „Reservierte Namen“ und Sync-Ausnahmen (`dm:781-791`), „Auswahl je Box“ (`dm:792`).
  - 5a `tobibox.medieninfo` (`dm:853-866`): `hoerkopie`, `dauer_s`, `spuren_s`, `kapitel` (neues Feld oder neue Kopie je Folge wäre hier zu beschreiben).
  - 3 `resume.json` (`dm:564-600`): `folge`, `track`, `position_s`; Folgenende-Regeln (`dm:597-607`).
  - 1.6 „Wer schreibt welche Datei“ (`dm:178`, Zeilen bis `dm:411`), 1.7 Schreibbudget (`dm:412`), `var/teilfolgen.json` (`dm:207`, `dm:326-335`), `var/dauern.json` (`dm:206`, `dm:306`).
  - 11 Hörkopien (`dm:1065-1067`): sagt ausdrücklich „Die Box bekommt immer das Original“, `hoerkopien/` außerhalb des Moduls.
  - 12.1 `gehoert.sqlite` (`dm:1076-1134`): `folge`, `folge_dauer_s`.
- `docs/protocol/core-interface.md`: 3.8 Typ `Serie` (`ci:320`); 6.3 Zeigerregeln, Rest-Regel (`ci:586-724`, `ci:609-642`); 9 Punkt 12 Weiter/Zurück (`ci:1411-1470`); Punkt 24 (`ci:1925-1932`); Punkt 30 (`ci:1960`);
  Konstanten `REST_*` (`ci:1709-1713`); 3.2 `PlayerPosition`, `TrackWechsel`, `FolgeZuEnde` (`ci:208`).
- `docs/protocol/mqtt-v1.md`: 3.3 Status `folge` (`mqtt:188`); 3.4 `gespielt`: `folge`, `folge_dauer_s` (`mqtt:355-365`, `mqtt:805`); 3.9 Auswahl (`mqtt:592-624`), insbesondere Namen `ordner`/`folgen` als Dateinamen (`mqtt:631`).
- `docs/protocol/ha-websocket-v1.md`: 14.2 Folge-Objekt (`dauer_s`, `spuren_s`, `kapitel`, `hoerstelle`, `hoerkopie`, `ws:3145`); 14.5 Audio (`ws:3174`); 14.6 Hörstelle (`ws:3184`, Befehle 40 bis 42 `ws:1475-1500`); 14.7 Medieninfo (`ws:3190`);
  14.8 Hörkopie (`ws:3197-3206`); 14.10 Konstanten (`ws:3211-3258`); 15.1/15.3 Zählregeln „Gehört“ (`ws:3277`).
- Designs: `docs/designs/box-software.md` F4 (Abspielen, `bs:354`), F6 (Tasten, `bs:365`), D6 Lautheit (`bs:289`), Zeigerlogik (`bs:1388-1395`, `bs:1500-1506`);
  `docs/designs/spielen-waehrend-sync.md` 5.2, 5.3 (Ziel-Schritte, Teilfolgen), 7.3 (Zeiger, nächste Folge, `w1:306`); `docs/designs/auswahl-je-box.md` (Auswahl, Plan, Größen);
  `docs/designs/gehoert.md` (Folge-Identität in „Gehört“); `docs/designs/ha-oberflaeche.md` 11.4.7 Hörkopie (`ha-oberflaeche.md:1188-1215`); `docs/betrieb/tailscale-nas.md` (Freigaben, `:52-58`, `:77`).
- Code, der Namen und Pfade fest verdrahtet hat (nicht Vertrag, aber betroffen): `box/library.py:_serie_aus_ordner` (`box/library.py:315-409`), `box/sync.py:zerlege_folgen`, `_ziel_ablauf` (`box/sync.py:278`, `box/sync.py:1263-1385`),
  `box/auswahl.py:baue_filter`, `box/pointer.py` (`weiter`, `zurueck`), `ha/media.py:liste_auf_platte`, `ha/hoerkopie.py`.

---

## Risiken und Lücken

1. **Namensregel der Folge.** Eine Datei-Folge heißt wie die Datei mit Endung (`dm:707`); Zeiger, `folgen_info`, Hörstellen, „Gehört“, Tobie-Zuordnungen und die Auswahl (`folgen`) tragen diesen Namen (`dm:573`, `ha/hoerstelle.py:6`, `dm:1090`, `mqtt:631`).
   Soll die Box Stücke statt der Datei bekommen, muss der Ordnername der Stücke **genau dem Namen der Datei** entsprechen (sonst ein neuer Folgen-Name, alle Verweise laufen leer), oder der Name muss einen eigenen Weg bekommen.
   Ordnername = Dateiname mit Endung wäre möglich (`Ordner/Datei` ist ein gültiger Name), ist aber in den Verträgen nirgends vorgesehen.
2. **Datei hat Vorrang vor Ordner in der Box-Bibliothek** (`box/library.py:374-377`). Läge das Original und ein gleichnamiger Stücke-Ordner nebeneinander, würde die Box das Original nehmen. Ein gleicher Name für Datei und Ordner „kommt auf dem Dateisystem nicht doppelt vor“ (`dm:727-729`).
3. **Wo liegen die Stücke?** Die Box sieht nur `…/tobibox/medien/` (`docs/betrieb/tailscale-nas.md:52`, `box/sync.py:1590`); `hoerkopien/` ist unerreichbar und per Vertrag gesperrt (`dm:1067`). Legt man die Stücke in `medien/<serie>/<name>/`,
   sieht **HA sie selbst als zusätzliche Folge** (jeder Unterordner mit Track, `ha/media.py:346-363`) und würde sie in `serie.json` einsortieren, anzeigen, zählen und in der Auswahl mit Größe zählen. Ein Ordner mit `.` am Anfang wird von HA und Box-Bibliothek
   nicht als Folge gelesen, der **Sync nimmt ihn aber mit** (`--include ***`, `box/auswahl.py:633-634`), und die Box-Bibliothek würde ihn nicht als Folge kennen. Ein eigener rsync-Pfad für Kopien ist im Sync nicht vorgesehen (ein Ziel, `box/sync.py:1590-1594`).
4. **Auswahl und Größen** rechnen mit dem Original (`groesse_bytes`, `ha/auswahl.py:610-614`; Box mit echten Größen der Quelle). Platzplan, 25-%-Schutz und „Dauer-Speicher“ müssten mit Stücken stimmen; ein `bytes` der Auswahl wäre nur Anzeige (`mqtt:628`).
5. **Vor/Zurück:** Bei Stücken wäre „Vor“ heute „nächster Track“ (`box/pointer.py:232-250`). Der Brief will bei Abschnitten an Pausen etwas anderes (Punkt 12, Q1 endgültig). Das ist eine Regeländerung in `pointer.py`/`session.py` und in `ci`/`bs`, nicht nur ein Nebeneffekt.
   Zurück: Mit Stücken wäre die heutige Regel „unter 3 s voriger Track, sonst Track von vorn“ (`box/pointer.py:253-258`) ein Sprung zum **Stück**, nicht zur Folge (Q9 offen).
6. **Zeiger und Positionsbezug.** `position_s` gilt im Track (`dm:575`). Mit Stücken wäre „Track“ = Stück. Alte Zeiger der Originale (Track 0, Position in der ganzen Datei, bis 3 h) würden hinter das erste Stück zeigen: `track >= Anzahl` gilt als Track 0 Position 0 (`ci:605-608`),
   ein Zeiger auf Track 0 mit großer Position würde dagegen das erste Stück „hinter dem Ende“ suchen (`seek` hinter die Dauer). Q7 (Übergang) ist offen. Die Position-hinter-Dauer-Prüfung gilt nur für die Restregel (`ci:630-640`).
7. **Hörstellen/Browser vs. Box.** Hörstellen (in der Folge, über `spuren_s` umgerechnet) und Lesezeichen der Box sind getrennt (`ha/hoerstelle.py:10`); die Box meldet keine Position (`mqtt:188`). Eine Verknüpfung „im Browser dort weiter, wo die Box aufgehört hat“ gibt es heute nicht
   und ist dadurch auch nicht gefährdet. HA kennt aber Dauer, Spuren und Kapitel nur vom **Original** (`ha/medieninfo.py`); sie müssten für Stücke nicht neu berechnet werden, solange HA beim Original bleibt.
8. **Kapitel in HA:** Bei Ordner-Folgen baut HA Kapitel aus den Tracks (`ha/kapitel.py:78-95`). Gäbe es Stücke als Ordner im Medien-Baum, würde dieselbe Logik sie als „Kapitel je Track“ zeigen (siehe 3).
9. **„Gehört“:** `folge_dauer_s` der Box ist die Summe der Track-Dauern (`box/app.py:617-626`), HA nimmt den Wert aus der Medieninfo des Originals (`mqtt:805`). Die Summe der Stücke weicht um Rahmen-/Encoder-Auffüllung ab; die 80-%-Regel verträgt das.
   Solange nicht alle Stücke da sind, ist die Dauer unbekannt (`None`) und die Regel nimmt 60 s (`ws:3277`).
10. **Rest-Regel und Teilfolgen:** Bei einer Teilfolge gibt es keine Restregel (`box/session.py:368-369`). Das gilt für Stücke genauso, solange nicht alle da sind. Eine fertige Folge aus Stücken (Dauern bekannt) bekäme die Restregel wieder.
11. **Teilfolgen-Mechanismus ist Ordner-Folgen vorbehalten.** Z0, `var/teilfolgen.json` und der Start nach dem ersten Track gelten nur für Ordner-Folgen (`box/sync.py:1293-1300`, `box/sync.py:1323-1334`). Mit Stücken als Ordner-Folge greift er ohne Sync-Änderung: Start-Track `s`, die zwei folgenden einzeln, dann der Rest.
    Aber: Der Start-Track `s` kommt aus dem **Lesezeichen**; zeigt es in ein späteres Stück, holt die Box **zuerst dieses** Stück, nicht Stück 0 (`box/sync.py:1349-1360`). Bei einer neuen Folge (kein Lesezeichen) ist `s = 0`.
12. **Zeit bis zum ersten Ton ist nicht nur Übertragung.** Pro Ziel-Phase mehrere rsync-Aufrufe (Z0, Z1, je Track), jeder mit Verbindungsaufbau über das Relais; die 2-s-Abfrage (`box/sync.py:116`) und das Teilladen (`TEILLADEN_ABSTAND_S` 5 s, erstes sofort,
    `box/app.py:113`) kommen dazu, ebenso MPD `update` des Ordners (`box/app.py:929-947`). Gemessene Zahlen für diese Strecke bei Ordner-Folgen: nicht gefunden.
13. **Lückenlosigkeit (Q5):** keine Messung am Pi für mp3-Stücke (siehe 8). Für m4a/AAC wäre der Pfad über das ffmpeg-Decoder-Plugin von MPD (`deploy/pi/mpd.conf:51-54`), Encoder-Vorlauf kann Lücken erzeugen; nicht untersucht. Ob HA mit `libmp3lame` erzeugen kann, ist unbekannt (siehe 12).
14. **ReplayGain/Lautstärke:** Neu kodierte Stücke tragen keine ReplayGain-Tags (`-map_metadata -1` im vorhandenen Befehl, `ha/hoerkopie.py:132-133`); der Container `rsgain` schreibt Tags in „neue Dateien“ auf dem NAS (`bs:289-296`). Ob er `medien/<serie>/<ordner>/` und andere Unterbäume erfasst: **nicht gefunden**.
    Ohne Tag spielt MPD mit `replaygain_missing_preamp -6` (`deploy/pi/mpd.conf:44`), also leiser als die übrigen Titel.
15. **Änderung des Originals.** Für Hörkopien gilt: Kennung aus Größe und Änderungszeit (`ha/hoerkopie.py:84-86`), aufgeräumt wird nur beim Start (`ha/hoerkopie.py:394`). Umbenennen/Verschieben/Zusammenführen einer Folge in HA: Papierkorb und Umbenennen
    berühren Kopien nicht, Verschieben/Zusammenführen ändern sie mit (`ws:3205`). Für Box-Stücke im Medien-Baum bräuchte es eigene Regeln (Löschen, Umbenennen, Papierkorb-Wiederherstellung `ws:3369`), sonst bleiben Waisen auf NAS und Box (der Sync löscht über `--delete`/Auswahl nur, was nicht mehr in der Quelle steht).
16. **Last auf HA (Messbasis):** Die Pipeline ist auf eine Datei zugleich ausgelegt, `nice 10`, 40 x Echtzeit (aac). Eine 75-min-Folge dauert nach dieser Messung rechnerisch etwa 2 min. Für 89 Dateien liegen keine Zahlen für mp3-Kodierung oder Stillen-Suche (`silencedetect` liest die ganze Datei) vor.
17. **Zeitgrenzen/Schlange sind „vorläufig, nach Messung“:** Dauerdeckel, `-t`, `-fs`, Schlange, Kontingent (`ws:3250-3256`). Würde man Box-Kopien in dieselbe Schlange legen, konkurrieren sie mit „Reinhören vorziehen“ (`HOERKOPIE_VORZIEHEN_JE_BENUTZER` 1).
18. **Nicht gefunden:** Messung der Lückenlosigkeit auf dem Pi; ffmpeg-Fähigkeiten (`libmp3lame`, `silencedetect`, `segment`) auf dem QNAP; Messung für mp3 -> mp3 128k; Einfluss von `rsgain` auf Unterordner; ein Verfahren, bei dem HA der Box andere Dateien als das Original gibt.

## F4. Messung rsync über Hotspot und zuhause (07.12., Box 1)

Skript `box/tools/messung_f4.py` (vorhandene Dateien, Ziel unter `/tmp`, nur lesend), je drei Läufe, Dienstbenutzer `tobibox`.

| Weg | Verbindung je Aufruf | Durchsatz | Fall A: 1 Aufruf, 3 kleine + 2 MB | Fall B: 2 kleine, dann 5 MB |
|---|---|---|---|---|
| Zuhause | 0,4 s | 7,8 MiB/s | 0,7 s | 1,4 s (0,4 + 1,0) |
| Hotspot (Relais) | 1,6 s (`--list-only` 1,4 s) | 0,70 MiB/s | 4,6 s | 9,5 s (1,6 + 7,9) |

Ankunft nach Namen sortiert; `serie.json` kommt vor dem Stück. Annahme aus BX12 (5 bis 8 s je Aufruf) war zu vorsichtig.
Hinweis: Als root bricht rsync ab („password file must be owned by root“); das Skript läuft daher als `tobibox` aus einer Kopie unter `/tmp`.
