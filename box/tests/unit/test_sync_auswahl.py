"""Auswahl je Box im Sync (``auswahl-je-box.md`` 5.2 bis 5.4, Abschnitt 8 „Box, Integration“): echter rsync-Daemon, Probebaum, Plan, Filter, Löschen."""

from __future__ import annotations

import asyncio
import os
import shutil
import time

import pytest
from sync_helfer import Ereignisse, dateien, rsync_daemon, schreibe  # noqa: F401  (Fixture)

from tobibox import auswahl as a
from tobibox import events as ev
from tobibox import sync as s

pytestmark = pytest.mark.skipif(shutil.which("rsync") is None, reason="rsync nicht installiert")

MB = 1024 * 1024
LISTE = "a3f9c1e07b2d4856"


def E(ordner, grund="tobie", folgen=None, serie=None):
    d = {"serie": serie or f"id-{ordner}"[:60], "ordner": ordner, "grund": grund, "bytes": 0}
    if folgen is not None:
        d["folgen"] = folgen
    return d


def auswahl(eintraege, revision=1, gekuerzt=False):
    n = {"v": 1, "revision": revision, "liste_id": LISTE, "auswahl_id": f"id{revision}", "gekuerzt": gekuerzt, "eintraege": eintraege}
    r = a.parse_auswahl(n)
    assert r.gueltig, r.grund
    return r.auswahl


def platz_von(d, kapazitaet):
    """Ein Dateisystem fester Größe: frei = Kapazität − belegt (Medienordner, ``.rsync-partial``, ``.rsync-tmp``)."""

    def belegt(ordner):
        return sum(p.stat().st_size for p in ordner.rglob("*") if p.is_file()) if ordner.exists() else 0

    return lambda p: kapazitaet - belegt(d.box) - belegt(d.partial) - belegt(d.partial.parent / ".rsync-tmp")


def baue(d, eintraege=None, *, revision=1, aktuell=None, playlist=None, einlesen=None, kap=None, gekuerzt=False, zeit=None, sp=None,
         netz="home", **kw):
    aus = Ereignisse()
    sp = sp or a.AuswahlSpeicher(d.box.parent / "var")
    if eintraege is not None:
        sp.annehmen(auswahl(eintraege, revision, gekuerzt))

    async def datei():
        return aktuell() if callable(aktuell) else aktuell

    async def liste():
        r = playlist() if callable(playlist) else playlist
        return r or []

    sy = s.Sync(
        d.konfig("medien", **kw.pop("konfig", {})), d.box, ausgabe=aus,
        aktuelle_datei=datei if aktuell is not None else None,
        playlist_dateien=liste if playlist is not None else None,
        einlesen=einlesen, partial_dir=d.partial, auswahl=sp,
        freier_platz=platz_von(d, kap) if kap is not None else None,
        zeit=zeit, **kw,
    )
    sy.setze_netz(netz)
    sy.setze_lader(False)
    return sy, aus, sp


async def lauf(sy, grund="ha"):
    assert await sy.start(grund)
    await sy.warte_ende()


def fertig(aus):
    assert aus.abbruch() is None, aus.abbruch()
    f = aus.fertig()
    assert f is not None
    return f


@pytest.fixture(autouse=True)
def keine_loeschgrenze(monkeypatch):
    """Die Auswahl-Löschgrenze gilt erst ab 1 GB Medien-Bytes; die Tests arbeiten mit Bytes. Ohne ``grenzen`` gibt es sie darum nicht."""
    monkeypatch.setattr(s, "MIN_MEDIEN_BYTES", 10**18)


@pytest.fixture
def grenzen(monkeypatch):
    """Die Grenze gilt schon bei kleinen Zahlen."""
    monkeypatch.setattr(s, "MIN_MEDIEN_BYTES", 1)


# --- Probebaum (Box-Review): Sonderzeichen ---------------------------------------------------------------------


def probebaum(d):
    q = d.quelle
    for ordner, dat in {
        "a[1]*": ["01.mp3"], "[x]": ["02.mp3"], "sp ace ": ["f 1.mp3", "ende .mp3"], "-dash": ["-f.mp3"], "Märchen ü": ["Tür.mp3"],
        "nicht gewählt": ["x.mp3"], "serie": ["serie.json", "f1.mp3", "f2.mp3", "cover.jpg", "folder.jpg", "._f1.mp3", "f3.mp3"],
        "ordner-serie": ["serie.json", "Folge A/01.wav", "Folge A/02.wav", "Folge B/01.wav", "cover.png", "@eaDir/x"],
    }.items():
        for f in dat:
            schreibe(q / ordner / f, f.encode() * 10)
    schreibe(q / "eingang" / "neu.mp3")
    schreibe(q / "_upload" / "x.mp3")


async def test_auswahl_holt_nur_die_gewaehlten_ordner_mit_sonderzeichen(rsync_daemon):
    d = rsync_daemon
    probebaum(d)
    sy, aus, sp = baue(d, [E("a[1]*"), E("[x]", "haekchen"), E("sp ace ", "alter"), E("-dash", "neu"), E("Märchen ü", "tobie"), E("ordner-serie", "tobie")])
    await lauf(sy)
    f = fertig(aus)
    assert dateien(d.box) == {
        "a[1]*/01.mp3", "[x]/02.mp3", "sp ace /f 1.mp3", "sp ace /ende .mp3", "-dash/-f.mp3", "Märchen ü/Tür.mp3",
        "ordner-serie/serie.json", "ordner-serie/Folge A/01.wav", "ordner-serie/Folge A/02.wav", "ordner-serie/Folge B/01.wav",
    }  # nicht gewählt, eingang, _upload, @eaDir, Cover: nie; ``._*`` auch nicht
    assert f.neu == 10 and f.geloescht == 0 and f.weggelassen == 0
    assert sp.status()["genommen"] == 6 and sp.sperre == 1 and sp.wartet() is None


async def test_filter_datei_alle_regeln_in_fester_reihenfolge_je_rsync_neu(rsync_daemon, monkeypatch):
    d = rsync_daemon
    probebaum(d)
    geschrieben, befehle = [], []
    echt = s.schreibe_filter
    monkeypatch.setattr(s, "schreibe_filter", lambda pfad, text: (geschrieben.append(text), echt(pfad, text))[1])
    sy, aus, sp = baue(d, [E("a[1]*")], aktuell="a[1]*/01.mp3")
    orig = sy._rsync_lauf

    async def spion(cmd, **kw):
        befehle.append(cmd)
        return await orig(cmd, **kw)

    sy._rsync_lauf = spion
    await lauf(sy)
    fertig(aus)
    assert len(geschrieben) == 2  # Trockenlauf und echter Lauf: je rsync neu
    zeilen = geschrieben[-1].splitlines()
    assert zeilen[0] == "- /a\\[1]\\*/01.mp3"  # (1) spielende Datei zuerst
    ende = zeilen.index("+ /a\\[1]\\*/")
    assert zeilen[1 : ende] == [f"- {x}" for x in s.AUSSCHLUESSE] + [f"- {x}" for x in s.NIE_AUF_DIE_BOX] + ["- /a\\[1]\\*/.box/***"]  # (2), (3) vor den Includes; Schneller Start 5.2: ``- /o/.box/***`` immer
    assert zeilen[ende:] == ["+ /a\\[1]\\*/", "+ /a\\[1]\\*/***", "- *"]  # (4), (5) als letzte Regel
    assert not (d.box / "a[1]*" / "01.mp3").exists()  # die spielende Datei kam nicht (Ausnahme zuerst)
    # Quellen-Lauf: erster rsync, ohne Auswahlregeln, mit den festen Ausschlüssen; Auswahl-Läufe: nur ``--include-from``, keine eigenen ``--exclude``
    quelle, rest = befehle[0], befehle[1:]
    assert "--list-only" in quelle and not any(x.startswith("--include-from") for x in quelle) and "--exclude=@*" in quelle
    assert len(rest) == 2
    for c in rest:
        assert any(x == f"--include-from={sp.filter_pfad}" for x in c) and not any(x.startswith("--exclude") for x in c)
    assert (sp.filter_pfad.stat().st_mode & 0o777) == 0o600


