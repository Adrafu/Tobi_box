"""P3 Box Ordner-Kopie (``docs/designs/start-polster.md`` 6.2 bis 6.5, 9): ``stuecke.json`` mit ``kopie_art = tracks``, Bibliothek, Übertrag und Rückweg des Zeigers (T3),
Knöpfe über die Kapitel-Logik, Fassungswechsel im Warten am Ende. Treibt ``kopie``, ``library``, ``pointer`` und ``session`` (mit dem ``SitzungsHarnisch``)."""

from __future__ import annotations

import json
from copy import deepcopy
from dataclasses import replace

import pytest
from conftest import SitzungsHarnisch, mk_konfig, zeiger

from tobibox import events as ev
from tobibox import kopie as kp
from tobibox import library, pointer, session

# --- eine Ordner-Kopie: drei Tracks des Originals, sechs Stücke ---------------------------------------------------------
#   Track 0 (720 s): Stücke 1 bis 3 (120, 300, 300)   Track 1 (600 s): Stücke 4, 5 (300, 300)   Track 2 (100 s): Stück 6
QUELL = ("01 Teil 1.mp3", "02 Teil 2.mp3", "03 Teil 3.mp3")
QDAUER = (720.0, 600.0, 100.0)
D = (120.0, 300.0, 300.0, 300.0, 300.0, 100.0)
QT = (0, 0, 0, 1, 1, 2)
QS = (0.0, 120.0, 420.0, 0.0, 300.0, 0.0)
START = (0.0, 120.0, 420.0, 720.0, 1020.0, 1320.0)
FOLGE = "Hoerspiel"
STUECKE = tuple(f".box/{FOLGE}/{i:03d}.mp3" for i in range(1, 7))


def doc(**ueber):
    d = {
        "v": 1, "kopie_art": "tracks",
        "quelle": {
            "bytes": 3000, "mtime_ns": 5, "dauer_s": sum(QDAUER),
            "tracks": [{"datei": n, "bytes": 1000, "mtime_ns": 5, "dauer_s": q} for n, q in zip(QUELL, QDAUER)],
        },
        "kbit": 128,
        "stuecke": [
            {"datei": f"{i:03d}.mp3", "start_s": START[i - 1], "dauer_s": D[i - 1], "bytes": 100 + i, "titel": None, "quell_track": QT[i - 1], "quell_start_s": QS[i - 1]}
            for i in range(1, 7)
        ],
    }
    d.update(ueber)
    return d


def aendere(fn):
    d = deepcopy(doc())
    fn(d)
    return d


# --- Prüfung (6.2) -------------------------------------------------------------------------------------------------------


def test_gueltige_ordner_kopie_wird_gelesen():
    st = kp.parse_stuecke(doc())
    assert st is not None and st.kopie_art == "tracks"
    assert st.quell_tracks == QUELL and st.quell_track == QT and st.quell_start_s == QS and st.start_s == START
    assert st.kapitel_nr == (1, 1, 1, 2, 2, 3)  # 6.5: ``quell_track + 1``


@pytest.mark.parametrize(
    "fn",
    [
        lambda d: d["quelle"].pop("tracks"),
        lambda d: d["quelle"].__setitem__("tracks", []),
        lambda d: d["quelle"]["tracks"][0].pop("mtime_ns"),
        lambda d: d["quelle"]["tracks"].reverse(),  # nicht natürlich sortiert
        lambda d: d["stuecke"][2].pop("quell_track"),
        lambda d: d["stuecke"][2].pop("quell_start_s"),
        lambda d: d["stuecke"][3].__setitem__("quell_track", 0),  # sinkt nie: hier springt es zurück auf einen Track ohne Anschluss
        lambda d: d["stuecke"][5].__setitem__("quell_track", 3),  # hinter ``quelle.tracks``
        lambda d: [s.__setitem__("quell_track", 0 if s["quell_track"] == 1 else s["quell_track"]) for s in d["stuecke"]],
        lambda d: d["stuecke"][4].__setitem__("quell_start_s", 250.0),  # Lücke im Quell-Track
        lambda d: d["stuecke"][3].__setitem__("quell_start_s", 1.0),  # Quell-Track beginnt nicht bei 0
        lambda d: d["stuecke"][5].__setitem__("quell_track", 1),  # Track 2 ohne Stück
        lambda d: d["quelle"]["tracks"][1].__setitem__("dauer_s", 603.0),  # Plausibilität je Track: mehr als 2 s Abweichung
        lambda d: d["stuecke"][0].__setitem__("kapitel", 1),  # bei ``tracks`` kein ``kapitel``
    ],
)
def test_ungueltige_ordner_kopie_wird_abgelehnt(fn):
    assert kp.parse_stuecke(aendere(fn)) is None


def test_plausibilitaet_je_track_toleriert_zwei_sekunden():
    d = aendere(lambda d: d["quelle"]["tracks"][1].__setitem__("dauer_s", 601.9))
    assert kp.parse_stuecke(d) is not None


def test_unbekannte_kopie_art_gilt_nicht():
    assert kp.parse_stuecke(doc(kopie_art="kapitelchen")) is None


