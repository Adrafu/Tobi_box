"""Schneller Start (S2), reine Teile der Box-Kopie: Selbstprüfung, Schnittplan, Kapitel-Regeln, Copy-Zweig, ffmpeg-Befehl, ``stuecke.json``, Bündeln, Auswahl-Feld ``kopien``
(``docs/designs/schneller-start.md`` 4.2, 4.3, 5.1; ``docs/data-model.md`` 5). Ohne Hub, ohne Dateien, ohne ffmpeg."""

from __future__ import annotations

import copy
import json
from datetime import UTC, datetime, timedelta

import pytest

from custom_components.tobibox import auswahl, boxkopie_plan as bp
from custom_components.tobibox.const import AUSWAHL_TRACK_BYTES

# --------------------------------------------------------------------------
# Selbstprüfung (E7, P51)
# --------------------------------------------------------------------------

ENCODERS = " A....D libmp3lame            libmp3lame MP3 (MPEG audio layer 3) (codec mp3)\n V..... libx264 x264\n"
FILTERS = " ... silencedetect    A->A       Detect silence.\n ... volume  A->A  Change input volume.\n"
MUXERS = "  E segment         segment\n  E mp3 MP3 (MPEG audio layer 3)\n"
LAME = "Encoder libmp3lame [libmp3lame MP3 (MPEG audio layer 3)]:\n    General capabilities: delay small\nlibmp3lame AVOptions:\n  -reservoir         <boolean>    E...A....... Use bit reservoir. (default true)\n"


def test_selbstpruefung_alles_da():
    f = bp.lese_faehigkeiten("/x/ffmpeg", "/x/ffprobe", ENCODERS, FILTERS, MUXERS, LAME)
    assert f.verfuegbar and f.kodieren and f.grund is None
    assert "möglich" in f.protokoll() and "/x/ffmpeg" in f.protokoll()


@pytest.mark.parametrize(
    ("ffprobe", "encoders", "filters", "muxers", "lame", "verfuegbar", "grund"),
    [
        (None, ENCODERS, FILTERS, MUXERS, LAME, False, "kein_ffprobe"),
        ("/x/ffprobe", ENCODERS, FILTERS, "  E mp3 MP3\n", LAME, False, "kein_segment"),
        ("/x/ffprobe", ENCODERS, " ... volume A->A x\n", MUXERS, LAME, False, "kein_silencedetect"),
        ("/x/ffprobe", " V..... libx264 x264\n", FILTERS, MUXERS, LAME, True, "nur_schneiden"),  # ohne libmp3lame bleibt die Fähigkeit (P51)
        ("/x/ffprobe", ENCODERS, FILTERS, MUXERS, "", True, "nur_schneiden"),  # ohne die Option ``reservoir`` ebenso
        ("/x/ffprobe", "", "", "", "", False, "kein_segment"),  # leere Ausgaben: „kann es nicht“
    ],
)
def test_selbstpruefung_gruende(ffprobe, encoders, filters, muxers, lame, verfuegbar, grund):
    f = bp.lese_faehigkeiten("/x/ffmpeg", ffprobe, encoders, filters, muxers, lame)
    assert (f.verfuegbar, f.grund) == (verfuegbar, grund)


def test_selbstpruefung_ohne_ffmpeg():
    f = bp.lese_faehigkeiten(None, "/x/ffprobe", ENCODERS, FILTERS, MUXERS, LAME)
    assert not f.verfuegbar and f.grund == "kein_segment"
    assert not bp.Faehigkeiten().verfuegbar and bp.Faehigkeiten().grund == "kein_ffprobe"


# --------------------------------------------------------------------------
# Pausen (silencedetect)
# --------------------------------------------------------------------------

