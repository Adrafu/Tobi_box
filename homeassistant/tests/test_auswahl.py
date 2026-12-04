"""Auswahl je Box, HA-Teil (AW2; Design ``docs/designs/auswahl-je-box.md`` Rev. 3, Abschnitte 4 und 8 „HA, rein“).

* Teil 1: die reinen Funktionen (``berechne``, ``baue_nachricht``, ``bytes_halten``, …) ohne Hub, die Uhr ist ein Parameter.
* Teil 2: die Integration (``hub.auswahl``): Veröffentlichung auf ``tobibox/auswahl``, Schutzregeln, ``auswahl.json``, Befehle 67 und 68,
  ``einstellungen/get|set``, ``boxen/list``, ``serien/list``, Thema ``auswahl``.
"""

from __future__ import annotations

import asyncio
import json
import logging
import shutil
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest
from homeassistant.auth.const import GROUP_ID_USER
from pytest_homeassistant_custom_component.common import CLIENT_ID, async_fire_mqtt_message, async_fire_time_changed

from custom_components.tobibox.auswahl import (
    Auswahl,
    SerieDaten,
    auswahl_id_von,
    baue_nachricht,
    berechne,
    box_stand,
    bytes_halten,
    folge_gueltig,
    naechste_revision,
    ordner_gueltig,
    schluessel,
)
from custom_components.tobibox.const import AUSWAHL_MAX_BYTES, AUSWAHL_SERIE_JSON_BYTES
from custom_components.tobibox.util import iso, jetzt as jetzt_ha

from .conftest import braucht_ffmpeg
from .test_websocket_api import fehler, ok, senden

JETZT = datetime(2026, 12, 15, 12, 0, tzinfo=UTC)
NEU_AB = datetime(2026, 12, 1, 0, 0, tzinfo=UTC)
UID = "e0040312345678ab"
UID2 = "04a1b2c3"


# --------------------------------------------------------------------------
# Teil 1: reine Funktionen
# --------------------------------------------------------------------------


def sd(sid: str, *, ordner: str | None = None, typ: str = "normal", angelegt: str = "2026-10-01T10:00:00Z", folgen: tuple[str, ...] = ("a.mp3",),
       groessen: dict[str, int] | None = None, auf: bool = False, am: str | None = None, alter: int | None = None,
       eingaenge: tuple[str, ...] = ()) -> SerieDaten:
    return SerieDaten(
        id=sid, ordner=ordner or sid, typ=typ, angelegt_am=angelegt, folgen=folgen, folge_bytes=groessen if groessen is not None else {n: 1000 for n in folgen},
        auf_boxen=auf, auf_boxen_am=am, alter=alter, eingaenge=eingaenge,
    )


def zu(ziel: dict[str, Any], am: str | None = None) -> dict[str, Any]:
    z: dict[str, Any] = {"ziel": ziel}
    if am:
        z["angelegt_am"] = am
    return z


def serie_ziel(sid: str) -> dict[str, Any]:
    return {"typ": "serie", "serie": sid}


def folge_ziel(sid: str, folge: str) -> dict[str, Any]:
    return {"typ": "folge", "serie": sid, "folge": folge}


def rechne(serien: list[SerieDaten], zuordnungen: dict[str, Any] | None = None, *, alter: int | None = None, neu_ab: datetime | None = NEU_AB, jetzt: datetime = JETZT):
    return berechne({s.id: s for s in serien}, zuordnungen or {}, alter_grenze=alter, neu_ab=neu_ab, jetzt=jetzt)


def reihe(b) -> list[tuple[str, str]]:
    return [(e["serie"], e["grund"]) for e in b.eintraege]


def test_vorrang_und_reihenfolge_je_stufe():
    serien = [
        sd("n_alt", angelegt="2026-12-05T10:00:00Z"),
        sd("n_neu", angelegt="2026-12-12T10:00:00Z"),
        sd("a_jung", angelegt="2026-10-20T10:00:00Z", alter=3),
        sd("a_alt", angelegt="2026-09-01T10:00:00Z", alter=5),
        sd("h_spaet", auf=True, am="2026-11-20T10:00:00Z"),
        sd("h_frueh", auf=True, am="2026-11-10T10:00:00Z"),
        sd("t_alt"),
        sd("t_neu"),
        sd("nichts"),
    ]
    zuordnungen = {
        "u1": zu(serie_ziel("t_alt"), "2026-11-01T10:00:00Z"),
        "u2": zu(serie_ziel("t_neu"), "2026-11-05T10:00:00Z"),
    }
    b = rechne(serien, zuordnungen, alter=5)
    assert reihe(b) == [
        ("t_neu", "tobie"),  # jüngste Zuordnung zuerst (R4)
        ("t_alt", "tobie"),
        ("h_frueh", "haekchen"),  # ältere Häkchen zuerst (O2)
        ("h_spaet", "haekchen"),
        ("a_alt", "alter"),  # ältere Serie zuerst (O2)
        ("a_jung", "alter"),
        ("n_neu", "neu"),  # neueste zuerst
        ("n_alt", "neu"),
    ]
    assert b.namen_weggelassen is False and b.fehlend == set()


def test_tobie_ohne_angelegt_am_reihenfolge_genau():
    serien = [sd("s1"), sd("s2"), sd("s3"), sd("s4")]
    zuordnungen = {
        "b": zu(serie_ziel("s1")),
        "a": zu(serie_ziel("s2")),
        "z": zu(serie_ziel("s3"), "2026-11-01T10:00:00Z"),
        "y": zu(serie_ziel("s4"), "kein-zeitstempel"),  # ungültig gilt wie fehlend
    }
    assert [e["serie"] for e in rechne(serien, zuordnungen).eintraege] == ["s3", "s2", "s1", "s4"]  # mit Zeit zuerst, die übrigen nach Kennung a, b, y


def test_doppelte_stehen_einmal_beim_staerksten_grund():
    serien = [sd("x", auf=True, am="2026-11-01T10:00:00Z", alter=2, angelegt="2026-12-10T10:00:00Z"), sd("y", alter=1, angelegt="2026-12-10T10:00:00Z")]
    b = rechne(serien, {"u": zu(serie_ziel("x"), "2026-11-01T10:00:00Z")}, alter=18)
    assert reihe(b) == [("x", "tobie"), ("y", "alter")]  # y hat auch Alter und neu: Alter ist stärker


def test_folgen_ziele_mehrere_folgen_eine_liste_und_nur_folgen_gewicht():
    s = sd("serie", folgen=("f1.mp3", "f2.mp3", "f3.mp3"), groessen={"f1.mp3": 100, "f2.mp3": 200, "f3.mp3": 400})
    zuordnungen = {"u1": zu(folge_ziel("serie", "f3.mp3"), "2026-11-02T10:00:00Z"), "u2": zu(folge_ziel("serie", "f1.mp3"), "2026-11-01T10:00:00Z")}
    b = rechne([s], zuordnungen)
    assert b.eintraege == [{"serie": "serie", "ordner": "serie", "grund": "tobie", "bytes": AUSWAHL_SERIE_JSON_BYTES + 500, "folgen": ["f1.mp3", "f3.mp3"]}]


def test_gemischter_fall_folgen_ziel_und_ganze_serie_ueber_schwaechere_regel():
    s = sd("serie", folgen=("f1.mp3", "f2.mp3"), auf=True, am="2026-11-01T10:00:00Z")
    andere = sd("andere", auf=True, am="2026-11-02T10:00:00Z")
    b = rechne([s, andere], {"u": zu(folge_ziel("serie", "f2.mp3"), "2026-11-01T10:00:00Z")})
    assert [(e["serie"], e["grund"], e.get("folgen")) for e in b.eintraege] == [
        ("serie", "tobie", ["f2.mp3"]),  # der Folgen-Teil an der Stelle ``tobie``
        ("serie", "haekchen", None),  # die ganze Serie an der Stelle der schwächeren Regel
        ("andere", "haekchen", None),
    ]
    assert schluessel(b.eintraege[0]) == ("serie", "folgen") and schluessel(b.eintraege[1]) == ("serie", "ganz")


def test_ganzes_ziel_deckt_folgen_ziel_derselben_serie_ab():
    s = sd("serie", folgen=("f1.mp3", "f2.mp3"))
    b = rechne([s], {"u1": zu(folge_ziel("serie", "f1.mp3")), "u2": zu(serie_ziel("serie"))})
    assert [(e["grund"], "folgen" in e) for e in b.eintraege] == [("tobie", False)]


def test_keine_stufe_immer_alte_ueberraschungs_serie_ist_eine_serie_wie_jede_und_aktionen_fallen_weg():
    """Ohne Überraschung (04.12.): HA kennt keine Stufe ``immer`` mehr; eine Serie mit dem Altwert ``typ`` steht nur aus den Gründen, die jede Serie hat."""
    serien = [sd("ue2", typ="ueberraschung", angelegt="2026-11-02T10:00:00Z"), sd("ue1", typ="ueberraschung", angelegt="2026-11-01T10:00:00Z"), sd("x")]
    b = rechne(serien, {"akt": zu({"typ": "aktion", "aktion": "status"}, "2026-11-01T10:00:00Z")})
    assert reihe(b) == []
    b = rechne(serien, {"u": zu(serie_ziel("ue2"), "2026-11-01T10:00:00Z")}, alter=None, neu_ab=None)
    assert reihe(b) == [("ue2", "tobie")]
    serien = [sd("ue", typ="ueberraschung", auf=True, am="2026-11-01T10:00:00Z", alter=2), sd("y")]
    assert reihe(rechne(serien, alter=18)) == [("ue", "haekchen")]


def test_leere_rechnung_hat_keine_eintraege_und_kein_immer():
    b = rechne([sd("a"), sd("b")], {}, neu_ab=None)
    assert b.eintraege == [] and b.fehlend == set()
    from custom_components.tobibox.const import GRUENDE

    assert GRUENDE == ("tobie", "haekchen", "alter", "neu") and "immer" not in GRUENDE


def test_ziele_auf_fehlende_serie_oder_folge_stehen_nicht_drin_sind_aber_fehlend():
    s = sd("da", folgen=("a.mp3",))
    b = rechne([s], {"u1": zu(serie_ziel("weg")), "u2": zu(folge_ziel("da", "nicht.mp3")), "u3": zu(folge_ziel("weg2", "x.mp3"))})
    assert b.eintraege == []
    assert b.fehlend == {("weg", "ganz"), ("da", "folgen"), ("weg2", "folgen")}


def test_altersgrenze_aus_gleich_und_ohne_alter():
    serien = [sd("a3", alter=3), sd("a4", alter=4), sd("ohne", alter=None)]
    assert rechne(serien, alter=None).eintraege == []  # F6: am Anfang aus
    assert [e["serie"] for e in rechne(serien, alter=3).eintraege] == ["a3"]  # genau die Grenze passt
    assert [e["serie"] for e in rechne(serien, alter=18).eintraege] == ["a3", "a4"]  # ohne Alter passt nie (S6)
    assert [e["serie"] for e in rechne(serien, alter=0).eintraege] == []


def test_neu_30_tage_stichtag_und_eingang_am():
    serien = [
        sd("frisch", angelegt="2026-12-10T10:00:00Z"),
        sd("vor_stichtag", angelegt="2026-11-20T10:00:00Z"),  # jünger als 30 Tage, aber vor ``neu_ab``
        sd("alt_mit_neuer_folge", angelegt="2026-09-01T10:00:00Z", folgen=("a.mp3", "b.mp3"), eingaenge=("2026-12-14T10:00:00Z",)),  # F1: die ganze Serie
        sd("zu_alt", angelegt="2026-12-01T10:00:00Z"),
    ]
    b = rechne(serien, jetzt=datetime(2026, 12, 20, 0, 0, tzinfo=UTC))
    assert [e["serie"] for e in b.eintraege] == ["alt_mit_neuer_folge", "frisch", "zu_alt"]
    assert all(e["grund"] == "neu" for e in b.eintraege)
    # Ablauf nach 30 Tagen (die Uhr ist ein Parameter): ``frisch`` (10.12.) fällt am 9.1. heraus, ``alt_mit_neuer_folge`` (14.12.) erst später
    b2 = rechne(serien, jetzt=datetime(2027, 1, 10, 0, 0, tzinfo=UTC))
    assert [e["serie"] for e in b2.eintraege] == ["alt_mit_neuer_folge"]
    assert rechne(serien, jetzt=datetime(2027, 2, 1, 0, 0, tzinfo=UTC)).eintraege == []
    # ohne Stichtag gilt nichts als neu
    assert rechne(serien, neu_ab=None).eintraege == []