def test_einzeldatei_ohne_quell_felder_gilt_quell_track_0_und_start_s():
    einzel = {
        "v": 1, "kopie_art": "abschnitte", "quelle": {"bytes": 1, "mtime_ns": 1, "dauer_s": 720.0}, "kbit": None,
        "stuecke": [{"datei": f"{i:03d}.mp3", "start_s": s, "dauer_s": d, "bytes": 10, "titel": None} for i, (s, d) in enumerate(zip((0.0, 120.0, 420.0), (120.0, 300.0, 300.0)), 1)],
    }
    st = kp.parse_stuecke(einzel)
    assert st is not None and st.quell_track == (0, 0, 0) and st.quell_start_s == (0.0, 120.0, 420.0) and st.quell_tracks == ()


def test_vierstellige_nummern_ab_tausend_stuecken():
    d = {
        "v": 1, "kopie_art": "tracks",
        "quelle": {"bytes": 1, "mtime_ns": 1, "dauer_s": 1000.0, "tracks": [{"datei": "a.mp3", "bytes": 1, "mtime_ns": 1, "dauer_s": 1000.0}]},
        "kbit": None,
        "stuecke": [{"datei": f"{i:04d}.mp3", "start_s": float(i - 1), "dauer_s": 1.0, "bytes": 5, "titel": None, "quell_track": 0, "quell_start_s": float(i - 1)} for i in range(1, 1001)],
    }
    assert kp.parse_stuecke(d) is not None


# --- Übertrag und Rückweg als reine Regel (6.4) -----------------------------------------------------------------------


@pytest.mark.parametrize(
    "track, pos, stueck, im_stueck",
    [
        (0, 119.9, 0, 119.9),  # 0,1 s vor der Stückgrenze
        (0, 120.0, 1, 0.0),  # auf der Grenze
        (0, 120.1, 1, 0.1),
        (1, 0.0, 3, 0.0),  # Track 1 beginnt in Stück 4
        (1, 299.9, 3, 299.9),
        (1, 300.0, 4, 0.0),
        (2, 50.0, 5, 50.0),
        (0, 5000.0, 2, 4580.0),  # hinter dem Ende des Quell-Tracks: sein letztes Stück
    ],
)
def test_uebertrag_original_nach_stueck(track, pos, stueck, im_stueck):
    st = kp.parse_stuecke(doc())
    k, p = st.start_stueck(track, pos)
    assert (k, p) == (stueck, pytest.approx(im_stueck))
    assert kp.stueck_im_original(QT, QS, track, pos) == (stueck, pytest.approx(im_stueck))


def test_uebertrag_track_ausserhalb_hat_kein_stueck():
    assert kp.stueck_im_original(QT, QS, 3, 10.0) is None
    assert kp.parse_stuecke(doc()).start_stueck(3, 10.0) == (0, 0.0)


def test_rueckweg_stueck_nach_original():
    assert kp.original_im_stueck(QT, QS, 4, 12.5) == (1, 312.5)
    assert kp.original_im_stueck(QT, QS, 0, 0.0) == (0, 0.0)
    assert kp.original_im_stueck(QT, QS, 6, 0.0) is None


def test_start_stueck_einer_einzeldatei_wie_bisher():
    einzel = kp.parse_stuecke({
        "v": 1, "kopie_art": "abschnitte", "quelle": {"bytes": 1, "mtime_ns": 1, "dauer_s": 720.0}, "kbit": None,
        "stuecke": [{"datei": f"{i:03d}.mp3", "start_s": s, "dauer_s": d, "bytes": 10, "titel": None} for i, (s, d) in enumerate(zip((0.0, 120.0, 420.0), (120.0, 300.0, 300.0)), 1)],
    })
    assert einzel.start_stueck(0, 130.0) == (1, 10.0)
    assert einzel.start_stueck(2, 5.0) == (2, 5.0)  # alter Zeiger in Stück-Koordinaten


# --- Bibliothek (6.3, GB-10) -------------------------------------------------------------------------------------------


SJ = {"schema_version": 1, "id": "reihe", "name": "Reihe", "typ": "normal", "folgen": [FOLGE, "Zwei"], "angelegt_am": "2025-01-01T00:00:00Z"}
KOPIEN = {"reihe": frozenset({FOLGE})}


def baue(tmp_path, *, orig_tracks=3, stuecke_da=6, art_doc=None, teilfolgen=None, leerer_rumpf=False, original=True):
    """Serien-Ordner ``reihe`` mit der Ordner-Folge ``Hoerspiel`` (Original mit ``orig_tracks`` Tracks) und ihrer Kopie (``stuecke_da`` von 6 Stücken)."""
    o = tmp_path / "medien" / "reihe"
    o.mkdir(parents=True)
    (o / "serie.json").write_text(json.dumps(SJ))
    (o / "Zwei").mkdir()
    (o / "Zwei" / "01.mp3").write_bytes(b"z")
    if original:
        (o / FOLGE).mkdir()
        for n in QUELL[:orig_tracks]:
            (o / FOLGE / n).write_bytes(b"x" * 1000)
        if leerer_rumpf:
            for n in QUELL:
                (o / FOLGE / n).unlink()
    k = o / ".box" / FOLGE
    k.mkdir(parents=True)
    d = art_doc or doc()
    (k / "stuecke.json").write_text(json.dumps(d))
    for i in range(1, stuecke_da + 1):
        (k / f"{i:03d}.mp3").write_bytes(b"s" * (100 + i))
    if teilfolgen is not None:
        (tmp_path / "teilfolgen.json").write_text(json.dumps({"schema_version": 1, "folgen": {f"reihe/{FOLGE}": list(teilfolgen)}}))
    return tmp_path / "medien"


