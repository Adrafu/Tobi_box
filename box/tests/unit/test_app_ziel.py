"""``App`` und das Ziel (W1-3, ``docs/designs/spielen-waehrend-sync.md`` 5.1, 5.5, 6, 11 „``app``“).

Ohne rsync: ``Sync`` ist durch ``FakeSync`` ersetzt (Zustand, ``start``, ``ziel_abbrechen``); die Rückrufe (``bei_phase``, ``bei_ziel_ende``,
``bei_datei_da``) und die Ende-Ereignisse (``SyncFertig``, ``SyncAbgebrochen``) ruft der Test selbst, wie der echte ``Sync`` es tut
(der Sync selbst: ``test_sync_ziel.py``; mit echtem rsync: ``cuj/test_cuj26_spielen_waehrend_sync.py``).
"""

from __future__ import annotations

import asyncio
import dataclasses
import time

import pytest
from fixtures.audio import erzeuge_serie
from fixtures.dienst import baue_dienst, netz_strom_abschnitt, sync_abschnitt

from tobibox import app as app_modul
from tobibox import auswahl as a
from tobibox import events as ev
from tobibox import library
from tobibox import zielvermittlung as zv

pytestmark = pytest.mark.asyncio

LISTE = "a3f9c1e07b2d4856"


def auswahl_fuer(ordner, revision=1000):
    eintraege = [{"serie": f"s-{o}", "ordner": o, "grund": "tobie", "bytes": 0} for o in ordner]
    r = a.parse_auswahl({"v": 1, "revision": revision, "liste_id": LISTE, "auswahl_id": f"id{revision}", "gekuerzt": False, "eintraege": eintraege})
    assert r.gueltig
    return r.auswahl


def Z(name, **kw):
    return ev.Ziel(f"s-{name}", **kw)


class FakeSync:
    """Der Teil von ``Sync``, den ``app`` und ``ZielVermittlung`` benutzen."""

    def __init__(self):
        self.laeuft = False
        self.phase = "aus"
        self.ziel = None
        self.starts: list[tuple] = []
        self.start_geht = True
        self.abbrechen_geht = True
        self.abbrueche = 0
        self.feste: list[tuple] = []
        self.takts: list = []
        self.takt_intervalle: list = []
        self.konfig = type("K", (), {"intervall_s": 3600.0})()
        self.netz_bekannt = True
        self.holen_revision = None
        self.letzter_start = None
        self.fehler: Exception | None = None
        self.aus = None  # Ausgabe für ``SyncAbgebrochen("regel")``, wie der echte ``Sync.start`` es sendet

    async def start(self, grund="ha", ziel=None):
        self.starts.append((grund, ziel))
        if self.fehler is not None:
            raise self.fehler
        if not self.start_geht and not self.laeuft and self.aus is not None:
            self.aus(ev.SyncAbgebrochen("regel"))
        if self.start_geht and not self.laeuft:
            self.laeuft, self.ziel, self.phase = True, ziel, "ziel" if ziel is not None else "haupt"
            return True
        return False

    def ziel_abbrechen(self):
        self.abbrueche += 1
        return self.abbrechen_geht

    async def takt(self, intervall_s=None, ziel=None):
        self.takts.append(ziel)
        self.takt_intervalle.append(intervall_s)
        return False

    async def warte_ende(self):
        pass

    async def abbrechen(self, grund="x"):
        pass

    async def beenden(self):
        pass

    def erlaubt(self, nur_ziel=False):
        return True

    def setze_feste_ziele(self, ziele):
        self.feste.append(tuple(sorted(z.ordner for z in ziele if z is not None)))

    def __getattr__(self, name):  # ``setze_netz`` und die übrigen Eingaben
        if name.startswith("setze_"):
            return lambda *x, **k: None
        raise AttributeError(name)

    def ende(self):
        self.laeuft, self.phase, self.ziel = False, "aus", None


@pytest.fixture
async def d(tmp_path, kurz, monkeypatch):
    monkeypatch.setattr(zv, "ENTPRELLEN_S", 0.15)
    monkeypatch.setattr(app_modul, "TEILLADEN_ABSTAND_S", 0.4)
    dienst = baue_dienst(tmp_path, kurz, monkeypatch, netz_strom_abschnitt() + sync_abschnitt(1))
    await dienst.app.starte()
    fs = FakeSync()
    dienst.app.sync = fs
    dienst.app.ziele.sync = fs
    dienst.fs = fs
    fs.aus = dienst.app.ereignisse.put_nowait
    dienst.zh = []  # alle ``ZielHolen`` in der Reihenfolge, in der sie in die Warteschlange gehen
    orig = dienst.app.ziele._melde

    def melde(e):
        if isinstance(e, ev.ZielHolen):
            dienst.zh.append((e.serie_id, e.stand, e.grund))
        orig(e)

    dienst.app.ziele._melde = melde
    dienst.app.auswahl.annehmen(auswahl_fuer(["x", "y", "z"]))
    yield dienst
    await dienst.app.beende()


def anfrage(ziel):
    return ev.SyncStarten("ziel_fehlt", ziel)


async def lauf_ende(d, e):
    """Der Lauf ist zu Ende: ``bei_phase("aus")``, dann das Ereignis (wie ``Sync._lauf``)."""
    d.fs.ende()
    d.app.ziele.bei_phase("aus", None)
    await d.sende(e)


# --- 6.1 Antworten -------------------------------------------------------------------------------------------------------------


async def test_anfrage_startet_mit_ordner_und_laeuft_kommt_mit_der_phase(d):
    await d.app._sync_starten(anfrage(Z("x", lesezeichen_folge="f2", lesezeichen_track=3)))
    assert d.fs.starts == [("ziel_fehlt", Z("x"))] and d.fs.starts[0][1].ordner == "x" and d.fs.starts[0][1].lesezeichen_track == 3
    assert d.zh == []  # Ton und Ring erst, wenn das Holen wirklich läuft (K5)
    d.app.ziele.bei_phase("ziel", d.fs.starts[0][1])
    assert d.zh == [("s-x", "laeuft", None)]
    await d.app.ziele.bei_ziel_ende(Z("x"), None)
    assert d.zh[-1] == ("s-x", "ende", None) and d.app.ziele.offen is None
    await lauf_ende(d, ev.SyncFertig(1, 0))


async def test_nicht_in_der_auswahl_und_weggelassen_antworten_selbst_mit_ende(d, monkeypatch):
    monkeypatch.setattr(zv, "ZIEL_AUSWAHL_WARTEN_S", 0.05)  # nicht in der Auswahl: erst ``vorgemerkt``, nach der Frist ``ende`` (Befund 07.12.)
    await d.app._sync_starten(anfrage(Z("fremd")))
    assert d.zh == [("s-fremd", "vorgemerkt", None)]
    await asyncio.sleep(0.2)
    assert d.zh == [("s-fremd", "vorgemerkt", None), ("s-fremd", "ende", "nicht_in_auswahl")] and d.fs.starts == []
    d.zh.clear()
    d.app.auswahl.setze_fertig(1000, {"ignoriert": ["s-y"]})
    await d.app._sync_starten(anfrage(Z("y")))
    assert d.zh[-1] == ("s-y", "ende", "weggelassen") and d.fs.starts == []


async def test_regel_nein_gibt_ende_regel(d):
    d.fs.start_geht = False
    await d.app._sync_starten(anfrage(Z("x")))
    assert d.zh == [("s-x", "ende", "regel")]


async def test_ohne_gespeicherte_auswahl_spiegelt_der_lauf_und_das_ziel_bekommt_ende(d):
    d.app.auswahl.auswahl = None
    await d.app._sync_starten(anfrage(Z("x")))
    assert d.zh == [("s-x", "ende", "nicht_in_auswahl")] and d.fs.starts == [("ziel_fehlt", None)]


async def test_ohne_sync_antwortet_app_mit_nicht_eingerichtet(d):
    d.app.sync = None
    await d.app._sync_starten(anfrage(Z("x")))
    await d.ruhe()
    assert "SyncAbgebrochen" in d.app.gesehen and "ZielHolen" in d.app.gesehen


async def test_dasselbe_ziel_laeuft_als_antwort_und_bricht_nie_ab(d):
    await d.app._sync_starten(anfrage(Z("x")))
    d.app.ziele.bei_phase("ziel", d.fs.ziel)
    await d.app._sync_starten(anfrage(Z("x", lesezeichen_track=5)))  # das Lesezeichen zählt nicht
    await asyncio.sleep(0.3)
    assert d.zh == [("s-x", "laeuft", None), ("s-x", "laeuft", None)] and d.fs.abbrueche == 0 and len(d.fs.starts) == 1


async def test_anderes_ziel_in_der_ziel_phase_vorgemerkt_und_erst_nach_3_s_ruhe_abgebrochen(d):
    await d.app._sync_starten(anfrage(Z("x")))
    d.app.ziele.bei_phase("ziel", d.fs.ziel)
    await d.app._sync_starten(anfrage(Z("y")))
    assert d.zh[-1] == ("s-y", "vorgemerkt", None) and d.fs.abbrueche == 0
    await asyncio.sleep(0.08)
    await d.app._sync_starten(anfrage(Z("z")))  # weiterer Wechsel: die Frist beginnt neu, y ist ersetzt
    assert ("s-y", "ende", "ersetzt") in d.zh
    await asyncio.sleep(0.1)
    assert d.fs.abbrueche == 0
    await asyncio.sleep(0.2)
    assert d.fs.abbrueche == 1


async def test_zurueck_zum_laufenden_ziel_nimmt_den_wunsch_zurueck(d):
    await d.app._sync_starten(anfrage(Z("x")))
    d.app.ziele.bei_phase("ziel", d.fs.ziel)
    await d.app._sync_starten(anfrage(Z("y")))
    await d.app._sync_starten(anfrage(Z("x")))
    await asyncio.sleep(0.4)
    assert d.fs.abbrueche == 0 and ("s-y", "ende", "ersetzt") in d.zh and d.zh[-1] == ("s-x", "laeuft", None)


async def test_abbruch_dann_neustart_mit_dem_neuen_ziel_und_ersetzt_fuer_das_alte(d):
    await d.app._sync_starten(anfrage(Z("x")))
    alt = d.fs.ziel
    d.app.ziele.bei_phase("ziel", alt)
    await d.app._sync_starten(anfrage(Z("y")))
    await asyncio.sleep(0.4)
    assert d.fs.abbrueche == 1
    # der Sync meldet das Ende der alten Ziel-Phase (Grund ``ziel``), dann ``SyncAbgebrochen("ziel")``
    await d.app.ziele.bei_ziel_ende(alt, "ziel")
    assert d.zh[-1] == ("s-x", "ende", "ersetzt")
    await lauf_ende(d, ev.SyncAbgebrochen("ziel"))
    await d.warte(lambda: len(d.fs.starts) == 2, 3.0, "Neustart")
    assert d.fs.starts[1] == ("ziel_fehlt", Z("y")) and d.fs.starts[1][1].ordner == "y"
    d.app.ziele.bei_phase("ziel", d.fs.ziel)
    assert d.zh[-1] == ("s-y", "laeuft", None)  # das neue Ziel bekommt sein eigenes ``laeuft``, kein falsches ``ende``
    assert [z for z in d.zh if z[1] == "ende"] == [("s-x", "ende", "ersetzt")]