async def test_folgen_ziel_holt_nur_die_folge_mit_geschwistern_draussen(rsync_daemon):
    d = rsync_daemon
    probebaum(d)
    sy, aus, _ = baue(d, [E("serie", folgen=["f1.mp3"]), E("ordner-serie", "haekchen", folgen=["Folge A"])])
    await lauf(sy)
    fertig(aus)
    assert dateien(d.box) == {"serie/serie.json", "serie/f1.mp3", "ordner-serie/serie.json", "ordner-serie/Folge A/01.wav", "ordner-serie/Folge A/02.wav"}


async def test_abwaehlen_loescht_ordner_und_folgen_nie_cover_und_serie_json(rsync_daemon):
    d = rsync_daemon
    probebaum(d)
    for f in ("serie.json", "f1.mp3", "f2.mp3", "f3.mp3", "cover.jpg"):
        schreibe(d.box / "serie" / f, b"alt")
    schreibe(d.box / "weg" / "a.mp3", b"w" * 50)
    schreibe(d.box / "ordner-serie" / "Folge Z" / "01.wav", b"z")
    schreibe(d.box / "ordner-serie" / "notiz.txt", b"n")
    sy, aus, sp = baue(d, [E("serie", folgen=["f1.mp3"]), E("ordner-serie", "tobie", folgen=["Folge A"])])
    await lauf(sy)
    f = fertig(aus)
    gesamt = dateien(d.box)
    assert "weg/a.mp3" not in gesamt and "serie/f2.mp3" not in gesamt and "serie/f3.mp3" not in gesamt
    assert "ordner-serie/Folge Z/01.wav" not in gesamt  # nicht gewählter Folgen-Ordner weg
    assert {"serie/serie.json", "serie/f1.mp3", "serie/cover.jpg", "ordner-serie/notiz.txt", "ordner-serie/Folge A/01.wav"} <= gesamt  # Cover und Unbekanntes bleiben
    assert f.geloescht == 4  # weg, f2, f3, Folge Z (je Ordner bzw. Folge)
    assert not [p for p in d.box.iterdir() if p.name.startswith(".loeschen-")]  # nichts bleibt umbenannt liegen


async def test_aufraeumen_ist_idempotent_und_loeschen_reste_werden_entfernt(rsync_daemon):
    d = rsync_daemon
    schreibe(d.quelle / "x" / "a.mp3")
    schreibe(d.box / ".loeschen-7" / "rest.mp3", b"r")  # Rest eines abgebrochenen Aufräumens
    schreibe(d.partial.parent / ".rsync-tmp" / "halb", b"h")
    sy, aus, _ = baue(d, [E("x")])
    await lauf(sy)
    fertig(aus)
    assert not (d.box / ".loeschen-7").exists() and not (d.partial.parent / ".rsync-tmp" / "halb").exists()
    sy2, aus2, _ = baue(d, [E("x")], revision=1)
    await lauf(sy2)
    assert fertig(aus2) == ev.SyncFertig(neu=0, geloescht=0, weggelassen=0)


async def test_nicht_gefunden_loescht_die_lokale_kopie_nicht(rsync_daemon):
    d = rsync_daemon
    schreibe(d.quelle / "da" / "a.mp3")
    schreibe(d.box / "fehlt-am-nas" / "a.mp3", b"lokal")
    schreibe(d.box / "uebrig" / "a.mp3", b"u")
    sy, aus, sp = baue(d, [E("fehlt-am-nas", "tobie"), E("da", "haekchen")])
    await lauf(sy)
    fertig(aus)
    assert "fehlt-am-nas/a.mp3" in dateien(d.box) and "uebrig/a.mp3" not in dateien(d.box)
    assert sp.status()["nicht_gefunden_anzahl"] == 1 and sp.status()["weggelassen_anzahl"] == 0


async def test_gekuerzt_loescht_ohne_platzbedarf_nichts(rsync_daemon):
    d = rsync_daemon
    schreibe(d.quelle / "da" / "a.mp3")
    schreibe(d.box / "nicht-in-liste" / "a.mp3", b"x")
    sy, aus, _ = baue(d, [E("da")], gekuerzt=True)
    await lauf(sy)
    assert fertig(aus).geloescht == 0 and "nicht-in-liste/a.mp3" in dateien(d.box)


# --- Zustände: nie gesehen, gespeichert, ungültig ------------------------------------------------------------------


async def test_ohne_je_eine_auswahl_wird_wie_bisher_gespiegelt(rsync_daemon):
    d = rsync_daemon
    schreibe(d.quelle / "x" / "a.mp3")
    schreibe(d.quelle / "y" / "b.mp3")
    sy, aus, sp = baue(d, None)
    await lauf(sy)
    assert fertig(aus).weggelassen == 0 and dateien(d.box) == {"x/a.mp3", "y/b.mp3"} and sp.status() is None


async def test_ungueltige_auswahl_ohne_gespeicherten_stand_holt_und_loescht_nichts(rsync_daemon):
    d = rsync_daemon
    schreibe(d.quelle / "x" / "a.mp3")
    schreibe(d.box / "alt" / "a.mp3", b"alt")
    sy, aus, sp = baue(d, None)
    sp.markiere_ungueltig()
    await lauf(sy)
    assert aus.abbruch() == "auswahl_ungueltig" and aus.fertig() is None
    assert dateien(d.box) == {"alt/a.mp3"}


async def test_gespeicherter_stand_gilt_nach_neustart_auch_ohne_thema(rsync_daemon):
    d = rsync_daemon
    schreibe(d.quelle / "x" / "a.mp3")
    schreibe(d.quelle / "y" / "b.mp3")
    sy, aus, sp = baue(d, [E("x")])
    await lauf(sy)
    fertig(aus)
    sp2 = a.AuswahlSpeicher(d.box.parent / "var")  # Neustart: nur die Datei, kein Thema, kein Netz zum Broker
    assert sp2.laden() == "datei"
    assert sp2.status()["genommen"] == 1  # vor dem ersten Lauf nach dem Neustart: der gespeicherte Stand
    sy2, aus2, _ = baue(d, None, sp=sp2)
    await lauf(sy2)
    fertig(aus2)
    assert dateien(d.box) == {"x/a.mp3"}  # nicht in den Spiegelmodus gekippt


async def test_ungueltige_nachricht_bei_gespeichertem_stand_laeuft_mit_dem_alten_stand(rsync_daemon):
    d = rsync_daemon
    schreibe(d.quelle / "x" / "a.mp3")
    schreibe(d.quelle / "y" / "b.mp3")
    sy, aus, sp = baue(d, [E("x")])
    sp.markiere_ungueltig()
    await lauf(sy)
    fertig(aus)
    assert dateien(d.box) == {"x/a.mp3"}


# --- Platz, Verdrängen, Vorrang --------------------------------------------------------------------------------------


async def test_platzmangel_streng_nach_vorrang_und_fehlt_mb(rsync_daemon):
    d = rsync_daemon
    for o, n in (("a", 400), ("b", 700), ("c", 100)):
        schreibe(d.quelle / o / "f.mp3", b"x" * n)
    sy, aus, sp = baue(d, [E("a", "tobie"), E("b", "haekchen"), E("c", "alter")], kap=1000)
    await lauf(sy)
    f = fertig(aus)
    assert dateien(d.box) == {"a/f.mp3"} and f.weggelassen == 2  # c passt zwar, wird aber nicht in die Lücke gefüllt (F3)
    st = sp.status()
    assert st["weggelassen_ab"] == 1 and st["uebersprungen"] == [] and st["weggelassen_anzahl"] == 2
    assert st["weggelassen_beispiele"] == ["id-b", "id-c"] and st["fehlt_mb"] == 1  # 800 Byte, aufgerundet


async def test_ueberspringen_in_tobie_kleineres_spaeteres_ziel_wird_genommen(rsync_daemon):
    d = rsync_daemon
    for o, n in (("ue", 50), ("gross", 900), ("klein", 100), ("hk", 20)):
        schreibe(d.quelle / o / "f.mp3", b"x" * n)
    sy, aus, sp = baue(d, [E("ue", "immer"), E("gross", "tobie"), E("klein", "tobie"), E("hk", "haekchen")], kap=300)
    await lauf(sy)
    fertig(aus)
    assert dateien(d.box) == {"ue/f.mp3", "klein/f.mp3", "hk/f.mp3"}
    st = sp.status()
    assert st["uebersprungen"] == [1] and st["weggelassen_ab"] is None and st["weggelassen_anzahl"] == 1