def test_groesse_schaetzung_und_ordnerfolge():
    s = sd("serie", folgen=("a.mp3", "ordner"), groessen={"a.mp3": 1000, "ordner": 5000 + 4 * 4096})
    assert rechne([s], {"u": zu(serie_ziel("serie"))}).eintraege[0]["bytes"] == AUSWAHL_SERIE_JSON_BYTES + 1000 + 5000 + 4 * 4096


def test_ordnernamen_die_die_box_ablehnt_werden_weggelassen_und_melden_es():
    serien = [sd("ok"), sd("a", ordner="@weg"), sd("b", ordner="punkt/ordner"), sd("c", ordner="a" * 256), sd("d", ordner="Eingang"), sd("e", ordner="\udcff")]
    b = rechne(serien, {f"u{i}": zu(serie_ziel(s.id)) for i, s in enumerate(serien)})
    assert [e["serie"] for e in b.eintraege] == ["ok"]
    assert b.namen_weggelassen is True
    assert ordner_gueltig("Ordner mit Umlaut äöü") and not ordner_gueltig("") and not ordner_gueltig("..") and not ordner_gueltig("_x") and not ordner_gueltig("a\nb")
    assert folge_gueltig("ä.mp3") and not folge_gueltig("a/b.mp3") and not folge_gueltig("a\\b.mp3") and not folge_gueltig("\udcff.mp3")


def test_folgenname_mit_ungueltigem_utf8_wird_weggelassen_die_anderen_bleiben():
    s = sd("serie", folgen=("gut.mp3", "\udcff.mp3"))
    b = rechne([s], {"u1": zu(folge_ziel("serie", "gut.mp3")), "u2": zu(folge_ziel("serie", "\udcff.mp3"))})
    assert b.eintraege[0]["folgen"] == ["gut.mp3"] and b.namen_weggelassen is True
    n = baue_nachricht(b.eintraege, revision=5, liste_id="abc", gekuerzt_vorab=True)
    assert n.gekuerzt is True and json.loads(n.payload)["gekuerzt"] is True  # ``gekuerzt_vorab`` bleibt für einen gespeicherten, schon gekürzten Stand


def test_naechste_revision_ist_unix_zeit_mindestens_letzte_plus_eins():
    assert naechste_revision(JETZT, 0) == int(JETZT.timestamp())
    assert naechste_revision(JETZT, int(JETZT.timestamp())) == int(JETZT.timestamp()) + 1  # zweimal in derselben Sekunde
    assert naechste_revision(JETZT, int(JETZT.timestamp()) + 500) == int(JETZT.timestamp()) + 501  # Uhr ging zurück: nie kleiner
    assert naechste_revision(JETZT + timedelta(seconds=7), 100) == int(JETZT.timestamp()) + 7


def test_bytes_halten_ein_prozent_regel():
    alt = [{"serie": "a", "ordner": "a", "grund": "tobie", "bytes": 10_000}, {"serie": "b", "ordner": "b", "grund": "alter", "bytes": 0}]
    neu = [
        {"serie": "a", "ordner": "a", "grund": "tobie", "bytes": 10_100},  # genau 1 %: bleibt beim alten Wert
        {"serie": "b", "ordner": "b", "grund": "alter", "bytes": 5},  # alter Wert 0: jede Änderung zählt
        {"serie": "c", "ordner": "c", "grund": "neu", "bytes": 7},
    ]
    assert [e["bytes"] for e in bytes_halten(alt, neu)] == [10_000, 5, 7]
    neu[0]["bytes"] = 10_101  # mehr als 1 %
    assert bytes_halten(alt, neu)[0]["bytes"] == 10_101


def test_auswahl_id_ohne_bytes_aber_mit_reihenfolge_gruenden_ordner_folgen():
    a = {"serie": "a", "ordner": "a", "grund": "tobie", "bytes": 1}
    b = {"serie": "b", "ordner": "b", "grund": "neu", "bytes": 2, "folgen": ["x.mp3"]}
    ref = auswahl_id_von([a, b])
    assert len(ref) == 16
    assert auswahl_id_von([{**a, "bytes": 999}, b]) == ref
    assert auswahl_id_von([b, a]) != ref
    assert auswahl_id_von([{**a, "grund": "alter"}, b]) != ref
    assert auswahl_id_von([a, {**b, "folgen": ["y.mp3"]}]) != ref
    assert auswahl_id_von([a, {**b, "ordner": "anders"}]) != ref


def test_nachricht_ist_kompaktes_json_mit_umlauten():
    e = {"serie": "s", "ordner": "Kleiner Rabe äöü", "grund": "tobie", "bytes": 12}
    n = baue_nachricht([e], revision=1764547200, liste_id="a3f9c1e07b2d4856")
    assert " " not in n.payload.replace("Kleiner Rabe", "").replace(" äöü", "")  # keine Leerzeichen als Trenner
    assert "äöü" in n.payload and "\\u" not in n.payload
    daten = json.loads(n.payload)
    assert daten == {"v": 1, "revision": 1764547200, "liste_id": "a3f9c1e07b2d4856", "auswahl_id": n.auswahl_id, "gekuerzt": False, "eintraege": [e]}
    assert list(daten) == ["v", "revision", "liste_id", "auswahl_id", "gekuerzt", "eintraege"]


def test_kuerzen_bei_256_kib_mit_2000_eintraegen_und_langen_umlautnamen():
    eintraege = [
        {"serie": f"{i:012x}", "ordner": f"Die längsten Hörspiel-Übungen für müde Räuber {'ä' * 60} {i}", "grund": "neu", "bytes": 1000 + i} for i in range(2000)
    ]
    n = baue_nachricht(eintraege, revision=1764547200, liste_id="a3f9c1e07b2d4856")
    groesse = len(n.payload.encode("utf-8"))
    assert groesse <= AUSWAHL_MAX_BYTES
    assert n.gekuerzt is True and json.loads(n.payload)["gekuerzt"] is True
    assert 0 < len(n.eintraege) < 2000
    assert n.eintraege == eintraege[: len(n.eintraege)]  # gekürzt wird am Ende der Reihenfolge (niedrigster Vorrang)
    # genau so viele wie passen: mit einem Eintrag mehr wäre es zu groß
    mehr = baue_nachricht(eintraege[: len(n.eintraege) + 1], revision=1764547200, liste_id="a3f9c1e07b2d4856", max_bytes=10**9)
    assert len(mehr.payload.encode("utf-8")) > AUSWAHL_MAX_BYTES
    # ``auswahl_id`` gilt für das, was drinsteht
    assert n.auswahl_id == auswahl_id_von(n.eintraege)


def test_kleine_auswahl_wird_nicht_gekuerzt():
    eintraege = [{"serie": f"{i}", "ordner": f"o{i}", "grund": "alter", "bytes": 1} for i in range(100)]
    n = baue_nachricht(eintraege, revision=2, liste_id="x")
    assert n.gekuerzt is False and len(n.eintraege) == 100 and n.bytes_gesamt == 100


def test_box_stand_nur_vereinbarte_felder_und_geprueft():
    assert box_stand(None) is None and box_stand({}) is None and box_stand({"auswahl": None}) is None
    s = box_stand(
        {
            "auswahl": {
                "revision": 1764547200, "auswahl_id": "9c1f", "genommen": 120, "weggelassen_anzahl": 4, "weggelassen_ab": 118, "uebersprungen": [3, "x", -1, True],
                "weggelassen_beispiele": ["a"], "nicht_gefunden_anzahl": 1, "fehlt_mb": 3100,
                "wartet": {"revision": 1764547200, "bytes": 13200000000, "anzahl": 31, "grund": "auswahl"}, "abgelehnt": {"revision": 5, "grund": "liste_id_fremd"},
            }
        }
    )
    assert s is not None
    assert s["uebersprungen"] == [3] and s["weggelassen_ab"] == 118 and "weggelassen_beispiele" not in s
    assert s["wartet"] == {"revision": 1764547200, "bytes": 13200000000, "anzahl": 31, "grund": "auswahl"}
    assert s["abgelehnt"] == {"revision": 5, "grund": "liste_id_fremd"}
    kaputt = box_stand({"auswahl": {"revision": "x", "wartet": {"revision": 1}, "uebersprungen": "nein"}})
    assert kaputt is not None and kaputt["revision"] is None and kaputt["wartet"] is None and kaputt["uebersprungen"] == []


# --------------------------------------------------------------------------
# Teil 2: die Integration
# --------------------------------------------------------------------------


@pytest.fixture
async def bestand(integration, nas, lege_mp3, box_fabrik):
    """Serien ``rabe`` (a.mp3, b.mp3), ``zwei`` (c.mp3) und ``ue`` (d.mp3, mit Häkchen „Auf die Boxen“); Box ``box1`` online."""
    pfad = nas.serie("rabe", "rabe", "Der kleine Rabe", ["a.mp3", "b.mp3"])
    lege_mp3(pfad / "a.mp3")
    lege_mp3(pfad / "b.mp3")
    pfad2 = nas.serie("zwei", "zwei", "Zweite Serie", ["c.mp3"])
    lege_mp3(pfad2 / "c.mp3")
    pfad3 = nas.serie("ue", "ue", "Dritte Serie", ["d.mp3"], auf_boxen=True, auf_boxen_am="2026-10-01T10:00:00Z")
    lege_mp3(pfad3 / "d.mp3")
    await integration.medien.pruefen()
    box = box_fabrik("box1")
    await box.online()
    await box.status()
    return box


@pytest.fixture
async def admin(hass, bestand, hass_ws_client):
    return await hass_ws_client(hass)


@pytest.fixture
async def normal(hass, bestand, hass_ws_client):
    nutzer = await hass.auth.async_create_user("Normal", group_ids=[GROUP_ID_USER])
    refresh = await hass.auth.async_create_refresh_token(nutzer, CLIENT_ID)
    return await hass_ws_client(hass, hass.auth.async_create_access_token(refresh))


def veroeffentlichungen(box) -> list[dict[str, Any]]:
    return box.nachrichten("tobibox/auswahl")


def serien_der(nachricht: dict[str, Any]) -> list[tuple[str, str]]:
    return [(e["serie"], e["grund"]) for e in nachricht["eintraege"]]


async def tobie(hub, uid: str, ziel: dict[str, Any]) -> None:
    await hub.zuordnung_setzen(uid, ziel)


async def buendel_ablauf(hass, sekunden: int = 6) -> None:
    async_fire_time_changed(hass, jetzt_ha() + timedelta(seconds=sekunden))
    await hass.async_block_till_done()


async def test_erste_berechnung_veroeffentlicht_retained_und_setzt_neu_ab(hass, integration, bestand):
    box = bestand
    assert veroeffentlichungen(box) == []  # beim Start gab es noch keine Serie, die Änderungen der Bibliothek warten auf ihren Zeitgeber
    t0 = datetime(2026, 12, 15, 12, 0, tzinfo=UTC)
    assert await integration.auswahl.neu_berechnen(jetzt=t0) is True
    nachricht = veroeffentlichungen(box)[-1]
    assert nachricht["v"] == 1 and nachricht["revision"] == int(t0.timestamp())
    assert nachricht["liste_id"] == integration.store.konfig["liste_id"]
    assert serien_der(nachricht) == [("ue", "haekchen")]
    assert nachricht["gekuerzt"] is False and len(nachricht["auswahl_id"]) == 16
    assert nachricht["eintraege"][0]["bytes"] >= AUSWAHL_SERIE_JSON_BYTES
    thema, _, qos, retain = [v for v in box.veroeffentlicht() if v[0] == "tobibox/auswahl"][-1]
    assert (qos, retain) == (1, True)
    assert integration.auswahl.neu_ab is not None


async def test_zweimal_rechnen_ergibt_eine_revision(hass, integration, bestand):
    await tobie(integration, UID, {"typ": "serie", "serie": "rabe"})
    t0 = datetime(2026, 12, 15, 12, 0, tzinfo=UTC)
    await integration.auswahl.neu_berechnen(jetzt=t0)
    n1 = len(veroeffentlichungen(bestand))
    rev = integration.auswahl.revision
    assert await integration.auswahl.neu_berechnen(jetzt=t0 + timedelta(minutes=5)) is False
    assert await integration.auswahl_neu_berechnen() is False
    assert len(veroeffentlichungen(bestand)) == n1 and integration.auswahl.revision == rev


