"""Schnelles Abschalten (Befunde F1 bis F6, ``docs/egm/schneller-start/analyse_abschalten.md``, 07.12.).

F1: Herunterfahren bricht einen laufenden Sync ab. F2: Prozessende wartet nicht ohne Grenze auf Threads. F3: Gesamtfrist und ``TimeoutStopSec``.
F4: Nach dem Beschluss startet kein Sync aus irgendeinem Weg. F5: ``gehoert.dienst_ende`` blockiert die Schleife nicht.
"""

from __future__ import annotations

import asyncio
import dataclasses
import threading
import time

import pytest
from fixtures.dienst import baue_dienst, netz_strom_abschnitt, sync_abschnitt
from test_app import app  # noqa: F401  (Fixture ``app``: ``App`` mit Fake-Player, ohne MPD)

from tobibox import app as app_modul
from tobibox import events as ev


@pytest.fixture
async def d(tmp_path, kurz, monkeypatch):
    monkeypatch.setattr(app_modul, "AUSWAHL_SAMMELN_S", 0)
    dienst = baue_dienst(tmp_path, kurz, monkeypatch, netz_strom_abschnitt() + sync_abschnitt(1))
    await dienst.app.starte()
    yield dienst
    await dienst.app.beende()


class Aufzeichnung:
    """Ersetzt ``Sync.start``, ``takt`` und ``abbrechen``: merkt sich die Aufrufe."""

    def __init__(self, sy) -> None:
        self.starts: list = []
        self.takte: list = []
        self.abbrechen: list[str] = []
        sy.start = self._start
        sy.takt = self._takt
        sy.abbrechen = self._abbrechen

    async def _start(self, grund="ha", ziel=None):
        self.starts.append(grund)
        return True

    async def _takt(self, intervall_s=None, ziel=None):
        self.takte.append(ziel)
        return True

    async def _abbrechen(self, grund="akku_tiefstand"):
        self.abbrechen.append(grund)


def setze_idle(a, **felder) -> None:
    teil = {**a.kern.teil, "idle": dataclasses.replace(a.kern.teil["idle"], **felder)}
    a.kern = dataclasses.replace(a.kern, teil=teil)


# --- F1: Herunterfahren bricht den Sync ab -----------------------------------------------------------------------------------


async def test_f1_hauptknopf_lang_bricht_den_laufenden_sync_ab(d):
    rec = Aufzeichnung(d.app.sync)

    async def fuehre_aus(b):
        pass

    d.app.power.fuehre_aus = fuehre_aus
    await d.sende(ev.SyncGestartet())
    assert (await d.sim(befehl="taste", taste="hauptknopf_lang")) == {"ok": True}
    await d.ruhe()
    await asyncio.sleep(0.05)
    assert rec.abbrechen and set(rec.abbrechen) == {"herunterfahren"}


async def test_f1_ohne_sync_kein_abbruch(d):
    rec = Aufzeichnung(d.app.sync)

    async def fuehre_aus(b):
        pass

    d.app.power.fuehre_aus = fuehre_aus
    await d.sim(befehl="taste", taste="hauptknopf_lang")
    await asyncio.sleep(0.05)
    assert rec.abbrechen == []


# --- F4: Nach dem Beschluss startet kein Sync -----------------------------------------------------------------------------


async def test_f4_der_beschluss_gilt_ab_dem_ausblenden_und_endet_mit_fehlgeschlagen(d):
    a = d.app
    assert not a._herunterfahren_laeuft()
    setze_idle(a, aus_bis=a.uhr.jetzt().mono + 2.0)  # das Ausblenden läuft
    assert a._herunterfahren_laeuft()
    setze_idle(a, aus_bis=None, ton_bis=a.uhr.jetzt().mono + 12.0)  # Warten auf ``akku_leer``
    assert a._herunterfahren_laeuft()
    setze_idle(a, ton_bis=None, modus="herunterfahren")
    assert a._herunterfahren_laeuft()
    # ``HerunterfahrenFehlgeschlagen``: normales Verhalten kehrt zurück (gewollt)
    await d.sende(ev.HerunterfahrenFehlgeschlagen("systemctl", simuliert=False))
    assert a.kern.teil["idle"].modus != "herunterfahren"
    assert not a._herunterfahren_laeuft()


