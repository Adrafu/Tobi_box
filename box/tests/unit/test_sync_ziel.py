"""Ziel-Phase im Sync (W1-1, ``docs/designs/spielen-waehrend-sync.md`` 5 und 11 „Sync“): echter rsync-Daemon wie ``test_cuj09``, gebremst mit ``--bwlimit``."""

from __future__ import annotations

import asyncio
import json
import shutil
import time

import pytest
from sync_helfer import Ereignisse, dateien, rsync_daemon, schreibe  # noqa: F401  (Fixture)

from tobibox import auswahl as a
from tobibox import events as ev
from tobibox import sync as s

pytestmark = pytest.mark.skipif(shutil.which("rsync") is None, reason="rsync nicht installiert")

LISTE = "a3f9c1e07b2d4856"
SERIE_JSON = {
    "schema_version": 1, "id": "reihe", "name": "Reihe", "typ": "normal",
    "folgen": ["f1", "f2", "f3", "f4", "f5", "f6"], "angelegt_am": "2025-01-01T00:00:00Z",
}


def E(ordner, grund="tobie", folgen=None):
    d = {"serie": f"id-{ordner}"[:60], "ordner": ordner, "grund": grund, "bytes": 0}
    if folgen is not None:
        d["folgen"] = folgen
    return d


def auswahl(eintraege, revision=1):
    r = a.parse_auswahl({"v": 1, "revision": revision, "liste_id": LISTE, "auswahl_id": f"id{revision}", "gekuerzt": False, "eintraege": eintraege})
    assert r.gueltig, r.grund
    return r.auswahl


def reihe(d, name="reihe", groesse=100, folgen=("f1", "f2", "f3", "f4", "f5", "f6"), tracks=6):
    """Ordner-Serie auf dem NAS: ``serie.json`` und je Folge ``tracks`` Dateien ``01.mp3`` ..."""
    sj = dict(SERIE_JSON, id=name, folgen=list(folgen))
    schreibe(d.quelle / name / "serie.json", json.dumps(sj))
    for f in folgen:
        for i in range(1, tracks + 1):
            schreibe(d.quelle / name / f / f"{i:02d}.mp3", bytes([i]) * groesse)


def ziel_von(ordner="reihe", folge=None, lz_folge=None, lz_track=0):
    return ev.Ziel(ordner, ordner=ordner, folge=folge, lesezeichen_folge=lz_folge, lesezeichen_track=lz_track)


class Welt:
    """Ein ``Sync`` mit allen Rückrufen und einem gemeinsamen Protokoll der Ereignisse und Rückrufe."""

    def __init__(self, sy, aus, sp):
        self.sy, self.aus, self.sp = sy, aus, sp
        self.log: list[tuple] = []
        self.da: list[tuple[float, tuple[str, ...]]] = []
        self.enden: list[tuple[ev.Ziel, str | None]] = []
        self.phasen: list[str] = []

    @property
    def da_alle(self):
        return [p for _t, ps in self.da for p in ps]


def baue(d, eintraege=None, *, fertig=False, netz="home", lader=False, akku=None, kap=None, **kw):
    aus = Ereignisse()
    sp = a.AuswahlSpeicher(d.box.parent / "var")
    if eintraege is not None:
        sp.annehmen(auswahl(eintraege))
        if fertig:
            sp.setze_fertig(1, {})
    w = Welt(None, aus, sp)

    def ausgabe(e):
        w.log.append(("ev", type(e).__name__, getattr(e, "grund", None)))
        aus(e)

    def bei_da(ziel, pfade):
        w.log.append(("da", pfade))
        w.da.append((time.monotonic(), pfade))

    def bei_ende(ziel, grund):
        w.log.append(("ende", grund))
        w.enden.append((ziel, grund))

    def bei_phase(phase, ziel):
        w.log.append(("phase", phase))
        w.phasen.append(phase)

    def belegt(ordner):
        return sum(p.stat().st_size for p in ordner.rglob("*") if p.is_file()) if ordner.exists() else 0

    platz = (lambda p: kap - belegt(d.box) - belegt(d.partial) - belegt(d.partial.parent / ".rsync-tmp")) if kap is not None else None
    sy = s.Sync(
        d.konfig("medien"), d.box, ausgabe=ausgabe, partial_dir=d.partial, auswahl=sp, freier_platz=platz,
        bei_phase=bei_phase, bei_datei_da=bei_da, bei_ziel_ende=bei_ende, **kw,
    )
    sy.setze_netz(netz)
    sy.setze_lader(lader)
    if akku is not None:
        sy.setze_akku(akku)
    w.sy = sy
    return w


def spion_rsync(w, d):
    """Merkt sich je rsync-Aufruf: ob Liste, den Filter (zur Aufrufzeit) und die neu entstandenen Dateien."""
    sy = w.sy
    orig = sy._rsync_lauf
    aufrufe: list[dict] = []

    async def spion(cmd, **kw):
        liste = "--list-only" in cmd
        filt = sy._ziel_filter_pfad.read_text() if any(c.startswith("--include-from=") and c.endswith("ziel.filter") for c in cmd) else None
        vorher = dateien(d.box)
        r = await orig(cmd, **kw)
        aufrufe.append({"cmd": cmd, "liste": liste, "filter": filt, "neu": dateien(d.box) - vorher})
        return r

    sy._rsync_lauf = spion
    return aufrufe


async def lauf(w, grund="ziel_fehlt", ziel=None):
    assert await w.sy.start(grund, ziel)
    await w.sy.warte_ende()


