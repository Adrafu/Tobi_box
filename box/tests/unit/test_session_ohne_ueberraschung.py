"""Ohne Überraschung (Ü-1, ``docs/designs/ohne-ueberraschung.md`` 5.2 und 8): Stillsein, Warten auf Daten, Warten am Anfang, Neustart-Schutz.

Ein Tobie ohne Zuordnung, ein gesperrter Tobie und ein fehlendes Hörspiel bekommen eine Ansage und dann Stillsein (``still_grund``); die Box startet
von selbst, wenn ``selbststart_erlaubt`` gilt. Der Teilautomat ``session`` wird mit der simulierten Uhr getrieben (kein echtes Warten).

Zeile -> Test (Tabelle 5.2; die Zeilen heißen im Vertrag „OÜ-“ vor der Nummer)
===============================================================================

Auflegen
    A1   test_a1_gleiche_kennung_neue_vorgangs_id_keine_zweite_ansage
    A2   test_a2_anderer_tobie_loescht_die_felder_des_alten
    A3   test_a3_konfiguration_fehlt_wartet_ohne_ansage
    A4   test_a4_unbekannt_meldet_und_sagt_an_dann_stillsein
    A5   test_a5_gesperrt_sagt_an_ohne_melden_dann_stillsein
    A6   test_a6_bibliothek_fehlt_wartet_auf_daten
    A7   test_a7_ziel_spielbar_spielt_wie_heute
    A8   test_a8_ziel_fehlt_wartet_am_anfang
    A9   test_a9_ziel_fehlt_unter_stumm_hinweis_und_bedarf_ohne_ziel
    A10  test_a10_ziel_fehlt_nach_neustart_kein_ton_bedarf_mit_ziel
    A10a test_a10a_nur_lesezeichen_fehlt_unter_stumm_und_nach_neustart_nie_stillsein
    A11  test_a11_lernwarten_ende_ohne_zuordnung_wie_a4_ohne_zweite_meldung
Warten auf Daten
    D1   test_d1_konfig_ohne_zuordnung_entscheidet_sofort
    D2   test_d2_konfig_und_bibliothek_da_entscheidet
    D3   test_d3_nach_15_s_ohne_konfiguration_wartet_weiter_ein_protokolleintrag
    D4   test_d4_nach_15_s_ohne_bibliothek_gilt_das_ziel_als_fehlend
    D5   test_d5_abheben_loescht_wartet_daten
    D6   test_d6_stumm_und_lernen_aendern_nichts_entschieden_wird_mit_dem_dann_gueltigen_stand
Warten am Anfang
    W1   test_w1_holen_laeuft_ton_holen_und_komet_auch_aus_still
    W2   test_w2_antwortfrist_nur_lesezeichen_naechste_vorhandene_folge
    W3   test_w3_antwortfrist_sonst_stillsein_fehlt_mit_ton
    W4   test_w4_bibliothek_ziel_spielbar_spielt_aus_still_mit_ton_holen
    W5   test_w5_art_wechselt_zu_nur_lesezeichen_k3_seit_nur_beim_ersten_wechsel
    W6   test_w6_k3_zwei_minuten_naechste_vorhandene_folge
    W7   test_w7_holen_ende_nur_lesezeichen_naechste_vorhandene_folge
    W8   test_w8_holen_ende_nichts_spielbar_stillsein_fehlt
    W9   test_w9_netz_zehn_minuten_ohne_fortschritt_wie_holen_ende
    W10  test_w10_stumm_lernen_herunterfahren_dienstende_beenden_das_warten_ohne_ton
    W11  test_w11_konfig_zuordnung_entfernt_unbekannt
    W12  test_w12_konfig_neue_zuordnung_im_warten_wie_neues_auflegen
    W13  test_w13_removed_knoepfe_und_vorgemerkt
Stillsein
    S1   test_s1_ohne_zuordnung_zuordnung_kommt_startet_oder_bereitet_vor
    S2   test_s2_konfig_ohne_aenderung_nichts
    S3   test_s3_fehlt_zuordnung_zeigt_anders
    S4   test_s4_fehlt_zuordnung_entfernt
    S5   test_s5_holen_laeuft_erlaubt_aus_still_komet_und_ton_holen
    S6   test_s6_holen_laeuft_nicht_erlaubt_nur_merken
    S7   test_s7_holen_ende_loescht_holen
    S8   test_s8_anderes_ziel_und_vorgemerkt_nichts
    S9   test_s9_bibliothek_ziel_spielbar_erlaubt_ton_holen_und_start
    S10  test_s10_bibliothek_ziel_spielbar_nicht_erlaubt_still_vorbereiten
    S11  test_s11_serie_da_nur_lesezeichen_fehlt_wie_a8
    S12  test_s12_hauptknopf_loescht_kein_selbststart_und_wiederholt_die_ansage
    S13  test_s13_tasten_und_player_ereignisse_im_stillsein_nichts
    S14  test_s14_stumm_beginnt_gehalten
    S15  test_s15_stumm_endet_und_lernen_aus
    S16  test_s16_lernen_an_nichts
    S17  test_s17_removed_loescht_alles
    S18  test_s18_zuordnung_entfernt_bei_spielendem_hoerspiel_unveraendert
Dazu
    P10 (Neustart-Schutz)         test_neustart_*, test_start_durch_strom_*
    Invariante (Zufallsfolgen)    test_invariante_stillsein_und_warten_sind_nie_zusammen_mit_spielen
    S4 und K3                     test_s4_warten_am_ende_nie_stillsein, test_k3_ohne_selbststart_nie_stillsein
    Ton ``fehlt`` einmal          test_ton_fehlt_nur_einmal_je_auflegen
    Ring, Status                  test_ring_*, test_zustand_melden_*, test_status_*
    P7, ``immer``                 test_p7_*, test_suche_*
    Prüfer CB1 bis CB8            test_cb1_* bis test_cb8_*, test_d6_lernen_an_waehrend_daten_fehlen_*, test_netz_*
    Invariante mit Neustart/Strom test_invariante_start_ohne_tastendruck_*
"""

from __future__ import annotations

import ast
import random
import re
from dataclasses import replace
from pathlib import Path

import pytest
from conftest import (
    S1,
    S2,
    S3,
    UID_FEHLT,
    UID_FOLGE_FEHLT,
    UID_NACHT,
    UID_S1,
    UID_S2,
    UID_UNBEKANNT,
    ZUORDNUNGEN,
    SitzungsHarnisch,
    abspielen,
    mk_konfig,
    ppos,
    zeiger,
)

from tobibox import events as ev
from tobibox import led, session
from tobibox.clock import SimUhr

N = session.MEDIEN_ANTWORT_FRIST_S
W = session.MEDIEN_WARTEN_S
NETZ = session.MEDIEN_NETZ_S

UID_NEU = "04aa0001"  # Serie "neu": noch nicht auf der Box
UID_NEU2 = "04aa0005"  # zweite fehlende Serie
UID_LK = "04aa0004"  # Serie "lk": Folge f2 (das Lesezeichen) fehlt
UID_GESPERRT = "gesperrt"

NEU = ev.Serie("neu", "Neu", "normal", "neu", ("n1", "n2"), {"n1": ("n1",), "n2": ("n2",)}, soll=("n1", "n2"))
LK = ev.Serie("lk", "Lücke", "normal", "lk", ("f1", "f3"), {"f1": ("f1",), "f3": ("f3",)}, soll=("f1", "f2", "f3"))
LK_VOLL = ev.Serie("lk", "Lücke", "normal", "lk", ("f1", "f2", "f3"), {"f1": ("f1",), "f2": ("f2",), "f3": ("f3",)}, soll=("f1", "f2", "f3"))
ZUORD = {
    **ZUORDNUNGEN,
    UID_NEU: ev.Zuordnung("serie", "neu"),
    UID_NEU2: ev.Zuordnung("serie", "neu2"),
    UID_LK: ev.Zuordnung("serie", "lk"),
}
SERIEN = (S1, S2, S3)


class Haus(SitzungsHarnisch):
    """``SitzungsHarnisch`` mit wählbarer Reihenfolge: Bibliothek und Konfiguration können fehlen."""

    def __init__(self, serien=SERIEN, konfig=True, bib=True, neustart_uid=None, zeiger_liste=(), zuordnungen=None) -> None:
        self.uhr = SimUhr()
        self.z = session.neuer_zustand()
        self.voll = ()
        self.alle = []
        self.sende(ev.GeraeteEinstellungen(60, 40, 25, neustart_uid))
        if bib:
            self.sende(ev.BibliothekGeladen(tuple(serien)))
        if konfig:
            self.sende(ev.KonfigGeladen(mk_konfig({**ZUORD, **(zuordnungen or {})})))
        self.sende(ev.ResumeGeladen(tuple(zeiger_liste)))
        self.sende(ev.LautstaerkeGeaendert(40))

    def konfig_neu(self, zuordnungen=None, revision=9):
        return self.sende(ev.KonfigGeladen(mk_konfig({**ZUORD, **(zuordnungen or {})}, revision=revision)))

    def bib(self, *serien):
        return self.sende(ev.BibliothekGeladen(tuple(serien)))


def toene(out):
    return [o.ton for o in out if isinstance(o, ev.TonSpielen)]


