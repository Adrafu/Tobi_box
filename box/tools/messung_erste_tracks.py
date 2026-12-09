#!/usr/bin/env python3
"""Messung: Wie groß ist der erste Track jeder Ordner-Folge auf dem NAS? (Frage für das Design Schneller Start / Lautheit.)

Start am Pi (Dienstbenutzer ``tobibox``, damit die Passwortdatei lesbar ist; der laufende Dienst darf weiterlaufen):

    cd ~/Tobi_box/box && sudo -u tobibox /opt/tobibox/venv/bin/python tools/messung_erste_tracks.py --config /opt/tobibox/config/tobibox.toml

Die installierte Kopie liegt unter ``/opt/tobibox/app/box/tools/``; sie gibt es erst, wenn der Stand per ``install.sh`` eingespielt ist.

Was es tut: Es listet die Medienquelle des NAS einmal mit ``rsync --list-only -r`` (über ``Sync.befehl``, also mit denselben Optionen, Ausschlüssen,
Passwortweg und Zeitgrenzen wie die Box). Es schreibt nichts, löscht nichts und lädt keine Datei. Für jede Ordner-Folge
(``<serie>/<folge>/<track>.mp3``) wird die Größe des ersten Tracks in natürlicher Sortierung gemeldet (dieselbe Reihenfolge wie die Bibliothek),
dazu Anzahl der Tracks und Gesamtgröße der Folge. Einzeldatei-Folgen (``<serie>/<datei>.mp3``) werden für den Vergleich gezählt.

Optional ``--f3a``: Messung F3a für das Design Start mit Polster (``docs/designs/start-polster.md``, Abschnitt 7). Nur Lesen, dieselbe Liste,
es wird nichts geschrieben. Gibt nur Zahlen aus (MB = 1.000.000 Bytes, GB = 1.000.000.000 Bytes): Wie viele Folgen wären Box-Kopien
(alle Tracks ``.mp3`` und mindestens ein Track ab 10 MB; eine Einzeldatei ab 10 MB zählt als Folge mit einem Track), wie groß
die ganzen Folgen sind und wie groß nur die Tracks ab 10 MB sind, dazu die Summe aller Audio-Dateien und die schon
vorhandenen ``.box/``-Kopien. Mit ``--f3a`` entfallen Tabelle, Zusammenfassung und ``--csv``.

Die Ausgabe nennt nur Serien- und Folgennamen und Zahlen. Passwörter, Hostnamen, Modulnamen, Adressen und rsync-Fehlertexte werden nie ausgegeben.
MB heißt hier 1.000.000 Bytes (wie in ``messung_f4.py``).

Optional ``--csv PFAD``: schreibt die Tabelle der Ordner-Folgen zusätzlich als CSV (UTF-8, Trennzeichen Komma).
Die Tabelle zeigt auch den größten Track je Folge. Die Zusammenfassung zählt, wie viele Folgen einen Track über 5/10/15/25 MB haben
und wie viele Tracks insgesamt über 15 MB sind. Optional ``--nur-zusammenfassung``: nur die Zusammenfassung, ohne Tabelle.
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import os
import shutil
import statistics
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Sequence

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from tobibox import config as konfig_modul  # noqa: E402
from tobibox import events as ev  # noqa: E402
from tobibox.auswahl import parse_list_only  # noqa: E402
from tobibox.library import folgen_ordner_name_gueltig, ist_audio, natuerlicher_schluessel, sortiere_natuerlich  # noqa: E402
from tobibox.sync import AUSSCHLUESSE, NIE_AUF_DIE_BOX, Sync, pruefe_rsync  # noqa: E402

MB = 1_000_000
SCHWELLEN_MB = (5, 10, 15, 25)
EINZEL_SCHWELLE_MB = 15
TRACK_SCHWELLE_MB = 15  # Zählung „Tracks über 15 MB“ in den Ordner-Folgen
F3A_AB_BYTES = 10 * MB  # Box-Kopie ab 10 MB (E1 in start-polster.md)
GB = 1_000_000_000


@dataclass(frozen=True)
class Folge:
    serie: str
    folge: str
    tracks: int
    erster_track: str  # nur intern (Sortierung); wird nicht ausgegeben
    erste_bytes: int
    groesste_bytes: int
    gesamt_bytes: int
    tracks_ueber_schwelle: int  # Anzahl der Tracks dieser Folge über TRACK_SCHWELLE_MB
    alle_mp3: bool = False  # nur für --f3a: alle Tracks haben die Endung .mp3
    track_bytes: tuple[int, ...] = ()  # nur für --f3a: Größe jedes Tracks in natürlicher Sortierung


@dataclass(frozen=True)
class Einzel:
    serie: str
    datei: str
    bytes: int


@dataclass(frozen=True)
class Ergebnis:
    folgen: list[Folge]
    einzel: list[Einzel]


def auswerten(dateien: Mapping[str, int]) -> Ergebnis:
    """Reine Auswertung einer Dateiliste (relativer Pfad -> Bytes), wie sie ``parse_list_only`` liefert.

    Zählt nur, was die Bibliothek auch als Folge oder Track zählen würde: versteckte Ordner wie ``.box`` und Systemordner fallen weg,
    Nicht-Audio (``serie.json``, Cover, Textdateien) auch. Tiefer verschachtelte Pfade werden ignoriert."""
    tracks_je_folge: dict[tuple[str, str], dict[str, int]] = {}
    einzel: list[Einzel] = []
    for pfad, groesse in dateien.items():
        teile = pfad.split("/")
        if len(teile) == 2:
            serie, datei = teile
            if not folgen_ordner_name_gueltig(serie) or not ist_audio(datei):
                continue
            einzel.append(Einzel(serie, datei, groesse))
        elif len(teile) == 3:
            serie, folge, datei = teile
            if not (folgen_ordner_name_gueltig(serie) and folgen_ordner_name_gueltig(folge)) or not ist_audio(datei):
                continue
            tracks_je_folge.setdefault((serie, folge), {})[datei] = groesse
    folgen: list[Folge] = []
    for (serie, folge), tracks in tracks_je_folge.items():
        if not tracks:
            continue
        namen = sortiere_natuerlich(list(tracks))
        groessen = list(tracks.values())
        folgen.append(
            Folge(
                serie=serie,
                folge=folge,
                tracks=len(namen),
                erster_track=namen[0],
                erste_bytes=tracks[namen[0]],
                groesste_bytes=max(groessen),
                gesamt_bytes=sum(groessen),
                tracks_ueber_schwelle=sum(1 for g in groessen if g > TRACK_SCHWELLE_MB * MB),
                alle_mp3=all(_ist_mp3(n) for n in namen),
                track_bytes=tuple(tracks[n] for n in namen),
            )
        )
    folgen.sort(key=lambda f: (-f.erste_bytes, natuerlicher_schluessel(f.serie), natuerlicher_schluessel(f.folge)))
    einzel.sort(key=lambda e: (natuerlicher_schluessel(e.serie), natuerlicher_schluessel(e.datei)))
    return Ergebnis(folgen, einzel)


def zusammenfassung(erg: Ergebnis) -> list[str]:
    """Die Zeilen der Zusammenfassung (ohne Tabelle)."""
    zeilen = [f"Ordner-Folgen: {len(erg.folgen)}"]
    for schwelle in SCHWELLEN_MB:
        anzahl = sum(1 for f in erg.folgen if f.erste_bytes > schwelle * MB)
        zeilen.append(f"  erster Track > {schwelle} MB: {anzahl}")
    if erg.folgen:
        median = statistics.median(f.erste_bytes / MB for f in erg.folgen)
        zeilen.append(f"Median erster Track: {median:.2f} MB")
    else:
        zeilen.append("Median erster Track: -")
    for schwelle in SCHWELLEN_MB:
        anzahl = sum(1 for f in erg.folgen if f.groesste_bytes > schwelle * MB)
        zeilen.append(f"  mit mindestens einem Track > {schwelle} MB: {anzahl}")
    gross_tracks = sum(f.tracks_ueber_schwelle for f in erg.folgen)
    zeilen.append(f"Tracks über {TRACK_SCHWELLE_MB} MB (alle Ordner-Folgen zusammen): {gross_tracks}")
    zeilen.append("")
    zeilen.append(f"Einzeldatei-Folgen (<serie>/<datei>.mp3): {len(erg.einzel)}")
    gross = sum(1 for e in erg.einzel if e.bytes > EINZEL_SCHWELLE_MB * MB)
    zeilen.append(f"  davon > {EINZEL_SCHWELLE_MB} MB: {gross}")
    return zeilen


def _ist_mp3(name: str) -> bool:
    return Path(name).suffix.lower() == ".mp3"


def _gb_mb(b: int) -> str:
    return f"{b / MB:.1f} MB ({b / GB:.2f} GB)"


def f3a_zeilen(erg: Ergebnis, dateien: Mapping[str, int]) -> list[str]:
    """Die Zahlen der Messung F3a (start-polster.md, Abschnitt 7). Reine Auswertung, wie ``auswerten``.

    Kandidat: Ordner-Folge mit nur mp3-Tracks und mindestens einem Track ab 10 MB; Einzeldatei (mp3) ab 10 MB.
    ``.box/``-Kopien stehen nicht in ``erg``; sie werden aus der Liste gezählt (Pfad ``<serie>/.box/<folge>/<datei>``)."""
    kandidaten_folgen = [f for f in erg.folgen if f.alle_mp3 and max(f.track_bytes) >= F3A_AB_BYTES]
    kandidaten_einzel = [e for e in erg.einzel if _ist_mp3(e.datei) and e.bytes >= F3A_AB_BYTES]
    ganze = sum(f.gesamt_bytes for f in kandidaten_folgen) + sum(e.bytes for e in kandidaten_einzel)
    nur_gross = sum(b for f in kandidaten_folgen for b in f.track_bytes if b >= F3A_AB_BYTES) + sum(e.bytes for e in kandidaten_einzel)
    alle_audio = sum(f.gesamt_bytes for f in erg.folgen) + sum(e.bytes for e in erg.einzel)

    box_folgen: set[tuple[str, str]] = set()
    box_dateien = 0
    box_bytes = 0
    for pfad, groesse in dateien.items():
        teile = pfad.split("/")
        if len(teile) == 4 and teile[1] == ".box" and folgen_ordner_name_gueltig(teile[0]) and folgen_ordner_name_gueltig(teile[2]) and ist_audio(teile[3]):
            box_folgen.add((teile[0], teile[2]))
            box_dateien += 1
            box_bytes += groesse

    zeilen = [
        "F3a Messung (nur Lesen, nichts geschrieben)",
        "",
        "1. Kandidaten (alle Tracks mp3, ein Track ab 10 MB):",
        f"   Ordner-Folgen: {len(kandidaten_folgen)}",
        f"   Einzeldateien: {len(kandidaten_einzel)}",
        "2. Originalgröße der Kandidaten, ganze Folge (obere Grenze für den Platz):",
        f"   {_gb_mb(ganze)}",
        "3. Nur die Tracks ab 10 MB:",
        f"   {_gb_mb(nur_gross)}",
        "4. Alle Audio-Dateien auf dem NAS (Originale, ohne .box):",
        f"   {_gb_mb(alle_audio)}",
        "5. Vorhandene Box-Kopien (.box):",
        f"   Folgen: {len(box_folgen)}, Dateien: {box_dateien}, {_gb_mb(box_bytes)}",
    ]
    box_ausgeschlossen = any(".box" in a for a in (*AUSSCHLUESSE, *NIE_AUF_DIE_BOX))
    if not box_ausgeschlossen:
        zeilen.append("   Hinweis: Die Ausschlüsse der Messung enthalten .box nicht; die Liste zeigt .box deshalb.")
    return zeilen


def tabelle(erg: Ergebnis) -> list[str]:
    """Die Tabelle: erster Track MB | größter Track MB | Tracks | Folge gesamt MB | Serie / Folge (absteigend nach erstem Track)."""
    zeilen = ["erster Track MB | groesster Track MB | Tracks | Folge gesamt MB | Serie / Folge"]
    for f in erg.folgen:
        zeilen.append(
            f"{f.erste_bytes / MB:>13.2f} | {f.groesste_bytes / MB:>18.2f} | {f.tracks:>6} | {f.gesamt_bytes / MB:>16.2f} | {f.serie} / {f.folge}"
        )
    return zeilen


def csv_schreiben(pfad: Path, erg: Ergebnis) -> None:
    with open(pfad, "w", encoding="utf-8", newline="") as fh:
        schreiber = csv.writer(fh)
        schreiber.writerow(["erster_track_mb", "groesster_track_mb", "tracks", "folge_gesamt_mb", "serie", "folge"])
        for f in erg.folgen:
            schreiber.writerow(
                [f"{f.erste_bytes / MB:.2f}", f"{f.groesste_bytes / MB:.2f}", f.tracks, f"{f.gesamt_bytes / MB:.2f}", f.serie, f.folge]
            )


async def liste_quelle(k_sync, wurzel: Path) -> dict[str, int]:
    """Eine ``--list-only -r``-Liste der Quelle, genau wie die Box sie holt (``Sync.befehl`` und ``_rsync_lauf``)."""

    async def nichts(_e: ev.Ereignis) -> None:
        return None

    medien = wurzel / "medien"
    medien.mkdir()
    rsync = k_sync.rsync or "rsync"
    pruefe_rsync(rsync)
    sync = Sync(k_sync, medien, ausgabe=nichts, rsync=rsync, zustand=wurzel / "var", partial_dir=wurzel / ".rsync-partial")
    cmd = sync.befehl(["--list-only", "-r", "-8"])
    code, aus, fehl = await sync._rsync_lauf(cmd, lies=True)
    if code != 0:
        raise RuntimeError(f"rsync fehlgeschlagen ({sync._grund_aus_code(code, fehl)}, Code {code})")
    return dict(parse_list_only(aus).dateien)


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Messung: Größe des ersten Tracks je Ordner-Folge auf dem NAS (nur Lesen, eine Liste).")
    p.add_argument(
        "--config",
        default=os.environ.get("TOBIBOX_CONFIG", "/opt/tobibox/config/tobibox.toml"),
        help="tobibox.toml (sonst $TOBIBOX_CONFIG)",
    )
    p.add_argument("--csv", metavar="PFAD", help="zusätzlich die Tabelle der Ordner-Folgen als CSV in diese Datei schreiben")
    p.add_argument("--nur-zusammenfassung", action="store_true", help="nur die Zusammenfassung ausgeben, ohne die (lange) Tabelle")
    p.add_argument("--f3a", action="store_true", help="Messung F3a: nur die Zahlen für Box-Kopien (Platz), nur Lesen")
    args = p.parse_args(argv)
    if args.f3a and (args.csv or args.nur_zusammenfassung):
        p.error("--f3a ist nicht zusammen mit --csv oder --nur-zusammenfassung erlaubt")
    wurzel = Path(tempfile.mkdtemp(prefix="messung-erste-tracks-"))
    try:
        k = konfig_modul.lade(args.config)
        if k.sync is None:
            print("In der Konfiguration gibt es keinen Abschnitt [sync].")
            return 2
        dateien = asyncio.run(liste_quelle(k.sync, wurzel))
        erg = auswerten(dateien)
        if args.f3a:
            print("\n".join(f3a_zeilen(erg, dateien)))
            return 0
        if not args.nur_zusammenfassung:
            print("\n".join(tabelle(erg)))
            print()
        print("\n".join(zusammenfassung(erg)))
        if args.csv:
            csv_schreiben(Path(args.csv), erg)
            print(f"\nCSV geschrieben: {args.csv}")
        return 0
    except Exception as e:  # noqa: BLE001 - Meldungen können Pfade oder Werte der Konfiguration enthalten: nur die Art ausgeben
        grund = getattr(e, "grund", None)
        print(f"Abbruch: {type(e).__name__}" + (f" ({grund})" if grund else ""))
        return 1
    finally:
        shutil.rmtree(wurzel, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
