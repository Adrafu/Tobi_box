"""Update-Prüfung nach dem Umlegen (``docs/designs/box-update.md`` 5.6; ``core-interface.md`` Punkt 17). Eigener Name: **nicht** ``selftest.py``
(Status-Karte mit Tönen, 12.3). Die Prüfung ist still.

Sie läuft nur im Zustand ``testing``, **nach** ``READY``, höchstens ``FRIST_S`` (5 min). Ergebnis: ``pruefung.json`` mit der ``pruef_id`` aus ``update.json`` und
das Ereignis ``SelbsttestErgebnis``. Über ``ok`` oder ``zurueck`` entscheidet allein der Wächter.

**Hart** (entscheidet über ``bestanden``): ``stand`` (der laufende Stand ist das Ziel aus ``update.json``), ``mpd`` (MPD antwortet und eine Ausgabe ist eingeschaltet), ``leser`` (``HELLO`` mit passendem Protokoll; ``None``, wenn
kein Leser angesteckt ist), ``zustandsdateien`` (lesbar), ``toene`` (lesbar). **Weich** (nur Meldung): ``mqtt``, ``netz``, ``werkzeuge``.

Kurz nach ``READY`` ist ``HELLO`` noch nicht da und MPD vielleicht noch nicht verbunden: Die harten Punkte werden **wiederholt** (alle ``TAKT_S``), bis alle
bestehen oder die Frist um ist. Eine einzelne frühe Messung ließe einen guten Stand durchfallen und löste den Rückfall aus.
"""

from __future__ import annotations

import asyncio
import json
import os
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from pathlib import Path

from .stand import lese_bytes

FRIST_S = 240.0  # höchstens 4 min (Design 5.6: höchstens 5 min; der Wächter wartet 6 min ab READY, CU1-5)
TAKT_S = 2.0
HART = ("stand", "mpd", "leser", "zustandsdateien", "toene")  # Reihenfolge: der erste durchgefallene Punkt ist der ``grund``
#: CU1-5: Punkte, die nicht von selbst heilen (Dateisystem, Stand), werden nur so oft gemessen; ``stand`` ist reine Auskunft des laufenden Prozesses (einmal)
MAX_VERSUCHE_FEST = 3
MAX_VERSUCHE = {"stand": 1, "zustandsdateien": MAX_VERSUCHE_FEST, "toene": MAX_VERSUCHE_FEST}
#: CU1-3: ``None`` („kein Leser angesteckt“) gilt erst, wenn der Punkt so lange ohne Unterbrechung ``None`` war; die USB-Schnittstelle kann nach ``READY`` auftauchen
NONE_SCHONFRIST_S = 20.0
WEICH = ("mqtt", "netz", "werkzeuge")
JSON_MAX_BYTES = 20 * 1024 * 1024  # größere Zustandsdateien werden nicht eingelesen (``gehoert.json`` bleibt weit darunter)
TON_PFLICHT = ("hinweis.wav", "start.wav")
WERKZEUG_FRIST_S = 5.0

Punkt = Callable[[], "bool | None | Awaitable[bool | None]"]


@dataclass(frozen=True, slots=True)
class Ergebnis:
    bestanden: bool
    grund: str | None
    hart: dict[str, bool | None]
    weich: dict[str, bool]


def pruefe_stand(version: str, commit: str | None, ziel: str | None, ziel_commit: str | None) -> bool | None:
    """Hart (CU1-2): Der **laufende** Stand ist das Ziel aus ``update.json`` (Version, und Commit, wenn er bekannt ist). Sonst läuft der alte Stand weiter oder die
    ``VERSION`` des neuen ist kaputt (``0.0.0``). ``None``: ohne Ziel nicht geprüft."""
    if ziel is None:
        return None
    return version == ziel and (ziel_commit is None or commit == ziel_commit)


