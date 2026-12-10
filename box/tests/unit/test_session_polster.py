"""Start mit Polster (``docs/designs/start-polster.md`` 4, 5, 9; Paket P1): stille Frist bei Lücken am Ende, Start erst mit 45 s Polster, Weiterspielen nach einer lauten Lücke.

Treibt den Teilautomaten ``session`` mit dem ``SitzungsHarnisch`` (simulierte Uhr)."""

from __future__ import annotations

from dataclasses import replace

import pytest
from conftest import SitzungsHarnisch, abspielen, mk_konfig, zeiger, zeiger_speichern

from tobibox import events as ev
from tobibox import idle, led, pointer, session

UID_PO = "04bb0001"  # Serie "po" (Folge f1 mit vier Tracks, Folge f2)
UID_PO_FOLGE = "04bb0002"  # Folgen-Tobie auf Folge f1 der Serie "po"
UID_LK = "04bb0003"  # Serie "lk": Folge f2 fehlt
UID_ANDERS = "04bb0004"  # Serie "anders"

STILLE = session.STILLE_S
POLSTER = session.POLSTER_S

TRACKS = ("f1/01.mp3", "f1/02.mp3", "f1/03.mp3", "f1/04.mp3")
DAUERN = (60.0, 10.0, 50.0, 30.0)


def po(da=(0,), dauern=DAUERN, mit_f2=True, f1_tracks=TRACKS) -> ev.Serie:
    """Serie ``po``: Folge ``f1`` mit den Tracks laut ``da`` (Indizes) vorhanden, die übrigen fehlen; Folge ``f2`` (ein Track, 100 s) optional."""
    fehlt = frozenset(t for i, t in enumerate(f1_tracks) if i not in da)
    folgen = ("f1", "f2") if mit_f2 else ("f1",)
    tracks = {"f1": f1_tracks, "f2": ("f2",)} if mit_f2 else {"f1": f1_tracks}
    dau = {"f1": tuple(d if i in da else None for i, d in enumerate(dauern)), **({"f2": (100.0,)} if mit_f2 else {})}
    return ev.Serie(
        "po", "Polster", "normal", "po", folgen, tracks, dauern=dau, soll=("f1", "f2") if mit_f2 else ("f1",),
        fehlende_tracks={"f1": fehlt} if fehlt else {},
    )


LK = ev.Serie("lk", "Lücke", "normal", "lk", ("f1", "f3"), {"f1": ("f1",), "f3": ("f3",)}, dauern={"f1": (100.0,), "f3": (100.0,)}, soll=("f1", "f2", "f3"))
LK_VOLL = ev.Serie(
    "lk", "Lücke", "normal", "lk", ("f1", "f2", "f3"), {"f1": ("f1",), "f2": ("f2",), "f3": ("f3",)},
    dauern={"f1": (100.0,), "f2": (100.0,), "f3": (100.0,)}, soll=("f1", "f2", "f3"),
)
# f2 ist da, aber nur halb (zweiter Track fehlt) und kurz: das Polster ist dort nicht erfüllt
LK_F2_HALB = ev.Serie(
    "lk", "Lücke", "normal", "lk", ("f1", "f2", "f3"), {"f1": ("f1",), "f2": ("f2/01.mp3", "f2/02.mp3"), "f3": ("f3",)},
    dauern={"f1": (100.0,), "f2": (20.0, None), "f3": (100.0,)}, soll=("f1", "f2", "f3"), fehlende_tracks={"f2": frozenset({"f2/02.mp3"})},
)

ZUORD = {
    UID_PO: ev.Zuordnung("serie", "po"),
    UID_PO_FOLGE: ev.Zuordnung("folge", "po", "f1"),
    UID_LK: ev.Zuordnung("serie", "lk"),
}


def harnisch(serie=None, zeiger_liste=(), neustart_uid=None, **kw):
    serien = (serie if serie is not None else po(),) + ((LK,) if kw.pop("mit_lk", True) else ())
    h = SitzungsHarnisch(serien=serien, konfig=False, zeiger=zeiger_liste, neustart_uid=neustart_uid)
    h.sende(ev.KonfigGeladen(mk_konfig({**ZUORD, **kw.pop("zuordnungen", {})})))
    return h


def toene(out):
    return [o.ton for o in out if isinstance(o, ev.TonSpielen)]


def starts(out):
    return [o for o in out if isinstance(o, ev.Abspielen)]


def bedarf(h):
    return [x for x in h.alle if isinstance(x, ev.SyncBedarf) and x.grund == "ziel_fehlt"]


def bib(h, *serien):
    return h.sende(ev.BibliothekGeladen((*serien, LK)))


def spielend_mit_holen(serie=None, **kw):
    """Die Serie ``po`` spielt (Track 0, 60 s, Polster beim Auflegen erfüllt), die Ziel-Phase holt sie (``laeuft``)."""
    h = harnisch(serie, **kw)
    h.sende(ev.ZielHolen("po", None, "laeuft"))
    out = h.auflegen(UID_PO)
    assert starts(out) and h.modus == "spielt", out
    return h


def am_ende(h, gen=None):
    """Der gekürzte Teil ist zu Ende (``FolgeZuEnde(teil)``): die stille Frist beginnt."""
    return h.sende(ev.FolgeZuEnde("po", "f1", gen=h.z.gen if gen is None else gen, teil=True))


# ==========================================================================
# Teil A: stille Frist (4)
# ==========================================================================


