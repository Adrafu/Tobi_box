#!/usr/bin/env python3
"""Messung F4 (``docs/designs/schneller-start.md`` 5.5 und 9): Wie lange dauern rsync-Aufrufe zum NAS, zuhause und über den Hotspot?

Start am Pi (Dienstbenutzer ``tobibox``, damit die Passwortdatei lesbar ist; der laufende Dienst darf weiterlaufen):

    cd ~/Tobi_box/box && sudo -u tobibox /opt/tobibox/venv/bin/python tools/messung_f4.py --config /opt/tobibox/config/tobibox.toml

Optional ``--serie <Ordner>`` (sonst die erste Serie mit ``serie.json``). Der Befehl muss aus ``~/Tobi_box/box`` laufen; das Skript nimmt den
Quellcode aus ``src/`` neben sich und nicht das installierte Paket (beide sind gleich, wenn der Stand eingespielt ist).

Was es tut: Es baut die rsync-Befehle mit ``Sync.befehl`` und führt sie mit ``Sync._rsync_lauf`` aus, also genau wie der Sync der Box (gleiche Optionen,
Zeitgrenzen, Passwortweg, ``nice``/``ionice``, Filterdatei wie die Ziel-Phase). Gemessen werden nur **vorhandene** Dateien, dreimal je Messung, immer in
einen frischen Ordner unter ``/tmp`` (am Ende gelöscht). Es schreibt nichts nach ``medien/`` oder ``var/`` und ändert nichts auf dem NAS.
Die Ausgabe nennt weder Passwörter noch Hostnamen, Adressen oder Teile der Konfiguration (Fehler nur als Grund-Stichwort).
"""

from __future__ import annotations

import argparse
import asyncio
import os
import shutil
import statistics
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Mapping, Sequence

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from tobibox import config as konfig_modul  # noqa: E402
from tobibox import events as ev  # noqa: E402
from tobibox.auswahl import maskiere, parse_list_only  # noqa: E402
from tobibox.sync import Sync, pruefe_rsync  # noqa: E402

MB = 1_000_000
MIB = 1024 * 1024
KLEIN_MAX = 100_000
MITTEL = (1_500_000, 3_000_000)  # „etwa 2 MB“
GROSS = (4_000_000, 7_000_000)  # „etwa 5 MB“
MITTEL_ZIEL = 2_000_000
GROSS_ZIEL = 5_000_000
WIEDERHOLUNGEN = 3
AUDIO = (".mp3", ".m4a", ".ogg", ".opus", ".flac", ".wav", ".aac")
ABFRAGE_S = 0.2


# --------------------------------------------------------------------------
# Dateiauswahl (rein, getestet)
# --------------------------------------------------------------------------


@dataclass
class Auswahl:
    serie: str
    klein: list[str] = field(default_factory=list)  # [0] ist ``serie.json`` der Serie, dann zwei weitere
    mittel: str | None = None
    gross: str | None = None

    @property
    def fehlt(self) -> list[str]:
        f = []
        if len(self.klein) < 3:
            f.append(f"kleine Dateien ({len(self.klein)} von 3)")
        if self.mittel is None:
            f.append("Datei von etwa 2 MB")
        if self.gross is None:
            f.append("Datei von etwa 5 MB")
        return f


def erste_serie(dateien: Mapping[str, int]) -> str | None:
    """Erste Serie (Ordner der ersten Ebene, alphabetisch) mit ``serie.json``."""
    for pfad in sorted(dateien):
        teile = pfad.split("/")
        if len(teile) == 2 and teile[1] == "serie.json":
            return teile[0]
    return None


def _naechste(kandidaten: Sequence[str], dateien: Mapping[str, int], ziel: int, serie: str) -> str | None:
    """Beste Datei: aus der Serie vor anderen, dann am nächsten am Zielwert, dann nach Name."""
    if not kandidaten:
        return None
    return min(kandidaten, key=lambda p: (not p.startswith(serie + "/"), abs(dateien[p] - ziel), p))