@pytest.mark.parametrize("fall", ["herunterfahren", "ungueltig", "fehler", "regel", "ohne_wunsch"])
async def test_pflicht_nach_abbruch_ziel_folgt_immer_ein_ende_fuer_idle(d, monkeypatch, fall):
    """Jeder Weg, der nicht neu startet, gibt ``idle`` ein Ende (``SyncAbgebrochen``); der Weg, der startet, ``SyncGestartet`` (der echte ``Sync``)."""
    d.fs.abbrechen_geht = True
    d.app.ziele.abbruch_angefordert = True
    d.app.ziele.wunsch = None if fall == "ohne_wunsch" else Z("y")
    monkeypatch.setattr(d.app.ziele, "_herunterfahren", lambda: fall == "herunterfahren")
    if fall == "ungueltig":
        d.app.auswahl.annehmen(auswahl_fuer(["x"], revision=1001))
    if fall == "fehler":
        d.fs.fehler = RuntimeError("kaputt")
    if fall == "regel":
        d.fs.start_geht = False
    await d.sende(ev.SyncGestartet())  # ``idle`` hält den Sync für laufend
    assert d.app.kern.teil["idle"].sync_laeuft is True
    vorher = len(d.gesehen("SyncAbgebrochen"))
    await d.sende(ev.SyncAbgebrochen("ziel"))
    await d.warte(lambda: len(d.gesehen("SyncAbgebrochen")) >= vorher + 2, 3.0, f"schließendes Ende für {fall}")
    await d.ruhe()
    assert len(d.gesehen("SyncAbgebrochen")) == vorher + 2, fall  # ``ziel`` und genau ein schließendes Ende
    assert d.app.ziele.wunsch is None and not d.app.ziele.abbruch_angefordert
    assert d.app.kern.teil["idle"].sync_laeuft is False  # die Pflicht selbst: ``idle`` hält den Sync nicht für ewig laufend (sonst fährt die Box nie herunter)


async def test_wunsch_wird_geloescht_wenn_ein_lauf_das_ziel_schon_traegt(d):
    d.fs.laeuft, d.fs.phase, d.fs.ziel = True, "ziel", Z("x")
    await d.app._sync_starten(anfrage(Z("y")))
    assert d.app.ziele.wunsch == Z("y")
    d.app.ziele.bei_phase("ziel", Z("y"))
    assert d.app.ziele.wunsch is None


async def test_ende_ziel_im_sicherheitsnetz_wird_ersetzt(d):
    await d.app._sync_starten(anfrage(Z("x")))
    d.app.ziele.bei_phase("ziel", d.fs.ziel)
    await lauf_ende(d, ev.SyncAbgebrochen("ziel"))
    await d.warte(lambda: ("s-x", "ende", "ersetzt") in d.zh, 2.0, "ersetzt")


async def test_start_ok_nach_abbruch_ziel_gibt_syncgestartet_statt_ende(d):
    await d.app._sync_starten(anfrage(Z("x")))
    d.app.ziele.bei_phase("ziel", d.fs.ziel)
    d.app.ziele.wunsch = Z("y")
    d.app.ziele.abbruch_angefordert = True
    vorher = d.gesehen("SyncAbgebrochen")
    await lauf_ende(d, ev.SyncAbgebrochen("ziel"))
    await d.warte(lambda: len(d.fs.starts) == 2, 3.0, "Neustart")
    assert len(d.gesehen("SyncAbgebrochen")) == len(vorher) + 1  # nur das ``ziel`` selbst; ``SyncGestartet`` schließt für ``idle`` (der echte Sync sendet es)


async def test_vorgemerkt_wenn_abbruch_nicht_erlaubt_und_neustart_nach_dem_ende(d):
    d.fs.laeuft, d.fs.phase, d.fs.ziel = True, "haupt", None  # ein Lauf im Aufräumen
    d.fs.abbrechen_geht = False
    await d.app._sync_starten(anfrage(Z("y")))
    assert d.zh == [("s-y", "vorgemerkt", None)] and d.fs.abbrueche == 1 and not d.app.ziele.abbruch_angefordert
    await lauf_ende(d, ev.SyncFertig(0, 2))
    await d.warte(lambda: len(d.fs.starts) == 1, 3.0, "Neustart nach dem Ende")
    assert d.fs.starts[0] == ("ziel_fehlt", Z("y"))


async def test_hauptteil_wird_sofort_abgebrochen_ohne_entprellen(d):
    d.fs.laeuft, d.fs.phase, d.fs.ziel = True, "haupt", None
    await d.app._sync_starten(anfrage(Z("y")))
    assert d.fs.abbrueche == 1 and d.app.ziele.abbruch_angefordert and d.zh == [("s-y", "vorgemerkt", None)]


async def test_notfall_beim_ende_kein_neustart_der_wunsch_bekommt_ende(d):
    await d.app._sync_starten(anfrage(Z("x")))
    d.app.ziele.bei_phase("ziel", d.fs.ziel)
    await d.app._sync_starten(anfrage(Z("y")))
    await lauf_ende(d, ev.SyncAbgebrochen("netz_weg"))
    await asyncio.sleep(0.3)
    assert len(d.fs.starts) == 1 and d.zh[-1] == ("s-y", "ende", "netz_weg")
    assert d.app.ziele.offen == Z("y")  # das Ziel bleibt offen für den nächsten Lauf


async def test_laeuft_schon_ein_lauf_der_beim_start_dazwischenkam_nimmt_den_weg_lauf_aktiv(d):
    ersatz = d.fs.start

    async def start(grund="ha", ziel=None):
        d.fs.laeuft, d.fs.phase, d.fs.ziel = True, "haupt", None  # ein Lauf begann inzwischen
        return False

    d.fs.start = start
    await d.app._sync_starten(anfrage(Z("y")))
    assert d.fs.abbrueche == 1 and d.zh == [("s-y", "vorgemerkt", None)]
    d.fs.start = ersatz


async def test_jedes_ende_aus_dem_sync_geht_durch(d):
    for grund in ("rsync_fehler", "abgebrochen", "quelle_fehlt", "akku_tiefstand", "ziel", "kein_platz", "nicht_auf_nas"):
        await d.app.ziele.bei_ziel_ende(Z("x"), grund)
        assert d.zh[-1] == ("s-x", "ende", "ersetzt" if grund == "ziel" else grund)


async def test_sicherheitsnetz_lauf_ohne_ende_gibt_eines_fuer_jede_offene_anfrage(d):
    await d.app._sync_starten(anfrage(Z("x")))  # gestartet, aber der Lauf endet vor der Ziel-Phase
    await lauf_ende(d, ev.SyncAbgebrochen("netz_weg"))
    assert d.zh == [("s-x", "ende", "netz_weg")]


# --- 6.3 Offenes Ziel ----------------------------------------------------------------------------------------------------------


async def test_offenes_ziel_geht_an_jeden_lauf_takt_ha_netz_auswahl(d):
    await d.app._sync_starten(anfrage(Z("x")))
    await d.app.ziele.bei_ziel_ende(Z("x"), "netz_weg")  # bleibt offen
    await lauf_ende(d, ev.SyncAbgebrochen("netz_weg"))
    await asyncio.sleep(0.3)
    assert d.fs.takts and d.fs.takts[-1] == Z("x") and d.fs.takts[-1].ordner == "x"
    for grund in ("ha", "start_lader", "konfig_neu", "auswahl_neu"):
        d.fs.ende()
        await d.app._sync_starten(ev.SyncStarten(grund))
        assert d.fs.starts[-1] == (grund, Z("x")), grund


async def test_offenes_ziel_ende_bei_fertig_ersetzt_und_nicht_mehr_gilt(d):
    v = d.app.ziele
    await d.app._sync_starten(anfrage(Z("x")))
    await v.bei_ziel_ende(Z("x"), None)
    assert v.offen is None and v.ziel_fuer_lauf() is None
    for grund in ("nicht_in_auswahl", "weggelassen", "nicht_auf_nas"):
        v.offen = Z("y")
        await v.bei_ziel_ende(Z("y"), grund)
        assert v.offen is None, grund
    v.offen = Z("y")
    d.app.auswahl.annehmen(auswahl_fuer(["x"], revision=1005))  # y nicht mehr in der Auswahl
    assert v.ziel_fuer_lauf() is None and v.offen is None


async def test_nach_kein_platz_ruht_es_bis_ein_hauptteil_gelaufen_ist(d):
    v = d.app.ziele
    await d.app._sync_starten(anfrage(Z("x")))
    v.bei_phase("ziel", d.fs.ziel)
    await v.bei_ziel_ende(Z("x"), "kein_platz")
    await lauf_ende(d, ev.SyncFertig(0, 0))
    assert v.offen == Z("x") and v.ziel_fuer_lauf() is None  # ruht: der Takt-Lauf bekommt es nicht mit
    d.zh.clear()
    await d.app._sync_starten(anfrage(Z("x")))  # der Tobie liegt noch einmal auf: kein Abbruch für nichts
    assert d.zh == [("s-x", "ende", "kein_platz")] and len(d.fs.starts) == 1
    v.bei_phase("haupt", None)  # ein Hauptteil läuft
    assert v.ziel_fuer_lauf() == Z("x")


async def test_offenes_ziel_nicht_gespeichert(d):
    await d.app._sync_starten(anfrage(Z("x")))
    assert not any("ziel" in p.name for p in d.app.konfig.pfade.zustand.glob("*.json"))


async def test_feste_ziele_offenes_ziel_und_liegender_tobie(d):
    await d.app._sync_starten(anfrage(Z("y")))
    await d.sende(ev.Takt())
    assert d.fs.feste[-1] == ("y",)
    # der Tobie BEKANNT ist der Serie ``BAER`` zugeordnet; sie steht in der Auswahl unter dem Ordner ``baer-ordner``
    eintraege = [{"serie": "8c21d5e9a0b7", "ordner": "baer-ordner", "grund": "tobie", "bytes": 0}, {"serie": "s-y", "ordner": "y", "grund": "tobie", "bytes": 0}]
    r = a.parse_auswahl({"v": 1, "revision": 1010, "liste_id": LISTE, "auswahl_id": "i", "gekuerzt": False, "eintraege": eintraege})
    d.app.auswahl.annehmen(r.auswahl)
    await d.auflegen("04a1b2c3")
    assert d.fs.feste[-1] == ("baer-ordner", "y")


# --- 6.2 Bibliothek nachziehen -------------------------------------------------------------------------------------------------


def neue_serie(d, name="neu1", sid="dddddddddddd", tracks=("01.wav",)):
    erzeuge_serie(d.medien, name, list(tracks), serie_id=sid, dauer_s=1.0)


async def test_datei_da_teilladen_mit_mpd_update_und_ende_erst_danach(d):
    aktualisiert = []

    async def aktualisiere(ordner):
        aktualisiert.append(ordner)

    d.app.player.aktualisiere_ordner = aktualisiere
    await d.app._sync_starten(anfrage(Z("neu1")))  # nur für ``ordner``
    d.app.auswahl.annehmen(auswahl_fuer(["neu1"], revision=1020))
    await d.app._sync_starten(anfrage(Z("neu1")))
    ziel = d.fs.starts[-1][1]
    neue_serie(d)
    d.app._datei_da(ziel, ("neu1/01.wav",))
    d.app._datei_da(ziel, ("neu1/01.wav",))  # doppelt gemeldet: unschädlich
    await d.app.ziele.bei_ziel_ende(ziel, None)
    await d.ruhe()
    assert aktualisiert and set(aktualisiert) == {"neu1"}
    assert d.app.bibliothek.serie("dddddddddddd") is not None
    namen = d.app.gesehen
    i_bib = max(i for i, n in enumerate(namen) if n == "BibliothekGeladen")
    i_ende = max(i for i, n in enumerate(namen) if n == "ZielHolen")
    assert i_bib < i_ende  # ``ZielHolen(ende)`` erst nach dem letzten ``BibliothekGeladen``
    assert not (d.zustand / "dauern.json").read_bytes().count(b"neu1")  # das Teilladen schreibt ``dauern.json`` nicht