def namen(w):
    return [e[1] for e in w.log if e[0] == "ev"]


# --- Reihenfolge ------------------------------------------------------------------------------------------


async def test_ein_ziel_holt_alles_nach_dem_muster_und_ohne_delete(rsync_daemon):
    d = rsync_daemon
    reihe(d)
    w = baue(d, [E("reihe")], fertig=True)
    aufrufe = spion_rsync(w, d)
    await lauf(w, ziel=ziel_von(lz_folge="f2", lz_track=1))
    assert w.aus.abbruch() is None, w.aus.abbruch()
    assert aufrufe[0]["liste"] and len(aufrufe) == 10  # Z0, serie.json, 3 Tracks, Rest der Start-Folge, 3 Folgen, Rest
    assert len(dateien(d.box)) == 1 + 36
    # kein --delete, kein --delay-updates, ``ziel.filter`` mit Rechten 600
    for x in aufrufe:
        assert "--delete" not in x["cmd"] and "--delay-updates" not in x["cmd"]
    assert (w.sy._ziel_filter_pfad.stat().st_mode & 0o777) == 0o600
    f = aufrufe[1]["filter"].splitlines()
    assert f[-1] == "- *" and "+ /reihe/" in f and "+ /reihe/serie.json" in f
    assert f.index("- @*") < f.index("+ /reihe/")  # Regeln (1) bis (3) vor den Includes
    # nur Ziel-Phase: ``SyncFertig`` mit allen geholten Dateien, kein ``SyncFortschritt``
    assert w.aus.fertig().neu == 37 and s.SyncFortschritt not in w.aus.typen
    assert w.phasen == ["ziel", "aus"]


async def test_schritte_im_einzelnen(rsync_daemon):
    d = rsync_daemon
    reihe(d)
    w = baue(d, [E("reihe")], fertig=True)
    aufrufe = spion_rsync(w, d)
    await lauf(w, ziel=ziel_von(lz_folge="f2", lz_track=1))
    schritte = [sorted(x["neu"]) for x in aufrufe if not x["liste"]]
    assert schritte[0] == ["reihe/serie.json"]
    assert schritte[1:4] == [["reihe/f2/02.mp3"], ["reihe/f2/03.mp3"], ["reihe/f2/04.mp3"]]
    assert schritte[4] == ["reihe/f2/05.mp3", "reihe/f2/06.mp3"]
    assert schritte[5:8] == [[f"reihe/f{n}/{i:02d}.mp3" for i in range(1, 7)] for n in (3, 4, 5)]
    assert schritte[8] == sorted([f"reihe/f1/{i:02d}.mp3" for i in range(1, 7)] + [f"reihe/f6/{i:02d}.mp3" for i in range(1, 7)] + ["reihe/f2/01.mp3"])
    assert len(schritte) == 9


async def test_lesezeichen_folge_nicht_in_der_liste_beginnt_mit_der_ersten_folge(rsync_daemon):
    d = rsync_daemon
    reihe(d, folgen=("f1", "f2"), tracks=2)
    w = baue(d, [E("reihe")], fertig=True)
    aufrufe = spion_rsync(w, d)
    await lauf(w, ziel=ziel_von(lz_folge="gibt-es-nicht", lz_track=1))
    schritte = [sorted(x["neu"]) for x in aufrufe if not x["liste"]]
    assert schritte[1] == ["reihe/f1/01.mp3"]  # Track 0 der ersten Folge, nicht Track 1


async def test_ohne_lesezeichen_erste_folge_und_folgen_ziel_holt_nur_diese_folge(rsync_daemon):
    d = rsync_daemon
    reihe(d, folgen=("f1", "f2", "f3"), tracks=2)
    w = baue(d, [E("reihe", folgen=["f2", "f3"])], fertig=True)
    await lauf(w, ziel=ziel_von(folge="f2", lz_folge="f2", lz_track=0))
    assert dateien(d.box) == {"reihe/serie.json", "reihe/f2/01.mp3", "reihe/f2/02.mp3"}  # nicht f1 (nicht in der Auswahl), nicht f3 (anderes Ziel)
    assert w.enden[-1][1] is None


async def test_folgen_eintrag_der_auswahl_holt_nie_die_ganze_serie(rsync_daemon):
    d = rsync_daemon
    reihe(d, folgen=("f1", "f2", "f3"), tracks=2)
    w = baue(d, [E("reihe", folgen=["f2", "f3"])], fertig=True)
    await lauf(w, ziel=ziel_von(lz_folge="f2"))  # Serien-Ziel, aber die Auswahl hat nur zwei Folgen
    assert dateien(d.box) == {"reihe/serie.json"} | {f"reihe/{f}/{i:02d}.mp3" for f in ("f2", "f3") for i in (1, 2)}


async def test_datei_folgen_und_serie_ohne_serie_json(rsync_daemon):
    d = rsync_daemon
    for n in ("a.mp3", "b.mp3", "c.mp3", "d.mp3", "e.mp3"):
        schreibe(d.quelle / "lose" / n, n.encode() * 50)
    w = baue(d, [E("lose")], fertig=True)
    aufrufe = spion_rsync(w, d)
    await lauf(w, ziel=ziel_von("lose", lz_folge="c.mp3"))
    schritte = [sorted(x["neu"]) for x in aufrufe if not x["liste"]]
    assert schritte[0] == ["lose/c.mp3"] and schritte[1:4] == [["lose/d.mp3"], ["lose/e.mp3"], ["lose/a.mp3", "lose/b.mp3"]]
    assert len(dateien(d.box)) == 5


