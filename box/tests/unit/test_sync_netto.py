"""S3-B6 (08.12.): ``nötig`` beim Platzprüfen ist der echte Bedarf, nicht die Bruttosumme der zu übertragenden Dateien.

Eine Datei, die lokal schon liegt, ersetzt rsync über eine Temp-Kopie: sie braucht ihren Zuwachs (nie unter 0), dazu einmal die größte solche Datei.
Neue Dateien zählen voll. Echter rsync-Daemon wie ``test_sync_auswahl``; ``frei`` wird fest vorgegeben (nach der ersten Frage des Plans)."""

from __future__ import annotations

import shutil

import pytest
from sync_helfer import rsync_daemon, schreibe  # noqa: F401  (Fixture)
from test_sync_auswahl import E, baue, fertig, lauf
from test_sync_ziel import baue as baue_ziel
from test_sync_ziel import lauf as lauf_ziel
from test_sync_ziel import reihe, ziel_von

from tobibox import sync as s

pytestmark = pytest.mark.skipif(shutil.which("rsync") is None, reason="rsync nicht installiert")


@pytest.fixture(autouse=True)
def ohne_toleranz(monkeypatch):
    monkeypatch.setattr(s, "platz_toleranz", lambda n: 0)
    monkeypatch.setattr(s, "MIN_MEDIEN_BYTES", 1)


def fest_frei(sy, frei):
    """Die erste Frage (Plan) sieht viel Platz, jede weitere genau ``frei``."""
    n = {"n": 0}

    def f(p):
        n["n"] += 1
        return 10**9 if n["n"] <= 1 else frei

    sy._freier_platz_gegeben = f


def ersetzen(d, ordner, groessen_lokal, groessen_neu):
    """Lokal liegen Dateien in den Größen ``groessen_lokal``, auf dem NAS dieselben Namen in ``groessen_neu`` (Namen mit Leerzeichen)."""
    for i, (alt, neu) in enumerate(zip(groessen_lokal, groessen_neu), 1):
        schreibe(d.box / ordner / f"f {i}.mp3", b"a" * alt)
    for i, (alt, neu) in enumerate(zip(groessen_lokal, groessen_neu), 1):
        schreibe(d.quelle / ordner / f"f {i}.mp3", b"n" * neu)


# --- Parser und Rechnung -----------------------------------------------------------------------------------


def test_lies_trockenlauf_trennt_namen_mit_leerzeichen_und_ignoriert_den_rest():
    aus = [
        "*deleting   weg ein.txt\t0",
        "cd+++++++++ ordner/\t4096",
        ">f+++++++++ ordner/a b  c.mp3\t1234",
        ">f.st...... x\ty.mp3\t99",
        ".f..t...... nur-zeit.mp3\t77",
        "cL+++++++++ link\t5",
        "Total transferred file size: 1,333 bytes",
    ]
    zeilen, dateien, brutto = s.lies_trockenlauf(aus)
    assert dateien == [("ordner/a b  c.mp3", 1234), ("x\ty.mp3", 99)]
    assert brutto == 1333
    assert zeilen[0] == "*deleting   weg ein.txt" and s._LOESCHEN.match(zeilen[0]).group(1) == "weg ein.txt"


def test_rechne_netto_neu_voll_kleiner_null_groesste_einmal(tmp_path):
    schreibe(tmp_path / "a", b"x" * 1000)
    schreibe(tmp_path / "b", b"x" * 500)
    schreibe(tmp_path / "ordner")  # ein Ordner mit dem Namen: kein reguläres File
    (tmp_path / "ordner").unlink()
    (tmp_path / "ordner").mkdir()
    # a wird größer (+10), b kleiner (0), c ist neu (voll), ordner ist keine Datei (voll); größte ersetzte Datei: a mit 1010
    n = s.rechne_netto(tmp_path, [("a", 1010), ("b", 400), ("c", 300), ("ordner", 50)])
    assert n == 10 + 0 + 300 + 50 + 1010
    assert s.rechne_netto(tmp_path, [("b", 400)]) == 400  # nie negativ: Zuwachs 0, nur die Temp-Kopie
    assert s.rechne_netto(tmp_path, [("neu", 700)]) == 700  # nichts ersetzt: keine Temp-Kopie
    assert s.rechne_netto(tmp_path, []) == 0


