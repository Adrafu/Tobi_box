"""Zwischenspeicher der Track-Dauern: ``var/dauern.json`` (B14, 04.12.; ``data-model.md``, „Dauer-Zwischenspeicher“).

Die Bibliothek öffnet sonst bei jedem Start und nach jedem Sync jede Audiodatei, um die Dauer zu lesen (am Pi 3A+ mit 3438 MP3 etwa 83 s,
fast nur Lesen der SD-Karte). Der Speicher merkt sich je Track ``[Größe, st_mtime_ns, Dauer|null]``; stimmen Größe und Änderungszeit, wird die
Datei nicht geöffnet. Er ist reiner Zwischenspeicher: Ohne ihn kommt dasselbe heraus, nur langsamer.

Ablauf: ``DauerSpeicher(pfad).beginne()`` liest die Datei und gibt einen ``DauerLauf`` zurück; ``lauf.dauer(...)`` je Track; ``lauf.beende()``
schreibt, **nur wenn sich etwas geändert hat** (neu, geändert, weggefallen), atomar (``data-model.md`` 1.2, **ohne** ``.bak``). Ein abgebrochener
Lauf ruft ``beende`` nicht auf und schreibt nichts. ``nur_lesen=True`` (``tobibox status``) schreibt nie.
"""

from __future__ import annotations

import json
import math
import os
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

from . import audiodauer
from .eventlog import logge as _logge
from .store import _fsync_verzeichnis, _loesche

NAME = "dauern.json"
SCHEMA_VERSION = 1

Eintrag = tuple[int, int, "float | None"]


def _ganz(x: Any) -> bool:
    return isinstance(x, int) and not isinstance(x, bool)


def _pruefe(roh: Any) -> dict[str, Eintrag]:
    """Aufbau prüfen; wirft ``ValueError`` bei jedem Fehler (dann gilt der Speicher als kaputt)."""
    tracks = roh.get("tracks") if isinstance(roh, dict) else None
    if not isinstance(tracks, dict):
        raise ValueError("tracks fehlt")
    aus: dict[str, Eintrag] = {}
    for schluessel, wert in tracks.items():
        if not (isinstance(wert, list) and len(wert) == 3 and _ganz(wert[0]) and _ganz(wert[1])):
            raise ValueError(f"Eintrag ungültig: {schluessel!r}")
        d = wert[2]
        if d is not None and (isinstance(d, bool) or not isinstance(d, (int, float)) or not math.isfinite(d)):
            raise ValueError(f"Dauer ungültig: {schluessel!r}")
        aus[schluessel] = (wert[0], wert[1], None if d is None else float(d))
    return aus


def _serialisiere(tracks: dict[str, Eintrag]) -> bytes:
    """JSON nach 1.1 (UTF-8, 2 Leerzeichen, ``schema_version`` zuerst), je Track eine Zeile (etwa 100 Bytes)."""
    zeilen = [
        f"    {json.dumps(k, ensure_ascii=False)}: {json.dumps([g, m, d])}"
        for k, (g, m, d) in sorted(tracks.items())
    ]
    kopf = '{\n  "schema_version": %d,\n  "verfahren": %d,\n' % (SCHEMA_VERSION, audiodauer.VERFAHREN)
    rumpf = '  "tracks": {\n%s\n  }\n}\n' % ",\n".join(zeilen) if zeilen else '  "tracks": {}\n}\n'
    return (kopf + rumpf).encode("utf-8")


def schreibe(pfad: Path, tracks: dict[str, Eintrag]) -> None:
    """Atomar nach ``data-model.md`` 1.2, ohne ``.bak``: ``.tmp`` schreiben, ``fsync``, ``os.replace``, Verzeichnis-``fsync``."""
    daten = _serialisiere(tracks)
    tmp = pfad.with_name(pfad.name + ".tmp")
    pfad.parent.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)
        with os.fdopen(fd, "wb") as f:
            f.write(daten)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, pfad)
        _fsync_verzeichnis(pfad.parent)
    finally:
        _loesche(tmp)