async def test_serie_json_wird_nur_geholt_wenn_sie_fehlt_oder_anders_ist(rsync_daemon):
    d = rsync_daemon
    reihe(d, folgen=("f1",), tracks=1)
    w = baue(d, [E("reihe")], fertig=True)
    await lauf(w, ziel=ziel_von())
    aufrufe = spion_rsync(w, d)
    await lauf(w, ziel=ziel_von())  # alles da: Liste, serie.json (rsync entscheidet) und ein leerer Rest-Schritt
    assert [x["liste"] for x in aufrufe] == [True, False, False]
    schreibe(d.quelle / "reihe" / "serie.json", json.dumps(dict(SERIE_JSON, name="Neu", folgen=["f1"])))
    aufrufe.clear()
    await lauf(w, ziel=ziel_von())
    assert len(aufrufe) == 3 and '"Neu"' in (d.box / "reihe" / "serie.json").read_text()


# --- Datei da, Teilfolgen -----------------------------------------------------------------------------------


async def test_datei_da_je_track_waehrend_der_schritt_noch_laeuft(rsync_daemon, monkeypatch):
    d = rsync_daemon
    monkeypatch.setattr(s, "ZIEL_PRUEFEN_S", 0.1)
    reihe(d, folgen=("f1",), tracks=4, groesse=40_000)
    w = baue(d, [E("reihe")], fertig=True, zusatz=("--bwlimit=60",))
    gesehen = []

    async def beobachte():
        while w.sy.laeuft or not w.da:
            gesehen.append((w.sy.phase, list(w.da_alle)))
            await asyncio.sleep(0.05)

    t = asyncio.get_running_loop().create_task(beobachte())
    assert await w.sy.start("ziel_fehlt", ziel_von(lz_folge="f1", lz_track=0))
    assert w.sy.phase == "ziel" and w.sy.ziel == ziel_von()  # gleich nach ``start`` steht der Zustand
    await w.sy.warte_ende()
    t.cancel()
    assert w.da_alle == [f"reihe/f1/{i:02d}.mp3" for i in range(1, 5)]  # je Track genau einmal, in der Reihenfolge der Schritte
    # der erste Track kam, bevor der Lauf zu Ende war
    ersterzeit = w.da[0][0]
    assert any(ph == "ziel" and p == ["reihe/f1/01.mp3"] for ph, p in gesehen)
    assert ersterzeit < time.monotonic()


async def test_datei_da_meldet_nichts_was_schon_da_war(rsync_daemon):
    d = rsync_daemon
    reihe(d, folgen=("f1",), tracks=3)
    schreibe(d.box / "reihe" / "f1" / "01.mp3", b"\x01" * 100)
    w = baue(d, [E("reihe")], fertig=True)
    await lauf(w, ziel=ziel_von(lz_folge="f1"))
    assert w.da_alle == ["reihe/f1/02.mp3", "reihe/f1/03.mp3"]


async def test_teilfolgen_json_nach_z0_vor_dem_ersten_track_und_am_ende_leer(rsync_daemon):
    d = rsync_daemon
    reihe(d, folgen=("f1", "f2"), tracks=3)
    schreibe(d.box / "reihe" / "f1" / "01.mp3", b"\x01" * 100)
    schreibe(d.box / "reihe" / "f1" / "99.mp3", b"alt")  # liegt lokal, steht nicht auf dem NAS
    w = baue(d, [E("reihe")], fertig=True)
    aufrufe = spion_rsync(w, d)
    pfad = w.sy._teilfolgen_pfad
    # ein alter Eintrag, der bei der neuen Liste ganz ersetzt wird; ein Eintrag einer Serie, die nicht mehr da ist
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_text(json.dumps({"schema_version": 1, "folgen": {"reihe/f1": ["01.mp3", "alt.mp3"], "weg/f1": ["01.mp3"]}}))
    orig = w.sy._ziel_schritt
    beim_ersten_track = {}

    async def schritt(ziel, sch, reserve):
        if sch.name.startswith("track") and not beim_ersten_track:
            beim_ersten_track.update(json.loads(pfad.read_text()))
        return await orig(ziel, sch, reserve)

    w.sy._ziel_schritt = schritt
    await lauf(w, ziel=ziel_von(lz_folge="f1"))
    assert beim_ersten_track == {"schema_version": 1, "folgen": {
        "reihe/f1": ["01.mp3", "02.mp3", "03.mp3"], "reihe/f2": ["01.mp3", "02.mp3", "03.mp3"]}}  # ersetzt, nicht ergänzt; ``weg`` ist weg
    assert json.loads(pfad.read_text()) == {"schema_version": 1, "folgen": {}}  # alles da: die Einträge fallen weg
    assert not pfad.with_name(pfad.name + ".bak").exists()


async def test_teilfolgen_json_wird_nur_bei_aenderung_geschrieben(rsync_daemon):
    d = rsync_daemon
    reihe(d, folgen=("f1",), tracks=2)
    w = baue(d, [E("reihe")], fertig=True)
    pfad = w.sy._teilfolgen_pfad
    schreibe_zaehler = []
    echt = w.sy._teilfolgen_pflegen

    def pflegen(aendere):
        vorher = pfad.read_bytes() if pfad.exists() else None
        echt(aendere)
        schreibe_zaehler.append(vorher != (pfad.read_bytes() if pfad.exists() else None))

    w.sy._teilfolgen_pflegen = pflegen
    await lauf(w, ziel=ziel_von())
    assert schreibe_zaehler.count(True) == 2  # Eintrag nach Z0, leer am Ende des letzten Schritts; die übrigen Pflegen schreiben nichts
    schreibe_zaehler.clear()
    await lauf(w, ziel=ziel_von())  # nichts hat sich geändert
    assert True not in schreibe_zaehler


