"""Spielen während des Syncs (W1-2, ``docs/designs/spielen-waehrend-sync.md`` 7 und 11): Warten auf Medien, Rückfall (K3), Umschalten (S3),
Warten am Ende (S4), Teilfolgen. Treibt den Teilautomaten ``session`` mit dem ``SitzungsHarnisch`` (simulierte Uhr, kein echtes Warten)."""

from __future__ import annotations

from dataclasses import replace

import pytest
from conftest import (
    S1,
    S2,
    S3,
    UEB,
    UID_S1,
    SitzungsHarnisch,
    abspielen,
    kern,
    mk_konfig,
    zeiger,
    zeiger_speichern,
)

from tobibox import events as ev
from tobibox import session

UID_NEU = "04aa0001"  # Serie "neu": noch nicht auf der Box
UID_NEU_FOLGE = "04aa0002"  # Folge "n2" der Serie "neu" (Folgen-Tobie)
UID_TEIL = "04aa0003"  # Serie "tf" mit einer Teilfolge
UID_LUECKE = "04aa0004"  # Serie "lk": Folge f2 fehlt
UID_ANDERS = "04aa0005"  # zweite Serie "neu2"

ZUORD = {
    UID_S1: ev.Zuordnung("serie", "s1"),
    UID_NEU: ev.Zuordnung("serie", "neu"),
    UID_NEU_FOLGE: ev.Zuordnung("folge", "neu", "n2"),
    UID_TEIL: ev.Zuordnung("serie", "tf"),
    UID_LUECKE: ev.Zuordnung("serie", "lk"),
    UID_ANDERS: ev.Zuordnung("serie", "neu2"),
}

# Serie mit Soll f1, f2, f3; f2 fehlt noch ("lk")
LK = ev.Serie("lk", "Lücke", "normal", "lk", ("f1", "f3"), {"f1": ("f1",), "f3": ("f3",)}, soll=("f1", "f2", "f3"))
# Serie "tf": f1 ist eine Teilfolge (Track 1 da, 2 und 3 fehlen), f2 fehlt
# (Start mit Polster: der erste Track dauert 60 s, das Polster von 45 s ist beim Auflegen erfüllt; die Dauer der fehlenden Tracks ist unbekannt)
TF = ev.Serie(
    "tf", "Teil", "normal", "tf", ("f1",), {"f1": ("f1/01.mp3", "f1/02.mp3", "f1/03.mp3")}, soll=("f1", "f2"),
    dauern={"f1": (60.0, None, None)}, fehlende_tracks={"f1": frozenset({"f1/02.mp3", "f1/03.mp3"})},
)
# dieselbe Serie, Track 2 ist inzwischen da, Track 3 fehlt noch
TF2 = ev.Serie(
    "tf", "Teil", "normal", "tf", ("f1",), {"f1": ("f1/01.mp3", "f1/02.mp3", "f1/03.mp3")}, soll=("f1", "f2"),
    dauern={"f1": (60.0, 60.0, None)}, fehlende_tracks={"f1": frozenset({"f1/03.mp3"})},
)
# vollständig da
TF_VOLL = ev.Serie(
    "tf", "Teil", "normal", "tf", ("f1", "f2"), {"f1": ("f1/01.mp3", "f1/02.mp3", "f1/03.mp3"), "f2": ("f2",)}, soll=("f1", "f2"),
)
NEU = ev.Serie("neu", "Neu", "normal", "neu", ("n1", "n2"), {"n1": ("n1",), "n2": ("n2",)}, soll=("n1", "n2"))
# Serie "neu" mit n1 und n2, aber n1 ist die Serie, n2 steht in ``fehlend`` (Soll: n1, n2)
NEU_OHNE_N2 = ev.Serie("neu", "Neu", "normal", "neu", ("n1",), {"n1": ("n1",)}, soll=("n1", "n2"))

N = session.MEDIEN_ANTWORT_FRIST_S
W = session.MEDIEN_WARTEN_S


def harnisch(serien=(S1, S2, UEB, S3), zuordnungen=None, zeiger_liste=()):
    h = SitzungsHarnisch(serien=serien, konfig=False, zeiger=zeiger_liste)
    h.sende(ev.KonfigGeladen(mk_konfig({**ZUORD, **(zuordnungen or {})})))
    return h


def bedarf(h, ab=0):
    return [x for x in h.alle[ab:] if isinstance(x, ev.SyncBedarf) and x.grund == "ziel_fehlt"]


def tonfolge(out):
    return [o.ton for o in out if isinstance(o, ev.TonSpielen)]


def abspielen_aus(out):
    return [o for o in out if isinstance(o, ev.Abspielen)]


def protokoll(h, ereignis):
    return [p for p in h.alle if isinstance(p, ev.Protokoll) and p.ereignis == ereignis]


# --------------------------------------------------------------------------
# Auflegen: Warten (7.2, Zeilen 1 und 2)
# --------------------------------------------------------------------------


def test_auflegen_ziel_fehlt_wartet_still_und_fragt_mit_ziel():
    h = harnisch()
    out = h.auflegen(UID_NEU)
    assert out == []  # nichts spielt, kein Ton, nur der Bedarf
    assert h.modus == "pausiert" and h.z.figur is not None
    (b,) = bedarf(h)
    assert b.grund == "ziel_fehlt" and b.ziel == ev.Ziel("neu") and b.ziel.folge is None
    assert not session.wartet_medien(h.z)  # still: kein Ring (Antwortfrist)
    assert h.z.medien_ziel == ev.Ziel("neu") and h.z.medien_wartet_bis == pytest.approx(h.uhr.jetzt().mono + N)


def test_folgen_tobie_fragt_mit_folge_im_ziel():
    h = harnisch(serien=(S1, UEB, NEU_OHNE_N2))
    h.auflegen(UID_NEU_FOLGE)
    (b,) = bedarf(h)
    assert (b.ziel.serie_id, b.ziel.folge) == ("neu", "n2")


def test_antwortfrist_laeuft_ab_dann_stillsein_fehlt_mit_ton_fehlt():
    h = harnisch()
    h.auflegen(UID_NEU)
    assert h.takt(N - 0.5) == []  # noch still
    out = h.takt(1.0)
    assert out == [ev.TonSpielen("fehlt")]  # OÜ-W2: Ansage, Stillsein; die Überraschungs-Serie gibt es nicht mehr
    assert (h.modus, h.z.serie_id, h.z.medien_ziel, h.z.still_grund) == ("pausiert", None, None, "fehlt")


def test_ziel_holen_laeuft_ton_ring_und_frist_ab_laeuft_seit():
    h = harnisch()
    h.auflegen(UID_NEU)
    h.takt(2.0)
    out = h.sende(ev.ZielHolen("neu", None, "laeuft"))
    assert tonfolge(out) == ["holen"]
    assert session.wartet_medien(h.z)
    assert any(isinstance(x, ev.SitzungGeaendert) and x.wartet_medien for x in h.voll)
    assert h.z.medien_wartet_bis is None  # nach ``laeuft`` gilt keine Antwortfrist mehr (OÜ-W3); es zählt das Netz (10 min, OÜ-W9)
    assert h.takt(W + 60.0) == [] and session.wartet_medien(h.z)  # die 2 Minuten (K3) gelten nur für ``nur_lesezeichen``
    assert h.takt(session.MEDIEN_NETZ_S - W - 60.0 - 1.0) == []
    out = h.takt(2.0)
    assert out == [ev.TonSpielen("fehlt")]  # Netz: 10 min ohne Fortschritt, dann Ansage und Stillsein
    assert not session.wartet_medien(h.z) and h.z.still_grund == "fehlt"


