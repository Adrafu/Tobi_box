"""Box-Update in der ``App`` (``core-interface.md`` Punkt 17; Design 5.2, 5.6, 5.7): Auslösen, ``update.json`` beobachten, Sperren, Update-Prüfung, Ergebnis.

Echte ``App`` mit Ersatz für Player, Leser und Töne (``fixtures/dienst``); ``update.json`` und der Anfrage-Ordner liegen in temporären Ordnern, ``sudo`` ist ein Stellvertreter."""

from __future__ import annotations

import json
import time

import pytest
from fixtures.dienst import BAER, BEKANNT, baue_dienst, netz_strom_abschnitt, sync_abschnitt

from tobibox import events as ev
from tobibox import app as app_modul
from tobibox import update as update_modul
from tobibox import updatepruefung

COMMIT = "b7827b2c1d4e5f60718293a4b5c6d7e8f9012345"


def update_json(**f) -> dict:
    d = {
        "schema_version": 2, "zustand": "ok", "version": "0.2.0", "commit": COMMIT, "ziel": None, "ziel_commit": None, "vorher": None, "pruef_id": None,
        "nrestarts_start": None, "starts_ohne_ready": 0, "boot_id": "b", "gestartet_uptime_s": None, "gestartet_am": None, "rueckfall": False,
        "grund": None, "grund_code": None, "ergebnis_id": None, "fehlgeschlagen": [],
    }
    d.update(f)
    return d


class HaSpion:
    def __init__(self) -> None:
        self.gesendet: list[ev.EreignisSenden] = []
        self.events: list[tuple[str, dict]] = []
        self.online = True

    def fuehre_aus(self, b) -> None:
        self.gesendet.append(b)

    def sende_event(self, art, daten) -> bool:
        if not self.online:
            return False
        self.events.append((art, dict(daten)))
        return True

    def melde(self, eintrag) -> None: ...
    def netz_klasse(self, klasse: str) -> None: ...
    async def start(self) -> None: ...
    async def stop(self) -> None: ...


class Starter:
    def __init__(self) -> None:
        self.aufrufe: list[tuple] = []
        self.code = 0

    async def __call__(self, argv):
        self.aufrufe.append(tuple(argv))
        return self.code


def schreibe_update(**f) -> None:
    update_modul.UPDATE_ORDNER.mkdir(parents=True, exist_ok=True)
    (update_modul.UPDATE_ORDNER / "update.json").write_text(json.dumps(update_json(**f)) + "\n", encoding="utf-8")


async def baue(tmp_path, kurz, monkeypatch, *, start=True, echt=False):
    d = baue_dienst(tmp_path, kurz, monkeypatch, netz_strom_abschnitt() + sync_abschnitt(873))  # ``[sync]`` da, aber der Lauf startet in den Tests nie (kein rsync nötig)
    d.app.ha = HaSpion()
    (d.zustand / "update").mkdir()
    d.starter = Starter()
    if echt:  # Pi-Verhalten: wirklich anlegen und ``sudo`` (gestellt)
        d.app.update.simuliert = False
        d.app.update._starter = d.starter
        d.app.update._frei = lambda p: 5000
    if start:
        await d.app.starte()
    return d


@pytest.fixture
async def dienst(tmp_path, kurz, monkeypatch):
    d = await baue(tmp_path, kurz, monkeypatch, echt=True)
    yield d
    await d.app.beende()


async def bereit_fuer_update(d) -> None:
    await d.sim(befehl="strom", lader=True, akku=80)
    await d.sim(befehl="netz", klasse="home")


def abgelehnt(d) -> list[dict]:
    return [dict(b.daten) for b in d.app.ha.gesendet if b.art == "befehl_abgelehnt"]


def fehler(d) -> list[dict]:
    return [dict(b.daten) for b in d.app.ha.gesendet if b.art == "fehler"]


