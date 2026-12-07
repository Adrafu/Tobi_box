"""Schneller Start im Kern (``docs/designs/schneller-start.md`` 5.6 und 6): Übertrag und Rückweg des Zeigers, Knöpfe je Kopie-Art, ``abschnitt_auto``,
Fassung der spielenden Folge, ``Ziel.lesezeichen_position_s``. Treibt ``session`` mit dem ``SitzungsHarnisch``."""

from __future__ import annotations

from dataclasses import replace

import pytest
from conftest import SitzungsHarnisch, mk_konfig, zeiger

from tobibox import events as ev
from tobibox import pointer, session

UID_K = "04aa1001"  # Serie "k": zwei Folgen, die erste als Kopie
UID_K1 = "04aa1002"  # Serie "k1": nur eine Folge (Abschnitte sichtbar)
UID_KF = "04aa1003"  # Folgen-Tobie auf "buch.mp3" der Serie "k"
UID_KAP = "04aa1004"  # Serie "kap": Kapitel
UID_T = "04aa1005"  # Serie "tk": Kopie als Teilfolge, eine Folge
UID_O = "04aa1006"  # Serie "o": Original mit ``start_s`` (Kopie ohne Eintrag)

ZUORD = {
    UID_K: ev.Zuordnung("serie", "k"), UID_K1: ev.Zuordnung("serie", "k1"), UID_KF: ev.Zuordnung("folge", "k", "buch.mp3"),
    UID_KAP: ev.Zuordnung("serie", "kap"), UID_T: ev.Zuordnung("serie", "tk"), UID_O: ev.Zuordnung("serie", "o"),
}
B = "buch.mp3"
STUECKE = tuple(f".box/{B}/{i:03d}.mp3" for i in (1, 2, 3))
START = (0.0, 120.0, 420.0)
DAUERN = (120.0, 300.0, 300.0)


def serie(sid, folgen=(B, "zwei.mp3"), art="abschnitte", **kw):
    return ev.Serie(
        sid, sid, "normal", sid, tuple(folgen),
        {B: STUECKE, **{f: (f,) for f in folgen if f != B}}, {B: DAUERN},
        kopie_art={B: art} if art else {}, start_s={B: START}, **kw,
    )


K = serie("k")
K1 = serie("k1", folgen=(B,))
KAP = serie("kap", art="kapitel", kapitel_nr={B: (1, 1, 2)})
TK = ev.Serie(
    "tk", "tk", "normal", "tk", (B,), {B: STUECKE}, {B: DAUERN}, soll=(B,), fehlende_tracks={B: frozenset({STUECKE[1]})},
    kopie_art={B: "abschnitte"}, start_s={B: START},
)
TK_ZWEI_DA = replace(TK, fehlende_tracks={B: frozenset({STUECKE[2]})})
O = ev.Serie("o", "o", "normal", "o", (B, "zwei.mp3"), {B: (B,), "zwei.mp3": ("zwei.mp3",)}, {B: (720.0,)}, start_s={B: START})
O_OHNE_START = ev.Serie("o", "o", "normal", "o", (B, "zwei.mp3"), {B: (B,), "zwei.mp3": ("zwei.mp3",)}, {B: (720.0,)})
ALLE = (K, K1, KAP, TK, O)


def harnisch(serien=ALLE, zeiger_liste=()):
    h = SitzungsHarnisch(serien=serien, konfig=False, zeiger=zeiger_liste)
    h.sende(ev.KonfigGeladen(mk_konfig({**ZUORD})))
    return h


def start(out) -> ev.Abspielen:
    (b,) = [x for x in out if isinstance(x, ev.Abspielen)]
    return b