def starts(out):
    return [o for o in out if isinstance(o, ev.Abspielen)]


def melden(out):
    return [o for o in out if isinstance(o, ev.Melden)]


def bedarf(h, ab=0):
    return [x for x in h.alle[ab:] if isinstance(x, ev.SyncBedarf) and x.grund == "ziel_fehlt"]


def prot(h, ereignis):
    return [p for p in h.alle if isinstance(p, ev.Protokoll) and p.ereignis == ereignis]


def still(h):
    return h.z.still_grund


def still_haus(grund="fehlt", **kw):
    """Ein Haus im gewünschten Stillsein (``fehlt``: ``UID_NEU`` nach der Antwortfrist)."""
    h = Haus(**kw)
    if grund == "fehlt":
        h.auflegen(UID_NEU)
        h.rueckfall()
    elif grund == "ohne_zuordnung":
        h.auflegen(UID_UNBEKANNT)
    elif grund == "gesperrt":
        h.sende(ev.Gesperrt(0, "v1"))
    assert still(h) == grund and h.modus == "pausiert", (grund, h.modus, still(h))
    return h


# --------------------------------------------------------------------------
# Auflegen (A1 bis A11)
# --------------------------------------------------------------------------


def test_a1_gleiche_kennung_neue_vorgangs_id_keine_zweite_ansage():
    h = still_haus("ohne_zuordnung")
    assert h.auflegen(UID_UNBEKANNT, "v2") == []  # REMOVED ging verloren: keine zweite Ansage, keine zweite Meldung
    assert h.z.figur.vorgang == "v2" and still(h) == "ohne_zuordnung"
    h = Haus(konfig=False)
    h.auflegen(UID_S1)
    assert h.z.wartet_daten is not None
    assert h.auflegen(UID_S1, "v2") == [] and h.z.figur.vorgang == "v2" and h.z.wartet_daten is not None


def test_a2_anderer_tobie_loescht_die_felder_des_alten():
    h = still_haus("fehlt")
    assert h.z.still_ziel is not None and h.z.still_angesagt
    out = h.auflegen(UID_S1, "v2")
    assert [a.serie_id for a in starts(out)] == ["s1"] and still(h) is None
    assert (h.z.still_ziel, h.z.still_angesagt, h.z.kein_selbststart, h.z.medien_art) == (None, False, False, None)


def test_a3_konfiguration_fehlt_wartet_ohne_ansage():
    h = Haus(konfig=False)
    assert h.auflegen(UID_UNBEKANNT) == []
    assert h.modus == "pausiert" and h.z.wartet_daten is not None and still(h) is None


def test_a4_unbekannt_meldet_und_sagt_an_dann_stillsein():
    h = Haus()
    out = h.auflegen(UID_UNBEKANNT)
    assert out == [ev.Melden("unbekannt", UID_UNBEKANNT, None), ev.TonSpielen("unbekannt")]
    assert h.modus == "pausiert" and still(h) == "ohne_zuordnung" and h.z.figur.art == "unbekannt"
    assert h.takt(30.0) == []  # still: nichts von selbst
    assert [p.ereignis for p in h.alle if isinstance(p, ev.Protokoll) and p.ereignis == "still"] == ["still"]


def test_a5_gesperrt_sagt_an_ohne_melden_dann_stillsein():
    h = Haus()
    out = h.sende(ev.Gesperrt(0, "v1"))
    assert out == [ev.TonSpielen("gesperrt")] and not melden(out)
    assert (h.modus, still(h)) == ("pausiert", "gesperrt")


def test_a6_bibliothek_fehlt_wartet_auf_daten():
    h = Haus(bib=False)
    assert h.auflegen(UID_S1) == []
    assert h.modus == "pausiert" and h.z.wartet_daten is not None and still(h) is None


def test_a7_ziel_spielbar_spielt_wie_heute():
    h = Haus()
    assert h.auflegen(UID_S1) == [abspielen("s1", "s1", "a.mp3", 0.0, "v1")]
    assert h.modus == "spielt" and still(h) is None


def test_a8_ziel_fehlt_wartet_am_anfang():
    h = Haus()
    assert h.auflegen(UID_NEU) == []
    assert h.z.medien_ziel == ev.Ziel("neu") and h.z.medien_art == "serie_fehlt" and still(h) is None
    (b,) = bedarf(h)
    assert b.ziel == ev.Ziel("neu")
    h = Haus(serien=(S1, LK), zeiger_liste=(zeiger("lk", "f2", 1, 0.0, 1),))
    assert h.auflegen(UID_LK) == []
    # Lücke ohne Netz 4.4: nur Lesezeichen fehlt und es wird nicht geholt: Warten am Ende am Zeiger statt K3 (``k3_seit`` gibt es dort nicht)
    assert h.modus == "beendet" and h.z.medien_ziel == ev.Ziel("lk") and h.z.k3_seit is None and (h.z.datei, h.z.index) == ("f2", 1)
    # Lücke ohne Netz 4.4 (CB-1): auch wenn für dieses Ziel schon geholt wird, gilt das Warten am Ende am Zeiger, nicht K3
    h = Haus(serien=(S1, LK), zeiger_liste=(zeiger("lk", "f2", 1, 0.0, 1),))
    h.sende(ev.ZielHolen("lk", None, "laeuft"))
    h.auflegen(UID_LK)
    assert h.modus == "beendet" and h.z.medien_art is None and h.z.k3_seit is None and h.z.medien_ziel == ev.Ziel("lk")


def test_a9_ziel_fehlt_unter_stumm_hinweis_und_bedarf_ohne_ziel():
    h = Haus()
    h.sende(ev.StummBeginnt())
    out = h.auflegen(UID_NEU)
    assert out == [ev.TonSpielen("hinweis")] or toene(out) == ["hinweis"]  # der Kern übersetzt die Ansage; die Sitzung nennt den Hinweiston
    assert (h.modus, still(h)) == ("gehalten", "fehlt")
    (b,) = bedarf(h)
    assert b.ziel is None


def test_a10_ziel_fehlt_nach_neustart_kein_ton_bedarf_mit_ziel():
    h = Haus(neustart_uid=UID_NEU)
    out = h.auflegen(UID_NEU)
    assert toene(out) == [] and h.z.kein_selbststart
    assert (h.modus, still(h)) == ("pausiert", "fehlt")
    assert [b.ziel for b in bedarf(h)] == [ev.Ziel("neu", None, None, None, 0)]


def test_a10a_nur_lesezeichen_fehlt_unter_stumm_und_nach_neustart_nie_stillsein():
    zl = (zeiger("lk", "f2", 1, 0.0, 1),)
    h = Haus(serien=(S1, LK), zeiger_liste=zl)
    h.sende(ev.StummBeginnt())
    h.auflegen(UID_LK)
    assert still(h) is None and (h.modus, h.z.serie_id, h.z.datei) == ("gehalten", "lk", "f3")
    h = Haus(serien=(S1, LK), zeiger_liste=zl, neustart_uid=UID_LK)
    h.auflegen(UID_LK)
    assert still(h) is None and (h.modus, h.z.serie_id, h.z.datei) == ("pausiert", "lk", "f3")
    # Lücke ohne Netz 4.4: der Hauptknopf nach dem Dienst-Neustart geht ins Warten am Zeiger (f2), nicht auf f3; nur „kommt nie“ führt zu f3
    assert h.sende(ev.Hauptknopf("kurz")) == [] and (h.modus, h.z.datei) == ("beendet", "f2") and h.z.medien_ziel == ev.Ziel("lk")
    h.sende(ev.ZielHolen("lk", None, "ende", "nicht_auf_nas"))
    assert h.sende(ev.Hauptknopf("kurz")) == [abspielen("lk", "lk", "f3", 0.0, "v1")]


def test_a11_lernwarten_ende_ohne_zuordnung_wie_a4_ohne_zweite_meldung():
    h = Haus()
    h.sende(ev.LernenGeaendert(True))
    assert h.auflegen(UID_UNBEKANNT) == [ev.Melden("unbekannt", UID_UNBEKANNT, None)]  # im Lernwarten: nur melden, noch keine Ansage
    h.sende(ev.LernenGeaendert(False))
    out = h.takt(session.LERN_ANTWORT_FRIST_S + 0.5)
    assert toene(out) == ["unbekannt"] and not melden(out)  # durch die Frist: schon gemeldet, keine zweite Meldung
    assert (h.modus, still(h)) == ("pausiert", "ohne_zuordnung")
    h = Haus()
    h.sende(ev.LernenGeaendert(True))
    h.auflegen(UID_UNBEKANNT)
    out = h.sende(ev.Bestaetigt(UID_UNBEKANNT, "abgelehnt", "z", "gelernt"))
    assert melden(out) == [ev.Melden("unbekannt", UID_UNBEKANNT, None)] and toene(out) == ["unbekannt"]  # bei Ablehnung durch HA neu melden


# --------------------------------------------------------------------------
# Warten auf Daten (D1 bis D6)
# --------------------------------------------------------------------------


