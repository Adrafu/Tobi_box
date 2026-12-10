"""Der gemeinsame Zustand der Integration (``Hub``).

Hier laufen die Fäden zusammen: Speicher, Medien, Eingang, MQTT und Lernmodus; die Ereignisse für die Seite
(Abos); der Export auf das NAS; die Prüfung beim Start (Vertrag W, Abschnitt 13); die Zuordnungen.
Die WebSocket-Befehle, die HA-Aktionen und die Eingaben auf ``tobibox/<box>/ui/…`` rufen alle **dieselben**
Funktionen (Vertrag W, Abschnitt 1).
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
from collections import OrderedDict
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path
from typing import Any

from homeassistant.components import mqtt as ha_mqtt
from homeassistant.components import persistent_notification
from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.core import Event, HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_call_later, async_track_time_interval

from .const import (
    ANFRAGE_ID_ANZAHL,
    ANFRAGE_ID_DAUER_S,
    AUDIO_VERBINDUNGEN_JE_BENUTZER,
    AUSWAHL_ALTER_MAX,
    AUSWAHL_BESTAETIGEN_TTL_S,
    CONF_BOX_ANZEIGEN,
    CONF_BOXEN,
    CONF_MEDIEN_PFAD,
    CONF_UPLOAD_MAX_MIB,
    DAUER_DECKEL_S,
    EREIGNIS_BUENDEL_S,
    EXPORT_WIEDERHOLUNG_DANACH_S,
    EXPORT_WIEDERHOLUNG_S,
    FAEHIGKEITEN,
    FOLGE_ANZEIGE_MAX,
    GEHOERT_EREIGNIS_BUENDEL_S,
    HOERKOPIE_KBIT,
    LIMIT_MAX,
    NUR_ADMIN_THEMEN,
    ORDNER_EINGANG,
    ORDNER_EXPORT,
    ORDNER_HOERKOPIEN,
    ORDNER_PAPIERKORB,
    ORDNER_UPLOAD,
    PAPIERKORB_START_S,
    PRUEF_INTERVALL_S,
    RE_UID,
    SERIE_NAME_MAX,
    START_WARTEZEIT_S,
    SYNC_TTL_S,
    TOBIE_NAME_MAX,
    UPLOAD_BLOCK_BYTES,
    UPLOAD_MAX_MIB_VORGABE,
    UPLOAD_PARALLEL,
    VERTRAG_V,
    WARTESCHLANGE_MAX,
    ENDUNGEN,
)
from .auswahl import Auswahl, box_stand
from .bibliothek import passt, suchform, suchworte
from .cover import CoverDienst
from .dauer import DauerDienst
from .eingang import Eingang
from .fehler import TobiboxFehler
from .boxkopie import BoxkopieDienst
from .hoerkopie import HoerkopieDienst
from .favoriten import Favoriten
from .vorgaben import Vorgaben
from .gehoert import Gehoert
from .hoerstelle import Hoerstellen
from .lernmodus import Lernmodus
from .medieninfo import MedienInfo
from .media import Medien, name_pruefen
from .mqtt import MqttSchicht
from .online import OnlineDienst
from .reinhoeren import Reinhoeren
from .schutz import Nutzer, Schutz, ist_admin
from .warteschlange import Warteschlange
from .store import (
    ZUSTAND_EXPORT_NEUER,
    ZUSTAND_LEER_NEU,
    ZUSTAND_OK,
    TobiboxStore,
    einstellungen_aus,
    export_ist_neuer,
    lese_export,
    lese_staende,
    neue_konfig,
    pruefe_gute_nacht,
    pruefe_leise_zeiten,
    pruefe_lesezeichen_tage,
    pruefe_ziel,
    schreibe_export,
    Ungueltig,
)
from .update import BoxUpdate
from .util import jetzt_iso

_LOGGER = logging.getLogger(__name__)

#: Wartezeiten des Exports nach einem Fehler (Vertrag W, 13.5); in Tests kürzbar
EXPORT_WARTEN: tuple[float, ...] = EXPORT_WIEDERHOLUNG_S
EXPORT_WARTEN_DANACH: float = EXPORT_WIEDERHOLUNG_DANACH_S
#: Wartezeit auf die dauerhaften ``status``-Nachrichten beim Start (Vertrag W, 13.2); in Tests kürzbar
START_WARTEN: float = START_WARTEZEIT_S

#: „Feld fehlt“ (anders als ``None``)
FEHLT: Any = object()


@dataclass(frozen=True)
class Pfade:
    """Die Ordner der Freigabe. ``eingang`` und ``export`` liegen **neben** ``medien`` (Vertrag W, 11.1)."""

    medien: Path

    @property
    def basis(self) -> Path:
        return self.medien.parent

    @property
    def eingang(self) -> Path:
        return self.basis / ORDNER_EINGANG

    @property
    def export(self) -> Path:
        return self.basis / ORDNER_EXPORT

    @property
    def hoerkopien(self) -> Path:
        """Ordner der Hörkopien: **neben** ``medien/``, nicht darin (Vertrag W, 14.8)."""
        return self.basis / ORDNER_HOERKOPIEN

    @property
    def papierkorb(self) -> Path:
        return self.medien / ORDNER_PAPIERKORB

    @property
    def upload(self) -> Path:
        return self.medien / ORDNER_UPLOAD


@dataclass
class Abo:
    """Ein Abo einer Seite (``tobibox/subscribe``)."""

    connection: Any
    msg_id: int
    themen: set[str]
    nutzer_id: str | None
    #: Rolle zum Zeitpunkt des Abos (Vertrag W, 4.11): Das Thema ``online`` geht nur an Administratoren. Vorgabe: kein Administrator.
    ist_admin: bool = False


class _Sicher(dict):
    def __missing__(self, key: str) -> str:
        return ""


class Hub:
    """Alles, was die Integration zur Laufzeit braucht."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        einstellung = {**entry.data, **entry.options}
        self.pfade = Pfade(Path(einstellung[CONF_MEDIEN_PFAD]))
        self.boxen: list[str] = list(einstellung.get(CONF_BOXEN, []))
        #: Anzeigenamen aus den Optionen (Box-Name -> ganzer Name, Vertrag W, 14.9); ungültige Einträge zählen nicht
        roh_anzeigen = einstellung.get(CONF_BOX_ANZEIGEN)
        self.box_anzeigen_optionen: dict[str, str] = (
            {b: n.strip() for b, n in roh_anzeigen.items() if isinstance(b, str) and isinstance(n, str) and n.strip()}
            if isinstance(roh_anzeigen, dict)
            else {}
        )
        mib = einstellung.get(CONF_UPLOAD_MAX_MIB, UPLOAD_MAX_MIB_VORGABE)
        self.upload_max_bytes = int(mib) * 1024 * 1024
        self.version = "0"
        self.texte: dict[str, str] = {}
        self.abos: list[Abo] = []
        self.store = TobiboxStore(hass)
        self.schutz = Schutz(self)
        self.medieninfo = MedienInfo(hass)
        self.auswahl = Auswahl(self)  # Auswahl je Box (Design ``auswahl-je-box.md``); vor ``Medien``: ``media.py`` fragt sie
        self.cover = CoverDienst(self)
        self.dauer = DauerDienst(self)
        self.hoerkopie = HoerkopieDienst(self)
        self.boxkopie = BoxkopieDienst(self)  # Schneller Start (S2): eigene Schlange, ohne gemeinsame Sperre mit den Hörkopien
        self.hoerstellen = Hoerstellen(self)
        self.gehoert = Gehoert(self)
        self.reinhoeren = Reinhoeren(self)
        self.favoriten = Favoriten(self)
        self.vorgaben = Vorgaben(self)  # Ladeschutz je Box (Design ``akku-ladeschutz.md`` 5)
        self.update = BoxUpdate(self)  # Box-Update (Design ``box-update.md`` 3 und 6): Marken von GitHub, Befehl 70
        self.online = OnlineDienst(self)  # Online-Suche (Design online-suche.md); vor ``Medien``: ``media.py`` ruft ihn
        self.medien = Medien(self)
        self.eingang = Eingang(self)
        self.mqtt = MqttSchicht(self)
        self.lernmodus = Lernmodus(self)
        self.warteschlange = Warteschlange(self)
        self.export_ok = False
        self._export_task: asyncio.Task | None = None
        self._export_neu = False
        self._export_fehler_seit: str | None = None
        self.start_fertig = asyncio.Event()
        self._start_task: asyncio.Task | None = None
        self._vorgaben_task: asyncio.Task | None = None
        self._abmelden: list[Callable[[], None]] = []
        self._buendel: dict[tuple, dict[str, Any]] = {}
        self._anfragen: OrderedDict[str, tuple[str, str, Any, float]] = OrderedDict()
        self._anfragen_laufend: dict[str, asyncio.Task] = {}
        #: Upload-Zustand (``http.py``)
        self.uploads_laufend: set[str] = set()
        self.upload_zaehler = 0
        #: laufende Uploads mit angekündigter Größe (Reserve-Rechnung, ``http.UploadLauf``)
        self.upload_laeufe: set[Any] = set()
        self.upload_ergebnisse: OrderedDict[str, tuple[float, dict[str, Any]]] = OrderedDict()
        self._nachholen_sperre = asyncio.Lock()
        self._timer: set[Callable[[], None]] = set()

    # --- Start und Ende --------------------------------------------------------------------

    async def async_start(self, version: str) -> None:
        self.version = version
        self.texte = await self.hass.async_add_executor_job(_lade_texte)
        await self.store.async_laden()
        await self.auswahl.async_laden()
        await self.warteschlange.beim_start()
        await self.eingang.async_laden()
        await self.medieninfo.async_laden()
        await self.hoerstellen.async_laden()
        await self.favoriten.async_laden()
        await self.vorgaben.async_laden()
        await self.update.async_laden()
        await self.online.async_laden()
        await self.gehoert.async_start()  # öffnet ``gehoert.sqlite``; ohne Datei startet „Gehört“ ohne die Fähigkeit (vor MQTT: der Handshake braucht sie)
        self.reinhoeren.start()
        # HA fährt herunter: Reinhör-Sitzungen als ``dienst_ende`` schließen und die Datenbank schließen, solange der Executor noch läuft.
        # (Das Entladen der Integration, ``async_stop``, tut es danach noch einmal: doppelt schadet nichts.)
        self._abmelden.append(self.hass.bus.async_listen(EVENT_HOMEASSISTANT_STOP, self._ha_stop))
        await self.hoerkopie.async_start()  # sucht ``ffmpeg``: entscheidet über die Fähigkeit ``hoerkopie``
        await self.boxkopie.async_start()  # Selbstprüfung von ``ffmpeg``/``ffprobe`` (E7): entscheidet über die Fähigkeit ``boxkopie``
        await self.mqtt.async_start()
        # Start: Soll und Discovery des Ladeschutzes immer senden (ohne MQTT beim nächsten Verbinden); im Hintergrund, damit ein Broker ohne PUBACK den Start nicht aufhält
        self._vorgaben_task = self.hass.async_create_background_task(self.vorgaben.nachholen(), "tobibox_vorgaben_start")
        self._start_task = self.hass.async_create_background_task(self._start_pruefung(), "tobibox_start")
        self._abmelden.extend(self.update.start())  # erste Abfrage der Marken im Hintergrund, dann alle 6 Stunden
        self._abmelden.append(
            async_track_time_interval(self.hass, self._timer_pruefung, timedelta(seconds=PRUEF_INTERVALL_S))
        )
        # Papierkorb (BB1): einmal am Tag und einmal kurz nach dem Start; der Start wartet nicht darauf
        self._abmelden.append(async_track_time_interval(self.hass, self._timer_papierkorb, timedelta(days=1)))
        self.plane(PAPIERKORB_START_S, self._timer_papierkorb)
        # Auswahl je Box: einmal am Tag neu rechnen, damit „neu“ nach 30 Tagen ausläuft (Design 4.3)
        self._abmelden.append(async_track_time_interval(self.hass, self.auswahl.timer_taeglich, timedelta(days=1)))

    async def _ha_stop(self, _event: Event) -> None:
        with contextlib.suppress(Exception):
            await self.reinhoeren.schliesse_alle()
        with contextlib.suppress(Exception):
            await self.gehoert.async_stop()

    def plane(self, sekunden: float, fn: Callable[[Any], Awaitable[None]]) -> Callable[[], None]:
        """Ein Zeitgeber, der beim Beenden der Integration sicher abgemeldet wird. Gibt die Abmeldefunktion zurück."""

        async def lauf(jetzt_: Any) -> None:
            self._timer.discard(abbruch)
            await fn(jetzt_)

        abbruch = async_call_later(self.hass, sekunden, lauf)
        self._timer.add(abbruch)
        return abbruch

    async def async_stop(self) -> None:
        for fn in self._abmelden:
            fn()
        self._abmelden.clear()
        for fn in list(self._timer):
            fn()
        self._timer.clear()
        for v in list(self.lernmodus.vorgaenge.values()):
            self.lernmodus._timer_loeschen(v)
        self.mqtt.async_stop()
        await self.vorgaben.async_stop()
        await self.update.async_stop()
        await self.auswahl.async_stop()
        self.eingang.abbrechen()
        self.cover.abbrechen()
        self.dauer.abbrechen()
        self.hoerkopie.abbrechen()
        self.boxkopie.abbrechen()
        await self.online.async_stop()
        for t in (self._start_task, self._export_task, self._vorgaben_task):
            if t is not None and not t.done():
                t.cancel()
        for t in (self._start_task, self._export_task, self._vorgaben_task):
            if t is not None:
                with contextlib.suppress(asyncio.CancelledError, Exception):
                    await t
        with contextlib.suppress(Exception):
            await self.reinhoeren.schliesse_alle()  # offene Reinhör-Sitzungen enden als ``dienst_ende``, vor dem Schließen der Datenbank
        with contextlib.suppress(Exception):
            await self.gehoert.async_stop()
        with contextlib.suppress(Exception):
            await self.favoriten.async_speichern()
        # Das Schließen der Reinhör-Sitzungen hat das Ereignis ``gehoert`` ausgelöst (gebündelt: ein Zeitgeber): auch dieser darf nicht übrig bleiben
        for fn in list(self._timer):
            fn()
        self._timer.clear()
        self._buendel.clear()
        with contextlib.suppress(Exception):
            await self.store.async_speichern()
            await self.eingang.speichern_sofort()
            await self.medieninfo.async_speichern()
            await self.hoerstellen.async_speichern()
            await self.online.async_speichern()

    async def _timer_papierkorb(self, _now: Any) -> None:
        """Einmal am Tag: Papierkorb-Einträge nach ``PAPIERKORB_TAGE`` Tagen endgültig löschen (BB1). Fehler fällt den Lauf aus."""
        try:
            await self.medien.papierkorb_aufbewahrung()
        except TobiboxFehler as err:
            _LOGGER.warning("Papierkorb-Aufbewahrung nicht möglich: %s", err.code)
        except Exception:
            _LOGGER.exception("Papierkorb-Aufbewahrung fehlgeschlagen")

    async def _timer_pruefung(self, _now: Any) -> None:
        """Alle 10 min: Freigabe prüfen, danach den Eingang (Vertrag W, Nr. 9 und 30)."""
        try:
            await self.medien.pruefen()
        except TobiboxFehler as err:
            _LOGGER.warning("Prüfung der Freigabe nicht möglich: %s", err.code)
            return
        except Exception:
            _LOGGER.exception("Prüfung der Freigabe fehlgeschlagen")
            return
        self.hoerkopie.fortsetzen()  # die Freigabe ist da: eine pausierte Schlange der Hörkopien läuft weiter
        self.boxkopie.fortsetzen()  # ebenso die der Box-Kopien, ein unterbrochener Bestandslauf und offene Löschaufträge
        with contextlib.suppress(TobiboxFehler):
            await self.eingang.starte_durchlauf()

    # --- Texte ---------------------------------------------------------------------------------

    def t(self, key: str, **kw: Any) -> str:
        text = self.texte.get(key)
        if text is None:
            return key
        try:
            return text.format_map(_Sicher(kw))
        except (ValueError, IndexError):
            return text

    def fehler_text(self, err: TobiboxFehler) -> str:
        return self.t(err.code, **err.details)

    def benachrichtige(self, nid: str, titel_key: str, text_key: str | None, **kw: Any) -> None:
        text = kw["text"] if text_key is None else self.t(text_key, **kw)
        persistent_notification.async_create(self.hass, text, self.t(titel_key), nid)

    def benachrichtigung_entfernen(self, nid: str) -> None:
        persistent_notification.async_dismiss(self.hass, nid)

    # --- Ereignisse für die Seite (Vertrag W, Abschnitt 4) ---------------------------------------------

    def abo_hinzu(self, abo: Abo) -> Callable[[], None]:
        self.abos.append(abo)

        def entfernen() -> None:
            with contextlib.suppress(ValueError):
                self.abos.remove(abo)

        return entfernen

    def _sende(self, abo: Abo, thema: str, art: str, daten: dict[str, Any]) -> None:
        nachricht = {"v": VERTRAG_V, "thema": thema, "art": art, "daten": daten}
        try:
            abo.connection.send_message(websocket_api.event_message(abo.msg_id, nachricht))
        except Exception:  # eine kaputte Verbindung darf andere Abos nicht stören
            _LOGGER.debug("Ereignis an Abo %s nicht gesendet", abo.msg_id, exc_info=True)

    def emit(self, thema: str, art: str, daten: dict[str, Any] | None = None, *, nutzer_id: str | None = None) -> None:
        """Sendet ein Ereignis an alle Abos, die das Thema abonniert haben (bei ``nutzer_id`` nur dessen Abos)."""
        # AW2-Annahme: Die Auslöser aus der Bibliothek (jedes ``serien_geaendert`` und jede fertige Prüfung) hängen hier an einer Stelle, statt an jeder der rund 40 Stellen, die sie senden
        if thema == "medien":  # Auslöser der Auswahl je Box (Design 4.3): Änderungen der Bibliothek, etwa 5 s gebündelt
            if art == "serien_geaendert":
                self.auswahl.anfordern()
            elif art == "pruefung_fertig":
                self.auswahl.anfordern(pruefung=True)
        for abo in list(self.abos):
            if thema in NUR_ADMIN_THEMEN and not abo.ist_admin:
                continue  # Thema ``online``: nur Administratoren (Vertrag W, 4.11)
            if thema in abo.themen and (nutzer_id is None or abo.nutzer_id == nutzer_id):
                self._sende(abo, thema, art, daten or {})

    def emit_gebuendelt(
        self, schluessel: tuple, thema: str, art: str, daten_fn: Callable[[], dict[str, Any]], fenster_s: float = EREIGNIS_BUENDEL_S
    ) -> None:
        """Höchstens ein Ereignis je Schlüssel und Fenster (Vorgabe: Sekunde): das erste sofort, weitere zusammengefasst (Abschnitt 4)."""
        z = self._buendel.get(schluessel)
        if z is None:
            # B11: ``daten_fn`` zuerst und gesichert, den Schlüssel erst danach setzen; sonst bliebe er nach einem Fehler für immer stehen und alle weiteren Ereignisse gingen still verloren
            try:
                daten = daten_fn()
            except Exception:
                _LOGGER.warning("Ereignis %s/%s konnte nicht gebildet werden (Daten-Funktion), wird übersprungen", thema, art, exc_info=True)
                return
            self._buendel[schluessel] = {"wartet": False}

            async def frei(_now: Any) -> None:
                z2 = self._buendel.pop(schluessel, None)
                if z2 and z2["wartet"]:
                    self.emit_gebuendelt(schluessel, thema, art, daten_fn, fenster_s)  # fängt Fehler der Daten-Funktion selbst ab (B11)

            try:
                self.emit(thema, art, daten)
            finally:  # B11: das Fenster wird immer geplant, auch wenn das Senden wirft
                self.plane(fenster_s, frei)
        else:
            z["wartet"] = True

    def snapshot(self, thema: str) -> dict[str, Any]:
        if thema == "boxen":
            return {"boxen": [{"box": b, "online": z.online, "konfig_stand": self.mqtt.konfig_stand_von(z)} for b, z in self.mqtt.boxen.items()]}
        if thema == "neue_tobies":
            return {"gesamt": len(self.store.neue_tobies)}
        if thema == "lernmodus":
            return {"vorgaenge": self.lernmodus.zu_snapshot()}
        if thema == "medien":
            return {"pruefung_laeuft": self.medien.pruefung_laeuft, "geprueft_am": self.medien.geprueft_am}
        if thema == "eingang":
            return self.eingang.zaehler_snapshot()
        if thema == "konfig":
            return {"konfig": self.konfig_stand()}
        if thema == "warteschlange":
            return {"gesamt": len(self.store.warteschlange)}
        if thema == "online":
            return self.online.status()
        if thema == "auswahl":
            return self.auswahl.snapshot()
        return {}

    def box_geaendert(self, box: str) -> None:
        self.emit_gebuendelt(("boxen", box), "boxen", "geaendert", lambda: self.box_objekt(box, mit_ereignisse=False))

    def gehoert_geaendert(self) -> None:
        """Die Hördaten haben sich geändert (Vertrag W, 4.9): ``gehoert``/``geaendert``, ohne Inhalt, höchstens alle 5 Sekunden."""
        self.emit_gebuendelt(("gehoert",), "gehoert", "geaendert", dict, GEHOERT_EREIGNIS_BUENDEL_S)

    def konfig_geaendert(self) -> None:
        self.emit_gebuendelt(("konfig",), "konfig", "geaendert", lambda: {"konfig": self.konfig_stand()})

    # --- Boxen -----------------------------------------------------------------------------------

    def box_anzeige(self, box: str) -> str:
        """Der Name, den die Seite für die Box zeigt (nie leer, Vertrag W, 14.9).

        Reihenfolge: Name aus den Optionen, sonst ``anzeigename`` der Discovery, sonst der Box-Name."""
        name = self.box_anzeigen_optionen.get(box)
        if name:
            return name
        z = self.mqtt.boxen.get(box)
        if z is not None and z.anzeigename:
            return z.anzeigename
        return box

    def akku_entitaet(self, box: str) -> str | None:
        """Die Entität des Akku-Sensors der Box (MQTT-Discovery, ``mqtt-v1.md``, Abschnitt 6: ``unique_id`` ``tobibox_<box>_akku``), sonst ``None``.
        Die Seite liest die Kurve damit über ``recorder/statistics_during_period`` (Vertrag W, Nr. 52)."""
        return er.async_get(self.hass).async_get_entity_id("sensor", "mqtt", f"tobibox_{box}_akku")

    def box_objekt(self, box: str, mit_ereignisse: bool = True) -> dict[str, Any]:
        z = self.mqtt.boxen[box]
        v = self.lernmodus.offener_vorgang(box)
        aus: dict[str, Any] = {
            "box": box,
            "anzeigename": z.anzeigename,
            "anzeige": self.box_anzeige(box),
            "online": z.online,
            "status": z.status,
            "status_empfangen_am": z.status_empfangen_am,
            "konfig_stand": self.mqtt.konfig_stand_von(z),
            "lernmodus": v.zu_daten() if v else None,
            "akku_entitaet": self.akku_entitaet(box),
            "auswahl": box_stand(z.status),  # Auswahl je Box (Vertrag W, 3.7): aus ``status.auswahl``, ``None`` ohne Meldung
            "ladeschutz_soll": self.vorgaben.soll(box),  # Ladeschutz (Vertrag W, 3.7): das Soll aus dem Store, ohne Eintrag ``an``
            "update_stand": self.update.stand(box, z.status),  # Box-Update (Vertrag W, 3.7): laufende und verfügbare Version, gemerkte fehlgeschlagene
        }
        if mit_ereignisse:
            aus["ereignisse"] = list(self.store.box_ereignisse.get(box, []))
        return aus

    def boxen_liste(self, mit_ereignisse: bool = True) -> list[dict[str, Any]]:
        """``mit_ereignisse=False`` für Nicht-Administratoren: das Feld ``ereignisse`` ist seit 12.11. nur Administratoren erlaubt."""
        return [self.box_objekt(b, mit_ereignisse) for b in self.boxen]

    async def box_sync(self, box: str) -> dict[str, Any]:
        z = self.mqtt.boxen.get(box)
        if z is None:
            raise TobiboxFehler("box_unbekannt")
        if z.online is not True:
            raise TobiboxFehler("box_offline")
        befehl_id = await self.mqtt.sende_befehl(box, "sync", SYNC_TTL_S)
        return {"befehl_id": befehl_id, "ttl_s": SYNC_TTL_S}

    async def auswahl_loeschen_bestaetigen(self, box: str, revision: int, bytes_: int, anzahl: int) -> dict[str, Any]:
        """Befehl 68 ``auswahl/loeschen_bestaetigen`` (Vertrag W, 3.16): bestätigt der wartenden Box das Löschen. Wie andere Box-Befehle: ``cmd`` mit ``ttl_s`` 120.

        HA prüft vorab gegen den gemeldeten Stand (``status.auswahl.wartet``): ohne Warten ``nichts_wartet``, bei anderen Werten ``stand_veraltet``
        (die Box prüft ebenso und bleibt maßgeblich, ``mqtt-v1.md`` 3.7)."""
        # AW2-Annahme: HA prüft vorab gegen ``status.auswahl.wartet`` (``nichts_wartet``, ``stand_veraltet``), statt die Fehlerquittung der Box abzuwarten; wie bei
        # ``box/sync`` endet der Befehl nach dem PUBACK, das Ergebnis kommt über den Status (Vertrag W, 3.16)
        z = self.mqtt.boxen.get(box)
        if z is None:
            raise TobiboxFehler("box_unbekannt")
        if z.online is not True:
            raise TobiboxFehler("box_offline")
        stand = box_stand(z.status)
        wartet = stand["wartet"] if stand else None
        if wartet is None:
            raise TobiboxFehler("nichts_wartet")
        if (wartet["revision"], wartet["bytes"], wartet["anzahl"]) != (revision, bytes_, anzahl):
            raise TobiboxFehler("stand_veraltet")
        await self.mqtt.sende_befehl(box, "loeschen_bestaetigen", AUSWAHL_BESTAETIGEN_TTL_S, {"revision": revision, "bytes": bytes_, "anzahl": anzahl})
        return {}

    async def auswahl_neu_berechnen(self, *, pruefung: bool = False) -> bool:
        """Der eine Aufruf für alle Auslöser der Auswahl (Design 4.3, GH-7). Tut still nichts ohne gültige Prüfung oder im Zustand ungleich ``ok``."""
        return await self.auswahl.neu_berechnen_sicher(pruefung=pruefung)

    async def ui_sync(self, box: str) -> None:
        try:
            await self.box_sync(box)
        except TobiboxFehler as err:
            self.benachrichtige(f"tobibox_ui_{box}", "benachrichtigung_ui_titel", None, text=f"{box}: {self.fehler_text(err)}")

    async def ui_update(self, box: str) -> None:
        try:
            if self.mqtt.boxen[box].online is not True:
                raise TobiboxFehler("box_offline")
            await self.update.senden(box)
        except TobiboxFehler as err:
            self.benachrichtige(f"tobibox_ui_{box}", "benachrichtigung_ui_titel", None, text=f"{box}: {self.fehler_text(err)}")

    async def ui_lernen_abbrechen(self, box: str) -> None:
        try:
            await self.lernmodus.abbrechen(box)
        except TobiboxFehler as err:
            self.benachrichtige(f"tobibox_ui_{box}", "benachrichtigung_ui_titel", None, text=f"{box}: {self.fehler_text(err)}")

    # --- Hilfen: Tobies, Ziele -------------------------------------------------------------------

    def tobies(self, pred: Callable[[dict[str, Any]], bool]) -> list[dict[str, Any]]:
        """Tobie-Kurzform (``uid``, ``name``) aller Zuordnungen, deren ``ziel`` zum Prädikat passt."""
        k = self.store.konfig
        if not k:
            return []
        return [
            {"uid": uid, "name": z.get("name")}
            for uid, z in sorted(k["zuordnungen"].items())
            if pred(z["ziel"])
        ]

    def ziel_text(self, ziel: dict[str, Any]) -> str:
        if ziel.get("typ") == "aktion":
            return self.t(f"ziel_aktion_{ziel.get('aktion')}")
        info = self.medien.serien.get(ziel.get("serie", ""))
        serie_name = info.serie.name if info else ziel.get("serie", "?")
        if ziel.get("typ") == "folge":
            anzeige = info.serie.anzeige(ziel["folge"]) if info else ziel.get("folge", "?")
            return self.t("ziel_folge", folge=anzeige, serie=serie_name)
        return self.t("ziel_serie", serie=serie_name)

    # --- Konfiguration: ändern, veröffentlichen, exportieren ---------------------------------------------------

    def konfig_stand(self) -> dict[str, Any]:
        return self.store.stand(self.export_ok)

    async def aendere_konfig(
        self,
        mutator: Callable[[dict[str, Any]], None],
        mit_warteschlange: Callable[[], None] | None = None,
        mit_vorher: Callable[[dict[str, dict[str, Any]]], None] | None = None,
    ) -> dict[str, Any]:
        """Konfiguration ändern: speichern (Revision + 1), **dann veröffentlichen, dann exportieren** (Vertrag W, Abschnitt 1).

        ``mit_warteschlange``: Änderung der Warteschlange im selben Schreibvorgang (Vertrag W, 3.13, Regel 7b)."""
        geaendert, _konfig = await self.store.async_aendere(mutator, mit_warteschlange, mit_vorher)
        if not geaendert:
            return {"geaendert": False, "konfig": self.konfig_stand(), "veroeffentlicht": None}
        veroeffentlicht = await self.mqtt.veroeffentliche_konfig()
        self.export_planen()
        self.konfig_geaendert()
        await self.auswahl_neu_berechnen()  # Änderung der Konfiguration: die Auswahl sofort neu (Design 4.3, S3)
        return {"geaendert": True, "konfig": self.konfig_stand(), "veroeffentlicht": veroeffentlicht}

    async def stelle_veroeffentlicht_sicher(self) -> bool:
        """Ist die aktuelle Konfiguration mit PUBACK veröffentlicht? Sonst jetzt veröffentlichen."""
        k = self.store.konfig
        if self.store.zustand != ZUSTAND_OK or k is None:
            return False
        if self.store.veroeffentlicht_stand == [k["liste_id"], k["revision"]]:
            return True
        return await self.mqtt.veroeffentliche_konfig()

    async def nachholen(self) -> None:
        """Broker wieder da: offene Veröffentlichung und offene ``ack`` nachholen (Vertrag W, 13.6)."""
        async with self._nachholen_sperre:
            await self.vorgaben.nachholen()  # Ladeschutz: unabhängig vom Zustand der Konfiguration, auch vor Ende der ersten Prüfung
            if not self.start_fertig.is_set():
                return
            if self.store.zustand == ZUSTAND_OK:
                await self.stelle_veroeffentlicht_sicher()
                await self.auswahl.nachholen()
            await self.lernmodus.nachholen()

    def export_planen(self) -> None:
        """Startet (oder verlängert) den Export im Hintergrund. Nur im Zustand ``ok`` (sonst würde ein neuerer Export überschrieben)."""
        if self.store.zustand != ZUSTAND_OK or self.store.konfig is None:
            return
        self.export_ok = False
        if self._export_task is not None and not self._export_task.done():
            self._export_neu = True
            return
        self._export_task = self.hass.async_create_background_task(self._export_lauf(), "tobibox_export")

    async def _export_lauf(self) -> None:
        versuch = 0
        while True:
            if self.store.zustand != ZUSTAND_OK or self.store.konfig is None:
                return
            konfig = self.store.konfig
            am = jetzt_iso()
            self._export_neu = False
            try:
                await self.hass.async_add_executor_job(schreibe_export, self.pfade.export, konfig, am)
            except (OSError, ValueError) as err:
                versuch += 1
                self.export_ok = False
                if self._export_fehler_seit is None:
                    self._export_fehler_seit = jetzt_iso()
                    _LOGGER.warning("Export auf das NAS fehlgeschlagen: %s", err)
                    self.emit("konfig", "export_fehler", {"seit": self._export_fehler_seit, "text": self.t("export_fehler", fehler=str(err))})
                    self.konfig_geaendert()
                    self.benachrichtige("tobibox_export", "benachrichtigung_export_fehler_titel", "benachrichtigung_export_fehler", fehler=str(err))
                warten = EXPORT_WARTEN[versuch - 1] if versuch <= len(EXPORT_WARTEN) else EXPORT_WARTEN_DANACH
                await asyncio.sleep(warten)
                continue
            self.store.export_geschrieben_am = am
            self.store.speichern_verzoegert(1.0)
            if self.store.konfig is not konfig or self._export_neu:
                versuch = 0
                continue  # inzwischen gab es eine neuere Revision
            self.export_ok = True
            if self._export_fehler_seit is not None:
                self._export_fehler_seit = None
                self.benachrichtigung_entfernen("tobibox_export")
                self.emit("konfig", "export_ok", {"export_geschrieben_am": am})
            self.konfig_geaendert()
            return

    # --- Start: Zustand der Konfiguration (Vertrag W, Abschnitt 13) ---------------------------------------------------

    async def _warte_auf_status(self, wartezeit: float) -> None:
        """Wartet auf die dauerhaften ``status``-Nachrichten aller Boxen (höchstens ``wartezeit``)."""
        ende = self.hass.loop.time() + wartezeit
        while self.hass.loop.time() < ende:
            if all(z.status is not None for z in self.mqtt.boxen.values()):
                return
            await asyncio.sleep(min(0.05, max(0.0, ende - self.hass.loop.time())))

    async def _start_pruefung(self) -> None:
        try:
            await self._bestimme_zustand()
        except asyncio.CancelledError:
            raise
        except Exception:
            _LOGGER.exception("Prüfung des Speichers beim Start fehlgeschlagen")
            if self.store.zustand != ZUSTAND_OK:
                self.store.zustand = ZUSTAND_LEER_NEU
        finally:
            self.start_fertig.set()
        if self.store.zustand == ZUSTAND_OK:
            await self.nachholen()
            if not self.export_ok:
                self.export_planen()
        # die erste Prüfung der Freigabe und des Eingangs
        with contextlib.suppress(Exception):
            await self._timer_pruefung(None)
        await self.auswahl_neu_berechnen()  # Start von HA (Design 4.3): erst nach der ersten Prüfung, vorher tut es still nichts
        self.cover.nachholen_beim_start()  # einmal, im Hintergrund, nur Einträge ohne Marke (Vertrag W, 14.3)
        self.dauer.nachholen_beim_start()  # einmal, im Hintergrund, nur Folgen mit unvollständigem Eintrag (Dauer, Kapitel, Codecs; Vertrag W, 14.7)
        try:
            await self.online.beim_start()  # offene Änderungen klären, Verwaistes wegräumen, Läufe als „abgebrochen“ schließen (Design 6.3, 7.3)
        except Exception:
            _LOGGER.exception("Online-Suche: Aufräumen beim Start fehlgeschlagen")
        self.hoerkopie.beim_start()  # ``*.part`` löschen, Verwaistes wegräumen (nur nach gelungener Prüfung; Vertrag W, 14.8)
        self.boxkopie.beim_start()  # Bestandslauf der Box-Kopien planen (verzögert; Aufräumen und „wiedergefunden“ macht der Lauf)
        with contextlib.suppress(Exception):
            await self.hoerstellen.bereinige_beim_start()  # unbekannte Benutzer, gelöschte Serien und Folgen (Vertrag W, 14.6)

    async def _bestimme_zustand(self) -> None:
        store = self.store
        export = await self.hass.async_add_executor_job(lese_export, self.pfade.export)
        if store.konfig is None:
            if self.mqtt.ist_verbunden() or self.mqtt.boxen:
                with contextlib.suppress(Exception):
                    await ha_mqtt.async_wait_for_mqtt_client(self.hass)
            await self._warte_auf_status(START_WARTEN)
            box_hat_liste = any(
                ((z.status or {}).get("konfig") or {}).get("liste_id") for z in self.mqtt.boxen.values()
            )
            if export.status == "fehlt" and not box_hat_liste and not store.war_konfiguriert:
                # Erststart: neue Liste anlegen und veröffentlichen
                store.setze_liste(neue_konfig())
                store.zustand = ZUSTAND_OK
                await store.async_speichern()
                await self.mqtt.veroeffentliche_konfig()
                self.export_planen()
                self.konfig_geaendert()
                return
            store.zustand = ZUSTAND_LEER_NEU
            self.konfig_geaendert()
            return
        self.export_ok = (
            export.status == "ok"
            and export.konfig is not None
            and (export.konfig["liste_id"], export.konfig["revision"]) == (store.konfig["liste_id"], store.konfig["revision"])
        )
        if export_ist_neuer(export, store.konfig, store.export_geschrieben_am):
            store.zustand = ZUSTAND_EXPORT_NEUER
        else:
            store.zustand = ZUSTAND_OK
        self.konfig_geaendert()

    # --- Wege aus leer_neu und export_neuer -------------------------------------------------------------------

    async def konfig_export_lesen(self, stand: int | None = None) -> dict[str, Any]:
        """``stand``: ein früherer Stand der Liste (``export/config.<stand>.json``, Vertrag W, 2.4); ``None`` = der aktuelle Export."""
        export = await self.hass.async_add_executor_job(lese_export, self.pfade.export, stand)
        if export.status == "unerreichbar":
            raise TobiboxFehler("medien_nicht_erreichbar")
        if stand is not None and export.status == "fehlt":
            raise TobiboxFehler("export_nicht_gefunden")
        aus: dict[str, Any] = {
            "vorhanden": False,
            "liste_id": None,
            "revision": None,
            "exportiert_am": None,
            "anzahl_zuordnungen": None,
            "anzahl_fenster": None,
            "neuer_als_ha": False,
            "konfig": self.konfig_stand(),
        }
        if export.status == "ok" and export.konfig is not None:
            k = export.konfig
            aus.update(
                {
                    "vorhanden": True,
                    "liste_id": k["liste_id"],
                    "revision": k["revision"],
                    "exportiert_am": export.exportiert_am,
                    "anzahl_zuordnungen": len(k["zuordnungen"]),
                    "anzahl_fenster": len(k["leise_zeiten"]["fenster"]),
                    "neuer_als_ha": stand is None
                    and (True if self.store.konfig is None else export_ist_neuer(export, self.store.konfig, self.store.export_geschrieben_am)),
                }
            )
        aus["staende"] = await self.hass.async_add_executor_job(lese_staende, self.pfade.export)
        return aus

    async def konfig_aus_export(self, stand: int | None = None) -> dict[str, Any]:
        """Holt die Konfiguration aus dem Export zurück: neue Listen-ID, Revision 1, ``zustand=ok`` (Vertrag W, Nr. 32).

        Mit ``stand`` aus einem früheren Stand der Liste (2.4)."""
        export = await self.hass.async_add_executor_job(lese_export, self.pfade.export, stand)
        if export.status == "unerreichbar":
            raise TobiboxFehler("medien_nicht_erreichbar")
        if export.status == "fehlt":
            raise TobiboxFehler("export_nicht_gefunden")
        if export.status != "ok" or export.konfig is None:
            raise TobiboxFehler("export_ungueltig")
        alt = export.konfig
        einstellungen = {k: alt[k] for k in ("leise_zeiten", "gute_nacht", "ton_pegel", "hinweis_pegel", "lesezeichen_tage") if k in alt}
        async with self.store.sperre:
            neu = neue_konfig(alt["zuordnungen"], einstellungen)
            await self._setze_neue_liste(neu)
        veroeffentlicht = await self.mqtt.veroeffentliche_konfig()
        self.export_planen()
        self.konfig_geaendert()
        await self.auswahl_neu_berechnen()  # neue Listen-ID: die Auswahl wird im selben Schritt neu gerechnet, nie aus einer Datei übernommen (4.5)
        return {
            "konfig": self.konfig_stand(),
            "veroeffentlicht": veroeffentlicht,
            "uebernommen": {"zuordnungen": len(neu["zuordnungen"]), "fenster": len(neu["leise_zeiten"]["fenster"])},
        }

    async def liste_neu_ausrollen(self) -> dict[str, Any]:
        """Neue Listen-ID, Revision 1, gleiche Zuordnungen und Einstellungen; in jedem Zustand erlaubt (Vertrag W, Nr. 23)."""
        async with self.store.sperre:
            alt = self.store.konfig
            if alt is not None:
                einstellungen = {k: alt[k] for k in ("leise_zeiten", "gute_nacht", "ton_pegel", "hinweis_pegel", "lesezeichen_tage") if k in alt}
                neu = neue_konfig(alt["zuordnungen"], einstellungen)
            else:
                neu = neue_konfig()
            await self._setze_neue_liste(neu)
        veroeffentlicht = await self.mqtt.veroeffentliche_konfig()
        self.export_planen()
        self.konfig_geaendert()
        await self.auswahl_neu_berechnen()  # neue Listen-ID: die Auswahl im selben Schritt neu (4.5)
        return {"konfig": self.konfig_stand(), "veroeffentlicht": veroeffentlicht}

    async def _setze_neue_liste(self, neu: dict[str, Any]) -> None:
        """Unter ``store.sperre`` aufrufen."""
        store = self.store
        alt_konfig, alt_zustand = store.konfig, store.zustand
        store.setze_liste(neu)
        store.zustand = ZUSTAND_OK
        store.veroeffentlicht_stand = None
        try:
            await store.async_speichern()
        except Exception:
            store.konfig, store.zustand = alt_konfig, alt_zustand
            raise

    # --- Neue Tobies (Weg A) -----------------------------------------------------------------------------------

    async def neue_kennung(self, box: str, uid: str, daten: dict[str, Any]) -> None:
        """Eine Kennung wurde auf ``tobibox/<box>/unknown/<uid>`` gemeldet (Vertrag W, 3.4 und 6.1)."""
        store = self.store
        zuletzt, art = daten["zuletzt"], daten["art"]
        if art == "gelernt":
            await self.lernmodus.on_gelernt(box, uid, daten)
            return
        bekannt_in_liste = store.konfig is not None and uid in store.konfig["zuordnungen"]
        if bekannt_in_liste:
            await self.mqtt.sende_ack(box, uid, zuletzt, art, "bekannt")
            return
        # Warteschlange „nächster neuer Tobie“ (Vertrag W, 3.13): nur eine unbekannte Kennung, nie umhängen
        if await self.warteschlange.abgleich(box, uid):
            await self.mqtt.sende_ack(box, uid, zuletzt, art, "bekannt")
            return
        ereignis, eintrag = store.neue_tobies_melden(box, uid, daten)
        self.emit("neue_tobies", ereignis, {"eintrag": eintrag})
        await self.mqtt.sende_ack(box, uid, zuletzt, art, "neu" if ereignis == "neu" else "bekannt")

    def kennung_bekannt(self, uid: str) -> bool:
        """Ist die Kennung gemeldet (``neue_tobies``), schon zugeordnet oder Ergebnis eines Lernmodus? (Vertrag W, 2.4)"""
        k = self.store.konfig
        if uid in self.store.neue_tobies or (k is not None and uid in k["zuordnungen"]):
            return True
        if any(e.get("uid") == uid for e in self.store.lern_verlauf):
            return True
        return any(v.uid == uid for v in self.lernmodus.vorgaenge.values())

    def kennung_zugeordnet(self, uid: str) -> None:
        if self.store.neue_tobies_entfernen(uid):
            self.emit("neue_tobies", "entfernt", {"uid": uid, "grund": "zugeordnet"})

    def neue_tobies_liste(self, limit: int, offset: int) -> dict[str, Any]:
        alle = self.store.neue_tobies_liste()
        return {"eintraege": alle[offset : offset + limit], "gesamt": len(alle)}

    def neue_tobies_verwerfen(self, uid: str) -> dict[str, Any]:
        if not RE_UID.match(uid):
            raise TobiboxFehler("kennung_ungueltig")
        entfernt = self.store.neue_tobies_entfernen(uid)
        if entfernt:
            self.emit("neue_tobies", "entfernt", {"uid": uid, "grund": "verworfen"})
        return {"entfernt": entfernt}

    # --- Zuordnungen -------------------------------------------------------------------------------------------------

    async def pruefe_ziel(self, roh: Any, *, lernmodus: bool = False) -> dict[str, Any]:
        """Prüft ein ``ziel`` (Vertrag W, 3.5): Struktur, Serie, Folge, Aktion."""
        try:
            ziel = pruefe_ziel(roh, "ziel")
        except Ungueltig as err:
            raise TobiboxFehler("ziel_ungueltig") from err
        if ziel["typ"] == "aktion":
            return ziel
        await self.medien._stelle_geprueft_sicher()
        info = self.medien.serien.get(ziel["serie"])
        if info is None:
            raise TobiboxFehler("serie_nicht_gefunden")
        if ziel["typ"] == "folge" and ziel["folge"] not in info.serie.folgen:
            raise TobiboxFehler("folge_nicht_gefunden")
        return ziel

    @staticmethod
    def vorher_aendern(uid: str, alt: dict[str, Any] | None, neu: dict[str, Any] | None) -> Callable[[dict[str, dict[str, Any]]], None]:
        """K6 (Vertrag W, 3.5): Pflege von ``store.vorher`` bei einer Änderung des Ziels von ``uid`` (``alt`` -> ``neu``).

        Neu angelegt (``alt`` ist ``None``) oder entfernt (``neu`` ist ``None``): kein ``vorher``. Anderes Ziel: ``vorher`` = das alte Ziel
        mit der Zeit. Zurück auf das ``vorher``-Ziel („Zurückstellen“, „Rückgängig“): ``vorher`` wieder weg. Gleiches Ziel: unverändert."""

        def anwenden(v: dict[str, dict[str, Any]]) -> None:
            if alt is None or neu is None:
                v.pop(uid, None)
            elif alt != neu:
                if (v.get(uid) or {}).get("ziel") == neu:
                    v.pop(uid, None)
                else:
                    v[uid] = {"ziel": dict(alt), "am": jetzt_iso()}

        return anwenden

    async def zuordnung_setzen(
        self,
        uid: str,
        ziel_roh: Any,
        name: Any = FEHLT,
        ueberschreiben: bool = False,
        erwartet_ziel: Any = FEHLT,
        nutzer: Nutzer | None = None,
    ) -> dict[str, Any]:
        if not ist_admin(nutzer) and ueberschreiben and erwartet_ziel is FEHLT:  # Schutz, Vertrag W, 2.4
            raise TobiboxFehler("unauthorized")
        if not isinstance(uid, str) or not RE_UID.match(uid):
            raise TobiboxFehler("kennung_ungueltig")
        if not ist_admin(nutzer) and not self.kennung_bekannt(uid):
            raise TobiboxFehler("kennung_ungueltig")
        if self.store.zustand != ZUSTAND_OK:
            raise TobiboxFehler("konfig_nicht_bereit")
        self.schutz.liste_pruefen(nutzer)
        ziel = await self.pruefe_ziel(ziel_roh)
        name_neu: Any = FEHLT
        if name is None:
            name_neu = None
        elif name is not FEHLT:
            name_neu = name_pruefen(name, TOBIE_NAME_MAX)
        erwartet: Any = FEHLT
        if erwartet_ziel is not FEHLT:
            if erwartet_ziel is None:
                erwartet = None
            else:
                try:
                    erwartet = pruefe_ziel(erwartet_ziel, "erwartet_ziel")
                except Ungueltig as err:
                    raise TobiboxFehler("ziel_ungueltig") from err

        alt_ziel: dict[str, Any] | None = None

        def setze(k: dict[str, Any]) -> None:
            nonlocal alt_ziel
            bestehend = k["zuordnungen"].get(uid)
            aktuell = bestehend["ziel"] if bestehend else None
            alt_ziel = dict(aktuell) if aktuell else None
            if erwartet is not FEHLT:
                if erwartet != aktuell:
                    raise TobiboxFehler("zuordnung_geaendert")
            elif aktuell is not None and aktuell != ziel and not ueberschreiben:
                raise TobiboxFehler("zuordnung_existiert")
            eintrag: dict[str, Any] = {"ziel": dict(ziel)}
            alter_name = (bestehend or {}).get("name")
            neuer = alter_name if name_neu is FEHLT else name_neu
            if neuer:
                eintrag["name"] = neuer
            # Vertrag W 12.11.: ``angelegt_am`` setzt das **Anlegen**; ändert man eine bestehende Zuordnung, bleibt der alte Wert (V-5).
            # (Eine bestehende ohne Zeitstempel bekommt keinen: sie ist nicht neu.)
            if bestehend is None:
                eintrag["angelegt_am"] = jetzt_iso()
            elif bestehend.get("angelegt_am"):
                eintrag["angelegt_am"] = bestehend["angelegt_am"]
            k["zuordnungen"][uid] = eintrag

        erg = await self.aendere_konfig(setze, mit_vorher=lambda v: self.vorher_aendern(uid, alt_ziel, ziel)(v))
        self.schutz.liste_gebucht(nutzer)
        self.kennung_zugeordnet(uid)
        return erg

    async def zuordnung_entfernen(
        self, uid: str, erwartet_ziel: Any = FEHLT, nutzer: Nutzer | None = None, als_neu: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """``zuordnung/remove``. ``als_neu`` (``{"box": …}``, Fähigkeit ``zuordnung_rueckgaengig``, Vertrag W, 3.5): wurde etwas
        entfernt, kommt die Kennung als neuer Tobie wieder in „Neue Tobies“ (Ereignis ``neue_tobies``)."""
        if not ist_admin(nutzer) and erwartet_ziel is FEHLT:  # Schutz, Vertrag W, 2.4
            raise TobiboxFehler("unauthorized")
        if not isinstance(uid, str) or not RE_UID.match(uid):
            raise TobiboxFehler("kennung_ungueltig")
        if self.store.zustand != ZUSTAND_OK:
            raise TobiboxFehler("konfig_nicht_bereit")
        if als_neu is not None and als_neu.get("box") not in self.boxen:
            raise TobiboxFehler("box_unbekannt")
        self.schutz.liste_pruefen(nutzer)
        erwartet: Any = FEHLT
        if erwartet_ziel is not FEHLT:
            try:
                erwartet = None if erwartet_ziel is None else pruefe_ziel(erwartet_ziel, "erwartet_ziel")
            except Ungueltig as err:
                raise TobiboxFehler("ziel_ungueltig") from err

        def entferne(k: dict[str, Any]) -> None:
            bestehend = k["zuordnungen"].get(uid)
            if erwartet is not FEHLT and erwartet != (bestehend["ziel"] if bestehend else None):
                raise TobiboxFehler("zuordnung_geaendert")
            k["zuordnungen"].pop(uid, None)

        erg = await self.aendere_konfig(entferne, mit_vorher=self.vorher_aendern(uid, {}, None))
        self.schutz.liste_gebucht(nutzer)
        if als_neu is not None and erg["geaendert"]:
            jetzt = jetzt_iso()
            ereignis, eintrag = self.store.neue_tobies_melden(
                als_neu["box"], uid, {"zuerst": jetzt, "zuletzt": jetzt, "anzahl": 1, "zeit_ok": True}
            )
            self.emit("neue_tobies", ereignis, {"eintrag": eintrag})
        return erg

    async def zuordnung_liste(
        self,
        serie_id: str | None,
        limit: int,
        offset: int,
        uid: str | None = None,
        text: str | None = None,
        neu: bool = False,
    ) -> dict[str, Any]:
        """``zuordnung/list``. ``text``: Tobie-Name oder Ziel enthält die Wörter (ohne Groß-/Kleinschreibung und Umlaute);
        ``neu``: zuletzt angelegt zuerst (nach ``angelegt_am``; Zuordnungen ohne Zeitstempel folgen, nach Kennung)."""
        if self.medien.geprueft_am is None:
            with contextlib.suppress(TobiboxFehler):
                await self.medien._stelle_geprueft_sicher()
        k = self.store.konfig
        worte = suchworte(text) if text else []
        eintraege: list[dict[str, Any]] = []
        for z_uid, z in sorted((k["zuordnungen"] if k else {}).items()):
            ziel = z["ziel"]
            if uid is not None and z_uid != uid:  # Filter ``uid``: genau eine Zuordnung (Erweiterung v1.1, 09.11.)
                continue
            if serie_id is not None and not (ziel["typ"] in ("serie", "folge") and ziel.get("serie") == serie_id):
                continue
            info = self.medien.serien.get(ziel.get("serie", "")) if ziel["typ"] in ("serie", "folge") else None
            eintrag = {
                "uid": z_uid,
                "name": z.get("name"),
                "ziel": ziel,
                "serie_name": info.serie.name if info else None,
                "folge_anzeige": None,
                "folge_vorhanden": None,
                "cover_stand": info.cover_stand if info else None,  # K8: Cover der Serie; Gute Nacht/Aktion: null
            }
            if ziel["typ"] == "folge":
                vorhanden = bool(info) and ziel["folge"] in info.serie.folgen
                eintrag["folge_vorhanden"] = vorhanden
                eintrag["folge_anzeige"] = info.serie.anzeige(ziel["folge"]) if vorhanden else None
            if z.get("angelegt_am"):
                eintrag["angelegt_am"] = z["angelegt_am"]
            v = self.store.vorher.get(z_uid)  # K6: nur aus dem HA-Speicher, nie aus der Konfiguration der Box
            eintrag["vorher"] = {"ziel": dict(v["ziel"]), "am": v["am"]} if v else None
            if worte:
                heu = suchform(" ".join(str(x) for x in (z.get("name"), self.ziel_text(ziel), eintrag["serie_name"], eintrag["folge_anzeige"]) if x))
                if not passt(worte, heu):
                    continue
            eintraege.append(eintrag)
        if neu:  # stabil: erst nach Kennung (so waren sie schon), dann nach Zeitstempel, neueste zuerst
            eintraege.sort(key=lambda e: e.get("angelegt_am") or "", reverse=True)
        return {"konfig": self.konfig_stand(), "zuordnungen": eintraege[offset : offset + limit], "gesamt": len(eintraege)}

    # --- Einstellungen (AP 4.7) und Konfig-Stand lesen (Erweiterung v1.1) --------------------------------------------

    def konfig_lesen(self) -> dict[str, Any]:
        """``tobibox/konfig/get``: nur der Konfig-Stand (Erweiterung v1.1, 09.11.)."""
        return {"konfig": self.konfig_stand()}

    def einstellungen_lesen(self) -> dict[str, Any]:
        """``tobibox/einstellungen/get``: Leise-Zeiten, Gute Nacht, ``lesezeichen_tage`` (und ``hinweis_pegel``, wenn gesetzt)."""
        k = self.store.konfig
        if k is None:  # leerer Speicher (Zustand ``leer_neu``): es gibt noch nichts zu zeigen
            raise TobiboxFehler("konfig_nicht_bereit")
        return {**einstellungen_aus(k), **self.auswahl.einstellungen_felder(), "konfig": self.konfig_stand()}

    async def einstellungen_setzen(
        self,
        leise_zeiten: Any = FEHLT,
        gute_nacht: Any = FEHLT,
        lesezeichen_tage: Any = FEHLT,
        *,
        teilweise: bool = False,
        nutzer: Nutzer | None = None,
        erwartet_revision: int | None = None,
        auswahl_alter: Any = FEHLT,
        nur_pruefen: Any = FEHLT,
    ) -> dict[str, Any]:
        """``tobibox/einstellungen/set``: setzt ganze Objekte und/oder ``lesezeichen_tage`` und/oder ``auswahl_alter``.

        Die Prüfung ist die der Box (``store.pruefe_*``); ist irgendein Teil ungültig, wird **nichts** geändert
        (``einstellung_ungueltig``, der Pfad steht im Klartext). ``teilweise`` (HA-Aktionen): Felder, die fehlen,
        bleiben wie sie sind, statt dass die Aktion das ganze Objekt ersetzt. Eine Änderung erhöht die Revision
        und geht an ``tobibox/config``; dieselben Werte wie schon gespeichert ergeben ``geaendert=false``.

        Schutz (Vertrag W, 2.4): ``lesezeichen_tage``, ``auswahl_alter`` und ``nur_pruefen`` nur für Administratoren (sonst ``unauthorized``); für
        Nicht-Administratoren bleibt die gespeicherte ``leise_zeiten.zeitzone`` (der Wert im Objekt wird ignoriert); ``erwartet_revision`` muss die
        aktuelle Revision sein (``stand_veraltet``).

        Auswahl je Box (3.11): ``auswahl_alter`` (0 bis 18 oder ``None`` = aus) liegt in ``auswahl.json``, **nicht** in der Konfiguration (keine neue
        Revision, kein ``tobibox/config``, kein Export). ``nur_pruefen=True`` speichert und veröffentlicht nichts und liefert ``entfaellt``."""
        if leise_zeiten is FEHLT and gute_nacht is FEHLT and lesezeichen_tage is FEHLT and auswahl_alter is FEHLT:
            raise TobiboxFehler("invalid_format")
        if not ist_admin(nutzer) and (lesezeichen_tage is not FEHLT or auswahl_alter is not FEHLT or nur_pruefen is not FEHLT):
            raise TobiboxFehler("unauthorized")
        if auswahl_alter is not FEHLT and auswahl_alter is not None and not (
            isinstance(auswahl_alter, int) and not isinstance(auswahl_alter, bool) and 0 <= auswahl_alter <= AUSWAHL_ALTER_MAX
        ):
            raise TobiboxFehler("invalid_format")
        if nur_pruefen is not FEHLT and not isinstance(nur_pruefen, bool):
            raise TobiboxFehler("invalid_format")
        if nur_pruefen is True:
            if auswahl_alter is FEHLT:
                raise TobiboxFehler("invalid_format")  # es gibt nichts zu prüfen
            k = self.store.konfig
            if k is None:
                raise TobiboxFehler("konfig_nicht_bereit")
            return {
                "geaendert": False,
                "konfig": self.konfig_stand(),
                "veroeffentlicht": None,
                **einstellungen_aus(k),
                "auswahl_alter": self.auswahl.alter,
                "entfaellt": await self.auswahl.vorschau_alter(auswahl_alter),
            }
        # AW2-Annahme: ``nur_pruefen`` ohne ``auswahl_alter`` ist ``invalid_format`` (nichts zu prüfen); nur ``auswahl_alter`` außerhalb des Zustands ``ok`` gibt
        # ``konfig_nicht_bereit`` (wie jede Einstellung); mit ``nur_pruefen`` bleiben die übrigen Eingaben unbeachtet
        konfig_teil = not (leise_zeiten is FEHLT and gute_nacht is FEHLT and lesezeichen_tage is FEHLT)
        if self.store.zustand == ZUSTAND_OK and konfig_teil:
            self.schutz.liste_pruefen(nutzer)

        def setze(k: dict[str, Any]) -> None:
            if erwartet_revision is not None and erwartet_revision != k["revision"]:
                raise TobiboxFehler("stand_veraltet")
            try:
                if leise_zeiten is not FEHLT:
                    lz = leise_zeiten
                    if not ist_admin(nutzer) and isinstance(lz, dict):
                        lz = {**lz, "zeitzone": k["leise_zeiten"]["zeitzone"]}
                    neu = {**k["leise_zeiten"], **lz} if teilweise and isinstance(lz, dict) else lz
                    k["leise_zeiten"] = pruefe_leise_zeiten(neu)
                if gute_nacht is not FEHLT:
                    neu = {**k["gute_nacht"], **gute_nacht} if teilweise and isinstance(gute_nacht, dict) else gute_nacht
                    k["gute_nacht"] = pruefe_gute_nacht(neu)
                if lesezeichen_tage is not FEHLT:
                    k["lesezeichen_tage"] = pruefe_lesezeichen_tage(lesezeichen_tage)
            except Ungueltig as err:
                raise TobiboxFehler("einstellung_ungueltig", pfad=err.pfad) from err

        if konfig_teil:
            # CH-8: mit ``auswahl_alter`` zusammen rechnet HA erst am Ende, einmal: eine Rechnung, eine Revision
            async with self.auswahl.angehalten() if auswahl_alter is not FEHLT else contextlib.nullcontext():
                erg = await self.aendere_konfig(setze)
                self.schutz.liste_gebucht(nutzer)
                if auswahl_alter is not FEHLT:
                    await self.auswahl.setze_alter(auswahl_alter)
        else:  # nur ``auswahl_alter``: die Konfiguration bleibt unberührt (``konfig`` und ``veroeffentlicht`` betreffen allein sie)
            if self.store.zustand != ZUSTAND_OK or self.store.konfig is None:
                raise TobiboxFehler("konfig_nicht_bereit")
            erg = {"geaendert": False, "konfig": self.konfig_stand(), "veroeffentlicht": None}
            if await self.auswahl.setze_alter(auswahl_alter):
                erg = {**erg, "geaendert": True}
        assert self.store.konfig is not None  # aendere_konfig hat sonst konfig_nicht_bereit geworfen
        return {**erg, **einstellungen_aus(self.store.konfig), "auswahl_alter": self.auswahl.alter}

    # --- hello -------------------------------------------------------------------------------------------------------

    def faehigkeiten(self) -> list[str]:
        """``hello.faehigkeiten``; ``hoerkopie`` nur, wenn ``ffmpeg`` da ist, ``gehoert`` nur, wenn ``gehoert.sqlite`` offen ist (Vertrag W, 14.1)."""
        return [
            *FAEHIGKEITEN,
            *(["gehoert"] if self.gehoert.verfuegbar else []),
            *(["hoerkopie"] if self.hoerkopie.verfuegbar else []),
            *(["boxkopie"] if self.boxkopie.verfuegbar else []),
        ]

    def hello(self, v: int, ist_admin: bool) -> dict[str, Any]:
        grenzen_kopie: dict[str, Any] = (
            {
                "hoerkopie_kbit": HOERKOPIE_KBIT,
                "hoerkopie_dauer_max_s": DAUER_DECKEL_S,
                "hoerkopie_schlange": self.hoerkopie.schlange_zaehler(),  # der Zähler für „Technik“ (Design 5.9)
            }
            if self.hoerkopie.verfuegbar
            else {}
        )
        grenzen_boxkopie: dict[str, Any] = {"boxkopie_grund": self.boxkopie.grund}  # immer (Vertrag W, 14.1, P51)
        if self.boxkopie.verfuegbar:
            grenzen_boxkopie["boxkopie_schlange"] = self.boxkopie.schlange_zaehler()  # ohne Höchstwerte (P40)
        return {
            "v": VERTRAG_V,
            "version": self.version,
            "darf_schreiben": ist_admin,
            "faehigkeiten": self.faehigkeiten(),
            "boxen": list(self.boxen),
            "box_anzeigen": {b: self.box_anzeige(b) for b in self.boxen},
            "konfig": self.konfig_stand(),
            "grenzen": {
                "upload_max_bytes": self.upload_max_bytes,
                "upload_block_bytes": UPLOAD_BLOCK_BYTES,
                "upload_parallel": UPLOAD_PARALLEL,
                "endungen": list(ENDUNGEN),
                "serie_name_max": SERIE_NAME_MAX,
                "folge_anzeige_max": FOLGE_ANZEIGE_MAX,
                "tobie_name_max": TOBIE_NAME_MAX,
                "name_max_bytes": 255,
                "limit_max": LIMIT_MAX,
                "warteschlange_max": WARTESCHLANGE_MAX,
                "audio_verbindungen_je_benutzer": AUDIO_VERBINDUNGEN_JE_BENUTZER,  # Fähigkeit ``reinhoeren`` (Vertrag W, 14.10)
                **grenzen_kopie,  # Fähigkeit ``hoerkopie``
                **grenzen_boxkopie,  # Fähigkeit ``boxkopie`` (Schneller Start)
            },
        }

    # --- anfrage_id (Vertrag W, 2.2) ---------------------------------------------------------------------------------

    async def mit_anfrage_id(
        self, anfrage_id: str | None, befehl: str, felder: dict[str, Any], func: Callable[[], Awaitable[Any]]
    ) -> Any:
        """Führt ``func`` höchstens einmal je ``anfrage_id`` aus; nur Erfolge werden gemerkt (10 min, 100 Stück)."""
        if not anfrage_id:
            return await func()
        jetzt_s = self.hass.loop.time()
        for k in [k for k, v in self._anfragen.items() if jetzt_s - v[3] > ANFRAGE_ID_DAUER_S]:
            del self._anfragen[k]
        fingerabdruck = json.dumps(felder, sort_keys=True, default=str)
        gemerkt = self._anfragen.get(anfrage_id)
        if gemerkt is not None:
            if gemerkt[0] != befehl or gemerkt[1] != fingerabdruck:
                raise TobiboxFehler("anfrage_id_konflikt")
            return gemerkt[2]
        laufend = self._anfragen_laufend.get(anfrage_id)
        if laufend is None:
            laufend = self.hass.async_create_task(func(), f"tobibox_{befehl}")
            self._anfragen_laufend[anfrage_id] = laufend
            laufend.add_done_callback(lambda _t: self._anfragen_laufend.pop(anfrage_id, None))
        erg = await asyncio.shield(laufend)  # nur Erfolge werden gemerkt (Fehler werfen oben)
        if anfrage_id not in self._anfragen:
            self._anfragen[anfrage_id] = (befehl, fingerabdruck, erg, jetzt_s)
            while len(self._anfragen) > ANFRAGE_ID_ANZAHL:
                self._anfragen.popitem(last=False)
        return erg


def _lade_texte() -> dict[str, str]:
    """Die Klartexte aus ``translations/de.json`` (Bereich ``exceptions``)."""
    pfad = Path(__file__).parent / "translations" / "de.json"
    with open(pfad, encoding="utf-8") as f:
        daten = json.load(f)
    return {k: v["message"] for k, v in daten.get("exceptions", {}).items()}