async def test_revision_unix_zeit_mindestens_letzte_plus_eins_und_nach_verlust_der_datei(hass, integration, bestand):  # noqa: PLR0915
    t0 = datetime(2026, 12, 15, 12, 0, tzinfo=UTC)
    await integration.auswahl.neu_berechnen(jetzt=t0)
    r1 = integration.auswahl.revision
    assert r1 == int(t0.timestamp())
    await tobie(integration, UID, {"typ": "serie", "serie": "rabe"})  # ändert die Konfiguration: rechnet sofort (mit der echten Uhr)
    r2 = integration.auswahl.revision
    assert r2 > r1
    await integration.auswahl.neu_berechnen(jetzt=t0)  # keine Änderung: keine neue Revision
    assert integration.auswahl.revision == r2
    # gleiche Sekunde, noch eine Änderung: mindestens letzte + 1
    await integration.medien.serie_auf_boxen_setzen("zwei", True)
    assert integration.auswahl.revision >= r2 + 1
    # Verlust von ``auswahl.json``: eine frische Auswahl ohne Datei rechnet aus der Uhr und bleibt über der Revision, die die Box schon kennt
    letzte_der_box = integration.auswahl.revision
    Path(hass.config.path("tobibox", "auswahl.json")).unlink()
    Path(hass.config.path("tobibox", "auswahl.json.bak")).unlink()  # beide weg, und noch nie etwas gesehen (keine zurückgehaltene Nachricht): Erstinstallation
    integration.auswahl = neue = Auswahl(integration)
    await neue.async_laden()
    assert neue.revision == 0 and neue.veroeffentlicht is None and neue.neu_ab is None
    spaeter = datetime.fromtimestamp(letzte_der_box, UTC) + timedelta(minutes=1)
    assert await neue.neu_berechnen(jetzt=spaeter) is True
    assert neue.revision == int(spaeter.timestamp()) > letzte_der_box
    assert veroeffentlichungen(bestand)[-1]["revision"] == neue.revision and neue.neu_ab == iso(spaeter)  # ``neu_ab`` beginnt neu (Design 4.6)


async def test_keine_berechnung_ohne_gueltige_pruefung_und_ohne_zustand_ok(hass, integration, bestand):
    box = bestand
    medien = integration.medien
    integration.auswahl.neu_ab = None  # der Start hat ihn schon gesetzt
    gepr = medien.geprueft_am
    medien.geprueft_am = None
    assert await integration.auswahl_neu_berechnen() is False
    medien.geprueft_am = gepr
    zustand = integration.store.zustand
    for schlecht in ("leer_neu", "export_neuer"):
        integration.store.zustand = schlecht
        assert await integration.auswahl_neu_berechnen() is False
    integration.store.zustand = zustand
    assert veroeffentlichungen(box) == []
    assert integration.auswahl.neu_ab is None  # nicht einmal der Stichtag wird gesetzt
    assert await integration.auswahl_neu_berechnen() is True


async def test_leere_auswahl_wird_nicht_veroeffentlicht(hass, integration, nas, box_fabrik):
    await integration.medien.pruefen()
    box = box_fabrik("box1")
    assert await integration.auswahl_neu_berechnen() is False
    assert veroeffentlichungen(box) == [] and integration.auswahl.veroeffentlicht is None


async def test_entfernen_erst_nach_zwei_pruefungen(hass, integration, nas, bestand):
    box = bestand
    await integration.medien.serie_auf_boxen_setzen("zwei", True)
    await tobie(integration, UID, {"typ": "serie", "serie": "rabe"})
    assert ("zwei", "haekchen") in serien_der(veroeffentlichungen(box)[-1])
    rev = integration.auswahl.revision
    shutil.rmtree(nas.medien / "zwei")  # das NAS liefert die Serie nicht mehr
    await integration.medien.pruefen()
    assert "zwei" not in integration.medien.serien
    assert await integration.auswahl.neu_berechnen(pruefung=True) is False  # erste Prüfung: bleibt
    assert integration.auswahl.fehlt == {"zwei|ganz": 1} and integration.auswahl.revision == rev
    assert await integration.auswahl.neu_berechnen(jetzt=jetzt_ha() + timedelta(minutes=1)) is False  # eine Berechnung ohne Prüfung zählt nicht
    assert integration.auswahl.fehlt == {"zwei|ganz": 1}
    assert await integration.auswahl.neu_berechnen(pruefung=True) is True  # zweite Prüfung in Folge: weg
    assert ("zwei", "haekchen") not in serien_der(veroeffentlichungen(box)[-1])
    assert integration.auswahl.fehlt == {}


async def test_zaehler_beginnt_von_vorn_wenn_der_eintrag_zurueckkommt(hass, integration, nas, bestand):
    await integration.medien.serie_auf_boxen_setzen("zwei", True)
    ordner = nas.medien / "zwei"
    ziel = nas.basis / "zwei_weg"
    ordner.rename(ziel)
    await integration.medien.pruefen()
    await integration.auswahl.neu_berechnen(pruefung=True)
    assert integration.auswahl.fehlt == {"zwei|ganz": 1}
    ziel.rename(ordner)
    await integration.medien.pruefen()
    await integration.auswahl.neu_berechnen(pruefung=True)
    assert integration.auswahl.fehlt == {}
    ordner.rename(ziel)
    await integration.medien.pruefen()
    await integration.auswahl.neu_berechnen(pruefung=True)
    assert integration.auswahl.fehlt == {"zwei|ganz": 1}  # nicht „zwei in Folge“: es zählt von vorn


async def test_pruefung_ueber_den_zeitgeber_zaehlt_einmal(hass, integration, nas, bestand):
    await integration.medien.serie_auf_boxen_setzen("zwei", True)
    shutil.rmtree(nas.medien / "zwei")
    await integration.medien.pruefen()
    await buendel_ablauf(hass)  # Änderungen der Bibliothek werden etwa 5 s gebündelt
    assert integration.auswahl.fehlt == {"zwei|ganz": 1}
    await integration.medien.pruefen()
    await buendel_ablauf(hass, 12)
    assert integration.auswahl.fehlt == {}
    assert ("zwei", "haekchen") not in [(e["serie"], e["grund"]) for e in integration.auswahl.veroeffentlicht["eintraege"]]


async def test_sichere_gruende_wirken_sofort(hass, integration, nas, bestand):
    await integration.medien.serie_auf_boxen_setzen("zwei", True)
    await integration.medien.serie_auf_boxen_setzen("rabe", True)
    assert {"zwei", "rabe"} <= integration.auswahl.serien_in_auswahl()
    await integration.medien.serie_loeschen("zwei", False, None)  # Papierkorb
    assert await integration.auswahl.neu_berechnen() is True  # ohne ``pruefung``: das Löschen durch HA selbst ist ein sicherer Grund
    assert "zwei" not in integration.auswahl.serien_in_auswahl()
    assert integration.auswahl.fehlt == {}
    # Zusammenführen: ``rabe`` (Quelle, mit Häkchen) geht in eine neue Serie
    await integration.medien.serie_anlegen("Ziel")
    ziel = next(i.serie.id for i in integration.medien.serien.values() if i.serie.name == "Ziel")
    await integration.medien.serien_zusammenfuehren("rabe", ziel, True, None, None)
    await integration.auswahl.neu_berechnen()
    assert "rabe" not in integration.auswahl.serien_in_auswahl() and ziel in integration.auswahl.serien_in_auswahl()  # das Häkchen wanderte


async def test_regel_trifft_nicht_mehr_zu_wirkt_sofort(hass, integration, nas, bestand):
    await integration.medien.serie_auf_boxen_setzen("zwei", True)
    assert "zwei" in integration.auswahl.serien_in_auswahl()
    await integration.medien.serie_auf_boxen_setzen("zwei", False)
    assert "zwei" not in integration.auswahl.serien_in_auswahl()
    await tobie(integration, UID, {"typ": "serie", "serie": "rabe"})
    assert "rabe" in integration.auswahl.serien_in_auswahl()
    await integration.zuordnung_entfernen(UID)
    assert "rabe" not in integration.auswahl.serien_in_auswahl()


async def test_pruefung_mit_unlesbarem_ordner_aendert_nichts(hass, integration, nas, bestand):
    await integration.medien.serie_auf_boxen_setzen("zwei", True)
    rev = integration.auswahl.revision
    original = integration.medien._schnelle_id

    def kaputt(ordner: str) -> str:
        if ordner == "zwei":
            raise OSError("nicht lesbar")
        return original(ordner)

    with patch.object(integration.medien, "_schnelle_id", kaputt):
        for _ in range(3):  # beliebig viele solche Prüfungen
            await integration.medien.pruefen()
            assert integration.medien.unlesbare_ordner == {"zwei"} and "zwei" not in integration.medien.serien
            assert await integration.auswahl.neu_berechnen(pruefung=True) is False
    assert integration.auswahl.revision == rev and integration.auswahl.fehlt == {}  # der unlesbare Ordner zählt nicht als „fehlt“
    assert ("zwei", "haekchen") in [(e["serie"], e["grund"]) for e in integration.auswahl.veroeffentlicht["eintraege"]]
    await integration.medien.pruefen()  # wieder lesbar
    assert integration.medien.unlesbare_ordner == set()
    assert await integration.auswahl.neu_berechnen(pruefung=True) is False
    assert integration.auswahl.fehlt == {}


async def test_aenderung_der_konfiguration_rechnet_sofort_und_bibliothek_gebuendelt(hass, integration, nas, bestand):
    box = bestand
    await integration.auswahl.neu_berechnen()
    n0 = len(veroeffentlichungen(box))
    await tobie(integration, UID, {"typ": "serie", "serie": "rabe"})
    assert len(veroeffentlichungen(box)) == n0 + 1  # sofort (S3)
    assert ("rabe", "tobie") in serien_der(veroeffentlichungen(box)[-1])
    # Bibliothek: noch nichts, bis der Zeitgeber läuft
    integration.auswahl.neu_ab = iso(jetzt_ha() - timedelta(hours=1))
    nas.serie("neu_ordner", "neu_ordner", "Neu", [], angelegt_am=iso(jetzt_ha()))
    await integration.medien.pruefen()
    assert len(veroeffentlichungen(box)) == n0 + 1
    await buendel_ablauf(hass)
    assert "neu_ordner" in [e["serie"] for e in veroeffentlichungen(box)[-1]["eintraege"]]


async def test_liste_neu_ausrollen_und_aus_export_rechnen_neu_nie_aus_datei(hass, integration, nas, bestand):
    box = bestand
    await integration.medien.serie_auf_boxen_setzen("zwei", True)
    alt = veroeffentlichungen(box)[-1]
    erg = await integration.liste_neu_ausrollen()
    neu = veroeffentlichungen(box)[-1]
    assert neu["liste_id"] == erg["konfig"]["liste_id"] != alt["liste_id"]
    assert neu["revision"] > alt["revision"] and serien_der(neu) == serien_der(alt)  # gleiche Einträge, aber neue Listen-ID: neue Revision
    await integration.konfig_aus_export()
    nach_export = veroeffentlichungen(box)[-1]
    assert nach_export["liste_id"] == integration.store.konfig["liste_id"] != neu["liste_id"] and nach_export["revision"] > neu["revision"]
    assert not list(nas.export.glob("*auswahl*"))  # sie wird nie exportiert


