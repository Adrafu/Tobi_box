"""Lücke ohne Netz (``docs/designs/luecke-ohne-netz.md`` Rev. 2, Paket N2): Warten am Ende ohne Holen und stilles Warten in ``session``.

Treibt den Teilautomaten ``session`` mit dem ``SitzungsHarnisch`` (simulierte Uhr). Die Matrix „stilles Warten × Ereignisse“ steht in Abschnitt B, die Zeit-Tests in C,
Folgen und Serien in D, der Wiedereintritt (4.4) in E."""

from __future__ import annotations

import pytest
from conftest import SitzungsHarnisch, mk_konfig, zeiger, zeiger_speichern

from tobibox import events as ev
from tobibox import idle, session

UID = "04dd0001"  # Serie "lu": Folge f1 mit vier Tracks (Track 2 fehlt), f2 fehlt, f3 da
UID_F = "04dd0002"  # Folgen-Tobie auf f1 der Serie "lu"
UID_OS = "04dd0003"  # Serie "os": ohne serie.json (``soll`` leer)
UID_AND = "04dd0004"  # Serie "and"
UID_K = "04dd0005"  # Serie "tk": Folge als Box-Kopie in Stücken

T = ("f1/01.mp3", "f1/02.mp3", "f1/03.mp3", "f1/04.mp3")
STILLE = session.STILLE_S
KOMMT_NIE = ("nicht_auf_nas", "nicht_in_auswahl", "weggelassen", "nicht_eingerichtet")  # CB-6: ohne [sync] kommt nie etwas
SPAETER = (
    "netz_weg", "offline", "regel", "zu_frueh", "beschaeftigt", "kein_platz", "rsync_fehler", "anmeldung", "quelle_fehlt", "akku_tiefstand",
    "ersetzt", "abgebrochen", "dienst_beendet", "etwas_neues",
)


def lu(da=(0, 2, 3), mit_f2=False) -> ev.Serie:
    """Serie ``lu``: Folge f1 mit den Tracks laut ``da``; f2 fehlt (oder ist mit ``mit_f2`` da); f3 ist da."""
    fehlt = frozenset(t for i, t in enumerate(T) if i not in da)
    folgen = ("f1", "f2", "f3") if mit_f2 else ("f1", "f3")
    tracks = {"f1": T, "f3": ("f3",), **({"f2": ("f2",)} if mit_f2 else {})}
    dauern = {"f1": tuple(60.0 if i in da else None for i in range(4)), "f3": (60.0,), **({"f2": (60.0,)} if mit_f2 else {})}
    return ev.Serie("lu", "Lücke", "normal", "lu", folgen, tracks, dauern=dauern, soll=("f1", "f2", "f3"), fehlende_tracks={"f1": fehlt} if fehlt else {})


OS = ev.Serie("os", "Ohne", "normal", "os", ("f1", "f2"), {"f1": ("f1",), "f2": ("f2",)}, dauern={"f1": (60.0,), "f2": (60.0,)})  # ohne ``soll``
AND = ev.Serie("and", "Anders", "normal", "and", ("a1",), {"a1": ("a1",)}, dauern={"a1": (60.0,)})
B = "buch.mp3"
STUECKE = tuple(f".box/{B}/{i:03d}.mp3" for i in (1, 2, 3))
TK = ev.Serie(
    "tk", "tk", "normal", "tk", (B,), {B: STUECKE}, {B: (120.0, 300.0, 300.0)}, soll=(B,), fehlende_tracks={B: frozenset({STUECKE[1]})},
    kopie_art={B: "abschnitte"}, start_s={B: (0.0, 120.0, 420.0)},
)
TK_ORIGINAL = ev.Serie("tk", "tk", "normal", "tk", (B,), {B: (B,)}, {B: (720.0,)}, soll=(B,), start_s={B: (0.0, 120.0, 420.0)})
ZUORD = {
    UID: ev.Zuordnung("serie", "lu"), UID_F: ev.Zuordnung("folge", "lu", "f1"), UID_OS: ev.Zuordnung("serie", "os"),
    UID_AND: ev.Zuordnung("serie", "and"), UID_K: ev.Zuordnung("serie", "tk"),
}


def harnisch(serie=None, zeiger_liste=(), **kw) -> SitzungsHarnisch:
    h = SitzungsHarnisch(serien=(serie if serie is not None else lu(), OS, AND, TK), konfig=False, zeiger=zeiger_liste)
    h.sende(ev.KonfigGeladen(mk_konfig(ZUORD)))
    return h


def toene(out):
    return [o.ton for o in out if isinstance(o, ev.TonSpielen)]


def starts(out):
    return [o for o in out if isinstance(o, ev.Abspielen)]


def bedarf(h, ab=0):
    return [x for x in h.alle[ab:] if isinstance(x, ev.SyncBedarf) and x.grund == "ziel_fehlt"]


