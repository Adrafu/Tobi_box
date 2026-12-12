"""Schneller Start (S2): Box-Kopien in HA (``docs/designs/schneller-start.md`` 3 bis 5.1 und 8; Verträge: ``ha-websocket-v1.md`` Fähigkeit ``boxkopie``, Befehl 45,
``data-model.md`` 5 und 5a).

* Teil 1: Dateien ohne Hub (``lege_ab``, ``lese_kopie``, Aufräumen, ``.box`` wird von allen Listen übergangen).
* Teil 2: der Dienst mit **echtem** ffmpeg (übersprungen, wenn es fehlt): Bau, Kapitel, Copy-Zweig, Lautheit, Fehler, Store, Bewegen, Papierkorb, Befehl 45.
"""

from __future__ import annotations

import asyncio
import importlib.util
import json
import os
import re
import shutil
import stat
import subprocess
import time
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from custom_components.tobibox import boxkopie, boxkopie_plan, cover, dateien, ffprobe
from custom_components.tobibox.boxkopie_plan import Faehigkeiten
from custom_components.tobibox.const import AUSWAHL_TRACK_BYTES
from custom_components.tobibox.media import liste_auf_platte

from .conftest import FFMPEG, braucht_ffmpeg, warte_auf
from .test_websocket_api import fehler, ok

TESTKOPIE = Path(__file__).resolve().parents[2] / "box" / "tools" / "testkopie.py"


def box_pruefer():
    """``pruefe_stuecke`` der Box-Seite (``box/tools/testkopie.py``), nur lesend geladen: HA und Box prüfen gleich (P49)."""
    spez = importlib.util.spec_from_file_location("testkopie_box", TESTKOPIE)
    modul = importlib.util.module_from_spec(spez)
    spez.loader.exec_module(modul)
    return modul.pruefe_stuecke


# --------------------------------------------------------------------------
# Teil 1: Dateien
# --------------------------------------------------------------------------


def doc_fuer(pfad: Path, folge: str, anzahl: int = 2) -> dict[str, Any]:
    st = (pfad / folge).stat()
    return {
        "v": 1,
        "kopie_art": "abschnitte",
        "quelle": {"bytes": st.st_size, "mtime_ns": st.st_mtime_ns, "dauer_s": 200.0},
        "kbit": 128,
        "stuecke": [{"datei": f"{i:03d}.mp3", "start_s": 100.0 * (i - 1), "dauer_s": 100.0, "bytes": 10 + i, "titel": None} for i in range(1, anzahl + 1)],
    }


def lege_arbeit(arbeit: Path, doc: dict[str, Any]) -> None:
    arbeit.mkdir(parents=True, exist_ok=True)
    for s in doc["stuecke"]:
        (arbeit / s["datei"]).write_bytes(b"x" * s["bytes"])


def test_lege_ab_legt_zuerst_die_stuecke_und_zuletzt_stuecke_json_ab(tmp_path, monkeypatch):
    serie = tmp_path / "Serie"
    serie.mkdir()
    (serie / "a.mp3").write_bytes(b"o" * 50)
    doc = doc_fuer(serie, "a.mp3")
    arbeit = tmp_path / "arbeit"
    lege_arbeit(arbeit, doc)
    reihenfolge: list[str] = []
    echt = dateien.schreibe_json_atomar

    def merke(pfad, inhalt):
        reihenfolge.append(sorted(p.name for p in pfad.parent.iterdir()))
        echt(pfad, inhalt)

    monkeypatch.setattr(dateien, "schreibe_json_atomar", merke)
    assert boxkopie.lege_ab(serie, "a.mp3", arbeit, doc) is None
    assert reihenfolge == [["001.mp3", "002.mp3"]]  # beim Schreiben von ``stuecke.json`` liegen alle Stücke schon da: es ist die letzte Datei
    ziel = serie / ".box" / "a.mp3"
    assert sorted(p.name for p in ziel.iterdir()) == ["001.mp3", "002.mp3", "stuecke.json"]
    assert not [p for p in (serie / ".box").iterdir() if "@" in p.name]
    assert boxkopie.lese_kopie(serie, "a.mp3") == doc


def test_lege_ab_ersetzt_eine_vorhandene_kopie_und_raeumt_die_alte(tmp_path):
    serie = tmp_path / "Serie"
    serie.mkdir()
    (serie / "a.mp3").write_bytes(b"o" * 50)
    doc = doc_fuer(serie, "a.mp3", 2)
    lege_arbeit(tmp_path / "arbeit", doc)
    assert boxkopie.lege_ab(serie, "a.mp3", tmp_path / "arbeit", doc) is None
    doc2 = doc_fuer(serie, "a.mp3", 3)
    lege_arbeit(tmp_path / "arbeit2", doc2)
    assert boxkopie.lege_ab(serie, "a.mp3", tmp_path / "arbeit2", doc2) is None
    assert sorted(p.name for p in (serie / ".box").iterdir()) == ["a.mp3"]
    assert len(list((serie / ".box" / "a.mp3").glob("*.mp3"))) == 3


def test_lege_ab_ohne_serien_ordner_oder_mit_geaendertem_original(tmp_path):
    serie = tmp_path / "Serie"
    serie.mkdir()
    (serie / "a.mp3").write_bytes(b"o" * 50)
    doc = doc_fuer(serie, "a.mp3")
    lege_arbeit(tmp_path / "arbeit", doc)
    weg = tmp_path / "Weg"
    assert boxkopie.lege_ab(weg, "a.mp3", tmp_path / "arbeit", doc) == boxkopie.VERWORFEN
    assert not weg.exists(), "kein Geister-Ordner (``.box`` wird ohne ``parents`` angelegt)"
    assert boxkopie.lege_ab(serie, "fehlt.mp3", tmp_path / "arbeit", doc) == boxkopie.VERWORFEN
    (serie / "a.mp3").write_bytes(b"o" * 51)  # das Original hat sich während des Baus geändert
    assert boxkopie.lege_ab(serie, "a.mp3", tmp_path / "arbeit", doc) == boxkopie.VERALTET
    assert not (serie / ".box").exists()


def test_lege_ab_raeumt_bei_fehlerhaftem_stueck_den_zwischenordner(tmp_path):
    serie = tmp_path / "Serie"
    serie.mkdir()
    (serie / "a.mp3").write_bytes(b"o" * 50)
    doc = doc_fuer(serie, "a.mp3")
    lege_arbeit(tmp_path / "arbeit", doc)
    (tmp_path / "arbeit" / "002.mp3").write_bytes(b"x")  # Größe passt nicht
    with pytest.raises(OSError):
        boxkopie.lege_ab(serie, "a.mp3", tmp_path / "arbeit", doc)
    assert list((serie / ".box").iterdir()) == []


def test_lese_kopie_verlangt_gueltige_beschreibung_und_alle_stuecke(tmp_path):
    serie = tmp_path / "Serie"
    serie.mkdir()
    (serie / "a.mp3").write_bytes(b"o" * 50)
    doc = doc_fuer(serie, "a.mp3")
    lege_arbeit(tmp_path / "arbeit", doc)
    boxkopie.lege_ab(serie, "a.mp3", tmp_path / "arbeit", doc)
    assert boxkopie.lese_kopie(serie, "a.mp3") is not None
    (serie / ".box" / "a.mp3" / "002.mp3").write_bytes(b"x")
    assert boxkopie.lese_kopie(serie, "a.mp3") is None  # ein Stück hat die falsche Größe
    (serie / ".box" / "a.mp3" / "002.mp3").unlink()
    assert boxkopie.lese_kopie(serie, "a.mp3") is None
    assert boxkopie.lese_kopie(serie, "nicht.mp3") is None
    (serie / ".box" / "a.mp3" / "stuecke.json").write_text("{kaputt", encoding="utf-8")
    assert boxkopie.lese_kopie(serie, "a.mp3") is None


def test_aufraeumen_loescht_waisen_und_zwischenordner_nicht_die_guten(tmp_path):
    serie = tmp_path / "Serie"
    box = serie / ".box"
    for n in ("a.mp3", "waise.mp3", "a.mp3@12ab34cd", "b.mp3@alt99"):
        (box / n).mkdir(parents=True)
        (box / n / "001.mp3").write_bytes(b"x")
    (box / "lose.json").write_text("{}", encoding="utf-8")
    assert boxkopie.raeume_serie_auf(serie, {"a.mp3", "b.mp3"}) == 4
    assert sorted(p.name for p in box.iterdir()) == ["a.mp3"]
    assert boxkopie.raeume_serie_auf(tmp_path / "ohne", {"a.mp3"}) == 0


def test_loesche_kopie_nur_unter_box_und_loesche_box_ordner(tmp_path):
    serie = tmp_path / "Serie"
    (serie / ".box" / "a.mp3").mkdir(parents=True)
    (serie / ".box" / "a.mp3" / "001.mp3").write_bytes(b"x" * 7)
    (serie / "a.mp3").write_bytes(b"orig")
    assert boxkopie.loesche_kopie(serie / "a.mp3") == 0 and (serie / "a.mp3").exists()  # das Original liegt nie unter ``.box``
    assert boxkopie.loesche_kopie(serie / ".box" / "a.mp3") == 7 and not (serie / ".box" / "a.mp3").exists()
    assert boxkopie.loesche_kopie(serie / ".box" / "a.mp3") == 0
    (serie / ".box" / "b.mp3").mkdir()
    (serie / ".box" / "b.mp3" / "001.mp3").write_bytes(b"x")
    boxkopie.loesche_box_ordner(serie)
    assert not (serie / ".box").exists() and (serie / "a.mp3").exists()


def test_box_ordner_wird_von_allen_listen_uebergangen(tmp_path):
    serie = tmp_path / "Serie"
    (serie / ".box" / "a.mp3").mkdir(parents=True)
    (serie / ".box" / "a.mp3" / "001.mp3").write_bytes(b"x" * 100)
    (serie / ".box" / "a.mp3" / "stuecke.json").write_text("{}", encoding="utf-8")
    (serie / "a.mp3").write_bytes(b"o" * 10)
    (serie / "serie.json").write_text("{}", encoding="utf-8")
    assert liste_auf_platte(serie) == ["a.mp3"]  # ``.box`` ist keine Folge
    assert dateien.ordner_groesse(serie) == (2, 10 + 2)  # ohne Punkt-Ordner (``serie.json`` zählt wie bisher)
    assert dateien.zaehle_audio(serie) == 1
    assert dateien.box_groesse(serie) == (1, 100 + 2)  # nur der Papierkorb rechnet ``.box`` mit: eine Audiodatei, alle Bytes
    assert dateien.box_groesse(tmp_path / "ohne") == (0, 0)


def test_box_ordner_wird_nie_cover_pfad(tmp_path):
    serie = tmp_path / "Serie"
    (serie / ".box" / "a.mp3").mkdir(parents=True)
    (serie / ".box" / "a.mp3" / "001.mp3").write_bytes(b"x")
    assert cover._erste_datei(serie, ".box") is None
    assert cover._erste_datei(serie, ".versteckt") is None