def pruefe_zustandsdateien(ordner: Path | str) -> bool:
    """Jede ``*.json`` im Zustandsordner (nicht rekursiv) ist lesbar und gültiges JSON, oder ihre Sicherung ``*.json.bak`` ist es (so liest ``store`` sie auch,
    ``data-model.md`` 1.3). Ein fehlender Ordner ist ein Fehler, ein leerer nicht (eine neue Box hat noch keine Dateien)."""
    ordner = Path(ordner)
    if not ordner.is_dir():
        return False

    def gueltig(p: Path) -> bool:
        roh = lese_bytes(p, JSON_MAX_BYTES)
        if roh is None:
            return False
        try:
            json.loads(roh.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return False
        return True

    try:
        namen = sorted(n for n in os.listdir(ordner) if n.endswith(".json") and not n.startswith("."))
    except OSError:
        return False
    for n in namen:
        p = ordner / n
        if p.is_symlink() or not p.is_file():
            continue
        if p.stat().st_size > JSON_MAX_BYTES:
            continue
        if not gueltig(p) and not gueltig(ordner / (n + ".bak")):
            return False
    return True


def pruefe_toene(ordner: Path | str | None) -> bool:
    """Der Tonordner des Standes (``[toene] ordner``, ``current/sounds/sprache``) ist da, ``hinweis`` und ``start`` sind lesbare WAV-Dateien, und jede weitere
    ``*.wav`` beginnt mit ``RIFF`` (kein halber Stand)."""
    if ordner is None:
        return False
    ordner = Path(ordner)
    if not ordner.is_dir():
        return False
    for n in TON_PFLICHT:
        if not (ordner / n).is_file():
            return False
    try:
        for p in sorted(ordner.glob("*.wav")):
            with open(p, "rb") as f:
                if f.read(4) != b"RIFF":
                    return False
    except OSError:
        return False
    return True


async def pruefe_werkzeuge(bin_ordner: Path | str, *, frist_s: float = WERKZEUG_FRIST_S) -> bool:
    """Weicher Punkt (V-19): ``bash -n bin/update.sh`` und ``bin/update-waechter --trocken`` (Rückgabecode 0). Fehlen sie, ist es ``False``."""
    bin_ordner = Path(bin_ordner)
    aufrufe = (
        (bin_ordner / "update.sh", ("bash", "-n", str(bin_ordner / "update.sh"))),
        (bin_ordner / "update-waechter", (str(bin_ordner / "update-waechter"), "--trocken")),
    )
    for datei, argv in aufrufe:
        if not datei.is_file():
            return False
        try:
            proc = await asyncio.create_subprocess_exec(*argv, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
        except OSError:
            return False
        try:
            code = await asyncio.wait_for(proc.wait(), frist_s)
        except asyncio.TimeoutError:
            proc.kill()
            await proc.wait()
            return False
        if code != 0:
            return False
    return True


async def _wert(punkt: Punkt) -> bool | None:
    try:
        r = punkt()
        if asyncio.iscoroutine(r) or isinstance(r, asyncio.Future):
            r = await r
    except asyncio.CancelledError:
        raise
    except Exception:  # noqa: BLE001 - ein Messfehler heißt „nicht bestanden“, nie ein Absturz der Prüfung
        return False
    return None if r is None else bool(r)


async def pruefe(
    hart: dict[str, Punkt],
    weich: dict[str, Punkt],
    *,
    frist_s: float = FRIST_S,
    takt_s: float = TAKT_S,
    mono: Callable[[], float] = time.monotonic,
    schlafe: Callable[[float], Awaitable[None]] = asyncio.sleep,
) -> Ergebnis:
    """Die harten Punkte wiederholen, bis alle bestehen (``None`` zählt erst nach ``NONE_SCHONFRIST_S`` als bestanden und „nicht geprüft“; Punkte mit
    ``MAX_VERSUCHE`` nur so oft) oder ``frist_s`` um ist; dann die weichen einmal messen."""
    ende = mono() + frist_s
    stand: dict[str, bool | None] = {k: False for k in HART}
    versuche = {k: 0 for k in HART}
    none_seit: dict[str, float] = {}

    def fertig(name: str) -> bool:
        wert = stand[name]
        if wert is True:
            return True
        if wert is None:  # ``None`` zählt erst nach der Schonfrist
            return mono() - none_seit[name] >= NONE_SCHONFRIST_S
        return versuche[name] >= MAX_VERSUCHE.get(name, 1 << 30)

    while True:
        for name in HART:
            if stand[name] is True or (stand[name] is False and versuche[name] and fertig(name)):
                continue
            versuche[name] += 1
            stand[name] = await _wert(hart[name])
            if stand[name] is None:
                none_seit.setdefault(name, mono())
            else:
                none_seit.pop(name, None)
        if all(fertig(k) for k in HART) or mono() >= ende:
            break
        await schlafe(min(takt_s, max(0.0, ende - mono())))
    w = {k: bool(await _wert(weich[k])) for k in WEICH}
    erster = next((k for k in HART if stand[k] is False), None)
    return Ergebnis(erster is None, erster, dict(stand), w)
