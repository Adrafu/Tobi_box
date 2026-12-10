"""Statussammler der Stufe 2: Prüfpunkt Leser (12.2) und Status-JSON (mqtt-v1, 3.3)."""

from __future__ import annotations

import pytest

from tobibox import __commit__, __version__
from tobibox import events as ev
from tobibox.events import Jetzt
from tobibox.outbox import zeitstempel
from tobibox.status import Statussammler
from tobibox.sync import SyncFortschritt

J = Jetzt(1000.0, 1_700_000_000.0, "ntp", True)
HALLO = ev.LeserHallo(1, "1.0.0", "fa4e0000", "4.2")
S1 = ev.Serie("s1", "Der Rabe", "normal", "s1", ("a.mp3",))


def mit(*ereignisse, **kw) -> Statussammler:
    s = Statussammler(**kw)
    for e in ereignisse:
        s.beobachte(e, J)
    return s


def test_leser_vor_dem_ersten_hallo_ist_getrennt():
    assert mit().leser(J.mono) == "getrennt"


def test_leser_nach_hallo_ist_ok():
    assert mit(HALLO).leser(J.mono) == "ok"


@pytest.mark.parametrize("grund", ["getrennt", "kein_herzschlag", "hello_timeout"])
def test_leser_nach_ausfall_getrennt_bis_zum_naechsten_hallo(grund):
    s = mit(HALLO, ev.LeserAlarm(grund))
    assert s.leser(J.mono) == "getrennt"
    s.beobachte(HALLO, J)
    assert s.leser(J.mono) == "ok"


def test_leser_protokoll_unbekannt_ist_fehler_auch_ohne_hallo():
    assert mit(ev.LeserAlarm("proto_unbekannt")).leser(J.mono) == "fehler"
    assert mit(HALLO, ev.LeserAlarm("proto_unbekannt")).leser(J.mono) == "fehler"


def test_leser_fehler_nur_zehn_sekunden_und_nur_schwere_fehler():
    s = mit(HALLO, ev.LeserFehler("x", "y", "fehler"))
    assert s.leser(J.mono + 10.0) == "fehler" and s.leser(J.mono + 10.1) == "ok"
    for schwere in ("warnung", "hinweis"):
        assert mit(HALLO, ev.LeserFehler("x", "y", schwere)).leser(J.mono) == "ok"


def test_leser_simulation_gewinnt():
    assert mit(ev.LeserAlarm("getrennt"), leser_simulation=True).leser(J.mono) == "simulation"


def zm(**kw):
    basis = dict(sitzung="spielt", strom="aktiv", serie_id="s1", lernmodus=False, ruhe="normal", gute_nacht="aus",
                 figur_liegt=True, folge="a.mp3", track=2)
    return ev.ZustandMelden(**{**basis, **kw})


def test_status_json_vor_dem_ersten_ereignis():
    d = Statussammler().als_dict(J, (S1,), 1234)
    assert d["v"] == 1 and d["zustand"] == "leer" and d["serie"] is None and d["folge"] is None
    assert d["netz"] == "offline" and d["leser"] == "getrennt" and d["firmware"] is None
    assert d["konfig"] == {"revision": 0, "liste_id": ""} and d["speicher_frei_mb"] == 1234
    assert d["zeitquelle"] == "ntp" and d["zeit_ok"] is True and d["protokoll"] == 1
    assert d["letzter_fehler"] is None and d["akku_prozent"] is None and d["lader"] is None


def test_status_json_aus_den_beobachteten_werten():
    s = mit(HALLO, ev.NetzKlasse("hotspot"), ev.AkkuStand(76), ev.LaderGeaendert(False))
    s.befehl(zm(lernmodus=True), J)
    s.befehl(ev.Protokoll("player", "ERROR", "mpd_weg", "fehler"), J)
    d = s.als_dict(J, (S1,), 10)
    assert (d["zustand"], d["lernmodus"]) == ("spielt", True)
    assert d["serie"] == {"id": "s1", "name": "Der Rabe"} and d["folge"] == {"name": "a.mp3", "track": 2}
    assert (d["netz"], d["akku_prozent"], d["lader"], d["firmware"], d["leser"]) == ("hotspot", 76, False, "1.0.0", "ok")
    assert d["letzter_fehler"] == {"zeit": zeitstempel(J.wall), "text": "mpd_weg fehler"}  # Zeitstempel-String (mqtt-v1.md 3.3)
    assert isinstance(d["letzter_fehler"]["zeit"], str) and d["letzter_fehler"]["zeit"].endswith("Z")