async def test_hauptteil_schreibt_teilfolgen_nach_der_quellen_liste(rsync_daemon):
    d = rsync_daemon
    reihe(d, folgen=("f1", "f2"), tracks=2)
    schreibe(d.quelle / "plain" / "x.mp3", b"x")
    w = baue(d, [E("reihe"), E("plain")])
    pfad = w.sy._teilfolgen_pfad
    orig = w.sy._rsync_holen
    gesehen = {}

    async def holen(cmd, **kw):
        gesehen.update(json.loads(pfad.read_text())["folgen"])
        return await orig(cmd, **kw)

    w.sy._rsync_holen = holen
    await lauf(w, "ha")
    assert w.aus.abbruch() is None
    assert gesehen == {"reihe/f1": ["01.mp3", "02.mp3"], "reihe/f2": ["01.mp3", "02.mp3"]}
    assert json.loads(pfad.read_text())["folgen"] == {}


# --- Enden --------------------------------------------------------------------------------------------------


async def test_leere_liste_oder_fehlender_ordner_ist_nicht_auf_nas(rsync_daemon):
    d = rsync_daemon
    reihe(d, folgen=("f1",), tracks=1)
    w = baue(d, [E("reihe"), E("gibts-nicht")], fertig=True)
    await lauf(w, ziel=ziel_von("gibts-nicht"))
    assert [g for _z, g in w.enden] == ["nicht_auf_nas"]
    assert w.aus.fertig() is not None and w.aus.abbruch() is None and dateien(d.box) == set()
    assert namen(w)[-1] == "SyncFertig" and w.log.index(("ende", "nicht_auf_nas")) < w.log.index(("ev", "SyncFertig", None))


async def test_kein_platz_endet_das_ziel_und_behaelt_das_geholte(rsync_daemon):
    d = rsync_daemon
    reihe(d, folgen=("f1",), tracks=6)
    sj = len((d.quelle / "reihe" / "serie.json").read_bytes())
    w = baue(d, [E("reihe")], fertig=True, kap=sj + 250)
    await lauf(w, ziel=ziel_von(lz_folge="f1"))
    assert [g for _z, g in w.enden] == ["kein_platz"]
    assert dateien(d.box) == {"reihe/serie.json", "reihe/f1/01.mp3", "reihe/f1/02.mp3"}
    assert w.aus.fertig() is not None  # nur Ziel-Phase: der Lauf endet mit ``SyncFertig``


async def test_nicht_in_der_auswahl_und_ohne_auswahl_gibt_es_keine_ziel_phase(rsync_daemon):
    d = rsync_daemon
    reihe(d, folgen=("f1",), tracks=1)
    schreibe(d.quelle / "andere" / "x.mp3", b"x")
    w = baue(d, [E("andere")], fertig=True)
    await lauf(w, ziel=ziel_von())
    assert [g for _z, g in w.enden] == ["nicht_in_auswahl"] and dateien(d.box) == set()
    # ohne Auswahl (Spiegeln): der Lauf bleibt wie heute und holt alles; ``app`` erfährt es
    w2 = baue(d, None)
    await lauf(w2, "ziel_fehlt", ziel_von())
    assert [g for _z, g in w2.enden] == ["nicht_in_auswahl"]
    assert "reihe/f1/01.mp3" in dateien(d.box) and w2.aus.fertig() is not None


async def test_netz_weg_und_andere_abbrueche_melden_genau_ein_ende_vor_dem_ereignis(rsync_daemon):
    d = rsync_daemon
    reihe(d, folgen=("f1",), tracks=3, groesse=60_000)
    w = baue(d, [E("reihe")], fertig=True, zusatz=("--bwlimit=40",))
    assert await w.sy.start("ziel_fehlt", ziel_von(lz_folge="f1"))
    while not w.sy.temp_dir.exists() or not any(w.sy.temp_dir.iterdir()):
        await asyncio.sleep(0.05)
    w.sy.setze_netz("offline")
    await w.sy.warte_ende()
    assert [g for _z, g in w.enden] == ["netz_weg"] and w.aus.abbruch() == "netz_weg"
    assert w.log.index(("ende", "netz_weg")) < w.log.index(("ev", "SyncAbgebrochen", "netz_weg"))
    assert w.phasen == ["ziel", "aus"]


async def test_fehlende_quelle_ist_quelle_fehlt(rsync_daemon):
    d = rsync_daemon
    w = baue(d, [E("reihe")], fertig=True)
    w.sy.konfig = d.konfig("fehlt")
    await lauf(w, ziel=ziel_von())
    assert [g for _z, g in w.enden] == ["quelle_fehlt"] and w.aus.abbruch() == "quelle_fehlt"


# --- Abbruch ------------------------------------------------------------------------------------------------