def am_track_ende(h, serie="lu", datei="f1"):
    return h.sende(ev.FolgeZuEnde(serie, datei, gen=h.z.gen, teil=True))


def still_warten(uid=UID, **kw) -> SitzungsHarnisch:
    """Der Tobie spielt Track 1 von f1, Track 2 fehlt, es wird nicht geholt: Ende des Tracks, stille Frist vorbei (stilles Warten)."""
    h = harnisch(**kw)
    h.auflegen(uid)
    am_track_ende(h)
    h.takt(STILLE + 0.5)
    assert h.z.luecke_still, (h.modus, h.z)
    return h


def mit_netz_weg(h):
    """Wie ``idle`` bei fehlendem Netz: die Anfrage wird abgelehnt (``ZielHolen(ende, offline)``)."""
    return h.sende(ev.ZielHolen("lu", None, "ende", "offline"))


# ==========================================================================
# A: Eintritt aus dem Spielen (4.1)
# ==========================================================================


def test_e2_liste_ist_auch_ohne_holen_vor_der_luecke_gekuerzt():
    h = harnisch()
    (b,) = starts(h.auflegen(UID))
    assert b.tracks == T[:1] and b.gekuerzt is True


def test_track_fehlt_ohne_holen_warten_am_ende_mit_anfrage_still_dann_ton_luecke():
    h = harnisch()
    h.auflegen(UID)
    out = am_track_ende(h)
    assert zeiger_speichern("lu", "f1", 0, 0.0, "folgenende", track=1) in out and ev.Pausieren("folgenende") in out
    assert toene(out) == [] and starts(out) == []  # kein Ton ``holen``, nichts spielt über die Lücke
    assert (h.modus, h.z.datei, h.z.track) == ("beendet", "f1", 1)
    assert h.z.medien_ziel == ev.Ziel("lu") and h.z.holen is None and h.z.leise_luecke and not h.z.luecke_still
    (b,) = bedarf(h)
    assert b.ziel == ev.Ziel("lu") and (b.ziel.lesezeichen_folge, b.ziel.lesezeichen_track) == ("f1", 1)  # Lesezeichen am fehlenden Teil
    assert h.takt(STILLE - 0.5) == []  # still: Ring „spielt“
    out = h.takt(1.0)
    assert toene(out) == ["luecke"]  # kein Ton ``holen`` (GB-15)
    assert h.z.luecke_still and not h.z.leise_luecke and h.z.stille_bis is None and h.z.luecke_angesagt
    assert not session.wartet_medien(h.z) and session.still_info(h.z) == ("luecke", None, None)


def test_track_fehlt_und_nichts_mehr_da_wartet_am_fehlenden_track():
    h = harnisch(lu(da=(0,)))
    h.auflegen(UID)
    am_track_ende(h)
    assert (h.modus, h.z.track) == ("beendet", 1) and h.z.medien_ziel is not None  # früher: Folgenende (P1A-B2)


def test_zeiger_speichern_ohne_neuen_grund_und_medien_ziel_ist_das_ziel_des_tobies():
    h = harnisch(zeiger_liste=())
    h.auflegen(UID_F)
    am_track_ende(h)
    assert h.z.medien_ziel == ev.Ziel("lu", folge="f1")  # GB-3: bei einem Folgen-Tobie mit ``folge``
    (b,) = bedarf(h)
    assert (b.ziel.serie_id, b.ziel.folge, b.ziel.lesezeichen_track) == ("lu", "f1", 1)
    assert [x for x in h.alle if isinstance(x, ev.ZeigerSpeichern)][-1].grund == "folgenende"


def test_naechste_folge_fehlt_ohne_holen_wartet_an_der_fehlenden_folge():
    h = harnisch(lu(da=(0, 1, 2, 3)))
    h.auflegen(UID)
    h.sende(ev.FolgeZuEnde("lu", "f1", gen=h.z.gen))  # f2 fehlt (L2)
    assert (h.modus, h.z.datei, h.z.index, h.z.track) == ("beendet", "f2", 1, 0)
    assert h.z.medien_ziel == ev.Ziel("lu") and h.z.ende == ("lu", "f1") and h.z.holen is None
    (b,) = bedarf(h)
    assert b.ziel.lesezeichen_folge == "f2"
    assert toene(h.takt(STILLE + 0.5)) == ["luecke"] and h.z.luecke_still


def test_vorhandene_naechste_folge_wie_heute():
    h = harnisch(lu(da=(0, 1, 2, 3), mit_f2=True))
    h.auflegen(UID)
    h.sende(ev.FolgeZuEnde("lu", "f1", gen=h.z.gen))
    assert (h.modus, h.z.datei, h.z.medien_ziel) == ("beendet", "f2", None)  # vollständig: Folgenende wie heute