# --------------------------------------------------------------------------
# Teil 2: der Dienst mit echtem ffmpeg
# --------------------------------------------------------------------------


def erzeuge_lang(pfad: Path, dauer: int = 600, kbit: int = 192, kanaele: int = 2, gain: bool = True, kapitel: list[tuple[int, int, str]] | None = None, pausen: bool = True, xing: bool = True) -> Path:
    """Eine lange mp3: Sinus, alle 100 s eine Pause von 1,5 s (``silencedetect`` findet sie), optional ReplayGain-Tags und Kapitel."""
    pfad.parent.mkdir(parents=True, exist_ok=True)
    cmd = [FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=frequency=440:duration={dauer}"]
    if kapitel is not None or gain:
        meta = pfad.with_suffix(".ffmeta")
        zeilen = [";FFMETADATA1"]
        if gain:
            zeilen += ["REPLAYGAIN_TRACK_GAIN=-3.00 dB", "REPLAYGAIN_TRACK_PEAK=0.900000"]
        for a, e, titel in kapitel or []:
            zeilen += ["[CHAPTER]", "TIMEBASE=1/1000", f"START={a * 1000}", f"END={e * 1000}", f"title={titel}"]
        meta.write_text("\n".join(zeilen) + "\n", encoding="utf-8")
        cmd += ["-i", str(meta), "-map", "0:a", "-map_metadata", "1"]
    if pausen:
        cmd += ["-af", "volume=0:enable='lt(mod(t,100),1.5)'"]
    cmd += ["-ac", str(kanaele), "-c:a", "libmp3lame", "-b:a", f"{kbit}k"] + ([] if xing else ["-write_xing", "0"]) + ["-id3v2_version", "3", str(pfad)]
    subprocess.run(cmd, check=True, capture_output=True)
    return pfad


def erzeuge_vbr(pfad: Path, dauer: int = 600, xing: bool = False) -> Path:
    """Eine lange VBR-mp3 **ohne Xing-Kopf** (``-write_xing 0``): ``ffprobe`` schätzt Dauer und Bitrate aus den ersten Rahmen und liegt weit daneben (CH-2)."""
    pfad.parent.mkdir(parents=True, exist_ok=True)
    filt = (
        "[1]volume='if(lt(mod(t,200),90),1,0.02)':eval=frame[n];"
        "[0][n]amix=inputs=2:duration=first:normalize=0,volume='if(lt(mod(t,100),1.5),0,1)':eval=frame[o]"
    )
    cmd = [FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=frequency=440:duration={dauer}", "-f", "lavfi", "-i", f"anoisesrc=d={dauer}:amplitude=0.3:c=pink"]
    cmd += ["-filter_complex", filt, "-map", "[o]", "-c:a", "libmp3lame", "-q:a", "4", "-write_xing", "1" if xing else "0", "-metadata", "REPLAYGAIN_TRACK_GAIN=-3.00 dB", "-metadata", "REPLAYGAIN_TRACK_PEAK=0.900000", "-id3v2_version", "3", str(pfad)]
    subprocess.run(cmd, check=True, capture_output=True)
    return pfad


def dekodierte_dauer(pfad: Path) -> float:
    """Die wahre Dauer: vollständig dekodieren (Hundertstel)."""
    aus = subprocess.run([FFMPEG, "-nostdin", "-v", "error", "-stats", "-i", str(pfad), "-f", "null", "-"], capture_output=True, check=True).stderr.decode()
    h, m, sek = re.findall(r"time=(\d+):(\d+):(\d+\.\d+)", aus)[-1]
    return int(h) * 3600 + int(m) * 60 + float(sek)


def format_tags(pfad: Path) -> dict[str, str]:
    """Alle Tags der Datei, wie ``ffprobe`` sie roh liefert (Schlüssel klein)."""
    aus = subprocess.run(
        [str(Path(FFMPEG).with_name("ffprobe")), "-v", "error", "-show_entries", "format_tags", "-of", "json", str(pfad)], capture_output=True, check=True
    ).stdout
    return {k.lower(): v for k, v in (json.loads(aus).get("format", {}).get("tags") or {}).items()}


@pytest.fixture(scope="session")
def quellen(tmp_path_factory):
    if FFMPEG is None:
        pytest.skip("ffmpeg fehlt")
    w = tmp_path_factory.mktemp("boxkopie_quellen")
    return {
        "stereo": erzeuge_lang(w / "stereo.mp3"),
        "kapitel": erzeuge_lang(w / "kapitel.mp3", kapitel=[(0, 170, "Eins"), (170, 420, "Zwei"), (420, 600, "Drei")]),
        "copy": erzeuge_lang(w / "copy.mp3", kbit=128),
        "ohne_gain": erzeuge_lang(w / "ohne_gain.mp3", gain=False),
        "ohne_pausen_copy": erzeuge_lang(w / "ohne_pausen.mp3", kbit=128, pausen=False),
        "vbr": erzeuge_vbr(w / "vbr.mp3"),
        "vbr_xing": erzeuge_vbr(w / "vbr_xing.mp3", xing=True),
        "cbr_ohne_kopf": erzeuge_lang(w / "cbr_ohne_kopf.mp3", kbit=128, xing=False),
    }


@pytest.fixture(autouse=True)
def boxkopie_zeiten(monkeypatch):
    """Kurze Zeiten und eine kleine Schwelle (die Test-Dateien sind klein); der Bestandslauf startet nie von selbst."""
    monkeypatch.setattr(boxkopie, "BOXKOPIE_AB_BYTES", 1000)
    monkeypatch.setattr(boxkopie, "BOXKOPIE_BESTAND_VERZOEGERUNG_S", 10**6)
    monkeypatch.setattr(boxkopie, "BOXKOPIE_LOESCH_FRIST_S", 0.05)
    monkeypatch.setattr(boxkopie, "BOXKOPIE_BESTAND_WARTEN_S", 0.05)


@pytest.fixture
async def mit_box(integration, box_fabrik):
    """Eine Box, die ``boxkopie`` meldet (R6)."""
    box = box_fabrik("box1")
    await box.online()
    await box.status(box_faehig=["boxkopie"])
    return box


def lege_serie(nas, ordner, sid, dateien_map, kurz=()):
    """``dateien_map``: Folge -> Quelle (Pfad der Vorlage). Legt die Serie an; ``kurz``: weitere kleine mp3-Folgen (Namen) mit Inhalt der Vorlage ``lege_mp3``."""
    pfad = nas.serie(ordner, sid, ordner, list(dateien_map) + list(kurz))
    for folge, quelle in dateien_map.items():
        shutil.copyfile(quelle, pfad / folge)
    return pfad


async def richte_ein(hub, sid, dauern):
    await hub.medien.pruefen()
    for folge, d in dauern.items():
        hub.medieninfo.setze_dauer(sid, folge, d)


async def baue_alles(hass, hub):
    await hub.boxkopie.bestandslauf()
    await hub.boxkopie.warte_auf_ende()
    await hass.async_block_till_done()


def stuecke_von(pfad: Path, folge: str) -> dict[str, Any]:
    return json.loads((pfad / ".box" / folge / "stuecke.json").read_text(encoding="utf-8"))


@braucht_ffmpeg
async def test_selbstpruefung_hello_und_fachlicher_grund(integration, hass, hass_ws_client):
    api = await hass_ws_client(hass)
    h = await ok(api, "hello", v=1)
    assert integration.boxkopie.verfuegbar and "boxkopie" in h["faehigkeiten"]
    assert h["grenzen"]["boxkopie_grund"] is None and h["grenzen"]["boxkopie_schlange"] == {"dateien": 0, "bytes": 0}  # ohne ``*_max`` (P40)
    integration.boxkopie.faehig = boxkopie_plan.lese_faehigkeiten("/x/ffmpeg", "/x/ffprobe", "", boxkopie_plan_filter(), boxkopie_plan_muxer(), "")
    h = await ok(api, "hello", v=1)
    assert "boxkopie" in h["faehigkeiten"] and h["grenzen"]["boxkopie_grund"] == "nur_schneiden"  # Fähigkeit da, aber ohne ``libmp3lame`` nur schneiden (P51)
    integration.boxkopie.faehig = Faehigkeiten()
    h = await ok(api, "hello", v=1)
    assert "boxkopie" not in h["faehigkeiten"] and h["grenzen"]["boxkopie_grund"] == "kein_ffprobe" and "boxkopie_schlange" not in h["grenzen"]
    integration.boxkopie.faehig = Faehigkeiten("/x/ffmpeg", "/x/ffprobe", False, True, False)
    assert (await ok(api, "hello", v=1))["grenzen"]["boxkopie_grund"] == "kein_silencedetect"


def boxkopie_plan_filter():
    return " ... silencedetect A->A Detect silence.\n"


def boxkopie_plan_muxer():
    return "  E segment segment\n"


@braucht_ffmpeg
async def test_selbstpruefung_ruft_ffmpeg_ohne_shell_auf_und_protokolliert(hass, integration, caplog):
    caplog.set_level("INFO")
    aufrufe: list[list[str]] = []
    echt = subprocess.run

    def merke(args, **kw):
        aufrufe.append(list(args))
        assert kw.get("shell") in (None, False) and kw.get("timeout")
        return echt(args, **kw)

    import unittest.mock as m

    with m.patch.object(boxkopie.subprocess, "run", merke):
        await integration.boxkopie.async_start()
    assert [a[-1] for a in aufrufe][:3] == ["-encoders", "-filters", "-muxers"] and aufrufe[3][-2:] == ["-h", "encoder=libmp3lame"]
    assert any("Box-Kopien:" in r.getMessage() and "ffprobe=" in r.getMessage() for r in caplog.records)


@braucht_ffmpeg
async def test_ohne_box_mit_boxkopie_passiert_nichts(hass, integration, nas, quellen, box_fabrik):
    lege_serie(nas, "Lang", "s1", {"lang.mp3": quellen["stereo"]})
    await richte_ein(integration, "s1", {"lang.mp3": 600})
    box = box_fabrik("box1")
    await box.online()
    await box.status()  # meldet keine ``box_faehig``
    assert not integration.boxkopie.darf_neu_anlegen
    await baue_alles(hass, integration)
    assert not (nas.medien / "Lang" / ".box").exists()
    assert integration.medieninfo.boxkopie("s1", "lang.mp3") is None
    assert integration.boxkopie.folge_zustand("s1", "lang.mp3") is None and integration.boxkopie.schlange_zaehler() == {"dateien": 0, "bytes": 0}
    integration.boxkopie.neu_einsortiert("s1", ["lang.mp3"])
    integration.boxkopie.anstossen("s1")
    await baue_alles(hass, integration)
    assert not (nas.medien / "Lang" / ".box").exists()


@braucht_ffmpeg
async def test_bestandslauf_baut_die_kopie_nach_4_2(hass, integration, nas, quellen, mit_box, hass_ws_client):
    pfad = lege_serie(nas, "Lang", "s1", {"lang.mp3": quellen["stereo"]})
    await richte_ein(integration, "s1", {"lang.mp3": 600})
    zaehler: list[Any] = []
    echt = boxkopie.baue_kopie

    def beobachte(auftrag, *a):
        zaehler.append(integration.boxkopie.schlange_zaehler())
        return echt(auftrag, *a)

    import unittest.mock as m

    with m.patch.object(boxkopie, "baue_kopie", beobachte):
        await baue_alles(hass, integration)
    assert zaehler and zaehler[0]["dateien"] == 1 and zaehler[0]["bytes"] == (pfad / "lang.mp3").stat().st_size  # der laufende Auftrag zählt mit
    doc = stuecke_von(pfad, "lang.mp3")
    assert boxkopie_plan.pruefe_stuecke(doc) == [] and box_pruefer()(doc) == []  # HA und Box prüfen gleich
    assert doc["kopie_art"] == "abschnitte" and doc["kbit"] == 128
    st = (pfad / "lang.mp3").stat()
    assert doc["quelle"] == {"bytes": st.st_size, "mtime_ns": st.st_mtime_ns, "dauer_s": pytest.approx(600, abs=0.5)}
    assert len(doc["stuecke"]) == 3 and [s["datei"] for s in doc["stuecke"]] == ["001.mp3", "002.mp3", "003.mp3"]  # Pausen bei 100 s, 400 s: Schnitte nahe 120 s und 420 s
    assert doc["stuecke"][0]["dauer_s"] == pytest.approx(100.8, abs=1.5)
    assert sum(s["dauer_s"] for s in doc["stuecke"]) == pytest.approx(600, abs=2)
    for s in doc["stuecke"]:  # gemessen: die Dateien auf der Platte stimmen mit ``stuecke.json``
        datei = pfad / ".box" / "lang.mp3" / s["datei"]
        assert datei.stat().st_size == s["bytes"]
        probe = ffprobe.probe_datei(datei, "mp3", programm=integration.boxkopie.faehig.ffprobe)
        assert probe.dauer_s == pytest.approx(s["dauer_s"], abs=0.1) and probe.kanaele == 2 and probe.codec == "mp3"
        assert probe.tags.get("replaygain_track_gain") == "-3.00 dB", "ReplayGain-Tags je Stück (HA1)"
    assert not [p for p in (pfad / ".box").iterdir() if "@" in p.name]
    assert not (integration.boxkopie.tmp_wurzel.exists() and list(integration.boxkopie.tmp_wurzel.iterdir()))  # das HA-Temp ist leer
    k = integration.medieninfo.boxkopie("s1", "lang.mp3")
    assert k["zustand"] == "fertig" and k["stuecke"] == 3 and k["bytes"] == sum(s["bytes"] for s in doc["stuecke"]) and "grund" not in k
    assert integration.boxkopie.kopien_von("s1") == {"lang.mp3": k["bytes"] + 4 * AUSWAHL_TRACK_BYTES}
    assert integration.boxkopie.folge_zustand("s1", "lang.mp3") == {"zustand": "fertig", "kopie_art": "abschnitte", "stuecke": 3, "bytes": k["bytes"]}
    api = await hass_ws_client(hass)
    serie = await ok(api, "serie/get", serie_id="s1")
    assert serie["folgen"][0]["boxkopie"]["zustand"] == "fertig"
    assert integration.boxkopie.schlange_zaehler() == {"dateien": 0, "bytes": 0}


@braucht_ffmpeg
async def test_kapitel_schneiden_an_den_kapitelanfaengen(hass, integration, nas, quellen, mit_box):
    pfad = lege_serie(nas, "Kap", "s2", {"buch.mp3": quellen["kapitel"]})
    await richte_ein(integration, "s2", {"buch.mp3": 600})
    await baue_alles(hass, integration)
    doc = stuecke_von(pfad, "buch.mp3")
    assert doc["kopie_art"] == "kapitel" and box_pruefer()(doc) == []
    assert [(s["kapitel"], s["titel"]) for s in doc["stuecke"]] == [(1, "Eins"), (2, "Zwei"), (3, "Drei")]
    assert [s["start_s"] for s in doc["stuecke"]] == pytest.approx([0, 170, 420], abs=1.0)  # Kapitelanfänge, mitten im Ton (kein Pausenschnitt)
    assert integration.medieninfo.boxkopie("s2", "buch.mp3")["kopie_art"] == "kapitel"


@braucht_ffmpeg
async def test_copy_zweig_schneidet_nur_und_nie_hart(hass, integration, nas, quellen, mit_box):
    """Seit B-212 nur noch der Rückfall ohne ``libmp3lame`` (sonst wird immer neu kodiert)."""
    d = integration.boxkopie
    d.faehig = Faehigkeiten(d.faehig.programm, d.faehig.ffprobe, kodieren=False, segment=True, silencedetect=True)
    pfad = lege_serie(nas, "Copy", "s3", {"c.mp3": quellen["copy"], "stumm.mp3": quellen["ohne_pausen_copy"]})
    await richte_ein(integration, "s3", {"c.mp3": 600, "stumm.mp3": 600})
    await baue_alles(hass, integration)
    doc = stuecke_von(pfad, "c.mp3")
    assert doc["kbit"] is None and box_pruefer()(doc) == []  # 128 kbit/s: nur schneiden, ohne neu zu kodieren
    assert len(doc["stuecke"]) >= 2 and sum(s["dauer_s"] for s in doc["stuecke"]) == pytest.approx(600, abs=2)
    stumm = stuecke_von(pfad, "stumm.mp3")  # keine Pause irgendwo: kein harter Schnitt, ein Stück
    assert stumm["kbit"] is None and len(stumm["stuecke"]) == 1
    assert integration.medieninfo.boxkopie("s3", "stumm.mp3")["zustand"] == "fertig"


@braucht_ffmpeg
async def test_ohne_replaygain_wird_sofort_ohne_tags_gebaut(hass, integration, nas, quellen, mit_box):
    """P57: kein Warten auf die Lautstärke-Messung; ein Original ohne Tags bekommt sofort eine Kopie ohne Tags (Grund ``ohne_lautheit``)."""
    pfad = lege_serie(nas, "Leise", "s4", {"l.mp3": quellen["ohne_gain"]})
    await richte_ein(integration, "s4", {"l.mp3": 600})
    await baue_alles(hass, integration)
    k = integration.medieninfo.boxkopie("s4", "l.mp3")
    assert k["zustand"] == "fertig" and k["grund"] == "ohne_lautheit"
    assert integration.boxkopie.folge_zustand("s4", "l.mp3")["grund"] == "ohne_lautheit"
    assert integration.boxkopie.kopien_von("s4")
    doc = stuecke_von(pfad, "l.mp3")
    assert box_pruefer()(doc) == []
    probe = ffprobe.probe_datei(pfad / ".box" / "l.mp3" / "001.mp3", "mp3", programm=integration.boxkopie.faehig.ffprobe)
    assert "replaygain_track_gain" not in probe.tags
    assert not hasattr(integration.boxkopie, "_plane_lautheit") and not hasattr(boxkopie, "BOXKOPIE_LAUTHEIT_MAX_S")


@braucht_ffmpeg
async def test_alter_eintrag_wartet_auf_lautheit_wird_im_bestandslauf_gebaut(hass, integration, nas, quellen, mit_box):
    """P57: Einträge aus der Zeit des Wartens (so im echten HA gespeichert) zählen als Kandidaten und werden ohne Zutun gebaut."""
    pfad = lege_serie(nas, "Alt", "s43", {"a.mp3": quellen["ohne_gain"]})
    await richte_ein(integration, "s43", {"a.mp3": 600})
    st = (pfad / "a.mp3").stat()
    integration.medieninfo.setze_boxkopie("s43", "a.mp3", "wartet_auf_lautheit", {"bytes": st.st_size, "mtime_ns": st.st_mtime_ns, "dauer_s": 600.0}, zeit="2026-12-06T10:00:00Z")
    assert integration.boxkopie.kopien_von("s43") == {}
    await baue_alles(hass, integration)
    k = integration.medieninfo.boxkopie("s43", "a.mp3")
    assert k["zustand"] == "fertig" and (pfad / ".box" / "a.mp3" / "stuecke.json").is_file()


@braucht_ffmpeg
async def test_lautheit_wartet_behaelt_die_erste_zeit(integration):
    q = {"bytes": 5, "mtime_ns": 7}
    integration.medieninfo.setze_boxkopie("s", "f", "wartet_auf_lautheit", q, zeit="2026-12-06T10:00:00Z")
    integration.medieninfo.setze_boxkopie("s", "f", "wartet_auf_lautheit", q)
    assert integration.medieninfo.boxkopie("s", "f")["zeit"] == "2026-12-06T10:00:00Z"
    integration.medieninfo.setze_boxkopie("s", "f", "wartet_auf_lautheit", {"bytes": 6, "mtime_ns": 7})  # anderes Original: neue Zeit
    assert integration.medieninfo.boxkopie("s", "f")["zeit"] != "2026-12-06T10:00:00Z"


def fake_programm(tmp_path: Path, koerper: str) -> str:
    p = tmp_path / "ffmpeg-attrappe"
    p.write_text(f"#!/bin/sh\n{koerper}\n", encoding="utf-8")
    p.chmod(p.stat().st_mode | stat.S_IEXEC)
    return str(p)


@braucht_ffmpeg
async def test_fehlerhafter_lauf_wird_fehler_mit_grund_ein_versuch_je_start(hass, integration, nas, quellen, mit_box, tmp_path, monkeypatch, hass_ws_client):
    lege_serie(nas, "Kaputt", "s5", {"k.mp3": quellen["stereo"]})
    await richte_ein(integration, "s5", {"k.mp3": 600})
    echt = integration.boxkopie.faehig
    integration.boxkopie.faehig = Faehigkeiten(fake_programm(tmp_path, "echo kaputt >&2; exit 1"), echt.ffprobe, True, True, True)
    await baue_alles(hass, integration)
    k = integration.medieninfo.boxkopie("s5", "k.mp3")
    assert k["zustand"] == "fehler" and k["grund"] == "kodieren_fehlgeschlagen"
    assert integration.boxkopie.folge_zustand("s5", "k.mp3") == {"zustand": "fehler", "grund": "kodieren_fehlgeschlagen"}
    assert not (nas.medien / "Kaputt" / ".box").exists()
    # in diesem Start nicht noch einmal (6 h Wiederholung)
    integration.boxkopie.faehig = echt
    await baue_alles(hass, integration)
    assert integration.medieninfo.boxkopie("s5", "k.mp3")["zustand"] == "fehler"
    # Befehl 45 mit ``kopie = box`` baut neu
    api = await hass_ws_client(hass)
    assert (await ok(api, "hoerkopie/neu_erzeugen", kopie="box"))["eingereiht"] == 1
    await integration.boxkopie.warte_auf_ende()
    await asyncio.sleep(0.2)
    await integration.boxkopie.warte_auf_ende()
    await hass.async_block_till_done()
    assert integration.medieninfo.boxkopie("s5", "k.mp3")["zustand"] == "fertig"


@braucht_ffmpeg
async def test_zeitgrenze_je_prozess(hass, integration, nas, quellen, mit_box, tmp_path, monkeypatch):
    lege_serie(nas, "Lahm", "s6", {"l.mp3": quellen["stereo"]})
    await richte_ein(integration, "s6", {"l.mp3": 600})
    echt = integration.boxkopie.faehig
    # ``silencedetect`` darf laufen (echtes ffmpeg), der Kodier-Lauf hängt: dort greift die eigene Zeitgrenze
    kuenstlich = fake_programm(tmp_path, f'case "$*" in *silencedetect*) exec {echt.programm} "$@";; *) sleep 20;; esac')
    integration.boxkopie.faehig = Faehigkeiten(kuenstlich, echt.ffprobe, True, True, True)
    monkeypatch.setattr(boxkopie, "BOXKOPIE_ZEIT_SOCKEL_S", 1)
    monkeypatch.setattr(boxkopie, "BOXKOPIE_KODIEREN_FAKTOR", 0)
    monkeypatch.setattr(boxkopie, "BOXKOPIE_PAUSEN_FAKTOR", 0)
    t0 = time.monotonic()
    await baue_alles(hass, integration)
    assert time.monotonic() - t0 < 15
    k = integration.medieninfo.boxkopie("s6", "l.mp3")
    assert k["zustand"] == "fehler" and k["grund"] == "zeitgrenze"
    assert not (nas.medien / "Lahm" / ".box").exists()


@braucht_ffmpeg
async def test_kontingent_und_zu_lang_und_kein_speicher(hass, integration, nas, quellen, mit_box, monkeypatch):
    lege_serie(nas, "Kont", "s7", {"k.mp3": quellen["stereo"]})
    await richte_ein(integration, "s7", {"k.mp3": 600})
    integration.medieninfo.setze_boxkopie("andere", "x.mp3", "fertig", {"bytes": 1, "mtime_ns": 1}, kopie_art="abschnitte", stuecke=1, bytes_=600 * 1000**3)  # über dem Kontingent von 500 GB (Tobias, 10.12.)
    await baue_alles(hass, integration)
    k = integration.medieninfo.boxkopie("s7", "k.mp3")
    assert k["zustand"] == "fehler" and k["grund"] == "kontingent" and not (nas.medien / "Kont" / ".box").exists()
    integration.medieninfo.loesche_boxkopie("andere", "x.mp3")
    integration.medieninfo.loesche_boxkopie("s7", "k.mp3")
    monkeypatch.setattr(boxkopie, "DAUER_DECKEL_S", 100)  # länger als der Deckel: nie bauen
    await baue_alles(hass, integration)
    assert integration.medieninfo.boxkopie("s7", "k.mp3")["grund"] == "zu_lang"
    integration.medieninfo.loesche_boxkopie("s7", "k.mp3")
    monkeypatch.setattr(boxkopie, "DAUER_DECKEL_S", 10**6)
    monkeypatch.setattr(dateien, "freier_platz", lambda _p: 1000)  # kein Platz für die Kopie plus Reserve
    integration.boxkopie._versucht.clear()
    await baue_alles(hass, integration)
    assert integration.medieninfo.boxkopie("s7", "k.mp3")["grund"] == "kein_speicher"


@braucht_ffmpeg
async def test_nas_weg_pausiert_und_fortsetzen_baut(hass, integration, nas, quellen, mit_box):
    pfad = lege_serie(nas, "Nas", "s8", {"n.mp3": quellen["stereo"]})
    await richte_ein(integration, "s8", {"n.mp3": 600})
    auftrag = integration.boxkopie._ist_kandidat("s8", "n.mp3")
    assert auftrag is not None
    weg = nas.basis / "medien-weg"
    nas.medien.rename(weg)
    integration.boxkopie._einreihen(auftrag, vorn=False, ausloeser=boxkopie.BESTAND)
    await integration.boxkopie.warte_auf_ende()
    assert integration.boxkopie._pausiert and integration.boxkopie.schlange_zaehler()["dateien"] == 1  # bleibt in der Schlange, kein Fehler gemerkt
    assert integration.medieninfo.boxkopie("s8", "n.mp3") is None
    weg.rename(nas.medien)
    integration.boxkopie.fortsetzen()
    await integration.boxkopie.warte_auf_ende()
    await hass.async_block_till_done()
    assert integration.medieninfo.boxkopie("s8", "n.mp3")["zustand"] == "fertig" and (pfad / ".box" / "n.mp3" / "stuecke.json").is_file()


@braucht_ffmpeg
async def test_wiedergefunden_die_platte_gilt(hass, integration, nas, quellen, mit_box, monkeypatch):
    pfad = lege_serie(nas, "Wied", "s9", {"w.mp3": quellen["stereo"]})
    await richte_ein(integration, "s9", {"w.mp3": 600})
    await baue_alles(hass, integration)
    vorher = stuecke_von(pfad, "w.mp3")
    integration.medieninfo.loesche_boxkopie("s9", "w.mp3")  # der Store ist weg (neu eingerichtet), die Kopie liegt noch da
    assert integration.boxkopie.kopien_von("s9") == {}

    def nicht_bauen(*_a):
        raise AssertionError("es darf nicht neu gebaut werden")

    monkeypatch.setattr(boxkopie, "baue_kopie", nicht_bauen)
    await baue_alles(hass, integration)
    k = integration.medieninfo.boxkopie("s9", "w.mp3")
    assert k["zustand"] == "fertig" and k["stuecke"] == len(vorher["stuecke"]) and stuecke_von(pfad, "w.mp3") == vorher
    assert integration.boxkopie.kopien_von("s9")


@braucht_ffmpeg
async def test_original_veraltet_nimmt_die_folge_aus_kopien_loescht_und_baut_neu(hass, integration, nas, quellen, mit_box):
    pfad = lege_serie(nas, "Alt", "s10", {"a.mp3": quellen["stereo"]})
    await richte_ein(integration, "s10", {"a.mp3": 600})
    await baue_alles(hass, integration)
    assert integration.boxkopie.kopien_von("s10")
    alt = stuecke_von(pfad, "a.mp3")
    shutil.copyfile(quellen["copy"], pfad / "a.mp3")  # das Original wird ersetzt (anderer Inhalt, andere Größe)
    await integration.medien.pruefen()  # ``nach_pruefung``: ``quelle`` gegen ``stat``
    await integration.boxkopie.warte_auf_ende()
    assert integration.medieninfo.boxkopie("s10", "a.mp3") is None or integration.medieninfo.boxkopie("s10", "a.mp3")["quelle"]["bytes"] != alt["quelle"]["bytes"]
    await warte_auf(hass, lambda: (m := integration.medieninfo.boxkopie("s10", "a.mp3")) is not None and m["zustand"] == "fertig" and m["quelle"]["bytes"] == (pfad / "a.mp3").stat().st_size, 3000)  # bis 60 s: seit B-212 wird immer neu kodiert, das dauert auf dem CI-Rechner länger
    neu = stuecke_von(pfad, "a.mp3")
    assert neu["quelle"]["bytes"] == (pfad / "a.mp3").stat().st_size != alt["quelle"]["bytes"] and neu["kbit"] == 128  # B-212: auch ein Original mit 128 kbit/s wird neu kodiert
    assert box_pruefer()(neu) == [] and not [p for p in (pfad / ".box").iterdir() if "@" in p.name]


@braucht_ffmpeg
async def test_folge_loeschen_erst_aus_kopien_dann_nach_der_frist_die_dateien(hass, integration, nas, quellen, mit_box, lege_mp3, monkeypatch):
    pfad = lege_serie(nas, "Del", "s11", {"d.mp3": quellen["stereo"]})
    lege_mp3(pfad / "kurz.mp3")
    folgen = nas.serie_json("Del")
    folgen["folgen"] = ["d.mp3", "kurz.mp3"]
    (pfad / "serie.json").write_text(json.dumps(folgen), encoding="utf-8")
    await richte_ein(integration, "s11", {"d.mp3": 600})
    await integration.zuordnung_setzen("e0040312345678ab", {"typ": "serie", "serie": "s11"})
    await baue_alles(hass, integration)
    await integration.auswahl.neu_berechnen()
    await hass.async_block_till_done()
    v = integration.auswahl.veroeffentlicht
    # (seit P57 bekommt auch die kleine ``kurz.mp3`` ohne Lautstärke-Tags sofort eine Kopie)
    assert any(e["serie"] == "s11" and "d.mp3" in (e.get("kopien") or []) for e in v["eintraege"])
    monkeypatch.setattr(boxkopie, "BOXKOPIE_LOESCH_FRIST_S", 0.5)
    rev = integration.auswahl.revision
    await integration.medien.folge_loeschen("s11", "d.mp3", True, None)
    # sofort aus ``kopien`` und neu veröffentlicht ...
    assert integration.medieninfo.boxkopie("s11", "d.mp3") is None
    await integration.auswahl.neu_berechnen()
    await hass.async_block_till_done()
    assert integration.auswahl.revision > rev
    assert all("d.mp3" not in (e.get("kopien") or []) for e in box_auswahl(mit_box)["eintraege"] if e["serie"] == "s11")
    # ... und die Dateien liegen noch, bis die Frist nach dem Veröffentlichen um ist
    assert (pfad / ".box" / "d.mp3" / "stuecke.json").exists()
    await warte_auf(hass, lambda: not (pfad / ".box" / "d.mp3").exists(), 200)
    assert integration.boxkopie._loeschungen == []


def box_auswahl(box):
    return box.nachrichten("tobibox/auswahl")[-1]


@braucht_ffmpeg
async def test_folge_loeschen_ohne_kopie_aendert_nichts(hass, integration, nas, lege_mp3, mit_box):
    pfad = nas.serie("Klein", "s12", "Klein", ["k.mp3", "l.mp3"])
    lege_mp3(pfad / "k.mp3")
    lege_mp3(pfad / "l.mp3")
    await integration.medien.pruefen()
    await integration.medien.folge_loeschen("s12", "k.mp3", True, None)
    assert integration.boxkopie._loeschungen == [] and not (pfad / ".box").exists()


@braucht_ffmpeg
async def test_verschieben_loescht_die_kopie_in_der_quelle_und_baut_im_ziel(hass, integration, nas, quellen, mit_box, lege_mp3):
    pfad = lege_serie(nas, "Von", "s13", {"v.mp3": quellen["stereo"]})
    lege_mp3(pfad / "rest.mp3")
    d = nas.serie_json("Von")
    d["folgen"] = ["v.mp3", "rest.mp3"]
    (pfad / "serie.json").write_text(json.dumps(d), encoding="utf-8")
    ziel = nas.serie("Nach", "s14", "Nach", ["z.mp3"])
    lege_mp3(ziel / "z.mp3")
    await richte_ein(integration, "s13", {"v.mp3": 600})
    await baue_alles(hass, integration)
    assert (pfad / ".box" / "v.mp3" / "stuecke.json").exists()
    await integration.medien.folge_verschieben("s13", "v.mp3", "s14", True, None)
    assert integration.medieninfo.boxkopie("s13", "v.mp3") is None  # nie mitbewegt
    await warte_auf(hass, lambda: not (pfad / ".box" / "v.mp3").exists(), 200)
    # im Ziel entsteht eine neue Kopie (die Dauer kennt der Store nach ``uebertrage_folge``)
    await warte_auf(hass, lambda: (m := integration.medieninfo.boxkopie("s14", "v.mp3")) is not None and m["zustand"] == "fertig",3000)  # bis 60 s: der Bau im Ziel dauert auf dem CI-Rechner länger als 6 s
    assert (ziel / ".box" / "v.mp3" / "stuecke.json").is_file()


@braucht_ffmpeg
async def test_zusammenfuehren_bereinigt_box_der_quelle_vor_dem_papierkorb(hass, integration, nas, quellen, mit_box, lege_mp3):
    pfad = lege_serie(nas, "Quelle", "s15", {"q.mp3": quellen["stereo"]})
    ziel = nas.serie("Ziel", "s16", "Ziel", ["z.mp3"])
    lege_mp3(ziel / "z.mp3")
    await richte_ein(integration, "s15", {"q.mp3": 600})
    await baue_alles(hass, integration)
    assert (pfad / ".box").is_dir()
    r = await integration.medien.serien_zusammenfuehren("s15", "s16", True, None, None)
    inhalt = nas.papierkorb / r["eintrag"]["id"] / "inhalt"
    assert not list(inhalt.rglob(".box")), "die Quelle geht ohne ``.box`` in den Papierkorb"
    assert integration.medieninfo.boxkopie("s15", "q.mp3") is None
    await warte_auf(hass, lambda: (m := integration.medieninfo.boxkopie("s16", "q.mp3")) is not None and m["zustand"] == "fertig",3000)  # bis 60 s: der Bau im Ziel dauert auf dem CI-Rechner länger als 6 s
    assert (ziel / ".box" / "q.mp3" / "stuecke.json").is_file()


@braucht_ffmpeg
async def test_papierkorb_rechnet_box_mit_und_wiederherstellen_findet_die_kopie_wieder(hass, integration, nas, quellen, mit_box, lege_mp3):
    pfad = lege_serie(nas, "Korb", "s17", {"k.mp3": quellen["stereo"]})
    await richte_ein(integration, "s17", {"k.mp3": 600})
    await baue_alles(hass, integration)
    doc = stuecke_von(pfad, "k.mp3")
    box_bytes = sum(p.stat().st_size for p in (pfad / ".box").rglob("*") if p.is_file())
    original = (pfad / "k.mp3").stat().st_size
    r = await integration.medien.serie_loeschen("s17", True, None)
    e = r["eintrag"]
    assert e["groesse_bytes"] >= original + box_bytes and e["tracks"] >= 1 + len(doc["stuecke"])  # ``.box`` zählt mit (data-model 9)
    assert integration.medieninfo.boxkopie("s17", "k.mp3") is None
    await integration.medien.papierkorb_wiederherstellen(e["id"], None)
    await integration.boxkopie.warte_auf_ende()
    await warte_auf(hass, lambda: (m := integration.medieninfo.boxkopie("s17", "k.mp3")) is not None and m["zustand"] == "fertig", 300)  # wiedergefunden, nicht neu gebaut
    assert stuecke_von(nas.medien / "Korb", "k.mp3") == doc


@braucht_ffmpeg
async def test_papierkorb_einer_serie_ohne_box_bleibt_wie_bisher(hass, integration, nas, lege_mp3):
    pfad = nas.serie("Roh", "s18", "Roh", ["r.mp3"])
    lege_mp3(pfad / "r.mp3")
    await integration.medien.pruefen()
    alt = (pfad / "r.mp3").stat().st_size + (pfad / "serie.json").stat().st_size
    r = await integration.medien.serie_loeschen("s18", True, None)
    assert r["eintrag"]["groesse_bytes"] == alt and r["eintrag"]["tracks"] == 1


@braucht_ffmpeg
async def test_aufraeumen_im_bestandslauf_nur_nach_gelungener_pruefung(hass, integration, nas, quellen, mit_box):
    pfad = lege_serie(nas, "Reste", "s19", {"r.mp3": quellen["stereo"]})
    await richte_ein(integration, "s19", {"r.mp3": 600})
    (pfad / ".box" / "waise.mp3").mkdir(parents=True)
    (pfad / ".box" / "waise.mp3" / "001.mp3").write_bytes(b"x")
    (pfad / ".box" / "r.mp3@ab12").mkdir()
    integration.medien.geprueft_am = None  # keine gelungene Prüfung: nichts löschen
    await integration.boxkopie.bestandslauf()
    assert (pfad / ".box" / "waise.mp3").exists()
    integration.medien.geprueft_am = "2026-12-07T10:00:00Z"
    await baue_alles(hass, integration)
    assert not (pfad / ".box" / "waise.mp3").exists() and not (pfad / ".box" / "r.mp3@ab12").exists()
    assert (pfad / ".box" / "r.mp3" / "stuecke.json").exists()


@braucht_ffmpeg
async def test_bestandslauf_pausiert_waehrend_eingang_oder_pruefung(hass, integration, nas, quellen, mit_box):
    lege_serie(nas, "Wart", "s20", {"w.mp3": quellen["stereo"]})
    await richte_ein(integration, "s20", {"w.mp3": 600})
    integration.medien.pruefung_laeuft = True
    await integration.boxkopie.bestandslauf()
    assert integration.boxkopie.schlange_zaehler()["dateien"] == 0 and integration.boxkopie._bestand_abbruch is not None  # später wieder
    integration.boxkopie._bestand_abbruch()
    integration.boxkopie._bestand_abbruch = None
    integration.medien.pruefung_laeuft = False
    await baue_alles(hass, integration)
    assert integration.medieninfo.boxkopie("s20", "w.mp3")["zustand"] == "fertig"


@braucht_ffmpeg
async def test_neu_einsortiert_und_anstossen_bauen_im_hintergrund(hass, integration, nas, quellen, mit_box):
    lege_serie(nas, "Neu", "s21", {"n.mp3": quellen["stereo"]})
    await richte_ein(integration, "s21", {"n.mp3": 600})
    integration.boxkopie.neu_einsortiert("s21", ["n.mp3"])
    await warte_auf(hass, lambda: (m := integration.medieninfo.boxkopie("s21", "n.mp3")) is not None and m["zustand"] == "fertig",3000)  # bis 60 s: der Bau im Ziel dauert auf dem CI-Rechner länger als 6 s


@braucht_ffmpeg
async def test_gebraucht_kommt_vorn_in_die_schlange(hass, integration, nas, quellen, mit_box, monkeypatch):
    lege_serie(nas, "Zwei", "s22", {"a.mp3": quellen["stereo"], "b.mp3": quellen["copy"]})
    await richte_ein(integration, "s22", {"a.mp3": 600, "b.mp3": 600})
    monkeypatch.setattr(integration.boxkopie, "_starte", lambda: None)  # die Schlange läuft nicht an: wir schauen nur auf die Reihenfolge
    integration.boxkopie.bestand_gelaufen = True
    integration.boxkopie._einreihen(integration.boxkopie._ist_kandidat("s22", "a.mp3"), vorn=False, ausloeser=boxkopie.BESTAND)
    await integration.zuordnung_setzen("e0040312345678ab", {"typ": "folge", "serie": "s22", "folge": "b.mp3"})
    integration.boxkopie.auswahl_geaendert()
    assert [a.folge for a in integration.boxkopie._schlange] == ["b.mp3", "a.mp3"]
    assert integration.boxkopie.gebrauchte_folgen() == {"s22": {"b.mp3"}}


@braucht_ffmpeg
async def test_status_einer_box_mit_boxkopie_plant_bestandslauf_und_rechnet_neu(hass, integration, nas, quellen, box_fabrik, monkeypatch):
    lege_serie(nas, "St", "s23", {"s.mp3": quellen["stereo"]})
    await richte_ein(integration, "s23", {"s.mp3": 600})
    box = box_fabrik("box1")
    await box.online()
    assert not integration.boxkopie.darf_neu_anlegen
    await box.status(box_faehig=["gehoert"])
    assert not integration.boxkopie.darf_neu_anlegen  # ``gehoert`` allein genügt nicht (P41: ``boxkopie`` kommt für sich)
    await box.status(box_faehig=["gehoert", "boxkopie"])
    assert integration.boxkopie.darf_neu_anlegen and integration.boxkopie._bestand_abbruch is not None  # geplant (mit Verzögerung)
    assert integration.mqtt.boxen_mit("boxkopie") == ["box1"] and integration.mqtt.boxen_mit("unbekannt") == []


@braucht_ffmpeg
async def test_befehl_45_kopie_box(hass, integration, nas, quellen, mit_box, hass_ws_client):
    api = await hass_ws_client(hass)
    assert await fehler(api, "hoerkopie/neu_erzeugen", kopie="xyz") == "invalid_format"
    assert (await ok(api, "hoerkopie/neu_erzeugen", kopie="box"))["eingereiht"] == 0
    assert (await ok(api, "hoerkopie/neu_erzeugen", kopie="hoer"))["eingereiht"] == 0
    assert (await ok(api, "hoerkopie/neu_erzeugen"))["eingereiht"] == 0
    assert await fehler(api, "hoerkopie/neu_erzeugen", kopie="box", serie_id="gibtsnicht") == "serie_nicht_gefunden"
    integration.boxkopie.faehig = Faehigkeiten()  # ohne Fähigkeit: nichts, kein Fehler
    assert (await ok(api, "hoerkopie/neu_erzeugen", kopie="box"))["eingereiht"] == 0


# --------------------------------------------------------------------------
# Teil 3: Befunde des Code-Reviews (CH-1 bis CH-11, ``docs/egm/schneller-start/review_code_ha.md``)
# --------------------------------------------------------------------------


def test_ch1_aufraeumen_haelt_eine_folge_mit_at_im_namen(tmp_path):
    """Eine Folge ``A@B.mp3`` ist keine Waise und kein Rest; echte Reste (``<folge>@<kennung>``, ``<folge>@alt<kennung>``) gehen weg."""
    serie = tmp_path / "Serie"
    box = serie / ".box"
    for n in ("A@B.mp3", "A@B.mp3@12ab34cd", "A@B.mp3@alt12ab34cd", "x@y.mp3", "waise.mp3"):
        (box / n).mkdir(parents=True)
        (box / n / "stuecke.json").write_text("{}", encoding="utf-8")
    assert boxkopie.raeume_serie_auf(serie, {"A@B.mp3", "x@y.mp3"}) == 3
    assert sorted(p.name for p in box.iterdir()) == ["A@B.mp3", "x@y.mp3"]


@braucht_ffmpeg
async def test_ch1_gute_kopie_einer_folge_mit_at_ueberlebt_den_bestandslauf(hass, integration, nas, quellen, mit_box):
    pfad = lege_serie(nas, "At", "s30", {"A@B.mp3": quellen["stereo"]})
    await richte_ein(integration, "s30", {"A@B.mp3": 600})
    await baue_alles(hass, integration)
    assert (pfad / ".box" / "A@B.mp3" / "stuecke.json").is_file()
    await baue_alles(hass, integration)  # der zweite Lauf räumt auf: die Kopie bleibt und wird nicht neu gebaut
    await integration.boxkopie._raeume_auf()
    assert boxkopie.lese_kopie(pfad, "A@B.mp3") is not None
    assert integration.medieninfo.boxkopie("s30", "A@B.mp3")["zustand"] == "fertig" and integration.boxkopie.kopien_von("s30")


@braucht_ffmpeg
async def test_p55_vbr_ohne_kopf_wird_immer_neu_kodiert_mit_exakter_dauer(hass, integration, nas, quellen, mit_box):
    """Das VBR-Original ohne Xing-Kopf schätzt ``ffprobe`` völlig falsch (Dauer und Bitrate, niedriger Anfang): es gilt als VBR, wird mit CBR kodiert (Mono 64, Stereo 128 kbit/s), und der
    Schnittplan rechnet mit der dekodierten Dauer. Die Stücke sind CBR: ``ffprobe`` misst sie genau."""
    original = quellen["vbr"]
    wahr = dekodierte_dauer(original)
    probe = ffprobe.probe_datei(original, "mp3", programm=integration.boxkopie.faehig.ffprobe)
    assert abs(probe.dauer_s - wahr) > 50 and probe.bit_rate <= 160_000, "die Vorlage muss Schätzung und Bitrate stören"
    assert boxkopie.lese_kopfart(original) is None
    pfad = lege_serie(nas, "Vbr", "s31", {"v.mp3": original})
    await richte_ein(integration, "s31", {"v.mp3": 600})
    await baue_alles(hass, integration)
    assert integration.medieninfo.boxkopie("s31", "v.mp3")["zustand"] == "fertig", integration.medieninfo.boxkopie("s31", "v.mp3")
    doc = stuecke_von(pfad, "v.mp3")
    assert doc["kbit"] == 64 and box_pruefer()(doc) == [] and len(doc["stuecke"]) >= 2  # die Vorlage ist Mono: 64 kbit/s CBR (Stereo bekäme 128)
    assert doc["quelle"]["dauer_s"] == pytest.approx(wahr, abs=0.05)
    summe = 0.0
    for s_ in doc["stuecke"]:
        echt = dekodierte_dauer(pfad / ".box" / "v.mp3" / s_["datei"])
        assert s_["dauer_s"] == pytest.approx(echt, abs=0.05), s_["datei"]
        summe += echt
    assert summe == pytest.approx(wahr, abs=0.2)


@braucht_ffmpeg
async def test_p55_vbr_mit_xing_kopf_wird_auch_kodiert(hass, integration, nas, quellen, mit_box):
    assert boxkopie.lese_kopfart(quellen["vbr_xing"]) == "vbr"
    pfad = lege_serie(nas, "VbrX", "s40", {"x.mp3": quellen["vbr_xing"]})
    await richte_ein(integration, "s40", {"x.mp3": 600})
    await baue_alles(hass, integration)
    doc = stuecke_von(pfad, "x.mp3")
    assert doc["kbit"] == 64 and box_pruefer()(doc) == []


@braucht_ffmpeg
async def test_p55_cbr_mit_oder_ohne_info_kopf_wird_neu_kodiert(hass, integration, nas, quellen, mit_box):
    assert boxkopie.lese_kopfart(quellen["copy"]) == "cbr" and boxkopie.lese_kopfart(quellen["cbr_ohne_kopf"]) is None
    pfad = lege_serie(nas, "Cbr", "s41", {"mit.mp3": quellen["copy"], "ohne.mp3": quellen["cbr_ohne_kopf"]})
    await richte_ein(integration, "s41", {"mit.mp3": 600, "ohne.mp3": 600})
    await baue_alles(hass, integration)
    for folge in ("mit.mp3", "ohne.mp3"):  # ohne Kopf: die dekodierte Dauer weicht höchstens 1 % von der Schätzung ab
        doc = stuecke_von(pfad, folge)
        assert doc["kbit"] == 128 and box_pruefer()(doc) == [] and len(doc["stuecke"]) >= 2, folge  # B-212: immer neu kodiert


@braucht_ffmpeg
async def test_p55_vbr_ohne_lame_bekommt_keine_kopie_cbr_schon(hass, integration, nas, quellen, mit_box):
    d = integration.boxkopie
    d.faehig = Faehigkeiten(d.faehig.programm, d.faehig.ffprobe, kodieren=False, segment=True, silencedetect=True)
    assert d.verfuegbar and d.grund == boxkopie_plan.GRUND_NUR_SCHNEIDEN
    pfad = lege_serie(nas, "OhneLame", "s42", {"v.mp3": quellen["vbr"], "c.mp3": quellen["copy"]})
    await richte_ein(integration, "s42", {"v.mp3": 600, "c.mp3": 600})
    await baue_alles(hass, integration)
    k = integration.medieninfo.boxkopie("s42", "v.mp3")
    assert k["zustand"] == "fehler" and k["grund"] == "vbr_ohne_lame"
    assert not (pfad / ".box" / "v.mp3").exists()
    assert integration.medieninfo.boxkopie("s42", "c.mp3")["zustand"] == "fertig" and stuecke_von(pfad, "c.mp3")["kbit"] is None


def test_p55_ist_cbr_und_kbit_fuer():
    bp = boxkopie_plan
    assert bp.ist_cbr("cbr", 100.0, 5000.0, 0.01) and not bp.ist_cbr("vbr", 100.0, 100.0, 0.01)
    assert bp.ist_cbr(None, 600.0, 600.5, 0.01) and not bp.ist_cbr(None, 1378.0, 600.0, 0.01) and not bp.ist_cbr(None, 600.0, None, 0.01)
    assert bp.kbit_fuer(2, True, 128, 64) == 128 and bp.kbit_fuer(1, True, 128, 64) == 64 and bp.kbit_fuer(2, False, 128, 64) is None


def test_ch2_messe_dekodiert_liefert_none_bei_unlesbarer_datei(tmp_path):
    if FFMPEG is None:
        pytest.skip("ffmpeg fehlt")
    kaputt = tmp_path / "k.mp3"
    kaputt.write_bytes(b"kein mp3")
    assert boxkopie.messe_dekodiert(FFMPEG, kaputt, {}, 30) is None
    assert boxkopie.messe_dekodiert(FFMPEG, tmp_path / "fehlt.mp3", {}, 30) is None


@braucht_ffmpeg
async def test_ch6_stuecke_tragen_nur_replaygain_tags(hass, integration, nas, quellen, mit_box):
    pfad = lege_serie(nas, "Tags", "s32", {"enc.mp3": quellen["stereo"], "cop.mp3": quellen["copy"]})
    await richte_ein(integration, "s32", {"enc.mp3": 600, "cop.mp3": 600})
    await baue_alles(hass, integration)
    for folge in ("enc.mp3", "cop.mp3"):
        doc = stuecke_von(pfad, folge)
        assert doc["stuecke"]
        for s in doc["stuecke"]:
            tags = format_tags(pfad / ".box" / folge / s["datei"])
            assert set(tags) == {"replaygain_track_gain", "replaygain_track_peak"}, (folge, s["datei"], tags)  # kein ``encoder=Lavf…``


async def test_ch4_nicht_lesbare_serie_haelt_den_bestandslauf_nicht_auf(hass, integration, nas, quellen, mit_box):
    if FFMPEG is None:
        pytest.skip("ffmpeg fehlt")
    lege_serie(nas, "Eins", "s33", {"a.mp3": quellen["stereo"]})
    lege_serie(nas, "Zwei", "s34", {"b.mp3": quellen["stereo"]})
    await richte_ein(integration, "s33", {"a.mp3": 600})
    integration.medieninfo.setze_dauer("s34", "b.mp3", 600)
    echt = integration.boxkopie._pruefe_serie

    async def pruefe(sid, *a, **kw):
        if sid == "s33":
            raise OSError(5, "Serien-Ordner weg")
        return await echt(sid, *a, **kw)

    integration.boxkopie._pruefe_serie = pruefe
    try:
        await baue_alles(hass, integration)
    finally:
        del integration.boxkopie._pruefe_serie
    assert integration.medieninfo.boxkopie("s34", "b.mp3")["zustand"] == "fertig", "die zweite Serie wurde trotzdem gebaut"
    assert integration.boxkopie.bestand_gelaufen and integration.boxkopie._bestand_offen, "die kaputte Serie wird später nachgeholt"


@braucht_ffmpeg
async def test_ch5_alter_loeschauftrag_trifft_keine_inzwischen_abgelegte_kopie(hass, integration, nas, quellen, mit_box):
    pfad = lege_serie(nas, "Wett", "s35", {"w.mp3": quellen["copy"]})
    await richte_ein(integration, "s35", {"w.mp3": 600})
    await baue_alles(hass, integration)
    dienst = integration.boxkopie
    assert (pfad / ".box" / "w.mp3" / "stuecke.json").is_file()
    dienst.folge_weg("s35", "w.mp3", "Wett", neu_bauen=False)  # Löschauftrag (noch nicht gestartet), Store-Eintrag weg
    job = dienst._loeschungen[0]
    auftrag = dienst._ist_kandidat("s35", "w.mp3")
    erg = await hass.async_add_executor_job(boxkopie.baue_kopie, auftrag, dienst.faehig, integration.pfade.medien, dienst.tmp_wurzel, {})
    assert erg.zustand == "fertig"
    erg = await dienst._lege_ab(auftrag, erg)  # die neue Kopie liegt auf dem NAS, ``_merke_ergebnis`` ist noch nicht gelaufen: der Store kennt sie nicht
    assert erg.zustand == "fertig" and integration.medieninfo.boxkopie("s35", "w.mp3") is None
    await dienst._loesche(job)  # der alte Auftrag kommt genau jetzt
    assert boxkopie.lese_kopie(pfad, "w.mp3") is not None, "die neue Kopie darf nicht gelöscht werden"
    # Gegenprobe: ohne neue Ablage trifft der Auftrag die alte Kopie
    dienst.folge_weg("s35", "w.mp3", "Wett", erzwingen=True)
    await dienst._loesche(dienst._loeschungen[0])
    assert not (pfad / ".box" / "w.mp3").exists()


async def test_ch8_waisen_werden_ohne_box_und_ohne_faehigkeit_aufgeraeumt(hass, integration, nas, lege_mp3):
    pfad = nas.serie("Reste", "s36", "Reste", ["k.mp3"])
    lege_mp3(pfad / "k.mp3")
    await integration.medien.pruefen()
    (pfad / ".box" / "weg.mp3").mkdir(parents=True)
    (pfad / ".box" / "weg.mp3" / "001.mp3").write_bytes(b"x")
    (pfad / ".box" / "k.mp3@12ab34cd").mkdir()
    integration.boxkopie.faehig = Faehigkeiten()  # kein ffmpeg
    assert not integration.boxkopie.darf_neu_anlegen
    integration.boxkopie._aufgeraeumt = False
    integration.boxkopie.fortsetzen()
    await integration.boxkopie.warte_auf_ende()
    assert list((pfad / ".box").iterdir()) == []
    assert integration.boxkopie.schlange_zaehler()["dateien"] == 0 and not integration.boxkopie.bestand_gelaufen


async def test_ch8_ohne_gelungene_pruefung_wird_nicht_aufgeraeumt(hass, integration, nas, lege_mp3):
    pfad = nas.serie("Reste2", "s37", "Reste2", ["k.mp3"])
    lege_mp3(pfad / "k.mp3")
    await integration.medien.pruefen()
    (pfad / ".box" / "weg.mp3").mkdir(parents=True)
    integration.medien.geprueft_am = None
    integration.boxkopie._aufgeraeumt = False
    integration.boxkopie.fortsetzen()
    await integration.boxkopie.warte_auf_ende()
    assert (pfad / ".box" / "weg.mp3").exists() and not integration.boxkopie._aufgeraeumt


async def test_ch10_zu_langer_name_wird_fehler_ohne_ffmpeg_lauf(hass, integration, nas, quellen, mit_box, monkeypatch):
    if FFMPEG is None:
        pytest.skip("ffmpeg fehlt")
    lang = "x" * 244 + ".mp3"  # 248 Bytes: mit ``@alt<8 Hex>`` mehr als 255
    assert len(lang.encode()) + boxkopie.NAME_ZUSATZ_BYTES > boxkopie.NAME_MAX_BYTES
    lege_serie(nas, "Lang", "s38", {lang: quellen["stereo"]})
    await richte_ein(integration, "s38", {lang: 600})

    def nie(*_a, **_k):
        raise AssertionError("kein Lauf für einen zu langen Namen")

    monkeypatch.setattr(boxkopie, "_laufe", nie)
    await baue_alles(hass, integration)
    k = integration.medieninfo.boxkopie("s38", lang)
    assert k["zustand"] == "fehler" and k["grund"] == "name_zu_lang"
    assert integration.boxkopie.folge_zustand("s38", lang)["grund"] == "name_zu_lang"


@braucht_ffmpeg
async def test_ch10_original_aendert_sich_laufend_gibt_nach_drei_versuchen_auf(hass, integration, nas, quellen, mit_box, monkeypatch):
    lege_serie(nas, "Dauer", "s39", {"d.mp3": quellen["copy"]})
    await richte_ein(integration, "s39", {"d.mp3": 600})
    aufrufe: list[int] = []

    def immer_veraltet(*_a):
        aufrufe.append(1)
        return boxkopie.VERALTET

    monkeypatch.setattr(boxkopie, "veroeffentliche", immer_veraltet)
    await baue_alles(hass, integration)
    assert len(aufrufe) == boxkopie.VERALTET_MAX
    k = integration.medieninfo.boxkopie("s39", "d.mp3")
    assert k["zustand"] == "fehler" and k["grund"] == boxkopie.ORIGINAL_AENDERT_SICH
    assert integration.boxkopie._wiederholen_abbruch is not None, "neuer Versuch erst nach ``BOXKOPIE_WIEDERHOLEN_S``"
    assert integration.boxkopie.schlange_zaehler()["dateien"] == 0
    await baue_alles(hass, integration)
    assert len(aufrufe) == boxkopie.VERALTET_MAX, "der nächste Bestandslauf versucht es vor Ablauf der 6 Stunden nicht noch einmal"


@braucht_ffmpeg
async def test_s3b2_kein_mp3_ist_endgueltig_keine_wiederholung_nach_6h(hass, integration, nas, quellen, mit_box, monkeypatch):
    """Endung ``.mp3``, Inhalt mp2/AAC: eigener Grund, kein 6-h-Timer, neuer Bau nur bei geänderter Quelle oder „neu erzeugen“."""
    import dataclasses

    pfad = lege_serie(nas, "Falsch", "s60", {"f.mp3": quellen["copy"]})
    await richte_ein(integration, "s60", {"f.mp3": 600})
    echt = boxkopie.ffprobe.probe_datei
    aufrufe: list[str] = []

    def als_mp2(*a, **kw):
        aufrufe.append("probe")
        return dataclasses.replace(echt(*a, **kw), codec="mp2")

    monkeypatch.setattr(boxkopie.ffprobe, "probe_datei", als_mp2)
    await baue_alles(hass, integration)
    k = integration.medieninfo.boxkopie("s60", "f.mp3")
    assert k["zustand"] == "fehler" and k["grund"] == boxkopie.KEIN_MP3 == "kein_mp3"
    assert integration.boxkopie.folge_zustand("s60", "f.mp3") == {"zustand": "fehler", "grund": "kein_mp3"}
    assert not (pfad / ".box" / "f.mp3").exists()
    assert integration.boxkopie._wiederholen_abbruch is None, "kein 6-h-Timer für einen endgültigen Grund"
    n = len(aufrufe)
    # auch nach Ablauf der 6 h und nach einem Neustart (``_versucht`` leer): nicht noch einmal
    monkeypatch.setattr(boxkopie.BoxkopieDienst, "_wiederholung_faellig", staticmethod(lambda _s: True))
    integration.boxkopie._versucht.clear()
    await baue_alles(hass, integration)
    integration.boxkopie._einreihen_wenn_noetig("s60", "f.mp3", "test", vorn=True)
    await integration.boxkopie.warte_auf_ende()
    assert len(aufrufe) == n and integration.boxkopie.schlange_zaehler()["dateien"] == 0
    # ändert sich das Original, wird neu geprüft
    p = pfad / "f.mp3"
    st = p.stat()
    os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns + 5_000_000_000))
    await baue_alles(hass, integration)
    assert len(aufrufe) > n
    # „neu erzeugen“ (Befehl 45) prüft ebenfalls neu
    n = len(aufrufe)
    assert await integration.boxkopie.neu_erzeugen("s60") == 1
    await integration.boxkopie.warte_auf_ende()
    await asyncio.sleep(0.2)
    await integration.boxkopie.warte_auf_ende()
    await hass.async_block_till_done()
    assert len(aufrufe) > n


