"""``audiodauer``: Dauer aus den Kopfdaten (Entscheidung I, 09.11.), Dateien entstehen zur Laufzeit."""

from __future__ import annotations

import shutil
import struct
import subprocess

import pytest
from fixtures import audio

from tobibox import audiodauer, library


def mp3_cbr(pfad, sekunden, xing_frames=None, id3=False):
    """MPEG-1 Layer III, 128 kbit/s, 44,1 kHz, Stereo: Frames zu 417 Bytes (ohne Füllbyte)."""
    kopf = bytes([0xFF, 0xFB, 0x90, 0x00])
    frame = kopf + bytes(413)
    inhalt = b""
    if id3:
        inhalt += b"ID3\x03\x00\x00" + bytes([0, 0, 0, 20]) + bytes(20)
    if xing_frames is not None:
        erster = bytearray(frame)
        erster[36:40] = b"Xing"
        erster[40:44] = struct.pack(">I", 1)
        erster[44:48] = struct.pack(">I", xing_frames)
        inhalt += bytes(erster)
    else:
        n = round(sekunden * 128000 / 8 / 417)
        inhalt += frame * n
    pfad.write_bytes(inhalt)


def test_wav(tmp_path):
    p = audio.schreibe_wav(tmp_path / "a.wav", 12.5, rate=100)
    assert audiodauer.dauer_s(p) == pytest.approx(12.5)


def test_mp3_feste_bitrate(tmp_path):
    p = tmp_path / "a.mp3"
    mp3_cbr(p, 100.0)
    assert audiodauer.dauer_s(p) == pytest.approx(100.0, abs=0.1)


def test_mp3_mit_id3_kopf(tmp_path):
    p = tmp_path / "a.mp3"
    mp3_cbr(p, 50.0, id3=True)
    assert audiodauer.dauer_s(p) == pytest.approx(50.0, abs=0.1)


def test_mp3_xing_kopf_zaehlt_die_frames(tmp_path):
    p = tmp_path / "a.mp3"
    mp3_cbr(p, 0, xing_frames=1000)
    assert audiodauer.dauer_s(p) == pytest.approx(1000 * 1152 / 44100)


def box(typ: bytes, inhalt: bytes) -> bytes:
    return struct.pack(">I4s", 8 + len(inhalt), typ) + inhalt


def test_m4a_mvhd(tmp_path):
    mvhd = box(b"mvhd", bytes([0]) + bytes(3) + bytes(8) + struct.pack(">II", 1000, 123600) + bytes(80))
    p = tmp_path / "a.m4a"
    p.write_bytes(box(b"ftyp", b"M4A \x00\x00\x00\x00") + box(b"mdat", bytes(50)) + box(b"moov", mvhd))
    assert audiodauer.dauer_s(p) == pytest.approx(123.6)


def test_flac_streaminfo(tmp_path):
    info = bytearray(34)
    wert = (44100 << 44) | (2 << 41) | (15 << 36) | (44100 * 90)  # 90 s
    info[10:18] = wert.to_bytes(8, "big")
    p = tmp_path / "a.flac"
    p.write_bytes(b"fLaC" + bytes([0x80, 0, 0, 34]) + bytes(info))
    assert audiodauer.dauer_s(p) == pytest.approx(90.0)


@pytest.mark.parametrize("name", ["a.ogg", "a.opus", "a.aac"])
def test_nicht_unterstuetzte_formate_sind_unbekannt(tmp_path, name):
    (tmp_path / name).write_bytes(bytes(100))
    assert audiodauer.dauer_s(tmp_path / name) is None


@pytest.mark.parametrize("name", ["a.wav", "a.mp3", "a.m4a", "a.flac"])
def test_kaputte_oder_leere_dateien_sind_unbekannt(tmp_path, name):
    (tmp_path / name).write_bytes(b"")
    assert audiodauer.dauer_s(tmp_path / name) is None
    (tmp_path / name).write_bytes(b"kein audio")
    assert audiodauer.dauer_s(tmp_path / name) is None


def test_fehlende_datei_ist_unbekannt(tmp_path):
    assert audiodauer.dauer_s(tmp_path / "gibt-es-nicht.mp3") is None


def test_bibliothek_kennt_die_dauer_von_folgen_und_tracks(tmp_path):
    ordner = audio.erzeuge_serie(tmp_path, "rabe", ["a.wav", "b.wav"], serie_id="3f9a1c07b2d4", dauer_s=2.0)
    audio.erzeuge_folge_ordner(ordner, "CD", ["01.wav", "02.wav"], dauer_s=1.0)
    audio.schreibe_serie_json(ordner, "3f9a1c07b2d4", "Rabe", ["a.wav", "CD", "b.wav"])
    audio.erzeuge_serie(tmp_path, "ueb", ["u.wav"], serie_id="c07d2e91a45b", typ="ueberraschung")
    (s,) = [x for x in library.lade_bibliothek(tmp_path, leise=True).serien if x.id == "3f9a1c07b2d4"]
    assert s.dauern["a.wav"] == (pytest.approx(2.0),)
    assert s.dauern["CD"] == (pytest.approx(1.0), pytest.approx(1.0))