def test_vorgemerkt_verlaengert_die_antwortfrist_auf_30_s_still():
    h = harnisch()
    h.auflegen(UID_NEU)
    assert h.sende(ev.ZielHolen("neu", None, "vorgemerkt")) == []
    assert not session.wartet_medien(h.z)
    assert h.takt(session.MEDIEN_VORGEMERKT_FRIST_S - 1.0) == []
    assert tonfolge(h.takt(2.0)) == ["fehlt"]


def test_bibliothek_mit_ziel_startet_ab_lesezeichen_ohne_ton():
    h = harnisch()
    h.auflegen(UID_NEU)
    h.sende(ev.ZielHolen("neu", None, "laeuft"))
    out = h.sende(ev.BibliothekGeladen((S1, S2, UEB, S3, NEU)))
    assert out == [abspielen("neu", "neu", "n1", 0.0, "v1")]
    assert (h.modus, h.z.medien_ziel) == ("spielt", None)
    assert not session.wartet_medien(h.z)
    assert h.z.holen is not None  # ``holen`` bleibt, bis ``ende`` kommt


def test_bibliothek_ohne_das_ziel_aendert_nichts():
    h = harnisch()
    h.auflegen(UID_NEU)
    assert h.sende(ev.BibliothekGeladen((S1, S2, UEB, S3))) == []
    assert h.z.medien_ziel is not None


def test_zielholen_ende_mit_fehlendem_ziel_gibt_sofort_stillsein_fehlt():
    h = harnisch()
    h.auflegen(UID_NEU)
    out = h.sende(ev.ZielHolen("neu", None, "ende", "offline"))
    assert tonfolge(out) == ["fehlt"] and not abspielen_aus(out)
    assert h.z.medien_ziel is None and h.z.holen is None and h.z.still_grund == "fehlt"


def test_zielholen_ende_ohne_grund_aber_ziel_da_startet_das_ziel():
    h = harnisch()
    h.auflegen(UID_NEU)
    h.z = replace(h.z, serien=(S1, S2, UEB, S3, NEU))  # die Bibliothek kennt das Ziel schon, ``ende`` kommt ohne Grund
    out = h.sende(ev.ZielHolen("neu", None, "ende"))
    assert out == [abspielen("neu", "neu", "n1", 0.0, "v1")]


def test_ende_fuer_anderes_ziel_aendert_am_warten_nichts():
    h = harnisch()
    h.auflegen(UID_NEU)
    h.sende(ev.ZielHolen("neu", None, "laeuft"))
    assert h.sende(ev.ZielHolen("anderes", None, "ende", "regel")) == []
    assert h.z.medien_ziel == ev.Ziel("neu") and h.z.holen[0] == ev.Ziel("neu")
    assert h.sende(ev.ZielHolen("neu", "n2", "ende", "regel")) == []  # gleiche Serie, anderes Ziel (Folge): ebenfalls nicht dieses Ziel
    assert h.z.medien_ziel == ev.Ziel("neu")


def test_laeuft_fuer_anderes_ziel_setzt_nur_holen():
    h = harnisch()
    h.auflegen(UID_NEU)
    assert h.sende(ev.ZielHolen("anderes", None, "laeuft")) == []
    assert h.z.holen[0] == ev.Ziel("anderes") and not session.wartet_medien(h.z)


def test_auflegen_wenn_dieses_ziel_schon_geholt_wird_kein_neuer_bedarf_und_frist_ab_laeuft_seit():
    h = harnisch()
    h.sende(ev.ZielHolen("neu", None, "laeuft"))
    h.uhr.vor(50.0)
    out = h.auflegen(UID_NEU)
    assert tonfolge(out) == ["holen"] and bedarf(h) == []
    assert session.wartet_medien(h.z)
    assert h.z.medien_wartet_bis is None and h.z.holen_seit == pytest.approx(h.z.holen[1] + 50.0)  # die Netz-Uhr beginnt beim ersten Warten, das ``holen`` sieht


def test_auflegen_wenn_das_holen_schon_lange_laeuft_wartet_die_netz_uhr_ab_dem_auflegen():
    h = harnisch()
    h.sende(ev.ZielHolen("neu", None, "laeuft"))
    h.uhr.vor(session.MEDIEN_NETZ_S + 1.0)
    out = h.auflegen(UID_NEU)
    assert tonfolge(out) == ["holen"] and not abspielen_aus(out)  # kein sofortiges Stillsein: ``holen_seit`` zählt ab dem Auflegen
    assert bedarf(h) == [] and h.z.medien_ziel is not None


def test_ton_holen_hoechstens_alle_10_s():
    h = harnisch()
    h.auflegen(UID_NEU)
    assert tonfolge(h.sende(ev.ZielHolen("neu", None, "laeuft"))) == ["holen"]
    assert h.sende(ev.Hauptknopf("kurz"), dt=2.0) == []  # zu früh
    assert tonfolge(h.sende(ev.Hauptknopf("kurz"), dt=session.HOLEN_TON_ABSTAND_S)) == ["holen"]
    assert h.modus == "pausiert" and h.z.medien_ziel is not None  # nur der Ton, kein Start


def test_hauptknopf_im_stillen_warten_tut_nichts():
    h = harnisch()
    h.auflegen(UID_NEU)
    assert h.sende(ev.Hauptknopf("kurz")) == []


def test_abheben_beendet_das_warten_geholt_wird_weiter():
    h = harnisch()
    h.auflegen(UID_NEU)
    h.sende(ev.ZielHolen("neu", None, "laeuft"))
    out = h.sende(ev.Abgehoben(1, "v1"))
    assert out == []
    assert (h.modus, h.z.figur, h.z.medien_ziel) == ("pausiert", None, None)
    assert h.z.holen is not None
    assert not session.wartet_medien(h.z)
    assert h.takt(W + 5.0) == []  # keine Frist mehr


def test_vor_im_warten_tut_nichts_zurueck_am_anfang_auch_nicht():
    h = harnisch()
    h.auflegen(UID_NEU)
    assert h.sende(ev.Weiter()) == [] and h.sende(ev.Zurueck()) == []
    assert h.z.medien_ziel is not None


def test_stumm_beginnt_beendet_das_warten_gehalten():
    h = harnisch()
    h.auflegen(UID_NEU)
    h.sende(ev.ZielHolen("neu", None, "laeuft"))
    assert h.sende(ev.StummBeginnt()) == []
    assert (h.modus, h.z.medien_ziel) == ("gehalten", None)
    assert any(isinstance(x, ev.SitzungGeaendert) and not x.wartet_medien for x in h.voll)


def test_auflegen_unter_stumm_wartet_nicht_hinweiston_und_bedarf_ohne_ziel():
    h = harnisch()
    h.sende(ev.StummBeginnt())
    assert h.auflegen(UID_NEU) == [ev.TonSpielen("hinweis")]
    assert h.modus == "gehalten" and h.z.medien_ziel is None
    (b,) = bedarf(h)
    assert b.grund == "ziel_fehlt" and b.ziel is None