async def test_alter_grund_immer_passt_nicht_wird_uebersprungen_ohne_abbruch(rsync_daemon):
    d = rsync_daemon
    schreibe(d.quelle / "ue" / "f.mp3", b"x" * 500)
    sy, aus, sp = baue(d, [E("ue", "immer")], kap=100)
    await lauf(sy)
    assert aus.abbruch() != "kein_platz" and dateien(d.box) == set()  # ``immer`` = ``tobie``: übersprungen, kein Sonderabbruch


async def test_verdraengen_loescht_vorab_abgewaehltes_dann_weggelassenes_niedrigster_vorrang_zuerst(rsync_daemon):
    d = rsync_daemon
    schreibe(d.quelle / "neu" / "f.mp3", b"n" * 500)
    schreibe(d.quelle / "alt1" / "f.mp3", b"a" * 200)
    schreibe(d.quelle / "alt2" / "f.mp3", b"b" * 200)
    schreibe(d.box / "alt1" / "f.mp3", b"a" * 200)  # Weggelassenes, Vorrang 1
    schreibe(d.box / "alt2" / "f.mp3", b"b" * 200)  # Weggelassenes, Vorrang 2 (niedriger)
    schreibe(d.box / "abgewaehlt" / "f.mp3", b"c" * 100)
    # Kapazität 600: belegt 500, frei 100; Bedarf 500 + Reserve 0
    sy, aus, sp = baue(d, [E("neu", "tobie"), E("alt1", "alter"), E("alt2", "neu")], kap=600)
    await lauf(sy)
    f = fertig(aus)
    # Platz für „neu“ (500): frei 100 + abgewählt 100 = 200 < 500 → alt2 (300) ... frei 400 → alt1 (niedrigerer Vorrang zuerst: alt2, dann alt1)
    assert dateien(d.box) == {"neu/f.mp3"} and f.geloescht == 3
    assert sp.status()["weggelassen_ab"] == 1


async def test_vorab_loeschen_nur_wenn_noetig_sonst_nach_dem_holen(rsync_daemon):
    d = rsync_daemon
    schreibe(d.quelle / "neu" / "f.mp3", b"n" * 100)
    schreibe(d.box / "abgewaehlt" / "f.mp3", b"c" * 100)
    stand = []

    async def einlesen():
        stand.append(dateien(d.box))

    sy, aus, _ = baue(d, [E("neu")], kap=1000, einlesen=einlesen)
    orig = sy._rsync_holen

    async def holen(cmd):
        stand.append(("beim_holen", dateien(d.box)))
        return await orig(cmd)

    sy._rsync_holen = holen
    await lauf(sy)
    fertig(aus)
    assert stand[0] == ("beim_holen", {"abgewaehlt/f.mp3"})  # Platz reicht: erst holen, dann aufräumen
    assert stand[1] == {"neu/f.mp3"}


async def test_kein_platz_im_trockenlauf_loescht_nichts(rsync_daemon, monkeypatch):
    d = rsync_daemon
    schreibe(d.quelle / "neu" / "f.mp3", b"n" * 1000)
    schreibe(d.box / "abgewaehlt" / "f.mp3", b"c" * 100)
    sy, aus, _ = baue(d, [E("neu")], kap=1500)
    monkeypatch.setattr(s, "platz_toleranz", lambda n: 0)
    # Die Rechnung des Plans sagt „passt“ (Kapazität 1500), doch frei ändert sich vor dem Prüfen: die Platte ist voller als gedacht
    voll = platz_von(d, 1500)
    stand = {"n": 0}

    def frei(p):
        stand["n"] += 1
        return voll(p) if stand["n"] <= 1 else voll(p) - 1000  # ab der zweiten Frage fehlt Platz

    sy._freier_platz_gegeben = frei
    await lauf(sy)
    assert aus.abbruch() == "kein_platz" and "abgewaehlt/f.mp3" in dateien(d.box)  # nichts gelöscht, nichts geholt


async def test_nach_dem_vorab_loeschen_reicht_der_platz_nicht_kein_platz_vor_dem_holen(rsync_daemon, monkeypatch):
    d = rsync_daemon
    schreibe(d.quelle / "neu" / "f.mp3", b"n" * 500)
    schreibe(d.box / "abgewaehlt" / "f.mp3", b"c" * 100)
    # Kapazität 400: frei 300, 100 löschbar → Kapazität 400 < 500: „neu“ wird weggelassen (kein Abbruch)
    # Darum der Plan mit einer größeren Kapazität, danach „verschwindet“ Platz (Dateien anderer Programme)
    sy, aus, _ = baue(d, [E("neu")], kap=700)
    monkeypatch.setattr(s, "platz_toleranz", lambda n: 10_000)  # Toleranz groß: der Abbruch vor dem Löschen greift nicht
    voll = platz_von(d, 700)
    belegt_anderes = {"x": 0}
    fest = {"n": 0}

    def frei(p):
        fest["n"] += 1
        return voll(p) - (300 if fest["n"] >= 2 else 0)  # nach dem Plan fehlen 300 Byte

    sy._freier_platz_gegeben = frei
    await lauf(sy)
    assert aus.abbruch() == "kein_platz"
    e = [x for x in aus.liste if isinstance(x, ev.SyncAbgebrochen)][0]
    assert e.geloescht == 1 and "abgewaehlt/f.mp3" not in dateien(d.box) and "neu/f.mp3" not in dateien(d.box)  # gelöscht, aber nicht geholt


# --- Schutz der spielenden Serie -----------------------------------------------------------------------------------------


async def test_spielende_serie_und_warteschlange_werden_nie_geloescht(rsync_daemon):
    d = rsync_daemon
    schreibe(d.quelle / "x" / "a.mp3")
    schreibe(d.box / "spielt" / "a.mp3", b"s")
    schreibe(d.box / "queue" / "b.mp3", b"q")
    schreibe(d.box / "weg" / "c.mp3", b"w")
    sy, aus, _ = baue(d, [E("x")], aktuell="spielt/a.mp3", playlist=["queue/b.mp3", "spielt/a.mp3"])
    await lauf(sy)
    fertig(aus)
    assert dateien(d.box) == {"x/a.mp3", "spielt/a.mp3", "queue/b.mp3"}


async def test_b6_abgewaehlter_ordner_bleibt_stehen_eine_info_zeile_mit_grund(rsync_daemon):
    """B6 (02.12.): Spielt ein abgewählter Ordner oder steht er in der Warteschlange, sagt das Protokoll warum (eine Zeile je Ordner und Lauf)."""
    import logging

    zeilen: list = []

    class H(logging.Handler):
        def emit(self, record):
            zeilen.append(record)

    log = logging.getLogger("tobibox")
    alt, ebene = log.handlers[:], log.level
    log.handlers = [H()]
    log.setLevel(logging.DEBUG)
    try:
        d = rsync_daemon
        schreibe(d.quelle / "x" / "a.mp3")
        schreibe(d.box / "spielt" / "a.mp3", b"s")
        schreibe(d.box / "spielt" / "b.mp3", b"s")
        schreibe(d.box / "queue" / "b.mp3", b"q")
        schreibe(d.box / "weg" / "c.mp3", b"w")
        sy, aus, _ = baue(d, [E("x")], aktuell="spielt/a.mp3", playlist=["queue/b.mp3", "spielt/a.mp3", "spielt/b.mp3"])
        await lauf(sy)
        fertig(aus)
    finally:
        log.handlers = alt
        log.setLevel(ebene)
    assert dateien(d.box) == {"x/a.mp3", "spielt/a.mp3", "spielt/b.mp3", "queue/b.mp3"}
    behalten = [r for r in zeilen if r.ereignis == "aufraeumen" and r.ergebnis == "behalten"]
    assert sorted((r.daten["ordner"], r.daten["grund"]) for r in behalten) == [("queue", "warteschlange"), ("spielt", "spielt")]  # Ü3-B11: Klartext, kein ``ascii()``
    assert all(r.levelno == logging.INFO for r in behalten) and len(behalten) == 2


