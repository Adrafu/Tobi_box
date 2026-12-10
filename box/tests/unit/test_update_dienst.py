"""``update.py``: ``update.json`` lesen (streng), ``anfrage.json`` und ``sudo`` beim Auslösen, Ergebnis genau einmal an HA melden.

Alles mit temporären Ordnern und einem gestellten Starter: kein echtes ``sudo``, kein ``/opt``, kein ``/var/lib``."""

from __future__ import annotations

import json
import os
import stat

import pytest

from tobibox import events as ev
from tobibox import update

COMMIT = "b7827b2c1d4e5f60718293a4b5c6d7e8f9012345"
COMMIT2 = "c" * 40


def update_json(**felder) -> dict:
    d = {
        "schema_version": 2, "zustand": "ok", "version": "0.2.0", "commit": COMMIT, "ziel": None, "ziel_commit": None, "vorher": None,
        "pruef_id": None, "nrestarts_start": None, "starts_ohne_ready": 0, "boot_id": "b", "gestartet_uptime_s": None, "gestartet_am": None,
        "rueckfall": False, "grund": None, "grund_code": None, "ergebnis_id": None, "fehlgeschlagen": [],
    }
    d.update(felder)
    return d


@pytest.fixture
def welt(tmp_path):
    w = type("W", (), {})()
    w.upd, w.anf, w.opt = tmp_path / "upd", tmp_path / "anf", tmp_path / "opt"
    for p in (w.upd, w.anf, w.opt):
        p.mkdir()
    w.ereignisse, w.meldungen, w.starts = [], [], []
    w.online, w.rc, w.frei = True, 0, 5000

    def melde(baustein, code, text):
        if not w.online:
            return False
        w.meldungen.append((baustein, code, text))
        return True

    async def starter(argv):
        w.starts.append(argv)
        return w.rc

    def neu(simuliert=False, **kw):
        return update.UpdateDienst(
            laufende_version="0.2.0", anfrage_ordner=w.anf, update_ordner=w.upd, opt_ordner=w.opt, ausgabe=w.ereignisse.append,
            melde_fehler=melde, boot_id=lambda: "boot-1", uptime=lambda: 8040.24, frei=lambda p: w.frei, starter=starter, simuliert=simuliert, **kw,
        )

    w.neu = neu
    w.schreibe = lambda **f: (w.upd / "update.json").write_text(json.dumps(update_json(**f)) + "\n", encoding="utf-8")
    return w


# --- update.json lesen ---------------------------------------------------------------------------------------


def test_ohne_datei_ist_der_zustand_ok_mit_der_version_aus_version(welt):
    d = welt.neu()
    (e,) = d.anfangszustand()
    assert e == ev.UpdateZustand("ok", "0.2.0") and d.zustand == "ok" and d.version == "0.2.0" and not d.sperrt_sync


def test_liest_den_zustand_und_meldet_nur_aenderungen(welt):
    welt.schreibe(zustand="testing", version="0.2.1", ziel="0.2.1", ziel_commit=COMMIT, commit=COMMIT, pruef_id="p-1", vorher="0.2.0", fehlgeschlagen=["0.1.9"])
    d = welt.neu()
    assert d.anfangszustand() == [ev.UpdateZustand("testing", "0.2.1", "0.2.1", False, None, ("0.1.9",))]
    assert d.lese() == []  # unverändert
    assert d.sperrt_sync and d.aktuell.pruef_id == "p-1"


def test_laeuft_gibt_update_gestartet_mit_ziel_und_commit_einmal(welt):
    d = welt.neu()
    d.anfangszustand()
    welt.schreibe(zustand="laeuft", ziel="0.2.1", ziel_commit=COMMIT2)
    assert d.lese() == [ev.UpdateZustand("laeuft", "0.2.0", "0.2.1"), ev.UpdateGestartet("0.2.1", COMMIT2)]
    welt.schreibe(zustand="laeuft", ziel="0.2.1", ziel_commit=COMMIT2, grund=None, ergebnis_id=None, pruef_id="x")  # nur ein unbeachtetes Feld
    assert d.lese() == []


def test_start_in_laeuft_gibt_auch_update_gestartet(welt):
    welt.schreibe(zustand="laeuft", ziel="0.2.1", ziel_commit=COMMIT2)
    assert [type(e) for e in welt.neu().anfangszustand()] == [ev.UpdateZustand, ev.UpdateGestartet]