def waehle_dateien(dateien: Mapping[str, int], serie: str, bisher: Auswahl | None = None) -> Auswahl:
    """Wählt Dateien aus einer ``--list-only``-Liste (relative Pfade, Bytes). Was ``bisher`` schon hat, bleibt.

    ``serie.json`` der Serie zuerst, dann zwei weitere kleine (< 100 KB, nicht leer; erst aus der Serie, dann aus anderen), eine Datei von 1,5 bis 3 MB
    und eine von 4 bis 7 MB (Audio; erst aus der Serie)."""
    a = bisher or Auswahl(serie)
    belegt = set(a.klein) | {p for p in (a.mittel, a.gross) if p}
    eigen = f"{serie}/serie.json"
    if not a.klein and eigen in dateien and 0 < dateien[eigen] < KLEIN_MAX:
        a.klein.append(eigen)
        belegt.add(eigen)
    while len(a.klein) < 3:
        k = [p for p, b in dateien.items() if 0 < b < KLEIN_MAX and p not in belegt]
        # lieber serie.json anderer Serien und Dateien der eigenen Serie als beliebige Reste
        wahl = min(k, key=lambda p: (not p.startswith(serie + "/"), not p.endswith("/serie.json"), p), default=None)
        if wahl is None:
            break
        a.klein.append(wahl)
        belegt.add(wahl)
    if a.mittel is None:
        k = [p for p, b in dateien.items() if MITTEL[0] <= b <= MITTEL[1] and p.lower().endswith(AUDIO) and p not in belegt]
        a.mittel = _naechste(k, dateien, MITTEL_ZIEL, serie)
        belegt.add(a.mittel) if a.mittel else None
    if a.gross is None:
        k = [p for p, b in dateien.items() if GROSS[0] <= b <= GROSS[1] and p.lower().endswith(AUDIO) and p not in belegt]
        a.gross = _naechste(k, dateien, GROSS_ZIEL, serie)
    return a


# --------------------------------------------------------------------------
# Messen
# --------------------------------------------------------------------------


class MessFehler(Exception):
    """Ein rsync-Aufruf schlug fehl; ``grund`` ist ein Stichwort (nie Hostname oder Adresse)."""


def filter_zeilen(dateien: Sequence[str]) -> list[str]:
    """Filterzeilen für genau diese Dateien (Ordner davor, wie in der Ziel-Phase)."""
    zeilen: list[str] = []
    gesehen: set[str] = set()
    for rel in dateien:
        teile = rel.split("/")
        for i in range(1, len(teile)):
            ordner = "/".join(teile[:i])
            if ordner not in gesehen:
                gesehen.add(ordner)
                zeilen.append(f"+ /{maskiere(ordner, ende=False)}/")
        zeilen.append(f"+ /{maskiere(rel)}")
    return zeilen


def stat(werte: Sequence[float]) -> str:
    if not werte:
        return "-"
    return f"Mittel {statistics.fmean(werte):.2f} s, Spanne {min(werte):.2f} bis {max(werte):.2f} s"


class Messer:
    def __init__(self, sync: Sync, wurzel: Path) -> None:
        self.sync = sync
        self.wurzel = wurzel

    def leeren(self) -> None:
        for p in (self.sync.medien, self.sync.partial_dir, self.sync.temp_dir):
            shutil.rmtree(p, ignore_errors=True)
            p.mkdir(parents=True, exist_ok=True)

    async def _lauf(self, cmd: list[str], lies: bool = False) -> tuple[float, list[str]]:
        t0 = time.monotonic()
        code, aus, fehl = await self.sync._rsync_lauf(cmd, lies=lies)
        dauer = time.monotonic() - t0
        if code != 0:
            raise MessFehler(f"{self.sync._grund_aus_code(code, fehl)} (rsync-Code {code})")
        return dauer, aus

    async def liste(self, serie: str | None) -> tuple[float, dict[str, int]]:
        """``--list-only -r`` wie die Box: über eine Serie (Filter wie Z0) oder die ganze Quelle (Schritt 1 des Spiegelns)."""
        if serie is None:
            cmd = self.sync.befehl(["--list-only", "-r", "-8"])
        else:
            po = maskiere(serie, ende=False)
            await self.sync._schreibe_ziel_filter([f"+ /{po}/", f"+ /{po}/***"])
            cmd = self.sync.befehl(["--list-only", "-r", "-8"], filter_datei=self.sync._ziel_filter_pfad)
        dauer, aus = await self._lauf(cmd, lies=True)
        return dauer, dict(parse_list_only(aus).dateien)

    async def hole(self, dateien: Sequence[str], zeiten: dict[str, float] | None = None) -> float:
        """Ein rsync-Aufruf für genau diese Dateien (Optionen wie ``_ziel_schritt``). ``zeiten``: wann jede Datei lokal da war (ab Start)."""
        await self.sync._schreibe_ziel_filter(filter_zeilen(dateien))
        cmd = self.sync.befehl(
            ["-i", f"--partial-dir={self.sync.partial_dir}", f"--temp-dir={self.sync.temp_dir}"],
            filter_datei=self.sync._ziel_filter_pfad,
        )
        t0 = time.monotonic()

        async def beobachte() -> None:
            offen = set(dateien)
            while offen:
                await asyncio.sleep(ABFRAGE_S)
                for rel in sorted(offen):
                    if os.path.isfile(self.sync.medien / rel):
                        if zeiten is not None:
                            zeiten[rel] = time.monotonic() - t0
                        offen.discard(rel)

        task = asyncio.get_running_loop().create_task(beobachte())
        try:
            dauer, _ = await self._lauf(cmd)
        finally:
            task.cancel()
            await asyncio.wait({task})
        if zeiten is not None:  # Rest, der erst nach dem Ende der letzten Abfrage da war
            for rel in dateien:
                if rel not in zeiten and os.path.isfile(self.sync.medien / rel):
                    zeiten[rel] = dauer
        return dauer