STILLE = """[silencedetect @ 0x1] silence_start: 99.2
[silencedetect @ 0x1] silence_end: 101.8 | silence_duration: 2.6
[silencedetect @ 0x1] silence_start: 400
[silencedetect @ 0x1] silence_end: 401.5 | silence_duration: 1.5
[silencedetect @ 0x1] silence_start: 880
noise ohne Bezug
"""


def test_pausen_lesen():
    p = bp.lese_pausen(STILLE, 900.0)
    assert [(x.start, x.ende) for x in p] == [(99.2, 101.8), (400.0, 401.5), (880.0, 900.0)]  # eine Pause ohne Ende reicht bis zur Dauer
    assert p[0].mitte == pytest.approx(100.5)
    assert bp.lese_pausen("", 10) == []


def test_pausen_befehl_ohne_shell_und_ohne_bild():
    b = bp.baue_pausen_befehl("ffmpeg", "/q/a.mp3", -35, 0.4)
    assert b[0] == "ffmpeg" and "-nostdin" in b and "silencedetect=noise=-35dB:d=0.4" in b[b.index("-af") + 1] and b[-1] == "-"


# --------------------------------------------------------------------------
# Abschnitte: Marken bei 2 min, dann alle 5 min; Mitte der nächsten Pause; harter Schnitt nur beim Kodieren
# --------------------------------------------------------------------------


def P(mitte, laenge=1.0):
    return bp.Pause(mitte - laenge / 2, mitte + laenge / 2)


def test_schnitt_naechste_pause_im_fenster():
    assert bp.finde_schnitt(120, [P(100), P(135), P(160)], 30) == 135  # 135 ist näher als 100
    assert bp.finde_schnitt(120, [P(60), P(65)], 30) == 65  # außerhalb ±30: im weiten Fenster ±120 s die längste, bei Gleichstand die nähere
    assert bp.finde_schnitt(120, [P(60, 1), P(200, 3)], 30) == 200  # im weiten Fenster gewinnt die längste Pause
    assert bp.finde_schnitt(120, [P(900)], 30) is None


def test_schnitt_copy_zweig_sucht_weiter_aber_nie_hart():
    assert bp.finde_schnitt(120, [P(380)], 30, copy=False) is None
    assert bp.finde_schnitt(120, [P(380)], 30, copy=True) == 380  # ±300 s nur im Copy-Zweig (P27)
    assert bp.finde_schnitt(120, [P(900)], 30, copy=True) is None


def test_abschnitte_marken_bei_2_dann_alle_5_minuten():
    pausen = [P(m) for m in (118, 421, 719, 1022)]
    p = bp.plane_schnitte(1200, None, pausen, True)
    assert p.kopie_art == "abschnitte" and p.hart == 0
    assert p.schnitt_zeiten == [118, 421, 719, 1022]
    assert [(round(s.start), round(s.ende)) for s in p.stuecke][0] == (0, 118)
    assert p.stuecke[-1].ende == 1200 and all(s.titel is None and s.kapitel is None for s in p.stuecke)


def test_abschnitte_ohne_pausen_kodieren_schneidet_hart_an_den_marken():
    p = bp.plane_schnitte(900, None, [], True)
    assert p.schnitt_zeiten == [120, 420, 720] and p.hart == 3


def test_abschnitte_copy_zweig_ohne_pause_schneidet_nie_hart():
    p = bp.plane_schnitte(900, None, [], False)
    assert p.schnitt_zeiten == [] and p.hart == 0 and len(p.stuecke) == 1  # kein harter Schnitt: ein langes Stück (P27)
    p2 = bp.plane_schnitte(900, None, [P(150), P(430)], False)
    assert p2.schnitt_zeiten == [150, 430]  # die Marken 120 und 420 finden die Pausen im Fenster ±300 s; 720 hat keine


def test_letztes_stueck_unter_einer_minute_wird_angehaengt():
    p = bp.plane_schnitte(745, None, [P(120), P(420), P(720)], True)
    assert p.schnitt_zeiten == [120, 420]  # ein Schnitt bei 720 ließe 25 s übrig
    p = bp.plane_schnitte(790, None, [P(120), P(420), P(720)], True)
    assert p.schnitt_zeiten == [120, 420, 720]  # 70 s bleiben stehen