def test_stille_frist_beginnt_ohne_ton_ring_spielt_wartet_medien_falsch():
    h = spielend_mit_holen()
    out = am_ende(h)
    assert toene(out) == [] and ev.Pausieren("folgenende") in out
    assert zeiger_speichern("po", "f1", 0, 0.0, "folgenende", track=1) in out
    assert h.modus == "beendet" and h.z.medien_ziel is not None and h.z.leise_luecke
    assert h.z.stille_bis == pytest.approx(h.uhr.jetzt().mono + STILLE)
    assert not session.wartet_medien(h.z)
    sg = [x for x in h.voll if isinstance(x, ev.SitzungGeaendert)]
    assert sg and sg[-1].leise_luecke and not sg[-1].wartet_medien  # für den Ring und ``idle``


def test_track_nach_2_s_kein_ton_weiter_ohne_polster():
    h = spielend_mit_holen()
    am_ende(h)
    assert h.takt(2.0) == []
    # Track 1 ist da (10 s), Track 2 fehlt: das Polster wäre nur 10 s, die Lücke war kurz, Q2 gilt nicht
    out = bib(h, po(da=(0, 1)))
    (b,) = starts(out)
    assert (b.track, b.gekuerzt, b.tracks) == (1, True, TRACKS[:2]) and toene(out) == []
    assert (h.modus, h.z.medien_ziel, h.z.leise_luecke, h.z.stille_bis) == ("spielt", None, False, None)


def test_nach_6_s_ton_bei_5_s_ring_laedt_weiter_erst_mit_45_s():
    h = spielend_mit_holen()
    am_ende(h)
    assert h.takt(STILLE - 0.5) == [] and h.z.leise_luecke and not session.wartet_medien(h.z)
    out = h.takt(1.0)
    assert out == [ev.TonSpielen("holen")]  # bei 5 s
    assert not h.z.leise_luecke and h.z.stille_bis is None and session.wartet_medien(h.z)  # Ring „lädt“
    assert h.takt(1.0) == []  # nur einmal
    # laute Lücke: Track 1 (10 s) allein reicht nicht
    assert bib(h, po(da=(0, 1))) == []
    assert h.modus == "beendet" and h.z.medien_ziel is not None
    # Track 2 kommt: 10 s + 50 s ab dem Zeiger (Track 1) = 60 s
    out = bib(h, po(da=(0, 1, 2)))
    (b,) = starts(out)
    assert b.track == 1 and b.tracks == TRACKS[:3] and toene(out) == []
    assert h.modus == "spielt"


def test_ton_nicht_nochmal_innerhalb_von_10_s_aber_ring_wechselt():
    h = spielend_mit_holen()
    # Ton ``holen`` 4 s vor dem Lückenende (z. B. beim Start des Holens), dann die Lücke
    h.z = replace(h.z, holen_ton_zuletzt=h.uhr.jetzt().mono)
    h.uhr.vor(4.0)
    am_ende(h)
    out = h.takt(STILLE + 0.5)
    assert out == []  # 5 s nach dem letzten Ton: unter ``HOLEN_TON_ABSTAND_S``, kein zweiter Ton
    assert not h.z.leise_luecke and session.wartet_medien(h.z)  # der Ring wechselt immer


def test_hauptknopf_und_laeuft_in_der_stillen_frist_ohne_ton():
    h = spielend_mit_holen()
    am_ende(h)
    assert h.sende(ev.Hauptknopf("kurz"), dt=1.0) == []
    assert h.sende(ev.ZielHolen("po", None, "laeuft"), dt=1.0) == []  # erneutes ``laeuft`` für dasselbe Ziel: kein Ton
    assert h.z.leise_luecke and h.modus == "beendet"
    assert h.takt(STILLE) == [ev.TonSpielen("holen")]  # der Ton kommt nach der Frist


def test_vor_beendet_die_stille_frist_ton_sofort():
    h = spielend_mit_holen()
    am_ende(h)
    out = h.sende(ev.Weiter(), dt=1.0)
    assert toene(out) == ["holen"] and not h.z.leise_luecke and h.z.stille_bis is None
    assert session.wartet_medien(h.z) and h.modus == "beendet"


def test_vor_in_der_stillen_frist_ton_auch_kurz_nach_einem_anderen_holen_ton():
    h = spielend_mit_holen()
    h.z = replace(h.z, holen_ton_zuletzt=h.uhr.jetzt().mono)
    h.uhr.vor(4.0)
    am_ende(h)
    out = h.sende(ev.Weiter(), dt=1.0)  # 5 s nach dem letzten Ton: „Vor“ gibt trotzdem Rückmeldung (T2)
    assert toene(out) == ["holen"] and not h.z.leise_luecke


def test_vor_auf_fehlenden_track_hat_keine_stille_frist_ton_sofort():
    h = spielend_mit_holen()
    out = h.sende(ev.Weiter())
    assert toene(out) == ["holen"] and ev.Pausieren("folgenende") in out
    assert h.modus == "beendet" and h.z.track == 1 and not h.z.leise_luecke and h.z.stille_bis is None
    assert session.wartet_medien(h.z)


def test_vor_auf_fehlenden_track_danach_gilt_das_polster():
    # laute Lücke von Anfang an (T2): auch dort kommt das Weiterspielen erst mit Polster
    h = spielend_mit_holen()
    h.sende(ev.Weiter())
    assert bib(h, po(da=(0, 1))) == []  # 10 s: zu wenig
    (b,) = starts(bib(h, po(da=(0, 1, 2))))
    assert b.track == 1


