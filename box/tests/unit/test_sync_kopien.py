"""Schneller Start im Sync (``docs/designs/schneller-start.md`` 5.2, 5.4, 5.5; Fundstellen P3, P20, P28, P30, P35, P37): echter rsync-Daemon, Testkopien aus ``tools/testkopie.py`` (ohne ffmpeg)."""

from __future__ import annotations

import asyncio
import importlib.util
import json
import shutil
import sys
from pathlib import Path

import pytest
from sync_helfer import dateien, rsync_daemon, schreibe  # noqa: F401  (Fixture)
from test_sync_auswahl import baue as baue_auswahl
from test_sync_auswahl import fertig, lauf
from test_sync_ziel import auswahl as auswahl_ziel
from test_sync_ziel import baue as baue_ziel
from test_sync_ziel import lauf as lauf_ziel
from test_sync_ziel import spion_rsync

from tobibox import auswahl as a
from tobibox import events as ev
from tobibox import kopie as kp
from tobibox import sync as s

pytestmark = pytest.mark.skipif(shutil.which("rsync") is None, reason="rsync nicht installiert")

_spec = importlib.util.spec_from_file_location("testkopie", Path(__file__).resolve().parents[2] / "tools" / "testkopie.py")
testkopie = importlib.util.module_from_spec(_spec)
sys.modules["testkopie"] = testkopie
_spec.loader.exec_module(testkopie)

FOLGE = "Buch.mp3"
LISTE = "a3f9c1e07b2d4856"
SERIE_JSON = {"schema_version": 1, "id": "reihe", "name": "Reihe", "typ": "normal", "folgen": [FOLGE, "Zwei.mp3"], "angelegt_am": "2025-01-01T00:00:00Z"}


@pytest.fixture(autouse=True)
def keine_loeschgrenze(monkeypatch):
    """Die Löschgrenze gilt erst ab 1 GB Medien-Bytes; die Tests arbeiten mit Bytes (wie in ``test_sync_auswahl``)."""
    monkeypatch.setattr(s, "MIN_MEDIEN_BYTES", 10**18)


@pytest.fixture
def grenzen(monkeypatch):
    monkeypatch.setattr(s, "MIN_MEDIEN_BYTES", 1)


def eintrag(ordner="reihe", kopien=None, folgen=None, serie="id-reihe"):
    d = {"serie": serie, "ordner": ordner, "grund": "tobie", "bytes": 0}
    if folgen is not None:
        d["folgen"] = folgen
    if kopien is not None:
        d["kopien"] = kopien
    return d


def nas(d, *, kopie=True, fremde=True, original=4000):
    """Serie auf dem NAS: Originale, Kopie von ``Buch.mp3``, auf Wunsch fremde und halbe Kopien."""
    q = d.quelle / "reihe"
    schreibe(q / "serie.json", json.dumps(SERIE_JSON))
    schreibe(q / FOLGE, b"o" * original)
    schreibe(q / "Zwei.mp3", b"z" * original)
    if kopie:
        testkopie.baue_testkopie(q, FOLGE, None, ohne_ffmpeg=True)
    if fremde:
        schreibe(q / ".box" / "Zwei.mp3" / "001.mp3", b"f" * 100)  # keine ``stuecke.json``: nicht holen
        schreibe(q / ".box" / "Zwei.mp3@abc" / "stuecke.json", b"{}")
        schreibe(q / ".box" / "Buch.mp3@testkopie" / "001.mp3", b"h" * 100)  # halbe Kopie