async def test_f4_sync_starten_nach_dem_beschluss_wird_verworfen_und_beantwortet(d):
    a = d.app
    rec = Aufzeichnung(a.sync)
    setze_idle(a, aus_bis=a.uhr.jetzt().mono + 2.0)  # mitten im Ausblenden: ``modus`` ist noch nicht ``herunterfahren``
    antworten: list = []
    a.ereignisse.put_nowait = antworten.append  # type: ignore[method-assign]
    await a._sync_starten(ev.SyncStarten("ha"))
    await a._sync_starten(ev.SyncStarten("start_lader"))
    await a._sync_starten(ev.SyncStarten("auswahl_neu"))
    await a._sync_starten(ev.SyncStarten("ziel_fehlt", ev.Ziel("s1")))  # Ziel-Phase
    assert rec.starts == []
    assert antworten.count(ev.SyncAbgebrochen("regel")) == 3
    assert ev.ZielHolen("s1", None, "ende", "beschaeftigt") in antworten


async def test_f4_lauf_starten_gibt_nach_dem_beschluss_false(d):
    a = d.app
    rec = Aufzeichnung(a.sync)
    setze_idle(a, modus="herunterfahren")
    assert await a._lauf_starten("ha") is False
    assert rec.starts == []


async def test_f4_start_sync_nach_netz_startet_nach_der_wartezeit_nicht_mehr(d):
    a = d.app
    rec = Aufzeichnung(a.sync)
    a._netz_bekannt.clear()
    aufgabe = asyncio.get_running_loop().create_task(a._start_sync_nach_netz(ev.SyncStarten("start_lader")))
    await asyncio.sleep(0.05)
    setze_idle(a, modus="herunterfahren")  # das Herunterfahren wird während des Wartens beschlossen
    a._netz_bekannt.set()
    await asyncio.wait_for(aufgabe, 2.0)
    assert rec.starts == []


async def test_f4_start_sync_nach_netz_ohne_beschluss_startet(d):
    a = d.app
    rec = Aufzeichnung(a.sync)
    a._netz_bekannt.set()
    await a._start_sync_nach_netz(ev.SyncStarten("start_lader"))
    assert rec.starts == ["start_lader"]


async def test_f4_takt_startet_im_ausblenden_keinen_sync(d):
    a = d.app
    rec = Aufzeichnung(a.sync)
    setze_idle(a, aus_bis=a.uhr.jetzt().mono + 2.0)
    await d.sende(ev.Takt())
    assert rec.takte == []
    setze_idle(a, aus_bis=None)
    await d.sende(ev.Takt())
    assert rec.takte  # ohne Beschluss läuft der Takt wie bisher


async def test_f4_auswahl_neu_im_ausblenden_plant_keine_pruefung_und_startet_nichts(d):
    a = d.app
    setze_idle(a, aus_bis=a.uhr.jetzt().mono + 2.0)
    a._plane_auswahl_pruefung()
    assert a._auswahl_aufgabe is None or a._auswahl_aufgabe.done()
    a._nachlauf = "auswahl_neu"
    gesendet: list = []
    a.befehle.put_nowait = lambda x: gesendet.append(x)  # type: ignore[method-assign]
    a._nach_lauf()
    assert gesendet == []