async def test_b6_keine_behalten_zeile_bei_gekuerzter_auswahl_und_fuer_ordner_der_auswahl(rsync_daemon):
    """NP-8: Ein Ordner, der in der Auswahl steht und spielt, ist nicht abgewählt; bei ``gekuerzt`` ist ein fehlender Ordner nur weggelassen."""
    import logging

    zeilen: list = []

    class H(logging.Handler):
        def emit(self, record):
            zeilen.append(record)

    log = logging.getLogger("tobibox")
    alt, ebene = log.handlers[:], log.level
    log.handlers = [H()]
    log.setLevel(logging.DEBUG)
    try:
        d = rsync_daemon
        schreibe(d.quelle / "x" / "a.mp3")
        schreibe(d.box / "x" / "a.mp3")
        schreibe(d.box / "weg" / "c.mp3", b"w")
        sy, aus, _ = baue(d, [E("x")], aktuell="x/a.mp3", playlist=["weg/c.mp3"], gekuerzt=True)
        await lauf(sy)
        fertig(aus)
        sy, aus, _ = baue(d, [E("x")], revision=2, aktuell="x/a.mp3", playlist=[])
        await lauf(sy)
        fertig(aus)
    finally:
        log.handlers = alt
        log.setLevel(ebene)
    assert not [r for r in zeilen if r.ereignis == "aufraeumen" and r.ergebnis == "behalten"]


async def test_wird_zwischen_den_ordnern_etwas_aufgelegt_bleibt_dieser_ordner(rsync_daemon):
    d = rsync_daemon
    schreibe(d.quelle / "x" / "a.mp3")
    for o in ("w1", "w2", "w3"):
        schreibe(d.box / o / "a.mp3", b"w" * (10 if o == "w1" else 5))
    aufrufe = {"n": 0}

    def playlist():
        aufrufe["n"] += 1
        return ["w2/a.mp3"] if aufrufe["n"] >= 3 else []  # direkt vor dem zweiten Ordner liegt etwas aus w2 in der Warteschlange

    sy, aus, _ = baue(d, [E("x")], aktuell="x/a.mp3", playlist=playlist)
    await lauf(sy)
    fertig(aus)
    assert "w2/a.mp3" in dateien(d.box) and "w1/a.mp3" not in dateien(d.box)


async def test_mpd_ohne_auskunft_loescht_nichts(rsync_daemon):
    d = rsync_daemon
    schreibe(d.quelle / "x" / "a.mp3")
    schreibe(d.box / "weg" / "c.mp3", b"w")

    def kaputt():
        raise ConnectionError("MPD nicht erreichbar")

    sy, aus, _ = baue(d, [E("x")], playlist=kaputt)
    await lauf(sy)
    fertig(aus)
    assert "weg/c.mp3" in dateien(d.box) and "x/a.mp3" in dateien(d.box)  # geholt wird, gelöscht nicht


# --- Abbruch ---------------------------------------------------------------------------------------------------------------


async def test_abbruch_mitten_im_aufraeumen_meldet_geloescht_und_liest_neu_ein(rsync_daemon):
    d = rsync_daemon
    schreibe(d.quelle / "x" / "a.mp3")
    for o in ("w1", "w2", "w3"):
        schreibe(d.box / o / "a.mp3", b"w")
    eingelesen = []

    async def einlesen():
        eingelesen.append(1)

    zahl = {"n": 0}
    sy, aus, sp = baue(d, [E("x")], playlist=lambda: (zahl.__setitem__("n", zahl["n"] + 1), sy._abbrechen_anfordern("akku_tiefstand") if zahl["n"] == 3 else None, [])[2],
                       einlesen=einlesen)
    await lauf(sy)
    abbruch = [x for x in aus.liste if isinstance(x, ev.SyncAbgebrochen)]
    assert abbruch and abbruch[0].grund == "akku_tiefstand"
    assert 1 <= abbruch[0].geloescht <= 2  # bis zum Abbruch gelöscht (zwischen den Ordnern geprüft)
    assert eingelesen  # MPD wird auch nach einem Abbruch neu eingelesen
    assert not [p for p in d.box.iterdir() if p.name.startswith(".loeschen-")]
    # nächster Lauf räumt den Rest auf (idempotent)
    sy2, aus2, _ = baue(d, None, sp=sp)
    await lauf(sy2)
    fertig(aus2)
    assert dateien(d.box) == {"x/a.mp3"}


async def test_f1_abbruch_herunterfahren_mitten_im_aufraeumen_laesst_einen_stimmigen_stand(rsync_daemon):
    """Wie ``akku_tiefstand``: zwischen den Ordnern endet das Löschen, nichts Halbes bleibt, der nächste Lauf räumt den Rest auf."""
    d = rsync_daemon
    schreibe(d.quelle / "x" / "a.mp3")
    for o in ("w1", "w2", "w3"):
        schreibe(d.box / o / "a.mp3", b"w")
    eingelesen = []

    async def einlesen():
        eingelesen.append(1)

    zahl = {"n": 0}
    sy, aus, sp = baue(d, [E("x")], playlist=lambda: (zahl.__setitem__("n", zahl["n"] + 1), sy._abbrechen_anfordern("herunterfahren") if zahl["n"] == 3 else None, [])[2],
                       einlesen=einlesen)
    await lauf(sy)
    abbruch = [x for x in aus.liste if isinstance(x, ev.SyncAbgebrochen)]
    assert abbruch and abbruch[0].grund == "herunterfahren"
    assert 1 <= abbruch[0].geloescht <= 2
    assert eingelesen
    assert not [p for p in d.box.iterdir() if p.name.startswith(".loeschen-")]
    assert not sy.laeuft
    sy2, aus2, _ = baue(d, None, sp=sp)  # der Sync läuft beim nächsten Start ganz normal weiter
    await lauf(sy2)
    fertig(aus2)
    assert dateien(d.box) == {"x/a.mp3"}


async def test_f4_gesperrter_start_startet_keinen_lauf_weder_start_noch_takt(rsync_daemon):
    d = rsync_daemon
    schreibe(d.quelle / "x" / "a.mp3")
    sy, aus, _ = baue(d, [E("x")])
    gesperrt = {"ja": True}
    sy.start_gesperrt = lambda: gesperrt["ja"]
    assert await sy.start("ha") is False and await sy.start("ziel_fehlt", ev.Ziel("x")) is False
    assert await sy.takt() is False
    assert not sy.laeuft and ev.SyncGestartet not in aus.typen
    assert aus.typen == [ev.SyncAbgebrochen, ev.SyncAbgebrochen]  # wie eine verneinende Regel: ``regel``
    assert all(e.grund == "regel" for e in aus.liste)
    gesperrt["ja"] = False  # ``HerunterfahrenFehlgeschlagen``: normal weiter
    aus.liste.clear()
    await lauf(sy)
    fertig(aus)
    assert dateien(d.box) == {"x/a.mp3"}


async def test_netz_weg_nach_dem_loeschen_gelöscht_wird_gemeldet(rsync_daemon):
    d = rsync_daemon
    schreibe(d.quelle / "neu" / "f.mp3", b"n" * 500)
    schreibe(d.box / "weg" / "f.mp3", b"c" * 100)
    sy, aus, _ = baue(d, [E("neu")], kap=550)

    async def netz_weg(cmd):
        raise s._Abbruch("netz_weg")

    sy._rsync_holen = netz_weg
    await lauf(sy)
    e = [x for x in aus.liste if isinstance(x, ev.SyncAbgebrochen)][0]
    assert e.grund == "netz_weg" and e.geloescht == 1  # das Vorab-Löschen zählt auch beim Abbruch


# --- Löschgrenzen und Bestätigung -----------------------------------------------------------------------------------------


def lokal_aufbauen(d, gross=1000, rest=("a", "b", "c")):
    """Vier Ordner mit je ``gross`` Byte lokal; die Auswahl behält nur ``a`` (Löschliste = 75 % → über 25 %)."""
    for o in rest + ("d",):
        schreibe(d.box / o / "f.mp3", b"x" * gross)
        schreibe(d.quelle / o / "f.mp3", b"x" * gross)


async def test_mehr_als_25_prozent_wartet_loescht_nichts_und_der_status_zeigt_den_plan(rsync_daemon, grenzen):
    d = rsync_daemon
    lokal_aufbauen(d)
    schreibe(d.quelle / "neu" / "f.mp3", b"n" * 100)
    sy, aus, sp = baue(d, [E("a", "tobie"), E("neu", "tobie")], kap=100_000)
    await lauf(sy)
    f = fertig(aus)  # kein Abbruch: SyncFertig, der Status trägt ``wartet``
    st = sp.status()
    assert st["wartet"] == {"revision": 1, "bytes": 3000, "anzahl": 3, "grund": "auswahl"}
    assert st["genommen"] == 2  # voller berechneter Plan, als wäre bestätigt
    assert f.geloescht == 0 and {"b/f.mp3", "c/f.mp3", "d/f.mp3"} <= dateien(d.box)
    assert "neu/f.mp3" in dateien(d.box)  # O5 neu: ein Ziel der Stufe tobie, das ohne Löschen passt, wird trotzdem geholt
    assert sp.sperre == 1
    sp2 = a.AuswahlSpeicher(d.box.parent / "var")
    sp2.laden()
    assert sp2.wartet() == st["wartet"]  # überlebt den Neustart