async def test_hauptlauf_holt_die_kopie_und_nicht_das_original_fremde_kopien_nie(rsync_daemon):
    d = rsync_daemon
    nas(d)
    sy, aus, sp = baue_auswahl(d, [eintrag(kopien=[FOLGE])])
    await lauf(sy)
    fertig(aus)
    da = dateien(d.box)
    assert {f"reihe/.box/{FOLGE}/{n}" for n in ("stuecke.json", "001.mp3", "002.mp3", "003.mp3")} <= da
    assert "reihe/serie.json" in da and "reihe/Zwei.mp3" in da
    assert f"reihe/{FOLGE}" not in da  # P3: das Original der aktiven Kopie kommt nicht
    assert not any("@" in p or p.startswith("reihe/.box/Zwei.mp3") for p in da)  # fremde, halbe und fehlende Kopien nie


async def test_ohne_stuecke_json_auf_dem_nas_gilt_das_original(rsync_daemon):
    """P29: Steht ``stuecke.json`` nicht in der Quellenliste (HA baut gerade neu), ist die Folge nicht aktiv: das Original kommt, ``.box/`` nicht."""
    d = rsync_daemon
    nas(d, kopie=False)
    schreibe(d.quelle / "reihe" / ".box" / FOLGE / "001.mp3", b"k" * 50)
    sy, aus, sp = baue_auswahl(d, [eintrag(kopien=[FOLGE])])
    await lauf(sy)
    fertig(aus)
    da = dateien(d.box)
    assert f"reihe/{FOLGE}" in da and not any(p.startswith("reihe/.box") for p in da)


async def test_filterreihenfolge_wie_im_design(rsync_daemon):
    d = rsync_daemon
    nas(d)
    sy, aus, sp = baue_auswahl(d, [eintrag(kopien=[FOLGE])])
    geschrieben: list[str] = []
    echt = s.schreibe_filter
    s.schreibe_filter = lambda pfad, text: (geschrieben.append(text), echt(pfad, text))[1]
    try:
        await lauf(sy)
    finally:
        s.schreibe_filter = echt
    fertig(aus)
    z = geschrieben[-1].splitlines()
    i_orig = z.index(f"- /reihe/{a.maskiere(FOLGE)}")
    i_box = z.index("+ /reihe/.box/")
    i_folge = z.index(f"+ /reihe/.box/{a.maskiere(FOLGE, ende=False)}/***")
    i_sperre = z.index("- /reihe/.box/***")
    i_serie = z.index("+ /reihe/")
    assert i_orig < i_box < i_folge < i_sperre < i_serie  # 5.2: Original aus, Kopie ein, übrige Kopien aus, dann die Includes der Serie
    assert z[-1] == "- *"


async def test_kopie_ohne_eintrag_in_kopien_wird_nicht_geholt(rsync_daemon):
    d = rsync_daemon
    nas(d)
    sy, aus, sp = baue_auswahl(d, [eintrag()])  # ohne ``kopien``: wie früher, nur das ``.box`` bleibt draußen
    await lauf(sy)
    fertig(aus)
    da = dateien(d.box)
    assert f"reihe/{FOLGE}" in da and not any(p.startswith("reihe/.box") for p in da)


async def test_spiegelmodus_laesst_box_ordner_aus(rsync_daemon):
    d = rsync_daemon
    nas(d)
    from sync_helfer import Ereignisse

    aus = Ereignisse()
    sy = s.Sync(d.konfig("medien"), d.box, ausgabe=aus, partial_dir=d.partial)
    sy.setze_netz("home")
    sy.setze_lader(False)
    assert await sy.start("ha")
    await sy.warte_ende()
    assert aus.abbruch() is None, aus.abbruch()
    da = dateien(d.box)
    assert f"reihe/{FOLGE}" in da and not any(p.startswith("reihe/.box") for p in da)  # P35


