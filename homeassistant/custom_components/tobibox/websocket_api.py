"""WebSocket-Befehle zwischen Seite und HA-Backend (Vertrag W, Abschnitt 3).

Reihenfolge der Dekoratoren wie in HA-Core: ``require_admin`` außen, dann ``websocket_command``, innen
``async_response``. Die Befehle rufen nur Funktionen des ``Hub``; Fehler (``TobiboxFehler``) werden zu
``connection.send_error(id, code, Klartext)``.

Rechte (Vertrag W, 2.1): ``befehl(..., recht="lesen" | "alltag" | "admin")``. ``lesen`` und ``alltag`` haben keinen
Dekorator (jeder angemeldete Benutzer); für Nicht-Administratoren prüfen die Zusatzregeln aus 2.4 im Befehl bzw. im
``Hub`` (``Nutzer`` wird durchgereicht). ``admin`` hat ``require_admin``.
"""

from __future__ import annotations

import logging
import math
from collections.abc import Awaitable, Callable
from typing import Any

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback

from . import audio
from .const import (
    ARTEN,
    DOMAIN,
    EREIGNIS_THEMEN,
    FILTER_WERTE,
    FILTER_WERTE_SERIEN,
    FOLGEN_LIMIT_MAX,
    FOLGEN_LIMIT_VORGABE,
    FAVORITEN_JE_MINUTE,
    FOLGEN_SORTIERUNGEN,
    GEHOERT_LIMIT_MAX,
    GEHOERT_ZULETZT_LIMIT_VORGABE,
    GEHOERT_ZULETZT_LIMIT_MAX,
    HOERSTELLE_LISTE_LIMIT_MAX,
    HOERSTELLE_LISTE_LIMIT_VORGABE,
    HOERSTELLE_SCHREIBEN_JE_MINUTE,
    KONFIG_STAENDE_ANZAHL,
    NUR_ADMIN_THEMEN,
    RE_ANFRAGE_ID,
    SERIEN_LIMIT_MAX,
    SERIEN_SORTIERUNGEN,
    SUCHTEXT_MAX,
    SUCHTEXT_MIN,
)
from .fehler import TobiboxFehler
from .gehoert_abfrage import NACH_WERTE, SORTIERUNGEN, ZEITRAEUME
from .gehoert_export import signierter_export_pfad
from .hub import FEHLT, Hub
from .schutz import MINUTE_S, Nutzer

try:  # HA 2026.10 und neuer: ``probatio``; ältere Versionen: ``voluptuous``
    import probatio as vol
except ImportError:  # pragma: no cover
    import voluptuous as vol

_LOGGER = logging.getLogger(__name__)

_HANDLER: list[Callable[..., Any]] = []

#: die drei Stufen aus Vertrag W, 2.1
RECHTE = ("lesen", "alltag", "admin")
#: Befehlsname -> Recht (für Tests und die Übersicht)
BEFEHL_RECHTE: dict[str, str] = {}


# --------------------------------------------------------------------------
# Schema-Bausteine (strikt: ``bool`` ist keine Zahl, ``bestaetigt`` muss ``true`` sein)
# --------------------------------------------------------------------------


def _ganz(lo: int, hi: int) -> Callable[[Any], int]:
    def pruefe(x: Any) -> int:
        if not isinstance(x, int) or isinstance(x, bool) or not lo <= x <= hi:
            raise vol.Invalid(f"ganze Zahl von {lo} bis {hi} erwartet")
        return x

    return pruefe


def _wahr(x: Any) -> bool:
    if x is not True:
        raise vol.Invalid("muss true sein")
    return True


def _text(x: Any) -> str:
    if not isinstance(x, str):
        raise vol.Invalid("Text erwartet")
    return x


def _wahrheit(x: Any) -> bool:
    if not isinstance(x, bool):
        raise vol.Invalid("true oder false erwartet")
    return x


def _objekt(x: Any) -> dict:
    if not isinstance(x, dict):
        raise vol.Invalid("Objekt erwartet")
    return x


def _beliebig(x: Any) -> Any:
    """Lässt jeden Wert durch: Die Prüfung der Einstellungen macht ``store.pruefe_*`` (Fehler ``einstellung_ungueltig`` mit Pfad)."""
    return x


def _suchtext(x: Any) -> str:
    """Suchtext: 2 bis 100 Zeichen (ohne Leerraum am Rand; Vertrag W, 14.2)."""
    if not isinstance(x, str) or not SUCHTEXT_MIN <= len(x.strip()) <= SUCHTEXT_MAX:
        raise vol.Invalid(f"Text mit {SUCHTEXT_MIN} bis {SUCHTEXT_MAX} Zeichen erwartet")
    return x


#: Eingaben der Bibliothek (Fähigkeit ``bibliothek``): gleiche Namen bei ``serien/list`` und ``folgen/list``
ART = {vol.Optional("art"): vol.In(ARTEN)}
SUCHE = {vol.Optional("text"): _suchtext}
FILTER = {vol.Optional("filter"): vol.All([vol.In(FILTER_WERTE)])}
#: ``serien/list`` kennt dazu ``online_vorschlag`` (nur Administratoren: sonst ``unauthorized``, 14.2); ``folgen/list`` nicht
FILTER_SERIEN = {vol.Optional("filter"): vol.All([vol.In(FILTER_WERTE_SERIEN)])}
OFFSET = {vol.Optional("offset"): _ganz(0, 10_000_000)}


def _alter_oder_ohne(x: Any) -> Any:
    """Altersfilter von ``serien/list`` (Fähigkeit ``alter``): ganze Zahl 0 bis 18 oder genau ``"ohne"``."""
    return x if x == "ohne" and isinstance(x, str) else _ganz(0, 18)(x)


def _alter_oder_null(x: Any) -> int | None:
    """``alter_hand`` von Nr. 66: ganze Zahl 0 bis 18 oder ``null`` (löscht das Alter von Hand)."""
    return None if x is None else _ganz(0, 18)(x)