def test_dienst_neustart_wartet_nicht_und_bedarf_ohne_ziel():
    h = SitzungsHarnisch(konfig=False, neustart_uid=UID_NEU)
    h.sende(ev.KonfigGeladen(mk_konfig({**ZUORD})))
    h.auflegen(UID_NEU)
    assert h.z.medien_ziel is None and h.modus == "pausiert" and h.z.kein_selbststart  # Neustart-Schutz (OÜ-P10)
    assert h.z.still_grund == "fehlt"
    assert [b.ziel for b in bedarf(h)] == [ev.Ziel("neu", None, None, None, 0)]  # OÜ-A10: Bedarf mit Ziel, kein Ton


def test_lernmodus_beendet_das_warten():
    h = harnisch()
    h.auflegen(UID_NEU)
    h.sende(ev.LernenGeaendert(True))
    assert h.z.medien_ziel is None
    assert h.takt(N + 1.0) == []


def test_herunterfahren_und_dienst_ende_beenden_das_warten():
    for e in (ev.HerunterfahrenAngefordert("taste"), ev.DienstEndet()):
        h = harnisch()
        h.auflegen(UID_NEU)
        h.sende(e)
        assert h.z.medien_ziel is None


def test_konfig_mit_anderem_ziel_wirkt_wie_neues_auflegen():
    h = harnisch()
    h.auflegen(UID_NEU)
    n = len(h.alle)
    h.sende(ev.KonfigGeladen(mk_konfig({**ZUORD, UID_NEU: ev.Zuordnung("serie", "s2")})))
    assert h.modus == "spielt" and h.z.serie_id == "s2" and h.z.medien_ziel is None
    assert [type(o) for o in h.alle[n:] if isinstance(o, ev.Abspielen)] == [ev.Abspielen]


def test_konfig_mit_anderem_ziel_das_auch_fehlt_wartet_neu():
    h = harnisch()
    h.auflegen(UID_NEU)
    h.sende(ev.KonfigGeladen(mk_konfig({**ZUORD, UID_NEU: ev.Zuordnung("serie", "neu2")})))
    assert h.z.medien_ziel == ev.Ziel("neu2") and h.modus == "pausiert"
    assert bedarf(h)[-1].ziel == ev.Ziel("neu2")


def test_konfig_mit_gleichem_ziel_aendert_nichts():
    h = harnisch()
    h.auflegen(UID_NEU)
    n = len(h.alle)
    assert h.sende(ev.KonfigGeladen(mk_konfig({**ZUORD}, revision=2))) == []
    assert h.z.medien_ziel == ev.Ziel("neu") and bedarf(h, n) == []


def test_anderer_tobie_waehrend_des_wartens_loescht_das_warten():
    h = harnisch()
    h.auflegen(UID_NEU)
    h.sende(ev.Abgehoben(1, "v1"))
    out = h.auflegen(UID_S1, "v2")
    assert [type(o) for o in out] == [ev.Abspielen] and h.z.medien_ziel is None


# --------------------------------------------------------------------------
# Rückfall (K3)
# --------------------------------------------------------------------------


def test_antwortfrist_folgen_ziel_fehlt_stillsein_mit_folge_im_protokoll():
    h = harnisch(serien=(S1, UEB, NEU_OHNE_N2))
    h.auflegen(UID_NEU_FOLGE)
    out = h.rueckfall()
    assert out == [ev.TonSpielen("fehlt")]
    (p,) = protokoll(h, "still")
    assert dict(p.daten)["grund"] == "fehlt" and dict(p.daten)["folge"] == "n2"


def test_antwortfrist_ohne_die_serie_in_der_bibliothek_ist_dasselbe_stillsein():
    h = harnisch(serien=(S1, S2))
    h.auflegen(UID_NEU)
    assert h.rueckfall() == [ev.TonSpielen("fehlt")]  # nie ``fehler`` (Ohne Überraschung: kein Fehlerton aus dem Auflegen)
    assert h.modus == "pausiert" and h.z.medien_ziel is None


def test_rueckfall_serie_da_lesezeichen_folge_fehlt_erste_vorhandene_nach_dem_lesezeichen():
    # der Zeiger steht auf f2 (fehlt, Platz 1 in ``soll``): es spielt f3, nicht die Überraschung, und es gibt kein Umschalten (S3)
    # Lücke ohne Netz 4.4 (Wiedereintritt): kein K3-Überspringen mehr, die Box wartet am Zeiger (f2); erst „kommt nie“ führt zur nächsten vorhandenen Folge
    h = harnisch(serien=(S1, UEB, LK), zeiger_liste=(zeiger("lk", "f2", 1, 0.0, 1),))
    assert h.auflegen(UID_LUECKE) == []  # der Zeiger liegt schon dort und bleibt unverändert
    assert bedarf(h)[0].ziel.lesezeichen_folge == "f2" and h.modus == "beendet" and (h.z.datei, h.z.track) == ("f2", 0)
    assert h.rueckfall() == [ev.TonSpielen("luecke")]  # die stille Frist läuft ab: stilles Warten mit der Ansage
    h.sende(ev.ZielHolen("lk", None, "ende", "nicht_auf_nas"))
    assert h.sende(ev.Hauptknopf("kurz")) == [abspielen("lk", "lk", "f3", 0.0, "v1")]
    assert h.z.serie_id == "lk" and h.z.index == 2
    lk_voll = ev.Serie("lk", "Lücke", "normal", "lk", ("f1", "f2", "f3"), {"f1": ("f1",), "f2": ("f2",), "f3": ("f3",)}, soll=("f1", "f2", "f3"))
    assert h.sende(ev.BibliothekGeladen((S1, UEB, lk_voll))) == []  # kein S3: das Lesezeichen ist schon gespielt


def test_ziel_ist_wirksames_lesezeichen_nach_ablauf():
    # Lesezeichen auf f1 Track 1 (fehlt), aber seit Wochen nicht benutzt: es beginnt von vorn (Track 0 ist da), also kein Warten
    z = ev.Zeiger("serie", "tf", "f1", 0, 1, 5.0, 1, 1000.0)
    h = harnisch(serien=(S1, UEB, TF), zeiger_liste=(z,))
    jetzt_wall = h.uhr.jetzt().wall
    assert jetzt_wall > 1000.0 + 15 * 86400  # Annahme des Harnisches: Wanduhr weit nach dem Zeiger
    out = h.auflegen(UID_TEIL)
    assert [type(o) for o in out] == [ev.Abspielen] and out[0].track == 0


def test_serie_ohne_soll_verhaelt_sich_wie_vor_w1_lesezeichen_folge_nie_fehlend():
    h = harnisch(zeiger_liste=(zeiger("s1", "gibt-es-nicht", 1, 0.0, 1),))
    out = h.auflegen(UID_S1)
    assert [type(o) for o in out] == [ev.Abspielen] and bedarf(h) == []
    assert h.z.medien_ziel is None


# --------------------------------------------------------------------------
# Stillsein ``fehlt``: das Ziel kommt (OÜ-S9 bis OÜ-S11, OÜ-S12)
# --------------------------------------------------------------------------

BIB_NEU = (S1, S2, UEB, S3, NEU)


def still_fehlt():
    h = harnisch()
    h.auflegen(UID_NEU)
    h.rueckfall()
    assert (h.modus, h.z.serie_id, h.z.still_grund) == ("pausiert", None, "fehlt")
    return h