async def test_auswahl_json_wird_atomar_geschrieben_und_gelesen(hass, integration, nas, bestand):
    await integration.medien.serie_auf_boxen_setzen("zwei", True)
    pfad = Path(hass.config.path("tobibox", "auswahl.json"))
    assert pfad.exists() and not list(pfad.parent.glob("*.tmp"))
    daten = json.loads(pfad.read_text(encoding="utf-8"))
    assert list(daten)[0] == "schema_version" and daten["schema_version"] == 1
    assert daten["auswahl_alter"] is None and daten["revision"] == integration.auswahl.revision
    assert daten["neu_ab"] == integration.auswahl.neu_ab and daten["liste_id"] == integration.store.konfig["liste_id"]
    assert daten["ausstehend"] is False and daten["veroeffentlicht"]["eintraege"] == integration.auswahl.veroeffentlicht["eintraege"]
    neu = Auswahl(integration)
    await neu.async_laden()
    assert neu.revision == integration.auswahl.revision and neu.neu_ab == integration.auswahl.neu_ab
    assert neu.veroeffentlicht == integration.auswahl.veroeffentlicht and neu.grund_von("zwei") == ("haekchen", "ganz")
    # kaputte Datei, aber ``.bak`` ist da (CH-1): der Stand kommt aus der ``.bak``, kein Absturz
    pfad.write_text("{kaputt", encoding="utf-8")
    leer = Auswahl(integration)
    await leer.async_laden()
    assert leer.revision > 0 and leer.veroeffentlicht is not None and leer._verloren is False
    # beide kaputt: Vorgaben, Zustand „verloren“, kein Absturz
    pfad.with_name("auswahl.json.bak").write_text("{auch kaputt", encoding="utf-8")
    leer = Auswahl(integration)
    await leer.async_laden()
    assert leer.revision == 0 and leer.neu_ab is None and leer.veroeffentlicht is None and leer.alter is None and leer._verloren is True


async def test_neu_ab_wird_einmal_gesetzt_und_nie_geaendert(hass, integration, bestand):
    t0 = datetime(2026, 12, 15, 12, 0, tzinfo=UTC)
    integration.auswahl.neu_ab = None  # der Start hat ihn schon gesetzt
    await integration.auswahl.neu_berechnen(jetzt=t0)
    assert integration.auswahl.neu_ab == iso(t0)
    await integration.medien.serie_auf_boxen_setzen("zwei", True)
    await integration.auswahl.neu_berechnen(jetzt=t0 + timedelta(days=3))
    assert integration.auswahl.neu_ab == iso(t0)


async def test_neu_ablauf_nach_30_tagen_ueber_den_taeglichen_lauf(hass, integration, nas, bestand):
    t0 = datetime(2026, 12, 1, 0, 0, tzinfo=UTC)
    integration.auswahl.neu_ab = iso(t0)  # Stichtag vor dem Test-Eingang
    await integration.auswahl.neu_berechnen(jetzt=t0)
    jungserie = integration.medien.serien["zwei"].serie
    jungserie.angelegt_am = "2026-12-02T10:00:00Z"
    assert await integration.auswahl.neu_berechnen(jetzt=t0 + timedelta(days=5)) is True
    assert ("zwei", "neu") in [(e["serie"], e["grund"]) for e in integration.auswahl.veroeffentlicht["eintraege"]]
    # die Zeit vergeht: nach 30 Tagen fällt es heraus, ohne dass sich sonst etwas änderte (der tägliche Lauf)
    assert await integration.auswahl.neu_berechnen(jetzt=datetime(2027, 1, 5, 0, 0, tzinfo=UTC)) is True
    assert "zwei" not in integration.auswahl.serien_in_auswahl()


async def test_nicht_bestaetigte_veroeffentlichung_wird_nachgeholt(hass, integration, bestand):
    box = bestand
    with patch.object(integration.mqtt, "_sende", return_value=False):
        assert await integration.auswahl.neu_berechnen() is True
    assert integration.auswahl.ausstehend is True
    assert veroeffentlichungen(box) == []
    rev = integration.auswahl.revision
    await integration.nachholen()
    assert integration.auswahl.ausstehend is False
    assert veroeffentlichungen(box)[-1]["revision"] == rev  # dieselbe Revision, kein neuer Stand
    n = len(veroeffentlichungen(box))
    await integration.nachholen()
    assert len(veroeffentlichungen(box)) == n


async def test_ausstehende_veroeffentlichung_wird_beim_naechsten_rechnen_nachgeholt(hass, integration, bestand):
    """Beim Start von HA läuft ``nachholen`` vor der ersten Prüfung (``bereit`` ist falsch): die erste Berechnung danach holt es nach."""
    box = bestand
    with patch.object(integration.mqtt, "_sende", return_value=False):
        await integration.auswahl.neu_berechnen()
    rev = integration.auswahl.revision
    assert integration.auswahl.ausstehend is True and veroeffentlichungen(box) == []
    assert await integration.auswahl.neu_berechnen() is False  # keine neue Revision ...
    assert integration.auswahl.ausstehend is False and veroeffentlichungen(box)[-1]["revision"] == rev  # ... aber dieselbe Revision geht jetzt hinaus
    n = len(veroeffentlichungen(box))
    await integration.auswahl.neu_berechnen()
    assert len(veroeffentlichungen(box)) == n


async def test_ausstehend_ueberlebt_den_neustart_ueber_auswahl_json(hass, integration, bestand):
    with patch.object(integration.mqtt, "_sende", return_value=False):
        await integration.auswahl.neu_berechnen()
    neu = Auswahl(integration)
    await neu.async_laden()
    assert neu.ausstehend is True and neu.revision == integration.auswahl.revision


async def test_gelernter_tobie_steht_sofort_in_der_auswahl(hass, integration, bestand):
    box = bestand
    await integration.auswahl.neu_berechnen()
    v = await integration.lernmodus.start("box1", {"typ": "serie", "serie": "rabe"}, "Rabe aus Holz")
    await box.unbekannt(UID, art="gelernt", befehl_id=v["befehl_id"])
    assert UID in integration.store.konfig["zuordnungen"]
    assert ("rabe", "tobie") in serien_der(veroeffentlichungen(box)[-1])  # S3: ohne auf den Zeitgeber zu warten
    assert veroeffentlichungen(box)[-1]["liste_id"] == integration.store.konfig["liste_id"]


async def test_vorgemerkter_tobie_steht_sofort_in_der_auswahl(hass, integration, admin, bestand):
    box = bestand
    await integration.auswahl.neu_berechnen()
    await ok(admin, "warteschlange/set", box="box1", ziel={"typ": "folge", "serie": "rabe", "folge": "b.mp3"})
    assert "rabe" not in integration.auswahl.serien_in_auswahl()  # noch kein Tobie
    await box.unbekannt(UID)  # der nächste neue Tobie trifft die Vormerkung
    assert integration.store.konfig["zuordnungen"][UID]["ziel"]["folge"] == "b.mp3"
    letzte = veroeffentlichungen(box)[-1]
    assert [(e["serie"], e["grund"], e.get("folgen")) for e in letzte["eintraege"]] == [("rabe", "tobie", ["b.mp3"]), ("ue", "haekchen", None)]


async def test_folge_verschieben_sendet_keine_auswahl_mit_halb_umgezogenem_ziel(hass, integration, admin, bestand):
    box = bestand
    await tobie(integration, UID, {"typ": "folge", "serie": "rabe", "folge": "a.mp3"})
    n = len(veroeffentlichungen(box))
    await ok(admin, "folge/verschieben", serie_id="rabe", folge="a.mp3", ziel_serie_id="zwei", tobies_bestaetigt=True)
    neue = veroeffentlichungen(box)[n:]
    assert len(neue) == 1  # genau eine Revision für den ganzen Umzug, nicht erst ein Zwischenstand
    assert [(e["serie"], e["grund"], e.get("folgen")) for e in neue[0]["eintraege"]] == [("zwei", "tobie", ["a.mp3"]), ("ue", "haekchen", None)]


async def test_nachholen_rechnet_neu_wenn_die_liste_id_nicht_mehr_passt(hass, integration, bestand):
    await integration.auswahl.neu_berechnen()
    integration.auswahl.veroeffentlicht = {**integration.auswahl.veroeffentlicht, "liste_id": "alte-liste"}
    await integration.nachholen()
    assert integration.auswahl.veroeffentlicht["liste_id"] == integration.store.konfig["liste_id"]


async def test_gekuerzt_in_der_integration(hass, integration, nas, bestand, monkeypatch):
    for i in range(30):
        nas.serie(f"serie{i:02d}", f"serie{i:02d}", f"Serie {i}", [])
    await integration.medien.pruefen()
    for i in range(30):
        await integration.medien.serie_auf_boxen_setzen(f"serie{i:02d}", True)
    import custom_components.tobibox.auswahl as modul

    orig = modul.baue_nachricht
    monkeypatch.setattr(modul, "baue_nachricht", lambda e, **kw: orig(e, **{**kw, "max_bytes": 1500}))
    await integration.auswahl.neu_berechnen()
    v = integration.auswahl.veroeffentlicht
    assert v["gekuerzt"] is True and 0 < len(v["eintraege"]) < 31
    assert integration.auswahl.zusammenfassung()["gekuerzt"] is True


# --------------------------------------------------------------------------
# Befehl 67: serie/auf_boxen_setzen
# --------------------------------------------------------------------------


async def test_befehl_67_setzt_und_nimmt_das_haekchen(hass, integration, admin, nas):
    r = await ok(admin, "serie/auf_boxen_setzen", serie_id="zwei", auf_boxen=True)
    s = r["serie"]
    assert s["auf_boxen"] is True and s["auswahl_grund"] == "haekchen" and s["auswahl_umfang"] == "ganz"
    daten = nas.serie_json("zwei")
    assert daten["auf_boxen"] is True and daten["auf_boxen_am"].endswith("Z")
    am = daten["auf_boxen_am"]
    stand_mit = s["stand"]
    # idempotent: gleiche Antwort, ``auf_boxen_am`` bleibt, keine neue Revision
    rev = integration.auswahl.revision
    r2 = await ok(admin, "serie/auf_boxen_setzen", serie_id="zwei", auf_boxen=True)
    assert nas.serie_json("zwei")["auf_boxen_am"] == am and integration.auswahl.revision == rev and r2["serie"]["stand"] == stand_mit
    # die Konfiguration bleibt unberührt
    assert integration.store.konfig["revision"] == 1
    # nehmen
    r3 = await ok(admin, "serie/auf_boxen_setzen", serie_id="zwei", auf_boxen=False)
    assert r3["serie"]["auf_boxen"] is False and "auswahl_grund" not in r3["serie"] and r3["serie"]["stand"] != stand_mit
    assert "auf_boxen" not in nas.serie_json("zwei") and "auf_boxen_am" not in nas.serie_json("zwei")
    assert integration.auswahl.revision > rev


async def test_leere_rechnung_veroeffentlicht_nichts_und_zeigt_keine_eintraege(hass, integration, admin, bestand, ereignisse):
    """Ohne Überraschung (OH3): ergibt die Rechnung keine Einträge, geht nichts hinaus (die Box behält ihren Stand); HA meldet 0 Einträge statt des alten Stands."""
    box = bestand
    await integration.auswahl.neu_berechnen()
    nachrichten = veroeffentlichungen(box)
    n, rev = len(nachrichten), integration.auswahl.revision
    assert serien_der(nachrichten[-1]) == [("ue", "haekchen")] and integration.auswahl.zusammenfassung()["anzahl"] == 1
    assert all(e["grund"] != "immer" for m in nachrichten for e in m["eintraege"])  # HA sendet den Grund ``immer`` nicht mehr
    ereignisse.clear()
    await ok(admin, "serie/auf_boxen_setzen", serie_id="ue", auf_boxen=False)  # das letzte Häkchen weg: keine Einträge
    assert len(veroeffentlichungen(box)) == n and integration.auswahl.revision == rev  # nichts veröffentlicht
    z = integration.auswahl.zusammenfassung()
    assert z["anzahl"] == 0 and z["bytes"] == 0
    assert integration.auswahl.serien_in_auswahl() == set()
    assert (await ok(admin, "einstellungen/get"))["auswahl"]["anzahl"] == 0
    assert (await ok(admin, "serien/list", filter=["auf_boxen"]))["serien"] == []
    await asyncio.sleep(1.1)  # Bündelfenster der Ereignisse: das zurückgehaltene ``geaendert`` kommt danach
    await hass.async_block_till_done()
    assert [e["daten"]["anzahl"] for e in ereignisse if e["thema"] == "auswahl" and e["art"] == "geaendert"][-1:] == [0]
    await ok(admin, "serie/auf_boxen_setzen", serie_id="ue", auf_boxen=True)  # wieder derselbe Eintrag: die Seite zeigt ihn wieder, die Box hat ihn schon (keine neue Revision)
    assert len(veroeffentlichungen(box)) == n and integration.auswahl.revision == rev and integration.auswahl.zusammenfassung()["anzahl"] == 1
    assert integration.auswahl.serien_in_auswahl() == {"ue"}


