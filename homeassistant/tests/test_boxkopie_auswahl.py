"""Schneller Start (S2), Auswahl mit ``kopien`` (``docs/designs/schneller-start.md`` 5.1; ``mqtt-v1.md`` 3.9): ``bytes`` und ``kopien`` im Eintrag, Bündeln nur beim Hinzufügen,
Entfernen sofort, Löschen 10 s nach dem Veröffentlichen (P29), Voraussetzungen nur fürs Neu-Anlegen (P21).

Der Store ``boxkopie`` wird hier von Hand gefüllt (ohne ffmpeg): die Auswahl liest nur den Store."""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime, timedelta

import pytest

from custom_components.tobibox import auswahl as auswahl_modul, boxkopie
from custom_components.tobibox.boxkopie_plan import Faehigkeiten
from custom_components.tobibox.const import AUSWAHL_SERIE_JSON_BYTES, AUSWAHL_TRACK_BYTES

UID = "e0040312345678ab"
JETZT = datetime(2026, 12, 15, 12, 0, tzinfo=UTC)
QUELLE = {"bytes": 5, "mtime_ns": 7}


@pytest.fixture(autouse=True)
def zeiten(monkeypatch):
    monkeypatch.setattr(boxkopie, "BOXKOPIE_LOESCH_FRIST_S", 0.05)
    monkeypatch.setattr(boxkopie, "BOXKOPIE_BESTAND_VERZOEGERUNG_S", 10**6)


@pytest.fixture
async def bestand(integration, nas, lege_mp3, box_fabrik):
    """Serie ``lang`` mit drei Folgen (Dateien: kleine mp3), Fähigkeit ``boxkopie`` zugesagt (Attrappe) und eine Box, die sie meldet."""
    pfad = nas.serie("lang", "lang", "Lang", ["a.mp3", "b.mp3", "c.mp3"])
    for n in ("a.mp3", "b.mp3", "c.mp3"):
        lege_mp3(pfad / n)
    nas.serie("zwei", "zwei", "Zwei", ["z.mp3"])
    lege_mp3(nas.medien / "zwei" / "z.mp3")
    await integration.medien.pruefen()
    integration.boxkopie.faehig = Faehigkeiten("/x/ffmpeg", "/x/ffprobe", True, True, True)
    box = box_fabrik("box1")
    await box.online()
    await box.status(box_faehig=["boxkopie"])
    integration.boxkopie.bestand_gelaufen = True
    return box


def kopie(hub, sid, folge, bytes_=1000, stuecke=3):
    hub.medieninfo.setze_boxkopie(sid, folge, "fertig", QUELLE, kopie_art="abschnitte", stuecke=stuecke, bytes_=bytes_)


def veroeffentlicht(hub, sid):
    return [e for e in hub.auswahl.veroeffentlicht["eintraege"] if e["serie"] == sid]


async def tobie(hub, ziel, uid=UID):
    await hub.zuordnung_setzen(uid, ziel)


async def test_eintrag_traegt_kopien_und_rechnet_mit_den_stuecken(integration, bestand):
    await tobie(integration, {"typ": "serie", "serie": "lang"})
    ohne = veroeffentlicht(integration, "lang")[0]
    assert "kopien" not in ohne
    kopie(integration, "lang", "b.mp3", bytes_=1000, stuecke=3)
    assert await integration.auswahl.neu_berechnen()
    e = veroeffentlicht(integration, "lang")[0]
    assert e["kopien"] == ["b.mp3"]
    nachricht = bestand.nachrichten("tobibox/auswahl")[-1]
    ne = next(x for x in nachricht["eintraege"] if x["serie"] == "lang")
    assert ne["kopien"] == ["b.mp3"] and nachricht["auswahl_id"] == integration.auswahl.veroeffentlicht["auswahl_id"]
    # die Stücke plus 4096 je Stück plus ``stuecke.json`` statt des Originals
    original_b = next(o["groesse_bytes"] for o in integration.medien.serien["lang"].folgen_objekte if o["name"] == "b.mp3")
    assert e["bytes"] == ohne["bytes"] - original_b + 1000 + 4 * AUSWAHL_TRACK_BYTES


