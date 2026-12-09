"""CUJ 26 (W1-3): Tobie auf fehlendes Hörspiel, langsames Holen. Die echte ``App`` mit echtem MPD und echtem rsync-Daemon (``sync_helfer``).

* **Given**: Das Hörspiel ``reihe`` (eine Folge mit drei Tracks zu je 2 s) liegt auf dem NAS, nicht auf der Box. Die Box ist im Heimnetz; die Übertragung
  ist gebremst, ein Track braucht länger, als er spielt.
* **When**: Ein Tobie mit diesem Hörspiel liegt auf.
* **Then**: Die Box wartet mit Ton ``holen`` und Ring ``laedt``, spielt ab dem ersten fertigen Track (nicht erst, wenn alles da ist). Endet der Track vor
  dem nächsten: erst eine stille Frist (kein Ton, Ring „spielt“), dann Pause mit Ton ``holen``, dann geht es von selbst weiter.
* **Polster** (zweiter Fall): Ist das Polster größer als ein Track, startet die Box erst, wenn Track 2 da ist.
"""

from __future__ import annotations

import json
import shutil

import pytest
from mpd import CommandError
from mpd.asyncio import MPDClient
from fixtures import audio
from fixtures.dienst import mpd_abschnitt
from integration.test_app_e2e import mpd_status, warte
from integration.test_sim_cli import spielt_aus
from sync_helfer import rsync_daemon  # noqa: F401  (Fixture)

from tobibox import app as app_modul
from tobibox import auswahl as auswahl_modul
from tobibox import config as konfig_modul
from tobibox import events as ev
from tobibox import session as session_modul
from tobibox import store
from tobibox.app import App
from tobibox.auswahl import scanne_lokal

pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.skipif(shutil.which("rsync") is None, reason="rsync nicht installiert"),
]

UID = "04a1b2c9"
UID2 = "04a1b2ca"
LISTE = "a3f9c1e07b2d4856"


@pytest.fixture
async def welt(mpd, rsync_daemon, kurz, tmp_path, monkeypatch):
    d = rsync_daemon
    box = mpd.medien
    shutil.copytree(box, d.quelle, dirs_exist_ok=True)
    reihe = d.quelle / "reihe"
    reihe.mkdir()
    audio.schreibe_serie_json(reihe, "reihe", "Reihe", ["f1"])
    audio.erzeuge_folge_ordner(reihe, "f1", ["01.wav", "02.wav", "03.wav"], dauer_s=2.0)

    zustand = kurz / "var"
    zustand.mkdir()
    k = ev.Konfig(1, LISTE, {UID: ev.Zuordnung("serie", "reihe")}, ev.LeiseZeiten("Europe/Berlin", ()), ev.GuteNacht(30, 60))
    store.schreibe_atomar(zustand / "config.json", store.konfig_zu_json(k))
    toml = tmp_path / "tobibox.toml"
    toml.write_text(
        f'[pfade]\nzustand = "{zustand}"\nmedien = "{box}"\n[leser]\ngeraet = "sim"\n'
        f'{mpd_abschnitt(mpd.port)}[lautstaerke]\nmax = 50\nstart = 20\nkopfhoerer = 30\n[toene]\nkommando = ["true", "{{datei}}"]\n'
        f'[netz]\nquelle = "sim"\n[strom]\nquelle = "sim"\n'
        f'[sync]\nhost = "127.0.0.1"\nport = {d.port}\nmodul = "medien"\nreserve_mb = 0\n',
        encoding="utf-8",
    )
    monkeypatch.setattr(app_modul.notify, "stoppt", lambda: None)
    monkeypatch.setattr(app_modul, "TEILLADEN_ABSTAND_S", 0.5)
    # Start mit Polster (09.12.): Die Tracks dieses Tests dauern nur 2 s; die Regeln gelten darum im Maßstab der Tracks (Polster 1,5 s statt 45 s, stille Frist 1 s statt 5 s, Abstand der Töne ``holen`` 1 s statt 10 s)
    monkeypatch.setattr(session_modul, "POLSTER_S", 1.5)
    monkeypatch.setattr(session_modul, "STILLE_S", 1.0)
    monkeypatch.setattr(session_modul, "HOLEN_TON_ABSTAND_S", 1.0)
    a = App(konfig_modul.lade(toml), melde_bereit=False)
    a.sync._zusatz = ("--bwlimit=7",)  # 7 KB/s: ein Track (32 KB) braucht etwa 4,5 s, er spielt 2 s
    toene: list[str] = []
    echt = a.toene.spiele
    a.toene.spiele = lambda ton, *args, **kw: (toene.append(ton), echt(ton, *args, **kw))[1]
    # Auswahl: alles Lokale und das Hörspiel; der Lauf ist „fertig“ (Hauptteil nicht dran): nur die Ziel-Phase
    eintraege = [{"serie": o, "ordner": o, "grund": "tobie", "bytes": 0} for o in [*scanne_lokal(box), "reihe"]]
    r = auswahl_modul.parse_auswahl({"v": 1, "revision": 1000, "liste_id": LISTE, "auswahl_id": "i", "gekuerzt": False, "eintraege": eintraege})
    assert r.gueltig
    a.auswahl.annehmen(r.auswahl)
    a.auswahl.setze_fertig(1000, {})
    await a.starte()
    yield {"app": a, "mpd": mpd, "box": box, "toene": toene, "nas": d}
    await a.beende()


