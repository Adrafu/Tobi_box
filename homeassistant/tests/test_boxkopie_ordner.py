"""Start mit Polster, P2: Box-Kopien für **Ordner-Folgen** in HA (``docs/designs/start-polster.md`` 6.1, 6.2, 6.6, 6.7, 9; Verträge: ``data-model.md`` 5 und 5a,
``ha-websocket-v1.md`` ``BOXKOPIE_AB_BYTES``, ``BOXKOPIE_KONTINGENT_BYTES``, ``mqtt-v1.md`` 3.3 ``boxkopie_tracks``).

* Teil 1: reine Teile ohne ffmpeg (Plan, ``stuecke.json`` bauen und prüfen, Bündeln, Store, ``stat_folge``, Fassung). Die Prüfung wird gegen die **Box** gehalten
  (``box/src/tobibox/kopie.py``, ``parse_stuecke``, nur geladen): HA und Box müssen dasselbe als gültig und ungültig sehen.
* Teil 2: der Dienst mit **echtem** ffmpeg (übersprungen, wenn es fehlt).
"""

from __future__ import annotations

import asyncio
import copy
import importlib.util
import json
import os
import shutil
import sys
import threading
import time
import unicodedata
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest

from custom_components.tobibox import boxkopie, boxkopie_plan, const, ffprobe
from custom_components.tobibox.boxkopie import BauErgebnis, Fassung, fassung_passt, lese_fassung
from custom_components.tobibox.boxkopie_plan import (
    Pause,
    baue_stuecke,
    braucht_pausen_track,
    kopien_buendeln,
    plane_track,
    pruefe_stuecke,
)
from custom_components.tobibox.media import FolgenStat, stat_folge

from .conftest import braucht_ffmpeg, warte_auf
from .test_boxkopie import baue_alles, box_pruefer, erzeuge_lang, richte_ein

BOX_KOPIE = Path(__file__).resolve().parents[2] / "box" / "src" / "tobibox" / "kopie.py"


def box_parse():
    """``parse_stuecke`` der Box (``box/src/tobibox/kopie.py``, nur stdlib), nur lesend geladen: der echte Leser der Kopie."""
    spez = importlib.util.spec_from_file_location("kopie_box", BOX_KOPIE)
    modul = importlib.util.module_from_spec(spez)
    sys.modules["kopie_box"] = modul  # ``@dataclass`` mit ``from __future__ import annotations`` sucht das Modul
    spez.loader.exec_module(modul)
    return modul.parse_stuecke


def beide_gueltig(doc: dict[str, Any]) -> bool:
    """HA und Box (``parse_stuecke``) sehen dasselbe? Gibt ``True`` zurück, wenn beide es gültig finden; wirft, wenn sie sich uneinig sind."""
    ha = pruefe_stuecke(doc) == []
    box = box_parse()(json.loads(json.dumps(doc))) is not None
    assert ha == box, (ha, box, pruefe_stuecke(doc))
    if ha:  # das Hilfsskript ``box/tools/testkopie.py`` ist etwas nachsichtiger (es nimmt einen leeren ``datei``-Namen in ``quelle.tracks``), darf eine gültige Kopie aber nie ablehnen
        assert box_pruefer()(doc) == []
    return ha


# --------------------------------------------------------------------------
# Teil 1: reine Teile
# --------------------------------------------------------------------------


def messungen_fuer(dauern: list[list[float]], kb: int = 128) -> list[dict[str, Any]]:
    """Je Track eine Liste von Stück-Dauern: ``messungen`` für ``baue_stuecke`` (Bytes passend zur Bitrate)."""
    aus = []
    for ti, track in enumerate(dauern):
        for d in track:
            aus.append({"datei": "x", "dauer_s": d, "bytes": int(d * kb * 125), "quell_track": ti})
    return aus


def tracks_doc(dauern: list[list[float]], kbit: int | None = 128) -> dict[str, Any]:
    qtracks = [{"datei": f"{i + 1:02d} Teil.mp3", "bytes": 1000 + i, "mtime_ns": 1_700_000_000_000_000_000 + i, "dauer_s": sum(t)} for i, t in enumerate(dauern)]
    quelle = {"bytes": sum(t["bytes"] for t in qtracks), "mtime_ns": max(t["mtime_ns"] for t in qtracks), "dauer_s": sum(t["dauer_s"] for t in qtracks), "tracks": qtracks}
    return baue_stuecke(kopie_art="tracks", quelle=quelle, kbit=kbit, messungen=messungen_fuer(dauern))


def test_konstanten_nach_vertrag():
    assert const.BOXKOPIE_AB_BYTES == 10 * 1000**2  # ``ha-websocket-v1.md``: 10 MB, auch Ordner-Folgen
    assert const.BOXKOPIE_KONTINGENT_BYTES == 500 * 1000**3  # Tobias, 10.12.
    assert const.KOPIE_ARTEN == ("kapitel", "abschnitte", "tracks") == boxkopie_plan.KOPIE_ARTEN  # eine Stelle (GH-5)


def test_baue_stuecke_tracks_nummeriert_ueber_die_ganze_folge_und_zaehlt_quell_start_je_track():
    doc = tracks_doc([[118.4, 300.0, 301.7], [77.5], [300.0, 12.25]])
    assert doc["kopie_art"] == "tracks" and doc["kbit"] == 128
    assert [s["datei"] for s in doc["stuecke"]] == [f"{i:03d}.mp3" for i in range(1, 7)]
    assert [s["quell_track"] for s in doc["stuecke"]] == [0, 0, 0, 1, 2, 2]
    assert [s["quell_start_s"] for s in doc["stuecke"]] == [0.0, 118.4, 418.4, 0.0, 0.0, 300.0]  # je Quell-Track bei 0 beginnend, lückenlos
    assert [s["start_s"] for s in doc["stuecke"]][:5] == [0.0, 118.4, 418.4, 720.1, 797.6]  # über die ganze Kopie kumulativ
    assert doc["quelle"]["tracks"][1] == {"datei": "02 Teil.mp3", "bytes": 1001, "mtime_ns": 1_700_000_000_000_000_001, "dauer_s": 77.5}
    assert all(s["titel"] is None and "kapitel" not in s for s in doc["stuecke"])
    assert beide_gueltig(doc)


def test_baue_stuecke_einzeldatei_bleibt_ohne_neue_felder():
    q = {"bytes": 5, "mtime_ns": 6, "dauer_s": 200.0}
    doc = baue_stuecke(kopie_art="abschnitte", quelle=q, kbit=128, messungen=[{"datei": "x", "dauer_s": 100.0, "bytes": 1}, {"datei": "x", "dauer_s": 100.0, "bytes": 1}])
    assert doc["quelle"] == q and all("quell_track" not in s and "quell_start_s" not in s for s in doc["stuecke"])
    assert pruefe_stuecke(doc) == [] and box_parse()(doc) is not None


def test_nummerierung_vierstellig_ab_1000_stuecken_ueber_die_tracks():
    # 999 Stücke: dreistellig; 1000: **alle** vierstellig (Grenze, über zwei Tracks verteilt)
    def doc_mit(n: int) -> dict[str, Any]:
        a = n // 2
        return tracks_doc([[10.0] * a, [10.0] * (n - a)])

    d999, d1000 = doc_mit(999), doc_mit(1000)
    assert d999["stuecke"][0]["datei"] == "001.mp3" and d999["stuecke"][-1]["datei"] == "999.mp3" and beide_gueltig(d999)
    assert d1000["stuecke"][0]["datei"] == "0001.mp3" and d1000["stuecke"][-1]["datei"] == "1000.mp3" and beide_gueltig(d1000)
    d1000["stuecke"][0]["datei"] = "001.mp3"  # gemischte Breite ist ungültig, bei HA wie bei der Box
    assert not beide_gueltig(d1000)