def serie(tmp_path, medien, kopien=KOPIEN, teilfolgen=None):
    b = library.lade_bibliothek(medien, kopien=kopien, leise=True, teilfolgen=(tmp_path / "teilfolgen.json") if teilfolgen else None)
    return next(s for s in b.serien if s.id == "reihe")


def test_bibliothek_original_voll_und_kopie_vollstaendig_gilt_die_kopie(tmp_path):
    s = serie(tmp_path, baue(tmp_path))
    assert s.kopie_art == {FOLGE: "tracks"} and s.tracks[FOLGE] == STUECKE
    assert s.start_s[FOLGE] == START and s.quell_track[FOLGE] == QT and s.quell_start_s[FOLGE] == QS and s.quell_tracks[FOLGE] == QUELL
    assert s.kapitel_nr[FOLGE] == (1, 1, 1, 2, 2, 3) and s.dauern[FOLGE] == D
    assert s.original_tracks[FOLGE] == QUELL
    assert not s.fehlende_tracks.get(FOLGE)


def test_bibliothek_leerer_rumpf_und_kopie_vollstaendig_gilt_die_kopie(tmp_path):
    s = serie(tmp_path, baue(tmp_path, leerer_rumpf=True))
    assert s.kopie_art == {FOLGE: "tracks"} and s.original_tracks == {}


def test_bibliothek_original_voll_und_kopie_halb_gilt_das_original(tmp_path):
    s = serie(tmp_path, baue(tmp_path, stuecke_da=4))
    assert FOLGE not in s.kopie_art and s.tracks[FOLGE] == tuple(f"{FOLGE}/{n}" for n in QUELL)
    assert s.start_s[FOLGE] == START and s.quell_tracks[FOLGE] == QUELL  # für den Rückweg trotzdem da


def test_bibliothek_original_halb_und_kopie_halb_gilt_das_original(tmp_path):
    m = baue(tmp_path, orig_tracks=1, stuecke_da=4, teilfolgen=QUELL)
    s = serie(tmp_path, m, teilfolgen=True)
    assert FOLGE not in s.kopie_art
    assert s.tracks[FOLGE] == tuple(f"{FOLGE}/{n}" for n in QUELL) and s.fehlende_tracks[FOLGE] == frozenset(f"{FOLGE}/{n}" for n in QUELL[1:])


def test_bibliothek_original_weg_und_kopie_halb_gilt_die_kopie_als_teilfolge(tmp_path):
    s = serie(tmp_path, baue(tmp_path, original=False, stuecke_da=4))
    assert s.kopie_art == {FOLGE: "tracks"} and FOLGE in s.folgen
    assert s.fehlende_tracks[FOLGE] == frozenset(STUECKE[4:])
    assert s.original_tracks == {}


def test_bibliothek_teilfolgen_json_gilt_nur_fuer_das_original(tmp_path):
    m = baue(tmp_path, original=False, stuecke_da=4, teilfolgen=QUELL)
    s = serie(tmp_path, m, teilfolgen=True)
    assert s.tracks[FOLGE] == STUECKE[:6] and s.fehlende_tracks[FOLGE] == frozenset(STUECKE[4:])  # Soll-Liste aus ``stuecke.json``, nicht aus der Datei


def test_bibliothek_kopie_ganz_original_halb_mit_soll_liste_der_zeiger_bleibt_pruefbar(tmp_path):
    """Die Namen des lokalen Originals stammen aus der Soll-Liste (``teilfolgen.json``), nicht aus dem halben Ordner: Zeiger in Track 3 startet nicht von vorn."""
    m = baue(tmp_path, orig_tracks=1, teilfolgen=QUELL)
    s = serie(tmp_path, m, teilfolgen=True)
    assert s.kopie_art == {FOLGE: "tracks"} and s.original_tracks[FOLGE] == QUELL
    assert pointer.uebertrag_grenze(s, FOLGE, 2) is None
    n = pointer.uebertrage_zeiger(s, zeiger("reihe", FOLGE, 0, 50.0, 1, track=2))
    assert (n.track, n.position_s) == (5, 50.0)


def test_bibliothek_kopie_ganz_original_halb_ohne_soll_liste_prueft_nur_was_da_ist(tmp_path):
    s = serie(tmp_path, baue(tmp_path, orig_tracks=1))
    assert s.original_tracks[FOLGE] == QUELL[:1] and pointer.uebertrag_grenze(s, FOLGE, 2) is None  # hinter der halben Liste: kein Befund


def test_bibliothek_unbekannte_kopie_art_zaehlt_nicht(tmp_path):
    s = serie(tmp_path, baue(tmp_path, art_doc=doc(kopie_art="zukunft")))
    assert FOLGE not in s.kopie_art and FOLGE not in s.start_s and s.tracks[FOLGE] == tuple(f"{FOLGE}/{n}" for n in QUELL)


def test_bibliothek_ohne_eintrag_in_kopien_gilt_das_original_quell_felder_sind_da(tmp_path):
    s = serie(tmp_path, baue(tmp_path), kopien={})
    assert FOLGE not in s.kopie_art and s.quell_track[FOLGE] == QT