async def update_befehl(d, version="0.2.1", commit=COMMIT, bid="u1") -> None:
    def antworten() -> int:
        return len(d.starter.aufrufe) + len(abgelehnt(d)) + len(fehler(d))

    vorher = antworten()
    await d.sende(ev.HaUpdateAnstossen(bid, version, d.app.uhr.jetzt().wall + 60, commit))
    # das Auslösen läuft in einer eigenen Aufgabe (und schreibt die Anfrage in einem Thread)
    await d.warte(lambda: antworten() > vorher, frist_s=3.0, text="Update wurde nicht beantwortet")


# --- Auslösen ---------------------------------------------------------------------------------------------------------


async def test_auslösen_legt_anfrage_an_und_startet_genau_das_kommando(dienst):
    await bereit_fuer_update(dienst)
    await update_befehl(dienst)
    assert dienst.starter.aufrufe == [("sudo", "/usr/bin/systemctl", "start", "--no-block", "tobibox-update.service")]
    a = json.loads((dienst.zustand / "update" / "anfrage.json").read_text())
    assert (a["version"], a["commit"], a["befehl_id"], a["schema_version"]) == ("0.2.1", COMMIT, "u1", 1)
    assert abgelehnt(dienst) == [] and fehler(dienst) == []


async def test_idle_lehnt_wie_bisher_ab_ohne_heimnetz(dienst):
    await dienst.sim(befehl="strom", lader=True, akku=80)
    await update_befehl(dienst)
    assert [a["detail"] for a in abgelehnt(dienst)] == ["Die Box ist nicht im Heimnetz."] and dienst.starter.aufrufe == []


async def test_neue_bedingungen_platz_downgrade_fehlgeschlagen(dienst):
    await bereit_fuer_update(dienst)
    schreibe_update(version="0.2.0")  # die laufende Version steht in ``update.json`` (in Tests gibt es kein ``VERSION``, ``__version__`` ist 0.0.0)
    dienst.app.update._frei = lambda p: 10
    await update_befehl(dienst, bid="u1")
    dienst.app.update._frei = lambda p: 5000
    await update_befehl(dienst, version="0.2.0", bid="u2")
    schreibe_update(fehlgeschlagen=["0.2.1"])
    await update_befehl(dienst, version="0.2.1", bid="u3")
    assert [a["detail"] for a in abgelehnt(dienst)] == [
        "Die Box hat zu wenig freien Platz für das Update.", "Diese Version ist nicht neuer als die laufende.", "Diese Version ist schon einmal fehlgeschlagen.",
    ]
    assert dienst.starter.aufrufe == [] and not (dienst.zustand / "update" / "anfrage.json").exists()


async def test_start_scheitert_fehler_an_ha_und_keine_anfrage_bleibt(dienst):
    await bereit_fuer_update(dienst)
    dienst.starter.code = 1
    await update_befehl(dienst)
    assert fehler(dienst) == [{"baustein": "update", "code": "update_fehlgeschlagen", "text": "Das Update konnte nicht gestartet werden."}]
    assert not (dienst.zustand / "update" / "anfrage.json").exists()


async def test_am_mac_in_der_simulation_nur_journal(tmp_path, kurz, monkeypatch, protokoll):
    d = await baue(tmp_path, kurz, monkeypatch)  # simuliert (SimStrom)
    try:
        await bereit_fuer_update(d)
        await d.sende(ev.HaUpdateAnstossen("u1", "0.2.1", d.app.uhr.jetzt().wall + 60, COMMIT))
        await d.warte(lambda: protokoll.finde("ausloesen", baustein="update"), frist_s=3.0)
        assert abgelehnt(d) == [] and fehler(d) == [] and list((d.zustand / "update").iterdir()) == []
        (z,) = protokoll.finde("ausloesen", baustein="update")
        assert z["ergebnis"] == "simuliert" and z["daten"]["kommando"] == "sudo /usr/bin/systemctl start --no-block tobibox-update.service"
    finally:
        await d.app.beende()