def test_folgen_tobie_kein_warten_auf_die_naechste_folge():
    h = harnisch(lu(da=(0, 1, 2, 3)))
    h.auflegen(UID_F)
    h.sende(ev.FolgeZuEnde("lu", "f1", gen=h.z.gen))
    assert (h.modus, h.z.datei, h.z.medien_ziel) == ("beendet", "f1", None)


def test_serie_ohne_serie_json_keine_luecke_erkennbar_wie_heute():
    h = harnisch()
    h.auflegen(UID_OS)
    h.sende(ev.FolgeZuEnde("os", "f1", gen=h.z.gen))
    assert (h.modus, h.z.datei, h.z.medien_ziel) == ("beendet", "f2", None)


def test_stumm_an_fehlender_folge_gehalten_zeiger_auf_der_fehlenden_folge():
    h = harnisch(lu(da=(0, 1, 2, 3)))
    h.auflegen(UID)
    h.sende(ev.StummBeginnt())
    out = h.sende(ev.FolgeZuEnde("lu", "f1", gen=h.z.gen))
    assert (h.modus, h.z.datei, h.z.index, h.z.medien_ziel) == ("gehalten", "f2", 1, None)
    assert zeiger_speichern("lu", "f2", 1, 0.0, "folgenende") in out and not bedarf(h)


def test_restregel_in_fehlende_folge_ohne_holen_wartet_ohne_frist():
    s = ev.Serie(
        "lu", "Lücke", "normal", "lu", ("f1", "f3"), {"f1": ("f1",), "f3": ("f3",)}, dauern={"f1": (240.0,), "f3": (240.0,)}, soll=("f1", "f2", "f3"),
    )
    h = harnisch(s, zeiger_liste=(zeiger("lu", "f1", 0, 230.0, 1),))
    out = h.auflegen(UID)
    assert starts(out) == [] and (h.modus, h.z.datei) == ("beendet", "f2")
    assert h.z.medien_ziel == ev.Ziel("lu") and h.z.medien_wartet_bis is None  # keine Frist von 120 s mit Überspringen
    assert bedarf(h)[0].ziel.lesezeichen_folge == "f2"
    h.takt(session.MEDIEN_WARTEN_S + 5.0)
    assert (h.modus, h.z.datei) == ("beendet", "f2") and h.z.luecke_still


def test_vor_ueber_fehlenden_track_springt_zum_naechsten_vorhandenen_f2():
    h = harnisch()
    h.auflegen(UID)
    out = h.sende(ev.Weiter())
    (b,) = starts(out)
    assert b.track == 2 and h.modus == "spielt" and h.z.medien_ziel is None


def test_vor_am_letzten_track_fehlende_folge_wartet_t2():
    h = harnisch(lu(da=(0, 1, 2, 3)), zeiger_liste=(zeiger("lu", "f1", 0, 0.0, 1, track=3),))
    out = h.auflegen(UID)
    assert starts(out) and h.z.track == 3
    h.sende(ev.Weiter())
    assert (h.modus, h.z.datei, h.z.medien_ziel) == ("beendet", "f2", ev.Ziel("lu"))
    assert bedarf(h)[-1].ziel.lesezeichen_folge == "f2"


def test_vor_hinter_fehlendem_track_ist_nichts_mehr_da_bleibt_an_der_luecke():
    h = harnisch(lu(da=(0,)))
    h.auflegen(UID)
    h.sende(ev.Weiter())
    assert (h.modus, h.z.track, h.z.medien_ziel) == ("beendet", 1, ev.Ziel("lu"))


# ==========================================================================
# B: Matrix stilles Warten × Ereignisse (4.2)
# ==========================================================================


def test_b_hauptknopf_wiederholt_die_ansage_nach_10_s_und_fragt_neu_an():
    h = still_warten()
    n = len(h.alle)
    assert toene(h.sende(ev.Hauptknopf("kurz"), dt=1.0)) == []  # innerhalb von 10 s nach der ersten Ansage
    assert len(bedarf(h, n)) == 1 and bedarf(h, n)[0].ziel.lesezeichen_track == 1
    out = h.sende(ev.Hauptknopf("kurz"), dt=session.STILL_ANSAGE_ABSTAND_S + 1.0)
    assert toene(out) == ["luecke"] and h.z.luecke_still and h.modus == "beendet"


def test_b_vor_im_stillen_warten_track_dahinter_da():
    h = still_warten()
    (b,) = starts(h.sende(ev.Weiter()))
    assert (b.track, h.modus, h.z.luecke_still, h.z.medien_ziel) == (2, "spielt", False, None)
    assert not h.z.luecke_angesagt  # neuer Track: die Lücke ist zu