def test_restregel_in_fehlende_folge_hat_keine_stille_frist():
    lk_dauer = ev.Serie(
        "lk", "Lücke", "normal", "lk", ("f1", "f3"), {"f1": ("f1",), "f3": ("f3",)}, dauern={"f1": (240.0,), "f3": (240.0,)}, soll=("f1", "f2", "f3"),
    )
    h = SitzungsHarnisch(serien=(lk_dauer,), konfig=False, zeiger=(zeiger("lk", "f1", 0, 230.0, 1),))
    h.sende(ev.KonfigGeladen(mk_konfig(ZUORD)))
    h.sende(ev.ZielHolen("lk", None, "laeuft"))
    out = h.auflegen(UID_LK)
    assert toene(out) == [] and not starts(out)
    assert h.modus == "beendet" and not h.z.leise_luecke and h.z.stille_bis is None  # R2-5: wie bisher, Ring „lädt“ sofort
    assert session.wartet_medien(h.z)


def test_naechste_folge_fehlt_hat_ebenfalls_die_stille_frist():
    h = harnisch(LK_VOLL.__class__("lk", "Lücke", "normal", "lk", ("f1", "f3"), {"f1": ("f1",), "f3": ("f3",)},
                                    dauern={"f1": (100.0,), "f3": (100.0,)}, soll=("f1", "f2", "f3")), mit_lk=False)
    h.sende(ev.ZielHolen("lk", None, "laeuft"))
    h.auflegen(UID_LK)
    out = h.sende(ev.FolgeZuEnde("lk", "f1", gen=h.z.gen))
    assert toene(out) == [] and h.modus == "beendet" and h.z.leise_luecke and (h.z.datei, h.z.track) == ("f2", 0)
    assert h.takt(STILLE + 0.2) == [ev.TonSpielen("holen")]
    assert h.z.medien_ziel is not None and not h.z.leise_luecke


def test_naechste_folge_kommt_in_der_stillen_frist_weiter_ohne_polster():
    h = harnisch(mit_lk=False, serie=ev.Serie("lk", "Lücke", "normal", "lk", ("f1", "f3"), {"f1": ("f1",), "f3": ("f3",)},
                                              dauern={"f1": (100.0,), "f3": (100.0,)}, soll=("f1", "f2", "f3")))
    h.sende(ev.ZielHolen("lk", None, "laeuft"))
    h.auflegen(UID_LK)
    h.sende(ev.FolgeZuEnde("lk", "f1", gen=h.z.gen))
    h.takt(1.0)
    # f2 kommt, aber nur ein Track von zweien (20 s): kein Polster, die Lücke war kurz
    out = h.sende(ev.BibliothekGeladen((LK_F2_HALB,)))
    (b,) = starts(out)
    assert b.datei == "f2" and toene(out) == []


def test_ereignis_und_ablauf_der_frist_im_selben_takt_ereignis_zuerst():
    h = spielend_mit_holen()
    am_ende(h)
    h.takt(STILLE - 0.1)  # genau bis zum Ablauf (``stille_bis`` bei +5,0 s)
    h.uhr.vor(0.1)
    out = bib(h, po(da=(0, 1)))  # das Ereignis kommt zuerst: Track da, ohne Polster
    assert starts(out) and toene(out) == []
    assert h.takt(1.0) == []  # der Takt danach findet nichts mehr


def test_abheben_in_der_stillen_frist_beendet_sie():
    h = spielend_mit_holen()
    am_ende(h)
    h.sende(ev.Abgehoben(1, "v1"), dt=1.0)
    assert (h.z.leise_luecke, h.z.stille_bis, h.z.medien_ziel, h.modus) == (False, None, None, "pausiert")
    assert h.takt(STILLE + 1.0) == []


def test_stumm_in_der_stillen_frist_beendet_sie_ohne_ton():
    h = spielend_mit_holen()
    am_ende(h)
    h.sende(ev.StummBeginnt(), dt=1.0)
    assert (h.z.leise_luecke, h.z.stille_bis, h.z.medien_ziel) == (False, None, None)
    assert h.takt(STILLE + 1.0) == []


def test_lernmodus_in_der_stillen_frist_beendet_sie_ohne_ton():
    h = spielend_mit_holen()
    am_ende(h)
    out = h.sende(ev.LernenGeaendert(True), dt=1.0)
    assert (h.z.leise_luecke, h.z.stille_bis, h.z.medien_ziel) == (False, None, None) and toene(out) == []
    assert h.takt(STILLE + 1.0) == []


def test_zurueck_in_der_stillen_frist_spielt_die_folge_von_vorn():
    h = spielend_mit_holen()
    am_ende(h)
    out = h.sende(ev.Zurueck(), dt=1.0)
    assert starts(out) and not h.z.leise_luecke and h.z.stille_bis is None and h.modus == "spielt"


def test_ziel_holen_ende_in_der_stillen_frist_track_da_spielt_ohne_polster():
    h = spielend_mit_holen()
    am_ende(h)
    h.z = replace(h.z, serien=(po(da=(0, 1)),), serien_neu=(po(da=(0, 1)),))  # Track 1 ist da, Polster nur 10 s
    out = h.sende(ev.ZielHolen("po", None, "ende", "abbruch"), dt=1.0)
    (b,) = starts(out)
    assert b.track == 1 and h.modus == "spielt" and h.z.stille_bis is None


def test_ziel_holen_ende_in_der_stillen_frist_ohne_den_track_beendet_das_warten():
    h = spielend_mit_holen()
    am_ende(h)
    out = h.sende(ev.ZielHolen("po", None, "ende", "nicht_auf_nas"), dt=1.0)  # „kommt nie“ (Lücke ohne Netz 4.3); ein Grund wie ``netz_weg`` führt ins stille Warten
    assert not starts(out) and h.z.medien_ziel is None and not h.z.leise_luecke and h.z.stille_bis is None
    assert h.takt(STILLE + 1.0) == []


