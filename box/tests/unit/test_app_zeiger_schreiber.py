"""S3-B4: ``ZeigerSpeichern`` wartet nicht auf die SD-Karte (``core-interface.md`` 6.4, „Zeiger speichern wartet nicht“)."""

from __future__ import annotations

import asyncio
import json
import threading
import time

from test_app import FakePlayer, app  # noqa: F401 - Fixture

from tobibox import app as app_modul
from tobibox import events as ev


class Spion(FakePlayer):
    def __init__(self):
        super().__init__()
        self.t: dict[str, float] = {}

    async def pausieren(self, b):
        self.t["pausieren"] = time.monotonic()

    async def abspielen(self, b):
        self.t["abspielen"] = time.monotonic()


def zeiger(position: float, grund: str = "pause") -> ev.ZeigerSpeichern:
    return ev.ZeigerSpeichern("serie", "s", "f", None, 0, position, grund)


async def starte_ausfuehrer(app):
    return asyncio.create_task(app._ausfuehrer())


async def test_abspielen_wartet_nicht_auf_langsames_speichern(app, monkeypatch):
    app.player = Spion()
    losgelassen = threading.Event()
    abgespielt_waehrend_blockiert: list[bool] = []

    def blockiert(b, mono):
        assert losgelassen.wait(10)
        return True

    monkeypatch.setattr(app.resume, "speichern", blockiert)
    abspielen = app.player.abspielen

    async def abspielen_gemerkt(b):
        abgespielt_waehrend_blockiert.append(not losgelassen.is_set())  # ``speichern`` hängt noch
        await abspielen(b)

    app.player.abspielen = abspielen_gemerkt
    a = ev.Abspielen("s", "o", "f", ("f",), 0, 0.0)
    for b in (ev.Pausieren("abgehoben"), zeiger(5.0), a):
        app.befehle.put_nowait((b, 0.0))
    task = await starte_ausfuehrer(app)
    try:
        await asyncio.wait_for(app.befehle.join(), 5)  # wartete der Ausführer auf ``speichern``, hinge das hier (deterministisch rot)
        assert abgespielt_waehrend_blockiert == [True]
        assert app._zeiger_offen == 1
    finally:
        losgelassen.set()
    await asyncio.wait_for(app._leere_zeiger(), 5)
    assert app._zeiger_offen == 0
    task.cancel()
    await asyncio.gather(task, return_exceptions=True)


async def test_schreibungen_bleiben_in_uebergabe_reihenfolge(app, monkeypatch):
    geschrieben: list[float] = []

    def speichern(b, mono):
        time.sleep(0.05 if b.position_s < 3 else 0.0)  # die ersten sind langsamer: trotzdem keine Überholung
        geschrieben.append(b.position_s)
        return True

    monkeypatch.setattr(app.resume, "speichern", speichern)
    task = await starte_ausfuehrer(app)
    for p in (1.0, 2.0, 3.0, 4.0, 5.0):
        app.befehle.put_nowait((zeiger(p), 0.0))
    await asyncio.wait_for(app.befehle.join(), 5)
    await asyncio.wait_for(app._leere_zeiger(), 5)
    assert geschrieben == [1.0, 2.0, 3.0, 4.0, 5.0]
    task.cancel()


async def test_nie_zwei_schreibungen_gleichzeitig(app, monkeypatch):
    lauf = {"jetzt": 0, "max": 0}
    sperre = threading.Lock()

    def speichern(b, mono):
        with sperre:
            lauf["jetzt"] += 1
            lauf["max"] = max(lauf["max"], lauf["jetzt"])
        time.sleep(0.02)
        with sperre:
            lauf["jetzt"] -= 1
        return True

    monkeypatch.setattr(app.resume, "speichern", speichern)
    task = await starte_ausfuehrer(app)
    for p in range(6):
        app.befehle.put_nowait((zeiger(float(p)), 0.0))
    await asyncio.wait_for(app.befehle.join(), 5)
    await asyncio.wait_for(app._leere_zeiger(), 5)
    assert lauf["max"] == 1
    task.cancel()


async def test_herunterfahren_wartet_auf_den_schreiber(app, monkeypatch):
    ereignisse: list[str] = []

    def speichern(b, mono):
        time.sleep(0.3)
        ereignisse.append("geschrieben")
        return True

    class Power:
        async def fuehre_aus(self, b):
            ereignisse.append("poweroff")

    monkeypatch.setattr(app.resume, "speichern", speichern)
    app.power = Power()
    task = await starte_ausfuehrer(app)
    app.befehle.put_nowait((zeiger(1.0), 0.0))
    app.befehle.put_nowait((ev.Herunterfahren("akku_leer"), 0.0))
    await asyncio.wait_for(app.befehle.join(), 5)
    assert ereignisse == ["geschrieben", "poweroff"]
    task.cancel()