# --- CP2-10: die Serien-Sperre hält nur das Veröffentlichen, nicht das Kopieren ----------------------------------------


async def test_cp2_10_serie_ist_waehrend_des_kopierens_der_kopie_nicht_gesperrt(hass, integration, nas, lege_mp3, tmp_path, monkeypatch):
    import threading

    pfad = nas.serie("Sperre", "s90", "Sperre", ["a.mp3"])
    lege_mp3(pfad / "a.mp3")
    await integration.medien.pruefen()
    doc = doc_fuer(pfad, "a.mp3", 3)
    lege_arbeit(tmp_path / "arbeit", doc)
    dienst = integration.boxkopie
    auftrag = boxkopie.BoxAuftrag("s90", "a.mp3", pfad / "a.mp3", (pfad / "a.mp3").stat().st_size)
    kopiert, weiter = threading.Event(), threading.Event()
    echt = shutil.copyfile

    def langsam(quelle, ziel, *a, **kw):
        kopiert.set()
        assert weiter.wait(10)
        return echt(quelle, ziel, *a, **kw)

    monkeypatch.setattr(boxkopie.shutil, "copyfile", langsam)
    erg = boxkopie.BauErgebnis("fertig", None, doc["quelle"], tmp_path / "arbeit", doc)
    aufgabe = hass.async_create_task(dienst._lege_ab(auftrag, erg))
    assert await hass.async_add_executor_job(kopiert.wait, 10)
    try:
        async with asyncio.timeout(2):
            async with integration.medien.sperren("s90"):
                pass  # die Serie lässt sich bearbeiten, obwohl die Kopie noch läuft
        assert not (pfad / ".box" / "a.mp3").exists(), "veröffentlicht wird erst nach dem Kopieren"
        # das Aufräumen (nimmt die Sperre) löscht den Zwischenordner im Entstehen nicht
        await dienst._raeume_auf()
        assert [p.name for p in (pfad / ".box").iterdir() if "@" in p.name], "Zwischenordner im Entstehen bleibt"
    finally:
        weiter.set()
    erg = await aufgabe
    assert erg.zustand == "fertig"
    assert boxkopie.lese_kopie(pfad, "a.mp3") == doc
    assert not [p for p in (pfad / ".box").iterdir() if "@" in p.name]