def test_status_json_still_nur_wenn_ein_tobie_still_liegt():
    """Ohne Überraschung (mqtt-v1.md 3.3): optionales Objekt ``still``; ``serie_id`` und ``folge`` nur bei ``fehlt``."""
    s = Statussammler()
    s.befehl(zm(), J)
    assert "still" not in s.als_dict(J, (S1,), 1)  # kein Stillsein: das Feld fehlt
    s.befehl(zm(sitzung="pausiert", serie_id=None, folge=None, track=None, still="ohne_zuordnung"), J)
    assert s.als_dict(J, (S1,), 1)["still"] == {"grund": "ohne_zuordnung"}
    s.befehl(zm(sitzung="pausiert", serie_id=None, folge=None, track=None, still="gesperrt"), J)
    assert s.als_dict(J, (S1,), 1)["still"] == {"grund": "gesperrt"}
    s.befehl(zm(sitzung="pausiert", serie_id=None, folge=None, track=None, still="fehlt", still_serie="neu", still_folge=None), J)
    assert s.als_dict(J, (S1,), 1)["still"] == {"grund": "fehlt", "serie_id": "neu", "folge": None}
    s.befehl(zm(sitzung="pausiert", serie_id=None, folge=None, track=None, still="fehlt", still_serie="neu", still_folge="n2"), J)
    assert s.als_dict(J, (S1,), 1)["still"] == {"grund": "fehlt", "serie_id": "neu", "folge": "n2"}


def test_status_json_folge_fertig_folgt_zustand_melden():
    """Folge fertig (mqtt-v1.md 3.3, N3-B2): optionales bool; fehlt vor dem ersten ``ZustandMelden``, danach immer da (wie ``figur_liegt``)."""
    s = Statussammler()
    assert "folge_fertig" not in s.als_dict(J, (S1,), 1)
    s.befehl(zm(), J)
    assert s.als_dict(J, (S1,), 1)["folge_fertig"] is False
    s.befehl(zm(sitzung="pausiert", figur_liegt=False, folge_fertig=True), J)
    d = s.als_dict(J, (S1,), 1)
    assert d["folge_fertig"] is True and d["figur_liegt"] is False and d["zustand"] == "pausiert"
    s.befehl(zm(sitzung="spielt"), J)
    assert s.als_dict(J, (S1,), 1)["folge_fertig"] is False


def test_status_json_herunterfahren_und_serie_ohne_namen():
    s = Statussammler()
    s.befehl(zm(strom="herunterfahren", serie_id="unbekannt-id", folge=None, track=None), J)
    d = s.als_dict(J, (S1,), 1)
    assert d["zustand"] == "herunterfahren" and d["serie"] == {"id": "unbekannt-id", "name": "unbekannt-id"}
    assert d["folge"] is None


def test_status_json_konfig_aus_dem_letzten_konfig_geladen():
    k = ev.Konfig(7, "a3f9c1e07b2d4856", {}, ev.LeiseZeiten("Europe/Berlin", ()), ev.GuteNacht(30, 60))
    d = mit(ev.KonfigGeladen(k)).als_dict(J, (), 1)
    assert d["konfig"] == {"revision": 7, "liste_id": "a3f9c1e07b2d4856"}


def test_warnungen_im_protokoll_sind_kein_letzter_fehler():
    s = Statussammler()
    s.befehl(ev.Protokoll("x", "WARNING", "a", "b"), J)
    assert s.als_dict(J, (), 1)["letzter_fehler"] is None


def test_leser_simulation_zeigt_simulation_auch_ohne_hallo():
    s = Statussammler(leser_simulation=True)
    assert s.leser(0.0) == "simulation"
    assert s.als_dict(J, (S1,), 1)["leser"] == "simulation"


# --- sync und update (AP 3.3, core-interface 12.1) ------------------------------------------------


def test_sync_ohne_ereignis_ist_idle():
    d = mit().als_dict(J, [], 100)
    assert d["sync"] == {"zustand": "idle", "letzter_ende": None, "ergebnis": None, "grund": None, "neu": 0}
    assert d["update"] == {"zustand": "ok", "version": d["version"], "grund": None}


