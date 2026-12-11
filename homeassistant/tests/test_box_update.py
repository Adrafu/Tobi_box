"""Box-Update, Seite HA (Paket U3; Design ``docs/designs/box-update.md`` 3 und 6, Vertrag W Nr. 70 und ``update_stand``, ``mqtt-v1.md`` 3.7 und 3.8).

Kein echtes Netz: GitHub antwortet über ``FakeGitHub`` (Form der Antworten wie die echte Schnittstelle: ``git/matching-refs/tags/box-v`` und
``git/tags/<sha>``, geprüft gegen ein öffentliches Repo mit Tags).
"""

from __future__ import annotations

import asyncio
import json
from datetime import timedelta
from typing import Any

import pytest
from homeassistant.components import persistent_notification
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from custom_components.tobibox import update as update_modul
from custom_components.tobibox.update import hoechste_marke, version_tupel

from .test_websocket_api import fehler, ok

C1 = "a" * 40
C2 = "b" * 40
C3 = "c" * 40
C4 = "d" * 40
T2 = "e" * 40  # Objekt einer annotierten Marke


def leicht(name: str, commit: str) -> dict[str, Any]:
    return {"ref": f"refs/tags/{name}", "object": {"sha": commit, "type": "commit", "url": "x"}}


def annotiert(name: str, tag_sha: str) -> dict[str, Any]:
    return {"ref": f"refs/tags/{name}", "object": {"sha": tag_sha, "type": "tag", "url": "x"}}


class _Antwort:
    def __init__(self, status: int, koerper: Any, kopf: dict[str, str]) -> None:
        self.status = status
        self.headers = kopf
        self._roh = koerper if isinstance(koerper, bytes) else json.dumps(koerper).encode()
        self.warte: asyncio.Event | None = None
        self.gelesen = 0
        self.zaehler: Any = None

    async def __aenter__(self) -> _Antwort:
        if self.warte is not None:
            await self.warte.wait()
        return self

    async def __aexit__(self, *_x: Any) -> None:
        return None

    async def read(self) -> bytes:
        if self.zaehler is not None:
            self.zaehler.gelesen += 1
        return self._roh


class FakeGitHub:
    """Attrappe der HTTP-Sitzung."""

    @property
    def refs(self) -> list[dict[str, Any]]:
        return self._refs

    @refs.setter
    def refs(self, neu: list[dict[str, Any]]) -> None:
        self._refs = neu
        self._version = getattr(self, "_version", 0) + 1
        self.etag = f'W/"{self._version}"'  # eine neue Liste hat ein neues ETag

    def __init__(self) -> None:
        self.refs = []
        self.tags: dict[str, dict[str, Any]] = {}  # Marken-Objekt -> Antwort von ``git/tags/<sha>``
        self.status: int | None = None  # erzwungener Status (403, 429, 500 …)
        self.wirft: Exception | None = None
        self.aufrufe: list[tuple[str, dict[str, str]]] = []
        self.warte: asyncio.Event | None = None  # solange nicht gesetzt, kommt keine Antwort
        self.kopf_antwort: dict[str, str] = {}  # zusätzliche Kopfzeilen der Antwort
        self.gelesen = 0  # so oft wurde ein Körper gelesen

    def get(self, url: str, **kw: Any) -> Any:
        a = self._get(url, **kw)
        a.warte, a.zaehler = self.warte, self
        a.headers = {**a.headers, **self.kopf_antwort}
        return a

    def _get(self, url: str, **kw: Any) -> Any:
        kopf = dict(kw.get("headers") or {})
        self.aufrufe.append((url, kopf))
        if self.wirft is not None:
            raise self.wirft
        if self.status is not None:
            return _Antwort(self.status, {}, {})
        if "/git/tags/" in url:
            sha = url.rsplit("/", 1)[1]
            if sha not in self.tags:
                return _Antwort(404, {}, {})
            return _Antwort(200, self.tags[sha], {})
        if kopf.get("If-None-Match") == self.etag:
            return _Antwort(304, b"", {"ETag": self.etag})
        return _Antwort(200, self.refs, {"ETag": self.etag})

    @property
    def listen_aufrufe(self) -> int:
        return len([u for u, _ in self.aufrufe if "matching-refs" in u])

    @property
    def tag_aufrufe(self) -> int:
        return len([u for u, _ in self.aufrufe if "/git/tags/" in u])


@pytest.fixture
def github(monkeypatch: pytest.MonkeyPatch) -> FakeGitHub:
    g = FakeGitHub()
    g.refs = [leicht("box-v0.2.0", C1), leicht("box-v0.2.1", C2)]
    monkeypatch.setattr(update_modul, "async_get_clientsession", lambda _hass: g)
    return g


# --------------------------------------------------------------------------
# Auswertung der Marken (rein)
# --------------------------------------------------------------------------


def test_version_tupel_streng():
    assert version_tupel("0.2.10") == (0, 2, 10)
    assert version_tupel("0.0.0") == (0, 0, 0)  # eine einzelne 0 ist erlaubt (CU3-9)
    for schlecht in ("0.2", "0.2.1.1", "0.2.x", "v0.2.1", "0.2.1\n", "00000.2.1", "", None, 3, "٣.٢.١", "01.2.3", "0.02.3", "0.2.03", "00.0.0"):
        assert version_tupel(schlecht) is None