async def test_herunterfahren_wartet_hoechstens_die_frist(app, monkeypatch, caplog):
    monkeypatch.setattr(app_modul, "ZEIGER_VOR_HERUNTERFAHREN_S", 0.2)
    frei = threading.Event()
    ereignisse: list[str] = []

    def haengt(b, mono):
        frei.wait(10)
        return True

    class Power:
        async def fuehre_aus(self, b):
            ereignisse.append("poweroff")

    monkeypatch.setattr(app.resume, "speichern", haengt)
    app.power = Power()
    task = await starte_ausfuehrer(app)
    try:
        app.befehle.put_nowait((zeiger(1.0), 0.0))
        app.befehle.put_nowait((ev.Herunterfahren("akku_leer"), 0.0))
        await asyncio.wait_for(app.befehle.join(), 5)
        assert ereignisse == ["poweroff"]  # trotz hängendem Schreiben
        offen = [r for r in caplog.records if r.getMessage() == "beende" and r.__dict__.get("ergebnis") == "zeiger_offen"]
        assert len(offen) == 1 and offen[0].daten["offen"] == 1
    finally:
        frei.set()
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)


async def test_herunterfahren_leert_parallel_zum_ton(app, monkeypatch):
    """Das Leeren beginnt vor dem Warten auf den Ton und verlängert es nicht."""
    ereignisse: list[str] = []

    def speichern(b, mono):
        ereignisse.append("schreiben_beginnt")
        time.sleep(0.2)
        ereignisse.append("geschrieben")
        return True

    async def ton_ende():
        ereignisse.append("ton_beginnt")
        await asyncio.sleep(0.4)
        ereignisse.append("ton_fertig")

    class Power:
        async def fuehre_aus(self, b):
            ereignisse.append("poweroff")

    monkeypatch.setattr(app.resume, "speichern", speichern)
    monkeypatch.setattr(app, "_warte_ton_ende", ton_ende)
    app.power = Power()
    task = await starte_ausfuehrer(app)
    app.befehle.put_nowait((zeiger(1.0), 0.0))
    app.befehle.put_nowait((ev.Herunterfahren("akku_leer"), 0.0))
    await asyncio.wait_for(app.befehle.join(), 5)
    assert ereignisse.index("geschrieben") < ereignisse.index("ton_fertig") < ereignisse.index("poweroff")
    task.cancel()
    await asyncio.gather(task, return_exceptions=True)


async def test_dienstende_leert_den_schreiber(app, monkeypatch):
    app.player = Spion()
    app.player.app = app
    geschrieben: list[float] = []

    def speichern(b, mono):
        time.sleep(0.2)
        geschrieben.append(b.position_s)
        return True

    monkeypatch.setattr(app.resume, "speichern", speichern)
    await app.starte()
    app.befehle.put_nowait((zeiger(1.0), 0.0))
    app.befehle.put_nowait((zeiger(2.0), 0.0))
    await app.beende()
    assert geschrieben == [1.0, 2.0]


async def test_dienstende_haelt_die_frist_ein(app, monkeypatch, caplog):
    app.player = Spion()
    app.player.app = app
    monkeypatch.setattr(app_modul, "ZEIGER_ENDE_WARTEN_S", 0.3)
    monkeypatch.setattr(app_modul, "THREAD_ENDE_WARTEN_S", 0.3)
    frei = threading.Event()

    def haengt(b, mono):
        frei.wait(10)
        return True

    monkeypatch.setattr(app.resume, "speichern", haengt)
    await app.starte()
    try:
        app.befehle.put_nowait((zeiger(1.0), 0.0))
        t0 = time.monotonic()
        await app.beende()
        assert time.monotonic() - t0 < 5.0
        schritte = [r.daten["schritt"] for r in caplog.records if r.__dict__.get("ergebnis") in ("zeitueberschreitung", "zeiger_offen")]
        assert "zeiger" in schritte  # der Schritt wurde abgeschnitten, nicht übersprungen
        assert any(r.__dict__.get("ergebnis") == "zeiger_offen" and r.daten["offen"] == 1 for r in caplog.records)
    finally:
        frei.set()


async def test_dienstende_kappt_die_zeiger_frist_auf_die_gesamtfrist(app, monkeypatch):
    app.player = Spion()
    app.player.app = app
    monkeypatch.setattr(app_modul, "ENDE_GESAMT_S", 0.5)
    monkeypatch.setattr(app_modul, "ZEIGER_ENDE_WARTEN_S", 30.0)
    monkeypatch.setattr(app_modul, "THREAD_ENDE_WARTEN_S", 0.3)
    frei = threading.Event()

    def haengt(b, mono):
        frei.wait(10)
        return True

    monkeypatch.setattr(app.resume, "speichern", haengt)
    await app.starte()
    try:
        app.befehle.put_nowait((zeiger(1.0), 0.0))
        t0 = time.monotonic()
        await app.beende()
        assert time.monotonic() - t0 < 5.0  # nicht 30 s
    finally:
        frei.set()


