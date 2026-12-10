#!/usr/bin/env python3
"""Testkopien für „Schneller Start“ (``docs/designs/schneller-start.md`` 3.1, Bauschritt S0, P34).

Baut aus einer vorhandenen mp3 eine Box-Kopie ``<ziel>/.box/<folge>/`` mit drei Stücken (``001.mp3`` bis ``003.mp3``) und einer gültigen ``stuecke.json``.
Damit testet die Box (S1) ohne HA (S2).

Start (aus ``box/``)::

    ../.venv/bin/python tools/testkopie.py eingabe.mp3 /tmp/medien/serie              # abschnitte, ffmpeg -c copy
    ../.venv/bin/python tools/testkopie.py eingabe.mp3 /tmp/medien/serie --kapitel    # kopie_art kapitel
    ../.venv/bin/python tools/testkopie.py --ohne-ffmpeg /tmp/medien/serie            # Platzhalter, kein Audio, kein ffmpeg
    ../.venv/bin/python tools/testkopie.py --erzeuge-quelle quelle.mp3                # Test-mp3 mit Kapiteln (ffmpeg-Sinus)

``--folge`` setzt den Namen der Folge (Vorgabe: Dateiname der Eingabe, bei ``--ohne-ffmpeg`` ``Testfolge.mp3``). ``--ohne-ffmpeg`` schreibt kleine Platzhalterdateien
(kein Audio) mit festen ``dauer_s`` (120, 300, 300); die Eingabedatei ist dort nur für ``quelle`` (Größe, Zeit) nötig und darf fehlen. Mit ffmpeg wird nur geschnitten
(``-c copy``, ohne Bild und Tags, ``kbit`` ist ``null``), die Schnittpunkte liegen gleichmäßig. Ein vorhandener Ordner der Kopie wird ersetzt. Die Skripte
schreiben nichts außer unter ``<ziel>/.box/`` (und ``--erzeuge-quelle``).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

PLATZHALTER_DAUERN = (120.0, 300.0, 300.0)
PLATZHALTER_BYTES = 2048
ANZAHL = 3
KBIT_PLATZHALTER = 128
START_TOLERANZ_S = 0.5  # data-model.md 5 (P49)


def stuecke_json(
    *, kopie_art: str, quelle: dict[str, Any], dauern: list[float], groessen: list[int], kbit: int | None, titel: list[str] | None = None
) -> dict[str, Any]:
    """Die ``stuecke.json`` nach Schema 3.1; ``start_s`` ist die Summe der Dauern davor."""
    stuecke: list[dict[str, Any]] = []
    start = 0.0
    for i, (d, b) in enumerate(zip(dauern, groessen), 1):
        st: dict[str, Any] = {"datei": f"{i:03d}.mp3", "start_s": round(start, 3), "dauer_s": round(d, 3), "bytes": b, "titel": None}
        if kopie_art == "kapitel":
            st["kapitel"] = i
            st["titel"] = (titel or [])[i - 1] if titel else f"Kapitel {i}"
        stuecke.append(st)
        start += d
    return {"v": 1, "kopie_art": kopie_art, "quelle": quelle, "kbit": kbit, "stuecke": stuecke}


def _natuerlicher_schluessel(name: str) -> tuple:
    """Dieselbe Regel wie ``tobibox.kopie.natuerlicher_schluessel`` (data-model.md 5): Ziffernblöcke als Zahl vor Textblöcken, Text ohne Groß-/Kleinschreibung, dann die Bytes."""
    teile = []
    for t in re.split(r"([0-9]+)", name):
        if t == "":
            continue
        teile.append((0, int(t)) if t[0] in "0123456789" and t.isascii() else (1, t.casefold()))
    return (tuple(teile), name.encode("utf-8", "surrogateescape"))


def pruefe_stuecke(doc: Any) -> list[str]:
    """Prüft ``stuecke.json`` nach 3.1. Gibt die Fehler zurück (leer = gültig)."""
    f: list[str] = []
    if not isinstance(doc, dict):
        return ["kein Objekt"]
    if doc.get("v") != 1:
        f.append("v")
    art = doc.get("kopie_art")
    if art not in ("kapitel", "abschnitte", "tracks"):
        f.append("kopie_art")
    q = doc.get("quelle")
    if not (isinstance(q, dict) and isinstance(q.get("bytes"), int) and isinstance(q.get("mtime_ns"), int) and isinstance(q.get("dauer_s"), (int, float))):
        f.append("quelle")
    qtracks: list[Any] = []
    if art == "tracks" and isinstance(q, dict):  # Start mit Polster 6.2: ``quelle.tracks``, je Track datei, bytes, mtime_ns, dauer_s
        qtracks = q.get("tracks") if isinstance(q.get("tracks"), list) else []
        if not qtracks or not all(
            isinstance(t, dict) and isinstance(t.get("datei"), str) and isinstance(t.get("bytes"), int) and isinstance(t.get("mtime_ns"), int)
            and isinstance(t.get("dauer_s"), (int, float)) for t in qtracks
        ):
            f.append("quelle.tracks")
            qtracks = []
        else:
            namen = [_natuerlicher_schluessel(t["datei"]) for t in qtracks]
            if any(a > b for a, b in zip(namen, namen[1:])):
                f.append("quelle.tracks: nicht natürlich sortiert")
    kb = doc.get("kbit")
    if not (kb is None or (isinstance(kb, int) and not isinstance(kb, bool) and kb > 0)):
        f.append("kbit")
    st = doc.get("stuecke")
    if not isinstance(st, list) or not st:
        return f + ["stuecke"]
    letzte_nr = 0
    breite = 4 if len(st) >= 1000 else 3
    for i, s in enumerate(st, 1):
        if not isinstance(s, dict):
            f.append(f"stueck {i}: kein Objekt")
            continue
        if s.get("datei") != f"{i:0{breite}d}.mp3":
            f.append(f"stueck {i}: datei")
        if not isinstance(s.get("dauer_s"), (int, float)) or s["dauer_s"] <= 0:
            f.append(f"stueck {i}: dauer_s")
        if not isinstance(s.get("bytes"), int) or s["bytes"] <= 0:
            f.append(f"stueck {i}: bytes")
        sst = s.get("start_s")
        if not isinstance(sst, (int, float)):
            f.append(f"stueck {i}: start_s")
        elif i == 1:
            if sst != 0:
                f.append("stueck 1: start_s muss 0 sein")
        else:
            vor = st[i - 2]
            if isinstance(vor, dict) and isinstance(vor.get("start_s"), (int, float)) and isinstance(vor.get("dauer_s"), (int, float)):
                if abs(sst - (vor["start_s"] + vor["dauer_s"])) > START_TOLERANZ_S:
                    f.append(f"stueck {i}: start_s")
        if "titel" not in s or not (s["titel"] is None or isinstance(s["titel"], str)):
            f.append(f"stueck {i}: titel")  # String oder null, auch bei kapitel
        if art == "kapitel":
            nr = s.get("kapitel")
            if not isinstance(nr, int) or isinstance(nr, bool) or nr < 1 or nr < letzte_nr:
                f.append(f"stueck {i}: kapitel")  # aufsteigend (gleiche Nummer = weiter geteilt), Lücken erlaubt (Zusammenlegen)
            else:
                letzte_nr = nr
        elif "kapitel" in s:
            f.append(f"stueck {i}: kapitel nur bei kopie_art kapitel")
        if art == "tracks" and qtracks:
            qt, qs = s.get("quell_track"), s.get("quell_start_s")
            vor_s = st[i - 2] if i > 1 and isinstance(st[i - 2], dict) else {}
            if not isinstance(qt, int) or isinstance(qt, bool) or not 0 <= qt < len(qtracks) or not isinstance(qs, (int, float)):
                f.append(f"stueck {i}: quell_track oder quell_start_s")
            elif i == 1:
                if qt != 0 or qs != 0:
                    f.append("stueck 1: quell_track und quell_start_s müssen 0 sein")
            elif qt == vor_s.get("quell_track"):
                if not isinstance(vor_s.get("quell_start_s"), (int, float)) or abs(qs - (vor_s["quell_start_s"] + vor_s.get("dauer_s", 0))) > START_TOLERANZ_S:
                    f.append(f"stueck {i}: quell_start_s")
            elif qt != vor_s.get("quell_track", -1) + 1 or qs != 0:
                f.append(f"stueck {i}: quell_track")  # steigt nie, lässt keinen Track aus, beginnt bei 0
    if art == "tracks" and qtracks and not f:
        summe = [0.0] * len(qtracks)
        for s in st:
            summe[s["quell_track"]] += s["dauer_s"]
        if st[-1]["quell_track"] != len(qtracks) - 1:
            f.append("ein Quell-Track ohne Stück")
        f += [f"quell_track {i}: Dauer weicht ab" for i, t in enumerate(qtracks) if abs(summe[i] - t["dauer_s"]) > 2.0]
    return f


def _ffprobe_dauer(pfad: Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(pfad)],
        check=True, capture_output=True, text=True,
    ).stdout.strip()
    return float(out)


def baue_testkopie(ziel: Path, folge: str, eingabe: Path | None, *, kapitel: bool = False, ohne_ffmpeg: bool = False) -> Path:
    """Baut ``<ziel>/.box/<folge>/``; ersetzt eine vorhandene Kopie. Gibt den Ordner der Kopie zurück."""
    art = "kapitel" if kapitel else "abschnitte"
    kopie = ziel / ".box" / folge
    arbeit = ziel / ".box" / f"{folge}@testkopie"
    shutil.rmtree(arbeit, ignore_errors=True)
    arbeit.mkdir(parents=True)
    try:
        if ohne_ffmpeg:
            dauern = list(PLATZHALTER_DAUERN)
            groessen = []
            for i in range(1, ANZAHL + 1):
                (arbeit / f"{i:03d}.mp3").write_bytes(bytes([i]) * PLATZHALTER_BYTES)
                groessen.append(PLATZHALTER_BYTES)
            if eingabe is not None and eingabe.is_file():
                st = eingabe.stat()
                quelle = {"bytes": st.st_size, "mtime_ns": st.st_mtime_ns, "dauer_s": sum(dauern)}
            else:
                quelle = {"bytes": 10_000_000, "mtime_ns": 1_733_400_000_000_000_000, "dauer_s": sum(dauern)}
            kbit: int | None = KBIT_PLATZHALTER
        else:
            if eingabe is None or not eingabe.is_file():
                raise SystemExit("Eingabe-mp3 fehlt (oder --ohne-ffmpeg benutzen)")
            if not (shutil.which("ffmpeg") and shutil.which("ffprobe")):
                raise SystemExit("ffmpeg/ffprobe nicht gefunden (oder --ohne-ffmpeg benutzen)")
            gesamt = _ffprobe_dauer(eingabe)
            teil = gesamt / ANZAHL
            for i in range(ANZAHL):
                cmd = ["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", f"{i * teil:.3f}", "-i", str(eingabe), "-t", f"{teil:.3f}",
                       "-map", "0:a:0", "-vn", "-map_metadata", "-1", "-c", "copy", str(arbeit / f"{i + 1:03d}.mp3")]
                subprocess.run(cmd, check=True)
            dauern = [_ffprobe_dauer(arbeit / f"{i:03d}.mp3") for i in range(1, ANZAHL + 1)]
            groessen = [(arbeit / f"{i:03d}.mp3").stat().st_size for i in range(1, ANZAHL + 1)]
            st = eingabe.stat()
            quelle = {"bytes": st.st_size, "mtime_ns": st.st_mtime_ns, "dauer_s": round(gesamt, 3)}
            kbit = None
        doc = stuecke_json(kopie_art=art, quelle=quelle, dauern=dauern, groessen=groessen, kbit=kbit)
        fehler = pruefe_stuecke(doc)
        if fehler:
            raise SystemExit("stuecke.json ungültig: " + ", ".join(fehler))
        tmp = arbeit / "stuecke.json.tmp"
        tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp, arbeit / "stuecke.json")  # als letzte Datei
        shutil.rmtree(kopie, ignore_errors=True)
        os.replace(arbeit, kopie)
    except BaseException:
        shutil.rmtree(arbeit, ignore_errors=True)
        raise
    return kopie


def erzeuge_quelle(pfad: Path, minuten: float = 3.0) -> None:
    """Test-mp3 mit drei Kapiteln (ffmpeg-Sinus, ffmetadata)."""
    if not shutil.which("ffmpeg"):
        raise SystemExit("ffmpeg nicht gefunden")
    gesamt_ms = int(minuten * 60_000)
    drittel = gesamt_ms // 3
    meta = ";FFMETADATA1\n"
    for i in range(3):
        ende = gesamt_ms if i == 2 else (i + 1) * drittel
        meta += f"[CHAPTER]\nTIMEBASE=1/1000\nSTART={i * drittel}\nEND={ende}\ntitle=Kapitel {i + 1}\n"
    with tempfile.TemporaryDirectory() as d:
        mf = Path(d) / "meta.txt"
        mf.write_text(meta, encoding="utf-8")
        subprocess.run(
            ["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=frequency=440:duration={minuten * 60:.0f}", "-i", str(mf),
             "-map_metadata", "1", "-map_chapters", "1", "-c:a", "libmp3lame", "-b:a", "128k", str(pfad)],
            check=True,
        )


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("eingabe", nargs="?", help="vorhandene mp3 (bei --ohne-ffmpeg nur für quelle, darf fehlen) oder, mit --erzeuge-quelle, der Zielpfad")
    p.add_argument("ziel", nargs="?", help="Serien-Ordner, in dem .box/<folge>/ entsteht")
    p.add_argument("--folge", help="Name der Folge (Vorgabe: Dateiname der Eingabe)")
    p.add_argument("--kapitel", action="store_true", help="kopie_art kapitel statt abschnitte")
    p.add_argument("--ohne-ffmpeg", action="store_true", help="Platzhalterdateien mit festen dauer_s, kein ffmpeg")
    p.add_argument("--erzeuge-quelle", metavar="PFAD", help="nur eine Test-mp3 mit drei Kapiteln erzeugen und beenden")
    a = p.parse_args(argv)
    if a.erzeuge_quelle:
        erzeuge_quelle(Path(a.erzeuge_quelle))
        print(a.erzeuge_quelle)
        return 0
    if a.ohne_ffmpeg and a.eingabe and not a.ziel:  # nur ein Pfad: das ist der Ziel-Ordner
        a.eingabe, a.ziel = None, a.eingabe
    if not a.ziel:
        p.error("ziel fehlt")
    eingabe = Path(a.eingabe) if a.eingabe else None
    folge = a.folge or (eingabe.name if eingabe else "Testfolge.mp3")
    print(baue_testkopie(Path(a.ziel), folge, eingabe, kapitel=a.kapitel, ohne_ffmpeg=a.ohne_ffmpeg))
    return 0


if __name__ == "__main__":
    sys.exit(main())