async def test_beim_warten_holt_die_box_nur_immer_und_tobie_ohne_loeschen(rsync_daemon, grenzen):
    d = rsync_daemon
    lokal_aufbauen(d)
    for o, n in (("t-passt", 100), ("t-gross", 90_000), ("hk", 10)):
        schreibe(d.quelle / o / "f.mp3", b"n" * n)
    # Kapazität 5000 − belegt 4000 = frei 1000: t-passt (100) passt, t-gross nicht, hk (Stufe haekchen) wird beim Warten nicht geholt
    sy, aus, sp = baue(d, [E("a", "tobie"), E("t-passt", "tobie"), E("t-gross", "tobie"), E("hk", "haekchen")], kap=5000)
    await lauf(sy)
    fertig(aus)
    assert sp.wartet() is not None
    assert dateien(d.box) >= {"t-passt/f.mp3", "b/f.mp3"} and "hk/f.mp3" not in dateien(d.box) and "t-gross/f.mp3" not in dateien(d.box)


async def test_beim_warten_zu_wenig_platz_nach_trockenlauf_holt_nichts(rsync_daemon, grenzen):
    """B10-Review: Teilplan hat Einträge, aber frei < Bytes + Reserve: ``wartet_nichts_geholt``, kein Holen-Lauf, kein Fehler, neu = 0."""
    d = rsync_daemon
    lokal_aufbauen(d)
    schreibe(d.quelle / "neu" / "f.mp3", b"n" * 100)
    sy, aus, sp = baue(d, [E("a", "tobie"), E("neu", "tobie")], kap=100_000)
    orig_trocken = sy._trockenlauf

    async def trocken_dann_voll(*args, **kw):
        r = await orig_trocken(*args, **kw)
        sy._freier_platz_gegeben = lambda p: 0  # nach dem Trockenlauf ist die Platte voll
        return r

    sy._trockenlauf = trocken_dann_voll
    holen = []
    orig_holen = sy._rsync_holen

    async def spion(cmd):
        holen.append(cmd)
        return await orig_holen(cmd)

    sy._rsync_holen = spion
    await lauf(sy)
    f = fertig(aus)  # kein Abbruch
    assert sp.wartet() is not None
    assert holen == [] and f.neu == 0 and "neu/f.mp3" not in dateien(d.box)


async def test_beim_warten_wird_nicht_mit_delete_gelaufen(rsync_daemon, grenzen):
    d = rsync_daemon
    lokal_aufbauen(d)
    schreibe(d.box / "a" / "extra.mp3", b"e")  # läge rsync ``--delete`` vor, ginge es weg
    sy, aus, sp = baue(d, [E("a", "tobie")], kap=100_000)
    befehle = []
    orig = sy._rsync_lauf

    async def spion(cmd, **kw):
        befehle.append(cmd)
        return await orig(cmd, **kw)

    sy._rsync_lauf = spion
    await lauf(sy)
    fertig(aus)
    assert sp.wartet() is not None
    assert "b/f.mp3" in dateien(d.box) and not any("--delete" in c for c in befehle)


async def test_bestaetigung_hebt_die_grenze_auf_und_loescht_dann(rsync_daemon, grenzen):
    d = rsync_daemon
    lokal_aufbauen(d)
    sy, aus, sp = baue(d, [E("a", "tobie")], kap=100_000)
    await lauf(sy)
    fertig(aus)
    w = sp.wartet()
    assert w["bytes"] == 3000 and w["anzahl"] == 3
    assert sp.bestaetige(w["revision"], w["bytes"], w["anzahl"]) is None
    sy2, aus2, _ = baue(d, None, sp=sp, kap=100_000)
    await lauf(sy2, "loeschen_bestaetigt")
    f = fertig(aus2)
    assert dateien(d.box) == {"a/f.mp3"} and f.geloescht == 3
    assert sp.wartet() is None and sp.bestaetigung is None  # die Bestätigung ist verbraucht


async def test_groesserer_plan_als_bestaetigt_wartet_erneut(rsync_daemon, grenzen):
    d = rsync_daemon
    lokal_aufbauen(d)
    sy, aus, sp = baue(d, [E("a", "tobie")], kap=100_000)
    await lauf(sy)
    w = sp.wartet()
    sp.bestaetige(w["revision"], w["bytes"], w["anzahl"])
    schreibe(d.box / "d" / "mehr.mp3", b"x" * 500)  # inzwischen liegt mehr da: der Plan wird größer als die Obergrenze (+ 2 %)
    sy2, aus2, _ = baue(d, None, sp=sp, kap=100_000)
    await lauf(sy2, "loeschen_bestaetigt")
    fertig(aus2)
    assert sp.wartet()["bytes"] == 3500 and dateien(d.box) >= {"b/f.mp3", "d/mehr.mp3"}


async def test_eine_andere_namensmenge_wartet_erneut(rsync_daemon, grenzen):
    d = rsync_daemon
    lokal_aufbauen(d)
    sy, aus, sp = baue(d, [E("a", "tobie")], kap=100_000)
    await lauf(sy)
    w = sp.wartet()
    sp.bestaetige(w["revision"], w["bytes"], w["anzahl"])
    sp.bestaetigung["ordner"] = ["b", "c", "x"]  # die Menge passt nicht mehr (d fehlt)
    sy2, aus2, _ = baue(d, None, sp=sp, kap=100_000)
    await lauf(sy2, "loeschen_bestaetigt")
    fertig(aus2)
    assert sp.wartet() is not None and "d/f.mp3" in dateien(d.box)


async def test_knapp_unter_25_prozent_loescht_ohne_warten(rsync_daemon, grenzen):
    d = rsync_daemon
    lokal_aufbauen(d)
    # lokal 4 × 1000 = 4000 Byte; Löschliste 1000 = genau 25 %: erlaubt
    sy, aus, sp = baue(d, [E("a"), E("b"), E("c")], kap=100_000)
    await lauf(sy)
    assert fertig(aus).geloescht == 1 and sp.wartet() is None and "d/f.mp3" not in dateien(d.box)


async def test_24_stunden_grenze_nur_bei_zeit_ok(rsync_daemon, grenzen):
    d = rsync_daemon
    lokal_aufbauen(d, rest=("a", "b", "c"))
    wall = 1_800_000_000.0
    sy, aus, sp = baue(d, [E("a"), E("b"), E("c")], kap=100_000, zeit=lambda: (wall, True))
    sp.protokolliere_loeschen(500, wall - 3600)  # in der letzten Stunde schon 500 Byte: 500 + 1000 = 1500 > 25 % von 4000
    await lauf(sy)
    fertig(aus)
    assert sp.wartet() is not None and "d/f.mp3" in dateien(d.box)
    # falsche Box-Uhr: die 24-Stunden-Grenze wird nicht angewandt
    sp2 = a.AuswahlSpeicher(d.box.parent / "var2")
    sp2.annehmen(auswahl([E("a"), E("b"), E("c")]))
    sp2.protokolliere_loeschen(500, wall - 3600)
    sy2, aus2, _ = baue(d, None, sp=sp2, kap=100_000, zeit=lambda: (wall, False))
    await lauf(sy2)
    assert fertig(aus2).geloescht == 1 and sp2.wartet() is None


async def test_keine_grenze_unter_einem_gigabyte(rsync_daemon, monkeypatch):
    d = rsync_daemon
    monkeypatch.setattr(s, "MIN_MEDIEN_BYTES", a.MIN_MEDIEN_BYTES)
    lokal_aufbauen(d)
    sy, aus, sp = baue(d, [E("a")], kap=100_000)
    await lauf(sy)
    assert fertig(aus).geloescht == 3 and sp.wartet() is None  # erster Sync, fast leere Karte: nie warten