def test_still_fehlt_ziel_kommt_startet_von_selbst_mit_ton_holen():
    h = still_fehlt()
    out = h.sende(ev.BibliothekGeladen(BIB_NEU))
    assert out == [ev.TonSpielen("holen"), abspielen("neu", "neu", "n1", 0.0, "v1")]  # kein Zeiger zu speichern: es spielte nichts
    assert (h.modus, h.z.serie_id, h.z.still_grund) == ("spielt", "neu", None)


def test_still_fehlt_ohne_selbststart_nach_neustart_bereitet_still_vor_und_der_hauptknopf_spielt():
    h = SitzungsHarnisch(konfig=False, neustart_uid=UID_NEU)
    h.sende(ev.KonfigGeladen(mk_konfig({**ZUORD})))
    h.auflegen(UID_NEU)
    assert h.z.kein_selbststart and h.z.still_grund == "fehlt"
    assert h.sende(ev.BibliothekGeladen(BIB_NEU)) == []
    assert h.modus == "pausiert" and (h.z.serie_id, h.z.datei) == ("neu", "n1") and h.z.still_grund is None
    assert h.sende(ev.Hauptknopf("kurz")) == [abspielen("neu", "neu", "n1", 0.0, "v1")]


def test_still_fehlt_unter_stumm_bereitet_still_vor_und_nach_stumm_spielt_der_hauptknopf():
    h = still_fehlt()
    h.sende(ev.StummBeginnt())
    h.takt(3.0)
    assert h.modus == "gehalten"
    assert h.sende(ev.BibliothekGeladen(BIB_NEU)) == []
    assert (h.modus, h.z.serie_id) == ("gehalten", "neu")
    h.sende(ev.StummEndet())
    assert h.sende(ev.Hauptknopf("kurz")) == [abspielen("neu", "neu", "n1", 0.0, "v1")]


def test_unbekannter_tobie_im_stillsein_startet_auch_mit_neuer_bibliothek_nicht():
    h = harnisch()
    h.auflegen("04ffeedd")
    assert h.sende(ev.BibliothekGeladen(BIB_NEU)) == []
    assert (h.modus, h.z.still_grund) == ("pausiert", "ohne_zuordnung")


def test_still_fehlt_serie_kommt_aber_lesezeichen_fehlt_weiter_wartet_nur_lesezeichen_und_k3_spielt_nach_zwei_minuten():
    h2 = harnisch(zeiger_liste=(zeiger("neu", "n2", 1, 0.0, 1),))
    h2.auflegen(UID_NEU)
    h2.rueckfall()
    assert h2.z.still_grund == "fehlt"
    out = h2.sende(ev.BibliothekGeladen((S1, S2, UEB, S3, NEU_OHNE_N2)))
    assert not abspielen_aus(out) and h2.z.still_grund is None and h2.z.medien_art == "nur_lesezeichen"  # Serie da, Lesezeichen n2 fehlt weiter: Warten (K3)
    assert tonfolge(h2.sende(ev.ZielHolen("neu", None, "laeuft"))) == ["holen"]  # aus dem Stillsein: Ton und Komet beim Beginn des Holens (OÜ-W1, Ü3-B10)
    assert session.wartet_medien(h2.z)
    assert h2.takt(W - 1.0) == [] and h2.z.still_grund is None
    out = h2.takt(2.0)
    assert [(a.serie_id, a.datei) for a in abspielen_aus(out)] == [("neu", "n1")]  # K3 endet nie im Stillsein (OÜ-W6)
    assert tonfolge(out) == []  # Ü3-B10: der Ton kam schon beim Beginn des Holens


# --------------------------------------------------------------------------
# Teilfolgen: Abspielen gekürzt, FolgeZuEnde(teil), Warten am Ende (S4)
# --------------------------------------------------------------------------


def teil_harnisch(serien=(S1, UEB, TF), holen=True):
    h = harnisch(serien=serien)
    if holen:
        h.sende(ev.ZielHolen("tf", None, "laeuft"))
    return h


def test_teilfolge_abspielen_ist_gekuerzt_solange_geholt_wird():
    h = teil_harnisch()
    out = h.auflegen(UID_TEIL)
    (b,) = abspielen_aus(out)
    assert b.tracks == ("f1/01.mp3",) and b.gekuerzt is True and (b.track, b.position_s) == (0, 0.0)
    assert h.z.medien_ziel is None  # der erste Track ist da: kein Warten


def test_teilfolge_ohne_holen_liste_ist_gekuerzt():
    # Lücke ohne Netz E2 (``docs/designs/luecke-ohne-netz.md``): die Liste endet immer vor der ersten Lücke, auch ohne Holen (früher: ganze Soll-Liste, der Player übersprang)
    h = teil_harnisch(holen=False)
    (b,) = abspielen_aus(h.auflegen(UID_TEIL))
    assert b.tracks == ("f1/01.mp3",) and b.gekuerzt is True


def test_teilfolge_lesezeichen_track_fehlt_wartet_und_startet_dann_am_lesezeichen():
    h = harnisch(serien=(S1, UEB, TF), zeiger_liste=(zeiger("tf", "f1", 0, 3.0, 1, track=1),))
    h.sende(ev.ZielHolen("tf", None, "laeuft"))
    assert tonfolge(h.auflegen(UID_TEIL)) == []  # Lesezeichen-Track 1 fehlt: warten (Lücke ohne Netz 4.4: erst die stille Frist, dann der Ton ``holen``)
    assert tonfolge(h.takt(session.STILLE_S + 0.5)) == ["holen"]
    assert h.z.medien_ziel == ev.Ziel("tf") and h.modus == "beendet"
    out = h.sende(ev.BibliothekGeladen((S1, UEB, TF2)))
    (b,) = abspielen_aus(out)
    assert (b.track, b.tracks, b.gekuerzt) == (1, ("f1/01.mp3", "f1/02.mp3"), True)
    assert b.position_s == pytest.approx(0.0)  # Rücksprung nie unter 0


def test_ziel_traegt_das_lesezeichen_der_teilfolge():
    h = harnisch(serien=(S1, UEB, TF), zeiger_liste=(zeiger("tf", "f1", 0, 3.0, 1, track=1),))
    h.auflegen(UID_TEIL)
    (b,) = bedarf(h)
    assert (b.ziel.lesezeichen_folge, b.ziel.lesezeichen_track, b.ziel.ordner) == ("f1", 1, "tf")


def test_folge_zu_ende_teil_naechster_track_da_weiter_ohne_ton_und_ohne_pause():
    h = teil_harnisch()
    (b,) = abspielen_aus(h.auflegen(UID_TEIL))
    h.sende(ev.BibliothekGeladen((S1, UEB, TF2)))
    out = h.sende(ev.FolgeZuEnde("tf", "f1", gen=h.z.gen, teil=True))
    (b2,) = abspielen_aus(out)
    assert b2.track == 1 and b2.tracks == ("f1/01.mp3", "f1/02.mp3") and b2.gekuerzt is True
    assert not any(isinstance(o, (ev.Pausieren, ev.TonSpielen)) for o in out)
    assert h.modus == "spielt" and h.z.track == 1 and h.z.gen == b2.gen