def test_bibliothek_einzeldatei_hat_quell_track_0(tmp_path):
    o = tmp_path / "medien" / "reihe"
    o.mkdir(parents=True)
    (o / "serie.json").write_text(json.dumps({**SJ, "folgen": ["Buch.mp3"]}))
    (o / "Buch.mp3").write_bytes(b"x")
    k = o / ".box" / "Buch.mp3"
    k.mkdir(parents=True)
    d = {
        "v": 1, "kopie_art": "abschnitte", "quelle": {"bytes": 1, "mtime_ns": 1, "dauer_s": 420.0}, "kbit": None,
        "stuecke": [{"datei": "001.mp3", "start_s": 0.0, "dauer_s": 120.0, "bytes": 3, "titel": None}, {"datei": "002.mp3", "start_s": 120.0, "dauer_s": 300.0, "bytes": 3, "titel": None}],
    }
    (k / "stuecke.json").write_text(json.dumps(d))
    for n in ("001.mp3", "002.mp3"):
        (k / n).write_bytes(b"abc")
    s = serie(tmp_path, tmp_path / "medien", kopien={"reihe": frozenset({"Buch.mp3"})})
    assert s.kopie_art == {"Buch.mp3": "abschnitte"} and s.quell_track["Buch.mp3"] == (0, 0) and s.quell_start_s["Buch.mp3"] == (0.0, 120.0)
    assert "Buch.mp3" not in s.quell_tracks


# --- Zeiger: Übertrag, Speichern im Original, Fassungswechsel (6.4) -----------------------------------------------------

UID = "04bb2001"
UID_F = "04bb2002"
ZUORD = {UID: ev.Zuordnung("serie", "tr"), UID_F: ev.Zuordnung("folge", "tr", FOLGE)}
ORIG_TRACKS = tuple(f"{FOLGE}/{n}" for n in QUELL)
KOPIE_SERIE = ev.Serie(
    "tr", "tr", "normal", "tr", (FOLGE, "Zwei"), {FOLGE: STUECKE, "Zwei": ("Zwei",)}, {FOLGE: D, "Zwei": (600.0,)},
    kopie_art={FOLGE: "tracks"}, start_s={FOLGE: START}, kapitel_nr={FOLGE: (1, 1, 1, 2, 2, 3)},
    quell_tracks={FOLGE: QUELL}, quell_track={FOLGE: QT}, quell_start_s={FOLGE: QS}, original_tracks={FOLGE: QUELL},
)
ORIG_SERIE = ev.Serie(
    "tr", "tr", "normal", "tr", (FOLGE, "Zwei"), {FOLGE: ORIG_TRACKS, "Zwei": ("Zwei",)}, {FOLGE: QDAUER, "Zwei": (600.0,)},
    start_s={FOLGE: START}, quell_tracks={FOLGE: QUELL}, quell_track={FOLGE: QT}, quell_start_s={FOLGE: QS},
)


def harnisch(serien=(KOPIE_SERIE,), zeiger_liste=()):
    h = SitzungsHarnisch(serien=serien, konfig=False, zeiger=zeiger_liste)
    h.sende(ev.KonfigGeladen(mk_konfig({**ZUORD})))
    return h


def start(out) -> ev.Abspielen:
    (b,) = [x for x in out if isinstance(x, ev.Abspielen)]
    return b


@pytest.mark.parametrize(
    "t, p, track, position",
    [
        (0, 130.0, 1, 7.0),  # Rücksprung 3 s im Stück
        (0, 119.9, 0, 116.9),  # -0,1 s: noch Stück 1
        (0, 120.0, 1, 0.0),  # = Grenze: Stück 2, Rücksprung bei 0 begrenzt
        (0, 120.1, 1, 0.0),
        (1, 10.0, 3, 7.0),  # Track 2 des Originals: Stück 4
        (1, 350.0, 4, 47.0),
        (2, 50.0, 5, 47.0),
    ],
)
def test_uebertrag_ordner_zeiger_wird_beim_laden_in_ein_stueck_umgerechnet(t, p, track, position):
    h = harnisch(zeiger_liste=(zeiger("tr", FOLGE, 0, p, 1, track=t),))
    b = start(h.auflegen(UID))
    assert (b.datei, b.track, b.position_s) == (FOLGE, track, pytest.approx(position)) and b.tracks == STUECKE


def test_uebertrag_gilt_auch_fuer_den_folgen_zeiger():
    h = harnisch(zeiger_liste=(zeiger("tr", FOLGE, None, 350.0, 1, track=1, art="folge"),))
    b = start(h.auflegen(UID_F))
    assert (b.track, b.position_s) == (4, pytest.approx(47.0))


def test_zeiger_im_zustand_bleibt_im_original_nach_dem_start():
    h = harnisch(zeiger_liste=(zeiger("tr", FOLGE, 0, 350.0, 4, track=1),))
    h.auflegen(UID)
    z = h.z.zeiger[pointer.schluessel("serie", "tr", "")]
    assert (z.track, z.position_s, z.zaehler) == (1, 350.0, 4)


def test_speichern_rechnet_stueck_und_position_ins_original_zurueck():
    h = harnisch(zeiger_liste=(zeiger("tr", FOLGE, 0, 350.0, 1, track=1),))
    h.auflegen(UID)  # Stück 5, 47 s
    h.sende(ev.PlayerPosition("tr", FOLGE, 4, 60.0, True))
    out = h.sende(ev.Hauptknopf("kurz"))  # Pause speichert
    (sp,) = [x for x in out if isinstance(x, ev.ZeigerSpeichern)]
    assert (sp.datei, sp.track, sp.position_s) == (FOLGE, 1, 360.0)  # Quell-Track 1, 300 + 60
    z = h.z.zeiger[pointer.schluessel("serie", "tr", "")]
    assert (z.track, z.position_s) == (1, 360.0)


