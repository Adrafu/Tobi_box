#!/usr/bin/env python3
"""Abnahme N3, Runde 2 (``docs/egm/luecke-ohne-netz/abnahme_n3.md`` Schritte 5, 8, 9; ``docs/designs/luecke-ohne-netz.md`` 4.1, 4.2, T2).

Prüft an der echten Box ohne Netz: Die Box wartet an einer **fehlenden nächsten Folge** einer Serie still (Ansage „Hier geht es gleich weiter.“).
Ohne Netz gibt es kein SSH, darum läuft das Skript selbstständig auf dem Pi, als root (``tobibox sim key`` und der Neustart des Dienstes brauchen es)::

    sudo systemd-run --unit=n3r2 --collect /opt/tobibox/venv/bin/python $HOME/Tobi_box/box/tools/abnahme_n3_runde2.py [--erster-track-neu]

Lesen später mit ``journalctl -u n3r2`` (jede Zeile: Uhrzeit, Präfix ``N3R2``). Abbrechen: ``sudo systemctl stop n3r2`` (räumt auf wie bei einem Fehler).

Ausgangslage: Die Test-Karte (Serien-Tobie) liegt auf, die Box spielt eine Folge N einer Serie, die ganz auf der Box liegt (Ordner-Folge mit mindestens 2
Tracks, ``<serie>/<folge>/<track>``), die Box ist online.

Ablauf: Sicherheitsnetz (Netz kommt nach 12 min von selbst zurück), Netz trennen, Folge N+1 (laut ``serie.json``) nach ``/var/lib/tobibox/n3_weg/`` verschieben,
Dienst neu starten, Hauptknopf (spielt N am Zeiger), auf den letzten Track von N, „Vor“ (Schritt 9, T2), Hauptknopf im stillen Warten (Schritt 5), „Zurück“ und
natürliches Ende von N (Schritt 8). Am Ende (und bei jedem Fehler) kommt N+1 zurück an den alten Ort und das Netz wieder.

``--erster-track-neu``: Der erste Track von N+1 kommt **nicht** zurück; die Box muss ihn nach der Rückkehr des Netzes vom NAS holen. Das löst sicher das Neuladen der
Bibliothek aus (``BibliothekGeladen``, Design 4.2). Ohne die Option liegt alles wieder da, und der Sync findet nichts Neues zu holen (siehe Bericht: dann liest die Box
die Bibliothek wohl nicht neu).

Keine Netzwerkzugriffe außer ``nmcli``.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import signal
import subprocess
import sys
import time
import traceback
from pathlib import Path

from mpd import MPDClient

from tobibox import cli, config, library

KONFIG = "/opt/tobibox/config/tobibox.toml"
MPD_HOST, MPD_PORT = "localhost", 6600
NETZ_GERAET = "wlan0"
WEG = Path("/var/lib/tobibox/n3_weg")  # gleiches Dateisystem wie der Medienordner (nur ``os.rename``, nie kopieren)
RUECKKEHR_S = 12 * 60  # Sicherheitsnetz: das Netz kommt spätestens dann zurück
SICHERHEIT_UNIT = "n3r2-heim"
BEOBACHTE_RUECK_S = 180  # nach der Rückkehr des Netzes so lange zusehen, ob die Box von selbst an N+1 weiterspielt
TAKT_S = 5  # Abstand der Statuszeilen beim Warten


class Abbruch(Exception):
    """Der Lauf endet hier (klare Meldung); ``finally`` räumt auf."""


def log(text: str) -> None:
    print(f"{time.strftime('%H:%M:%S')} N3R2 {text}", flush=True)


def _sigterm(signum, frame):  # noqa: ANN001
    raise Abbruch("SIGTERM (systemctl stop)")


# --------------------------------------------------------------------------
# MPD, Dienst, Netz
# --------------------------------------------------------------------------

def mpd_client() -> MPDClient:
    c = MPDClient()
    c.timeout = 10
    c.connect(MPD_HOST, MPD_PORT)
    return c


def mpd_lesen() -> tuple[dict, dict]:
    c = mpd_client()
    try:
        return c.status(), c.currentsong()
    finally:
        c.close()
        c.disconnect()


def sitzung() -> dict | None:
    """Status-JSON vom Dienst (``sim.sock``) oder ``None``; als root ist der Socket des Dienst-Benutzers lesbar."""
    try:
        live = cli.frage_dienst(KFG.pfade.zustand)
    except Exception as e:  # noqa: BLE001
        return {"fehler": repr(e)}
    return live["status"] if live and isinstance(live.get("status"), dict) else None


def kurz() -> str:
    """Eine Zeile: MPD (state, Track in der Warteschlange, Datei, elapsed/duration) und Sitzung der Box."""
    try:
        st, cs = mpd_lesen()
        mpd = (f"mpd={st.get('state')} song={st.get('song', '-')}/{st.get('playlistlength')} file={cs.get('file', '-')} "
               f"elapsed={float(st.get('elapsed', 0)):.1f}/{float(st.get('duration', 0)):.1f}")
    except Exception as e:  # noqa: BLE001
        mpd = f"mpd=FEHLER {e!r}"
    s = sitzung()
    if s is None:
        box = "sitzung=Dienst nicht erreichbar"
    elif "fehler" in s:
        box = f"sitzung=FEHLER {s['fehler']}"
    else:
        f = s.get("folge")
        box = (f"sitzung={s.get('zustand')} folge={f['name'] if f else '-'} track={f['track'] if f else '-'} netz={s.get('netz')} "
               f"liegt={s.get('figur_liegt')} still={s.get('still')}")
    return f"{mpd} | {box}"


def schritt(name: str) -> None:
    log(f"=== {name}: vorher ===")
    log("  " + kurz())


def nachher(name: str) -> None:
    log(f"=== {name}: nachher ===")
    log("  " + kurz())


def beobachte(sekunden: int, bis=None) -> bool:  # noqa: ANN001
    """Wartet ``sekunden`` und schreibt alle ``TAKT_S`` eine Statuszeile; endet früher, wenn ``bis()`` wahr wird (Rückgabe wahr)."""
    ende = time.monotonic() + sekunden
    while time.monotonic() < ende:
        time.sleep(min(TAKT_S, max(0.0, ende - time.monotonic())))
        log("  " + kurz())
        if bis is not None and bis():
            return True
    return False


def urteil(name: str, erfuellt: bool, detail: str) -> None:
    log(f"ERGEBNIS {name}: {'ERFUELLT' if erfuellt else 'ABWEICHUNG'}: {detail}")


def lauf(argv: list[str], timeout: int = 60, pruefen: bool = True) -> subprocess.CompletedProcess:
    p = subprocess.run(argv, capture_output=True, text=True, timeout=timeout)
    if pruefen and p.returncode != 0:
        raise Abbruch(f"{' '.join(argv)} -> Rückgabe {p.returncode}: {(p.stderr or p.stdout).strip()[:300]}")
    return p


def taste(name: str) -> None:
    """``tobibox sim key haupt|vor|zurueck`` (Tasten am Pi sind Quelle ``sim``, sonst antwortet ``sim`` mit ``quelle_nicht_sim``)."""
    p = lauf([TOBIBOX, "sim", "key", name], timeout=15, pruefen=False)
    log(f"TASTE {name}: rc={p.returncode} {p.stdout.strip()} {p.stderr.strip()}")
    if p.returncode != 0 or '"ok": true' not in p.stdout:
        raise Abbruch(f"Taste {name} nicht angenommen")


def netz_zustand() -> str:
    p = lauf([NMCLI, "-t", "-f", "DEVICE,STATE", "dev"], timeout=15, pruefen=False)
    for zeile in p.stdout.splitlines():
        geraet, _, zustand = zeile.partition(":")
        if geraet == NETZ_GERAET:
            return zustand
    return "unbekannt"


def netz_trennen(rueckkehr_s: int = RUECKKEHR_S) -> None:
    # Sicherheitsnetz zuerst: ein transienter Timer verbindet nach RUECKKEHR_S, auch wenn dieses Skript nicht mehr läuft
    lauf([SYSTEMD_RUN, f"--unit={SICHERHEIT_UNIT}", "--collect", f"--on-active={rueckkehr_s}", NMCLI, "device", "connect", NETZ_GERAET])
    log(f"Sicherheitsnetz: {NETZ_GERAET} wird nach {rueckkehr_s // 60} min von systemd wieder verbunden")
    lauf([NMCLI, "device", "disconnect", NETZ_GERAET], timeout=30)
    ende = time.monotonic() + 15
    while time.monotonic() < ende:
        z = netz_zustand()
        if not z.startswith("connected"):
            log(f"Netz getrennt: {NETZ_GERAET} {z}")
            return
        time.sleep(1)
    raise Abbruch(f"{NETZ_GERAET} blieb nach 15 s verbunden: {netz_zustand()}")


def netz_verbinden(frist_s: int = 20) -> None:
    """Verbindet das WLAN-Gerät; ein Fehler oder eine Zeitüberschreitung (zuletzt benutzter Hotspot nicht erreichbar) wird nur geloggt, nie geworfen.
    Danach ``autoconnect yes``: NetworkManager verbindet sich selbst mit einem erreichbaren Profil."""
    try:
        p = subprocess.run([NMCLI, "--wait", str(frist_s), "device", "connect", NETZ_GERAET], capture_output=True, text=True, timeout=frist_s + 10)
        log(f"nmcli device connect: rc={p.returncode} {(p.stdout or p.stderr).strip()[:200]}")
    except Exception as e:  # noqa: BLE001 - auch subprocess.TimeoutExpired
        log(f"nmcli device connect: {e!r} (weiter)")
    try:
        p = subprocess.run([NMCLI, "device", "set", NETZ_GERAET, "autoconnect", "yes"], capture_output=True, text=True, timeout=10)
        log(f"nmcli device set autoconnect yes: rc={p.returncode} {(p.stdout or p.stderr).strip()[:200]}")
    except Exception as e:  # noqa: BLE001
        log(f"nmcli autoconnect: {e!r} (weiter)")


def dienst_neu_starten() -> None:
    lauf([SYSTEMCTL, "restart", "tobiboxd"], timeout=90)
    ende = time.monotonic() + 20
    while time.monotonic() < ende:
        s = sitzung()
        if s is not None and "fehler" not in s:
            log("Dienst läuft (Status über sim.sock da)")
            return
        time.sleep(1)
    raise Abbruch("tobiboxd meldet nach 20 s keinen Status")


# --------------------------------------------------------------------------
# Ordner verschieben
# --------------------------------------------------------------------------

VERSCHOBEN: list[tuple[Path, Path, bool]] = []  # (jetzt in WEG, alter Ort, ist der Folgen-Ordner selbst); wird in ``zurueckschieben`` abgearbeitet
ERSTER_TRACK: dict = {}  # nur mit --erster-track-neu: {"alt": Pfad am alten Ort, "weg": Pfad in WEG, "groesse": Bytes}


def verschieben(alt: Path, weg: Path, folgen_ordner: bool) -> None:
    if weg.exists():
        raise Abbruch(f"{weg} gibt es schon (Rest eines früheren Laufs?)")
    weg.parent.mkdir(parents=True, exist_ok=True)
    os.rename(alt, weg)  # gleiches Dateisystem; bei EXDEV Fehler statt Kopie
    VERSCHOBEN.append((weg, alt, folgen_ordner))
    log(f"verschoben: {alt} -> {weg}")


def zurueckschieben(erster_track_neu: bool) -> None:
    """Alles Verschobene an den alten Ort, nie über etwas Vorhandenes."""
    while VERSCHOBEN:
        weg, alt, folgen_ordner = VERSCHOBEN.pop()
        if not weg.exists():
            log(f"zurück: {weg} fehlt (schon zurück?)")
            continue
        if alt.exists():
            log(f"FEHLER zurück: {alt} gibt es schon, {weg} bleibt liegen")
            continue
        if erster_track_neu and folgen_ordner:
            namen = library.audio_tracks(os.listdir(weg))
            if namen:
                ersten = weg / namen[0]
                ablage = WEG / "_erster_track" / namen[0]
                ablage.parent.mkdir(parents=True, exist_ok=True)
                ERSTER_TRACK.update(alt=alt / namen[0], weg=ablage, groesse=ersten.stat().st_size)
                os.rename(ersten, ablage)
                log(f"erster Track bleibt weg (Box soll ihn holen): {ablage}")
        os.rename(weg, alt)
        log(f"zurück: {weg} -> {alt}")


# --------------------------------------------------------------------------
# Tracks von N
# --------------------------------------------------------------------------

def zum_letzten_track(ordner_n: Path, praefix: str) -> None:
    """Springt in MPD auf den letzten Track der Warteschlange. Die Box legt die ganze Folge in die Warteschlange (``player._abspielen``: alle vorhandenen Tracks in der
    Reihenfolge von ``library.audio_tracks``); das wird hier gegen die Platte geprüft, nicht geraten."""
    soll = library.audio_tracks(os.listdir(ordner_n))
    c = mpd_client()
    try:
        queue = [e["file"] for e in c.playlistinfo()]
        if queue != [f"{praefix}{n}" for n in soll]:
            raise Abbruch(f"Warteschlange passt nicht zur Folge (Box hat gekürzt oder andere Reihenfolge): Warteschlange={len(queue)} Platte={len(soll)}")
        c.play(len(queue) - 1)
    finally:
        c.close()
        c.disconnect()
    ende = time.monotonic() + 10
    while time.monotonic() < ende:
        st, cs = mpd_lesen()
        if st.get("state") == "play" and cs.get("file") == f"{praefix}{soll[-1]}":
            log(f"letzter Track von N: {soll[-1]}")
            return
        time.sleep(1)
    raise Abbruch("MPD steht nach 10 s nicht auf dem letzten Track")


def spielt_in(praefix: str) -> bool:
    try:
        st, cs = mpd_lesen()
    except Exception:  # noqa: BLE001
        return False
    return st.get("state") == "play" and str(cs.get("file", "")).startswith(praefix)


def wartet_still() -> bool:
    """Box wartet: MPD nicht im Spielen und Sitzung ``beendet`` (die stille Warte-Lücke ist von außen nur so sichtbar; die Ansage steht im Journal von tobiboxd)."""
    try:
        st, _ = mpd_lesen()
    except Exception:  # noqa: BLE001
        return False
    s = sitzung()
    return st.get("state") != "play" and bool(s) and s.get("zustand") == "beendet"


def bis_ende_von_n(ordner_n: Path, praefix: str) -> None:
    """Auf den letzten Track, dort 5 s vor das Ende springen und das natürliche Ende abwarten (``seekcur`` ist der einzige Eingriff)."""
    zum_letzten_track(ordner_n, praefix)
    time.sleep(3)
    st, _ = mpd_lesen()
    dauer = float(st.get("duration", 0) or 0)
    if dauer <= 6:
        raise Abbruch(f"Dauer des letzten Tracks unbrauchbar: {dauer}")
    c = mpd_client()
    try:
        c.seekcur(f"{dauer - 5:.1f}")
    finally:
        c.close()
        c.disconnect()
    log(f"seekcur auf {dauer - 5:.1f} von {dauer:.1f} s")


# --------------------------------------------------------------------------
# Ablauf
# --------------------------------------------------------------------------

def ausgangslage() -> tuple[Path, str, str, str, Path, Path]:
    """(Serien-Ordner, Serien-Ordnername, Folge N, Folge N+1, Ordner von N, Ordner von N+1); ``Abbruch`` mit Meldung, wenn die Lage nicht passt."""
    st, cs = mpd_lesen()
    if st.get("state") != "play" or "file" not in cs:
        raise Abbruch(f"MPD spielt nicht (state={st.get('state')}); die Box muss eine Folge der Test-Karte spielen")
    teile = cs["file"].split("/")
    if len(teile) != 3 or any(t.startswith(".") for t in teile):
        raise Abbruch(f"{cs['file']!r} ist keine Ordner-Folge <serie>/<folge>/<track> (Einzeldatei oder Box-Kopie .box?)")
    serie_ordner, n, _track = teile
    serie_dir = MEDIEN / serie_ordner
    ordner_n = serie_dir / n
    if len(library.audio_tracks(os.listdir(ordner_n))) < 2:
        raise Abbruch(f"{n!r} hat weniger als 2 Tracks")
    try:
        roh = json.loads((serie_dir / "serie.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise Abbruch(f"serie.json nicht lesbar: {e!r}")
    folgen = list(dict.fromkeys(roh.get("folgen") or []))  # wie die Bibliothek: Reihenfolge laut serie.json, doppelte nur einmal
    if n not in folgen:
        raise Abbruch(f"{n!r} steht nicht in serie.json (folgen)")
    i = folgen.index(n)
    if i + 1 >= len(folgen):
        raise Abbruch(f"{n!r} ist die letzte Folge in serie.json: kein N+1 (die Box ginge an Folge 1 zurück)")
    n1 = folgen[i + 1]
    ordner_n1 = serie_dir / n1
    if not ordner_n1.is_dir():
        raise Abbruch(f"N+1 {n1!r} ist kein Ordner auf der Box (fehlt oder Einzeldatei)")
    s = sitzung()
    if not s or s.get("zustand") != "spielt":
        raise Abbruch(f"Sitzung spielt nicht: {s}")
    return serie_dir, serie_ordner, n, n1, ordner_n, ordner_n1


def akku_zeile() -> str:
    """Akku und Lader aus dem Status vom Dienst (``akku_prozent``, ``lader``, wie ``tobibox status``); ohne Dienst steht es in der Zeile."""
    s = sitzung()
    if not s or "fehler" in s:
        return "akku=? (kein Status)"
    return f"akku={s.get('akku_prozent')} % lader={s.get('lader')}"


def akku_warten(minuten: int) -> None:
    """Schritt 10 (Design T1): stilles Warten ohne Strom. Nichts drücken, jede Minute eine Zeile; die Box fährt voraussichtlich selbst herunter (SIGTERM beendet das Skript)."""
    seit = time.monotonic()
    log("*** Strom jetzt abziehen ***")
    log(f"Beobachtung {minuten} min ab Beginn des stillen Wartens")
    while time.monotonic() - seit < minuten * 60:
        log(f"  Laufzeit {int((time.monotonic() - seit) // 60)} min | {kurz()} | {akku_zeile()}")
        time.sleep(max(0.0, 60 - ((time.monotonic() - seit) % 60)))
    log("Beobachtung zu Ende; die Box läuft noch")


def hauptlauf(erster_track_neu: bool, akku_min: int | None = None) -> None:
    schritt("0 Ausgangslage")
    serie_dir, serie_ordner, n, n1, ordner_n, ordner_n1 = ausgangslage()
    pn = f"{serie_ordner}/{n}/"
    pn1 = f"{serie_ordner}/{n1}/"
    log(f"Serie-Ordner={serie_ordner} N={n} N+1={n1}")
    if (WEG / n1).exists() or (WEG / f"box_{n1}").exists():
        raise Abbruch(f"{WEG} enthält schon {n1!r}: erst aufräumen")

    schritt("1 Netz trennen")
    netz_trennen((akku_min + 5) * 60 if akku_min is not None else RUECKKEHR_S)  # --akku: Sicherheitsnetz MINUTEN + 5
    nachher("1 Netz trennen")

    schritt("2 N+1 wegschieben, Dienst neu starten")
    verschieben(ordner_n1, WEG / n1, True)
    kopie = serie_dir / ".box" / n1  # eine Box-Kopie von N+1 (Schneller Start) würde N+1 sonst als da zeigen
    if kopie.is_dir():
        verschieben(kopie, WEG / f"box_{n1}", False)
    dienst_neu_starten()
    ende = time.monotonic() + 40
    while time.monotonic() < ende:  # der Leser meldet den liegenden Tobie nach dem Neustart; ohne ihn steht die Sitzung auf ``leer``
        s = sitzung()
        if s and s.get("zustand") in ("pausiert", "spielt"):
            break
        time.sleep(2)
    nachher("2 Neustart")
    s = sitzung()
    if not s or s.get("zustand") not in ("pausiert", "spielt"):
        raise Abbruch(f"nach dem Neustart keine Sitzung mit liegendem Tobie: {s}")

    schritt("3 Hauptknopf: spielt N am Zeiger")
    for versuch in range(3):  # ``pausiert`` mit ``wartet_daten`` (Bibliothek noch nicht da) ignoriert den Knopf; nie drücken, wenn es schon spielt
        s = sitzung()
        if (s and s.get("zustand") == "spielt") or spielt_in(""):
            break
        taste("haupt")
        if beobachte(8, bis=lambda: spielt_in("")):
            break
    ende = time.monotonic() + 20
    while time.monotonic() < ende and not spielt_in(""):
        time.sleep(1)
    if not spielt_in(pn):
        raise Abbruch(f"die Box spielt nicht {pn!r} nach dem Hauptknopf: {kurz()}")
    nachher("3 Hauptknopf")

    schritt("4 Schritt 9 (T2): letzter Track von N, 5 s, Vor")
    zum_letzten_track(ordner_n, pn)
    beobachte(5)
    taste("vor")
    beobachte(20)
    nachher("4 Vor")
    if spielt_in(""):
        urteil("Schritt 9 (T2)", False, "MPD spielt nach Vor weiter (N+1 gilt nicht als fehlend, oder Vor sprang): Rest entfällt")
        raise Abbruch("Schritt 9 nicht erfüllt")
    urteil("Schritt 9 (T2)", wartet_still(), "Box hält an und wartet (Sitzung beendet, MPD nicht im Spielen); Ansage im Journal von tobiboxd prüfen (luecke_still, Ton luecke)")

    if akku_min is not None:
        akku_warten(akku_min)
        return

    schritt("5 Schritt 5: Hauptknopf im stillen Warten")
    taste("haupt")
    beobachte(15)
    nachher("5 Hauptknopf im Warten")
    urteil("Schritt 5", wartet_still(), "kein Sprung, Box wartet weiter; die zweite Ansage steht im Journal von tobiboxd (Ton luecke)")

    schritt("6 Schritt 8: Zurück im stillen Warten")
    # Code: _springen -> medien_ziel gesetzt, modus beendet, delta<0 -> _zurueck_nach_ende: die Folge aus ``z.ende`` = N (von ``_warten_am_ende(ende=(serie.id, z.datei))``), Track 0, von vorn
    taste("zurueck")
    ende = time.monotonic() + 20
    while time.monotonic() < ende and not spielt_in(pn):
        time.sleep(1)
    nachher("6 Zurück")
    if not spielt_in(pn):
        log(f"Zurück: es spielt nicht {pn!r} (nichts oder eine andere Folge): Schritt 8 entfällt")
        urteil("Schritt 8", False, f"Zurück startete N nicht: {kurz()}")
    else:
        log("Zurück: N spielt von vorn; weiter bis zum natürlichen Ende")
        bis_ende_von_n(ordner_n, pn)
        beobachte(30)
        nachher("6 natürliches Ende von N")
        urteil("Schritt 8", wartet_still(), "Box wartet an N+1 (Sitzung beendet, MPD nicht im Spielen); Ansage im Journal von tobiboxd prüfen")

    schritt("7 Aufräumen: N+1 zurück, Netz zurück")
    zurueckschieben(erster_track_neu)
    netz_verbinden()
    log(f"Beobachtung bis {BEOBACHTE_RUECK_S} s: spielt die Box von selbst an N+1?")
    ok = beobachte(BEOBACHTE_RUECK_S, bis=lambda: spielt_in(pn1))
    nachher("7 nach Rückkehr")
    urteil("4.2 BibliothekGeladen", ok,
           "Box spielt von selbst an N+1" if ok else
           f"Box spielt nach {BEOBACHTE_RUECK_S} s nicht an N+1: die Bibliothek wurde wohl nicht neu gelesen (Sync fand nichts Neues; mit --erster-track-neu wiederholen)")
    if ERSTER_TRACK and ERSTER_TRACK["alt"].is_file():
        if ERSTER_TRACK["alt"].stat().st_size == ERSTER_TRACK["groesse"]:
            ERSTER_TRACK["weg"].unlink()
            log(f"erster Track wurde geholt (gleiche Größe), Ablage gelöscht: {ERSTER_TRACK['weg']}")
        else:
            log(f"erster Track wurde geholt, Größe weicht ab: Ablage bleibt {ERSTER_TRACK['weg']}")
    elif ERSTER_TRACK:
        log(f"erster Track wurde NICHT geholt; Ablage: {ERSTER_TRACK['weg']} (zurück: mv nach {ERSTER_TRACK['alt']})")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--erster-track-neu", action="store_true", help="den ersten Track von N+1 nicht zurücklegen: die Box holt ihn nach der Rückkehr des Netzes")
    ap.add_argument("--akku", type=int, metavar="MINUTEN", help="Schritt 10 (T1): nach dem stillen Warten nur beobachten (jede Minute eine Zeile), nichts drücken; danach das übliche Aufräumen")
    args = ap.parse_args()
    signal.signal(signal.SIGTERM, _sigterm)
    log("Start (Abnahme N3 Runde 2)")
    rc = 0
    try:
        hauptlauf(args.erster_track_neu, args.akku)
    except Abbruch as e:
        log(f"ABBRUCH: {e}")
        rc = 1
    except Exception:  # noqa: BLE001
        log("AUSNAHME:\n" + traceback.format_exc())
        rc = 2
    finally:
        log("Aufräumen (finally)")
        try:
            zurueckschieben(args.erster_track_neu)
        except Exception:  # noqa: BLE001
            log("FEHLER beim Zurückschieben:\n" + traceback.format_exc())
        try:
            netz_verbinden(5 if args.akku is not None else 20)  # mit --akku: beim Herunterfahren kurze Frist
            if args.akku is None:
                time.sleep(5)
                log(f"Netz: {NETZ_GERAET} {netz_zustand()}")
        except Exception:  # noqa: BLE001
            log("FEHLER beim Netz-Verbinden:\n" + traceback.format_exc())
        try:
            subprocess.run([SYSTEMCTL, "stop", f"{SICHERHEIT_UNIT}.timer"], capture_output=True, timeout=10)  # Sicherheitsnetz wird nicht mehr gebraucht
        except Exception:  # noqa: BLE001
            log("FEHLER beim Stoppen des Timers:\n" + traceback.format_exc())
        log("Ende")
    return rc


def _programm(name: str, *fest: str) -> str:
    return shutil.which(name) or next((f for f in fest if os.path.exists(f)), name)


KFG = config.lade(os.environ.get("TOBIBOX_CONFIG") or KONFIG)
MEDIEN = Path(KFG.pfade.medien)
NMCLI = _programm("nmcli", "/usr/bin/nmcli")
SYSTEMCTL = _programm("systemctl", "/usr/bin/systemctl", "/bin/systemctl")
SYSTEMD_RUN = _programm("systemd-run", "/usr/bin/systemd-run", "/bin/systemd-run")
# Das Werkzeug aus derselben Python-Umgebung (als root erreicht es den Socket des Dienst-Benutzers); Konfiguration über die Umgebung
TOBIBOX = str(Path(sys.executable).parent / "tobibox") if (Path(sys.executable).parent / "tobibox").exists() else _programm("tobibox", "/opt/tobibox/venv/bin/tobibox")
os.environ.setdefault("TOBIBOX_CONFIG", KONFIG)

if __name__ == "__main__":
    sys.exit(main())