def test_pruefe_stuecke_tracks_gueltig_und_jede_zusatzregel_einzeln():
    gut = tracks_doc([[118.4, 301.7], [77.5, 40.0], [250.0]])
    assert beide_gueltig(gut)

    def mut(f) -> dict[str, Any]:
        d = copy.deepcopy(gut)
        f(d)
        return d

    faelle = {
        "quelle.tracks fehlt": lambda d: d["quelle"].pop("tracks"),
        "quelle.tracks leer": lambda d: d["quelle"].__setitem__("tracks", []),
        "Track ohne datei": lambda d: d["quelle"]["tracks"][0].__setitem__("datei", ""),
        "Track ohne dauer": lambda d: d["quelle"]["tracks"][0].pop("dauer_s"),
        "Tracks nicht natürlich sortiert": lambda d: d["quelle"]["tracks"].reverse(),
        "quell_track fehlt": lambda d: d["stuecke"][1].pop("quell_track"),
        "quell_start_s fehlt": lambda d: d["stuecke"][1].pop("quell_start_s"),
        "quell_track fällt": lambda d: d["stuecke"][3].__setitem__("quell_track", 0),
        "quell_track lässt einen Track aus": lambda d: [s.__setitem__("quell_track", 2) for s in d["stuecke"][2:]],
        "quell_track hinter dem Ende": lambda d: d["stuecke"][-1].__setitem__("quell_track", 3),
        "quell_track negativ": lambda d: d["stuecke"][0].__setitem__("quell_track", -1),
        "erstes Stück nicht in Track 0 bei 0": lambda d: d["stuecke"][0].__setitem__("quell_start_s", 1.0),
        "quell_start_s mit Lücke": lambda d: d["stuecke"][1].__setitem__("quell_start_s", 125.0),
        "neuer Track beginnt nicht bei 0": lambda d: d["stuecke"][2].__setitem__("quell_start_s", 5.0),
        "letzter Track ohne Stück": lambda d: (d["stuecke"].pop(), None)[1],
        "Summe eines Tracks weicht ab": lambda d: d["quelle"]["tracks"][1].__setitem__("dauer_s", 120.0),
        "kapitel bei tracks": lambda d: d["stuecke"][0].__setitem__("kapitel", 1),
        "kopie_art unbekannt": lambda d: d.__setitem__("kopie_art", "kasten"),
    }
    for name, f in faelle.items():
        schlecht = mut(f)
        assert not beide_gueltig(schlecht), name
    # Toleranzen: 2 s je Track und 0,5 s je Anschluss sind gültig, mehr nicht
    d = mut(lambda d: d["quelle"]["tracks"][1].__setitem__("dauer_s", 117.5 + 1.9))
    assert beide_gueltig(d)
    d = mut(lambda d: d["quelle"]["tracks"][1].__setitem__("dauer_s", 117.5 + 2.1))
    assert not beide_gueltig(d)
    d = mut(lambda d: d["stuecke"][1].__setitem__("quell_start_s", 118.4 + 0.4))
    assert beide_gueltig(d)
    d = mut(lambda d: d["stuecke"][1].__setitem__("quell_start_s", 118.4 + 0.6))
    assert not beide_gueltig(d)


def test_pruefe_stuecke_einzeldatei_und_alte_arten_unveraendert():
    ab = {
        "v": 1, "kopie_art": "abschnitte", "kbit": None, "quelle": {"bytes": 1, "mtime_ns": 2, "dauer_s": 200.0},
        "stuecke": [{"datei": f"{i:03d}.mp3", "start_s": 100.0 * (i - 1), "dauer_s": 100.0, "bytes": 5, "titel": None} for i in (1, 2)],
    }
    assert beide_gueltig(ab)
    ab["stuecke"][0]["quell_track"] = 7  # Einzeldatei: unbekannte Felder werden ignoriert (data-model 1.4)
    assert beide_gueltig(ab)


def test_plan_je_track_erstes_stueck_der_folge_2_min_alle_weiteren_5_min():
    pausen = [Pause(m - 0.5, m + 0.5) for m in range(100, 1400, 100)]
    # Track unter 3 min: ein Stück, auch als erster der Folge
    assert [(s.start, s.ende) for s in plane_track(170.0, pausen, True, True).stuecke] == [(0.0, 170.0)]
    assert [(s.start, s.ende) for s in plane_track(100.0, pausen, True, False).stuecke] == [(0.0, 100.0)]
    # erster Track der Folge: erste Marke bei 2 min (Pause bei 100 s liegt im Fenster ±30 s), dann etwa alle 5 min
    erster = plane_track(1000.0, pausen, True, True)
    assert erster.kopie_art == "tracks" and len(erster.stuecke) >= 3
    assert erster.stuecke[0].ende == pytest.approx(100.0, abs=0.01)  # die Pause bei 100 s liegt der 2-min-Marke am nächsten
    # späterer Track: kein 2-min-Stück, das erste Stück hat etwa 5 min
    spaeter = plane_track(1000.0, pausen, True, False)
    assert spaeter.stuecke[0].ende == pytest.approx(300.0, abs=61) and spaeter.stuecke[0].ende > 200.0
    # ein Track von 5 min in der Mitte der Folge wird kein 2-min-Stück
    assert len(plane_track(330.0, pausen, True, False).stuecke) == 1
    # Pausensuche nur, wo eine Marke überhaupt vor dem letzten Stück liegt
    assert not braucht_pausen_track(170.0, True) and braucht_pausen_track(200.0, True)
    assert not braucht_pausen_track(300.0, False) and braucht_pausen_track(400.0, False)


def test_ffmpeg_befehl_nummeriert_ueber_die_tracks_weiter_und_ist_ab_1000_stuecken_vierstellig():
    schmal = boxkopie_plan.baue_ffmpeg_befehl("ffmpeg", "/q/02.mp3", "/arbeit", [300.0], 128, {}, breit=False, start_nr=4)
    assert schmal[schmal.index("-segment_start_number") + 1] == "4" and schmal[-1].endswith("/arbeit/%03d.mp3")
    breit = boxkopie_plan.baue_ffmpeg_befehl("ffmpeg", "/q/02.mp3", "/arbeit", [300.0], 128, {}, breit=True, start_nr=1001)
    assert breit[breit.index("-segment_start_number") + 1] == "1001" and breit[-1].endswith("/arbeit/%04d.mp3")
    einzel = boxkopie_plan.baue_ffmpeg_befehl("ffmpeg", "/q/a.mp3", "/arbeit", [], None, {})
    assert einzel[einzel.index("-segment_start_number") + 1] == "1"


def test_fassung_aus_stat_gibt_bei_einem_nicht_lesbaren_track_keine_auskunft(tmp_path):
    ordner = tmp_path / "Folge"
    ordner.mkdir()
    for n in ("01.mp3", "02.mp3"):
        (ordner / n).write_bytes(b"x" * 10)
    st = stat_folge(tmp_path, "Folge")
    assert boxkopie.fassung_aus_stat(st) is not None and boxkopie.fassung_aus_stat(st).signatur == st.signatur
    kaputt = st._replace(signatur=st.signatur[:1])  # ein ``stat`` ist gescheitert (kurzer Aussetzer des NAS)
    assert boxkopie.fassung_aus_stat(kaputt) is None  # nie ein falsches „veraltet“ (die gute Kopie bliebe sonst nicht in ``kopien``)
    assert boxkopie.fassung_aus_stat(None) is None


def test_kopien_buendeln_darf_wirkt_nur_aufs_neu_aufnehmen():
    jetzt = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)
    neu = {"s": {"einzel.mp3": 10, "Ordner A": 20}}
    gemeinsam = dict(alt_serien={"s"}, gebraucht={}, jetzt=jetzt, letzte=jetzt - timedelta(hours=1), fenster_s=900.0, aufnehmen=True)
    # keine Box mit ``boxkopie_tracks``: die Ordner-Folge wird nicht neu aufgenommen, die Einzeldatei schon
    b = kopien_buendeln({"s": set()}, neu, darf=lambda _s, f: f != "Ordner A", **gemeinsam)
    assert b.kopien == {"s": {"einzel.mp3": 10}}
    # was schon in ``kopien`` steht, fällt nie wegen ``darf`` heraus (P21: Entfernen hängt an nichts)
    b = kopien_buendeln({"s": {"Ordner A"}}, neu, darf=lambda _s, f: False, **gemeinsam)
    assert b.kopien["s"].get("Ordner A") == 20 and "einzel.mp3" not in b.kopien["s"]
    # ohne ``darf`` wie bisher
    assert kopien_buendeln({"s": set()}, neu, **gemeinsam).kopien == {"s": {"einzel.mp3": 10, "Ordner A": 20}}


def test_store_nimmt_kopie_art_tracks_an_und_behaelt_quelle_tracks(integration):
    doc = tracks_doc([[100.0], [50.0]])
    q = boxkopie._store_quelle(doc)
    assert q["tracks"] == doc["quelle"]["tracks"] and q["dauer_s"] == 150.0
    integration.medieninfo.setze_boxkopie("s", "Ordner", "fertig", q, kopie_art="tracks", stuecke=2, bytes_=3000)
    k = integration.medieninfo.boxkopie("s", "Ordner")
    assert k is not None and k["kopie_art"] == "tracks" and k["quelle"]["tracks"][0]["datei"] == "01 Teil.mp3"
    assert integration.medieninfo.boxkopie_bytes_summe() >= 3000
    integration.medieninfo.setze_boxkopie("s", "X", "fertig", q, kopie_art="kasten", stuecke=2, bytes_=1)
    assert integration.medieninfo.boxkopie("s", "X") is None  # eine unbekannte Art zählt nicht


