"""Kommandozeile ``tobibox``: ``tobibox status`` und ``tobibox sim``.

``status`` liest Dateien (Konfiguration, Zustandsverzeichnis, Medienordner,
Ereignisprotokoll) und braucht **keinen laufenden Dienst**. Es verändert nichts
(keine Umbenennung defekter Dateien, kein Aufräumen). Läuft der Dienst, fragt
``status`` ihn zusätzlich über ``sim.sock`` und zeigt den Status-JSON (``core-interface.md``,
Abschnitt 12; ``mqtt-v1.md``, 3.3) und die Prüfpunkte der Status-Karte.

``sim`` ist ein Client des Unix-Sockets ``sim.sock`` im Zustandsverzeichnis (Stufe 2, ``sim.py``):
``learn``, ``learn-abort``, ``ack``, ``card``, seit AP 3.7 ``power`` und ``net``, seit AP 4.8 ``key``, ``knob``, ``headphones`` und ``time``. Exit-Codes von ``sim``: 0 angenommen, 1 abgelehnt, 2 Eingabe,
3 Dienst nicht erreichbar, 4 keine Berechtigung auf ``sim.sock``. ``learn`` und ``card`` prüfen vorab, ob es
Serie und Folge in der Bibliothek gibt; sonst Exit-Code 2 mit den vorhandenen Serien-IDs in der Meldung.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import socket
import sys
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path
from typing import TextIO

from . import __commit__, __version__
from . import config as konfig_modul
from . import dauerspeicher, library, outbox, selftest, store
from .protocol import PROTO_UNTERSTUETZT
from .sim import SOCKET_NAME, SocketPfadZuLang, pruefe_socket_pfad

ENV_KONFIG = "TOBIBOX_CONFIG"
STANDARD_KONFIG = "tobibox.toml"
LOG_LESE_BYTES = 256_000
LETZTE_FEHLER = 5
SOCKET_TIMEOUT_S = 3.0

OK, FEHLER, UNBEKANNT = "ok", "FEHLER", "unbekannt"


def _lese_json(pfad: Path, pruefe):  # type: ignore[no-untyped-def]
    """Nur lesen: gibt (wert, hinweis) zurück; bei fehlender Datei (None, "fehlt")."""
    if not pfad.exists():
        return None, "fehlt"
    try:
        return store.lese_pruefe(pfad, pruefe), ""
    except (store.Ungueltig, OSError) as e:
        return None, f"ungueltig ({e})"


def _log_zeilen(pfad: Path) -> list[dict]:
    """Die letzten Zeilen des Ereignisprotokolls (nur die Endung der Datei lesen)."""
    try:
        with open(pfad, "rb") as f:
            f.seek(0, os.SEEK_END)
            groesse = f.tell()
            f.seek(max(0, groesse - LOG_LESE_BYTES))
            roh = f.read().decode("utf-8", "replace")
    except OSError:
        return []
    zeilen: list[dict] = []
    for z in roh.splitlines():
        try:
            d = json.loads(z)
        except ValueError:
            continue
        if isinstance(d, dict):
            zeilen.append(d)
    return zeilen


def _frage_socket(pfad: Path, zeile: dict) -> dict | None:
    """Eine JSON-Zeile an ``sim.sock`` senden, die Antwortzeile lesen.

    ``None``: Dienst nicht erreichbar. Fehlende Rechte (``PermissionError``) werden weitergereicht:
    Der Dienst läuft dann, gehört aber einem anderen Benutzer. ``SocketPfadZuLang``, wenn der Pfad
    für einen Unix-Socket zu lang ist.
    """
    pruefe_socket_pfad(pfad)
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.settimeout(SOCKET_TIMEOUT_S)
            s.connect(str(pfad))
            s.sendall((json.dumps(zeile) + "\n").encode())
            puffer = b""
            while not puffer.endswith(b"\n"):
                teil = s.recv(65536)
                if not teil:
                    break
                puffer += teil
        antwort = json.loads(puffer.decode("utf-8"))
    except PermissionError:
        raise
    except (OSError, ValueError):
        return None
    return antwort if isinstance(antwort, dict) else None


def frage_dienst(zustand: Path) -> dict | None:
    """Status vom laufenden Dienst (Status-JSON, Prüfpunkte, offene Meldungen) oder ``None``.

    Wirft ``PermissionError``, wenn ``sim.sock`` dem Benutzer nicht offensteht.
    """
    a = _frage_socket(zustand / SOCKET_NAME, {"befehl": "status"})
    if a is None or not a.get("ok"):
        return None
    return {k: v for k, v in a.items() if k != "ok"}


def sammle_status(kfg: konfig_modul.BoxKonfig) -> dict:
    """Prüfpunkte als Wörterbuch (auch für Tests)."""
    # Medien und Speicher misst ``selftest`` (eine Stelle für 12.3); das Lesen schreibt keine Protokollzeilen.
    # B13/B14: die Dauern aus ``var/dauern.json`` nur lesen (``status`` schreibt nie, auch nicht als anderer Benutzer ohne Schreibrecht); ohne Zugriff wie bisher
    messung = selftest.messe(kfg.pfade.medien, dauern=dauerspeicher.DauerSpeicher(kfg.pfade.zustand / dauerspeicher.NAME, nur_lesen=True),
                            teilfolgen=kfg.pfade.zustand / library.TEILFOLGEN_DATEI)
    bib = messung.bibliothek or library.Bibliothek(())

    zustand = kfg.pfade.zustand
    resume, r_hinweis = _lese_json(zustand / "resume.json", store.parse_resume)
    cfg, c_hinweis = _lese_json(zustand / "config.json", store.parse_konfig)

    log_zeilen: list[dict] = []
    log_hinweis = ""
    if kfg.protokoll.ziel == "datei" and kfg.protokoll.datei is not None:
        log_zeilen = _log_zeilen(kfg.protokoll.datei)
        if not log_zeilen:
            log_hinweis = f"keine Zeilen in {kfg.protokoll.datei}"
    else:
        log_hinweis = "Protokoll geht nach stdout; am Pi: journalctl -u tobiboxd"

    fehler = [z for z in log_zeilen if z.get("ebene") == "ERROR"][-LETZTE_FEHLER:]
    offen, o_hinweis = _lese_json(zustand / outbox.NAME, outbox._parse)
    pfad_fehler = None
    try:
        live = frage_dienst(zustand)
        keine_rechte = False
    except PermissionError:
        live, keine_rechte = None, True
    except SocketPfadZuLang as e:
        live, keine_rechte, pfad_fehler = None, False, str(e)

    leser_zeilen = [z for z in log_zeilen if z.get("baustein") == "reader"]
    live_leser = live["status"].get("leser") if live is not None and isinstance(live.get("status"), dict) else None
    if live_leser is not None:
        # Ü3-B1: läuft der Dienst, gilt sein Prüfpunkt (das Protokoll geht am Pi nach stdout/journal, nicht in eine Datei)
        leser = {"zustand": OK if live_leser in ("ok", "simulation") else FEHLER if live_leser == "fehler" else UNBEKANNT,
                 "letztes": f"laut Dienst: {live_leser}"}
    elif leser_zeilen:
        letzte = leser_zeilen[-1]
        leser = {"zustand": FEHLER if letzte.get("ebene") == "ERROR" else OK,
                 "letztes": f"{letzte.get('ereignis')} ({letzte.get('zeit')})"}
    else:
        leser = {"zustand": UNBEKANNT, "letztes": "kein Leser-Ereignis im Protokoll (Dienst läuft nicht?)"}

    folgen = sum(len(s.folgen) for s in bib.serien)
    medien_ok = selftest.pruefe_medien(messung.serien).ok
    if live is not None:
        dienst = "läuft (Status vom Dienst über sim.sock)"
    elif pfad_fehler:
        dienst = f"nicht erreichbar: {pfad_fehler}"
    elif keine_rechte:
        dienst = "keine Berechtigung auf sim.sock (gehört dem Dienst-Benutzer): Zustand aus Dateien"
    else:
        dienst = "nicht erreichbar (sim.sock): Zustand aus Dateien, kein laufender Dienst nötig"
    return {
        "dienst": dienst,
        "live": live,
        "offene_meldungen": (
            [{"uid": u, "art": e.art, "anzahl": e.anzahl, "zuletzt": e.zuletzt} for u, e in offen.items()]
            if offen is not None
            else ([] if o_hinweis == "fehlt" else o_hinweis)
        ),
        "leser": leser,
        "medien": {
            "zustand": OK if medien_ok else FEHLER,
            "pfad": str(kfg.pfade.medien),
            "serien": len(bib.serien),
            "folgen": folgen,
        },
        "speicher": {
            "zustand": OK if (r_hinweis in ("", "fehlt") and c_hinweis in ("", "fehlt")) else FEHLER,
            "pfad": str(zustand),
            "resume": f"{len(resume)} Zeiger" if resume is not None else r_hinweis,
            "config": f"Revision {cfg.revision}, {len(cfg.zuordnungen)} Zuordnungen" if cfg is not None else c_hinweis,
        },
        "letzte_fehler": [
            f"{z.get('zeit')} {z.get('baustein')}/{z.get('ereignis')} {z.get('meldung', '')}".rstrip() for z in fehler
        ],
        "protokoll": log_hinweis or str(kfg.protokoll.datei),
        "eingerichtet": {
            "ha": f"{kfg.mqtt.box_id}@{kfg.mqtt.host}:{kfg.mqtt.port}" if kfg.mqtt is not None else None,
            "netz": kfg.netz.quelle if kfg.netz is not None else None,
            "strom": kfg.strom.quelle if kfg.strom is not None else None,
            "sync": f"{kfg.sync.host}/{kfg.sync.modul}" if kfg.sync is not None else None,
        },
        "versionen": {"tobibox": __version__, "commit": __commit__, "protokoll": max(PROTO_UNTERSTUETZT), "python": platform.python_version()},
    }


def _offen_zeile(offen: list | str) -> str:
    if isinstance(offen, str):
        return f"Meldungen: {offen}"
    if not offen:
        return "Meldungen: keine offen (unknown.json)"
    return "Meldungen: " + ", ".join(f"{m['uid']} ({m['art']}, {m['anzahl']}x)" for m in offen) + " warten auf Bestätigung"


def _verbindungs_zeilen(v: dict | None) -> list[str]:
    """HA-Verbindung, Netz, Akku und Sync (AP 3.7), je eine Zeile; ohne Angaben vom Dienst keine."""
    if not v:
        return []
    ha = v["ha"]
    ha_text = "nicht eingerichtet ([mqtt] fehlt)" if not ha["eingerichtet"] else ("verbunden" if ha["verbunden"] else "getrennt")
    st = v["strom"]
    if not st["eingerichtet"] and st["akku_prozent"] is None:
        strom_text = "nicht eingerichtet ([strom] fehlt)"
    else:
        akku = "unbekannt" if st["akku_prozent"] is None else f"{st['akku_prozent']} %"
        lader = {True: "am Lader", False: "nicht am Lader", None: "Lader unbekannt"}[st["lader"]]
        strom_text = f"{akku}, {lader}"
    sy = v["sync"]
    if not sy["eingerichtet"]:
        sync_text = "nicht eingerichtet ([sync] fehlt)"
    elif sy["zustand"] == "laeuft":
        f = sy.get("fortschritt")
        sync_text = "läuft" + (f", {f['prozent']} % ({f['dateien']} Dateien)" if f else "")
    else:
        ende = f", zuletzt {sy['letzter_ende']}: {sy['ergebnis']}" if sy.get("letzter_ende") else ", noch nie gelaufen"
        grund = f" ({sy['grund']})" if sy.get("grund") else ""
        neu = f", {sy['neu']} neu" if sy.get("ergebnis") == "ok" else ""
        sync_text = f"{sy['zustand']}{ende}{grund}{neu}"
    netz = v["netz"]["klasse"] + ("" if v["netz"]["eingerichtet"] else " ([netz] fehlt)")
    return [f"  HA: {ha_text}; Netz: {netz}; Akku: {strom_text}", f"  Sync: {sync_text}"]


def _live_zeilen(live: dict | None) -> list[str]:
    if not live:
        return []
    s = live["status"]
    serie = s["serie"]["name"] if s["serie"] else "-"
    folge = f", Folge {s['folge']['name']} (Track {s['folge']['track']})" if s.get("folge") else ""
    fehler = s["letzter_fehler"]["text"] if s["letzter_fehler"] else "keiner"
    z = [
        f"  Sitzung: {s['zustand']}, Serie: {serie}{folge}, Lernmodus: {'an' if s['lernmodus'] else 'aus'}",
        f"  Leser: {s['leser']} (Firmware {s['firmware'] or '-'}), Netz: {s['netz']}, Zeit: {s['zeitquelle']}"
        f" ({'ok' if s['zeit_ok'] else 'unsicher'})",
        *_verbindungs_zeilen(live.get("verbindungen")),
        f"  Konfiguration: Revision {s['konfig']['revision']}, Liste {s['konfig']['liste_id'] or '-'}; "
        f"frei: {s['speicher_frei_mb']} MB; letzter Fehler: {fehler}",
        "  Status-Karte: " + ", ".join(f"{p['name']} {'ok' if p['ok'] else 'FEHLER'}" for p in live["pruefpunkte"]["punkte"]),
    ]
    for p in live["pruefpunkte"]["punkte"]:
        if not p["ok"]:
            z.append(f"    {p['name']}: {p['detail']}")
    return z


def formatiere(st: dict) -> str:
    z = [
        "tobibox status",
        f"Dienst:    {st['dienst']}",
        *_live_zeilen(st.get("live")),
        f"Leser:     {st['leser']['zustand']}  {st['leser']['letztes']}",
        "Medien:    {zustand}  {serien} Serien, {folgen} Folgen ({pfad})".format(**st["medien"]),
        "Speicher:  {zustand}  Zeiger: {resume}; Konfiguration: {config} ({pfad})".format(**st["speicher"]),
        _offen_zeile(st["offene_meldungen"]),
        "Eingerichtet: " + ", ".join(f"{n} {w or '-'}" for n, w in (
            ("HA", st["eingerichtet"]["ha"]), ("Netz", st["eingerichtet"]["netz"]),
            ("Strom", st["eingerichtet"]["strom"]), ("Sync", st["eingerichtet"]["sync"]))),
        f"Protokoll: {st['protokoll']}",
        "Letzte Fehler:" + ("" if st["letzte_fehler"] else " keine im Protokoll"),
        *[f"  {t}" for t in st["letzte_fehler"]],
        "Versionen: tobibox {tobibox}{commit_text}, Leser-Protokoll {protokoll}, Python {python}".format(
            commit_text=f" ({st['versionen']['commit'][:7]})" if st["versionen"].get("commit") else "", **st["versionen"]
        ),
    ]
    return "\n".join(z)


def _konfig_pfad(arg: str | None) -> Path:
    return Path(arg or os.environ.get(ENV_KONFIG) or STANDARD_KONFIG)


def status(args: argparse.Namespace, ausgabe: TextIO) -> int:
    try:
        kfg = konfig_modul.lade(_konfig_pfad(args.config))
    except konfig_modul.KonfigFehler as e:
        print(f"tobibox status: {e}", file=sys.stderr)
        return 2
    st = sammle_status(kfg)
    print(json.dumps(st, ensure_ascii=False, indent=2) if args.json else formatiere(st), file=ausgabe)
    ok = st["medien"]["zustand"] == OK and st["speicher"]["zustand"] == OK and st["leser"]["zustand"] != FEHLER
    return 0 if ok else 1


def _pruefe_ziel(medien: Path, serie_id: str | None, folge: str | None, teilfolgen: Path | None = None) -> str | None:
    """Fehlertext, wenn es die Serie (oder die Folge) in der geladenen Bibliothek nicht gibt, sonst ``None``."""
    if serie_id is None:
        return None
    bib = library.lade_bibliothek(medien, leise=True, teilfolgen=teilfolgen)
    normale = list(bib.serien)
    vorhanden = ", ".join(f"{s.id} ({s.name})" for s in normale) or "keine"
    serie = next((s for s in normale if s.id == serie_id), None)
    if serie is None:
        hinweis = ""
        nach_ordner = next((s for s in normale if Path(s.ordner).name == serie_id), None)
        if nach_ordner is not None:
            hinweis = f" Das ist der Ordnername von \"{nach_ordner.name}\", gebraucht wird die ID {nach_ordner.id}."
        return f"die Serie \"{serie_id}\" gibt es nicht.{hinweis} Vorhandene Serien-IDs: {vorhanden}"
    if folge is not None and folge not in serie.folgen:
        folgen = ", ".join(serie.folgen) or "keine"
        return f"die Folge \"{folge}\" gibt es in der Serie {serie.id} ({serie.name}) nicht. Vorhandene Folgen: {folgen}"
    return None


#: ``tobibox sim key``: Name auf der Kommandozeile -> Taste im Socket-Befehl ``taste``
TASTEN_NAMEN = {
    "haupt": "hauptknopf_kurz",
    "haupt-lang": "hauptknopf_lang",
    "vor": "weiter",
    "zurueck": "zurueck",
}
RASTER_PROZENT = 2  # eine Raste des Drehreglers (wie ``controls.RASTER_PROZENT`` und die Oberfläche)
RASTER_MAX = 10  # höchstens so viele Rasten je Aufruf (``sim.REGLER_MAX`` = 20 Prozentpunkte)


def _knob_zeile(raster: str) -> dict | str:
    """``+N`` oder ``-N`` Rasten (je 2 Prozentpunkte) als Befehl ``regler``, oder ein Fehlertext."""
    try:
        n = int(raster)
    except ValueError:
        return f"knob: '{raster}' ist keine ganze Zahl (erwartet +N oder -N, z. B. +3)"
    if n == 0 or abs(n) > RASTER_MAX:
        return f"knob: N muss zwischen 1 und {RASTER_MAX} liegen (mit Vorzeichen), ist aber {raster}"
    return {"befehl": "regler", "delta": n * RASTER_PROZENT}


def _time_zeile(zeit: str) -> dict | str:
    """``now`` stellt die echte Uhr wieder her; sonst ein Zeitpunkt in ISO 8601 (ohne Zone: Ortszeit dieses Rechners)."""
    if zeit.strip().lower() == "now":
        return {"befehl": "zeit", "iso": None}
    try:
        datetime.fromisoformat(zeit.strip())
    except ValueError:
        return f"time: '{zeit}' ist kein Zeitpunkt in ISO 8601 (z. B. 2026-11-09T22:30:00+01:00) und nicht 'now'"
    return {"befehl": "zeit", "iso": zeit.strip()}


def _sim_zeile(args: argparse.Namespace, zustand: Path, medien: Path | None = None) -> dict | str:
    """Die JSON-Zeile für ``sim.sock`` aus den Argumenten, oder ein Fehlertext."""
    if medien is not None and args.sim_befehl in ("learn", "card") and not getattr(args, "aktion", None):
        fehler = _pruefe_ziel(medien, args.serie, args.folge, zustand / library.TEILFOLGEN_DATEI)
        if fehler is not None:
            return fehler
    if args.sim_befehl == "learn":
        zeile: dict = {"befehl": "learn", "typ": "folge" if args.folge else "serie", "serie": args.serie, "ttl": args.ttl}
        if args.ueberschreiben:
            zeile["ueberschreiben"] = True
        if args.folge:
            zeile["folge"] = args.folge
        return zeile
    if args.sim_befehl == "learn-abort":
        return {"befehl": "learn_abort"}
    if args.sim_befehl == "power":
        zeile = {"befehl": "strom"}
        if args.charger is not None:
            zeile["lader"] = args.charger == "on"
        if args.source != "pisugar":
            zeile["quelle"] = args.source
        if args.battery is not None:
            zeile["akku"] = args.battery
        if args.ladeschutz is not None:
            zeile["ladeschutz"] = args.ladeschutz == "an"
        return zeile
    if args.sim_befehl == "net":
        return {"befehl": "netz", "klasse": args.klasse}
    if args.sim_befehl == "key":
        return {"befehl": "taste", "taste": TASTEN_NAMEN[args.taste]}
    if args.sim_befehl == "knob":
        return _knob_zeile(args.raster)
    if args.sim_befehl == "headphones":
        return {"befehl": "kopfhoerer", "steckt": args.zustand == "on"}
    if args.sim_befehl == "time":
        return _time_zeile(args.zeit)
    if args.sim_befehl == "card":
        if args.aktion:
            ziel: dict = {"typ": "aktion", "aktion": args.aktion}
        elif args.folge:
            ziel = {"typ": "folge", "serie": args.serie, "folge": args.folge}
        else:
            ziel = {"typ": "serie", "serie": args.serie}
        return {"befehl": "card", "uid": args.uid, "ziel": ziel}
    # ack: ``zuletzt`` und ``art`` stehen im Eintrag von unknown.json, wenn man sie nicht angibt
    zuletzt, art = args.zuletzt, args.art
    if zuletzt is None or art is None:
        offen, _ = _lese_json(zustand / outbox.NAME, outbox._parse)
        e = (offen or {}).get(args.uid)
        if e is None:
            return f"kein offener Eintrag für {args.uid} in unknown.json (--zuletzt und --art angeben)"
        zuletzt, art = zuletzt or e.zuletzt, art or e.art
    return {"befehl": "ack", "uid": args.uid, "zuletzt": zuletzt, "art": art, "grund": args.grund}


def sim(args: argparse.Namespace, ausgabe: TextIO) -> int:
    try:
        kfg = konfig_modul.lade(_konfig_pfad(args.config))
    except konfig_modul.KonfigFehler as e:
        print(f"tobibox sim: {e}", file=sys.stderr)
        return 2
    zustand = kfg.pfade.zustand
    zeile = _sim_zeile(args, zustand, kfg.pfade.medien)
    if isinstance(zeile, str):
        print(f"tobibox sim: {zeile}", file=sys.stderr)
        return 2
    try:
        antwort = _frage_socket(zustand / SOCKET_NAME, zeile)
    except PermissionError:
        print(
            f"tobibox sim: keine Berechtigung auf {zustand / SOCKET_NAME} (der Dienst-Benutzer ist Eigentümer, "
            "Rechte 0600); als dieser Benutzer aufrufen",
            file=sys.stderr,
        )
        return 4
    except SocketPfadZuLang as e:
        print(f"tobibox sim: {e}", file=sys.stderr)
        return 2
    if antwort is None:
        print(f"tobibox sim: Dienst nicht erreichbar ({zustand / SOCKET_NAME}); läuft tobiboxd?", file=sys.stderr)
        return 3
    print(json.dumps(antwort, ensure_ascii=False), file=ausgabe)
    if not antwort.get("ok"):
        print(f"tobibox sim: abgelehnt: {antwort.get('fehler')}", file=sys.stderr)
        return 1
    return 0


def gui(args: argparse.Namespace, ausgabe: TextIO) -> int:
    """``tobibox gui``: Simulations-Oberfläche im Browser (AP 4.9), nur auf 127.0.0.1."""
    import asyncio
    import webbrowser

    from .gui import server

    try:
        kfg = konfig_modul.lade(_konfig_pfad(args.config))
    except konfig_modul.KonfigFehler as e:
        print(f"tobibox gui: {e}", file=sys.stderr)
        return 2
    zustand = kfg.pfade.zustand
    try:
        pruefe_socket_pfad(zustand / SOCKET_NAME)
    except SocketPfadZuLang as e:
        print(f"tobibox gui: {e}", file=sys.stderr)
        return 2
    datei = kfg.protokoll.datei if kfg.protokoll.ziel == "datei" else None
    ober = server.Oberflaeche(server.unix_frage(zustand / SOCKET_NAME), zustand, kfg.pfade.medien, datei)
    srv = server.Server(ober, server.VORGABE_HOST, args.port)

    async def lauf() -> None:
        await srv.start()
        url = f"http://{srv.host}:{srv.port}"
        print(f"Simulations-Oberfläche: {url} (beenden mit Strg+C)", file=ausgabe, flush=True)
        if not (zustand / SOCKET_NAME).exists():
            print(f"Hinweis: {zustand / SOCKET_NAME} fehlt, der Dienst läuft noch nicht (die Seite verbindet sich von selbst).",
                  file=sys.stderr)
        if not args.kein_browser:
            webbrowser.open(url)
        try:
            await asyncio.Event().wait()
        finally:
            await srv.stop()

    try:
        asyncio.run(lauf())
    except KeyboardInterrupt:
        pass
    except OSError as e:
        print(f"tobibox gui: Port {args.port} nicht nutzbar: {e}", file=sys.stderr)
        return 1
    return 0


def rtc_stellen(args: argparse.Namespace, ausgabe: TextIO) -> int:
    """``tobibox rtc-stellen`` (B-239): früh nach dem Start die Systemuhr aus der RTC des PiSugar stellen, bevor ``tobiboxd`` läuft.

    Dieselben Regeln wie ``Power.start`` (``power.rtc_frueh_stellen``). Der Befehl endet immer mit 0 (er darf den Start nie scheitern lassen); der Grund steht
    in der Ausgabe und damit im Journal. Ohne ``[strom]`` und auf dem Mac (Quelle ``sim``) tut er nichts."""
    import asyncio

    from . import power
    from .net import NTP_MARKE

    try:
        kfg = konfig_modul.lade(_konfig_pfad(args.config))
    except konfig_modul.KonfigFehler as e:
        print(f"tobibox rtc-stellen: Konfiguration unbrauchbar, nichts gestellt ({e})", file=ausgabe)
        return 0
    s = kfg.strom
    if s is None or s.simulation:
        print("tobibox rtc-stellen: keine PiSugar-Uhr (Simulation oder ohne [strom]), nichts zu tun", file=ausgabe)
        return 0
    treiber = power.PiSugarStrom(s.pisugar_host, s.pisugar_port, s.abschalt_kommando, frist_s=1.0)
    try:
        grund = asyncio.run(power.rtc_frueh_stellen(treiber, NTP_MARKE.exists))
    except Exception as e:  # noqa: BLE001 - nie den Start aufhalten
        grund = f"fehler ({e!r})"
    print(f"tobibox rtc-stellen: {grund}", file=ausgabe)
    return 0


def main(argv: Sequence[str] | None = None, ausgabe: TextIO | None = None) -> int:
    p = argparse.ArgumentParser(prog="tobibox")
    p.add_argument("--version", action="version", version=f"tobibox {__version__}")
    sub = p.add_subparsers(dest="befehl", required=True)
    s = sub.add_parser("status", help="Prüfpunkte, letzte Fehler, Versionen (ohne laufenden Dienst)")
    s.add_argument("--config", help=f"tobibox.toml (sonst ${ENV_KONFIG} oder ./{STANDARD_KONFIG})")
    s.add_argument("--json", action="store_true", help="maschinenlesbar")
    s.set_defaults(func=status)
    r = sub.add_parser("rtc-stellen", help="Systemuhr früh aus der RTC des PiSugar stellen (Einheit tobibox-rtc.service; endet immer mit 0)")
    r.add_argument("--config", help=f"tobibox.toml (sonst ${ENV_KONFIG} oder ./{STANDARD_KONFIG})")
    r.set_defaults(func=rtc_stellen)
    m = sub.add_parser("sim", help="Befehle an den laufenden Dienst über sim.sock (Stufe 2, ersetzt HA)")
    m.add_argument("--config", help=f"tobibox.toml (sonst ${ENV_KONFIG} oder ./{STANDARD_KONFIG})")
    m.set_defaults(func=sim)
    ms = m.add_subparsers(dest="sim_befehl", required=True)
    lern = ms.add_parser("learn", help="Lernmodus starten (Ziel: Serie oder, mit --folge, eine Folge)")
    lern.add_argument("--serie", required=True, help="Serien-ID des Ziels")
    lern.add_argument("--folge", help="Name der Folge (Ziel ist dann eine einzelne Folge)")
    lern.add_argument("--ttl", type=int, default=60, help="Lebensdauer des Befehls in Sekunden (Vorgabe 60)")
    lern.add_argument(
        "--ueberschreiben", action="store_true",
        help="Ist der aufgelegte Tobie schon zugeordnet, ersetzt die neue Zuordnung die alte "
        "(ersetzt die Rückfrage von HA; ohne diesen Schalter bleibt die alte Zuordnung)",
    )
    ms.add_parser("learn-abort", help="Lernmodus abbrechen")
    ack = ms.add_parser("ack", help="Meldung aus unknown.json bestätigen (Eintrag wird gelöscht)")
    ack.add_argument("uid")
    ack.add_argument("--zuletzt", help="Zeitstempel der Meldung (sonst aus unknown.json)")
    ack.add_argument("--art", choices=("unbekannt", "gelernt"), help="Art der Meldung (sonst aus unknown.json)")
    ack.add_argument("--grund", default="sim", help="Grund der Bestätigung (neu, bekannt, zugeordnet, abgelehnt)")
    strom = ms.add_parser("power", help="Lader und Akku vorgeben (Treiber SimStrom; Dienst braucht [strom] quelle = sim)")
    strom.add_argument("--charger", choices=("on", "off"), help="Strom am Eingang (on) oder nicht (off); aus jeder Quelle: Netzteil, Sockel, Kabel")
    strom.add_argument("--source", choices=("pisugar", "leser"), default="pisugar",
                       help="wer den Strom meldet: pisugar (Vorgabe, pisugar-server) oder leser (Zeile LADER); bei Widerspruch gilt der Leser")
    strom.add_argument("--battery", type=int, help="Akkustand in Prozent (0 bis 100)")
    strom.add_argument("--ladeschutz", choices=("an", "aus"),
                       help="Ist des Ladeschutzes am (simulierten) PiSugar von außen setzen, z. B. aus = „verloren“ nach einem Neustart des PiSugar")
    netz = ms.add_parser("net", help="Netz-Klasse vorgeben: daheim (home), Handy-Hotspot (hotspot) oder offline")
    netz.add_argument("klasse", choices=("home", "hotspot", "offline"))
    taste = ms.add_parser("key", help="Taste drücken: haupt (Hauptknopf kurz), haupt-lang, vor, zurueck")
    taste.add_argument("taste", choices=tuple(TASTEN_NAMEN))
    knopf = ms.add_parser("knob", help="Drehregler drehen: +N lauter, -N leiser (N Rasten, je 2 Prozentpunkte, höchstens 10)")
    knopf.add_argument("raster", metavar="+N|-N")
    kh = ms.add_parser("headphones", help="Kopfhörer-Stecker einstecken (on) oder ziehen (off)")
    kh.add_argument("zustand", choices=("on", "off"))
    zeit = ms.add_parser(
        "time",
        help="Wanduhr des Dienstes stellen (ISO 8601, z. B. 2026-11-09T22:30:00+01:00; ohne Zone Ortszeit dieses Rechners) "
        "oder 'now' für die echte Uhr; für Leise-Zeiten",
    )
    zeit.add_argument("zeit", metavar="ISO|now")
    karte = ms.add_parser("card", help="Karte oder Tobie einem Ziel zuordnen (schreibt config.json)")
    karte.add_argument("uid")
    karte.add_argument("--serie", help="Serien-ID (Ziel Serie, mit --folge Ziel Folge)")
    karte.add_argument("--folge", help="Name der Folge")
    karte.add_argument("--aktion", choices=("status", "gute_nacht"), help="Aktionskarte")
    g = sub.add_parser("gui", help="Simulations-Oberfläche im Browser (Client von sim.sock, nur localhost)")
    g.add_argument("--config", help=f"tobibox.toml (sonst ${ENV_KONFIG} oder ./{STANDARD_KONFIG})")
    g.add_argument("--port", type=int, default=8765, help="Port auf 127.0.0.1 (Vorgabe 8765)")
    g.add_argument("--kein-browser", action="store_true", help="Seite nicht automatisch öffnen")
    g.set_defaults(func=gui)
    args = p.parse_args(argv)
    if getattr(args, "sim_befehl", None) == "card" and not (args.aktion or args.serie):
        p.error("card: --serie oder --aktion angeben")
    if getattr(args, "sim_befehl", None) == "power":
        if args.charger is None and args.battery is None and args.ladeschutz is None:
            p.error("power: --charger, --battery und/oder --ladeschutz angeben")
        if args.source == "leser" and (args.charger is None or args.battery is not None or args.ladeschutz is not None):
            p.error("power --source leser: nur --charger angeben")
        if args.battery is not None and not 0 <= args.battery <= 100:
            p.error("power: --battery muss zwischen 0 und 100 liegen")
    return args.func(args, ausgabe or sys.stdout)


if __name__ == "__main__":
    raise SystemExit(main())
