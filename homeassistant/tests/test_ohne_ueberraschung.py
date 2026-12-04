"""Ohne Überraschung (Paket Ü-2, 04.12.): Suchtest und die P7-Stellen der HA-Seite.

Grundlage: ``docs/designs/ohne-ueberraschung.md`` (6.2, 7.1, 8). HA schreibt nur noch ``typ = "normal"``; eine alte Serie mit ``typ = "ueberraschung"``
wird bis zum Löschen wie ``normal`` gelesen (P7), damit keine Prüfung sie ablehnt.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from custom_components.tobibox import const
from custom_components.tobibox.media import TYPEN_GELESEN, Serie, ist_normal_typ

from .conftest import braucht_ffmpeg, erzeuge_audio
from .test_eingang import alle_serien, sortiere
from .test_einsortierung_neu import einsortiert, neu, warte_ende

PAKET = Path(__file__).resolve().parents[1] / "custom_components" / "tobibox"


def test_suchtest_ueberraschung_nur_an_den_p7_stellen():
    """``ueberraschung`` kommt in ``homeassistant/custom_components`` nur noch dort vor, wo ``serie.json`` gelesen wird (``media.py``, Design 7.1)."""
    treffer: dict[str, list[str]] = {}
    for pfad in sorted(PAKET.rglob("*")):
        if not pfad.is_file() or "__pycache__" in pfad.parts or pfad.name == "lit-all.min.js" or pfad.suffix in (".pyc", ".png", ".svg"):
            continue
        for nr, zeile in enumerate(pfad.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if re.search("ueberraschung", zeile, re.IGNORECASE):
                treffer.setdefault(str(pfad.relative_to(PAKET)), []).append(f"{nr}: {zeile.strip()}")
    assert list(treffer) == ["media.py"], treffer
    assert len(treffer["media.py"]) == 1 and "TYPEN_GELESEN" in treffer["media.py"][0], treffer


def test_suchtest_mit_umlaut_nur_kommentare_ohne_ueberraschung():
    """„Überraschung“ (mit Umlaut, Groß/klein): erlaubt sind nur Kommentarzeilen mit „Ohne Überraschung“ und die P7-Zeile; kein sichtbarer Text."""
    fremd = []
    for pfad in sorted(PAKET.rglob("*")):
        if not pfad.is_file() or "__pycache__" in pfad.parts or pfad.name == "lit-all.min.js" or pfad.suffix in (".pyc", ".png", ".svg"):
            continue
        for nr, zeile in enumerate(pfad.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if re.search("berraschung", zeile, re.IGNORECASE) and "Ohne Überraschung" not in zeile and "TYPEN_GELESEN" not in zeile:
                fremd.append(f"{pfad.relative_to(PAKET)}:{nr}: {zeile.strip()}")
    assert fremd == [], fremd


def test_ist_normal_typ_liest_den_altwert_wie_normal():
    assert TYPEN_GELESEN[0] == "normal"
    assert ist_normal_typ("normal") and ist_normal_typ("ueberraschung")
    assert not ist_normal_typ("quatsch") and not ist_normal_typ(None) and not ist_normal_typ("")
    alt = Serie(id="a", name="A", typ="ueberraschung", angelegt_am="2026-11-01T10:00:00Z")
    assert alt.wie_normal is True
    assert Serie(id="b", name="B", typ="normal", angelegt_am="2026-11-01T10:00:00Z").wie_normal is True


def test_gruende_ohne_immer_und_keine_fehlercodes_der_ueberraschung():
    from custom_components.tobibox.fehler import HTTP_STATUS  # noqa: PLC0415

    assert const.GRUENDE == ("tobie", "haekchen", "alter", "neu")
    assert not [c for c in HTTP_STATUS if "ueberraschung" in c]


async def test_alte_serie_wird_gelesen_und_beim_schreiben_nicht_veraendert(hass, integration, nas):
    nas.serie("alt", "alt", "Alte Serie", [], typ="ueberraschung")
    await integration.medien.pruefen()
    assert integration.medien.serien["alt"].serie.typ == "ueberraschung"
    assert (await integration.medien.serie_holen("alt"))["typ"] == "ueberraschung"  # ``typ`` bleibt in den Antworten


@braucht_ffmpeg
async def test_eingang_ergaenzt_eine_alte_serie_wie_eine_normale(hass, integration, nas, lege_mp3):
    """``eingang.py``: eine vorhandene Serie mit dem Altwert wird beim Einsortieren gefunden (kein Doppelgänger ``S (2)``)."""
    pfad = nas.serie("S", "s", "S", ["x.mp3"], typ="ueberraschung")
    lege_mp3(pfad / "x.mp3")
    await integration.medien.pruefen()
    erzeuge_audio(nas.eingang / "a.mp3", frequenz=301, album="Album", album_artist="S")
    await sortiere(integration)
    serien = alle_serien(nas)
    assert list(serien) == ["S"], list(serien)
    assert set(serien["S"]["folgen"]) == {"x.mp3", "a.mp3"}


@braucht_ffmpeg
async def test_neu_einsortieren_ergaenzen_in_eine_alte_serie(hass, integration, nas, lege_mp3):
    """``neu_einsortieren.py``: Ziel ``ergaenzen`` auf die alte Serie wird nicht mit ``wunsch_ungueltig`` abgelehnt."""
    pfad = nas.serie("alt", "alt", "Alte Serie", ["x.mp3"], typ="ueberraschung")
    lege_mp3(pfad / "x.mp3")
    await integration.medien.pruefen()
    zeile = await einsortiert(integration, nas)
    assert await neu(integration, zeile, ziel="ergaenzen", art=None, name=None, serie_id="alt") == {"gestartet": True}
    await warte_ende(integration)
    await sortiere(integration)
    assert {"a.mp3", "b.mp3"} <= set(alle_serien(nas)["Alte Serie"]["folgen"])


async def test_online_dienst_prueft_den_altwert_wie_normal(hass, integration, nas, lege_mp3):
    """``online.py``: die Stellen mit ``typ``-Prüfung gehen über ``wie_normal`` (die Befehle selbst: ``test_online_befehle.py``)."""
    quelle = (PAKET / "online.py").read_text(encoding="utf-8")
    assert not re.search(r"\btyp\b[^\n]*[\"']normal[\"']", quelle)
    assert quelle.count(".wie_normal") >= 5
    for datei in ("eingang.py", "neu_einsortieren.py"):
        assert not re.search(r"\.typ\b[^\n]*[\"']normal[\"']", (PAKET / datei).read_text(encoding="utf-8")), datei


@pytest.mark.parametrize("typ", ["ueberraschung", "quatsch", "", None])
async def test_serie_anlegen_lehnt_jeden_anderen_typ_ab(hass, integration, typ):
    from custom_components.tobibox.fehler import TobiboxFehler  # noqa: PLC0415

    with pytest.raises(TobiboxFehler) as err:
        await integration.medien.serie_anlegen("X", typ)
    assert err.value.code == "invalid_format"


async def test_beim_schreiben_wird_aus_dem_altwert_normal(hass, integration, nas):
    """``data-model.md``: HA schreibt nur ``normal``; eine alte Serie wird gelesen wie ``normal`` und beim nächsten Schreiben mit ``normal`` gespeichert."""
    nas.serie("alt", "alt", "Alte Serie", [], typ="ueberraschung")
    await integration.medien.pruefen()
    assert nas.serie_json("alt")["typ"] == "ueberraschung"  # Lesen allein ändert die Datei nicht
    await integration.medien.serie_auf_boxen_setzen("alt", True)  # die alte Serie bekommt ein Häkchen wie jede andere: nicht abgelehnt
    assert nas.serie_json("alt")["typ"] == "normal" and nas.serie_json("alt")["auf_boxen"] is True


async def test_gespeicherte_auswahl_mit_dem_alten_grund_immer_wird_geladen_aber_nie_mehr_gesendet(hass, integration, nas, lege_mp3, box_fabrik):
    """Vor dem Umbau veröffentlichte Einträge mit Grund ``immer`` (``auswahl.json``): HA verwirft den Stand nicht; die Seite sieht ``tobie``; die nächste Revision hat kein ``immer``."""
    pfad = nas.serie("alt", "alt", "Alte Serie", ["d.mp3"], typ="ueberraschung", auf_boxen=True, auf_boxen_am="2026-10-01T10:00:00Z")
    lege_mp3(pfad / "d.mp3")
    await integration.medien.pruefen()
    box = box_fabrik("box1")
    await box.online()
    await box.status()
    a = integration.auswahl
    gespeichert = {
        "schema_version": 1, "auswahl_alter": None, "revision": 1_000_000, "neu_ab": "2026-11-01T10:00:00Z", "ausstehend": False, "fehlt": {},
        "veroeffentlicht": {
            "revision": 1_000_000, "liste_id": integration.store.konfig["liste_id"], "auswahl_id": "0" * 16, "gekuerzt": False,
            "eintraege": [{"serie": "alt", "ordner": "alt", "grund": "immer", "bytes": 5000}],
        },
    }
    a._uebernehme(gespeichert)
    assert a.veroeffentlicht is not None and a.veroeffentlicht["eintraege"][0]["grund"] == "immer"  # nicht verworfen
    assert a.grund_von("alt") == ("tobie", "ganz")  # die Seite kennt ``immer`` nicht mehr
    await a.neu_berechnen()
    letzte = box.nachrichten("tobibox/auswahl")[-1]
    assert letzte["revision"] > 1_000_000 and [(e["serie"], e["grund"]) for e in letzte["eintraege"]] == [("alt", "haekchen")]
    assert a.grund_von("alt") == ("haekchen", "ganz")


async def test_leere_rechnung_meldet_kein_gekuerzt_vom_alten_stand(hass, integration, nas, lege_mp3):
    """CH2: war der letzte veröffentlichte Stand gekürzt, zeigt die leere Rechnung nicht ``gekuerzt``."""
    pfad = nas.serie("s", "s", "S", ["a.mp3"], auf_boxen=True, auf_boxen_am="2026-10-01T10:00:00Z")
    lege_mp3(pfad / "a.mp3")
    await integration.medien.pruefen()
    a = integration.auswahl
    await a.neu_berechnen()
    assert a.veroeffentlicht is not None
    a.veroeffentlicht["gekuerzt"] = True
    assert a.zusammenfassung()["gekuerzt"] is True
    await integration.medien.serie_auf_boxen_setzen("s", False)
    z = a.zusammenfassung()
    assert z["anzahl"] == 0 and z["gekuerzt"] is False


async def test_gehaltener_eintrag_mit_altem_grund_immer_bleibt_zwei_pruefungen(hass, integration):
    """CH1: ein Eintrag des Altstands mit Grund ``immer`` wird wie ``tobie`` gehalten (zwei Prüfungen in Folge), nicht sofort verworfen."""
    from custom_components.tobibox.auswahl import Berechnung  # noqa: PLC0415

    a = integration.auswahl
    alt = [{"serie": "weg", "ordner": "weg", "grund": "immer", "bytes": 100}]
    gemischt, dirty = a._halten(alt, Berechnung([], set()), {}, True)
    assert gemischt == alt and dirty is True  # erste Prüfung: gehalten, unverändert
    a.fehlt = dict(a.fehlt)
    gemischt, _ = a._halten(alt, Berechnung([], set()), {}, True)
    assert gemischt == []  # zweite Prüfung in Folge: weg


async def test_leere_rechnung_wird_nicht_gespeichert_neustart_zeigt_alten_stand(hass, integration):
    """Festgelegt: ``_leer`` ist reiner Laufzeitstand. Nach einem Neustart zeigt HA bis zur ersten Rechnung den alten veröffentlichten Stand."""
    a = integration.auswahl
    assert a._leer is False
    a.veroeffentlicht = {"revision": 3, "eintraege": [{"serie": "x", "ordner": "x", "grund": "tobie", "bytes": 5}], "bytes": 5, "gekuerzt": False}
    a._leer_setzen(True)
    assert a.zusammenfassung()["anzahl"] == 0
    assert "_leer" not in a.veroeffentlicht and "leer" not in a.veroeffentlicht  # nichts davon im gespeicherten Stand
    a._leer = False  # wie nach einem Neustart: Standardwert
    assert a.zusammenfassung()["anzahl"] == 1