async def test_teilladen_hoechstens_alle_5_s_das_erste_sofort(d, monkeypatch):
    zeiten = []
    echt = library.lade_teil

    def lade(*a, **k):
        zeiten.append(time.monotonic())
        return echt(*a, **k)

    monkeypatch.setattr(library, "lade_teil", lade)
    ziel = ev.Ziel("s-neu1", ordner="neu1")
    neue_serie(d)
    t0 = time.monotonic()
    d.app._datei_da(ziel, ("neu1/01.wav",))
    await d.warte(lambda: len(zeiten) == 1, 2.0, "erstes Teilladen")
    assert zeiten[0] - t0 < 0.3  # sofort
    for _ in range(3):
        d.app._datei_da(ziel, ("neu1/01.wav",))
    await d.warte(lambda: len(zeiten) == 2, 2.0, "zweites Teilladen")
    assert zeiten[1] - zeiten[0] >= 0.35  # (``TEILLADEN_ABSTAND_S`` im Test 0,4 s)
    await asyncio.sleep(0.6)
    assert len(zeiten) == 2  # drei Meldungen, ein Teilladen


async def test_teilladen_ohne_drosselung_solange_die_sitzung_auf_medien_wartet(d, monkeypatch):
    """Start mit Polster 4.3: Wartet die Sitzung (stille Frist oder Warten auf Medien), entfällt die Drosselung von 5 s (im Test 0,4 s)."""
    from tobibox import session as session_modul

    zeiten = []
    echt = library.lade_teil

    def lade(*a, **k):
        zeiten.append(time.monotonic())
        return echt(*a, **k)

    monkeypatch.setattr(library, "lade_teil", lade)
    monkeypatch.setattr(app_modul, "TEILLADEN_ABSTAND_S", 30.0)  # ohne Warten läge das zweite Teilladen weit hinten
    ziel = ev.Ziel("s-neu1", ordner="neu1")
    neue_serie(d)
    d.app._datei_da(ziel, ("neu1/01.wav",))
    await d.warte(lambda: len(zeiten) == 1, 2.0, "erstes Teilladen")
    # die Sitzung beginnt zu warten (stille Frist am Ende), während die Drosselung noch läuft
    d.app._datei_da(ziel, ("neu1/01.wav",))
    await asyncio.sleep(0.5)
    assert len(zeiten) == 1  # gedrosselt
    wartend = dataclasses.replace(d.app.kern.session, leise_luecke=True)
    assert session_modul.wartet_auf_ziel(wartend)
    d.app.kern = dataclasses.replace(d.app.kern, teil={**d.app.kern.teil, "session": wartend})
    t0 = time.monotonic()
    await d.warte(lambda: len(zeiten) == 2, 2.0, "zweites Teilladen ohne Drosselung")
    assert zeiten[1] - t0 < 1.0


async def test_teilladen_beim_warten_hat_einen_mindestabstand(d, monkeypatch):
    """CP-1: Zwei „Datei da“ im Abstand von 0,1 s beim Warten ergeben ein Laden, nicht zwei."""
    from tobibox import session as session_modul

    zeiten = []
    echt = library.lade_teil

    def lade(*a, **k):
        zeiten.append(time.monotonic())
        return echt(*a, **k)

    monkeypatch.setattr(library, "lade_teil", lade)
    monkeypatch.setattr(app_modul, "TEILLADEN_ABSTAND_S", 30.0)
    monkeypatch.setattr(app_modul, "TEILLADEN_WARTEN_ABSTAND_S", 0.6)
    wartend = dataclasses.replace(d.app.kern.session, leise_luecke=True)
    d.app.kern = dataclasses.replace(d.app.kern, teil={**d.app.kern.teil, "session": wartend})
    ziel = ev.Ziel("s-neu1", ordner="neu1")
    neue_serie(d)
    d.app._datei_da(ziel, ("neu1/01.wav",))
    await d.warte(lambda: len(zeiten) == 1, 2.0, "erstes Teilladen")
    await asyncio.sleep(0.1)
    d.app._datei_da(ziel, ("neu1/01.wav",))
    await asyncio.sleep(0.3)
    assert len(zeiten) == 1  # Mindestabstand
    await d.warte(lambda: len(zeiten) == 2, 2.0, "zweites Teilladen nach dem Mindestabstand")
    assert 0.5 <= zeiten[1] - zeiten[0] < 5.0


async def test_teilladen_drosselung_gilt_nach_dem_ende_des_wartens_wieder(d, monkeypatch):
    """CP-6: Endet das Warten, während die Schleife schläft, gilt wieder ``TEILLADEN_ABSTAND_S``."""
    zeiten = []
    echt = library.lade_teil

    def lade(*a, **k):
        zeiten.append(time.monotonic())
        return echt(*a, **k)

    monkeypatch.setattr(library, "lade_teil", lade)
    monkeypatch.setattr(app_modul, "TEILLADEN_ABSTAND_S", 30.0)
    monkeypatch.setattr(app_modul, "TEILLADEN_WARTEN_ABSTAND_S", 0.3)
    ruhig = d.app.kern.session
    wartend = dataclasses.replace(ruhig, leise_luecke=True)
    d.app.kern = dataclasses.replace(d.app.kern, teil={**d.app.kern.teil, "session": wartend})
    ziel = ev.Ziel("s-neu1", ordner="neu1")
    neue_serie(d)
    d.app._datei_da(ziel, ("neu1/01.wav",))
    await d.warte(lambda: len(zeiten) == 1, 2.0, "erstes Teilladen")
    d.app._datei_da(ziel, ("neu1/01.wav",))
    d.app.kern = dataclasses.replace(d.app.kern, teil={**d.app.kern.teil, "session": ruhig})  # das Warten endet, die Schleife schläft schon
    await asyncio.sleep(1.0)
    assert len(zeiten) == 1  # wieder gedrosselt (30 s)


async def test_bibliothek_neu_laden_waehrend_eines_ladens_wird_gemerkt_und_nachgeholt(d, monkeypatch):
    anzahl = []
    echt = d.app._lade_voll

    async def langsam():
        anzahl.append(1)
        await asyncio.sleep(0.2)
        await echt()

    monkeypatch.setattr(d.app, "_lade_voll", langsam)
    t = asyncio.create_task(d.app._bibliothek_neu_laden())
    await asyncio.sleep(0.05)
    await d.app._bibliothek_neu_laden()  # während des Ladens: gemerkt
    await asyncio.sleep(0.05)
    await d.app._bibliothek_neu_laden()
    await t
    assert len(anzahl) == 2 and d.app._bibliothek_laedt is False


async def test_lauf_ende_mit_geholtem_laedt_neu_auch_nach_abbruch(d, monkeypatch):
    geladen = []

    async def neu():
        geladen.append(1)

    monkeypatch.setattr(d.app, "_bibliothek_neu_laden", neu)
    d.app._datei_da(ev.Ziel("s-x"), ("x/01.wav",))  # ohne ``ordner``: kein Teilladen, aber „geholt“
    await lauf_ende(d, ev.SyncAbgebrochen("netz_weg"))
    await d.ruhe()
    await asyncio.sleep(0.05)
    assert geladen == [1]
    await lauf_ende(d, ev.SyncAbgebrochen("netz_weg"))  # nichts geholt: nichts laden
    await asyncio.sleep(0.05)
    assert geladen == [1]


async def test_abbruch_nach_beginn_des_hauptteils_laedt_einmal_voll_neu(d, monkeypatch):
    geladen = []

    async def neu():
        geladen.append(1)

    monkeypatch.setattr(d.app, "_bibliothek_neu_laden", neu)
    d.app._bei_phase("ziel", ev.Ziel("s-x"))
    await lauf_ende(d, ev.SyncAbgebrochen("netz_weg"))  # nur Ziel-Phase, nichts geholt
    await asyncio.sleep(0.05)
    assert geladen == []
    d.app._bei_phase("haupt", None)
    assert d.app._haupt_begonnen
    await lauf_ende(d, ev.SyncAbgebrochen("netz_weg"))  # Hauptteil begonnen: einmal voll neu
    await asyncio.sleep(0.05)
    assert geladen == [1]
    assert not d.app._haupt_begonnen
    await lauf_ende(d, ev.SyncAbgebrochen("netz_weg"))  # der Merker ist zurückgesetzt
    await asyncio.sleep(0.05)
    assert geladen == [1]


async def test_fertig_ohne_neu_laedt_nicht_nur_wegen_des_hauptteils(d, monkeypatch):
    geladen = []

    async def neu():
        geladen.append(1)

    monkeypatch.setattr(d.app, "_bibliothek_neu_laden", neu)
    d.app._bei_phase("haupt", None)
    await lauf_ende(d, ev.SyncFertig(neu=0, geloescht=0))
    await asyncio.sleep(0.05)
    assert geladen == []
    assert not d.app._haupt_begonnen


def merke_veroeffentlichung(d, protokoll):
    """Schreibt jedes ``BibliothekGeladen`` ins Protokoll, mit der Antwort, ob es die neue Serie ``dddddddddddd`` zeigt."""
    orig = d.app.ereignisse.put_nowait

    def put(e):
        if isinstance(e, ev.BibliothekGeladen):
            protokoll.append(("geladen", any(s.id == "dddddddddddd" for s in e.serien)))
        return orig(e)

    d.app.ereignisse.put_nowait = put


async def test_abbruch_mit_geholtem_liest_mpd_ein_bevor_die_bibliothek_es_zeigt(d):
    """Fehler W1-4 B2: Abbruch ``ziel`` nach dem Holen, kein Einlesen mehr: ``BibliothekGeladen`` darf die Dateien erst zeigen, wenn MPD den Ordner gelesen hat."""
    protokoll = []

    async def einlesen_ordner(ordner):
        protokoll.append(("mpd", ordner))
        await asyncio.sleep(0.2)  # MPD liest noch: die Veröffentlichung muss warten
        protokoll.append(("mpd_fertig", ordner))

    d.app.player.einlesen_ordner = einlesen_ordner
    merke_veroeffentlichung(d, protokoll)
    neue_serie(d)
    d.app._bei_phase("haupt", None)
    d.app._mpd_offen_merken(("neu1",))  # der Sync meldet es vor seinem Ereignis (``bei_mpd_offen``)
    await lauf_ende(d, ev.SyncAbgebrochen("ziel"))
    await d.warte(lambda: d.app.bibliothek.serie("dddddddddddd") is not None, 3.0, "Bibliothek mit der neuen Serie")
    assert protokoll == [("mpd", "neu1"), ("mpd_fertig", "neu1"), ("geladen", True)]
    assert not d.app._mpd_offen


async def test_mehrere_offene_ordner_ein_update_fuer_alles_und_das_laufende_ziel_zaehlt_mit(d):
    gerufen = []

    async def einlesen_ordner(ordner):
        gerufen.append(ordner)

    d.app.player.einlesen_ordner = einlesen_ordner
    await d.app._sync_starten(anfrage(Z("y")))  # das laufende Ziel (Ordner ``y``) holt schon wieder
    d.app._mpd_offen_merken(("x",))
    await d.app._bibliothek_neu_laden()
    assert gerufen == [""]  # zwei Ordner: ein ``update`` für alles
    d.fs.ende()
    gerufen.clear()
    d.app._mpd_offen_merken(("x",))
    await d.app._bibliothek_neu_laden()
    assert gerufen == ["x"]
    gerufen.clear()
    await d.app._bibliothek_neu_laden()  # nichts offen: kein ``update``
    assert gerufen == []