def _haltepunkt(monkeypatch, *, ab: int = 1):
    """Hält ``shutil.copyfile`` beim ``ab``-ten Aufruf an (Thread-Ereignisse); gibt ``(kopiert, weiter, aufrufe)`` zurück."""
    import threading

    kopiert, weiter, aufrufe = threading.Event(), threading.Event(), []
    echt = shutil.copyfile

    def langsam(quelle, ziel, *a, **kw):
        aufrufe.append(ziel)
        if len(aufrufe) == ab:
            kopiert.set()
            assert weiter.wait(10)
        return echt(quelle, ziel, *a, **kw)

    monkeypatch.setattr(boxkopie.shutil, "copyfile", langsam)
    return kopiert, weiter, aufrufe


def _zwischen(pfad: Path) -> list[str]:
    box = pfad / ".box"
    return [p.name for p in box.iterdir() if "@" in p.name] if box.is_dir() else []


async def _bereit(hass, integration, nas, lege_mp3, tmp_path, name, sid, anzahl=2):
    pfad = nas.serie(name, sid, name, ["a.mp3"])
    lege_mp3(pfad / "a.mp3")
    await integration.medien.pruefen()
    doc = doc_fuer(pfad, "a.mp3", anzahl)
    lege_arbeit(tmp_path / "arbeit", doc)
    auftrag = boxkopie.BoxAuftrag(sid, "a.mp3", pfad / "a.mp3", (pfad / "a.mp3").stat().st_size)
    erg = boxkopie.BauErgebnis("fertig", None, doc["quelle"], tmp_path / "arbeit", doc)
    return pfad, doc, auftrag, erg