# --- Übertrag (5.6) ---------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "gespeichert, track, position",
    [
        (119.9, 0, 116.9),  # 0,1 s vor der Stückgrenze: noch Stück 1, nur der Rücksprung
        (120.0, 1, 0.0),  # auf der Grenze: Stück 2, der Rücksprung bleibt im Stück (bei 0 begrenzt)
        (120.1, 1, 0.0),
        (130.0, 1, 7.0),
    ],
)
def test_uebertrag_rechnet_die_gespeicherte_position_um_und_der_ruecksprung_bleibt_im_stueck(gespeichert, track, position):
    h = harnisch(zeiger_liste=(zeiger("k", B, 0, gespeichert, 1),))
    b = start(h.auflegen(UID_K))
    assert (b.track, b.position_s) == (track, pytest.approx(position))
    assert b.tracks == STUECKE


def test_hinter_dem_gesamtende_gilt_das_letzte_stueck_und_die_restregel_nimmt_die_naechste_folge():
    h = harnisch(zeiger_liste=(zeiger("k", B, 0, 721.0, 1),))
    b = start(h.auflegen(UID_K))
    assert (b.datei, b.track, b.position_s) == ("zwei.mp3", 0, 0.0)  # Stück 3, 301 s: Rest unter 0, also fertig gehört
    assert pointer.uebertrage_zeiger(K, zeiger("k", B, 0, 721.0, 1)).track == 2


def test_uebertrag_gilt_fuer_folgen_und_serien_zeiger():
    h = harnisch(zeiger_liste=(zeiger("k", B, None, 130.0, 1, art="folge"),))
    b = start(h.auflegen(UID_KF))
    assert (b.track, b.position_s) == (1, pytest.approx(7.0))


def test_zeiger_in_stueck_koordinaten_bleibt():
    h = harnisch(zeiger_liste=(zeiger("k", B, 0, 50.0, 1, track=1),))
    b = start(h.auflegen(UID_K))
    assert (b.track, b.position_s) == (1, pytest.approx(47.0))


def test_restregel_mit_uebertragenem_zeiger_rest_20_s_spielt_rest_200_s_auch():
    h = harnisch(zeiger_liste=(zeiger("k", B, 0, 700.0, 1),))  # Rest 20 s (>= 15 s): weiter in Stück 3
    b = start(h.auflegen(UID_K))
    assert (b.datei, b.track, b.position_s) == (B, 2, pytest.approx(277.0))
    h = harnisch(zeiger_liste=(zeiger("k", B, 0, 520.0, 1),))  # Rest 200 s
    b = start(h.auflegen(UID_K))
    assert (b.track, b.position_s) == (2, pytest.approx(97.0))


def test_restregel_kleiner_rest_geht_zur_naechsten_folge():
    h = harnisch(zeiger_liste=(zeiger("k", B, 0, 712.0, 1),))  # Rest 8 s < 15 s: die nächste Folge von vorn
    b = start(h.auflegen(UID_K))
    assert (b.datei, b.track, b.position_s) == ("zwei.mp3", 0, 0.0)


def test_lesezeichen_eine_sekunde_nach_der_stueckgrenze_bleibt_im_stueck():
    h = harnisch(zeiger_liste=(zeiger("k", B, 0, 421.0, 1),))
    b = start(h.auflegen(UID_K))
    assert (b.track, b.position_s) == (2, 0.0)  # 1 s - 3 s Rücksprung = 0, nicht ins vorige Stück


def test_abgelaufenes_lesezeichen_beginnt_von_vorn():
    z = replace(zeiger("k", B, 0, 500.0, 1), benutzt_wall=1000.0)
    h = harnisch(zeiger_liste=(z,))
    h.uhr.vor(30 * 86400.0)
    b = start(h.auflegen(UID_K))
    assert (b.track, b.position_s) == (0, 0.0)


# --- Rückweg (P48) ---------------------------------------------------------------------------------------------


def test_rueckweg_aus_stueck_in_das_original():
    h = harnisch(zeiger_liste=(zeiger("o", B, 0, 10.0, 1, track=1),))
    b = start(h.auflegen(UID_O))
    assert (b.track, b.position_s) == (0, pytest.approx(127.0))  # start_s[1] + 10 - 3 s Rücksprung