async def test_f4_auswahl_pruefung_die_waehrend_des_scans_vom_beschluss_ueberholt_wird_startet_nichts(d, monkeypatch):
    a = d.app
    gesendet: list = []
    a.befehle.put_nowait = lambda x: gesendet.append(x)  # type: ignore[method-assign]
    from tobibox import auswahl as au

    r = au.parse_auswahl({"v": 1, "revision": 5, "liste_id": "a3f9c1e07b2d4856", "auswahl_id": "id5", "gekuerzt": False,
                          "eintraege": [{"serie": "s-fehlt", "ordner": "fehlt", "grund": "tobie", "bytes": 0}]})
    assert r.gueltig
    a.auswahl.annehmen(r.auswahl)
    echt = app_modul.scanne_lokal

    def scan(medien):
        ergebnis = echt(medien)
        setze_idle(a, aus_bis=a.uhr.jetzt().mono + 2.0)  # der Beschluss fällt während des Scans (Thread)
        return ergebnis

    monkeypatch.setattr(app_modul, "scanne_lokal", scan)
    await a._auswahl_pruefen()
    assert [x for x in gesendet if isinstance(x[0], ev.SyncStarten)] == []


async def test_f4_sync_start_ist_gesperrt_der_haken_wirkt_in_sync_selbst(d):
    """``ZielVermittlung``, ``Takt`` und alle anderen Wege rufen ``Sync.start``/``takt``: dort sitzt die Sperre (``app`` verdrahtet sie)."""
    a = d.app
    assert a.sync.start_gesperrt == a._sync_gesperrt  # Herunterfahren oder Box-Update
    setze_idle(a, aus_bis=a.uhr.jetzt().mono + 2.0)
    assert await a.sync.start("takt") is False
    assert await a.sync.takt() is False
    assert not a.sync.laeuft


# --- F2 / F3 / F5: Beenden mit Fristen -----------------------------------------------------------------------------------


def test_f2_haengender_thread_haelt_das_prozessende_nicht_auf():
    haelt = threading.Event()
    gestartet = threading.Event()
    hart: list[int] = []

    def haengt():
        gestartet.set()
        haelt.wait(30)

    async def lauf():
        asyncio.get_running_loop().create_task(asyncio.to_thread(haengt))  # läuft in einem Thread weiter, wenn ``lauf`` fertig ist
        while not gestartet.is_set():
            await asyncio.sleep(0.01)

    try:
        t0 = time.monotonic()
        app_modul.lauf_mit_frist(lauf(), thread_warten_s=0.3, hart_beenden=hart.append)
        assert time.monotonic() - t0 < 3.0
        assert hart == [0]  # der Prozess geht hart aus, ohne auf den Thread zu warten
    finally:
        haelt.set()


def test_f2_ohne_haengenden_thread_endet_der_prozess_normal():
    hart: list[int] = []

    async def lauf():
        await asyncio.to_thread(time.sleep, 0.05)

    t0 = time.monotonic()
    app_modul.lauf_mit_frist(lauf(), thread_warten_s=2.0, hart_beenden=hart.append)
    assert hart == [] and time.monotonic() - t0 < 1.5


def test_f2_ein_fehler_im_dienst_kommt_weiter_an():
    async def lauf():
        raise RuntimeError("kaputt")

    with pytest.raises(RuntimeError):
        app_modul.lauf_mit_frist(lauf(), thread_warten_s=0.1, hart_beenden=lambda c: None)


async def test_f5_dienst_ende_haengt_die_schleife_nicht_auf_und_hat_eine_frist(app, monkeypatch):
    from fixtures.gehoert_harnisch import FOLGE, SERIE

    haelt = threading.Event()
    aufgerufen: list[str] = []

    def haengt(stand, daten):
        aufgerufen.append("ja")
        haelt.wait(30)

    app.gehoert.beobachte(ev.Takt(), [ev.Abspielen(SERIE, "ordner", FOLGE, (FOLGE,), 0, 0.0, None, 1)], app.uhr.jetzt())
    monkeypatch.setattr(app.gehoert, "_schreibe_datei", haengt)
    monkeypatch.setattr(app_modul, "GEHOERT_ENDE_WARTEN_S", 0.3)
    schlaege = 0

    async def tick():
        nonlocal schlaege
        while True:
            await asyncio.sleep(0.02)
            schlaege += 1

    t = asyncio.get_running_loop().create_task(tick())
    try:
        t0 = time.monotonic()
        await app.beende()
        dauer = time.monotonic() - t0
    finally:
        haelt.set()
        t.cancel()
    assert aufgerufen
    assert dauer < 3.0
    assert schlaege >= 5  # die Ereignisschleife lief währenddessen weiter


