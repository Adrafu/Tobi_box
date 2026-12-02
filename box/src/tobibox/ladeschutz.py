"""Ladeschutz des Akkus: Soll, Schätzung „lädt“, Notregel (Design ``akku-ladeschutz.md`` 4.1 bis 4.6; ``core-interface.md`` 3.6).

Ein reines Modul: kein Netz, kein PiSugar, kein MQTT. Der einzige Ein-/Ausgang ist die Datei ``var/vorgaben.json``
(``data-model.md`` 1.6). Die Fäden laufen so zusammen:

* ``ha`` gibt jede Nachricht von ``tobibox/<box>/vorgaben`` an ``nachricht`` und liest für den Status ``status()`` und ``laedt``.
* ``power`` misst, gibt die Messung an ``messung`` (daraus schätzt das Modul „lädt“ und die Notregel), fragt ``schutz_soll`` und
  ``notregel`` und meldet das vom PiSugar gelesene Ist an ``ist_melden``. Nur ``power`` spricht mit dem PiSugar.

Zeit: ``messung`` bekommt die monotone Zeit (nur Abstände zählen). Das Soll ``aus_bis`` rechnet in Wanduhr-Sekunden; die Wanduhr und
``zeit_ok`` kommen von der Funktion ``zeit`` (``app``: aus der ``Uhr``), bei ``schutz_soll`` als Parameter.
"""

from __future__ import annotations

import json
import time
from collections import deque
from collections.abc import Callable
from pathlib import Path
from statistics import median
from typing import Any

from .eventlog import logge
from .store import Ungueltig, lade_zustandsdatei, schreibe_atomar

# --- Konstanten (``core-interface.md`` 11; Design 4.5, 4.6) -----------------------------------------------------------------

LADEN_VERLAUF_S = 1200  #: so lange hält das Modul den Verlauf des Akkustands (20 min)
LADEN_VERGLEICH_VOR_S = 900  #: Vergleich mit dem Median der Messungen vor 15 min; vorher gibt es kein „lädt“ am Strom
LADEN_FENSTER_S = 180  #: Median der letzten 3 min; zugleich die Toleranz (±3 min) um „vor 15 min“
LADEN_GRENZE_PROZENT = 77  #: Schutz an und Median der letzten 3 min mindestens so hoch: ``laedt = False`` ohne Vergleich
LADEN_VOLL_PROZENT = 97  #: Schutz aus und Median der letzten 3 min mindestens so hoch: ``laedt = False`` ohne Vergleich
LADEN_HUB_PROZENT = 3  #: Unterschied mindestens +3 Punkte: ``True``; 0 oder weniger: ``False``; dazwischen bleibt der alte Wert
NOTREGEL_PROZENT = 30  #: Strom am Eingang, ``laedt = False`` und Akku darunter: Notregel
NOTREGEL_ENDE_PROZENT = 50  #: die Notregel endet, wenn der Akku wieder so hoch ist
#: Ein Ausfall des Stroms unter dieser Dauer verwirft den Verlauf nicht (Design 4.5, „Strom unbekannt“); länger: Verlauf weg, Notregel aus.
STROM_AUSFALL_VERWERFEN_S = 60.0
#: ``aus_bis`` darf höchstens so weit in der Zukunft liegen (nur bei sicherer Uhr geprüft; ``mqtt-v1.md`` 3.10).
BIS_MAX_VORAUS_S = 48 * 3600
MAX_NUTZLAST = 4096  #: größere Nachrichten gelten als ungültig (die echte ist unter 100 Byte)

SOLL_WERTE = ("an", "aus", "aus_bis")
DATEI = "vorgaben.json"
DATEI_VERSION = 1


def _ganz(x: Any) -> bool:
    return isinstance(x, int) and not isinstance(x, bool)


def _pruefe_soll(obj: Any, wall: float | None, zeit_ok: bool) -> tuple[str, int | None]:
    """Der Inhalt von ``ladeschutz`` (Nachricht und Datei). Wirft ``Ungueltig``. ``wall=None``: die 48-h-Grenze wird nicht geprüft."""
    if not isinstance(obj, dict):
        raise Ungueltig("ladeschutz_fehlt")
    soll = obj.get("soll")
    if not isinstance(soll, str) or soll not in SOLL_WERTE:
        raise Ungueltig("soll_ungueltig", repr(soll)[:40])
    if soll != "aus_bis":
        return soll, None  # ein vorhandenes ``bis`` bei an/aus wird ignoriert
    bis = obj.get("bis")
    if not _ganz(bis):
        raise Ungueltig("bis_ungueltig", repr(bis)[:40])  # kein bool, keine Kommazahl, nicht fehlend
    if wall is not None and zeit_ok and bis > wall + BIS_MAX_VORAUS_S:
        raise Ungueltig("bis_zu_weit", str(bis))
    return soll, int(bis)


def _pruefe_datei(roh: dict[str, Any]) -> tuple[str, int | None]:
    if roh.get("schema_version") != DATEI_VERSION:
        raise Ungueltig("schema_zu_neu", str(roh.get("schema_version")))  # diese Datei kennt nur Version 1 (``data-model.md`` 1.5)
    return _pruefe_soll(roh.get("ladeschutz"), None, False)