def test_folge_zu_ende_teil_track_fehlt_geholt_wird_s4_ton_zeiger_warten():
    h = teil_harnisch()
    h.auflegen(UID_TEIL)
    out = h.sende(ev.FolgeZuEnde("tf", "f1", gen=h.z.gen, teil=True))
    assert out == [  # Start mit Polster 4.1: die Lücke ist zuerst still, kein Ton
        zeiger_speichern("tf", "f1", 0, 0.0, "folgenende", track=1),
        ev.Pausieren("folgenende"),
    ]
    assert h.modus == "beendet" and h.z.medien_ziel is not None and h.z.medien_wartet_bis is None
    assert (h.z.datei, h.z.track) == ("f1", 1)
    assert h.z.leise_luecke and not session.wartet_medien(h.z)  # stille Frist: Ring „spielt“, nicht „lädt“
    assert h.takt(session.STILLE_S - 0.5) == [] and h.z.leise_luecke
    assert h.takt(1.0) == [ev.TonSpielen("holen")]  # nach 5 s: Ton ``holen``, jetzt eine laute Lücke
    assert session.wartet_medien(h.z) and not h.z.leise_luecke  # das Holen läuft: Ring


def test_s4_bibliothek_mit_dem_track_spielt_ab_zeiger_ohne_ton():
    h = teil_harnisch()
    h.auflegen(UID_TEIL)
    h.sende(ev.FolgeZuEnde("tf", "f1", gen=h.z.gen, teil=True))
    out = h.sende(ev.BibliothekGeladen((S1, UEB, TF2)))
    (b,) = abspielen_aus(out)
    assert b.track == 1 and b.tracks == ("f1/01.mp3", "f1/02.mp3") and tonfolge(out) == []
    assert (h.modus, h.z.medien_ziel) == ("spielt", None)


def test_s4_bibliothek_ohne_den_track_wartet_weiter():
    h = teil_harnisch()
    h.auflegen(UID_TEIL)
    h.sende(ev.FolgeZuEnde("tf", "f1", gen=h.z.gen, teil=True))
    assert h.sende(ev.BibliothekGeladen((S1, UEB, TF))) == []
    assert h.modus == "beendet" and h.z.medien_ziel is not None


def test_s4_ende_mit_fehlendem_track_beendet_das_warten_wie_folgenende():
    h = teil_harnisch()
    h.auflegen(UID_TEIL)
    h.sende(ev.FolgeZuEnde("tf", "f1", gen=h.z.gen, teil=True))
    out = h.sende(ev.ZielHolen("tf", None, "ende", "nicht_auf_nas"))
    assert kern(out) == [zeiger_speichern("tf", "f1", 0, 0.0, "folgenende")]  # wie heutiges Folgenende: Zeiger an den Anfang (einzige vorhandene Folge)
    assert h.modus == "beendet" and h.z.medien_ziel is None and h.z.holen is None
    assert not session.wartet_medien(h.z)


def test_s4_zehn_minuten_ohne_neue_datei_beenden_das_warten():
    h = teil_harnisch()
    h.auflegen(UID_TEIL)
    h.sende(ev.FolgeZuEnde("tf", "f1", gen=h.z.gen, teil=True))
    assert h.takt(session.MEDIEN_NETZ_S - 5.0, schritt=5.0) == [ev.TonSpielen("holen")]  # der Ton nach der stillen Frist, sonst nichts
    assert h.z.medien_ziel is not None
    h.takt(10.0, schritt=5.0)
    assert h.z.medien_ziel is None and h.modus == "beendet"


def test_s4_neue_datei_setzt_das_sicherheitsnetz_zurueck():
    h = teil_harnisch()
    h.auflegen(UID_TEIL)
    h.sende(ev.FolgeZuEnde("tf", "f1", gen=h.z.gen, teil=True))
    h.takt(session.MEDIEN_NETZ_S - 60.0, schritt=10.0)
    tf_mehr = ev.Serie(
        "tf", "Teil", "normal", "tf", ("f1",), {"f1": ("f1/01.mp3", "f1/02.mp3", "f1/03.mp3", "f1/04.mp3")}, soll=("f1", "f2"),
        fehlende_tracks={"f1": frozenset({"f1/02.mp3", "f1/04.mp3"})},
    )
    # ein neuer Track (der dritte), aber nicht der, auf den gewartet wird
    h.sende(ev.BibliothekGeladen((S1, UEB, tf_mehr)))
    assert h.z.medien_ziel is not None
    h.takt(120.0, schritt=10.0)
    assert h.z.medien_ziel is not None  # das Netz läuft ab der neuen Datei


def test_s4_zurueck_spielt_die_eben_gehoerte_folge_noch_einmal():
    h = teil_harnisch()
    h.auflegen(UID_TEIL)
    h.sende(ev.FolgeZuEnde("tf", "f1", gen=h.z.gen, teil=True))
    out = h.sende(ev.Zurueck())
    (b,) = abspielen_aus(out)
    assert (b.datei, b.track, b.position_s) == ("f1", 0, 0.0)
    assert (h.modus, h.z.medien_ziel) == ("spielt", None)


def test_s4_vor_tut_nichts_hauptknopf_nur_ton():
    h = teil_harnisch()
    h.auflegen(UID_TEIL)
    h.sende(ev.FolgeZuEnde("tf", "f1", gen=h.z.gen, teil=True))
    h.takt(session.STILLE_S + 0.5)  # die stille Frist ist um (laute Lücke)
    assert h.sende(ev.Weiter()) == []
    assert tonfolge(h.sende(ev.Hauptknopf("kurz"), dt=session.HOLEN_TON_ABSTAND_S)) == ["holen"]
    assert h.modus == "beendet"


def test_s4_anderer_tobie_loescht_das_warten():
    h = teil_harnisch()
    h.auflegen(UID_TEIL)
    h.sende(ev.FolgeZuEnde("tf", "f1", gen=h.z.gen, teil=True))
    out = h.sende(ev.Aufgelegt(UID_S1, "ntag", False, 9, "v2"))
    assert h.z.medien_ziel is None and h.modus == "spielt"


def test_s4_abheben_beendet_das_warten():
    h = teil_harnisch()
    h.auflegen(UID_TEIL)
    h.sende(ev.FolgeZuEnde("tf", "f1", gen=h.z.gen, teil=True))
    h.sende(ev.Abgehoben(1, "v1"))
    assert (h.modus, h.z.medien_ziel, h.z.figur) == ("pausiert", None, None)


def test_s4_nicht_unter_stumm_teil_ende_haelt_am_naechsten_track():
    h = teil_harnisch()
    h.auflegen(UID_TEIL)
    h.sende(ev.StummBeginnt())
    h.sende(ev.BibliothekGeladen((S1, UEB, TF2)))
    out = h.sende(ev.FolgeZuEnde("tf", "f1", gen=h.z.gen, teil=True))
    assert not abspielen_aus(out) and not tonfolge(out)
    assert h.z.medien_ziel is None and h.modus == "gehalten" and h.z.track == 1


def test_teil_ende_holen_vorbei_und_track_da_spielt_weiter():
    h = teil_harnisch()
    h.auflegen(UID_TEIL)
    h.sende(ev.ZielHolen("tf", None, "ende"))
    h.sende(ev.BibliothekGeladen((S1, UEB, TF2)))
    out = h.sende(ev.FolgeZuEnde("tf", "f1", gen=h.z.gen, teil=True))
    (b,) = abspielen_aus(out)
    # Lücke ohne Netz E2: der nächste Track ist da, die Liste endet aber immer vor der nächsten Lücke (kein stilles Überspringen mehr)
    assert b.track == 1 and b.gekuerzt is True and b.tracks == ("f1/01.mp3", "f1/02.mp3")


