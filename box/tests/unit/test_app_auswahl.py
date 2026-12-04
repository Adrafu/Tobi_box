"""``App`` und die Auswahl je Box: Vergleich und ``SyncStarten("auswahl_neu")``, Bestätigung, Sperre je Revision, Neu einlesen nach Abbruch.

Ohne rsync und ohne Broker: ``Sync.start`` ist ersetzt und merkt sich nur den Grund (der Sync selbst: ``test_sync_auswahl.py``).
"""

from __future__ import annotations

import asyncio
from dataclasses import replace

import pytest
from fixtures.dienst import baue_dienst, mqtt_abschnitt, netz_strom_abschnitt, sync_abschnitt

from tobibox import app as app_modul
from tobibox import auswahl as a
from tobibox import events as ev
from tobibox.auswahl import scanne_lokal

pytestmark = pytest.mark.asyncio

LISTE = "a3f9c1e07b2d4856"


def auswahl_fuer(ordner, revision=1000, gekuerzt=False, **kw):
    eintraege = [{"serie": f"s-{o}", "ordner": o, "grund": "tobie", "bytes": 0} for o in ordner]
    r = a.parse_auswahl({"v": 1, "revision": revision, "liste_id": LISTE, "auswahl_id": f"id{revision}", "gekuerzt": gekuerzt, "eintraege": eintraege, **kw})
    assert r.gueltig
    return r.auswahl


@pytest.fixture
async def d(tmp_path, kurz, monkeypatch):
    monkeypatch.setattr(app_modul, "AUSWAHL_SAMMELN_S", 0)
    dienst = baue_dienst(tmp_path, kurz, monkeypatch, netz_strom_abschnitt() + sync_abschnitt(1))
    await dienst.app.starte()
    gestartet: list[str] = []

    async def start(grund="ha", ziel=None):
        if grund != "takt":  # der Takt (alle 0,1 s) ruft ``start("takt")``: nicht Gegenstand dieser Tests
            gestartet.append(grund)
            dienst.ziele_gestartet.append(ziel)
        return True

    dienst.app.sync.start = start
    dienst.gestartet = gestartet
    dienst.ziele_gestartet = []
    await dienst.sim(befehl="netz", klasse="home")
    yield dienst
    await dienst.app.beende()


async def melde(d, auswahl):
    d.app.auswahl.annehmen(auswahl)
    await d.sende(ev.AuswahlNeu(auswahl.revision, auswahl.liste_id, auswahl))


async def warte_start(d, grund):
    await d.warte(lambda: grund in d.gestartet, 3.0, f"SyncStarten({grund})")
    await d.ruhe()


async def nichts(d, pause=0.15):
    await asyncio.sleep(pause)
    await d.ruhe()


async def test_neue_auswahl_mit_fehlendem_eintrag_startet_einen_sync(d):
    await melde(d, auswahl_fuer(["gibt-es-lokal-nicht"]))
    await warte_start(d, "auswahl_neu")
    assert d.gestartet == ["auswahl_neu"]


async def test_ein_nicht_ausgewaehlter_lokaler_ordner_startet_einen_sync(d):
    lokal = scanne_lokal(d.medien)
    assert lokal  # erzeuge_medien hat Serien angelegt
    await melde(d, auswahl_fuer(list(lokal)[:-1]))  # der letzte lokale Ordner ist nicht mehr ausgewählt
    await warte_start(d, "auswahl_neu")


async def test_stimmt_der_plan_mit_der_bibliothek_ueberein_startet_nichts(d):
    await melde(d, auswahl_fuer(list(scanne_lokal(d.medien))))
    await nichts(d)
    assert d.gestartet == []


async def test_bewusst_weggelassenes_zaehlt_nicht(d):
    lokal = list(scanne_lokal(d.medien))
    auswahl = auswahl_fuer(lokal + ["zu-gross"])
    d.app.auswahl.merke_stand({"ignoriert": ["s-zu-gross"]})  # der letzte Lauf hat ihn weggelassen
    await melde(d, auswahl)
    await nichts(d)
    assert d.gestartet == []