async def test_abbruch_fuer_ein_ziel_im_holen(rsync_daemon, protokoll):
    d = rsync_daemon
    reihe(d, folgen=("f1",), tracks=3, groesse=60_000)
    w = baue(d, [E("reihe")], fertig=True, zusatz=("--bwlimit=40",))
    assert await w.sy.start("ziel_fehlt", ziel_von(lz_folge="f1"))
    while not w.sy.temp_dir.exists() or not any(w.sy.temp_dir.iterdir()):
        await asyncio.sleep(0.05)
    assert w.sy.ziel_abbruch_erlaubt and w.sy.holen_revision is None  # B9 trifft die Ziel-Phase nicht
    assert w.sy.holen_abbrechen("auswahl_neu") is False
    assert w.sy.ziel_abbrechen() is True and w.sy.ziel_abbrechen() is True
    await w.sy.warte_ende()
    assert w.aus.abbruch() == "ziel" and [g for _z, g in w.enden] == ["ziel"]
    assert not w.sy.laeuft and w.sy.phase == "aus" and w.sy.ziel is None
    # Ü3-B7: der gewollte Abbruch für ein Ziel ist INFO, kein WARNING; Ü3-B11: Werte im Klartext
    abbr = [z for z in protokoll.finde("sync", baustein="sync") if z.get("ergebnis") == "abgebrochen"]
    assert [(z["ebene"], z["daten"]["grund"]) for z in abbr] == [("INFO", "ziel")]
    start = [z for z in protokoll.finde("ziel", baustein="sync") if z.get("ergebnis") == "start"]
    assert start and start[0]["daten"]["serie"] == "reihe"
    # nach dem Abbruch geht es weiter: der Partial-Ordner setzt fort
    w.sy._zusatz = ()
    await lauf(w, ziel=ziel_von(lz_folge="f1"))
    assert w.enden[-1][1] is None and len(dateien(d.box)) == 4


async def test_erster_grund_gewinnt_notfaelle_verdraengen_ziel(rsync_daemon):
    d = rsync_daemon
    reihe(d, folgen=("f1",), tracks=3, groesse=60_000)
    # ein anderer Grund war zuerst: ``ziel_abbrechen`` ändert ihn nicht
    w = baue(d, [E("reihe")], fertig=True, zusatz=("--bwlimit=40",))
    assert await w.sy.start("ziel_fehlt", ziel_von(lz_folge="f1"))
    await asyncio.sleep(0.5)
    w.sy._abbrechen_anfordern("akku_tiefstand")
    assert w.sy.ziel_abbrechen() is False
    await w.sy.warte_ende()
    assert w.aus.abbruch() == "akku_tiefstand"
    # ``ziel`` war zuerst, dann ein Notfall: der Notfall gilt (``app`` startet nach ``ziel`` neu, nach einem Notfall nie)
    w = baue(d, [E("reihe")], fertig=True, zusatz=("--bwlimit=40",))
    assert await w.sy.start("ziel_fehlt", ziel_von(lz_folge="f1"))
    await asyncio.sleep(0.5)
    assert w.sy.ziel_abbrechen()
    await w.sy.abbrechen("dienst_beendet")
    assert w.aus.abbruch() == "dienst_beendet"


async def test_abbruch_in_der_planphase_des_hauptteils(rsync_daemon):
    d = rsync_daemon
    reihe(d, folgen=("f1",), tracks=2)
    schreibe(d.quelle / "plain" / "x.mp3", b"x")
    w = baue(d, [E("reihe"), E("plain")])  # Revision nicht fertig: der Hauptteil ist dran
    sy = w.sy
    orig = sy._lies_zeilen
    getan = []

    async def spion(strom, sammeln, je_zeile):
        if sy.phase == "haupt" and not getan:
            getan.append((sy.ziel_abbruch_erlaubt, sy.ziel_abbrechen()))
        return await orig(strom, sammeln, je_zeile)

    sy._lies_zeilen = spion
    await lauf(w, "ziel_fehlt", ziel_von())
    assert getan == [(True, True)] and w.aus.abbruch() == "ziel"
    assert [g for _z, g in w.enden] == [None]  # die Ziel-Phase war fertig, ihr ``ende`` kam genau einmal
    assert w.phasen == ["ziel", "haupt", "aus"]


async def test_kein_abbruch_im_loeschen_aufraeumen_und_einlesen(rsync_daemon):
    d = rsync_daemon
    reihe(d, folgen=("f1",), tracks=2)
    schreibe(d.box / "alt" / "x.mp3", b"x" * 100)  # nicht in der Auswahl: das Aufräumen löscht ihn
    versuche = []
    sy_holder = {}

    async def einlesen():
        versuche.append(("einlesen", sy_holder["sy"].ziel_abbruch_erlaubt, sy_holder["sy"].ziel_abbrechen()))

    w = baue(d, [E("reihe")], einlesen=einlesen)
    sy = sy_holder["sy"] = w.sy
    orig = sy._entferne

    def entferne(u):
        versuche.append(("loeschen", sy.ziel_abbruch_erlaubt, sy.ziel_abbrechen()))
        return orig(u)

    sy._entferne = entferne
    await lauf(w, "ziel_fehlt", ziel_von())
    assert w.aus.abbruch() is None
    assert ("loeschen", False, False) in versuche and ("einlesen", False, False) in versuche
    assert not (d.box / "alt").exists()
    assert w.sy.ziel_abbruch_erlaubt is False


async def test_ziel_abbrechen_ohne_lauf_tut_nichts(rsync_daemon):
    w = baue(rsync_daemon, [E("reihe")])
    assert w.sy.ziel_abbrechen() is False and w.sy.ziel_abbruch_erlaubt is False and w.sy.phase == "aus"