def test_rueckweg_ohne_start_s_beginnt_die_folge_von_vorn():
    h = harnisch(serien=(O_OHNE_START,), zeiger_liste=(zeiger("o", B, 0, 10.0, 1, track=1),))
    b = start(h.auflegen(UID_O))
    assert (b.track, b.position_s) == (0, 0.0)


def test_zeiger_uebertrag_reine_regel():
    z = zeiger("k", B, 0, 130.0, 7, benutzt_wall=5.0)
    n = pointer.uebertrage_zeiger(K, z)
    assert (n.track, n.position_s, n.zaehler, n.benutzt_wall) == (1, 10.0, 7, 5.0)
    assert pointer.uebertrage_zeiger(K, zeiger("k", B, 0, 50.0, 7)) == zeiger("k", B, 0, 50.0, 7)  # vor Stück 2: unverändert
    cd = ev.Serie("c", "c", "normal", "c", ("cd",), {"cd": ("cd/01.mp3", "cd/02.mp3")})
    assert pointer.uebertrage_zeiger(cd, zeiger("c", "cd", 0, 5.0, 1, track=1)).track == 1  # eine Folge aus mehreren Dateien: unberührt


# --- Knöpfe (6) ------------------------------------------------------------------------------------------------


def test_kapitel_vor_springt_ueber_alle_teile_des_kapitels():
    s = KAP  # Stücke 1 und 2 gehören zu Kapitel 1, Stück 3 zu Kapitel 2
    assert pointer.weiter(s, "serie", B, 0, 0).track == 2
    assert pointer.weiter(s, "serie", B, 0, 1).track == 2
    sp = pointer.weiter(s, "serie", B, 0, 2)  # letztes Kapitel: wie heute beim letzten Track, die nächste Folge
    assert (sp.datei, sp.track) == ("zwei.mp3", 0)


def test_kapitel_zurueck_rechnet_je_kapitel():
    s = KAP
    # in Stück 2 (Teil von Kapitel 1) nach 1 s: die Kapitelposition ist 121 s, also Kapitel von vorn (Stück 1)
    assert pointer.zurueck(B, 0, 1, 1.0, serie=s).track == 0
    # in Stück 3 (Kapitel 2) in den ersten 3 s: voriges Kapitel, sein erster Teil
    assert pointer.zurueck(B, 0, 2, 1.0, serie=s).track == 0
    # später im Kapitel 2: dasselbe Kapitel von vorn
    assert pointer.zurueck(B, 0, 2, 10.0, serie=s).track == 2


def test_abschnitte_sichtbar_zurueck_nach_automatischem_wechsel_ist_derselbe_abschnitt():
    assert pointer.zurueck(B, 0, 1, 1.0, serie=K1, abschnitt_auto=False).track == 0  # unter 3 s, von Hand: voriger Abschnitt
    assert pointer.zurueck(B, 0, 1, 1.0, serie=K1, abschnitt_auto=True).track == 1  # P25: nach dem automatischen Wechsel derselbe von vorn
    assert pointer.zurueck(B, 0, 1, 5.0, serie=K1).track == 1


def test_abschnitte_serie_mit_mehreren_folgen_sind_unsichtbar():
    assert pointer.weiter(K, "serie", B, 0, 0).datei == "zwei.mp3"  # vor = nächste Folge
    sp = pointer.zurueck(B, 0, 2, 1.0, serie=K, art="serie")
    assert (sp.track, sp.datei) == (0, B)  # zurück = ganze Folge von vorn
    assert pointer.weiter(K, "folge", B, 0, 0).track == 1  # Folgen-Tobie: die Abschnitte sind sichtbar
    assert pointer.weiter(K, "folge", B, 0, 2) is None  # im letzten Abschnitt nur der Hinweiston


