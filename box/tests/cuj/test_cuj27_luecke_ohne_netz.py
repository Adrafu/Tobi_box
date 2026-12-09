"""CUJ 27 (Lücke ohne Netz, ``docs/designs/luecke-ohne-netz.md``, aus P1A-B2): Netz weg mitten in einer Folge.

* **Given**: Eine Folge mit drei Tracks (je 5 s) liegt auf dem NAS; auf der Box sind Track 1 und 3 da, Track 2 fehlt noch (Holen lief, das Netz ist weg).
* **When**: Der Tobie spielt Track 1 bis zum Ende.
* **Then**: Die Box hält an der Lücke (Zeiger auf Track 2, nichts spielt über die Lücke), nach der stillen Frist sagt sie einmal „Hier geht es gleich weiter“
  (Ton ``luecke``) und wartet still; Abheben und Auflegen dazwischen bringen sie an dieselbe Stelle zurück. Kommt das Netz wieder und der Track an,
  spielt sie von selbst an der richtigen Stelle weiter (Track 2, nicht 3). Im stillen Warten läuft keine Hörzeit auf.
"""

from __future__ import annotations

import pytest
from conftest import CujBox
from fixtures import audio

from tobibox import events as ev
from tobibox import session

SERIE = "9c1e07b2d485"
UID = "04a1b2d0"
T = ("f1/01.wav", "f1/02.wav", "f1/03.wav")


def aufbau(medien):
    (medien / "reihe").mkdir(parents=True, exist_ok=True)
    audio.schreibe_serie_json(medien / "reihe", SERIE, "Reihe", ["f1"])
    audio.erzeuge_folge_ordner(medien / "reihe", "f1", ["01.wav", "02.wav", "03.wav"], dauer_s=5.0)


def serie(fehlt: bool) -> ev.Serie:
    return ev.Serie(
        SERIE, "Reihe", "normal", "reihe", ("f1",), {"f1": T}, dauern={"f1": (5.0, None if fehlt else 5.0, 5.0)}, soll=("f1",),
        fehlende_tracks={"f1": frozenset({T[1]})} if fehlt else {},
    )


@pytest.fixture
def box(tmp_path):
    b = CujBox(tmp_path, {UID: ev.Zuordnung("serie", SERIE)}, aufbau)
    b.sende(ev.BibliothekGeladen((serie(True),)))
    return b


def toene(box, ab=0):
    return [b.ton for b in box.befehle(ev.TonSpielen, ab)]


def bis_zur_luecke(box):
    box.auflege(UID)
    box.laufe(5.5)
    assert box.modus == "beendet" and session.wartet_medien(box.kern.session) is False


def test_netz_weg_an_der_luecke_still_warten_dann_von_selbst_weiter(box):
    box.auflege(UID)
    box.laufe(5.5)
    s = box.kern.session
    assert (box.modus, s.datei, s.track, s.medien_ziel is not None, box.player.spielt) == ("beendet", "f1", 1, True, False)
    # ohne Netz lehnt ``idle`` die Anfrage sofort ab (``ZielHolen(ende, netz_weg)``): gleich ins stille Warten, ohne stille Frist
    assert "holen" not in toene(box) and toene(box).count("luecke") == 1 and box.kern.session.luecke_still
    # 15 Minuten ohne Netz: die Box bleibt an der Lücke, der Zeiger auch
    box.laufe(15 * 60.0)
    assert box.modus == "beendet" and box.kern.session.luecke_still and toene(box).count("luecke") == 1
    # das Netz kommt zurück, der Track ist da: weiter an Track 2
    n = len(box.log)
    box.sende(ev.BibliothekGeladen((serie(False),)))
    (b,) = box.befehle(ev.Abspielen, n)
    assert (b.datei, b.track) == ("f1", 1) and box.modus == "spielt" and not box.kern.session.luecke_still
    assert toene(box, n) == []  # ohne Ton


def test_abheben_und_auflegen_zwischendurch_bringt_dieselbe_stelle_mit_neuer_ansage(box):
    bis_zur_luecke(box)
    box.laufe(session.STILLE_S + 1.0)
    box.hebe_ab()
    box.laufe(180.0)  # 3 Minuten ohne Netz
    n = len(box.log)
    box.auflege(UID, "v2")
    assert box.befehle(ev.Abspielen, n) == [] and (box.modus, box.kern.session.track) == ("beendet", 1)
    box.laufe(session.STILLE_S + 1.0)
    assert toene(box, n).count("luecke") == 1
    box.sende(ev.BibliothekGeladen((serie(False),)))
    assert box.modus == "spielt" and box.player.track == 1


def test_im_stillen_warten_laeuft_keine_hoerzeit_auf(box):
    """GH-15: ``gehoert`` zählt nur Positionszuwachs bei ``spielt``; im stillen Warten kommt keine solche Meldung und nichts spielt."""
    bis_zur_luecke(box)
    box.laufe(session.STILLE_S + 1.0)
    n = len(box.log)
    box.laufe(300.0)
    assert not box.befehle(ev.Abspielen, n) and not box.player.spielt
    assert box.kern.session.luecke_still and session.still_info(box.kern.session)[0] == "luecke"