# --- Modus, Regel, Schutz ------------------------------------------------------------------------------------


async def test_modus_nur_ziel_phase_bei_ziel_fehlt(rsync_daemon):
    d = rsync_daemon
    reihe(d, folgen=("f1",), tracks=2)
    schreibe(d.quelle / "plain" / "x.mp3", b"x")
    w = baue(d, [E("reihe"), E("plain")], fertig=True)
    await lauf(w, "ziel_fehlt", ziel_von())
    assert not (d.box / "plain").exists() and w.phasen == ["ziel", "aus"]
    assert w.aus.fertig().neu == 3
    assert w.sp.sperre == 1 and w.sp.stand["genommen"] == 0  # ``setze_fertig`` und der Plan des Hauptteils sind nicht gelaufen


async def test_modus_hauptteil_dran_oder_anderer_ausloeser(rsync_daemon):
    d = rsync_daemon
    reihe(d, folgen=("f1",), tracks=2)
    schreibe(d.quelle / "plain" / "x.mp3", b"x")
    # Revision nicht fertig: der Hauptteil ist ohnehin dran
    w = baue(d, [E("reihe"), E("plain")])
    await lauf(w, "ziel_fehlt", ziel_von())
    assert (d.box / "plain" / "x.mp3").exists() and w.phasen == ["ziel", "haupt", "aus"] and w.sp.sperre == 1
    assert w.aus.fertig().neu == 4  # Ziel-Phase und Hauptteil zusammen
    # fertig, aber ein anderer Auslöser (Takt): Ziel-Phase, dann der volle Hauptteil
    shutil.rmtree(d.box / "plain")
    w = baue(d, [E("reihe"), E("plain")], fertig=True)
    await lauf(w, "takt", ziel_von())
    assert (d.box / "plain" / "x.mp3").exists() and w.phasen == ["ziel", "haupt", "aus"]


async def test_modus_zustand_wartet_gilt_nur_fuer_den_hauptteil(rsync_daemon):
    d = rsync_daemon
    reihe(d, folgen=("f1",), tracks=2)
    schreibe(d.quelle / "plain" / "x.mp3", b"x")
    w = baue(d, [E("reihe"), E("plain")])
    w.sp.setze_wartet(1, {"revision": 1, "bytes": 1, "anzahl": 1, "grund": "auswahl"}, ["alt"], {})
    await lauf(w, "ziel_fehlt", ziel_von())
    assert dateien(d.box) == {"reihe/serie.json", "reihe/f1/01.mp3", "reihe/f1/02.mp3"}


async def test_regel_je_teil(rsync_daemon):
    d = rsync_daemon
    reihe(d, folgen=("f1",), tracks=2)
    schreibe(d.quelle / "plain" / "x.mp3", b"x")
    # Hotspot, kein Lader, Akku 30 %: die Ziel-Regel (über 10 %) erlaubt, die normale (über 50 %) nicht
    w = baue(d, [E("reihe"), E("plain")], netz="hotspot", akku=30)
    await lauf(w, "takt", ziel_von())
    assert dateien(d.box) == {"reihe/serie.json", "reihe/f1/01.mp3", "reihe/f1/02.mp3"}  # der Hauptteil lief wegen der Regel nicht
    assert w.aus.fertig().neu == 3 and w.aus.abbruch() is None and w.phasen == ["ziel", "aus"]
    # ohne Ziel gilt die normale Regel
    w = baue(d, [E("reihe")], netz="hotspot", akku=30)
    assert await w.sy.start("ha") is False and w.aus.abbruch() == "regel"
    # unter der Warnung ist auch die Ziel-Regel nicht erfüllt, mit anderer Warnung schon
    w = baue(d, [E("reihe")], netz="hotspot", akku=8)
    assert await w.sy.start("ziel_fehlt", ziel_von()) is False and w.aus.abbruch() == "regel"
    w = baue(d, [E("reihe")], netz="hotspot", akku=8, warnung_prozent=5)
    assert await w.sy.start("ziel_fehlt", ziel_von()) is True
    await w.sy.warte_ende()
    # offline nie
    w = baue(d, [E("reihe")], netz="offline")
    assert await w.sy.start("ziel_fehlt", ziel_von()) is False


async def test_takt_mit_ziel_nutzt_die_ziel_regel(rsync_daemon):
    d = rsync_daemon
    reihe(d, folgen=("f1",), tracks=1)
    w = baue(d, [E("reihe")], netz="hotspot", akku=30, fertig=True)
    assert await w.sy.takt(0.0) is False
    assert await w.sy.takt(0.0, ziel_von()) is True
    await w.sy.warte_ende()
    assert w.enden[-1][1] is None


async def test_ziel_ist_beim_aufraeumen_fest(rsync_daemon):
    d = rsync_daemon
    reihe(d, folgen=("f1",), tracks=1)
    schreibe(d.box / "alt" / "x.mp3", b"x" * 100)
    schreibe(d.box / "alt2" / "x.mp3", b"x" * 100)
    schreibe(d.box / "alt3" / "x.mp3", b"x" * 100)
    w = baue(d, [E("reihe")])
    w.sy.setze_feste_ziele([ev.Ziel("alt", ordner="alt"), None])  # liegender Tobie oder offenes Ziel
    await lauf(w, "ha")
    assert w.aus.abbruch() is None
    assert (d.box / "alt" / "x.mp3").exists() and not (d.box / "alt2").exists() and not (d.box / "alt3").exists()
    # das Ziel des laufenden Laufs ist fest, auch wenn es nicht in der Auswahl steht
    schreibe(d.box / "alt2" / "x.mp3", b"x" * 100)
    w = baue(d, [E("reihe")])
    await lauf(w, "takt", ev.Ziel("alt2", ordner="alt2"))
    assert (d.box / "alt2" / "x.mp3").exists()
    # sobald es nicht mehr fest ist, wird es gelöscht
    w.sy.setze_feste_ziele([])
    w2 = baue(d, [E("reihe")])
    await lauf(w2, "ha")
    assert not (d.box / "alt").exists() and not (d.box / "alt2").exists()