def test_hoechste_marke_vergleicht_numerisch_und_liefert_den_text_der_marke():
    refs = [leicht("box-v0.2.9", C1), leicht("box-v0.2.10", C2), leicht("box-v0.10.0", C3), leicht("box-v0.9.99", C4)]
    assert hoechste_marke(refs) == ("0.10.0", "commit", C3)


def test_hoechste_marke_ignoriert_fremde_und_kaputte_marken():
    refs = [
        leicht("box-v1.2", C1),  # zwei Teile
        leicht("box-v1.2.3-rc1", C1),
        leicht("box-vx.y.z", C1),
        leicht("v9.9.9", C1),
        leicht("box-v0.2.1", "zu-kurz"),  # kein Commit
        {"ref": "refs/tags/box-v7.0.0", "object": "kaputt"},
        "unsinn",
        leicht("box-v0.2.0", C2),
    ]
    assert hoechste_marke(refs) == ("0.2.0", "commit", C2)
    # CU3-9: führende Nullen sind keine Marke (``box-v01.2.3`` und ``box-v1.2.3`` wären sonst dieselbe Version)
    assert hoechste_marke([leicht("box-v01.2.3", C1), leicht("box-v1.02.3", C1), leicht("box-v1.2.03", C1), leicht("box-v0.2.1", C2)]) == ("0.2.1", "commit", C2)
    assert hoechste_marke([leicht("box-v01.2.3", C1)]) is None
    assert hoechste_marke([]) is None
    assert hoechste_marke("keine Liste") is None


# --------------------------------------------------------------------------
# Abfrage von GitHub
# --------------------------------------------------------------------------


async def test_abfrage_nimmt_die_hoechste_marke_samt_commit(hass, github, integration):
    assert await integration.update.abfragen() is True
    st = integration.box_objekt("box1")["update_stand"]
    assert (st["verfuegbar"], st["verfuegbar_commit"]) == ("0.2.1", C2)
    assert st["geprueft_am"]
    url, kopf = github.aufrufe[0]
    assert "/git/matching-refs/tags/box-v" in url and url.startswith("https://api.github.com/repos/")
    assert "Authorization" not in kopf  # ohne Anmeldung
    assert kopf["User-Agent"].startswith("TobiBox-HA/")


async def test_annotierte_marke_wird_zum_commit_aufgeloest(hass, github, integration):
    github.refs = [leicht("box-v0.2.0", C1), annotiert("box-v0.2.1", T2)]
    github.tags[T2] = {"sha": T2, "object": {"sha": C3, "type": "commit"}}
    await integration.update.abfragen()
    st = integration.box_objekt("box1")["update_stand"]
    assert (st["verfuegbar"], st["verfuegbar_commit"]) == ("0.2.1", C3)
    assert github.tag_aufrufe == 1


async def test_verschachtelte_annotierte_marke_und_kaputte_aufloesung(hass, github, integration):
    t3 = "f" * 40
    github.refs = [annotiert("box-v0.2.1", T2)]
    github.tags[T2] = {"object": {"sha": t3, "type": "tag"}}
    github.tags[t3] = {"object": {"sha": C4, "type": "commit"}}
    await integration.update.abfragen()
    assert integration.box_objekt("box1")["update_stand"]["verfuegbar_commit"] == C4
    # Marke zeigt auf etwas anderes als einen Commit: unbekannt
    t5 = "9" * 40
    github.refs = [annotiert("box-v0.2.2", t5)]
    github.tags[t5] = {"object": {"sha": C1, "type": "tree"}}
    await integration.update.abfragen()
    assert integration.box_objekt("box1")["update_stand"]["verfuegbar"] is None


async def test_etag_wird_mitgeschickt_ein_304_kostet_keine_zweite_aufloesung(hass, github, integration):
    github.refs = [annotiert("box-v0.2.1", T2)]
    github.tags[T2] = {"object": {"sha": C3, "type": "commit"}}
    await integration.update.abfragen()
    await integration.update.abfragen()
    listen = [k for u, k in github.aufrufe if "matching-refs" in u]
    assert "If-None-Match" not in listen[0]  # erste Abfrage ohne Zwischenspeicher
    assert listen[-1]["If-None-Match"] == github.etag  # die letzte kam mit dem ETag und bekam 304
    assert github.tag_aufrufe == 1  # die Auflösung steht im Zwischenspeicher
    st = integration.box_objekt("box1")["update_stand"]
    assert (st["verfuegbar"], st["verfuegbar_commit"]) == ("0.2.1", C3)


async def test_neue_marke_nach_304_wird_erkannt(hass, github, integration):
    await integration.update.abfragen()
    github.refs = [*github.refs, leicht("box-v0.2.2", C4)]
    await integration.update.abfragen()
    assert integration.box_objekt("box1")["update_stand"]["verfuegbar"] == "0.2.2"


@pytest.mark.parametrize("status", [403, 429, 500, 404])
async def test_keine_antwort_heisst_unbekannt_der_zeitpunkt_des_letzten_erfolgs_bleibt(hass, github, integration, status):
    await integration.update.abfragen()
    erfolg = integration.box_objekt("box1")["update_stand"]["geprueft_am"]
    github.status = status
    assert await integration.update.abfragen() is False
    st = integration.box_objekt("box1")["update_stand"]
    assert (st["verfuegbar"], st["verfuegbar_commit"]) == (None, None)
    assert st["geprueft_am"] == erfolg