async def test_befehl_67_fehler_und_strenges_schema(hass, integration, admin, normal, nas):
    assert await fehler(admin, "serie/auf_boxen_setzen", serie_id="gibtsnicht", auf_boxen=True) == "serie_nicht_gefunden"
    assert await fehler(admin, "serie/auf_boxen_setzen", serie_id="zwei", auf_boxen="true") == "invalid_format"
    assert await fehler(admin, "serie/auf_boxen_setzen", serie_id="zwei", auf_boxen=1) == "invalid_format"
    assert await fehler(admin, "serie/auf_boxen_setzen", serie_id="zwei") == "invalid_format"
    await ok(normal, "serie/auf_boxen_setzen", serie_id="zwei", auf_boxen=True)  # alltag: jeder angemeldete Benutzer


async def test_befehl_67_schreibfehler_und_medien_nicht_erreichbar(hass, integration, admin, nas):
    with patch("custom_components.tobibox.media.schreibe_serie", side_effect=OSError("voll")):
        assert await fehler(admin, "serie/auf_boxen_setzen", serie_id="zwei", auf_boxen=True) == "medien_schreibfehler"
    assert "auf_boxen" not in nas.serie_json("zwei")
    shutil.move(nas.medien, nas.basis / "medien_weg")
    try:
        assert await fehler(admin, "serie/auf_boxen_setzen", serie_id="zwei", auf_boxen=True) == "medien_nicht_erreichbar"
    finally:
        shutil.move(nas.basis / "medien_weg", nas.medien)


async def test_befehl_67_mengenschutz_nur_fuer_nicht_admins_gleicher_zaehler_wie_die_liste(hass, integration, admin, normal, nas):
    for i in range(30):
        await ok(normal, "serie/auf_boxen_setzen", serie_id="zwei", auf_boxen=(i % 2 == 0))
    assert await fehler(normal, "serie/auf_boxen_setzen", serie_id="zwei", auf_boxen=True) == "zu_viele_aenderungen"
    assert await fehler(normal, "einstellungen/set", gute_nacht={"timer_min": 21, "ausblenden_s": 30}) == "zu_viele_aenderungen"  # derselbe Zähler
    await ok(admin, "serie/auf_boxen_setzen", serie_id="zwei", auf_boxen=True)  # Administratoren sind ausgenommen


async def test_befehl_67_stand_aendert_sich_nur_mit_haekchen(hass, integration, admin, nas):
    vorher = (await ok(admin, "serie/get", serie_id="zwei"))["stand"]
    await ok(admin, "serie/auf_boxen_setzen", serie_id="zwei", auf_boxen=True)
    mit = (await ok(admin, "serie/get", serie_id="zwei"))["stand"]
    assert mit != vorher
    await ok(admin, "serie/auf_boxen_setzen", serie_id="zwei", auf_boxen=False)
    assert (await ok(admin, "serie/get", serie_id="zwei"))["stand"] == vorher  # ohne Häkchen der alte Fingerabdruck


async def test_serie_json_felder_ungueltig_gelten_als_fehlend_und_unbekanntes_bleibt(hass, integration, nas):
    from custom_components.tobibox.media import serie_aus_json

    basis = {"schema_version": 1, "id": "x", "name": "X", "typ": "normal", "folgen": ["a.mp3"], "angelegt_am": "2026-11-01T10:00:00Z"}
    s = serie_aus_json({**basis, "auf_boxen": "ja", "auf_boxen_am": "2026-11-02T10:00:00Z", "zukunft": 1}, "x")
    assert s is not None and s.auf_boxen is False and s.auf_boxen_am is None and s.extra == {"zukunft": 1}
    s = serie_aus_json({**basis, "auf_boxen": True, "auf_boxen_am": "kein Datum", "folgen_info": {"a.mp3": {"eingang_am": "gestern", "anzeige": "A"}}}, "x")
    assert s.auf_boxen is True and s.auf_boxen_am is None and s.folgen_info == {"a.mp3": {"anzeige": "A"}}  # ``eingang_am`` ungültig = fehlt
    s = serie_aus_json({**basis, "auf_boxen": True, "auf_boxen_am": "2026-11-02T10:00:00Z", "folgen_info": {"a.mp3": {"eingang_am": "2026-11-03T10:00:00Z"}}}, "x")
    assert s.to_json()["auf_boxen"] is True and s.to_json()["auf_boxen_am"] == "2026-11-02T10:00:00Z"
    assert s.to_json()["folgen_info"]["a.mp3"]["eingang_am"] == "2026-11-03T10:00:00Z"


async def test_zusammenfuehren_mit_haekchen_aelteres_am_gewinnt(hass, integration, admin, nas, lege_mp3):
    nas.serie("q", "q", "Quelle", ["q.mp3"], auf_boxen=True, auf_boxen_am="2026-11-10T10:00:00Z")
    lege_mp3(nas.medien / "q" / "q.mp3")
    nas.serie("z", "z", "Ziel", ["z.mp3"], auf_boxen=True, auf_boxen_am="2026-11-20T10:00:00Z")
    lege_mp3(nas.medien / "z" / "z.mp3")
    nas.serie("o", "o", "Ohne", ["o.mp3"])
    lege_mp3(nas.medien / "o" / "o.mp3")
    await integration.medien.pruefen()
    await ok(admin, "serien/zusammenfuehren", quelle_id="q", ziel_id="z", tobies_bestaetigt=True)
    assert nas.serie_json("z")["auf_boxen"] is True and nas.serie_json("z")["auf_boxen_am"] == "2026-11-10T10:00:00Z"
    await ok(admin, "serien/zusammenfuehren", quelle_id="z", ziel_id="o", tobies_bestaetigt=True)  # Quelle mit Häkchen, Ziel ohne: das Ziel bekommt es
    assert nas.serie_json("o")["auf_boxen"] is True and nas.serie_json("o")["auf_boxen_am"] == "2026-11-10T10:00:00Z"


async def test_papierkorb_nimmt_das_haekchen_mit_und_bringt_es_zurueck(hass, integration, admin, nas):
    await ok(admin, "serie/auf_boxen_setzen", serie_id="zwei", auf_boxen=True)
    r = await ok(admin, "serie/delete", serie_id="zwei")
    await integration.auswahl.neu_berechnen()  # Papierkorb ist ein sicherer Grund: sofort, ohne zwei Prüfungen
    assert "zwei" not in integration.auswahl.serien_in_auswahl()
    eintrag_id = r["eintrag"]["id"]
    await ok(admin, "papierkorb/restore", eintrag_id=eintrag_id)
    assert nas.serie_json("zwei")["auf_boxen"] is True
    await integration.auswahl.neu_berechnen()
    assert "zwei" in integration.auswahl.serien_in_auswahl()  # Hinzufügen wirkt sofort


# --------------------------------------------------------------------------
# eingang_am
# --------------------------------------------------------------------------


async def test_pruefung_setzt_eingang_am_fuer_von_hand_abgelegte_folgen_nicht_fuer_bestehende(hass, integration, nas, lege_mp3):
    pfad = nas.serie("alt", "alt", "Alt", ["a.mp3"])
    lege_mp3(pfad / "a.mp3")
    await integration.medien.pruefen()
    assert "eingang_am" not in nas.serie_json("alt").get("folgen_info", {}).get("a.mp3", {})  # eine bestehende Folge gilt als alt (nur in der Antwort der Prüfung)
    lege_mp3(pfad / "b.mp3")
    await integration.medien.pruefen()
    info = nas.serie_json("alt")["folgen_info"]
    assert info["b.mp3"]["eingang_am"].endswith("Z") and "eingang_am" not in info.get("a.mp3", {})
    assert info["b.mp3"]["eingang_am"] >= "2026-12-01T00:00:00Z"


@braucht_ffmpeg
async def test_einsortieren_setzt_eingang_am_in_neuer_und_bestehender_serie(hass, integration, nas, audio):
    from .test_eingang import sortiere

    audio(nas.eingang / "Hörspiel X" / "k1.mp3", album="Hörspiel X", album_artist="Autor B", track="1/1", title="Eins")
    await sortiere(integration)
    ordner = next(d for d in nas.medien.iterdir() if (d / "serie.json").exists())
    daten = json.loads((ordner / "serie.json").read_text(encoding="utf-8"))
    eins = [i for i in daten["folgen_info"].values()]
    assert len(eins) == 1 and eins[0]["eingang_am"].endswith("Z")
    audio(nas.eingang / "Hörspiel Y" / "k1.mp3", album="Hörspiel Y", album_artist="Autor B", track="1/1", title="Zwei", frequenz=500)
    await sortiere(integration)
    daten = json.loads((ordner / "serie.json").read_text(encoding="utf-8"))
    assert len(daten["folgen_info"]) == 2 and all(i["eingang_am"].endswith("Z") for i in daten["folgen_info"].values())


# --------------------------------------------------------------------------
# Befehl 68: auswahl/loeschen_bestaetigen
# --------------------------------------------------------------------------

WARTET = {"revision": 1764547200, "bytes": 13_200_000_000, "anzahl": 31, "grund": "auswahl"}


def status_mit(wartet: dict[str, Any] | None) -> dict[str, Any]:
    return {
        "auswahl": {
            "revision": 1764547200, "auswahl_id": "9c1f", "genommen": 120, "weggelassen_anzahl": 4, "weggelassen_ab": 118, "uebersprungen": [3],
            "weggelassen_beispiele": ["x"], "nicht_gefunden_anzahl": 0, "fehlt_mb": 3100, "wartet": wartet, "abgelehnt": None,
        }
    }


async def test_befehl_68_schickt_loeschen_bestaetigen_an_die_box(hass, integration, admin, normal, bestand):
    box = bestand
    await box.status(**status_mit(WARTET))
    felder = {"box": "box1", "revision": WARTET["revision"], "bytes": WARTET["bytes"], "anzahl": WARTET["anzahl"]}
    assert await fehler(normal, "auswahl/loeschen_bestaetigen", **felder) == "unauthorized"  # Entscheidung O4: nur admin
    assert box.befehle("loeschen_bestaetigen") == []
    assert await ok(admin, "auswahl/loeschen_bestaetigen", **felder) == {}
    befehle = box.befehle("loeschen_bestaetigen")
    assert len(befehle) == 1
    b = befehle[0]
    assert b["ttl_s"] == 120 and b["daten"] == {"revision": WARTET["revision"], "bytes": WARTET["bytes"], "anzahl": WARTET["anzahl"]}
    assert b["id"] and b["erzeugt"] and b["v"] == 1
    thema, _, _, retain = [v for v in box.veroeffentlicht() if v[0] == "tobibox/box1/cmd"][-1]
    assert retain is False


async def test_befehl_68_fehlercodes(hass, integration, admin, bestand, box_fabrik):
    box = bestand
    felder = {"box": "box1", "revision": WARTET["revision"], "bytes": WARTET["bytes"], "anzahl": WARTET["anzahl"]}
    assert await fehler(admin, "auswahl/loeschen_bestaetigen", **felder) == "nichts_wartet"  # die Box meldet nichts
    await box.status(**status_mit(None))
    assert await fehler(admin, "auswahl/loeschen_bestaetigen", **felder) == "nichts_wartet"
    await box.status(**status_mit(WARTET))
    for abweichung in ({"revision": WARTET["revision"] + 1}, {"bytes": WARTET["bytes"] + 1}, {"anzahl": WARTET["anzahl"] - 1}):
        assert await fehler(admin, "auswahl/loeschen_bestaetigen", **{**felder, **abweichung}) == "stand_veraltet"
    assert await fehler(admin, "auswahl/loeschen_bestaetigen", **{**felder, "box": "gibtsnicht"}) == "box_unbekannt"
    assert await fehler(admin, "auswahl/loeschen_bestaetigen", **{**felder, "box": "box2"}) == "box_offline"  # box2 hat sich nie gemeldet
    assert await fehler(admin, "auswahl/loeschen_bestaetigen", **{**felder, "bytes": -1}) == "invalid_format"
    assert await fehler(admin, "auswahl/loeschen_bestaetigen", **{**felder, "anzahl": "3"}) == "invalid_format"
    assert await fehler(admin, "auswahl/loeschen_bestaetigen", **{**felder, "revision": True}) == "invalid_format"
    await box.online(False)
    assert await fehler(admin, "auswahl/loeschen_bestaetigen", **felder) == "box_offline"
    await box.online(True)
    with patch.object(integration.mqtt, "ist_verbunden", return_value=False):
        assert await fehler(admin, "auswahl/loeschen_bestaetigen", **felder) == "mqtt_nicht_verbunden"
    assert box.befehle("loeschen_bestaetigen") == []