async def test_ziel_phase_fall_a_ein_aufruf_start_bei_stueck_1(rsync_daemon):
    d = rsync_daemon
    nas(d)
    w = baue_ziel(d, [eintrag(kopien=[FOLGE], folgen=[FOLGE])], fertig=False)
    aufrufe = spion_rsync(w, d)
    await lauf_ziel(w, ziel=ev.Ziel("id-reihe", ordner="reihe", folge=FOLGE))
    assert w.enden and w.enden[-1][1] is None
    erster = aufrufe[0]
    assert not erster["liste"]  # kein Z0
    assert {f"reihe/.box/{FOLGE}/stuecke.json", f"reihe/.box/{FOLGE}/001.mp3", "reihe/serie.json"} <= erster["neu"]
    assert not any(p.endswith("002.mp3") for p in erster["neu"])
    da = w.da_alle
    assert da and da[0] == f"reihe/.box/{FOLGE}/001.mp3"  # Stück 1 gemeldet, erst als ``stuecke.json`` da war (P23)
    assert f"reihe/{FOLGE}" not in dateien(d.box) and f"reihe/{FOLGE}" not in da  # das Original kommt in keinem Schritt


async def test_ziel_phase_fall_b_zwei_aufrufe_stueck_k_und_k_plus_1(rsync_daemon):
    d = rsync_daemon
    nas(d)
    w = baue_ziel(d, [eintrag(kopien=[FOLGE])], fertig=False)
    aufrufe = spion_rsync(w, d)
    # gespeicherte Position 130 s: Stück 2 (Stücke von 120, 300, 300 s), Position darin 10 s
    ziel = ev.Ziel("id-reihe", ordner="reihe", folge=None, lesezeichen_folge=FOLGE, lesezeichen_track=0, lesezeichen_position_s=130.0)
    await lauf_ziel(w, ziel=ziel)
    assert w.enden and w.enden[-1][1] is None
    assert not any(c["liste"] for c in aufrufe[:2])
    a1, a2 = aufrufe[0], aufrufe[1]
    assert f"reihe/.box/{FOLGE}/stuecke.json" in a1["neu"] and "reihe/serie.json" in a1["neu"] and not any(p.endswith(".mp3") for p in a1["neu"])
    assert a2["neu"] == {f"reihe/.box/{FOLGE}/002.mp3", f"reihe/.box/{FOLGE}/003.mp3"}  # Stück k und k+1
    assert w.da_alle[0] == f"reihe/.box/{FOLGE}/002.mp3"
    assert f"reihe/{FOLGE}" not in dateien(d.box)


async def test_ziel_phase_rueckfall_ohne_stuecke_json_holt_das_original(rsync_daemon):
    """P37: Nach Aufruf 1 liegt keine ``stuecke.json`` der Start-Folge vor: die Folge kommt als Original (alter Ablauf mit Z0)."""
    d = rsync_daemon
    nas(d, kopie=False, fremde=False)
    w = baue_ziel(d, [eintrag(kopien=[FOLGE], folgen=[FOLGE])], fertig=False)
    aufrufe = spion_rsync(w, d)
    await lauf_ziel(w, ziel=ev.Ziel("id-reihe", ordner="reihe", folge=FOLGE))
    assert w.enden and w.enden[-1][1] is None
    assert f"reihe/{FOLGE}" in dateien(d.box)
    assert any(c["liste"] for c in aufrufe)  # Z0 im alten Ablauf
    assert not any(p.startswith("reihe/.box") for p in dateien(d.box))


async def test_ziel_phase_rest_holt_weitere_folgen_ohne_das_original_der_kopie(rsync_daemon):
    d = rsync_daemon
    nas(d)
    w = baue_ziel(d, [eintrag(kopien=[FOLGE])], fertig=False)
    await lauf_ziel(w, ziel=ev.Ziel("id-reihe", ordner="reihe", folge=None))
    assert w.enden and w.enden[-1][1] is None
    da = dateien(d.box)
    assert "reihe/Zwei.mp3" in da and f"reihe/{FOLGE}" not in da
    assert all(f"reihe/.box/{FOLGE}/{n}" in da for n in ("001.mp3", "002.mp3", "003.mp3", "stuecke.json"))
    assert not any("@" in p or p.startswith("reihe/.box/Zwei.mp3") for p in da)