async def test_netzfehler_und_kaputte_antwort_heissen_unbekannt(hass, github, integration):
    import aiohttp

    github.wirft = aiohttp.ClientConnectionError("weg")
    assert await integration.update.abfragen() is False
    github.wirft = TimeoutError()
    assert await integration.update.abfragen() is False
    github.wirft = None
    github.refs = "kein json"  # type: ignore[assignment]
    assert await integration.update.abfragen() is False
    assert integration.box_objekt("box1")["update_stand"]["verfuegbar"] is None


async def test_keine_marke_heisst_unbekannt_aber_geantwortet(hass, github, integration):
    github.refs = [leicht("v1.0.0", C1)]
    assert await integration.update.abfragen() is True
    st = integration.box_objekt("box1")["update_stand"]
    assert (st["verfuegbar"], st["verfuegbar_commit"]) == (None, None)
    assert st["geprueft_am"]


async def test_aenderung_der_verfuegbaren_version_meldet_die_boxen(hass, github, integration, ereignisse):
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=3))  # die Bündelfenster der Ereignisse vom Start sind vorbei
    await hass.async_block_till_done()
    ereignisse.clear()
    github.refs = [leicht("box-v0.3.0", C4)]
    await integration.update.abfragen()
    await hass.async_block_till_done()
    boxen = {e["daten"]["box"] for e in ereignisse if e["thema"] == "boxen" and e["art"] == "geaendert"}
    assert boxen == {"box1", "box2"}


# --------------------------------------------------------------------------
# Zeitplan
# --------------------------------------------------------------------------


async def test_start_fragt_einmal_im_hintergrund_ab(hass, github, integration):
    await hass.async_block_till_done()
    assert integration.update._start_task is not None
    await integration.update._start_task
    assert github.listen_aufrufe == 1
    assert integration.box_objekt("box1")["update_stand"]["verfuegbar"] == "0.2.1"


async def test_alle_sechs_stunden(hass, github, integration):
    await integration.update._start_task
    assert github.listen_aufrufe == 1
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(hours=6, seconds=5))
    await hass.async_block_till_done()
    assert github.listen_aufrufe == 2


async def test_beim_oeffnen_hoechstens_alle_fuenf_minuten(hass, github, integration):
    uhr = [1000.0]
    integration.update._zeit = lambda: uhr[0]
    await integration.update.abfragen()
    assert github.listen_aufrufe >= 1
    n = github.listen_aufrufe
    uhr[0] += 299
    assert integration.update.beim_oeffnen() is False
    await hass.async_block_till_done()
    assert github.listen_aufrufe == n
    uhr[0] += 2  # 301 s seit dem letzten Versuch
    assert integration.update.beim_oeffnen() is True
    await hass.async_block_till_done()
    assert github.listen_aufrufe == n + 1
    assert integration.update.beim_oeffnen() is False  # gerade erst versucht


async def test_ein_fehlversuch_zaehlt_fuer_die_fuenf_minuten(hass, github, integration):
    uhr = [1000.0]
    integration.update._zeit = lambda: uhr[0]
    github.status = 500
    await integration.update.abfragen()
    n = github.listen_aufrufe
    uhr[0] += 60
    assert integration.update.beim_oeffnen() is False
    await hass.async_block_till_done()
    assert github.listen_aufrufe == n


async def test_boxen_list_eines_administrators_stoesst_die_abfrage_an(hass, github, integration, hass_ws_client):
    await integration.update._start_task
    n = github.listen_aufrufe
    integration.update._zeit = lambda: integration.update._letzter_versuch + 400
    api = await hass_ws_client(hass)
    await ok(api, "boxen/list", update_pruefen=True)
    await hass.async_block_till_done()
    assert github.listen_aufrufe == n + 1


async def test_cu3_7_boxen_list_ohne_den_parameter_fragt_github_nicht_ab(hass, github, integration, hass_ws_client):
    await integration.update._start_task
    n = github.listen_aufrufe
    integration.update._zeit = lambda: integration.update._letzter_versuch + 400
    api = await hass_ws_client(hass)
    await ok(api, "boxen/list")
    await ok(api, "boxen/list", update_pruefen=False)
    await hass.async_block_till_done()
    assert github.listen_aufrufe == n  # Vorgabe ``false``
    assert await fehler(api, "boxen/list", update_pruefen="ja") == "invalid_format"


async def test_boxen_list_eines_nicht_administrators_stoesst_nichts_an(hass, github, integration, hass_ws_client, hass_read_only_access_token):
    await integration.update._start_task
    n = github.listen_aufrufe
    integration.update._zeit = lambda: integration.update._letzter_versuch + 400
    api = await hass_ws_client(hass, hass_read_only_access_token)
    await ok(api, "boxen/list", update_pruefen=True)
    await hass.async_block_till_done()
    assert github.listen_aufrufe == n


# --------------------------------------------------------------------------
# update_stand je Box
# --------------------------------------------------------------------------


async def test_update_stand_ohne_status_und_mit_status(hass, github, integration, box_fabrik):
    st = integration.box_objekt("box1")["update_stand"]
    assert st["version"] is None and st["commit"] is None and st["fehlgeschlagen"] is None
    b = box_fabrik("box1")
    await b.online()
    await b.status(version="0.2.0", commit=C1, update={"zustand": "ok", "version": "0.2.0", "grund": None})
    st = integration.box_objekt("box1")["update_stand"]
    assert (st["version"], st["commit"]) == ("0.2.0", C1)
    await b.status(version="kaputt", commit="zu kurz")
    st = integration.box_objekt("box1")["update_stand"]
    assert (st["version"], st["commit"]) == (None, None)  # nur gültige Formen gehen durch
    assert set(st) == {"version", "commit", "verfuegbar", "verfuegbar_commit", "fehlgeschlagen", "geprueft_am", "aktualisiert_auf", "aktualisiert_am"}
    assert st["aktualisiert_auf"] is None and st["aktualisiert_am"] is None