def test_stat_folge_liefert_kandidatendaten_in_einem_durchlauf(tmp_path):
    ordner = tmp_path / "Folge"
    ordner.mkdir()
    (ordner / "10 Zehn.mp3").write_bytes(b"x" * 300)
    (ordner / "2 Zwei.mp3").write_bytes(b"x" * 20)
    (ordner / "Cover.jpg").write_bytes(b"x" * 999)
    st = stat_folge(tmp_path, "Folge")
    assert isinstance(st, FolgenStat) and (st.art, st.tracks, st.groesse, st.vorhanden) == ("ordner", 2, 320, True)
    assert st.max_track_bytes == 300 and st.nur_mp3
    assert [n for n, _g, _m in st.signatur] == ["2 Zwei.mp3", "10 Zehn.mp3"]  # natürlich sortiert, wie ``quelle.tracks``
    assert st.signatur[1][1] == 300 and st.signatur[1][2] == (ordner / "10 Zehn.mp3").stat().st_mtime_ns
    shutil.copyfile(ordner / "2 Zwei.mp3", ordner / "03.m4a")
    assert not stat_folge(tmp_path, "Folge").nur_mp3  # ein Track kein mp3
    datei = tmp_path / "a.MP3"
    datei.write_bytes(b"y" * 7)
    st = stat_folge(tmp_path, "a.MP3")
    assert (st.art, st.tracks, st.groesse, st.vorhanden, st.max_track_bytes, st.nur_mp3) == ("datei", 1, 7, True, 7, True) and len(st.signatur) == 1
    leer = stat_folge(tmp_path, "gibtsnicht")
    assert not leer.vorhanden and leer.groesse == 0 and not leer.nur_mp3


def test_fassung_signatur_gegen_quelle_tracks(tmp_path):
    ordner = tmp_path / "Folge"
    ordner.mkdir()
    for n, g in (("01.mp3", 10), ("02.mp3", 20)):
        (ordner / n).write_bytes(b"x" * g)
    f = lese_fassung(ordner)
    assert f is not None and f.art == "ordner" and f.bytes == 30
    quelle = {"bytes": f.bytes, "mtime_ns": f.mtime_ns, "dauer_s": 5.0, "tracks": [{"datei": n, "bytes": g, "mtime_ns": m, "dauer_s": 1.0} for n, g, m in f.signatur]}
    assert fassung_passt(f, quelle)
    assert not fassung_passt(f, {k: v for k, v in quelle.items() if k != "tracks"})  # eine Einzeldatei-Quelle passt nie zu einer Ordner-Folge
    (ordner / "03.mp3").write_bytes(b"x" * 5)  # ein neuer Track
    assert not fassung_passt(lese_fassung(ordner), quelle)
    (ordner / "03.mp3").unlink()
    assert fassung_passt(lese_fassung(ordner), quelle)
    (ordner / "02.mp3").write_bytes(b"x" * 20)  # gleiche Größe, andere Zeit: veraltet
    import os

    st = (ordner / "02.mp3").stat()
    os.utime(ordner / "02.mp3", ns=(st.st_atime_ns, st.st_mtime_ns + 7_000_000_000))
    assert not fassung_passt(lese_fassung(ordner), quelle)
    assert lese_fassung(tmp_path / "weg") is None and lese_fassung(tmp_path / "Folge2") is None
    datei = tmp_path / "e.mp3"
    datei.write_bytes(b"z" * 4)
    fd = lese_fassung(datei)
    assert isinstance(fd, Fassung) and fd.art == "datei" and fassung_passt(fd, {"bytes": 4, "mtime_ns": datei.stat().st_mtime_ns})


def test_lese_kopie_prueft_die_stuecke_mit_einem_scandir(tmp_path, monkeypatch):
    serie = tmp_path / "Serie"
    kopie = serie / ".box" / "Ordner"
    kopie.mkdir(parents=True)
    doc = tracks_doc([[100.0], [100.0]])
    for s in doc["stuecke"]:
        (kopie / s["datei"]).write_bytes(b"x" * s["bytes"])
    (kopie / "stuecke.json").write_text(json.dumps(doc), encoding="utf-8")
    statt: list[Path] = []
    echt = Path.stat
    monkeypatch.setattr(Path, "stat", lambda self, *a, **k: (statt.append(self), echt(self, *a, **k))[1])
    assert boxkopie.lese_kopie(serie, "Ordner") == doc
    assert not [p for p in statt if p.parent == kopie and p.suffix == ".mp3"], "kein ``stat`` je Stück über ``Path``"
    (kopie / doc["stuecke"][1]["datei"]).write_bytes(b"x")
    assert boxkopie.lese_kopie(serie, "Ordner") is None


# --------------------------------------------------------------------------
# Teil 2: der Dienst mit echtem ffmpeg
# --------------------------------------------------------------------------


@pytest.fixture(autouse=True)
def ordner_zeiten(monkeypatch):
    """Wie ``test_boxkopie``: kurze Zeiten; Schwelle klein (die Tracks sind klein); der Bestandslauf startet nie von selbst."""
    monkeypatch.setattr(boxkopie, "BOXKOPIE_AB_BYTES", 1000)
    monkeypatch.setattr(boxkopie, "BOXKOPIE_BESTAND_VERZOEGERUNG_S", 10**6)
    monkeypatch.setattr(boxkopie, "BOXKOPIE_LOESCH_FRIST_S", 0.05)
    monkeypatch.setattr(boxkopie, "BOXKOPIE_BESTAND_WARTEN_S", 0.05)
    monkeypatch.setattr(boxkopie, "BOXKOPIE_RUHE_S", 0)  # die Tests legen Ordner-Folgen frisch an: sie gelten sofort als ruhig (das Entprellen prüfen eigene Tests)


@pytest.fixture
async def mit_tracks(integration, box_fabrik):
    """Eine Box, die ``boxkopie`` **und** ``boxkopie_tracks`` meldet."""
    box = box_fabrik("box1")
    await box.online()
    await box.status(box_faehig=["boxkopie", "boxkopie_tracks"])
    return box


@pytest.fixture(scope="session")
def ordner_quellen(tmp_path_factory):
    from .conftest import FFMPEG

    if FFMPEG is None:
        pytest.skip("ffmpeg fehlt")
    w = tmp_path_factory.mktemp("ordner_quellen")
    return {
        "lang": erzeuge_lang(w / "lang.mp3", dauer=400, kbit=192),  # Pausen alle 100 s: wird in mehrere Stücke geteilt, kodiert
        "kurz": erzeuge_lang(w / "kurz.mp3", dauer=60, kbit=192),  # unter 3 min: ein Stück
        "mono": erzeuge_lang(w / "mono.mp3", dauer=60, kbit=96, kanaele=1),  # Mono: 64 kbit/s
        "copy": erzeuge_lang(w / "copy.mp3", dauer=60, kbit=128),  # höchstens 160 kbit/s und CBR: nur schneiden
        "ohne_gain": erzeuge_lang(w / "ohne_gain.mp3", dauer=60, kbit=192, gain=False),
    }


def lege_ordner(nas, ordner: str, sid: str, folge: str, tracks: dict[str, Path], weitere: tuple[str, ...] = ()) -> Path:
    """Eine Serie mit einer Ordner-Folge ``folge`` aus ``tracks`` (Trackname -> Vorlage)."""
    pfad = nas.serie(ordner, sid, ordner, [folge, *weitere])
    (pfad / folge).mkdir()
    for name, quelle in tracks.items():
        shutil.copyfile(quelle, pfad / folge / name)
    return pfad


def doc_von(pfad: Path, folge: str) -> dict[str, Any]:
    return json.loads((pfad / ".box" / folge / "stuecke.json").read_text(encoding="utf-8"))


@braucht_ffmpeg
async def test_kandidat_nach_6_1_tracks_mp3_und_einer_ab_schwelle_und_box_mit_tracks(hass, integration, nas, ordner_quellen, mit_tracks, monkeypatch):
    q = ordner_quellen
    lege_ordner(nas, "Alle", "k1", "Ein grosser", {"01 gross.mp3": q["lang"], "02 klein.mp3": q["kurz"]})
    lege_ordner(nas, "Klein", "k2", "Alle klein", {"01.mp3": q["kurz"], "02.mp3": q["kurz"]})
    lege_ordner(nas, "Kein", "k3", "Ein m4a", {"01.mp3": q["lang"], "02.m4a": q["kurz"]})
    for sid in ("k1", "k2", "k3"):
        await integration.medien.pruefen()
    gross = (nas.medien / "Alle" / "Ein grosser" / "01 gross.mp3").stat().st_size
    klein = (nas.medien / "Klein" / "Alle klein" / "01.mp3").stat().st_size
    assert klein < gross
    monkeypatch.setattr(boxkopie, "BOXKOPIE_AB_BYTES", gross)  # mindestens ein Track ab hier
    a = integration.boxkopie._ist_kandidat("k1", "Ein grosser")
    assert a is not None and a.ordner and [p.name for p, _g in a.tracks] == ["01 gross.mp3", "02 klein.mp3"]
    assert a.groesse == gross + (nas.medien / "Alle" / "Ein grosser" / "02 klein.mp3").stat().st_size and a.quelle.name == "Ein grosser"
    assert integration.boxkopie._ist_kandidat("k2", "Alle klein") is None  # alle Tracks unter der Schwelle
    assert integration.boxkopie._ist_kandidat("k3", "Ein m4a") is None  # ein Track kein mp3
    # eine Einzeldatei bleibt ein Kandidat ohne ``boxkopie_tracks`` nötig (sie hängt nur an ``boxkopie``)
    # Box ohne ``boxkopie_tracks``: eine Ordner-Folge ist kein Kandidat (nur fürs Neu-Anlegen)
    await mit_tracks.status(box_faehig=["boxkopie"])
    assert integration.boxkopie.darf_neu_anlegen and not integration.boxkopie.darf_tracks
    assert integration.boxkopie._ist_kandidat("k1", "Ein grosser") is None
    await mit_tracks.status(box_faehig=["boxkopie", "boxkopie_tracks"])
    assert integration.boxkopie._ist_kandidat("k1", "Ein grosser") is not None