def test_teil_ende_holen_vorbei_nichts_mehr_da_wartet_am_fehlenden_track_dann_vergeblich_folgenende():
    # Lücke ohne Netz 4.1: auch ohne Holen bleibt die Box am fehlenden Track stehen (früher: normales Folgenende); erst „kommt nie“ oder „vergeblich“ beendet das Warten
    h = teil_harnisch()
    h.auflegen(UID_TEIL)
    h.sende(ev.ZielHolen("tf", None, "ende"))
    out = h.sende(ev.FolgeZuEnde("tf", "f1", gen=h.z.gen, teil=True))
    assert [type(o) for o in out if not isinstance(o, (ev.Protokoll, ev.SitzungGeaendert))] == [ev.ZeigerSpeichern, ev.Pausieren]
    assert h.modus == "beendet" and h.z.medien_ziel == ev.Ziel("tf") and h.z.track == 1 and h.z.leise_luecke
    h.sende(ev.ZielHolen("tf", None, "ende"))  # vergeblich: der Lauf ist fertig, der Track fehlt weiter
    assert h.modus == "beendet" and h.z.medien_ziel is None


def test_folge_zu_ende_naechste_folge_fehlt_geholt_wird_s4_zeiger_auf_die_fehlende_folge():
    h = harnisch(serien=(S1, UEB, LK))
    h.sende(ev.ZielHolen("lk", None, "laeuft"))
    h.auflegen(UID_LUECKE)  # f1 ist da; f2 fehlt
    assert h.z.datei == "f1"
    out = h.sende(ev.FolgeZuEnde("lk", "f1", gen=h.z.gen))
    assert zeiger_speichern("lk", "f2", 1, 0.0, "folgenende") in out
    assert ev.TonSpielen("holen") not in out and ev.Pausieren("folgenende") in out  # Start mit Polster 4.1: still
    assert h.z.leise_luecke and h.takt(session.STILLE_S + 0.5) == [ev.TonSpielen("holen")]
    assert (h.modus, h.z.datei, h.z.index, h.z.track) == ("beendet", "f2", 1, 0)
    assert h.z.medien_ziel is not None and h.z.medien_wartet_bis is None and h.z.ende == ("lk", "f1")
    # f2 kommt: weiter ab Zeiger
    lk_voll = ev.Serie("lk", "Lücke", "normal", "lk", ("f1", "f2", "f3"), {"f1": ("f1",), "f2": ("f2",), "f3": ("f3",)}, soll=("f1", "f2", "f3"))
    out = h.sende(ev.BibliothekGeladen((S1, UEB, lk_voll)))
    assert out == [abspielen("lk", "lk", "f2", 0.0, "v1")]


def test_folge_zu_ende_naechste_folge_fehlt_ohne_holen_wartet_an_der_fehlenden_folge():
    # Lücke ohne Netz L2: keine Folge wird übersprungen, nur weil sie noch fehlt (früher: nächste vorhandene Folge)
    h = harnisch(serien=(S1, UEB, LK))
    h.auflegen(UID_LUECKE)
    out = h.sende(ev.FolgeZuEnde("lk", "f1", gen=h.z.gen))
    assert out == [zeiger_speichern("lk", "f2", 1, 0.0, "folgenende"), ev.Pausieren("folgenende")]
    assert h.modus == "beendet" and h.z.medien_ziel == ev.Ziel("lk") and (h.z.datei, h.z.index) == ("f2", 1)


def test_folgen_tobie_ende_ohne_s4_auch_wenn_geholt_wird():
    h = harnisch(serien=(S1, UEB, LK), zuordnungen={"04aa0009": ev.Zuordnung("folge", "lk", "f1")})
    h.sende(ev.ZielHolen("lk", None, "laeuft"))
    h.auflegen("04aa0009")
    out = h.sende(ev.FolgeZuEnde("lk", "f1", gen=h.z.gen))
    assert ev.TonSpielen("holen") not in out and h.z.medien_ziel is None


def test_vor_naechster_track_fehlt_geholt_wird_s4():
    h = teil_harnisch()
    h.auflegen(UID_TEIL)
    out = h.sende(ev.Weiter())
    assert ev.TonSpielen("holen") in out and ev.Pausieren("folgenende") in out
    assert h.modus == "beendet" and h.z.track == 1 and h.z.medien_ziel is not None


def test_vor_naechster_track_fehlt_ohne_holen_naechster_vorhandener_track():
    tf_luecke = ev.Serie(
        "tf", "Teil", "normal", "tf", ("f1",), {"f1": ("f1/01.mp3", "f1/02.mp3", "f1/03.mp3")}, soll=("f1", "f2"),
        dauern={"f1": (60.0, None, 60.0)}, fehlende_tracks={"f1": frozenset({"f1/02.mp3"})},
    )
    h = harnisch(serien=(S1, UEB, tf_luecke))
    h.auflegen(UID_TEIL)
    out = h.sende(ev.Weiter())
    (b,) = abspielen_aus(out)
    assert b.track == 2 and b.gekuerzt is False and h.modus == "spielt"


def test_restregel_in_fehlende_folge_neues_warten_mit_neuer_frist_ohne_ton():
    # f1 hat 4 Minuten, der Zeiger steht 10 s vor dem Ende: die Restregel will f2, die noch nicht da ist
    lk_dauer = ev.Serie(
        "lk", "Lücke", "normal", "lk", ("f1", "f3"), {"f1": ("f1",), "f3": ("f3",)}, dauern={"f1": (240.0,), "f3": (240.0,)},
        soll=("f1", "f2", "f3"),
    )
    h = harnisch(serien=(S1, UEB, lk_dauer), zeiger_liste=(zeiger("lk", "f1", 0, 230.0, 1),))
    h.sende(ev.ZielHolen("lk", None, "laeuft"))
    out = h.auflegen(UID_LUECKE)
    assert tonfolge(out) == [] and not abspielen_aus(out)
    assert h.modus == "beendet" and (h.z.datei, h.z.index) == ("f2", 1)
    assert h.z.medien_wartet_bis == pytest.approx(h.uhr.jetzt().mono + W)
    assert h.z.ende == ("lk", "f1")
    assert h.takt(W + 1.0) == [zeiger_speichern("lk", "f3", 2, 0.0, "folgenende")]
    assert h.z.medien_ziel is None and h.modus == "beendet"  # Frist um: wie heutiges Folgenende (Zeiger auf f3), ohne Rückfall-Spiel


def test_restregel_entfaellt_bei_teilfolgen():
    z = ev.Zeiger("serie", "tf", "f1", 0, 0, 59.0, 1, None)
    tf_dauer = ev.Serie(
        "tf", "Teil", "normal", "tf", ("f1", "f2"), {"f1": ("f1/01.mp3", "f1/02.mp3"), "f2": ("f2",)},
        dauern={"f1": (60.0, None), "f2": (100.0,)}, soll=("f1", "f2"), fehlende_tracks={"f1": frozenset({"f1/02.mp3"})},
    )
    h = harnisch(serien=(S1, UEB, tf_dauer), zeiger_liste=(z,))
    out = h.auflegen(UID_TEIL)
    assert not abspielen_aus(out) and h.z.medien_ziel is not None  # Start mit Polster: 4 s bis zur Lücke, die Box fragt und wartet (5.2)
    out = h.sende(ev.ZielHolen("tf", None, "ende", "offline"))  # offline: sofort spielen (GB-9)
    (b,) = abspielen_aus(out)
    assert b.datei == "f1" and b.position_s == pytest.approx(56.0)
    assert not protokoll(h, "rest_regel")


