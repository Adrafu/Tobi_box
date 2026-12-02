"""Vorgaben je Box: Ladeschutz des Akkus (Paket LS2; Design ``docs/designs/akku-ladeschutz.md`` 5, Vertrag W Befehl 69,
``mqtt-v1.md`` 3.8, 3.10 und 6.3, ``data-model.md`` 12.3).

Store ``tobibox.vorgaben`` (Version 1, ``.storage/``): je Box ``ladeschutz: {soll, bis, geaendert_am, geaendert_von}``. Ohne Eintrag gilt ``an``
(Vorgabe F1). HA ist der einzige Schreiber; die Box liest ``tobibox/<box>/vorgaben`` (retained, QoS 1, ohne Revision).

* ``aus_24h`` wird zu ``soll = aus_bis`` mit ``bis = jetzt + 24 h``; der Rückfall auf ``an`` läuft über ``async_track_point_in_time``.
  Jede neue Wahl bricht den alten Zeitpunkt ab; nach einem Neustart von HA wird er aus dem Store neu geplant (liegt er zurück: sofort ``an``).
* Veröffentlicht wird nach jeder Änderung; beim Start und bei jedem Wiederverbinden immer, sonst nur bei geändertem Inhalt (Vergleich mit dem
  zuletzt **bestätigt** gesendeten Inhalt im Speicher). Ohne MQTT gilt das Soll im Store; gesendet wird beim nächsten Verbinden.
* Die Auswahl ``select`` „Ladeschutz“ je Box legt diese Integration per MQTT-Discovery an (``mqtt-v1.md`` 6.3), ohne ``availability_topic``.
"""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any

from homeassistant.core import CALLBACK_TYPE
from homeassistant.core import callback
from homeassistant.helpers.event import async_call_later, async_track_point_in_time
from homeassistant.helpers.storage import Store

from .fehler import TobiboxFehler
from .util import iso, jetzt

if TYPE_CHECKING:
    from .hub import Hub

_LOGGER = logging.getLogger(__name__)

STORAGE_KEY = "tobibox.vorgaben"
STORAGE_VERSION = 1

#: Wartezeit bis zum einen erneuten Senden, wenn das Veröffentlichen bei bestehender Verbindung scheiterte
WIEDERHOLUNG_S = 30
#: Wie lange „24 Stunden aus“ gilt
DAUER_24H_S = 24 * 3600
#: die Werte von ``soll`` (Store und MQTT)
SOLL_WERTE = ("an", "aus", "aus_bis")
#: Eingabe von Befehl 69 -> ``soll`` im Store
MODUS_ZU_SOLL = {"an": "an", "aus": "aus", "aus_24h": "aus_bis"}
#: Optionen der Auswahl-Entität (``mqtt-v1.md`` 6.3) -> ``modus`` (dieselbe Funktion wie Befehl 69)
OPTION_ZU_MODUS = {"An": "an", "24 Stunden aus": "aus_24h", "Aus": "aus"}
OPTIONEN = list(OPTION_ZU_MODUS)

_VORGABE = {"soll": "an", "bis": None}


def thema_vorgaben(box: str) -> str:
    return f"tobibox/{box}/vorgaben"


def thema_discovery(box: str) -> str:
    return f"homeassistant/select/tobibox_{box}/ladeschutz/config"


def discovery_nachricht(box: str) -> str:
    """Die Discovery der Auswahl ``select`` „Ladeschutz“ (``mqtt-v1.md`` 6.3): nur ``identifiers`` im Gerät, kein ``availability_topic``."""
    daten = {
        "name": "Ladeschutz",
        "unique_id": f"tobibox_{box}_ladeschutz",
        "has_entity_name": True,
        "options": OPTIONEN,
        "state_topic": thema_vorgaben(box),
        "value_template": (
            "{% if value_json.ladeschutz.soll == 'aus_bis' %}24 Stunden aus{% elif value_json.ladeschutz.soll == 'aus' %}Aus{% else %}An{% endif %}"
        ),
        "command_topic": f"tobibox/{box}/ui/ladeschutz",
        "device": {"identifiers": [f"tobibox_{box}"]},
    }
    return json.dumps(daten, ensure_ascii=False, separators=(",", ":"))


def _ganz(x: Any) -> bool:
    return isinstance(x, int) and not isinstance(x, bool)


def _eintrag_bereinigen(roh: Any) -> dict[str, Any] | None:
    """Ein Eintrag aus dem Store; ``None``, wenn er nicht brauchbar ist (dann gilt ``an``)."""
    ls = roh.get("ladeschutz") if isinstance(roh, dict) else None
    if not isinstance(ls, dict) or ls.get("soll") not in SOLL_WERTE:
        return None
    soll, bis = ls["soll"], ls.get("bis")
    if soll == "aus_bis" and not _ganz(bis):
        return None
    von = ls.get("geaendert_von")
    am = ls.get("geaendert_am")
    return {
        "ladeschutz": {
            "soll": soll,
            "bis": bis if soll == "aus_bis" else None,
            "geaendert_am": am if isinstance(am, str) else None,
            "geaendert_von": von if isinstance(von, str) else None,
        }
    }