def test_d1_konfig_ohne_zuordnung_entscheidet_sofort():
    h = Haus(konfig=False)
    h.auflegen(UID_UNBEKANNT)
    out = h.sende(ev.KonfigGeladen(mk_konfig({})))
    assert out == [ev.Melden("unbekannt", UID_UNBEKANNT, None), ev.TonSpielen("unbekannt")]  # sofort, ohne zu warten
    assert still(h) == "ohne_zuordnung" and h.z.wartet_daten is None
    h = Haus(konfig=False)
    h.auflegen(UID_NACHT)
    out = h.sende(ev.KonfigGeladen(mk_konfig({UID_NACHT: ev.Zuordnung("aktion", aktion="gute_nacht")})))
    assert h.z.wartet_daten is None and still(h) is None  # Aktion: wie heute, kein Stillsein


def test_d2_konfig_und_bibliothek_da_entscheidet():
    h = Haus(konfig=False)
    h.auflegen(UID_S1)
    out = h.sende(ev.KonfigGeladen(mk_konfig()))
    assert [a.serie_id for a in starts(out)] == ["s1"] and h.z.wartet_daten is None
    h = Haus(bib=False)
    h.auflegen(UID_S1)
    out = h.bib(S1, S2, S3)
    assert [a.serie_id for a in starts(out)] == ["s1"] and h.z.wartet_daten is None


def test_d3_nach_15_s_ohne_konfiguration_wartet_weiter_ein_protokolleintrag():
    h = Haus(konfig=False)
    h.auflegen(UID_S1)
    assert h.takt(session.DATEN_WARTEN_S - 1.0) == []
    assert h.takt(60.0) == []
    assert h.z.wartet_daten is not None and (h.modus, still(h)) == ("pausiert", None)
    assert len([p for p in prot(h, "wartet_daten") if p.ergebnis == "abgelaufen"]) == 1  # nur einmal


def test_d4_nach_15_s_ohne_bibliothek_gilt_das_ziel_als_fehlend():
    h = Haus(bib=False)
    h.auflegen(UID_S1)
    assert h.takt(session.DATEN_WARTEN_S - 1.0) == []
    h.takt(2.0)
    assert h.z.wartet_daten is None and h.z.medien_ziel == ev.Ziel("s1")  # A8: Warten am Anfang mit Antwortfrist
    out = h.rueckfall()
    assert toene(out) == ["fehlt"] and still(h) == "fehlt"


def test_d5_abheben_loescht_wartet_daten():
    h = Haus(konfig=False)
    h.auflegen(UID_S1)
    assert h.sende(ev.Abgehoben(1, "v1")) == []
    assert h.z.wartet_daten is None and h.z.figur is None and h.modus == "pausiert"


def test_d6_stumm_und_lernen_aendern_nichts_entschieden_wird_mit_dem_dann_gueltigen_stand():
    h = Haus(konfig=False)
    h.auflegen(UID_S1)
    assert h.sende(ev.StummBeginnt()) == [] and h.z.wartet_daten is not None
    assert h.sende(ev.LernenGeaendert(True)) == [] and h.z.wartet_daten is not None
    h.sende(ev.LernenGeaendert(False))
    out = h.sende(ev.KonfigGeladen(mk_konfig()))
    assert starts(out) == [] and h.modus == "gehalten" and (h.z.serie_id, h.z.datei) == ("s1", "a.mp3")  # unter „stumm“: still mit Ziel


def test_d6_lernen_an_waehrend_daten_fehlen_wird_zum_lernwarten():
    """CB3: Ist der Lernmodus beim Ende des Wartens auf Daten an, gilt die Reihenfolge des Auflegens: Lernwarten, nichts spielt."""
    h = Haus(konfig=False)
    h.auflegen(UID_S1)
    h.sende(ev.LernenGeaendert(True))
    out = h.sende(ev.KonfigGeladen(mk_konfig()))
    assert starts(out) == [] and toene(out) == [] and h.z.lern_wartet_bis is not None and h.z.wartet_daten is None and still(h) is None
    h = Haus(konfig=False)
    h.auflegen(UID_UNBEKANNT)
    h.sende(ev.LernenGeaendert(True))
    out = h.sende(ev.KonfigGeladen(mk_konfig()))
    assert melden(out) == [ev.Melden("unbekannt", UID_UNBEKANNT, None)] and toene(out) == [] and h.z.lern_wartet_bis is not None
    h = Haus(bib=False)  # D2/D4: auch nach dem Warten auf die Bibliothek
    h.auflegen(UID_S1)
    h.sende(ev.LernenGeaendert(True))
    assert starts(h.bib(*SERIEN)) == [] and h.z.lern_wartet_bis is not None
    h = Haus(bib=False)
    h.auflegen(UID_S1)
    h.sende(ev.LernenGeaendert(True))
    assert starts(h.takt(session.DATEN_WARTEN_S + 1.0)) == [] and h.z.lern_wartet_bis is not None


# --------------------------------------------------------------------------
# Warten am Anfang (W1 bis W13)
# --------------------------------------------------------------------------


def test_w1_holen_laeuft_ton_holen_und_komet_auch_aus_still():
    h = Haus()
    h.auflegen(UID_NEU)
    out = h.sende(ev.ZielHolen("neu", None, "laeuft"))
    assert toene(out) == ["holen"] and session.wartet_medien(h.z) and h.z.holen_seit is not None
    h = still_haus("fehlt")
    out = h.sende(ev.ZielHolen("neu", None, "laeuft"))  # S5: aus dem Stillsein
    assert toene(out) == ["holen"] and session.wartet_medien(h.z) and not h.z.aus_still  # Ü3-B10: der Ton kommt beim Beginn des Holens, einmal


def test_w2_antwortfrist_nur_lesezeichen_ohne_holen_ueberspringt_nicht():
    # Lücke ohne Netz 4.4: ohne Holen gibt es keine Antwortfrist mit Überspringen mehr; nach der stillen Frist wartet die Box still am Zeiger (f2)
    h = Haus(serien=(S1, LK), zeiger_liste=(zeiger("lk", "f2", 1, 0.0, 1),))
    h.auflegen(UID_LK)
    assert h.takt(N - 0.5) == []
    out = h.takt(1.0)
    assert toene(out) == ["luecke"] and not starts(out) and h.modus == "beendet" and (h.z.datei, h.z.luecke_still) == ("f2", True)


def test_w3_antwortfrist_sonst_stillsein_fehlt_mit_ton():
    h = Haus()
    h.auflegen(UID_NEU)
    h.sende(ev.ZielHolen("neu", None, "vorgemerkt"))  # holen löschen: nie ``laeuft`` gesehen
    out = h.takt(session.MEDIEN_VORGEMERKT_FRIST_S + 0.5)
    assert out == [ev.TonSpielen("fehlt")] and (h.modus, still(h)) == ("pausiert", "fehlt")
    assert h.z.holen is None and h.z.medien_ziel is None


def test_w4_bibliothek_ziel_spielbar_spielt_aus_still_mit_ton_holen():
    h = Haus()
    h.auflegen(UID_NEU)
    assert h.bib(S1, S2, S3, NEU) == [abspielen("neu", "neu", "n1", 0.0, "v1")]  # aus dem Warten: ohne Ton
    h = still_haus("fehlt")
    assert toene(h.sende(ev.ZielHolen("neu", None, "laeuft"))) == ["holen"]
    out = h.bib(S1, S2, S3, NEU)
    assert out == [abspielen("neu", "neu", "n1", 0.0, "v1")] and h.modus == "spielt"  # Ü3-B10: der Ton kam schon beim Beginn des Holens


def test_w5_art_wechselt_zu_nur_lesezeichen_k3_seit_nur_beim_ersten_wechsel():
    h = Haus(zeiger_liste=(zeiger("lk", "f2", 1, 0.0, 1),))
    h.auflegen(UID_LK)  # Serie fehlt noch
    h.sende(ev.ZielHolen("lk", None, "laeuft"))
    assert h.z.medien_art == "serie_fehlt" and h.z.k3_seit is None
    h.bib(S1, S2, S3, LK)
    assert h.z.medien_art == "nur_lesezeichen" and h.z.k3_seit is not None
    erst = h.z.k3_seit
    h.takt(30.0)
    h.bib(S1, S2, S3, LK)
    assert h.z.k3_seit == erst  # nur beim ersten Wechsel


def test_w6_wiedereintritt_mit_holen_ueberspringt_nach_zwei_minuten_nicht():
    # Lücke ohne Netz 4.4 (CB-1): früher sprang K3 nach 2 min auf die nächste vorhandene Folge; jetzt bleibt die Box am Zeiger, solange geholt wird
    h = Haus(serien=(S1, LK), zeiger_liste=(zeiger("lk", "f2", 1, 0.0, 1),))
    h.sende(ev.ZielHolen("lk", None, "laeuft"))
    h.auflegen(UID_LK)
    assert h.modus == "beendet" and (session.wartet_medien(h.z) or h.z.leise_luecke)
    h.takt(W + 60.0, schritt=5.0)  # das Holen dauert länger als 2 min
    assert not starts_aus(h) and h.modus == "beendet" and (h.z.datei, h.z.index) == ("f2", 1) and h.z.medien_ziel == ev.Ziel("lk")
    assert not [x for x in h.alle if isinstance(x, ev.ZeigerSpeichern)]  # das Lesezeichen bleibt, es wird nichts gespeichert


def starts_aus(h):
    return [x for x in h.alle if isinstance(x, ev.Abspielen)]