def test_ende_von_testing_wird_gemeldet(welt):
    welt.schreibe(zustand="testing", ziel="0.2.1")
    d = welt.neu()
    d.anfangszustand()
    welt.schreibe(version="0.2.1")
    (e,) = d.lese()
    assert e == ev.UpdateZustand("ok", "0.2.1") and not d.sperrt_sync


@pytest.mark.parametrize("kaputt", [
    {"schema_version": 1}, {"schema_version": True}, {"schema_version": "2"}, {"zustand": "kaputt"}, {"zustand": None}, {"version": "0.2"}, {"version": "0.2.1\n"},
    {"commit": "xyz"}, {"ziel": "x"}, {"ziel_commit": "1234"}, {"rueckfall": 1}, {"grund": 5}, {"grund": "x" * 301}, {"ergebnis_id": 7},
    {"fehlgeschlagen": "0.1.9"}, {"fehlgeschlagen": ["0.1"]}, {"fehlgeschlagen": ["0.1.%d" % i for i in range(21)]},
])
def test_kaputte_datei_gilt_als_nicht_vorhanden(welt, kaputt):
    welt.schreibe(**{"zustand": "testing", **kaputt})
    d = welt.neu()
    assert d.anfangszustand() == [ev.UpdateZustand("ok", "0.2.0")] and d.zustand == "ok"


@pytest.mark.parametrize("inhalt", [b"", b"{", b"[]", b"\xff", b'{"schema_version": 2}', b" " * 5000])
def test_unlesbarer_inhalt_gilt_als_nicht_vorhanden(welt, inhalt):
    (welt.upd / "update.json").write_bytes(inhalt)
    assert welt.neu().anfangszustand() == [ev.UpdateZustand("ok", "0.2.0")]


def test_symlink_wird_nicht_gelesen(welt, tmp_path):
    (tmp_path / "echt.json").write_text(json.dumps(update_json(zustand="testing")))
    (welt.upd / "update.json").symlink_to(tmp_path / "echt.json")
    assert welt.neu().anfangszustand() == [ev.UpdateZustand("ok", "0.2.0")]


def test_unbekannte_felder_werden_ignoriert(welt):
    welt.schreibe(zustand="laeuft", ziel="0.2.1", zukunft={"a": 1})
    assert welt.neu().anfangszustand()[0].zustand == "laeuft"


def test_der_dienst_schreibt_update_json_nie(welt):
    welt.schreibe(zustand="failed", ergebnis_id="e-1", grund="x", ziel="0.2.1")
    vorher = (welt.upd / "update.json").read_bytes()
    d = welt.neu()
    d.anfangszustand()
    d.melde_ergebnis()
    assert (welt.upd / "update.json").read_bytes() == vorher and sorted(p.name for p in welt.upd.iterdir()) == ["update.json"]


# --- anfrage.json ----------------------------------------------------------------------------------------------


async def test_ausloesen_legt_anfrage_an_und_startet_genau_das_kommando(welt):
    d = welt.neu()
    d.anfangszustand()
    assert await d.ausloesen(ev.UpdateStarten("b-1", "0.2.1", COMMIT)) is None
    assert welt.starts == [("sudo", "/usr/bin/systemctl", "start", "--no-block", "tobibox-update.service")]
    a = json.loads((welt.anf / "anfrage.json").read_text())
    assert a == {"schema_version": 1, "version": "0.2.1", "commit": COMMIT, "befehl_id": "b-1", "boot_id": "boot-1", "uptime_s": 8040.2}
    assert list(a)[0] == "schema_version"
    assert (welt.anf / "anfrage.json").read_text().endswith("}\n")
    assert [p.name for p in welt.anf.iterdir()] == ["anfrage.json"]  # keine Reste der temporären Datei


async def test_anfrage_wird_atomar_ersetzt_und_der_ordner_darf_nicht_lesbar_sein(welt):
    """Der Ordner ist ``root:tobibox 0730``: der Dienst darf anlegen und umbenennen, nicht listen (Ordner-``fsync`` ist nur ein Versuch)."""
    (welt.anf / "anfrage.json").write_text("alt")
    os.chmod(welt.anf, 0o300)
    try:
        d = welt.neu()
        d.anfangszustand()
        assert await d.ausloesen(ev.UpdateStarten("b-1", "0.2.1", COMMIT)) is None
        update.schreibe_pruefung(welt.anf, pruef_id="p", bestanden=True, grund=None, hart={}, weich={}, version="0.2.1")
        update.schreibe_atomar(welt.anf, "gemeldet", b"x\n")
    finally:
        os.chmod(welt.anf, 0o700)
    assert json.loads((welt.anf / "anfrage.json").read_text())["befehl_id"] == "b-1"
    assert sorted(p.name for p in welt.anf.iterdir()) == ["anfrage.json", "gemeldet", "pruefung.json"]