async def test_grenze_mit_grossen_dateien_ab_einem_gigabyte(rsync_daemon, monkeypatch):
    d = rsync_daemon
    monkeypatch.setattr(s, "MIN_MEDIEN_BYTES", a.MIN_MEDIEN_BYTES)
    schreibe(d.quelle / "a" / "f.mp3", b"x")
    schreibe(d.box / "a" / "f.mp3", b"x")
    for o in ("b", "c", "d"):
        (d.box / o).mkdir()
        with open(d.box / o / "gross.mp3", "wb") as fh:
            fh.truncate(400_000_000)  # dünn besetzt: braucht keinen Platz
    sy, aus, sp = baue(d, [E("a")])
    await lauf(sy)
    fertig(aus)
    assert sp.wartet()["bytes"] == 1_200_000_000 and (d.box / "b" / "gross.mp3").exists()


async def test_rsync_schutz_zaehlt_dateien_getrennt_und_wartet_mit_grund_rsync(rsync_daemon):
    d = rsync_daemon
    schreibe(d.quelle / "a" / "f.mp3", b"x")
    schreibe(d.box / "a" / "f.mp3", b"x")
    for i in range(5):
        schreibe(d.box / "a" / f"extra{i}.mp3", b"e")  # 5 von 6 Dateien im eingeschlossenen Ordner würde rsync löschen
    for o in ("grosser-fremder-ordner",):
        schreibe(d.box / o / "g.mp3", b"y" * 100_000)  # macht den Byte-Nenner groß: die Auswahl-Grenze greift nicht
    sy, aus, sp = baue(d, [E("a"), E("grosser-fremder-ordner")], kap=10**7)
    # der große Ordner fehlt auf der Quelle: nicht_gefunden, nicht löschbar
    await lauf(sy)
    fertig(aus)
    w = sp.wartet()
    assert w["grund"] == "rsync" and w["anzahl"] == 5 and w["bytes"] == 5
    assert len([p for p in dateien(d.box) if p.startswith("a/")]) == 6  # nichts gelöscht
    assert sp.bestaetige(1, w["bytes"], w["anzahl"]) is None
    assert sp.bestaetigung_rsync["grund"] == "rsync" and sp.bestaetigung is None
    sy2, aus2, _ = baue(d, None, sp=sp, kap=10**7)
    await lauf(sy2, "loeschen_bestaetigt")
    f = fertig(aus2)
    assert f.geloescht == 5 and dateien(d.box) >= {"a/f.mp3"} and not any(p.startswith("a/extra") for p in dateien(d.box))


async def test_neue_revision_waehrend_des_laufs_der_lauf_endet_normal(rsync_daemon):
    d = rsync_daemon
    schreibe(d.quelle / "x" / "a.mp3")
    schreibe(d.quelle / "y" / "b.mp3")
    sy, aus, sp = baue(d, [E("x")], revision=1)
    orig = sy._rsync_holen

    async def holen(cmd):
        sp.annehmen(auswahl([E("x"), E("y")], revision=2))  # während des Laufs kommt eine neue Revision
        return await orig(cmd)

    sy._rsync_holen = holen
    await lauf(sy)
    fertig(aus)
    assert dateien(d.box) == {"x/a.mp3"} and sp.auswahl.revision == 2
    assert sp.sperre is None  # der Lauf gehörte zu Revision 1: Revision 2 ist nicht gesperrt und wird neu gerechnet


# --- Teildateien -----------------------------------------------------------------------------------------------------------


async def test_teildateien_nach_dateiname_und_alter(rsync_daemon):
    d = rsync_daemon
    wall = time.time()

    def lege(namen_alter):
        for name, alter in namen_alter:
            schreibe(d.partial / name, b"teil")
            os.utime(d.partial / name, (wall - alter, wall - alter))

    sy, _, _ = baue(d, None)
    lege([("a.mp3", 0), ("fremd.mp3", 0), ("alt.mp3", 4 * 86400)])
    sy._raeume_teildateien({"a.mp3", "alt.mp3"}, wall, True)
    assert {p.name for p in d.partial.iterdir()} == {"a.mp3"}  # „fremd“ passt zu keiner genommenen Datei; „alt“ ist älter als 3 Tage (``zeit_ok``)
    sy._raeume_teildateien({"a.mp3"}, wall, False)
    assert {p.name for p in d.partial.iterdir()} == {"a.mp3"}
    lege([("alt.mp3", 4 * 86400), ("a.mp3", 4 * 86400)])
    sy._raeume_teildateien({"a.mp3", "alt.mp3"}, wall, False)
    assert {p.name for p in d.partial.iterdir()} == {"a.mp3", "alt.mp3"}  # ohne ``zeit_ok`` wird das Alter nicht geprüft, nichts nach Alter entfernt
    sy._raeume_teildateien({"a.mp3", "alt.mp3"}, wall, True)
    assert {p.name for p in d.partial.iterdir()} == set()


async def test_der_lauf_raeumt_teildateien_die_zu_keiner_genommenen_datei_passen(rsync_daemon):
    d = rsync_daemon
    schreibe(d.quelle / "x" / "a.mp3", b"x")
    schreibe(d.partial / "fremd.mp3", b"teil")
    schreibe(d.partial / "a.mp3", b"")  # unvollständige Kopie der genommenen Datei: rsync nimmt sie wieder auf
    sy, aus, _ = baue(d, [E("x")])
    await lauf(sy)
    fertig(aus)
    assert not (d.partial / "fremd.mp3").exists() and (d.box / "x" / "a.mp3").read_bytes() == b"x"


# --- Parser gegen den echten rsync ---------------------------------------------------------------------------------------


async def test_parser_gegen_den_echten_daemon_umlaute_leerzeichen_unterordner(rsync_daemon):
    d = rsync_daemon
    probebaum(d)
    schreibe(d.quelle / "gross" / "x.mp3", b"g" * 1_234_567)
    sy, aus, _ = baue(d, [E("gross")])
    code, zeilen, _ = await sy._rsync_lauf(sy._basis(["--list-only", "-r", "-8"]), lies=True)
    assert code == 0
    q = a.parse_list_only(zeilen)
    assert q.dateien["gross/x.mp3"] == 1_234_567
    assert q.dateien["Märchen ü/Tür.mp3"] == len("Tür.mp3".encode()) * 10 and q.dateien["sp ace /ende .mp3"] == 90
    assert q.dateien["ordner-serie/Folge A/01.wav"] == 140 and "a[1]*/01.mp3" in q.dateien and "-dash/-f.mp3" in q.dateien
    assert not any(p.startswith(("@", "_upload", "eingang")) for p in q.dateien)  # die festen Ausschlüsse wirken im Quellen-Lauf
    assert "serie/cover.jpg" not in q.dateien and "serie/._f1.mp3" not in q.dateien


async def test_parser_gegen_den_echten_daemon_unter_c_locale(rsync_daemon):
    d = rsync_daemon
    schreibe(d.quelle / "Märchen" / "Tür\tTab.mp3", b"z" * 7)
    sy, aus, _ = baue(d, [E("Märchen")], umgebung={**os.environ, "LC_ALL": "C", "LANG": "C"})
    code, zeilen, _ = await sy._rsync_lauf(sy._basis(["--list-only", "-r", "-8"]), lies=True)
    assert code == 0
    q = a.parse_list_only(zeilen)
    assert q.dateien["Märchen/Tür\tTab.mp3"] == 7  # ``\#ooo``-Escapes und Umlaute kommen heil an


async def test_plan_beruehrt_beide_grenzen_beide_bestaetigungen_bleiben_erhalten(rsync_daemon, grenzen):
    d = rsync_daemon
    schreibe(d.quelle / "a" / "f.mp3", b"x")
    schreibe(d.box / "a" / "f.mp3", b"x")
    for i in range(5):
        schreibe(d.box / "a" / f"extra{i}.mp3", b"e")  # rsync-Schutz: 5 von 6 Dateien
    for o in ("b", "c", "d"):
        schreibe(d.box / o / "f.mp3", b"y" * 1000)  # Auswahl-Grenze: weit über 25 %
    sy, aus, sp = baue(d, [E("a")], kap=10**7)
    await lauf(sy)
    fertig(aus)
    w = sp.wartet()
    assert w["grund"] == "auswahl" and w["anzahl"] == 3
    assert sp.bestaetige(1, w["bytes"], w["anzahl"]) is None
    sy2, aus2, _ = baue(d, None, sp=sp, kap=10**7)
    await lauf(sy2, "loeschen_bestaetigt")  # Auswahl-Grenze bestätigt, jetzt greift der rsync-Schutz
    fertig(aus2)
    w = sp.wartet()
    assert w["grund"] == "rsync" and w["anzahl"] == 5
    assert sp.bestaetigt_fuer(1, "auswahl") is not None  # nicht verloren
    assert "b/f.mp3" in dateien(d.box)
    assert sp.bestaetige(1, w["bytes"], w["anzahl"]) is None
    sy3, aus3, _ = baue(d, None, sp=sp, kap=10**7)
    await lauf(sy3, "loeschen_bestaetigt")
    f = fertig(aus3)
    assert dateien(d.box) == {"a/f.mp3"} and f.geloescht == 5 + 3
    assert sp.wartet() is None and sp.bestaetigung is None and sp.bestaetigung_rsync is None