def test_w7_holen_ende_nur_lesezeichen_kommt_nie_naechste_vorhandene_folge_sonst_warten():
    h = Haus(serien=(S1, LK), zeiger_liste=(zeiger("lk", "f2", 1, 0.0, 1),))
    h.sende(ev.ZielHolen("lk", None, "laeuft"))
    h.auflegen(UID_LK)
    out = h.sende(ev.ZielHolen("lk", None, "ende", "offline"))  # später: still weiter (Lücke ohne Netz 4.3)
    assert not starts(out) and h.modus == "beendet" and h.z.luecke_still
    h.sende(ev.ZielHolen("lk", None, "laeuft"))  # der nächste Lauf
    out = h.sende(ev.ZielHolen("lk", None, "ende", "nicht_auf_nas"))  # kommt nie: Ende des Wartens wie heute (Folgenende), der Hauptknopf spielt f3
    assert not starts(out) and (h.modus, h.z.datei, h.z.medien_ziel) == ("beendet", "f3", None)
    assert [(a.serie_id, a.datei) for a in starts(h.sende(ev.Hauptknopf("kurz")))] == [("lk", "f3")]
    h = Haus(serien=(S1, LK), zeiger_liste=(zeiger("lk", "f2", 1, 0.0, 1),))
    h.auflegen(UID_LK)
    h.sende(ev.ZielHolen("lk", None, "ende", "nicht_eingerichtet"))  # CB-6: ohne [sync] kommt nie etwas: das Warten endet wie heute
    assert (h.modus, h.z.datei, h.z.medien_ziel, h.z.luecke_still) == ("beendet", "f3", None, False)


def test_w8_holen_ende_nichts_spielbar_stillsein_fehlt():
    h = Haus()
    h.auflegen(UID_NEU)
    h.sende(ev.ZielHolen("neu", None, "laeuft"))
    out = h.sende(ev.ZielHolen("neu", None, "ende", "nicht_in_auswahl"))
    assert out == [ev.TonSpielen("fehlt")] and still(h) == "fehlt" and h.z.holen is None
    (p,) = prot(h, "still")
    assert dict(p.daten)["ende_grund"] == "nicht_in_auswahl"
    h = Haus(zeiger_liste=(zeiger("neu", "n2", 1, 0.0, 1),))  # Folgen-Tobie: Folge fehlt
    h.auflegen(UID_FOLGE_FEHLT)
    out = h.sende(ev.ZielHolen("s1", "gibt-es-nicht.mp3", "ende", "offline"))
    assert toene(out) == ["fehlt"] and still(h) == "fehlt"


def test_w9_netz_zehn_minuten_ohne_fortschritt_wie_holen_ende():
    h = Haus()
    h.auflegen(UID_NEU)
    h.sende(ev.ZielHolen("neu", None, "laeuft"))
    assert h.takt(NETZ - 5.0) == [] and session.wartet_medien(h.z)
    out = h.takt(10.0)
    assert out == [ev.TonSpielen("fehlt")] and still(h) == "fehlt"  # kein Fortschritt: wie ``ZielHolen(ende)`` (W8)


def test_w10_stumm_lernen_herunterfahren_dienstende_beenden_das_warten_ohne_ton():
    for e in (ev.StummBeginnt(), ev.LernenGeaendert(True), ev.HerunterfahrenAngefordert("taste"), ev.DienstEndet()):
        h = Haus()
        h.auflegen(UID_NEU)
        out = h.sende(e)
        assert toene(out) == [] and h.z.medien_ziel is None and still(h) == "fehlt", e
    h = Haus(serien=(S1, LK), zeiger_liste=(zeiger("lk", "f2", 1, 0.0, 1),))
    h.sende(ev.ZielHolen("lk", None, "laeuft"))
    h.auflegen(UID_LK)
    h.sende(ev.StummBeginnt())
    # Lücke ohne Netz 4.1: „stumm“ beendet das Warten am Zeiger (f2) ohne Ton, nie Stillsein; der Zeiger bleibt
    assert still(h) is None and (h.modus, h.z.datei, h.z.medien_ziel) == ("gehalten", "f2", None)


def test_w11_konfig_zuordnung_entfernt_unbekannt():
    h = Haus()
    h.auflegen(UID_NEU)
    out = h.sende(ev.KonfigGeladen(mk_konfig({k: v for k, v in ZUORD.items() if k != UID_NEU}, revision=9)))
    assert out == [ev.Melden("unbekannt", UID_NEU, None), ev.TonSpielen("unbekannt")]
    assert still(h) == "ohne_zuordnung" and h.z.medien_ziel is None


def test_w12_konfig_neue_zuordnung_im_warten_wie_neues_auflegen():
    h = Haus()
    h.auflegen(UID_NEU)
    out = h.konfig_neu({UID_NEU: ev.Zuordnung("serie", "s2")})
    assert [a.serie_id for a in starts(out)] == ["s2"] and h.z.medien_ziel is None and still(h) is None
    h = Haus()
    h.auflegen(UID_NEU)
    assert h.konfig_neu({UID_NEU: ev.Zuordnung("serie", "neu2")}) == [] and h.z.medien_ziel == ev.Ziel("neu2")  # anderes fehlendes Ziel: neu warten
    assert h.konfig_neu({UID_NEU: ev.Zuordnung("serie", "neu2")}, revision=10) == []  # gleiches Ziel: nichts


def test_w13_removed_knoepfe_und_vorgemerkt():
    h = Haus()
    h.auflegen(UID_NEU)
    assert h.sende(ev.Hauptknopf("kurz")) == [] and h.sende(ev.Weiter()) == [] and h.sende(ev.Zurueck()) == []
    assert h.z.medien_ziel is not None and still(h) is None
    assert h.sende(ev.ZielHolen("neu", None, "vorgemerkt")) == []
    assert h.takt(N + 1.0) == [] and h.z.medien_ziel is not None  # 30 s statt 5 s
    assert h.sende(ev.Abgehoben(1, "v1")) == [] and h.z.medien_ziel is None and h.z.figur is None  # REMOVED


# --------------------------------------------------------------------------
# Stillsein (S1 bis S18)
# --------------------------------------------------------------------------


def test_s1_ohne_zuordnung_zuordnung_kommt_startet_oder_bereitet_vor():
    h = still_haus("ohne_zuordnung")
    out = h.konfig_neu({UID_UNBEKANNT: ev.Zuordnung("serie", "s2")})
    assert [a.serie_id for a in starts(out)] == ["s2"] and still(h) is None
    h = still_haus("ohne_zuordnung")
    h.sende(ev.StummBeginnt())
    assert starts(h.konfig_neu({UID_UNBEKANNT: ev.Zuordnung("serie", "s2")})) == []
    assert (h.modus, h.z.serie_id) == ("gehalten", "s2")  # still mit Ziel, nie ein Start unter „stumm“
    h = still_haus("ohne_zuordnung")
    out = h.konfig_neu({UID_UNBEKANNT: ev.Zuordnung("serie", "neu")})
    assert still(h) is None and h.z.medien_ziel == ev.Ziel("neu") and toene(out) == []  # Ziel fehlt: Warten (A8), ``still_angesagt`` bleibt
    assert h.z.still_angesagt


def test_s2_konfig_ohne_aenderung_nichts():
    for grund in ("fehlt", "ohne_zuordnung", "gesperrt"):
        h = still_haus(grund)
        assert h.konfig_neu(revision=11) == [] and still(h) == grund


def test_s3_fehlt_zuordnung_zeigt_anders():
    h = still_haus("fehlt")
    out = h.konfig_neu({UID_NEU: ev.Zuordnung("serie", "s1")})
    assert [a.serie_id for a in starts(out)] == ["s1"] and still(h) is None


def test_s4_fehlt_zuordnung_entfernt():
    h = still_haus("fehlt")
    out = h.sende(ev.KonfigGeladen(mk_konfig({k: v for k, v in ZUORD.items() if k != UID_NEU}, revision=9)))
    assert melden(out) == [ev.Melden("unbekannt", UID_NEU, None)] and toene(out) == ["unbekannt"]
    assert still(h) == "ohne_zuordnung"
    h = Haus(neustart_uid=UID_NEU)
    h.auflegen(UID_NEU)
    out = h.sende(ev.KonfigGeladen(mk_konfig({k: v for k, v in ZUORD.items() if k != UID_NEU}, revision=9)))
    assert melden(out) == [ev.Melden("unbekannt", UID_NEU, None)] and toene(out) == []  # Ton nur bei ``selbststart_erlaubt``


def test_s5_holen_laeuft_erlaubt_aus_still_komet_und_ton_holen():
    h = still_haus("fehlt")
    out = h.sende(ev.ZielHolen("neu", None, "laeuft"))
    assert out == [ev.TonSpielen("holen")] and not h.z.aus_still and session.wartet_medien(h.z) and still(h) is None  # Ü3-B10
    h = still_haus("fehlt")
    out = h.sende(ev.ZielHolen("neu", None, "laeuft"))
    assert starts(out) == []
    # schon spielbar (die Bibliothek kam vor dem ``laeuft``): sofort W4
    h = still_haus("fehlt")
    h.z = replace(h.z, serien=(S1, S2, S3, NEU))
    out = h.sende(ev.ZielHolen("neu", None, "laeuft"))
    assert out == [ev.TonSpielen("holen"), abspielen("neu", "neu", "n1", 0.0, "v1")]


