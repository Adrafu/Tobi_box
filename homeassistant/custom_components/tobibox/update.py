"""Box-Update, Seite HA (Paket U3; Design ``docs/designs/box-update.md`` 3 und 6, Vertrag W Nr. 70 und ``update_stand`` in 3.7, ``mqtt-v1.md`` 3.7 und 3.8).

HA fragt die Git-Marken ``box-vX.Y.Z`` des öffentlichen Repos ab (GitHub-Schnittstelle ohne Anmeldung, mit ETag), vergleicht **numerisch**
und nimmt die höchste samt Commit (auch bei annotierten Marken). Der Knopf und der Befehl Nr. 70 senden ``cmd`` ``update`` mit ``version`` und ``commit``.

* Abfrage: beim Start (im Hintergrund), alle 6 Stunden, bei ``boxen/list`` eines Administrators mit ``update_pruefen`` (Seite Technik, CU3-7) und vor dem Befehl,
  jeweils höchstens alle 5 Minuten (``beim_oeffnen``, ``sicher_frisch``). Ein Fehlversuch zählt für die 5 Minuten mit.
* Ohne Antwort (Netz, 403/429, kaputte Antwort): ``verfuegbar`` ist ``None`` („unbekannt“), der Befehl ist gesperrt; ``geprueft_am`` bleibt der letzte Erfolg.
* Store ``tobibox.update`` (``.storage/``, Version 1): der Zwischenspeicher der Abfrage (ETag, Marken, aufgelöste Commits) und je Box die gemerkte
  fehlgeschlagene Version (V-17) sowie ``aktualisiert_auf``/``aktualisiert_am`` (B-207: „Aktualisiert auf X“ bis zum nächsten Update). Nach einem Neustart gilt ``verfuegbar`` erst nach der ersten Antwort von GitHub; der Zwischenspeicher dient nur dem 304.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import re
import time
from collections.abc import Callable
from datetime import timedelta
from typing import TYPE_CHECKING, Any

import aiohttp
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.storage import Store

from .const import GITHUB_REPO, UPDATE_ABFRAGE_MIN_S, UPDATE_ABFRAGE_PERIODE_S, UPDATE_TTL_S
from .fehler import TobiboxFehler
from .util import jetzt_iso, parse_iso

if TYPE_CHECKING:
    from .hub import Hub

_LOGGER = logging.getLogger(__name__)

STORAGE_KEY = "tobibox.update"
STORAGE_VERSION = 1

#: höchstens so viele Marken je Antwort (eine Seite; ``per_page`` der Schnittstelle)
SEITE_MAX = 100
#: höchstens so groß darf eine Antwort sein
ANTWORT_MAX_BYTES = 1024 * 1024
ZEITGRENZE_S = 20
#: nach einer Abfrage ohne Antwort versucht der Befehl (Knopf, Dienst) es schon nach so vielen Sekunden neu (60 Anfragen je Stunde reichen)
NACH_FEHLER_MIN_S = 30
#: höchstens so viele ineinander verschachtelte Marken-Objekte auflösen
TIEFE_MAX = 5

# Je Teil ``0`` oder 1 bis 4 Ziffern ohne führende Null (CU3-9, Vertrag ``mqtt-v1.md`` 3.7); die Box prüft gleich (``stand.py``).
_TEIL = r"(0|[1-9][0-9]{0,3})"
_RE_MARKE = re.compile(rf"^box-v{_TEIL}\.{_TEIL}\.{_TEIL}$")
_RE_VERSION = re.compile(rf"^{_TEIL}\.{_TEIL}\.{_TEIL}$")
#: Zustände von ``status.update.zustand``, in denen die Box gerade ein Update ausführt (CU3-8, B-207)
ZUSTAENDE_IM_GANG = ("laeuft", "testing", "zurueck")
_RE_COMMIT = re.compile(r"^[0-9a-f]{40}$")


def version_tupel(text: Any) -> tuple[int, int, int] | None:
    """``X.Y.Z`` (ASCII, je 1 bis 4 Ziffern, ohne Zeilenumbruch) als Zahlen, sonst ``None``."""
    if not isinstance(text, str):
        return None
    m = _RE_VERSION.fullmatch(text)
    return (int(m[1]), int(m[2]), int(m[3])) if m and text.isascii() else None


def _commit_ok(text: Any) -> str | None:
    return text if isinstance(text, str) and _RE_COMMIT.fullmatch(text) else None


def _objekt(eintrag: Any) -> tuple[str, str] | None:
    """``(typ, sha)`` des ``object`` einer Antwort der Schnittstelle."""
    if not isinstance(eintrag, dict):
        return None
    o = eintrag.get("object")
    if not isinstance(o, dict):
        return None
    typ, sha = o.get("type"), _commit_ok(o.get("sha"))
    return (typ, sha) if isinstance(typ, str) and sha else None


def hoechste_marke(refs: Any) -> tuple[str, str, str] | None:
    """Aus der Liste der Marken die höchste ``box-vX.Y.Z`` (numerisch): ``(Version wie in der Marke, Typ des Objekts, SHA des Objekts)``.

    Fremde oder kaputte Einträge zählen nicht. Die Versionsnummer ist der Text der Marke, nicht aus Zahlen neu gebaut (die Box klont nach dem Namen)."""
    if not isinstance(refs, list):
        return None
    beste: tuple[tuple[int, int, int], str, str, str] | None = None
    for e in refs:
        if not isinstance(e, dict) or not isinstance(e.get("ref"), str):
            continue
        name = e["ref"].removeprefix("refs/tags/")
        m = _RE_MARKE.fullmatch(name)
        obj = _objekt(e)
        if not m or not name.isascii() or obj is None:
            continue
        zahlen = (int(m[1]), int(m[2]), int(m[3]))
        if beste is None or zahlen > beste[0]:
            beste = (zahlen, name.removeprefix("box-v"), obj[0], obj[1])
    return None if beste is None else (beste[1], beste[2], beste[3])


class _KeineAntwort(Exception):
    """GitHub hat nicht (brauchbar) geantwortet."""


class BoxUpdate:
    """``hub.update``."""

    def __init__(self, hub: Hub) -> None:
        self.hub = hub
        self._store: Store[dict[str, Any]] = Store(hub.hass, STORAGE_VERSION, STORAGE_KEY)
        #: Zwischenspeicher der Abfrage: ``etag``, ``refs`` (nur ``box-v*``), ``commits`` (SHA eines Marken-Objekts -> Commit), ``geprueft_am``
        self._tags: dict[str, Any] = {"etag": None, "refs": [], "commits": {}, "geprueft_am": None}
        self._boxen: dict[str, dict[str, Any]] = {}
        #: je Box das Ziel des laufenden Updates (nur im Speicher): so erkennt HA den Übergang zu ``ok`` mit der neuen Version (B-207)
        self._im_gang: dict[str, str] = {}
        #: die höchste Marke: ``(version, commit)`` oder ``None`` (unbekannt)
        self.verfuegbar: tuple[str, str] | None = None
        self._zeit: Callable[[], float] = time.monotonic
        self._letzter_versuch: float | None = None
        self._sperre = asyncio.Lock()
        self._start_task: asyncio.Task | None = None
        self._tasks: set[asyncio.Task] = set()
        self._schreibungen = 0

    # --- Laden, Speichern ---------------------------------------------------------------------------------

    async def async_laden(self) -> None:
        roh = await self._store.async_load()
        if not isinstance(roh, dict):
            return
        tags = roh.get("tags")
        if isinstance(tags, dict):
            commits = tags.get("commits")
            self._tags = {
                "etag": tags["etag"] if isinstance(tags.get("etag"), str) else None,
                "refs": [r for r in tags.get("refs", []) if isinstance(r, dict)] if isinstance(tags.get("refs"), list) else [],
                "commits": {k: v for k, v in commits.items() if _commit_ok(k) and _commit_ok(v)} if isinstance(commits, dict) else {},
                "geprueft_am": tags["geprueft_am"] if isinstance(tags.get("geprueft_am"), str) else None,
            }
        boxen = roh.get("boxen")
        if isinstance(boxen, dict):
            for box, e in boxen.items():
                if not isinstance(box, str) or not isinstance(e, dict):
                    continue
                eintrag: dict[str, Any] = {}
                if version_tupel(e.get("fehlgeschlagen")):
                    eintrag["fehlgeschlagen"] = e["fehlgeschlagen"]
                if version_tupel(e.get("aktualisiert_auf")) and parse_iso(e.get("aktualisiert_am")) is not None:
                    eintrag["aktualisiert_auf"], eintrag["aktualisiert_am"] = e["aktualisiert_auf"], e["aktualisiert_am"]
                if eintrag:
                    self._boxen[box] = eintrag

    def _daten(self) -> dict[str, Any]:
        return {"tags": self._tags, "boxen": self._boxen}

    async def _speichern(self) -> None:
        self._schreibungen += 1
        await self._store.async_save(self._daten())

    def _speichern_im_hintergrund(self) -> None:
        self._aufgabe(self._speichern())

    def _aufgabe(self, coro: Any) -> asyncio.Task:
        t = self.hub.hass.async_create_task(coro)
        self._tasks.add(t)
        t.add_done_callback(self._tasks.discard)
        return t

    # --- Start und Ende -----------------------------------------------------------------------------------

    def start(self) -> list[Callable[[], None]]:
        """Die erste Abfrage im Hintergrund (der Start wartet nicht auf GitHub) und die Abfrage alle 6 Stunden. Gibt die Abmeldefunktionen zurück."""
        self._start_task = self.hub.hass.async_create_background_task(self.abfragen(), "tobibox_update_start")
        return [async_track_time_interval(self.hub.hass, self._timer, timedelta(seconds=UPDATE_ABFRAGE_PERIODE_S))]

    async def _timer(self, _jetzt: Any) -> None:
        self._aufgabe(self.abfragen())  # verfolgt: ``async_stop`` bricht sie ab (CU3-2)

    async def async_stop(self) -> None:
        tasks = [t for t in (self._start_task, *self._tasks) if t is not None and not t.done()]
        for t in tasks:
            t.cancel()
        for t in tasks:
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await t
        with contextlib.suppress(Exception):
            await self._speichern()  # ein abgebrochenes Speichern nachholen: Merker „fehlgeschlagen“ und ETag gehen nicht verloren (CU3-1)

    # --- Abfrage ------------------------------------------------------------------------------------------

    def _frisch(self, grenze_s: float = UPDATE_ABFRAGE_MIN_S) -> bool:
        return self._letzter_versuch is not None and self._zeit() - self._letzter_versuch < grenze_s

    def beim_oeffnen(self) -> bool:
        """Seite Technik geöffnet (``boxen/list`` mit ``update_pruefen``): im Hintergrund abfragen, wenn der letzte Versuch länger als 5 Minuten her ist. ``True``, wenn eine Abfrage gestartet wurde."""
        if self._sperre.locked() or self._frisch():
            return False
        self._aufgabe(self.abfragen())
        return True

    async def sicher_frisch(self) -> None:
        """Vor dem Befehl: ein Stand, der älter als 5 Minuten ist, wird neu abgefragt (eine laufende Abfrage wird abgewartet)."""
        if self._sperre.locked():
            async with self._sperre:
                return
        # ohne Stand (letzte Abfrage ohne Antwort) genügt eine kurze Frist: ein Klick soll nicht 5 Minuten ins Leere laufen (CU3-6)
        if not self._frisch(NACH_FEHLER_MIN_S if self.verfuegbar is None else UPDATE_ABFRAGE_MIN_S):
            await self.abfragen()

    async def abfragen(self) -> bool:
        """Eine Abfrage jetzt. ``True``, wenn GitHub (brauchbar) geantwortet hat; sonst gilt „unbekannt“."""
        async with self._sperre:
            self._letzter_versuch = self._zeit()
            try:
                neu = await self._abruf()
                geantwortet = True
            except (_KeineAntwort, aiohttp.ClientError, TimeoutError, OSError, ValueError) as err:
                _LOGGER.info("GitHub-Abfrage der Box-Marken ohne Antwort: %s", type(err).__name__ if not str(err) else err)
                neu, geantwortet = None, False
            alt = self.verfuegbar
            self.verfuegbar = neu
            if geantwortet:
                self._tags["geprueft_am"] = jetzt_iso()
            if alt != neu:
                for box in self.hub.boxen:
                    self.hub.box_geaendert(box)
            return geantwortet

    async def _hole(self, url: str, kopf: dict[str, str]) -> tuple[int, Any, dict[str, str]]:
        kopfzeilen = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": f"TobiBox-HA/{self.hub.version}",
            **kopf,
        }
        async with async_get_clientsession(self.hub.hass).get(
            url, allow_redirects=False, timeout=aiohttp.ClientTimeout(total=ZEITGRENZE_S), headers=kopfzeilen
        ) as resp:
            status = resp.status
            kopf_antwort = {str(k).lower(): str(v) for k, v in (resp.headers or {}).items()}
            if status in (304,):
                return status, None, kopf_antwort
            if status in (301, 302, 307, 308):
                _LOGGER.warning("GitHub-Abfrage der Box-Marken: Status %s, das Repo wurde wohl verschoben oder umbenannt (GITHUB_REPO prüfen)", status)
            if status != 200:
                raise _KeineAntwort(f"Status {status}")
            try:
                laenge = int(kopf_antwort.get("content-length", "0"))
            except ValueError:
                laenge = 0
            if laenge > ANTWORT_MAX_BYTES:
                raise _KeineAntwort("Antwort zu groß")  # vor dem Lesen (CU3-5)
            roh = await resp.read()
            if len(roh) > ANTWORT_MAX_BYTES:
                raise _KeineAntwort("Antwort zu groß")
            return status, json.loads(roh), kopf_antwort

    async def _abruf(self) -> tuple[str, str] | None:
        basis = f"https://api.github.com/repos/{GITHUB_REPO}/git"
        kopf = {"If-None-Match": self._tags["etag"]} if self._tags["etag"] and self._tags["refs"] else {}
        status, daten, antwort = await self._hole(f"{basis}/matching-refs/tags/box-v?per_page={SEITE_MAX}", kopf)
        gespeichert = False
        if status == 200:
            if not isinstance(daten, list):
                raise _KeineAntwort("keine Liste")
            if len(daten) >= SEITE_MAX:
                _LOGGER.warning("GitHub liefert %s Marken (eine Seite): die höchste Marke kann fehlen, Folgeseiten werden nicht gelesen", len(daten))
            refs = [
                {"ref": e["ref"], "object": {"type": e["object"]["type"], "sha": e["object"]["sha"]}}
                for e in daten
                if isinstance(e, dict) and isinstance(e.get("ref"), str) and _RE_MARKE.fullmatch(e["ref"].removeprefix("refs/tags/")) and _objekt(e)
            ]
            self._tags["refs"] = refs
            self._tags["etag"] = antwort.get("etag")
            gespeichert = True
        hoechste = hoechste_marke(self._tags["refs"])
        if hoechste is None:
            if gespeichert:
                self._aufgabe(self._speichern())
            return None
        version, typ, sha = hoechste
        commit = self._tags["commits"].get(sha)
        if commit is None:
            commit = await self._loese_auf(basis, typ, sha)
            self._tags["commits"][sha] = commit
            gespeichert = True
        if gespeichert:
            self._aufgabe(self._speichern())
        return version, commit

    async def _loese_auf(self, basis: str, typ: str, sha: str) -> str:
        """Der Commit einer Marke: eine leichte Marke zeigt schon auf ihn, eine annotierte (Typ ``tag``) wird über ``git/tags/<sha>`` aufgelöst."""
        for _ in range(TIEFE_MAX):
            if typ == "commit":
                return sha
            if typ != "tag":
                raise _KeineAntwort(f"Marke zeigt auf {typ}")
            _status, daten, _kopf = await self._hole(f"{basis}/tags/{sha}", {})
            obj = _objekt(daten)
            if obj is None:
                raise _KeineAntwort("Marken-Objekt unlesbar")
            typ, sha = obj
        raise _KeineAntwort("Marken zu tief verschachtelt")

    # --- Je Box ---------------------------------------------------------------------------------------------

    def fehlgeschlagen(self, box: str) -> str | None:
        e = self._boxen.get(box)
        return e.get("fehlgeschlagen") if e else None

    def _setze(self, box: str, **felder: str) -> None:
        self._boxen.setdefault(box, {}).update(felder)

    def _entferne(self, box: str, *felder: str) -> bool:
        """Entfernt Felder des Eintrags; ``True``, wenn etwas wegfiel. Ein leerer Eintrag fällt ganz weg."""
        e = self._boxen.get(box)
        if not e:
            return False
        weg = [f for f in felder if f in e]
        for f in weg:
            del e[f]
        if not e:
            del self._boxen[box]
        return bool(weg)

    def stand(self, box: str, status: dict[str, Any] | None) -> dict[str, Any]:
        """``update_stand`` im Box-Objekt (Vertrag W, 3.7); nur Zwischenspeicher, keine Abfrage."""
        s = status or {}
        version = s.get("version")
        e = self._boxen.get(box) or {}
        return {
            "version": version if version_tupel(version) else None,
            "commit": _commit_ok(s.get("commit")),
            "verfuegbar": self.verfuegbar[0] if self.verfuegbar else None,
            "verfuegbar_commit": self.verfuegbar[1] if self.verfuegbar else None,
            "fehlgeschlagen": self.fehlgeschlagen(box),
            "geprueft_am": self._tags["geprueft_am"],
            "aktualisiert_auf": e.get("aktualisiert_auf"),  # B-207: bis zum Start des nächsten Updates
            "aktualisiert_am": e.get("aktualisiert_am"),
        }

    @callback
    def status_gesehen(self, box: str, status: dict[str, Any]) -> None:
        """Ein ``status`` der Box ist da.

        * ``failed`` mit ``rueckfall`` genau ``true`` und gültigem ``update.ziel`` wird als fehlgeschlagene Version gemerkt (ein ``failed`` vor dem Umlegen setzt nichts;
          nur bei Änderung: der gehaltene Status kommt bei jedem Start wieder); erreicht die Box die gemerkte Version oder mehr, fällt der Merker weg.
        * B-207: ``laeuft``/``testing``/``zurueck`` löscht ``aktualisiert_auf``/``aktualisiert_am`` und merkt das Ziel; der Übergang zu ``ok`` mit
          ``status.version`` = Ziel setzt sie (Version und Zeit), bis das nächste Update startet."""
        u = status.get("update")
        if not isinstance(u, dict):
            return
        zustand = u.get("zustand")
        alt = self.fehlgeschlagen(box)
        geaendert = False
        if zustand in ZUSTAENDE_IM_GANG:
            if version_tupel(u.get("ziel")):
                self._im_gang[box] = u["ziel"]
            else:
                self._im_gang.pop(box, None)  # ohne gültiges Ziel lässt sich „neue Version erreicht“ nicht belegen
            geaendert = self._entferne(box, "aktualisiert_auf", "aktualisiert_am")
        elif zustand == "failed":
            self._im_gang.pop(box, None)
            if u.get("rueckfall") is True and version_tupel(u.get("ziel")) and u["ziel"] != alt:
                self._setze(box, fehlgeschlagen=u["ziel"])
                geaendert = True
        elif zustand == "ok":
            laufend = version_tupel(status.get("version"))
            if alt is not None and laufend is not None and laufend >= (version_tupel(alt) or (0, 0, 0)):
                geaendert = self._entferne(box, "fehlgeschlagen")
            if box in self._im_gang:
                ziel = self._im_gang.pop(box)
                if laufend is not None and status["version"] == ziel:
                    self._setze(box, aktualisiert_auf=status["version"], aktualisiert_am=jetzt_iso())
                    geaendert = True
        if geaendert:
            self._speichern_im_hintergrund()

    async def senden(self, box: str) -> dict[str, Any]:
        """Befehl Nr. 70, der Knopf und der Dienst: ``cmd`` ``update`` mit Version und Commit der höchsten Marke (Vertrag W, Nr. 70)."""
        z = self.hub.mqtt.boxen.get(box)
        if z is None:
            raise TobiboxFehler("box_unbekannt")
        if z.online is not True:
            raise TobiboxFehler("box_offline")
        if ((z.status or {}).get("update") or {}).get("zustand") in ZUSTAENDE_IM_GANG:
            raise TobiboxFehler("update_laeuft")  # CU3-8: die Box meldet schon ein laufendes Update
        await self.sicher_frisch()
        if self.verfuegbar is None:
            raise TobiboxFehler("github_nicht_erreichbar")
        version, commit = self.verfuegbar
        ziel = version_tupel(version)
        laufend = version_tupel((z.status or {}).get("version"))
        gescheitert = version_tupel(self.fehlgeschlagen(box))
        if ziel is None or (laufend is not None and ziel <= laufend) or (gescheitert is not None and ziel <= gescheitert):
            raise TobiboxFehler("keine_neuere_version")
        befehl_id = await self.hub.mqtt.sende_befehl(box, "update", UPDATE_TTL_S, {"version": version, "commit": commit})
        return {"befehl_id": befehl_id, "ttl_s": UPDATE_TTL_S, "version": version, "commit": commit}