async def test_ohne_kopien_aendert_sich_nichts_an_der_nachricht(integration, bestand):
    await tobie(integration, {"typ": "serie", "serie": "lang"})
    n = bestand.nachrichten("tobibox/auswahl")[-1]
    assert all("kopien" not in e for e in n["eintraege"])
    assert '"kopien"' not in json.dumps(n)


async def test_neue_folgen_in_kopien_werden_gebuendelt_gebrauchte_gehen_sofort(integration, bestand):
    await integration.medien.serie_auf_boxen_setzen("lang", True)  # Häkchen: nicht „gebraucht“ (das wäre ein Tobie)
    kopie(integration, "lang", "a.mp3")
    await integration.auswahl.neu_berechnen()
    assert veroeffentlicht(integration, "lang")[0]["kopien"] == ["a.mp3"]
    rev = integration.auswahl.revision
    integration.auswahl._kopien_letzte = datetime.now(UTC) - timedelta(minutes=1)  # in den letzten 15 min kam schon etwas aus dem Bestandslauf
    kopie(integration, "lang", "b.mp3")
    await integration.auswahl.neu_berechnen()
    assert veroeffentlicht(integration, "lang")[0]["kopien"] == ["a.mp3"] and integration.auswahl.revision == rev  # b wartet
    assert integration.auswahl._kopien_abbruch is not None  # ein Zeitgeber führt es nach
    # nach 15 Minuten geht b durch
    integration.auswahl._kopien_letzte = datetime.now(UTC) - timedelta(minutes=16)
    assert await integration.auswahl.neu_berechnen()
    assert veroeffentlicht(integration, "lang")[0]["kopien"] == ["a.mp3", "b.mp3"]
    # eine Folge, die gerade ein Tobie braucht, geht sofort
    integration.auswahl._kopien_letzte = datetime.now(UTC) - timedelta(minutes=1)
    kopie(integration, "lang", "c.mp3")
    await tobie(integration, {"typ": "folge", "serie": "zwei", "folge": "z.mp3"}, uid="04a1b2c3")  # ein Tobie auf eine andere Serie: c bleibt gebündelt
    assert veroeffentlicht(integration, "lang")[0]["kopien"] == ["a.mp3", "b.mp3"]
    await tobie(integration, {"typ": "folge", "serie": "lang", "folge": "c.mp3"}, uid="04a1b2c4")  # ein Tobie auf die Folge selbst: c ist „gebraucht“
    assert any(e["serie"] == "lang" and "c.mp3" in (e.get("kopien") or []) for e in integration.auswahl.veroeffentlicht["eintraege"])


async def test_entfernen_aus_kopien_wirkt_sofort_und_ohne_voraussetzung(integration, bestand):
    await tobie(integration, {"typ": "serie", "serie": "lang"})
    kopie(integration, "lang", "a.mp3")
    kopie(integration, "lang", "b.mp3")
    await integration.auswahl.neu_berechnen()
    assert veroeffentlicht(integration, "lang")[0]["kopien"] == ["a.mp3", "b.mp3"]
    integration.auswahl._kopien_letzte = datetime.now(UTC)  # mitten im 15-Minuten-Fenster
    integration.boxkopie.faehig = Faehigkeiten()  # und ohne die Voraussetzungen (ffmpeg weg)
    integration.medieninfo.loesche_boxkopie("lang", "a.mp3")
    assert await integration.auswahl.neu_berechnen()
    assert veroeffentlicht(integration, "lang")[0]["kopien"] == ["b.mp3"]