# --- Spiegel- und Auswahl-Lauf ----------------------------------------------------------------------------


async def test_fast_alle_geaendert_wenig_zuwachs_kein_abbruch_trotz_grosser_bruttosumme(rsync_daemon):
    d = rsync_daemon
    ersetzen(d, "serie", [1000] * 20, [1010] * 20)  # brutto 20200, netto 20 * 10 + 1010 = 1210
    sy, aus, _ = baue(d, [E("serie")], kap=10**9)
    fest_frei(sy, 1500)  # brutto 20200 > frei: früher kein_platz
    await lauf(sy)
    f = fertig(aus)
    assert f.neu == 20
    assert all((d.box / "serie" / f"f {i}.mp3").stat().st_size == 1010 for i in range(1, 21))


async def test_neue_dateien_zaehlen_voll(rsync_daemon):
    d = rsync_daemon
    for i in range(5):
        schreibe(d.quelle / "neu" / f"n {i}.mp3", b"n" * 1000)
    sy, aus, _ = baue(d, [E("neu")], kap=10**9)
    fest_frei(sy, 4999)
    await lauf(sy)
    assert aus.abbruch() == "kein_platz" and not (d.box / "neu").exists()
    sy, aus, _ = baue(d, [E("neu")], kap=10**9)
    fest_frei(sy, 5000)
    await lauf(sy)
    assert fertig(aus).neu == 5


async def test_groesste_ersetzte_datei_kommt_einmal_dazu(rsync_daemon):
    d = rsync_daemon
    ersetzen(d, "serie", [1000, 2990], [1010, 3000])  # Zuwachs 10 + 10, größte ersetzte Datei 3000: nötig 3020
    sy, aus, _ = baue(d, [E("serie")], kap=10**9)
    fest_frei(sy, 3019)
    await lauf(sy)
    assert aus.abbruch() == "kein_platz"
    assert (d.box / "serie" / "f 1.mp3").stat().st_size == 1000  # nichts geholt
    sy, aus, _ = baue(d, [E("serie")], kap=10**9)
    fest_frei(sy, 3020)
    await lauf(sy)
    assert fertig(aus).neu == 2


async def test_datei_wird_kleiner_zaehlt_null_zuwachs(rsync_daemon):
    d = rsync_daemon
    ersetzen(d, "serie", [1000], [500])  # Zuwachs 0 (nicht −500), nur die Temp-Kopie: nötig 500
    sy, aus, _ = baue(d, [E("serie")], kap=10**9)
    fest_frei(sy, 500)
    await lauf(sy)
    assert fertig(aus).neu == 1


async def test_echter_platzmangel_bricht_weiter_ab_und_journal_nennt_brutto(rsync_daemon, monkeypatch):
    d = rsync_daemon
    ersetzen(d, "serie", [1000] * 3, [4000] * 3)  # Zuwachs 9000 + 4000 Temp-Kopie = 13000, brutto 12000
    sy, aus, _ = baue(d, [E("serie")], kap=10**9)
    fest_frei(sy, 12999)
    meldungen = []
    orig = s._Abbruch.__init__

    def merke(self, grund, detail=""):
        meldungen.append((grund, detail))
        orig(self, grund, detail)

    monkeypatch.setattr(s._Abbruch, "__init__", merke)
    await lauf(sy)
    assert aus.abbruch() == "kein_platz"
    assert meldungen[0][0] == "kein_platz" and "13000 Bytes nötig (brutto 12000)" in meldungen[0][1]
    assert (d.box / "serie" / "f 1.mp3").stat().st_size == 1000


# --- Ziel-Schritt -----------------------------------------------------------------------------------------