# --- Löschen: ``r`` und ``k`` (5.4) --------------------------------------------------------------------------------


def _box_mit_original(d):
    schreibe(d.box / "reihe" / "serie.json", json.dumps(SERIE_JSON))
    schreibe(d.box / "reihe" / FOLGE, b"o" * 4000)
    schreibe(d.box / "reihe" / "Zwei.mp3", b"z" * 4000)


async def test_r_das_original_wird_ersetzt_auch_wenn_der_tobie_aufliegt_und_steht_nicht_im_protokoll(rsync_daemon):
    d = rsync_daemon
    nas(d)
    _box_mit_original(d)
    wall = 1_800_000_000.0
    sy, aus, sp = baue_auswahl(d, [eintrag(kopien=[FOLGE])], zeit=lambda: (wall, True))
    sy.setze_feste_ziele([ev.Ziel("id-reihe", ordner="reihe")])  # P20: der Ordner des aufliegenden Tobies ist fest, ``r`` gilt je Folge
    await lauf(sy)
    fertig(aus)
    da = dateien(d.box)
    assert f"reihe/{FOLGE}" not in da and f"reihe/.box/{FOLGE}/001.mp3" in da and "reihe/Zwei.mp3" in da
    assert sp.geloescht_letzte_24h(wall) == 0  # ``r`` kommt nicht ins 24-Stunden-Protokoll (P28)


async def test_r_nicht_wenn_mpd_das_original_spielt(rsync_daemon):
    d = rsync_daemon
    nas(d)
    _box_mit_original(d)
    sy, aus, sp = baue_auswahl(d, [eintrag(kopien=[FOLGE])], aktuell=f"reihe/{FOLGE}")
    await lauf(sy)
    assert (d.box / "reihe" / FOLGE).exists()  # die spielende Datei bleibt (MPD-Pfadvergleich), die Kopie kommt


async def test_r_zaehlt_nicht_zur_25_prozent_grenze(rsync_daemon, grenzen):
    """P28: Das Original (``r``) ist die ganze Löschliste und größer als 25 % der Medien; trotzdem läuft der Sync ohne Bestätigung."""
    d = rsync_daemon
    nas(d, fremde=False, original=50_000)
    _box_mit_original(d)
    schreibe(d.box / "reihe" / FOLGE, b"o" * 50_000)
    sy, aus, sp = baue_auswahl(d, [eintrag(kopien=[FOLGE])])
    await lauf(sy)
    assert aus.abbruch() is None, aus.abbruch()
    assert not (d.box / "reihe" / FOLGE).exists()


async def test_k_kopie_ohne_eintrag_geht_nach_24_stunden(rsync_daemon):
    d = rsync_daemon
    nas(d, fremde=False)
    _box_mit_original(d)
    # die Kopie liegt schon auf der Box, die Auswahl führt sie nicht mehr
    shutil.copytree(d.quelle / "reihe" / ".box", d.box / "reihe" / ".box")
    wall = 1_800_000_000.0
    sy, aus, sp = baue_auswahl(d, [eintrag()], zeit=lambda: (wall, True))
    await lauf(sy)
    fertig(aus)
    assert (d.box / "reihe" / ".box" / FOLGE / "stuecke.json").exists()  # nach dem ersten Lauf wartet sie (24 Stunden, P21)
    assert sp.ohne_kopie_seit() == {f"reihe/{FOLGE}": wall}
    sy2, aus2, _ = baue_auswahl(d, None, sp=sp, zeit=lambda: (wall + 86400.0 + 1, True))
    await lauf(sy2)
    fertig(aus2)
    assert not (d.box / "reihe" / ".box").exists()  # Kopie und der leere ``.box/`` sind weg
    assert (d.box / "reihe" / FOLGE).exists()


# --- Review S1 (CB-1, CB-4, CB-5, CB-10) ----------------------------------------------------------------------------


def _kopie_lokal(d):
    shutil.copytree(d.quelle / "reihe" / ".box", d.box / "reihe" / ".box")