async def test_wegfall_einer_voraussetzung_nimmt_bestehende_kopien_nicht_heraus(integration, bestand, box_fabrik):
    await tobie(integration, {"typ": "serie", "serie": "lang"})
    kopie(integration, "lang", "a.mp3")
    await integration.auswahl.neu_berechnen()
    rev = integration.auswahl.revision
    await bestand.status()  # die Box meldet ``box_faehig`` kurz nicht mehr (Neustart, Status noch nicht da)
    assert not integration.boxkopie.darf_neu_anlegen
    assert await integration.auswahl.neu_berechnen() is False and integration.auswahl.revision == rev
    assert veroeffentlicht(integration, "lang")[0]["kopien"] == ["a.mp3"]
    integration.boxkopie.faehig = Faehigkeiten()
    assert await integration.auswahl.neu_berechnen() is False  # auch ohne ffmpeg bleibt es (P21)
    kopie(integration, "lang", "b.mp3")  # Neues kommt dagegen nicht hinzu
    assert await integration.auswahl.neu_berechnen() is False
    assert veroeffentlicht(integration, "lang")[0]["kopien"] == ["a.mp3"]


async def test_loeschen_beginnt_erst_wenn_die_bestaetigte_auswahl_die_folge_nicht_mehr_fuehrt(integration, bestand, nas):
    await tobie(integration, {"typ": "serie", "serie": "lang"})
    kopie(integration, "lang", "a.mp3")
    await integration.auswahl.neu_berechnen()
    (nas.medien / "lang" / ".box" / "a.mp3").mkdir(parents=True)
    (nas.medien / "lang" / ".box" / "a.mp3" / "001.mp3").write_bytes(b"x")
    integration.boxkopie.folge_weg("lang", "a.mp3", "lang")
    (job,) = integration.boxkopie._loeschungen
    assert not job.gestartet  # die Auswahl führt a noch in ``kopien``
    await integration.auswahl.neu_berechnen()  # neue Revision ohne die Folge, mit PUBACK
    assert veroeffentlicht(integration, "lang")[0].get("kopien") is None
    assert job.gestartet  # erst jetzt läuft die 10-s-Uhr (hier 0,05 s)


async def test_loeschen_ohne_veroeffentlichung_faellt_spaetestens_nach_der_frist_zurueck(integration, bestand, monkeypatch):
    await tobie(integration, {"typ": "serie", "serie": "lang"})
    kopie(integration, "lang", "a.mp3")
    await integration.auswahl.neu_berechnen()
    monkeypatch.setattr(boxkopie, "BOXKOPIE_LOESCH_SPAETESTENS_S", 0)

    async def nie(_payload):
        return False

    monkeypatch.setattr(integration.mqtt, "veroeffentliche_auswahl", nie)  # die Auswahl lässt sich nicht veröffentlichen (kein PUBACK)
    integration.boxkopie.folge_weg("lang", "a.mp3", "lang")
    (job,) = integration.boxkopie._loeschungen
    assert not job.gestartet
    integration.boxkopie.fortsetzen()
    assert job.gestartet


async def test_folge_weg_ohne_kopie_tut_nichts(integration, bestand):
    integration.boxkopie.folge_weg("lang", "a.mp3", "lang")
    assert integration.boxkopie._loeschungen == []
    integration.boxkopie.folge_weg("lang", "a.mp3", "lang", erzwingen=True)  # eine ungültige Kopie auf der Platte
    assert len(integration.boxkopie._loeschungen) == 1
    integration.boxkopie.folge_weg("lang", "a.mp3", "lang", neu_bauen=True, erzwingen=True)
    assert len(integration.boxkopie._loeschungen) == 1 and integration.boxkopie._loeschungen[0].neu_bauen


async def test_folgen_ziel_fuehrt_nur_kopien_seiner_folgen(integration, bestand):
    await tobie(integration, {"typ": "folge", "serie": "lang", "folge": "a.mp3"})
    kopie(integration, "lang", "a.mp3")
    kopie(integration, "lang", "b.mp3")
    await integration.auswahl.neu_berechnen()
    (e,) = veroeffentlicht(integration, "lang")
    assert e["folgen"] == ["a.mp3"] and e["kopien"] == ["a.mp3"]