async def test_tobie_auf_fehlendes_hoerspiel_wartet_mit_ton_und_ring_und_spielt_ab_dem_ersten_track(welt):
    a, box, port, toene = welt["app"], welt["box"], welt["mpd"].port, welt["toene"]
    a.sync.setze_netz("home")  # setzt ``letzter_start`` zurück: erst danach das Intervall „gerade gelaufen“, sonst startet der Takt einen eigenen Lauf
    a.sync.letzter_start = a.sync._mono()
    await a.sim.verarbeite(json.dumps({"befehl": "netz", "klasse": "home"}))
    a.ereignisse.put_nowait(ev.Aufgelegt(UID, "ntag", False, 0, "v1"))

    # Warten: Ton ``holen`` und Ring ``laedt`` sobald das Holen läuft
    await warte(lambda: "holen" in toene, 10.0, "(Ton holen)")
    await warte(lambda: a.ring_anzeige()["zustand"] == "laedt", 5.0, "(Ring laedt)")
    assert not (box / "reihe" / "f1" / "03.wav").exists()  # noch lange nicht alles da
    assert (await mpd_status(port))["state"] != "play"

    # Start nach dem ersten Track, nicht erst am Ende
    await warte(lambda: spielt_aus(port, "reihe/f1", "01.wav"), 20.0, "(Track 1 spielt)")
    assert not (box / "reihe" / "f1" / "03.wav").exists()
    assert a.sync.laeuft or (box / "reihe" / "f1" / "03.wav").exists()
    anzahl_holen = toene.count("holen")

    # Track 1 ist zu Ende, Track 2 noch nicht da: Pause mit Ton ``holen``, dann geht es von selbst weiter
    await warte(lambda: toene.count("holen") > anzahl_holen, 20.0, "(Pause am Track-Ende mit Ton holen)")
    await warte(lambda: spielt_aus(port, "reihe/f1", "02.wav"), 30.0, "(Track 2 spielt von selbst)")
    # der Ring zeigt „lädt“ nicht mehr, wenn gespielt wird; am Ende ist alles da und der Lauf fertig
    await warte(lambda: not a.sync.laeuft, 60.0, "(Lauf fertig)")
    assert (box / "reihe" / "f1" / "03.wav").exists() and a.ziele.offen is None
    await a._leere_ereignisse()
    assert a.kern.teil["idle"].sync_laeuft is False


async def test_zweiter_tobie_waehrend_der_ziel_phase_ersetzt_das_ziel_und_idle_sieht_das_ende(welt):
    """Das Pflicht-Ende mit echtem rsync: Abbruch für ein anderes Ziel, Neustart, am Ende hält ``idle`` den Sync nicht für laufend."""
    a, box, toene = welt["app"], welt["box"], welt["toene"]
    d = a.sync  # noqa: F841
    nas = welt["nas"]
    zweit = nas.quelle / "zweit"
    zweit.mkdir()
    audio.schreibe_serie_json(zweit, "zweit", "Zweit", ["g1"])
    audio.erzeuge_folge_ordner(zweit, "g1", ["01.wav"], dauer_s=1.0)
    eintraege = [{"serie": o, "ordner": o, "grund": "tobie", "bytes": 0} for o in [*scanne_lokal(box), "reihe", "zweit"]]
    r = auswahl_modul.parse_auswahl({"v": 1, "revision": 1001, "liste_id": LISTE, "auswahl_id": "j", "gekuerzt": False, "eintraege": eintraege})
    a.auswahl.annehmen(r.auswahl)
    a.auswahl.setze_fertig(1001, {})
    k = ev.Konfig(2, LISTE, {UID: ev.Zuordnung("serie", "reihe"), UID2: ev.Zuordnung("serie", "zweit")}, ev.LeiseZeiten("Europe/Berlin", ()), ev.GuteNacht(30, 60))
    a.ereignisse.put_nowait(ev.KonfigGeladen(k))
    zh: list[tuple] = []
    orig = a.ziele._melde
    a.ziele._melde = lambda e: (zh.append((e.serie_id, e.stand, e.grund)) if isinstance(e, ev.ZielHolen) else None, orig(e))[1]
    a.sync.setze_netz("home")
    a.sync.letzter_start = a.sync._mono()
    await a.sim.verarbeite(json.dumps({"befehl": "netz", "klasse": "home"}))
    a.ereignisse.put_nowait(ev.Aufgelegt(UID, "ntag", False, 0, "v1"))
    await warte(lambda: ("reihe", "laeuft", None) in zh, 10.0, "(reihe läuft)")
    a.ereignisse.put_nowait(ev.Abgehoben(1, "v1"))
    a.ereignisse.put_nowait(ev.Aufgelegt(UID2, "ntag", False, 0, "v2"))
    await warte(lambda: ("zweit", "laeuft", None) in zh, 30.0, "(zweit läuft nach dem Abbruch für das neue Ziel)")
    assert ("reihe", "ende", "ersetzt") in zh and zh.index(("reihe", "ende", "ersetzt")) < zh.index(("zweit", "laeuft", None))
    await warte(lambda: not a.sync.laeuft and ("zweit", "ende", None) in zh, 60.0, "(zweit fertig)")
    await a._leere_ereignisse()
    assert [z for z in zh if z[0] == "reihe" and z[1] == "ende"] == [("reihe", "ende", "ersetzt")]  # genau ein ``ende``, kein falsches
    assert [z for z in zh if z[0] == "zweit" and z[1] == "ende"] == [("zweit", "ende", None)]
    assert a.kern.teil["idle"].sync_laeuft is False