# --------------------------------------------------------------------------
# einstellungen/get und set, auswahl_alter
# --------------------------------------------------------------------------


async def test_einstellungen_get_hat_auswahl_alter_und_auswahl(hass, integration, admin, normal):
    for client in (admin, normal):  # Recht lesen
        r = await ok(client, "einstellungen/get")
        assert r["auswahl_alter"] is None
        assert r["auswahl"] == {"revision": 0, "anzahl": 0, "bytes": 0, "gekuerzt": False, "gesperrt": False}
    await integration.auswahl.neu_berechnen()
    r = await ok(normal, "einstellungen/get")
    assert r["auswahl"]["revision"] == integration.auswahl.revision and r["auswahl"]["anzahl"] == 1 and r["auswahl"]["bytes"] > 0


async def test_auswahl_alter_setzen_nur_admin_prueft_den_wert_und_laesst_die_konfiguration_unberuehrt(hass, integration, admin, normal, nas):
    konfig_revision = integration.store.konfig["revision"]
    assert await fehler(normal, "einstellungen/set", auswahl_alter=5) == "unauthorized"
    assert await fehler(normal, "einstellungen/set", nur_pruefen=True, auswahl_alter=5) == "unauthorized"
    assert await fehler(normal, "einstellungen/set", nur_pruefen=False, gute_nacht={"timer_min": 20, "ausblenden_s": 30}) == "unauthorized"
    for schlecht in (19, -1, "5", True, 5.5):
        assert await fehler(admin, "einstellungen/set", auswahl_alter=schlecht) == "invalid_format"
    assert await fehler(admin, "einstellungen/set", nur_pruefen=True) == "invalid_format"
    assert await fehler(admin, "einstellungen/set", nur_pruefen="ja", auswahl_alter=3) == "invalid_format"
    assert integration.auswahl.alter is None
    # setzen: Antwort mit Stand, ``konfig`` und ``veroeffentlicht`` unberührt
    r = await ok(admin, "einstellungen/set", auswahl_alter=18)
    assert r["auswahl_alter"] == 18 and r["geaendert"] is True and r["veroeffentlicht"] is None
    assert r["konfig"]["revision"] == konfig_revision and integration.store.konfig["revision"] == konfig_revision
    assert "auswahl_alter" not in integration.store.konfig
    assert (await ok(normal, "einstellungen/get"))["auswahl_alter"] == 18
    # null = aus; gleicher Wert = geaendert false
    assert (await ok(admin, "einstellungen/set", auswahl_alter=18))["geaendert"] is False
    assert (await ok(admin, "einstellungen/set", auswahl_alter=None))["auswahl_alter"] is None
    assert json.loads(Path(hass.config.path("tobibox", "auswahl.json")).read_text(encoding="utf-8"))["auswahl_alter"] is None


async def test_auswahl_alter_wirkt_auf_die_auswahl_nur_pruefen_speichert_nichts(hass, integration, admin, nas, bestand, lege_mp3):
    box = bestand
    await ok(admin, "serie/alter_setzen", serie_id="rabe", alter_hand=4)
    await ok(admin, "serie/alter_setzen", serie_id="zwei", alter_hand=8)
    await integration.auswahl.neu_berechnen()
    assert integration.auswahl.serien_in_auswahl() == {"ue"}
    await ok(admin, "einstellungen/set", auswahl_alter=10)
    assert serien_der(veroeffentlichungen(box)[-1]) == [("ue", "haekchen"), ("rabe", "alter"), ("zwei", "alter")]
    rev = integration.auswahl.revision
    anzahl = len(veroeffentlichungen(box))
    # Vorschau: bei Alter 5 fiele ``zwei`` weg
    r = await ok(admin, "einstellungen/set", auswahl_alter=5, nur_pruefen=True)
    zwei_bytes = next(e["bytes"] for e in integration.auswahl.veroeffentlicht["eintraege"] if e["serie"] == "zwei")
    assert r["entfaellt"] == {"anzahl": 1, "bytes": zwei_bytes} and r["geaendert"] is False and r["auswahl_alter"] == 10
    assert integration.auswahl.alter == 10 and integration.auswahl.revision == rev and len(veroeffentlichungen(box)) == anzahl
    r = await ok(admin, "einstellungen/set", auswahl_alter=2, nur_pruefen=True)
    assert r["entfaellt"]["anzahl"] == 2
    r = await ok(admin, "einstellungen/set", auswahl_alter=18, nur_pruefen=True)
    assert r["entfaellt"] == {"anzahl": 0, "bytes": 0}
    # wirklich senken
    r = await ok(admin, "einstellungen/set", auswahl_alter=5)
    assert "entfaellt" not in r and integration.auswahl.serien_in_auswahl() == {"ue", "rabe"}
    assert integration.auswahl.revision > rev


async def test_auswahl_alter_zusammen_mit_anderen_einstellungen(hass, integration, admin):
    r = await ok(admin, "einstellungen/set", auswahl_alter=7, gute_nacht={"timer_min": 33, "ausblenden_s": 30})
    assert r["geaendert"] is True and r["konfig"]["revision"] == 2 and r["auswahl_alter"] == 7 and r["gute_nacht"]["timer_min"] == 33
    assert integration.auswahl.alter == 7


async def test_ereignis_thema_auswahl_snapshot_und_geaendert(hass, integration, admin, bestand):
    await admin.send_json_auto_id({"type": "tobibox/subscribe", "themen": ["auswahl"]})
    antwort = await admin.receive_json()
    assert antwort["success"] is True
    snapshot = (await admin.receive_json())["event"]
    assert snapshot == {"v": 1, "thema": "auswahl", "art": "snapshot", "daten": {"revision": 0, "anzahl": 0, "bytes": 0, "gekuerzt": False, "gesperrt": False, "auswahl_alter": None}}
    r = await senden(admin, "einstellungen/set", auswahl_alter=9)
    assert r["success"] is True
    ereignis = admin.gesammelt.pop(0) if getattr(admin, "gesammelt", None) else (await admin.receive_json())["event"]
    assert ereignis["thema"] == "auswahl" and ereignis["art"] == "geaendert"
    assert ereignis["daten"]["auswahl_alter"] == 9 and ereignis["daten"]["revision"] == integration.auswahl.revision and ereignis["daten"]["anzahl"] == 1
    # eine Änderung der veröffentlichten Auswahl meldet es ebenfalls
    await hass.async_block_till_done()
    assert integration.snapshot("auswahl") == integration.auswahl.snapshot()


async def test_hello_sagt_die_faehigkeit_auswahl_zu(hass, integration, admin):
    f = (await ok(admin, "hello", v=1))["faehigkeiten"]
    assert "auswahl" in f and f.index("auswahl") == f.index("alter") + 1


# --------------------------------------------------------------------------
# boxen/list, Ereignis auswahl_abgelehnt
# --------------------------------------------------------------------------


async def test_boxen_list_hat_das_feld_auswahl_aus_dem_status(hass, integration, admin, normal, bestand):
    box = bestand
    r = await ok(normal, "boxen/list")
    b1 = next(b for b in r["boxen"] if b["box"] == "box1")
    assert b1["auswahl"] is None  # die Box meldet keine Auswahl
    await box.status(**status_mit(WARTET))
    r = await ok(normal, "boxen/list")  # Recht lesen
    b1 = next(b for b in r["boxen"] if b["box"] == "box1")
    assert b1["auswahl"]["genommen"] == 120 and b1["auswahl"]["weggelassen_ab"] == 118 and b1["auswahl"]["uebersprungen"] == [3]
    assert b1["auswahl"]["wartet"] == WARTET and b1["auswahl"]["abgelehnt"] is None and b1["auswahl"]["fehlt_mb"] == 3100
    assert "ereignisse" not in b1
    r = await ok(admin, "boxen/list")
    assert "ereignisse" in next(b for b in r["boxen"] if b["box"] == "box1")


async def test_ereignis_auswahl_abgelehnt_hat_klartext_in_den_meldungen_der_box(hass, integration, admin, bestand):
    box = bestand
    await box.ereignis("auswahl_abgelehnt", {"revision": 1764547200, "grund": "liste_id_fremd", "text": "Die Auswahl wurde abgelehnt."})
    await box.ereignis("auswahl_abgelehnt", {"revision": 5, "grund": "revision_zu_niedrig", "text": "…"})
    r = await ok(admin, "boxen/list")
    ereignisse = next(b for b in r["boxen"] if b["box"] == "box1")["ereignisse"]
    assert [e["art"] for e in ereignisse] == ["auswahl_abgelehnt", "auswahl_abgelehnt"]
    assert "1764547200" in ereignisse[1]["text"] and "andere" in ereignisse[1]["text"].lower()  # Klartext des Backends, neueste zuerst
    assert "Revision" in ereignisse[0]["text"] and ereignisse[0]["daten"]["grund"] == "revision_zu_niedrig"
    await box.status(**{"auswahl": {"revision": 5, "abgelehnt": {"revision": 6, "grund": "liste_id_fremd"}}})
    r = await ok(admin, "boxen/list")
    assert next(b for b in r["boxen"] if b["box"] == "box1")["auswahl"]["abgelehnt"] == {"revision": 6, "grund": "liste_id_fremd"}


# --------------------------------------------------------------------------
# serien/list: Filter und Kurzform
# --------------------------------------------------------------------------


async def test_serien_list_filter_auf_boxen_und_kurzform(hass, integration, admin, normal, bestand):
    await tobie(integration, UID, {"typ": "folge", "serie": "rabe", "folge": "b.mp3"})
    await ok(admin, "serie/auf_boxen_setzen", serie_id="zwei", auf_boxen=True)
    alle = {s["id"]: s for s in (await ok(normal, "serien/list"))["serien"]}
    assert alle["ue"]["auswahl_grund"] == "haekchen" and alle["ue"]["auswahl_umfang"] == "ganz" and alle["ue"]["auf_boxen"] is True
    assert alle["rabe"]["auswahl_grund"] == "tobie" and alle["rabe"]["auswahl_umfang"] == "folge" and alle["rabe"]["auf_boxen"] is False
    assert alle["zwei"]["auswahl_grund"] == "haekchen" and alle["zwei"]["auswahl_umfang"] == "ganz" and alle["zwei"]["auf_boxen"] is True
    r = await ok(normal, "serien/list", filter=["auf_boxen"])
    assert sorted(s["id"] for s in r["serien"]) == ["rabe", "ue", "zwei"] and r["gesamt"] == 3
    await ok(admin, "serie/auf_boxen_setzen", serie_id="zwei", auf_boxen=False)
    r = await ok(normal, "serien/list", filter=["auf_boxen"])
    assert sorted(s["id"] for s in r["serien"]) == ["rabe", "ue"]
    # gemischter Fall: ganze Serie über das Häkchen, ein Folgen-Ziel: Umfang ``ganz``, Grund der stärkere
    await ok(admin, "serie/auf_boxen_setzen", serie_id="rabe", auf_boxen=True)
    s = (await ok(normal, "serie/get", serie_id="rabe"))
    assert s["auswahl_grund"] == "tobie" and s["auswahl_umfang"] == "ganz" and s["auf_boxen"] is True


async def test_umfang_folge_nur_wenn_die_serie_mehr_folgen_hat_als_das_ziel(hass, integration, admin, normal, bestand):
    """B3 (02.12.): nennen die Folgen-Ziele alle Folgen der Serie, ist der Umfang ``ganz`` (kein „nur Folge“)."""
    await tobie(integration, UID, {"typ": "folge", "serie": "rabe", "folge": "a.mp3"})
    assert (await ok(normal, "serie/get", serie_id="rabe"))["auswahl_umfang"] == "folge"  # a.mp3 von zwei Folgen
    await tobie(integration, UID2, {"typ": "folge", "serie": "rabe", "folge": "b.mp3"})
    s = await ok(normal, "serie/get", serie_id="rabe")
    assert s["auswahl_grund"] == "tobie" and s["auswahl_umfang"] == "ganz"  # beide Folgen
    alle = {x["id"]: x for x in (await ok(normal, "serien/list"))["serien"]}
    assert alle["rabe"]["auswahl_umfang"] == "ganz"