def test_dateien_haben_keine_rechte_fuer_andere(welt):
    update.schreibe_anfrage(welt.anf, version="0.2.1", commit=COMMIT, befehl_id="b", boot_id="x", uptime_s=1.0)
    assert stat.S_IMODE(os.stat(welt.anf / "anfrage.json").st_mode) & 0o007 == 0


async def test_simuliert_nur_journal_keine_datei_kein_kommando(welt):
    d = welt.neu(simuliert=True)
    d.anfangszustand()
    assert await d.ausloesen(ev.UpdateStarten("b-1", "0.2.1", COMMIT)) is None
    assert welt.starts == [] and list(welt.anf.iterdir()) == []


async def test_kommando_scheitert_anfrage_wird_entfernt(welt):
    welt.rc = 1
    d = welt.neu()
    d.anfangszustand()
    assert await d.ausloesen(ev.UpdateStarten("b-1", "0.2.1", COMMIT)) == update.TEXT_START
    assert list(welt.anf.iterdir()) == []


async def test_anfrage_nicht_schreibbar_ist_fehler_ohne_kommando(welt):
    welt.anf.rmdir()
    d = welt.neu()
    d.anfangszustand()
    assert await d.ausloesen(ev.UpdateStarten("b-1", "0.2.1", COMMIT)) == update.TEXT_START
    assert welt.starts == []


# --- Bedingungen in der Reihenfolge des Vertrags ------------------------------------------------------------------


async def test_zu_wenig_platz(welt):
    welt.frei = update.STAND_BEDARF_MB + update.PLATZ_RESERVE_MB - 1
    d = welt.neu()
    d.anfangszustand()
    assert await d.ausloesen(ev.UpdateStarten("b", "0.2.1", COMMIT)) == "Die Box hat zu wenig freien Platz für das Update."
    welt.frei = update.STAND_BEDARF_MB + update.PLATZ_RESERVE_MB
    assert await d.ausloesen(ev.UpdateStarten("b", "0.2.1", COMMIT)) is None


async def test_platz_wird_auf_dem_ordner_der_staende_gemessen(welt):
    gefragt = []
    d = update.UpdateDienst(
        laufende_version="0.2.0", anfrage_ordner=welt.anf, update_ordner=welt.upd, opt_ordner=welt.opt, ausgabe=welt.ereignisse.append,
        frei=lambda p: gefragt.append(p) or 9999, simuliert=True,
    )
    await d.ausloesen(ev.UpdateStarten("b", "0.2.1", COMMIT))
    assert gefragt == [welt.opt]


def test_platz_unbekannt_haelt_nicht_auf():
    assert update.frei_mb("/gibt/es/nicht") is None


@pytest.mark.parametrize("ziel", ["0.2.0", "0.1.9", "0.1.99"])
async def test_kein_downgrade_und_nicht_gleich(welt, ziel):
    d = welt.neu()
    d.anfangszustand()
    assert await d.ausloesen(ev.UpdateStarten("b", ziel, COMMIT)) == "Diese Version ist nicht neuer als die laufende."


async def test_numerischer_vergleich_zehn_ist_mehr_als_neun(welt):
    welt.schreibe(version="0.9.0")
    d = welt.neu()
    d.anfangszustand()
    assert await d.ausloesen(ev.UpdateStarten("b", "0.10.0", COMMIT)) is None


async def test_schon_fehlgeschlagene_version_wird_abgelehnt(welt):
    welt.schreibe(fehlgeschlagen=["0.2.1"])
    d = welt.neu()
    d.anfangszustand()
    assert await d.ausloesen(ev.UpdateStarten("b", "0.2.1", COMMIT)) == "Diese Version ist schon einmal fehlgeschlagen."
    assert await d.ausloesen(ev.UpdateStarten("b", "0.2.2", COMMIT)) is None


@pytest.mark.parametrize("version,commit", [("0.2.1\n", COMMIT), ("0.2", COMMIT), ("0.2.1", COMMIT[:39]), ("0.2.1", ""), ("0.2.1", COMMIT.upper())])
async def test_ungueltige_form_wird_nie_ausgefuehrt(welt, version, commit):
    d = welt.neu()
    d.anfangszustand()
    assert await d.ausloesen(ev.UpdateStarten("b", version, commit)) == "Version oder Commit des Befehls sind ungültig."
    assert welt.starts == [] and list(welt.anf.iterdir()) == []