async def test_abbruch_fuer_das_ziel_nach_geholtem_liest_mpd_ein_bevor_die_bibliothek_es_zeigt(welt):
    """W1-4 B2: Der Hauptteil holt gerade (Revision nicht fertig), ein Tobie mit demselben Hörspiel liegt auf: Abbruch ``ziel``, Neustart mit Ziel-Phase.
    Das volle Neuladen nach dem Abbruch zeigt Track 1; MPD muss ihn dann schon kennen (sonst ``datei_fehlt`` und Pause mit Fehlerton)."""
    a, box, port = welt["app"], welt["box"], welt["mpd"].port
    # Revision 1001 ist nicht fertig: der Hauptteil ist dran und holt ``reihe`` langsam
    a.auswahl.annehmen(auswahl_modul.parse_auswahl({
        "v": 1, "revision": 1001, "liste_id": LISTE, "auswahl_id": "j", "gekuerzt": False,
        "eintraege": [{"serie": o, "ordner": o, "grund": "tobie", "bytes": 0} for o in [*scanne_lokal(box), "reihe"]],
    }).auswahl)
    fehler: list[str] = []
    orig_verarbeite = a.verarbeite

    def verarbeite(e):
        if isinstance(e, ev.PlayerFehler):
            fehler.append(e.art)
        return orig_verarbeite(e)

    a.verarbeite = verarbeite
    verletzt: list[tuple] = []
    echt = a._lade_voll

    async def lade_voll():
        auf_platte = {str(p.relative_to(box)) for p in (box / "reihe").rglob("*.wav")}
        await echt()
        c = MPDClient()
        await c.connect("127.0.0.1", port)
        try:
            mpd = {e["file"] for e in await c.listall("reihe") if "file" in e}
        except CommandError:  # MPD kennt den Ordner noch gar nicht
            mpd = set()
        finally:
            c.disconnect()
        if auf_platte - mpd:
            verletzt.append(tuple(sorted(auf_platte - mpd)))

    a._lade_voll = lade_voll
    a.sync.setze_netz("home")
    a.sync.letzter_start = a.sync._mono()
    await a.sim.verarbeite(json.dumps({"befehl": "netz", "klasse": "home"}))
    await a._sync_starten(ev.SyncStarten("auswahl_neu"))
    await warte(lambda: a.sync.laeuft and a.sync.phase == "haupt", 10.0, "(Hauptteil läuft)")
    await warte(lambda: (box / "reihe" / "f1" / "01.wav").exists(), 20.0, "(Track 1 geholt)")
    assert not (box / "reihe" / "f1" / "03.wav").exists()
    a.ereignisse.put_nowait(ev.Aufgelegt(UID, "ntag", False, 0, "v1"))
    await warte(lambda: spielt_aus(port, "reihe/f1", "01.wav"), 30.0, "(Track 1 spielt)")
    assert fehler == [] and verletzt == []
    await warte(lambda: not a.sync.laeuft, 90.0, "(Lauf fertig)")


async def test_start_erst_mit_polster_track_2_muss_da_sein(welt, monkeypatch):
    """Start mit Polster (CP-2): ``POLSTER_S`` 3 s bei Tracks von 2 s: Track 1 allein reicht nicht, die Box wartet (Ring ``laedt``) und startet, wenn Track 2 da ist."""
    monkeypatch.setattr(session_modul, "POLSTER_S", 3.0)
    a, box, port = welt["app"], welt["box"], welt["mpd"].port
    a.sync.setze_netz("home")
    a.sync.letzter_start = a.sync._mono()
    await a.sim.verarbeite(json.dumps({"befehl": "netz", "klasse": "home"}))
    a.ereignisse.put_nowait(ev.Aufgelegt(UID, "ntag", False, 0, "v1"))
    await warte(lambda: (box / "reihe" / "f1" / "01.wav").exists(), 20.0, "(Track 1 da)")
    assert not (box / "reihe" / "f1" / "02.wav").exists()
    assert (await mpd_status(port))["state"] != "play"  # 2 s Polster < 3 s
    await warte(lambda: spielt_aus(port, "reihe/f1", "01.wav"), 30.0, "(Start nach Track 2)")
    assert (box / "reihe" / "f1" / "02.wav").exists()