def test_pruefe_dateien_zuwachs_und_groesste_ersetzte(tmp_path):
    sy = s.Sync(s.SyncKonfig(host="h"), tmp_path / "m", ausgabe=lambda e: None)
    schreibe(tmp_path / "m" / "a", b"x" * 100)
    schreibe(tmp_path / "m" / "b", b"x" * 200)
    schreibe(tmp_path / "m" / "g", b"x" * 50)
    # a +10, b kleiner (0), g gleich (nichts), c neu voll; größte ersetzte: a (110) -> 10 + 0 + 300 + 200
    assert sy._pruefe_dateien([("a", 110), ("b", 150), ("g", 50), ("c", 300)]) == (10 + 300 + 150, False)
    assert sy._pruefe_dateien([("g", 50)]) == (0, True)


async def test_ziel_schritt_rechnet_mit_zuwachs(rsync_daemon):
    d = rsync_daemon
    reihe(d, folgen=("f1",), tracks=3, groesse=100)
    sj = (d.quelle / "reihe" / "serie.json").read_bytes()
    schreibe(d.box / "reihe" / "serie.json", sj)  # gleich groß
    for i in (1, 2, 3):
        schreibe(d.box / "reihe" / "f1" / f"{i:02d}.mp3", b"a" * 90)  # lokal 90, auf dem NAS 100
    belegt = len(sj) + 270
    # Bedarf je Schritt: Zuwachs 10 je Datei plus Temp-Kopie 100; knapp darunter: kein_platz, mit Reserve nicht
    w = baue_ziel(d, [E("reihe")], fertig=True, kap=belegt + 100)
    await lauf_ziel(w, ziel=ziel_von(lz_folge="f1"))
    assert [g for _z, g in w.enden] == ["kein_platz"]
    w = baue_ziel(d, [E("reihe")], fertig=True, kap=belegt + 10_000)
    await lauf_ziel(w, ziel=ziel_von(lz_folge="f1"))
    assert [g for _z, g in w.enden] == [None]
    assert all((d.box / "reihe" / "f1" / f"{i:02d}.mp3").stat().st_size == 100 for i in (1, 2, 3))


# --- Umlaute unter C-Locale (systemd) ---------------------------------------------------------------------


async def test_umlaut_im_namen_unter_c_locale_zaehlt_nur_zuwachs(rsync_daemon):
    """Ohne ``-8`` maskiert rsync den Namen als ``\\#303\\#244``: ``os.stat`` scheitert, die Datei zählte voll."""
    d = rsync_daemon
    umgebung = {k: v for k, v in __import__("os").environ.items() if not k.startswith("LC_") and k != "LANG"}
    umgebung["LC_ALL"] = "C"
    for i in (1, 2):
        schreibe(d.box / "Städte" / f"Pferdeflüsterer {i}.mp3", b"a" * 1000)
        schreibe(d.quelle / "Städte" / f"Pferdeflüsterer {i}.mp3", b"n" * 1010)
    sy, aus, _ = baue(d, [E("Städte")], kap=10**9, umgebung=umgebung)
    gesehen = []
    echt = sy._rsync_lauf

    async def spion(cmd, **kw):
        gesehen.append(cmd)
        return await echt(cmd, **kw)

    sy._rsync_lauf = spion
    fest_frei(sy, 1030)  # Zuwachs 20 + Temp-Kopie 1010; voll gezählt wären es 2020
    await lauf(sy)
    assert fertig(aus).neu == 2
    assert all("-8" in c for c in gesehen if "--dry-run" in c) and any("--dry-run" in c for c in gesehen)  # macOS maskiert unter C nicht, Linux schon
    # Spiegel-Lauf (ohne Auswahl) ebenso, und die Löschzeile trägt den echten Namen
    for i in range(3, 9):  # genug Dateien, damit der Schutz (höchstens 20 % Löschungen) nicht greift
        schreibe(d.quelle / "Städte" / f"Pferdeflüsterer {i}.mp3", b"n" * 10)
        schreibe(d.box / "Städte" / f"Pferdeflüsterer {i}.mp3", b"n" * 10)
    schreibe(d.box / "Städte" / "weg ü.mp3", b"x")
    sy, aus, _ = baue(d, None, umgebung=umgebung)
    gesehen.clear()
    echt = sy._rsync_lauf
    sy._rsync_lauf = spion
    await lauf(sy)
    assert any("--dry-run" in c and "-8" in c for c in gesehen)
    assert not (d.box / "Städte" / "weg ü.mp3").exists()
