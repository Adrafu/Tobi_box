"""Folge fertig (N3-B2, ``docs/egm/folge-fertig/design_draft.md`` 3.1 und 5, Paket FF1): das Feld ``folge_fertig`` der Sitzung und ``ZustandMelden.folge_fertig``.

Treibt den Teilautomaten ``session`` mit dem ``SitzungsHarnisch`` (simulierte Uhr)."""

from __future__ import annotations

import pytest
from conftest import UID_S1, UID_S2, SitzungsHarnisch, in_zustand

import test_session_luecke as L
import test_session_polster as P
from tobibox import events as ev
from tobibox import session


def gemeldet(h) -> bool:
    return session.folge_fertig(h.z)


def fertig_abgehoben() -> SitzungsHarnisch:
    """Folge a.mp3 von s1 zu Ende, Tobie abgehoben: Modus ``pausiert``, kein Tobie."""
    h = in_zustand("beendet")
    h.sende(ev.Abgehoben(1, "v1"))
    return h


# --- Setzen und Melden ----------------------------------------------------


def test_vorgabe_falsch_und_folgenende_setzt_das_feld_gemeldet_wird_erst_nach_dem_abheben():
    assert session.neuer_zustand().folge_fertig is False  # Neustart des Dienstes: neuer Zustand
    h = in_zustand("beendet")
    assert h.z.folge_fertig and not gemeldet(h)  # ``beendet`` mit liegendem Tobie: nicht gemeldet
    h.sende(ev.Abgehoben(1, "v1"))
    assert h.modus == "pausiert" and h.z.figur is None and h.z.folge_fertig and gemeldet(h)


def test_abheben_aus_spielt_ist_nicht_fertig():
    h = in_zustand("spielt")
    h.sende(ev.Abgehoben(1, "v1"))
    assert h.modus == "pausiert" and not h.z.folge_fertig and not gemeldet(h)


def test_abheben_aus_gehalten_ist_nicht_fertig():
    h = in_zustand("gehalten")
    h.sende(ev.Abgehoben(1, "v1"))
    assert h.modus == "pausiert" and not gemeldet(h)


def test_folgenende_beim_ausblenden_wegen_stumm_ist_nicht_fertig():
    h = in_zustand("spielt")
    h.sende(ev.StummBeginnt())
    assert h.z.ausblenden is not None
    h.sende(ev.FolgeZuEnde("s1", "a.mp3"))
    assert h.modus == "gehalten" and not h.z.folge_fertig
    h.sende(ev.Abgehoben(1, "v1"))
    assert not gemeldet(h)


# --- Zurücksetzen ---------------------------------------------------------


@pytest.mark.parametrize("uid", [UID_S1, UID_S2], ids=["gleicher_tobie", "anderer_tobie"])
def test_auflegen_setzt_zurueck(uid):
    h = fertig_abgehoben()
    h.auflegen(uid, vorgang="v2")
    assert not h.z.folge_fertig and not gemeldet(h)
    h.sende(ev.Abgehoben(2, "v2"))  # der Tobie wieder weg: nicht wieder „fertig“
    assert h.modus == "pausiert" and not gemeldet(h)


def test_auflegen_eines_tobies_im_stillsein_meldet_nie_fertig():
    from conftest import UID_UNBEKANNT

    h = fertig_abgehoben()
    h.auflegen(UID_UNBEKANNT, vorgang="v2")  # Stillsein, ``pausiert`` mit liegendem Tobie
    assert not h.z.folge_fertig and not gemeldet(h)


def test_hauptknopf_ohne_tobie_laesst_das_feld_stehen():
    h = fertig_abgehoben()
    h.sende(ev.Hauptknopf("kurz"))
    assert h.modus == "pausiert" and gemeldet(h)


def test_stumm_an_und_aus_bei_wahrem_feld_bleibt_wahr_solange_kein_tobie_liegt():
    h = fertig_abgehoben()
    h.sende(ev.StummBeginnt(), dt=1.0)
    assert h.z.folge_fertig  # der Modus darf wechseln (``gehalten``), das Feld selbst bleibt
    h.sende(ev.StummEndet(), dt=1.0)
    assert h.modus == "pausiert" and h.z.folge_fertig and gemeldet(h)


def test_lernmodus_an_und_aus_bei_wahrem_feld_bleibt_wahr():
    h = fertig_abgehoben()
    h.sende(ev.LernenGeaendert(True), dt=1.0)
    h.sende(ev.LernenGeaendert(False), dt=1.0)
    assert gemeldet(h)