def test_kurze_datei_ein_stueck_und_mindestabstand():
    assert bp.plane_schnitte(150, None, [P(120)], True).schnitt_zeiten == []  # Rest unter 60 s
    p = bp.plane_schnitte(600, None, [P(100), P(105)], True)  # zwei Pausen: nur eine wird gebraucht, der Abstand von 30 s gilt zum vorigen Schnitt
    assert all(b - a >= 30 for a, b in zip([0, *p.schnitt_zeiten], p.schnitt_zeiten, strict=False))


# --------------------------------------------------------------------------
# Kapitel (P26)
# --------------------------------------------------------------------------


def kap(*starts):
    return [(float(s), f"K{i}") for i, s in enumerate(starts, 1)]


def test_kapitel_bereinigen():
    assert bp.bereinige_kapitel_liste([(0, "a"), (50, "b"), (50, "doppelt"), (40, "rückwärts"), (-5, "neg"), (2000, "zu spät")], 1000) == [(0.0, "a"), (50.0, "b")]


def test_kapitel_ein_stueck_je_kapitel_mit_titel_und_nummer():
    p = bp.plane_schnitte(900, kap(0, 170, 400, 700), [], True)
    assert p.kopie_art == "kapitel"
    assert [(s.start, s.ende, s.titel, s.kapitel) for s in p.stuecke] == [(0, 170, "K1", 1), (170, 400, "K2", 2), (400, 700, "K3", 3), (700, 900, "K4", 4)]
    assert p.hart == 0 and not bp.braucht_pausen(kap(0, 170, 400, 700), 900)  # nichts über 3 min / 10 min: kein silencedetect nötig


def test_kapitel_unter_20_s_geht_ins_folgende_mit_titel_des_ersten():
    p = bp.plane_schnitte(900, kap(0, 100, 110, 400), [], True)
    nummern = [s.kapitel for s in p.stuecke]
    assert nummern == sorted(nummern) and p.stuecke[1].start == 100 and p.stuecke[1].ende == 400 and p.stuecke[1].titel == "K2"  # K2 (10 s) + K3: Titel/Nummer des ersten
    assert p.stuecke[-1].ende == 900


def test_letztes_kapitel_unter_20_s_geht_ins_vorige():
    p = bp.plane_schnitte(900, kap(0, 150, 500, 890), [], True)
    assert [(s.start, s.ende, s.kapitel) for s in p.stuecke] == [(0, 150, 1), (150, 500, 2), (500, 900, 3)]  # das letzte Kapitel (10 s) geht ins vorige


def test_erstes_kapitel_ueber_3_minuten_schneidet_zusaetzlich_bei_2_minuten():
    kapitel = kap(0, 400)
    assert bp.braucht_pausen(kapitel, 900)
    p = bp.plane_schnitte(900, kapitel, [P(118)], True)
    assert [(round(s.start), round(s.ende), s.kapitel) for s in p.stuecke] == [(0, 118, 1), (118, 400, 1), (400, 900, 2)]  # dasselbe Kapitel zählt für die Knöpfe einmal


def test_kapitel_ueber_10_minuten_wird_an_pausen_geteilt():
    kapitel = kap(0, 120, 1000)
    p = bp.plane_schnitte(1100, kapitel, [P(420), P(720)], True)
    teile = [s for s in p.stuecke if s.kapitel == 2]
    assert len(teile) >= 3 and all(s.titel == "K2" for s in teile)
    assert teile[0].start == 120 and teile[-1].ende == 1000


def test_ein_einzelnes_kapitel_zaehlt_nicht_als_kapitel():
    p = bp.plane_schnitte(900, [(0.0, "Nur eins")], [], True)
    assert p.kopie_art == "abschnitte"