# --------------------------------------------------------------------------
# Befehl 70 und der Knopf
# --------------------------------------------------------------------------


async def box_mit(box_fabrik, version="0.2.0", online=True, **felder):
    b = box_fabrik("box1")
    await b.online(online)
    await b.status(version=version, update={"zustand": "ok", "version": version, "grund": None}, **felder)
    return b


async def test_befehl_70_sendet_version_und_commit(hass, github, integration, box_fabrik, hass_ws_client):
    await integration.update.abfragen()
    b = await box_mit(box_fabrik)
    api = await hass_ws_client(hass)
    r = await ok(api, "box/update", box="box1")
    assert (r["ttl_s"], r["version"], r["commit"]) == (300, "0.2.1", C2)
    cmd = b.befehle("update")[0]
    assert cmd["id"] == r["befehl_id"] and cmd["ttl_s"] == 300
    assert cmd["daten"] == {"version": "0.2.1", "commit": C2}


async def test_befehl_70_fragt_neu_ab_wenn_der_stand_aelter_als_fuenf_minuten_ist(hass, github, integration, box_fabrik, hass_ws_client):
    await integration.update._start_task
    github.refs = [*github.refs, leicht("box-v0.2.2", C3)]
    integration.update._zeit = lambda: integration.update._letzter_versuch + 301
    b = await box_mit(box_fabrik)
    api = await hass_ws_client(hass)
    r = await ok(api, "box/update", box="box1")
    assert (r["version"], r["commit"]) == ("0.2.2", C3)
    assert b.befehle("update")[0]["daten"]["version"] == "0.2.2"


async def test_befehl_70_fehler(hass, github, integration, box_fabrik, hass_ws_client):
    await integration.update.abfragen()
    api = await hass_ws_client(hass)
    assert await fehler(api, "box/update", box="box9") == "box_unbekannt"
    assert await fehler(api, "box/update", box="box1") == "box_offline"  # noch nie gemeldet: online=None
    assert await fehler(api, "box/update") == "invalid_format"
    b = await box_mit(box_fabrik, online=False)
    assert await fehler(api, "box/update", box="box1") == "box_offline"
    await b.online(True)
    # gleiche oder neuere Version läuft schon
    await b.status(version="0.2.1", update={"zustand": "ok", "version": "0.2.1", "grund": None})
    assert await fehler(api, "box/update", box="box1") == "keine_neuere_version"
    await b.status(version="0.10.0", update={"zustand": "ok", "version": "0.10.0", "grund": None})  # numerisch, nicht als Text
    assert await fehler(api, "box/update", box="box1") == "keine_neuere_version"
    assert b.befehle("update") == []


async def test_befehl_70_ohne_antwort_von_github(hass, github, integration, box_fabrik, hass_ws_client):
    github.status = 500
    await integration.update._start_task
    integration.update._zeit = lambda: integration.update._letzter_versuch + 301  # auch der frische Versuch scheitert
    b = await box_mit(box_fabrik)
    api = await hass_ws_client(hass)
    assert await fehler(api, "box/update", box="box1") == "github_nicht_erreichbar"
    assert b.befehle("update") == []


async def test_befehl_70_nicht_ohne_anfrage_id_idempotent_mit_anfrage_id_einmal(hass, github, integration, box_fabrik, hass_ws_client):
    await integration.update.abfragen()
    b = await box_mit(box_fabrik)
    api = await hass_ws_client(hass)
    r1 = await ok(api, "box/update", box="box1", anfrage_id="upd-0000001")
    r2 = await ok(api, "box/update", box="box1", anfrage_id="upd-0000001")
    assert r1 == r2 and len(b.befehle("update")) == 1


async def test_befehl_70_status_version_fehlt_dann_entscheidet_die_box(hass, github, integration, box_fabrik, hass_ws_client):
    await integration.update.abfragen()
    b = box_fabrik("box1")
    await b.online()
    api = await hass_ws_client(hass)
    r = await ok(api, "box/update", box="box1")  # noch kein Status: die Box lehnt Downgrade selbst ab
    assert r["version"] == "0.2.1" and len(b.befehle("update")) == 1


async def test_befehl_70_nur_fuer_administratoren(hass, github, integration, box_fabrik, hass_ws_client, hass_read_only_access_token):
    await integration.update.abfragen()
    await box_mit(box_fabrik)
    api = await hass_ws_client(hass, hass_read_only_access_token)
    assert await fehler(api, "box/update", box="box1") == "unauthorized"


async def test_knopf_ui_update_nimmt_version_und_commit_von_github(hass, github, integration, box_fabrik):
    await integration.update.abfragen()
    b = await box_mit(box_fabrik)
    await b.ui("update")
    cmd = b.befehle("update")[0]
    assert cmd["daten"] == {"version": "0.2.1", "commit": C2} and cmd["ttl_s"] == 300


