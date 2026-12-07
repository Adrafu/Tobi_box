"""Messskript F4 (``tools/messung_f4.py``): Dateiauswahl aus einer ``--list-only``-Ausgabe. Kein rsync, kein Netz."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

from tobibox.auswahl import parse_list_only

_SPEC = importlib.util.spec_from_file_location("messung_f4", Path(__file__).resolve().parents[2] / "tools" / "messung_f4.py")
f4 = importlib.util.module_from_spec(_SPEC)
sys.modules["messung_f4"] = f4  # dataclass braucht den Modulnamen
_SPEC.loader.exec_module(f4)

KOPF = "drwxr-xr-x          4,096 2025/11/02 10:00:00 {}"
DATEI = "-rw-r--r--     {:>10} 2025/11/02 10:00:00 {}"


def liste(*eintraege: tuple[str, int]) -> dict[str, int]:
    zeilen = [DATEI.format(f"{b:,}", p) for p, b in eintraege]
    return dict(parse_list_only(zeilen).dateien)


def test_waehlt_aus_der_serie():
    d = liste(
        ("alpha/serie.json", 900), ("alpha/folge1/001.mp3", 2_100_000), ("alpha/folge1/002.mp3", 5_300_000),
        ("alpha/folge1/info.txt", 300), ("alpha/folge1/cover.jpg", 80_000), ("alpha/folge1/003.mp3", 9_000_000),
    )
    a = f4.waehle_dateien(d, "alpha")
    assert a.klein[0] == "alpha/serie.json" and len(a.klein) == 3
    assert set(a.klein) == {"alpha/serie.json", "alpha/folge1/info.txt", "alpha/folge1/cover.jpg"}
    assert a.mittel == "alpha/folge1/001.mp3"
    assert a.gross == "alpha/folge1/002.mp3"
    assert a.fehlt == []


def test_grenzen_und_nächster_zum_zielwert():
    d = liste(
        ("s/serie.json", 500), ("s/a.mp3", 1_400_000), ("s/b.mp3", 3_100_000),  # beide ausserhalb 1,5 bis 3 MB
        ("s/c.mp3", 1_600_000), ("s/d.mp3", 2_050_000), ("s/e.mp3", 3_900_000), ("s/f.mp3", 7_100_000), ("s/g.mp3", 6_900_000),
        ("s/x.json", 99_999), ("s/y.json", 100_000), ("s/z.json", 0),  # 100 KB zählt nicht mehr als klein, leer auch nicht
    )
    a = f4.waehle_dateien(d, "s")
    assert a.mittel == "s/d.mp3"
    assert a.gross == "s/g.mp3"
    assert a.klein == ["s/serie.json", "s/x.json"] and a.fehlt == ["kleine Dateien (2 von 3)"]


def test_weitere_serien_ergaenzen_was_fehlt():
    nur_serie = liste(("alpha/serie.json", 900), ("alpha/t.mp3", 1_000_000))
    a = f4.waehle_dateien(nur_serie, "alpha")
    assert a.klein == ["alpha/serie.json"] and a.mittel is None and a.gross is None
    alles = liste(
        ("alpha/serie.json", 900), ("alpha/t.mp3", 1_000_000),
        ("beta/serie.json", 700), ("gamma/serie.json", 800), ("gamma/teil/1.mp3", 2_000_000), ("beta/teil/1.mp3", 4_800_000),
    )
    a = f4.waehle_dateien(alles, "alpha", a)
    assert a.klein == ["alpha/serie.json", "beta/serie.json", "gamma/serie.json"]
    assert (a.mittel, a.gross) == ("gamma/teil/1.mp3", "beta/teil/1.mp3") and a.fehlt == []


def test_nichts_doppelt_und_nur_audio_gross():
    d = liste(("s/serie.json", 10), ("s/a.json", 20), ("s/b.json", 30), ("s/big.bin", 2_000_000), ("s/m.mp3", 2_000_000), ("s/n.mp3", 5_000_000))
    a = f4.waehle_dateien(d, "s")
    alle = [*a.klein, a.mittel, a.gross]
    assert len(set(alle)) == 5 and "s/big.bin" not in alle


def test_erste_serie_und_filterzeilen():
    d = liste(("zeta/serie.json", 1), ("alpha/x.mp3", 1), ("beta/serie.json", 1), ("beta/f/serie.json", 1))
    assert f4.erste_serie(d) == "beta"
    assert f4.erste_serie({"a/b.mp3": 1}) is None
    z = f4.filter_zeilen(["beta/serie.json", "beta/f[1]/a*.mp3"])
    assert z == ["+ /beta/", "+ /beta/serie.json", "+ /beta/f\\[1]/", "+ /beta/f\\[1]/a\\*.mp3"]