# --------------------------------------------------------------------------
# ffmpeg-Befehl und Bitrate
# --------------------------------------------------------------------------


def test_bitrate_regeln():
    assert bp.kbit_fuer(2, True, 128, 64) == 128  # immer neu kodieren (B-212), auch bei niedriger Bitrate des Originals
    assert bp.kbit_fuer(1, True, 128, 64) == 64  # Mono
    assert bp.kbit_fuer(2, False, 128, 64) is None  # ohne libmp3lame nur schneiden


def test_b212_alter_schnitt_erkennen():
    def doc(kbit, art="einzeldatei", kb=(128,)):
        return {"kbit": kbit, "kopie_art": art, "stuecke": [{"bytes": int(k * 125 * 100), "dauer_s": 100.0} for k in kb]}

    assert bp.ist_alter_schnitt(doc(None), True, 128, 64)  # nur geschnitten: neu bauen
    assert not bp.ist_alter_schnitt(doc(128), True, 128, 64)
    assert not bp.ist_alter_schnitt(doc(None), False, 128, 64)  # HA kann nicht kodieren: bleibt
    assert bp.ist_alter_schnitt(doc(None, "tracks", (160, 160)), True, 128, 64)
    assert not bp.ist_alter_schnitt(doc(None, "tracks", (128, 64, 128)), True, 128, 64)  # gemischt Mono/Stereo neu kodiert
    assert bp.ist_alter_schnitt(doc(None, "tracks", ()), True, 128, 64)


def test_ffmpeg_befehl_kodieren():
    b = bp.baue_ffmpeg_befehl("ffmpeg", "/q/a.mp3", "/t/x", [120.0, 420.5], 128, {"REPLAYGAIN_TRACK_GAIN": "-3.00 dB"})
    assert b[0] == "ffmpeg" and "-nostdin" in b and b[b.index("-i") + 1] == "file:/q/a.mp3"
    for paar in (("-map", "0:a:0"), ("-map_metadata", "-1"), ("-c:a", "libmp3lame"), ("-b:a", "128k"), ("-reservoir", "0"), ("-f", "segment"), ("-segment_times", "120.000,420.500"),
                 ("-segment_start_number", "1"), ("-segment_format", "mp3"), ("-segment_format_options", "write_xing=0"), ("-reset_timestamps", "1"),
                 ("-metadata", "REPLAYGAIN_TRACK_GAIN=-3.00 dB"), ("-fflags", "+bitexact")):
        assert paar in list(zip(b, b[1:], strict=False)), paar  # ``-fflags +bitexact``: kein ``encoder=Lavf…`` (CH-6)
    assert b.index("-i") < b.index("-fflags") < b.index("segment"), "als Ausgabeoption (nach ``-i``, vor dem Ausgabeformat)"
    assert "-vn" in b and b[-1] == "file:/t/x/%03d.mp3"


def test_ffmpeg_befehl_nur_schneiden_und_breite_namen():
    b = bp.baue_ffmpeg_befehl("ffmpeg", "/q/a.mp3", "/t/x", [], None, {}, breit=True)
    assert ("-c:a", "copy") in list(zip(b, b[1:], strict=False)) and "libmp3lame" not in b and "-reservoir" not in b
    assert ("-segment_time", "1000000") in list(zip(b, b[1:], strict=False)) and "-segment_times" not in b
    assert b[-1] == "file:/t/x/%04d.mp3"
    assert (bp.dateiname(7, False), bp.dateiname(7, True)) == ("007.mp3", "0007.mp3")


# --------------------------------------------------------------------------
# stuecke.json (data-model 5, P49)
# --------------------------------------------------------------------------

QUELLE = {"bytes": 5000, "mtime_ns": 1, "dauer_s": 600.0}


def messungen(*dauern):
    return [{"datei": f"{i:03d}.mp3", "dauer_s": d, "bytes": int(d * 128 * 125)} for i, d in enumerate(dauern, 1)]