async def test_schreibfehler_wird_geloggt_und_der_schreiber_macht_weiter(app, monkeypatch, caplog):
    geschrieben: list[float] = []

    def speichern(b, mono):
        if b.position_s == 1.0:
            raise OSError("platte voll")
        geschrieben.append(b.position_s)
        return True

    monkeypatch.setattr(app.resume, "speichern", speichern)
    task = await starte_ausfuehrer(app)
    app.befehle.put_nowait((zeiger(1.0), 0.0))
    app.befehle.put_nowait((zeiger(2.0), 0.0))
    await asyncio.wait_for(app.befehle.join(), 5)
    await asyncio.wait_for(app._leere_zeiger(), 5)
    assert geschrieben == [2.0]
    fehler = [r for r in caplog.records if r.getMessage() == "befehl_fehler"]
    assert len(fehler) == 1
    assert not task.done()  # der Ausführer lebt
    task.cancel()


async def test_logfehler_beendet_den_schreiber_nicht(app, monkeypatch):
    geschrieben: list[float] = []

    def speichern(b, mono):
        if b.position_s == 1.0:
            raise OSError("platte voll")
        geschrieben.append(b.position_s)
        return True

    logge = app_modul.eventlog.logge

    def logge_kaputt(baustein, ebene, ereignis, *a, **k):
        if ereignis == "befehl_fehler":
            raise RuntimeError("handler kaputt")
        return logge(baustein, ebene, ereignis, *a, **k)

    monkeypatch.setattr(app.resume, "speichern", speichern)
    monkeypatch.setattr(app_modul.eventlog, "logge", logge_kaputt)
    task = await starte_ausfuehrer(app)
    app.befehle.put_nowait((zeiger(1.0), 0.0))
    app.befehle.put_nowait((zeiger(2.0), 0.0))
    await asyncio.wait_for(app.befehle.join(), 5)
    await asyncio.wait_for(app._leere_zeiger(), 5)
    assert geschrieben == [2.0]
    assert not app._zeiger_schreiber.done()
    task.cancel()
    await asyncio.gather(task, return_exceptions=True)


async def test_toter_schreiber_startet_beim_leeren_neu(app, monkeypatch):
    geschrieben: list[float] = []
    monkeypatch.setattr(app.resume, "speichern", lambda b, mono: geschrieben.append(b.position_s) or True)
    app._zeiger_uebergeben(zeiger(1.0), 0.0)
    await asyncio.wait_for(app._leere_zeiger(), 5)
    tot = app._zeiger_schreiber
    # der Schreiber stirbt von außen, danach liegt noch ein Zeiger in der Schlange (ohne neue Übergabe)
    tot.cancel()
    await asyncio.gather(tot, return_exceptions=True)
    app._zeiger_offen += 1
    app._zeiger_schlange.put_nowait((zeiger(2.0), 0.0))
    await asyncio.wait_for(app._leere_zeiger(), 5)  # hängt ohne Wiederanlauf bis zur Frist
    assert geschrieben == [1.0, 2.0]
    assert app._zeiger_schreiber is not tot


async def test_echter_store_zaehler_und_unveraendert(app):
    """Mit dem echten ``ResumeStore``: Reihenfolge, ``zaehler`` und „unverändert: nicht schreiben“ wie vorher."""
    task = await starte_ausfuehrer(app)
    wall = 1_700_000_000.0

    def z(pos: float, grund: str = "pause") -> ev.ZeigerSpeichern:
        return ev.ZeigerSpeichern("serie", "s", "f", None, 0, pos, grund, wall)

    for b in (z(10.0), z(10.0), z(20.0)):  # gleicher Schlüssel; der zweite ist unverändert
        app.befehle.put_nowait((b, 0.0))
    await asyncio.wait_for(app.befehle.join(), 5)
    await asyncio.wait_for(app._leere_zeiger(), 5)
    assert app.resume.schreibungen == 2
    roh = json.loads((app.konfig.pfade.zustand / "resume.json").read_text(encoding="utf-8"))
    zeiger_s = roh["serien"]["s"]
    assert zeiger_s["position_s"] == 20.0
    assert zeiger_s["zaehler"] == 2
    task.cancel()
    await asyncio.gather(task, return_exceptions=True)


async def test_raeume_auf_mit_haengendem_schreiber(app, monkeypatch):
    monkeypatch.setattr(app_modul, "AUFGABEN_ENDE_WARTEN_S", 0.3)
    frei = threading.Event()

    def haengt(b, mono):
        frei.wait(10)
        return True

    monkeypatch.setattr(app.resume, "speichern", haengt)
    try:
        app._zeiger_uebergeben(zeiger(1.0), 0.0)
        app._zeiger_uebergeben(zeiger(2.0), 0.0)
        await asyncio.sleep(0.05)
        t0 = time.monotonic()
        await app._raeume_auf()
        assert time.monotonic() - t0 < 3.0
        assert app._zeiger_schreiber.done()
    finally:
        frei.set()
