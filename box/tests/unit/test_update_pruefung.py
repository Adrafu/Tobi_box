"""``updatepruefung.py``: harte und weiche Punkte der Update-Prüfung (Design 5.6), mit Wiederholung bis zur Frist."""

from __future__ import annotations

import json
import stat

import pytest

from tobibox import updatepruefung as up


class Uhr:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t

    async def schlafe(self, s):
        self.t += s


def punkte(**w):
    d = {k: (lambda: True) for k in up.HART}
    d.update(w)
    return d


WEICH_OK = {k: (lambda: True) for k in up.WEICH}


async def lauf(hart, weich=None, **kw):
    u = Uhr()
    return await up.pruefe(hart, weich or WEICH_OK, mono=u, schlafe=u.schlafe, **kw)


async def test_alles_bestanden():
    e = await lauf(punkte())
    assert e == up.Ergebnis(True, None, {"mpd": True, "leser": True, "zustandsdateien": True, "toene": True}, {"mqtt": True, "netz": True, "werkzeuge": True})


async def test_kein_leser_angesteckt_ist_nicht_geprueft_und_besteht():
    e = await lauf(punkte(leser=lambda: None))
    assert e.bestanden and e.hart["leser"] is None


async def test_erster_durchgefallener_harter_punkt_ist_der_grund():
    e = await lauf(punkte(zustandsdateien=lambda: False, toene=lambda: False), frist_s=10)
    assert not e.bestanden and e.grund == "zustandsdateien" and e.hart["toene"] is False and e.hart["mpd"] is True


async def test_weiche_punkte_aendern_bestanden_nicht():
    e = await lauf(punkte(), {"mqtt": lambda: False, "netz": lambda: False, "werkzeuge": lambda: False})
    assert e.bestanden and e.weich == {"mqtt": False, "netz": False, "werkzeuge": False}


async def test_hello_kommt_spaeter_die_pruefung_wartet_statt_sofort_durchzufallen():
    zaehler = {"n": 0}

    def leser():
        zaehler["n"] += 1
        return zaehler["n"] >= 4  # erst nach drei Wiederholungen da

    e = await lauf(punkte(leser=leser))
    assert e.bestanden and zaehler["n"] == 4


async def test_mpd_async_und_spaet():
    n = {"n": 0}

    async def mpd():
        n["n"] += 1
        return n["n"] > 2

    e = await lauf(punkte(mpd=mpd))
    assert e.bestanden


async def test_nach_der_frist_fallen_die_fehlenden_punkte_durch():
    u = Uhr()
    e = await up.pruefe(punkte(leser=lambda: False), WEICH_OK, frist_s=20, takt_s=2, mono=u, schlafe=u.schlafe)
    assert not e.bestanden and e.grund == "leser" and 20 <= u.t <= 22


async def test_ein_punkt_der_wirft_gilt_als_durchgefallen():
    def kaputt():
        raise RuntimeError("x")

    e = await lauf(punkte(mpd=kaputt), frist_s=4)
    assert not e.bestanden and e.grund == "mpd"
    e = await lauf(punkte(), {**WEICH_OK, "mqtt": kaputt})
    assert e.bestanden and e.weich["mqtt"] is False


# --- Zustandsdateien -----------------------------------------------------------------------------------------


def test_zustandsdateien_gueltig_und_leer(tmp_path):
    assert up.pruefe_zustandsdateien(tmp_path)
    (tmp_path / "config.json").write_text(json.dumps({"a": 1}))
    (tmp_path / "resume.json").write_text("{}")
    (tmp_path / "notiz.txt").write_text("kein json, egal")
    assert up.pruefe_zustandsdateien(tmp_path)


def test_zustandsdateien_kaputt_oder_ordner_fehlt(tmp_path):
    (tmp_path / "config.json").write_text("{kaputt")
    assert not up.pruefe_zustandsdateien(tmp_path)
    assert not up.pruefe_zustandsdateien(tmp_path / "nein")


def test_zustandsdatei_kaputt_aber_sicherung_ok_gilt(tmp_path):
    (tmp_path / "config.json").write_text("{kaputt")
    (tmp_path / "config.json.bak").write_text("{}")
    assert up.pruefe_zustandsdateien(tmp_path)


def test_zustandsdatei_nicht_lesbar(tmp_path):
    p = tmp_path / "resume.json"
    p.write_text("{}")
    p.chmod(0)
    try:
        import os

        if os.geteuid() == 0:
            pytest.skip("root liest alles")
        assert not up.pruefe_zustandsdateien(tmp_path)
    finally:
        p.chmod(stat.S_IRUSR | stat.S_IWUSR)


# --- Töne ------------------------------------------------------------------------------------------------------


def wav(p, kopf=b"RIFF"):
    p.write_bytes(kopf + b"\x00" * 40)


def test_toene_lesbar(tmp_path):
    wav(tmp_path / "hinweis.wav")
    wav(tmp_path / "start.wav")
    wav(tmp_path / "luecke.wav")
    assert up.pruefe_toene(tmp_path)


@pytest.mark.parametrize("fehlt", ["hinweis.wav", "start.wav"])
def test_toene_pflichtton_fehlt(tmp_path, fehlt):
    for n in ("hinweis.wav", "start.wav"):
        wav(tmp_path / n)
    (tmp_path / fehlt).unlink()
    assert not up.pruefe_toene(tmp_path)


def test_toene_kein_ordner_und_halbe_datei(tmp_path):
    assert not up.pruefe_toene(None) and not up.pruefe_toene(tmp_path / "nein")
    wav(tmp_path / "hinweis.wav")
    wav(tmp_path / "start.wav")
    wav(tmp_path / "kaputt.wav", kopf=b"XXXX")
    assert not up.pruefe_toene(tmp_path)


# --- Werkzeuge --------------------------------------------------------------------------------------------------


async def test_werkzeuge_heil(tmp_path):
    (tmp_path / "update.sh").write_text("#!/bin/bash\necho ok\n")
    w = tmp_path / "update-waechter"
    w.write_text("#!/bin/sh\n[ \"$1\" = --trocken ] && exit 0\nexit 3\n")
    w.chmod(0o755)
    assert await up.pruefe_werkzeuge(tmp_path)


async def test_werkzeuge_kaputt_oder_fehlen(tmp_path):
    assert not await up.pruefe_werkzeuge(tmp_path)
    (tmp_path / "update.sh").write_text("if then\n")  # Syntaxfehler
    w = tmp_path / "update-waechter"
    w.write_text("#!/bin/sh\nexit 0\n")
    w.chmod(0o755)
    assert not await up.pruefe_werkzeuge(tmp_path)
    (tmp_path / "update.sh").write_text("echo ok\n")
    w.write_text("#!/bin/sh\nexit 1\n")
    assert not await up.pruefe_werkzeuge(tmp_path)