def test_s6_holen_laeuft_nicht_erlaubt_nur_merken():
    h = Haus(neustart_uid=UID_NEU)
    h.auflegen(UID_NEU)
    out = h.sende(ev.ZielHolen("neu", None, "laeuft"))
    assert out == [] and still(h) == "fehlt" and h.z.holen is not None and not session.wartet_medien(h.z)


def test_s7_holen_ende_loescht_holen():
    h = Haus(neustart_uid=UID_NEU)
    h.auflegen(UID_NEU)
    h.sende(ev.ZielHolen("neu", None, "laeuft"))
    assert h.sende(ev.ZielHolen("neu", None, "ende", "offline")) == [] and h.z.holen is None and still(h) == "fehlt"


def test_s8_anderes_ziel_und_vorgemerkt_nichts():
    h = still_haus("fehlt")
    assert h.sende(ev.ZielHolen("anderes", None, "laeuft")) == []
    assert h.sende(ev.ZielHolen("neu", None, "vorgemerkt")) == []
    assert still(h) == "fehlt" and not session.wartet_medien(h.z)


def test_s9_bibliothek_ziel_spielbar_erlaubt_ton_holen_und_start():
    h = still_haus("fehlt")
    assert h.bib(S1, S2, S3, NEU) == [ev.TonSpielen("holen"), abspielen("neu", "neu", "n1", 0.0, "v1")]
    assert h.modus == "spielt" and still(h) is None


def test_b10_ton_holen_genau_einmal_je_warten_aus_still():
    # (a) Stillsein ``fehlt``, Ziel-Phase beginnt: Ton und Komet jetzt; der Start danach ohne Ton
    h = still_haus("fehlt")
    assert toene(h.sende(ev.ZielHolen("neu", None, "laeuft"))) == ["holen"] and session.wartet_medien(h.z)
    out = h.bib(S1, S2, S3, NEU)
    assert toene(out) == [] and starts(out) == [abspielen("neu", "neu", "n1", 0.0, "v1")]
    # ein zweites ``laeuft`` desselben Ziels (Fortschritt) spielt innerhalb von 10 s keinen weiteren Ton (Grenze bleibt)
    h = still_haus("fehlt")
    h.sende(ev.ZielHolen("neu", None, "laeuft"))
    assert toene(h.sende(ev.ZielHolen("neu", None, "laeuft"), dt=2.0)) == []
    # (b) Serie kommt mit einem normalen Lauf (keine Ziel-Phase): Selbststart mit Ton ``holen`` beim Start
    h = still_haus("fehlt")
    assert toene(h.bib(S1, S2, S3, NEU)) == ["holen"] and h.modus == "spielt"
    # (b2) Serie da, nur Lesezeichen fehlt (K3), kein ``laeuft``: der Ton kommt beim Start nach den 2 Minuten
    h = still_haus("fehlt", zeiger_liste=(zeiger("lk", "f2", 1, 0.0, 1),), zuordnungen={UID_NEU: ev.Zuordnung("serie", "lk")})
    assert toene(h.bib(S1, S2, S3, LK)) == [] and h.z.aus_still
    out = h.takt(W + 1.0)
    assert toene(out) == ["holen"] and h.modus == "spielt"
    # (c) Stillsein ``ohne_zuordnung``, Zuordnung kommt, Ziel fehlt: Warten; der Ton kommt bei ``laeuft``, nicht beim Start
    h = still_haus("ohne_zuordnung")
    assert toene(h.konfig_neu({UID_UNBEKANNT: ev.Zuordnung("serie", "neu")})) == []
    assert toene(h.sende(ev.ZielHolen("neu", None, "laeuft"))) == ["holen"]
    out = h.bib(S1, S2, S3, NEU)
    assert toene(out) == [] and starts(out) == [abspielen("neu", "neu", "n1", 0.0, "v1")]
    # (d) unter „stumm“ wie bisher: das Warten endet, still vorbereitet, kein Ton, kein Start
    h = still_haus("fehlt")
    h.sende(ev.StummBeginnt())
    assert toene(h.sende(ev.ZielHolen("neu", None, "laeuft"))) == [] and not session.wartet_medien(h.z)
    out = h.bib(S1, S2, S3, NEU)
    assert toene(out) == [] and starts(out) == [] and h.modus == "gehalten"


def test_s10_bibliothek_ziel_spielbar_nicht_erlaubt_still_vorbereiten():
    h = Haus(neustart_uid=UID_NEU)
    h.auflegen(UID_NEU)
    assert h.bib(S1, S2, S3, NEU) == []
    assert (h.modus, h.z.serie_id) == ("pausiert", "neu") and still(h) is None
    assert h.sende(ev.Hauptknopf("kurz")) == [abspielen("neu", "neu", "n1", 0.0, "v1")]  # der nächste Hauptknopf spielt


def test_s11_serie_da_nur_lesezeichen_fehlt_wie_a8():
    h = still_haus("fehlt", zeiger_liste=(zeiger("lk", "f2", 1, 0.0, 1),), zuordnungen={UID_NEU: ev.Zuordnung("serie", "lk")})
    out = h.bib(S1, S2, S3, LK)
    assert starts(out) == [] and still(h) is None and h.z.medien_art == "nur_lesezeichen" and h.z.k3_seit is not None and h.z.aus_still


def test_s12_hauptknopf_loescht_kein_selbststart_und_wiederholt_die_ansage():
    h = Haus(neustart_uid=UID_NEU)
    h.auflegen(UID_NEU)
    assert h.z.kein_selbststart
    out = h.sende(ev.Hauptknopf("kurz"), dt=11.0)
    assert not h.z.kein_selbststart and toene(out) == ["fehlt"]
    assert bedarf(h)[-1].ziel == ev.Ziel("neu", None, None, None, 0)  # bei ``fehlt`` zusätzlich der Bedarf mit Ziel
    assert h.sende(ev.Hauptknopf("kurz"), dt=2.0) == []  # höchstens alle 10 s
    h = still_haus("ohne_zuordnung")
    assert toene(h.sende(ev.Hauptknopf("kurz"), dt=11.0)) == ["unbekannt"] and not melden(h.sende(ev.Hauptknopf("kurz"), dt=11.0))
    h = still_haus("fehlt")
    h.sende(ev.StummBeginnt())
    out = h.sende(ev.Hauptknopf("kurz"), dt=11.0)
    assert toene(out) == ["hinweis"] and bedarf(h)[-1].ziel is None  # unter „stumm“ Hinweiston und Bedarf ohne Ziel


def test_s13_tasten_und_player_ereignisse_im_stillsein_nichts():
    h = still_haus("ohne_zuordnung")
    lern = still_haus("fehlt")
    lern.sende(ev.LernenGeaendert(True))
    assert lern.sende(ev.Hauptknopf("kurz"), dt=11.0) == []  # Lernmodus: nichts
    for e in (ev.Weiter(), ev.Zurueck(), ev.FolgeZuEnde("s1", "a.mp3"), ev.TrackWechsel("s1", "a.mp3", 1), ev.PlayerFehler("s1", "a.mp3", "datei_fehlt", "x")):
        assert h.sende(e) == [], e
        assert (h.modus, still(h)) == ("pausiert", "ohne_zuordnung")


def test_s14_stumm_beginnt_gehalten():
    h = still_haus("fehlt")
    assert h.sende(ev.StummBeginnt()) == []
    assert (h.modus, still(h), h.z.still_ziel) == ("gehalten", "fehlt", ev.Ziel("neu"))


def test_s15_stumm_endet_und_lernen_aus():
    h = still_haus("fehlt")
    h.sende(ev.StummBeginnt())
    h.bib(S1, S2, S3, NEU)  # Ziel kommt unter „stumm“: still vorbereitet
    assert h.modus == "gehalten" and h.z.serie_id == "neu"
    assert h.sende(ev.StummEndet()) == [] and h.modus == "pausiert" and h.z.serie_id == "neu"  # kein Selbststart
    h = still_haus("fehlt")
    h.sende(ev.LernenGeaendert(True))
    assert h.sende(ev.LernenGeaendert(False)) == [] and still(h) == "fehlt"
    h = Haus()
    h.auflegen(UID_NEU)
    h.sende(ev.StummBeginnt())
    h.sende(ev.ZielHolen("neu", None, "laeuft"))
    out = h.sende(ev.StummEndet())
    assert h.z.medien_ziel == ev.Ziel("neu") and not h.z.aus_still and still(h) is None  # Ziel-Phase läuft für ``still_ziel``: wie S5, das Warten kommt aus dem Stillsein
    assert toene(out) == ["holen"]  # Ü3-B10: der Ton beim Beginn des Holens


def test_s16_lernen_an_nichts():
    h = still_haus("fehlt")
    assert h.sende(ev.LernenGeaendert(True)) == [] and still(h) == "fehlt" and h.modus == "pausiert"


def test_s17_removed_loescht_alles():
    h = still_haus("fehlt")
    h.sende(ev.ZielHolen("neu", None, "laeuft"))
    assert h.sende(ev.Abgehoben(1, "v1")) == []
    assert (still(h), h.z.still_ziel, h.z.still_angesagt, h.z.kein_selbststart, h.z.figur, h.modus) == (None, None, False, False, None, "pausiert")


