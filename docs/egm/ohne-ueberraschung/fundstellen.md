# Fundstellen „berraschung“ (Ohne Überraschung, Ü-0)

Erstellt von Ü-0 am 04.12. nach Abschnitt 7 und 7.1 von `docs/designs/ohne-ueberraschung.md`. Nur Lesen; geändert wurde nichts außer dieser Datei.

**Suche:** `grep -rn -i "berraschung"` im Repo ohne `.git/`, ohne `docs/egm/`, ohne `box/config/tobibox.toml*`, `include/config.h`, `*.pw`, und ohne die Dateien, die andere Agents gerade ändern (`docs/protocol/core-interface.md`, `mqtt-v1.md`, `ha-websocket-v1.md`, `reader-v1.md`, `docs/data-model.md`, `docs/designs/box-software.md`, `spielen-waehrend-sync.md`, `auswahl-je-box.md`, `ha-oberflaeche.md`, `ohne-ueberraschung.md`). Diese ausgelassenen Dateien enthalten 204 weitere Treffer, sie sind hier nicht aufgeführt und müssen nach dem Umbau gesondert abgeglichen werden.

Ergänzend: `ueberraschung_` (Treffer liegen alle schon in der Haupt-Suche, weil `berraschung` mitgefunden wird), `"immer"` im Zusammenhang mit der Auswahl (Abschnitt Zusatz unten), Dateinamen mit „berraschung“ (Abschnitt Dateinamen).

## Zusammenfassung

| Gruppe | Anzahl |
|---|---|
| Ü-1 Box-Code | 56 |
| Ü-1 Box-Tests | 190 |
| Ü-2 HA-Code | 68 |
| Ü-2 HA-Tests | 73 |
| Doku/Betrieb | 55 |
| bleibt (P7) | 5 |
| unklar | 8 |
| **Summe Haupt-Suche** | **455** |

Zusatz „immer“: 19 Zeilen (davon 7 unklar, 3 P7). Zeilen, die auch „berraschung“ enthalten, stehen nur in der Haupttabelle (z. B. `box/tests/unit/test_auswahl.py:38,41` und `box/tests/unit/test_ha_auswahl.py:26`).

Wichtig: Der Git-Worktree `.claude/worktrees/goofy-moore-b1b0aa` (eigener Branch `claude/goofy-moore-b1b0aa`, Stand c980577) enthält eine ältere Kopie des Repos mit 642 Treffern. Er ist hier nicht erfasst; Stand des Hauptrepos ist `294105a`.

## Unklare Stellen (zur Entscheidung)

- `box/tests/unit/test_library.py:188-189`: Tests „Überraschung nur über typ“. Das Lesen von `typ` bleibt (P7), die Ermittlung über `ueberraschung_status` entfällt. Zuordnung der Tests offen.
- `box/tests/unit/test_auswahl.py:193, 210, 217, 346` und `box/tests/unit/test_sync_auswahl.py:292, 303`: Box-Planung mit Grund `immer`. Das Design sagt nur, dass Box `immer` weiter liest; ob die Planung mit `immer` als Ausnahme bleibt, ist nicht festgelegt.
- `box/src/tobibox/auswahl.py:37,39,515` und `homeassistant/custom_components/tobibox/const.py:432` (`GRUENDE` mit `immer`): Box-Liste ist P7, die HA-Liste erzeugt `immer` nicht mehr (Design 7). Entscheidung, ob HA-Konstante bleibt.
- `firmware/tonie_test/config.example.h:44`: Kommentar „Überraschungs-Ordner“ im Firmware-Test. Steht nicht in Abschnitt 7.
- `docs/protocol/review-stufe0.md:1`: Review-Dokument. Steht nicht in Abschnitt 7.
- `docs/designs/altersfilter.md` (3) und `docs/designs/online-suche.md` (1): angenommene Designs anderer Funktionen, nicht in Abschnitt 7 genannt. Vorschlag: nach dem Umbau anpassen, Tobias entscheidet.
- P7-Abgleich: Design 7.1 nennt `homeassistant/custom_components/tobibox/media.py:1603` und `eingang.py`, `neu_einsortieren.py`, `online.py`. Im Grep steht bei `media.py` kein Treffer auf Zeile 1603 (dort ist die Prüfung „nur normal“ für Verschieben, ohne Wort „berraschung“). `eingang.py`, `neu_einsortieren.py` und `online.py` haben keinen Treffer. Sie werden bei Ü-0 über die Vergleiche auf `typ` geprüft, nicht über das Wort.
- Die P7-Zeilen `box/src/tobibox/library.py:159` (Lesen `typ` als normal), `homeassistant/custom_components/tobibox/media.py:257` und `:985` (Lesen `serie.json`) sind per Design erhalten. Die zugehörigen Tests (`box/tests/unit/test_auswahl.py:38,41` für das Lesen von `immer`, `box/tests/unit/test_library.py` für das Lesen von `typ`) sollen ebenfalls erhalten bleiben.
- Ausgeschlossen (gesperrte Dateien mit `immer`): `docs/designs/auswahl-je-box.md:182` und `docs/protocol/mqtt-v1.md:606`. Ausgeschlossen (nicht Auswahl): `homeassistant/tests/test_vorgaben.py:82` und `homeassistant/tests/test_quiet_settings.py:438` (Modus `immer` bei Ladeschutz/leise Zeiten, nicht Auswahl).

## Haupttabelle „berraschung“