def test_stuecke_start_ist_die_summe_der_gemessenen_dauern():
    d = bp.baue_stuecke(kopie_art="abschnitte", quelle=QUELLE, kbit=128, messungen=messungen(120.026, 299.99, 180.0))
    assert [s["start_s"] for s in d["stuecke"]] == [0, 120.026, 420.016]
    assert [s["datei"] for s in d["stuecke"]] == ["001.mp3", "002.mp3", "003.mp3"] and d["stuecke"][0]["titel"] is None
    assert bp.pruefe_stuecke(d) == [] and bp.gesamtbytes(d) == sum(s["bytes"] for s in d["stuecke"])


def test_stuecke_mit_kapiteln():
    plan = bp.plane_schnitte(900, kap(0, 170, 600), [], True)
    d = bp.baue_stuecke(kopie_art="kapitel", quelle=QUELLE, kbit=None, messungen=messungen(170, 430, 300), plan=plan)
    assert [(s["kapitel"], s["titel"]) for s in d["stuecke"]] == [(1, "K1"), (2, "K2"), (3, "K3")] and d["kbit"] is None
    assert bp.pruefe_stuecke(d) == []


def test_pruefe_stuecke_lehnt_ab():
    gut = bp.baue_stuecke(kopie_art="abschnitte", quelle=QUELLE, kbit=128, messungen=messungen(100, 100))
    assert bp.pruefe_stuecke(gut) == []
    def kaputt(aendere):
        d = copy.deepcopy(gut)
        aendere(d)
        return bp.pruefe_stuecke(d)
    assert kaputt(lambda d: d.update(v=2))
    assert kaputt(lambda d: d.update(kopie_art="x"))
    assert kaputt(lambda d: d["stuecke"][1].update(start_s=105.0))  # Abstand zur Summe über 0,5 s (P49)
    assert not kaputt(lambda d: d["stuecke"][1].update(start_s=100.4))  # innerhalb ±0,5 s
    assert kaputt(lambda d: d["stuecke"][0].update(start_s=1.0))
    assert kaputt(lambda d: d["stuecke"][1].update(datei="007.mp3"))
    assert kaputt(lambda d: d["stuecke"][0].update(titel=5))
    assert kaputt(lambda d: d["stuecke"][0].pop("titel"))
    assert kaputt(lambda d: d["stuecke"][0].update(kapitel=1))  # ``kapitel`` nur bei ``kopie_art`` kapitel
    assert kaputt(lambda d: d.update(stuecke=[]))
    assert bp.pruefe_stuecke("kein Objekt") and bp.pruefe_stuecke(None)
    assert kaputt(lambda d: d["stuecke"][0].update(bytes=0))


def test_pruefe_stuecke_kapitel_aufsteigend():
    plan = bp.plane_schnitte(900, kap(0, 170, 600), [], True)
    d = bp.baue_stuecke(kopie_art="kapitel", quelle=QUELLE, kbit=128, messungen=messungen(170, 430, 300), plan=plan)
    assert bp.pruefe_stuecke(d) == []
    d["stuecke"][2]["kapitel"] = 1
    assert bp.pruefe_stuecke(d)


def test_plausibilitaet():
    assert bp.plausibel(messungen(100, 200, 300), 600.0, 128, 2, 0.2) is None
    assert bp.plausibel(messungen(100, 200, 300), 700.0, 128, 2, 0.2) == "unplausibel"  # Summe der Dauern weicht ab
    assert bp.plausibel([{"datei": "a", "dauer_s": 100, "bytes": 5000}], 100.0, 128, 2, 0.2) == "unplausibel"  # Größe passt nicht zur Bitrate
    assert bp.plausibel([{"datei": "a", "dauer_s": 100, "bytes": 5000}], 100.0, None, 2, 0.2) is None  # nur Schneiden: keine Größenprüfung
    assert bp.plausibel([], 100.0, 128, 2, 0.2) == "unplausibel"
    assert bp.plausibel([{"datei": "a", "dauer_s": 0, "bytes": 5}], 0.0, None, 2, 0.2) == "unplausibel"