async def test_k_sofort_aber_nie_wenn_mpd_die_kopie_spielt(rsync_daemon):
    d = rsync_daemon
    nas(d, fremde=False)
    _box_mit_original(d)
    _kopie_lokal(d)
    sy, aus, sp = baue_auswahl(d, [eintrag(folgen=["Zwei.mp3"])], aktuell=f"reihe/.box/{FOLGE}/001.mp3")  # Buch.mp3 ist abgewählt, seine Kopie spielt
    await lauf(sy)
    assert (d.box / "reihe" / ".box" / FOLGE / "001.mp3").exists()  # MPD-Pfadschutz auch für ``k``
    sy2, aus2, _ = baue_auswahl(d, None, sp=sp)
    await lauf(sy2)
    assert not (d.box / "reihe" / ".box").exists()  # ohne Schutz geht sie sofort


async def test_warteschlange_schuetzt_r_und_k(rsync_daemon):
    d = rsync_daemon
    nas(d)
    _box_mit_original(d)
    sy, aus, sp = baue_auswahl(d, [eintrag(kopien=[FOLGE])], playlist=[f"reihe/{FOLGE}"])
    await lauf(sy)
    assert (d.box / "reihe" / FOLGE).exists()  # ``r`` wartet: das Original steht in der Warteschlange
    sy2, aus2, _ = baue_auswahl(d, [eintrag(folgen=["Zwei.mp3"])], revision=2, sp=sp, playlist=[f"reihe/.box/{FOLGE}/002.mp3"])
    await lauf(sy2)
    assert (d.box / "reihe" / ".box" / FOLGE / "002.mp3").exists()  # ``k`` wartet: ein Stück steht in der Warteschlange


async def test_k_nie_bei_gekuerzter_auswahl_im_lauf(rsync_daemon):
    d = rsync_daemon
    nas(d, fremde=False)
    _box_mit_original(d)
    _kopie_lokal(d)
    sy, aus, sp = baue_auswahl(d, [eintrag(folgen=["Zwei.mp3"])], gekuerzt=True)
    await lauf(sy)
    assert (d.box / "reihe" / ".box" / FOLGE / "stuecke.json").exists()  # CB-1


async def test_hauptlauf_mit_folgen_ziel_holt_nur_die_kopie_dieser_folge(rsync_daemon):
    d = rsync_daemon
    nas(d)
    sy, aus, sp = baue_auswahl(d, [eintrag(folgen=[FOLGE], kopien=[FOLGE])])
    await lauf(sy)
    fertig(aus)
    da = dateien(d.box)
    assert {f"reihe/.box/{FOLGE}/{n}" for n in ("stuecke.json", "001.mp3", "002.mp3", "003.mp3")} <= da
    assert "reihe/serie.json" in da and f"reihe/{FOLGE}" not in da and "reihe/Zwei.mp3" not in da
    assert not any("@" in p or p.startswith("reihe/.box/Zwei.mp3") for p in da)


async def test_r_erst_nachdem_die_bibliothek_neu_geladen_wurde(rsync_daemon):
    """CB-4: Das Original verschwindet erst, wenn die Bibliothek die Kopie kennt."""
    d = rsync_daemon
    nas(d)
    _box_mit_original(d)
    stand: list[bool] = []

    async def laden():
        stand.append((d.box / "reihe" / FOLGE).exists() and (d.box / "reihe" / ".box" / FOLGE / "003.mp3").exists())

    sy, aus, sp = baue_auswahl(d, [eintrag(kopien=[FOLGE])], bibliothek_laden=laden)
    await lauf(sy)
    fertig(aus)
    assert stand == [True]  # beim Laden lag die Kopie ganz da und das Original noch
    assert not (d.box / "reihe" / FOLGE).exists()