def test_idle_bleibt_in_der_stillen_frist_belegt():
    h = spielend_mit_holen()
    h.sende(ev.Takt())
    am_ende(h)
    sg = [x for x in h.voll if isinstance(x, ev.SitzungGeaendert)][-1]
    z = idle.neuer_zustand()
    z, _ = idle.step(z, sg, h.uhr.jetzt())
    assert idle.belegt(z)
    z2, _ = idle.step(idle.neuer_zustand(), replace(sg, leise_luecke=False), h.uhr.jetzt())
    assert not idle.belegt(z2)  # ohne die stille Frist wäre ``beendet`` ohne ``wartet_medien`` nicht belegt


def test_ring_zeigt_in_der_stillen_frist_spielt_danach_laedt():
    from tobibox.led import LedLogik

    def melden(**kw):
        felder = dict(sitzung="beendet", strom="aktiv", serie_id="po", lernmodus=False, ruhe="normal", gute_nacht="aus", figur_liegt=True)
        felder.update(kw)
        return ev.ZustandMelden(**felder)

    lg = LedLogik()
    lg.beobachte(melden(leise_luecke=True), 0.0)
    assert lg.zustand(1.0) == led.LAEUFT  # statt der Pause-Anzeige
    lg.beobachte(melden(wartet_medien=True), 5.0)
    assert lg.zustand(5.5) == led.LAEDT
    # nach mehr als 10 s Spielen (schwaches Glühen) und dann der stillen Frist: das Glühen bleibt, das Atmen startet nicht neu (CP-5)
    lg3 = LedLogik()
    lg3.beobachte(melden(sitzung="spielt", folge="f1", track=0), 0.0)
    assert lg3.zustand(20.0) == led.LAEUFT_GLUEHEN
    lg3.beobachte(melden(leise_luecke=True, folge="f1", track=1), 20.0)
    assert lg3.zustand(21.0) == led.LAEUFT_GLUEHEN
    lg3.beobachte(melden(sitzung="spielt", folge="f1", track=1), 22.0)  # der Track kommt: kein neuer Anlauf
    assert lg3.zustand(22.5) == led.LAEUFT_GLUEHEN
    # endet die stille Frist ohne Track (laut, ``beendet`` ohne ``leise_luecke``), beginnt die Pause-Uhr erst dann
    lg4 = LedLogik()
    lg4.beobachte(melden(sitzung="spielt", folge="f1", track=0), 0.0)
    lg4.beobachte(melden(leise_luecke=True, folge="f1", track=1), 20.0)
    lg4.beobachte(melden(folge="f1", track=1), 25.0)
    assert lg4.zustand(30.0) == led.PAUSE and lg4._pause_ab == 25.0
    lg2 = LedLogik()
    lg2.beobachte(melden(), 0.0)
    assert lg2.zustand(1.0) == led.PAUSE  # ohne ``leise_luecke`` bleibt es die Pause-Anzeige


def test_ring_box_kopie_stueckwechsel_startet_kein_neues_atmen():
    from tobibox.led import LedLogik

    def melden(**kw):
        felder = dict(sitzung="spielt", strom="aktiv", serie_id="po", lernmodus=False, ruhe="normal", gute_nacht="aus", figur_liegt=True, folge="f1", track=0)
        felder.update(kw)
        return ev.ZustandMelden(**felder)

    lg = LedLogik()
    lg.beobachte(melden(), 0.0)
    assert lg.zustand(1.0) == led.LAEUFT
    assert lg.zustand(30.0) == led.LAEUFT_GLUEHEN
    lg.beobachte(melden(track=1), 40.0)  # nächstes Stück der Box-Kopie (gleiche Folge)
    assert lg.zustand(40.1) == led.LAEUFT_GLUEHEN
    lg.beobachte(melden(folge="f2", track=0), 50.0)  # neue Folge: das helle Atmen beginnt
    assert lg.zustand(50.1) == led.LAEUFT


def test_core_meldet_leise_luecke_im_zustand_melden():
    from conftest import KernHarnisch

    k = KernHarnisch(serien=(po(), LK))
    k.sende(ev.KonfigGeladen(mk_konfig(ZUORD)))
    k.sende(ev.ZielHolen("po", None, "laeuft"))
    k.sende(ev.Aufgelegt(UID_PO, "ntag", False, 0, "v1"))
    assert k.modus == "spielt"
    out = k.sende(ev.FolgeZuEnde("po", "f1", gen=k.z.session.gen, teil=True))
    meld = [b for b in out if isinstance(b, ev.ZustandMelden)]
    assert meld and meld[-1].leise_luecke and not meld[-1].wartet_medien and meld[-1].sitzung == "beendet"


# ==========================================================================
# Teil C: Start mit Polster (5)
# ==========================================================================


def test_auflegen_polster_erfuellt_startet_sofort_ohne_bedarf():
    h = harnisch(po(da=(0,)))  # Track 0 hat 60 s
    out = h.auflegen(UID_PO)
    assert starts(out) and bedarf(h) == []


def test_auflegen_polster_20_s_fragt_an_und_wartet():
    serie = po(da=(0,), dauern=(20.0, 10.0, 50.0, 30.0))
    h = harnisch(serie)
    out = h.auflegen(UID_PO)
    assert not starts(out) and toene(out) == []  # still (Antwortfrist)
    (b,) = bedarf(h)
    assert b.ziel == ev.Ziel("po") and b.ziel.ordner == "po"
    assert h.modus == "pausiert" and h.z.medien_art == "polster" and h.z.medien_ziel == ev.Ziel("po")
    assert not session.wartet_medien(h.z)  # Antwortfrist: kein Ring