async def test_hooks_phasen_und_ende_einmal(rsync_daemon):
    d = rsync_daemon
    reihe(d, folgen=("f1", "f2"), tracks=2)
    w = baue(d, [E("reihe")])
    await lauf(w, "takt", ziel_von())
    assert w.phasen == ["ziel", "haupt", "aus"] and [g for _z, g in w.enden] == [None]
    i_ende, i_haupt, i_fertig = w.log.index(("ende", None)), w.log.index(("phase", "haupt")), w.log.index(("ev", "SyncFertig", None))
    assert i_ende < i_haupt < i_fertig and w.log[-1] == ("phase", "aus")
    # ohne Ziel keine Ziel-Phase und kein ``ende``
    w = baue(d, [E("reihe")])
    await lauf(w, "ha")
    assert w.phasen == ["haupt", "aus"] and w.enden == []


async def test_ein_fehlerhafter_haken_kippt_den_sync_nicht(rsync_daemon):
    d = rsync_daemon
    reihe(d, folgen=("f1",), tracks=1)
    w = baue(d, [E("reihe")], fertig=True)

    def kaputt(*a):
        raise RuntimeError("Haken kaputt")

    w.sy.bei_datei_da = w.sy.bei_ziel_ende = w.sy.bei_phase = kaputt
    await lauf(w, ziel=ziel_von())
    assert w.aus.fertig() is not None and w.aus.fertig().neu == 2


async def test_gleich_grosse_aber_geaenderte_serie_json_wird_geholt(rsync_daemon):
    d = rsync_daemon
    reihe(d, folgen=("f1", "f2"), tracks=1)
    w = baue(d, [E("reihe")], fertig=True)
    await lauf(w, ziel=ziel_von())
    neu = dict(SERIE_JSON, folgen=["f2", "f1"])
    alt_text = (d.box / "reihe" / "serie.json").read_text()
    text = json.dumps(neu)
    assert len(text) == len(alt_text)
    schreibe(d.quelle / "reihe" / "serie.json", text)
    import os
    os.utime(d.quelle / "reihe" / "serie.json", (time.time() + 60, time.time() + 60))  # gleiche Größe, neuere Zeit (wie jede echte Änderung)
    await lauf(w, ziel=ziel_von())
    assert json.loads((d.box / "reihe" / "serie.json").read_text())["folgen"] == ["f2", "f1"]


async def test_bei_datei_da_abbruch_mitten_im_rueckruf_gilt_nicht_als_gemeldet(rsync_daemon):
    d = rsync_daemon
    reihe(d, folgen=("f1",), tracks=1)
    w = baue(d, [E("reihe")], fertig=True)
    sy = w.sy
    ziel = ziel_von()
    schreibe(d.box / "reihe" / "f1" / "01.mp3", b"x")
    sy._ziel_gemeldet = set()
    start = asyncio.Event()

    async def haenger(z, pfade):
        start.set()
        await asyncio.sleep(10)

    sy.bei_datei_da = haenger
    t = asyncio.get_running_loop().create_task(sy._ziel_dateien_pruefen(ziel, [("reihe/f1/01.mp3", 1)]))
    await start.wait()
    t.cancel()
    with pytest.raises(asyncio.CancelledError):
        await t
    assert sy._ziel_gemeldet == set()


async def test_bei_ziel_ende_auch_wenn_die_vorarbeit_wirft(rsync_daemon):
    d = rsync_daemon
    reihe(d, folgen=("f1",), tracks=1)
    w = baue(d, [E("reihe")], fertig=True)

    def kaputt():
        raise OSError("kaputt")

    w.sy._bereite_vor = kaputt
    await lauf(w, ziel=ziel_von())
    assert [g for _z, g in w.enden] == ["rsync_fehler"] and w.aus.abbruch() == "rsync_fehler"


async def test_folgen_ziel_nimmt_lesezeichen_track_nur_der_eigenen_folge(rsync_daemon):
    d = rsync_daemon
    reihe(d, folgen=("f1", "f2"), tracks=5)
    w = baue(d, [E("reihe")], fertig=True)
    aufrufe = spion_rsync(w, d)
    await lauf(w, ziel=ziel_von(folge="f2", lz_folge="f1", lz_track=3))  # Lesezeichen gehört zu einer anderen Folge
    schritte = [sorted(x["neu"]) for x in aufrufe if not x["liste"]]
    assert schritte[1] == ["reihe/f2/01.mp3"]


async def test_abbruch_der_lauf_aufgabe_wird_im_schritt_nicht_verschluckt(rsync_daemon):
    d = rsync_daemon
    reihe(d, folgen=("f1",), tracks=3, groesse=60_000)
    w = baue(d, [E("reihe")], fertig=True, zusatz=("--bwlimit=40",))
    assert await w.sy.start("ziel_fehlt", ziel_von(lz_folge="f1"))
    while not w.sy.temp_dir.exists() or not any(w.sy.temp_dir.iterdir()):
        await asyncio.sleep(0.05)
    task = w.sy._aufgabe
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert [g for _z, g in w.enden] == ["abgebrochen"]