# --- update.json beobachten: Sperren ------------------------------------------------------------------------------------


async def test_laeuft_kein_neuer_sync_und_UpdateGestartet(dienst, protokoll):
    schreibe_update(zustand="laeuft", ziel="0.2.1", ziel_commit=COMMIT)
    dienst.app.update.takt()
    await dienst.ruhe()
    assert "UpdateGestartet" in dienst.app.gesehen and dienst.app.kern.teil["idle"].update_laeuft
    assert dienst.app.status.update == {"zustand": "laeuft", "version": "0.2.0", "grund": None, "ziel": "0.2.1"}
    # der HA-Sync wird mit ``SyncAbgebrochen("update")`` beantwortet
    await bereit_fuer_update(dienst)
    await dienst.sende(ev.HaSyncAnstossen("s1", dienst.app.uhr.jetzt().wall + 60))
    await dienst.ruhe()
    assert dienst.app.status.sync["grund"] == "update" and dienst.app.status.sync["zustand"] == "idle"
    assert dienst.app._sync_gesperrt() is True


async def test_laeuft_die_box_spielt_weiter(dienst):
    schreibe_update(zustand="laeuft", ziel="0.2.1", ziel_commit=COMMIT)
    dienst.app.update.takt()
    await dienst.ruhe()
    await dienst.auflegen(BEKANNT)
    assert dienst.abgespielt() == [BAER]


async def test_ende_von_laeuft_gibt_den_sync_wieder_frei(dienst):
    schreibe_update(zustand="laeuft", ziel="0.2.1")
    dienst.app.update.takt()
    await dienst.ruhe()
    schreibe_update(zustand="failed", ziel="0.2.1", rueckfall=False, grund="Zu wenig Platz.", ergebnis_id="e-1")
    dienst.app.update.takt()
    await dienst.ruhe()
    assert not dienst.app.kern.teil["idle"].update_laeuft and dienst.app._sync_gesperrt() is False
    assert dienst.app.status.update["zustand"] == "failed" and dienst.app.status.update["rueckfall"] is False


async def test_start_in_testing_nichts_spielt_hinweis_dann_nach_ok_von_selbst(tmp_path, kurz, monkeypatch):
    schreibe_update(zustand="testing", version="0.2.1", ziel="0.2.1", ziel_commit=COMMIT, pruef_id="p-1", vorher="0.2.0")
    d = await baue(tmp_path, kurz, monkeypatch)
    try:
        assert d.app.kern.teil["idle"].update_laeuft and d.app.kern.session.update_testing
        await d.auflegen(BEKANNT)
        assert d.abgespielt() == [] and d.toene.count("hinweis") == 1
        schreibe_update(zustand="ok", version="0.2.1")
        d.app.update.takt()
        await d.ruhe()
        assert d.abgespielt() == [BAER]
    finally:
        await d.app.beende()


async def test_testing_sperrt_den_sync_auch_nach_dem_start(tmp_path, kurz, monkeypatch):
    schreibe_update(zustand="testing", version="0.2.1", ziel="0.2.1", pruef_id="p-1")
    d = await baue(tmp_path, kurz, monkeypatch)
    try:
        assert d.app._sync_gesperrt() is True
        await d.sim(befehl="strom", lader=True, akku=80)  # der Start-Sync am Lader: ``idle`` gibt ihn aus, ``app`` beantwortet mit ``update``
        assert d.app.status.sync["zustand"] != "laeuft"
    finally:
        await d.app.beende()


# --- Update-Prüfung ------------------------------------------------------------------------------------------------------