def test_bibliothek_ohne_serie_json_kennt_die_dauer(tmp_path):
    audio.erzeuge_serie(tmp_path, "lose", ["a.wav"], mit_serie_json=False, dauer_s=1.5)
    audio.erzeuge_serie(tmp_path, "ueb", ["u.wav"], serie_id="c07d2e91a45b", typ="ueberraschung")
    (s,) = [x for x in library.lade_bibliothek(tmp_path, leise=True).serien if x.id == "lose"]
    assert s.dauern["a.wav"] == (pytest.approx(1.5),)


def test_bibliothek_unbekanntes_format_gibt_none(tmp_path):
    ordner = audio.erzeuge_serie(tmp_path, "rabe", ["a.wav"], serie_id="3f9a1c07b2d4")
    (ordner / "b.ogg").write_bytes(bytes(50))
    audio.schreibe_serie_json(ordner, "3f9a1c07b2d4", "Rabe", ["a.wav", "b.ogg"])
    audio.erzeuge_serie(tmp_path, "ueb", ["u.wav"], serie_id="c07d2e91a45b", typ="ueberraschung")
    (s,) = [x for x in library.lade_bibliothek(tmp_path, leise=True).serien if x.id == "3f9a1c07b2d4"]
    assert s.dauern["b.ogg"] == (None,)


# --- B9: variable Bitrate ohne Xing-/VBRI-Kopf ---------------------------------------------------------------


def _frame_128():
    return bytes([0xFF, 0xFB, 0x90, 0x00]) + bytes(413)  # 417 Bytes


def _frame_64():
    # MPEG-1 Layer III, 64 kbit/s (Index 5), 44,1 kHz: 144 * 64000 // 44100 = 208 Bytes
    return bytes([0xFF, 0xFB, 0x50, 0x00]) + bytes(204)


def test_mp3_mit_wechselnder_bitrate_ohne_kopf_hat_keine_dauer(tmp_path):
    p = tmp_path / "vbr.mp3"
    p.write_bytes(_frame_128() * 5 + _frame_64() * 10 + _frame_128() * 5000)
    assert audiodauer.dauer_s(p) is None  # besser keine als eine falsche Dauer


def test_mp3_mit_gleicher_bitrate_hat_weiter_eine_dauer(tmp_path):
    p = tmp_path / "cbr.mp3"
    mp3_cbr(p, 100.0, id3=True)
    assert audiodauer.dauer_s(p) == pytest.approx(100.0, abs=0.1)


def test_mp3_mit_wechselnder_bitrate_und_xing_kopf_behaelt_die_dauer(tmp_path):
    erster = bytearray(_frame_128())
    erster[36:40] = b"Xing"
    erster[40:44] = struct.pack(">I", 1)
    erster[44:48] = struct.pack(">I", 1000)
    p = tmp_path / "vbr_xing.mp3"
    p.write_bytes(bytes(erster) + _frame_64() * 10 + _frame_128() * 100)
    assert audiodauer.dauer_s(p) == pytest.approx(1000 * 1152 / 44100)


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg fehlt")
def test_echte_vbr_datei_ohne_kopf_hat_keine_dauer_mit_kopf_die_richtige(tmp_path):
    """Mit ``ffmpeg`` erzeugt: Rauschen, dann Sinus, variable Bitrate (``-q:a 4``)."""
    quelle = tmp_path / "q.wav"
    ohne, mit = tmp_path / "ohne.mp3", tmp_path / "mit.mp3"
    filt = "anoisesrc=d=2:c=pink:r=44100,volume=0.5[a];sine=f=440:d=8:r=44100[b];[a][b]concat=n=2:v=0:a=1"
    for ziel, xing in ((ohne, "0"), (mit, "1")):
        r = subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-filter_complex", filt, "-ac", "2", "-c:a", "libmp3lame", "-q:a", "4",
             "-write_xing", xing, "-id3v2_version", "0", str(ziel)],
            capture_output=True,
        )
        assert r.returncode == 0, r.stderr.decode()
    assert audiodauer.dauer_s(ohne) is None
    assert audiodauer.dauer_s(mit) == pytest.approx(10.0, abs=0.2)


# --- B14 (F): MP3 erst kurz lesen ----------------------------------------------------------------------------------


def gross_mit_xing(pfad, frames=5000, id3_laenge=None, mono=False):
    """Xing-Frame vorn, danach über 300 KB Frames: der kurze Lesepfad muss reichen."""
    inhalt = b""
    if id3_laenge is not None:
        inhalt += b"ID3\x03\x00\x00" + bytes([(id3_laenge >> 21) & 0x7F, (id3_laenge >> 14) & 0x7F, (id3_laenge >> 7) & 0x7F, id3_laenge & 0x7F]) + bytes(id3_laenge)
    kopf = bytes([0xFF, 0xFB, 0x90, 0xC0 if mono else 0x00])
    erster = bytearray(kopf + bytes(413))
    versatz = 4 + (17 if mono else 32)
    erster[versatz : versatz + 4] = b"Info"
    erster[versatz + 4 : versatz + 8] = struct.pack(">I", 1)
    erster[versatz + 8 : versatz + 12] = struct.pack(">I", frames)
    inhalt += bytes(erster) + (kopf + bytes(413)) * 800
    pfad.write_bytes(inhalt)