class DauerSpeicher:
    """Ort und Art des Zwischenspeichers. Hält selbst keinen Inhalt: jeder Lauf liest die Datei neu (``beginne``)."""

    def __init__(self, pfad: str | Path, *, nur_lesen: bool = False) -> None:
        self.pfad = Path(pfad)
        self.nur_lesen = nur_lesen
        #: W1-3: Einträge im Prozess, die jedes Laden mitnutzt (auch ein Teilladen, das nie schreibt): kein Kopf wird zweimal gelesen.
        #: Jeder Eintrag prüft sich selbst (Größe, ``st_mtime_ns``); die Datei ``dauern.json`` schreibt nur ein volles Laden.
        self._im_prozess: dict[str, Eintrag] = {}

    def beginne(self, logge: Callable[..., None] | None = None, abbruch: threading.Event | None = None, teil: str | None = None) -> DauerLauf:
        """Datei lesen. Fehlt sie, ist sie kaputt, hat sie ein anderes ``verfahren`` oder eine neuere ``schema_version``: leer (INFO).

        ``logge``: Protokollfunktion (``library`` gibt ihre eigene mit, die bei ``leise`` schweigt). ``abbruch``: wird vor dem Schreiben noch einmal geprüft.
        ``teil``: Pfad des einen Ordners, den ein Teilladen liest (W1-3): ``beende`` schreibt dann **nie** die Datei, sondern nur den Speicher im Prozess."""
        logge = logge or _logge
        alt: dict[str, Eintrag] = {}
        nicht_ueberschreiben = False
        grund: str | None = None
        try:
            roh = json.loads(self.pfad.read_bytes().decode("utf-8"))
        except FileNotFoundError:
            grund = "fehlt"
        except OSError as e:  # auch ``PermissionError`` (Datei gehört einem anderen Benutzer): wie leer; das nächste Schreiben ersetzt sie (``os.replace`` im Verzeichnis)
            grund = "unlesbar"
            logge("library", "WARNING", "dauern", "unlesbar", daten={"detail": str(e) or repr(e)})
        except ValueError:  # auch ungültiges UTF-8 und JSON
            grund = "kaputt"
        else:
            version = roh.get("schema_version") if isinstance(roh, dict) else None
            if _ganz(version) and version > SCHEMA_VERSION:
                grund = "schema_zu_neu"
                nicht_ueberschreiben = True
            elif not _ganz(version) or version != SCHEMA_VERSION:
                grund = "kaputt"
            elif roh.get("verfahren") != audiodauer.VERFAHREN or isinstance(roh.get("verfahren"), bool):
                grund = "anderes_verfahren"
            else:
                try:
                    alt = _pruefe(roh)
                except ValueError:
                    grund = "kaputt"
        if grund is not None:
            logge("library", "INFO", "dauern", "leer", daten={"grund": grund})
            if grund != "fehlt":
                self._im_prozess = {}  # die Datei gilt nicht (anderes Verfahren, kaputt, unlesbar): der Speicher im Prozess auch nicht
        return DauerLauf(self, alt, nicht_ueberschreiben, logge, abbruch, teil)