def test_speichern_beim_trackwechsel_ueber_die_track_grenze():
    h = harnisch(zeiger_liste=(zeiger("tr", FOLGE, 0, 5.0, 1, track=0),))
    h.auflegen(UID)
    out = h.sende(ev.TrackWechsel("tr", FOLGE, 3, gen=h.z.gen))  # Stück 4 = Anfang von Track 2 des Originals
    (sp,) = [x for x in out if isinstance(x, ev.ZeigerSpeichern)]
    assert (sp.track, sp.position_s) == (1, 0.0)


def test_speichern_aus_dem_original_bleibt_wie_es_ist():
    h = harnisch(serien=(ORIG_SERIE,), zeiger_liste=(zeiger("tr", FOLGE, 0, 350.0, 1, track=1),))
    b = start(h.auflegen(UID))
    assert b.tracks == ORIG_TRACKS and (b.track, b.position_s) == (1, pytest.approx(347.0))
    h.sende(ev.PlayerPosition("tr", FOLGE, 1, 360.0, True))
    out = h.sende(ev.Hauptknopf("kurz"))
    (sp,) = [x for x in out if isinstance(x, ev.ZeigerSpeichern)]
    assert (sp.track, sp.position_s) == (1, 360.0)


def test_alter_stueck_zeiger_einer_einzeldatei_wird_beim_lesen_weiter_erkannt():
    o = ev.Serie("o", "o", "normal", "o", ("Buch.mp3",), {"Buch.mp3": ("Buch.mp3",)}, {"Buch.mp3": (720.0,)}, start_s={"Buch.mp3": (0.0, 120.0, 420.0)})
    n = pointer.uebertrage_zeiger(o, zeiger("o", "Buch.mp3", 0, 10.0, 1, track=1))
    assert (n.track, n.position_s) == (0, 130.0)


def test_ordner_original_mit_einem_track_wird_nie_als_stueck_zeiger_gelesen():
    s = replace(ORIG_SERIE, tracks={FOLGE: (ORIG_TRACKS[0],), "Zwei": ("Zwei",)}, dauern={FOLGE: (720.0,), "Zwei": (600.0,)})
    z = zeiger("tr", FOLGE, 0, 10.0, 1, track=1)
    assert pointer.uebertrage_zeiger(s, z) == z


def test_track_ausserhalb_der_kopie_beginnt_die_folge_von_vorn_mit_protokollzeile():
    h = harnisch(zeiger_liste=(zeiger("tr", FOLGE, 0, 10.0, 1, track=7),))
    b = start(h.auflegen(UID))
    assert (b.datei, b.track, b.position_s) == (FOLGE, 0, 0.0)
    assert [x for x in h.alle if isinstance(x, ev.Protokoll) and x.ereignis == "zeiger_uebertrag" and x.daten["grund"] == "track_ausserhalb"]


def test_name_des_lokalen_originals_weicht_ab_folge_von_vorn_mit_protokollzeile():
    anders = replace(KOPIE_SERIE, original_tracks={FOLGE: ("00 Vorspann.mp3",) + QUELL})  # ein Track davor: Track 1 des Originals ist jetzt ein anderer
    h = harnisch(serien=(anders,), zeiger_liste=(zeiger("tr", FOLGE, 0, 350.0, 1, track=1),))
    b = start(h.auflegen(UID))
    assert (b.track, b.position_s) == (0, 0.0)
    assert [x for x in h.alle if isinstance(x, ev.Protokoll) and x.ereignis == "zeiger_uebertrag" and x.daten["grund"] == "name_weicht_ab"]
    assert pointer.uebertrag_grenze(KOPIE_SERIE, FOLGE, 1) is None and pointer.uebertrag_grenze(ORIG_SERIE, FOLGE, 99) is None


def test_restregel_mit_uebertragenem_ordner_zeiger():
    # Rest 10 s: Track 2 des Originals ist der letzte, Stück 6 dauert 100 s; bei 95 s im Track bleibt ein Rest von 5 s: die nächste Folge von vorn
    h = harnisch(zeiger_liste=(zeiger("tr", FOLGE, 0, 95.0, 1, track=2),))
    b = start(h.auflegen(UID))
    assert (b.datei, b.track, b.position_s) == ("Zwei", 0, 0.0)
    # Rest 100 s: weiter im Stück
    h = harnisch(zeiger_liste=(zeiger("tr", FOLGE, 0, 350.0, 1, track=1),))
    b = start(h.auflegen(UID))
    assert (b.datei, b.track) == (FOLGE, 4)


def test_abgelaufenes_lesezeichen_beginnt_von_vorn():
    z = replace(zeiger("tr", FOLGE, 0, 350.0, 1, track=1), benutzt_wall=1000.0)
    h = harnisch(zeiger_liste=(z,))
    h.uhr.vor(30 * 86400.0)
    b = start(h.auflegen(UID))
    assert (b.track, b.position_s) == (0, 0.0)