async def test_knopf_gesperrt_zeigt_hinweis(hass, github, integration, box_fabrik):
    github.status = 500
    await integration.update._start_task
    integration.update._zeit = lambda: integration.update._letzter_versuch + 301
    b = await box_mit(box_fabrik)
    await b.ui("update")
    assert b.befehle("update") == []
    meldungen = persistent_notification._async_get_or_create_notifications(hass)
    assert "tobibox_ui_box1" in meldungen and "GitHub" in meldungen["tobibox_ui_box1"]["message"]


async def test_dienst_update_anstossen_sendet_version_und_commit(hass, github, integration, box_fabrik):
    from homeassistant.exceptions import ServiceValidationError

    async def dienste(aktion: str, /, **daten: Any) -> Any:
        return await hass.services.async_call("tobibox", aktion, daten, blocking=True)

    await integration.update.abfragen()
    b = await box_mit(box_fabrik)
    await dienste("update_anstossen", box="box1")
    assert b.befehle("update")[0]["daten"] == {"version": "0.2.1", "commit": C2}
    with pytest.raises(ServiceValidationError) as err:
        await dienste("update_anstossen", box="box2")
    assert err.value.translation_key == "box_offline"


# --------------------------------------------------------------------------
# Gemerkte fehlgeschlagene Version
# --------------------------------------------------------------------------


def failed(ziel: str | None, version="0.2.0", rueckfall=True):
    return {"zustand": "failed", "version": version, "grund": "Prüfung nicht bestanden.", "ziel": ziel, "rueckfall": rueckfall}


async def test_fehlgeschlagene_version_wird_gemerkt_und_nicht_mehr_angeboten(hass, github, integration, box_fabrik, hass_ws_client):
    await integration.update.abfragen()
    b = await box_mit(box_fabrik)
    await b.status(version="0.2.0", update=failed("0.2.1"))
    st = integration.box_objekt("box1")["update_stand"]
    assert st["fehlgeschlagen"] == "0.2.1"
    api = await hass_ws_client(hass)
    assert await fehler(api, "box/update", box="box1") == "keine_neuere_version"
    # eine höhere Marke bietet sie wieder an
    github.refs = [*github.refs, leicht("box-v0.2.2", C3)]
    await integration.update.abfragen()
    r = await ok(api, "box/update", box="box1")
    assert (r["version"], r["commit"]) == ("0.2.2", C3)


async def test_fehlgeschlagene_version_uebersteht_den_neustart(hass, github, integration, box_fabrik, hass_storage):
    b = await box_mit(box_fabrik)
    await b.status(version="0.2.0", update=failed("0.2.1"))
    await hass.async_block_till_done()
    daten = hass_storage["tobibox.update"]["data"]
    assert daten["boxen"]["box1"]["fehlgeschlagen"] == "0.2.1"
    await integration.update.async_stop()
    from custom_components.tobibox.update import BoxUpdate

    neu = BoxUpdate(integration)
    await neu.async_laden()
    assert neu.fehlgeschlagen("box1") == "0.2.1" and neu.fehlgeschlagen("box2") is None
    assert neu.verfuegbar is None  # bis zur ersten Antwort von GitHub gilt „unbekannt“


async def test_fehlgeschlagen_ohne_gueltiges_ziel_wird_nicht_gemerkt(hass, github, integration, box_fabrik):
    b = await box_mit(box_fabrik)
    for ziel in (None, "kaputt", 5):
        await b.status(version="0.2.0", update=failed(ziel))
    assert integration.box_objekt("box1")["update_stand"]["fehlgeschlagen"] is None


async def test_cu3_3_failed_ohne_rueckfall_setzt_den_merker_nicht(hass, github, integration, box_fabrik, hass_ws_client):
    await integration.update.abfragen()
    b = await box_mit(box_fabrik)
    await b.status(version="0.2.0", update=failed("0.2.1", rueckfall=False))
    ohne_feld = failed("0.2.1")
    del ohne_feld["rueckfall"]
    await b.status(version="0.2.0", update=ohne_feld)
    await b.status(version="0.2.0", update=failed("0.2.1", rueckfall="ja"))  # nur ein echtes true zählt
    assert integration.box_objekt("box1")["update_stand"]["fehlgeschlagen"] is None
    api = await hass_ws_client(hass)
    r = await ok(api, "box/update", box="box1")  # zweiter Versuch ist möglich
    assert r["version"] == "0.2.1"


async def test_cu3_3_ein_rueckfall_ersetzt_nicht_den_merker_durch_ein_failed_davor(hass, github, integration, box_fabrik):
    b = await box_mit(box_fabrik)
    await b.status(version="0.2.0", update=failed("0.2.1"))
    await b.status(version="0.2.0", update=failed("0.2.3", rueckfall=False))
    assert integration.box_objekt("box1")["update_stand"]["fehlgeschlagen"] == "0.2.1"


async def test_erneute_meldung_derselben_version_schreibt_nicht_noch_einmal(hass, github, integration, box_fabrik, hass_storage):
    b = await box_mit(box_fabrik)
    await b.status(version="0.2.0", update=failed("0.2.1"))
    await hass.async_block_till_done()
    n = integration.update._schreibungen
    await b.status(version="0.2.0", update=failed("0.2.1"), gespeichert=True)
    await b.status(version="0.2.0", update=failed("0.2.1"))
    await hass.async_block_till_done()
    assert integration.update._schreibungen == n