def _datei_inhalt(w: tuple[str, int | None]) -> dict[str, Any]:
    inner: dict[str, Any] = {"soll": w[0]}
    if w[0] == "aus_bis":
        inner["bis"] = w[1]
    return {"schema_version": DATEI_VERSION, "ladeschutz": inner}


class Ladeschutz:
    """Soll, Ist, „lädt“ und Notregel einer Box."""

    def __init__(
        self,
        pfad: str | Path | None = None,
        zeit: Callable[[], tuple[float, bool]] | None = None,
    ) -> None:
        """``pfad``: ``var/vorgaben.json`` (``None``: nichts merken, für Tests). ``zeit()`` liefert ``(wall, zeit_ok)``."""
        self.pfad = Path(pfad) if pfad is not None else None
        self._zeit = zeit or (lambda: (time.time(), True))
        self._soll: tuple[str, int | None] = ("an", None)  # Vorgabe ohne Nachricht und ohne Datei (F1)
        self.quelle = "neu"
        if self.pfad is not None:
            # Fehlt/kaputt/neuer: ``lade_zustandsdatei`` benennt nach ``.defekt`` um, versucht ``.bak``, sonst die Vorgabe ``an`` (1.3, 1.5)
            self._soll, self.quelle = lade_zustandsdatei(
                self.pfad, _pruefe_datei, lambda: ("an", None), lambda w: _datei_inhalt(w)
            )
        self._ist: bool | None = None
        # „lädt“ und Notregel (4.5, 4.6)
        self._verlauf: deque[tuple[float, int]] = deque()
        self._strom_seit: float | None = None  # monotone Zeit, seit der durchgehend Strom am Eingang liegt (Lücken unter 60 s zählen mit)
        self._ohne_strom_seit: float | None = None
        self._akku: int | None = None
        self._laedt: bool | None = None
        self._am_strom = False  # Strom am Eingang bei der letzten Messung; ohne Strom zeigt ``laedt`` ``None`` (der Wert bleibt intern erhalten)
        self._notregel = False
        self.notregel_erlaubt = True  # ``False`` bei der Notbremse (``[strom] ladeschutz = false``): die Notregel greift nie

    # -- Soll --------------------------------------------------------------------------------------------------------------

    def nachricht(self, nutzlast: bytes | str | None) -> bool:
        """Eine Nachricht von ``tobibox/<box>/vorgaben`` prüfen und übernehmen (``mqtt-v1.md`` 3.10).

        ``True``, wenn sich das gültige Soll geändert hat (dann auch in die Datei geschrieben), sonst ``False``: leere Nutzlast, gleiches
        Soll oder ungültig (dann verworfen, alter Stand bleibt, eine Warnung ins Protokoll)."""
        if nutzlast is None or len(nutzlast.strip()) == 0:
            return False  # leere dauerhafte Nachricht: ändert nichts
        wall, zeit_ok = self._zeit()
        try:
            if len(nutzlast) > MAX_NUTZLAST:
                raise Ungueltig("zu_gross", str(len(nutzlast)))
            try:
                d = json.loads(nutzlast)
            except (ValueError, UnicodeDecodeError) as e:
                raise Ungueltig("kein_json", str(e)[:80]) from e
            if not isinstance(d, dict):
                raise Ungueltig("kein_objekt")
            v = d.get("v")
            if not _ganz(v) or v != 1:
                raise Ungueltig("v_ungueltig", repr(v)[:40])
            neu = _pruefe_soll(d.get("ladeschutz"), wall, zeit_ok)
        except Ungueltig as e:
            logge("ladeschutz", "WARNING", "vorgaben", "ungueltig", daten={"grund": e.grund, "detail": str(e)[:120]})
            return False
        if neu == self._soll:
            return False
        self._soll = neu
        logge("ladeschutz", "INFO", "vorgaben", "angenommen", daten={"soll": neu[0], "bis": neu[1]})
        self._speichere()
        return True

    def _speichere(self) -> None:
        if self.pfad is None:
            return
        try:
            schreibe_atomar(self.pfad, _datei_inhalt(self._soll))  # nur bei Änderung des gültigen Solls (1.7)
        except OSError as e:
            logge("ladeschutz", "WARNING", "vorgaben", "schreiben_fehlt", daten={"detail": str(e)[:120]})

    def _auswerte(self, jetzt: float, zeit_ok: bool) -> tuple[str, int | None, bool, bool]:
        """Soll nach 4.2 ohne Notregel: ``(soll, bis, abgelaufen, an)``. Nach dem Ablauf gilt ``an``, ``bis`` ist ``None`` (G8)."""
        soll, bis = self._soll
        if soll == "aus_bis" and bis is not None:
            if zeit_ok and jetzt >= bis:
                return "an", None, True, True
            return "aus_bis", bis, False, False  # Uhr unsicher oder noch nicht erreicht: aus
        return soll, None, False, soll == "an"

    def schutz_soll(self, jetzt: float, zeit_ok: bool) -> bool:
        """Soll der Schutz an sein? **Einschließlich der Notregel** (``core-interface.md`` 3.6; das ist ``status()["an"]``)."""
        if self._notregel:
            return False
        return self._auswerte(jetzt, zeit_ok)[3]

    # -- Ist ---------------------------------------------------------------------------------------------------------------

    def ist_melden(self, ist: bool | None) -> None:
        """Das von ``power`` gelesene Ist (``None``: unbekannt, Server weg, Mac, Notbremse)."""
        self._ist = ist

    @property
    def ist(self) -> bool | None:
        return self._ist

    # -- „lädt“ und Notregel -----------------------------------------------------------------------------------------------

    @property
    def laedt(self) -> bool | None:
        """Schätzung nach 4.5: ``True``, ``False`` oder ``None`` (kein Strom am Eingang oder noch keine 15 min Verlauf).
        Ohne Strom am Eingang gleich ``None``, auch während eines Ausfalls unter 60 s: nur der Verlauf (und der Wert dahinter) bleibt erhalten."""
        return self._laedt if self._am_strom else None

    @property
    def notregel(self) -> bool:
        return self._notregel

    def messung(self, mono: float, akku: int | None, lader: bool | None) -> None:
        """Eine erfolgreiche Messung (Akku in ganzen Prozent, Strom am Eingang, ``time.monotonic``). Fehlgeschlagene fehlen einfach."""
        self._am_strom = lader is True
        if akku is None:
            # kein Akkuwert: nur den Stromzustand nachführen (ohne Strom wird ``laedt`` ``None``), kein Punkt im Verlauf
            if lader is not True:
                if self._ohne_strom_seit is None:
                    self._ohne_strom_seit = mono
                if mono - self._ohne_strom_seit >= STROM_AUSFALL_VERWERFEN_S:
                    self._verwerfen()
            else:
                self._ohne_strom_seit = None
            return
        if lader is not True:
            if self._ohne_strom_seit is None:
                self._ohne_strom_seit = mono
            if mono - self._ohne_strom_seit >= STROM_AUSFALL_VERWERFEN_S:
                self._verwerfen()
            return  # während eines kurzen Ausfalls bleibt der Stand, neue Werte kommen nicht in den Verlauf
        self._ohne_strom_seit = None
        if self._strom_seit is None:
            self._strom_seit = mono
        self._verlauf.append((mono, akku))
        while self._verlauf and self._verlauf[0][0] < mono - LADEN_VERLAUF_S:
            self._verlauf.popleft()
        self._akku = akku
        self._laedt = self._schaetze(mono)
        self._notregel_pruefen(akku)

    def _verwerfen(self) -> None:
        self._verlauf.clear()
        self._strom_seit = None
        self._akku = None
        self._laedt = None
        self._notregel = False  # Strom getrennt: die Notregel endet (4.6)

    def _schaetze(self, mono: float) -> bool | None:
        assert self._strom_seit is not None
        if mono - self._strom_seit < LADEN_VERGLEICH_VOR_S:
            return None  # noch keine 15 min Verlauf am Strom
        jetzt_werte = [a for t, a in self._verlauf if t >= mono - LADEN_FENSTER_S]
        if not jetzt_werte:
            return self._laedt
        med = median(jetzt_werte)
        if self._ist is True and med >= LADEN_GRENZE_PROZENT:
            return False  # an der Grenze springt der Stand um bis zu ±4 Punkte: kein Vergleich
        if self._ist is False and med >= LADEN_VOLL_PROZENT:
            return False  # voll ohne Schutz: springt dort genauso
        ziel = mono - LADEN_VERGLEICH_VOR_S
        vorher = [a for t, a in self._verlauf if abs(t - ziel) <= LADEN_FENSTER_S]
        if not vorher:
            return self._laedt  # Lücke im Verlauf: nichts Neues zu sagen
        hub = med - median(vorher)
        if hub >= LADEN_HUB_PROZENT:
            return True
        if hub <= 0:
            return False
        return self._laedt  # dazwischen bleibt der alte Wert (Hysterese)

    def _notregel_pruefen(self, akku: int) -> None:
        if self._notregel:
            if akku >= NOTREGEL_ENDE_PROZENT:
                self._notregel = False
            return
        # ``laedt is False`` gibt es erst nach 15 min Verlauf: ein leerer, frisch angesteckter Akku löst sie nicht aus
        if self.notregel_erlaubt and self._laedt is False and akku < NOTREGEL_PROZENT:
            self._notregel = True

    # -- Status ------------------------------------------------------------------------------------------------------------

    def status(self) -> dict[str, Any]:
        """Das Statusfeld ``ladeschutz`` (Design 4.4): ``soll``, ``bis`` (immer vorhanden), ``abgelaufen``, ``an``, ``ist``, ``notregel``.
        ``laedt`` steht daneben (Eigenschaft ``laedt``)."""
        wall, zeit_ok = self._zeit()
        soll, bis, abgelaufen, an = self._auswerte(wall, zeit_ok)
        return {
            "soll": soll,
            "bis": bis,
            "abgelaufen": abgelaufen,
            "an": an and not self._notregel,
            "ist": self._ist,
            "notregel": self._notregel,
        }