def test_groesse_fuer_die_auswahl():
    assert bp.kopie_groesse_fuer_auswahl(3, 1000, 4096) == 1000 + 4 * 4096  # Stücke plus 4096 je Stück plus ``stuecke.json``


# --------------------------------------------------------------------------
# Bündeln (nur Hinzufügen; Entfernen sofort)
# --------------------------------------------------------------------------

JETZT = datetime(2026, 12, 7, 12, 0, tzinfo=UTC)


def buendel(alt, neu, **kw):
    args = dict(alt_serien={"s1"}, gebraucht={}, jetzt=JETZT, letzte=None, fenster_s=900, aufnehmen=True)
    args.update(kw)
    return bp.kopien_buendeln(alt, neu, **args)


def test_buendeln_entfernen_wirkt_sofort_und_ohne_voraussetzung():
    b = buendel({"s1": {"a", "b"}}, {"s1": {"a": 10}}, aufnehmen=False, letzte=JETZT)
    assert b.kopien == {"s1": {"a": 10}} and not b.zurueckgehalten  # b ist weg, a bleibt, obwohl die Voraussetzung fehlt (P21)


def test_buendeln_hinzufuegen_hoechstens_alle_15_minuten():
    b = buendel({"s1": {"a"}}, {"s1": {"a": 10, "b": 20}}, letzte=JETZT - timedelta(minutes=5))
    assert b.kopien == {"s1": {"a": 10}} and b.zurueckgehalten  # b wartet
    b = buendel({"s1": {"a"}}, {"s1": {"a": 10, "b": 20}}, letzte=JETZT - timedelta(minutes=16))
    assert b.kopien == {"s1": {"a": 10, "b": 20}} and b.bestand_durchgelassen and not b.zurueckgehalten
    b = buendel({"s1": {"a"}}, {"s1": {"a": 10, "b": 20}}, letzte=None)
    assert "b" in b.kopien["s1"]


def test_buendeln_gebrauchte_folge_geht_sofort():
    b = buendel({"s1": {"a"}}, {"s1": {"a": 10, "b": 20, "c": 30}}, gebraucht={"s1": {"b"}}, letzte=JETZT - timedelta(minutes=1))
    assert b.kopien == {"s1": {"a": 10, "b": 20}} and b.zurueckgehalten and not b.bestand_durchgelassen


def test_buendeln_neue_serie_nimmt_ihre_kopien_mit():
    b = buendel({}, {"s2": {"x": 5}}, alt_serien=set(), letzte=JETZT - timedelta(minutes=1))
    assert b.kopien == {"s2": {"x": 5}}  # die Serie kommt neu in die Auswahl: es geht ohnehin eine Revision hinaus


def test_buendeln_ohne_voraussetzung_nimmt_nichts_neu_auf():
    b = buendel({"s1": {"a"}}, {"s1": {"a": 10, "b": 20}}, aufnehmen=False, letzte=None)
    assert b.kopien == {"s1": {"a": 10}} and b.zurueckgehalten
    b = buendel({}, {"s2": {"x": 5}}, alt_serien=set(), aufnehmen=False)
    assert b.kopien == {} and b.zurueckgehalten


# --------------------------------------------------------------------------
# Auswahl: Feld ``kopien`` (mqtt-v1 3.9)
# --------------------------------------------------------------------------

JETZT_A = datetime(2026, 12, 7, 12, 0, tzinfo=UTC)


