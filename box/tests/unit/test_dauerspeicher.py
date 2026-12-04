"""``dauerspeicher``: ``var/dauern.json`` (B14), Treffer, Fehlschlag, Aufbau, Schreibregeln und Abbruch von ``lade_bibliothek``."""

from __future__ import annotations

import json
import os
import threading

import pytest
from fixtures.audio import erzeuge_serie, schreibe_wav

from tobibox import audiodauer, dauerspeicher, library
from tobibox.dauerspeicher import DauerSpeicher


@pytest.fixture
def welt(tmp_path, monkeypatch):
    """Medien mit zwei Serien (je 2 WAV), Speicher unter ``var/``; ``gelesen`` zählt die Dateien, die ``audiodauer`` öffnen musste."""
    medien = tmp_path / "medien"
    erzeuge_serie(medien, "a", ["01.wav", "02.wav"], serie_id="aaaaaaaaaaaa", dauer_s=2.0)
    erzeuge_serie(medien, "b", ["01.wav", "02.wav"], serie_id="bbbbbbbbbbbb", dauer_s=3.0)
    var = tmp_path / "var"
    gelesen: list[str] = []
    echt = audiodauer.dauer_s

    def zaehlend(pfad, **kw):
        gelesen.append(os.fspath(pfad))
        return echt(pfad, **kw)

    monkeypatch.setattr(audiodauer, "dauer_s", zaehlend)

    class W:
        pass

    w = W()
    w.medien, w.var, w.datei, w.gelesen = medien, var, var / "dauern.json", gelesen
    w.speicher = DauerSpeicher(w.datei)
    w.lade = lambda **kw: library.lade_bibliothek(medien, leise=True, dauern=kw.pop("dauern", w.speicher), **kw)
    return w


def inhalt(w):
    return json.loads(w.datei.read_text(encoding="utf-8"))


def test_erster_lauf_liest_alles_und_schreibt_zweiter_oeffnet_nichts(welt):
    b1 = welt.lade()
    assert len(welt.gelesen) == 4
    d = inhalt(welt)
    assert d["schema_version"] == 1 and d["verfahren"] == audiodauer.VERFAHREN
    assert sorted(d["tracks"]) == ["a/01.wav", "a/02.wav", "b/01.wav", "b/02.wav"]
    groesse, mtime, dauer = d["tracks"]["a/01.wav"]
    st = (welt.medien / "a" / "01.wav").stat()
    assert (groesse, mtime) == (st.st_size, st.st_mtime_ns) and dauer == pytest.approx(2.0)
    welt.gelesen.clear()
    b2 = welt.lade()
    assert welt.gelesen == []  # Treffer: keine Datei geöffnet
    assert b2.serien == b1.serien  # dasselbe Ergebnis wie ohne Speicher
    assert b2.serie("bbbbbbbbbbbb").dauern["01.wav"] == (pytest.approx(3.0),)


def test_ergebnis_gleich_wie_ohne_speicher(welt):
    welt.lade()
    assert welt.lade().serien == library.lade_bibliothek(welt.medien, leise=True).serien


def test_keine_schreibung_ohne_aenderung(welt):
    welt.lade()
    vorher = welt.datei.stat()
    inode = vorher.st_ino
    welt.lade()
    nachher = welt.datei.stat()
    assert (nachher.st_ino, nachher.st_mtime_ns) == (inode, vorher.st_mtime_ns)
    assert not welt.datei.with_name("dauern.json.bak").exists() and not welt.datei.with_name("dauern.json.tmp").exists()


@pytest.mark.parametrize("was", ["groesse", "mtime"])
def test_andere_groesse_oder_mtime_liest_nur_diese_datei_neu(welt, was):
    welt.lade()
    ziel = welt.medien / "a" / "02.wav"
    if was == "groesse":
        ziel.write_bytes(ziel.read_bytes() + b"\0\0")
    else:
        st = ziel.stat()
        os.utime(ziel, ns=(st.st_atime_ns, st.st_mtime_ns + 5_000_000_000))
    welt.gelesen.clear()
    welt.lade()
    assert welt.gelesen == [os.fspath(ziel)]
    st = ziel.stat()
    assert inhalt(welt)["tracks"]["a/02.wav"][:2] == [st.st_size, st.st_mtime_ns]