async def test_a2_beobachte_waehrend_des_schreibens_im_thread_verliert_nichts(app, monkeypatch):
    """Der Zustand wird auf der Schleife gerechnet; ein Ereignis während des Thread-Schreibens ändert ihn sauber weiter."""
    from fixtures.gehoert_harnisch import FOLGE, SERIE

    g = app.gehoert
    g.beobachte(ev.Takt(), [ev.Abspielen(SERIE, "ordner", FOLGE, (FOLGE,), 0, 0.0, None, 1)], app.uhr.jetzt())
    haelt = threading.Event()
    im_thread = threading.Event()
    echt = g._schreibe_datei
    geschrieben: list[int] = []

    def langsam(stand, daten):
        im_thread.set()
        haelt.wait(5)
        geschrieben.append(stand)
        echt(stand, daten)

    monkeypatch.setattr(g, "_schreibe_datei", langsam)
    aufgabe = asyncio.get_running_loop().create_task(g.dienst_ende_async(app.uhr.jetzt()))
    while not im_thread.is_set():
        await asyncio.sleep(0.01)
    z_vorher = g.z
    stand_vorher = g._stand
    g.beobachte(ev.Takt(), [], app.uhr.jetzt())  # gleichzeitig: nur die Schleife ändert ``z`` und den Zähler
    assert g._stand >= stand_vorher and g.z is not None and z_vorher is not None
    haelt.set()
    await asyncio.wait_for(aufgabe, 3.0)
    assert geschrieben and (app.konfig.pfade.zustand / "gehoert.json").exists()


async def test_f5_dienst_ende_wird_im_normalfall_vor_dem_ende_geschrieben(app):
    from fixtures.gehoert_harnisch import FOLGE, SERIE

    app.gehoert.beobachte(ev.Takt(), [ev.Abspielen(SERIE, "ordner", FOLGE, (FOLGE,), 0, 0.0, None, 1)], app.uhr.jetzt())
    await app.beende()
    assert (app.konfig.pfade.zustand / "gehoert.json").exists()


class HaengtImmer:
    def __init__(self) -> None:
        self.aufrufe: list[str] = []

    async def stop(self):
        self.aufrufe.append("stop")
        await asyncio.sleep(60)

    async def pausiere_hart(self):
        await asyncio.sleep(60)
        return True


async def test_f3_die_gesamtfrist_begrenzt_beende_auch_wenn_jeder_schritt_haengt(app, monkeypatch):
    monkeypatch.setattr(app_modul, "ENDE_GESAMT_S", 0.5)
    app.leser = HaengtImmer()
    app.sim = HaengtImmer()
    app.toene = HaengtImmer()
    p = HaengtImmer()
    p.warte_verbunden = None
    app.player.stop = p.stop
    app.player.pausiere_hart = p.pausiere_hart
    t0 = time.monotonic()
    await app.beende()
    dauer = time.monotonic() - t0
    # ohne Gesamtfrist wären es 8 Schritte mit hängendem Ziel zu je 5 s; jetzt Gesamtfrist plus die Mindestzeit je übrigem Schritt
    assert dauer < 0.5 + 12 * app_modul.ENDE_MIN_SCHRITT_S + 1.0


def test_f3_zahlen_passen_zusammen():
    m = app_modul
    schlimmster = (
        m.ENDE_GESAMT_S + m.GEHOERT_ENDE_WARTEN_S + m.OUTBOX_ENDE_WARTEN_S + 20 * m.ENDE_MIN_SCHRITT_S
        + m.SCHLEIFE_AUFGABEN_WARTEN_S + m.THREAD_ENDE_WARTEN_S
    )
    assert schlimmster <= 31  # „etwa 30 s“ in Kommentar und Einheit
    assert schlimmster + 10 <= 45  # ``TimeoutStopSec`` der Einheit (siehe test_deploy_configs): Reserve