def test_polster_wartet_bis_45_s_da_sind_dann_start():
    serie = po(da=(0,), dauern=(20.0, 10.0, 50.0, 30.0))
    h = harnisch(serie)
    h.auflegen(UID_PO)
    assert toene(h.sende(ev.ZielHolen("po", None, "laeuft"))) == ["holen"]
    assert session.wartet_medien(h.z)
    # Track 1 dazu: 30 s: noch zu wenig
    assert bib(h, po(da=(0, 1), dauern=(20.0, 10.0, 50.0, 30.0))) == [] and h.modus == "pausiert" and h.z.medien_ziel is not None
    # Track 2 dazu: 80 s
    out = bib(h, po(da=(0, 1, 2), dauern=(20.0, 10.0, 50.0, 30.0)))
    (b,) = starts(out)
    assert b.track == 0 and b.tracks == TRACKS[:3] and b.gekuerzt and toene(out) == []
    assert (h.modus, h.z.medien_ziel) == ("spielt", None)


def test_polster_mit_einem_naechsten_track_der_50_s_bringt_startet():
    serie = po(da=(0,), dauern=(20.0, 50.0, 30.0, 30.0))
    h = harnisch(serie)
    h.auflegen(UID_PO)
    h.sende(ev.ZielHolen("po", None, "laeuft"))
    out = bib(h, po(da=(0, 1), dauern=(20.0, 50.0, 30.0, 30.0)))
    assert len(starts(out)) == 1 and h.modus == "spielt"


def test_folge_kuerzer_als_45_s_ganz_da_startet():
    kurz = ev.Serie("po", "Polster", "normal", "po", ("f1",), {"f1": ("f1/01.mp3",)}, dauern={"f1": (30.0,)}, soll=("f1",))
    h = harnisch(kurz)
    out = h.auflegen(UID_PO)
    assert starts(out) and bedarf(h) == []


def test_folge_ganz_da_mit_holen_startet_auch_wenn_nur_das_polster_kurz_ist():
    serie = po(da=(0, 1, 2, 3), dauern=(5.0, 5.0, 5.0, 5.0))  # 20 s insgesamt, nichts fehlt
    h = harnisch(serie)
    h.sende(ev.ZielHolen("po", None, "laeuft"))
    out = h.auflegen(UID_PO)
    assert starts(out)


def test_polster_rechnet_auf_dem_endgueltigen_start_ort_rest_des_start_tracks():
    # Lesezeichen 100 s im ersten Track (170 s): Rest 67 s nach dem Rücksprung, also erfüllt
    serie = po(da=(0,), dauern=(170.0, 10.0, 50.0, 30.0))
    h = harnisch(serie, zeiger_liste=(zeiger("po", "f1", 0, 100.0, 1),))
    out = h.auflegen(UID_PO)
    (b,) = starts(out)
    assert b.position_s == pytest.approx(97.0)
    # Lesezeichen 160 s: Rest 13 s (nach Rücksprung), zu wenig
    h = harnisch(serie, zeiger_liste=(zeiger("po", "f1", 0, 160.0, 1),))
    out = h.auflegen(UID_PO)
    assert not starts(out) and bedarf(h)


def test_auflegen_keine_protokollzeilen_des_starts_beim_polster_warten_nur_beim_echten_start():
    serie = po(da=(0,), dauern=(170.0, 10.0, 50.0, 30.0))
    h = harnisch(serie, zeiger_liste=(zeiger("po", "f1", 0, 160.0, 1),))
    h.auflegen(UID_PO)
    h.sende(ev.ZielHolen("po", None, "laeuft"))
    for _ in range(3):
        bib(h, serie)  # ein Lauf der Prüfung pro ``BibliothekGeladen``: nichts im Protokoll über Rest oder Lesezeichen
    assert not [p for p in h.alle if isinstance(p, ev.Protokoll) and p.ereignis in ("rest_regel", "lesezeichen_abgelaufen", "spielt")]


def test_polster_none_dauer_zaehlt_null_und_die_summe_laeuft_weiter():
    # Track 0 (20 s), Track 1 ohne Dauer, Track 2 (50 s): 70 s
    serie = ev.Serie(
        "po", "Polster", "normal", "po", ("f1",), {"f1": TRACKS}, dauern={"f1": (20.0, None, 50.0, None)}, soll=("f1",),
        fehlende_tracks={"f1": frozenset({TRACKS[3]})},
    )
    h = harnisch(serie)
    out = h.auflegen(UID_PO)
    assert starts(out) and bedarf(h) == []


def test_antwortfrist_ohne_antwort_spielt_was_da_ist_kein_stillsein():
    serie = po(da=(0,), dauern=(20.0, 10.0, 50.0, 30.0))
    h = harnisch(serie)
    h.auflegen(UID_PO)
    out = h.rueckfall()
    (b,) = starts(out)
    assert b.track == 0 and toene(out) == [] and h.z.still_grund is None and h.modus == "spielt"


def test_ende_offline_beim_auflegen_spielt_sofort():
    serie = po(da=(0,), dauern=(20.0, 10.0, 50.0, 30.0))
    h = harnisch(serie)
    h.auflegen(UID_PO)
    out = h.sende(ev.ZielHolen("po", None, "ende", "offline"))
    assert len(starts(out)) == 1 and toene(out) == [] and h.z.still_grund is None


def test_ende_mit_fehlendem_polster_spielt_was_da_ist_kein_stillsein():
    serie = po(da=(0,), dauern=(20.0, 10.0, 50.0, 30.0))
    h = harnisch(serie)
    h.auflegen(UID_PO)
    h.sende(ev.ZielHolen("po", None, "laeuft"))
    out = h.sende(ev.ZielHolen("po", None, "ende", "abbruch"))
    assert len(starts(out)) == 1 and h.z.still_grund is None and h.modus == "spielt"
    assert "fehlt" not in toene(out)