# --------------------------------------------------------------------------
# Meldung für den Ring und für ``idle``
# --------------------------------------------------------------------------


def test_sitzung_geaendert_traegt_wartet_medien_nur_bei_laufendem_holen():
    h = harnisch()
    h.auflegen(UID_NEU)
    assert not any(x.wartet_medien for x in h.alle if isinstance(x, ev.SitzungGeaendert))
    h.sende(ev.ZielHolen("neu", None, "laeuft"))
    assert [x.wartet_medien for x in h.voll if isinstance(x, ev.SitzungGeaendert)] == [True]
    h.sende(ev.BibliothekGeladen((S1, S2, UEB, S3, NEU)))
    assert [x.wartet_medien for x in h.voll if isinstance(x, ev.SitzungGeaendert)] == [False] and h.modus == "spielt"


# --------------------------------------------------------------------------
# Randfälle (Nachbesserung nach dem Review)
# --------------------------------------------------------------------------


def test_teil_ende_in_unbekannt_laesst_die_leser_frist_weiterlaufen():
    h = teil_harnisch()
    h.auflegen(UID_TEIL)
    h.sende(ev.BibliothekGeladen((S1, UEB, TF2)))
    h.sende(ev.LeserAlarm("kein_herzschlag"))
    assert h.modus == "unbekannt"
    seit = h.z.unbekannt_seit
    out = h.sende(ev.FolgeZuEnde("tf", "f1", gen=h.z.gen, teil=True))
    assert len(abspielen_aus(out)) == 1
    assert h.modus == "unbekannt" and h.z.unbekannt_seit == seit  # der Lesezeit-Timer wird nicht gelöscht
    assert any(isinstance(o, ev.Pausieren) for o in h.takt(session.LESER_FRIST_S + 1.0))  # die Wiedergabe endet nach der Frist wie sonst


def test_s4_ende_geht_wie_heutiges_folgenende_auf_die_naechste_vorhandene_folge_und_speichert():
    h = harnisch(serien=(S1, UEB, LK))
    h.sende(ev.ZielHolen("lk", None, "laeuft"))
    h.auflegen(UID_LUECKE)
    h.sende(ev.FolgeZuEnde("lk", "f1", gen=h.z.gen))  # f2 fehlt: S4 an f2
    assert (h.z.datei, h.z.index) == ("f2", 1)
    out = h.sende(ev.ZielHolen("lk", None, "ende", "nicht_auf_nas"))
    assert out == [zeiger_speichern("lk", "f3", 2, 0.0, "folgenende")]
    assert (h.modus, h.z.datei, h.z.medien_ziel) == ("beendet", "f3", None)
    assert h.sende(ev.Hauptknopf("kurz")) == [abspielen("lk", "lk", "f3", 0.0, "v1")]


def test_s4_ende_bei_teilfolge_geht_auf_die_naechste_vorhandene_folge_oder_im_kreis_zurueck():
    h = teil_harnisch()
    h.auflegen(UID_TEIL)
    h.sende(ev.FolgeZuEnde("tf", "f1", gen=h.z.gen, teil=True))
    assert (h.z.datei, h.z.track) == ("f1", 1)
    h.sende(ev.ZielHolen("tf", None, "ende", "nicht_auf_nas"))
    # f2 fehlt, f1 ist die einzige vorhandene Folge: Folge 1 von vorn
    assert (h.z.datei, h.z.track, h.modus) == ("f1", 0, "beendet")


def test_s4_ende_beim_folgen_tobie_geht_an_den_anfang_der_folge():
    h = harnisch(serien=(S1, UEB, TF), zuordnungen={"04aa0009": ev.Zuordnung("folge", "tf", "f1")})
    h.sende(ev.ZielHolen("tf", None, "laeuft"))
    h.auflegen("04aa0009")
    h.sende(ev.FolgeZuEnde("tf", "f1", gen=h.z.gen, teil=True))
    assert h.z.track == 1 and h.z.ziel == "folge"
    out = h.sende(ev.ZielHolen("tf", None, "ende", "nicht_auf_nas"))
    assert out == [zeiger_speichern("tf", "f1", None, 0.0, "folgenende", art="folge")]
    assert (h.z.datei, h.z.track) == ("f1", 0)


@pytest.mark.parametrize("beenden", [ev.StummBeginnt(), ev.LernenGeaendert(True)])
def test_nach_stumm_oder_lernmodus_im_warten_bleibt_stillsein_fehlt_und_der_hauptknopf_sagt_es_an(beenden):
    h = harnisch()
    h.auflegen(UID_NEU)  # Serie fehlt: das Warten endet im Stillsein ``fehlt`` (OÜ-W4, OÜ-W5)
    h.sende(beenden)
    assert h.z.medien_ziel is None and h.z.serie_id is None and h.z.still_grund == "fehlt"
    h.sende(ev.StummEndet()) if isinstance(beenden, ev.StummBeginnt) else h.sende(ev.LernenGeaendert(False))
    assert h.modus == "pausiert"
    assert h.sende(ev.Hauptknopf("kurz")) == [ev.TonSpielen("fehlt")]  # OÜ-S12: nichts von selbst, der Knopf sagt es nur an


def test_nach_stumm_mit_vorhandenem_ziel_ist_das_ziel_selbst_das_ziel_des_hauptknopfs():
    h = harnisch()
    h.auflegen(UID_NEU)
    h.sende(ev.BibliothekGeladen((S1, S2, UEB, S3, NEU)))  # Ziel kam, die Sitzung hat schon gespielt: erst jetzt stumm
    assert h.modus == "spielt" and h.z.serie_id == "neu"


def test_vor_in_pausiert_mit_fehlendem_naechsten_track_fuehrt_in_s4_ohne_pause_befehl():
    h = teil_harnisch()
    h.auflegen(UID_TEIL)
    h.sende(ev.Hauptknopf("kurz"))  # pausiert
    assert h.modus == "pausiert"
    out = h.sende(ev.Weiter())
    assert ev.TonSpielen("holen") in out and not any(isinstance(o, ev.Pausieren) for o in out)
    assert h.modus == "beendet" and h.z.medien_ziel is not None and h.z.track == 1


def test_player_fehler_datei_fehlt_geholt_zeiger_auf_die_fehlende_folge():
    h = harnisch(serien=(S1, UEB, LK))
    h.sende(ev.ZielHolen("lk", None, "laeuft"))
    h.auflegen(UID_LUECKE)
    out = h.sende(ev.PlayerFehler("lk", "f1", "datei_fehlt", "x"))
    assert zeiger_speichern("lk", "f2", 1, 0.0, "pause") in out  # nicht auf f3 springen: f2 kommt noch
    h2 = harnisch(serien=(S1, UEB, LK))
    h2.auflegen(UID_LUECKE)
    out = h2.sende(ev.PlayerFehler("lk", "f1", "datei_fehlt", "x"))
    assert zeiger_speichern("lk", "f3", 2, 0.0, "pause") in out  # ohne Holen wie bisher