async def test_sperre_je_revision(d):
    auswahl = auswahl_fuer(["fehlt"])
    d.app.auswahl.annehmen(auswahl)
    d.app.auswahl.setze_fertig(auswahl.revision, {})  # ein Lauf hat diese Revision schon umgesetzt
    await d.sende(ev.AuswahlNeu(auswahl.revision, LISTE, auswahl))
    await nichts(d)
    assert d.gestartet == []
    await melde(d, auswahl_fuer(["fehlt"], revision=1001))  # eine neue Revision setzt die Sperre zurück
    await warte_start(d, "auswahl_neu")


async def test_nicht_erlaubtes_netz_startet_keinen_sync_der_takt_holt_es_nach(d):
    await d.sim(befehl="netz", klasse="offline")
    await melde(d, auswahl_fuer(["fehlt"]))
    await nichts(d)
    assert d.gestartet == []


async def test_mehrere_revisionen_kurz_hintereinander_ein_vergleich(d, monkeypatch):
    monkeypatch.setattr(app_modul, "AUSWAHL_SAMMELN_S", 0.2)
    for r in (1000, 1001, 1002):
        d.app.auswahl.annehmen(auswahl_fuer(["fehlt"], revision=r))
        await d.sende(ev.AuswahlNeu(r, LISTE, d.app.auswahl.auswahl))
    await warte_start(d, "auswahl_neu")
    await nichts(d, 0.4)
    assert d.gestartet == ["auswahl_neu"]


async def test_neue_revision_waehrend_eines_laufs_wird_danach_neu_gerechnet(d):
    sy = d.app.sync
    sy._aufgabe = asyncio.get_running_loop().create_future()  # ein Lauf ist im Gange
    await melde(d, auswahl_fuer(["fehlt"]))
    await nichts(d)
    assert d.gestartet == []  # kein Abbruch, kein zweiter Lauf
    sy._aufgabe.set_result(None)
    await d.sende(ev.SyncFertig(0, 0))
    await warte_start(d, "auswahl_neu")


# --- B9: neue Revision während des Holens ------------------------------------------------------------------------------


async def holen_laeuft(d, revision=1000, abbrechbar=True):
    """Ein Lauf steckt im Holen der Revision ``revision``; er endet mit ``abgebrochen``/``auswahl_neu``, sobald ``holen_abbrechen`` ihn dazu auffordert."""
    sy = d.app.sync
    sy._holen_revision = revision

    async def lauf():
        while sy._abbruch_grund is None:
            await asyncio.sleep(0.01)
        sy._holen_revision = None
        await d.sende(ev.SyncAbgebrochen(sy._abbruch_grund))

    sy._abbruch_grund = None
    sy._aufgabe = asyncio.get_running_loop().create_task(lauf())
    return sy._aufgabe


async def test_b9_nach_ruhe_im_holen_wird_abgebrochen_und_sofort_neu_gestartet(d, monkeypatch):
    monkeypatch.setattr(app_modul, "AUSWAHL_ABBRUCH_RUHE_S", 0.3)
    lauf = await holen_laeuft(d)
    await melde(d, auswahl_fuer(["fehlt"], revision=1001))
    await asyncio.sleep(0.15)
    assert d.gestartet == [] and not lauf.done()  # noch in der Ruhefrist
    await warte_start(d, "auswahl_neu")
    assert lauf.done() and d.app.sync._abbruch_grund == "auswahl_neu"
    assert d.gestartet == ["auswahl_neu"] and d.app._nachlauf is None  # ein Start, kein zweiter über ``_nachlauf``
    await nichts(d, 0.5)
    assert d.gestartet == ["auswahl_neu"]