def test_ohne_kopie_art_bleibt_alles_wie_heute():
    assert pointer.zurueck("a", 0, 1, 1.0).track == 0
    assert pointer.zurueck("a", 0, 1, 1.0, serie=O, abschnitt_auto=True).track == 0


# --- ``abschnitt_auto`` im Kern: die vier automatischen Wege und „zurück, zurück“ ----------------------------------


def spielt_k1():
    h = harnisch()
    h.auflegen(UID_K1)
    h.sende(ev.PlayerPosition("k1", B, 0, 10.0, True))
    return h


def test_trackwechsel_setzt_abschnitt_auto_und_zurueck_zurueck_geht_zum_vorigen():
    h = spielt_k1()
    assert h.z.abschnitt_auto is False
    h.sende(ev.TrackWechsel("k1", B, 1, gen=h.z.gen))
    assert h.z.abschnitt_auto is True and h.z.track == 1
    out = h.sende(ev.Zurueck())
    assert start(out).track == 1 and h.z.abschnitt_auto is False  # erster Druck: dieser Abschnitt von vorn
    out = h.sende(ev.Zurueck())
    assert start(out).track == 0  # zweiter Druck: der vorige Abschnitt


def test_vor_und_zurueck_loeschen_abschnitt_auto():
    h = spielt_k1()
    h.sende(ev.TrackWechsel("k1", B, 1, gen=h.z.gen))
    h.sende(ev.Weiter())
    assert h.z.abschnitt_auto is False and h.z.track == 2


def test_neues_abspielen_loescht_abschnitt_auto():
    h = spielt_k1()
    h.sende(ev.TrackWechsel("k1", B, 1, gen=h.z.gen))
    h.sende(ev.Hauptknopf("kurz"))  # pausiert
    h.sende(ev.Hauptknopf("kurz"))  # spielt wieder ab dem Zeiger
    assert h.z.abschnitt_auto is False


def tk_harnisch(serien=(TK,)):
    h = harnisch(serien=serien)
    h.sende(ev.ZielHolen("tk", None, "laeuft"))
    h.auflegen(UID_T)
    return h


def test_folge_zu_ende_mit_teil_setzt_abschnitt_auto():
    h = tk_harnisch(serien=(TK_ZWEI_DA,))
    h.sende(ev.FolgeZuEnde("tk", B, gen=h.z.gen, teil=True))
    assert h.modus == "spielt" and h.z.track == 1 and h.z.abschnitt_auto is True


def test_warten_am_ende_wiedereinstieg_setzt_abschnitt_auto():
    h = tk_harnisch()
    h.sende(ev.FolgeZuEnde("tk", B, gen=h.z.gen, teil=True))
    assert h.modus == "beendet" and h.z.medien_ziel is not None
    h.sende(ev.BibliothekGeladen((replace(TK, fehlende_tracks={}),)))
    assert h.modus == "spielt" and h.z.abschnitt_auto is True


def test_luecke_beim_warten_am_ende_setzt_abschnitt_auto():
    h = tk_harnisch()
    h.sende(ev.FolgeZuEnde("tk", B, gen=h.z.gen, teil=True))  # Track 2 fehlt, Track 3 ist da: gewartet wird am Track 2
    assert h.modus == "beendet"
    h.sende(ev.ZielHolen("tk", None, "ende", "abbruch"))  # das Holen endet ohne den Track: es geht hinter der Lücke weiter
    assert h.modus == "spielt" and h.z.track == 2 and h.z.abschnitt_auto is True


# --- Fassung der spielenden Folge (P8, P32) ---------------------------------------------------------------------------