def test_b_vor_im_stillen_warten_nur_die_folge_fehlt_nichts():
    h = harnisch(lu(da=(0, 1, 2, 3)))
    h.auflegen(UID)
    h.sende(ev.FolgeZuEnde("lu", "f1", gen=h.z.gen))
    h.takt(STILLE + 0.5)
    assert h.z.luecke_still
    assert h.sende(ev.Weiter()) == [] and (h.modus, h.z.datei, h.z.luecke_still) == ("beendet", "f2", True)


def test_b_zurueck_spielt_die_folge_von_vorn():
    h = still_warten()
    out = h.sende(ev.Zurueck())
    (b,) = starts(out)
    assert (b.datei, b.track) == ("f1", 0) and h.modus == "spielt" and not h.z.luecke_still and h.z.medien_ziel is None


def test_b_abheben_beendet_alles_und_das_auflegen_geht_wieder_ins_warten_mit_ansage():
    h = still_warten()
    h.sende(ev.Abgehoben(1, "v1"))
    z = h.z
    assert (h.modus, z.figur, z.medien_ziel, z.luecke_still, z.luecke_angesagt, z.luecke_still_seit) == ("pausiert", None, None, False, False, None)
    h.sende(ev.Takt(), dt=180.0)  # 3 min ohne Netz
    out = h.auflegen(UID, "v2")  # Wiedereintritt (4.4): Zeiger unverändert auf Track 2
    assert starts(out) == [] and not any(isinstance(o, ev.ZeigerSpeichern) for o in out)
    assert (h.modus, h.z.datei, h.z.track, h.z.medien_ziel) == ("beendet", "f1", 1, ev.Ziel("lu"))
    assert bedarf(h)[-1].ziel.lesezeichen_track == 1
    assert toene(h.takt(STILLE + 0.5)) == ["luecke"] and h.z.luecke_still  # eine neue Ansage nach dem Abheben


def test_b_anderer_tobie_loescht_das_stille_warten():
    h = still_warten()
    h.auflegen(UID_AND, "v2")
    assert (h.z.luecke_still, h.z.luecke_angesagt, h.z.medien_ziel) == (False, False, None)
    assert h.modus == "spielt" and h.z.serie_id == "and"


def test_b_stumm_beendet_das_warten_gehalten_und_stumm_aus_dann_hauptknopf_wiedereintritt():
    h = still_warten()
    h.sende(ev.StummBeginnt())
    assert (h.modus, h.z.luecke_still, h.z.medien_ziel) == ("gehalten", False, None) and session.still_info(h.z)[0] is None
    h.sende(ev.StummEndet())
    assert h.modus == "pausiert"
    out = h.sende(ev.Hauptknopf("kurz"))
    assert starts(out) == [] and (h.modus, h.z.datei, h.z.track, h.z.medien_ziel) == ("beendet", "f1", 1, ev.Ziel("lu"))


def test_b_lernmodus_an_beendet_das_warten_aus_dann_hauptknopf_wiedereintritt():
    h = still_warten()
    h.sende(ev.LernenGeaendert(True))
    assert (h.z.luecke_still, h.z.medien_ziel) == (False, None)
    h.sende(ev.LernenGeaendert(False))
    assert starts(h.sende(ev.Hauptknopf("kurz"))) == [] and h.modus == "beendet" and h.z.medien_ziel is not None


@pytest.mark.parametrize("e", [ev.HerunterfahrenAngefordert("taste"), ev.DienstEndet()])
def test_b_herunterfahren_beendet_das_warten_zeiger_bleibt(e):
    h = still_warten()
    vorher = h.z.zeiger.get(("serie", "lu", "")) or h.z.zeiger.get(next(iter(h.z.zeiger)))
    assert (vorher.datei, vorher.track) == ("f1", 1)  # beim Beginn des Wartens gespeichert
    h.sende(e)
    assert (h.z.luecke_still, h.z.medien_ziel, h.modus) == (False, None, "beendet")
    assert h.z.zeiger[next(iter(h.z.zeiger))] == vorher


def test_b_bibliothek_teil_da_spielt_weiter_ohne_polster_und_ohne_ton():
    h = still_warten()
    out = h.sende(ev.BibliothekGeladen((lu(da=(0, 1, 2, 3)), OS, AND, TK)))
    (b,) = starts(out)
    assert (b.datei, b.track) == ("f1", 1) and toene(out) == [] and h.modus == "spielt"
    assert (h.z.luecke_still, h.z.medien_ziel, h.z.luecke_angesagt) == (False, None, False)