async def test_b9_ergebnis_abgebrochen_kommt_vor_dem_neuen_start(d, monkeypatch):
    monkeypatch.setattr(app_modul, "AUSWAHL_ABBRUCH_RUHE_S", 0.2)
    reihe: list[str] = []
    orig_start = d.app.sync.start

    async def start(grund="ha"):
        if grund == "auswahl_neu":
            reihe.append("start")
        return await orig_start(grund)

    d.app.sync.start = start
    orig = d.app._melde_an_sync

    def melde_an(e):
        if isinstance(e, ev.SyncAbgebrochen):
            reihe.append(f"abgebrochen:{e.grund}")
        return orig(e)

    d.app._melde_an_sync = melde_an
    await holen_laeuft(d)
    await melde(d, auswahl_fuer(["fehlt"], revision=1001))
    await warte_start(d, "auswahl_neu")
    assert reihe == ["abgebrochen:auswahl_neu", "start"]


async def test_b9_weitere_revision_startet_die_ruhefrist_neu(d, monkeypatch):
    monkeypatch.setattr(app_modul, "AUSWAHL_ABBRUCH_RUHE_S", 0.4)
    lauf = await holen_laeuft(d)
    await melde(d, auswahl_fuer(["fehlt"], revision=1001))
    await asyncio.sleep(0.25)
    await melde(d, auswahl_fuer(["fehlt"], revision=1002))  # nach 0,25 von 0,4: Zähler neu
    await asyncio.sleep(0.25)  # 0,5 nach der ersten, 0,25 nach der zweiten
    assert not lauf.done() and d.gestartet == []
    await warte_start(d, "auswahl_neu")
    assert lauf.done()


async def test_b9_sync_nicht_erlaubt_kein_abbruch_nachlauf_wie_bisher(d, monkeypatch):
    monkeypatch.setattr(app_modul, "AUSWAHL_ABBRUCH_RUHE_S", 0.2)
    lauf = await holen_laeuft(d)
    await d.sim(befehl="netz", klasse="hotspot")  # Hotspot ohne Lader: kein Sync erlaubt (regelwidrig, aber der Lauf wird nicht angefasst)
    sy = d.app.sync
    sy._am_lader = False
    sy._akku = 40
    assert not sy.erlaubt()
    await melde(d, auswahl_fuer(["fehlt"], revision=1001))
    await nichts(d, 0.5)
    assert not lauf.done() and sy._abbruch_grund is None and d.gestartet == []
    assert d.app._nachlauf == "auswahl_neu"  # der Lauf endet normal, danach wird neu gerechnet
    lauf.cancel()


async def test_b9_waehrend_der_planphase_kein_abbruch_kein_doppellauf(d, monkeypatch):
    monkeypatch.setattr(app_modul, "AUSWAHL_ABBRUCH_RUHE_S", 0.2)
    sy = d.app.sync
    sy._aufgabe = asyncio.get_running_loop().create_future()  # Lauf in der Planphase: ``holen_revision`` ist ``None``
    await melde(d, auswahl_fuer(["fehlt"], revision=1001))
    await nichts(d, 0.5)
    assert sy._abbruch_grund is None and d.gestartet == [] and d.app._holen_abbruch_aufgabe is None
    sy._aufgabe.set_result(None)
    await d.sende(ev.SyncFertig(0, 0))
    await warte_start(d, "auswahl_neu")
    await nichts(d, 0.4)
    assert d.gestartet == ["auswahl_neu"]  # genau ein neuer Lauf


async def test_b9_endet_das_holen_vor_der_ruhefrist_gilt_der_normale_nachlauf(d, monkeypatch):
    monkeypatch.setattr(app_modul, "AUSWAHL_ABBRUCH_RUHE_S", 0.3)
    lauf = await holen_laeuft(d)
    await melde(d, auswahl_fuer(["fehlt"], revision=1001))
    await asyncio.sleep(0.1)
    d.app.sync._holen_revision = None  # rsync ist fertig, der Lauf räumt noch auf (Löschphase)
    await nichts(d, 0.5)
    assert d.app.sync._abbruch_grund is None and not lauf.done()  # das Aufräumen wird nie abgebrochen
    lauf.cancel()