class Vorgaben:
    """``hub.vorgaben``."""

    def __init__(self, hub: Hub) -> None:
        self.hub = hub
        self._store: Store[dict[str, Any]] = Store(hub.hass, STORAGE_VERSION, STORAGE_KEY)
        self.daten: dict[str, dict[str, Any]] = {}
        #: geplanter Rückfall je Box: ``(bis, Abmeldefunktion)``
        self._zeitgeber: dict[str, tuple[int, CALLBACK_TYPE]] = {}
        #: zuletzt (nach PUBACK) gesendeter Inhalt je Box, nur im Speicher
        self._gesendet: dict[str, str] = {}
        self._sperre = asyncio.Lock()
        #: geplanter einziger erneuter Versuch je Box (Abmeldefunktion)
        self._wiederholung: dict[str, CALLBACK_TYPE] = {}

    # --- Laden, Speichern, Planen -----------------------------------------------------------------------

    async def async_laden(self) -> None:
        roh = await self._store.async_load()
        self.daten = {}
        if isinstance(roh, dict):
            for box, e in roh.items():
                eintrag = _eintrag_bereinigen(e)
                if eintrag is not None:
                    self.daten[box] = eintrag
        # nach einem Neustart den Rückfall neu planen; liegt er zurück, gilt sofort ``an`` (Vertrag W, Nr. 69)
        geaendert = False
        for box in list(self.daten):
            ls = self.daten[box]["ladeschutz"]
            if ls["soll"] != "aus_bis":
                continue
            if ls["bis"] <= jetzt().timestamp():
                self.daten[box] = _neuer_eintrag("an", None, None)
                geaendert = True
                _LOGGER.info("Ladeschutz von %s: die 24 Stunden sind vorbei, das Soll ist wieder \"an\"", box)
            else:
                self._plane(box, ls["bis"])
        if geaendert:
            await self._speichern()

    async def _speichern(self) -> None:
        await self._store.async_save(self.daten)

    async def async_stop(self) -> None:
        for _bis, abmelden in self._zeitgeber.values():
            abmelden()
        self._zeitgeber.clear()
        for abmelden in self._wiederholung.values():
            abmelden()
        self._wiederholung.clear()

    def _plane(self, box: str, bis: int) -> None:
        self._abbrechen(box)

        async def faellig(_jetzt: datetime) -> None:
            await self._rueckfall(box, bis)

        self._zeitgeber[box] = (bis, async_track_point_in_time(self.hub.hass, faellig, datetime.fromtimestamp(bis, UTC)))

    def _abbrechen(self, box: str) -> None:
        alt = self._zeitgeber.pop(box, None)
        if alt is not None:
            alt[1]()

    # --- Lesen -----------------------------------------------------------------------------------------------

    def soll(self, box: str) -> dict[str, Any]:
        """``{"soll", "bis"}`` für ``boxen/list`` (``ladeschutz_soll``); ohne Eintrag ``an``."""
        e = self.daten.get(box)
        if e is None:
            return dict(_VORGABE)
        return {"soll": e["ladeschutz"]["soll"], "bis": e["ladeschutz"]["bis"]}

    def nachricht(self, box: str) -> str:
        """Der Inhalt von ``tobibox/<box>/vorgaben`` (``mqtt-v1.md`` 3.10): ``bis`` nur bei ``aus_bis``."""
        s = self.soll(box)
        ls: dict[str, Any] = {"soll": s["soll"]}
        if s["soll"] == "aus_bis":
            ls["bis"] = s["bis"]
        return json.dumps({"v": 1, "ladeschutz": ls}, separators=(",", ":"))

    # --- Schreiben ----------------------------------------------------------------------------------------------

    async def setze(self, box: str, modus: Any, nutzer_id: str | None) -> dict[str, Any]:
        """Befehl 69 und die Auswahl-Entität: stellt das Soll ein, plant den Rückfall, veröffentlicht, meldet ``boxen.geaendert``.

        Fehler: ``invalid_format`` (``modus`` ist keiner der drei Werte), ``box_unbekannt``. Gibt ``{"soll", "bis"}`` zurück."""
        if not isinstance(modus, str) or modus not in MODUS_ZU_SOLL:
            raise TobiboxFehler("invalid_format")
        if box not in self.hub.boxen:
            raise TobiboxFehler("box_unbekannt")
        soll = MODUS_ZU_SOLL[modus]
        bis = int(jetzt().timestamp()) + DAUER_24H_S if soll == "aus_bis" else None
        vorher = self.soll(box)
        # Idempotent: dieselbe Wahl (außer einer Wiederholung von ``aus_24h``) ändert nichts, auch nicht ``geaendert_am``
        if vorher != {"soll": soll, "bis": bis}:
            self.daten[box] = _neuer_eintrag(soll, bis, nutzer_id)
            if bis is not None:
                self._plane(box, bis)
            else:
                self._abbrechen(box)
            await self._speichern()
            self.hub.box_geaendert(box)
        await self.veroeffentliche(box)
        return self.soll(box)

    async def _rueckfall(self, box: str, bis: int) -> None:
        """Die 24 Stunden sind um: zurück auf ``an``. Kein Befehl, aber eine Änderung des Solls (Ereignis, Veröffentlichung)."""
        self._zeitgeber.pop(box, None)
        e = self.daten.get(box)
        if e is None or e["ladeschutz"]["soll"] != "aus_bis" or e["ladeschutz"]["bis"] != bis:
            return  # inzwischen anders gewählt
        self.daten[box] = _neuer_eintrag("an", None, None)
        await self._speichern()
        _LOGGER.info("Ladeschutz von %s: die 24 Stunden sind vorbei, das Soll ist wieder \"an\"", box)
        self.hub.box_geaendert(box)
        await self.veroeffentliche(box)

    # --- Veröffentlichen ----------------------------------------------------------------------------------------

    async def veroeffentliche(self, box: str, *, immer: bool = False, _wiederholt: bool = False) -> bool:
        """``tobibox/<box>/vorgaben`` (retained, QoS 1). Ohne ``immer`` nicht, wenn der Inhalt dem zuletzt gesendeten gleicht.
        ``True``, wenn der Inhalt (jetzt oder zuvor) bestätigt gesendet ist; sonst ``False``. Scheitert das Senden bei bestehender Verbindung
        (z. B. kein PUBACK), folgt nach ``WIEDERHOLUNG_S`` genau ein weiterer Versuch; danach holt es das nächste Verbinden/Start/die nächste Wahl nach."""
        async with self._sperre:
            inhalt = self.nachricht(box)
            if not immer and self._gesendet.get(box) == inhalt:
                return True
            if await self.hub.mqtt.veroeffentliche_vorgaben(box, thema_vorgaben(box), inhalt):
                self._gesendet[box] = inhalt
                self._wiederholung_abbrechen(box)
                return True
            self._gesendet.pop(box, None)
            if _wiederholt:
                self._wiederholung_abbrechen(box)
            elif self.hub.mqtt.ist_verbunden():
                self._wiederholung_planen(box)
            return False

    def _wiederholung_abbrechen(self, box: str) -> None:
        alt = self._wiederholung.pop(box, None)
        if alt is not None:
            alt()

    def _wiederholung_planen(self, box: str) -> None:
        self._wiederholung_abbrechen(box)

        @callback
        def faellig(_jetzt: datetime) -> None:
            self._wiederholung.pop(box, None)
            self.hub.hass.async_create_task(self.veroeffentliche(box, _wiederholt=True), f"tobibox_vorgaben_wiederholung_{box}")

        self._wiederholung[box] = async_call_later(self.hub.hass, WIEDERHOLUNG_S, faellig)

    async def nachholen(self) -> None:
        """Start der Integration und jedes Wiederverbinden: das Soll jeder bekannten Box immer senden, dazu die Discovery der Auswahl."""
        for box in self.hub.boxen:
            await self.veroeffentliche(box, immer=True)
            await self.hub.mqtt.veroeffentliche_vorgaben(box, thema_discovery(box), discovery_nachricht(box))

    # --- Auswahl-Entität (``ui/ladeschutz``) ----------------------------------------------------------------------

    async def ui(self, box: str, nutzlast: str) -> None:
        """Eine Wahl der Auswahl „Ladeschutz“: wirkt wie Befehl 69, ``geaendert_von`` ist ``None``. Unbekannte Nutzlast: ignorieren und warnen."""
        modus = OPTION_ZU_MODUS.get(nutzlast)
        if modus is None:
            _LOGGER.warning("Ladeschutz von %s: unbekannte Wahl %r ignoriert (erlaubt: %s)", box, nutzlast, ", ".join(OPTIONEN))
            return
        try:
            await self.setze(box, modus, None)
        except TobiboxFehler as err:
            _LOGGER.warning("Ladeschutz von %s: Wahl %r nicht übernommen (%s)", box, nutzlast, err.code)


def _neuer_eintrag(soll: str, bis: int | None, nutzer_id: str | None) -> dict[str, Any]:
    return {"ladeschutz": {"soll": soll, "bis": bis, "geaendert_am": iso(jetzt()), "geaendert_von": nutzer_id}}