async def test_serien_list_filter_weggelassen_aus_dem_stand_der_box(hass, integration, admin, normal, bestand):
    box = bestand
    await ok(admin, "serie/auf_boxen_setzen", serie_id="zwei", auf_boxen=True)
    await ok(admin, "serie/auf_boxen_setzen", serie_id="rabe", auf_boxen=True)
    v = integration.auswahl.veroeffentlicht
    reihenfolge = [e["serie"] for e in v["eintraege"]]
    assert reihenfolge[0] == "ue" and set(reihenfolge) == {"ue", "rabe", "zwei"}
    # die Box meldet: Position 1 übersprungen und ab Position 2 alles weggelassen
    await box.status(auswahl={"revision": v["revision"], "uebersprungen": [1], "weggelassen_ab": 2, "genommen": 1, "weggelassen_anzahl": 2})
    r = await ok(normal, "serien/list", filter=["weggelassen"])
    assert sorted(s["id"] for s in r["serien"]) == sorted(reihenfolge[1:])
    r = await ok(normal, "serien/list", filter=["weggelassen", "auf_boxen"])  # mehrere Werte gelten als „und“
    assert r["gesamt"] == 2
    # eine Revision, die HA nicht mehr kennt: die Box zählt nicht (AW2-Annahme)
    await box.status(auswahl={"revision": 42, "uebersprungen": [1], "weggelassen_ab": None})
    assert (await ok(normal, "serien/list", filter=["weggelassen"]))["gesamt"] == 0
    await box.status(auswahl={"revision": v["revision"], "uebersprungen": [], "weggelassen_ab": None})
    assert (await ok(normal, "serien/list", filter=["weggelassen"]))["gesamt"] == 0
    # zwei Boxen: Vereinigung
    box2 = integration.mqtt.boxen["box2"]
    box2.status = {"auswahl": {"revision": v["revision"], "uebersprungen": [1], "weggelassen_ab": None}}
    assert (await ok(normal, "serien/list", filter=["weggelassen"]))["gesamt"] == 1


async def test_serien_list_filter_unbekannter_wert_ist_invalid_format(hass, integration, admin):
    assert await fehler(admin, "serien/list", filter=["gibtsnicht"]) == "invalid_format"
    await ok(admin, "serien/list", filter=["auf_boxen", "weggelassen"])


async def test_kein_filter_auf_boxen_bei_folgen_list(hass, integration, admin):
    assert await fehler(admin, "folgen/list", filter=["auf_boxen"]) == "invalid_format"  # nur ``serien/list`` kennt ihn (Vertrag W, 14.2)


async def test_eintrags_groesse_in_der_integration_ist_serie_json_plus_dateigroesse(hass, integration, admin, nas, bestand):
    await ok(admin, "serie/auf_boxen_setzen", serie_id="zwei", auf_boxen=True)
    e = next(e for e in integration.auswahl.veroeffentlicht["eintraege"] if e["serie"] == "zwei")
    assert e["bytes"] == AUSWAHL_SERIE_JSON_BYTES + (nas.medien / "zwei" / "c.mp3").stat().st_size and e["ordner"] == "zwei"


# --------------------------------------------------------------------------
# Runde 4 (01.12.): Befunde CH-1 bis CH-9 aus dem Code-Review
# --------------------------------------------------------------------------


def datei(hass, name: str = "auswahl.json") -> Path:
    return Path(hass.config.path("tobibox", name))


async def neustart_ohne_dateien(hass, integration) -> Auswahl:
    """Wie ein HA ohne ``<config>/tobibox/auswahl.json`` und ohne ``.bak``: eine frische ``Auswahl``, die ``Hub`` und MQTT ab jetzt benutzen."""
    datei(hass).unlink()
    datei(hass, "auswahl.json.bak").unlink(missing_ok=True)
    integration.auswahl = neue = Auswahl(integration)
    await neue.async_laden()
    assert neue._verloren is True
    return neue


async def retained_auswahl(hass, revision: int) -> None:
    """Die Nachricht auf ``tobibox/auswahl``, die ein Broker beim Abonnieren liefert (im Test ohne Retain-Flag: HA-MQTT wertet je Abo nur die erste mit Flag aus,
    und das war schon die Rückmeldung der eigenen Veröffentlichung). Auch groß: die echte Nachricht ist bis 256 KiB."""
    eintraege = [{"serie": f"s{i}", "ordner": f"s{i}", "grund": "alter", "bytes": 4096} for i in range(2500)]  # rund 200 KiB
    nachricht = {"v": 1, "revision": revision, "liste_id": "x", "auswahl_id": "0" * 16, "gekuerzt": False, "eintraege": eintraege}
    assert len(json.dumps(nachricht)) > 100_000
    async_fire_mqtt_message(hass, "tobibox/auswahl", json.dumps(nachricht), 1, False)
    await hass.async_block_till_done()


async def test_ch1_auswahl_json_hat_eine_bak_mit_dem_vorigen_guten_stand(hass, integration, bestand):
    await integration.auswahl.neu_berechnen()
    r1 = integration.auswahl.revision
    await integration.medien.serie_auf_boxen_setzen("zwei", True)
    assert integration.auswahl.revision > r1
    bak = json.loads(datei(hass, "auswahl.json.bak").read_text(encoding="utf-8"))
    neu = json.loads(datei(hass).read_text(encoding="utf-8"))
    assert bak["schema_version"] == 1 and bak["revision"] <= neu["revision"] and bak["revision"] >= r1  # der Stand davor, ganz und gültig
    assert not list(datei(hass).parent.glob("*.tmp"))
    # eine beschädigte Datei ersetzt die gute ``.bak`` nicht
    datei(hass).write_text("{kaputt", encoding="utf-8")
    await integration.auswahl.speichern()
    assert json.loads(datei(hass, "auswahl.json.bak").read_text(encoding="utf-8")) == bak
    assert json.loads(datei(hass).read_text(encoding="utf-8"))["revision"] == integration.auswahl.revision


async def test_ch1_lesefehler_nimmt_die_bak_und_loggt_error(hass, integration, bestand, caplog):
    await integration.medien.serie_auf_boxen_setzen("zwei", True)
    await integration.auswahl.neu_berechnen()
    datei(hass).write_text("{kaputt", encoding="utf-8")
    neu = Auswahl(integration)
    with caplog.at_level(logging.ERROR, logger="custom_components.tobibox.auswahl"):
        await neu.async_laden()
    assert any(r.levelno == logging.ERROR and "auswahl.json" in r.getMessage() and "auswahl.json.bak" in r.getMessage() for r in caplog.records)
    assert neu.veroeffentlicht is not None and neu._verloren is False and neu.revision > 0


async def test_ch1_beide_weg_und_retained_nachricht_sperrt_die_auswahl(hass, integration, admin, bestand, caplog):
    box = bestand
    await integration.medien.serie_auf_boxen_setzen("zwei", True)
    revision_der_boxen = integration.auswahl.revision
    n = len(veroeffentlichungen(box))
    neue = await neustart_ohne_dateien(hass, integration)
    with caplog.at_level(logging.ERROR, logger="custom_components.tobibox.auswahl"):
        await retained_auswahl(hass, revision_der_boxen)
    assert neue.gesperrt is True
    assert any(r.levelno == logging.ERROR and "Administrator" in r.getMessage() for r in caplog.records)
    # nicht rechnen, nicht veröffentlichen, auch nicht über die Auslöser
    assert await neue.neu_berechnen() is False
    assert await integration.auswahl_neu_berechnen() is False
    await integration.medien.serie_auf_boxen_setzen("rabe", True)
    await integration.nachholen()
    assert len(veroeffentlichungen(box)) == n and neue.veroeffentlicht is None and neue.neu_ab is None
    assert not datei(hass).exists()  # auch keine Datei mit „aus“ geschrieben
    # Befehle, die rechnen müssten: ``konfig_nicht_bereit``; sonst sagt der Vertrag nichts
    assert await fehler(admin, "einstellungen/set", nur_pruefen=True, auswahl_alter=3) == "konfig_nicht_bereit"
    assert (await ok(admin, "einstellungen/get"))["auswahl_alter"] is None


async def test_ch1_aufheben_nur_ueber_auswahl_alter_mit_neu_ab_dreissig_tage_zurueck(hass, integration, admin, normal, bestand):
    box = bestand
    await integration.medien.serie_auf_boxen_setzen("zwei", True)
    revision_der_boxen = integration.auswahl.revision
    neue = await neustart_ohne_dateien(hass, integration)
    await retained_auswahl(hass, revision_der_boxen)
    assert neue.gesperrt is True
    assert await fehler(normal, "einstellungen/set", auswahl_alter=5) == "unauthorized"
    assert neue.gesperrt is True
    vorher = jetzt_ha()
    r = await ok(admin, "einstellungen/set", auswahl_alter=None)  # derselbe Wert wie die Vorgabe: die Sperre wird trotzdem aufgehoben
    assert r["geaendert"] is True and neue.gesperrt is False and neue.alter is None
    assert abs((vorher - timedelta(days=30)) - datetime.fromisoformat(neue.neu_ab.replace("Z", "+00:00"))) < timedelta(minutes=1)
    nachricht = veroeffentlichungen(box)[-1]
    assert nachricht["revision"] > revision_der_boxen and neue.revision == nachricht["revision"]
    assert ("ue", "haekchen") in serien_der(nachricht)
    assert datei(hass).exists()
    await neue.neu_berechnen()  # läuft wieder normal


async def test_ch1_status_einer_box_mit_revision_ueber_null_sperrt_ebenfalls(hass, integration, bestand):
    box = bestand
    await box.status()  # Revision 0 oder ohne Feld: kein Beleg
    neue = await neustart_ohne_dateien(hass, integration)
    await box.status(auswahl={"revision": 0})
    assert neue.gesperrt is False
    await box.status(auswahl={"revision": 1764547200})
    assert neue.gesperrt is True and await neue.neu_berechnen() is False and veroeffentlichungen(box) == []


async def test_ch1_erstinstallation_ohne_beleg_rechnet_wie_bisher(hass, integration, bestand):
    box = bestand
    neue = await neustart_ohne_dateien(hass, integration)
    assert await neue.neu_berechnen() is True and neue.gesperrt is False and neue._verloren is False
    assert veroeffentlichungen(box)[-1]["revision"] == neue.revision


async def test_ch1_beleg_waehrend_der_wartezeit_sperrt_noch(hass, integration, bestand, monkeypatch):
    import custom_components.tobibox.auswahl as modul

    monkeypatch.setattr(modul, "AUSWAHL_START_WARTE_S", 5)
    neue = await neustart_ohne_dateien(hass, integration)
    aufgabe = hass.async_create_task(neue.neu_berechnen())
    await asyncio.sleep(0.05)
    assert not aufgabe.done()  # wartet auf die zurückgehaltene Nachricht
    await retained_auswahl(hass, 1764547200)
    assert await aufgabe is False and neue.gesperrt is True and veroeffentlichungen(bestand) == []


async def test_ch1_ohne_verbindung_zum_broker_wird_nicht_gerechnet_solange_unklar(hass, integration, bestand):
    neue = await neustart_ohne_dateien(hass, integration)
    with patch.object(integration.mqtt, "ist_verbunden", return_value=False):
        assert await neue.neu_berechnen() is False
    assert neue._verloren is True and neue.neu_ab is None and veroeffentlichungen(bestand) == []
    assert await neue.neu_berechnen() is True  # Verbindung da, nichts gesehen: Erstinstallation


async def test_ch2_nur_pruefen_ohne_rechenbereitschaft_ist_konfig_nicht_bereit(hass, integration, admin, bestand):
    assert (await ok(admin, "einstellungen/set", nur_pruefen=True, auswahl_alter=3))["entfaellt"] == {"anzahl": 0, "bytes": 0}  # bereit: Nullen sind echt
    gepr = integration.medien.geprueft_am
    integration.medien.geprueft_am = None  # Start von HA: erste Prüfung noch nicht fertig
    assert await fehler(admin, "einstellungen/set", nur_pruefen=True, auswahl_alter=3) == "konfig_nicht_bereit"
    integration.medien.geprueft_am = gepr
    zustand = integration.store.zustand
    for schlecht in ("leer_neu", "export_neuer"):
        integration.store.zustand = schlecht
        assert await fehler(admin, "einstellungen/set", nur_pruefen=True, auswahl_alter=3) == "konfig_nicht_bereit"
    integration.store.zustand = zustand
    assert (await ok(admin, "einstellungen/set", nur_pruefen=True, auswahl_alter=3))["geaendert"] is False