class DauerLauf:
    """Ein Laden der Bibliothek: schlägt Dauern nach, sammelt den neuen Stand, schreibt am Ende nur bei Änderung."""

    def __init__(self, speicher: DauerSpeicher, alt: dict[str, Eintrag], nicht_ueberschreiben: bool, logge: Callable[..., None],
                 abbruch: threading.Event | None = None, teil: str | None = None) -> None:
        self._speicher = speicher
        self._teil = teil
        self._suche = {**alt, **speicher._im_prozess}  # Nachschlagen: Datei und Speicher im Prozess; ``_alt`` bleibt der Stand der Datei (Änderung erkennen)
        self._logge = logge
        self._abbruch = abbruch
        self._alt = alt
        self._neu: dict[str, Eintrag] = {}
        self._geaendert = False
        self._gesperrt = nicht_ueberschreiben
        self.treffer = 0
        self.gelesen = 0

    def dauer(self, datei: Path, schluessel: str) -> float | None:
        """Dauer von ``datei``; ``schluessel`` ist der Pfad relativ zum Medienordner (mit ``/``).

        Trifft der Eintrag (gleiche Größe und ``st_mtime_ns``), wird die Datei nicht geöffnet."""
        try:
            schluessel.encode("utf-8")
        except UnicodeEncodeError:
            return audiodauer.dauer_s(datei)  # Name mit ungültigem UTF-8 (``surrogateescape``): nicht speicherbar, immer neu lesen
        try:
            st = datei.stat()
        except OSError:
            return audiodauer.dauer_s(datei)  # nicht lesbar: ``None``, kein Eintrag
        merk = self._suche.get(schluessel)
        if merk is not None and merk[0] == st.st_size and merk[1] == st.st_mtime_ns:
            self.treffer += 1
            self._neu[schluessel] = merk
            return merk[2]
        self.gelesen += 1
        try:
            dauer = audiodauer.dauer_s(datei, strikt=True)
        except OSError:
            return None  # vorübergehender Lesefehler: kein Eintrag (nur „Format unbekannt“ wird als ``null`` gemerkt), beim nächsten Mal neu
        eintrag = (st.st_size, st.st_mtime_ns, dauer)  # ``stat`` vor dem Lesen: Ändert sich die Datei dazwischen, passt der Eintrag beim nächsten Mal nicht
        self._neu[schluessel] = eintrag
        self._geaendert = True
        return eintrag[2]

    def uebernimm(self, vorsatz: str) -> None:
        """Einträge der alten Datei, deren Schlüssel mit ``vorsatz/`` beginnen, unverändert behalten (Ordner mit Fehler: sein Stand geht nicht verloren)."""
        for k, e in self._alt.items():
            if k.startswith(vorsatz + "/"):
                self._neu.setdefault(k, e)

    def hat_geaendert(self) -> bool:
        """Neuer, geänderter oder weggefallener Eintrag gegenüber der gelesenen Datei?"""
        return self._geaendert or self._neu != self._alt

    def beende(self) -> bool:
        """Schreiben, wenn sich etwas geändert hat (und der Speicher beschreibbar ist). Gibt zurück, ob geschrieben wurde.

        Nach erkanntem Abbruch wird nicht mehr geschrieben; eine schon begonnene Schreibung bleibt atomar (die Datei ist die alte oder die neue Fassung).
        Ein leerer neuer Stand überschreibt einen vorhandenen nie (ein Lauf, der nichts sah, darf den Speicher nicht leeren)."""
        sp = self._speicher
        if self._teil is not None:
            # Teilladen: nur der Speicher im Prozess, die Einträge dieses Ordners werden ersetzt; die Datei bleibt unberührt
            vorsatz = self._teil + "/"
            sp._im_prozess = {k: e for k, e in sp._im_prozess.items() if not k.startswith(vorsatz)} | self._neu
            return False
        if self._neu:
            sp._im_prozess = dict(self._neu)
        if sp.nur_lesen or self._gesperrt or not self.hat_geaendert():
            return False
        if not self._neu:
            return False
        if self._abbruch is not None and self._abbruch.is_set():
            return False
        try:
            schreibe(sp.pfad, self._neu)
        except Exception as e:  # noqa: BLE001  reiner Zwischenspeicher: ein Fehler ist nie tödlich
            self._logge("library", "WARNING", "dauern", "schreiben_fehlt", daten={"detail": str(e) or repr(e)})
            return False
        self._logge("library", "INFO", "dauern", "geschrieben",
                  daten={"tracks": len(self._neu), "gelesen": self.gelesen, "treffer": self.treffer})
        return True