def test_ziel_traegt_original_koordinaten_und_die_ziel_phase_rechnet_das_stueck_aus():
    teil = replace(KOPIE_SERIE, soll=(FOLGE, "Zwei"), fehlende_tracks={FOLGE: frozenset(STUECKE[3:])})
    h = harnisch(serien=(teil,), zeiger_liste=(zeiger("tr", FOLGE, 0, 350.0, 1, track=1),))
    h.auflegen(UID)  # ohne Holen: die Sitzung fragt mit dem Lesezeichen am fehlenden Stück an
    bedarf = [x for x in h.alle if isinstance(x, ev.SyncBedarf) and x.grund == "ziel_fehlt" and x.ziel is not None and x.ziel.lesezeichen_folge == FOLGE]
    assert bedarf
    for b in bedarf:
        assert (b.ziel.lesezeichen_track, b.ziel.lesezeichen_position_s) == (1, 350.0)  # Original, nicht Stück 5
    st = kp.parse_stuecke(doc())
    assert st.start_stueck(1, 350.0)[0] == 4  # ``_ziel_kopie_start`` holt Stück 5 und 6


def test_fassungswechsel_im_warten_am_ende_rechnet_den_zeiger_ueber_das_original_um():
    teil = replace(KOPIE_SERIE, soll=(FOLGE, "Zwei"), fehlende_tracks={FOLGE: frozenset(STUECKE[4:])})
    h = harnisch(serien=(teil,), zeiger_liste=(zeiger("tr", FOLGE, 0, 10.0, 1, track=1),))  # Stück 4, das letzte vor der Lücke
    h.sende(ev.ZielHolen("tr", None, "laeuft"))
    h.auflegen(UID)
    h.sende(ev.FolgeZuEnde("tr", FOLGE, gen=h.z.gen, teil=True))  # Stück 5 fehlt: gewartet wird dort
    assert h.modus == "beendet" and (h.z.track, h.z.position_s) == (4, 0.0)
    # Die Kopie ist weg, das Original (drei Tracks, der erste fehlt hier nicht) gilt: Stück 5 = Anfang von 300 s im Track 1
    original = replace(ORIG_SERIE, soll=(FOLGE, "Zwei"), fehlende_tracks={FOLGE: frozenset({ORIG_TRACKS[1]})})
    h.sende(ev.BibliothekGeladen((original,)))
    assert (h.z.track, h.z.position_s) == (1, 300.0)


def test_fassungswechsel_vom_original_zur_kopie_im_warten_am_ende():
    original = replace(ORIG_SERIE, soll=(FOLGE, "Zwei"), fehlende_tracks={FOLGE: frozenset({ORIG_TRACKS[1]})})
    h = harnisch(serien=(original,), zeiger_liste=(zeiger("tr", FOLGE, 0, 5.0, 1, track=0),))
    h.sende(ev.ZielHolen("tr", None, "laeuft"))
    h.auflegen(UID)
    h.sende(ev.FolgeZuEnde("tr", FOLGE, gen=h.z.gen, teil=True))
    assert h.modus == "beendet" and (h.z.track, h.z.position_s) == (1, 0.0)
    teil = replace(KOPIE_SERIE, soll=(FOLGE, "Zwei"), fehlende_tracks={FOLGE: frozenset(STUECKE[3:])})
    h.sende(ev.BibliothekGeladen((teil,)))
    assert (h.z.track, h.z.position_s) == (3, 0.0)  # Track 1 des Originals beginnt in Stück 4


def test_fassung_halten_fuehrt_die_quell_felder_mit():
    h = harnisch()
    h.auflegen(UID)
    h.sende(ev.TrackWechsel("tr", FOLGE, 4, gen=h.z.gen))
    h.sende(ev.PlayerPosition("tr", FOLGE, 4, 10.0, True))
    h.sende(ev.BibliothekGeladen((ORIG_SERIE,)))  # die Kopie ist weg: die spielende Folge behält ihre Fassung samt Rückweg
    s = session._serie(h.z, "tr")
    assert s.kopie_art == {FOLGE: "tracks"} and s.quell_track == {FOLGE: QT} and s.quell_start_s == {FOLGE: QS} and s.quell_tracks == {FOLGE: QUELL}
    out = h.sende(ev.Hauptknopf("kurz"))
    (sp,) = [x for x in out if isinstance(x, ev.ZeigerSpeichern)]
    assert (sp.track, sp.position_s) == (1, 310.0)  # im Original, nicht in Stück-Koordinaten


# --- Knöpfe (6.5) ------------------------------------------------------------------------------------------------------


def test_vor_springt_zum_naechsten_quell_track():
    assert pointer.weiter(KOPIE_SERIE, "serie", FOLGE, 0, 0).track == 3  # Stück 1 -> Anfang von Track 2 (Stück 4)
    assert pointer.weiter(KOPIE_SERIE, "serie", FOLGE, 0, 2).track == 3
    assert pointer.weiter(KOPIE_SERIE, "serie", FOLGE, 0, 3).track == 5
    sp = pointer.weiter(KOPIE_SERIE, "serie", FOLGE, 0, 5)  # letzter Quell-Track: wie heute beim letzten Track, die nächste Folge
    assert (sp.datei, sp.track) == ("Zwei", 0)