def test_netz_10_minuten_im_polster_warten_spielt_was_da_ist():
    serie = po(da=(0,), dauern=(20.0, 10.0, 50.0, 30.0))
    h = harnisch(serie)
    h.auflegen(UID_PO)
    h.sende(ev.ZielHolen("po", None, "laeuft"))
    assert h.takt(session.MEDIEN_NETZ_S - 5.0, schritt=5.0) == []
    out = h.takt(10.0, schritt=5.0)
    assert len(starts(out)) == 1 and h.z.still_grund is None and "fehlt" not in toene(out)


def test_ohne_holen_kein_polster_im_warten_am_anfang():
    # Das Holen läuft jetzt für ein anderes Ziel: dieses Ziel wird nicht geholt, die Box spielt, was da ist (5.2)
    h = harnisch(po(da=(0,), dauern=(20.0, 10.0, 50.0, 30.0)))
    h.auflegen(UID_PO)
    h.sende(ev.ZielHolen("anders", None, "laeuft"))
    assert h.z.medien_ziel is not None
    out = bib(h, po(da=(0,), dauern=(20.0, 10.0, 50.0, 30.0)))
    assert len(starts(out)) == 1 and h.modus == "spielt"


def test_hauptknopf_beim_neustart_ohne_polster():
    serie = po(da=(0,), dauern=(20.0, 10.0, 50.0, 30.0))
    h = harnisch(serie, neustart_uid=UID_PO)
    out = h.auflegen(UID_PO)
    assert not starts(out) and bedarf(h) == [] and h.modus == "pausiert" and h.z.kein_selbststart  # Neustart: still, kein Polster-Warten
    out = h.sende(ev.Hauptknopf("kurz"))
    assert len(starts(out)) == 1 and h.modus == "spielt"


def test_stumm_ohne_polster():
    serie = po(da=(0,), dauern=(20.0, 10.0, 50.0, 30.0))
    h = harnisch(serie)
    h.sende(ev.StummBeginnt())
    out = h.auflegen(UID_PO)
    assert h.z.medien_ziel is None and not starts(out) and h.modus == "gehalten" and bedarf(h) == []


def test_lernmodus_im_polster_warten_beendet_es_ohne_stillsein():
    serie = po(da=(0,), dauern=(20.0, 10.0, 50.0, 30.0))
    h = harnisch(serie)
    h.auflegen(UID_PO)
    h.sende(ev.ZielHolen("po", None, "laeuft"))
    out = h.sende(ev.LernenGeaendert(True))
    assert h.z.medien_ziel is None and h.z.still_grund is None and "fehlt" not in toene(out) and not starts(out)


def test_lernmodus_beim_auflegen_wartet_still_ohne_polster():
    serie = po(da=(0,), dauern=(20.0, 10.0, 50.0, 30.0))
    h = harnisch(serie)
    h.sende(ev.LernenGeaendert(True))
    out = h.auflegen(UID_PO)
    assert not starts(out) and bedarf(h) == [] and h.z.medien_ziel is None


def test_konfig_geladen_im_polster_warten_gleiches_ziel_nichts_anderes_ziel_wie_auflegen():
    serie = po(da=(0,), dauern=(20.0, 10.0, 50.0, 30.0))
    h = harnisch(serie)
    h.auflegen(UID_PO)
    h.sende(ev.ZielHolen("po", None, "laeuft"))
    assert h.sende(ev.KonfigGeladen(mk_konfig({**ZUORD, "04bb0009": ev.Zuordnung("serie", "lk")}, revision=2))) == []
    assert h.z.medien_ziel == ev.Ziel("po") and h.modus == "pausiert"
    # dieselbe Kennung zeigt jetzt auf die Serie lk (da, vollständig): wie ein neues Auflegen, spielt sofort
    out = h.sende(ev.KonfigGeladen(mk_konfig({**ZUORD, UID_PO: ev.Zuordnung("serie", "lk")}, revision=3)))
    assert len(starts(out)) == 1 and starts(out)[0].serie_id == "lk"


def test_folgen_tobie_polster_gilt_nur_in_dieser_folge():
    # f1 ist halb da und kurz; der Folgen-Tobie auf f1 wartet. (Die Serie hat f2 mit 100 s, die für f1 nicht zählt.)
    serie = po(da=(0,), dauern=(20.0, 10.0, 50.0, 30.0))
    h = harnisch(serie)
    h.auflegen(UID_PO_FOLGE)
    (b,) = bedarf(h)
    assert b.ziel.folge == "f1" and h.z.medien_art == "polster"


def test_restregel_springt_in_die_naechste_folge_polster_rechnet_dort():
    # f1 (240 s, vollständig), Zeiger 10 s vor dem Ende: die Restregel will f2. f2 ist halb da und kurz (20 s): Polster dort fehlt
    lk = LK_F2_HALB
    h = SitzungsHarnisch(serien=(lk,), konfig=False, zeiger=(zeiger("lk", "f1", 0, 95.0, 1),))
    h.sende(ev.KonfigGeladen(mk_konfig(ZUORD)))
    # Restregel nur ab Folge 60 s und Rest unter 15 s: f1 hat 100 s, Zeiger 95 s -> Rest 5 s
    out = h.auflegen(UID_LK)
    assert not starts(out) and bedarf(h) and h.z.medien_art == "polster"
    assert not [p for p in h.alle if isinstance(p, ev.Protokoll) and p.ereignis == "rest_regel"]  # nur die Prüfung, nicht der Start
    (b_ziel,) = bedarf(h)
    # das Ziel der Anfrage ist der endgültige Start-Ort (f2, Track 0, keine Position), nicht das rohe Lesezeichen in f1
    assert (b_ziel.ziel.lesezeichen_folge, b_ziel.ziel.lesezeichen_track, b_ziel.ziel.lesezeichen_position_s) == ("f2", 0, None)
    out = h.sende(ev.ZielHolen("lk", None, "ende", "abbruch"))
    (b,) = starts(out)
    assert b.datei == "f2"
    assert [p for p in h.alle if isinstance(p, ev.Protokoll) and p.ereignis == "rest_regel"]  # jetzt, beim echten Start