async def test_b9_der_alle_modus_ohne_revision_wird_nicht_abgebrochen(d, monkeypatch):
    monkeypatch.setattr(app_modul, "AUSWAHL_ABBRUCH_RUHE_S", 0.2)
    sy = d.app.sync
    sy._aufgabe = asyncio.get_running_loop().create_future()  # rsync im Alle-Modus: ``_holen_revision`` bleibt ``None``
    assert sy.holen_revision is None and sy.holen_abbrechen("auswahl_neu") is False
    await melde(d, auswahl_fuer(["fehlt"], revision=1001))
    await nichts(d, 0.5)
    assert sy._abbruch_grund is None
    sy._aufgabe.set_result(None)


# --- Bestätigung -----------------------------------------------------------------------------------------------------------


def warten_lassen(d, revision=1000, bytes_=5000, anzahl=3):
    auswahl = auswahl_fuer(["x"], revision=revision)
    sp = d.app.auswahl
    sp.annehmen(auswahl)
    sp.setze_wartet(revision, {"revision": revision, "bytes": bytes_, "anzahl": anzahl, "grund": "auswahl"}, ["a", "b", "c"], {})
    return sp


def bestaetige(d, rev=1000, b=5000, n=3, bis=None, bid="b1"):
    return ev.LoeschenBestaetigen(rev, b, n, bid, bis if bis is not None else d.uhr.jetzt().wall + 120)


async def test_bestaetigung_gegen_den_wartenden_plan_startet_den_bestaetigten_lauf(d):
    sp = warten_lassen(d)
    await d.sende(bestaetige(d))
    await warte_start(d, "loeschen_bestaetigt")
    assert sp.bestaetigung["bytes_max"] == 5100 and sp.bestaetigung["ordner"] == ["a", "b", "c"] and sp.wartet() is None


@pytest.mark.parametrize("rev,b,n", [(999, 5000, 3), (1000, 4999, 3), (1000, 5000, 2)])
async def test_bestaetigung_mit_veraltetem_stand_wird_abgelehnt(d, rev, b, n):
    sp = warten_lassen(d)
    await d.sende(bestaetige(d, rev, b, n))
    await nichts(d)
    assert d.gestartet == [] and sp.bestaetigung is None and sp.wartet() is not None


async def test_bestaetigung_ohne_wartet_wird_abgelehnt(d):
    sp = d.app.auswahl
    sp.annehmen(auswahl_fuer(["x"]))
    await d.sende(bestaetige(d))
    await nichts(d)
    assert d.gestartet == [] and sp.bestaetigung is None


async def test_abgelaufene_bestaetigung_wird_ignoriert(d):
    sp = warten_lassen(d)
    await d.sende(bestaetige(d, bis=d.uhr.jetzt().wall - 1))  # ``ttl_s`` 120 ist um
    await nichts(d)
    assert d.gestartet == [] and sp.wartet() is not None


async def test_bei_unsicherer_uhr_befehl_abgelehnt_zeit_unsicher(d):
    sp = warten_lassen(d)
    gesendet = []
    orig = d.app._fuehre_aus

    async def spion(b, mono):
        if isinstance(b, ev.EreignisSenden):
            gesendet.append((b.art, dict(b.daten)))
        return await orig(b, mono)

    d.app._fuehre_aus = spion
    await d.sende(ev.ZeitquelleGeaendert("unbekannt", False))
    await d.sende(bestaetige(d, bid="b7"))
    await nichts(d)
    assert gesendet == [("befehl_abgelehnt", {"befehl": "loeschen_bestaetigen", "befehl_id": "b7", "grund": "zeit_unsicher"})]
    assert d.gestartet == [] and sp.wartet() is not None


async def test_bestaetigung_waehrend_eines_laufs_startet_danach(d):
    sy = d.app.sync
    sp = warten_lassen(d)
    sy._aufgabe = asyncio.get_running_loop().create_future()
    await d.sende(bestaetige(d))
    await nichts(d)
    assert d.gestartet == [] and sp.bestaetigung is not None
    sy._aufgabe.set_result(None)
    await d.sende(ev.SyncFertig(0, 0))
    await warte_start(d, "loeschen_bestaetigt")