def test_s18_zuordnung_entfernt_bei_spielendem_hoerspiel_unveraendert():
    h = Haus()
    h.auflegen(UID_S1)
    h.position()
    out = h.sende(ev.KonfigGeladen(mk_konfig({k: v for k, v in ZUORD.items() if k != UID_S1}, revision=9)))
    assert h.modus == "spielt" and still(h) is None and not toene(out)


# --------------------------------------------------------------------------
# Neustart-Schutz (P10), S4 und K3 nie Stillsein, Ton ``fehlt`` einmal
# --------------------------------------------------------------------------


def test_neustart_tobie_vom_dienst_neustart_sagt_nichts_an_und_startet_nichts():
    h = Haus(neustart_uid=UID_UNBEKANNT)
    out = h.auflegen(UID_UNBEKANNT)
    assert toene(out) == [] and melden(out) == [ev.Melden("unbekannt", UID_UNBEKANNT, None)]  # melden ja (Entscheidung G), Ton nein
    assert h.z.kein_selbststart and still(h) == "ohne_zuordnung"
    h = Haus(neustart_uid=UID_S1)
    assert h.auflegen(UID_S1) == [] and (h.modus, h.z.serie_id) == ("pausiert", "s1")  # Tobie vom Neustart: still mit Ziel


def test_neustart_konfig_zehn_sekunden_spaeter_startet_nicht_von_selbst():
    h = Haus(neustart_uid=UID_UNBEKANNT)
    h.auflegen(UID_UNBEKANNT)
    h.takt(10.0)
    out = h.konfig_neu({UID_UNBEKANNT: ev.Zuordnung("serie", "s2")})
    assert starts(out) == [] and toene(out) == [] and (h.modus, h.z.serie_id) == ("pausiert", "s2")
    assert h.sende(ev.Hauptknopf("kurz")) == [abspielen("s2", "s2", "x.mp3", 0.0, "v1")]


def test_neustart_zuordnung_kommt_waehrend_der_tobie_liegt_wartet_daten():
    h = Haus(konfig=False, neustart_uid=UID_S1)
    h.auflegen(UID_S1)
    assert h.z.wartet_daten is not None
    out = h.sende(ev.KonfigGeladen(mk_konfig()), dt=10.0)
    assert starts(out) == [] and (h.modus, h.z.serie_id, h.z.kein_selbststart) == ("pausiert", "s1", True)


def test_start_durch_strom_sagt_nicht_an_und_startet_nicht():
    """Das Dock startet die Box mit einem liegenden Tobie (HW8): wie nach dem Dienst-Neustart ``kein_selbststart`` (OÜ-P10)."""
    for uid, grund in ((UID_UNBEKANNT, "ohne_zuordnung"), (UID_NEU, "fehlt")):
        h = Haus()
        h.sende(ev.Bereit(fruehton=True))
        h.sende(ev.LaderGeaendert(True))
        out = h.auflegen(uid)
        assert toene(out) == [] and starts(out) == [] and h.z.kein_selbststart and still(h) == grund
    h = Haus()
    h.sende(ev.Bereit(fruehton=True))
    h.sende(ev.LaderGeaendert(True))
    assert h.auflegen(UID_S1) == [] and (h.modus, h.z.serie_id) == ("pausiert", "s1")  # bekannter Tobie: still mit Ziel
    assert h.sende(ev.Hauptknopf("kurz")) == [abspielen("s1", "s1", "a.mp3", 0.0, "v1")]


def test_hauptknopf_nach_neustart_loescht_kein_selbststart():
    h = Haus(neustart_uid=UID_NEU)
    h.auflegen(UID_NEU)
    h.sende(ev.Hauptknopf("kurz"), dt=11.0)
    assert not h.z.kein_selbststart
    assert h.bib(S1, S2, S3, NEU) == [ev.TonSpielen("holen"), abspielen("neu", "neu", "n1", 0.0, "v1")]  # jetzt von selbst


def test_s4_warten_am_ende_nie_stillsein():
    h = Haus(serien=(S1, LK))
    h.sende(ev.ZielHolen("lk", None, "laeuft"))
    h.auflegen(UID_LK)
    h.sende(ev.FolgeZuEnde("lk", "f1", gen=h.z.gen))
    assert h.modus == "beendet" and h.z.medien_ziel is not None
    for e in (ev.ZielHolen("lk", None, "ende", "offline"),):
        h.sende(e)
        assert still(h) is None
    h.takt(NETZ + 5.0)
    assert still(h) is None


def test_k3_ohne_selbststart_nie_stillsein():
    zl = (zeiger("lk", "f2", 1, 0.0, 1),)
    for neustart, stumm in ((UID_LK, False), (None, True)):
        h = Haus(serien=(S1, LK), zeiger_liste=zl, neustart_uid=neustart)
        if stumm:
            h.sende(ev.StummBeginnt())
        h.auflegen(UID_LK)
        h.takt(NETZ + 5.0)
        h.sende(ev.ZielHolen("lk", None, "ende", "offline"))
        assert still(h) is None and h.z.serie_id == "lk"


def test_ton_fehlt_nur_einmal_je_auflegen():
    h = Haus()
    gesamt: list = []
    gesamt += h.auflegen(UID_NEU)
    gesamt += h.rueckfall()
    gesamt += h.bib(S1, S2, S3)  # mehrere ``BibliothekGeladen``
    gesamt += h.bib(S1, S2, S3)
    gesamt += h.sende(ev.ZielHolen("neu", None, "laeuft"))
    gesamt += h.sende(ev.ZielHolen("neu", None, "ende", "offline"))  # zweiter gescheiterter Lauf
    gesamt += h.sende(ev.ZielHolen("neu", None, "laeuft"))
    gesamt += h.sende(ev.ZielHolen("neu", None, "ende", "offline"))
    gesamt += h.sende(ev.Weiter())
    assert toene(gesamt).count("fehlt") == 1
    # ein neues Auflegen sagt wieder an
    h.sende(ev.Abgehoben(1, "v1"))
    h.auflegen(UID_NEU, "v2")
    assert toene(h.rueckfall()) == ["fehlt"]


def test_konfig_zuerst_ohne_zuordnung_sagt_sofort_an():
    h = Haus(konfig=False)
    h.auflegen(UID_UNBEKANNT)
    out = h.sende(ev.KonfigGeladen(mk_konfig({})))
    assert toene(out) == ["unbekannt"]  # sofort, nicht erst nach 15 s


# --------------------------------------------------------------------------
# Invariante über Zufallsfolgen
# --------------------------------------------------------------------------

_EREIGNISSE = (
    lambda h, r: ev.Aufgelegt(r.choice([UID_S1, UID_NEU, UID_UNBEKANNT, UID_LK, UID_FOLGE_FEHLT, UID_NACHT]), "ntag", False, 0, f"v{r.randint(1, 9)}"),
    lambda h, r: ev.Gesperrt(0, f"v{r.randint(1, 9)}"),
    lambda h, r: ev.Abgehoben(1, "v1"),
    lambda h, r: ev.Hauptknopf("kurz"),
    lambda h, r: ev.Weiter(),
    lambda h, r: ev.Zurueck(),
    lambda h, r: ev.StummBeginnt(),
    lambda h, r: ev.StummEndet(),
    lambda h, r: ev.LernenGeaendert(r.random() < 0.3),
    lambda h, r: ev.Takt(),
    lambda h, r: ev.ZielHolen(r.choice(["neu", "lk", "s1"]), None, r.choice(["laeuft", "ende", "vorgemerkt"]), r.choice([None, "offline"])),
    lambda h, r: ev.BibliothekGeladen(r.choice([SERIEN, (*SERIEN, NEU), (*SERIEN, LK), (*SERIEN, LK_VOLL, NEU)])),
    lambda h, r: ev.KonfigGeladen(mk_konfig({**ZUORD, **r.choice([{}, {UID_NEU: ev.Zuordnung("serie", "s2")}])}, revision=r.randint(2, 99))),
    lambda h, r: ev.FolgeZuEnde("s1", "a.mp3"),
    lambda h, r: ev.PlayerFehler("s1", "a.mp3", "datei_fehlt", "x"),
)