# ==========================================================================
# Laute Lücke (5.3)
# ==========================================================================


def laute_luecke():
    h = spielend_mit_holen()
    am_ende(h)
    h.takt(STILLE + 0.5)
    assert session.wartet_medien(h.z) and not h.z.leise_luecke
    return h


def test_laute_luecke_track_da_polster_10_s_ende_spielt_zeiger_bleibt_in_der_folge():
    h = laute_luecke()
    assert bib(h, po(da=(0, 1))) == []  # Polster 10 s
    out = h.sende(ev.ZielHolen("po", None, "ende", "abbruch"))
    (b,) = starts(out)
    assert (b.datei, b.track) == ("f1", 1)  # nicht in die nächste Folge
    assert [o for o in out if isinstance(o, ev.ZeigerSpeichern) and o.datei != "f1"] == []


def test_laute_luecke_netz_spielt_den_vorhandenen_track():
    h = laute_luecke()
    h.z = replace(h.z, serien=(po(da=(0, 1)),), serien_neu=(po(da=(0, 1)),))  # Track 1 da, Polster nur 10 s
    out = h.takt(session.MEDIEN_NETZ_S + 1.0, schritt=60.0)
    (b,) = starts(out)
    assert (b.datei, b.track) == ("f1", 1)


def test_laute_luecke_ohne_holen_kein_polster():
    h = laute_luecke()
    h.sende(ev.ZielHolen("anders", None, "laeuft"))  # das Holen gilt einem anderen Ziel
    h.z = replace(h.z, holen=(ev.Ziel("anders"), 0.0))
    out = bib(h, po(da=(0, 1)))
    assert len(starts(out)) == 1


# ==========================================================================
# polster_s (5.1)
# ==========================================================================


def test_polster_s_rest_des_start_tracks_plus_folgende_bis_zur_luecke():
    from tobibox import pointer

    s = po(da=(0, 1, 2), dauern=(60.0, 10.0, 50.0, 30.0))
    assert pointer.polster_s(s, "f1", 0, 0.0) == pytest.approx(120.0)
    assert pointer.polster_s(s, "f1", 0, 30.0) == pytest.approx(90.0)  # Rest 30 + 10 + 50
    assert pointer.polster_s(s, "f1", 2, 5.0) == pytest.approx(45.0)  # Start im dritten Track, danach Lücke


def test_polster_s_dauer_kleiner_als_position_gibt_nie_negativ():
    from tobibox import pointer

    s = po(da=(0, 1), dauern=(20.0, 10.0, 50.0, 30.0))
    assert pointer.polster_s(s, "f1", 0, 25.0) == pytest.approx(10.0)  # Rest des ersten Tracks 0, dann 10


def test_polster_s_none_dauer_zaehlt_null_summe_laeuft_weiter():
    from tobibox import pointer

    s = ev.Serie(
        "po", "P", "normal", "po", ("f1",), {"f1": TRACKS}, dauern={"f1": (20.0, None, 50.0, None)}, soll=("f1",), fehlende_tracks={"f1": frozenset({TRACKS[3]})},
    )
    assert pointer.polster_s(s, "f1", 0, 0.0) == pytest.approx(70.0)


def test_polster_s_luecke_direkt_nach_dem_start_track():
    from tobibox import pointer

    s = po(da=(0, 2, 3), dauern=(20.0, 10.0, 50.0, 30.0))
    assert pointer.polster_s(s, "f1", 0, 5.0) == pytest.approx(15.0)  # Track 1 fehlt: Schluss


def test_polster_s_ende_der_folge_ganz_da_und_erfuellt_auch_wenn_kurz():
    from tobibox import pointer

    s = po(da=(0, 1, 2, 3), dauern=(5.0, 5.0, 5.0, 5.0))
    assert pointer.polster_s(s, "f1", 0, 0.0) == pytest.approx(20.0)
    assert pointer.polster_erfuellt(s, "f1", 0, 0.0, POLSTER)
    assert pointer.polster_erfuellt(s, "f1", 3, 4.0, POLSTER)


def test_polster_s_gezaehlt_wird_nur_in_dieser_folge():
    from tobibox import pointer

    s = po(da=(0, 1), dauern=(20.0, 10.0, 50.0, 30.0))  # f2 (100 s) ist da, zählt aber nicht
    assert pointer.polster_s(s, "f1", 0, 0.0) == pytest.approx(30.0)
    assert not pointer.polster_erfuellt(s, "f1", 0, 0.0, POLSTER)


def test_polster_s_kopie_zaehlt_die_stuecke():
    from tobibox import pointer

    stuecke = ("Kopie/001.mp3", "Kopie/002.mp3", "Kopie/003.mp3")
    s = ev.Serie(
        "po", "P", "normal", "po", ("f1",), {"f1": stuecke}, dauern={"f1": (118.4, 301.7, None)}, soll=("f1",),
        fehlende_tracks={"f1": frozenset({stuecke[2]})}, kopie_art={"f1": "kapitel"},
    )
    assert pointer.polster_s(s, "f1", 0, 100.0) == pytest.approx(18.4 + 301.7)


def test_polster_s_unbekannte_folge_oder_track_ist_null():
    from tobibox import pointer

    s = po(da=(0,))
    assert pointer.polster_s(s, "f1", 9, 0.0) == 0.0