def test_weggefallene_eintraege_fallen_beim_naechsten_schreiben_weg(welt):
    welt.lade()
    (welt.medien / "b" / "02.wav").unlink()
    welt.gelesen.clear()
    welt.lade()
    assert welt.gelesen == []
    assert sorted(inhalt(welt)["tracks"]) == ["a/01.wav", "a/02.wav", "b/01.wav"]


def test_dauer_null_wird_gespeichert_und_nicht_neu_gelesen(welt):
    (welt.medien / "a" / "02.wav").write_bytes(b"kein wav")
    welt.lade()
    assert inhalt(welt)["tracks"]["a/02.wav"][2] is None
    welt.gelesen.clear()
    b = welt.lade()
    assert welt.gelesen == [] and b.serie("aaaaaaaaaaaa").dauern["02.wav"] == (None,)


def test_folgen_ordner_schluessel_relativ_zum_medienordner(tmp_path):
    medien = tmp_path / "m"
    (medien / "s" / "x").mkdir(parents=True)
    schreibe_wav(medien / "s" / "x" / "t1.wav", 1.0)
    schreibe_wav(medien / "s" / "x" / "t2.wav", 1.5)
    sp = DauerSpeicher(tmp_path / "var" / "dauern.json")
    bib = library.lade_bibliothek(medien, leise=True, dauern=sp)
    assert sorted(json.loads(sp.pfad.read_text())["tracks"]) == ["s/x/t1.wav", "s/x/t2.wav"]
    assert bib.serie("s").dauern["x"] == (pytest.approx(1.0), pytest.approx(1.5))


@pytest.mark.parametrize(
    "text",
    [
        "das ist kein json",
        "[1, 2]",
        "{}",
        '{"schema_version": 1, "verfahren": 1}',
        '{"schema_version": 1, "verfahren": 1, "tracks": {"a/01.wav": [1, 2]}}',
        '{"schema_version": 1, "verfahren": 1, "tracks": {"a/01.wav": ["x", 2, 3.0]}}',
        '{"schema_version": 1, "verfahren": 1, "tracks": {"a/01.wav": [1, 2, "lang"]}}',
        '{"schema_version": 1, "verfahren": 1, "tracks": []}',
        '{"schema_version": 0, "verfahren": 1, "tracks": {}}',
    ],
)
def test_kaputte_datei_gilt_als_leer_und_wird_ersetzt(welt, text):
    welt.var.mkdir()
    welt.datei.write_text(text, encoding="utf-8")
    welt.lade()
    assert len(welt.gelesen) == 4
    assert sorted(inhalt(welt)["tracks"]) == ["a/01.wav", "a/02.wav", "b/01.wav", "b/02.wav"]
    assert not list(welt.var.glob("dauern.json.*"))  # kein .defekt, kein .bak


def test_ungueltiges_utf8_ist_kaputt(welt):
    welt.var.mkdir()
    welt.datei.write_bytes(b"\xff\xfe\x00")
    welt.lade()
    assert len(welt.gelesen) == 4 and inhalt(welt)["schema_version"] == 1


def test_neuere_schema_version_wird_nicht_ueberschrieben(welt):
    welt.var.mkdir()
    neu = json.dumps({"schema_version": 2, "verfahren": 1, "tracks": {"a/01.wav": [1, 2, 3.0]}, "neu": True})
    welt.datei.write_text(neu, encoding="utf-8")
    b = welt.lade()
    assert len(welt.gelesen) == 4 and len(b.serien) == 2  # alles gelesen, Bibliothek vollständig
    assert welt.datei.read_text(encoding="utf-8") == neu
    assert not list(welt.var.glob("dauern.json.*"))


def test_anderes_verfahren_gilt_als_leer(welt):
    welt.lade()
    d = inhalt(welt)
    d["verfahren"] = audiodauer.VERFAHREN + 1
    d["tracks"]["a/01.wav"][2] = 999.0  # würde auffallen, wenn der Eintrag benutzt würde
    welt.datei.write_text(json.dumps(d), encoding="utf-8")
    welt.gelesen.clear()
    b = welt.lade()
    assert len(welt.gelesen) == 4
    assert b.serie("aaaaaaaaaaaa").dauern["01.wav"] == (pytest.approx(2.0),)
    assert inhalt(welt)["verfahren"] == audiodauer.VERFAHREN