async def test_update_pruefung_schreibt_pruefung_json_und_meldet_ergebnis(tmp_path, kurz, monkeypatch, protokoll):
    schreibe_update(zustand="testing", version="0.2.1", ziel="0.2.1", ziel_commit=COMMIT, pruef_id="p-42", vorher="0.2.0")
    monkeypatch.setattr(app_modul, "__version__", "0.2.1")
    monkeypatch.setattr(app_modul, "__commit__", COMMIT)
    monkeypatch.setattr(updatepruefung, "NONE_SCHONFRIST_S", 0.2)  # ohne Leser (Simulation): „nicht geprüft“ gilt erst nach der Schonfrist
    d = baue_dienst(tmp_path, kurz, monkeypatch, netz_strom_abschnitt())
    d.app.ha = HaSpion()
    (d.zustand / "update").mkdir()

    async def mpd_ok():
        return True

    d.app.player.ausgabe_pruefen = mpd_ok
    await d.app.starte()
    try:
        await d.warte(lambda: (d.zustand / "update" / "pruefung.json").exists(), text="pruefung.json fehlt")
        p = json.loads((d.zustand / "update" / "pruefung.json").read_text())
        assert p["pruef_id"] == "p-42" and p["bestanden"] is True and p["grund"] is None and p["schema_version"] == 1
        assert p["hart"] == {"stand": True, "mpd": True, "leser": None, "zustandsdateien": True, "toene": True}
        assert set(p["weich"]) == {"mqtt", "netz", "werkzeuge"} and p["version"] == "0.2.1"
        await d.warte(lambda: "SelbsttestErgebnis" in d.app.gesehen)
        # das Ergebnis der Prüfung beendet ``testing`` nicht: das entscheidet allein der Wächter
        assert d.app.kern.teil["idle"].update_laeuft and d.app.kern.session.update_testing
        assert d.app.status.update["zustand"] == "testing"
        assert protokoll.finde("update_pruefung", baustein="selftest")[-1]["ergebnis"] == "bestanden"
    finally:
        await d.app.beende()


async def test_update_pruefung_mpd_faellt_durch(tmp_path, kurz, monkeypatch):
    schreibe_update(zustand="testing", version="0.2.1", ziel="0.2.1", ziel_commit=COMMIT, pruef_id="p-7")
    monkeypatch.setattr(app_modul, "__version__", "0.2.1")
    monkeypatch.setattr(app_modul, "__commit__", COMMIT)
    d = baue_dienst(tmp_path, kurz, monkeypatch, netz_strom_abschnitt())
    d.app.ha = HaSpion()
    (d.zustand / "update").mkdir()

    async def mpd_aus():
        return False

    d.app.player.ausgabe_pruefen = mpd_aus
    from tobibox import updatepruefung

    orig = updatepruefung.pruefe

    async def kurz_pruefen(hart, weich, **kw):
        return await orig(hart, weich, frist_s=0.3, takt_s=0.1)

    monkeypatch.setattr(updatepruefung, "pruefe", kurz_pruefen)
    await d.app.starte()
    try:
        await d.warte(lambda: (d.zustand / "update" / "pruefung.json").exists())
        p = json.loads((d.zustand / "update" / "pruefung.json").read_text())
        assert p["bestanden"] is False and p["grund"] == "mpd" and p["hart"]["mpd"] is False and p["pruef_id"] == "p-7"
    finally:
        await d.app.beende()


async def test_ohne_testing_keine_pruefung(dienst):
    await dienst.ruhe()
    assert dienst.app._update_pruefung_aufgabe is None and not (dienst.zustand / "update" / "pruefung.json").exists()


# --- Ergebnis an HA -------------------------------------------------------------------------------------------------------