async def test_neustart_nach_abbruch_ziel_wartet_nicht_auf_das_einlesen(d):
    """Das Einlesen und Neuladen laufen in einer eigenen Aufgabe: der Neustart des Syncs nach ``SyncAbgebrochen("ziel")`` wird nicht aufgehalten."""
    frei = asyncio.Event()

    async def einlesen_ordner(ordner):
        await frei.wait()

    d.app.player.einlesen_ordner = einlesen_ordner
    await d.app._sync_starten(anfrage(Z("x")))
    alt = d.fs.ziel
    d.app.ziele.bei_phase("ziel", alt)
    await d.app._sync_starten(anfrage(Z("y")))  # anderes Ziel: Abbruch für das neue Ziel, dann Neustart
    await asyncio.sleep(0.4)
    await d.app.ziele.bei_ziel_ende(alt, "ziel")
    d.app._bei_phase("haupt", None)
    d.app._mpd_offen_merken(("x",))
    await lauf_ende(d, ev.SyncAbgebrochen("ziel"))
    await d.warte(lambda: len(d.fs.starts) == 2, 1.0, "Neustart, obwohl MPD noch liest")
    assert d.app._bibliothek_laedt  # das Laden wartet noch auf MPD, der Neustart nicht
    frei.set()
    await d.warte(lambda: not d.app._bibliothek_laedt, 3.0, "Laden fertig")


async def test_teilladen_liest_dann_wartet_auf_mpd_dann_veroeffentlicht(d):
    protokoll = []

    async def einlesen_ordner(ordner):
        protokoll.append(("mpd", ordner))
        await asyncio.sleep(0.15)
        protokoll.append(("mpd_fertig", ordner))

    d.app.player.einlesen_ordner = einlesen_ordner
    merke_veroeffentlichung(d, protokoll)
    neue_serie(d)
    d.app._datei_da(ev.Ziel("s-neu1", ordner="neu1"), ("neu1/01.wav",))
    await d.warte(lambda: d.app.bibliothek.serie("dddddddddddd") is not None, 3.0, "Teilladen")
    assert protokoll == [("mpd", "neu1"), ("mpd_fertig", "neu1"), ("geladen", True)]


async def test_takt_lauf_mit_offenem_ziel_meldet_laeuft(d):
    d.app.ziele.offen = Z("x")
    d.app.ziele.bei_phase("ziel", Z("x"))  # ein Takt-Lauf beginnt mit der Ziel-Phase
    assert d.zh == [("s-x", "laeuft", None)]


async def test_warnung_prozent_aus_der_konfiguration(tmp_path, kurz, monkeypatch):
    strom = '[netz]\nquelle = "sim"\n[strom]\nquelle = "sim"\nwarnung_prozent = 17\ntiefstand_prozent = 4\n'
    dienst = baue_dienst(tmp_path, kurz, monkeypatch, strom + sync_abschnitt(1))
    assert dienst.app.kern.teil["idle"].warnung_prozent == 17 and dienst.app.sync._warnung_prozent == 17


# --- Nacharbeit aus dem Review --------------------------------------------------------------------------------------------------


async def test_anfrage_im_fenster_nach_ende_der_ziel_phase_bricht_den_eigenen_lauf_nicht_ab_und_wird_beantwortet(d):
    await d.app._sync_starten(anfrage(Z("x")))
    ziel = d.fs.ziel
    d.app.ziele.bei_phase("ziel", ziel)
    frei = asyncio.Event()

    async def haengt():
        await frei.wait()

    d.app.ziele._vor_ende = haengt
    t = asyncio.create_task(d.app.ziele.bei_ziel_ende(ziel, None))
    await asyncio.sleep(0.02)
    d.zh.clear()
    await d.app._sync_starten(anfrage(Z("x")))  # dasselbe Ziel im Fenster
    assert d.fs.abbrueche == 0
    assert d.zh == [("s-x", "laeuft", None)]  # sofort beantwortet, ``ende`` folgt nach dem Laden
    frei.set()
    await t
    assert d.zh[-1] == ("s-x", "ende", None)


async def test_anfrage_im_fenster_mit_fehlergrund_bekommt_das_ende_sofort_und_nur_einmal(d):
    await d.app._sync_starten(anfrage(Z("x")))
    ziel = d.fs.ziel
    d.app.ziele.bei_phase("ziel", ziel)
    frei = asyncio.Event()

    async def haengt():
        await frei.wait()

    d.app.ziele._vor_ende = haengt
    t = asyncio.create_task(d.app.ziele.bei_ziel_ende(ziel, "kein_platz"))
    await asyncio.sleep(0.02)
    d.zh.clear()
    await d.app._sync_starten(anfrage(Z("x")))
    assert d.fs.abbrueche == 0 and d.zh == [("s-x", "ende", "kein_platz")]
    frei.set()
    await t
    assert d.zh == [("s-x", "ende", "kein_platz")]


async def test_teil_fertig_schluckt_den_abbruch_des_sync_tasks_nicht(d):
    frei = asyncio.Event()

    async def langsam():
        await frei.wait()

    d.app._teil_aufgabe = asyncio.create_task(langsam())
    w = asyncio.create_task(d.app._teil_fertig())
    await asyncio.sleep(0.02)
    w.cancel()
    with pytest.raises(asyncio.CancelledError):
        await w
    assert not d.app._teil_aufgabe.cancelled()
    d.app._teil_aufgabe.cancel()
    assert app_modul.TEILLADEN_WARTEN_MAX_S == 15.0


async def test_ausnahme_im_sicherheitsnetz_verhindert_den_neustart_nicht(d, monkeypatch):
    await d.app._sync_starten(anfrage(Z("x")))
    d.app.ziele.bei_phase("ziel", d.fs.ziel)
    await d.app._sync_starten(anfrage(Z("y")))
    await asyncio.sleep(0.3)
    assert d.fs.abbrueche == 1
    d.fs.ende()
    orig = d.app.ziele._ende

    def kaputt(z, g):
        raise RuntimeError("kaputt")

    monkeypatch.setattr(d.app.ziele, "_ende", kaputt)
    with pytest.raises(RuntimeError):
        d.app.ziele.lauf_ende(ev.SyncAbgebrochen("ziel"))
    monkeypatch.setattr(d.app.ziele, "_ende", orig)
    await asyncio.sleep(0.1)
    assert d.fs.starts[-1][1].serie_id == "s-y"  # der Neustart lief trotzdem


async def test_ausnahme_in_der_anfrage_gibt_beschaeftigt_und_schliesst_idle(d):
    await d.sende(ev.SyncGestartet())  # ``idle`` hält den Sync für laufend
    assert d.app.kern.teil["idle"].sync_laeuft is True
    d.fs.fehler = RuntimeError("start kaputt")
    await d.app._sync_starten(anfrage(Z("x")))
    await d.ruhe()
    assert d.zh[-1] == ("s-x", "ende", "beschaeftigt")
    assert d.app.kern.teil["idle"].sync_laeuft is False


async def test_teilladen_fehler_in_einem_ordner_verliert_die_uebrigen_nicht(d, monkeypatch):
    kaputter = d.app.bibliothek.serien[0].ordner
    echt = library._serie_aus_ordner

    def kaputt(pfad, *a, **k):
        if pfad.name == kaputter:
            raise OSError("kaputt")
        return echt(pfad, *a, **k)

    monkeypatch.setattr(library, "_serie_aus_ordner", kaputt)
    vorher = len(d.app.bibliothek.serien)
    bib = library.lade_teil(d.app.konfig.pfade.medien, kaputter, d.app.bibliothek)
    assert bib is not None and len(bib.serien) == vorher - 1  # der kaputte Ordner fällt weg, die anderen bleiben
    # ``_teil_lauf``: ein Fehler im ersten Ordner hindert den zweiten nicht
    gelesen = []

    async def laden(o):
        gelesen.append(o)
        if o == "a1":
            raise RuntimeError("x")

    monkeypatch.setattr(d.app, "_teil_laden", laden)
    d.app._teil_offen.update({"a1", "b2"})
    await d.app._teil_lauf()
    assert gelesen == ["a1", "b2"]


async def test_neustart_setzt_offen_nicht_wenn_seither_ein_neueres_ziel_angefragt_wurde(d):
    await d.app._sync_starten(anfrage(Z("x")))
    d.app.ziele.bei_phase("ziel", d.fs.ziel)
    await d.app._sync_starten(anfrage(Z("y")))
    await asyncio.sleep(0.3)
    assert d.fs.abbrueche == 1
    d.fs.ende()
    gate = asyncio.Event()

    async def warte():
        await gate.wait()

    d.fs.warte_ende = warte
    d.app.ziele.lauf_ende(ev.SyncAbgebrochen("ziel"))
    await asyncio.sleep(0.02)
    d.app.ziele.offen = None
    d.app.ziele._anfrage_nr += 1  # eine neuere Anfrage ist dazwischengekommen
    gate.set()
    await asyncio.sleep(0.1)
    assert d.app.ziele.offen is None


# --- Ohne Überraschung (Ü-1): Stillsein -> Ziel-Phase -> Warten -> Start mit Ton ``holen`` (CUJ mit der echten ``ZielVermittlung``) -----------------------------


UID_NEU1 = "04aa0001"


async def _zuordnung_auf_neu1(d):
    from tobibox import events as _ev

    r = a.parse_auswahl({"v": 1, "revision": 1030, "liste_id": LISTE, "auswahl_id": "i30", "gekuerzt": False,
                         "eintraege": [{"serie": "dddddddddddd", "ordner": "neu1", "grund": "tobie", "bytes": 0}]})
    d.app.auswahl.annehmen(r.auswahl)
    k = d.app.kern.session.konfig
    z = {**k.zuordnungen, UID_NEU1: _ev.Zuordnung("serie", "dddddddddddd")}
    await d.sende(ev.KonfigGeladen(_ev.Konfig(k.revision + 1, k.liste_id, z, k.leise_zeiten, k.gute_nacht, k.lesezeichen_tage)))