async def test_sonderzeichen_in_namen_filter_und_soll_liste(rsync_daemon):
    d = rsync_daemon
    ordner = "Märchen [a]* ?"
    folge = "Folge (1) *x?"
    namen = ["01 ü[1]*?.mp3", "02 zwei (2).mp3", "03 ende .mp3"]
    schreibe(d.quelle / ordner / "serie.json", json.dumps(dict(SERIE_JSON, id="maer", folgen=[folge])))
    for n in namen:
        schreibe(d.quelle / ordner / folge / n, n.encode() * 5)
    schreibe(d.quelle / "anderer" / "x.mp3", b"x")
    w = baue(d, [E(ordner)], fertig=True)
    aufrufe = spion_rsync(w, d)
    pfad = w.sy._teilfolgen_pfad
    erster = {}
    orig = w.sy._ziel_schritt

    async def schritt(ziel, sch, reserve):
        if sch.name.startswith("track") and not erster:
            erster.update(json.loads(pfad.read_text())["folgen"])
        return await orig(ziel, sch, reserve)

    w.sy._ziel_schritt = schritt
    await lauf(w, ziel=ev.Ziel("maer", ordner=ordner, folge=None, lesezeichen_folge=folge, lesezeichen_track=1))
    assert w.aus.abbruch() is None, w.aus.abbruch()
    assert dateien(d.box) == {f"{ordner}/serie.json"} | {f"{ordner}/{folge}/{n}" for n in namen}
    assert erster == {f"{ordner}/{folge}": sorted(namen)}
    assert not (d.box / "anderer").exists()
    assert [sorted(x["neu"])[0].rsplit("/", 1)[-1] for x in aufrufe if not x["liste"]][1] == namen[1]


# --- MPD vor der Bibliothek (W1-4 B2) -------------------------------------------------------------------------


def mit_offen(w):
    """Hängt ``bei_mpd_offen`` ein und schreibt es in dasselbe Protokoll wie die Ereignisse."""
    w.offen = []

    def offen(ordner):
        w.log.append(("offen", ordner))
        w.offen.append(ordner)

    w.sy.bei_mpd_offen = offen
    return w


async def test_abbruch_ziel_nach_geholtem_meldet_die_offenen_ordner_vor_dem_ereignis(rsync_daemon):
    d = rsync_daemon
    reihe(d, folgen=("f1",), tracks=4, groesse=60_000)
    eingelesen = []

    async def einlesen():
        eingelesen.append(1)

    w = mit_offen(baue(d, [E("reihe")], zusatz=("--bwlimit=60",), einlesen=einlesen))  # Revision nicht fertig: der Hauptteil holt
    assert await w.sy.start("auswahl_neu")
    while len([p for p in dateien(d.box) if p.endswith(".mp3")]) < 1:
        await asyncio.sleep(0.05)
    await asyncio.sleep(0.3)
    assert w.sy.ziel_abbrechen()  # wie ``app`` nach ``ziel_fehlt``
    await w.sy.warte_ende()
    assert w.aus.abbruch() == "ziel"
    assert dateien(d.box)  # Dateien liegen auf der Platte
    assert w.offen == [("reihe",)] and eingelesen == []  # kein Einlesen im Abbruch, aber ``app`` erfährt, wo MPD noch lesen muss
    assert w.log.index(("offen", ("reihe",))) < w.log.index(("ev", "SyncAbgebrochen", "ziel"))


async def test_fertig_nach_vollem_einlesen_meldet_nichts_offen(rsync_daemon):
    d = rsync_daemon
    reihe(d, folgen=("f1",), tracks=2)
    eingelesen = []

    async def einlesen():
        eingelesen.append(1)

    w = mit_offen(baue(d, [E("reihe")], einlesen=einlesen))
    await lauf(w, "auswahl_neu")
    assert w.aus.fertig() is not None and eingelesen and w.offen == []


async def test_nur_ziel_phase_meldet_die_geholten_ordner_offen(rsync_daemon):
    """Die Ziel-Phase allein liest nie ganz ein (das Teilladen macht ``update`` je Ordner): ``SyncFertig`` bringt die Ordner trotzdem an ``app``."""
    d = rsync_daemon
    reihe(d, folgen=("f1",), tracks=2)
    eingelesen = []

    async def einlesen():
        eingelesen.append(1)

    w = mit_offen(baue(d, [E("reihe")], fertig=True, einlesen=einlesen))
    await lauf(w, ziel=ziel_von(lz_folge="f1"))
    assert w.aus.fertig() is not None and eingelesen == [] and w.offen == [("reihe",)]
    assert w.log.index(("offen", ("reihe",))) < w.log.index(("ev", "SyncFertig", None))


async def test_abbruch_mit_loeschen_liest_ganz_ein_und_meldet_nichts_offen(rsync_daemon):
    d = rsync_daemon
    reihe(d, folgen=("f1",), tracks=1)
    w = mit_offen(baue(d, [E("reihe")]))
    w.sy._geloescht = 1
    w.sy._geholt_ordner = {"reihe"}
    eingelesen = []

    async def einlesen():
        eingelesen.append(1)

    w.sy._einlesen = einlesen
    await w.sy._nach_abbruch("ziel")
    assert eingelesen == [1] and w.sy._geholt_ordner == set()