async def test_merker_faellt_weg_wenn_die_box_die_version_oder_mehr_erreicht(hass, github, integration, box_fabrik):
    b = await box_mit(box_fabrik)
    await b.status(version="0.2.0", update=failed("0.2.1"))
    await b.status(version="0.2.0", update={"zustand": "ok", "version": "0.2.0", "grund": None})  # noch nicht erreicht
    assert integration.box_objekt("box1")["update_stand"]["fehlgeschlagen"] == "0.2.1"
    await b.status(version="0.2.2", update={"zustand": "ok", "version": "0.2.2", "grund": None})  # von Hand höher gebracht
    assert integration.box_objekt("box1")["update_stand"]["fehlgeschlagen"] is None


async def test_ein_neuer_fehlschlag_ersetzt_den_alten(hass, github, integration, box_fabrik):
    b = await box_mit(box_fabrik)
    await b.status(version="0.2.0", update=failed("0.2.1"))
    await b.status(version="0.2.0", update=failed("0.2.3"))
    assert integration.box_objekt("box1")["update_stand"]["fehlgeschlagen"] == "0.2.3"


async def test_der_merker_gilt_je_box(hass, github, integration, box_fabrik, hass_ws_client):
    await integration.update.abfragen()
    b1 = await box_mit(box_fabrik)
    b2 = box_fabrik("box2")
    await b2.online()
    await b2.status(version="0.2.0", update={"zustand": "ok", "version": "0.2.0", "grund": None})
    await b1.status(version="0.2.0", update=failed("0.2.1"))
    api = await hass_ws_client(hass)
    await ok(api, "box/update", box="box2")
    assert len(b2.befehle("update")) == 1 and b1.befehle("update") == []


# --------------------------------------------------------------------------
# Code-Review U3 (CU3-1, 2, 4, 5, 6)
# --------------------------------------------------------------------------


async def test_cu3_1_async_stop_schreibt_den_merker_noch_einmal(hass, github, integration, hass_storage):
    integration.update._boxen["box1"] = {"fehlgeschlagen": "0.2.1"}  # Aufgabe zum Speichern wurde (noch) nicht ausgeführt
    await integration.update.async_stop()
    assert hass_storage["tobibox.update"]["data"]["boxen"] == {"box1": {"fehlgeschlagen": "0.2.1"}}


async def test_cu3_2_abfrage_des_timers_wird_verfolgt_und_beim_stopp_abgebrochen(hass, github, integration):
    await integration.update._start_task
    github.warte = asyncio.Event()  # die Antwort kommt nie
    await integration.update._timer(None)
    await asyncio.sleep(0)
    laufend = list(integration.update._tasks)
    assert laufend and not any(t.done() for t in laufend)
    await integration.update.async_stop()
    assert all(t.done() for t in laufend)


async def test_cu3_4_genau_hundert_marken_warnen_im_protokoll(hass, github, integration, caplog):
    github.refs = [leicht(f"box-v0.{i}.0", C1) for i in range(100)]
    await integration.update.abfragen()
    assert any(r.levelname == "WARNING" and "100" in r.getMessage() for r in caplog.records)


async def test_cu3_5_zu_grosse_antwort_wird_vor_dem_lesen_abgelehnt(hass, github, integration):
    github.refs = list(github.refs)  # neues ETag: kein 304
    vorher = github.gelesen
    github.kopf_antwort = {"Content-Length": str(update_modul.ANTWORT_MAX_BYTES + 1)}
    assert await integration.update.abfragen() is False
    assert github.gelesen == vorher
    assert integration.update.verfuegbar is None


async def test_cu3_5_umleitung_steht_als_warnung_im_protokoll(hass, github, integration, caplog):
    github.status = 301
    assert await integration.update.abfragen() is False
    assert any(r.levelname == "WARNING" and "301" in r.getMessage() for r in caplog.records)


async def test_cu3_6_nach_einem_fehlschlag_versucht_der_befehl_es_schon_nach_30_s_neu(hass, github, integration):
    uhr = [1000.0]
    integration.update._zeit = lambda: uhr[0]
    github.status = 500
    await integration.update.abfragen()
    assert integration.update.verfuegbar is None
    github.status = None
    uhr[0] += 10
    await integration.update.sicher_frisch()
    assert integration.update.verfuegbar is None, "zu früh: keine neue Anfrage"
    uhr[0] += 25  # 35 s
    await integration.update.sicher_frisch()
    assert integration.update.verfuegbar == ("0.2.1", C2)


# --------------------------------------------------------------------------
# CU3-8: ein laufendes Update lehnt der Befehl ab
# --------------------------------------------------------------------------


@pytest.mark.parametrize("zustand", ["laeuft", "testing", "zurueck"])
async def test_cu3_8_update_laeuft_wird_abgelehnt(hass, github, integration, box_fabrik, hass_ws_client, zustand):
    await integration.update.abfragen()
    b = await box_mit(box_fabrik)
    await b.status(version="0.2.0", update={"zustand": zustand, "version": "0.2.0", "grund": None, "ziel": "0.2.1"})
    api = await hass_ws_client(hass)
    assert await fehler(api, "box/update", box="box1") == "update_laeuft"
    assert b.befehle("update") == []


async def test_cu3_8_nach_dem_ende_geht_der_befehl_wieder(hass, github, integration, box_fabrik, hass_ws_client):
    await integration.update.abfragen()
    b = await box_mit(box_fabrik)
    api = await hass_ws_client(hass)
    await b.status(version="0.2.0", update={"zustand": "laeuft", "version": "0.2.0", "grund": None, "ziel": "0.2.1"})
    assert await fehler(api, "box/update", box="box1") == "update_laeuft"
    await b.status(version="0.2.0", update=failed("0.2.1", rueckfall=False))
    r = await ok(api, "box/update", box="box1")
    assert r["version"] == "0.2.1"