async def test_stillsein_ziel_phase_warten_ton_holen_beim_beginn_start_ohne_zweiten(d):
    await _zuordnung_auf_neu1(d)
    await d.sim(befehl="netz", klasse="home")
    d.fs.starts.clear()
    d.fs.ende()
    d.uhr.vor(60.0)  # nach dem Start-Fenster: kein Neustart-Schutz (OÜ-P10), der Tobie wird von selbst behandelt
    await d.auflegen(UID_NEU1)
    ziel = d.fs.starts[-1][1]  # die Sitzung wartet still und fragt mit Ziel (A8)
    assert d.fs.starts[-1][0] == "ziel_fehlt" and ziel.ordner == "neu1"
    assert d.app.kern.session.medien_ziel is not None and d.app.kern.session.still_grund is None
    # der Lauf scheitert (nicht erreichbar): Ansage ``fehlt`` und Stillsein, es spielt nichts
    toene_vor = len(d.toene)
    await d.app.ziele.bei_ziel_ende(ziel, "offline")
    await d.ruhe()
    assert d.app.kern.session.still_grund == "fehlt" and d.abgespielt() == []
    assert d.toene[toene_vor:] == ["fehlt"]
    # ein neuer Lauf (HA, Takt) holt das Ziel: die Ziel-Phase beginnt, die Sitzung wartet aus dem Stillsein, mit Ton ``holen`` (Ü3-B10)
    d.fs.ende()
    d.app.ziele.offen = ziel
    await d.app._sync_starten(ev.SyncStarten("ha"))
    ziel2 = d.fs.starts[-1][1]
    assert ziel2 == ziel
    d.app.ziele.bei_phase("ziel", ziel2)
    await d.ruhe()
    assert d.app.kern.session.still_grund is None and not d.app.kern.session.aus_still and d.toene[toene_vor:] == ["fehlt", "holen"]
    # die erste Datei ist da: Start ohne zweiten Ton (Ü3-B10; der Ton kam beim Beginn des Holens)
    neue_serie(d)
    d.app._datei_da(ziel2, ("neu1/01.wav",))
    await d.app.ziele.bei_ziel_ende(ziel2, None)
    await d.ruhe()
    assert d.abgespielt() == ["dddddddddddd"]
    assert d.toene[toene_vor:] == ["fehlt", "holen"]  # genau ein ``holen``
    assert d.app.kern.session.modus == "spielt" and d.app.kern.session.still_grund is None


# --- Ziel noch nicht in der Auswahl: auf eine neuere Auswahl warten (Befund Abnahme 07.12.) -----------------------------------------------------------------------


async def test_ziel_nicht_in_auswahl_wartet_und_neue_auswahl_mit_ziel_startet_die_ziel_phase(d, monkeypatch):
    monkeypatch.setattr(zv, "ZIEL_AUSWAHL_WARTEN_S", 5.0)
    await d.app._sync_starten(anfrage(Z("neu")))
    assert d.zh == [("s-neu", "vorgemerkt", None)] and d.fs.starts == []  # kein ``ende``, noch kein Lauf
    d.app.auswahl.annehmen(auswahl_fuer(["x", "y", "z", "neu"], revision=1001))
    d.app.ziele.auswahl_neu()
    await d.ruhe()
    assert d.fs.starts == [("ziel_fehlt", Z("neu"))] and d.fs.starts[0][1].ordner == "neu"  # Ziel-Phase zuerst
    assert d.app.ziele.wartend is None and d.app.ziele.offen is not None
    d.app.ziele.bei_phase("ziel", d.fs.starts[0][1])
    assert d.zh == [("s-neu", "vorgemerkt", None), ("s-neu", "laeuft", None)]
    assert not any(z[1] == "ende" for z in d.zh)


async def test_keine_neue_auswahl_nach_der_frist_gibt_ende_nicht_in_auswahl(d, monkeypatch):
    monkeypatch.setattr(zv, "ZIEL_AUSWAHL_WARTEN_S", 0.1)
    await d.app._sync_starten(anfrage(Z("neu")))
    assert d.zh == [("s-neu", "vorgemerkt", None)]
    await asyncio.sleep(0.3)
    assert d.zh == [("s-neu", "vorgemerkt", None), ("s-neu", "ende", "nicht_in_auswahl")]
    assert d.fs.starts == [] and d.app.ziele.wartend is None


async def test_neue_auswahl_ohne_das_ziel_gibt_sofort_ende(d, monkeypatch):
    monkeypatch.setattr(zv, "ZIEL_AUSWAHL_WARTEN_S", 5.0)
    await d.app._sync_starten(anfrage(Z("neu")))
    d.app.auswahl.annehmen(auswahl_fuer(["x", "y"], revision=1001))
    d.app.ziele.auswahl_neu()
    assert d.zh == [("s-neu", "vorgemerkt", None), ("s-neu", "ende", "nicht_in_auswahl")]
    assert d.fs.starts == [] and d.app.ziele.wartend is None
    await asyncio.sleep(0.05)
    assert len(d.zh) == 2  # die Frist feuert nicht noch einmal


async def test_dieselbe_auswahl_noch_einmal_beendet_das_warten_nicht(d, monkeypatch):
    monkeypatch.setattr(zv, "ZIEL_AUSWAHL_WARTEN_S", 5.0)
    await d.app._sync_starten(anfrage(Z("neu")))
    d.app.ziele.auswahl_neu()  # ``AuswahlNeu`` für die Auswahl, in der das Ziel schon fehlte
    assert d.zh == [("s-neu", "vorgemerkt", None)] and d.app.ziele.wartend == Z("neu")


async def test_abheben_waehrend_des_wartens_gibt_genau_ein_ende(d, monkeypatch):
    monkeypatch.setattr(zv, "ZIEL_AUSWAHL_WARTEN_S", 0.2)
    await d.app._sync_starten(anfrage(Z("neu")))
    await d.sende(ev.Abgehoben("v9", 1))
    await d.ruhe()
    assert [z for z in d.zh if z[1] == "ende"] == [("s-neu", "ende", "abgehoben")]
    await asyncio.sleep(0.4)  # die Frist läuft nicht mehr
    d.app.auswahl.annehmen(auswahl_fuer(["x", "neu"], revision=1002))
    d.app.ziele.auswahl_neu()
    assert [z for z in d.zh if z[1] == "ende"] == [("s-neu", "ende", "abgehoben")] and d.fs.starts == []


async def test_anderes_ziel_waehrend_des_wartens_gibt_dem_alten_ersetzt(d, monkeypatch):
    monkeypatch.setattr(zv, "ZIEL_AUSWAHL_WARTEN_S", 5.0)
    await d.app._sync_starten(anfrage(Z("neu")))
    await d.app._sync_starten(anfrage(Z("x")))
    assert ("s-neu", "ende", "ersetzt") in d.zh and [z for z in d.zh if z[0] == "s-neu" and z[1] == "ende"] == [("s-neu", "ende", "ersetzt")]
    assert d.app.ziele.wartend is None and d.fs.starts == [("ziel_fehlt", Z("x"))]


async def test_dasselbe_ziel_noch_einmal_waehrend_des_wartens_gibt_kein_ende(d, monkeypatch):
    monkeypatch.setattr(zv, "ZIEL_AUSWAHL_WARTEN_S", 5.0)
    await d.app._sync_starten(anfrage(Z("neu")))
    await d.app._sync_starten(anfrage(Z("neu")))
    assert d.zh == [("s-neu", "vorgemerkt", None)] * 2 and d.app.ziele.wartend == Z("neu")


async def test_neue_auswahl_waehrend_laufendem_hauptteil_bricht_ab_nach_w1_regel(d, monkeypatch):
    monkeypatch.setattr(zv, "ZIEL_AUSWAHL_WARTEN_S", 5.0)
    d.fs.laeuft, d.fs.phase, d.fs.ziel = True, "haupt", None
    await d.app._sync_starten(anfrage(Z("neu")))
    d.app.auswahl.annehmen(auswahl_fuer(["x", "neu"], revision=1003))
    d.app.ziele.auswahl_neu()
    await d.ruhe()
    assert d.fs.abbrueche == 1 and d.zh[-1] == ("s-neu", "vorgemerkt", None)


async def test_konfig_dann_auswahl_im_stillsein_ziel_phase_ohne_ansage_fehlt(d, monkeypatch):
    """Der Ablauf der Abnahme: Tobie liegt (Stillsein ``ohne_zuordnung``), HA schickt Konfiguration, 250 ms später die Auswahl mit der Serie."""
    monkeypatch.setattr(zv, "ZIEL_AUSWAHL_WARTEN_S", 5.0)
    k = d.app.kern.session.konfig
    await d.sim(befehl="netz", klasse="home")
    d.fs.starts.clear()
    d.uhr.vor(60.0)
    await d.auflegen(UID_NEU1)
    assert d.app.kern.session.still_grund == "ohne_zuordnung"
    toene_vor = len(d.toene)
    await d.sende(ev.KonfigGeladen(ev.Konfig(k.revision + 1, k.liste_id, {**k.zuordnungen, UID_NEU1: ev.Zuordnung("serie", "dddddddddddd")},
                                               k.leise_zeiten, k.gute_nacht, k.lesezeichen_tage)))
    await d.ruhe()
    s = d.app.kern.session
    assert s.medien_ziel is not None and s.still_grund is None  # wartet still auf Daten, kein ``fehlt``
    await asyncio.sleep(0.25)
    r = a.parse_auswahl({"v": 1, "revision": 1040, "liste_id": LISTE, "auswahl_id": "i40", "gekuerzt": False,
                         "eintraege": [{"serie": "dddddddddddd", "ordner": "neu1", "grund": "tobie", "bytes": 0}]})
    d.app.auswahl.annehmen(r.auswahl)
    await d.sende(ev.AuswahlNeu(1040, LISTE, r.auswahl))
    await d.ruhe()
    ziel = d.fs.starts[-1][1]
    assert d.fs.starts[-1][0] == "ziel_fehlt" and ziel.serie_id == "dddddddddddd" and ziel.ordner == "neu1"
    d.app.ziele.bei_phase("ziel", ziel)
    await d.ruhe()
    s = d.app.kern.session
    assert s.still_grund is None and "fehlt" not in d.toene[toene_vor:]


async def test_konfig_ohne_auswahl_nach_der_frist_stillsein_fehlt(d, monkeypatch):
    monkeypatch.setattr(zv, "ZIEL_AUSWAHL_WARTEN_S", 0.3)
    k = d.app.kern.session.konfig
    await d.sim(befehl="netz", klasse="home")
    d.fs.starts.clear()
    d.uhr.vor(60.0)
    await d.auflegen(UID_NEU1)
    toene_vor = len(d.toene)
    await d.sende(ev.KonfigGeladen(ev.Konfig(k.revision + 1, k.liste_id, {**k.zuordnungen, UID_NEU1: ev.Zuordnung("serie", "dddddddddddd")},
                                               k.leise_zeiten, k.gute_nacht, k.lesezeichen_tage)))
    await d.ruhe()
    assert d.app.kern.session.still_grund is None and d.toene[toene_vor:] == []
    await asyncio.sleep(0.5)
    await d.ruhe()
    await asyncio.sleep(0.3)
    # die Ansage ``unbekannt`` kam schon beim Auflegen (``still_angesagt``): keine zweite, aber das Stillsein ``fehlt`` gilt
    assert d.app.kern.session.still_grund == "fehlt" and d.abgespielt() == []


# --- Befund Abnahme 07.12. (Ü3-B9): ``idle`` lehnt die Ziel-Anfrage ab, das Ziel bleibt trotzdem offen (W1 6.3) ----------------------------------------------


async def _liegt_still_fehlt(d, klasse):
    """Netz ``klasse``, Tobie mit fehlendem Ziel wird aufgelegt: ``idle`` lehnt ab, die Sitzung ist im Stillsein ``fehlt``."""
    await _zuordnung_auf_neu1(d)
    await d.sim(befehl="netz", klasse=klasse)
    d.fs.starts.clear()
    d.fs.ende()
    d.uhr.vor(60.0)
    await d.auflegen(UID_NEU1)
    await d.ruhe()
    s = d.app.kern.session
    assert s.still_grund == "fehlt" and d.abgespielt() == []
    return s.still_ziel


