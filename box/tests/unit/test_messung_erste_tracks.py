"""Tests für ``tools/messung_erste_tracks.py``: Auswertung einer ``--list-only``-Liste. Kein rsync, kein Netz."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

from tobibox.auswahl import parse_list_only

_SPEC = importlib.util.spec_from_file_location(
    "messung_erste_tracks", Path(__file__).resolve().parents[2] / "tools" / "messung_erste_tracks.py"
)
met = importlib.util.module_from_spec(_SPEC)
sys.modules["messung_erste_tracks"] = met  # dataclass braucht den Modulnamen
_SPEC.loader.exec_module(met)

DATEI = "-rw-r--r--     {:>10} 2025/11/02 10:00:00 {}"
MB = 1_000_000


def liste(*eintraege: tuple[str, int]) -> dict[str, int]:
    zeilen = [DATEI.format(f"{b:,}", p) for p, b in eintraege]
    return dict(parse_list_only(zeilen).dateien)


def test_erster_track_ist_natuerlich_sortiert():
    d = liste(
        ("Märchen Königs/Folge 1/10.mp3", 10 * MB),
        ("Märchen Königs/Folge 1/2.mp3", 2 * MB),
        ("Märchen Königs/Folge 1/1.mp3", 4 * MB),
    )
    erg = met.auswerten(d)
    assert len(erg.folgen) == 1
    f = erg.folgen[0]
    assert f.tracks == 3
    assert f.erster_track == "1.mp3"
    assert f.erste_bytes == 4 * MB
    assert f.gesamt_bytes == 16 * MB


def test_natuerlich_nicht_lexikalisch():
    # Lexikalisch wäre "10.mp3" vor "2.mp3": der erste Track muss "2.mp3" sein (2 MB), nicht 10 MB
    d = liste(("Serie/Folge A/10.mp3", 10 * MB), ("Serie/Folge A/2.mp3", 2 * MB))
    f = met.auswerten(d).folgen[0]
    assert f.erster_track == "2.mp3"
    assert f.erste_bytes == 2 * MB


def test_box_ordner_und_nicht_audio_werden_ignoriert():
    d = liste(
        (".box/Folge/1.mp3", 30 * MB),  # Box-Kopie: versteckter Ordner als Serie
        ("Serie/.box/1.mp3", 30 * MB),  # Box-Kopie: versteckter Ordner als Folge
        ("Serie/serie.json", 900),
        ("Serie/Folge/cover.jpg", 80_000),
        ("Serie/Folge/info.txt", 300),
        ("Serie/Folge/1.mp3", 3 * MB),
    )
    erg = met.auswerten(d)
    assert [(f.serie, f.folge) for f in erg.folgen] == [("Serie", "Folge")]
    assert erg.folgen[0].erste_bytes == 3 * MB
    assert erg.einzel == []


def test_einzeldatei_folgen_und_namen_mit_leerzeichen():
    d = liste(
        ("Zwei Wörter Ä/Große Datei.mp3", 20 * MB),
        ("Zwei Wörter Ä/klein.mp3", 1 * MB),
        ("Zwei Wörter Ä/serie.json", 900),
    )
    erg = met.auswerten(d)
    assert erg.folgen == []
    assert [(e.serie, e.datei, e.bytes) for e in erg.einzel] == [
        ("Zwei Wörter Ä", "Große Datei.mp3", 20 * MB),
        ("Zwei Wörter Ä", "klein.mp3", 1 * MB),
    ]


def test_sortierung_schwellen_und_median():
    d = liste(
        ("A/f1/1.mp3", 3 * MB),
        ("B/f1/1.mp3", 6 * MB),
        ("C/f1/1.mp3", 12 * MB),
        ("D/f1/1.mp3", 30 * MB),
        ("E/f1/1.mp3", 16 * MB),
    )
    erg = met.auswerten(d)
    assert [f.serie for f in erg.folgen] == ["D", "E", "C", "B", "A"]  # absteigend nach erstem Track
    zeilen = met.zusammenfassung(erg)
    assert "Ordner-Folgen: 5" in zeilen
    assert "  erster Track > 5 MB: 4" in zeilen
    assert "  erster Track > 10 MB: 3" in zeilen
    assert "  erster Track > 15 MB: 2" in zeilen
    assert "  erster Track > 25 MB: 1" in zeilen
    assert "Median erster Track: 12.00 MB" in zeilen


def test_leere_quelle():
    erg = met.auswerten({})
    assert erg.folgen == [] and erg.einzel == []
    assert "Median erster Track: -" in met.zusammenfassung(erg)


def test_tabelle_hat_die_fuenf_spalten():
    d = liste(("Serie/Folge/1.mp3", 2 * MB), ("Serie/Folge/2.mp3", 3 * MB))
    kopf, zeile = met.tabelle(met.auswerten(d))
    assert kopf == "erster Track MB | groesster Track MB | Tracks | Folge gesamt MB | Serie / Folge"
    assert zeile.endswith("| Serie / Folge")
    assert "2.00" in zeile and "3.00" in zeile and "5.00" in zeile


def test_groesster_track_ist_der_groesste_nicht_der_erste():
    d = liste(("Serie/Folge/1.mp3", 2 * MB), ("Serie/Folge/2.mp3", 9 * MB), ("Serie/Folge/3.mp3", 4 * MB))
    f = met.auswerten(d).folgen[0]
    assert f.erste_bytes == 2 * MB
    assert f.groesste_bytes == 9 * MB


def test_zusammenfassung_any_track_schwellen_und_tracks_ueber_15():
    d = liste(
        ("A/f1/1.mp3", 3 * MB), ("A/f1/2.mp3", 4 * MB),  # A: kein Track > 5
        ("B/f1/1.mp3", 2 * MB), ("B/f1/2.mp3", 12 * MB),  # B: größter 12 -> > 5, > 10
        ("C/f1/1.mp3", 6 * MB), ("C/f1/2.mp3", 16 * MB), ("C/f1/3.mp3", 26 * MB),  # C: 16 und 26 > 15 -> > 25 auch
        ("D/f1/1.mp3", 30 * MB), ("D/f1/2.mp3", 1 * MB),  # D: erster Track klein, größter 30 -> alle Schwellen
    )
    erg = met.auswerten(d)
    zeilen = met.zusammenfassung(erg)
    assert "  mit mindestens einem Track > 5 MB: 3" in zeilen  # B, C, D
    assert "  mit mindestens einem Track > 10 MB: 3" in zeilen  # B, C, D (B: 12 > 10)
    assert "  mit mindestens einem Track > 15 MB: 2" in zeilen  # C, D
    assert "  mit mindestens einem Track > 25 MB: 2" in zeilen  # C, D
    # über 15 MB: C 16 und 26, D 30 -> 3 Tracks
    assert "Tracks über 15 MB (alle Ordner-Folgen zusammen): 3" in zeilen
    # die Zählung über den ersten Track bleibt unverändert
    assert "  erster Track > 5 MB: 2" in zeilen  # C (6 MB) und D (30 MB)


def test_nur_zusammenfassung_ohne_tabelle(monkeypatch, capsys):
    d = liste(("Serie/Folge/1.mp3", 20 * MB), ("Serie/Folge/2.mp3", 1 * MB))

    async def quelle(_k_sync, _wurzel):
        return d

    monkeypatch.setattr(met, "liste_quelle", quelle)
    monkeypatch.setattr(met.konfig_modul, "lade", lambda _pfad: type("K", (), {"sync": object()})())
    assert met.main(["--config", "x.toml", "--nur-zusammenfassung"]) == 0
    aus = capsys.readouterr().out
    assert "erster Track MB |" not in aus
    assert "Ordner-Folgen: 1" in aus
    assert "Tracks über 15 MB (alle Ordner-Folgen zusammen): 1" in aus

    assert met.main(["--config", "x.toml"]) == 0
    assert "erster Track MB | groesster Track MB" in capsys.readouterr().out