async def test_bestaetigter_lauf_umgeht_sync_erlaubt_nicht(tmp_path, kurz, monkeypatch):
    dienst = baue_dienst(tmp_path, kurz, monkeypatch, netz_strom_abschnitt() + sync_abschnitt(1))
    await dienst.app.starte()
    try:
        await dienst.sim(befehl="netz", klasse="offline")
        sp = dienst.app.auswahl
        sp.annehmen(auswahl_fuer(["x"]))
        sp.setze_wartet(1000, {"revision": 1000, "bytes": 1, "anzahl": 1, "grund": "auswahl"}, ["a"], {})
        await dienst.sende(bestaetige(dienst, b=1, n=1))
        await dienst.ruhe()
        await dienst.warte(lambda: dienst.gesehen("SyncAbgebrochen"), 3.0, "SyncAbgebrochen")
        assert dienst.app.status.sync["grund"] == "regel" and sp.bestaetigung is not None  # die Bestätigung bleibt für den nächsten erlaubten Lauf
    finally:
        await dienst.app.beende()


# --- Status und ziel_fehlt ---------------------------------------------------------------------------------------------------


async def test_sync_ergebnis_wartet_bestaetigung(d):
    sp = warten_lassen(d)
    await d.sende(ev.SyncFertig(2, 0))
    assert d.app.status.sync["ergebnis"] == "wartet_bestaetigung" and d.app.status.sync["zustand"] == "idle"
    await d.sende(bestaetige(d))
    await d.sende(ev.SyncFertig(0, 3))
    assert d.app.status.sync["ergebnis"] == "ok"


async def test_ziel_fehlt_ist_gesperrt_wenn_der_lauf_etwas_weggelassen_hat(d):
    sp = d.app.auswahl
    auswahl = auswahl_fuer(["x"])
    sp.annehmen(auswahl)
    sp.setze_fertig(auswahl.revision, {"weggelassen_anzahl": 2})
    vorher = dict(d.app.status.sync)
    await d.app._sync_starten(ev.SyncStarten("ziel_fehlt"))
    await d.ruhe()
    assert d.gestartet == []  # ``idle`` bekommt trotzdem eine Antwort
    assert "SyncAbgebrochen" in d.app.gesehen
    assert d.app.status.sync["ergebnis"] == vorher["ergebnis"] and d.app.status.sync["zustand"] == "idle"


async def test_ziel_fehlt_ohne_weggelassenes_startet_wie_bisher(d):
    sp = d.app.auswahl
    auswahl = auswahl_fuer(["x"])
    sp.annehmen(auswahl)
    sp.setze_fertig(auswahl.revision, {"weggelassen_anzahl": 0})
    await d.app._sync_starten(ev.SyncStarten("ziel_fehlt"))
    assert d.gestartet == ["ziel_fehlt"]


async def test_ziel_fehlt_ohne_auswahl_startet_wie_bisher(d):
    await d.app._sync_starten(ev.SyncStarten("ziel_fehlt"))
    assert d.gestartet == ["ziel_fehlt"]


# --- Runde 4 (01.12.): ``ziel_fehlt`` je Ziel (CB-4), ``nichts_zu_holen`` (CB-5), Prüfung mit neuer Revision (CB-6), Warten (CB-8) -------------


def fertig_mit(d, auswahl, **stand):
    sp = d.app.auswahl
    sp.annehmen(auswahl)
    sp.setze_fertig(auswahl.revision, stand)
    return sp


async def bedarf(d, serie, folge=None):
    """Die Sitzung meldet ``SyncBedarf("ziel_fehlt")``; ``idle`` gibt ``SyncStarten`` aus, ``app`` entscheidet (Zählung: ``d.gestartet``)."""
    await d.sende(ev.SyncBedarf("ziel_fehlt", ziel=(serie, folge)))
    await d.ruhe()