@braucht_ffmpeg
async def test_ordner_kopie_bauen_nummerierung_bitrate_und_replaygain_je_track(hass, integration, nas, ordner_quellen, mit_tracks):
    q = ordner_quellen
    # Track 1: 400 s, 192 kbit (kodiert, mehrere Stücke, ReplayGain); Track 2: 60 s Mono (64 kbit); Track 3: 60 s ohne ReplayGain; Track 4: 60 s CBR 128 (nur geschnitten)
    pfad = lege_ordner(nas, "Mix", "m1", "Hoerspiel", {"01 Teil.mp3": q["lang"], "02 Teil.mp3": q["mono"], "03 Teil.mp3": q["ohne_gain"], "10 Teil.mp3": q["copy"]})
    await richte_ein(integration, "m1", {})
    await baue_alles(hass, integration)
    doc = doc_von(pfad, "Hoerspiel")
    assert beide_gueltig(doc) and doc["kopie_art"] == "tracks"
    assert [t["datei"] for t in doc["quelle"]["tracks"]] == ["01 Teil.mp3", "02 Teil.mp3", "03 Teil.mp3", "10 Teil.mp3"]  # natürlich: 10 nach 03
    assert doc["kbit"] is None, "gemischt (kodiert 128, Mono 64, nur geschnitten): ``null``"
    assert doc["quelle"]["bytes"] == sum(t["bytes"] for t in doc["quelle"]["tracks"]) and doc["quelle"]["dauer_s"] == pytest.approx(580, abs=3)
    stuecke = doc["stuecke"]
    assert [s["datei"] for s in stuecke] == [f"{i:03d}.mp3" for i in range(1, len(stuecke) + 1)]  # über die ganze Folge nummeriert
    assert [s["quell_track"] for s in stuecke] == sorted(s["quell_track"] for s in stuecke) and {s["quell_track"] for s in stuecke} == {0, 1, 2, 3}
    erste = [s for s in stuecke if s["quell_track"] == 0]
    assert len(erste) == 2 and erste[0]["dauer_s"] == pytest.approx(100, abs=2) and erste[1]["dauer_s"] == pytest.approx(300, abs=2), "das erste Stück der ganzen Folge hat etwa 2 min"
    assert erste[1]["quell_start_s"] == pytest.approx(erste[0]["dauer_s"], abs=0.01)
    for k in (1, 2, 3):
        je = [s for s in stuecke if s["quell_track"] == k]
        assert len(je) == 1 and je[0]["quell_start_s"] == 0 and je[0]["dauer_s"] == pytest.approx(60, abs=1.5), "ein Track unter 3 min wird ein Stück"
    fp = integration.boxkopie.faehig.ffprobe
    je_track: dict[int, ffprobe.Probe] = {}
    for s in stuecke:
        p = ffprobe.probe_datei(pfad / ".box" / "Hoerspiel" / s["datei"], "mp3", programm=fp)
        assert (pfad / ".box" / "Hoerspiel" / s["datei"]).stat().st_size == s["bytes"] and p.dauer_s == pytest.approx(s["dauer_s"], abs=0.1)
        je_track.setdefault(s["quell_track"], p)
        gain = p.tags.get("replaygain_track_gain")
        assert (gain == "-3.00 dB") == (s["quell_track"] != 2), "ReplayGain je Track aus dem jeweiligen Original (Track 3 hat keine)"
    assert je_track[0].kanaele == 2 and je_track[1].kanaele == 1  # Bitrate je Track: Mono bleibt Mono (64 kbit/s), die übrigen Tracks Stereo
    k = integration.medieninfo.boxkopie("m1", "Hoerspiel")
    assert k["zustand"] == "fertig" and k["kopie_art"] == "tracks" and k["stuecke"] == len(stuecke) and k["quelle"]["tracks"][0]["datei"] == "01 Teil.mp3"
    assert k["grund"] == "ohne_lautheit"  # ein Track ohne Tags
    assert integration.boxkopie.folge_zustand("m1", "Hoerspiel")["kopie_art"] == "tracks"
    assert integration.boxkopie.kopien_von("m1") == {"Hoerspiel": k["bytes"] + (len(stuecke) + 1) * const.AUSWAHL_TRACK_BYTES}
    assert not (integration.boxkopie.tmp_wurzel.exists() and list(integration.boxkopie.tmp_wurzel.iterdir()))
    assert not [p for p in (pfad / ".box").iterdir() if "@" in p.name]


@braucht_ffmpeg
async def test_gleiche_bitrate_aller_tracks_ergibt_kbit_128(hass, integration, nas, ordner_quellen, mit_tracks):
    q = ordner_quellen
    pfad = lege_ordner(nas, "Gleich", "g1", "F", {"01.mp3": q["kurz"], "02.mp3": q["lang"]})
    await richte_ein(integration, "g1", {})
    await baue_alles(hass, integration)
    doc = doc_von(pfad, "F")
    assert doc["kbit"] == 128 and beide_gueltig(doc)
    assert [s["quell_track"] for s in doc["stuecke"]][0] == 0 and doc["stuecke"][0]["dauer_s"] == pytest.approx(60, abs=1.5)  # Track 1 unter 3 min: ein Stück
    zweiter = [s for s in doc["stuecke"] if s["quell_track"] == 1]
    assert len(zweiter) >= 2 and zweiter[0]["dauer_s"] > 200, "ein späterer Track hat kein 2-min-Stück (etwa 5 min)"


@braucht_ffmpeg
async def test_ein_track_der_scheitert_laesst_die_ganze_folge_scheitern(hass, integration, nas, ordner_quellen, mit_tracks, monkeypatch):
    import dataclasses

    q = ordner_quellen
    pfad = lege_ordner(nas, "Falsch", "f1", "F", {"01.mp3": q["kurz"], "02.mp3": q["kurz"]})
    await richte_ein(integration, "f1", {})
    echt = boxkopie.ffprobe.probe_datei

    def zweiter_ist_mp2(pfad_, *a, **kw):
        p = echt(pfad_, *a, **kw)
        return dataclasses.replace(p, codec="mp2") if Path(pfad_).name == "02.mp3" else p

    monkeypatch.setattr(boxkopie.ffprobe, "probe_datei", zweiter_ist_mp2)
    await baue_alles(hass, integration)
    k = integration.medieninfo.boxkopie("f1", "F")
    assert k["zustand"] == "fehler" and k["grund"] == boxkopie.KEIN_MP3
    assert not (pfad / ".box" / "F").exists()
    assert [t["datei"] for t in k["quelle"]["tracks"]] == ["01.mp3", "02.mp3"]  # die Fassung steht im Store: ``kein_mp3`` gilt nur für sie
    n = integration.boxkopie.schlange_zaehler()
    assert n == {"dateien": 0, "bytes": 0}
    # ändert sich ein Track, wird neu geprüft; ohne Änderung nicht
    assert integration.boxkopie._ist_endgueltig(k, lese_fassung(pfad / "F"))
    (pfad / "F" / "02.mp3").write_bytes((pfad / "F" / "02.mp3").read_bytes() + b"\0" * 16)
    assert not integration.boxkopie._ist_endgueltig(k, lese_fassung(pfad / "F"))