ANFRAGE_ID = {vol.Optional("anfrage_id"): vol.All(_text, vol.Match(RE_ANFRAGE_ID.pattern))}
SERIE_ID = {vol.Required("serie_id"): _text}
STAND = {vol.Optional("stand"): _text}
LISTE_TEXT = vol.All([_text])


def _hub(hass: HomeAssistant) -> Hub:
    hub = hass.data.get(DOMAIN)
    if hub is None:
        raise TobiboxFehler("unknown_error")
    return hub


def befehl(
    name: str,
    schema: dict[Any, Any] | None = None,
    *,
    recht: str,
):
    """Meldet einen Befehl ``tobibox/<name>`` an. Die Funktion bekommt ``(hub, connection, msg)`` und gibt das Ergebnis zurück.

    ``recht`` ist Pflicht (Tabelle 2.1 des Vertrags): ``lesen``, ``alltag`` oder ``admin``."""
    if recht not in RECHTE:
        raise ValueError(f"unbekanntes Recht {recht!r} für {name}")

    def deko(func: Callable[[Hub, Any, dict[str, Any]], Awaitable[Any]]):
        @websocket_api.async_response
        async def handler(hass: HomeAssistant, connection: Any, msg: dict[str, Any]) -> None:
            try:
                hub = _hub(hass)
                ergebnis = await func(hub, connection, msg)
            except TobiboxFehler as err:
                try:
                    text = _hub(hass).fehler_text(err)
                except TobiboxFehler:
                    text = err.code
                connection.send_error(msg["id"], err.code, text)
                return
            connection.send_result(msg["id"], ergebnis)

        handler.__name__ = f"ws_{name.replace('/', '_')}"
        schema_voll = {vol.Required("type"): f"tobibox/{name}", **(schema or {})}
        gesamt = websocket_api.websocket_command(schema_voll)(handler)
        if recht == "admin":
            gesamt = websocket_api.require_admin(gesamt)
        BEFEHL_RECHTE[name] = recht
        _HANDLER.append(gesamt)
        return gesamt

    return deko


def _nutzer(connection: Any) -> Nutzer:
    return Nutzer.aus_verbindung(connection)


def _nutzer_id(connection: Any) -> str:
    """Die Benutzerkennung **aus der Verbindung** (Vertrag W, 2.1, Hörstelle); ohne Benutzer kein Zugriff."""
    nutzer_id = _nutzer(connection).id
    if not nutzer_id:
        raise TobiboxFehler("unauthorized")
    return nutzer_id


def _felder(msg: dict[str, Any], *ohne: str) -> dict[str, Any]:
    """Die Eingabefelder ohne ``id`` und ``type`` (für den Fingerabdruck der ``anfrage_id``)."""
    return {k: v for k, v in msg.items() if k not in ("id", "type", "anfrage_id", *ohne)}


# --------------------------------------------------------------------------
# 1 und 2: hello, subscribe
# --------------------------------------------------------------------------