async def test_cp2_10_veraltet_nach_dem_kopieren_verwirft_und_raeumt(hass, integration, nas, lege_mp3, tmp_path, monkeypatch):
    pfad, doc, auftrag, erg = await _bereit(hass, integration, nas, lege_mp3, tmp_path, "Sperre2", "s91")
    kopiert, weiter, _ = _haltepunkt(monkeypatch)
    aufgabe = hass.async_create_task(integration.boxkopie._lege_ab(auftrag, erg))
    assert await hass.async_add_executor_job(kopiert.wait, 10)
    assert (pfad / ".box").is_dir() and _zwischen(pfad), "der Zwischenordner existiert, die erste Prüfung ist bestanden"
    (pfad / "a.mp3").write_bytes(b"o" * 51)  # das Original ändert sich erst jetzt: die zweite Prüfung (``veroeffentliche``) greift
    weiter.set()
    assert (await aufgabe).zustand == boxkopie.VERALTET
    assert (pfad / ".box").is_dir()
    assert not (pfad / ".box" / "a.mp3").exists() and _zwischen(pfad) == []
    assert not integration.boxkopie._zwischen


async def test_cp10_1_aufraeumen_im_scandir_loescht_den_entstehenden_zwischenordner_nicht(hass, integration, nas, lege_mp3, tmp_path, monkeypatch):
    import threading

    pfad, doc, auftrag, erg = await _bereit(hass, integration, nas, lege_mp3, tmp_path, "Fenster", "s92")
    (pfad / ".box").mkdir()
    dienst = integration.boxkopie
    kopiert, weiter, _ = _haltepunkt(monkeypatch)
    im_scandir, los = threading.Event(), threading.Event()
    echt = os.scandir
    einmal = []

    def scandir(p="."):
        if str(p).endswith(".box") and not einmal:
            einmal.append(1)
            im_scandir.set()
            assert los.wait(10)
        return echt(p)

    monkeypatch.setattr(boxkopie.os, "scandir", scandir)
    aufraeumen = hass.async_create_task(dienst._raeume_auf())  # Prüfung der Sperre ist bestanden, der Executor steht vor dem ``scandir``
    assert await hass.async_add_executor_job(im_scandir.wait, 10)
    aufgabe = hass.async_create_task(dienst._lege_ab(auftrag, erg))
    assert await hass.async_add_executor_job(kopiert.wait, 10)
    los.set()
    await aufraeumen
    assert _zwischen(pfad), "der Zwischenordner im Entstehen bleibt"
    weiter.set()
    assert (await aufgabe).zustand == "fertig"
    assert boxkopie.lese_kopie(pfad, "a.mp3") == doc