async def test_offline_abgelehnt_ziel_bleibt_offen_und_netz_zurueck_beginnt_mit_der_ziel_phase(d):
    ziel = await _liegt_still_fehlt(d, "offline")
    assert d.fs.starts == []  # ``idle`` hat selbst abgelehnt, ``app`` bekam keine Anfrage
    assert d.app.ziele.offen is not None and d.app.ziele.offen.serie_id == ziel.serie_id and d.app.ziele.offen.ordner == "neu1"
    assert d.app.ziele.ziel_fuer_lauf() is not None
    # genau ein ``ende`` für die Anfrage (von ``idle``), die Vermittlung sendet keines dazu
    assert d.zh == []
    # Netz zurück, Takt: der Lauf beginnt mit der Ziel-Phase für dieses Ziel
    await d.sim(befehl="netz", klasse="home")
    await d.ruhe()
    d.fs.takts.clear()
    await d.sende(ev.Takt())
    assert d.fs.takts and d.fs.takts[-1] is not None
    assert d.fs.takts[-1].serie_id == ziel.serie_id and d.fs.takts[-1].ordner == "neu1"


async def test_offline_abgelehnt_netz_zurueck_laeuft_die_ziel_phase_aus_dem_stillsein_mit_komet_und_ton(d):
    ziel = await _liegt_still_fehlt(d, "offline")
    toene = len(d.toene)
    await d.sim(befehl="netz", klasse="home")
    await d.app._sync_starten(ev.SyncStarten("ha"))  # irgendein Lauf: bekommt das offene Ziel mit
    assert d.fs.starts[-1][1].serie_id == ziel.serie_id
    d.app.ziele.bei_phase("ziel", d.fs.starts[-1][1])
    await d.ruhe()
    s = d.app.kern.session
    assert s.still_grund is None and not s.aus_still and d.toene[toene:] == ["holen"]  # Komet und Ton (Zeile W1, Ü3-B10)


async def test_offline_abgelehnt_abheben_dazwischen_kein_ziel_mehr(d):
    await _liegt_still_fehlt(d, "offline")
    assert d.app.ziele.offen is not None
    await d.abheben()
    await d.ruhe()
    assert d.app.ziele.offen is None and d.app.ziele.ziel_fuer_lauf() is None
    await d.sim(befehl="netz", klasse="home")
    d.fs.takts.clear()
    await d.sende(ev.Takt())
    assert all(t is None for t in d.fs.takts)  # ein Takt-Lauf ohne Ziel-Phase


async def test_offline_abgelehnt_anderer_tobie_ersetzt_das_ziel(d):
    await _liegt_still_fehlt(d, "offline")
    await d.abheben()
    await d.auflegen("04aa0002", vorgang="v2")  # kein bekannter Tobie: kein Ziel
    await d.ruhe()
    assert d.app.ziele.offen is None


async def test_wiedermeldung_derselben_kennung_behaelt_das_ziel(d):
    await _liegt_still_fehlt(d, "offline")
    await d.auflegen(UID_NEU1, vorgang="v9")  # verlorenes REMOVED (OÜ-A1): Stillsein bleibt, Ziel bleibt
    await d.ruhe()
    assert d.app.kern.session.still_grund == "fehlt" and d.app.ziele.offen is not None


async def test_zu_frueh_abgelehnt_ziel_bleibt_offen(d):
    ziel = await _liegt_still_fehlt(d, "offline")
    await d.abheben()
    await d.sim(befehl="netz", klasse="home")
    # innerhalb der 60-s-Sperre je Ziel (kein ``uhr.vor``): ``idle`` lehnt mit ``zu_frueh`` ab
    await d.auflegen(UID_NEU1, vorgang="v3")
    await d.ruhe()
    s = d.app.kern.session
    assert s.still_grund == "fehlt" and d.fs.starts == []
    assert d.app.ziele.offen is not None and d.app.ziele.offen.serie_id == ziel.serie_id


async def test_regel_abgelehnt_hotspot_ohne_akku_ziel_bleibt_offen(d):
    await _zuordnung_auf_neu1(d)
    await d.sim(befehl="netz", klasse="hotspot")
    await d.sende(ev.AkkuStand(5))
    d.fs.starts.clear()
    d.uhr.vor(60.0)
    await d.auflegen(UID_NEU1)
    await d.ruhe()
    assert d.app.kern.session.still_grund == "fehlt" and d.fs.starts == []
    assert d.app.ziele.offen is not None and d.app.ziele.offen.ordner == "neu1"


async def test_nicht_in_der_auswahl_wird_nicht_vorgemerkt(d):
    d.app.ziele.merke(Z("gibtsnicht"), "offline")
    assert d.app.ziele.offen is None


# --- Lücke ohne Netz 5 (CB-7) -------------------------------------------------------------------------------------------------


def im_stillen_warten(d, still=True):
    """Setzt ``luecke_still`` im Zustand des Kerns (der Kern selbst ist in ``test_session_luecke.py`` geprüft)."""
    k = d.app.kern
    sz = dataclasses.replace(k.session, luecke_still=still)
    d.app.kern = dataclasses.replace(k, teil={**k.teil, "session": sz})


async def test_luecke_im_stillen_warten_versucht_der_takt_es_alle_5_minuten_mit_offenem_ziel(d):
    await d.app._sync_starten(anfrage(Z("x")))
    await d.app.ziele.bei_ziel_ende(Z("x"), "netz_weg")  # bleibt offen
    await lauf_ende(d, ev.SyncAbgebrochen("netz_weg"))
    d.fs.takt_intervalle.clear()
    await d.sende(ev.Takt())
    assert d.fs.takt_intervalle and d.fs.takt_intervalle[-1] is None  # ohne stilles Warten: das übliche Intervall ``[sync] intervall_s``
    im_stillen_warten(d)
    d.fs.takt_intervalle.clear()
    await d.sende(ev.Takt())
    assert d.fs.takt_intervalle[-1] == app_modul.LUECKE_WIEDERHOLUNG_S == 300.0
    assert d.fs.takts[-1] == Z("x")  # mit dem offenen Ziel (die Netz-Prüfung macht ``Sync.takt``)


async def test_luecke_ohne_offenes_ziel_bleibt_der_takt_beim_ueblichen_intervall(d):
    im_stillen_warten(d)
    d.fs.takt_intervalle.clear()
    await d.sende(ev.Takt())
    assert d.fs.takt_intervalle and d.fs.takt_intervalle[-1] is None


async def test_luecke_verworfener_start_beim_herunterfahren_merkt_das_ziel_als_offen(d, monkeypatch):
    monkeypatch.setattr(d.app, "_herunterfahren_laeuft", lambda: True)
    await d.app._sync_starten(anfrage(Z("x")))
    assert d.app.ziele.offen == Z("x")  # Lücke ohne Netz 5: bleibt offen, damit die Wiederholung greift


# --- P4-B5c: stilles Warten mit laufendem Hauptteil liest die Zielserie von selbst neu --------------------------------------------------------------------------


async def _still_an_der_luecke(d, monkeypatch, abstand=0.3):
    """Folge ``f1`` (drei Tracks, nur Track 1 da) der Serie ``neu1`` ist aufgelegt und zu Ende gespielt; die Box wartet still an der Lücke, ein Hauptteil läuft."""
    import json

    from fixtures.audio import erzeuge_folge_ordner, schreibe_serie_json

    monkeypatch.setattr(app_modul, "LUECKE_NACHLESEN_S", abstand)
    await _zuordnung_auf_neu1(d)
    ordner = d.medien / "neu1"
    ordner.mkdir(parents=True, exist_ok=True)
    schreibe_serie_json(ordner, "dddddddddddd", "neu1", ["f1"])
    erzeuge_folge_ordner(ordner, "f1", ["01.wav"], dauer_s=1.0)
    (d.zustand / "teilfolgen.json").write_text(json.dumps({"schema_version": 1, "folgen": {"neu1/f1": ["01.wav", "02.wav", "03.wav"]}}), encoding="utf-8")
    await d.app._lade_voll()
    await d.sende(ev.BibliothekGeladen(d.app.bibliothek.serien))
    d.fs.ende()
    d.uhr.vor(60.0)
    await d.auflegen(UID_NEU1)
    assert d.abgespielt() == ["dddddddddddd"]
    await d.sende(ev.FolgeZuEnde("dddddddddddd", "f1", teil=True))
    sz = d.app.kern.session
    assert sz.modus == "beendet" and sz.medien_ziel is not None
    sz = dataclasses.replace(sz, luecke_still=True, leise_luecke=False, stille_bis=None)  # wie nach ``ZielHolen(ende, zu_frueh)``: stilles Warten
    d.app.kern = dataclasses.replace(d.app.kern, teil={**d.app.kern.teil, "session": sz})
    d.fs.laeuft, d.fs.phase = True, "haupt"  # die Ziel-Phase ist vorbei, der Hauptteil holt
    return ordner


def _zaehle_lade_teil(monkeypatch):
    zeiten = []
    echt = library.lade_teil

    def lade(*a, **k):
        zeiten.append(time.monotonic())
        return echt(*a, **k)

    monkeypatch.setattr(library, "lade_teil", lade)
    return zeiten


async def test_luecke_still_mit_laufendem_hauptteil_liest_die_zielserie_und_spielt_von_selbst_weiter(d, monkeypatch):
    """P4-B5c: Der Hauptteil meldet keine Dateien; die Box merkt trotzdem, dass das Stück da ist, und spielt ohne Knopf weiter (Tobias 10.12., CR-3: erst mit Polster)."""
    from fixtures.audio import schreibe_wav

    zeiten = _zaehle_lade_teil(monkeypatch)
    ordner = await _still_an_der_luecke(d, monkeypatch)
    n = len(d.abgespielt())
    await asyncio.sleep(1.0)  # Stück fehlt noch: gelesen wird, gespielt nichts
    assert len(d.abgespielt()) == n and d.app.kern.session.luecke_still
    schreibe_wav(ordner / "f1" / "02.wav", 1.0, 560.0)  # der Hauptteil legt Stück 2 hin, ohne ``bei_datei_da``: 1 s Polster von 45 s, Stück 3 fehlt
    await asyncio.sleep(1.0)
    assert len(d.abgespielt()) == n and d.app.kern.session.luecke_still  # wartet auf das Polster
    schreibe_wav(ordner / "f1" / "03.wav", 1.0, 660.0)  # die Folge ist vollständig: der (kurze) Rest zählt
    await d.warte(lambda: len(d.abgespielt()) > n, 20.0, "Wiedergabe startet von selbst")
    s = d.app.kern.session
    assert s.modus == "spielt" and s.track == 1 and not s.luecke_still
    zahl = len(zeiten)
    await asyncio.sleep(1.0)
    assert len(zeiten) == zahl  # das Warten ist vorbei: kein Lesen mehr


async def test_luecke_still_nachlesen_hoechstens_im_abstand_und_nie_doppelt(d, monkeypatch):
    zeiten = _zaehle_lade_teil(monkeypatch)
    await _still_an_der_luecke(d, monkeypatch, abstand=0.5)
    await asyncio.sleep(2.2)
    assert 2 <= len(zeiten) <= 5 and all(b - a >= 0.45 for a, b in zip(zeiten, zeiten[1:]))


async def test_luecke_still_ohne_laufenden_sync_liest_nichts(d, monkeypatch):
    zeiten = _zaehle_lade_teil(monkeypatch)
    await _still_an_der_luecke(d, monkeypatch)
    d.fs.ende()
    await asyncio.sleep(1.0)
    assert zeiten == []