def test_zugeordnet_wird_beim_start_nach_dem_warten_protokolliert():
    h = harnisch()
    h.auflegen(UID_NEU)
    h.sende(ev.BibliothekGeladen((S1, S2, UEB, S3, NEU)))
    (z,) = [p for p in protokoll(h, "zugeordnet")]
    assert (z.ergebnis, z.daten["art"], z.daten["ziel"], z.daten["serie"]) == ("ok", "serie", "serie", "neu")


# --------------------------------------------------------------------------
# Nacharbeit nach dem Review (PL, 04.12.)
# --------------------------------------------------------------------------

UID_TF_FOLGE = "04aa0010"
# Teilfolge mit Lücke in der Mitte: Track 2 fehlt, Track 3 ist da
TFG = ev.Serie(
    "tf", "Teil", "normal", "tf", ("f1",), {"f1": ("f1/01.mp3", "f1/02.mp3", "f1/03.mp3")}, soll=("f1",),
    dauern={"f1": (60.0, None, 60.0)}, fehlende_tracks={"f1": frozenset({"f1/02.mp3"})},
)


def test_serie_fehlt_mit_zeiger_das_ziel_traegt_das_lesezeichen_des_zeigers():
    h = harnisch(zeiger_liste=(zeiger("neu", "n2", 1, 3.0, 1, track=2),))
    h.auflegen(UID_NEU)
    (b,) = bedarf(h)
    assert (b.ziel.lesezeichen_folge, b.ziel.lesezeichen_track) == ("n2", 2)


def test_folge_fehlt_mit_folgen_zeiger_das_ziel_traegt_das_lesezeichen():
    h = harnisch(serien=(S1, UEB, NEU_OHNE_N2), zeiger_liste=(zeiger("neu", "n2", None, 3.0, 1, track=1, art="folge"),))
    h.auflegen(UID_NEU_FOLGE)  # Folge n2 fehlt
    (b,) = bedarf(h)
    assert (b.ziel.folge, b.ziel.lesezeichen_folge, b.ziel.lesezeichen_track) == ("n2", "n2", 1)


def test_folgen_ziel_loest_fuer_einen_serien_tobie_kein_s4_aus():
    h = harnisch(serien=(S1, UEB, LK))
    h.sende(ev.ZielHolen("lk", "f3", "laeuft"))  # geholt wird nur die Folge f3
    h.auflegen(UID_LUECKE)
    assert h.modus == "spielt"
    out = h.sende(ev.FolgeZuEnde("lk", "f1", gen=h.z.gen))  # f2 fehlt, aber nicht dafür geholt: Lücke ohne Netz, Warten ohne Holen (früher: nächste vorhandene Folge)
    assert "holen" not in tonfolge(out) and h.z.medien_ziel == ev.Ziel("lk") and h.z.holen[0] == ev.Ziel("lk", folge="f3")
    assert (h.modus, h.z.datei) == ("beendet", "f2") and _ohne_holen(h)


def test_s4_ende_an_track_luecke_spielt_zuerst_die_uebrigen_tracks_der_folge():
    h = teil_harnisch(serien=(S1, UEB, TFG))
    (b,) = abspielen_aus(h.auflegen(UID_TEIL))
    assert b.tracks == ("f1/01.mp3",) and b.gekuerzt
    h.sende(ev.FolgeZuEnde("tf", "f1", gen=h.z.gen, teil=True))
    assert (h.z.datei, h.z.track, h.modus) == ("f1", 1, "beendet") and h.z.medien_ziel is not None
    out = h.sende(ev.ZielHolen("tf", None, "ende", "nicht_auf_nas"))
    (b2,) = abspielen_aus(out)
    assert (b2.datei, b2.track, b2.gekuerzt) == ("f1", 2, False)
    assert (h.modus, h.z.track, h.z.medien_ziel) == ("spielt", 2, None)
    assert zeiger_speichern("tf", "f1", 0, 0.0, "trackwechsel", track=2) in out


def test_rueckfall_folgen_tobie_lesezeichen_track_fehlt_spielt_ab_dem_naechsten_track_nach_dem_lesezeichen():
    h = harnisch(
        serien=(S1, UEB, TFG), zuordnungen={UID_TF_FOLGE: ev.Zuordnung("folge", "tf", "f1")},
        zeiger_liste=(zeiger("tf", "f1", None, 0.0, 1, track=1, art="folge"),),
    )
    h.auflegen(UID_TF_FOLGE)
    assert h.modus == "beendet" and (h.z.datei, h.z.track) == ("f1", 1)  # Lücke ohne Netz 4.4: wartet am Zeiger
    h.rueckfall()
    out = h.sende(ev.ZielHolen("tf", "f1", "ende", "nicht_auf_nas"))  # „kommt nie“: weiter ab dem nächsten Track nach dem Lesezeichen
    (b,) = abspielen_aus(out)
    assert (b.serie_id, b.datei, b.track) == ("tf", "f1", 2)
    assert all(not (isinstance(o, ev.ZeigerSpeichern) and o.track < 1) for o in out)


def test_antwortfrist_folgen_tobie_kein_track_nach_dem_lesezeichen_ist_folgen_ziel_fehlt_stillsein():
    h = harnisch(
        serien=(S1, UEB, TF), zuordnungen={UID_TF_FOLGE: ev.Zuordnung("folge", "tf", "f1")},
        zeiger_liste=(zeiger("tf", "f1", None, 0.0, 1, track=1, art="folge"),),
    )
    h.auflegen(UID_TF_FOLGE)
    assert h.rueckfall() == [ev.TonSpielen("luecke")]  # Lücke ohne Netz: still warten statt Stillsein ``fehlt``
    assert h.z.luecke_still and h.z.still_grund is None and (h.z.datei, h.z.track) == ("f1", 1)


def _ohne_holen(h):
    return session._ohne_holen_warten(h.z)


def _s4(h):
    h.sende(ev.ZielHolen("lk", None, "laeuft"))
    h.auflegen(UID_LUECKE)
    h.sende(ev.FolgeZuEnde("lk", "f1", gen=h.z.gen))
    assert h.modus == "beendet" and h.z.medien_ziel is not None and h.z.ende is not None


def test_stumm_im_s4_warten_behaelt_ende_damit_zurueck_geht():
    h = harnisch(serien=(S1, UEB, LK))
    _s4(h)
    ende = h.z.ende
    h.sende(ev.StummBeginnt())
    assert (h.modus, h.z.medien_ziel, h.z.ende) == ("gehalten", None, ende)


@pytest.mark.parametrize("beenden", [ev.HerunterfahrenAngefordert("hauptknopf"), ev.DienstEndet()])
def test_herunterfahren_und_dienst_ende_im_warten_am_anfang_bereiten_still_das_ziel_vor(beenden):
    h = harnisch()
    h.auflegen(UID_NEU)  # Serie fehlt: das Warten endet im Stillsein ``fehlt``
    h.sende(beenden)
    assert h.z.medien_ziel is None and h.z.serie_id is None and h.z.still_grund == "fehlt"


@pytest.mark.parametrize("beenden", [ev.HerunterfahrenAngefordert("hauptknopf"), ev.DienstEndet()])
def test_herunterfahren_im_s4_warten_beendet_das_warten_ohne_das_ziel_zu_tauschen(beenden):
    h = harnisch(serien=(S1, UEB, LK))
    _s4(h)
    h.sende(beenden)
    assert (h.z.medien_ziel, h.z.serie_id, h.modus) == (None, "lk", "beendet")