async def test_cp10_2_verwerfen_waehrend_des_kopierens_hoert_auf_und_laesst_keinen_rest(hass, integration, nas, lege_mp3, tmp_path, monkeypatch):
    pfad, doc, auftrag, erg = await _bereit(hass, integration, nas, lege_mp3, tmp_path, "Verwirf", "s93", anzahl=3)
    dienst = integration.boxkopie
    kopiert, weiter, aufrufe = _haltepunkt(monkeypatch)
    aufgabe = hass.async_create_task(dienst._lege_ab(auftrag, erg))
    assert await hass.async_add_executor_job(kopiert.wait, 10)
    dienst._halter["bau"] = dienst._halter["verwerfen"] = auftrag.schluessel  # ``folge_weg`` oder ``serie_weg``
    weiter.set()
    assert (await aufgabe).zustand == boxkopie.VERWORFEN
    assert len(aufrufe) == 1, "nach dem Stopp wird kein weiteres Stück kopiert"
    assert _zwischen(pfad) == [] and not (pfad / ".box" / "a.mp3").exists()
    dienst._halter["verwerfen"] = None


async def test_cp10_2_serie_waehrend_des_kopierens_umbenannt_ist_verworfen_kein_fehler(hass, integration, nas, lege_mp3, tmp_path, monkeypatch):
    pfad, doc, auftrag, erg = await _bereit(hass, integration, nas, lege_mp3, tmp_path, "Papierkorb", "s94")
    kopiert, weiter, _ = _haltepunkt(monkeypatch)
    aufgabe = hass.async_create_task(integration.boxkopie._lege_ab(auftrag, erg))
    assert await hass.async_add_executor_job(kopiert.wait, 10)
    os.rename(pfad, pfad.parent / "weg-im-papierkorb")  # der Serien-Ordner wandert weg, die Serie ist noch in ``medien.serien``
    weiter.set()
    assert (await aufgabe).zustand == boxkopie.VERWORFEN


