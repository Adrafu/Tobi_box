"""Box-Update in ``session`` (``core-interface.md`` Punkt 17, Design 5.7): in ``testing`` keine Wiedergabe, ein aufgelegter Tobie bekommt einmal ``hinweis``
und startet nach dem Ende von ``testing`` von selbst."""

from __future__ import annotations

from conftest import UID_S1, SitzungsHarnisch, in_zustand

from tobibox import events as ev


def u(zustand: str, **kw) -> ev.UpdateZustand:
    return ev.UpdateZustand(zustand, "0.2.1", **kw)  # type: ignore[arg-type]


def abspielen_in(befehle) -> bool:
    return any(isinstance(b, ev.Abspielen) for b in befehle)


def toene(befehle) -> list[str]:
    return [b.ton for b in befehle if isinstance(b, ev.TonSpielen)]


def test_auflegen_in_testing_startet_nicht_hinweis_einmal():
    h = SitzungsHarnisch()
    h.sende(u("testing"))
    out = h.auflegen()
    assert not abspielen_in(out) and toene(out) == ["hinweis"]
    assert h.modus == "pausiert" and h.z.figur is not None
    h.sende(ev.Hauptknopf("kurz"))  # auch der Knopf startet nichts, und kein zweiter Ton für denselben Tobie
    assert h.modus == "pausiert"
    assert toene(h.sende(ev.Hauptknopf("kurz"))) == []


def test_ende_von_testing_startet_den_tobie_von_selbst():
    h = SitzungsHarnisch()
    h.sende(u("testing"))
    h.auflegen()
    out = h.sende(u("ok"))
    assert abspielen_in(out) and h.modus == "spielt"
    assert not h.z.update_wartet and not h.z.update_testing


def test_rueckfall_failed_gibt_die_wiedergabe_ebenso_frei():
    h = SitzungsHarnisch()
    h.sende(u("testing"))
    h.auflegen()
    assert abspielen_in(h.sende(u("failed", rueckfall=True, ziel="0.2.1", grund="x")))


def test_abgehoben_in_testing_nichts_zu_starten():
    h = SitzungsHarnisch()
    h.sende(u("testing"))
    h.auflegen()
    h.sende(ev.Abgehoben(1, "v1"))
    assert not abspielen_in(h.sende(u("ok")))
    assert h.modus in ("pausiert", "leer")


def test_laeuft_sperrt_die_wiedergabe_nicht():
    h = SitzungsHarnisch()
    h.sende(u("laeuft", ziel="0.2.1"))
    assert abspielen_in(h.auflegen())


def test_spielt_beim_eintritt_in_testing_pausiert_und_laeuft_danach_weiter():
    h = in_zustand("spielt")
    out = h.sende(u("testing"))
    assert any(isinstance(b, ev.Pausieren) for b in out) and h.modus == "pausiert"
    assert abspielen_in(h.sende(u("ok"))) and h.modus == "spielt"


def test_tobie_vom_neustart_bleibt_still_auch_nach_testing():
    """Ein Tobie, der beim Dienst-Neustart schon lag, startet nicht von selbst (Entscheidung G); ``testing`` ändert das nicht."""
    h = SitzungsHarnisch(neustart_uid=UID_S1)
    h.sende(u("testing"))
    assert toene(h.auflegen()) == []  # ohnehin still: kein ``hinweis``
    assert not abspielen_in(h.sende(u("ok")))
    assert h.modus == "pausiert"


def test_hauptknopf_nach_neustart_in_testing_wird_zurueckgehalten_und_startet_nach_ok():
    h = SitzungsHarnisch(neustart_uid=UID_S1)
    h.sende(u("testing"))
    h.auflegen()
    out = h.sende(ev.Hauptknopf("kurz"))
    assert not abspielen_in(out) and toene(out) == ["hinweis"]
    assert abspielen_in(h.sende(u("ok")))


def test_stumm_haelt_den_start_nach_testing_zurueck():
    h = SitzungsHarnisch()
    h.sende(ev.StummBeginnt())
    h.sende(u("testing"))
    h.auflegen()
    assert not abspielen_in(h.sende(u("ok")))


def test_zweiter_tobie_bekommt_wieder_einen_hinweis():
    h = SitzungsHarnisch()
    h.sende(u("testing"))
    h.auflegen(vorgang="v1")
    h.sende(ev.Abgehoben(1, "v1"))
    assert toene(h.auflegen(vorgang="v2")) == ["hinweis"]


def test_testing_zweimal_ist_keine_aenderung():
    h = SitzungsHarnisch()
    assert h.sende(u("testing")) == []
    assert h.sende(u("testing")) == []


def test_abgehoben_loescht_den_zurueckgehaltenen_start_auch_fuer_einen_anderen_tobie():
    h = SitzungsHarnisch()
    h.sende(u("testing"))
    h.auflegen(vorgang="v1")
    h.sende(ev.Abgehoben(1, "v1"))
    assert not h.z.update_wartet
    h.auflegen(vorgang="v2")
    out = h.sende(u("ok"))
    assert abspielen_in(out)  # nur der jetzt liegende Tobie, genau einmal
    assert sum(isinstance(b, ev.Abspielen) for b in out) == 1