async def test_fall_b_start_folge_ohne_kopie_holt_das_original(rsync_daemon):
    d = rsync_daemon
    nas(d)
    w = baue_ziel(d, [eintrag(kopien=[FOLGE])], fertig=False)
    aufrufe = spion_rsync(w, d)
    ziel = ev.Ziel("id-reihe", ordner="reihe", folge=None, lesezeichen_folge="Zwei.mp3", lesezeichen_track=0, lesezeichen_position_s=5.0)
    await lauf_ziel(w, ziel=ziel)
    assert w.enden and w.enden[-1][1] is None
    assert w.da_alle[0] == "reihe/Zwei.mp3"  # Start im Original
    da = dateien(d.box)
    assert f"reihe/{FOLGE}" not in da and f"reihe/.box/{FOLGE}/003.mp3" in da
    assert not aufrufe[0]["liste"] and f"reihe/.box/{FOLGE}/stuecke.json" in aufrufe[0]["neu"]  # Aufruf 1 ohne Z0


async def test_ziel_gemeldet_zaehlt_nur_stuecke_in_der_groesse_aus_stuecke_json(rsync_daemon):
    """CB-5: Eine alte Fassung gleichen Namens (andere Größe) gilt nicht als „schon da“."""
    d = rsync_daemon
    nas(d, fremde=False)
    q = d.quelle / "reihe"
    testkopie.baue_testkopie(q, "Zwei.mp3", None, ohne_ffmpeg=True)
    schreibe(d.box / "reihe" / ".box" / "Zwei.mp3" / "stuecke.json", (q / ".box" / "Zwei.mp3" / "stuecke.json").read_bytes())
    schreibe(d.box / "reihe" / ".box" / "Zwei.mp3" / "001.mp3", b"alt")  # andere Größe
    w = baue_ziel(d, [eintrag(kopien=[FOLGE, "Zwei.mp3"])], fertig=False)
    await lauf_ziel(w, ziel=ev.Ziel("id-reihe", ordner="reihe", folge=None))
    assert w.enden and w.enden[-1][1] is None
    assert "reihe/.box/Zwei.mp3/001.mp3" in w.da_alle


async def test_r_wartet_auf_den_naechsten_lauf_wenn_die_bibliothek_gerade_laedt(rsync_daemon):
    """CB-4: Meldet der Haken, dass schon geladen wird (``False``), bleibt das Original in diesem Lauf liegen; der nächste Lauf ersetzt es."""
    d = rsync_daemon
    nas(d)
    _box_mit_original(d)

    async def laedt_schon():
        return False

    sy, aus, sp = baue_auswahl(d, [eintrag(kopien=[FOLGE])], bibliothek_laden=laedt_schon)
    await lauf(sy)
    fertig(aus)
    assert (d.box / "reihe" / FOLGE).exists() and (d.box / "reihe" / ".box" / FOLGE / "003.mp3").exists()

    async def geladen():
        return True

    sy2, aus2, _ = baue_auswahl(d, [eintrag(kopien=[FOLGE])], revision=2, sp=sp, bibliothek_laden=geladen)
    await lauf(sy2)
    fertig(aus2)
    assert not (d.box / "reihe" / FOLGE).exists()


# --- Ordner-Kopie (Start mit Polster 6.2 bis 6.6, P3) ------------------------------------------------------------------

ORDNER = "Hoerspiel"
OTRACKS = ("01 Teil 1.mp3", "02 Teil 2.mp3", "03 Teil 3.mp3")
# Track 0 (720 s): Stücke 1 bis 3, Track 1 (600 s): Stücke 4 und 5, Track 2 (100 s): Stück 6
O_DAUER = (120.0, 300.0, 300.0, 300.0, 300.0, 100.0)
O_QT = (0, 0, 0, 1, 1, 2)
O_QS = (0.0, 120.0, 420.0, 0.0, 300.0, 0.0)
O_START = (0.0, 120.0, 420.0, 720.0, 1020.0, 1320.0)
SERIE_JSON_O = {**SERIE_JSON, "folgen": [ORDNER, "Zwei.mp3"]}