async def test_cp10_3_abbruch_der_integration_raeumt_den_zwischenordner_auch_nach_der_aufgabe(hass, integration, nas, lege_mp3, tmp_path, monkeypatch):
    pfad, doc, auftrag, erg = await _bereit(hass, integration, nas, lege_mp3, tmp_path, "Abbruch", "s95", anzahl=3)
    dienst = integration.boxkopie
    kopiert, weiter, aufrufe = _haltepunkt(monkeypatch)
    aufgabe = hass.async_create_task(dienst._lege_ab(auftrag, erg))
    assert await hass.async_add_executor_job(kopiert.wait, 10)
    dienst.abbrechen()  # Reload oder Stopp: ``abgebrochen`` und die Aufgabe weg, der Thread kopiert noch
    aufgabe.cancel()
    with pytest.raises(asyncio.CancelledError):
        await aufgabe
    weiter.set()
    await warte_auf(hass, lambda: _zwischen(pfad) == [], block=False)
    assert len(aufrufe) == 1


def test_cp10_4_zweites_umbenennen_scheitert_der_alte_stand_kommt_zurueck(tmp_path, monkeypatch):
    serie = tmp_path / "Serie"
    serie.mkdir()
    (serie / "a.mp3").write_bytes(b"o" * 50)
    doc = doc_fuer(serie, "a.mp3")
    lege_arbeit(tmp_path / "arbeit", doc)
    assert boxkopie.lege_ab(serie, "a.mp3", tmp_path / "arbeit", doc) is None
    vorher = boxkopie.lese_kopie(serie, "a.mp3")
    assert vorher == doc
    neu = boxkopie.kopiere_vor(serie, "a.mp3", tmp_path / "arbeit", doc)
    assert isinstance(neu, Path)
    echt = os.rename
    aufrufe = []

    def rename(a, b, *x, **kw):
        aufrufe.append(1)
        if len(aufrufe) == 2:
            raise OSError(5, "Fehler")
        return echt(a, b, *x, **kw)

    monkeypatch.setattr(boxkopie.os, "rename", rename)
    with pytest.raises(OSError):
        boxkopie.veroeffentliche(serie, "a.mp3", neu, doc)
    monkeypatch.undo()
    assert boxkopie.lese_kopie(serie, "a.mp3") == doc, "die alte Kopie liegt wieder an ihrem Platz"
    assert not [p for p in (serie / ".box").iterdir() if "@alt" in p.name]