async def test_luecke_still_nicht_im_stillen_warten_liest_nichts(d, monkeypatch):
    zeiten = _zaehle_lade_teil(monkeypatch)
    await _still_an_der_luecke(d, monkeypatch)
    sz = dataclasses.replace(d.app.kern.session, luecke_still=False, leise_luecke=True)  # nur die stille Frist: dort lädt das Teilladen der Ziel-Phase
    d.app.kern = dataclasses.replace(d.app.kern, teil={**d.app.kern.teil, "session": sz})
    await asyncio.sleep(1.0)
    assert zeiten == []


async def test_luecke_still_gestummt_oder_im_lernmodus_liest_nichts(d, monkeypatch):
    zeiten = _zaehle_lade_teil(monkeypatch)
    await _still_an_der_luecke(d, monkeypatch)
    for kw in ({"stumm": True}, {"lernt": True}):
        sz = dataclasses.replace(d.app.kern.session, **kw)
        d.app.kern = dataclasses.replace(d.app.kern, teil={**d.app.kern.teil, "session": sz})
        await asyncio.sleep(0.8)
        assert zeiten == [], kw


async def test_luecke_still_abheben_beendet_das_nachlesen(d, monkeypatch):
    zeiten = _zaehle_lade_teil(monkeypatch)
    await _still_an_der_luecke(d, monkeypatch)
    await d.abheben()
    zahl = len(zeiten)
    await asyncio.sleep(1.0)
    assert len(zeiten) == zahl and d.app.kern.session.figur is None


async def test_teil_geladen_traegt_den_stueck_stand_der_zielfolge(d, monkeypatch):
    """P4-B5a/b: Journal-Zeile ``bibliothek teil_geladen`` nennt gültige und fehlende Stücke der Zielfolge (nur Protokoll)."""
    zeilen = []
    echt = app_modul.eventlog.logge

    def logge(baustein, ebene, ereignis, ergebnis, *a, **k):
        zeilen.append((ereignis, ergebnis, k.get("daten") or {}))
        return echt(baustein, ebene, ereignis, ergebnis, *a, **k)

    monkeypatch.setattr(app_modul.App, "_luecke_nachlesen", lambda self: None)  # kein Nachlesen von selbst
    await _still_an_der_luecke(d, monkeypatch, abstand=1000.0)  # das Nachlesen soll hier nicht stören
    monkeypatch.setattr(app_modul.eventlog, "logge", logge)
    await d.app._teil_laden("neu1")
    (daten,) = [z[2] for z in zeilen if z[:2] == ("bibliothek", "teil_geladen")]
    assert (daten["ziel_serie"], daten["ziel_folge"], daten["fassung"]) == ("dddddddddddd", "f1", "original")
    assert (daten["stuecke_gueltig"], daten["stuecke_fehlend"], daten["erstes_fehlend"], daten["original_lokal"], daten["kopie_da"]) == (1, 2, "02.wav", True, False)
    zeilen.clear()
    await d.app._teil_laden("x")  # nicht der Ordner des liegenden Tobies: nur die bisherigen Felder
    (daten,) = [z[2] for z in zeilen if z[:2] == ("bibliothek", "teil_geladen") and z[2].get("ordner") == "'x'"]
    assert set(daten) == {"ordner", "serien", "dauer_ms"}


# --- Code-Review P4-B5c (CR-1 bis CR-8) ---------------------------------------------------------------------------------------------------------------------


async def test_nachlesen_abstand_zaehlt_ab_dem_ende_des_durchgangs(d, monkeypatch):
    """CR-1: Ein langer Durchgang (hier 0,8 s) darf nicht ohne Pause vom nächsten gefolgt werden: der Abstand rechnet ab dem Ende."""
    spans = []
    echt = library.lade_teil

    def lade(*a, **k):
        t0 = time.monotonic()
        time.sleep(0.8)
        r = echt(*a, **k)
        spans.append((t0, time.monotonic()))
        return r

    monkeypatch.setattr(library, "lade_teil", lade)
    await _still_an_der_luecke(d, monkeypatch, abstand=1.2)
    await asyncio.sleep(5.0)
    assert len(spans) >= 2
    assert all(b0 - a1 >= 1.15 for (_, a1), (b0, _) in zip(spans, spans[1:])), spans


async def test_nachlesen_nicht_beim_herunterfahren(d, monkeypatch):
    """CR-2: Nach dem Entschluss zum Herunterfahren liest und startet nichts mehr."""
    zeiten = _zaehle_lade_teil(monkeypatch)
    await _still_an_der_luecke(d, monkeypatch)
    monkeypatch.setattr(d.app, "_herunterfahren_laeuft", lambda: True)
    await asyncio.sleep(1.0)
    assert zeiten == []


async def test_nachlesen_nicht_bei_kein_selbststart(d, monkeypatch):
    """CR-9: auch ``kein_selbststart`` sperrt das Lesen."""
    zeiten = _zaehle_lade_teil(monkeypatch)
    await _still_an_der_luecke(d, monkeypatch)
    sz = dataclasses.replace(d.app.kern.session, kein_selbststart=True)
    d.app.kern = dataclasses.replace(d.app.kern, teil={**d.app.kern.teil, "session": sz})
    await asyncio.sleep(0.8)
    assert zeiten == []


def _fange_journal(monkeypatch):
    zeilen = []
    echt = app_modul.eventlog.logge

    def logge(baustein, ebene, ereignis, ergebnis="ok", *a, **k):
        zeilen.append((ebene, ereignis, ergebnis, k.get("daten") or {}))
        return echt(baustein, ebene, ereignis, ergebnis, *a, **k)

    monkeypatch.setattr(app_modul.eventlog, "logge", logge)
    return zeilen


async def test_teil_geladen_ohne_aenderung_nur_debug_und_der_naechste_info_traegt_die_zaehlung(d, monkeypatch):
    """CR-5 und CR-1: Eine unveränderte Nachlese-Runde ist DEBUG; die nächste INFO-Zeile nennt Zahl und längste Dauer der übersprungenen Runden."""
    from fixtures.audio import schreibe_wav

    monkeypatch.setattr(app_modul.App, "_luecke_nachlesen", lambda self: None)  # kein Nachlesen von selbst
    ordner = await _still_an_der_luecke(d, monkeypatch, abstand=1000.0)  # das Nachlesen soll hier nicht stören
    zeilen = _fange_journal(monkeypatch)
    for _ in range(3):
        await d.app._teil_laden("neu1")
    tg = [z for z in zeilen if z[2] == "teil_geladen" and z[3].get("ordner") == "'neu1'"]  # das Journal ist global: nur dieser Ordner
    assert [z[0] for z in tg] == ["INFO", "DEBUG", "DEBUG"]
    assert all("dauer_ms" in z[3] for z in tg)
    schreibe_wav(ordner / "f1" / "02.wav", 1.0, 560.0)
    await d.app._teil_laden("neu1")
    letzte = [z for z in zeilen if z[2] == "teil_geladen" and z[3].get("ordner") == "'neu1'"][-1]
    assert letzte[0] == "INFO" and letzte[3]["stuecke_gueltig"] == 2
    assert letzte[3]["ohne_aenderung"] == 2 and letzte[3]["dauer_ms_max"] >= 0


async def test_teil_geladen_ohne_folge_im_stand_schreibt_die_folge_ausdruecklich_null(d, monkeypatch):
    """CR-7: Ein Serien-Tobie, dessen Folge noch nicht bekannt ist (keine ``datei``, kein gespeicherter Zeiger): ``ziel_folge`` steht als ``None`` im Journal."""
    monkeypatch.setattr(app_modul.App, "_luecke_nachlesen", lambda self: None)  # kein Nachlesen von selbst
    await _still_an_der_luecke(d, monkeypatch, abstand=1000.0)
    sz = dataclasses.replace(d.app.kern.session, datei=None, zeiger={})
    d.app.kern = dataclasses.replace(d.app.kern, teil={**d.app.kern.teil, "session": sz})
    zeilen = _fange_journal(monkeypatch)
    await d.app._teil_laden("neu1")
    (daten,) = [z[3] for z in zeilen if z[2] == "teil_geladen"]
    assert daten["ziel_serie"] == "dddddddddddd" and "ziel_folge" in daten and daten["ziel_folge"] is None


async def test_teil_geladen_nimmt_die_folge_aus_dem_gespeicherten_zeiger(d, monkeypatch):
    """CR-7: Ist ``datei`` leer, aber ein Serien-Zeiger gespeichert, kommt der Stand dieser Folge."""
    from tobibox import pointer

    monkeypatch.setattr(app_modul.App, "_luecke_nachlesen", lambda self: None)  # kein Nachlesen von selbst
    await _still_an_der_luecke(d, monkeypatch, abstand=1000.0)
    k = d.app.kern.session
    zg = ev.Zeiger("serie", "dddddddddddd", "f1", 0, 0, 0.0, 1)
    sz = dataclasses.replace(k, datei=None, zeiger={pointer.schluessel_von(zg): zg})
    d.app.kern = dataclasses.replace(d.app.kern, teil={**d.app.kern.teil, "session": sz})
    zeilen = _fange_journal(monkeypatch)
    await d.app._teil_laden("neu1")
    (daten,) = [z[3] for z in zeilen if z[2] == "teil_geladen"]
    assert daten["ziel_folge"] == "f1" and daten["stuecke_gueltig"] == 1 and daten["original_lokal"] is True


async def test_teil_geladen_nennt_die_kopie_auch_wenn_das_original_gilt(d, monkeypatch):
    """CR-6: ``original_lokal`` kommt von der Platte; die Stück-Zahl der Kopie steht im Journal, auch wenn das Original gewinnt."""
    import json

    monkeypatch.setattr(app_modul.App, "_luecke_nachlesen", lambda self: None)  # kein Nachlesen von selbst
    await _still_an_der_luecke(d, monkeypatch, abstand=1000.0)
    k = d.medien / "neu1" / ".box" / "f1"
    k.mkdir(parents=True)
    stuecke = [{"datei": f"{i:03d}.mp3", "start_s": float(i), "dauer_s": 1.0, "bytes": 10, "titel": None} for i in range(3)]
    (k / "stuecke.json").write_text(json.dumps({
        "schema_version": 1, "kopie_art": "tracks", "folge": "f1", "quell_dauer_s": 3.0, "stuecke": stuecke,
        "quell_tracks": ["01.wav", "02.wav", "03.wav"], "quell_dauern_s": [1.0, 1.0, 1.0],
    }))
    (k / "000.mp3").write_bytes(b"x" * 10)
    zeilen = _fange_journal(monkeypatch)
    await d.app._teil_laden("neu1")
    (daten,) = [z[3] for z in zeilen if z[2] == "teil_geladen"]
    assert daten["original_lokal"] is True and daten["fassung"] == "original"
    assert "kopie_stuecke_gueltig" in daten and "kopie_stuecke_fehlend" in daten


async def test_doppelte_serien_id_laedt_nicht_alle_10_s_die_ganze_bibliothek(d, monkeypatch):
    """CR-4: ``lade_teil`` gibt ``None`` zurück (doppelte Serien-ID): das volle Laden gilt einmal; das Nachlesen dieser Lücke hört auf."""
    voll = []
    echt_voll = d.app._lade_voll

    async def lade_voll():
        voll.append(time.monotonic())
        await echt_voll()

    await _still_an_der_luecke(d, monkeypatch, abstand=0.2)
    monkeypatch.setattr(library, "lade_teil", lambda *a, **k: None)
    monkeypatch.setattr(d.app, "_lade_voll", lade_voll)
    await asyncio.sleep(1.5)
    assert len(voll) == 1