def sd(sid="s1", folgen=("a.mp3", "b.mp3"), kopien=None, **kw):
    return auswahl.SerieDaten(
        id=sid, ordner=kw.pop("ordner", "Ordner"), typ="normal", angelegt_am="2026-01-01T00:00:00Z", folgen=tuple(folgen),
        folge_bytes=kw.pop("folge_bytes", {"a.mp3": 1000, "b.mp3": 2000}), kopien=kopien or {}, **kw,
    )


def zuordnung_serie(sid="s1"):
    return {"u1": {"ziel": {"typ": "serie", "serie": sid}, "angelegt_am": "2026-11-01T00:00:00Z"}}


def rechne(serien, zuordnungen):
    return auswahl.berechne(serien, zuordnungen, alter_grenze=None, neu_ab=None, jetzt=JETZT_A)


def test_auswahl_ohne_kopien_hat_kein_feld_und_alte_id_bleibt():
    b = rechne({"s1": sd()}, zuordnung_serie())
    e = b.eintraege[0]
    assert "kopien" not in e and e["bytes"] == auswahl.AUSWAHL_SERIE_JSON_BYTES + 3000
    roh = [["s1", "Ordner", "tobie", None]]
    import hashlib
    assert auswahl.auswahl_id_von(b.eintraege) == hashlib.sha256(json.dumps(roh, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()[:16]


def test_auswahl_mit_kopien_rechnet_die_stuecke_statt_des_originals():
    b = rechne({"s1": sd(kopien={"b.mp3": 500})}, zuordnung_serie())
    e = b.eintraege[0]
    assert e["kopien"] == ["b.mp3"] and e["bytes"] == auswahl.AUSWAHL_SERIE_JSON_BYTES + 1000 + 500
    ohne = rechne({"s1": sd()}, zuordnung_serie()).eintraege[0]
    assert auswahl.auswahl_id_von([e]) != auswahl.auswahl_id_von([ohne])  # ``kopien`` zählt in der ``auswahl_id`` mit, nur wenn das Feld da ist


def test_auswahl_folgen_ziel_kopien_nur_aus_den_folgen_des_ziels():
    z = {"u1": {"ziel": {"typ": "folge", "serie": "s1", "folge": "a.mp3"}, "angelegt_am": "2026-11-01T00:00:00Z"}}
    e = rechne({"s1": sd(kopien={"a.mp3": 300, "b.mp3": 400})}, z).eintraege[0]
    assert e["folgen"] == ["a.mp3"] and e["kopien"] == ["a.mp3"] and e["bytes"] == auswahl.AUSWAHL_SERIE_JSON_BYTES + 300


def test_auswahl_eintrag_pruefung_kopien():
    ok = {"serie": "s1", "ordner": "O", "grund": "tobie", "bytes": 1}
    assert auswahl._eintrag_ok({**ok, "kopien": ["a"]})
    assert auswahl._eintrag_ok({**ok, "folgen": ["a", "b"], "kopien": ["a"]})
    assert not auswahl._eintrag_ok({**ok, "folgen": ["a"], "kopien": ["b"]})  # keine Teilmenge
    assert not auswahl._eintrag_ok({**ok, "kopien": "a"})
    assert not auswahl._eintrag_ok({**ok, "kopien": [1]})


def test_auswahl_kopien_kuerzen_gehaltener_eintraege():
    e = {"serie": "s1", "ordner": "O", "grund": "tobie", "bytes": 1, "kopien": ["a", "b"]}
    k = auswahl.Auswahl._kopien_kuerzen(e, {"s1": sd(kopien={"a": 1})})
    assert k["kopien"] == ["a"] and e["kopien"] == ["a", "b"]  # nicht verändert
    k = auswahl.Auswahl._kopien_kuerzen(e, {"s1": sd()})
    assert "kopien" not in k
    assert auswahl.Auswahl._kopien_kuerzen(e, {}) is e  # Serie nicht in der Bibliothek: unverändert (P21)


def test_track_bytes_konstante_unveraendert():
    assert AUSWAHL_TRACK_BYTES == 4096