async def test_auswahl_json_behaelt_kopien_ueber_den_neustart(hass, integration, bestand):
    await tobie(integration, {"typ": "serie", "serie": "lang"})
    kopie(integration, "lang", "a.mp3")
    await integration.auswahl.neu_berechnen()
    datei = integration.auswahl.pfad
    gespeichert = json.loads(datei.read_text(encoding="utf-8"))
    assert any(e.get("kopien") == ["a.mp3"] for e in gespeichert["veroeffentlicht"]["eintraege"])
    neu = auswahl_modul.Auswahl(integration)
    neu._uebernehme(gespeichert)
    assert any(e.get("kopien") == ["a.mp3"] for e in neu.veroeffentlicht["eintraege"])
    kaputt = json.loads(json.dumps(gespeichert))
    kaputt["veroeffentlicht"]["eintraege"][0]["kopien"] = [1]
    leer = auswahl_modul.Auswahl(integration)
    leer._uebernehme(kaputt)
    assert leer.veroeffentlicht is None or all(isinstance(n, str) for e in leer.veroeffentlicht["eintraege"] for n in e.get("kopien", []))


async def test_gehaltene_alte_eintraege_behalten_nur_noch_gueltige_kopien(integration, bestand, nas):
    """Eine Serie, die kurz nicht gelesen werden kann (erste Prüfung ohne Treffer), bleibt in der Auswahl; ihre ``kopien`` bleiben, solange sie der Store kennt."""
    await tobie(integration, {"typ": "serie", "serie": "lang"})
    kopie(integration, "lang", "a.mp3")
    kopie(integration, "lang", "b.mp3")
    await integration.auswahl.neu_berechnen()
    integration.medieninfo.loesche_boxkopie("lang", "b.mp3")
    await integration.auswahl.neu_berechnen()
    assert veroeffentlicht(integration, "lang")[0]["kopien"] == ["a.mp3"]
    assert AUSWAHL_SERIE_JSON_BYTES > 0


@pytest.mark.parametrize("art", ["abschnitte", "tracks"])
async def test_t4_b1_neubau_nach_veraltet_kommt_nach_der_buendelfrist_wieder_in_kopien(art, integration, bestand, monkeypatch):
    """Testtag T4-B1: Original angefasst, ``medien/pruefen``: HA nimmt die Folge sofort aus ``kopien``, baut neu, und danach muss sie spätestens nach der Bündelfrist
    wieder in ``kopien`` stehen (neue Revision), auch ohne Bestandslauf und ohne weitere Änderung der Bibliothek."""
    monkeypatch.setattr(auswahl_modul, "AUSWAHL_BUENDEL_S", 0.05)
    monkeypatch.setattr(auswahl_modul, "AUSWAHL_KOPIEN_BUENDEL_S", 0.3)
    await integration.medien.serie_auf_boxen_setzen("lang", True)  # Serien-Eintrag, kein Tobie
    if art == "tracks":
        await bestand.status(box_faehig=["boxkopie", "boxkopie_tracks"])  # Ordner-Folgen nur mit einer Box, die ``boxkopie_tracks`` meldet (Start mit Polster 6.6)

    def kopie(hub, sid, folge):  # noqa: F811
        hub.medieninfo.setze_boxkopie(sid, folge, "fertig", QUELLE, kopie_art=art, stuecke=3, bytes_=1000)

    kopie(integration, "lang", "a.mp3")
    await integration.auswahl.neu_berechnen()
    assert veroeffentlicht(integration, "lang")[0]["kopien"] == ["a.mp3"]
    integration.auswahl._kopien_letzte = datetime.now(UTC) - timedelta(minutes=1)  # irgendwann kam schon etwas durch
    # Auslöser 4 „veraltet“: die Folge fliegt sofort aus ``kopien``
    integration.boxkopie.folge_weg("lang", "a.mp3", "lang", neu_bauen=True, erzwingen=True)
    assert await integration.auswahl.neu_berechnen()
    assert veroeffentlicht(integration, "lang")[0].get("kopien") is None
    rev = integration.auswahl.revision
    # der Neubau wird fertig (Store), HA meldet ``serien_geaendert`` wie ``_merke_ergebnis``
    kopie(integration, "lang", "a.mp3")
    integration.emit("medien", "serien_geaendert", {"serie_ids": ["lang"]})
    for _ in range(100):
        await asyncio.sleep(0.05)
        if integration.auswahl.revision > rev:
            break
    assert integration.auswahl.revision > rev
    assert veroeffentlicht(integration, "lang")[0]["kopien"] == ["a.mp3"]