@pytest.mark.parametrize("seed", range(12))
def test_invariante_stillsein_und_warten_sind_nie_zusammen_mit_spielen(seed):
    """Vor jedem Ereignis geprüft: Stillsein nie mit Wiedergabe, nie zusammen mit Warten; ein Start nur aus erlaubtem Zustand."""
    r = random.Random(seed)
    h = Haus(zeiger_liste=(zeiger("lk", "f2", 1, 0.0, 1),))
    for _ in range(400):
        z = h.z
        if z.still_grund is not None:
            assert z.modus in ("pausiert", "gehalten"), z.modus
            assert z.medien_ziel is None and z.wartet_daten is None and z.lern_wartet_bis is None
            assert z.figur is not None
        if z.medien_ziel is not None:
            assert z.still_grund is None
        if z.wartet_daten is not None:
            assert z.modus == "pausiert" and z.still_grund is None and z.medien_ziel is None
        e = r.choice(_EREIGNISSE)(h, r)
        vorher = h.z
        out = h.sende(e, dt=r.choice([0.0, 0.1, 1.0, 6.0, 12.0, 130.0]))
        if starts(out) and isinstance(e, ev.Takt | ev.KonfigGeladen | ev.BibliothekGeladen | ev.ZielHolen):
            # Ein Start ohne Tastendruck nur, wenn der Selbststart erlaubt ist und der Tobie wirklich liegt
            # (das Ende des Lernwartens ist ein gewöhnliches Auflegen, A11; im Harnisch bleibt ``lernt`` dann gesetzt, der Kern setzt es zurück)
            assert (vorher.figur is not None and (session.selbststart_erlaubt(vorher) or vorher.lern_wartet_bis is not None)) or vorher.modus in ("spielt", "beendet", "gehalten")
        if h.z.still_grund is not None:
            assert not starts(out) or isinstance(e, ev.Hauptknopf)


# --------------------------------------------------------------------------
# P7: alte Überraschungs-Serie, Suche
# --------------------------------------------------------------------------

REPO = Path(__file__).resolve().parents[3]


def _code_treffer(text: str, muster: str) -> list[str]:
    """Namen und Zeichenketten im Code, die ``muster`` enthalten; Kommentare und Docstrings zählen nicht."""
    baum = ast.parse(text)
    doc = {id(n.value) for n in ast.walk(baum) if isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant)}
    treffer = []
    for n in ast.walk(baum):
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in doc and re.search(muster, n.value, re.I):
            treffer.append(n.value)
        elif isinstance(n, ast.Name | ast.Attribute | ast.arg | ast.FunctionDef | ast.ClassDef | ast.keyword):
            name = getattr(n, "id", None) or getattr(n, "attr", None) or getattr(n, "arg", None) or getattr(n, "name", None)
            if isinstance(name, str) and re.search(muster, name, re.I):
                treffer.append(name)
    return treffer


def test_suche_ueberraschung_in_box_src_nur_an_den_p7_stellen():
    """Design 7.1 (P7): ``ueberraschung`` kommt im Code von ``box/src`` nur noch in ``library.py`` (alte Serien wie ``normal`` lesen) und ``events.py``
    (der Typ ``Serie.typ``) vor. Kommentare und Docstrings, die die Änderung erklären, zählen nicht."""
    treffer = {}
    for p in (REPO / "box" / "src").rglob("*.py"):
        t = _code_treffer(p.read_text(encoding="utf-8"), "ueberraschung")
        if t:
            treffer[p.name] = t
    assert set(treffer) <= {"library.py", "events.py"}, treffer


def test_suche_grund_immer_nur_in_auswahl():
    for p in (REPO / "box" / "src").rglob("*.py"):
        if p.name == "auswahl.py":
            continue
        for z in p.read_text(encoding="utf-8").splitlines():
            assert '"immer"' not in z, (p.name, z)


# --------------------------------------------------------------------------
# Ring und Meldung (Ü4)
# --------------------------------------------------------------------------


def _melden(**kw):
    felder = dict(sitzung="pausiert", strom="aktiv", serie_id=None, lernmodus=False, ruhe="normal", gute_nacht="aus", figur_liegt=True, still="fehlt")
    felder.update(kw)
    return ev.ZustandMelden(**felder)


def _logik(**kw):
    lg = led.LedLogik()
    lg.beobachte(_melden(**kw), 0.0)
    return lg


def test_ring_still_blau_pulsiert_langsam():
    lg = _logik()
    r = lg.ring(1.0)
    assert r.zustand == led.STILL == "still"
    assert all(c == led.BLAU for c in r.leds)  # alle LEDs blau
    hell = {round(lg.ring(t / 10).helligkeit, 2) for t in range(0, 80)}
    assert len(hell) > 5 and min(hell) >= led.STILL_HELL_MIN - 0.01 and max(hell) <= led.STILL_HELL_MAX + 0.01
    assert led.STILL_ATMEN_S >= 3.0  # langsamer als das Atmen bei „läuft“


def test_ring_still_gedaempft_in_leiser_und_gute_nacht():
    normal = max(_logik().ring(t / 10).helligkeit for t in range(80))
    leiser = max(_logik(ruhe="leiser").ring(t / 10).helligkeit for t in range(80))
    nacht = max(_logik(gute_nacht="laeuft").ring(t / 10).helligkeit for t in range(80))
    assert leiser < normal and nacht < normal


def test_ring_still_vorrang():
    assert _logik(sitzung="pausiert").zustand(1.0) == led.STILL  # vor Pause
    assert _logik(sitzung="gehalten", gute_nacht="laeuft").zustand(1.0) == led.STILL
    assert _logik(wartet_medien=True, still=None).zustand(1.0) == led.LAEDT  # Warten zeigt den Kometen, nie zusammen mit Stillsein
    assert _logik(wartet_medien=True).zustand(1.0) == led.LAEDT  # ``laedt`` vor ``still`` (Ziel-Phase aus dem Stillsein)
    assert _logik(lernmodus=True).zustand(1.0) == led.LERNEN
    assert _logik(sitzung="unbekannt").zustand(1.0) == led.LESER_UNTERBROCHEN


def test_ring_still_nicht_unter_stumm_und_im_leerlauf_mit_liegendem_tobie():
    lg = _logik(ruhe="stumm", sitzung="gehalten")
    assert lg.zustand(60.0) == led.AUS  # unter „stumm“ kein Pulsieren
    assert _logik(strom="leerlauf", sitzung="leer").zustand(1.0) == led.STILL  # Leerlauf mit liegendem Tobie
    assert _logik(figur_liegt=False).zustand(1.0) != led.STILL  # ohne liegenden Tobie kein Stillsein-Bild
    assert _logik(strom="herunterfahren").zustand(1.0) == led.AUS


def test_zustand_melden_still_nur_im_stillsein():
    h = Haus()
    assert session.still_info(h.z) == (None, None, None)
    h.auflegen(UID_NEU)
    assert session.still_info(h.z) == (None, None, None)  # Warten ist kein Stillsein
    h.rueckfall()
    assert session.still_info(h.z) == ("fehlt", "neu", None)
    h.sende(ev.Abgehoben(1, "v1"))
    assert session.still_info(h.z) == (None, None, None)
    h = Haus()
    h.auflegen(UID_UNBEKANNT)
    assert session.still_info(h.z) == ("ohne_zuordnung", None, None)
    h = Haus()
    h.sende(ev.Gesperrt(0, "v1"))
    assert session.still_info(h.z) == ("gesperrt", None, None)
    h = Haus()
    h.auflegen(UID_S1)
    assert session.still_info(h.z) == (None, None, None)


# --------------------------------------------------------------------------
# Befunde des Code-Prüfers (CB1 bis CB8)
# --------------------------------------------------------------------------

def _strom_haus(**kw):
    h = Haus(**kw)
    h.sende(ev.Bereit(fruehton=True))
    h.sende(ev.LaderGeaendert(True))
    return h


def _lern_ende_wege(h, uid):
    """Ende des Lernwartens auf drei Wegen: Frist, Ablehnung, Zuordnung (als Funktionen auf einem frischen Haus)."""
    return {
        "frist": lambda: h.takt(session.LERN_ANTWORT_FRIST_S + 0.5),
        "abgelehnt": lambda: h.sende(ev.Bestaetigt(uid, "abgelehnt", "z", "gelernt")),
        "zugeordnet": lambda: h.konfig_neu({uid: ev.Zuordnung("serie", "s2")}),
    }


@pytest.mark.parametrize("weg", ["frist", "abgelehnt", "zugeordnet"])
@pytest.mark.parametrize("start", ["neustart", "strom"])
def test_cb1_ende_des_lernwartens_behaelt_kein_selbststart(start, weg):
    """Neustart oder Start durch Strom, Lernmodus, Lernwarten endet: kein Start ohne Tastendruck (P10, A11)."""
    h = Haus(neustart_uid=UID_S1) if start == "neustart" else _strom_haus()
    h.sende(ev.LernenGeaendert(True))
    h.auflegen(UID_S1)
    assert h.z.lern_wartet_bis is not None and h.z.kein_selbststart
    h.sende(ev.LernenGeaendert(False))
    out = _lern_ende_wege(h, UID_S1)[weg]()
    assert starts(out) == [] and h.z.lern_wartet_bis is None and h.z.kein_selbststart and h.modus == "pausiert"
    assert h.sende(ev.Hauptknopf("kurz"))[0:1] != [] and h.modus == "spielt"  # erst der Hauptknopf spielt


def test_cb2_konfig_zuordnung_geaendert_startet_ohne_selbststart_nicht():
    h = Haus(neustart_uid=UID_S1)
    h.auflegen(UID_S1)
    out = h.konfig_neu({UID_S1: ev.Zuordnung("serie", "s2")})
    assert starts(out) == [] and (h.modus, h.z.serie_id, h.z.kein_selbststart) == ("pausiert", "s2", True)
    assert [(a.serie_id) for a in starts(h.sende(ev.Hauptknopf("kurz")))] == ["s2"]
    h = Haus()  # Lernmodus an, Tobie liegt pausiert mit Ziel
    h.auflegen(UID_S1)
    h.position()
    h.sende(ev.Hauptknopf("kurz"))
    assert h.modus == "pausiert"
    h.sende(ev.LernenGeaendert(True))
    out = h.konfig_neu({UID_S1: ev.Zuordnung("serie", "s2")})
    assert starts(out) == [] and h.z.serie_id == "s2"
    h = Haus()  # Gegenprobe: mit Selbststart wechselt der pausierte Tobie sofort
    h.auflegen(UID_S1)
    h.position()
    h.sende(ev.Hauptknopf("kurz"))
    out = h.konfig_neu({UID_S1: ev.Zuordnung("serie", "s2")})
    assert [(a.serie_id) for a in starts(out)] == ["s2"]


