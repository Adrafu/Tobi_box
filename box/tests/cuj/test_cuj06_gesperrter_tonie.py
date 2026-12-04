"""CUJ 6 (AP 1.6): Gesperrter Tonie (Passwort unbekannt), seit „Ohne Überraschung“ (04.12.).

Bewiesene Schritte von CUJ 6:

* When: Die Firmware sendet ``LOCKED`` (echte Zeilenverarbeitung ``reader.Leser``, Vorgangs-ID ohne Kennung).
  Then: Die Box sagt „Diesen Tobie kann ich nicht lesen.“ (Ton ``gesperrt``, einmal) und bleibt still (Stillsein
  ``gesperrt``, Ring blau pulsierend); es spielt nichts, es gibt keine Überraschungs-Serie mehr.
* "Nicht zuordenbar (keine Kennung)": kein ``Melden`` (nichts landet in ``unknown.json``), kein Ton
  ``unbekannt``, keine Aktion.
* "Kurze Aussetzer sagen nichts neu an": Eine zweite ``LOCKED``-Zeile ohne ``REMOVED`` dazwischen (Lesung
  setzt aus, Firmware meldet erneut), eine Wiedermeldung nach ``HELLO`` mit derselben Vorgangs-ID und eine
  Leser-Unterbrechung innerhalb der Frist geben keine zweite Ansage. (Lücken bis 1,0 s erzeugen bei der Firmware
  gar keine Zeile, siehe CUJ 8.)
* Das Abheben (>= 1,1 s, ``REMOVED``) beendet das Stillsein; ein neues Auflegen ist ein neues Auflegen und sagt wieder an.
* Ein gesperrter Tonie ersetzt keinen Tobie mit Kennung: erst ``LOCKED``, dann ein bekannter Tobie spielt.
"""

from __future__ import annotations

import pytest
from conftest import CujBox
from fixtures import audio

from tobibox import events as ev

SERIE = "3f9a1c07b2d4"
UID = "04a1b2c3"


def aufbau(medien):
    audio.erzeuge_serie(medien, "rabe", ["a.wav", "b.wav"], serie_id=SERIE, name="Rabe", dauer_s=20.0)


@pytest.fixture
def box(tmp_path):
    b = CujBox(tmp_path, {UID: ev.Zuordnung("serie", SERIE)}, aufbau)
    b.leser.hello()
    return b


def toene(box, ab=0):
    return [t.ton for t in box.befehle(ev.TonSpielen, ab)]


def test_locked_sagt_gesperrt_an_und_bleibt_still_ohne_melden(box):
    n = len(box.log)
    box.leser.locked()
    assert box.befehle(ev.Abspielen) == []
    assert toene(box, n) == ["gesperrt"]
    assert box.kern.session.figur.uid is None and (box.modus, box.kern.session.still_grund) == ("pausiert", "gesperrt")
    assert box.befehle(ev.Melden) == []
    assert not [p for p in box.protokoll if p.ereignis == "zugeordnet"]
    (p,) = [p for p in box.protokoll if p.ereignis == "still"]
    assert dict(p.daten)["grund"] == "gesperrt"


def test_zweite_locked_zeile_ohne_removed_sagt_nichts_neu_an(box):
    box.leser.locked()
    box.laufe(3.0)
    n = len(box.log)
    box.leser.locked()  # Aussetzer: Firmware meldet gesperrt erneut
    box.laufe(1.0)
    assert box.befehle(ev.Abspielen, n) == [] and toene(box, n) == []
    assert box.kern.session.still_grund == "gesperrt" and not box.player.spielt


def test_leser_neustart_mit_locked_innerhalb_der_frist_sagt_nichts_neu_an(box):
    box.leser.locked()
    vorgang = box.kern.session.figur.vorgang
    box.laufe(3.0)
    n = len(box.log)
    box.leser.hello()  # ESP32 startet neu: seq 0
    box.laufe(0.5)
    box.leser.locked()  # derselbe gesperrte Tonie, seq=0 -> gleiche Vorgangs-ID
    assert box.kern.session.figur.vorgang == vorgang
    box.laufe(1.0)
    assert box.befehle(ev.Abspielen, n) == [] and toene(box, n) == []
    assert box.kern.session.still_grund == "gesperrt"


def test_abheben_beendet_das_stillsein_und_neues_auflegen_sagt_wieder_an(box):
    box.leser.locked()
    box.laufe(3.0)
    box.leser.removed()
    assert box.modus == "pausiert" and box.kern.session.still_grund is None and not box.player.spielt
    n = len(box.log)
    box.leser.locked()
    assert toene(box, n) == ["gesperrt"] and box.befehle(ev.Abspielen, n) == []


def test_bekannter_tobie_nach_gesperrtem_spielt(box):
    box.leser.locked()
    box.laufe(2.0)
    box.leser.removed()
    n = len(box.log)
    box.leser.placed(UID)
    (a,) = box.befehle(ev.Abspielen, n)
    assert a.serie_id == SERIE and box.modus == "spielt"


def test_gesperrter_tonie_waehrend_serie_spielt_pausiert_sie_und_sagt_an(box):
    """Firmware meldet bei Wechsel REMOVED + LOCKED; geht REMOVED verloren, wechselt es trotzdem (kein Abspielen mehr)."""
    box.leser.placed(UID)
    box.laufe(4.0)
    n = len(box.log)
    box.leser.locked()
    assert box.befehle(ev.Abspielen, n) == [] and toene(box, n) == ["gesperrt"]
    assert not box.player.spielt and (box.modus, box.kern.session.still_grund) == ("pausiert", "gesperrt")
    assert box.resume_json()["serien"][SERIE]["position_s"] == pytest.approx(4.0, abs=0.01)  # Serie gespeichert