@braucht_ffmpeg
async def test_wiedergefunden_die_platte_gilt_auch_bei_ordner_kopien(hass, integration, nas, ordner_quellen, mit_tracks, monkeypatch):
    q = ordner_quellen
    pfad = lege_ordner(nas, "Wied", "w1", "F", {"01.mp3": q["kurz"], "02.mp3": q["kurz"]})
    await richte_ein(integration, "w1", {})
    await baue_alles(hass, integration)
    vorher = doc_von(pfad, "F")
    integration.medieninfo.loesche_boxkopie("w1", "F")  # der Store ist weg, die Kopie liegt noch da

    def nicht_bauen(*_a):
        raise AssertionError("es darf nicht neu gebaut werden")

    monkeypatch.setattr(boxkopie, "baue_kopie", nicht_bauen)
    await baue_alles(hass, integration)
    k = integration.medieninfo.boxkopie("w1", "F")
    assert k["zustand"] == "fertig" and k["kopie_art"] == "tracks" and k["stuecke"] == len(vorher["stuecke"]) and k["quelle"]["tracks"] == vorher["quelle"]["tracks"]
    assert doc_von(pfad, "F") == vorher


@braucht_ffmpeg
async def test_veraltet_bei_geaenderter_track_liste_neu_gebaut(hass, integration, nas, ordner_quellen, mit_tracks):
    q = ordner_quellen
    pfad = lege_ordner(nas, "Alt", "a1", "F", {"01.mp3": q["kurz"], "02.mp3": q["kurz"]})
    await richte_ein(integration, "a1", {})
    await baue_alles(hass, integration)
    assert len(doc_von(pfad, "F")["quelle"]["tracks"]) == 2 and integration.boxkopie.kopien_von("a1")
    shutil.copyfile(q["kurz"], pfad / "F" / "03.mp3")  # ein dritter Track kommt dazu
    await integration.medien.pruefen()  # ``nach_pruefung``: Signatur aus ``stat_folge`` gegen ``quelle.tracks`` (im Speicher)
    assert integration.medieninfo.boxkopie("a1", "F") is None or len(integration.medieninfo.boxkopie("a1", "F")["quelle"]["tracks"]) == 3
    await warte_auf(hass, lambda: (m := integration.medieninfo.boxkopie("a1", "F")) is not None and m["zustand"] == "fertig" and len(m["quelle"]["tracks"]) == 3, 400)
    neu = doc_von(pfad, "F")
    assert [t["datei"] for t in neu["quelle"]["tracks"]] == ["01.mp3", "02.mp3", "03.mp3"] and beide_gueltig(neu)
    assert not [p for p in (pfad / ".box").iterdir() if "@" in p.name]
    # derselbe Name, gleiche Größe, neue Zeit: auch veraltet
    import os

    st = (pfad / "F" / "02.mp3").stat()
    os.utime(pfad / "F" / "02.mp3", ns=(st.st_atime_ns, st.st_mtime_ns + 9_000_000_000))
    await integration.medien.pruefen()
    await warte_auf(hass, lambda: (m := integration.medieninfo.boxkopie("a1", "F")) is not None and m["zustand"] == "fertig" and m["quelle"]["tracks"][1]["mtime_ns"] == st.st_mtime_ns + 9_000_000_000, 400)


@braucht_ffmpeg
async def test_wachsende_ordner_folge_waehrend_des_baus_wird_nochmal_gebaut(hass, integration, nas, ordner_quellen, mit_tracks, monkeypatch):
    q = ordner_quellen
    pfad = lege_ordner(nas, "Waechst", "x1", "F", {"01.mp3": q["kurz"], "02.mp3": q["kurz"]})
    await richte_ein(integration, "x1", {})
    echt = boxkopie.veroeffentliche
    aufrufe: list[int] = []

    def mit_neuem_track(serie_pfad, folge, arbeit, doc):  # ``arbeit``: der Zwischenordner
        aufrufe.append(len(doc["quelle"]["tracks"]))
        if len(aufrufe) == 1:
            shutil.copyfile(q["kurz"], serie_pfad / folge / "03.mp3")  # der Upload bringt während des Baus einen Track mehr
        return echt(serie_pfad, folge, arbeit, doc)

    monkeypatch.setattr(boxkopie, "veroeffentliche", mit_neuem_track)
    await baue_alles(hass, integration)
    assert aufrufe == [2, 3], "erst veraltet (``VERALTET``), dann mit der frisch gelesenen Track-Liste"
    doc = doc_von(pfad, "F")
    assert [t["datei"] for t in doc["quelle"]["tracks"]] == ["01.mp3", "02.mp3", "03.mp3"] and beide_gueltig(doc)
    assert integration.medieninfo.boxkopie("x1", "F")["zustand"] == "fertig"


@braucht_ffmpeg
async def test_papierkorb_loeschen_und_wiederherstellen_findet_die_ordner_kopie_wieder(hass, integration, nas, ordner_quellen, mit_tracks, monkeypatch):
    q = ordner_quellen
    pfad = lege_ordner(nas, "Korb", "p1", "F", {"01.mp3": q["kurz"], "02.mp3": q["lang"]})
    await richte_ein(integration, "p1", {})
    await baue_alles(hass, integration)
    doc = doc_von(pfad, "F")
    original = sum(t["bytes"] for t in doc["quelle"]["tracks"])
    box_bytes = sum(p.stat().st_size for p in (pfad / ".box").rglob("*") if p.is_file())
    r = await integration.medien.serie_loeschen("p1", True, None)
    e = r["eintrag"]
    assert e["groesse_bytes"] >= original + box_bytes and e["tracks"] >= 2 + len(doc["stuecke"])  # ``.box`` zählt mit (data-model 9)
    assert integration.medieninfo.boxkopie("p1", "F") is None

    def nicht_bauen(*_a):
        raise AssertionError("wiedergefunden, nicht neu gebaut")

    monkeypatch.setattr(boxkopie, "baue_kopie", nicht_bauen)
    await integration.medien.papierkorb_wiederherstellen(e["id"], None)
    await integration.boxkopie.warte_auf_ende()
    await warte_auf(hass, lambda: (m := integration.medieninfo.boxkopie("p1", "F")) is not None and m["zustand"] == "fertig", 300)
    assert doc_von(nas.medien / "Korb", "F") == doc


@braucht_ffmpeg
async def test_ohne_boxkopie_tracks_wird_nichts_gebaut_und_nichts_aufgenommen_dann_holt_status_es_nach(hass, integration, nas, ordner_quellen, box_fabrik, monkeypatch):
    q = ordner_quellen
    pfad = lege_ordner(nas, "Fae", "c1", "F", {"01.mp3": q["kurz"], "02.mp3": q["kurz"]})
    await richte_ein(integration, "c1", {})
    box = box_fabrik("box1")
    await box.online()
    await box.status(box_faehig=["boxkopie"])  # kann Einzeldateien, aber keine Ordner-Folgen
    assert integration.boxkopie.darf_neu_anlegen and not integration.boxkopie.darf_tracks
    await baue_alles(hass, integration)
    assert not (pfad / ".box").exists() and integration.medieninfo.boxkopie("c1", "F") is None
    integration.boxkopie.neu_einsortiert("c1", ["F"])
    integration.boxkopie.anstossen("c1")
    await baue_alles(hass, integration)
    assert not (pfad / ".box").exists()
    # die Box meldet jetzt ``boxkopie_tracks``: ``status_gesehen`` plant den Bestandslauf
    monkeypatch.setattr(boxkopie, "BOXKOPIE_BESTAND_VERZOEGERUNG_S", 0.01)
    if integration.boxkopie._bestand_abbruch is not None:  # der lange Zeitgeber der Test-Vorgabe vom ersten ``status``: weg (in HA liefe er nach 120 s und fände die Ordner-Folge auch)
        integration.boxkopie._bestand_abbruch()
        integration.boxkopie._bestand_abbruch = None
    await box.status(box_faehig=["boxkopie", "boxkopie_tracks"])
    assert integration.boxkopie._tracks_bereit
    await warte_auf(hass, lambda: (m := integration.medieninfo.boxkopie("c1", "F")) is not None and m["zustand"] == "fertig", 400)
    assert beide_gueltig(doc_von(pfad, "F"))


@braucht_ffmpeg
async def test_kopien_der_auswahl_nehmen_ordner_folgen_nur_mit_boxkopie_tracks_auf_entfernen_nie(hass, integration, nas, ordner_quellen, mit_tracks):
    q = ordner_quellen
    pfad = lege_ordner(nas, "Aus", "u1", "F", {"01.mp3": q["kurz"], "02.mp3": q["kurz"]})
    await richte_ein(integration, "u1", {})
    await integration.zuordnung_setzen("e0040312345678ab", {"typ": "serie", "serie": "u1"})
    await baue_alles(hass, integration)
    await integration.auswahl.neu_berechnen()
    await hass.async_block_till_done()
    eintrag = next(e for e in integration.auswahl.veroeffentlicht["eintraege"] if e["serie"] == "u1")
    assert eintrag.get("kopien") == ["F"]  # auch eine Ordner-Folge steht mit ihrem Namen in ``kopien`` (mqtt-v1 3.9)
    # die Box meldet ``boxkopie_tracks`` nicht mehr: nichts Neues, aber das Bestehende bleibt (P21)
    await mit_tracks.status(box_faehig=["boxkopie"])
    assert not integration.boxkopie.darf_tracks
    await integration.auswahl.neu_berechnen()
    assert next(e for e in integration.auswahl.veroeffentlicht["eintraege"] if e["serie"] == "u1").get("kopien") == ["F"]
    # eine neu gebaute Ordner-Kopie (nicht in ``kopien``) wird ohne die Fähigkeit nicht aufgenommen
    assert integration.boxkopie.darf_aufnehmen("u1", "F") is False
    # ... und wird die Kopie gelöscht, fällt sie sofort heraus (Entfernen hängt an keiner Voraussetzung)
    integration.boxkopie.folge_weg("u1", "F", pfad.name)
    await integration.auswahl.neu_berechnen()
    assert "kopien" not in next(e for e in integration.auswahl.veroeffentlicht["eintraege"] if e["serie"] == "u1")