def ordner_doc(groesse=100):
    return {
        "v": 1, "kopie_art": "tracks",
        "quelle": {"bytes": 12000, "mtime_ns": 5, "dauer_s": 1420.0, "tracks": [
            {"datei": n, "bytes": 4000, "mtime_ns": 5, "dauer_s": q} for n, q in zip(OTRACKS, (720.0, 600.0, 100.0))]},
        "kbit": 128,
        "stuecke": [
            {"datei": f"{i:03d}.mp3", "start_s": O_START[i - 1], "dauer_s": O_DAUER[i - 1], "bytes": groesse, "titel": None, "quell_track": O_QT[i - 1], "quell_start_s": O_QS[i - 1]}
            for i in range(1, 7)
        ],
    }


def nas_ordner(d, *, original=True):
    """Serie auf dem NAS mit einer Ordner-Folge ``Hoerspiel`` (drei Tracks) und ihrer Ordner-Kopie (sechs Stücke)."""
    q = d.quelle / "reihe"
    schreibe(q / "serie.json", json.dumps(SERIE_JSON_O))
    schreibe(q / "Zwei.mp3", b"z" * 4000)
    if original:
        for n in OTRACKS:
            schreibe(q / ORDNER / n, b"o" * 4000)
    st = ordner_doc()
    assert kp.parse_stuecke(st) is not None
    schreibe(q / ".box" / ORDNER / "stuecke.json", json.dumps(st))
    for i in range(1, 7):
        schreibe(q / ".box" / ORDNER / f"{i:03d}.mp3", b"s" * 100)


async def test_ordner_hauptlauf_holt_die_kopie_und_nicht_den_original_ordner(rsync_daemon):
    d = rsync_daemon
    nas_ordner(d)
    sy, aus, sp = baue_auswahl(d, [eintrag(kopien=[ORDNER])])
    await lauf(sy)
    fertig(aus)
    da = dateien(d.box)
    assert {f"reihe/.box/{ORDNER}/{n}" for n in ("stuecke.json", "001.mp3", "006.mp3")} <= da
    assert not any(p.startswith(f"reihe/{ORDNER}/") for p in da) and "reihe/Zwei.mp3" in da
    assert not (sy._teilfolgen_pfad.exists() and ORDNER in sy._teilfolgen_pfad.read_text())  # ``teilfolgen.json`` gilt nur für das Original (6.3)


async def test_ordner_ziel_phase_fall_a_stueck_1_ohne_z0(rsync_daemon):
    d = rsync_daemon
    nas_ordner(d)
    w = baue_ziel(d, [eintrag(kopien=[ORDNER], folgen=[ORDNER])], fertig=False)
    aufrufe = spion_rsync(w, d)
    await lauf_ziel(w, ziel=ev.Ziel("id-reihe", ordner="reihe", folge=ORDNER))
    assert w.enden and w.enden[-1][1] is None
    assert not aufrufe[0]["liste"] and {f"reihe/.box/{ORDNER}/stuecke.json", f"reihe/.box/{ORDNER}/001.mp3"} <= aufrufe[0]["neu"]
    assert w.da_alle[0] == f"reihe/.box/{ORDNER}/001.mp3"
    assert not any(p.startswith(f"reihe/{ORDNER}/") for p in dateien(d.box))