@befehl("hello", {vol.Required("v"): _ganz(0, 1_000_000)}, recht="lesen")
async def ws_hello(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    return hub.hello(msg["v"], bool(connection.user and connection.user.is_admin))


@websocket_api.websocket_command(
    {
        vol.Required("type"): "tobibox/subscribe",
        vol.Optional("themen"): vol.All([vol.In(EREIGNIS_THEMEN)]),
    }
)
@callback
def ws_subscribe(hass: HomeAssistant, connection: Any, msg: dict[str, Any]) -> None:
    from .hub import Abo

    try:
        hub = _hub(hass)
    except TobiboxFehler:
        connection.send_error(msg["id"], "unknown_error", "Tobi Box ist nicht geladen")
        return
    ist_admin = bool(connection.user and connection.user.is_admin)
    # Vorgabe: alle Themen, die das Backend zusagt (``gehoert`` nur mit offener Datenbank, ``favoriten`` immer)
    genannt = msg.get("themen")
    themen = set(genannt) if genannt else {t for t in EREIGNIS_THEMEN if t != "gehoert" or hub.gehoert.verfuegbar}
    if not ist_admin:
        themen -= NUR_ADMIN_THEMEN  # erst auflösen, dann streichen (Vertrag W, 4.11): ``["online"]`` wird leer, nicht „alle“; kein Fehler, kein Snapshot
    abo = Abo(connection, msg["id"], themen, connection.user.id if connection.user else None, ist_admin=ist_admin)
    entfernen = hub.abo_hinzu(abo)
    connection.subscriptions[msg["id"]] = entfernen
    connection.send_result(msg["id"])
    for thema in EREIGNIS_THEMEN:
        if thema in themen:
            hub._sende(abo, thema, "snapshot", hub.snapshot(thema))


_HANDLER.append(ws_subscribe)


# --------------------------------------------------------------------------
# 3 bis 9: Serien und Folgen
# --------------------------------------------------------------------------


@befehl(
    "serien/list",
    {
        **ART,
        **SUCHE,
        vol.Optional("auch_folgen"): _wahrheit,
        **FILTER_SERIEN,
        vol.Optional("sortierung"): vol.In(SERIEN_SORTIERUNGEN),
        vol.Optional("limit"): _ganz(1, SERIEN_LIMIT_MAX),
        **OFFSET,
        vol.Optional("alter"): _alter_oder_ohne,
    },
    recht="lesen",
)
async def ws_serien_list(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    return await hub.medien.serien_liste(
        art=msg.get("art"),
        text=msg.get("text"),
        auch_folgen=msg.get("auch_folgen", False),
        filter_=msg.get("filter"),
        sortierung=msg.get("sortierung", "name"),
        limit=msg.get("limit"),
        offset=msg.get("offset", 0),
        nutzer_id=_nutzer(connection).id,
        ist_admin=_nutzer(connection).ist_admin,
        alter=msg.get("alter"),
    )


@befehl("serie/get", {**SERIE_ID}, recht="lesen")
async def ws_serie_get(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    nutzer = _nutzer(connection)
    return await hub.medien.serie_holen(msg["serie_id"], nutzer.id, nutzer.ist_admin)


@befehl("serie/create", {vol.Required("name"): _text, vol.Optional("typ"): vol.In(["normal"]), **ANFRAGE_ID}, recht="admin")
async def ws_serie_create(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    async def tu() -> Any:
        return {"serie": await hub.medien.serie_anlegen(msg["name"], msg.get("typ", "normal"))}

    return await hub.mit_anfrage_id(msg.get("anfrage_id"), "serie/create", _felder(msg), tu)


@befehl("serie/rename", {**SERIE_ID, vol.Required("name"): _text}, recht="alltag")
async def ws_serie_rename(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    return {"serie": await hub.medien.serie_umbenennen(msg["serie_id"], msg["name"])}


@befehl("folgen/order", {**SERIE_ID, vol.Required("folgen"): LISTE_TEXT, **STAND}, recht="admin")
async def ws_folgen_order(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    return {"serie": await hub.medien.folgen_ordnen(msg["serie_id"], msg["folgen"], msg.get("stand"))}


@befehl(
    "folge/delete",
    {**SERIE_ID, vol.Required("folge"): _text, vol.Optional("tobies_bestaetigt"): _wahrheit, **STAND},
    recht="alltag",
)
async def ws_folge_delete(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    return await hub.medien.folge_loeschen(
        msg["serie_id"], msg["folge"], msg.get("tobies_bestaetigt", False), msg.get("stand"), _nutzer(connection)
    )


@befehl("medien/pruefen", recht="alltag")
async def ws_medien_pruefen(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    await hub.medien._medien_erreichbar()
    gestartet, laeuft = hub.medien.pruefung_starten()
    return {"gestartet": gestartet, "laeuft_bereits": laeuft}


# --------------------------------------------------------------------------
# 37 und 38: Bibliothek (Fähigkeit ``bibliothek``, Vertrag W, 3.12 und 14.2)
# --------------------------------------------------------------------------


@befehl(
    "folgen/list",
    {
        **ART,
        **SUCHE,
        **FILTER,
        vol.Optional("sortierung"): vol.In(FOLGEN_SORTIERUNGEN),
        vol.Optional("limit"): _ganz(1, FOLGEN_LIMIT_MAX),
        **OFFSET,
    },
    recht="lesen",
)
async def ws_folgen_list(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    return await hub.medien.folgen_liste(
        art=msg.get("art"),
        text=msg.get("text"),
        filter_=msg.get("filter"),
        sortierung=msg.get("sortierung", "titel"),
        limit=msg.get("limit", FOLGEN_LIMIT_VORGABE),
        offset=msg.get("offset", 0),
    )


@befehl("serie/art_setzen", {**SERIE_ID, vol.Required("art"): vol.In(ARTEN)}, recht="alltag")
async def ws_serie_art_setzen(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    return {"serie": await hub.medien.serie_art_setzen(msg["serie_id"], msg["art"])}


@befehl("serie/alter_setzen", {**SERIE_ID, vol.Required("alter_hand"): _alter_oder_null}, recht="alltag")
async def ws_serie_alter_setzen(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    """Nr. 66 (Fähigkeit ``alter``, Altersfilter): Alter von Hand setzen oder mit ``null`` löschen."""
    return {"serie": await hub.medien.serie_alter_setzen(msg["serie_id"], msg["alter_hand"])}


@befehl("serie/auf_boxen_setzen", {**SERIE_ID, vol.Required("auf_boxen"): _wahrheit}, recht="alltag")
async def ws_serie_auf_boxen_setzen(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    """Nr. 67 (Fähigkeit ``auswahl``): das Häkchen „Auf die Boxen“ setzen oder nehmen. Ändert die Auswahl, nicht die Konfiguration."""
    return {"serie": await hub.medien.serie_auf_boxen_setzen(msg["serie_id"], msg["auf_boxen"], _nutzer(connection))}


# --------------------------------------------------------------------------
# 39 bis 42: Reinhören (Fähigkeit ``reinhoeren``, Vertrag W, 3.12, 14.5 und 14.6)
# --------------------------------------------------------------------------


def _zahl(x: Any) -> float:
    """Endliche Zahl (``bool`` ist keine Zahl); ``NaN`` und unendlich lehnt die Prüfung ab."""
    if not isinstance(x, (int, float)) or isinstance(x, bool) or not math.isfinite(x):
        raise vol.Invalid("Zahl erwartet")
    return x


def _zahl_ab_null(x: Any) -> float:
    if _zahl(x) < 0:
        raise vol.Invalid("Zahl ab 0 erwartet")
    return x


def _zahl_ueber_null(x: Any) -> float:
    if _zahl(x) <= 0:
        raise vol.Invalid("Zahl über 0 erwartet")
    return x


@befehl(
    "audio/bereit",
    {
        **SERIE_ID,
        vol.Optional("folge"): _text,
        # nur für das Testpanel (``/tobibox-test``), das den Namen aus der Messung A0b noch sendet; entfällt mit dem Testpanel
        vol.Optional("folge_id"): _text,
        vol.Optional("track"): _ganz(0, 100000),
        vol.Optional("vorbereiten"): _wahrheit,
    },
    recht="alltag",
)
async def ws_audio_bereit(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    folge = msg.get("folge", msg.get("folge_id"))
    if folge is None:
        raise TobiboxFehler("invalid_format")
    return await audio.bereit(
        hub, _nutzer(connection), connection.refresh_token_id, msg["serie_id"], folge, msg.get("track"), msg.get("vorbereiten", True)
    )


@befehl("hoerstelle/get", {**SERIE_ID}, recht="lesen")
async def ws_hoerstelle_get(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    await hub.medien._stelle_geprueft_sicher()
    return hub.hoerstellen.hole(_nutzer_id(connection), msg["serie_id"])


@befehl(
    "hoerstelle/set",
    {
        **SERIE_ID,
        vol.Required("folge"): _text,
        vol.Required("position_s"): _zahl_ab_null,
        vol.Required("dauer_s"): _zahl_ueber_null,
        vol.Optional("track"): _ganz(0, 100000),
        vol.Optional("fertig"): _wahrheit,
        # Stufe B (16.11.): eine Kennung je Player-Instanz der Seite und ob der Ton lief (Vertrag W, Nr. 41 und 15.3)
        vol.Optional("spieler"): vol.All(_text, vol.Match(r"^[A-Za-z0-9_-]{8,64}$")),
        vol.Optional("spielt"): _wahrheit,
    },
    recht="alltag",
)
async def ws_hoerstelle_set(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    """Antwortet sofort (``{}``); geschrieben wird gesammelt (60 s, 14.6). Höchstens 60 Aufrufe je Minute und Benutzer (nicht für Administratoren).

    Seit Stufe B zählt der Aufruf auch als Reinhör-Sitzung (``hub.reinhoeren``, Vertrag W, 15.3); ohne Datenbank „Gehört“ werden ``spieler`` und ``spielt`` ignoriert."""
    nutzer = _nutzer(connection)
    hub.schutz.mengen.pruefe("hoerstelle", nutzer, HOERSTELLE_SCHREIBEN_JE_MINUTE, MINUTE_S)
    await hub.medien._stelle_geprueft_sicher()
    hub.hoerstellen.setze(
        _nutzer_id(connection), msg["serie_id"], msg["folge"], msg["position_s"], msg["dauer_s"], msg.get("track"), msg.get("fertig")
    )
    nutzer_id = _nutzer_id(connection)
    if nutzer_id:
        await hub.reinhoeren.melde(
            nutzer_id, msg.get("spieler"), msg["serie_id"], msg["folge"], msg["position_s"], msg["dauer_s"], msg.get("track"), msg.get("spielt"), bool(msg.get("fertig"))
        )
    hub.schutz.mengen.buche_fuer("hoerstelle", nutzer)
    return {}


@befehl("hoerstelle/liste", {vol.Optional("limit"): _ganz(1, HOERSTELLE_LISTE_LIMIT_MAX)}, recht="lesen")
async def ws_hoerstelle_liste(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    await hub.medien._stelle_geprueft_sicher()
    return {"eintraege": hub.hoerstellen.liste(_nutzer_id(connection), msg.get("limit", HOERSTELLE_LISTE_LIMIT_VORGABE))}


@befehl("cover/neu_suchen", {vol.Optional("serie_id"): _text}, recht="admin")
async def ws_cover_neu_suchen(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    return await hub.cover.neu_suchen(msg.get("serie_id"))


@befehl("hoerkopie/neu_erzeugen", {vol.Optional("serie_id"): _text, vol.Optional("kopie"): vol.In(["hoer", "box"])}, recht="admin")
async def ws_hoerkopie_neu_erzeugen(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    """Befehl 45: Kopie und Zustand löschen, die Folge neu in die Schlange stellen (Vertrag W, 14.8). ``eingereiht`` zählt Folgen.
    ``kopie = "box"`` (Fähigkeit ``boxkopie``, Schneller Start): die Box-Kopien (Zustand ``fehler`` oder ``wartet_auf_lautheit``); ohne die Fähigkeit 0."""
    await hub.medien._stelle_geprueft_sicher()
    if msg.get("kopie") == "box":
        return {"eingereiht": await hub.boxkopie.neu_erzeugen(msg.get("serie_id"))}
    return {"eingereiht": await hub.hoerkopie.neu_erzeugen(msg.get("serie_id"))}


# --------------------------------------------------------------------------
# 10 bis 12 und 46: Papierkorb
# --------------------------------------------------------------------------


@befehl("papierkorb/list", {vol.Optional("limit"): _ganz(1, 200), vol.Optional("offset"): _ganz(0, 10_000_000)}, recht="lesen")
async def ws_papierkorb_list(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    return await hub.medien.papierkorb_liste(msg.get("limit", 100), msg.get("offset", 0))


@befehl("papierkorb/restore", {vol.Required("eintrag_id"): _text, vol.Optional("serie_id"): _text}, recht="admin")
async def ws_papierkorb_restore(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    return await hub.medien.papierkorb_wiederherstellen(msg["eintrag_id"], msg.get("serie_id"))


@befehl("papierkorb/empty", {vol.Required("bestaetigt"): _wahr, vol.Optional("eintrag_ids"): LISTE_TEXT}, recht="admin")
async def ws_papierkorb_empty(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    return await hub.medien.papierkorb_leeren(msg.get("eintrag_ids"))


@befehl("papierkorb/restore_letzte_stunde", {vol.Required("bestaetigt"): _wahr}, recht="admin")
async def ws_papierkorb_restore_letzte_stunde(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    return await hub.medien.papierkorb_letzte_stunde_zurueck()


# --------------------------------------------------------------------------
# 13 und 14: Neue Tobies
# --------------------------------------------------------------------------


@befehl("neue_tobies/list", {vol.Optional("limit"): _ganz(1, 200), vol.Optional("offset"): _ganz(0, 10_000_000)}, recht="lesen")
async def ws_neue_tobies_list(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    return hub.neue_tobies_liste(msg.get("limit", 100), msg.get("offset", 0))


@befehl("neue_tobies/verwerfen", {vol.Required("uid"): _text}, recht="alltag")
async def ws_neue_tobies_verwerfen(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    return hub.neue_tobies_verwerfen(msg["uid"])


# --------------------------------------------------------------------------
# 15 bis 17: Zuordnungen
# --------------------------------------------------------------------------


@befehl(
    "zuordnung/list",
    {
        vol.Optional("serie_id"): _text,
        vol.Optional("uid"): _text,
        **SUCHE,
        vol.Optional("neu"): _wahrheit,
        vol.Optional("limit"): _ganz(1, 100),
        **OFFSET,
    },
    recht="lesen",
)
async def ws_zuordnung_list(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    return await hub.zuordnung_liste(
        msg.get("serie_id"), msg.get("limit", 100), msg.get("offset", 0), msg.get("uid"), msg.get("text"), msg.get("neu", False)
    )


@befehl(
    "zuordnung/set",
    {
        vol.Required("uid"): _text,
        vol.Required("ziel"): _objekt,
        vol.Optional("name"): vol.Any(None, _text),
        vol.Optional("ueberschreiben"): _wahrheit,
        vol.Optional("erwartet_ziel"): vol.Any(None, _objekt),
    },
    recht="alltag",
)
async def ws_zuordnung_set(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    return await hub.zuordnung_setzen(
        msg["uid"],
        msg["ziel"],
        name=msg["name"] if "name" in msg else FEHLT,
        ueberschreiben=msg.get("ueberschreiben", False),
        erwartet_ziel=msg["erwartet_ziel"] if "erwartet_ziel" in msg else FEHLT,
        nutzer=_nutzer(connection),
    )


@befehl(
    "zuordnung/remove",
    {
        vol.Required("uid"): _text,
        vol.Optional("erwartet_ziel"): vol.Any(None, _objekt),
        vol.Optional("als_neu"): vol.Schema({vol.Required("box"): _text}),  # Fähigkeit ``zuordnung_rueckgaengig`` (13.11.)
    },
    recht="alltag",
)
async def ws_zuordnung_remove(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    return await hub.zuordnung_entfernen(
        msg["uid"], msg["erwartet_ziel"] if "erwartet_ziel" in msg else FEHLT, _nutzer(connection), msg.get("als_neu")
    )


# --------------------------------------------------------------------------
# 18 bis 20: Lernmodus (seit 13.11. wieder nur für Administratoren, X13a)
# --------------------------------------------------------------------------


@befehl(
    "lernmodus/start",
    {vol.Required("box"): _text, vol.Required("ziel"): _objekt, vol.Optional("name"): _text, **ANFRAGE_ID},
    recht="admin",
)
async def ws_lernmodus_start(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    async def tu() -> Any:
        return await hub.lernmodus.start(msg["box"], msg["ziel"], msg.get("name"))

    return await hub.mit_anfrage_id(msg.get("anfrage_id"), "lernmodus/start", _felder(msg), tu)


@befehl("lernmodus/antwort", {vol.Required("befehl_id"): _text, vol.Required("ueberschreiben"): _wahrheit}, recht="admin")
async def ws_lernmodus_antwort(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    return await hub.lernmodus.antwort(msg["befehl_id"], msg["ueberschreiben"])


@befehl("lernmodus/abbrechen", {vol.Required("box"): _text}, recht="admin")
async def ws_lernmodus_abbrechen(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    return {"abgebrochen": await hub.lernmodus.abbrechen(msg["box"])}


# --------------------------------------------------------------------------
# 47 bis 49: Warteschlange „nächster neuer Tobie“ (Fähigkeit ``warteschlange``, Vertrag W, 3.13)
# --------------------------------------------------------------------------


@befehl("warteschlange/set", {vol.Required("box"): vol.Any(None, _text), vol.Required("ziel"): _objekt, vol.Optional("name"): vol.Any(None, _text), **ANFRAGE_ID}, recht="alltag")
async def ws_warteschlange_set(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    async def tu() -> Any:
        return await hub.warteschlange.setzen(msg["box"], msg["ziel"], _nutzer(connection), msg.get("name"))

    return await hub.mit_anfrage_id(msg.get("anfrage_id"), "warteschlange/set", _felder(msg), tu)


@befehl("warteschlange/list", recht="alltag")
async def ws_warteschlange_list(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    return hub.warteschlange.liste()


@befehl("warteschlange/abbrechen", {vol.Required("eintrag_id"): _text}, recht="alltag")  # nicht ``id``: das ist die Nachrichtennummer
async def ws_warteschlange_abbrechen(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    return await hub.warteschlange.abbrechen(msg["eintrag_id"], _nutzer(connection))


# --------------------------------------------------------------------------
# 21 und 22: Boxen
# --------------------------------------------------------------------------


@befehl("boxen/list", {vol.Optional("update_pruefen", default=False): bool}, recht="lesen")
async def ws_boxen_list(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    ist_admin = _nutzer(connection).ist_admin
    if ist_admin and msg["update_pruefen"]:
        hub.update.beim_oeffnen()  # nur die Seite Technik setzt ``update_pruefen`` (CU3-7): Marken von GitHub höchstens alle 5 Minuten neu abfragen (Design ``box-update.md`` 3); wartet nicht darauf
    return {"boxen": hub.boxen_liste(mit_ereignisse=ist_admin)}  # ``ereignisse`` nur für Administratoren (2.1)


@befehl("box/ladeschutz_setzen", {vol.Required("box"): _text, vol.Required("modus"): _text}, recht="alltag")
async def ws_box_ladeschutz_setzen(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    """Nr. 69 (Fähigkeit ``ladeschutz``): stellt das Soll des Ladeschutzes ein (``an``, ``aus``, ``aus_24h``). Ein unbekannter ``modus`` ist ``invalid_format``."""
    return await hub.vorgaben.setze(msg["box"], msg["modus"], _nutzer(connection).id)


@befehl("box/update", {vol.Required("box"): _text, **ANFRAGE_ID}, recht="admin")
async def ws_box_update(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    """Nr. 70 (Fähigkeit ``update``, Box-Update, 10.12.): ``cmd`` ``update`` mit Version und Commit der höchsten Marke ``box-vX.Y.Z`` von GitHub."""

    async def tu() -> Any:
        return await hub.update.senden(msg["box"])

    return await hub.mit_anfrage_id(msg.get("anfrage_id"), "box/update", _felder(msg), tu)


@befehl("box/sync", {vol.Required("box"): _text, **ANFRAGE_ID}, recht="admin")
async def ws_box_sync(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    async def tu() -> Any:
        return await hub.box_sync(msg["box"])

    return await hub.mit_anfrage_id(msg.get("anfrage_id"), "box/sync", _felder(msg), tu)


@befehl(
    "auswahl/loeschen_bestaetigen",
    {vol.Required("box"): _text, vol.Required("revision"): _ganz(0, 2**53), vol.Required("bytes"): _ganz(0, 2**53), vol.Required("anzahl"): _ganz(0, 2**53)},
    recht="admin",
)
async def ws_auswahl_loeschen_bestaetigen(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    """Nr. 68 (Fähigkeit ``auswahl``): bestätigt der wartenden Box das Löschen (Obergrenze; die Box prüft Revision, Bytes und Anzahl noch einmal)."""
    return await hub.auswahl_loeschen_bestaetigen(msg["box"], msg["revision"], msg["bytes"], msg["anzahl"])


# --------------------------------------------------------------------------
# 23: Liste neu ausrollen
# --------------------------------------------------------------------------


@befehl("liste/neu_ausrollen", {vol.Required("bestaetigt"): _wahr, **ANFRAGE_ID}, recht="admin")
async def ws_liste_neu_ausrollen(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    async def tu() -> Any:
        return await hub.liste_neu_ausrollen()

    return await hub.mit_anfrage_id(msg.get("anfrage_id"), "liste/neu_ausrollen", _felder(msg), tu)


# --------------------------------------------------------------------------
# 24 bis 28: Korrekturen (Entscheidung M)
# --------------------------------------------------------------------------


@befehl("serie/delete", {**SERIE_ID, vol.Optional("tobies_bestaetigt"): _wahrheit, **STAND}, recht="alltag")
async def ws_serie_delete(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    return await hub.medien.serie_loeschen(msg["serie_id"], msg.get("tobies_bestaetigt", False), msg.get("stand"), _nutzer(connection))


@befehl("folge/rename", {**SERIE_ID, vol.Required("folge"): _text, vol.Required("name"): _text, **STAND}, recht="alltag")
async def ws_folge_rename(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    return await hub.medien.folge_umbenennen(msg["serie_id"], msg["folge"], msg["name"], msg.get("stand"))


@befehl(
    "folge/verschieben",
    {
        **SERIE_ID,
        vol.Required("folge"): _text,
        vol.Required("ziel_serie_id"): _text,
        vol.Optional("tobies_bestaetigt"): _wahrheit,
        **STAND,
    },
    recht="alltag",
)
async def ws_folge_verschieben(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    return await hub.medien.folge_verschieben(
        msg["serie_id"], msg["folge"], msg["ziel_serie_id"], msg.get("tobies_bestaetigt", False), msg.get("stand"), _nutzer(connection)
    )


@befehl(
    "serien/zusammenfuehren",
    {
        vol.Required("quelle_id"): _text,
        vol.Required("ziel_id"): _text,
        vol.Optional("tobies_bestaetigt"): _wahrheit,
        vol.Optional("stand_quelle"): _text,
        vol.Optional("stand_ziel"): _text,
    },
    recht="admin",
)
async def ws_serien_zusammenfuehren(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    return await hub.medien.serien_zusammenfuehren(
        msg["quelle_id"],
        msg["ziel_id"],
        msg.get("tobies_bestaetigt", False),
        msg.get("stand_quelle"),
        msg.get("stand_ziel"),
        _nutzer(connection),
    )


@befehl("einsortierung/bestaetigen", {**SERIE_ID, vol.Optional("folgen"): LISTE_TEXT}, recht="alltag")
async def ws_einsortierung_bestaetigen(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    return {"serie": await hub.medien.bestaetigen(msg["serie_id"], msg.get("folgen"))}


# --------------------------------------------------------------------------
# 29, 30 und 33: Eingang
# --------------------------------------------------------------------------


@befehl(
    "eingang/list",
    {
        vol.Optional("filter"): vol.In(["offen", "erledigt", "alle"]),
        vol.Optional("limit"): _ganz(1, 100),
        vol.Optional("offset"): _ganz(0, 10_000_000),
    },
    recht="lesen",
)
async def ws_eingang_list(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    return await hub.eingang.liste(msg.get("filter", "offen"), msg.get("limit", 50), msg.get("offset", 0))


@befehl("eingang/sortieren", {vol.Optional("eintrag_ids"): LISTE_TEXT, vol.Optional("sofort"): _wahrheit}, recht="alltag")
async def ws_eingang_sortieren(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    if msg.get("sofort") and not _nutzer(connection).ist_admin:  # die Ruhezeit schützt halb kopierte Dateien (2.4)
        raise TobiboxFehler("unauthorized")
    return await hub.eingang.starte_durchlauf(msg.get("eintrag_ids"), msg.get("sofort", False))


@befehl(
    "einsortierung/neu",
    {
        vol.Required("eintrag_id"): _text,
        vol.Required("ziel"): _text,
        vol.Optional("art"): _text,
        vol.Optional("name"): _text,
        vol.Optional("serie_id"): _text,
    },
    recht="alltag",
)
async def ws_einsortierung_neu(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    """Nr. 43, „Anders einsortieren“: Fehler in den Feldern des Wunsches sind ``wunsch_ungueltig`` (nicht ``invalid_format``)."""
    return await hub.eingang.neu_einsortieren(
        msg["eintrag_id"], msg["ziel"], msg.get("art"), msg.get("name"), msg.get("serie_id"), _nutzer(connection)
    )


@befehl("eingang/entfernen", {vol.Required("eintrag_id"): _text, vol.Required("bestaetigt"): _wahr}, recht="admin")
async def ws_eingang_entfernen(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    return await hub.eingang.entferne_eintrag(msg["eintrag_id"])


# --------------------------------------------------------------------------
# 31 und 32: Sicherungsnetz der Konfiguration
# --------------------------------------------------------------------------


@befehl("konfig/export_lesen", {vol.Optional("stand"): _ganz(1, KONFIG_STAENDE_ANZAHL)}, recht="admin")
async def ws_konfig_export_lesen(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    return await hub.konfig_export_lesen(msg.get("stand"))


@befehl(
    "konfig/aus_export",
    {vol.Required("bestaetigt"): _wahr, vol.Optional("stand"): _ganz(1, KONFIG_STAENDE_ANZAHL), **ANFRAGE_ID},
    recht="admin",
)
async def ws_konfig_aus_export(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    async def tu() -> Any:
        return await hub.konfig_aus_export(msg.get("stand"))

    return await hub.mit_anfrage_id(msg.get("anfrage_id"), "konfig/aus_export", _felder(msg), tu)


# 34: Lesebefehl für den Konfig-Stand (Erweiterung v1.1, 09.11.)
@befehl("konfig/get", recht="lesen")
async def ws_konfig_get(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    return hub.konfig_lesen()


# --------------------------------------------------------------------------
# 35 und 36: Einstellungen (AP 4.7, 09.11.)
# --------------------------------------------------------------------------


@befehl("einstellungen/get", recht="lesen")
async def ws_einstellungen_get(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    return hub.einstellungen_lesen()


@befehl(
    "einstellungen/set",
    {
        vol.Optional("leise_zeiten"): _beliebig,
        vol.Optional("gute_nacht"): _beliebig,
        vol.Optional("lesezeichen_tage"): _beliebig,
        vol.Optional("erwartet_revision"): _ganz(0, 2**53),
        # seit 01.12. (Fähigkeit ``auswahl``): nur Administratoren (Prüfung im ``Hub``, sonst ``unauthorized``)
        vol.Optional("auswahl_alter"): _alter_oder_null,
        vol.Optional("nur_pruefen"): _wahrheit,
    },
    recht="alltag",
)
async def ws_einstellungen_set(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    return await hub.einstellungen_setzen(
        msg["leise_zeiten"] if "leise_zeiten" in msg else FEHLT,
        msg["gute_nacht"] if "gute_nacht" in msg else FEHLT,
        msg["lesezeichen_tage"] if "lesezeichen_tage" in msg else FEHLT,
        nutzer=_nutzer(connection),
        erwartet_revision=msg.get("erwartet_revision"),
        auswahl_alter=msg["auswahl_alter"] if "auswahl_alter" in msg else FEHLT,
        nur_pruefen=msg["nur_pruefen"] if "nur_pruefen" in msg else FEHLT,
    )


# --------------------------------------------------------------------------
# 50 bis 54: Gehört (Fähigkeit ``gehoert``, Vertrag W, 3.14 und 15); 55 und 56: Favoriten (Fähigkeit ``favoriten``)
# --------------------------------------------------------------------------


@befehl(
    "gehoert/zusammenfassung",
    {
        vol.Optional("wer"): _text,
        vol.Optional("zeitraum"): vol.In(ZEITRAEUME),
        vol.Optional("von"): _text,
        vol.Optional("bis"): _text,
        vol.Required("nach"): vol.All([vol.In(NACH_WERTE)], vol.Length(min=1, max=2)),
        vol.Optional("serie_id"): _text,
        vol.Optional("sortierung"): vol.In(SORTIERUNGEN),
        vol.Optional("limit"): _ganz(1, GEHOERT_LIMIT_MAX),
    },
    recht="lesen",
)
async def ws_gehoert_zusammenfassung(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    """Nr. 50: Rangliste, Aufteilung einer Serie, Zeitreihen (Vertrag W, 3.14). Jede verbotene Kombination ist ``invalid_format``."""
    return await hub.gehoert.abfrage.zusammenfassung(
        nach=msg["nach"],
        wer=msg.get("wer", "alle"),
        zeitraum=msg.get("zeitraum"),
        von=msg.get("von"),
        bis=msg.get("bis"),
        serie_id=msg.get("serie_id"),
        sortierung=msg.get("sortierung"),
        limit=msg.get("limit"),
    )


@befehl("gehoert/zuletzt", {vol.Optional("wer"): _text, vol.Optional("limit"): _ganz(1, GEHOERT_ZULETZT_LIMIT_MAX)}, recht="lesen")
async def ws_gehoert_zuletzt(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    """Nr. 51: die Reihe „Zuletzt auf den Boxen gehört“ (ein Eintrag je Serie)."""
    return await hub.gehoert.abfrage.zuletzt(msg.get("wer", "alle_boxen"), msg.get("limit", GEHOERT_ZULETZT_LIMIT_VORGABE), _nutzer(connection).id, _nutzer(connection).ist_admin)


@befehl("technik/verlauf", {vol.Required("box"): _text, vol.Required("von"): _text, vol.Required("bis"): _text}, recht="admin")
async def ws_technik_verlauf(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    """Nr. 52: Laden, Laufzeit, Verbindung, Syncs, Fehler und verworfene Hördaten einer Box."""
    return await hub.gehoert.abfrage.technik_verlauf(msg["box"], msg["von"], msg["bis"])


@befehl("gehoert/exportieren", {vol.Required("quelle"): _text}, recht="admin")
async def ws_gehoert_exportieren(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    """Nr. 53: ein signierter Pfad (10 Minuten, nur für den Anfragenden) zur Tabelle; die Datei entsteht beim Abruf (``gehoert_export.py``)."""
    hub.gehoert.abfrage._db()  # ohne Datenbank: ``unknown_command``
    quelle = await hub.gehoert.abfrage.pruefe_export_quelle(msg["quelle"])
    return {"pfad": signierter_export_pfad(hub.hass, _nutzer_id(connection), quelle, connection.refresh_token_id)}


@befehl(
    "gehoert/loeschen",
    {vol.Required("quelle"): _text, vol.Optional("trocken"): _wahrheit, vol.Optional("bestaetigung"): _text},
    recht="admin",
)
async def ws_gehoert_loeschen(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    """Nr. 54: löscht Hördaten unwiderruflich (mit Löschmarke); ``trocken`` zählt nur. Bestätigungswort ``LÖSCHEN`` oder ``LOESCHEN``."""
    return await hub.gehoert.abfrage.loeschen(msg["quelle"], msg.get("trocken", False), msg.get("bestaetigung"))


@befehl("favorit/set", {**SERIE_ID, vol.Optional("folge"): _text, vol.Required("an"): _wahrheit}, recht="alltag")
async def ws_favorit_set(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    """Nr. 55: Stern setzen oder nehmen (für die ganze Familie). Höchstens 30 Aufrufe je Minute und Benutzer (nicht für Administratoren)."""
    nutzer = _nutzer(connection)
    hub.schutz.mengen.pruefe("favoriten", nutzer, FAVORITEN_JE_MINUTE, MINUTE_S)
    await hub.medien._stelle_geprueft_sicher()
    folge = msg.get("folge")
    geaendert = hub.favoriten.setze(_nutzer_id(connection), msg["serie_id"], folge, msg["an"])
    hub.schutz.mengen.buche_fuer("favoriten", nutzer)
    if geaendert:  # eine Wiederholung ist kein Fehler und löst kein Ereignis aus
        hub.emit("favoriten", "geaendert", {"serie_id": msg["serie_id"], "folge": folge, "an": msg["an"]})
    return {"an": msg["an"]}


@befehl("favoriten/list", recht="lesen")
async def ws_favoriten_list(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    """Nr. 56: alle Sterne der Familie, neueste zuerst (Einträge ohne Serie oder Folge fehlen)."""
    return {"eintraege": await hub.favoriten.liste_fuer_seite()}


# --------------------------------------------------------------------------
# 57 bis 64: Online-Suche (Fähigkeit ``online_suche``, Vertrag W, 3.15). Nur Nr. 64 ist für alle, alle anderen admin.
# --------------------------------------------------------------------------


@befehl(
    "online/suchen",
    {**SERIE_ID, vol.Optional("folge"): _text, vol.Optional("text"): _suchtext},
    recht="admin",
)
async def ws_online_suchen(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    """Nr. 57: Suche von Hand bei Apple und in der Tonie-Liste (höchstens 10 Treffer, Netz)."""
    await hub.medien._stelle_geprueft_sicher()
    return await hub.online.suchen(msg["serie_id"], msg.get("folge"), msg.get("text"))


@befehl(
    "online/treffer",
    {vol.Optional("treffer_id"): _text, vol.Optional("serie_id"): _text, vol.Optional("vorschlag_id"): _text},
    recht="admin",
)
async def ws_online_treffer(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    """Nr. 58: „heute“ und „neu“ je Feld; eine Quelle (``treffer_id`` oder ``serie_id`` + ``vorschlag_id``, sonst ``invalid_format``)."""
    await hub.medien._stelle_geprueft_sicher()
    return await hub.online.treffer(msg.get("treffer_id"), msg.get("serie_id"), msg.get("vorschlag_id"))


@befehl(
    "online/uebernehmen",
    {
        **SERIE_ID,
        vol.Optional("treffer_id"): _text,
        vol.Optional("vorschlag_id"): _text,
        vol.Required("felder"): vol.All([_text], vol.Length(min=1)),
        **STAND,
        **ANFRAGE_ID,
    },
    recht="admin",
)
async def ws_online_uebernehmen(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    """Nr. 59: schreibt die gewählten Felder als eine Änderung von Hand. Werte kommen nie aus der Eingabe."""
    await hub.medien._stelle_geprueft_sicher()
    info = hub.medien.finde(msg["serie_id"])
    if len(msg["felder"]) > len(info.serie.folgen) * 4 + 3:  # Vertrag W, Nr. 59: höchstens Zahl der Folgen × 4 + 3
        raise TobiboxFehler("invalid_format")

    async def tu() -> Any:
        return await hub.online.uebernehmen(
            msg["serie_id"],
            msg["felder"],
            treffer_id=msg.get("treffer_id"),
            vorschlag_id=msg.get("vorschlag_id"),
            stand=msg.get("stand"),
            nutzer_id=_nutzer(connection).id,
        )

    return await hub.mit_anfrage_id(msg.get("anfrage_id"), "online/uebernehmen", _felder(msg), tu)


@befehl(
    "online/zuruecknehmen",
    {vol.Optional("serie_id"): _text, vol.Optional("aenderung_id"): _text, vol.Optional("lauf_id"): _text},
    recht="admin",
)
async def ws_online_zuruecknehmen(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    """Nr. 60: nimmt eine Änderung, alle eines Eintrags oder alle eines Laufs zurück (genau eine der drei Formen)."""
    await hub.medien._stelle_geprueft_sicher()
    return await hub.online.zuruecknehmen(msg.get("serie_id"), msg.get("aenderung_id"), msg.get("lauf_id"))


@befehl("online/vorschlag_verwerfen", {**SERIE_ID, vol.Required("vorschlag_id"): _text}, recht="admin")
async def ws_online_vorschlag_verwerfen(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    """Nr. 61: „Nein“ zu einem Vorschlag, dauerhaft."""
    await hub.medien._stelle_geprueft_sicher()
    return await hub.online.vorschlag_verwerfen(msg["serie_id"], msg["vorschlag_id"])


@befehl("online/lauf", {vol.Required("aktion"): vol.In(["start", "stop"])}, recht="admin")
async def ws_online_lauf(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    """Nr. 62: startet den Lauf über die Bibliothek oder hält ihn nach der aktuellen Serie an."""
    if msg["aktion"] == "start":
        return await hub.online.lauf_starten()
    return await hub.online.lauf_stoppen()


@befehl("online/status", recht="admin")
async def ws_online_status(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    """Nr. 63: Lauf, Quellen, Tonie-Liste und letzte Läufe aus dem Arbeitsspeicher (ohne Netz)."""
    return hub.online.status()


@befehl("online/lauf_aenderungen", {vol.Required("lauf_id"): _text}, recht="admin")
async def ws_online_lauf_aenderungen(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    """Nr. 65: die Änderungen eines Laufs mit Status je Eintrag (ohne Netz)."""
    return hub.online.lauf_aenderungen(msg["lauf_id"])


@befehl("online/beschreibung", {**SERIE_ID, vol.Required("folge"): _text}, recht="lesen")
async def ws_online_beschreibung(hub: Hub, connection: Any, msg: dict[str, Any]) -> Any:
    """Nr. 64: der volle Beschreibungstext einer Folge, aus dem Speicher von HA (für jeden angemeldeten Benutzer)."""
    await hub.medien._stelle_geprueft_sicher()
    return await hub.online.beschreibung(msg["serie_id"], msg["folge"])


# --------------------------------------------------------------------------


@callback
def async_register(hass: HomeAssistant) -> None:
    """Meldet alle Befehle bei HA an (einmal)."""
    for handler in _HANDLER:
        websocket_api.async_register_command(hass, handler)