async def test_cp10_6_rest_wird_nach_dem_ablegen_wieder_aufgeraeumt(hass, integration, nas, lege_mp3, tmp_path):
    pfad, doc, auftrag, erg = await _bereit(hass, integration, nas, lege_mp3, tmp_path, "Rest", "s96")
    dienst = integration.boxkopie
    assert (await dienst._lege_ab(auftrag, erg)).zustand == "fertig"
    (pfad / ".box" / "a.mp3@deadbeef").mkdir()
    await dienst._raeume_auf()
    assert _zwischen(pfad) == [], "``_ablegend`` und die Menge der Zwischenordner sind wieder leer: das Aufräumen greift"
    assert boxkopie.lese_kopie(pfad, "a.mp3") == doc



@braucht_ffmpeg
async def test_b212_alte_geschnittene_kopie_wird_neu_kodiert_gebaut(hass, integration, nas, quellen, mit_box):
    """Eine vor B-212 nur geschnittene Kopie (``kbit`` null) erkennt der Bestandslauf als veraltet und baut sie neu (128 kbit/s)."""
    d = integration.boxkopie
    echt = d.faehig
    d.faehig = Faehigkeiten(echt.programm, echt.ffprobe, kodieren=False, segment=True, silencedetect=True)
    pfad = lege_serie(nas, "Alt212", "s212", {"c.mp3": quellen["copy"]})
    await richte_ein(integration, "s212", {"c.mp3": 600})
    await baue_alles(hass, integration)
    assert stuecke_von(pfad, "c.mp3")["kbit"] is None
    d.faehig = echt  # HA kann jetzt kodieren
    await baue_alles(hass, integration)
    await warte_auf(hass, lambda: (m := integration.medieninfo.boxkopie("s212", "c.mp3")) is not None and m["zustand"] == "fertig" and stuecke_von(pfad, "c.mp3")["kbit"] == 128, 3000)  # bis 60 s (CI-Rechner, Neukodieren)
    assert box_pruefer()(stuecke_von(pfad, "c.mp3")) == []


@braucht_ffmpeg
async def test_b241_pause_am_anfang_im_eigenen_task_plant_den_lauf_neu(hass, integration, nas, quellen, mit_box):
    """B-241: Läuft der Eingang beim Start des Laufs, plant sich der Lauf aus seinem eigenen Task neu (früher: still stehen geblieben)."""
    lege_serie(nas, "Anfang", "s41", {"a.mp3": quellen["stereo"]})
    await richte_ein(integration, "s41", {"a.mp3": 600})
    integration.eingang.laeuft = True
    b = integration.boxkopie
    b._bestand_abbruch()  # der lange Zeitgeber vom ersten ``status`` (120 s in HA): weg
    b._bestand_abbruch = None
    b._bestand_task = asyncio.get_running_loop().create_task(b.bestandslauf())  # wie ``_bestand_timer``: der Lauf sieht sich selbst als laufenden Task
    await b._bestand_task
    assert b._bestand_abbruch is not None and b._bestand_offen and not b.bestand_gelaufen
    integration.eingang.laeuft = False
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=5))  # Zeit vorspulen: der Zeitgeber startet den Lauf von selbst
    await warte_auf(hass, lambda: b.bestand_gelaufen, 300)
    await b.warte_auf_ende()
    assert not b._bestand_offen


@braucht_ffmpeg
async def test_b241_pause_mitten_in_der_schleife_spaetere_serie_wird_erreicht(hass, integration, nas, quellen, mit_box):
    """B-241: Beginnt die Prüfung nach Serie 1, läuft der Lauf später von vorn und erreicht Serie 2."""
    lege_serie(nas, "Eins", "s42", {"a.mp3": quellen["stereo"]})
    lege_serie(nas, "Zwei", "s43", {"b.mp3": quellen["stereo"]})
    await richte_ein(integration, "s42", {"a.mp3": 600})
    b = integration.boxkopie
    b._bestand_abbruch()
    b._bestand_abbruch = None
    aufrufe: list[str] = []

    async def pruefe(sid, *a, **kw):
        aufrufe.append(sid)
        if len(aufrufe) == 1:
            integration.medien.pruefung_laeuft = True  # die Prüfung beginnt nach der ersten Serie
        return None

    b._pruefe_serie = pruefe
    try:
        b._bestand_task = asyncio.get_running_loop().create_task(b.bestandslauf())
        await b._bestand_task
        assert len(aufrufe) == 1 and not b.bestand_gelaufen and b._bestand_abbruch is not None and b._bestand_offen
        integration.medien.pruefung_laeuft = False
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=5))
        await warte_auf(hass, lambda: b.bestand_gelaufen, 300)
    finally:
        del b._pruefe_serie
    assert {"s42", "s43"} <= set(aufrufe), aufrufe