async def test_ordner_ziel_phase_fall_b_holt_das_stueck_zum_zeiger_im_original(rsync_daemon):
    """T3: ``Ziel`` trägt Track 1 und Position 350 s im Original; ``_ziel_kopie_start`` rechnet Stück 5 (Track 1 ab 300 s) aus und holt 5 und 6."""
    d = rsync_daemon
    nas_ordner(d)
    w = baue_ziel(d, [eintrag(kopien=[ORDNER])], fertig=False)
    aufrufe = spion_rsync(w, d)
    ziel = ev.Ziel("id-reihe", ordner="reihe", folge=None, lesezeichen_folge=ORDNER, lesezeichen_track=1, lesezeichen_position_s=350.0)
    await lauf_ziel(w, ziel=ziel)
    assert w.enden and w.enden[-1][1] is None
    a1, a2 = aufrufe[0], aufrufe[1]
    assert f"reihe/.box/{ORDNER}/stuecke.json" in a1["neu"] and not any(p.endswith(".mp3") and "/.box/" in p and p.rsplit("/", 1)[1][:3].isdigit() for p in a1["neu"])
    assert a2["neu"] == {f"reihe/.box/{ORDNER}/005.mp3", f"reihe/.box/{ORDNER}/006.mp3"}
    assert w.da_alle[0] == f"reihe/.box/{ORDNER}/005.mp3"


def _box_mit_ordner_original(d, anzahl=3):
    schreibe(d.box / "reihe" / "serie.json", json.dumps(SERIE_JSON_O))
    schreibe(d.box / "reihe" / "Zwei.mp3", b"z" * 4000)
    for n in OTRACKS[:anzahl]:
        schreibe(d.box / "reihe" / ORDNER / n, b"o" * 4000)


async def test_r_ersetzt_den_original_ordner_und_der_teilfolgen_eintrag_faellt_weg(rsync_daemon):
    """Ein halbes Original (zwei von drei Tracks) behält seine Soll-Liste in ``var/teilfolgen.json``, bis ``r`` es löscht; dann fällt der Eintrag mit weg (6.3)."""
    d = rsync_daemon
    nas_ordner(d)
    _box_mit_ordner_original(d, anzahl=2)
    wall = 1_800_000_000.0
    sy, aus, sp = baue_auswahl(d, [eintrag(kopien=[ORDNER])], zeit=lambda: (wall, True))
    sy.setze_feste_ziele([ev.Ziel("id-reihe", ordner="reihe")])
    await lauf(sy)
    fertig(aus)
    da = dateien(d.box)
    assert not any(p.startswith(f"reihe/{ORDNER}/") for p in da) and f"reihe/.box/{ORDNER}/001.mp3" in da and "reihe/Zwei.mp3" in da
    assert sp.geloescht_letzte_24h(wall) == 0  # ``r`` kommt nicht ins 24-Stunden-Protokoll (P28)
    assert not sy._teilfolgen_pfad.exists() or ORDNER not in sy._teilfolgen_pfad.read_text()


async def test_halbes_original_behaelt_seine_soll_liste_solange_es_liegt(rsync_daemon):
    d = rsync_daemon
    nas_ordner(d)
    _box_mit_ordner_original(d, anzahl=2)
    sy, aus, sp = baue_auswahl(d, [eintrag(kopien=[ORDNER])], aktuell=f"reihe/{ORDNER}/{OTRACKS[0]}")  # MPD hält das Original: ``r`` löscht nichts
    await lauf(sy)
    fertig(aus)
    assert (d.box / "reihe" / ORDNER / OTRACKS[0]).exists()
    assert json.loads(sy._teilfolgen_pfad.read_text())["folgen"][f"reihe/{ORDNER}"] == list(OTRACKS)  # Bibliothek: Original halb, Kopie ganz -> die Kopie gilt, der Zeiger bleibt prüfbar


async def test_r_nicht_wenn_mpd_einen_track_des_original_ordners_spielt(rsync_daemon):
    d = rsync_daemon
    nas_ordner(d)
    _box_mit_ordner_original(d)
    sy, aus, sp = baue_auswahl(d, [eintrag(kopien=[ORDNER])], aktuell=f"reihe/{ORDNER}/{OTRACKS[1]}")
    await lauf(sy)
    assert (d.box / "reihe" / ORDNER / OTRACKS[1]).exists()  # MPD-Pfadvergleich über alle Pfade der Folge