async def test_reihenfolge_platz_vor_downgrade_vor_fehlgeschlagen(welt):
    welt.schreibe(fehlgeschlagen=["0.1.0"])
    welt.frei = 1
    d = welt.neu()
    d.anfangszustand()
    assert await d.ausloesen(ev.UpdateStarten("b", "0.1.0", COMMIT)) == update.TEXT_PLATZ
    welt.frei = 5000
    assert await d.ausloesen(ev.UpdateStarten("b", "0.1.0", COMMIT)) == update.TEXT_DOWNGRADE


@pytest.mark.parametrize("zustand", ["laeuft", "testing"])
async def test_laufendes_update_blockiert_ein_zweites(welt, zustand):
    welt.schreibe(zustand=zustand, ziel="0.2.1")
    d = welt.neu()
    d.anfangszustand()
    assert await d.ausloesen(ev.UpdateStarten("b", "0.2.2", COMMIT)) == "Es läuft schon ein Update."
    assert welt.starts == []


async def test_ausloesen_liest_update_json_frisch(welt):
    d = welt.neu()
    d.anfangszustand()
    welt.schreibe(zustand="laeuft", ziel="0.2.1")  # der Takt hat es noch nicht gesehen
    assert await d.ausloesen(ev.UpdateStarten("b", "0.2.2", COMMIT)) == "Es läuft schon ein Update."


# --- Ergebnis an HA ------------------------------------------------------------------------------------------------


def test_ergebnis_wird_einmal_je_ergebnis_id_gemeldet_auch_ueber_neustarts(welt):
    welt.schreibe(zustand="failed", ziel="0.2.1", rueckfall=True, grund="Die Prüfung ist durchgefallen: mpd.", ergebnis_id="e-1")
    welt.online = False
    d = welt.neu()
    d.anfangszustand()
    assert d.melde_ergebnis() is False and welt.meldungen == [] and not (welt.anf / "gemeldet").exists()  # offline: keine Marke
    welt.online = True
    assert d.melde_ergebnis() is True
    assert welt.meldungen == [("update", "rueckfall", "Die Prüfung ist durchgefallen: mpd.")]
    assert (welt.anf / "gemeldet").read_text() == "e-1\n"
    assert d.melde_ergebnis() is False and len(welt.meldungen) == 1  # nicht noch einmal
    d2 = welt.neu()  # Neustart des Dienstes
    d2.anfangszustand()
    assert d2.melde_ergebnis() is False and len(welt.meldungen) == 1


def test_neue_ergebnis_id_wird_wieder_gemeldet_und_failed_vor_dem_umlegen_hat_den_anderen_code(welt):
    welt.schreibe(zustand="failed", ziel="0.2.1", rueckfall=False, grund="Zu wenig Platz.", ergebnis_id="e-1")
    d = welt.neu()
    d.anfangszustand()
    d.melde_ergebnis()
    welt.schreibe(zustand="failed", ziel="0.2.2", rueckfall=True, grund=None, ergebnis_id="e-2")
    d.lese()
    d.melde_ergebnis()
    assert welt.meldungen == [("update", "update_fehlgeschlagen", "Zu wenig Platz."), ("update", "rueckfall", "Zurück auf den vorigen Stand.")]


@pytest.mark.parametrize("zustand", ["ok", "laeuft", "testing", "zurueck"])
def test_nur_failed_wird_gemeldet(welt, zustand):
    welt.schreibe(zustand=zustand, ergebnis_id="e-1", ziel="0.2.1")
    d = welt.neu()
    d.anfangszustand()
    assert d.melde_ergebnis() is False and welt.meldungen == []


def test_failed_ohne_ergebnis_id_wird_nicht_gemeldet(welt):
    welt.schreibe(zustand="failed", ergebnis_id=None, grund="x", ziel="0.2.1")
    d = welt.neu()
    d.anfangszustand()
    assert d.melde_ergebnis() is False


def test_takt_gibt_ereignisse_und_meldet(welt):
    d = welt.neu()
    d.anfangszustand()
    welt.schreibe(zustand="failed", ziel="0.2.1", grund="g", ergebnis_id="e-9")
    d.takt()
    assert [type(e) for e in welt.ereignisse] == [ev.UpdateZustand] and welt.meldungen == [("update", "update_fehlgeschlagen", "g")]


def test_takt_faengt_fehler_ab(welt):
    d = welt.neu()
    d.lese = lambda: 1 / 0  # type: ignore[method-assign]
    d.takt()  # darf nicht werfen


def test_system_uptime_ist_eine_zahl():
    assert update.system_uptime_s() > 0