def test_nur_lesen_nutzt_den_speicher_schreibt_aber_nie(welt):
    welt.lade()
    inode = welt.datei.stat().st_ino
    ro = DauerSpeicher(welt.datei, nur_lesen=True)
    welt.gelesen.clear()
    welt.lade(dauern=ro)
    assert welt.gelesen == []
    (welt.medien / "a" / "02.wav").write_bytes(b"neu")  # eine Änderung, die einen Schreibvorgang auslösen würde
    welt.lade(dauern=ro)
    assert welt.datei.stat().st_ino == inode and inhalt(welt)["tracks"]["a/02.wav"][0] != 3
    ohne = DauerSpeicher(welt.var / "gibt-es-nicht" / "dauern.json", nur_lesen=True)
    welt.lade(dauern=ohne)
    assert not (welt.var / "gibt-es-nicht").exists()


def test_unlesbare_datei_gilt_als_leer_warnung_und_wird_ersetzt(welt, protokoll):
    welt.lade()
    os.chmod(welt.datei, 0)
    try:
        if os.access(welt.datei, os.R_OK):
            pytest.skip("läuft mit Rechten, die ``chmod 0`` übergehen (root)")
        welt.gelesen.clear()
        b = library.lade_bibliothek(welt.medien, dauern=welt.speicher)  # nicht leise: Protokoll
        assert len(welt.gelesen) == 4 and len(b.serien) == 2
        assert [z["ebene"] for z in protokoll.finde("dauern") if z["ergebnis"] == "unlesbar"] == ["WARNING"]
        assert len(inhalt(welt)["tracks"]) == 4  # ersetzt (``os.replace`` im Verzeichnis geht auch bei gesperrter Datei)
    finally:
        if welt.datei.exists():
            os.chmod(welt.datei, 0o644)


def test_unlesbare_datei_nur_lesen_schreibt_nie(welt):
    welt.lade()
    vorher = welt.datei.read_bytes()
    os.chmod(welt.datei, 0)
    try:
        if os.access(welt.datei, os.R_OK):
            pytest.skip("läuft mit Rechten, die ``chmod 0`` übergehen (root)")
        b = welt.lade(dauern=DauerSpeicher(welt.datei, nur_lesen=True))
        assert len(b.serien) == 2
    finally:
        os.chmod(welt.datei, 0o644)
    assert welt.datei.read_bytes() == vorher


def test_name_mit_ungueltigem_utf8_wird_nicht_gespeichert_und_nichts_bricht(tmp_path):
    medien = tmp_path / "m"
    ordner = medien / "s"
    ordner.mkdir(parents=True)
    schlecht = ordner / os.fsdecode(b"caf\xe9.wav")
    try:
        schreibe_wav(schlecht, 1.0)
    except OSError:
        pytest.skip("Dateisystem erlaubt keine Namen mit ungültigem UTF-8")
    schreibe_wav(ordner / "gut.wav", 2.0)
    sp = DauerSpeicher(tmp_path / "var" / "dauern.json")
    for _ in range(2):  # auch der zweite Lauf (Datei vorhanden) geht
        bib = library.lade_bibliothek(medien, leise=True, dauern=sp)
    assert sorted(json.loads(sp.pfad.read_text())["tracks"]) == ["s/gut.wav"]
    assert len(bib.serien) == 1


def test_schluessel_mit_ungueltigem_utf8_direkt(welt):
    """Auch wo das Dateisystem solche Namen nicht anlegen lässt (macOS): der Schlüssel wird nie gespeichert, ``beende`` bricht nicht ab."""
    lauf = welt.speicher.beginne()
    echt = welt.medien / "a" / "01.wav"
    assert lauf.dauer(echt, os.fsdecode(b"a/caf\xe9.wav")) == pytest.approx(2.0)
    assert lauf.dauer(echt, "a/01.wav") == pytest.approx(2.0)
    assert lauf.beende() is True
    assert list(inhalt(welt)["tracks"]) == ["a/01.wav"]


def test_lesefehler_wird_nicht_als_null_gemerkt(welt, monkeypatch):
    echt_wav = audiodauer._wav
    ziel = welt.medien / "a" / "01.wav"

    def eio(pfad):
        if pfad == ziel:
            raise OSError(5, "Input/output error")
        return echt_wav(pfad)

    monkeypatch.setattr(audiodauer, "_wav", eio)
    b = welt.lade()
    assert b.serie("aaaaaaaaaaaa").dauern["01.wav"] == (None,)
    assert "a/01.wav" not in inhalt(welt)["tracks"] and len(inhalt(welt)["tracks"]) == 3
    monkeypatch.setattr(audiodauer, "_wav", echt_wav)
    welt.gelesen.clear()
    b = welt.lade()  # nächstes Mal wird sie neu gelesen
    assert welt.gelesen == [os.fspath(ziel)] and b.serie("aaaaaaaaaaaa").dauern["01.wav"] == (pytest.approx(2.0),)


