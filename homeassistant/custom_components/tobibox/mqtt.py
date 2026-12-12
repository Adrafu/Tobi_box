"""MQTT-Schicht der Integration (``docs/protocol/mqtt-v1.md``, HA-Seite).

* veröffentlicht ``tobibox/config`` (retained, QoS 1) und wartet auf den PUBACK,
* sendet Befehle auf ``tobibox/<box>/cmd`` (nicht retained) mit ``id``, ``erzeugt`` und ``ttl_s``,
* bestätigt Kennungen auf ``tobibox/<box>/unknown/<uid>/ack``,
* empfängt ``online``, ``status``, ``event``, ``unknown/<uid>``, ``ui/<objekt>`` und die Discovery-Namen,
* verarbeitet alles idempotent (doppelte Zustellung schadet nicht).
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from dataclasses import dataclass
from datetime import timedelta
from typing import TYPE_CHECKING, Any

from homeassistant.components import mqtt
from homeassistant.core import CALLBACK_TYPE, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.event import async_track_time_interval

from .const import (
    BOX_STILLE_OFFLINE_S,
    BOX_WAECHTER_INTERVALL_S,
    PUBACK_ZEITLIMIT_S,
    RE_UID,
    THEMA_AUSWAHL,
    THEMA_CONFIG,
    THEMA_HA_STATUS,
    VERTRAG_V,
)
from .fehler import TobiboxFehler
from .store import konfig_zu_mqtt
from .util import iso, jetzt, jetzt_iso, neue_uuid, parse_iso

if TYPE_CHECKING:
    from .hub import Hub

_LOGGER = logging.getLogger(__name__)

MAX_NACHRICHT = 64 * 1024


def _uhr() -> float:
    """Sekunden für die Frist des Wächters: die monotone Uhr (``time.monotonic``), unabhängig von Sprüngen der Wanduhr (NTP, Ruhezustand der VM; R11-2).
    Tests ersetzen diese Funktion (``tests/conftest.py``: unabhängig von ``freezer``; einzelne Tests mit ``monkeypatch.setattr``)."""
    return time.monotonic()


@dataclass
class BoxZustand:
    """Was HA über eine Box weiß."""

    box: str
    anzeigename: str | None = None
    online: bool | None = None
    status: dict[str, Any] | None = None
    status_empfangen_am: str | None = None
    #: zuletzt gemeldete Abweichung (damit ``abweichung`` nur bei einer Änderung kommt)
    abweichung_gemeldet: tuple | None = None
    lern_serie: str | None = None
    #: ``_uhr()`` (monoton) der letzten Nachricht der Box (B-067); ``None``: seit dem Start oder seit dem Abriss von HAs Broker-Verbindung nichts gehört
    zuletzt_gehoert: float | None = None
    #: ``online`` wurde vom Wächter auf ``False`` gesetzt (Stille), nicht von der Box oder vom Broker (``offline``)
    offline_wegen_stille: bool = False


def _json(payload: Any) -> dict[str, Any] | None:
    """Liest eine JSON-Nachricht der Box. ``None`` bei leerer, zu großer oder ungültiger Nachricht."""
    if payload in ("", b"", None):
        return None
    if isinstance(payload, bytes):
        try:
            payload = payload.decode("utf-8")
        except UnicodeDecodeError:
            return None
    if len(payload) > MAX_NACHRICHT:
        return None
    try:
        daten = json.loads(payload)
    except ValueError:
        return None
    return daten if isinstance(daten, dict) else None


def _version_ok(daten: dict[str, Any]) -> bool:
    """Ein Empfänger, der ein größeres ``v`` sieht als er kennt, verwirft die Nachricht (``mqtt-v1.md`` Abschnitt 8)."""
    v = daten.get("v", VERTRAG_V)
    return isinstance(v, int) and not isinstance(v, bool) and v <= VERTRAG_V


class MqttSchicht:
    """Verbindung der Integration zum Broker."""

    def __init__(self, hub: Hub) -> None:
        self.hub = hub
        self.hass = hub.hass
        self.boxen: dict[str, BoxZustand] = {b: BoxZustand(b) for b in hub.boxen}
        self._abmelden: list[CALLBACK_TYPE] = []
        self._pub_sperre = asyncio.Lock()
        self._status_gesehen = asyncio.Event()

    # --- Start und Ende --------------------------------------------------------------

    async def async_start(self) -> None:
        h = self.hass
        for thema, fn in (
            ("tobibox/+/online", self._on_online),
            ("tobibox/+/status", self._on_status),
            ("tobibox/+/event", self._on_event),
            ("tobibox/+/unknown/+", self._on_unknown),
            ("tobibox/+/ui/+", self._on_ui),
            ("homeassistant/+/+/+/config", self._on_discovery),
            (THEMA_HA_STATUS, self._on_ha_status),
            (THEMA_AUSWAHL, self._on_auswahl),  # CH-1: nur um zu erfahren, dass schon einmal eine Auswahl veröffentlicht wurde (zurückgehaltene Nachricht)
        ):
            self._abmelden.append(await mqtt.async_subscribe(h, thema, fn, 1))
        self._abmelden.append(async_dispatcher_connect(h, mqtt.MQTT_CONNECTION_STATE, self._on_verbindung))
        self._abmelden.append(async_track_time_interval(h, self._waechter, timedelta(seconds=BOX_WAECHTER_INTERVALL_S)))

    def async_stop(self) -> None:
        for fn in self._abmelden:
            fn()
        self._abmelden.clear()

    def ist_verbunden(self) -> bool:
        try:
            return mqtt.is_connected(self.hass)
        except Exception:
            return False

    @callback
    def _on_verbindung(self, verbunden: bool) -> None:
        if verbunden:
            self.hass.async_create_background_task(self.hub.nachholen(), "tobibox_nachholen")
            return
        # B-067: Ohne eigene Verbindung zum Broker weiß HA nichts über die Boxen („unbekannt“, nicht „offline“). Nach dem Wiederverbinden
        # kommt das retained ``online`` jeder Box neu; ein ``status`` oder ``online`` danach setzt den Stand wieder.
        for z in self.boxen.values():
            z.zuletzt_gehoert = None
            self._setze_online(z, None)

    def _setze_online(self, z: BoxZustand, online: bool | None, zeit_s: int | None = None) -> None:
        """Einziger Weg, ``BoxZustand.online`` zu ändern: Technik-Zeile bei echtem Wechsel (Zeit ``zeit_s``, sonst jetzt), dann das Ereignis ``boxen``/``geaendert``."""
        if z.online == online:
            return
        if online is not None and self.hub.gehoert.verfuegbar:  # der erste Stand nach dem Start von HA wird nur verglichen
            zeilen = self.hub.gehoert.technik.online(z.online, online, int(jetzt().timestamp()) if zeit_s is None else zeit_s)
            if zeilen:
                self.hass.async_create_task(self.hub.gehoert.technik_schreibe(z.box, zeilen))
        z.online = online
        z.offline_wegen_stille = False
        self.hub.box_geaendert(z.box)

    @callback
    def _waechter(self, _jetzt: Any = None) -> None:
        """B-067: Eine Box, von der länger als ``BOX_STILLE_OFFLINE_S`` nichts kam, gilt als offline, auch wenn der Last Will ausblieb
        (Broker-Neustart, halb offene Verbindung). Meldet sich die Box wieder, gilt sie wieder als online (``_lebenszeichen``, ``_on_online``).
        Geloggt wird nur der Wechsel (einmal), danach ist ``online`` ``False`` und der Wächter lässt die Box in Ruhe."""
        jetzt_m = _uhr()
        for z in self.boxen.values():
            if z.online is not True or z.zuletzt_gehoert is None:
                continue
            still = jetzt_m - z.zuletzt_gehoert
            if still > BOX_STILLE_OFFLINE_S:
                _LOGGER.info("Box %s seit %d s ohne Nachricht, gilt als offline", z.box, int(still))
                # R11-6: die Zeile „offline“ trägt die Zeit der letzten Nachricht (jetzt minus die monoton gemessene Stille), nicht die der Entdeckung
                self._setze_online(z, False, int(jetzt().timestamp() - still))
                z.offline_wegen_stille = True

    @callback
    def _on_ha_status(self, msg: Any) -> None:
        if str(msg.payload).strip() == "online":
            self.hass.async_create_background_task(self.hub.nachholen(), "tobibox_nachholen")

    # --- Senden ----------------------------------------------------------------------------

    async def _sende(self, thema: str, payload: str, retain: bool) -> bool:
        """Veröffentlicht mit QoS 1 und wartet auf den PUBACK. ``False`` ohne Verbindung oder bei Zeitüberschreitung."""
        if not self.ist_verbunden():
            return False
        try:
            async with asyncio.timeout(PUBACK_ZEITLIMIT_S):
                await mqtt.async_publish(self.hass, thema, payload, 1, retain)
        except (TimeoutError, HomeAssistantError, OSError) as err:
            _LOGGER.warning("Veröffentlichen auf %s fehlgeschlagen: %s", thema, err)
            return False
        return True

    async def veroeffentliche_konfig(self) -> bool:
        """``tobibox/config`` (retained, QoS 1). ``True`` erst nach dem PUBACK.

        Veröffentlicht wird nur im Zustand ``ok`` (Vertrag W, 13.3). Vermerkt den Stand im Speicher."""
        store = self.hub.store
        async with self._pub_sperre:
            if store.zustand != "ok" or store.konfig is None:
                return False
            konfig = store.konfig
            payload = json.dumps(konfig_zu_mqtt(konfig), ensure_ascii=False, separators=(",", ":"))
            ok = await self._sende(THEMA_CONFIG, payload, True)
            if ok:
                store.veroeffentlicht_stand = [konfig["liste_id"], konfig["revision"]]
                store.speichern_verzoegert(1.0)
            return ok

    async def veroeffentliche_auswahl(self, payload: str) -> bool:
        """``tobibox/auswahl`` (retained, QoS 1, ``mqtt-v1.md`` 3.9). ``True`` erst nach dem PUBACK; den Inhalt baut ``auswahl.py`` (höchstens 256 KiB)."""
        async with self._pub_sperre:
            return await self._sende(THEMA_AUSWAHL, payload, True)

    async def veroeffentliche_vorgaben(self, box: str, thema: str, payload: str) -> bool:
        """Retained, QoS 1, mit PUBACK: ``tobibox/<box>/vorgaben`` (3.10) und die Discovery der Auswahl „Ladeschutz“ (6.3), beide von ``vorgaben.py``."""
        async with self._pub_sperre:
            return await self._sende(thema, payload, True)

    async def sende_befehl(self, box: str, befehl: str, ttl_s: int, daten: dict[str, Any] | None = None) -> str:
        """Befehl an genau eine Box, nicht retained, mit Ablaufzeit (``mqtt-v1.md`` 3.7). Gibt die ``id`` zurück."""
        if box not in self.boxen:
            raise TobiboxFehler("box_unbekannt")
        if not self.ist_verbunden():
            raise TobiboxFehler("mqtt_nicht_verbunden")
        befehl_id = neue_uuid()
        nachricht = {
            "v": VERTRAG_V,
            "id": befehl_id,
            "befehl": befehl,
            "erzeugt": jetzt_iso(),
            "ttl_s": ttl_s,
            "daten": daten or {},
        }
        ok = await self._sende(f"tobibox/{box}/cmd", json.dumps(nachricht, ensure_ascii=False), False)
        if not ok:
            raise TobiboxFehler("mqtt_nicht_verbunden")
        return befehl_id

    async def sende_ack(self, box: str, uid: str, zuletzt: str, art: str, grund: str) -> bool:
        nachricht = {"v": VERTRAG_V, "ts": jetzt_iso(), "zuletzt": zuletzt, "art": art, "grund": grund}
        return await self._sende(f"tobibox/{box}/unknown/{uid}/ack", json.dumps(nachricht), False)

    # --- Empfangen -----------------------------------------------------------------------------

    @staticmethod
    def _box_aus_thema(thema: str) -> str:
        return thema.split("/")[1]

    def _box(self, thema: str) -> BoxZustand | None:
        zustand = self.boxen.get(self._box_aus_thema(thema))
        if zustand is None:
            _LOGGER.debug("Nachricht einer unbekannten Box ignoriert: %s", thema)
        return zustand

    def _lebenszeichen(self, z: BoxZustand, msg: Any, belebt: bool = False) -> None:
        """Merkt die Zeit der Nachricht (B-067). Eine gespeicherte (retained) Nachricht, die der Broker beim Abonnieren zustellt, ist kein
        Lebenszeichen: sie kann Tage alt sein. ``belebt``: ein neuer ``status`` setzt eine Box wieder auf online, die HA nur wegen Stille (Wächter)
        oder wegen fehlender Verbindung („unbekannt“) nicht als online führt. Ein ausdrückliches ``offline`` (Will der Box oder des Brokers) hebt nur
        das Thema ``online`` wieder auf. ``event``, ``unknown`` und ``ui`` stempeln nur die Zeit."""
        if getattr(msg, "retain", False):
            return
        z.zuletzt_gehoert = _uhr()
        if belebt and (z.online is None or z.offline_wegen_stille):
            self._setze_online(z, True)

    @callback
    def _on_auswahl(self, msg: Any) -> None:
        # die Nachricht kann bis 256 KiB groß sein (mehr als ``MAX_NACHRICHT``): nur ``revision`` interessiert
        try:
            daten = json.loads(msg.payload)
        except (TypeError, ValueError):
            return
        rev = daten.get("revision") if isinstance(daten, dict) else None
        if isinstance(rev, int) and not isinstance(rev, bool):
            self.hub.auswahl.vorgeschichte_melden(rev)

    @callback
    def _on_online(self, msg: Any) -> None:
        z = self._box(msg.topic)
        if z is None:
            return
        text = str(msg.payload).strip()
        if text not in ("online", "offline"):
            return
        online = text == "online"
        if online:
            # auch das gespeicherte ``online`` beim Start von HA beginnt die Frist: kommt danach nichts, setzt der Wächter die Box auf offline
            z.zuletzt_gehoert = _uhr()
        self._setze_online(z, online)

    def konfig_stand_von(self, z: BoxZustand) -> str:
        """``status.konfig`` gegen den Stand in HA (Vertrag W, 3.7)."""
        k = (z.status or {}).get("konfig") if z.status else None
        ha = self.hub.store.konfig
        if not isinstance(k, dict) or ha is None or self.hub.store.zustand == "leer_neu":
            return "unbekannt"
        liste, rev = k.get("liste_id"), k.get("revision")
        if not isinstance(rev, int):
            return "unbekannt"
        if liste == ha["liste_id"]:
            if rev == ha["revision"]:
                return "aktuell"
            return "voraus" if rev > ha["revision"] else "veraltet"
        return "veraltet"

    @staticmethod
    def _empfangszeit(msg: Any, daten: dict) -> str | None:
        """B-233: „zuletzt gesehen“. Eine frische Nachricht trägt die Zeit des Empfangs. Eine gespeicherte (retained) Nachricht, die der Broker
        beim Abonnieren zustellt (nach dem Neustart von HA), kann Stunden alt sein: dort gilt ihr ``ts`` (Wanduhr der Box), wenn es lesbar ist
        und nicht in der Zukunft liegt; sonst ``None`` (lieber keine Zeit als eine falsche)."""
        if not getattr(msg, "retain", False):
            return jetzt_iso()
        t = parse_iso(daten.get("ts"))
        if t is None or t > jetzt() + timedelta(seconds=60):
            return None
        return iso(t)

    @callback
    def _on_status(self, msg: Any) -> None:
        z = self._box(msg.topic)
        daten = _json(msg.payload)
        if z is None or daten is None or not _version_ok(daten):
            return
        z.status = daten
        z.status_empfangen_am = self._empfangszeit(msg, daten)
        self._lebenszeichen(z, msg, belebt=True)
        stand = daten.get("auswahl")
        if isinstance(stand, dict) and isinstance(stand.get("revision"), int) and not isinstance(stand["revision"], bool):
            self.hub.auswahl.vorgeschichte_melden(stand["revision"])  # CH-1: eine Box hat schon eine Auswahl umgesetzt
        self._status_gesehen.set()
        self.hub.update.status_gesehen(z.box, daten)  # Box-Update: gescheiterte Version merken (vor ``box_geaendert``: das Ereignis trägt den Merker)
        self.hub.box_geaendert(z.box)
        self.pruefe_abweichung(z)
        self.hub.lernmodus.on_status(z.box, daten)
        self._gehoert_status(z, daten)
        self.hub.boxkopie.status_gesehen()  # Schneller Start: meldet jetzt mindestens eine Box ``boxkopie``? (R6)

    def boxen_mit(self, faehigkeit: str) -> list[str]:
        """Die Boxen, deren letzter ``status`` die Fähigkeit in ``box_faehig`` meldet (``mqtt-v1.md`` 3.3; unbekannte Werte und andere Typen zählen nicht)."""
        aus: list[str] = []
        for name, z in self.boxen.items():
            faehig = (z.status or {}).get("box_faehig") if z.status else None
            if isinstance(faehig, list) and faehigkeit in faehig:
                aus.append(name)
        return aus

    def _gehoert_status(self, z: BoxZustand, daten: dict[str, Any]) -> None:
        """Stufe B: Handshake (``mqtt-v1.md``, 4.5, Punkt 1) und Technik-Zeilen (``data-model.md``, 12.1)."""
        gehoert = self.hub.gehoert
        if not gehoert.verfuegbar:
            return
        faehig = daten.get("box_faehig")
        if daten.get("gehoert_wartet") is True and isinstance(faehig, list) and "gehoert" in faehig:
            # HA antwortet auf **jeden** solchen ``status`` (auch einen alten retained) mit einer Quittung mit leerer Liste
            self.hass.async_create_task(gehoert.handshake(z.box), "tobibox_gehoert_handshake")
        zeilen = gehoert.technik.status(z.box, daten, int(jetzt().timestamp()))
        if zeilen:
            self.hass.async_create_task(gehoert.technik_schreibe(z.box, zeilen))

    def pruefe_abweichung(self, z: BoxZustand) -> None:
        """Eine Box mit neuerem Stand als HA meldet das Ereignis ``konfig`` ``abweichung`` (Vertrag W, 13.4)."""
        if self.konfig_stand_von(z) != "voraus" or self.hub.store.konfig is None:
            z.abweichung_gemeldet = None if self.konfig_stand_von(z) != "voraus" else z.abweichung_gemeldet
            return
        k = z.status["konfig"]  # type: ignore[index]
        schluessel = ("voraus", k["liste_id"], k["revision"], self.hub.store.konfig["revision"])
        if z.abweichung_gemeldet == schluessel:
            return
        z.abweichung_gemeldet = schluessel
        self.hub.emit(
            "konfig",
            "abweichung",
            {
                "box": z.box,
                "grund": "voraus",
                "box_liste_id": k["liste_id"],
                "box_revision": k["revision"],
                "ha_revision": self.hub.store.konfig["revision"],
            },
        )

    @callback
    def _on_event(self, msg: Any) -> None:
        z = self._box(msg.topic)
        daten = _json(msg.payload)
        if z is None or daten is None or not _version_ok(daten):
            return
        self._lebenszeichen(z, msg)
        eid, art, ts = daten.get("id"), daten.get("art"), daten.get("ts")
        if not isinstance(eid, str) or not isinstance(art, str):
            return
        inhalt = daten.get("daten") if isinstance(daten.get("daten"), dict) else {}
        if art == "gespielt":
            # Stufe B: wird **vor** der Liste der Meldungen abgenommen und erscheint dort nie (``mqtt-v1.md``, 3.4). Doppelte Zustellung: Schlüssel (Quelle, Sitzung)
            self.hass.async_create_task(self.hub.gehoert.nimm_box_auf(z.box, inhalt, int(jetzt().timestamp())), "tobibox_gehoert_aufnahme")
            return
        ereignis = {
            "id": eid,
            "ts": ts if isinstance(ts, str) else jetzt_iso(),
            "art": art,
            "daten": inhalt,
            "text": self._ereignis_text(z, art, inhalt),
        }
        if not self.hub.store.box_ereignis_hinzu(z.box, ereignis):
            return  # doppelte Zustellung: dieselbe ``id`` wird nur einmal ausgewertet
        self.hub.emit("boxen", "ereignis", {"box": z.box, "ereignis": ereignis})
        if art == "fehler" and self.hub.gehoert.verfuegbar:
            zeit_ok = (z.status or {}).get("zeit_ok") is True
            ts = parse_iso(ts) if zeit_ok else None
            zeit_s = int(ts.timestamp()) if ts is not None else int(jetzt().timestamp())
            self.hass.async_create_task(self.hub.gehoert.technik_schreibe(z.box, self.hub.gehoert.technik.fehler(inhalt, zeit_s)))
        if art == "liste_abgelehnt":
            self._liste_abgelehnt(z, inhalt)
        elif art == "befehl_abgelehnt":
            self._befehl_abgelehnt(z, eid, inhalt)

    def _ereignis_text(self, z: BoxZustand, art: str, d: dict[str, Any]) -> str:
        t = self.hub.t
        name = self.hub.box_anzeige(z.box)  # wie die Überschrift der Seite (B-235), nie der interne Box-Name
        if art == "liste_abgelehnt":
            return t(
                "ereignis_liste_abgelehnt",
                box=name,
                revision=d.get("revision", "?"),
                grund=t(f"grund_{d.get('grund')}") if d.get("grund") else "?",
            )
        if art == "befehl_abgelehnt":
            return self._befehl_text(z, d)
        if art == "auswahl_abgelehnt":  # seit 01.12. (Auswahl je Box, ``mqtt-v1.md`` 3.4)
            return t(
                "ereignis_auswahl_abgelehnt",
                box=name,
                revision=d.get("revision", "?"),
                grund=t(f"grund_{d.get('grund')}") if d.get("grund") else "?",
            )
        if art == "fehler" and d.get("baustein") == "update" and d.get("code") == "wachter_ausgefallen":  # CU1-1 (11.12.): eigener Text, nicht der der Box
            return t("ereignis_update_wachter_ausgefallen", box=name)
        if art == "fehler":
            return t("ereignis_fehler", box=name, baustein=self._lesbar("wort_baustein_", d.get("baustein"), klammer=True), text=d.get("text", ""))
        return t("ereignis_unbekannt", box=name, art=art)

    def _lesbar(self, vorsatz: str, wort: Any, klammer: bool = False) -> str:
        """Das lesbare Wort zu einem Befehls- oder Baustein-Wort der Box; unbekannte bleiben, wie sie sind (``klammer``: dann in Klammern)."""
        wort = wort if isinstance(wort, str) and wort else "?"
        key = vorsatz + wort
        text = self.hub.texte.get(key)
        if text is not None:
            return text
        return f"({wort})" if klammer else wort

    def _befehl_text(self, z: BoxZustand, d: dict[str, Any]) -> str:
        t = self.hub.t
        name = self.hub.box_anzeige(z.box)
        befehl = self._lesbar("wort_befehl_", d.get("befehl"))
        if d.get("grund") == "zeit_unsicher":
            return t(
                "ereignis_befehl_zeit_unsicher",
                box=name,
                befehl=befehl,
                zeitquelle=(z.status or {}).get("zeitquelle", "unbekannt"),
            )
        return t("ereignis_befehl_bedingung", box=name, befehl=befehl, detail=d.get("detail") or "")

    def _liste_abgelehnt(self, z: BoxZustand, d: dict[str, Any]) -> None:
        ha = self.hub.store.konfig
        if d.get("grund") == "revision_zu_niedrig" and ha is not None:
            self.hub.emit(
                "konfig",
                "abweichung",
                {
                    "box": z.box,
                    "grund": "revision_zu_niedrig",
                    "box_liste_id": d.get("gespeichert_liste_id"),
                    "box_revision": d.get("gespeichert_revision"),
                    "ha_revision": ha["revision"],
                },
            )

    def _befehl_abgelehnt(self, z: BoxZustand, eid: str, d: dict[str, Any]) -> None:
        self.hub.benachrichtige(
            f"tobibox_befehl_{eid}", "benachrichtigung_befehl_abgelehnt_titel", None, text=self._befehl_text(z, d)
        )
        if d.get("befehl") == "lernen":
            self.hub.lernmodus.on_befehl_abgelehnt(z.box, d.get("befehl_id"), d.get("grund"))

    @callback
    def _on_unknown(self, msg: Any) -> None:
        parts = msg.topic.split("/")
        z = self._box(msg.topic)
        daten = _json(msg.payload)  # eine leere Nachricht (Löschen durch die Box) ist keine Meldung
        if z is None or daten is None or not _version_ok(daten) or len(parts) != 4:
            return
        self._lebenszeichen(z, msg)
        uid = parts[3]
        if not RE_UID.match(uid) or daten.get("uid") != uid:
            return
        zuletzt, art = daten.get("zuletzt"), daten.get("art")
        if not isinstance(zuletzt, str) or art not in ("unbekannt", "gelernt") or not isinstance(daten.get("anzahl"), int):
            return
        if not isinstance(daten.get("zuerst"), str):
            return
        self.hass.async_create_task(self.hub.neue_kennung(z.box, uid, daten))

    @callback
    def _on_ui(self, msg: Any) -> None:
        z = self._box(msg.topic)
        if z is None:
            return
        self._lebenszeichen(z, msg)
        objekt = msg.topic.split("/")[3]
        text = str(msg.payload).strip()
        if objekt == "lern_serie":
            z.lern_serie = text
            return
        if objekt == "ladeschutz":  # seit 02.12.: wirkt wie Befehl 69; genaue Nutzlast (nicht gekürzt), unbekannte warnt ``vorgaben.ui``
            self.hass.async_create_task(self.hub.vorgaben.ui(z.box, str(msg.payload)))
            return
        if text != "PRESS":
            return
        if objekt == "sync":
            self.hass.async_create_task(self.hub.ui_sync(z.box))
        elif objekt == "update":
            self.hass.async_create_task(self.hub.ui_update(z.box))
        elif objekt == "lernen_abbrechen":
            self.hass.async_create_task(self.hub.ui_lernen_abbrechen(z.box))

    @callback
    def _on_discovery(self, msg: Any) -> None:
        """Der Gerätename aus der Discovery der Box (``Tobi Box <anzeigename>``)."""
        parts = msg.topic.split("/")
        if len(parts) != 5 or not parts[2].startswith("tobibox_"):
            return
        box = parts[2][len("tobibox_") :]
        z = self.boxen.get(box)
        daten = _json(msg.payload)
        if z is None or daten is None:
            return
        name = (daten.get("device") or {}).get("name")
        if isinstance(name, str) and name:
            neu = name.removeprefix("Tobi Box ").strip() or None
            if neu != z.anzeigename:
                z.anzeigename = neu
                self.hub.box_geaendert(box)