def kurz(rel: str) -> str:
    return rel if len(rel) <= 60 else "..." + rel[-57:]


async def messung(args: argparse.Namespace, wurzel: Path) -> int:
    k = konfig_modul.lade(args.config)
    if k.sync is None:
        print("In der Konfiguration gibt es keinen Abschnitt [sync].")
        return 2
    rsync = k.sync.rsync or "rsync"
    pruefe_rsync(rsync)

    async def nichts(_e: ev.Ereignis) -> None:
        return None

    medien = wurzel / "medien"
    medien.mkdir()
    sync = Sync(k.sync, medien, ausgabe=nichts, rsync=rsync, zustand=wurzel / "var", partial_dir=wurzel / ".rsync-partial")
    m = Messer(sync, wurzel)
    m.leeren()

    # --- a) Liste über eine Serie
    serie = args.serie.strip("/") if args.serie else None
    voll: dict[str, int] | None = None
    if serie is None:
        print("Suche eine Serie mit serie.json (ganze Liste, Zeit zählt nicht) ...")
        _, voll = await m.liste(None)
        serie = erste_serie(voll)
        if serie is None:
            print("Keine Serie mit serie.json gefunden.")
            return 2
    print(f"Serie: {serie}")
    listen: list[float] = []
    dateien: dict[str, int] = {}
    for i in range(WIEDERHOLUNGEN):
        dauer, dateien = await m.liste(serie)
        listen.append(dauer)
        print(f"  --list-only {i + 1}: {dauer:.2f} s ({len(dateien)} Dateien)")
    print(f"--list-only über die Serie: {stat(listen)}")

    # --- b) Dateien wählen
    a = waehle_dateien(dateien, serie)
    if a.fehlt:
        print("In der Serie fehlt noch etwas, suche in weiteren Serien (Zeit zählt nicht) ...")
        if voll is None:
            _, voll = await m.liste(None)
        a = waehle_dateien(voll, serie, a)
    if a.fehlt:
        print("Nicht genug passende Dateien gefunden: fehlt " + ", ".join(a.fehlt))
        return 2
    pool = {**dateien, **(voll or {})}
    assert a.mittel and a.gross
    print("Gewählte Dateien:")
    for p in a.klein:
        print(f"  klein  {pool[p]:>9,d} B  {kurz(p)}")
    print(f"  2 MB   {pool[a.mittel]:>9,d} B  {kurz(a.mittel)}")
    print(f"  5 MB   {pool[a.gross]:>9,d} B  {kurz(a.gross)}")

    fall_a = [*a.klein, a.mittel]
    b1 = a.klein[:2]
    b2 = [a.gross]

    # --- c) Fall A
    zeiten_a: list[float] = []
    ankunft: list[dict[str, float]] = []
    print("\nFall A: ein Aufruf (3 kleine + 2 MB)")
    for i in range(WIEDERHOLUNGEN):
        m.leeren()
        z: dict[str, float] = {}
        d = await m.hole(fall_a, z)
        zeiten_a.append(d)
        ankunft.append(z)
        reihe = ", ".join(f"{kurz(r)} {t:.1f} s" for r, t in sorted(z.items(), key=lambda x: x[1]))
        print(f"  Lauf {i + 1}: {d:.2f} s; lokal fertig: {reihe}")
    print(f"Fall A: {stat(zeiten_a)}")

    # --- d) Fall B
    zeiten_b1: list[float] = []
    zeiten_b2: list[float] = []
    zeiten_bs: list[float] = []
    print("\nFall B: zwei Aufrufe (2 kleine, dann 5 MB)")
    for i in range(WIEDERHOLUNGEN):
        m.leeren()
        d1 = await m.hole(b1)
        d2 = await m.hole(b2)
        zeiten_b1.append(d1)
        zeiten_b2.append(d2)
        zeiten_bs.append(d1 + d2)
        print(f"  Lauf {i + 1}: Aufruf 1 {d1:.2f} s, Aufruf 2 {d2:.2f} s, Summe {d1 + d2:.2f} s")
    print(f"Aufruf 1: {stat(zeiten_b1)}\nAufruf 2: {stat(zeiten_b2)}\nSumme B:  {stat(zeiten_bs)}")

    # --- g) Zusammenfassung
    verbindung = statistics.fmean(zeiten_b1)
    mittel_b = pool[a.mittel]
    gross_b = pool[a.gross]
    durchsatz = []
    if statistics.fmean(zeiten_b2) - verbindung > 0.05:
        durchsatz.append(gross_b / MIB / (statistics.fmean(zeiten_b2) - verbindung))
    if statistics.fmean(zeiten_a) - verbindung > 0.05:
        durchsatz.append(mittel_b / MIB / (statistics.fmean(zeiten_a) - verbindung))
    print("\n=== Zusammenfassung ===")
    print(f"Verbindung und Anmeldung je Aufruf: etwa {verbindung:.2f} s (kleiner Aufruf mit zwei Dateien); --list-only: {statistics.fmean(listen):.2f} s.")
    if durchsatz:
        print(f"Durchsatz: etwa {statistics.fmean(durchsatz):.2f} MiB/s ({' und '.join(f'{x:.2f}' for x in durchsatz)}; Planwert über das Relais 0,75).")
    else:
        print("Durchsatz: nicht bestimmbar (die großen Aufrufe waren nicht länger als die kleinen).")
    print(f"Fall A (ein Aufruf): {statistics.fmean(zeiten_a):.2f} s (Spanne {min(zeiten_a):.2f} bis {max(zeiten_a):.2f}).")
    print(f"Fall B (zwei Aufrufe): {statistics.fmean(zeiten_bs):.2f} s (Spanne {min(zeiten_bs):.2f} bis {max(zeiten_bs):.2f}); Ziel unter 30 s.")
    ordnung = []
    for z in ankunft:
        ordnung.append(" < ".join(kurz(r) for r, _ in sorted(z.items(), key=lambda x: (x[1], x[0]))))
    print("Reihenfolge der Ankunft in Fall A (Läufe 1 bis 3; gleiche Zeit = gleiche Abfrage, dann nach Name):")
    for i, o in enumerate(ordnung, 1):
        print(f"  {i}: {o}")
    sj = a.klein[0].rsplit("/", 1)[-1]
    nach = [z[a.mittel] - z[a.klein[0]] for z in ankunft if a.mittel in z and a.klein[0] in z]
    if nach:
        ab = statistics.fmean(nach)
        wann = "etwa gleichzeitig mit" if abs(ab) < 1.5 * ABFRAGE_S else ("nach" if ab < 0 else "vor")
        print(f"{sj} der Serie kam {wann} der 2-MB-Datei an (Abstand im Mittel {abs(ab):.2f} s, Abfrage alle {ABFRAGE_S} s).")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Messung F4: Dauer von rsync-Aufrufen zum NAS (nur Lesen, vorhandene Dateien).")
    p.add_argument("--config", default=os.environ.get("TOBIBOX_CONFIG", "/opt/tobibox/config/tobibox.toml"), help="tobibox.toml (sonst $TOBIBOX_CONFIG)")
    p.add_argument("--serie", help="Ordner der Serie auf dem NAS (sonst die erste mit serie.json)")
    args = p.parse_args(argv)
    wurzel = Path(tempfile.mkdtemp(prefix="f4-"))
    try:
        return asyncio.run(messung(args, wurzel))
    except MessFehler as e:
        print(f"rsync fehlgeschlagen: {e}")
        return 1
    except Exception as e:  # noqa: BLE001 - die Meldung kann Pfade der Konfiguration enthalten, aber nie Passwörter; Hostnamen stehen nicht darin
        grund = getattr(e, "grund", None)
        print(f"Abbruch: {type(e).__name__}" + (f" ({grund})" if grund else ""))
        return 1
    finally:
        shutil.rmtree(wurzel, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