def test_b_bibliothek_teil_nicht_da_oder_anderer_teil_bleibt():
    h = still_warten()
    assert h.sende(ev.BibliothekGeladen((lu(da=(0, 2, 3)), OS, AND, TK))) == []
    assert h.sende(ev.BibliothekGeladen((lu(da=(0, 2, 3), mit_f2=True), OS, AND, TK))) == [] and h.z.luecke_still  # nur eine andere Folge ist neu
    # Track 4 kam, Track 2 fehlt weiter
    s = ev.Serie("lu", "Lücke", "normal", "lu", ("f1", "f3"), {"f1": T, "f3": ("f3",)}, dauern={"f1": (60.0, None, 60.0, 60.0), "f3": (60.0,)},
                 soll=("f1", "f2", "f3"), fehlende_tracks={"f1": frozenset({T[1]})})
    assert h.sende(ev.BibliothekGeladen((s, OS, AND, TK))) == [] and h.z.luecke_still


def test_b_ziel_holen_laeuft_geht_ins_holen_ueber_mit_ton_holen():
    h = still_warten()
    out = h.sende(ev.ZielHolen("lu", None, "laeuft"), dt=20.0)
    assert toene(out) == ["holen"]  # F3
    z = h.z
    assert not z.luecke_still and session.wartet_medien(z) and z.holen is not None and z.luecke_angesagt
    assert z.letzte_datei == z.medien_seit == h.uhr.jetzt().mono  # GB-2
    assert session.still_info(z)[0] is None


@pytest.mark.parametrize("grund", KOMMT_NIE)
def test_b_ende_kommt_nie_beendet_das_warten_wie_heute(grund):
    h = still_warten()
    out = h.sende(ev.ZielHolen("lu", None, "ende", grund))
    # übrige vorhandene Tracks hinter der Lücke
    (b,) = starts(out)
    assert (b.datei, b.track) == ("f1", 2) and h.modus == "spielt" and (h.z.luecke_still, h.z.medien_ziel) == (False, None)


def test_b_ende_vergeblich_teil_fehlt_weiter_wie_heute():
    h = still_warten()
    h.sende(ev.ZielHolen("lu", None, "ende"))  # fertig, Teil fehlt weiter
    assert h.z.medien_ziel is None and not h.z.luecke_still
    h = harnisch(lu(da=(0,)))
    h.auflegen(UID)
    am_track_ende(h)
    h.takt(STILLE + 0.5)
    h.sende(ev.ZielHolen("lu", None, "ende"))
    assert (h.modus, h.z.medien_ziel, h.z.datei, h.z.track) == ("beendet", None, "f3", 0)  # Folgenende: nächste vorhandene Folge


@pytest.mark.parametrize("grund", SPAETER)
def test_b_ende_spaeter_bleibt_im_stillen_warten_ohne_zweite_ansage(grund):
    h = still_warten()
    out = h.sende(ev.ZielHolen("lu", None, "ende", grund))
    assert out == [] and h.z.luecke_still and h.z.medien_ziel is not None and h.modus == "beendet"


@pytest.mark.parametrize("grund", SPAETER)
def test_b_ende_spaeter_in_der_stillen_frist_geht_gleich_ins_stille_warten(grund):
    h = harnisch()
    h.auflegen(UID)
    am_track_ende(h)
    assert h.z.leise_luecke
    out = h.sende(ev.ZielHolen("lu", None, "ende", grund))
    assert toene(out) == ["luecke"] and h.z.luecke_still and not h.z.leise_luecke and h.z.stille_bis is None


def test_b_ende_abgehoben_wie_heute():
    h = still_warten()
    h.sende(ev.ZielHolen("lu", None, "ende", "abgehoben"))
    assert h.z.medien_ziel is None and not h.z.luecke_still


def test_b_ende_fuer_anderes_ziel_aendert_nichts():
    h = still_warten()
    assert h.sende(ev.ZielHolen("and", None, "ende", "nicht_auf_nas")) == [] and h.z.luecke_still


def test_b_takt_ohne_ereignisse_bleibt_stehen():
    h = still_warten()
    assert h.takt(30.0, schritt=1.0) == [] and h.z.luecke_still


def test_b_reihenfolge_bibliothek_vor_laeuft_und_umgekehrt_gb19():
    voll = (lu(da=(0, 1, 2, 3)), OS, AND, TK)
    # Bibliothek zuerst: der Teil ist da, es spielt; ein spätes ``laeuft`` stört nicht
    h = still_warten()
    assert starts(h.sende(ev.BibliothekGeladen(voll))) and h.modus == "spielt"
    h.sende(ev.ZielHolen("lu", None, "laeuft"))
    assert h.modus == "spielt" and not h.z.luecke_still
    # ``laeuft`` zuerst: Holen, dann kommt der Teil: es spielt (Polster: Track 3 dahinter ist da und lang genug, Teil wird geholt)
    h = still_warten()
    h.sende(ev.ZielHolen("lu", None, "laeuft"))
    out = h.sende(ev.BibliothekGeladen(voll))
    assert starts(out) and h.modus == "spielt" and h.z.medien_ziel is None