def test_neustart_des_dienstes_meldet_nichts():
    h = fertig_abgehoben()
    neu = SitzungsHarnisch()
    assert not gemeldet(neu) and neu.modus == "leer" and gemeldet(h)


# --- Warten am Ende (Folge ist dort nicht fertig) -------------------------


def test_abheben_im_warten_am_ende_mit_holen_ist_nicht_fertig():
    h = P.spielend_mit_holen()
    P.am_ende(h)
    h.takt(P.STILLE + 0.5)  # laute Lücke, Ring „lädt“
    assert h.modus == "beendet" and h.z.medien_ziel is not None
    h.sende(ev.Abgehoben(1, "v1"), dt=1.0)
    assert h.modus == "pausiert" and not h.z.folge_fertig and not gemeldet(h)


def test_abheben_in_der_stillen_frist_ist_nicht_fertig():
    h = P.spielend_mit_holen()
    P.am_ende(h)
    assert h.z.leise_luecke
    h.sende(ev.Abgehoben(1, "v1"), dt=1.0)
    assert h.modus == "pausiert" and not gemeldet(h)


def test_abheben_im_stillen_warten_ist_nicht_fertig():
    h = L.still_warten()
    assert h.z.luecke_still
    h.sende(ev.Abgehoben(1, "v1"), dt=1.0)
    assert h.modus == "pausiert" and not gemeldet(h)


@pytest.mark.parametrize(
    "ereignis",
    [ev.LernenGeaendert(True), ev.StummBeginnt(), ev.HerunterfahrenAngefordert("leerlauf")],
    ids=["lernmodus", "stumm", "herunterfahren"],
)
def test_warten_am_ende_dann_lernmodus_stumm_oder_herunterfahren_dann_abheben_ist_nicht_fertig(ereignis):
    h = P.spielend_mit_holen()
    P.am_ende(h)
    h.takt(P.STILLE + 0.5)
    h.sende(ereignis, dt=1.0)
    assert h.z.medien_ziel is None  # das Warten ist beendet, ``beendet`` bleibt stehen
    h.sende(ev.Abgehoben(1, "v1"), dt=1.0)
    assert not h.z.folge_fertig and not gemeldet(h)


def test_warten_am_ende_kommt_nie_ist_ein_folgenende_dann_abheben_ist_fertig():
    """Das Warten am Ende endet ohne den Track (Lücke ohne Netz 4.3): ``_warten_ende_am_ende``, wie Folgenende."""
    h = L.harnisch(L.lu(da=(0,)))
    h.auflegen(L.UID)
    L.am_track_ende(h)
    h.takt(L.STILLE + 0.5)
    h.sende(ev.ZielHolen("lu", None, "ende"))
    assert (h.modus, h.z.medien_ziel, h.z.datei) == ("beendet", None, "f3") and h.z.folge_fertig and not gemeldet(h)
    h.sende(ev.Abgehoben(1, "v1"), dt=1.0)
    assert h.modus == "pausiert" and gemeldet(h)


def test_warten_am_ende_kommt_nie_mit_weiterspielen_ist_nicht_fertig():
    h = L.still_warten()
    h.sende(ev.ZielHolen("lu", None, "ende", "nicht_auf_nas"))
    assert h.modus == "spielt" and not h.z.folge_fertig


# --- ZustandMelden --------------------------------------------------------


def test_core_meldet_folge_fertig_im_zustand_melden_und_die_meldung_aendert_sich():
    from conftest import KernHarnisch

    k = KernHarnisch()
    k.sende(ev.Aufgelegt(UID_S1, "ntag", False, 0, "v1"))
    out = k.sende(ev.FolgeZuEnde("s1", "a.mp3", gen=k.z.session.gen))
    m1 = [b for b in out if isinstance(b, ev.ZustandMelden)]
    assert m1 and m1[-1].sitzung == "beendet" and m1[-1].figur_liegt and not m1[-1].folge_fertig
    out = k.sende(ev.Abgehoben(1, "v1"))
    m2 = [b for b in out if isinstance(b, ev.ZustandMelden)]
    assert m2 and m2[-1].sitzung == "pausiert" and not m2[-1].figur_liegt and m2[-1].folge_fertig
    assert m2[-1] != m1[-1]
    out = k.sende(ev.Aufgelegt(UID_S1, "ntag", False, 1, "v2"))
    m3 = [b for b in out if isinstance(b, ev.ZustandMelden)]
    assert m3 and not m3[-1].folge_fertig