@braucht_ffmpeg
async def test_schlange_zaehlt_die_folge_mit_der_summe_ihrer_tracks(hass, integration, nas, ordner_quellen, mit_tracks):
    q = ordner_quellen
    pfad = lege_ordner(nas, "Zaehl", "z1", "F", {"01.mp3": q["kurz"], "02.mp3": q["lang"]})
    await richte_ein(integration, "z1", {})
    summe = sum(p.stat().st_size for p in (pfad / "F").iterdir())
    zaehler: list[Any] = []
    echt = boxkopie.baue_kopie

    def beobachte(auftrag, *a):
        zaehler.append(integration.boxkopie.schlange_zaehler())
        return echt(auftrag, *a)

    import unittest.mock as m

    with m.patch.object(boxkopie, "baue_kopie", beobachte):
        await baue_alles(hass, integration)
    assert zaehler and zaehler[0] == {"dateien": 1, "bytes": summe}  # ein Auftrag je Folge, die Größe die Summe aller Tracks (``hello.grenzen.boxkopie_schlange``)


@braucht_ffmpeg
async def test_einzeldatei_weg_bleibt_gleich_neben_ordner_folgen(hass, integration, nas, ordner_quellen, mit_tracks):
    q = ordner_quellen
    pfad = lege_ordner(nas, "Beides", "b1", "Ordner", {"01.mp3": q["kurz"], "02.mp3": q["kurz"]}, weitere=("lang.mp3",))
    shutil.copyfile(q["lang"], pfad / "lang.mp3")
    await richte_ein(integration, "b1", {"lang.mp3": 400})
    await baue_alles(hass, integration)
    einzel = doc_von(pfad, "lang.mp3")
    assert einzel["kopie_art"] == "abschnitte" and "tracks" not in einzel["quelle"] and all("quell_track" not in s for s in einzel["stuecke"]) and beide_gueltig(einzel)
    assert doc_von(pfad, "Ordner")["kopie_art"] == "tracks"
    assert integration.medieninfo.boxkopie("b1", "lang.mp3")["kopie_art"] == "abschnitte"


# --------------------------------------------------------------------------
# Befunde aus dem Code-Review (CP2-1 bis CP2-6)
# --------------------------------------------------------------------------


def test_cp2_6_pruefe_stuecke_lehnt_nan_und_unendlich_ab_wie_die_box():
    gut = tracks_doc([[118.4, 301.7], [77.5]])
    assert beide_gueltig(gut)
    for name, f in {
        "dauer_s eines Stücks NaN": lambda d: d["stuecke"][0].__setitem__("dauer_s", float("nan")),
        "quell_start_s unendlich": lambda d: d["stuecke"][1].__setitem__("quell_start_s", float("inf")),
        "start_s NaN": lambda d: d["stuecke"][1].__setitem__("start_s", float("nan")),
        "dauer_s eines Tracks NaN": lambda d: d["quelle"]["tracks"][0].__setitem__("dauer_s", float("nan")),
        "quelle.dauer_s unendlich": lambda d: d["quelle"].__setitem__("dauer_s", float("inf")),
    }.items():
        d = copy.deepcopy(gut)
        f(d)
        assert not beide_gueltig(d), name  # ``beide_gueltig`` wirft, wenn HA und Box sich uneinig sind


def test_cp2_3_wiederholung_nach_original_aendert_sich_ist_kuerzer_als_nach_anderen_fehlern():
    vor_20_min = (jetzt_ - timedelta(minutes=20)).isoformat()
    assert boxkopie.BoxkopieDienst._wiederholung_faellig({"grund": boxkopie.ORIGINAL_AENDERT_SICH, "zeit": vor_20_min})
    assert not boxkopie.BoxkopieDienst._wiederholung_faellig({"grund": boxkopie.UNPLAUSIBEL, "zeit": vor_20_min})
    assert not boxkopie.BoxkopieDienst._wiederholung_faellig({"grund": boxkopie.ORIGINAL_AENDERT_SICH, "zeit": (jetzt_ - timedelta(minutes=5)).isoformat()})
    assert const.BOXKOPIE_VERALTET_PAUSE_S < const.BOXKOPIE_WIEDERHOLEN_S and const.BOXKOPIE_RUHE_S > 0  # die Konstanten stehen in ``const.py``


jetzt_ = datetime.now(timezone.utc)


def test_cp2_1_ist_endgueltig_je_grund(tmp_path):
    ordner = tmp_path / "F"
    ordner.mkdir()
    (ordner / "01.mp3").write_bytes(b"x" * 10)
    f = lese_fassung(ordner)
    quelle = boxkopie._quelle_dict([(ordner / n, g, m) for n, g, m in f.signatur], True)
    quelle["tracks"] = [{**t, "datei": t["datei"]} for t in quelle["tracks"]]
    fest = boxkopie.BoxkopieDienst._ist_endgueltig
    for grund in (boxkopie.KEIN_MP3, boxkopie.ZU_LANG, boxkopie.VBR_OHNE_LAME, boxkopie.KODIEREN_FEHLGESCHLAGEN):
        k = {"zustand": "fehler", "grund": grund, "quelle": quelle}
        assert fest(k, f) and fest(k), grund  # gilt für diese Fassung
        (ordner / "02.mp3").write_bytes(b"y")
        assert not fest(k, lese_fassung(ordner)), grund  # eine andere Fassung: neuer Versuch
        (ordner / "02.mp3").unlink()
    # ein Aussetzer (ohne Fassung im Store) und alle übrigen Gründe: nie endgültig
    assert not fest({"zustand": "fehler", "grund": boxkopie.KODIEREN_FEHLGESCHLAGEN, "quelle": {"bytes": 10, "mtime_ns": 0}}, f)
    for grund in (boxkopie.ZEITGRENZE, boxkopie.UNPLAUSIBEL, boxkopie.KEIN_SPEICHER, boxkopie.KONTINGENT, boxkopie.FFMPEG_FEHLT, boxkopie.ORIGINAL_AENDERT_SICH):
        assert not fest({"zustand": "fehler", "grund": grund, "quelle": quelle}, f), grund
    # der Name der Folge ändert sich nie
    assert fest({"zustand": "fehler", "grund": boxkopie.NAME_ZU_LANG, "quelle": {"bytes": 10, "mtime_ns": 0}}, f)


async def test_cp2_3_ruhig_nach_zeit_oder_zwei_gleichen_pruefungen(integration, tmp_path, monkeypatch):
    monkeypatch.setattr(boxkopie, "BOXKOPIE_RUHE_S", 60)
    d = integration.boxkopie
    ordner = tmp_path / "F"
    ordner.mkdir()
    (ordner / "01.mp3").write_bytes(b"x" * 10)
    f = lese_fassung(ordner)
    assert not d._ruhig(("s", "F"), f), "frisch geschrieben, zum ersten Mal gesehen"
    assert not d._ruhig(("s", "F"), f), "dieselbe Signatur, aber noch nicht lange"
    d._gesehen[("s", "F")] = (f.signatur, time.monotonic() - 100)
    assert d._ruhig(("s", "F"), f), "zwei gleiche Prüfungen im Abstand von mehr als der Ruhezeit"
    (ordner / "02.mp3").write_bytes(b"x" * 10)
    assert not d._ruhig(("s", "F"), lese_fassung(ordner)), "eine neue Signatur beginnt von vorn"
    alt = time.time_ns() - 300 * 10**9
    for n in ("01.mp3", "02.mp3"):
        os.utime(ordner / n, ns=(alt, alt))
    assert d._ruhig(("s", "F2"), lese_fassung(ordner)), "die größte Änderungszeit liegt weit zurück"
    assert d._ruhig(("s", "E"), lese_fassung(ordner / "01.mp3")), "eine Einzeldatei ist immer ruhig"
    assert d._ruhig(("s", "G"), None)