async def test_cb4_ziel_fehlt_ist_nur_fuer_das_weggelassene_ziel_gesperrt(d):
    fertig_mit(d, auswahl_fuer(["x", "y"]), ignoriert=["s-x"], weggelassen_anzahl=1)
    await bedarf(d, "s-x")
    assert d.gestartet == []  # das Ziel hat der letzte Lauf bewusst weggelassen
    assert d.app.status.sync["zustand"] == "idle"


async def test_cb4_ein_anderes_ziel_derselben_revision_startet_einen_lauf(d):
    fertig_mit(d, auswahl_fuer(["x", "y"]), ignoriert=["s-x"], weggelassen_anzahl=1)
    await bedarf(d, "s-y")  # steht in der Auswahl und wurde nicht weggelassen: das Ziel erscheint vielleicht gerade erst auf dem NAS
    assert d.gestartet == ["ziel_fehlt"]


async def test_cb4_ein_ziel_ausserhalb_der_gueltigen_auswahl_startet_keinen_lauf(d):
    fertig_mit(d, auswahl_fuer(["x"]), weggelassen_anzahl=0)
    await bedarf(d, "s-fremd")
    assert d.gestartet == []
    assert "ZielHolen" in d.app.gesehen  # ``idle`` und die Sitzung bekommen eine Antwort (``ende("nicht_in_auswahl")``, W1-3)


async def test_cb4_ziel_ausserhalb_auch_vor_dem_ersten_lauf_der_revision(d):
    d.app.auswahl.annehmen(auswahl_fuer(["x"]))  # noch kein Lauf, keine Sperre
    await bedarf(d, "s-fremd")
    assert d.gestartet == []


async def test_cb4_folge_die_nicht_zum_folgen_ziel_gehoert_startet_keinen_lauf(d):
    eintraege = [{"serie": "s-x", "ordner": "x", "grund": "tobie", "bytes": 0, "folgen": ["f1.mp3"]}]
    r = a.parse_auswahl({"v": 1, "revision": 1000, "liste_id": LISTE, "auswahl_id": "i", "gekuerzt": False, "eintraege": eintraege})
    d.app.auswahl.annehmen(r.auswahl)
    await bedarf(d, "s-x", "f2.mp3")
    assert d.gestartet == []


async def test_cb4_folge_im_folgen_ziel_startet_einen_lauf(d):
    eintraege = [{"serie": "s-x", "ordner": "x", "grund": "tobie", "bytes": 0, "folgen": ["f1.mp3"]}]
    r = a.parse_auswahl({"v": 1, "revision": 1000, "liste_id": LISTE, "auswahl_id": "i", "gekuerzt": False, "eintraege": eintraege})
    d.app.auswahl.annehmen(r.auswahl)
    await bedarf(d, "s-x", "f1.mp3")
    assert d.gestartet == ["ziel_fehlt"]


async def test_cb4_im_zustand_wartet_sperrt_nur_den_hauptteil_nicht_die_ziel_phase(d):
    """W1 (``auswahl-je-box.md`` 5.5): Die Sperre im Zustand ``wartet`` gilt nur noch für den Hauptteil; die Ziel-Phase löscht nichts und läuft."""
    warten_lassen(d)
    await d.sende(ev.SyncBedarf("ziel_fehlt", ziel=ev.Ziel("s-x")))
    await d.ruhe()
    assert d.gestartet == ["ziel_fehlt"] and d.ziele_gestartet[0].ordner == "x"
    # ohne Ziel (``stumm``, E8) bleibt die grobe Sperre
    d.gestartet.clear()
    d.app.kern.teil["idle"] = replace(d.app.kern.teil["idle"], bedarf_ziel=("s-x", None), sync_laeuft=False, sync_offen_bis=None, ziel_versuche=())
    await d.app._sync_starten(ev.SyncStarten("ziel_fehlt"))
    assert d.gestartet == []


async def test_cb4_ohne_auswahl_startet_ziel_fehlt_wie_bisher(d):
    await bedarf(d, "s-egal")
    assert d.gestartet == ["ziel_fehlt"]