async def test_ergebnis_failed_wird_einmal_gemeldet_auch_wenn_mqtt_erst_spaeter_da_ist(tmp_path, kurz, monkeypatch):
    schreibe_update(zustand="failed", version="0.2.0", ziel="0.2.1", rueckfall=True, grund="Die Prüfung ist durchgefallen: mpd.", ergebnis_id="e-5")
    d = baue_dienst(tmp_path, kurz, monkeypatch, netz_strom_abschnitt())
    d.app.ha = HaSpion()
    d.app.ha.online = False
    (d.zustand / "update").mkdir()
    await d.app.starte()
    try:
        d.app.update.takt()
        assert d.app.ha.events == [] and not (d.zustand / "update" / "gemeldet").exists()
        d.app.ha.online = True
        d.app.update.takt()
        d.app.update.takt()
        assert d.app.ha.events == [("fehler", {"baustein": "update", "code": "rueckfall", "text": "Die Prüfung ist durchgefallen: mpd."})]
        assert (d.zustand / "update" / "gemeldet").read_text().strip() == "e-5"
    finally:
        await d.app.beende()


def test_status_nennt_commit_aus_version():
    from tobibox import __commit__
    from tobibox.status import Statussammler

    assert Statussammler().als_dict(ev.Jetzt(0.0, time.time()), [], 1)["commit"] == __commit__


async def test_cu1_2_laeuft_der_alte_stand_faellt_die_pruefung_durch(tmp_path, kurz, monkeypatch):
    schreibe_update(zustand="testing", version="0.2.1", ziel="0.2.1", ziel_commit=COMMIT, pruef_id="p-9")
    monkeypatch.setattr(app_modul, "__version__", "0.2.0")  # das Umlegen kam nie an: der alte Stand läuft
    monkeypatch.setattr(app_modul, "__commit__", "d" * 40)
    monkeypatch.setattr(updatepruefung, "NONE_SCHONFRIST_S", 0.2)
    d = baue_dienst(tmp_path, kurz, monkeypatch, netz_strom_abschnitt())
    d.app.ha = HaSpion()
    (d.zustand / "update").mkdir()

    async def mpd_ok():
        return True

    d.app.player.ausgabe_pruefen = mpd_ok
    await d.app.starte()
    try:
        await d.warte(lambda: (d.zustand / "update" / "pruefung.json").exists())
        p = json.loads((d.zustand / "update" / "pruefung.json").read_text())
        assert p["bestanden"] is False and p["grund"] == "stand" and p["hart"]["stand"] is False
    finally:
        await d.app.beende()


async def test_cu1_6_alte_pruefung_json_wird_vor_dem_lauf_entfernt(tmp_path, kurz, monkeypatch):
    import asyncio

    schreibe_update(zustand="testing", version="0.2.1", ziel="0.2.1", ziel_commit=COMMIT, pruef_id="p-5")
    d = baue_dienst(tmp_path, kurz, monkeypatch, netz_strom_abschnitt())
    d.app.ha = HaSpion()
    anf = d.zustand / "update"
    anf.mkdir()
    update_modul.schreibe_pruefung(anf, pruef_id="p-5", bestanden=True, grund=None, hart={}, weich={}, version="0.2.1")  # Lauf 1
    frei = asyncio.Event()

    async def haengt(hart, weich, **kw):
        await frei.wait()
        raise asyncio.CancelledError

    monkeypatch.setattr(updatepruefung, "pruefe", haengt)
    await d.app.starte()
    try:
        await d.warte(lambda: d.app._update_pruefung_aufgabe is not None)
        await d.warte(lambda: not (anf / "pruefung.json").exists(), text="die alte pruefung.json blieb liegen")
    finally:
        frei.set()
        await d.app.beende()


async def test_cu1_9_ohne_mqtt_wird_nicht_gesendet_und_nicht_gewarnt(tmp_path, kurz, monkeypatch):
    d = baue_dienst(tmp_path, kurz, monkeypatch, netz_strom_abschnitt())
    d.app.ha = HaSpion()
    d.app.ha.verbunden = False
    assert d.app._update_melde_fehler("update", "rueckfall", "x") is False and d.app.ha.events == []
    d.app.ha.verbunden = True
    assert d.app._update_melde_fehler("update", "rueckfall", "x") is True and len(d.app.ha.events) == 1