def test_b_ton_luecke_einmal_je_luecke_bei_wackligem_netz():
    h = still_warten()
    alle = [o for o in h.alle if isinstance(o, ev.TonSpielen) and o.ton == "luecke"]
    assert len(alle) == 1
    for _ in range(3):
        h.sende(ev.ZielHolen("lu", None, "laeuft"), dt=11.0)
        assert not h.z.luecke_still
        h.sende(ev.ZielHolen("lu", None, "ende", "netz_weg"), dt=11.0)
        assert h.z.luecke_still
    alle = [o for o in h.alle if isinstance(o, ev.TonSpielen) and o.ton == "luecke"]
    assert len(alle) == 1  # eine Ansage je Lücke, nicht je Übergang (E5)


def test_b_ring_und_status_still_luecke_ohne_serie_und_folge():
    h = still_warten()
    assert session.still_info(h.z) == ("luecke", None, None)
    sg = [x for x in h.alle if isinstance(x, ev.SitzungGeaendert)][-1]
    assert sg.luecke_still is True and sg.luecke_still_seit is not None


# ==========================================================================
# C: Zeit
# ==========================================================================


def test_c_eine_stunde_still_dann_laeuft_dann_takt_das_warten_besteht_gb2():
    h = still_warten()
    h.takt(3600.0, schritt=10.0)
    assert h.z.luecke_still and h.modus == "beendet"  # keine 10-min-Netzfrist im stillen Warten
    h.sende(ev.ZielHolen("lu", None, "laeuft"))
    assert session.wartet_medien(h.z)
    h.takt(60.0, schritt=1.0)  # der Takt direkt danach: die 10 min zählen ab jetzt, nicht ab dem Beginn des stillen Wartens
    assert h.modus == "beendet" and h.z.medien_ziel is not None and session.wartet_medien(h.z)
    h.takt(session.MEDIEN_NETZ_S, schritt=10.0)  # ohne neue Datei in 10 min: wie heute (mit Holen)
    assert h.z.medien_ziel is None


def test_c_idle_stilles_warten_zaehlt_29_min_als_belegt_31_min_nicht():
    h = still_warten()
    sg = [x for x in h.alle if isinstance(x, ev.SitzungGeaendert)][-1]
    z = idle.neuer_zustand()
    z, _ = idle.step(z, sg, h.uhr.jetzt())
    assert idle.belegt(z, h.uhr.jetzt())
    h.uhr.vor(29 * 60.0)
    assert idle.belegt(z, h.uhr.jetzt())
    h.uhr.vor(2 * 60.0 + 1.0)
    assert not idle.belegt(z, h.uhr.jetzt())


def test_c_seit_wird_je_stillem_warten_neu_gesetzt_cb3():
    h = still_warten()
    seit = h.z.luecke_still_seit
    h.sende(ev.ZielHolen("lu", None, "laeuft"), dt=600.0)  # eine Phase mit Holen
    assert h.z.luecke_still_seit is None
    h.sende(ev.ZielHolen("lu", None, "ende", "netz_weg"), dt=10.0)
    assert h.z.luecke_still and h.z.luecke_still_seit == h.uhr.jetzt().mono and h.z.luecke_still_seit > seit  # die 30 min zählen ab dem neuen stillen Warten
    sg = [x for x in h.alle if isinstance(x, ev.SitzungGeaendert)][-1]
    z, _ = idle.step(idle.neuer_zustand(), sg, h.uhr.jetzt())
    assert idle.belegt(z, h.uhr.jetzt())


# ==========================================================================
# D: Folgen- und Serien-Tobie, Fassungswechsel
# ==========================================================================


def test_d_folgen_tobie_stilles_warten_und_weiter():
    h = harnisch()
    h.auflegen(UID_F)
    am_track_ende(h)
    h.takt(STILLE + 0.5)
    assert h.z.luecke_still and h.z.ziel == "folge"
    (b,) = starts(h.sende(ev.BibliothekGeladen((lu(da=(0, 1, 2, 3)), OS, AND, TK))))
    assert (b.datei, b.track) == ("f1", 1)


def test_d_serien_tobie_fehlende_folge_dann_nicht_auf_nas_naechste_vorhandene():
    h = harnisch(lu(da=(0, 1, 2, 3)))
    h.auflegen(UID)
    h.sende(ev.FolgeZuEnde("lu", "f1", gen=h.z.gen))
    h.takt(STILLE + 0.5)
    h.sende(ev.ZielHolen("lu", None, "ende", "nicht_auf_nas"))
    assert (h.modus, h.z.datei, h.z.medien_ziel) == ("beendet", "f3", None)
    (b,) = starts(h.sende(ev.Hauptknopf("kurz")))
    assert b.datei == "f3"