async def test_echter_weg_in_die_stille_luecke_und_ohne_knopf_weiter_mit_polster(d, monkeypatch):
    """CR-8 (mit CR-3): Der Weg dorthin ist der echte: Auflegen, Ziel-Phase bringt Stück 1 und endet (``ZielHolen(ende)``), der Hauptteil läuft, Stück 1 ist zu Ende, ``idle`` lehnt die
    neue Anfrage mit ``zu_frueh`` ab, ``luecke_still`` entsteht von selbst. Der Hauptteil legt die Stücke ohne Meldung hin; die Box spielt ohne Knopf weiter, aber erst mit Polster."""
    import json

    from fixtures.audio import erzeuge_folge_ordner, schreibe_serie_json, schreibe_wav

    from tobibox import session as session_modul

    monkeypatch.setattr(app_modul, "LUECKE_NACHLESEN_S", 0.3)
    monkeypatch.setattr(session_modul, "POLSTER_S", 1.5)
    await _zuordnung_auf_neu1(d)
    await d.sim(befehl="netz", klasse="home")
    d.fs.ende()
    d.fs.starts.clear()
    d.uhr.vor(60.0)
    await d.auflegen(UID_NEU1)
    ziel = d.fs.starts[-1][1]  # die Sitzung wartet und fragt mit Ziel
    d.app.ziele.bei_phase("ziel", ziel)
    await d.ruhe()
    ordner = d.medien / "neu1"
    ordner.mkdir(parents=True, exist_ok=True)
    schreibe_serie_json(ordner, "dddddddddddd", "neu1", ["f1"])
    erzeuge_folge_ordner(ordner, "f1", ["01.wav"], dauer_s=2.0)
    (d.zustand / "teilfolgen.json").write_text(json.dumps({"schema_version": 1, "folgen": {"neu1/f1": ["01.wav", "02.wav", "03.wav", "04.wav"]}}), encoding="utf-8")
    d.app._datei_da(ziel, ("neu1/f1/01.wav",))  # die Ziel-Phase meldet Stück 1: Teilladen, Start mit Polster
    await d.warte(lambda: d.abgespielt() == ["dddddddddddd"], 10.0, "Start nach Stück 1")
    await d.app.ziele.bei_ziel_ende(ziel, None)  # Ende der Ziel-Phase
    d.app.ziele.bei_phase("haupt", None)
    d.fs.phase = "haupt"
    await d.ruhe()
    await d.sende(ev.FolgeZuEnde("dddddddddddd", "f1", teil=True))  # Stück 1 ist zu Ende, Stück 2 fehlt
    await d.warte(lambda: d.app.kern.session.luecke_still, 5.0, "stilles Warten von selbst")
    n = len(d.abgespielt())
    schreibe_wav(ordner / "f1" / "02.wav", 1.0, 560.0)  # der Hauptteil legt Stück 2 hin, ohne Meldung: 1 s von 1,5 s Polster
    await asyncio.sleep(1.2)
    assert len(d.abgespielt()) == n and d.app.kern.session.luecke_still
    schreibe_wav(ordner / "f1" / "03.wav", 1.0, 660.0)  # 2 s ab der Lücke: Polster erfüllt
    await d.warte(lambda: len(d.abgespielt()) > n, 20.0, "Wiedergabe startet ohne Knopf")
    s = d.app.kern.session
    assert s.modus == "spielt" and s.track == 1 and not s.luecke_still


@pytest.mark.parametrize("ende", [ev.SyncFertig(0, 0), ev.SyncAbgebrochen("netz_weg")])
async def test_luecke_still_nach_dem_ende_des_syncs_spielt_die_box_was_da_ist(d, monkeypatch, ende):
    """CR-3, kein Weg ins ewige Schweigen: Der Rest unter dem Polster, dahinter fehlt weiter etwas, und es kommt nichts mehr: mit dem Ende des Syncs liest die Box neu und spielt."""
    from fixtures.audio import schreibe_wav

    ordner = await _still_an_der_luecke(d, monkeypatch)
    n = len(d.abgespielt())
    schreibe_wav(ordner / "f1" / "02.wav", 1.0, 560.0)  # 1 s von 45 s Polster, Stück 3 fehlt
    await asyncio.sleep(1.0)
    assert len(d.abgespielt()) == n and d.app.kern.session.luecke_still  # solange der Sync läuft, wartet sie auf das Polster
    await lauf_ende(d, ende)  # ``SyncFertig(0, 0)``: nichts neu, trotzdem liest die Box im stillen Warten neu
    await d.warte(lambda: len(d.abgespielt()) > n, 10.0, "Start nach dem Ende des Syncs")
    assert d.app.kern.session.modus == "spielt" and not d.app.kern.session.luecke_still


async def test_luecke_still_ohne_offenes_ziel_versucht_der_takt_es_mit_dem_liegenden_ziel(d, monkeypatch):
    """„Nicht verfolgt“ aus dem Review: Ein Ablehnungsgrund ohne ``merke`` (zum Beispiel ``beschaeftigt`` von ``idle``) lässt kein offenes Ziel zurück; im stillen Warten fällt der Takt auf das liegende Ziel zurück."""
    monkeypatch.setattr(app_modul.App, "_luecke_nachlesen", lambda self: None)  # kein Nachlesen von selbst
    await _still_an_der_luecke(d, monkeypatch, abstand=1000.0)
    d.fs.ende()
    d.app.ziele.offen = None
    d.fs.takts.clear()
    d.fs.takt_intervalle.clear()
    await d.sende(ev.Takt())
    assert d.fs.takts and d.fs.takts[-1] is not None and d.fs.takts[-1].ordner == "neu1"
    assert d.fs.takt_intervalle[-1] == app_modul.LUECKE_WIEDERHOLUNG_S


# --- Befund S3-B9: Ziel-Anfrage vor der ersten Netz-Einstufung wird vorgemerkt, nicht verworfen --------------------------------------------------------------


async def _liegt_vor_der_einstufung(d):
    """Tobie mit fehlendem Ziel liegt, bevor ``NetzKlasse`` je ankam (``idle.klasse`` ist ``None``)."""
    from dataclasses import replace

    await _zuordnung_auf_neu1(d)
    k = d.app.kern
    d.app.kern = replace(k, teil={**k.teil, "idle": replace(k.teil["idle"], klasse=None)})  # wie nach dem Start: noch keine Einstufung
    d.fs.starts.clear()
    d.uhr.vor(60.0)
    await d.auflegen(UID_NEU1)
    await d.ruhe()
    return d.app.kern.session.still_ziel


async def test_anfrage_vor_der_einstufung_wird_vorgemerkt_dann_home_ziel_zuerst(d):
    ziel = await _liegt_vor_der_einstufung(d)
    assert d.fs.starts == []  # ``idle`` hat selbst abgelehnt
    assert d.app.ziele.offen is not None and d.app.ziele.offen.ordner == "neu1" and d.app.ziele.offen.serie_id == ziel.serie_id
    await d.sim(befehl="netz", klasse="home")
    await d.ruhe()
    await d.app._start_sync_nach_netz(ev.SyncStarten("start_lader"))  # der Start-Sync am Lader wartet auf die Einstufung
    assert d.fs.starts and d.fs.starts[-1][1] is not None
    assert d.fs.starts[-1][1].serie_id == ziel.serie_id and d.fs.starts[-1][1].ordner == "neu1"  # das Ziel kommt zuerst


async def test_anfrage_vor_der_einstufung_dann_offline_bleibt_vorgemerkt_ohne_lauf(d):
    ziel = await _liegt_vor_der_einstufung(d)
    await d.sim(befehl="netz", klasse="offline")
    await d.ruhe()
    assert d.fs.starts == []
    assert d.app.ziele.offen is not None and d.app.ziele.offen.serie_id == ziel.serie_id  # bleibt für den nächsten erlaubten Lauf
    assert d.app.kern.session.still_grund == "fehlt"
    await d.sim(befehl="netz", klasse="home")
    await d.ruhe()
    d.fs.takts.clear()
    await d.sende(ev.Takt())
    assert d.fs.takts and d.fs.takts[-1] is not None and d.fs.takts[-1].ordner == "neu1"


async def test_anfrage_vor_der_einstufung_ziel_noch_nicht_in_der_auswahl_gilt_mit_der_naechsten_auswahl(d):
    """Auswahl noch alt (Box war aus, als zugeordnet wurde): die von ``idle`` abgelehnte Anfrage geht nicht verloren, sondern gilt mit der Auswahl."""
    from dataclasses import replace

    from tobibox import events as _ev

    k = d.app.kern.session.konfig
    z = {**k.zuordnungen, UID_NEU1: _ev.Zuordnung("serie", "dddddddddddd")}
    await d.sende(ev.KonfigGeladen(_ev.Konfig(k.revision + 1, k.liste_id, z, k.leise_zeiten, k.gute_nacht, k.lesezeichen_tage)))
    k = d.app.kern
    d.app.kern = replace(k, teil={**k.teil, "idle": replace(k.teil["idle"], klasse=None)})
    d.fs.starts.clear()
    d.uhr.vor(60.0)
    await d.auflegen(UID_NEU1)
    await d.ruhe()
    assert d.fs.starts == [] and d.app.ziele.offen is None  # nicht in der Auswahl: noch nichts zu holen
    r = a.parse_auswahl({"v": 1, "revision": 1030, "liste_id": LISTE, "auswahl_id": "i30", "gekuerzt": False,
                         "eintraege": [{"serie": "dddddddddddd", "ordner": "neu1", "grund": "tobie", "bytes": 0}]})
    d.app.auswahl.annehmen(r.auswahl)
    await d.sim(befehl="netz", klasse="home")
    await d.sende(ev.AuswahlNeu(1030, LISTE, r.auswahl))
    await d.ruhe()
    assert d.app.ziele.offen is not None and d.app.ziele.offen.ordner == "neu1"
    await d.app._start_sync_nach_netz(ev.SyncStarten("start_lader"))
    assert d.fs.starts[-1][1] is not None and d.fs.starts[-1][1].ordner == "neu1"
    # Abheben löscht das Vorgemerkte
    await d.abheben()
    await d.ruhe()
    assert d.app.ziele.offen is None


async def test_wechsel_a_b_a_waehrend_des_abbruchs_startet_wieder_a(d):
    """B-083 (Rohliste W1): A läuft, B wird gewünscht und der Abbruch beginnt, dann kommt wieder A. Am Ende läuft ein Neustart mit A, B bekommt ``ersetzt``.
    Bekannt und offen (B-083): Die alte Ziel-Phase von A bekommt dabei auch ``ende``/``ersetzt`` (kurz vor dem neuen ``laeuft``); die Sitzung sieht für A kurz ein Ende."""
    await d.app._sync_starten(anfrage(Z("x")))
    alt = d.fs.ziel
    d.app.ziele.bei_phase("ziel", alt)
    await d.app._sync_starten(anfrage(Z("y")))
    await asyncio.sleep(0.4)
    assert d.fs.abbrueche == 1  # der Abbruch für B läuft
    await d.app._sync_starten(anfrage(Z("x")))  # A kehrt zurück, bevor der Sync das Ende gemeldet hat
    await d.app.ziele.bei_ziel_ende(alt, "ziel")
    await lauf_ende(d, ev.SyncAbgebrochen("ziel"))
    await d.warte(lambda: len(d.fs.starts) == 2, 3.0, "Neustart")
    assert d.fs.starts[1][1].ordner == "x"
    d.app.ziele.bei_phase("ziel", d.fs.ziel)
    assert d.zh[-1] == ("s-x", "laeuft", None)
    assert ("s-y", "ende", "ersetzt") in d.zh