async def test_cu3_8_offline_hat_vorrang_vor_laeuft(hass, github, integration, box_fabrik, hass_ws_client):
    await integration.update.abfragen()
    b = await box_mit(box_fabrik)
    await b.status(version="0.2.0", update={"zustand": "laeuft", "version": "0.2.0", "grund": None, "ziel": "0.2.1"})
    await b.online(False)
    api = await hass_ws_client(hass)
    assert await fehler(api, "box/update", box="box1") == "box_offline"


async def test_cu3_8_der_knopf_der_discovery_sendet_auch_nicht_in_ein_laufendes_update(hass, github, integration, box_fabrik):
    await integration.update.abfragen()
    b = await box_mit(box_fabrik)
    await b.status(version="0.2.0", update={"zustand": "testing", "version": "0.2.0", "grund": None, "ziel": "0.2.1"})
    await b.ui("update")
    assert b.befehle("update") == []


# --------------------------------------------------------------------------
# B-207 / CU3-10: „Aktualisiert auf X“ bleibt bis zum nächsten Update
# --------------------------------------------------------------------------


def im_gang(zustand="laeuft", ziel="0.2.1", version="0.2.0"):
    return {"zustand": zustand, "version": version, "grund": None, "ziel": ziel}


def fertig(version="0.2.1"):
    return {"zustand": "ok", "version": version, "grund": None, "ziel": None}


def aktualisiert(integration, box="box1"):
    st = integration.box_objekt(box)["update_stand"]
    return st["aktualisiert_auf"], st["aktualisiert_am"]


async def test_b207_uebergang_laeuft_testing_ok_merkt_version_und_zeit(hass, github, integration, box_fabrik):
    b = await box_mit(box_fabrik)
    await b.status(version="0.2.0", update=im_gang("laeuft"))
    assert aktualisiert(integration) == (None, None)
    await b.status(version="0.2.1", update=im_gang("testing", version="0.2.1"))
    assert aktualisiert(integration) == (None, None)
    await b.status(version="0.2.1", update=fertig())
    auf, am = aktualisiert(integration)
    assert auf == "0.2.1" and isinstance(am, str) and am.endswith("Z") and dt_util.parse_datetime(am) is not None


async def test_b207_wiederholtes_ok_aendert_zeit_und_speicher_nicht(hass, github, integration, box_fabrik):
    b = await box_mit(box_fabrik)
    await b.status(version="0.2.0", update=im_gang("laeuft"))
    await b.status(version="0.2.1", update=fertig())
    await hass.async_block_till_done()
    erst, n = aktualisiert(integration), integration.update._schreibungen
    await b.status(version="0.2.1", update=fertig(), gespeichert=True)
    await b.status(version="0.2.1", update=fertig())
    await hass.async_block_till_done()
    assert aktualisiert(integration) == erst and integration.update._schreibungen == n


async def test_b207_ok_ohne_vorheriges_update_setzt_nichts(hass, github, integration, box_fabrik):
    b = await box_mit(box_fabrik, version="0.2.1")  # nur „ok“ gesehen (zum Beispiel nach dem Start von HA)
    await b.status(version="0.2.1", update=fertig())
    assert aktualisiert(integration) == (None, None)


async def test_b207_ok_mit_anderer_version_als_das_ziel_setzt_nichts(hass, github, integration, box_fabrik):
    b = await box_mit(box_fabrik)
    await b.status(version="0.2.0", update=im_gang("laeuft", ziel="0.2.1"))
    await b.status(version="0.2.0", update=fertig("0.2.0"))  # die Box läuft noch auf dem alten Stand
    assert aktualisiert(integration) == (None, None)


async def test_b207_failed_setzt_nichts(hass, github, integration, box_fabrik):
    b = await box_mit(box_fabrik)
    await b.status(version="0.2.0", update=im_gang("laeuft"))
    await b.status(version="0.2.0", update=im_gang("zurueck"))
    await b.status(version="0.2.0", update=failed("0.2.1"))
    assert aktualisiert(integration) == (None, None)


async def test_b207_der_naechste_start_loescht_den_merker(hass, github, integration, box_fabrik):
    b = await box_mit(box_fabrik)
    await b.status(version="0.2.0", update=im_gang("laeuft"))
    await b.status(version="0.2.1", update=fertig())
    assert aktualisiert(integration)[0] == "0.2.1"
    await b.status(version="0.2.1", update=im_gang("laeuft", ziel="0.2.2", version="0.2.1"))
    assert aktualisiert(integration) == (None, None)
    # und scheitert das nächste, bleibt er weg
    await b.status(version="0.2.1", update=failed("0.2.2", version="0.2.1", rueckfall=False))
    assert aktualisiert(integration) == (None, None)


@pytest.mark.parametrize("zustand", ["testing", "zurueck"])
async def test_b207_auch_testing_und_zurueck_loeschen_den_merker(hass, github, integration, box_fabrik, zustand):
    b = await box_mit(box_fabrik)
    await b.status(version="0.2.0", update=im_gang("laeuft"))
    await b.status(version="0.2.1", update=fertig())
    await b.status(version="0.2.1", update=im_gang(zustand, ziel="0.2.2", version="0.2.1"))
    assert aktualisiert(integration) == (None, None)