def test_cb4_hauptknopf_im_stillsein_fehlt_waehrend_das_ziel_geholt_wird_geht_ins_warten():
    h = Haus(neustart_uid=UID_NEU)
    h.auflegen(UID_NEU)
    assert still(h) == "fehlt" and h.z.kein_selbststart
    assert h.sende(ev.ZielHolen("neu", None, "laeuft")) == [] and h.z.holen is not None  # S6: nur merken
    out = h.sende(ev.Hauptknopf("kurz"), dt=11.0)
    assert toene(out) == ["holen"] and h.z.medien_ziel == ev.Ziel("neu") and not h.z.aus_still and still(h) is None and not h.z.kein_selbststart  # Ü3-B10
    h = Haus(neustart_uid=UID_NEU)  # ohne Selbststart-Erlaubnis (stumm) bleibt es bei der Ansage
    h.auflegen(UID_NEU)
    h.sende(ev.ZielHolen("neu", None, "laeuft"))
    h.sende(ev.StummBeginnt())
    out = h.sende(ev.Hauptknopf("kurz"), dt=11.0)
    assert toene(out) == ["hinweis"] and still(h) == "fehlt"


def test_cb5_hauptknopf_loescht_kein_selbststart_auch_ausserhalb_des_stillseins():
    h = Haus(neustart_uid=UID_S1)
    h.auflegen(UID_S1)
    assert h.z.kein_selbststart
    assert len(starts(h.sende(ev.Hauptknopf("kurz")))) == 1 and not h.z.kein_selbststart
    h = Haus(konfig=False, neustart_uid=UID_S1)  # Warten auf Daten: der Druck löscht nur das Feld, sonst nichts
    h.auflegen(UID_S1)
    assert h.sende(ev.Hauptknopf("kurz")) == [] and h.z.wartet_daten is not None and not h.z.kein_selbststart
    assert len(starts(h.sende(ev.KonfigGeladen(mk_konfig())))) == 1  # der Wunsch zu hören gilt


def test_cb6_ansage_per_hauptknopf_zaehlt_als_angesagt_ton_fehlt_nicht_nochmal():
    h = Haus(neustart_uid=UID_NEU)
    h.auflegen(UID_NEU)
    assert not h.z.still_angesagt
    out = h.sende(ev.Hauptknopf("kurz"), dt=11.0)
    assert toene(out) == ["fehlt"] and h.z.still_angesagt
    h.sende(ev.ZielHolen("neu", None, "laeuft"))
    assert h.z.medien_ziel is not None
    out = h.sende(ev.ZielHolen("neu", None, "ende", "offline"))
    assert toene(out) == [] and still(h) == "fehlt"  # nicht ein zweites Mal


def test_cb7_a1_gilt_auch_im_warten_am_anfang():
    h = Haus()
    h.auflegen(UID_NEU)
    assert h.z.medien_ziel is not None
    out = h.auflegen(UID_NEU, "v2")
    assert out == [] and h.z.medien_ziel is not None and h.z.figur.vorgang == "v2"
    h = still_haus("fehlt")  # angesagt, Warten aus dem Stillsein, dann dieselbe Kennung mit neuer Vorgangs-ID
    h.sende(ev.ZielHolen("neu", None, "laeuft"))
    assert h.z.medien_ziel is not None and h.z.still_angesagt
    assert h.auflegen(UID_NEU, "v2") == [] and h.z.medien_ziel is not None and h.z.still_angesagt
    out = h.sende(ev.ZielHolen("neu", None, "ende", "offline"))
    assert toene(out) == [] and still(h) == "fehlt"  # kein zweites ``fehlt``


def test_cb8_k3_warten_aus_dem_stillsein_startet_mit_ton_holen():
    h = still_haus("fehlt", zeiger_liste=(zeiger("lk", "f2", 1, 0.0, 1),), zuordnungen={UID_NEU: ev.Zuordnung("serie", "lk")})
    h.bib(S1, S2, S3, LK)
    assert h.z.medien_art == "nur_lesezeichen" and h.z.aus_still
    out = h.takt(W + 1.0)
    assert toene(out) == ["holen"] and [(a.serie_id, a.datei) for a in starts(out)] == [("lk", "f3")]
    assert out.index(ev.TonSpielen("holen")) < out.index(starts(out)[0])


NEU1 = ev.Serie("neu", "Neu", "normal", "neu", ("n1",), {"n1": ("n1",)}, soll=("n1", "n2"))


def test_netz_bezug_letzte_datei_eine_neue_datei_verschiebt_das_netz():
    h = Haus(zuordnungen={UID_NEU: ev.Zuordnung("folge", "neu", "n2")})
    h.auflegen(UID_NEU)
    h.sende(ev.ZielHolen("neu", "n2", "laeuft"))
    assert h.takt(NETZ - 30.0) == [] and session.wartet_medien(h.z)
    h.bib(S1, S2, S3, NEU1)  # eine neue Datei der Serie: der Fortschritt zählt
    assert h.z.letzte_datei is not None
    assert h.takt(NETZ - 30.0) == [] and session.wartet_medien(h.z)  # seit dem Holen längst über dem Netz, seit der Datei nicht
    out = h.takt(40.0)
    assert still(h) == "fehlt" and toene(out) == ["fehlt"]


def test_netz_holen_laeuft_schon_lange_beginnt_beim_warten_nicht_vorher():
    h = Haus()
    h.sende(ev.ZielHolen("neu", None, "laeuft"))
    h.takt(NETZ - 10.0)
    h.auflegen(UID_NEU)
    assert h.z.holen_seit is not None
    assert h.takt(NETZ - 30.0) == [] and session.wartet_medien(h.z)
    assert still(h) is None
    h.takt(40.0)
    assert still(h) == "fehlt"


def _zufalls_haus(r):
    """Zufälliger Start: Neustart-Tobie, Start durch Strom, Konfiguration oder Bibliothek zunächst fehlend."""
    h = Haus(
        neustart_uid=r.choice([None, None, UID_S1, UID_NEU, UID_UNBEKANNT, ev.NEUSTART_GESPERRT]),
        konfig=r.random() < 0.6, bib=r.random() < 0.6, zeiger_liste=(zeiger("lk", "f2", 1, 0.0, 1),),
    )
    if r.random() < 0.3:
        h.sende(ev.Bereit(fruehton=True))
        h.sende(ev.LaderGeaendert(r.random() < 0.7))
    if r.random() < 0.3:
        h.sende(ev.LernenGeaendert(True))
    return h


@pytest.mark.parametrize("seed", range(40))
def test_invariante_start_ohne_tastendruck_nur_bei_erlaubtem_selbststart_auch_nach_neustart_strom_lernmodus(seed):
    """Zufallsfolgen mit Neustart-Tobie, Start durch Strom, Lernmodus und fehlenden Daten am Anfang (CB9): ein Abspielen durch Takt, Konfiguration,
    Bibliothek, Holen oder Bestätigung gibt es nur, wenn der Tobie liegt und der Selbststart erlaubt war (oder es eine Fortsetzung ist)."""
    r = random.Random(1000 + seed)
    h = _zufalls_haus(r)
    ereignisse = (*_EREIGNISSE, lambda h, r: ev.Bestaetigt(r.choice([UID_S1, UID_NEU, UID_UNBEKANNT]), "abgelehnt", "z", "gelernt"),
                  lambda h, r: ev.LernenGeaendert(r.random() < 0.5), lambda h, r: ev.LernenGeaendert(True))
    for _ in range(300):
        e = r.choice(ereignisse)(h, r)
        vorher = h.z
        out = h.sende(e, dt=r.choice([0.0, 0.1, 1.0, 6.0, 12.0, 61.0, 130.0]))
        if starts(out) and isinstance(e, ev.Takt | ev.KonfigGeladen | ev.BibliothekGeladen | ev.ZielHolen | ev.Bestaetigt | ev.LernenGeaendert):
            fortsetzung = vorher.modus in ("spielt", "beendet")  # S4 und laufende Wiedergabe
            ende_lernwarten = vorher.lern_wartet_bis is not None and not vorher.kein_selbststart and not vorher.stumm
            assert fortsetzung or ende_lernwarten or (vorher.figur is not None and session.selbststart_erlaubt(vorher)), (seed, e, vorher.modus)
        if vorher.lern_wartet_bis is not None and h.z.lern_wartet_bis is None and h.z.lernt and not isinstance(e, ev.LernenGeaendert):
            h.sende(ev.LernenGeaendert(False))  # wie der Kern: nach dem Lernen (gelernt, abgelehnt, Frist) ist der Lernmodus aus