def test_spielende_folge_behaelt_ihre_fassung_bis_zum_naechsten_abspielen():
    h = harnisch()
    h.auflegen(UID_K1)
    h.sende(ev.PlayerPosition("k1", B, 0, 10.0, True))
    original = ev.Serie("k1", "k1", "normal", "k1", (B,), {B: (B,)}, {B: (720.0,)}, start_s={B: START})
    h.sende(ev.BibliothekGeladen((original,)))  # die Kopie ist weg (zum Beispiel gelöscht): die laufende Fassung bleibt
    s = session._serie(h.z, "k1")
    assert s.kopie_art == {B: "abschnitte"} and s.tracks[B] == STUECKE
    h.sende(ev.Weiter())  # Vor springt im Abschnitts-Modell weiter
    assert h.z.track == 1
    h.sende(ev.Hauptknopf("kurz"))  # pausiert: MPD hält die alte Warteschlange, die Fassung bleibt (CB-2)
    h.sende(ev.BibliothekGeladen((original,)))
    s = session._serie(h.z, "k1")
    assert s.kopie_art == {B: "abschnitte"} and s.tracks[B] == STUECKE
    out = h.sende(ev.Hauptknopf("kurz"))  # das nächste Abspielen nimmt die neue Fassung
    assert start(out).tracks == (B,)
    assert session._serie(h.z, "k1").kopie_art == {}


def test_pausiert_original_dann_stuecke_vor_springt_nicht_zurueck_im_lesezeichen():
    """CB-2: Original auf 500 s, Pause, die Bibliothek wechselt auf Stücke, „vor“: es rechnet auf der gehaltenen Fassung, das Lesezeichen bleibt."""
    original = ev.Serie("k1", "k1", "normal", "k1", (B,), {B: (B,)}, {B: (720.0,)}, start_s={B: START})
    h = harnisch(serien=(original,), zeiger_liste=(zeiger("k1", B, 0, 500.0, 1),))
    b = start(h.auflegen(UID_K1))
    assert b.tracks == (B,)
    h.sende(ev.PlayerPosition("k1", B, 0, 500.0, True))
    h.sende(ev.Hauptknopf("kurz"))
    assert h.modus == "pausiert"
    h.sende(ev.BibliothekGeladen((K1,)))
    out = h.sende(ev.Weiter())
    b = start(out)
    assert b.tracks == (B,) and (b.track, b.position_s) == (0, 0.0)  # die Original-Warteschlange, nicht Stück 2 ab 0 (Minute 2)
    sp = [x for x in out if isinstance(x, ev.ZeigerSpeichern)]
    assert all(x.track == 0 for x in sp)
    out = h.sende(ev.Hauptknopf("kurz"))  # pausiert
    out = h.sende(ev.Hauptknopf("kurz"))  # spielt: jetzt die neue Fassung
    assert start(out).tracks == STUECKE


# --- ``Ziel.lesezeichen_position_s`` (P36, P47) -----------------------------------------------------------------------


def test_ziel_traegt_die_gespeicherte_position_im_original():
    h = harnisch(serien=(TK,), zeiger_liste=(zeiger("tk", B, 0, 130.0, 1),))
    h.auflegen(UID_T)
    (b,) = [x for x in h.alle if isinstance(x, ev.SyncBedarf) and x.grund == "ziel_fehlt"]
    assert b.ziel.lesezeichen_position_s == 130.0 and b.ziel.lesezeichen_folge == B


def test_ziel_ohne_lesezeichen_hat_keine_position():
    h = harnisch(serien=(TK,))
    h.auflegen(UID_T)
    for b in [x for x in h.alle if isinstance(x, ev.SyncBedarf) and x.grund == "ziel_fehlt"]:
        assert b.ziel.lesezeichen_position_s is None


def test_ziel_mit_abgelaufenem_lesezeichen_hat_keine_position():
    z = replace(zeiger("tk", B, 0, 130.0, 1), benutzt_wall=1000.0)
    h = harnisch(serien=(TK,), zeiger_liste=(z,))
    h.uhr.vor(30 * 86400.0)
    h.auflegen(UID_T)
    for b in [x for x in h.alle if isinstance(x, ev.SyncBedarf) and x.grund == "ziel_fehlt"]:
        assert b.ziel.lesezeichen_position_s is None and b.ziel.lesezeichen_track == 0