async def test_status_meldet_die_revision_des_umgesetzten_plans(rsync_daemon):
    d = rsync_daemon
    schreibe(d.quelle / "x" / "a.mp3")
    schreibe(d.quelle / "y" / "b.mp3")
    sy, aus, sp = baue(d, [E("x")], revision=1)
    orig = sy._rsync_holen

    async def holen(cmd):
        sp.annehmen(auswahl([E("x"), E("y")], revision=2))
        return await orig(cmd)

    sy._rsync_holen = holen
    await lauf(sy)
    fertig(aus)
    assert sp.status()["revision"] == 1 and sp.status()["auswahl_id"] == "id1"  # umgesetzt ist Revision 1; die Positionen gehören zu ihr


async def test_gemischter_fall_im_sync(rsync_daemon):
    d = rsync_daemon
    namen = [f"f{i}.mp3" for i in range(1, 8)]
    schreibe(d.quelle / "s" / "serie.json", b"{}")
    for f in namen:
        schreibe(d.quelle / "s" / f, b"q" * 100)
        schreibe(d.box / "s" / f, b"q" * 100)
    schreibe(d.box / "s" / "extra.mp3", b"alt")  # nur lokal: Überzähliges, 1 von 9 Dateien (unter dem rsync-Schutz)
    sy, aus, _ = baue(d, [E("s", folgen=["f1.mp3"]), E("s", "haekchen")], kap=10**6)
    await lauf(sy)
    f = fertig(aus)
    assert "s/extra.mp3" not in dateien(d.box) and "s/f7.mp3" in dateien(d.box) and f.geloescht == 1  # die ganze Serie steht in der Auswahl


async def test_platzhalter_im_namen_treffen_nur_den_eigenen_ordner(rsync_daemon):
    d = rsync_daemon
    for o in ("wirklich?", "wirklich!", "x*", "xy", "[ab]", "a"):
        schreibe(d.quelle / o / "f.mp3", b"1")
    schreibe(d.quelle / "s" / "f?.mp3", b"2")
    schreibe(d.quelle / "s" / "fx.mp3", b"3")
    schreibe(d.quelle / "s" / "serie.json", b"{}")
    sy, aus, _ = baue(d, [E("wirklich?"), E("x*"), E("[ab]"), E("s", "haekchen", folgen=["f?.mp3"])])
    await lauf(sy)
    fertig(aus)
    assert dateien(d.box) == {"wirklich?/f.mp3", "x*/f.mp3", "[ab]/f.mp3", "s/serie.json", "s/f?.mp3"}  # ``wirklich!``, ``xy``, ``a``, ``fx.mp3`` bleiben draußen


async def test_namen_nfc_und_nfd_sind_verschiedene_namen(rsync_daemon):
    import unicodedata

    d = rsync_daemon
    nfc, nfd = unicodedata.normalize("NFC", "Bär"), unicodedata.normalize("NFD", "Bär")
    # macOS legt NFC und NFD im selben Ordner nicht nebeneinander ab; die Namen werden darum nur als Zeichenfolgen verglichen
    schreibe(d.quelle / nfd / "f.mp3", b"1")
    sy, aus, sp = baue(d, [E(nfc)])
    if (d.quelle / nfc).exists():
        pytest.skip("Dateisystem normalisiert Namen (macOS): der Unterschied lässt sich dort nicht abbilden")
    await lauf(sy)
    fertig(aus)
    assert sp.status()["nicht_gefunden_anzahl"] == 1 and dateien(d.box) == set()  # unverändert verglichen: der NFC-Name findet den NFD-Ordner nicht


# --- Runde 4 (01.12.): Code-Review der Box (CB-1 bis CB-10) ----------------------------------------------------------------


def viele(d, ordner="x", n=10):
    """Quelle und Box haben dieselben ``n`` Dateien (so löscht ein einzelnes Überzähliges weniger als 20 %)."""
    for i in range(n):
        schreibe(d.quelle / ordner / f"{i:02}.mp3", b"q" * 10)
        schreibe(d.box / ordner / f"{i:02}.mp3", b"q" * 10)


async def test_cb1_ohne_mpd_auskunft_kein_delete_die_spielende_datei_bleibt(rsync_daemon):
    d = rsync_daemon
    viele(d)
    schreibe(d.box / "x" / "spielt.mp3", b"s")  # fehlt auf der Quelle (umbenannt oder gelöscht)
    befehle = []

    def kaputt():
        raise ConnectionError("MPD nicht erreichbar")

    sy, aus, _ = baue(d, [E("x")], aktuell=kaputt, playlist=kaputt)
    orig = sy._rsync_lauf

    async def spion(cmd, **kw):
        befehle.append(cmd)
        return await orig(cmd, **kw)

    sy._rsync_lauf = spion
    await lauf(sy)
    fertig(aus)
    assert "x/spielt.mp3" in dateien(d.box)
    holen = [c for c in befehle if "--info=progress2" in c]
    assert holen and all("--delete" not in c for c in holen)


async def test_cb1_scheitert_nur_currentsong_vor_dem_holen_kein_delete(rsync_daemon):
    """MPD antwortet erst, dann nicht mehr (Absturz mitten im Lauf): Der Filter für den echten Lauf hat keine Ausnahme, also darf rsync nicht löschen."""
    d = rsync_daemon
    viele(d)
    schreibe(d.box / "x" / "spielt.mp3", b"s")
    aufrufe = {"n": 0}

    def aktuell():
        aufrufe["n"] += 1
        if aufrufe["n"] >= 3:  # 1: Plan, 2: Trockenlauf, 3: Filter des echten Laufs
            raise ConnectionError("MPD weg")
        return "x/spielt.mp3"

    sy, aus, _ = baue(d, [E("x")], aktuell=aktuell, playlist=[])
    await lauf(sy)
    fertig(aus)
    assert "x/spielt.mp3" in dateien(d.box)


async def test_cb1_mit_auskunft_loescht_rsync_weiter_ueberzaehliges(rsync_daemon):
    d = rsync_daemon
    viele(d)
    schreibe(d.box / "x" / "ueberzaehlig.mp3", b"s")
    sy, aus, _ = baue(d, [E("x")], aktuell="x/00.mp3", playlist=[])
    await lauf(sy)
    f = fertig(aus)
    assert "x/ueberzaehlig.mp3" not in dateien(d.box) and f.geloescht == 1


async def test_cb1_ohne_mpd_auskunft_hilft_auch_der_rsync_schutz_nicht_beim_warten(rsync_daemon):
    """Viel Überzähliges in einem gewählten Ordner: ohne Auskunft läuft kein ``--delete``, also auch kein Warten wegen des rsync-Schutzes."""
    d = rsync_daemon
    viele(d, n=4)
    for i in range(6):
        schreibe(d.box / "x" / f"zu{i}.mp3", b"s")

    def kaputt():
        raise ConnectionError("MPD nicht erreichbar")

    sy, aus, sp = baue(d, [E("x")], aktuell=kaputt, playlist=kaputt)
    await lauf(sy)
    fertig(aus)
    assert sp.wartet() is None and len([p for p in dateien(d.box) if "zu" in p]) == 6


async def test_cb1_spiegelmodus_ohne_mpd_auskunft_kein_delete(rsync_daemon):
    d = rsync_daemon
    viele(d)
    schreibe(d.box / "x" / "spielt.mp3", b"s")

    def kaputt():
        raise ConnectionError("MPD nicht erreichbar")

    sy, aus, _ = baue(d, None, aktuell=kaputt)
    await lauf(sy)
    fertig(aus)
    assert "x/spielt.mp3" in dateien(d.box)


