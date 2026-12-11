"""Stand der Box: die Datei ``VERSION`` des laufenden Standes (``data-model.md``, Abschnitt 6; ``docs/designs/box-update.md``, 2).

Nur Standardbibliothek und **nie eine Ausnahme beim Import**: ``tobibox/__init__.py`` liest die Datei beim Import, und der Import läuft auch im Bau des
Standes (``python -I -c "import tobibox"``, ``update.sh``). Eine fehlende oder kaputte Datei heißt ``0.0.0`` ohne Commit (Mac, Tests, alte Box vor dem Umstieg).
"""

from __future__ import annotations

import json
import os
import re
import stat
import sys
from dataclasses import dataclass
from pathlib import Path

#: Der Verweis ``current`` zeigt auf den laufenden Stand; die Datei liegt im Ordner des Standes (``data-model.md``, 6).
STAND_DATEI = Path("/opt/tobibox/current/VERSION")
VERSION_MAX_BYTES = 1024

#: Nur ASCII-Ziffern und ``fullmatch``: ``\d`` und ``$`` ließen Unicode-Ziffern und einen Zeilenumbruch am Ende durch (Design 5.2).
_TEIL = r"(?:0|[1-9][0-9]{0,3})"  # CU3-9: ohne führende Nullen; HA prüft gleich (``update.py`` der Integration)
_VERSION = re.compile(rf"{_TEIL}\.{_TEIL}\.{_TEIL}")
_COMMIT = re.compile(r"[0-9a-f]{40}")


def ist_version(wert: object) -> bool:
    return isinstance(wert, str) and _VERSION.fullmatch(wert) is not None


def ist_commit(wert: object) -> bool:
    return isinstance(wert, str) and _COMMIT.fullmatch(wert) is not None


def version_tupel(version: str) -> tuple[int, int, int]:
    """``X.Y.Z`` als Zahlen (numerischer Vergleich je Teil, ``0.10.0`` ist höher als ``0.9.9``). ``version`` muss ``ist_version`` erfüllen."""
    a, b, c = version.split(".")
    return int(a), int(b), int(c)


@dataclass(frozen=True, slots=True)
class Stand:
    version: str
    commit: str
    abstand: int
    geaendert: bool


def lese_bytes(pfad: Path | str, max_bytes: int) -> bytes | None:
    """Eine Datei ohne Symlink am Ende (``O_NOFOLLOW``), höchstens ``max_bytes``. ``None``: fehlt, unlesbar, kein reguläres, zu groß."""
    try:
        fd = os.open(pfad, os.O_RDONLY | os.O_NOFOLLOW | getattr(os, "O_CLOEXEC", 0))
    except OSError:
        return None
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            return None
        daten = os.read(fd, max_bytes + 1)
    except OSError:
        return None
    finally:
        os.close(fd)
    return daten if len(daten) <= max_bytes else None


def lese(pfad: Path | str = STAND_DATEI) -> Stand | None:
    """``VERSION`` streng lesen; eine kaputte Datei gilt als nicht vorhanden."""
    roh = lese_bytes(pfad, VERSION_MAX_BYTES)
    if roh is None:
        return None
    try:
        d = json.loads(roh.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return None
    if not isinstance(d, dict):
        return None
    version, commit, abstand, geaendert = d.get("version"), d.get("commit"), d.get("abstand"), d.get("geaendert")
    if not (ist_version(version) and ist_commit(commit)):
        return None
    if isinstance(abstand, bool) or not isinstance(abstand, int) or abstand < 0 or not isinstance(geaendert, bool):
        return None
    return Stand(version, commit, abstand, geaendert)  # type: ignore[arg-type]


def eigene_stand_datei(prefix: Path | str | None = None) -> Path:
    """``VERSION`` im Ordner **dieses** Standes (``<stand>/venv`` ist ``sys.prefix``; ``data-model.md`` 6). Über ``current`` läse ein neuer Stand, der nicht
    der laufende ist, die Datei des alten (CU1-2)."""
    return Path(sys.prefix if prefix is None else prefix).parent / "VERSION"


def standard_toene(modul_datei: Path | str, prefix: Path | str | None = None) -> Path:
    """Standard-Tonordner: ``box/sounds`` im Quellbaum, im gebauten Stand ``<stand>/sounds`` (CU1-10; ``modul_datei`` liegt dort in ``site-packages``)."""
    quelle = Path(modul_datei).resolve().parents[2] / "sounds"
    if quelle.is_dir():
        return quelle
    stand = Path(sys.prefix if prefix is None else prefix).parent / "sounds"
    return stand if stand.is_dir() else quelle


def lade(pfad: Path | str | None = None) -> tuple[str, str | None]:
    """``(version, commit)`` des laufenden Standes; ohne gültige Datei ``("0.0.0", None)``. Ohne ``pfad``: die ``VERSION`` im Ordner des eigenen Standes, wenn es
    sie gibt (auch eine kaputte gilt dann, nicht die des alten Standes hinter ``current``), sonst ``STAND_DATEI``."""
    try:
        if pfad is None:
            eigene = eigene_stand_datei()
            pfad = eigene if os.path.lexists(eigene) else STAND_DATEI
        s = lese(pfad)
    except Exception:  # noqa: BLE001 - der Import darf nie scheitern
        s = None
    return (s.version, s.commit) if s is not None else ("0.0.0", None)