async def test_cb5_nichts_zu_holen_nicht_waehrend_eines_laufs(d):
    """Hat ``app`` selbst einen Lauf gestartet, darf ein unterdrücktes ``ziel_fehlt`` ``idle`` nicht „kein Sync läuft“ melden."""
    fertig_mit(d, auswahl_fuer(["x"]))
    d.app.sync._aufgabe = asyncio.get_running_loop().create_future()  # ein Lauf ist im Gange
    vorher = d.gesehen("SyncAbgebrochen")
    d.app.kern.teil["idle"] = replace(d.app.kern.teil["idle"], bedarf_ziel=("s-fremd", None))
    await d.app._sync_starten(ev.SyncStarten("ziel_fehlt"))
    await d.ruhe()
    assert d.gesehen("SyncAbgebrochen") == vorher and d.gestartet == []


async def test_cb6_neue_revision_waehrend_der_pruefung_wird_neu_entschieden(d, monkeypatch):
    lokal = list(scanne_lokal(d.medien))
    d.app.auswahl.annehmen(auswahl_fuer(lokal, revision=1000))  # passt zur Bibliothek: keine Abweichung
    echt = app_modul.scanne_lokal
    aufrufe = {"n": 0}

    def scan(pfad):
        aufrufe["n"] += 1
        r = echt(pfad)
        if aufrufe["n"] == 1:  # während des Scans kommt Revision 1001 (``AuswahlNeu`` findet die Aufgabe noch laufend)
            d.app.auswahl.annehmen(auswahl_fuer(["fehlt"], revision=1001))
        return r

    monkeypatch.setattr(app_modul, "scanne_lokal", scan)
    await d.sende(ev.AuswahlNeu(1000, LISTE, d.app.auswahl.auswahl))
    await warte_start(d, "auswahl_neu")
    assert aufrufe["n"] == 2


async def test_cb8_nur_mit_mqtt_wartet_der_erste_sync_auf_die_auswahl(tmp_path, kurz, monkeypatch):
    (tmp_path / "ohne").mkdir()
    (kurz / "ohne").mkdir()
    dienst = baue_dienst(tmp_path / "ohne", kurz / "ohne", monkeypatch, netz_strom_abschnitt() + sync_abschnitt(1))
    assert dienst.app.sync._auswahl_warten_s == 0
    (tmp_path / "mit").mkdir()
    (kurz / "mit").mkdir()
    dienst = baue_dienst(tmp_path / "mit", kurz / "mit", monkeypatch, netz_strom_abschnitt() + sync_abschnitt(1) + mqtt_abschnitt(1))
    assert dienst.app.sync._auswahl_warten_s == app_modul.AUSWAHL_THEMA_WARTEN_S == 60.0


# --- Neu einlesen --------------------------------------------------------------------------------------------------------------


async def test_bibliothek_wird_auch_nach_abbruch_mit_loeschen_neu_gelesen(d):
    n = len(d.gesehen("BibliothekGeladen"))
    await d.sende(ev.SyncAbgebrochen("netz_weg", 0))
    await nichts(d)
    assert len(d.gesehen("BibliothekGeladen")) == n  # nichts gelöscht: nichts neu lesen
    await d.sende(ev.SyncAbgebrochen("akku_tiefstand", 2))
    await d.warte(lambda: len(d.gesehen("BibliothekGeladen")) > n, 3.0, "Bibliothek neu geladen")


async def test_beim_herunterfahren_startet_app_keinen_sync(d, monkeypatch):
    monkeypatch.setattr(d.app, "_herunterfahren_laeuft", lambda: True)
    await melde(d, auswahl_fuer(["fehlt"]))
    sp = warten_lassen(d, revision=1001)
    await d.sende(bestaetige(d, rev=1001))
    d.app._nachlauf = "auswahl_neu"
    d.app._nach_lauf()
    await nichts(d)
    assert d.gestartet == []
    assert sp.bestaetigung is not None  # die Bestätigung ist gespeichert; der nächste Lauf setzt sie um