@braucht_ffmpeg
async def test_cp2_1_cp2_4_fester_fehler_wird_nur_bei_geaenderter_signatur_wiederholt(hass, integration, nas, ordner_quellen, mit_tracks, monkeypatch):
    q = ordner_quellen
    pfad = lege_ordner(nas, "Fest", "fe1", "F", {"01.mp3": q["kurz"], "02.mp3": q["kurz"]})
    await richte_ein(integration, "fe1", {})
    aufrufe: list[int] = []

    def zu_lang(auftrag, *_a):
        aufrufe.append(1)
        return BauErgebnis("fehler", boxkopie.ZU_LANG, boxkopie._quelle_dict(boxkopie._lies_tracks(auftrag), True))

    monkeypatch.setattr(boxkopie, "baue_kopie", zu_lang)
    await baue_alles(hass, integration)
    k = integration.medieninfo.boxkopie("fe1", "F")
    assert len(aufrufe) == 1 and k["zustand"] == "fehler" and k["grund"] == boxkopie.ZU_LANG and len(k["quelle"]["tracks"]) == 2
    # 6 Stunden sind um, dann ein Neustart: nicht noch einmal (dasselbe Original)
    monkeypatch.setattr(boxkopie.BoxkopieDienst, "_wiederholung_faellig", staticmethod(lambda _s: True))
    await baue_alles(hass, integration)
    await integration.medien.pruefen()
    await integration.boxkopie.warte_auf_ende()
    await hass.async_block_till_done()
    assert len(aufrufe) == 1
    # der Nutzer ersetzt einen Track: die Prüfung der Freigabe versucht es sofort wieder (CP2-4), obwohl in diesem Start schon versucht
    (pfad / "F" / "02.mp3").write_bytes((pfad / "F" / "02.mp3").read_bytes() + b"\0" * 16)
    await integration.medien.pruefen()
    await warte_auf(hass, lambda: len(aufrufe) == 2, 400)
    await integration.boxkopie.warte_auf_ende()
    assert integration.medieninfo.boxkopie("fe1", "F")["quelle"]["tracks"][1]["bytes"] == (pfad / "F" / "02.mp3").stat().st_size
    # nach einem Neustart (``_versucht`` leer) und mit dem Bestandslauf: wieder nicht, die neue Fassung ist festgestellt
    integration.boxkopie._versucht.clear()
    await baue_alles(hass, integration)
    assert len(aufrufe) == 2


@braucht_ffmpeg
async def test_cp2_1_billige_pruefungen_aller_tracks_vor_dem_dekodieren(hass, integration, nas, ordner_quellen, mit_tracks, monkeypatch, tmp_path):
    import dataclasses

    from .test_boxkopie import erzeuge_lang

    q = ordner_quellen
    ohne_kopf = erzeuge_lang(tmp_path / "ohne_kopf.mp3", dauer=60, kbit=128, xing=False)  # ohne Xing-/Info-Kopf: der erste Track müsste dekodiert werden
    lege_ordner(nas, "Billig", "bi1", "F", {"01.mp3": ohne_kopf, "02.mp3": q["kurz"]})
    await richte_ein(integration, "bi1", {})
    echt = boxkopie.ffprobe.probe_datei
    monkeypatch.setattr(boxkopie.ffprobe, "probe_datei", lambda p, *a, **kw: dataclasses.replace(echt(p, *a, **kw), codec="mp2") if Path(p).name == "02.mp3" else echt(p, *a, **kw))
    dekodiert: list[Any] = []
    echt_messen = boxkopie.messe_dekodiert
    monkeypatch.setattr(boxkopie, "messe_dekodiert", lambda *a, **k: (dekodiert.append(a[1]), echt_messen(*a, **k))[1])
    await baue_alles(hass, integration)
    assert integration.medieninfo.boxkopie("bi1", "F")["grund"] == boxkopie.KEIN_MP3
    assert dekodiert == [], "der zweite Track ist kein mp3: der erste wird gar nicht erst dekodiert"


@braucht_ffmpeg
@pytest.mark.parametrize("weg", ["folge", "serie"])
async def test_cp2_2_laufender_bau_hoert_bei_folge_weg_und_serie_weg_auf(weg, hass, integration, nas, ordner_quellen, mit_tracks, monkeypatch):
    q = ordner_quellen
    sid = "ab1"
    pfad = lege_ordner(nas, "Abbruch", sid, "F", {"01.mp3": q["lang"], "02.mp3": q["kurz"]})
    await richte_ein(integration, sid, {})
    gestartet = threading.Event()
    aufrufe: list[int] = []

    def langsam(args, halter, zeit_s):
        aufrufe.append(1)
        gestartet.set()
        for _ in range(400):  # ein langer ffmpeg-Lauf: er dauert, bis ``folge_weg`` oder ``serie_weg`` die Marke setzt
            if halter.get("verwerfen") is not None:
                break
            time.sleep(0.05)
        return 0, b""

    monkeypatch.setattr(boxkopie, "_laufe", langsam)
    await integration.boxkopie.bestandslauf()
    assert await hass.async_add_executor_job(gestartet.wait, 20)
    assert integration.boxkopie._laeuft is not None
    if weg == "folge":
        integration.boxkopie.folge_weg(sid, "F", pfad.name)
    else:
        integration.boxkopie.serie_weg(sid)
    await integration.boxkopie.warte_auf_ende()
    await hass.async_block_till_done()
    assert len(aufrufe) == 1, "nach der Marke kein weiterer Schritt"
    assert integration.medieninfo.boxkopie(sid, "F") is None and not (pfad / ".box" / "F").exists()
    assert not (integration.boxkopie.tmp_wurzel.exists() and list(integration.boxkopie.tmp_wurzel.iterdir()))
    assert integration.boxkopie._laeuft is None and integration.boxkopie.schlange_zaehler()["dateien"] == 0


def test_cp2_9_messschleife_hoert_auf(tmp_path):
    """``_stop`` kennt beide Marken: Beenden (WEG) und Verwerfen der gerade gebauten Folge (VERWORFEN)."""
    assert boxkopie._stop({}) is None
    assert boxkopie._stop({"abgebrochen": True}).zustand == boxkopie.WEG
    assert boxkopie._stop({"verwerfen": ("s", "F"), "bau": ("s", "F")}).zustand == boxkopie.VERWORFEN
    assert boxkopie._stop({"verwerfen": ("s", "F"), "bau": ("s", "G")}) is None, "die Marke galt einer anderen Folge"
    assert boxkopie._stop({"verwerfen": None, "bau": None}) is None


@braucht_ffmpeg
async def test_cp2_3_neue_ordner_folge_wartet_auf_ruhe_dann_wird_gebaut(hass, integration, nas, ordner_quellen, mit_tracks, monkeypatch):
    monkeypatch.setattr(boxkopie, "BOXKOPIE_RUHE_S", 60)
    q = ordner_quellen
    pfad = lege_ordner(nas, "Upload", "up1", "F", {"01.mp3": q["kurz"], "02.mp3": q["kurz"]})
    await richte_ein(integration, "up1", {})
    gebaut: list[int] = []
    echt = boxkopie.baue_kopie
    monkeypatch.setattr(boxkopie, "baue_kopie", lambda *a: (gebaut.append(1), echt(*a))[1])
    await baue_alles(hass, integration)
    assert not gebaut and integration.medieninfo.boxkopie("up1", "F") is None and ("up1", "F") in integration.boxkopie._entprellt
    assert integration.boxkopie.schlange_zaehler()["dateien"] == 0
    # der Upload ist fertig: die Änderungszeiten liegen weit zurück, die nächste Prüfung der Freigabe baut
    alt = time.time_ns() - 300 * 10**9
    for n in ("01.mp3", "02.mp3"):
        os.utime(pfad / "F" / n, ns=(alt, alt))
    await integration.medien.pruefen()
    await warte_auf(hass, lambda: (m := integration.medieninfo.boxkopie("up1", "F")) is not None and m["zustand"] == "fertig", 400)
    assert len(gebaut) == 1 and ("up1", "F") not in integration.boxkopie._entprellt