def test_dauer_s_ohne_strikt_verhaelt_sich_wie_bisher(tmp_path, monkeypatch):
    p = schreibe_wav(tmp_path / "a.wav", 1.0)
    monkeypatch.setattr(audiodauer, "_wav", lambda pfad: (_ for _ in ()).throw(OSError(5, "EIO")))
    assert audiodauer.dauer_s(p) is None
    with pytest.raises(OSError):
        audiodauer.dauer_s(p, strikt=True)


def test_lauf_ohne_sicht_leert_den_speicher_nicht(welt):
    welt.lade()
    vorher = welt.datei.read_bytes()
    for n in ("a", "b"):
        for f in (welt.medien / n).glob("*.wav"):
            f.unlink()
    welt.lade()
    assert welt.datei.read_bytes() == vorher


def test_ordner_mit_fehler_behaelt_seinen_alten_stand(welt, monkeypatch):
    welt.lade()
    echt = library._serie_aus_ordner

    def boese(ordner, medien, *rest):
        if ordner.name == "b":
            raise RuntimeError("kaputt")
        return echt(ordner, medien, *rest)

    monkeypatch.setattr(library, "_serie_aus_ordner", boese)
    (welt.medien / "a" / "02.wav").unlink()  # Änderung, die ein Schreiben auslöst
    welt.lade()
    assert sorted(inhalt(welt)["tracks"]) == ["a/01.wav", "b/01.wav", "b/02.wav"]


def test_abbruch_kurz_vor_dem_schreiben_schreibt_nicht(welt, monkeypatch):
    stopp = threading.Event()
    echt = dauerspeicher.DauerLauf.hat_geaendert

    def hat(self):
        r = echt(self)
        stopp.set()  # Abbruch kommt zwischen Prüfung und Schreiben
        return r

    monkeypatch.setattr(dauerspeicher.DauerLauf, "hat_geaendert", hat)
    lauf = welt.speicher.beginne(abbruch=stopp)
    lauf.dauer(welt.medien / "a" / "01.wav", "a/01.wav")
    assert lauf.beende() is False and not welt.datei.exists()


def test_schreibfehler_ist_nicht_tödlich(welt, monkeypatch):
    def kaputt(*a, **k):
        raise UnicodeEncodeError("utf-8", "x", 0, 1, "kaputt")

    monkeypatch.setattr(dauerspeicher, "schreibe", kaputt)
    b = welt.lade()
    assert len(b.serien) == 2 and not welt.datei.exists()


def test_ohne_speicher_wie_bisher(welt):
    b = library.lade_bibliothek(welt.medien, leise=True)
    assert len(welt.gelesen) == 4 and len(b.serien) == 2 and not welt.var.exists()


def test_lauf_ohne_tracks_schreibt_keine_leere_datei(tmp_path):
    medien = tmp_path / "m"
    medien.mkdir()
    sp = DauerSpeicher(tmp_path / "var" / "dauern.json")
    library.lade_bibliothek(medien, leise=True, dauern=sp)
    assert not sp.pfad.exists()


def test_protokoll_leer_info_und_leise(welt, protokoll):
    welt.lade()  # leise: nichts
    assert protokoll.finde("dauern") == []
    library.lade_bibliothek(welt.medien, dauern=DauerSpeicher(welt.var / "x.json"))
    zeilen = protokoll.finde("dauern")
    assert [z["ergebnis"] for z in zeilen] == ["leer", "geschrieben"] and all(z["ebene"] == "INFO" for z in zeilen)


# --- Abbruch (B14, B) ----------------------------------------------------------------------------------------------


def test_abbruch_gesetzt_vorher_endet_sofort_ohne_lesen_und_ohne_schreiben(welt):
    stopp = threading.Event()
    stopp.set()
    with pytest.raises(library.LadenAbgebrochen):
        welt.lade(abbruch=stopp)
    assert welt.gelesen == [] and not welt.datei.exists()


def test_abbruch_mitten_im_lauf_schreibt_nichts_und_liest_nicht_weiter(welt, monkeypatch):
    stopp = threading.Event()
    echt = audiodauer.dauer_s

    def mit_stopp(pfad, **kw):
        r = echt(pfad, **kw)
        if pfad.name == "01.wav" and pfad.parent.name == "a":
            stopp.set()  # während der ersten Datei
        return r

    monkeypatch.setattr(audiodauer, "dauer_s", mit_stopp)
    with pytest.raises(library.LadenAbgebrochen):
        welt.lade(abbruch=stopp)
    assert not welt.var.exists()