# ==========================================================================
# Nacharbeit nach dem Code-Review (CP-3, CP-4, CP-6)
# ==========================================================================


def test_vorgemerkt_verlaengert_die_antwortfrist_beim_polster_nicht():
    h = harnisch(po(da=(0,), dauern=(20.0, 10.0, 50.0, 30.0)))
    h.auflegen(UID_PO)
    bis = h.z.medien_wartet_bis
    assert h.z.medien_art == "polster"
    assert h.sende(ev.ZielHolen("po", None, "vorgemerkt")) == []
    assert h.z.medien_wartet_bis == bis  # bleibt bei 5 s, nicht 30 s
    out = h.takt(session.MEDIEN_ANTWORT_FRIST_S + 0.2)
    assert len(starts(out)) == 1


def test_polster_wartet_zeile_nur_bei_geaendertem_wert():
    h = harnisch(po(da=(0,), dauern=(20.0, 10.0, 50.0, 30.0)))
    h.auflegen(UID_PO)
    h.sende(ev.ZielHolen("po", None, "laeuft"))
    zeilen = lambda: [p for p in h.alle if isinstance(p, ev.Protokoll) and p.ereignis == "polster_wartet"]  # noqa: E731
    bib(h, po(da=(0,), dauern=(20.0, 10.0, 50.0, 30.0)))
    bib(h, po(da=(0,), dauern=(20.0, 10.0, 50.0, 30.0)))
    assert len(zeilen()) == 1 and zeilen()[0].ebene == "INFO"
    d = zeilen()[0].daten
    assert d["polster_s"] == 20 and d["polster_soll_s"] == POLSTER and d["folge"] == "f1" and d["track"] == 0
    bib(h, po(da=(0, 1), dauern=(20.0, 10.0, 50.0, 30.0)))
    assert [z.daten["polster_s"] for z in zeilen()] == [20, 30]


def test_polster_wartet_zeile_traegt_den_stueck_stand_der_zielfolge():
    """P4-B5a/b: nur Protokoll. ``f1`` hat vier Tracks, 0 und 1 sind da: zwei gültig, zwei fehlend, erstes fehlendes Stück der dritte Track; ein Original, ohne Kopie."""
    h = harnisch(po(da=(0,), dauern=(20.0, 10.0, 50.0, 30.0)))
    h.auflegen(UID_PO)
    h.sende(ev.ZielHolen("po", None, "laeuft"))
    bib(h, po(da=(0, 1), dauern=(20.0, 10.0, 50.0, 30.0)))
    (z,) = [p for p in h.alle if isinstance(p, ev.Protokoll) and p.ereignis == "polster_wartet"]
    d = z.daten
    assert (d["fassung"], d["stuecke_gueltig"], d["stuecke_fehlend"], d["original_lokal"], d["kopie_da"]) == ("original", 2, 2, True, False)
    assert d["erstes_fehlend"] == pointer.tracks_von(po(), "f1")[2].rsplit("/", 1)[-1]


def test_stueck_stand_kopie_neben_halbem_original_und_vollstaendige_folge():
    t = ("f1/k1.mp3", "f1/k2.mp3", "f1/k3.mp3")
    kopie = ev.Serie(
        "po", "Polster", "normal", "po", ("f1",), {"f1": t}, dauern={"f1": (10.0, 10.0, None)}, soll=("f1",), fehlende_tracks={"f1": frozenset({t[2]})},
        kopie_art={"f1": "tracks"}, start_s={"f1": (0.0, 10.0, 20.0)}, original_tracks={"f1": ("01.mp3",)},
    )
    assert pointer.stueck_stand(kopie, "f1") == {
        "fassung": "kopie", "stuecke_gueltig": 2, "stuecke_fehlend": 1, "erstes_fehlend": "k3.mp3", "original_lokal": True, "kopie_da": True,
    }
    voll = po(da=(0, 1, 2, 3))
    assert pointer.stueck_stand(voll, "f1")["stuecke_fehlend"] == 0 and pointer.stueck_stand(voll, "f1")["erstes_fehlend"] is None


def test_stueck_stand_original_lokal_kopie_ohne_original_ist_falsch_und_mit_original_wahr():
    t = ("f1/k1.mp3", "f1/k2.mp3")
    kopie = ev.Serie(
        "po", "Polster", "normal", "po", ("f1",), {"f1": t}, dauern={"f1": (10.0, 10.0)}, soll=("f1",), kopie_art={"f1": "tracks"}, start_s={"f1": (0.0, 10.0)},
    )
    assert pointer.stueck_stand(kopie, "f1")["original_lokal"] is False  # Art ``tracks`` und kein lokales Original in der Serie


def test_polster_wartet_zeile_auch_in_der_lauten_luecke():
    h = laute_luecke()
    bib(h, po(da=(0, 1)))
    zeilen = [p for p in h.alle if isinstance(p, ev.Protokoll) and p.ereignis == "polster_wartet"]
    assert len(zeilen) == 1 and zeilen[0].daten["polster_s"] == 10 and zeilen[0].daten["track"] == 1


def test_netz_zaehlt_ab_dem_beginn_der_stillen_frist_und_beendet_danach_das_warten():
    h = spielend_mit_holen()
    am_ende(h)
    assert h.takt(STILLE + 0.5) == [ev.TonSpielen("holen")] and not h.z.leise_luecke
    assert h.takt(session.MEDIEN_NETZ_S - STILLE - 5.0, schritt=5.0) == [] and h.z.medien_ziel is not None
    h.takt(10.0, schritt=5.0)  # Netz (10 min ab dem Beginn der Lücke): das Warten endet wie ein Folgenende
    assert h.z.medien_ziel is None and not h.z.leise_luecke and h.z.stille_bis is None