async def test_cb9_haengt_mpd_gilt_das_als_keine_auskunft(rsync_daemon, monkeypatch):
    d = rsync_daemon
    viele(d)
    schreibe(d.box / "x" / "spielt.mp3", b"s")
    schreibe(d.box / "weg" / "c.mp3", b"w")
    monkeypatch.setattr(s, "MPD_AUSKUNFT_TIMEOUT_S", 0.2)

    async def haengt():
        await asyncio.sleep(3600)

    sy, aus, _ = baue(d, [E("x")], aktuell="x/00.mp3", playlist=[])
    sy._aktuelle_datei = haengt
    sy._playlist = haengt
    t0 = time.monotonic()
    await lauf(sy)
    fertig(aus)
    assert time.monotonic() - t0 < 10
    assert {"x/spielt.mp3", "weg/c.mp3"} <= dateien(d.box)  # nichts gelöscht, weder von rsync noch beim Aufräumen


async def test_cb3_neue_revision_beim_aufraeumen_loescht_nichts_mehr(rsync_daemon):
    d = rsync_daemon
    schreibe(d.quelle / "x" / "a.mp3")
    for o, n in (("w1", 30), ("w2", 20), ("w3", 10)):
        schreibe(d.box / o / "a.mp3", b"w" * n)
    aufrufe = {"n": 0}
    eingelesen = []
    sy, aus, sp = baue(d, [E("x")], revision=1, playlist=[])

    async def liste():
        aufrufe["n"] += 1
        if aufrufe["n"] == 2:  # direkt vor dem ersten Ordner des Aufräumens (1: Plan)
            sp.annehmen(auswahl([E("x"), E("w1")], revision=2))
        return []

    async def einlesen():
        eingelesen.append(1)

    sy._playlist = liste
    sy._einlesen = einlesen
    await lauf(sy)
    f = fertig(aus)
    assert {"w1/a.mp3", "w2/a.mp3", "w3/a.mp3"} <= dateien(d.box) and f.geloescht == 0
    assert sp.sperre is None and sp.auswahl.revision == 2  # der Lauf gehörte zu Revision 1; Revision 2 wird neu gerechnet


async def test_cb3_neue_revision_nach_dem_ersten_ordner_stoppt_das_loeschen(rsync_daemon):
    d = rsync_daemon
    schreibe(d.quelle / "x" / "a.mp3")
    for o, n in (("w1", 30), ("w2", 20), ("w3", 10)):
        schreibe(d.box / o / "a.mp3", b"w" * n)
    aufrufe = {"n": 0}
    eingelesen = []
    sy, aus, sp = baue(d, [E("x")], revision=1, playlist=[])

    async def liste():
        aufrufe["n"] += 1
        if aufrufe["n"] == 3:  # direkt vor dem zweiten Ordner
            sp.annehmen(auswahl([E("x")], revision=2))
        return []

    async def einlesen():
        eingelesen.append(1)

    sy._playlist = liste
    sy._einlesen = einlesen
    await lauf(sy)
    f = fertig(aus)
    assert dateien(d.box) >= {"w2/a.mp3", "w3/a.mp3", "x/a.mp3"} and "w1/a.mp3" not in dateien(d.box) and f.geloescht == 1
    assert eingelesen  # was schon gelöscht ist, liest MPD neu ein


async def test_cb7_bestaetigung_waehrend_des_laufs_geht_nicht_verloren(rsync_daemon, grenzen):
    d = rsync_daemon
    lokal_aufbauen(d)
    sy, aus, sp = baue(d, [E("a", "tobie")], kap=100_000)
    await lauf(sy)
    fertig(aus)
    w = sp.wartet()
    assert w is not None
    sy2, aus2, _ = baue(d, None, sp=sp, kap=100_000)
    orig = sy2._pruefe_grenzen

    def pruefe(*args):
        r = orig(*args)  # der Lauf sieht keine Bestätigung und will warten ...
        assert r is not None
        assert sp.bestaetige(w["revision"], w["bytes"], w["anzahl"]) is None  # ... da kommt Tobias' Bestätigung
        return r

    sy2._pruefe_grenzen = pruefe
    await lauf(sy2, "takt")
    fertig(aus2)
    assert sp.bestaetigt_fuer(1, "auswahl") is not None and sp.wartet() is None
    assert dateien(d.box) >= {"b/f.mp3", "c/f.mp3", "d/f.mp3"}  # dieser Lauf löschte nichts
    sy3, aus3, _ = baue(d, None, sp=sp, kap=100_000)
    await lauf(sy3, "loeschen_bestaetigt")  # der Nachlauf von ``app``
    f = fertig(aus3)
    assert dateien(d.box) == {"a/f.mp3"} and f.geloescht == 3


async def test_cb8_erster_sync_wartet_auf_die_zurueckgehaltene_auswahl(rsync_daemon):
    d = rsync_daemon
    schreibe(d.quelle / "x" / "a.mp3")
    schreibe(d.quelle / "y" / "b.mp3")
    sy, aus, sp = baue(d, None, auswahl_warten_s=5.0)

    async def kommt():
        await asyncio.sleep(0.3)
        sp.annehmen(auswahl([E("x")]))

    t = asyncio.get_running_loop().create_task(kommt())
    await lauf(sy)
    await t
    fertig(aus)
    assert dateien(d.box) == {"x/a.mp3"}  # nicht gespiegelt


async def test_cb8_kommt_nichts_gilt_nach_der_frist_nie_gesehen_und_es_wird_nur_einmal_gewartet(rsync_daemon):
    d = rsync_daemon
    schreibe(d.quelle / "x" / "a.mp3")
    sy, aus, sp = baue(d, None, auswahl_warten_s=2.0)  # lang genug, dass ein zweiter Lauf auch auf langsamen CI-Rechnern deutlich darunter bleibt
    t0 = time.monotonic()
    await lauf(sy)
    assert 1.9 <= time.monotonic() - t0 < 8
    fertig(aus)
    assert dateien(d.box) == {"x/a.mp3"}  # P7: gespiegelt
    t1 = time.monotonic()
    await lauf(sy, "takt")  # der zweite Lauf wartet nicht mehr
    assert time.monotonic() - t1 < 1.5


async def test_cb8_ohne_mqtt_und_mit_gespeicherter_auswahl_wird_nicht_gewartet(rsync_daemon):
    d = rsync_daemon
    schreibe(d.quelle / "x" / "a.mp3")
    sy, aus, _ = baue(d, None)  # ``auswahl_warten_s`` 0: kein ``[mqtt]``
    t0 = time.monotonic()
    await lauf(sy)
    assert time.monotonic() - t0 < 3
    sy2, aus2, _ = baue(d, [E("x")], auswahl_warten_s=30.0)  # Auswahl schon gespeichert
    t0 = time.monotonic()
    await lauf(sy2)
    assert time.monotonic() - t0 < 3


async def test_cb8_abbruch_beendet_das_warten_sofort(rsync_daemon):
    d = rsync_daemon
    schreibe(d.quelle / "x" / "a.mp3")
    sy, aus, _ = baue(d, None, auswahl_warten_s=30.0)
    assert await sy.start("takt")
    await asyncio.sleep(0.2)
    t0 = time.monotonic()
    await sy.abbrechen("dienst_beendet")
    assert time.monotonic() - t0 < 3 and aus.abbruch() == "dienst_beendet" and dateien(d.box) == set()


async def test_cb10_das_loeschprotokoll_steht_nach_jedem_geloeschten_ordner_auf_der_platte(rsync_daemon):
    d = rsync_daemon
    schreibe(d.quelle / "x" / "a.mp3")
    for o, n in (("w1", 30), ("w2", 20)):
        schreibe(d.box / o / "a.mp3", b"w" * n)
    gelesen = []
    aufrufe = {"n": 0}
    sy, aus, sp = baue(d, [E("x")], playlist=[])

    async def liste():
        aufrufe["n"] += 1
        if aufrufe["n"] == 3:  # direkt vor dem zweiten Ordner: der erste ist weg
            frisch = a.AuswahlSpeicher(d.box.parent / "var")
            frisch.laden()
            gelesen.append([p["bytes"] for p in frisch.loeschprotokoll])
        return []

    sy._playlist = liste
    await lauf(sy)
    fertig(aus)
    assert gelesen == [[30]]  # ohne Abbruch, ohne Ende des Laufs: ein harter Ausfall hier hätte nichts verloren