def test_zurueck_in_stueck_3_von_quell_track_1_geht_zum_anfang_des_tracks():
    # 4 s im Stück 3, 124 + 300 ... Stück 3 beginnt 420 s im Track: 424 s im Track, also nicht unter 3 s: Anfang des Quell-Tracks (Stück 1)
    assert pointer.zurueck(FOLGE, 0, 2, 4.0, serie=KOPIE_SERIE).track == 0
    # in Stück 5 (300 s im Quell-Track 2) nach 4 s: Anfang von Quell-Track 2 (Stück 4)
    assert pointer.zurueck(FOLGE, 0, 4, 4.0, serie=KOPIE_SERIE).track == 3
    # in den ersten 3 s des Quell-Tracks 2: der vorige Quell-Track (sein erstes Stück)
    assert pointer.zurueck(FOLGE, 0, 3, 1.0, serie=KOPIE_SERIE).track == 0


def test_vor_im_letzten_stueck_eines_tracks_naechster_track_fehlt_und_wird_geholt():
    teil = replace(KOPIE_SERIE, soll=(FOLGE, "Zwei"), fehlende_tracks={FOLGE: frozenset(STUECKE[3:])})
    sp = pointer.weiter(teil, "serie", FOLGE, 0, 2, geholt=True)
    assert (sp.datei, sp.track, sp.fehlt) == (FOLGE, 3, True)


def test_vor_ueber_die_sitzung_springt_zum_naechsten_quell_track():
    h = harnisch(zeiger_liste=(zeiger("tr", FOLGE, 0, 5.0, 1, track=0),))
    h.auflegen(UID_F if False else UID)
    out = h.sende(ev.Weiter())
    assert start(out).track == 3 and h.z.track == 3
    out = h.sende(ev.Zurueck())  # unter 3 s im Quell-Track? Position 0 im neuen Track: voriger Quell-Track
    assert start(out).track == 0


# --- Einzeldatei-Kopie: Speichern im Original (T3) und Wiedereintritt mit ``tracks`` ---------------------------------------------

B = "buch.mp3"
E_STUECKE = tuple(f".box/{B}/{i:03d}.mp3" for i in (1, 2, 3))
EINZEL = ev.Serie(
    "ez", "ez", "normal", "ez", (B,), {B: E_STUECKE}, {B: (120.0, 300.0, 300.0)}, kopie_art={B: "abschnitte"}, start_s={B: (0.0, 120.0, 420.0)},
    quell_track={B: (0, 0, 0)}, quell_start_s={B: (0.0, 120.0, 420.0)},
)


@pytest.mark.parametrize("serie_", [EINZEL, replace(EINZEL, quell_track={}, quell_start_s={})])
def test_einzeldatei_kopie_speichert_im_original(serie_):
    h = SitzungsHarnisch(serien=(serie_,), konfig=False)
    h.sende(ev.KonfigGeladen(mk_konfig({"04cc3001": ev.Zuordnung("serie", "ez")})))
    h.auflegen("04cc3001")
    h.sende(ev.TrackWechsel("ez", B, 2, gen=h.z.gen))
    h.sende(ev.PlayerPosition("ez", B, 2, 20.0, True))
    out = h.sende(ev.Hauptknopf("kurz"))
    (sp,) = [x for x in out if isinstance(x, ev.ZeigerSpeichern)]
    assert (sp.track, sp.position_s) == (0, 440.0)  # start_s[2] + 20


def test_wiedereintritt_mit_ordner_kopie_vom_zeiger_im_original_bis_zum_naechsten_speichern():
    teil = replace(KOPIE_SERIE, soll=(FOLGE, "Zwei"), fehlende_tracks={FOLGE: frozenset(STUECKE[3:])})
    h = harnisch(serien=(teil,), zeiger_liste=(zeiger("tr", FOLGE, 0, 350.0, 1, track=1),))
    h.auflegen(UID)  # ohne Holen: Zeiger in Stück 5, das fehlt -> Warten am Ende (stilles Warten nach der Frist)
    assert h.modus == "beendet" and (h.z.track, h.z.position_s) == (4, 50.0)
    z0 = h.z.zeiger[pointer.schluessel("serie", "tr", "")]
    assert (z0.track, z0.position_s) == (1, 350.0)  # der Zeiger im Zustand bleibt im Original
    h.sende(ev.BibliothekGeladen((replace(teil, fehlende_tracks={}),)))
    assert h.modus == "spielt" and h.z.track == 4
    b = [x for x in h.alle if isinstance(x, ev.Abspielen)][-1]
    assert (b.track, b.position_s) == (4, pytest.approx(47.0))
    h.sende(ev.PlayerPosition("tr", FOLGE, 4, 60.0, True))
    out = h.sende(ev.Hauptknopf("kurz"))
    (sp,) = [x for x in out if isinstance(x, ev.ZeigerSpeichern)]
    assert (sp.track, sp.position_s) == (1, 360.0)


# --- Code-Review P3: CP-1 und CP-5 --------------------------------------------------------------------------------------------