def test_abbruch_laesst_einen_vorhandenen_speicher_unveraendert(welt):
    welt.lade()
    vorher = welt.datei.read_bytes()
    (welt.medien / "b" / "01.wav").write_bytes(b"geaendert")
    stopp = threading.Event()
    stopp.set()
    with pytest.raises(library.LadenAbgebrochen):
        welt.lade(abbruch=stopp)
    assert welt.datei.read_bytes() == vorher


def test_abbruch_beendet_viele_dateien_schnell(tmp_path, monkeypatch):
    medien = tmp_path / "m"
    for i in range(30):
        erzeuge_serie(medien, f"s{i:02d}", [f"{j}.wav" for j in range(10)], serie_id=f"{i:012d}", dauer_s=0.1)
    stopp = threading.Event()
    n = 0
    echt = audiodauer.dauer_s

    def langsam(pfad, **kw):
        nonlocal n
        n += 1
        if n == 5:
            stopp.set()
        return echt(pfad, **kw)

    monkeypatch.setattr(audiodauer, "dauer_s", langsam)
    with pytest.raises(library.LadenAbgebrochen):
        library.lade_bibliothek(medien, leise=True, dauern=DauerSpeicher(tmp_path / "v" / "dauern.json"), abbruch=stopp)
    assert n <= 6  # ein Track nach dem Setzen, nicht die übrigen 295


# --- W1-3: Teilladen (``library.lade_teil``) und Speicher im Prozess ---------------------------------------------------------------


def test_teilladen_liest_nur_den_ordner_und_schreibt_die_datei_nie(welt):
    bib = welt.lade()  # volles Laden: schreibt die Datei
    assert welt.datei.exists() and len(welt.gelesen) == 4
    vorher = welt.datei.read_bytes()
    erzeuge_serie(welt.medien, "c", ["01.wav"], serie_id="cccccccccccc", dauer_s=1.0)  # neu im Medienordner
    welt.gelesen.clear()
    teil = library.lade_teil(welt.medien, "c", bib, dauern=welt.speicher)
    assert teil is not None
    assert [s.ordner for s in teil.serien] == ["a", "b", "c"]  # sortiert eingefügt, die anderen unverändert
    assert welt.gelesen == [str(welt.medien / "c" / "01.wav")]  # nur der neue Track wurde geöffnet
    assert welt.datei.read_bytes() == vorher  # ``dauern.json`` bleibt unberührt
    # das nächste Teilladen (5 s später) öffnet den Kopf nicht noch einmal: der Speicher im Prozess
    welt.gelesen.clear()
    library.lade_teil(welt.medien, "c", teil, dauern=welt.speicher)
    assert welt.gelesen == []
    # das nächste volle Laden schreibt die Datei und öffnet nichts mehr
    welt.gelesen.clear()
    welt.lade()
    assert welt.gelesen == [] and "c/01.wav" in json.loads(welt.datei.read_text())["tracks"]


def test_teilladen_ersetzt_den_ordner_und_entfernt_einen_verschwundenen(welt):
    bib = welt.lade()
    (welt.medien / "b" / "02.wav").unlink()
    teil = library.lade_teil(welt.medien, "b", bib, dauern=welt.speicher)
    assert [s.folgen for s in teil.serien if s.ordner == "b"] == [("01.wav",)]
    import shutil

    shutil.rmtree(welt.medien / "a")
    teil2 = library.lade_teil(welt.medien, "a", teil, dauern=welt.speicher)
    assert [s.ordner for s in teil2.serien] == ["b"]


def test_teilladen_mit_doppelter_serien_id_gibt_none(welt):
    bib = welt.lade()
    erzeuge_serie(welt.medien, "d", ["01.wav"], serie_id="aaaaaaaaaaaa", dauer_s=1.0)  # dieselbe ID wie ``a``
    assert library.lade_teil(welt.medien, "d", bib, dauern=welt.speicher) is None


def test_teilladen_abbruch_wirft_und_aendert_nichts(welt):
    bib = welt.lade()
    ab = threading.Event()
    ab.set()
    with pytest.raises(library.LadenAbgebrochen):
        library.lade_teil(welt.medien, "a", bib, dauern=welt.speicher, abbruch=ab)