async def test_ch3_ordnername_den_die_box_ablehnt_setzt_nicht_gekuerzt_nur_warning(hass, integration, admin, nas, bestand, lege_mp3, caplog):
    box = bestand
    pfad = nas.serie("#1 Hits", "hits", "Hits", ["h.mp3"])
    lege_mp3(pfad / "h.mp3")
    await integration.medien.pruefen()
    with caplog.at_level(logging.WARNING, logger="custom_components.tobibox.auswahl"):
        await integration.medien.serie_auf_boxen_setzen("hits", True)
        await integration.medien.serie_auf_boxen_setzen("zwei", True)
        await integration.auswahl.neu_berechnen()
    nachricht = veroeffentlichungen(box)[-1]
    assert "hits" not in [e["serie"] for e in nachricht["eintraege"]] and ("zwei", "haekchen") in serien_der(nachricht)
    assert nachricht["gekuerzt"] is False and integration.auswahl.veroeffentlicht["gekuerzt"] is False
    r = await ok(admin, "einstellungen/get")
    assert r["auswahl"]["gekuerzt"] is False
    meldungen = [r.getMessage() for r in caplog.records if r.levelno == logging.WARNING and "hits" in r.getMessage()]
    assert len(meldungen) == 1  # mit der Serien-ID, nur einmal je Änderung


async def test_ch5_einzelne_folge_eines_folgen_ziels_faellt_erst_nach_zwei_pruefungen_weg(hass, integration, nas, bestand):
    box = bestand
    await tobie(integration, UID, {"typ": "folge", "serie": "rabe", "folge": "a.mp3"})
    await tobie(integration, UID2, {"typ": "folge", "serie": "rabe", "folge": "b.mp3"})

    def folgen() -> list[str] | None:
        return next((e["folgen"] for e in veroeffentlichungen(box)[-1]["eintraege"] if e["serie"] == "rabe"), None)

    assert folgen() == ["a.mp3", "b.mp3"]
    (nas.medien / "rabe" / "b.mp3").unlink()
    await integration.medien.pruefen()
    assert await integration.auswahl.neu_berechnen(pruefung=True) is False  # erste Prüfung: b.mp3 bleibt
    assert folgen() == ["a.mp3", "b.mp3"] and integration.auswahl.fehlt == {"rabe|folge|b.mp3": 1}
    assert await integration.auswahl.neu_berechnen(pruefung=True) is True  # zweite: weg
    assert folgen() == ["a.mp3"] and integration.auswahl.fehlt == {}


async def test_ch5_folge_kommt_zurueck_zaehler_beginnt_von_vorn_und_sichere_gruende_wirken_sofort(hass, integration, nas, bestand, lege_mp3):
    box = bestand
    await tobie(integration, UID, {"typ": "folge", "serie": "rabe", "folge": "a.mp3"})
    await tobie(integration, UID2, {"typ": "folge", "serie": "rabe", "folge": "b.mp3"})
    sicher = nas.medien / "rabe" / "b.mp3"
    sicher.rename(sicher.with_name("b.weg"))
    await integration.medien.pruefen()
    await integration.auswahl.neu_berechnen(pruefung=True)
    assert integration.auswahl.fehlt == {"rabe|folge|b.mp3": 1}
    sicher.with_name("b.weg").rename(sicher)
    await integration.medien.pruefen()
    await integration.auswahl.neu_berechnen(pruefung=True)
    assert integration.auswahl.fehlt == {} and next(e["folgen"] for e in veroeffentlichungen(box)[-1]["eintraege"] if e["serie"] == "rabe") == ["a.mp3", "b.mp3"]
    # Zuordnung zur Folge entfernt: die Regel gilt nicht mehr, sofort weg
    await integration.zuordnung_entfernen(UID2)
    assert next(e["folgen"] for e in veroeffentlichungen(box)[-1]["eintraege"] if e["serie"] == "rabe") == ["a.mp3"]


async def test_ch6_neu_ab_in_der_zukunft_wird_auf_jetzt_begrenzt(hass, integration, nas, bestand):
    integration.auswahl.neu_ab = iso(jetzt_ha() + timedelta(days=10))  # Uhr stand bei der ersten Berechnung zu weit vorn
    nas.serie("neu_ordner", "neu_ordner", "Neu", [], angelegt_am=iso(jetzt_ha()))
    await integration.medien.pruefen()
    await integration.auswahl.neu_berechnen(jetzt=jetzt_ha() - timedelta(hours=1))  # „jetzt“ liegt vor dem Eingang der Serie, der Stichtag weit danach
    assert "neu_ordner" in [e["serie"] for e in veroeffentlichungen(bestand)[-1]["eintraege"]]


async def test_ch6_stichtag_ist_nie_nach_jetzt(hass, integration, bestand):
    a = integration.auswahl
    jetzt = datetime(2026, 12, 15, 12, 0, tzinfo=UTC)
    a.neu_ab = iso(jetzt + timedelta(days=3))
    assert a._stichtag(jetzt) == jetzt
    a.neu_ab = iso(jetzt - timedelta(days=3))
    assert a._stichtag(jetzt) == jetzt - timedelta(days=3)
    a.neu_ab = None
    assert a._stichtag(jetzt) is None


async def test_ch7_unlesbarer_ordner_haelt_nur_die_eintraege_seiner_serie(hass, integration, nas, bestand):
    box = bestand
    await integration.medien.serie_auf_boxen_setzen("zwei", True)
    await tobie(integration, UID, {"typ": "serie", "serie": "rabe"})
    original = integration.medien._schnelle_id

    def kaputt(ordner: str) -> str:
        if ordner == "zwei":
            raise OSError("nicht lesbar")
        return original(ordner)

    shutil.rmtree(nas.medien / "rabe")  # von Hand gelöscht
    with patch.object(integration.medien, "_schnelle_id", kaputt):
        await integration.medien.pruefen()
        assert integration.medien.unlesbare_ordner == {"zwei"}
        assert await integration.auswahl.neu_berechnen(pruefung=True) is False
        assert integration.auswahl.fehlt == {"rabe|ganz": 1}  # ``rabe`` zählt, ``zwei`` (unlesbar) nicht
        assert await integration.auswahl.neu_berechnen(pruefung=True) is True
    serien = serien_der(veroeffentlichungen(box)[-1])
    assert ("rabe", "tobie") not in serien and ("zwei", "haekchen") in serien


async def test_ch8_einstellungen_set_mit_konfiguration_und_alter_rechnet_einmal(hass, integration, admin, bestand):
    import custom_components.tobibox.auswahl as modul

    await ok(admin, "serie/alter_setzen", serie_id="rabe", alter_hand=4)
    await integration.auswahl.neu_berechnen()
    n = len(veroeffentlichungen(bestand))
    with patch.object(modul, "berechne", wraps=modul.berechne) as rechnung:
        r = await ok(admin, "einstellungen/set", auswahl_alter=10, gute_nacht={"timer_min": 41, "ausblenden_s": 30})
    assert rechnung.call_count == 1  # eine Rechnung ...
    assert len(veroeffentlichungen(bestand)) == n + 1 and ("rabe", "alter") in serien_der(veroeffentlichungen(bestand)[-1])  # ... eine Revision
    assert r["geaendert"] is True and r["auswahl_alter"] == 10 and r["gute_nacht"]["timer_min"] == 41
    # schlägt der Konfigurationsteil fehl, bleibt auch die Altersgrenze unberührt
    assert await fehler(admin, "einstellungen/set", auswahl_alter=2, gute_nacht={"timer_min": -5, "ausblenden_s": 30}) == "einstellung_ungueltig"
    assert integration.auswahl.alter == 10


async def test_ch9_sperre_der_rechnung_ist_beim_warten_auf_puback_frei_und_die_reihenfolge_bleibt(hass, integration, bestand):
    gesendet: list[int] = []
    tor = asyncio.Event()

    async def langsam(payload: str) -> bool:
        gesendet.append(json.loads(payload)["revision"])
        if len(gesendet) == 1:
            await tor.wait()
        return True

    with patch.object(integration.mqtt, "veroeffentliche_auswahl", langsam):
        a = hass.async_create_task(integration.auswahl.neu_berechnen())
        for _ in range(50):
            if gesendet:
                break
            await asyncio.sleep(0.01)
        assert len(gesendet) == 1 and not integration.auswahl._sperre.locked()  # PUBACK steht aus, die Rechnung ist frei
        r1 = integration.auswahl.revision
        b = hass.async_create_task(integration.medien.serie_auf_boxen_setzen("zwei", True))
        for _ in range(50):
            if integration.auswahl.revision > r1:
                break
            await asyncio.sleep(0.01)
        assert integration.auswahl.revision > r1 and len(gesendet) == 1  # die zweite Revision ist gerechnet, aber noch nicht gesendet (Reihenfolge)
        tor.set()
        await a
        await b
    assert gesendet == [r1, integration.auswahl.revision] and integration.auswahl.ausstehend is False


async def test_tl2_freigabe_danach_leer_die_alte_auswahl_bleibt(hass, integration, nas, bestand):
    box = bestand
    await integration.medien.serie_auf_boxen_setzen("zwei", True)
    await tobie(integration, UID, {"typ": "serie", "serie": "rabe"})
    rev, n = integration.auswahl.revision, len(veroeffentlichungen(box))
    for ordner in ("rabe", "zwei", "ue"):
        shutil.rmtree(nas.medien / ordner)
    await integration.medien.pruefen()
    assert integration.medien.serien == {}
    for _ in range(3):  # beliebig viele Prüfungen: die Einträge fallen weg, aber eine leere Auswahl geht nie hinaus
        await integration.auswahl.neu_berechnen(pruefung=True)
    assert integration.auswahl.revision == rev and len(veroeffentlichungen(box)) == n
    assert integration.auswahl.veroeffentlicht["revision"] == rev


async def test_tl6_haekchen_waehrend_ein_vorgang_angehalten_ist_ergibt_eine_revision_am_ende(hass, integration, bestand):
    box = bestand
    await integration.auswahl.neu_berechnen()
    n = len(veroeffentlichungen(box))
    async with integration.auswahl.angehalten():
        async with integration.auswahl.angehalten():  # ineinander: erst der äußere Block rechnet
            await integration.medien.serie_auf_boxen_setzen("zwei", True)
        assert len(veroeffentlichungen(box)) == n
        await integration.medien.serie_auf_boxen_setzen("rabe", True)
        assert len(veroeffentlichungen(box)) == n
    assert len(veroeffentlichungen(box)) == n + 1
    assert {("zwei", "haekchen"), ("rabe", "haekchen")} <= set(serien_der(veroeffentlichungen(box)[-1]))


async def test_gesperrt_in_einstellungen_get_und_thema_auswahl(hass, integration, admin, bestand, ereignisse):
    assert (await ok(admin, "einstellungen/get"))["auswahl"]["gesperrt"] is False
    assert integration.snapshot("auswahl")["gesperrt"] is False
    await integration.medien.serie_auf_boxen_setzen("zwei", True)
    revision_der_boxen = integration.auswahl.revision
    await asyncio.sleep(1.1)  # Bündelfenster der Ereignisse aus dem Aufbau abwarten (die Bündelung hält die ``snapshot`` der alten ``Auswahl``)
    neue = await neustart_ohne_dateien(hass, integration)
    ereignisse.clear()
    await retained_auswahl(hass, revision_der_boxen)
    assert neue.gesperrt is True
    assert integration.snapshot("auswahl")["gesperrt"] is True
    assert (await ok(admin, "einstellungen/get"))["auswahl"]["gesperrt"] is True
    # Eintritt der Sperre: ``geaendert`` mit ``gesperrt: true``
    assert [e["daten"]["gesperrt"] for e in ereignisse if e["thema"] == "auswahl" and e["art"] == "geaendert"] == [True]
    await asyncio.sleep(1.1)  # Bündelfenster abwarten
    ereignisse.clear()
    await ok(admin, "einstellungen/set", auswahl_alter=None)  # Aufheben
    assert neue.gesperrt is False
    assert (await ok(admin, "einstellungen/get"))["auswahl"]["gesperrt"] is False
    auswahl_ereignisse = [e for e in ereignisse if e["thema"] == "auswahl" and e["art"] == "geaendert"]
    assert auswahl_ereignisse and auswahl_ereignisse[0]["daten"]["gesperrt"] is False