| Datei:Zeile | Kurzinhalt | Gruppe |
|---|---|---|
| `.gitignore:19` | !box/medien-beispiel/ueberraschung/ | Doku/Betrieb |
| `.gitignore:27` | !box/medien-sprache/ueberraschung/ | Doku/Betrieb |
| `CLAUDE.md:48` | - Angenommenes Design Ohne Überraschung (Überraschungs-Serie entfällt, unbekannter oder fehlender Tobie: Ansage,... | Doku/Betrieb |
| `CLAUDE.md:49` | `docs/egm/ohne-ueberraschung/`). Angenommen 04.12., Bau ab Ü-0; W1-4 ruht für die Schritte zum Rückfall. | Doku/Betrieb |
| `firmware/tonie_test/config.example.h:44` | // In Phoniebox auf den Überraschungs-Ordner legen. | unklar |
| `box/lautheit.json:37` | "medien-sprache/ueberraschung/ton-01.mp3": { | Ü-1 Box-Code |
| `box/tools/lautheit.py:94` | "medien-sprache/ueberraschung", | Ü-1 Box-Code |
| `box/tools/measure_audio_latency.py:51` | für die Messung darum Töne ohne Pausen verwenden (die Überraschungs-Serie, ein Dauerton). | Ü-1 Box-Code |
| `box/tools/make_sprache.py:63` | "unbekannt": "Diesen Tobie kenne ich noch nicht. Hier ist eine Überraschung.", | Ü-1 Box-Code |
| `box/tools/make_sprache.py:99` | UEBERRASCHUNG_MIN_S = 4.0 | Ü-1 Box-Code |
| `box/tools/make_sprache.py:106` | "ueberraschung": ("e2a8b6d0c397", "Überraschung", "ueberraschung"), | Ü-1 Box-Code |
| `box/tools/make_sprache.py:338` | # Überraschungs-Serie | Ü-1 Box-Code |
| `box/tools/make_sprache.py:339` | o = ziel / "ueberraschung" | Ü-1 Box-Code |
| `box/tools/make_sprache.py:340` | s = stimme.sprich("Überraschung! Das ist die Überraschungs-Serie.") | Ü-1 Box-Code |
| `box/tools/make_sprache.py:341` | mp3(o / "ton-01.mp3", s + stille(max(0.0, UEBERRASCHUNG_MIN_S - len(s) / RATE))) | Ü-1 Box-Code |
| `box/tools/make_sprache.py:342` | serie_json(o, "ueberraschung", ["ton-01.mp3"]) | Ü-1 Box-Code |
| `box/tests/conftest.py:75` | UEB = ev.Serie("ueb", "Überraschung", "ueberraschung", "ueb", ("u1.mp3",)) | Ü-1 Box-Tests |
| `box/tests/conftest.py:624` | Überraschungs-Serie (ein Ton zu 2 s).""" | Ü-1 Box-Tests |
| `box/tests/conftest.py:631` | audio.erzeuge_serie(mpd.medien, "ueberraschung", ["ton.wav"], serie_id="c07d2e91a45b", typ="ueberraschung", daue... | Ü-1 Box-Tests |
| `box/tests/unit/test_audiodauer.py:99` | audio.erzeuge_serie(tmp_path, "ueb", ["u.wav"], serie_id="c07d2e91a45b", typ="ueberraschung") | Ü-1 Box-Tests |
| `box/tests/unit/test_audiodauer.py:107` | audio.erzeuge_serie(tmp_path, "ueb", ["u.wav"], serie_id="c07d2e91a45b", typ="ueberraschung") | Ü-1 Box-Tests |
| `box/tests/unit/test_audiodauer.py:116` | audio.erzeuge_serie(tmp_path, "ueb", ["u.wav"], serie_id="c07d2e91a45b", typ="ueberraschung") | Ü-1 Box-Tests |
| `box/tests/unit/test_library.py:1` | """Bibliothek aus dem Medienordner: Reihenfolge, Ordner ohne serie.json, doppelte IDs, Überraschungs-Serie.""" | Ü-1 Box-Tests |
| `box/tests/unit/test_library.py:76` | assert bib.ueberraschung_status == "ok" | Ü-1 Box-Tests |
| `box/tests/unit/test_library.py:77` | assert library.finde_ueberraschung(bib.serien).id == "c07d2e91a45b" | Ü-1 Box-Tests |
| `box/tests/unit/test_library.py:185` | # --- Überraschungs-Serie -------------------------------------------------------- | Ü-1 Box-Tests |
| `box/tests/unit/test_library.py:188` | def test_ueberraschung_nur_ueber_typ_nicht_ueber_id_oder_namen(tmp_path): | unklar |
| `box/tests/unit/test_library.py:189` | erzeuge_serie(tmp_path, "ueberraschung", ["a.wav"], serie_id="ueberraschung", name="Überraschung") | unklar |
| `box/tests/unit/test_library.py:191` | assert bib.ueberraschung_status == "keine" | Ü-1 Box-Tests |
| `box/tests/unit/test_library.py:192` | assert library.finde_ueberraschung(bib.serien) is None | Ü-1 Box-Tests |
| `box/tests/unit/test_library.py:195` | def test_keine_ueberraschung(tmp_path, protokoll): | Ü-1 Box-Tests |
| `box/tests/unit/test_library.py:198` | assert bib.ueberraschung_status == "keine" | Ü-1 Box-Tests |
| `box/tests/unit/test_library.py:199` | assert "ueberraschung_ungueltig" in ereignisse(protokoll) | Ü-1 Box-Tests |
| `box/tests/unit/test_library.py:202` | def test_mehr_als_eine_ueberraschung(tmp_path, protokoll): | Ü-1 Box-Tests |
| `box/tests/unit/test_library.py:203` | erzeuge_serie(tmp_path, "u1", ["a.wav"], serie_id="u1", typ="ueberraschung") | Ü-1 Box-Tests |
| `box/tests/unit/test_library.py:204` | erzeuge_serie(tmp_path, "u2", ["a.wav"], serie_id="u2", typ="ueberraschung") | Ü-1 Box-Tests |
| `box/tests/unit/test_library.py:206` | assert bib.ueberraschung_status == "mehrere" | Ü-1 Box-Tests |
| `box/tests/unit/test_library.py:207` | assert library.finde_ueberraschung(bib.serien) is None | Ü-1 Box-Tests |
| `box/tests/unit/test_library.py:211` | def test_leere_ueberraschung(tmp_path): | Ü-1 Box-Tests |
| `box/tests/unit/test_library.py:212` | erzeuge_serie(tmp_path, "u", [], serie_id="u", typ="ueberraschung") | Ü-1 Box-Tests |
| `box/tests/unit/test_library.py:214` | assert bib.ueberraschung_status == "leer" | Ü-1 Box-Tests |
| `box/tests/unit/test_library.py:215` | assert library.finde_ueberraschung(bib.serien) is None | Ü-1 Box-Tests |
| `box/tests/unit/test_library.py:218` | def test_ueberraschung_ohne_dateien_im_ordner_ist_leer(tmp_path): | Ü-1 Box-Tests |
| `box/tests/unit/test_library.py:219` | ordner = erzeuge_serie(tmp_path, "u", ["a.wav"], serie_id="u", typ="ueberraschung") | Ü-1 Box-Tests |
| `box/tests/unit/test_library.py:221` | assert lade_bibliothek(tmp_path).ueberraschung_status == "leer" | Ü-1 Box-Tests |
| `box/tests/unit/test_ha_nachrichten.py:459` | assert optionen([s("a", "Rabe"), s("b", "Fuchs"), s("u", "Überraschung", "ueberraschung")]) == ["Rabe", "Fuchs"] | Ü-1 Box-Tests |
| `box/tests/unit/test_fixtures_audio.py:32` | assert sorted(p.name for p in tmp_path.iterdir()) == ["baer", "rabe", "ueberraschung"] | Ü-1 Box-Tests |
| `box/tests/unit/test_eventlog.py:75` | eventlog.logge_befehl(ev.Protokoll("session", "WARNING", "serie_fehlt", "ueberraschung", "v1", {"uid": "04a1b2c3... | Ü-1 Box-Tests |
| `box/tests/unit/test_eventlog.py:78` | "WARNING", "session", "serie_fehlt", "ueberraschung", "v1") | Ü-1 Box-Tests |
| `box/tests/unit/test_session.py:848` | [(S1, S2), (S1, UEB, ev.Serie("ueb2", "Zwei", "ueberraschung", "ueb2", ("z.mp3",))), (S1, ev.Serie("ueb", "Leer"... | Ü-1 Box-Tests |
| `box/tests/unit/test_session.py:851` | def test_ueberraschungs_serie_fehlerfaelle_geben_fehlerton(serien): | Ü-1 Box-Tests |
| `box/tests/unit/test_session.py:858` | def test_zuordnung_auf_unbekannte_serie_spielt_ueberraschung_ohne_melden(): | Ü-1 Box-Tests |
| `box/tests/unit/test_session.py:1272` | def test_folgen_tobie_auf_fehlende_folge_spielt_ueberraschung_ohne_melden_und_protokolliert(): | Ü-1 Box-Tests |
| `box/tests/unit/test_session.py:1281` | assert (h.z.ziel, h.z.serie_id) == ("serie", "ueb")  # die Überraschungs-Serie verhält sich wie Ziel serie | Ü-1 Box-Tests |
| `box/tests/unit/test_session.py:1284` | def test_zuordnung_auf_fehlende_serie_spielt_ueberraschung_ohne_melden_und_protokolliert(): | Ü-1 Box-Tests |
| `box/tests/unit/test_session.py:1294` | def test_folgen_tobie_auf_fehlende_folge_ohne_ueberraschung_gibt_fehlerton(): | Ü-1 Box-Tests |
| `box/tests/unit/test_session.py:1309` | def test_folge_kommt_spaeter_gilt_beim_naechsten_auflegen_laufende_ueberraschung_bleibt(): | Ü-1 Box-Tests |
| `box/tests/unit/test_session.py:2083` | (UID_UNBEKANNT, "unbekannt", "serie", "ueberraschung"), | Ü-1 Box-Tests |
| `box/tests/unit/test_session.py:2084` | (UID_FOLGE_FEHLT, "serie", "serie", "ueberraschung"),  # Folge fehlt: Überraschungs-Serie | Ü-1 Box-Tests |
| `box/tests/unit/test_sprache.py:149` | "e2a8b6d0c397": "Überraschung", | Ü-1 Box-Tests |
| `box/tests/unit/test_sprache.py:151` | assert b.ueberraschung_status == "ok" | Ü-1 Box-Tests |
| `box/tests/unit/test_sprache.py:174` | assert ueb.typ == "ueberraschung" and 3.5 < sum(ueb.dauern["ton-01.mp3"]) < 5.0 | Ü-1 Box-Tests |
| `box/tests/unit/test_core.py:632` | def test_kern_gesperrt_im_warten_spielt_die_ueberraschung_ohne_ton_unbekannt(): | Ü-1 Box-Tests |
| `box/tests/unit/test_session_restregel.py:33` | "ueb", "Überraschung", "ueberraschung", "ueb", ("u1.mp3", "u2.mp3"), | Ü-1 Box-Tests |
| `box/tests/unit/test_session_restregel.py:331` | # --- Überraschungs-Serie ---------------------------------------------------------------------------- | Ü-1 Box-Tests |
| `box/tests/unit/test_session_restregel.py:334` | def test_ueberraschungs_serie_wie_eine_serie(): | Ü-1 Box-Tests |
| `box/tests/unit/test_session_restregel.py:341` | def test_ueberraschungs_serie_am_ende_wechselt_auf_folge_1(): | Ü-1 Box-Tests |
| `box/tests/unit/test_ha_auswahl.py:26` | {"serie": "e2a8b6d0c397", "ordner": "ueberraschung", "grund": "immer", "bytes": 5}, | Ü-1 Box-Tests |
| `box/tests/unit/test_session_lesezeichen.py:40` | "ueb", "Überraschung", "ueberraschung", "ueb", ("u1.mp3", "u2.mp3"), | Ü-1 Box-Tests |
| `box/tests/unit/test_session_lesezeichen.py:135` | # ohne Konfiguration ist der Tobie unbekannt (Überraschungs-Serie); der Zeiger der Überraschung läuft nach 14 Ta... | Ü-1 Box-Tests |
| `box/tests/unit/test_session_lesezeichen.py:337` | # Ein Tobie ohne Zuordnung spielt die Überraschungs-Serie; dann ordnet HA ihm die Serie s1 zu | Ü-1 Box-Tests |
| `box/tests/unit/test_session_medien.py:110` | def test_antwortfrist_laeuft_ab_dann_rueckfall_auf_ueberraschung(): | Ü-1 Box-Tests |
| `box/tests/unit/test_session_medien.py:328` | def test_rueckfall_folgen_ziel_fehlt_ueberraschung_mit_folge_fehlt_log(): | Ü-1 Box-Tests |
| `box/tests/unit/test_session_medien.py:337` | def test_rueckfall_ohne_ueberraschung_fehlerton(): | Ü-1 Box-Tests |
| `box/tests/unit/test_session_medien.py:345` | # der Zeiger steht auf f2 (fehlt, Platz 1 in ``soll``): es spielt f3, nicht die Überraschung, und es gibt kein U... | Ü-1 Box-Tests |
| `box/tests/unit/test_session_medien.py:429` | def test_s3_nicht_wenn_die_ueberraschung_nicht_der_rueckfall_ist(): | Ü-1 Box-Tests |
| `box/tests/unit/test_session_medien.py:431` | h.auflegen("04ffeedd")  # unbekannter Tobie: Überraschung, aber kein Rückfall | Ü-1 Box-Tests |
| `box/tests/unit/test_session_medien.py:442` | assert h2.sende(ev.BibliothekGeladen((S1, S2, UEB, S3, NEU_OHNE_N2))) == []  # Lesezeichen n2 fehlt weiter: weit... | Ü-1 Box-Tests |
| `box/tests/unit/test_session_medien.py:785` | h.auflegen(UID_NEU)  # Serie fehlt: das Ziel ist der Rückfall (Überraschung) | Ü-1 Box-Tests |
| `box/tests/unit/test_session_medien.py:892` | def test_rueckfall_folgen_tobie_kein_track_nach_dem_lesezeichen_ist_folgen_ziel_fehlt_ueberraschung(): | Ü-1 Box-Tests |
| `box/tests/unit/test_session_medien.py:921` | h.auflegen(UID_NEU)  # Serie fehlt: das Ziel ist der Rückfall (Überraschung) | Ü-1 Box-Tests |
| `box/tests/unit/test_befunde_stufe3a_4.py:863` | stufe4.ueberraschung(medien) | Ü-1 Box-Tests |
| `box/tests/unit/test_auswahl.py:38` | ra = a.parse_auswahl(nachricht([e(0, "ueberraschung", "immer"), e(1, "x", "tobie", folgen=["f1.mp3", "f2.mp3"])])) | bleibt (P7) |
| `box/tests/unit/test_auswahl.py:41` | assert [x.ordner for x in auswahl.eintraege] == ["ueberraschung", "x"] | bleibt (P7) |
| `box/tests/unit/test_auswahl.py:216` | def test_ueberraschungs_serie_passt_nicht(): | Ü-1 Box-Tests |
| `box/tests/unit/test_app_toene.py:232` | """Unbekannter Tobie: ``unbekannt`` und Überraschungs-Serie kommen aus demselben Kern-Aufruf.""" | Ü-1 Box-Tests |
| `box/tests/unit/test_sync_auswahl.py:300` | async def test_ueberraschungs_serie_passt_nicht_kein_platz(rsync_daemon): | Ü-1 Box-Tests |
| `box/tests/unit/test_session_lernwarten.py:72` | def test_unbekannter_tobie_wartet_still_ohne_ton_und_ohne_ueberraschung(): | Ü-1 Box-Tests |
| `box/tests/unit/test_session_lernwarten.py:240` | h.takt(10.2)  # Überraschung läuft | Ü-1 Box-Tests |
| `box/tests/unit/test_session_lernwarten.py:295` | def test_anderer_unbekannter_tobie_nach_dem_lernmodus_spielt_die_ueberraschung(): | Ü-1 Box-Tests |
| `box/tests/unit/test_session_lernwarten.py:477` | def test_gesperrt_im_warten_beendet_es_und_spielt_wie_ohne_lernmodus_die_ueberraschung(): | Ü-1 Box-Tests |
| `box/tests/unit/test_cli.py:41` | assert "Medien:    ok  3 Serien, 7 Folgen, Überraschung: ok" in text | Ü-1 Box-Tests |
| `box/tests/unit/test_cli.py:72` | def test_status_meldet_fehlende_ueberraschung_mit_exitcode_1(tmp_path): | Ü-1 Box-Tests |
| `box/tests/unit/test_cli.py:78` | assert code == 1 and "FEHLER" in text and "Überraschung: keine" in text | Ü-1 Box-Tests |
| `box/tests/unit/test_cli.py:291` | ["card", "04a1b2c3", "--serie", "c07d2e91a45b"],  # die Überraschungs-Serie ist kein Ziel | Ü-1 Box-Tests |
| `box/tests/unit/test_selftest.py:20` | GUT = (serie(), serie("u", "ueberraschung", ("x.mp3",))) | Ü-1 Box-Tests |
| `box/tests/unit/test_selftest.py:32` | ((serie(folgen=()), serie("u", "ueberraschung", ())), False), | Ü-1 Box-Tests |
| `box/tests/unit/test_selftest.py:33` | ((serie(),), False),  # keine Überraschung | Ü-1 Box-Tests |
| `box/tests/unit/test_selftest.py:34` | ((serie(), serie("u", "ueberraschung", ("x",)), serie("v", "ueberraschung", ("y",))), False), | Ü-1 Box-Tests |
| `box/tests/unit/test_selftest.py:35` | ((serie(), serie("u", "ueberraschung", ())), False),  # leere Überraschung | Ü-1 Box-Tests |
| `box/tests/unit/test_selftest.py:147` | erzeuge_serie(medien, "rabe", ["a.wav"], serie_id="3f9a1c07b2d4", name="Rabe")  # ohne Überraschungs-Serie | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj01_folgen_tobie.py:24` | audio.erzeuge_serie(medien, "ueberraschung", ["ton.wav"], serie_id="c07d2e91a45b", typ="ueberraschung", dauer_s=... | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj01_folgen_tobie.py:134` | def test_folgen_tobie_auf_fehlende_folge_spielt_die_ueberraschung_ohne_melden(tmp_path): | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj01_folgen_tobie.py:144` | def test_unbekannter_tobie_spielt_die_ueberraschung_wie_ein_serien_tobie(box): | Ü-1 Box-Tests |
| `box/tests/unit/test_gehoert_szenario.py:155` | (tmp_path / "ueberraschung").mkdir() | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj19_tasten.py:31` | stufe4.ueberraschung(medien) | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj01_bekannte_figur.py:44` | audio.erzeuge_serie(medien, "ueberraschung", ["ton.wav"], serie_id="c07d2e91a45b", typ="ueberraschung", dauer_s=... | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj06_gesperrter_tonie.py:6` | Then: Die Überraschungs-Serie spielt, von vorn, mit der Vorgangs-ID der Zeile; Protokollzeile | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj06_gesperrter_tonie.py:7` | ``zugeordnet`` mit Ergebnis ``ueberraschung``. | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj06_gesperrter_tonie.py:16` | Überraschung wieder. | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj06_gesperrter_tonie.py:19` | Nicht doppelt geprüft: Fallbacks bei fehlender Überraschungs-Serie (``unit/test_session.py``). | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj06_gesperrter_tonie.py:37` | audio.erzeuge_serie(medien, "ueberraschung", ["ton.wav"], serie_id=UEB, typ="ueberraschung", dauer_s=8.0) | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj06_gesperrter_tonie.py:47` | def test_locked_startet_die_ueberraschung_von_vorn_ohne_melden_und_ohne_unbekannt_ton(box): | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj06_gesperrter_tonie.py:56` | assert (z.ergebnis, z.daten["serie"], z.daten["uid"]) == ("ueberraschung", UEB, None) | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj06_gesperrter_tonie.py:84` | def test_abheben_pausiert_und_neues_auflegen_startet_die_ueberraschung_wieder(box): | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj06_gesperrter_tonie.py:94` | def test_ueberraschung_spielt_bis_zum_ende_und_haelt_dann_an(box): | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj06_gesperrter_tonie.py:101` | def test_bekannter_tobie_nach_gesperrtem_ersetzt_die_ueberraschung(box): | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj06_gesperrter_tonie.py:111` | def test_gesperrter_tonie_waehrend_serie_spielt_wechselt_auf_ueberraschung(box): | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj07_ha.py:8` | **CUJ 7a** (Weg A): Ein unbekannter Tobie spielt sofort die Überraschung. Die Kennung bleibt in ``unknown.json``... | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj07_ha.py:20` | from fixtures.dienst import BAER, BEKANNT, BOX, NEU, SERIE, UEBERRASCHUNG, baue_dienst, mqtt_abschnitt | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj07_ha.py:60` | async def test_unbekannter_tobie_spielt_die_ueberraschung_und_wird_an_ha_gemeldet(welt): | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj07_ha.py:63` | assert d.abgespielt() == [UEBERRASCHUNG] and d.toene == ["unbekannt"] | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj07_ha.py:113` | assert d.abgespielt() == [UEBERRASCHUNG] | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj07_ha.py:146` | assert d.abgespielt() == [UEBERRASCHUNG]  # die Überraschung spielt auch ohne Netz | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj07_ha.py:216` | assert d.toene == ["lernen_beginn", "lernen_ende"]  # nie ``unbekannt``, nie die Überraschung | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj07_ha.py:265` | async def test_ablehnung_unbekannter_tobie_ueberraschung_mit_ton_und_erneut_gemeldet(welt): | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj07_ha.py:271` | await d.warte(lambda: d.abgespielt() == [UEBERRASCHUNG], text="Überraschung startet nicht nach der Ablehnung") | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj14_gute_nacht.py:30` | stufe4.ueberraschung(medien) | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj07b_lernmodus.py:10` | * Entscheidung H (07.11.): Zwischen Auflegen und Zuordnung spielt die Box **nichts** (keine Überraschung, kein | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj07b_lernmodus.py:30` | UEBERRASCHUNG = "c07d2e91a45b" | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj07b_lernmodus.py:38` | audio.erzeuge_serie(medien, "ueberraschung", ["ton.wav"], serie_id=UEBERRASCHUNG, typ="ueberraschung", dauer_s=3... | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj07b_lernmodus.py:75` | # der Tobie spielt jetzt die Serie (nicht die Überraschung) | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj07b_lernmodus.py:78` | # Entscheidung H: nie die Überraschung und nie der Ton ``unbekannt`` auf dem Weg dorthin | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj07b_lernmodus.py:107` | def test_ohne_antwort_nach_10_s_unbekannter_tobie_spielt_die_ueberraschung_mit_ton(box): | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj07b_lernmodus.py:115` | assert [a.serie_id for a in box.befehle(ev.Abspielen, n)] == [UEBERRASCHUNG] | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj07b_lernmodus.py:157` | def test_abgelehnt_unbekannter_tobie_spielt_sofort_die_ueberraschung_mit_ton(box): | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj07b_lernmodus.py:163` | assert [a.serie_id for a in box.befehle(ev.Abspielen, n)] == [UEBERRASCHUNG] | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj07b_lernmodus.py:199` | assert box.befehle(ev.Abspielen, n)[-1].serie_id == UEBERRASCHUNG | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj07b_lernmodus.py:261` | assert box.befehle(ev.Abspielen, m)[-1].serie_id == UEBERRASCHUNG | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj07b_lernmodus.py:394` | assert box.befehle(ev.Abspielen)[-1].serie_id == UEBERRASCHUNG | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj02_abheben.py:43` | audio.erzeuge_serie(medien, "ueberraschung", ["ton.wav"], serie_id="c07d2e91a45b", typ="ueberraschung", dauer_s=... | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj17_kopfhoerer.py:28` | stufe4.ueberraschung(medien) | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj09b_konfig_neu.py:15` | from fixtures.stufe4 import serie, ueberraschung | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj09b_konfig_neu.py:27` | ueberraschung(medien) | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj09b_konfig_neu.py:63` | box.auflege(UID_NEU)  # vor dem Sync: die Überraschung | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj05_nfc_karte.py:42` | audio.erzeuge_serie(medien, "ueberraschung", ["ton.wav"], serie_id="c07d2e91a45b", typ="ueberraschung", dauer_s=... | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj13_leser_ausfall.py:61` | audio.erzeuge_serie(medien, "ueberraschung", ["ton.wav"], serie_id="c07d2e91a45b", typ="ueberraschung", dauer_s=... | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj11_status.py:38` | audio.erzeuge_serie(medien, "ueberraschung", ["ton.wav"], serie_id="c07d2e91a45b", typ="ueberraschung", dauer_s=... | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj11_status.py:174` | def medien_ohne_ueberraschung(w): | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj11_status.py:175` | w.app.bibliothek = library.Bibliothek(tuple(s for s in w.app.bibliothek.serien if s.typ != "ueberraschung"), "ke... | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj11_status.py:213` | ("Medien: keine Überraschungs-Serie", [medien_ohne_ueberraschung], [OK, FEHLER, OK, OK]), | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj16_leerlauf.py:27` | stufe4.ueberraschung(medien) | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj03_resume.py:30` | audio.erzeuge_serie(medien, "ueberraschung", ["ton.wav"], serie_id="c07d2e91a45b", typ="ueberraschung", dauer_s=... | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj03_resume.py:95` | audio.erzeuge_serie(medien, "ueberraschung", ["ton.wav"], serie_id="c07d2e91a45b", typ="ueberraschung", dauer_s=... | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj03_resume.py:301` | audio.erzeuge_serie(medien, "ueberraschung", ["ton.wav"], serie_id="c07d2e91a45b", typ="ueberraschung", dauer_s=... | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj03_resume.py:448` | audio.erzeuge_serie(medien, "ueberraschung", ["ton.wav"], serie_id="c07d2e91a45b", typ="ueberraschung", dauer_s=... | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj20_figur_beim_start.py:25` | UEBERRASCHUNG = "c07d2e91a45b" | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj20_figur_beim_start.py:30` | audio.erzeuge_serie(medien, "ueberraschung", ["ton.wav"], serie_id="c07d2e91a45b", typ="ueberraschung", dauer_s=... | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj20_figur_beim_start.py:174` | def test_einschalten_unbekannter_tobie_liegt_schon_spielt_die_ueberraschung(box): | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj20_figur_beim_start.py:179` | assert a.serie_id == UEBERRASCHUNG and a.datei == "ton.wav" | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj20_figur_beim_start.py:191` | def test_dienst_neustart_unbekannter_tobie_bleibt_pausiert_ohne_ueberraschung(box): | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj20_figur_beim_start.py:200` | box.sende(ev.Hauptknopf("kurz"))  # Hauptknopf spielt die Überraschung | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj20_figur_beim_start.py:202` | assert a.serie_id == UEBERRASCHUNG | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj20_figur_beim_start.py:258` | def test_dienst_neustart_gesperrter_tobie_bleibt_pausiert_auf_der_ueberraschung(box): | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj20_figur_beim_start.py:272` | box.sende(ev.Hauptknopf("kurz"))  # der Hauptknopf spielt die Überraschung | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj20_figur_beim_start.py:274` | assert a.serie_id == UEBERRASCHUNG | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj20_figur_beim_start.py:277` | def test_einschalten_gesperrter_tobie_spielt_die_ueberraschung(box): | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj20_figur_beim_start.py:284` | assert a.serie_id == UEBERRASCHUNG and box.modus == "spielt" | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj20_figur_beim_start.py:339` | def test_hw8_start_mit_strom_unbekannter_tobie_still_ohne_ueberraschung(box): | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj20_figur_beim_start.py:348` | assert a.serie_id == UEBERRASCHUNG | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj23_24_sockel_und_pause.py:21` | stufe4.ueberraschung(medien) | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj18_led_ring.py:28` | stufe4.ueberraschung(medien) | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj18_led_ring.py:160` | assert box.modus == "spielt"  # die Überraschung spielt, kein Leser-Ausfall | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj07a_unbekannte_figur.py:5` | * Then: Die Box spielt die Überraschungs-Serie, trägt die Kennung in ``unknown.json`` ein und löscht den | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj07a_unbekannte_figur.py:24` | UEBERRASCHUNG = "c07d2e91a45b" | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj07a_unbekannte_figur.py:30` | audio.erzeuge_serie(medien, "ueberraschung", ["ton.wav"], serie_id=UEBERRASCHUNG, typ="ueberraschung", dauer_s=3... | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj07a_unbekannte_figur.py:44` | def test_unbekannter_tobie_spielt_die_ueberraschung_und_meldet_sich(box): | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj07a_unbekannte_figur.py:47` | assert a.serie_id == UEBERRASCHUNG and box.modus == "spielt" | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj07a_unbekannte_figur.py:124` | # die Überraschung hat ihren Zeiger gespeichert; die Zuordnung allein löscht den Eintrag nicht | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj15_leise_zeiten.py:28` | stufe4.ueberraschung(medien) | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj07b_app.py:8` | Entscheidung H (07.11.): Zwischen Auflegen und Zuordnung spielt die Box nichts (keine Überraschung, kein Ton | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj07b_app.py:30` | UEBERRASCHUNG = "c07d2e91a45b" | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj07b_app.py:128` | # Entscheidung H: nie die Überraschung und nie der Ton ``unbekannt`` dazwischen, nur der Lernton | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj07b_app.py:149` | async def test_abgelehnt_aus_der_verdrahtung_beendet_das_warten_und_die_ueberraschung_spielt(dienst): | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj07b_app.py:156` | assert f"abspielen {UEBERRASCHUNG}" in dienst.app.player.aufrufe | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj07b_app.py:172` | assert f"abspielen {UEBERRASCHUNG}" in dienst.app.player.aufrufe | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj07b_app.py:206` | assert f"abspielen {UEBERRASCHUNG}" in dienst.app.player.aufrufe | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj25_andocken.py:23` | stufe4.ueberraschung(medien) | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj04_andere_figur.py:27` | audio.erzeuge_serie(medien, "ueberraschung", ["ton.wav"], serie_id="c07d2e91a45b", typ="ueberraschung", dauer_s=... | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj08_figur_verrutscht.py:52` | audio.erzeuge_serie(medien, "ueberraschung", ["ton.wav"], serie_id="c07d2e91a45b", typ="ueberraschung", dauer_s=... | Ü-1 Box-Tests |
| `box/tests/cuj/test_konflikte.py:37` | stufe4.ueberraschung(medien) | Ü-1 Box-Tests |
| `box/tests/cuj/test_konflikte.py:114` | stufe4.ueberraschung(medien) | Ü-1 Box-Tests |
| `box/tests/cuj/test_cuj01_folge_mit_tracks.py:27` | audio.erzeuge_serie(medien, "ueberraschung", ["ton.wav"], serie_id="c07d2e91a45b", typ="ueberraschung", dauer_s=... | Ü-1 Box-Tests |
| `box/tests/integration/test_gui.py:172` | await warte(lambda: spielt_aus(port, "ueberraschung"), 10.0, "(Überraschung spielt)") | Ü-1 Box-Tests |
| `box/tests/integration/test_toene_mpd.py:27` | UEBERRASCHUNG = "c07d2e91a45b" | Ü-1 Box-Tests |
| `box/tests/integration/test_toene_mpd.py:29` | UID_NEU = "04ffeedd"  # unbekannt: Ton ``unbekannt`` und Überraschungs-Serie | Ü-1 Box-Tests |
| `box/tests/integration/test_toene_mpd.py:88` | await warte(lambda: _spielt(mpd.port), 6.0, "(Überraschung spielt)") | Ü-1 Box-Tests |
| `box/tests/integration/test_toene_mpd.py:91` | assert app.kern.session.serie_id == UEBERRASCHUNG | Ü-1 Box-Tests |
| `box/tests/integration/test_toene_mpd.py:184` | await warte(lambda: _spielt(mpd.port), 6.0, "(Überraschung spielt trotz hängendem Ton)") | Ü-1 Box-Tests |
| `box/tests/integration/test_sim_cli.py:34` | UEBERRASCHUNG = "c07d2e91a45b" | Ü-1 Box-Tests |
| `box/tests/integration/test_sim_cli.py:144` | await warte(lambda: spielt_aus(port, "ueberraschung"), 10.0, "(Überraschung spielt)") | Ü-1 Box-Tests |
| `box/tests/integration/test_resume_gesperrt.py:4` | Die Überraschung läuft beim ersten Auflegen, nach dem Neustart bleibt es still. | Ü-1 Box-Tests |
| `box/tests/integration/test_resume_gesperrt.py:53` | await warte(lambda: _ist(mpd.port, "play"), 10.0, "(Überraschung spielt)") | Ü-1 Box-Tests |
| `box/tests/integration/test_ton_abstand_mpd.py:49` | fr.place(UID_NEU)  # Ton `unbekannt`, danach die Überraschungs-Serie | Ü-1 Box-Tests |
| `box/tests/fixtures/stufe4.py:51` | def ueberraschung(medien: Path) -> None: | Ü-1 Box-Tests |
| `box/tests/fixtures/stufe4.py:52` | audio.erzeuge_serie(medien, "ueberraschung", ["ton.wav"], serie_id="c07d2e91a45b", typ="ueberraschung", dauer_s=... | Ü-1 Box-Tests |
| `box/tests/fixtures/dienst.py:28` | UEBERRASCHUNG = "c07d2e91a45b" | Ü-1 Box-Tests |
| `box/tests/fixtures/audio.py:111` | """Kleine Bibliothek: zwei normale Serien und eine Überraschungs-Serie.""" | Ü-1 Box-Tests |
| `box/tests/fixtures/audio.py:116` | erzeuge_serie(medien, "ueberraschung", ["ton-01.wav", "ton-02.wav"], serie_id="c07d2e91a45b", | Ü-1 Box-Tests |
| `box/tests/fixtures/audio.py:117` | name="Überraschung", typ="ueberraschung") | Ü-1 Box-Tests |
| `box/medien-beispiel/ueberraschung/serie.json:4` | "name": "Überraschung", | Ü-1 Box-Code |
| `box/medien-beispiel/ueberraschung/serie.json:5` | "typ": "ueberraschung", | Ü-1 Box-Code |
| `box/sounds/sprache/README.md:18` | - **`holen.wav`** (W1, 04.12., Entscheidung E7): „Ich hole das Hörspiel erst.“ Der Ton, wenn die Box ein fehlend... | Doku/Betrieb |
| `box/medien-sprache/README.md:4` | `track-test` (9d4c1e5a2f68), `ueberraschung` (e2a8b6d0c397). Format: MP3, mono, 48 kbit/s. | Doku/Betrieb |
| `box/medien-sprache/ueberraschung/serie.json:4` | "name": "Überraschung", | Ü-1 Box-Code |
| `box/medien-sprache/ueberraschung/serie.json:5` | "typ": "ueberraschung", | Ü-1 Box-Code |
| `box/src/tobibox/ha.py:129` | Nur normale Serien (die Überraschungs-Serie ist kein Ziel). Bei doppelten Namen hängt die Box ` (<id>)` an. | Ü-1 Box-Code |
| `box/src/tobibox/sync.py:1117` | raise _Abbruch("kein_platz", "schon die Überraschungs-Serie passt nicht") | Ü-1 Box-Code |
| `box/src/tobibox/events.py:45` | typ: Literal["normal", "ueberraschung"] | Ü-1 Box-Code |
| `box/src/tobibox/library.py:159` | if typ not in ("normal", "ueberraschung"): | bleibt (P7) |
| `box/src/tobibox/library.py:177` | ueberraschung_status: str | Ü-1 Box-Code |
| `box/src/tobibox/library.py:189` | def ueberraschung_status(serien: tuple[ev.Serie, ...]) -> str: | Ü-1 Box-Code |
| `box/src/tobibox/library.py:190` | kandidaten = [s for s in serien if s.typ == "ueberraschung"] | Ü-1 Box-Code |
| `box/src/tobibox/library.py:198` | def finde_ueberraschung(serien: tuple[ev.Serie, ...]) -> ev.Serie \| None: | Ü-1 Box-Code |
| `box/src/tobibox/library.py:199` | """Die einzige nicht leere Überraschungs-Serie (nur über ``typ``), sonst ``None``.""" | Ü-1 Box-Code |
| `box/src/tobibox/library.py:200` | return next((s for s in serien if s.typ == "ueberraschung"), None) if ueberraschung_status(serien) == "ok" else ... | Ü-1 Box-Code |
| `box/src/tobibox/library.py:493` | status = ueberraschung_status(ergebnis) | Ü-1 Box-Code |
| `box/src/tobibox/library.py:495` | logge("library", "ERROR", "ueberraschung_ungueltig", "fehler", daten={"grund": status}) | Ü-1 Box-Code |
| `box/src/tobibox/library.py:534` | return Bibliothek(ergebnis, ueberraschung_status(ergebnis)) | Ü-1 Box-Code |
| `box/src/tobibox/session.py:27` | spielt sie ab dem Lesezeichen; geht Holen nicht oder dauert es zu lange, gilt der **Rückfall** (K3). Kommt das Z... | Ü-1 Box-Code |
| `box/src/tobibox/session.py:96` | # Ziel, das für die Figur zuletzt gestartet wurde (auch Überraschungs-Serie) | Ü-1 Box-Code |
| `box/src/tobibox/session.py:292` | def _ueberraschung(z: Zustand) -> ev.Serie \| None: | Ü-1 Box-Code |
| `box/src/tobibox/session.py:293` | """Die einzige nicht leere Serie mit ``typ="ueberraschung"``, sonst ``None``.""" | Ü-1 Box-Code |
| `box/src/tobibox/session.py:294` | kandidaten = [s for s in z.serien if s.typ == "ueberraschung"] | Ü-1 Box-Code |
| `box/src/tobibox/session.py:607` | serie = _ueberraschung(z) | Ü-1 Box-Code |
| `box/src/tobibox/session.py:612` | serie = _ueberraschung(z) | Ü-1 Box-Code |
| `box/src/tobibox/session.py:617` | out.append(_prot("WARNING", "serie_fehlt", "ueberraschung", vorgang, uid=uid, serie=zuo.serie_id)) | Ü-1 Box-Code |
| `box/src/tobibox/session.py:620` | serie = _ueberraschung(z) | Ü-1 Box-Code |
| `box/src/tobibox/session.py:626` | _prot("WARNING", "folge_fehlt", "ueberraschung", vorgang, uid=uid, serie=zuo.serie_id, folge=zuo.folge) | Ü-1 Box-Code |
| `box/src/tobibox/session.py:630` | serie = _ueberraschung(z) | Ü-1 Box-Code |
| `box/src/tobibox/session.py:635` | "INFO", "zugeordnet", "ok" if eigenes_ziel else "ueberraschung", vorgang, uid=uid, | Ü-1 Box-Code |
| `box/src/tobibox/session.py:669` | out.append(_prot("ERROR", "ueberraschung_fehlt", "fehlerton", vorgang, art=art)) | Ü-1 Box-Code |
| `box/src/tobibox/session.py:728` | **Serie oder Folgen-Ziel fehlt:** Überraschung wie vor W1 (``serie_fehlt``/``folge_fehlt``); kommt das Ziel spät... | Ü-1 Box-Code |
| `box/src/tobibox/session.py:745` | # „Folgen-Ziel fehlt“ (Überraschung, S3 später). | Ü-1 Box-Code |
| `box/src/tobibox/session.py:752` | out.append(_prot("WARNING", art, "ueberraschung", f.vorgang, uid=f.uid, serie=zuo.serie_id, **({"folge": zuo.fol... | Ü-1 Box-Code |
| `box/src/tobibox/session.py:753` | ueb = _ueberraschung(z) | Ü-1 Box-Code |
| `box/src/tobibox/session.py:755` | _prot("INFO", "zugeordnet", "ueberraschung", f.vorgang, uid=f.uid, art="serie", ziel="serie", serie=ueb.id if ue... | Ü-1 Box-Code |
| `box/src/tobibox/session.py:759` | out.append(_prot("ERROR", "ueberraschung_fehlt", "fehlerton", f.vorgang, art="serie")) | Ü-1 Box-Code |
| `box/src/tobibox/session.py:800` | wenn es da ist (auch am Lesezeichen laut ``pointer``), sonst bei fehlender Serie oder Folge die Überraschung (wi... | Ü-1 Box-Code |
| `box/src/tobibox/session.py:810` | serie, art, folge = _ueberraschung(z), "serie", None | Ü-1 Box-Code |
| `box/src/tobibox/session.py:1328` | Läuft im Rückfall die Überraschung und ist das Ziel jetzt da, schaltet sie um (S3). ``letzte_datei`` merkt die Z... | Ü-1 Box-Code |
| `box/src/tobibox/session.py:1346` | """S3 (Design 7.2): Im Rückfall läuft die Überraschung, das Ziel des liegenden Tobies ist jetzt da. Nicht unter ... | Ü-1 Box-Code |
| `box/src/tobibox/session.py:1348` | ``spielt``: Zeiger der Überraschung speichern, Ton ``holen`` (bewusst über das laufende Hörspiel), Ziel ab Lesez... | Ü-1 Box-Code |
| `box/src/tobibox/session.py:1354` | ueb = _ueberraschung(z) | Ü-1 Box-Code |
| `box/src/tobibox/selftest.py:58` | status = library.ueberraschung_status(serien) | Ü-1 Box-Code |
| `box/src/tobibox/selftest.py:60` | return Pruefpunkt("medien", False, f"Überraschungs-Serie: {status}") | Ü-1 Box-Code |
| `box/src/tobibox/cli.py:176` | "ueberraschung": bib.ueberraschung_status, | Ü-1 Box-Code |
| `box/src/tobibox/cli.py:262` | "Medien:    {zustand}  {serien} Serien, {folgen} Folgen, Überraschung: {ueberraschung} ({pfad})".format(**st["me... | Ü-1 Box-Code |
| `homeassistant/README.md:62` | *   **Regeln, Vorrang:** `immer` (Überraschungs-Serie) vor `tobie` (jüngste Zuordnung zuerst; ein Folgen-Ziel ho... | Doku/Betrieb |
| `homeassistant/tests/test_websocket_api.py:247` | nas.serie("ue", "ue", "Überraschung", typ="ueberraschung") | Ü-2 HA-Tests |
| `homeassistant/tests/test_websocket_api.py:251` | assert [s["name"] for s in r["serien"]] == ["Anfang", "Der kleine Rabe", "Überraschung"] | Ü-2 HA-Tests |
| `homeassistant/tests/test_websocket_api.py:252` | assert r["ueberraschung"] == "leer" | Ü-2 HA-Tests |
| `homeassistant/tests/test_websocket_api.py:303` | await ok(api, "serie/create", name="U", typ="ueberraschung") | Ü-2 HA-Tests |
| `homeassistant/tests/test_websocket_api.py:304` | assert await fehler(api, "serie/create", name="U2", typ="ueberraschung") == "ueberraschung_existiert" | Ü-2 HA-Tests |
| `homeassistant/tests/test_websocket_api.py:463` | ue = (await ok(api, "serie/create", name="Überraschung", typ="ueberraschung"))["serie"]["id"] | Ü-2 HA-Tests |
| `homeassistant/tests/test_websocket_api.py:467` | assert await fehler(api, "zuordnung/set", uid=UID, ziel={"typ": "serie", "serie": ue}) == "ziel_ungueltig"  # Üb... | Ü-2 HA-Tests |
| `homeassistant/tests/test_websocket_api.py:630` | assert r["ueberraschung"] == "fehlt" | Ü-2 HA-Tests |
| `homeassistant/tests/test_altersfilter.py:6` | * Befehl 66 ``serie/alter_setzen``: setzen, löschen, ungültig, Recht, Überraschungs-Serie, Ereignis. | Ü-2 HA-Tests |
| `homeassistant/tests/test_altersfilter.py:127` | lege_serie(nas, "u_ueber", "Überraschung", ["u1.mp3"], typ="ueberraschung", art="hoerspiel", art_quelle="manuell") | Ü-2 HA-Tests |
| `homeassistant/tests/test_altersfilter.py:345` | async def test_setzen_bei_der_ueberraschungs_serie(normal, bestand, nas): | Ü-2 HA-Tests |
| `homeassistant/tests/test_altersfilter.py:347` | assert (r["serie"]["typ"], r["serie"]["alter_ab"]) == ("ueberraschung", 3) | Ü-2 HA-Tests |
| `homeassistant/tests/test_lernmodus.py:30` | nas.serie("ue", "ue", "Überraschung", typ="ueberraschung") | Ü-2 HA-Tests |
| `homeassistant/tests/test_lernmodus.py:93` | ({"typ": "serie", "serie": "ue"}, None, "ziel_ungueltig"),  # die Überraschungs-Serie ist verboten | Ü-2 HA-Tests |
| `homeassistant/tests/test_warteschlange.py:46` | nas.serie("ue", "ue", "Überraschung", typ="ueberraschung") | Ü-2 HA-Tests |
| `homeassistant/tests/test_warteschlange.py:131` | assert await fehler(admin, "warteschlange/set", box="box1", ziel={"typ": "serie", "serie": "ue"}) == "ziel_ungue... | Ü-2 HA-Tests |
| `homeassistant/tests/test_media.py:225` | async def test_ueberraschungs_serie(hass, integration, nas): | Ü-2 HA-Tests |
| `homeassistant/tests/test_media.py:227` | assert (await hub.medien.serien_liste())["ueberraschung"] == "fehlt" | Ü-2 HA-Tests |
| `homeassistant/tests/test_media.py:228` | await hub.medien.serie_anlegen("Überraschung", "ueberraschung") | Ü-2 HA-Tests |
| `homeassistant/tests/test_media.py:229` | assert (await hub.medien.serien_liste())["ueberraschung"] == "leer" | Ü-2 HA-Tests |
| `homeassistant/tests/test_media.py:231` | await hub.medien.serie_anlegen("Noch eine", "ueberraschung") | Ü-2 HA-Tests |
| `homeassistant/tests/test_media.py:232` | assert err.value.code == "ueberraschung_existiert" | Ü-2 HA-Tests |
| `homeassistant/tests/test_media.py:418` | assert erg["ueberraschung"] == "fehlt" | Ü-2 HA-Tests |
| `homeassistant/tests/test_media.py:652` | nas.serie("u", "u", "U", typ="ueberraschung") | Ü-2 HA-Tests |
| `homeassistant/tests/test_online_befehle.py:120` | ueberraschung = (await ok(admin, "serie/create", name="Überraschung", typ="ueberraschung"))["serie"]["id"] | Ü-2 HA-Tests |
| `homeassistant/tests/test_online_befehle.py:121` | assert await fehler(admin, "online/suchen", serie_id=ueberraschung) == "invalid_format"  # nur bei ``typ = normal`` | Ü-2 HA-Tests |
| `homeassistant/tests/test_auswahl.py:95` | sd("ue", typ="ueberraschung"), | Ü-2 HA-Tests |
| `homeassistant/tests/test_auswahl.py:159` | def test_ueberraschung_immer_bei_mehreren_alle_und_aktionen_fallen_weg(): | Ü-2 HA-Tests |
| `homeassistant/tests/test_auswahl.py:160` | serien = [sd("ue2", typ="ueberraschung", angelegt="2026-11-02T10:00:00Z"), sd("ue1", typ="ueberraschung", angele... | Ü-2 HA-Tests |
| `homeassistant/tests/test_auswahl.py:310` | """Serien ``rabe`` (a.mp3, b.mp3), ``zwei`` (c.mp3) und die Überraschungs-Serie ``ue`` (d.mp3); Box ``box1`` onl... | Ü-2 HA-Tests |
| `homeassistant/tests/test_auswahl.py:316` | pfad3 = nas.serie("ue", "ue", "Überraschung", ["d.mp3"], typ="ueberraschung") | Ü-2 HA-Tests |
| `homeassistant/tests/test_auswahl.py:727` | assert await fehler(admin, "serie/auf_boxen_setzen", serie_id="ue", auf_boxen=True) == "ueberraschung_immer" | Ü-2 HA-Tests |
| `homeassistant/tests/test_rechte_schutz.py:321` | # Schutz: Überraschungs-Serie als Ziel | Ü-2 HA-Tests |
| `homeassistant/tests/test_rechte_schutz.py:325` | async def test_folge_verschieben_in_die_ueberraschung_nur_admin(admin, normal, nas, integration): | Ü-2 HA-Tests |
| `homeassistant/tests/test_rechte_schutz.py:326` | nas.serie("ueb", "ueb", "Überraschung", [], typ="ueberraschung") | Ü-2 HA-Tests |
| `homeassistant/tests/test_bibliothek.py:348` | alt = {"serien", "ueberraschung", "geprueft_am", "pruefung_laeuft", "hinweise"} | Ü-2 HA-Tests |
| `homeassistant/tests/frontend/panel.test.mjs:56` | 'ueberraschung_immer', // Auswahl je Box (AW4, 01.12.): Befehl 67 | Ü-2 HA-Tests |
| `homeassistant/tests/frontend/panel.test.mjs:148` | test('serie/create mit anfrage_id; Überraschungs-Serie mit typ', async () => { | Ü-2 HA-Tests |
| `homeassistant/tests/frontend/panel.test.mjs:155` | await store.serieAnlegen('ueberraschung'); | Ü-2 HA-Tests |
| `homeassistant/tests/frontend/panel.test.mjs:156` | assert.equal(mock.letzter('tobibox/serie/create').typ, 'ueberraschung'); | Ü-2 HA-Tests |
| `homeassistant/tests/frontend/panel.test.mjs:592` | ['tobibox/serie/create', (st) => st.serieAnlegen('ueberraschung'), 'ueberraschung_existiert', { prompt: 'Ü' }], | Ü-2 HA-Tests |
| `homeassistant/tests/frontend/texte.test.mjs:370` | assert.ok(FEHLER.ueberraschung_immer && FEHLER.nichts_wartet); | Ü-2 HA-Tests |
| `homeassistant/tests/frontend/tobies.test.mjs:224` | assert.deepEqual(ids, ['serie:reise', 'serie:buch', 'serie:s1', 'serie:s2'], 'Vorgabe: zuletzt hinzugefügt zuers... | Ü-2 HA-Tests |
| `homeassistant/tests/frontend/technik.test.mjs:451` | assert.ok(!s.q('dialog[open]').textContent.includes('Überraschung'), 'die Überraschungs-Serie ist kein Ziel'); | Ü-2 HA-Tests |
| `homeassistant/tests/frontend/mock-hass.mjs:629` | if (s.typ !== 'normal') throw ungueltig('Überraschungs-Serie'); | Ü-2 HA-Tests |
| `homeassistant/tests/frontend/mock-hass.mjs:818` | s3: { id: 's3', name: 'Überraschung', typ: 'ueberraschung', ordner: 'Ueberraschung', pruefen: false, hinweise: [... | Ü-2 HA-Tests |
| `homeassistant/tests/frontend/mock-hass.mjs:820` | ueberraschung: 'ok', | Ü-2 HA-Tests |
| `homeassistant/tests/frontend/mock-hass.mjs:924` | if (s.typ === 'ueberraschung') throw fehler('ziel_ungueltig'); | Ü-2 HA-Tests |
| `homeassistant/tests/frontend/mock-hass.mjs:1003` | return { serien: seite.map(kurzMitVorschlaegen), gesamt, weitere: von + seite.length < gesamt, ueberraschung: b.... | Ü-2 HA-Tests |
| `homeassistant/tests/frontend/mock-hass.mjs:1080` | if (m.typ === 'ueberraschung' && Object.values(b.serien).some((s) => s.typ === 'ueberraschung')) throw fehler('u... | Ü-2 HA-Tests |
| `homeassistant/tests/frontend/mock-hass.mjs:1083` | if (m.typ === 'ueberraschung') b.ueberraschung = 'leer'; | Ü-2 HA-Tests |
| `homeassistant/tests/frontend/mock-hass.mjs:1093` | 'tobibox/serie/auf_boxen_setzen': (m) => { // Nr. 67: strenges bool, Recht alltag; die Überraschungs-Serie ist i... | Ü-2 HA-Tests |
| `homeassistant/tests/frontend/mock-hass.mjs:1096` | if (s.typ === 'ueberraschung') throw fehler('ueberraschung_immer'); | Ü-2 HA-Tests |
| `homeassistant/tests/frontend/mock-hass.mjs:1149` | return { eintrag: e, betroffene_tobies: tob.map(kurzTobie), ueberraschung: b.ueberraschung }; | Ü-2 HA-Tests |
| `homeassistant/tests/frontend/online_suche.test.mjs:143` | await assert.rejects(admin.hass.connection.sendMessagePromise({ type: 'tobibox/online/suchen', serie_id: 's3' })... | Ü-2 HA-Tests |
| `homeassistant/tests/frontend/online_suche.test.mjs:349` | test('Menü: „Online suchen“ im Menü des Eintrags und der Folge (Administrator, Fähigkeit, normaler Eintrag); nic... | Ü-2 HA-Tests |
| `homeassistant/tests/frontend/online_suche.test.mjs:362` | assert.equal(s.q('dialog.blatt[open] [data-menue="online"]'), null, 'Überraschungs-Serie'); | Ü-2 HA-Tests |
| `homeassistant/tests/frontend/serie.test.mjs:4` | * s2 „Bibi Blocksberg“ (bitte ansehen), s3 „Überraschung“. Dazu je Test Beispiele: lange Serie, Einzeltitel, Hör... | Ü-2 HA-Tests |
| `homeassistant/tests/frontend/serie.test.mjs:482` | assert.deepEqual(ziele.sort(), ['buch', 'lang', 'leer', 's2'], 'weder s1 (diese), lied (Einzeltitel) noch s3 (Üb... | Ü-2 HA-Tests |
| `homeassistant/tests/frontend/serie.test.mjs:499` | test('Verschieben: Administratoren sehen auch die Überraschungs-Serie; die Suche sendet text (nach kurzer Pause)... | Ü-2 HA-Tests |
| `homeassistant/tests/frontend/serie.test.mjs:503` | assert.ok(s.q('dialog.blatt[open] [data-wahl="s3"]'), 'Überraschung für Administratoren'); | Ü-2 HA-Tests |
| `homeassistant/tests/frontend/serie.test.mjs:736` | test('Rechte: ein Einzeltitel oder die Überraschungs-Serie bietet kein Zusammenführen als Ziel an, die Überrasch... | Ü-2 HA-Tests |
| `homeassistant/tests/frontend/serie.test.mjs:739` | assert.deepEqual(punkte(s), ['name', 'cover', 'papierkorb'], 'Überraschung: keine Art, kein Zusammenführen (Vert... | Ü-2 HA-Tests |
| `homeassistant/tests/frontend/serie.test.mjs:808` | assert.deepEqual(ziele, ['buch', 'lang', 'leer', 's2'], 'nicht s1, nicht den Einzeltitel, nicht die Überraschung'); | Ü-2 HA-Tests |
| `homeassistant/tests/frontend/serie.test.mjs:1096` | test('Alter: Menüpunkt „Alter festlegen“ nur mit Fähigkeit „alter“; auch für Nicht-Administratoren (Recht alltag... | Ü-2 HA-Tests |
| `homeassistant/tests/frontend/serie.test.mjs:1112` | assert.ok(punkte(ue).includes('alter'), 'auch die Überraschungs-Serie (AF-6)'); | Ü-2 HA-Tests |
| `homeassistant/tests/frontend/serie.test.mjs:1228` | test('Auswahl: der Punkt „Auf die Boxen“ steht nur mit der Fähigkeit `auswahl`, nicht bei der Überraschungs-Seri... | Ü-2 HA-Tests |
| `homeassistant/tests/frontend/serie.test.mjs:1241` | assert.equal(haekchen(u), null, 'die Überraschungs-Serie ist immer dabei: kein Häkchen'); | Ü-2 HA-Tests |
| `homeassistant/tests/frontend/serie.test.mjs:1288` | test('Auswahl: Nicht-Administrator darf das Häkchen setzen (Recht alltag); Fehler `zu_viele_aenderungen` und `ue... | Ü-2 HA-Tests |
| `homeassistant/tests/frontend/serie.test.mjs:1297` | s.m.failNext('tobibox/serie/auf_boxen_setzen', 'ueberraschung_immer'); | Ü-2 HA-Tests |
| `homeassistant/tests/frontend/serie.test.mjs:1300` | assert.ok(s.qa('.toast').some((t) => t.textContent.includes('immer auf den Boxen')), 'Text zur Überraschungs-Ser... | Ü-2 HA-Tests |
| `homeassistant/tests/fixtures/online/tonies_auszug.json:178` | "Die Überraschung", | Ü-2 HA-Tests |
| `homeassistant/tests/fixtures/online/tonies_auszug.json:751` | "Überraschung!", | Ü-2 HA-Tests |
| `homeassistant/custom_components/tobibox/services.yaml:84` | options: [normal, ueberraschung] | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/websocket_api.py:289` | @befehl("serie/create", {vol.Required("name"): _text, vol.Optional("typ"): vol.In(["normal", "ueberraschung"]), ... | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/media.py:257` | if typ not in ("normal", "ueberraschung") or not isinstance(folgen, list) or parse_iso(am) is None: | bleibt (P7) |
| `homeassistant/custom_components/tobibox/media.py:985` | roh_typ = roh.get("typ") if roh.get("typ") in ("normal", "ueberraschung") else "normal" | bleibt (P7) |
| `homeassistant/custom_components/tobibox/media.py:1089` | "ueberraschung": self.ueberraschung_status(), | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/media.py:1167` | if self.finde(serie_id).serie.typ == "ueberraschung": | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/media.py:1168` | raise TobiboxFehler("ueberraschung_immer")  # sie ist immer in der Auswahl: ein Häkchen ist sinnlos | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/media.py:1172` | if serie.typ == "ueberraschung": | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/media.py:1173` | raise TobiboxFehler("ueberraschung_immer") | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/media.py:1190` | def ueberraschung_status(self) -> str: | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/media.py:1191` | ue = [i for i in self.serien.values() if i.serie.typ == "ueberraschung"] | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/media.py:1277` | if typ == "ueberraschung" and any(i.serie.typ == "ueberraschung" for i in self.serien.values()): | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/media.py:1278` | raise TobiboxFehler("ueberraschung_existiert") | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/media.py:1491` | "ueberraschung": self.ueberraschung_status(), | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/media.py:1508` | if ziel_info.serie.typ == "ueberraschung" and not ist_admin(nutzer): | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/media.py:1509` | # Die Überraschungs-Serie bestimmt, was die Box beim unbekannten Tobie spielt: nur Administratoren (Vertrag W, 2.4) | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/services.py:218` | ("serie_anlegen", serie_anlegen, vol.Schema({vol.Required("name"): cv.string, vol.Optional("typ"): vol.In(["norm... | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/fehler.py:34` | "ueberraschung_existiert": 409, | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/fehler.py:65` | "ueberraschung_immer": 409, | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/hub.py:879` | """Prüft ein ``ziel`` (Vertrag W, 3.5): Struktur, Serie, Folge, Aktion; die Überraschungs-Serie ist verboten.""" | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/hub.py:890` | if info.serie.typ == "ueberraschung": | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/strings.json:136` | "ueberraschung_existiert": { | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/strings.json:137` | "message": "Es gibt schon eine Überraschungs-Serie." | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/strings.json:139` | "ueberraschung_immer": { | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/strings.json:140` | "message": "Die Überraschungs-Serie ist immer auf den Boxen. Ein Häkchen braucht sie nicht." | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/strings.json:490` | "description": "normal oder ueberraschung." | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/auswahl.py:179` | # 1. immer: die Überraschungs-Serie (bei ``mehrere`` alle). AW2-Annahme: Reihenfolge ältere zuerst, dann nach ID... | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/auswahl.py:180` | for sd in sorted((s for s in serien.values() if s.typ == "ueberraschung"), key=lambda s: (_zeit_schluessel(s.ang... | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/auswahl.py:200` | elif sd.typ != "ueberraschung": | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/auswahl.py:208` | elif sd.typ != "ueberraschung": | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/auswahl.py:225` | haken = [s for s in serien.values() if s.auf_boxen and s.typ != "ueberraschung" and s.id not in ganz_vergeben] | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/auswahl.py:233` | alte = [s for s in serien.values() if s.alter is not None and s.alter <= alter_grenze and s.typ != "ueberraschun... | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/auswahl.py:244` | if s.typ == "ueberraschung" or s.id in ganz_vergeben: | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/frontend/tobibox-panel.js:40` | ziel_ungueltig: 'Dieses Ziel ist nicht erlaubt (zum Beispiel die Überraschungs-Serie oder dieselbe Serie).', | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/frontend/tobibox-panel.js:49` | ueberraschung_existiert: 'Es gibt schon eine Überraschungs-Serie.', | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/frontend/tobibox-panel.js:247` | serien: [], ueberraschung: null, geprueftAm: null, pruefungLaeuft: false, | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/frontend/tobibox-panel.js:379` | Object.assign(this.s, { serien: r.serien, ueberraschung: r.ueberraschung, geprueftAm: r.geprueft_am, pruefungLae... | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/frontend/tobibox-panel.js:474` | const name = await this.ui.prompt({ titel: typ === 'ueberraschung' ? 'Überraschungs-Serie anlegen' : 'Neue Serie... | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/frontend/tobibox-panel.js:478` | if (typ === 'ueberraschung') p.typ = 'ueberraschung'; | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/frontend/tobibox-panel.js:549` | ? `${plural(tobies.length, 'Tobie zeigt', 'Tobies zeigen')} darauf. Trotzdem in den Papierkorb? Die Zuordnung bl... | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/frontend/tobibox-panel.js:558` | if (r.betroffene_tobies?.length) this.setHinweis(`${plural(r.betroffene_tobies.length, 'Tobie spielt', 'Tobies s... | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/frontend/tobibox-panel.js:578` | ? `${plural(tobies.length, 'Tobie zeigt', 'Tobies zeigen')} auf diese Serie oder ihre Folgen. Trotzdem in den Pa... | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/frontend/tobibox-panel.js:753` | const ja = await this.ui.confirm({ titel: 'Zuordnung lösen?', text: `${tobieLabel(z)} spielt danach die Überrasc... | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/frontend/tobibox-panel.js:1250` | ${w && s.ueberraschung === 'fehlt' ? html`<div class="karte"><p>Es gibt noch keine Überraschungs-Serie. Die Box ... | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/frontend/tobibox-panel.js:1251` | <button @click=${() => this.store.serieAnlegen('ueberraschung')}>Überraschungs-Serie anlegen</button></div>` : n... | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/frontend/tobibox-panel.js:1252` | ${s.ueberraschung === 'mehrere' ? html`<div class="banner warn">Es gibt mehr als eine Überraschungs-Serie.</div>... | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/frontend/tobibox-panel.js:1253` | ${s.ueberraschung === 'leer' ? html`<div class="banner info">Die Überraschungs-Serie ist noch leer.</div>` : not... | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/frontend/tobibox-panel.js:1261` | <span class="titel">${x.name}${x.typ === 'ueberraschung' ? html` <span class="marke">Überraschung</span>` : noth... | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/frontend/tobibox-panel.js:1587` | * Überraschungs-Serie), eingang, papierkorb, tobies (Kennung von Hand, Lernmodus, Zuordnungen), einstellungen, m... | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/frontend/tobibox-panel.js:1626` | ${w && s.ueberraschung === 'fehlt' ? html`<div class="karte"><p>Es gibt noch keine Überraschungs-Serie. Die Box ... | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/frontend/tobibox-panel.js:1627` | <button @click=${() => this.store.serieAnlegen('ueberraschung')}>Überraschungs-Serie anlegen</button></div>` : n... | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/frontend/tobibox-panel.js:1628` | ${s.ueberraschung === 'mehrere' ? html`<div class="banner warn">Es gibt mehr als eine Überraschungs-Serie.</div>... | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/frontend/tobibox-panel.js:1629` | ${s.ueberraschung === 'leer' ? html`<div class="banner info">Die Überraschungs-Serie ist noch leer.</div>` : not... | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/frontend/texte.js:100` | ueberraschung_immer: 'Die Überraschungs-Serie ist immer auf den Boxen. Ein Häkchen braucht sie nicht.', // Auswa... | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/frontend/texte.js:128` | ueberraschung_existiert: FALLBACK, | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/frontend/seiten/online.js:50` | /* Die Suche von Hand gibt es für Administratoren mit der Fähigkeit bei normalen Einträgen (nicht bei der Überra... | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/frontend/seiten/technik.js:278` | if (!await this.tu('serien', async () => { serien = ((await ctx.api('tobibox/serien/list', { limit: 200 })).seri... | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/frontend/seiten/tobies.js:357` | let neu = key === 'treffer' ? (r.folgen \|\| []) : (r.serien \|\| []).filter((s) => s.typ !== 'ueberraschung'); | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/frontend/seiten/serie.js:231` | * und für Nicht-Administratoren die Überraschungs-Serie (Vertrag 26). */ | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/frontend/seiten/serie.js:239` | const passt = (s) => s.id !== eigene && !s.einzeln && (nurNormal ? s.typ === 'normal' : (admin \|\| s.typ !== 'u... | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/frontend/seiten/serie.js:312` | const art = this.ctx.faehig('bibliothek') && s.typ !== 'ueberraschung'; | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/frontend/seiten/serie.js:319` | ...(this.ctx.faehig('alter') ? [{ id: 'alter', label: ALTER.menue, fn: () => this.alterAendern(ausloeser) }] : [... | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/frontend/seiten/serie.js:320` | ...(this._auswahlMoeglich(s) ? [{ id: 'auf_boxen', label: this._haekchenLabel(s), pressed: s.auf_boxen === true,... | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/frontend/seiten/serie.js:384` | const art = this.ctx.faehig('bibliothek') && s.typ !== 'ueberraschung'; | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/frontend/seiten/serie.js:567` | _auswahlMoeglich(s) { return this.ctx.faehig('auswahl') && s.typ !== 'ueberraschung'; } | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/translations/de.json:136` | "ueberraschung_existiert": { | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/translations/de.json:137` | "message": "Es gibt schon eine Überraschungs-Serie." | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/translations/de.json:139` | "ueberraschung_immer": { | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/translations/de.json:140` | "message": "Die Überraschungs-Serie ist immer auf den Boxen. Ein Häkchen braucht sie nicht." | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/translations/de.json:490` | "description": "normal oder ueberraschung." | Ü-2 HA-Code |
| `docs/timing.md:58` | auf die Überraschungs-Serie ist nicht nötig: Der gesperrte Tonie spielt sie von selbst. | Doku/Betrieb |
| `docs/designs/altersfilter.md:131` | `unauthorized` (Recht). Recht: **alltag** (A5, wie 38), auch für die Überraschungs-Serie (Tobias, AF-6). Setzen und | unklar |
| `docs/designs/altersfilter.md:204` | \| Überraschungs-Serie \| wie jeder Eintrag (AF-6) \| | unklar |
| `docs/designs/altersfilter.md:215` | \| **AF1** \| Backend: Feld `alter_hand` in `Serie` (3.1), reine Funktion `eintrags_alter` (2.), Kurzform-Felder... | unklar |
| `docs/designs/online-suche.md:347` | Überraschungs-Serie), auch bei Einzeltiteln (GR-23). | unklar |
| `docs/plan/uebergabe.md:42` | Überraschungs-Hörspiel). Mit dem Passwort entsperrt → **stabile UID** | Doku/Betrieb |
| `docs/plan/uebergabe.md:84` | Überraschungs-Ordner spielt sofort, LED zeigt „neue Figur" → auf der Handy-Seite | Doku/Betrieb |
| `docs/plan/uebergabe.md:91` | Kennung → immer Überraschungs-Ordner. Unterwegs ohne WLAN gilt Weg A, die | Doku/Betrieb |
| `docs/plan/stueckliste-und-psp.md:18` | - **3.10:** Entscheidung H (07.11.) aus `docs/designs/box-software.md`: Der Lernmodus wartet still. Legt Tobias ... | Doku/Betrieb |
| `docs/plan/stueckliste-und-psp.md:22` | - **3.13:** Entscheidung L (09.11.) aus `docs/designs/box-software.md`: Es spielen nie zwei Sachen gleichzeitig.... | Doku/Betrieb |
| `docs/plan/stueckliste-und-psp.md:209` | Überraschungs-Hörspiel. **Mit Passwort:** jede Figur einzeln, auch geborgte. | Doku/Betrieb |
| `docs/plan/stueckliste-und-psp.md:265` | 1. Unbekannte Figur liegt auf → Überraschungs-Ordner spielt sofort, LED-Ring | Doku/Betrieb |
| `docs/plan/stueckliste-und-psp.md:282` | Überraschungs-Ordner. | Doku/Betrieb |
| `docs/plan/stueckliste-und-psp.md:286` | Überraschungs-Ordner, die Zuordnung folgt zu Hause. | Doku/Betrieb |
| `docs/plan/stueckliste-und-psp.md:622` | - 5.10.1 Unbekannte Kennung → Überraschungs-Ordner + Meldung „neuer Tobie" | Doku/Betrieb |
| `docs/plan/stueckliste-und-psp.md:735` | \| **Lernmodus wartet still (3.10, H, 07.11.)** \| Im Lernmodus startet ein aufgelegter Tobie (bekannt oder unbe... | Doku/Betrieb |
| `docs/plan/stueckliste-und-psp.md:745` | \| **Serie löschen, Löschen mit Zuordnung (3.14)** \| Serie über den Papierkorb mit Rückfrage (Befehl `serie/del... | Doku/Betrieb |
| `docs/plan/stueckliste-und-psp.md:749` | \| **Rückfrage im Lernmodus, zweiter Lernmodus, Überraschungs-Serie (3.14)** \| Frist 180 s (mindestens 60 s ab ... | Doku/Betrieb |
| `docs/plan/stueckliste-und-psp.md:806` | \| **W1 Spielen während des Syncs: Resolve (04.12.)** \| EGM `docs/egm/spielen-waehrend-sync/`: Brainstorm S1–S8... | Doku/Betrieb |
| `docs/plan/stueckliste-und-psp.md:808` | \| **Ohne Überraschung: Entwurf Rev. 3 (04.12.)** \| Anlass: Abnahme W1-4, Befund B3 (neuer Tobie hört zuerst di... | Doku/Betrieb |
| `docs/plan/stueckliste-und-psp.md:850` | \| **Altersfilter: gebaut, Abnahme offen (23.11.)** \| Wunsch Tobias: Bibliothek nach Alter der Kinder filtern. ... | Doku/Betrieb |
| `docs/plan/psp-baum.html:386` | <li><span class="code">5.10.1</span>Unbekannt → Überraschung</li> | Doku/Betrieb |
| `docs/protocol/review-stufe0.md:117` | 1. Zuordnung auf eine Serie, die die Box noch nicht synchronisiert hat (data-model Festlegung 14): Das Kind hört... | unklar |
| `docs/betrieb/pi-installation.md:76` | `test-serie` (Serien-ID `5e1a0c7d9b31`), `lange-serie` (`7b3f2a6e8c14`), `track-test` (`9d4c1e5a2f68`), `ueberra... | Doku/Betrieb |
| `docs/betrieb/pi-installation.md:83` | - `box/medien-beispiel/` (Piepser) wird bewusst nicht kopiert: Die Serie `ueberraschung` hätte dort einen andere... | Doku/Betrieb |
| `docs/betrieb/mac-prototyp.md:77` | in `config.json` (er spielt die Überraschungs-Serie von selbst). Beende den Monitor mit `Ctrl+C`, danach | Doku/Betrieb |
| `docs/betrieb/mac-prototyp.md:144` | `ueberraschung`. Genaueres steht im Abschnitt „Sprach-Töne und gesprochene Testmedien“ vor Abschnitt 12. | Doku/Betrieb |
| `docs/betrieb/mac-prototyp.md:210` | Kennung der Karte hinzu. Eine Figur mit Zuordnung zu `ueberraschung` brauchst du nicht: Der | Doku/Betrieb |
| `docs/betrieb/mac-prototyp.md:211` | gesperrte Tonie spielt die Überraschungs-Serie von selbst. | Doku/Betrieb |
| `docs/betrieb/mac-prototyp.md:275` | - [ ] Gesperrten Tonie auflegen. Die Überraschung spielt („Überraschung! Das ist die Überraschungs-Serie.“, etwa... | Doku/Betrieb |
| `docs/betrieb/mac-prototyp.md:276` | - [ ] Im Protokoll steht eine Zeile `zugeordnet` mit `ergebnis` `ueberraschung` | Doku/Betrieb |
| `docs/betrieb/mac-prototyp.md:430` | - [ ] Zusätzlich bei CUJ 6: Die Zeile `zugeordnet` hat `ergebnis` `ueberraschung`. | Doku/Betrieb |
| `docs/betrieb/mac-prototyp.md:621` | \| `ueberraschung` \| `e2a8b6d0c397` \| „Überraschung! Das ist die Überraschungs-Serie.“ (4 s), Typ `ueberraschu... | Doku/Betrieb |
| `docs/betrieb/mac-prototyp.md:638` | Die gibt es im neuen Ordner nicht; solche Tobies spielen dann die Überraschung. Zwei Wege: | Doku/Betrieb |
| `docs/betrieb/mac-prototyp.md:747` | Überraschungs-Serie `e2a8b6d0c397`. Eine unbekannte ID (oder Folge) lehnt `tobibox sim` ab | Doku/Betrieb |
| `docs/betrieb/mac-prototyp.md:756` | Überraschung.“, `lernen_beginn` „Lernmodus an. Leg den neuen Tobie auf.“, `lernen_ende` | Doku/Betrieb |
| `docs/betrieb/mac-prototyp.md:893` | ### 12.5 Unbekannter Tobie: Überraschung, Meldung, Bestätigung | Doku/Betrieb |
| `docs/betrieb/mac-prototyp.md:898` | **Was du hörst:** Zuerst „Diesen Tobie kenne ich noch nicht. Hier ist eine Überraschung.“ (`unbekannt`), **bis | Doku/Betrieb |
| `docs/betrieb/mac-prototyp.md:899` | zum Ende**, und erst danach „Überraschung! Das ist die Überraschungs-Serie.“ (`ueberraschung`, 4 s). Die beiden | Doku/Betrieb |
| `docs/betrieb/mac-prototyp.md:901` | Zeile `zugeordnet` das Ergebnis `ueberraschung`; die Zeile `abspielen` mit Ergebnis `wartet_auf_toene` zeigt, dass | Doku/Betrieb |
| `docs/betrieb/mac-prototyp.md:904` | weg). **Was du hörst:** Der Ton spricht zu Ende, danach bleibt es still. Die Überraschung startet nicht. | Doku/Betrieb |
| `docs/betrieb/mac-prototyp.md:939` | den HA-Ersatz (Entscheidung H, 07.11.): Sie spielt weder die Überraschung noch den Ton | Doku/Betrieb |
| `docs/betrieb/mac-prototyp.md:943` | bekannter Tobie spielt sein Ziel, ein neuer die Überraschung mit dem Ton `unbekannt` und steht danach wieder | Doku/Betrieb |
| `docs/betrieb/mac-prototyp.md:951` | Überraschung). Vorher überlappte sich das (zum Beispiel „Lernmodus beendet.“ mit „Test-Serie, Folge drei.“). | Doku/Betrieb |
| `docs/betrieb/mac-prototyp.md:965` | Überraschung dazwischen; dann, sobald der Ton zu Ende ist (nie gleichzeitig), spielt der Tobie die Serie `test-s... | Doku/Betrieb |
| `docs/betrieb/mac-prototyp.md:983` | **Was du hörst:** Wie in a) (nur `lernen_ende`, keine Überraschung; die Folge beginnt erst nach dem Ton), dann n... | Doku/Betrieb |
| `docs/betrieb/mac-prototyp.md:1670` | danach zeigt er den normalen Zustand: grünes Atmen, denn die Überraschung spielt. Liegt vorher nichts auf der Bo... | Doku/Betrieb |
| `docs/betrieb/online-suche.md:35` | Die Boxen merken nichts davon. Cover, Beschreibung und Alter bleiben in Home Assistant und gehen nicht auf die B... | Doku/Betrieb |
| `docs/betrieb/pi-probelauf.md:168` | spielt die Ansage „den Tobie kenn ich noch nicht“ und die Überraschung. | Doku/Betrieb |
| `docs/betrieb/toene-liste.md:22` | \| `unbekannt` \| Ein unbekannter Tobie liegt auf, danach spielt die Überraschung \| „Diesen Tobie kenne ich noc... | Doku/Betrieb |
| `docs/betrieb/auswahl-je-box.md:15` | \| Überraschungs-Serie \| Die Überraschungs-Serie ist immer dabei. \| „Auf Box: immer“ \| | Doku/Betrieb |
| `docs/betrieb/auswahl-je-box.md:32` | Die Überraschungs-Serie kommt davor. Ein höherer Grund verdrängt einen niedrigeren. Braucht ein Eintrag Platz, d... | Doku/Betrieb |
| `docs/betrieb/auswahl-je-box.md:52` | Das Häkchen dürfen alle setzen, die die Alltags-Rechte haben. Bei der Überraschungs-Serie braucht es kein Häkche... | Doku/Betrieb |

## Zusatz: „immer“ im Zusammenhang mit der Auswahl

| Datei:Zeile | Kurzinhalt | Gruppe |
|---|---|---|
| `box/src/tobibox/auswahl.py:37` | GRUENDE = ("immer", "tobie", ...) | bleibt (P7) |
| `box/src/tobibox/auswahl.py:39` | UEBERSPRINGEN = ("immer", "tobie") | bleibt (P7) |
| `box/src/tobibox/auswahl.py:515` | if e.grund == "immer": (Box liest Grund) | bleibt (P7) |
| `box/tests/unit/test_auswahl.py:193` | plan([... "immer" ...]) Box-Planung | unklar |
| `box/tests/unit/test_auswahl.py:210` | plan([... "immer" ...]) Box-Planung | unklar |
| `box/tests/unit/test_auswahl.py:217` | plan([("ue","immer")]) Box-Planung | unklar |
| `box/tests/unit/test_auswahl.py:346` | ein = [... "immer" ...] Box-Planung | unklar |
| `box/tests/unit/test_sync_auswahl.py:292` | baue(... E("ue","immer") ...) | unklar |
| `box/tests/unit/test_sync_auswahl.py:303` | baue(... E("ue","immer") ...) | unklar |
| `homeassistant/custom_components/tobibox/auswahl.py:181` | aufnehmen(eintrag(sd, "immer")) HA erzeugt Grund immer | Ü-2 HA-Code |
| `homeassistant/custom_components/tobibox/const.py:432` | GRUENDE = ("immer", "tobie", ...) HA-Liste | unklar |
| `homeassistant/tests/test_auswahl.py:104` | Erwartungsliste ("ue","immer") | Ü-2 HA-Tests |
| `homeassistant/tests/test_auswahl.py:162` | reihe(b) == [("ue1","immer"), ...] | Ü-2 HA-Tests |
| `homeassistant/tests/test_auswahl.py:362` | serien_der == [("ue","immer")] | Ü-2 HA-Tests |
| `homeassistant/tests/test_auswahl.py:663` | Eintrag ("ue","immer",None) | Ü-2 HA-Tests |
| `homeassistant/tests/test_auswahl.py:673` | Eintrag ("ue","immer",None) | Ü-2 HA-Tests |
| `homeassistant/tests/test_auswahl.py:932` | serien_der == [("ue","immer"), ...] | Ü-2 HA-Tests |
| `homeassistant/tests/test_auswahl.py:1020` | auswahl_grund == "immer" | Ü-2 HA-Tests |
| `homeassistant/tests/test_auswahl.py:1177` | ("ue","immer") in serien_der | Ü-2 HA-Tests |

## Dateinamen mit „berraschung“

- `box/medien-beispiel/ueberraschung/` (Ordner, Beispiel-Medien): Ü-1 Box-Code
- `box/medien-sprache/ueberraschung/` (Ordner, Sprachmedien): Ü-1 Box-Code
- `docs/designs/ohne-ueberraschung.md` und `docs/egm/ohne-ueberraschung/`: bleiben (Design und Entstehung)
- Worktree-Kopien unter `.claude/worktrees/goofy-moore-b1b0aa/`: siehe Hinweis oben

## Festlegungen der Projektleitung zu den unklaren Stellen (04.12.)

- `box/tests/unit/test_library.py:188-189`: Ü-1 Box-Tests. Der Test prüft künftig, dass `typ = "ueberraschung"` wie `normal` gelesen wird (P7-Test).
- `box/tests/unit/test_auswahl.py:193, 210, 217, 346`, `test_sync_auswahl.py:292, 303`: Ü-1 Box-Tests. Grund `immer` wird wie `tobie` geplant; die Tests werden darauf umgestellt, ein Test bleibt als P7-Test.
- `homeassistant/custom_components/tobibox/const.py:432` (`GRUENDE` mit `immer`): Ü-2 HA-Code. HA sendet `immer` nicht mehr; der Wert entfällt aus `GRUENDE`.
- `firmware/tonie_test/config.example.h:44`: Kommentar; mit Ü-1 an das neue Verhalten anpassen, wenn er Box-Verhalten beschreibt, sonst bleibt er.
- `docs/protocol/review-stufe0.md:117`: Review-Dokument (Geschichte), bleibt.
- `docs/designs/altersfilter.md` (3 Stellen), `docs/designs/online-suche.md:347`: Doku. Mit dem Doku-Abgleich nach Ü-1/Ü-2 anpassen (Vermerk „Ohne Überraschung, 04.12.“).
- P7-Stellen ohne Treffer auf das Wort (`media.py:1603`, `eingang.py:1115`, `neu_einsortieren.py:360`, `online.py`): Ü-2 prüft die `typ`-Vergleiche dort einzeln (Design 6.2).
- Der Worktree `.claude/worktrees/…` ist eine alte Kopie und zählt nicht.