async def test_b207_der_merker_gilt_je_box(hass, github, integration, box_fabrik):
    b1, b2 = box_fabrik("box1"), box_fabrik("box2")
    await b1.online()
    await b2.online()
    await b1.status(version="0.2.0", update=im_gang("laeuft"))
    await b1.status(version="0.2.1", update=fertig())
    await b2.status(version="0.2.0", update=fertig("0.2.0"))
    assert aktualisiert(integration, "box1")[0] == "0.2.1" and aktualisiert(integration, "box2") == (None, None)


async def test_b207_uebersteht_den_neustart_von_ha(hass, github, integration, box_fabrik, hass_storage):
    b = await box_mit(box_fabrik)
    await b.status(version="0.2.0", update=im_gang("laeuft"))
    await b.status(version="0.2.1", update=fertig())
    await hass.async_block_till_done()
    daten = hass_storage["tobibox.update"]["data"]
    assert daten["boxen"]["box1"]["aktualisiert_auf"] == "0.2.1" and "aktualisiert_am" in daten["boxen"]["box1"]
    am = aktualisiert(integration)[1]
    await integration.update.async_stop()
    from custom_components.tobibox.update import BoxUpdate

    neu = BoxUpdate(integration)
    await neu.async_laden()
    st = neu.stand("box1", {"version": "0.2.1"})
    assert (st["aktualisiert_auf"], st["aktualisiert_am"]) == ("0.2.1", am)
    assert neu.stand("box2", None)["aktualisiert_auf"] is None


async def test_b207_laden_ignoriert_kaputte_eintraege(hass, github, integration):
    from custom_components.tobibox.update import BoxUpdate

    integration.update._store._data = None
    neu = BoxUpdate(integration)

    async def laden():
        return {"tags": {}, "boxen": {"box1": {"aktualisiert_auf": "kaputt", "aktualisiert_am": 5}, "box2": {"aktualisiert_auf": "0.3.0", "aktualisiert_am": "2026-12-11T10:00:00Z"}, "box3": "x"}}

    neu._store.async_load = laden
    await neu.async_laden()
    assert neu.stand("box1", None)["aktualisiert_auf"] is None
    assert neu.stand("box2", None)["aktualisiert_auf"] == "0.3.0"
    assert neu.stand("box3", None)["aktualisiert_auf"] is None


async def test_b207_fehlgeschlagen_und_aktualisiert_stoeren_sich_nicht(hass, github, integration, box_fabrik, hass_storage):
    b = await box_mit(box_fabrik)
    await b.status(version="0.2.0", update=failed("0.2.1"))
    await b.status(version="0.2.0", update=im_gang("laeuft", ziel="0.2.2"))
    await b.status(version="0.2.2", update=fertig("0.2.2"))  # 0.2.2 >= 0.2.1: der Merker „fehlgeschlagen“ fällt, „aktualisiert“ steht
    st = integration.box_objekt("box1")["update_stand"]
    assert st["fehlgeschlagen"] is None and st["aktualisiert_auf"] == "0.2.2"
    await hass.async_block_till_done()
    assert hass_storage["tobibox.update"]["data"]["boxen"]["box1"].get("fehlgeschlagen") is None


async def test_b207_aenderung_meldet_die_box_der_seite(hass, github, integration, box_fabrik, ereignisse):
    b = await box_mit(box_fabrik)
    await b.status(version="0.2.0", update=im_gang("laeuft"))
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=3))
    await hass.async_block_till_done()
    ereignisse.clear()
    await b.status(version="0.2.1", update=fertig())
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=6))
    await hass.async_block_till_done()
    letzte = [e for e in ereignisse if e["thema"] == "boxen" and e["art"] == "geaendert" and e["daten"]["box"] == "box1"]
    assert letzte and letzte[-1]["daten"]["update_stand"]["aktualisiert_auf"] == "0.2.1"


# --------------------------------------------------------------------------
# CU1-1: Meldung „Wächter ausgefallen“ (Box) bekommt einen eigenen Text
# --------------------------------------------------------------------------


async def test_cu1_1_wachter_ausgefallen_hat_einen_deutschen_text_von_ha(hass, github, integration, box_fabrik):
    b = box_fabrik("box1")
    await b.ereignis("fehler", {"baustein": "update", "code": "wachter_ausgefallen", "text": "irgendein Text der Box"})
    e = integration.box_objekt("box1")["ereignisse"][-1]
    assert e["art"] == "fehler" and "Wächter" in e["text"] and "irgendein Text der Box" not in e["text"]
    assert "Update" in e["text"]


async def test_cu1_1_andere_fehler_behalten_den_text_der_box(hass, github, integration, box_fabrik):
    b = box_fabrik("box1")
    await b.ereignis("fehler", {"baustein": "update", "code": "rueckfall", "text": "Zurück auf den vorigen Stand."})
    assert "Zurück auf den vorigen Stand." in integration.box_objekt("box1")["ereignisse"][-1]["text"]


async def test_b207_ohne_gueltiges_ziel_im_laufenden_update_setzt_ok_nichts(hass, github, integration, box_fabrik):
    b = await box_mit(box_fabrik)
    await b.status(version="0.2.0", update={"zustand": "laeuft", "version": "0.2.0", "grund": None})
    await b.status(version="0.2.1", update=fertig())
    assert aktualisiert(integration) == (None, None)