def test_d_fassungswechsel_box_kopie_rechnet_die_position_um():
    h = harnisch()
    h.auflegen(UID_K)
    h.sende(ev.FolgeZuEnde("tk", B, gen=h.z.gen, teil=True))  # Stück 2 fehlt
    h.takt(STILLE + 0.5)
    assert (h.z.luecke_still, h.z.track) == (True, 1)
    out = h.sende(ev.BibliothekGeladen((lu(), OS, AND, TK_ORIGINAL)))  # das Original ist da: Stück 2 = ab 120 s
    (b,) = starts(out)
    assert (b.datei, b.track) == (B, 0) and b.position_s == pytest.approx(117.0)  # 120 s abzüglich 3 s Rücksprung


# ==========================================================================
# E: Wiedereintritt (4.4)
# ==========================================================================


def test_e_auflegen_am_zeiger_auf_fehlendem_track_wartet_statt_k3():
    h = harnisch(zeiger_liste=(zeiger("lu", "f1", 0, 0.0, 1, track=1),))
    out = h.auflegen(UID)
    assert starts(out) == [] and (h.modus, h.z.track, h.z.medien_art) == ("beendet", 1, None)
    h.takt(session.MEDIEN_WARTEN_S + 5.0)  # auch nach 2 Minuten kein Überspringen
    assert (h.modus, h.z.track, h.z.luecke_still) == ("beendet", 1, True)


def test_e_kommt_nie_beim_wiedereintritt_ueberspringt_k3():
    h = harnisch(zeiger_liste=(zeiger("lu", "f1", 0, 0.0, 1, track=1),))
    h.auflegen(UID)
    out = h.sende(ev.ZielHolen("lu", None, "ende", "nicht_auf_nas"))
    (b,) = starts(out)
    assert (b.datei, b.track) == ("f1", 2)


def test_e_dienst_neustart_startet_nichts_der_hauptknopf_geht_ins_warten():
    h = SitzungsHarnisch(serien=(lu(), OS, AND, TK), konfig=False, zeiger=(zeiger("lu", "f1", 0, 0.0, 1, track=1),), neustart_uid=UID)
    h.sende(ev.KonfigGeladen(mk_konfig(ZUORD)))
    h.auflegen(UID)
    assert h.modus == "pausiert" and h.z.medien_ziel is None
    assert starts(h.sende(ev.Hauptknopf("kurz"))) == [] and h.modus == "beendet" and h.z.medien_ziel == ev.Ziel("lu")


def test_e_start_auf_fehlendem_track_ueber_den_hauptknopf_nach_pause():
    h = harnisch(zeiger_liste=(zeiger("lu", "f1", 0, 0.0, 1, track=1),))
    h.auflegen(UID)
    h.sende(ev.Abgehoben(1, "v1"))
    h.auflegen(UID, "v2")
    assert (h.modus, h.z.track) == ("beendet", 1)


# ==========================================================================
# F: Code-Review CB-1 bis CB-6
# ==========================================================================


def test_cb1_wiedereintritt_bei_laufendem_holen_springt_nach_zwei_minuten_nicht_und_das_lesezeichen_bleibt():
    h = harnisch(zeiger_liste=(zeiger("lu", "f1", 0, 0.0, 1, track=1),))
    h.sende(ev.ZielHolen("lu", None, "laeuft"))
    out = h.auflegen(UID)
    assert starts(out) == [] and h.modus == "beendet" and h.z.medien_ziel == ev.Ziel("lu") and h.z.medien_art is None
    h.takt(session.MEDIEN_WARTEN_S * 3, schritt=5.0)  # das Holen dauert länger als 2 min (Netzfrist 10 min: ohne Dateien nur bis dahin)
    assert (h.modus, h.z.datei, h.z.track) == ("beendet", "f1", 1)
    assert not [x for x in h.alle if isinstance(x, ev.ZeigerSpeichern)]  # das Lesezeichen bleibt
    assert not [x for x in h.alle if isinstance(x, ev.Abspielen)]


def test_cb2_zurueck_nach_wiedereintritt_spielt_die_folge_von_vorn():
    h = harnisch(zeiger_liste=(zeiger("lu", "f1", 0, 0.0, 1, track=1),))
    h.auflegen(UID)
    assert h.z.ende is None and h.modus == "beendet"
    (b,) = starts(h.sende(ev.Zurueck()))
    assert (b.datei, b.track) == ("f1", 0) and h.modus == "spielt" and h.z.medien_ziel is None


def test_cb4_ton_luecke_unter_stumm_wie_fehlt_ein_hinweis():
    from tobibox import core

    assert "fehlt" in core._TOENE_UNTER_STUMM and "luecke" in core._TOENE_UNTER_STUMM