class LeseZaehler:
    """Ersetzt ``open`` in ``audiodauer`` und zählt die gelesenen Bytes."""

    def __init__(self, monkeypatch):
        self.bytes = 0
        self.liest = 0
        echt = open

        def zaehlend(pfad, modus="rb"):
            f = echt(pfad, modus)
            orig = f.read
            zaehler = self

            class Huelle:
                def read(self, n=-1):
                    d = orig(n)
                    zaehler.bytes += len(d)
                    zaehler.liest += 1
                    return d

                def __getattr__(self, name):
                    return getattr(f, name)

                def __enter__(self):
                    return self

                def __exit__(self, *a):
                    f.close()

            return Huelle()

        monkeypatch.setattr(audiodauer, "open", zaehlend, raising=False)


@pytest.mark.parametrize("id3_laenge", [None, 0, 300, 70000])
@pytest.mark.parametrize("mono", [False, True])
def test_mp3_mit_xing_kopf_liest_nur_den_anfang(tmp_path, monkeypatch, id3_laenge, mono):
    p = tmp_path / "a.mp3"
    gross_mit_xing(p, frames=5000, id3_laenge=id3_laenge, mono=mono)
    assert p.stat().st_size > 300_000
    z = LeseZaehler(monkeypatch)
    monkeypatch.setattr(audiodauer, "_bitrate_wechselt", lambda *a: pytest.fail("voller Lesepfad"))
    assert audiodauer.dauer_s(p) == pytest.approx(5000 * 1152 / 44100)
    assert z.bytes <= 10 + audiodauer._MP3_KURZ_BYTES  # 10 Byte ID3-Kopf + kurzer Puffer, kein 256-KB-Lesen


def test_mp3_ohne_xing_liest_weiter_wie_bisher(tmp_path, monkeypatch):
    p = tmp_path / "a.mp3"
    mp3_cbr(p, 100.0)  # 100 s bei 128 kbit/s: 1,6 MB, kein Kopf
    z = LeseZaehler(monkeypatch)
    assert audiodauer.dauer_s(p) == pytest.approx(100.0, abs=0.1)
    assert z.bytes > audiodauer._MP3_KURZ_BYTES  # voller Puffer (256 KB) wurde gelesen


def _kurz_gleich_voll(monkeypatch, pfade):
    kurz = [audiodauer.dauer_s(p) for p in pfade]
    monkeypatch.setattr(audiodauer, "_MP3_KURZ_BYTES", audiodauer._MP3_PRUEF_BYTES + 1)  # wie vorher: nur der volle Pfad
    voll = [audiodauer.dauer_s(p) for p in pfade]
    return kurz, voll


def test_mp3_ergebnis_mit_kurzem_pfad_gleich_wie_voller_pfad(tmp_path, monkeypatch):
    pfade = []
    for i, (id3, mono) in enumerate([(None, False), (0, False), (500, True), (70000, False)]):
        p = tmp_path / f"x{i}.mp3"
        gross_mit_xing(p, frames=1234 + i, id3_laenge=id3, mono=mono)
        pfade.append(p)
    for i, sek in enumerate([10.0, 100.0]):  # ohne Kopf, feste Bitrate
        p = tmp_path / f"c{i}.mp3"
        mp3_cbr(p, sek, id3=bool(i))
        pfade.append(p)
    p = tmp_path / "klein.mp3"  # kleiner als der kurze Puffer
    mp3_cbr(p, 0, xing_frames=777)
    pfade.append(p)
    p = tmp_path / "xing-am-ende.mp3"  # Kopf reicht über das Ende des kurzen Puffers
    p.write_bytes(bytes(audiodauer._MP3_KURZ_BYTES - 10) + bytes([0xFF, 0xFB, 0x90, 0x00]) + bytes(2000))
    pfade.append(p)
    p = tmp_path / "xing-ohne-frames.mp3"  # Kopf ohne Frames-Feld: wie bisher über die Bitrate
    mp3_cbr(p, 60.0)
    roh = bytearray(p.read_bytes())
    roh[36:40] = b"Xing"
    roh[40:44] = struct.pack(">I", 0)
    p.write_bytes(bytes(roh))
    pfade.append(p)
    p = tmp_path / "leer.mp3"
    p.write_bytes(b"")
    pfade.append(p)
    kurz, voll = _kurz_gleich_voll(monkeypatch, pfade)
    assert kurz == voll
    assert kurz[0] == pytest.approx(1234 * 1152 / 44100)