async def test_f2_aufgaben_die_das_abbrechen_nicht_annehmen_halten_raeume_auf_nicht_auf(app, monkeypatch):
    monkeypatch.setattr(app_modul, "AUFGABEN_ENDE_WARTEN_S", 0.2)

    aus = False

    async def stur():
        while not aus:
            try:
                await asyncio.sleep(60)
            except asyncio.CancelledError:
                await asyncio.sleep(0.05)  # nimmt das Abbrechen nicht an

    t = asyncio.get_running_loop().create_task(stur())
    await asyncio.sleep(0)
    app._hintergrund.add(t)
    t0 = time.monotonic()
    await app._raeume_auf()
    assert time.monotonic() - t0 < 3.0
    aus = True
    t.cancel()
    await asyncio.wait({t}, timeout=2.0)


async def test_a1_alle_schritte_haengen_aber_gehoert_und_outbox_bekommen_ihre_feste_zeit(app, monkeypatch):
    monkeypatch.setattr(app_modul, "ENDE_GESAMT_S", 0.3)
    monkeypatch.setattr(app_modul, "GEHOERT_ENDE_WARTEN_S", 1.0)
    app.leser = HaengtImmer()
    app.sim = HaengtImmer()

    async def haengt():
        await asyncio.sleep(60)

    app.befehle.join = haengt  # type: ignore[method-assign]
    app._leere_ereignisse = haengt  # type: ignore[method-assign]
    dauer_ns: list[float] = []

    async def dienst_ende_async(jetzt):
        dauer_ns.append(app._ende_bis - asyncio.get_running_loop().time())  # die Gesamtfrist ist hier längst abgelaufen
        await asyncio.sleep(0.6)  # braucht mehr als die Mindestzeit; mit fester Frist (1,0 s) reicht es
        app.gehoert_fertig = True  # type: ignore[attr-defined]

    app.gehoert.dienst_ende_async = dienst_ende_async  # type: ignore[method-assign]
    await app.beende()
    assert dauer_ns and dauer_ns[0] < 0
    assert getattr(app, "gehoert_fertig", False)


async def test_a5_start_raeumt_liegen_gebliebene_loeschreste(app):
    medien = app.konfig.pfade.medien
    rest = medien / ".loeschen-0"
    (rest / "x").mkdir(parents=True)
    (rest / "x" / "a.mp3").write_bytes(b"x")
    await app.starte()
    try:
        for _ in range(100):
            if not rest.exists():
                break
            await asyncio.sleep(0.05)
        assert not rest.exists()
    finally:
        await app.beende()


def test_a3_ausnahme_und_haengender_thread_gehen_hart_mit_code_1_aus():
    haelt = threading.Event()
    gestartet = threading.Event()
    hart: list[int] = []

    def haengt():
        gestartet.set()
        haelt.wait(30)

    async def lauf():
        asyncio.get_running_loop().create_task(asyncio.to_thread(haengt))
        while not gestartet.is_set():
            await asyncio.sleep(0.01)
        raise RuntimeError("kaputt")

    try:
        with pytest.raises(RuntimeError):
            app_modul.lauf_mit_frist(lauf(), thread_warten_s=0.3, hart_beenden=hart.append)
        assert hart == [1]
    finally:
        haelt.set()


def test_a7_hauptfunktion_nutzt_lauf_mit_frist(monkeypatch, tmp_path):
    aufgerufen: list = []
    monkeypatch.setattr(app_modul, "lauf_mit_frist", lambda c: (aufgerufen.append(1), c.close()))
    toml = tmp_path / "t.toml"
    toml.write_text(f'[pfade]\nzustand = "{tmp_path}/z"\nmedien = "{tmp_path}/m"\n', encoding="utf-8")
    assert app_modul.main(["--config", str(toml)]) == 0
    assert aufgerufen == [1]