def test_cp1_zurueck_in_beendet_speichert_in_der_gehaltenen_fassung():
    """Die Kopie läuft zu Ende (``beendet`` ohne Warten), dann kommt die Bibliothek ohne Kopie: ``Zurueck`` speichert nicht Stück-Koordinaten als Original."""
    ein = replace(KOPIE_SERIE, folgen=(FOLGE,), soll=(), tracks={FOLGE: STUECKE}, dauern={FOLGE: D})
    h = harnisch(serien=(ein,), zeiger_liste=(zeiger("tr", FOLGE, 0, 5.0, 1, track=2),))
    h.auflegen(UID_F)  # Serien-Tobie reicht hier nicht: Folgen-Tobie, keine nächste Folge
    h.sende(ev.TrackWechsel("tr", FOLGE, 5, gen=h.z.gen))
    h.sende(ev.FolgeZuEnde("tr", FOLGE, gen=h.z.gen))
    assert h.modus == "beendet" and h.z.medien_ziel is None
    h.sende(ev.BibliothekGeladen((replace(ORIG_SERIE, folgen=(FOLGE,)),)))  # die Kopie ist weg
    s = session._serie(h.z, "tr")
    assert s.kopie_art == {FOLGE: "tracks"}  # gehalten
    out = h.sende(ev.Zurueck())
    sp = [x for x in out if isinstance(x, ev.ZeigerSpeichern)]
    assert all(x.track <= 2 for x in sp)  # Original-Tracks 0 bis 2, nie Stück 5 als Original-Track


def test_cp5_neu_gebaute_kopie_derselben_art_rechnet_den_zeiger_im_warten_um():
    teil = replace(KOPIE_SERIE, soll=(FOLGE, "Zwei"), fehlende_tracks={FOLGE: frozenset(STUECKE[4:])})
    h = harnisch(serien=(teil,), zeiger_liste=(zeiger("tr", FOLGE, 0, 10.0, 1, track=1),))
    h.sende(ev.ZielHolen("tr", None, "laeuft"))
    h.auflegen(UID)
    h.sende(ev.FolgeZuEnde("tr", FOLGE, gen=h.z.gen, teil=True))
    assert h.modus == "beendet" and (h.z.track, h.z.position_s) == (4, 0.0)  # Stück 5 = Track 1 ab 300 s
    # neue Schnitte: Track 1 besteht jetzt aus Stück 4 (0 bis 450 s) und Stück 5 (ab 450 s); der Zeiger steht bei 300 s im Track
    d2 = (120.0, 300.0, 300.0, 450.0, 150.0, 100.0)
    neu = replace(
        teil, dauern={FOLGE: d2, "Zwei": (600.0,)}, start_s={FOLGE: (0.0, 120.0, 420.0, 720.0, 1170.0, 1320.0)},
        quell_start_s={FOLGE: (0.0, 120.0, 420.0, 0.0, 450.0, 0.0)}, fehlende_tracks={FOLGE: frozenset(STUECKE[4:])},
    )
    h.sende(ev.BibliothekGeladen((neu,)))
    # der Zeiger (Track 1 bei 300 s) liegt jetzt in Stück 4 (0 bis 450 s im Track); es ist da, die Sitzung spielt dort weiter (minus 3 s Rücksprung)
    b = [x for x in h.alle if isinstance(x, ev.Abspielen)][-1]
    assert h.modus == "spielt" and (b.track, b.position_s) == (3, pytest.approx(297.0))


# --- CR-6: Stand der Kopie fürs Journal, auch wenn das Original gilt -----------------------------------------------------


def test_kopie_stand_zaehlt_die_kopie_auch_wenn_das_original_gilt(tmp_path):
    m = baue(tmp_path, orig_tracks=1, stuecke_da=4, teilfolgen=QUELL)
    s = serie(tmp_path, m, teilfolgen=True)
    assert FOLGE not in s.kopie_art  # halbes Original gewinnt (K-1)
    assert library.kopie_stand(m, s, FOLGE) == {"original_lokal": True, "kopie_stuecke_gueltig": 4, "kopie_stuecke_fehlend": 2}


def test_kopie_stand_ohne_lokales_original(tmp_path):
    m = baue(tmp_path, original=False, stuecke_da=4)
    s = serie(tmp_path, m)
    assert library.kopie_stand(m, s, FOLGE) == {"original_lokal": False, "kopie_stuecke_gueltig": 4, "kopie_stuecke_fehlend": 2}


def test_kopie_stand_einzeldatei_original_lokal_und_ohne_kopie(tmp_path):
    o = tmp_path / "medien" / "reihe"
    o.mkdir(parents=True)
    (o / "serie.json").write_text(json.dumps({**SJ, "folgen": ["Buch.mp3"]}))
    (o / "Buch.mp3").write_bytes(b"x")
    s = serie(tmp_path, tmp_path / "medien")
    assert library.kopie_stand(tmp_path / "medien", s, "Buch.mp3") == {"original_lokal": True, "kopie_stuecke_gueltig": None, "kopie_stuecke_fehlend": None}
    assert library.kopie_stand(tmp_path / "medien", s, "gibtsnicht.mp3")["original_lokal"] is False


def test_stueck_stand_original_lokal_ist_nur_bei_tracks_kopie_bekannt():
    """Eine Kopie der Art ``kapitel`` oder ``abschnitte`` (Einzeldatei) zeigt in der Serie nicht, ob das Original da ist: ``None`` (unbekannt), nicht ``False``."""
    t = (".box/b.mp3/001.mp3", ".box/b.mp3/002.mp3")
    s = ev.Serie("x", "x", "normal", "x", ("b.mp3",), {"b.mp3": t}, dauern={"b.mp3": (10.0, 10.0)}, soll=("b.mp3",), kopie_art={"b.mp3": "abschnitte"}, start_s={"b.mp3": (0.0, 10.0)})
    assert pointer.stueck_stand(s, "b.mp3")["original_lokal"] is None
