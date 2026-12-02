"""``ladeschutz.py``: Soll, Datei ``var/vorgaben.json``, Schätzung „lädt“, Notregel (Design ``akku-ladeschutz.md`` 4.2, 4.5, 4.6, 9)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tobibox import ladeschutz as lm
from tobibox import store
from tobibox.ladeschutz import (
    BIS_MAX_VORAUS_S, LADEN_VERGLEICH_VOR_S, NOTREGEL_ENDE_PROZENT, NOTREGEL_PROZENT, STROM_AUSFALL_VERWERFEN_S, Ladeschutz,
)

FIXTURE = Path(__file__).resolve().parent.parent / "fixtures" / "mitschrieb_box1_10s.csv"
JETZT = 1_764_700_000.0  # Wanduhr der Tests (Unix-Sekunden)


class Uhr:
    def __init__(self, wall: float = JETZT, ok: bool = True) -> None:
        self.wall, self.ok = wall, ok

    def __call__(self) -> tuple[float, bool]:
        return self.wall, self.ok


def nutz(soll: str = "an", bis=None, v=1, **zusatz) -> bytes:
    inner: dict = {"soll": soll}
    if bis is not None:
        inner["bis"] = bis
    return json.dumps({"v": v, "ladeschutz": inner, **zusatz}).encode()


@pytest.fixture
def uhr() -> Uhr:
    return Uhr()


@pytest.fixture
def ls(tmp_path, uhr) -> Ladeschutz:
    return Ladeschutz(tmp_path / "vorgaben.json", zeit=uhr)


# --- Soll (4.2) -----------------------------------------------------------------------------------------------------------


def test_ohne_nachricht_und_ohne_datei_gilt_an(ls, uhr):
    assert ls.schutz_soll(uhr.wall, True) is True
    assert ls.status() == {"soll": "an", "bis": None, "abgelaufen": False, "an": True, "ist": None, "notregel": False}
    assert not (ls.pfad).exists()  # nichts zu schreiben, solange sich nichts ändert


def test_soll_aus_und_wieder_an(ls, uhr):
    assert ls.nachricht(nutz("aus")) is True
    assert ls.schutz_soll(uhr.wall, True) is False
    assert ls.status()["soll"] == "aus" and ls.status()["bis"] is None
    assert ls.nachricht(nutz("an")) is True
    assert ls.schutz_soll(uhr.wall, True) is True


def test_bis_bei_an_und_aus_wird_ignoriert(ls):
    assert ls.nachricht(nutz("aus", bis=123)) is True
    assert ls.status()["bis"] is None
    assert json.loads(ls.pfad.read_text())["ladeschutz"] == {"soll": "aus"}


def test_aus_bis_schutz_aus_bis_zum_zeitpunkt_dann_an(ls, uhr):
    bis = int(uhr.wall) + 3600
    assert ls.nachricht(nutz("aus_bis", bis)) is True
    assert ls.schutz_soll(uhr.wall, True) is False
    st = ls.status()
    assert (st["soll"], st["bis"], st["abgelaufen"], st["an"]) == ("aus_bis", bis, False, False)
    uhr.wall = bis - 1
    assert ls.schutz_soll(uhr.wall, True) is False
    uhr.wall = bis  # jetzt >= bis und die Uhr ist sicher
    assert ls.schutz_soll(uhr.wall, True) is True
    st = ls.status()
    assert (st["soll"], st["bis"], st["abgelaufen"], st["an"]) == ("an", None, True, True)  # G8: bis ist ``null``, nicht ausgelassen


def test_aus_bis_bei_unsicherer_uhr_bleibt_aus_auch_nach_bis(ls, uhr):
    bis = int(uhr.wall) + 60
    ls.nachricht(nutz("aus_bis", bis))
    uhr.wall, uhr.ok = bis + 10_000, False
    assert ls.schutz_soll(uhr.wall, False) is False
    st = ls.status()
    assert (st["soll"], st["bis"], st["abgelaufen"]) == ("aus_bis", bis, False)


def test_aus_bis_schon_abgelaufen_gilt_gleich_als_an_und_abgelaufen(ls, uhr):
    assert ls.nachricht(nutz("aus_bis", int(uhr.wall) - 5)) is True
    st = ls.status()
    assert (st["soll"], st["bis"], st["abgelaufen"], st["an"]) == ("an", None, True, True)


def test_bis_hoechstens_48_stunden_voraus(ls, uhr):
    assert ls.nachricht(nutz("aus_bis", int(uhr.wall) + BIS_MAX_VORAUS_S + 1)) is False
    assert ls.status()["soll"] == "an"  # alter Stand bleibt
    assert ls.nachricht(nutz("aus_bis", int(uhr.wall) + BIS_MAX_VORAUS_S)) is True


def test_bis_zu_weit_wird_bei_unsicherer_uhr_nicht_geprueft(ls, uhr):
    uhr.ok = False
    assert ls.nachricht(nutz("aus_bis", int(uhr.wall) + 10 * BIS_MAX_VORAUS_S)) is True


@pytest.mark.parametrize(
    "bis", [True, 1.5, 1_764_700_100.0, "1764700100", None, [1], {"a": 1}],
    ids=["bool", "komma", "float_ohne_rest", "text", "fehlt", "liste", "objekt"],
)
def test_bis_muss_eine_ganze_zahl_sein(ls, bis):
    d = {"v": 1, "ladeschutz": {"soll": "aus_bis"}}
    if bis is not None:
        d["ladeschutz"]["bis"] = bis
    assert ls.nachricht(json.dumps(d)) is False
    assert ls.status()["soll"] == "an"


@pytest.mark.parametrize(
    "roh",
    [
        b"{kaputt",
        b"[]",
        b'"an"',
        b"{}",
        json.dumps({"ladeschutz": {"soll": "an"}}).encode(),  # v fehlt
        json.dumps({"v": 2, "ladeschutz": {"soll": "an"}}).encode(),
        json.dumps({"v": True, "ladeschutz": {"soll": "an"}}).encode(),
        json.dumps({"v": 1}).encode(),
        json.dumps({"v": 1, "ladeschutz": {"soll": "vielleicht"}}).encode(),
        json.dumps({"v": 1, "ladeschutz": "an"}).encode(),
        b"\xff\xfe",
        b"x" * (lm.MAX_NUTZLAST + 1),
    ],
)
def test_ungueltige_nachricht_wird_verworfen_alter_stand_bleibt(ls, roh):
    ls.nachricht(nutz("aus"))
    assert ls.nachricht(roh) is False
    assert ls.status()["soll"] == "aus"


def test_ungueltig_schreibt_eine_warnung_ins_protokoll(ls, monkeypatch):
    zeilen = []
    monkeypatch.setattr(lm, "logge", lambda *a, **k: zeilen.append((a, k)))
    ls.nachricht(b"{kaputt")
    assert [a[1:4] for a, _ in zeilen] == [("WARNING", "vorgaben", "ungueltig")]


@pytest.mark.parametrize("leer", [b"", b"  \n", None, ""])
def test_leere_nutzlast_aendert_nichts(ls, leer):
    ls.nachricht(nutz("aus"))
    assert ls.nachricht(leer) is False
    assert ls.status()["soll"] == "aus"


def test_unbekannte_felder_werden_ignoriert(ls):
    d = json.dumps({"v": 1, "neu": [1], "ladeschutz": {"soll": "aus", "extra": True}})
    assert ls.nachricht(d) is True and ls.status()["soll"] == "aus"


def test_nachricht_gibt_nur_bei_aenderung_true_und_schreibt_dann_nur_einmal(ls, monkeypatch):
    schreibungen = []
    echt = lm.schreibe_atomar
    monkeypatch.setattr(lm, "schreibe_atomar", lambda p, i: (schreibungen.append(i), echt(p, i))[1])
    assert ls.nachricht(nutz("aus")) is True
    assert ls.nachricht(nutz("aus")) is False  # gleicher Inhalt: nichts schreiben (1.7)
    assert ls.nachricht(nutz("aus", bis=99)) is False  # bis bei ``aus`` zählt nicht
    assert len(schreibungen) == 1
    assert ls.nachricht(nutz("an")) is True
    assert len(schreibungen) == 2


# --- Datei ``var/vorgaben.json`` (1.3, 1.5) ----------------------------------------------------------------------------------


def test_datei_wird_beim_start_gelesen(tmp_path, uhr):
    p = tmp_path / "vorgaben.json"
    a = Ladeschutz(p, zeit=uhr)
    bis = int(uhr.wall) + 7200
    a.nachricht(nutz("aus_bis", bis))
    inhalt = json.loads(p.read_text())
    assert inhalt == {"schema_version": 1, "ladeschutz": {"soll": "aus_bis", "bis": bis}}
    b = Ladeschutz(p, zeit=uhr)  # Neustart des Dienstes, noch keine Verbindung zu HA
    assert b.quelle == "datei"
    assert b.status()["soll"] == "aus_bis" and b.status()["bis"] == bis
    assert b.schutz_soll(uhr.wall, True) is False


def test_datei_fehlt_gilt_an(tmp_path, uhr):
    b = Ladeschutz(tmp_path / "vorgaben.json", zeit=uhr)
    assert b.quelle == "neu" and b.status()["soll"] == "an"


def test_ablauf_von_aus_bis_schreibt_die_datei_nicht(tmp_path, uhr):
    p = tmp_path / "vorgaben.json"
    a = Ladeschutz(p, zeit=uhr)
    a.nachricht(nutz("aus_bis", int(uhr.wall) + 10))
    vorher = p.read_bytes()
    uhr.wall += 100
    assert a.schutz_soll(uhr.wall, True) is True
    a.status()
    assert p.read_bytes() == vorher


def test_kaputte_datei_wird_defekt_und_es_gilt_an(tmp_path, uhr):
    p = tmp_path / "vorgaben.json"
    p.write_text("{kaputt")
    b = Ladeschutz(p, zeit=uhr)
    assert b.quelle == "standard" and b.status()["soll"] == "an"
    assert (tmp_path / "vorgaben.json.defekt").exists() and not p.exists()  # der Inhalt bleibt zur Fehlersuche
    store.verlorene_dateien.clear()


def test_kaputte_datei_aber_gueltige_bak_gilt_die_bak(tmp_path, uhr):
    p = tmp_path / "vorgaben.json"
    a = Ladeschutz(p, zeit=uhr)
    a.nachricht(nutz("aus"))
    a.nachricht(nutz("aus"))  # nichts neu
    a.nachricht(nutz("an"))  # zweite Schreibung: die erste Fassung (``aus``) wird zur ``.bak``
    assert (tmp_path / "vorgaben.json.bak").exists()
    p.write_text("{kaputt")
    b = Ladeschutz(p, zeit=uhr)
    assert b.quelle == "bak" and b.status()["soll"] == "aus"


def test_neuere_schema_version_gilt_wie_kaputt(tmp_path, uhr):
    p = tmp_path / "vorgaben.json"
    p.write_text(json.dumps({"schema_version": 99, "ladeschutz": {"soll": "aus"}}))
    b = Ladeschutz(p, zeit=uhr)
    assert b.status()["soll"] == "an"
    store.verlorene_dateien.clear()


def test_schema_version_2_kennt_diese_datei_nicht(tmp_path, uhr):
    p = tmp_path / "vorgaben.json"
    p.write_text(json.dumps({"schema_version": 2, "ladeschutz": {"soll": "aus"}}))
    assert Ladeschutz(p, zeit=uhr).status()["soll"] == "an"
    assert (tmp_path / "vorgaben.json.defekt").exists()
    store.verlorene_dateien.clear()


def test_datei_mit_ungueltigem_inhalt_gilt_an(tmp_path, uhr):
    p = tmp_path / "vorgaben.json"
    p.write_text(json.dumps({"schema_version": 1, "ladeschutz": {"soll": "aus_bis", "bis": 1.5}}))
    assert Ladeschutz(p, zeit=uhr).status()["soll"] == "an"
    store.verlorene_dateien.clear()


def test_schreibfehler_haelt_das_soll_im_speicher(ls, monkeypatch):
    def kaputt(*a, **k):
        raise OSError("voll")

    monkeypatch.setattr(lm, "schreibe_atomar", kaputt)
    assert ls.nachricht(nutz("aus")) is True
    assert ls.status()["soll"] == "aus"


# --- „lädt“ (4.5) ------------------------------------------------------------------------------------------------------------


def speise(ls: Ladeschutz, t0: float, dauer: float, akku, lader: bool | None = True, schritt: float = 10.0) -> list:
    """Messungen alle ``schritt`` Sekunden von ``t0`` bis ``t0 + dauer``; ``akku(t_rel)`` liefert den Akku. Gibt ``laedt`` je Messung zurück."""
    aus = []
    t = 0.0
    while t <= dauer:
        ls.messung(t0 + t, int(round(akku(t))), lader)
        aus.append(ls.laedt)
        t += schritt
    return aus


def test_ohne_strom_ist_laedt_null(ls):
    ls.messung(0.0, 50, False)
    assert ls.laedt is None
    ls.messung(10.0, 50, None)
    assert ls.laedt is None


def test_vor_15_minuten_am_strom_ist_laedt_null_dann_steigend_true(ls):
    r = speise(ls, 1000.0, 1200.0, lambda t: 20 + t / 60)  # 1 Punkt je Minute
    for i, w in enumerate(r):
        if i * 10 < LADEN_VERGLEICH_VOR_S:
            assert w is None, i
    assert r[-1] is True


def test_gleichbleibend_ist_false_nach_15_minuten(ls):
    r = speise(ls, 0.0, 1300.0, lambda t: 60)
    assert r[-1] is False and all(w is None for w in r[: int(LADEN_VERGLEICH_VOR_S / 10)])


def test_fallend_ist_false(ls):
    assert speise(ls, 0.0, 1300.0, lambda t: 60 - t / 120)[-1] is False


def test_unterschied_zwischen_0_und_3_behaelt_den_alten_wert(ls):
    """Hysterese (4.5): +1 Punkt in 15 min ist weder „steigend“ noch „nicht steigend“."""
    r = speise(ls, 0.0, 1490.0, lambda t: 40 if t <= 600 else 41)
    assert r[-1] is None  # nie bestimmt: bleibt ``None``
    ls._laedt = True  # war vorher bestimmt: bleibt
    ls.messung(1500.0, 41, True)
    assert ls.laedt is True


def test_mit_schutz_an_der_grenze_ist_false_ohne_vergleich(ls):
    ls.ist_melden(True)
    # Springt um bis zu +-4 Punkte um 79: ein Vergleich würde flackern, die Regel sagt ``False``
    r = speise(ls, 0.0, 1500.0, lambda t: 79 + 3 * (-1) ** int(t / 10))
    assert r[-1] is False
    # Dieselbe Reihe mit niedrigem Median unter 77 und steigend ist ``True`` (die Regel greift nur ab 77)
    ls3 = Ladeschutz()
    ls3.ist_melden(True)
    assert speise(ls3, 0.0, 1300.0, lambda t: 40 + t / 60)[-1] is True


def test_ohne_schutz_ab_97_prozent_springend_ist_false(ls):
    ls.ist_melden(False)
    r = speise(ls, 0.0, 1500.0, lambda t: 98.5 + 1.5 * (-1) ** int(t / 10))  # 97 bis 100
    assert r[-1] is False
    # mit Schutz aus gilt die 77-%-Regel nicht: 80 % und gleichbleibend ist trotzdem ``False`` (Vergleich), aber 80 % steigend ist ``True``
    ls2 = Ladeschutz()
    ls2.ist_melden(False)
    assert speise(ls2, 0.0, 1300.0, lambda t: 70 + t / 100)[-1] is True


def test_97_prozent_regel_gilt_nur_mit_schutz_aus_77_nur_mit_schutz_an(ls):
    # Schutz an, 98 %: die 77-%-Regel greift (>= 77) -> False; Schutz aus, 90 % steigend: Vergleich -> True
    ls.ist_melden(True)
    assert speise(ls, 0.0, 1300.0, lambda t: 98)[-1] is False
    b = Ladeschutz()
    b.ist_melden(False)
    assert speise(b, 0.0, 1300.0, lambda t: 90 + t / 200)[-1] is True


def test_ausfall_unter_60_s_verwirft_den_verlauf_nicht(ls):
    speise(ls, 0.0, 1300.0, lambda t: 20 + t / 60)
    assert ls.laedt is True
    ls.messung(1310.0, 40, False)
    assert ls.laedt is None  # ohne Strom am Eingang immer ``None`` (12.1) ...
    ls.messung(1340.0, 40, None)  # Strom unbekannt, 30 s
    assert ls.laedt is None
    ls.messung(1350.0, 42, True)  # ... aber der Verlauf ist noch da: gleich wieder ein Wert
    assert ls.laedt is True and ls._strom_seit == 0.0


def test_ausfall_ab_60_s_verwirft_den_verlauf(ls):
    speise(ls, 0.0, 1300.0, lambda t: 20 + t / 60)
    ls.messung(1310.0, 40, False)
    ls.messung(1310.0 + STROM_AUSFALL_VERWERFEN_S, 40, False)
    assert ls.laedt is None
    ls.messung(1380.0, 41, True)  # neu angesteckt: wieder 15 min bis zum ersten Wert
    assert ls.laedt is None


def test_luecken_im_verlauf_sind_erlaubt(ls):
    # nur alle 2 min eine Messung: es reicht für Median und Vergleich
    r = speise(ls, 0.0, 1500.0, lambda t: 20 + t / 60, schritt=120.0)
    assert r[-1] is True


def test_luecke_ohne_werte_im_vergleichsfenster_behaelt_den_alten_wert(ls):
    speise(ls, 0.0, 1300.0, lambda t: 20 + t / 60)
    assert ls.laedt is True
    # eine lange Pause (Server weg) und dann eine Messung: nichts zum Vergleichen -> bleibt
    ls.messung(1300.0 + 1100.0, 50, True)
    assert ls.laedt is True


def test_mono_zeit_zaehlt_nur_abstaende(ls):
    # große, beliebige Anfangswerte
    r = speise(ls, 987_654.0, 1300.0, lambda t: 20 + t / 60)
    assert r[-1] is True


def test_echter_mitschrieb_box1_an_der_grenze_ist_durchgehend_false(ls):
    """10-s-Mitschrieb von Box 1 (02.12.): Schutz an, Strom am Eingang, Stand springt zwischen 77 und 85 %."""
    zeilen = []
    for z in FIXTURE.read_text().splitlines():
        if z.startswith("#") or z.startswith("Zeit"):
            continue
        zeit, akku, _ = z.split(";")
        h, m, s = (int(x) for x in zeit.split(":"))
        zeilen.append((h * 3600 + m * 60 + s, int(round(float(akku)))))
    assert len(zeilen) > 300 and zeilen[-1][0] - zeilen[0][0] > 1800
    ls.ist_melden(True)
    t0 = zeilen[0][0]
    nach_15 = 0
    for t, akku in zeilen:
        ls.messung(float(t), akku, True)
        if t - t0 >= LADEN_VERGLEICH_VOR_S:
            nach_15 += 1
            assert ls.laedt is False, (t - t0, akku)
        else:
            assert ls.laedt is None
        assert ls.notregel is False
    assert nach_15 > 100


# --- Notregel (4.6) ----------------------------------------------------------------------------------------------------------


def test_notregel_faellt_der_akku_am_strom_unter_30_nach_15_minuten(ls, uhr):
    r = speise(ls, 0.0, 1000.0, lambda t: 29 - t / 400)
    assert ls.laedt is False and ls.notregel is True
    assert ls.schutz_soll(uhr.wall, True) is False  # Soll ``an``, aber die Notregel setzt den Schutz aus
    st = ls.status()
    assert st["soll"] == "an" and st["an"] is False and st["notregel"] is True  # das Soll bleibt
    assert r[89] is None  # nach 890 s noch nicht
    assert all(w is None for w in r[:90])


def test_notregel_erst_nach_15_minuten_verlauf(ls):
    speise(ls, 0.0, 800.0, lambda t: 20)  # 13 min, gleichbleibend und leer
    assert ls.notregel is False


def test_leerer_akku_frisch_angesteckt_und_steigend_loest_keine_notregel_aus(ls):
    speise(ls, 0.0, 2400.0, lambda t: 5 + t / 60)  # von 5 % steigend, 1 Punkt je Minute
    assert ls.notregel is False and ls.laedt is True


def test_ueber_30_prozent_keine_notregel(ls):
    speise(ls, 0.0, 1300.0, lambda t: NOTREGEL_PROZENT)
    assert ls.laedt is False and ls.notregel is False


def test_notregel_gilt_auch_bei_soll_aus(ls, uhr):
    ls.nachricht(nutz("aus"))
    speise(ls, 0.0, 1000.0, lambda t: 25)
    assert ls.notregel is True
    assert ls.schutz_soll(uhr.wall, True) is False


def test_notregel_endet_bei_50_prozent_dann_wieder_nach_soll(ls, uhr):
    speise(ls, 0.0, 1000.0, lambda t: 25)
    assert ls.notregel is True
    ls.messung(1010.0, NOTREGEL_ENDE_PROZENT - 1, True)
    assert ls.notregel is True
    ls.messung(1020.0, NOTREGEL_ENDE_PROZENT, True)
    assert ls.notregel is False
    assert ls.schutz_soll(uhr.wall, True) is True


def test_notregel_endet_wenn_der_strom_getrennt_wird(ls):
    speise(ls, 0.0, 1000.0, lambda t: 25)
    assert ls.notregel is True
    ls.messung(1010.0, 25, False)
    assert ls.notregel is True  # unter 60 s: noch nicht getrennt
    ls.messung(1010.0 + STROM_AUSFALL_VERWERFEN_S, 25, False)
    assert ls.notregel is False and ls.laedt is None


def test_notregel_nach_neustart_erst_nach_15_minuten_verlauf(tmp_path, uhr):
    a = Ladeschutz(tmp_path / "v.json", zeit=uhr)
    speise(a, 0.0, 1000.0, lambda t: 25)
    assert a.notregel is True
    b = Ladeschutz(tmp_path / "v.json", zeit=uhr)  # Dienst neu gestartet
    assert b.notregel is False
    speise(b, 0.0, 500.0, lambda t: 25)
    assert b.notregel is False
    speise(b, 510.0, 500.0, lambda t: 25)
    assert b.notregel is True


def test_ist_melden_und_status(ls):
    ls.ist_melden(True)
    assert ls.status()["ist"] is True and ls.ist is True
    ls.ist_melden(None)
    assert ls.status()["ist"] is None