def test_cb5_zuordnung_im_stillen_warten_entfernt_beendet_das_warten_wie_ohne_ueberraschung():
    h = still_warten()
    out = h.sende(ev.KonfigGeladen(mk_konfig({k: v for k, v in ZUORD.items() if k != UID}, revision=9)))
    assert ev.Melden("unbekannt", UID, None) in out
    assert (h.z.luecke_still, h.z.medien_ziel) == (False, None)
    assert h.z.still_grund == "ohne_zuordnung" and session.still_info(h.z)[0] == "ohne_zuordnung"


def test_cb6_nicht_eingerichtet_im_stillen_warten_ist_kommt_nie():
    h = still_warten()
    h.sende(ev.ZielHolen("lu", None, "laeuft"))
    h.sende(ev.ZielHolen("lu", None, "ende", "nicht_eingerichtet"))
    assert (h.z.luecke_still, h.z.medien_ziel) == (False, None)


# ==========================================================================
# F: Erst Polster, solange noch geholt wird (Tobias 10.12., CR-3)
# ==========================================================================


def lu30(da) -> ev.Serie:
    """Serie ``lu`` mit Folge f1 aus vier Tracks zu je 30 s (Polster 45 s: ein Track reicht nicht, zwei schon); ``da``: die vorhandenen Tracks."""
    fehlt = frozenset(t for i, t in enumerate(T) if i not in da)
    return ev.Serie(
        "lu", "Lücke", "normal", "lu", ("f1", "f3"), {"f1": T, "f3": ("f3",)}, dauern={"f1": tuple(30.0 if i in da else None for i in range(4)), "f3": (60.0,)},
        soll=("f1", "f2", "f3"), fehlende_tracks={"f1": fehlt} if fehlt else {},
    )


def bib(da, laeuft=True):
    return ev.BibliothekGeladen((lu30(da), OS, AND, TK), sync_laeuft=laeuft)


def polster_zeilen(h):
    return [p for p in h.alle if isinstance(p, ev.Protokoll) and p.ereignis == "polster_wartet"]


def test_f_still_mit_laufendem_sync_startet_erst_mit_polster():
    """Ein einzelnes neues Stück (30 s) startet nicht; ab 45 s ab der Lücken-Stelle spielt die Box (Tobias 10.12.)."""
    h = still_warten()
    assert h.sende(bib((0, 1, 3))) == [] and h.z.luecke_still  # ab Track 2: 30 s, Track 3 fehlt: Polster fehlt
    assert polster_zeilen(h) and polster_zeilen(h)[-1].daten["polster_s"] == 30
    out = h.sende(bib((0, 1, 2)))  # 60 s ab der Lücke, Track 4 fehlt noch: Polster erfüllt
    (b,) = starts(out)
    assert (b.datei, b.track) == ("f1", 1) and h.modus == "spielt" and not h.z.luecke_still


def test_f_still_mit_laufendem_sync_startet_auch_mit_kurzem_rest_wenn_die_folge_vollstaendig_ist():
    h = still_warten()
    # Track 4 allein hinter der Lücke wäre kurz: Track 2 und 3 fehlen, es bleibt still
    assert h.sende(bib((0, 3))) == []
    # alles da: der Rest (30 s + 30 s + 30 s) ist bis zum Ende der Folge vollständig (auch ein kürzerer Rest als 45 s startet)
    kurz = ev.Serie("lu", "Lücke", "normal", "lu", ("f1", "f3"), {"f1": T, "f3": ("f3",)}, dauern={"f1": (30.0, 5.0, 5.0, 5.0), "f3": (60.0,)}, soll=("f1", "f2", "f3"))
    assert starts(h.sende(ev.BibliothekGeladen((kurz, OS, AND, TK), sync_laeuft=True))) and h.modus == "spielt"


def test_f_still_ohne_laufenden_sync_spielt_was_da_ist():
    """Kommt nichts mehr (der Sync ist zu Ende), spielt die Box ein einzelnes Stück ohne Polster: sie bleibt nie für immer still."""
    h = still_warten()
    assert starts(h.sende(bib((0, 1, 3), laeuft=False))) and h.modus == "spielt"


def test_f_ende_von_ziel_holen_spielt_ohne_polster():
    """``ZielHolen(ende)`` bleibt der Ausgang ohne Polster (GB-2): ein neues Stück ist da, später kommt nichts mehr."""
    h = still_warten()
    h.sende(bib((0, 1, 3)))
    assert h.z.luecke_still
    assert starts(h.sende(ev.ZielHolen("lu", None, "ende", None))) and h.modus == "spielt"


def test_f_stille_frist_bleibt_ohne_polster():
    """Die stille Frist (5 s) ist kurz: ein Track, der darin kommt, startet ohne Polster."""
    h = harnisch()
    h.auflegen(UID)
    am_track_ende(h)
    assert h.z.leise_luecke and not h.z.luecke_still
    assert starts(h.sende(bib((0, 1, 3)))) and h.modus == "spielt"  # nur ein Stück (30 s), Track 3 fehlt: ohne Polster"