def test_sync_gestartet_dann_fertig():
    s = mit(ev.SyncGestartet())
    assert s.als_dict(J, [], 1)["sync"]["zustand"] == "laeuft"
    s.beobachte(ev.SyncFertig(neu=3, geloescht=1), J)
    assert s.als_dict(J, [], 1)["sync"] == {
        "zustand": "idle", "letzter_ende": zeitstempel(J.wall), "ergebnis": "ok", "grund": None, "neu": 3}


def _bei(s: Statussammler, mono: float, e) -> None:
    s.beobachte(e, Jetzt(mono, J.wall + (mono - J.mono), "ntp", True))


def test_sync_prozent_fehlt_ohne_fortschritt_und_ausserhalb_des_laufs():
    s = mit(ev.SyncGestartet())
    assert "prozent" not in s.als_dict(J, [], 1)["sync"]
    _bei(s, 1001.0, SyncFortschritt(10, 1))
    assert s.als_dict(J, [], 1)["sync"]["prozent"] == 10
    s.beobachte(ev.SyncFertig(neu=1, geloescht=0), J)
    assert "prozent" not in s.als_dict(J, [], 1)["sync"]
    s = mit(ev.SyncGestartet(), SyncFortschritt(10, 1), ev.SyncAbgebrochen("kein_platz"))
    assert "prozent" not in s.als_dict(J, [], 1)["sync"]


def test_sync_prozent_gedrosselt_schritt_und_abstand_muessen_beide_gelten():
    s = mit(ev.SyncGestartet())
    t0 = 1000.0
    _bei(s, t0, SyncFortschritt(10, 1))  # erste Zahl geht gleich hinaus
    wert = lambda: s.als_dict(J, [], 1)["sync"]["prozent"]  # noqa: E731
    assert wert() == 10
    _bei(s, t0 + 60, SyncFortschritt(13, 2))  # Abstand da, Schritt zu klein
    assert wert() == 10
    _bei(s, t0 + 10, SyncFortschritt(40, 3))  # Schritt da, Abstand zu kurz
    assert wert() == 10
    _bei(s, t0 + 29.9, SyncFortschritt(40, 3))
    assert wert() == 10
    _bei(s, t0 + 30, SyncFortschritt(40, 3))  # beides erfüllt
    assert wert() == 40
    _bei(s, t0 + 61, SyncFortschritt(45, 4))  # genau 5 Punkte, 31 s
    assert wert() == 45


def test_sync_prozent_neuer_lauf_beginnt_ohne_alte_zahl():
    s = mit(ev.SyncGestartet(), SyncFortschritt(90, 5), ev.SyncFertig(neu=5, geloescht=0), ev.SyncGestartet())
    assert "prozent" not in s.als_dict(J, [], 1)["sync"]


def test_sync_abgebrochen_durch_regel_ist_kein_fehler():
    d = mit(ev.SyncAbgebrochen("regel")).als_dict(J, [], 1)["sync"]
    assert (d["zustand"], d["ergebnis"], d["grund"]) == ("idle", "abgebrochen", "regel")


def test_sync_abgebrochen_durch_herunterfahren_ist_kein_fehler():
    d = mit(ev.SyncGestartet(), ev.SyncAbgebrochen("herunterfahren")).als_dict(J, [], 1)["sync"]
    assert (d["zustand"], d["ergebnis"], d["grund"]) == ("idle", "abgebrochen", "herunterfahren")


def test_sync_abgebrochen_aus_anderem_grund_ist_fehler():
    d = mit(ev.SyncGestartet(), ev.SyncAbgebrochen("kein_platz")).als_dict(J, [], 1)["sync"]
    assert (d["zustand"], d["ergebnis"], d["grund"]) == ("fehler", "abgebrochen", "kein_platz")


def test_sync_abgebrochen_fuer_ziel_bleibt_laeuft_ohne_prozent_und_ohne_fehler():
    s = mit(ev.SyncGestartet(), SyncFortschritt(40, 2), ev.SyncAbgebrochen("ziel"))
    d = s.als_dict(J, [], 1)["sync"]
    assert d["zustand"] == "laeuft"
    assert "prozent" not in d
    s.beobachte(ev.SyncGestartet(), J)  # der Neustart
    assert s.als_dict(J, [], 1)["sync"]["zustand"] == "laeuft"
    s.beobachte(ev.SyncAbgebrochen("nichts_zu_holen"), J)  # folgt kein Neustart, gilt das schließende Ereignis
    assert s.als_dict(J, [], 1)["sync"]["zustand"] != "laeuft"