@braucht_ffmpeg
async def test_cp2_3_gueltige_kopie_bleibt_waehrend_die_ordner_folge_waechst(hass, integration, nas, ordner_quellen, mit_tracks, monkeypatch):
    q = ordner_quellen
    pfad = lege_ordner(nas, "Waechst2", "wa1", "F", {"01.mp3": q["kurz"], "02.mp3": q["kurz"]})
    await richte_ein(integration, "wa1", {})
    await baue_alles(hass, integration)
    assert integration.medieninfo.boxkopie("wa1", "F")["zustand"] == "fertig"
    monkeypatch.setattr(boxkopie, "BOXKOPIE_RUHE_S", 60)
    gebaut: list[int] = []
    echt = boxkopie.baue_kopie
    monkeypatch.setattr(boxkopie, "baue_kopie", lambda *a: (gebaut.append(1), echt(*a))[1])
    shutil.copyfile(q["kurz"], pfad / "F" / "03.mp3")  # das Kopieren des Uploads läuft noch
    await integration.medien.pruefen()
    await integration.boxkopie.warte_auf_ende()
    await hass.async_block_till_done()
    k = integration.medieninfo.boxkopie("wa1", "F")
    assert k["zustand"] == "fertig" and len(k["quelle"]["tracks"]) == 2 and (pfad / ".box" / "F" / "stuecke.json").exists() and not gebaut
    assert integration.boxkopie.hat_kopie("wa1", "F") and ("wa1", "F") in integration.boxkopie._entprellt
    alt = time.time_ns() - 300 * 10**9
    for n in ("01.mp3", "02.mp3", "03.mp3"):
        os.utime(pfad / "F" / n, ns=(alt, alt))
    await integration.medien.pruefen()
    await warte_auf(hass, lambda: (m := integration.medieninfo.boxkopie("wa1", "F")) is not None and m["zustand"] == "fertig" and len(m["quelle"]["tracks"]) == 3, 400)
    assert len(gebaut) == 1 and beide_gueltig(doc_von(pfad, "F"))


@braucht_ffmpeg
async def test_ordner_folge_kontingent_kein_speicher_zu_lang_und_name_zu_lang(hass, integration, nas, ordner_quellen, mit_tracks, monkeypatch):
    q = ordner_quellen
    pfad = lege_ordner(nas, "Grenzen", "gr1", "F", {"01.mp3": q["kurz"], "02.mp3": q["kurz"]})
    langer_name = "n" * 250  # mit ``@alt<8 Hex>`` mehr als 255 Bytes
    lege_ordner(nas, "Lang", "gr2", langer_name, {"01.mp3": q["kurz"], "02.mp3": q["kurz"]})
    await richte_ein(integration, "gr1", {})
    # Kontingent: die Summe aller Kopien (auch die einer anderen Serie) liegt über der Grenze
    integration.medieninfo.setze_boxkopie("andere", "x.mp3", "fertig", {"bytes": 1, "mtime_ns": 1}, kopie_art="abschnitte", stuecke=1, bytes_=600 * 1000**3)
    await baue_alles(hass, integration)
    assert integration.medieninfo.boxkopie("gr1", "F")["grund"] == boxkopie.KONTINGENT and not (pfad / ".box").exists()
    integration.medieninfo.loesche_boxkopie("andere", "x.mp3")
    for sid, f in (("gr1", "F"), ("gr2", langer_name)):
        integration.medieninfo.loesche_boxkopie(sid, f)
    # kein Platz: die Prüfung läuft über die Summe aller Tracks (und der zu lange Name kommt davor)
    integration.boxkopie._versucht.clear()
    monkeypatch.setattr(boxkopie.dateien, "freier_platz", lambda _p: 1000)
    await baue_alles(hass, integration)
    assert integration.medieninfo.boxkopie("gr1", "F")["grund"] == boxkopie.KEIN_SPEICHER and not (pfad / ".box").exists()
    k = integration.medieninfo.boxkopie("gr2", langer_name)
    assert k["grund"] == boxkopie.NAME_ZU_LANG and boxkopie.BoxkopieDienst._ist_endgueltig(k), "der Name ändert sich nie: nie wieder versucht"
    assert integration.boxkopie._fehler_gesperrt(("gr2", langer_name), k, None)
    monkeypatch.undo()
    # die Summe der Tracks (2 x 60 s) über dem Deckel, jeder Track für sich darunter
    monkeypatch.setattr(boxkopie, "BOXKOPIE_AB_BYTES", 1000)
    monkeypatch.setattr(boxkopie, "BOXKOPIE_BESTAND_VERZOEGERUNG_S", 10**6)
    monkeypatch.setattr(boxkopie, "BOXKOPIE_LOESCH_FRIST_S", 0.05)
    monkeypatch.setattr(boxkopie, "BOXKOPIE_RUHE_S", 0)
    monkeypatch.setattr(boxkopie, "DAUER_DECKEL_S", 100)
    integration.medieninfo.loesche_boxkopie("gr1", "F")
    await baue_alles(hass, integration)
    k = integration.medieninfo.boxkopie("gr1", "F")
    assert k["grund"] == boxkopie.ZU_LANG and len(k["quelle"]["tracks"]) == 2 and not (pfad / ".box").exists()
    assert boxkopie.BoxkopieDienst._ist_endgueltig(k, lese_fassung(pfad / "F"))


@braucht_ffmpeg
async def test_ordner_folge_mit_einem_track_und_umlaut_namen_nfc_und_nfd(hass, integration, nas, ordner_quellen, mit_tracks, monkeypatch):
    q = ordner_quellen
    nfc = unicodedata.normalize("NFC", "01 Größe.mp3")
    nfd = unicodedata.normalize("NFD", "01 Größe.mp3")
    assert nfc != nfd
    pfade = {
        "nfc": lege_ordner(nas, "Umlaut C", "um1", "Größe", {nfc: q["lang"]}),
        "nfd": lege_ordner(nas, "Umlaut D", "um2", "Größe", {nfd: q["lang"]}),
    }
    await richte_ein(integration, "um1", {})
    gebaut: list[int] = []
    echt = boxkopie.baue_kopie
    monkeypatch.setattr(boxkopie, "baue_kopie", lambda *a: (gebaut.append(1), echt(*a))[1])
    await baue_alles(hass, integration)
    for sid, pfad in (("um1", pfade["nfc"]), ("um2", pfade["nfd"])):
        k = integration.medieninfo.boxkopie(sid, "Größe")
        assert k is not None and k["zustand"] == "fertig" and k["kopie_art"] == "tracks", sid
        doc = doc_von(pfad, "Größe")
        assert [t["datei"] for t in doc["quelle"]["tracks"]] == os.listdir(pfad / "Größe") and len(doc["quelle"]["tracks"]) == 1 and beide_gueltig(doc)
        assert fassung_passt(lese_fassung(pfad / "Größe"), k["quelle"]) and fassung_passt(lese_fassung(pfad / "Größe"), doc["quelle"])
        assert {s["quell_track"] for s in doc["stuecke"]} == {0}
    n = len(gebaut)
    assert n == 2
    # die Prüfung der Freigabe sieht die Namen im Speicher (``stat_folge``) und hält die Kopien nicht für veraltet
    await integration.medien.pruefen()
    await integration.boxkopie.warte_auf_ende()
    await hass.async_block_till_done()
    assert len(gebaut) == n and all(integration.medieninfo.boxkopie(s, "Größe")["zustand"] == "fertig" for s in ("um1", "um2"))


@braucht_ffmpeg
async def test_cp2_5_boxkopie_tracks_waehrend_des_bestandslaufs_holt_die_ordner_folge_nach(hass, integration, nas, ordner_quellen, box_fabrik, monkeypatch):
    q = ordner_quellen
    pfad = lege_ordner(nas, "Mitten", "mi1", "F", {"01.mp3": q["kurz"], "02.mp3": q["kurz"]})
    await richte_ein(integration, "mi1", {})
    box = box_fabrik("box1")
    await box.online()
    await box.status(box_faehig=["boxkopie"])
    if integration.boxkopie._bestand_abbruch is not None:
        integration.boxkopie._bestand_abbruch()
        integration.boxkopie._bestand_abbruch = None
    assert integration.boxkopie.darf_neu_anlegen and not integration.boxkopie.darf_tracks
    monkeypatch.setattr(boxkopie, "BOXKOPIE_BESTAND_VERZOEGERUNG_S", 0.01)
    echt = integration.boxkopie._pruefe_serie
    gesendet: list[int] = []

    async def danach_meldet_die_box_tracks(*a, **k):
        await echt(*a, **k)  # die Serie ist geprüft (ohne Ordner-Folgen, die Fähigkeit fehlt), jetzt kommt die Meldung
        if not gesendet:
            gesendet.append(1)
            await box.status(box_faehig=["boxkopie", "boxkopie_tracks"])
            await warte_auf(hass, lambda: integration.boxkopie._tracks_bereit, 100)  # ``status_gesehen`` ist gelaufen, während dieser Lauf noch aktiv ist

    monkeypatch.setattr(integration.boxkopie, "_pruefe_serie", danach_meldet_die_box_tracks)
    integration.boxkopie._bestand_task = asyncio.get_running_loop().create_task(integration.boxkopie.bestandslauf())  # nicht eifrig: die Aufgabe ist gesetzt, bevor sie läuft
    await warte_auf(hass, lambda: (m := integration.medieninfo.boxkopie("mi1", "F")) is not None and m["zustand"] == "fertig", 600)
    assert gesendet and beide_gueltig(doc_von(pfad, "F"))