def test_update_folgt_update_json_ueber_update_zustand():
    s = mit()
    assert s.als_dict(J, [], 1)["update"] == {"zustand": "ok", "version": __version__, "grund": None}
    s.beobachte(ev.UpdateZustand("laeuft", "0.2.0", ziel="0.2.1"), J)
    assert s.als_dict(J, [], 1)["update"] == {"zustand": "laeuft", "version": "0.2.0", "grund": None, "ziel": "0.2.1"}
    s.beobachte(ev.UpdateZustand("testing", "0.2.1", ziel="0.2.1"), J)
    assert s.als_dict(J, [], 1)["update"] == {"zustand": "testing", "version": "0.2.1", "grund": None, "ziel": "0.2.1"}
    s.beobachte(ev.UpdateZustand("ok", "0.2.1"), J)
    assert s.als_dict(J, [], 1)["update"] == {"zustand": "ok", "version": "0.2.1", "grund": None}


def test_update_failed_vor_dem_umlegen_und_nach_dem_rueckfall():
    s = mit()
    s.beobachte(ev.UpdateZustand("failed", "0.2.0", ziel="0.2.1", rueckfall=False, grund="Zu wenig Platz."), J)
    assert s.als_dict(J, [], 1)["update"] == {"zustand": "failed", "version": "0.2.0", "grund": "Zu wenig Platz.", "ziel": "0.2.1", "rueckfall": False}
    s.beobachte(ev.UpdateZustand("failed", "0.2.0", ziel="0.2.1", rueckfall=True, grund="Die Prüfung ist durchgefallen: mpd."), J)
    u = s.als_dict(J, [], 1)["update"]
    assert u["rueckfall"] is True and u["grund"].startswith("Die Prüfung")


def test_update_gestartet_und_selbsttest_aendern_den_status_nicht():
    s = mit()
    s.beobachte(ev.UpdateGestartet("0.2.1", "a" * 40), J)
    s.beobachte(ev.SelbsttestErgebnis(False, "mpd"), J)
    assert s.als_dict(J, [], 1)["update"]["zustand"] == "ok"


def test_status_nennt_version_und_commit():
    d = mit().als_dict(J, [], 1)
    assert d["version"] == __version__ and d["commit"] == __commit__


def test_sync_abbruch_update_ist_kein_fehler():
    s = mit()
    s.beobachte(ev.SyncAbgebrochen("update"), J)
    assert s.als_dict(J, [], 1)["sync"]["zustand"] == "idle"


def test_status_dicts_sind_unabhaengige_kopien():
    s = mit()
    d = s.als_dict(J, [], 1)
    d["sync"]["zustand"] = "kaputt"
    assert s.als_dict(J, [], 1)["sync"]["zustand"] == "idle"


def test_luecke_ohne_netz_still_ohne_serie_und_folge_und_serie_bleibt_gefuellt():
    """Lücke ohne Netz (4.2, L3): im stillen Warten meldet der echte Kern ``still.grund = luecke`` (ohne ``serie_id``/``folge`` darin),
    ``figur_liegt`` und weiter die ``serie`` des Tobies (wie bei ``beendet`` mit ``medien_ziel``)."""
    from conftest import KernHarnisch, mk_konfig

    from tobibox import session

    UID = "04dd0001"
    lu = ev.Serie(
        "lu", "Lücke", "normal", "lu", ("f1",), {"f1": ("f1/01.mp3", "f1/02.mp3")}, dauern={"f1": (60.0, None)}, soll=("f1",),
        fehlende_tracks={"f1": frozenset({"f1/02.mp3"})},
    )
    k = KernHarnisch(serien=(lu,))
    k.sende(ev.KonfigGeladen(mk_konfig({UID: ev.Zuordnung("serie", "lu")})))
    s = Statussammler()
    s.beobachte(ev.GeraeteEinstellungen(60, 40, 25), J)

    def melde(out):
        for b in out:
            if isinstance(b, ev.ZustandMelden):
                s.befehl(b, J)

    melde(k.sende(ev.Aufgelegt(UID, "ntag", False, 0, "v1")))
    melde(k.sende(ev.FolgeZuEnde("lu", "f1", gen=k.z.session.gen, teil=True)))
    melde(k.sende(ev.Takt(), dt=session.STILLE_S + 0.5))
    assert k.z.session.luecke_still
    d = s.als_dict(J, (lu,), 1)
    assert d["still"] == {"grund": "luecke"}
    assert d["serie"] == {"id": "lu", "name": "Lücke"}  # ``serie`` bleibt gefüllt
    assert session.figur_liegt(k.z.session)
