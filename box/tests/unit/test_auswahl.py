"""Auswahl je Box, rein (``auswahl-je-box.md`` Abschnitt 8, „Box, rein“): Prüfen, Zusammenfassen, Quelle lesen, Plan, Filter, Speicher."""

from __future__ import annotations

import json
import unicodedata

import pytest

from tobibox import auswahl as a


MB = 1024 * 1024
LISTE = "a3f9c1e07b2d4856"


def e(i, ordner, grund="tobie", folgen=None, serie=None, bytes_=0):
    d = {"serie": serie or f"s{i:03d}", "ordner": ordner, "grund": grund, "bytes": bytes_}
    if folgen is not None:
        d["folgen"] = folgen
    return d


def nachricht(eintraege, revision=1764547200, liste_id=LISTE, gekuerzt=False, auswahl_id="9c1f"):
    return {"v": 1, "revision": revision, "liste_id": liste_id, "auswahl_id": auswahl_id, "gekuerzt": gekuerzt, "eintraege": eintraege}


def parse(eintraege, **kw):
    r = a.parse_auswahl(nachricht(eintraege, **kw))
    assert r.gueltig, r.grund
    return r.auswahl


# --- parse_auswahl -------------------------------------------------------------------------------------


def test_gueltige_auswahl_wird_gelesen():
    ra = a.parse_auswahl(nachricht([e(0, "ueberraschung", "immer"), e(1, "x", "tobie", folgen=["f1.mp3", "f2.mp3"])]))
    assert ra.gueltig
    auswahl = ra.auswahl
    assert [x.ordner for x in auswahl.eintraege] == ["ueberraschung", "x"]
    assert [x.grund for x in auswahl.eintraege] == ["tobie", "tobie"]  # Ohne Überraschung: ``immer`` wird wie ``tobie`` gelesen
    assert auswahl.eintraege[1].folgen == ("f1.mp3", "f2.mp3")
    assert auswahl.eintraege[1].position == 1 and auswahl.eintraege[1].rang == 0
    assert auswahl.ungueltige == 0 and auswahl.revision == 1764547200


@pytest.mark.parametrize("roh", [None, [], "x", 3])
def test_kein_objekt_ist_ungueltig(roh):
    assert not a.parse_auswahl(roh).gueltig


@pytest.mark.parametrize(
    "aendere",
    [
        {"revision": "1"}, {"revision": True}, {"revision": -1}, {"liste_id": ""}, {"auswahl_id": 5}, {"gekuerzt": "ja"}, {"eintraege": {}},
    ],
)
def test_kopf_kaputt_ist_ungueltig(aendere):
    n = nachricht([e(0, "x")])
    n.update(aendere)
    assert not a.parse_auswahl(n).gueltig


@pytest.mark.parametrize(
    "ordner",
    ["", ".", "..", "a/b", "a\\b", "../x", ".versteckt", "@eaDir", "#recycle", "$RECYCLE.BIN", "_upload", "eingang", "Eingang", "EINGANG", "a\x00b", "a\nb", "x" * 256],
)
def test_ungueltiger_ordner(ordner):
    assert not a.ordner_gueltig(ordner)


@pytest.mark.parametrize("ordner", ["serie", "Serie mit Leerzeichen ", "a[1]*", "-strich", "Märchen", "x" * 255, "eingang2"])
def test_gueltiger_ordner(ordner):
    assert a.ordner_gueltig(ordner)


def test_ungueltiger_eintrag_wird_uebersprungen_und_schuetzt_seinen_ordner():
    n = nachricht([e(0, "gut"), e(1, "../x"), e(2, "weiter"), {"serie": "s9", "ordner": "Kaputt", "grund": "unbekannt"}] + [e(i, f"o{i}") for i in range(3, 400)])
    r = a.parse_auswahl(n)
    assert r.gueltig and r.auswahl.ungueltige == 2  # 2 von 400: unter 3, also nur einzeln übersprungen
    assert "Kaputt" in r.auswahl.geschuetzt  # ein Name ohne Verbotenes schützt den lokalen Ordner
    assert "../x" not in r.auswahl.geschuetzt  # nie ein Pfad
    assert [x.ordner for x in r.auswahl.eintraege][:3] == ["gut", "weiter", "o3"]
    assert r.auswahl.eintraege[1].position == 2  # Position = Index in der Nachricht, auch hinter ungültigen Einträgen


def test_ein_prozent_und_mindestens_drei_macht_die_nachricht_ungueltig():
    gut = [e(i, f"o{i}") for i in range(10)]
    schlecht = [e(100 + i, "../x") for i in range(3)]
    r = a.parse_auswahl(nachricht(gut + schlecht))  # 3 von 13 = mehr als 1 %
    assert not r.gueltig and r.grund == "zu_viele_ungueltige"


def test_zwei_ungueltige_von_zehn_genuegt_nicht_fuer_ungueltig():
    r = a.parse_auswahl(nachricht([e(i, f"o{i}") for i in range(8)] + [e(9, "../x"), e(10, "../y")]))
    assert r.gueltig and r.auswahl.ungueltige == 2  # mehr als 1 %, aber weniger als 3


def test_ganz_genau_ein_prozent_ist_noch_gueltig():
    # 3 von 300 = genau 1 %: „mehr als 1 %“ ist nicht erfüllt
    r = a.parse_auswahl(nachricht([e(i, f"o{i}") for i in range(297)] + [e(900 + i, "../x") for i in range(3)]))
    assert r.gueltig and r.auswahl.ungueltige == 3


def test_kein_gueltiger_eintrag_ist_ungueltig():
    assert not a.parse_auswahl(nachricht([])).gueltig
    assert not a.parse_auswahl(nachricht([e(0, "../x")])).gueltig


def test_folgen_sind_dateinamen_keine_muster_und_ohne_pfad():
    assert not a.parse_auswahl(nachricht([e(0, "x", folgen=["../f.mp3"])])).gueltig
    assert not a.parse_auswahl(nachricht([e(0, "x", folgen=[])])).gueltig
    assert not a.parse_auswahl(nachricht([e(0, "x", folgen=["a\nb.mp3"])])).gueltig  # ein Zeilenumbruch zerrisse die Filterzeile
    r = a.parse_auswahl(nachricht([e(0, "x", folgen=["f[1]*.mp3", "f[1]*.mp3"])]))
    assert r.auswahl.eintraege[0].folgen == ("f[1]*.mp3",)  # unverändert, doppelte nur einmal


def test_namen_werden_unveraendert_verglichen_kein_casefold_keine_normalisierung():
    nfc, nfd = unicodedata.normalize("NFC", "Märchen"), unicodedata.normalize("NFD", "Märchen")
    assert nfc != nfd
    z = a.fasse_zusammen(parse([e(0, nfc), e(1, nfd), e(2, "Abc"), e(3, "abc")]).eintraege)
    assert set(z) == {nfc, nfd, "Abc", "abc"}


# --- Zusammenfassen -------------------------------------------------------------------------------------


def test_zusammenfassen_ganz_gewinnt_sonst_vereinigung():
    eintraege = parse([e(0, "x", folgen=["a.mp3"]), e(1, "x", folgen=["b.mp3"]), e(2, "y", folgen=["a.mp3"]), e(3, "y"), e(4, "z"), e(5, "z")]).eintraege
    z = a.fasse_zusammen(eintraege)
    assert z["x"] == a.Zusammen(False, frozenset({"a.mp3", "b.mp3"}))
    assert z["y"].ganz is True
    assert z["z"].ganz is True and len(z) == 3


# --- Quelle: ``--list-only`` -----------------------------------------------------------------------------


ZEILEN = [
    "drwxr-xr-x          4,096 2026/11/05 09:11:50 .",
    "drwxr-xr-x          4,096 2026/11/05 09:11:50 serie a",
    "-rw-r--r--      5,000,000 2026/11/05 09:11:50 serie a/folge 1.mp3",
    "-rw-r--r--     12,345,678 2026/11/05 09:11:50 serie a/Folgen Ordner/01 - Titel.mp3",
    "-rw-r--r--              1 2026/11/05 09:11:50 serie a/ende ",
    "drwxr-xr-x          4,096 2026/11/05 09:11:50 b",
    "-rw-r--r--      1.234.567 2026/11/05 09:11:50 b/mit punkt.mp3",
    "-rw-r--r--              7 2026/11/05 09:11:50 b/zeile\\#012zwei.mp3",
    "-rw-r--r--              7 2026/11/05 09:11:50 b/\\#303\\#244.mp3",
    "lrwxrwxrwx              9 2026/11/05 09:11:50 b/link -> serie a",
    "irgendeine Meldung",
    "",
]


def test_parser_liest_groesse_leerzeichen_escapes_und_ordner():
    q = a.parse_list_only(ZEILEN)
    assert q.dateien["serie a/folge 1.mp3"] == 5_000_000
    assert q.dateien["serie a/Folgen Ordner/01 - Titel.mp3"] == 12_345_678
    assert q.dateien["serie a/ende "] == 1  # Leerzeichen am Ende bleibt
    assert q.dateien["b/mit punkt.mp3"] == 1_234_567
    assert "b/zeile\ntwo.mp3".replace("two", "zwei") in q.dateien  # \#012 = Zeilenumbruch
    assert "b/ä.mp3" in q.dateien  # \#303\#244 = UTF-8 für ä
    assert "b/link" not in q.dateien and q.ordner == frozenset({"serie a", "b"})


def test_parser_ordner_dateien_relativ():
    q = a.parse_list_only(ZEILEN)
    assert q.ordner_dateien("serie a") == {"folge 1.mp3": 5_000_000, "Folgen Ordner/01 - Titel.mp3": 12_345_678, "ende ": 1}
    assert q.ordner_dateien("gibt es nicht") is None


def test_parser_ordner_nur_aus_dateipfaden():
    q = a.parse_list_only(["-rw-r--r-- 10 2026/11/05 09:11:50 nur/datei.mp3"])
    assert q.ordner == frozenset({"nur"})


# --- Plan -------------------------------------------------------------------------------------------------


def quelle(**ordner):
    """``ordner``: Name -> {relativer Pfad: Bytes}"""
    dateien = {f"{o}/{p}": b for o, d in ordner.items() for p, b in d.items()}
    return a.QuellInfo(dateien, frozenset(ordner))


def plan(eintraege, q, lokal=None, frei=100, reserve=0, fest=(), **kw):
    auswahl = parse(eintraege, **{k: v for k, v in kw.items() if k in ("gekuerzt",)})
    return a.rechne_plan(auswahl, q, lokal or {}, frei, reserve, fest, **{k: v for k, v in kw.items() if k == "nur_ohne_loeschen"})


def test_alles_passt_nichts_wird_weggelassen():
    q = quelle(x={"a.mp3": 10, "serie.json": 1}, y={"b.mp3": 20})
    p = plan([e(0, "x", "immer"), e(1, "y", "haekchen")], q, frei=100)
    assert [x.ordner for x in p.genommen] == ["x", "y"]
    assert p.weggelassen == [] and p.weggelassen_ab is None and p.uebersprungen == [] and p.fehlt_mb == 0
    assert p.loeschliste == [] and p.bedarf_bytes == 31


def test_streng_ab_haekchen_keine_luecken_fuellen():
    q = quelle(x={"a": 10}, gross={"g": 80}, klein={"k": 5}, noch={"n": 1})
    p = plan([e(0, "x", "tobie"), e(1, "gross", "haekchen"), e(2, "klein", "alter"), e(3, "noch", "neu")], q, frei=50)
    assert [x.ordner for x in p.genommen] == ["x"]
    assert p.weggelassen_ab == 1 and p.uebersprungen == []
    assert [x.ordner for x in p.weggelassen] == ["gross", "klein", "noch"]  # klein passt, wird aber nicht gefüllt (F3)
    assert p.weggelassen_anzahl == 3 and p.fehlt_bytes == 86


def test_ueberspringen_in_immer_und_tobie_aber_nicht_dahinter():
    q = quelle(ue={"u": 5}, gross={"g": 80}, klein={"k": 5}, hk={"h": 4})
    p = plan([e(0, "ue", "immer"), e(1, "gross", "tobie"), e(2, "klein", "tobie"), e(3, "hk", "haekchen")], q, frei=50)
    assert [x.ordner for x in p.genommen] == ["ue", "klein", "hk"]
    assert p.uebersprungen == [1] and p.weggelassen_ab is None  # nichts ab haekchen fiel weg
    assert p.weggelassen_anzahl == 1 and p.fehlt_bytes == 80


def test_alter_grund_immer_wird_wie_tobie_behandelt_und_hat_keine_sonderregel():
    p = plan([e(0, "ue", "immer")], quelle(ue={"u": 500}), frei=50)
    assert p.genommen == [] and p.uebersprungen == [0]
    assert not hasattr(p, "immer_passt_nicht")


def test_reserve_zaehlt_einmal():
    q = quelle(x={"a": 40}, y={"b": 40})
    p = plan([e(0, "x"), e(1, "y")], q, frei=100, reserve=30)
    assert [x.ordner for x in p.genommen] == ["x"]  # 40 + 30 <= 100, 80 + 30 > 100
    p = plan([e(0, "x"), e(1, "y")], q, frei=110, reserve=30)
    assert len(p.genommen) == 2


def test_kapazitaet_enthaelt_loeschbares_und_verdraengt():
    q = quelle(neu={"n": 60}, alt={"a": 50})
    lokal = {"alt": {"a": 50}}
    # frei 20, 50 Byte liegen schon lokal für „alt“ (abgewählt): Kapazität 70, braucht 60
    p = plan([e(0, "neu", "tobie")], q, lokal=lokal, frei=20)
    assert [x.ordner for x in p.genommen] == ["neu"]
    assert [(u.name, u.art, u.bytes) for u in p.loeschliste] == [("alt", "a", 50)]


def test_abgewaehltes_wird_immer_geloescht_weggelassenes_nur_so_viel_wie_noetig():
    q = quelle(neu={"n": 30}, w1={"a": 40}, w2={"a": 40}, gross={"a": 500})
    lokal = {"abgewaehlt": {"a": 10}, "w1": {"a": 40}, "w2": {"a": 40}}
    ein = [e(0, "neu", "tobie"), e(1, "w1", "haekchen"), e(2, "w2", "alter"), e(3, "gross", "neu")]
    # frei 5; Kapazität 5 + 90 = 95 → neu (30) + w1 (40) passen, w2 (40) nicht (110 > 95)
    p = plan(ein, q, lokal=lokal, frei=5)
    assert [x.ordner for x in p.genommen] == ["neu", "w1"] and p.weggelassen_ab == 2
    # Bedarf: 30 (neu) + 0 (w1 liegt schon da); frei 5 + Abgewähltes 10 reicht nicht ganz → w2 (Weggelassenes, schon da) muss weg
    assert [(u.name, u.art) for u in p.loeschliste] == [("abgewaehlt", "a"), ("w2", "b")]
    # mit mehr Platz bleibt das Weggelassene liegen
    p = plan(ein, q, lokal=lokal, frei=100)
    assert [u.name for u in p.loeschliste] == ["abgewaehlt"]


def test_weggelassenes_loeschen_niedrigster_vorrang_zuerst_dann_groesste():
    q = quelle(neu={"n": 100}, a={"x": 50}, b={"x": 50}, c={"x": 100})  # lokal liegt von jedem nur ein Teil
    lokal = {"a": {"x": 30}, "b": {"x": 30}, "c": {"x": 70}}
    ein = [e(0, "neu", "tobie"), e(1, "a", "alter"), e(2, "b", "alter"), e(3, "c", "alter")]
    # Kapazität = 0 + 130 → neu (100) passt; alle drei sind weggelassen und liegen noch da: Bedarf 100, frei 0
    p = plan(ein, q, lokal=lokal, frei=0)
    assert [x.ordner for x in p.genommen] == ["neu"]
    # niedrigster Vorrang zuerst: c (Position 3), dann b (2); a bleibt liegen. c (70) und b (30) reichen für 100.
    assert [u.name for u in p.loeschliste] == ["c", "b"]


def test_nicht_gefunden_zaehlt_nicht_schuetzt_lokale_kopie_und_ist_nicht_loeschbar():
    q = quelle(da={"a": 10})
    lokal = {"fehlt": {"a": 999}, "da": {"a": 10}, "rest": {"a": 1}}
    p = plan([e(0, "fehlt", "tobie"), e(1, "da", "haekchen")], q, lokal=lokal, frei=0)
    assert [x.ordner for x in p.genommen] == ["da"]
    assert [x.ordner for x in p.nicht_gefunden] == ["fehlt"] and p.weggelassen == []
    assert [u.name for u in p.loeschliste] == ["rest"]  # „fehlt“ bleibt liegen, obwohl die Quelle ihn nicht liefert
    assert "fehlt" not in p.umfang  # nicht im Filter


def test_folgen_ziel_ordner_nur_die_folge_plus_serie_json():
    q = quelle(s={"serie.json": 1, "f1.mp3": 10, "f2.mp3": 10, "ordner-folge/01.wav": 5, "ordner-folge/02.wav": 5, "cover.jpg": 3})
    p = plan([e(0, "s", "tobie", folgen=["f1.mp3", "ordner-folge"])], q, frei=1000)
    assert p.umfang["s"] == a.Zusammen(False, frozenset({"f1.mp3", "ordner-folge"}))
    assert set(p.dateien) == {("s", "serie.json"), ("s", "f1.mp3"), ("s", "ordner-folge/01.wav"), ("s", "ordner-folge/02.wav")}
    assert p.bedarf_bytes == 21


def test_folge_fehlt_auf_der_quelle_wird_wie_nicht_gefunden_behandelt():
    q = quelle(s={"serie.json": 1, "f1.mp3": 10})
    lokal = {"s": {"serie.json": 1, "f1.mp3": 10, "f9.mp3": 10}}
    p = plan([e(0, "s", "tobie", folgen=["f1.mp3", "f9.mp3"])], q, lokal=lokal, frei=1000)
    assert len(p.genommen) == 1 and len(p.nicht_gefunden) == 1
    assert ("s", "f9.mp3") in p.geschuetzt_folgen and p.loeschliste == []  # die lokale f9 bleibt


def test_folgen_ziel_loescht_nicht_gelistete_audio_aber_nie_serie_json_oder_cover():
    q = quelle(s={"serie.json": 1, "f1.mp3": 10})
    lokal = {"s": {"serie.json": 1, "f1.mp3": 10, "alt.mp3": 7, "ordner/01.wav": 3, "cover.jpg": 4, "notiz.txt": 1}}
    p = plan([e(0, "s", "tobie", folgen=["f1.mp3"])], q, lokal=lokal, frei=1000)
    assert sorted((u.name, u.bytes) for u in p.loeschliste) == [("s/alt.mp3", 7), ("s/ordner", 3)]


def test_gemischter_fall_zaehlt_nur_den_rest():
    q = quelle(s={"serie.json": 1, "f1.mp3": 30, "f2.mp3": 30})
    p = plan([e(0, "s", "tobie", folgen=["f1.mp3"]), e(1, "s", "haekchen")], q, frei=62)
    # erster Eintrag: serie.json + f1 = 31; zweiter nur den Rest f2 = 30 → 61 passt in 62
    assert len(p.genommen) == 2 and p.bedarf_bytes == 61
    assert p.umfang["s"].ganz is True
    p = plan([e(0, "s", "tobie", folgen=["f1.mp3"]), e(1, "s", "haekchen")], q, frei=60)
    assert len(p.genommen) == 1 and p.weggelassen_ab == 1


def test_kapazitaet_ohne_spielende_serie_und_warteschlange_gleicher_plan():
    q = quelle(spielt={"a": 40}, neu={"n": 30}, rest={"r": 1})
    lokal = {"spielt": {"a": 40}, "rest": {"r": 25}}
    ein = [e(0, "spielt", "tobie"), e(1, "neu", "haekchen")]
    ohne = plan(ein, q, lokal=lokal, frei=10)
    mit = plan(ein, q, lokal=lokal, frei=10, fest={"spielt"})
    assert [x.ordner for x in ohne.genommen] == [x.ordner for x in mit.genommen] == ["spielt", "neu"] and ohne.weggelassen_ab == mit.weggelassen_ab
    assert [u.name for u in ohne.loeschliste] == [u.name for u in mit.loeschliste] == ["rest"]
    assert "spielt" not in [u.name for u in mit.loeschliste]


def test_spielende_serie_ist_nie_loeschbar_auch_wenn_abgewaehlt():
    q = quelle(neu={"n": 30})
    lokal = {"spielt": {"a": 40}, "queue": {"a": 40}, "weg": {"a": 40}}
    p = plan([e(0, "neu", "tobie")], q, lokal=lokal, frei=0, fest={"spielt", "queue"})
    assert [u.name for u in p.loeschliste] == ["weg"]


def test_geschuetzter_ordner_ungueltiger_eintrag_wird_nicht_geloescht():
    q = quelle(neu={"n": 30})
    n = nachricht([e(i, f"o{i}") for i in range(400)] + [{"serie": "x", "ordner": "Kaputt", "grund": "xx"}])
    auswahl = a.parse_auswahl(n).auswahl
    p = a.rechne_plan(auswahl, q, {"Kaputt": {"a": 5}, "andere": {"a": 5}}, 1000, 0)
    assert [u.name for u in p.loeschliste] == ["andere"]


def test_gekuerzt_nicht_gelistete_ordner_sind_weggelassenes_nicht_abgewaehltes():
    q = quelle(neu={"n": 30})
    lokal = {"fremd": {"a": 5}}
    p = a.rechne_plan(parse([e(0, "neu")], gekuerzt=True), q, lokal, 1000, 0)
    assert p.loeschliste == []  # ohne Platzbedarf löscht gekürzt nichts
    p = a.rechne_plan(parse([e(0, "neu")], gekuerzt=True), q, lokal, 26, 0)
    assert [(u.name, u.art) for u in p.loeschliste] == [("fremd", "b")]  # mit Platzbedarf nur als Weggelassenes
    p = a.rechne_plan(parse([e(0, "neu")], gekuerzt=False), q, lokal, 1000, 0)
    assert [(u.name, u.art) for u in p.loeschliste] == [("fremd", "a")]


def test_nur_ohne_loeschen_holt_nur_immer_und_tobie_die_in_frei_passen():
    q = quelle(ue={"u": 5}, gross={"g": 80}, klein={"k": 5}, hk={"h": 1})
    lokal = {"alt": {"a": 1000}}
    ein = [e(0, "ue", "immer"), e(1, "gross", "tobie"), e(2, "klein", "tobie"), e(3, "hk", "haekchen")]
    p = plan(ein, q, lokal=lokal, frei=50, nur_ohne_loeschen=True)
    assert [x.ordner for x in p.genommen] == ["ue", "klein"]  # Kapazität nur frei; „alt“ zählt nicht
    assert p.loeschliste == []


def test_nur_ohne_loeschen_was_schon_liegt_kostet_nichts():
    q = quelle(x={"a": 80})
    p = plan([e(0, "x", "tobie")], q, lokal={"x": {"a": 80}}, frei=5, nur_ohne_loeschen=True)
    assert len(p.genommen) == 1


def test_fehlt_mb_und_beispiele():
    q = quelle(**{f"o{i}": {"a": 10 * MB} for i in range(30)})
    p = plan([e(i, f"o{i}", "haekchen") for i in range(30)], q, frei=25 * MB)
    assert len(p.genommen) == 2 and p.weggelassen_ab == 2
    assert p.fehlt_mb == 280
    st = a.stand_aus_plan(p)
    assert len(st["weggelassen_beispiele"]) == 20 and st["weggelassen_beispiele"][0] == "s002"  # begrenzt auf 20
    assert st["weggelassen_anzahl"] == 28 and st["genommen"] == 2


def test_plan_ist_unabhaengig_von_der_reihenfolge_der_lokalen_ordner():
    q = quelle(neu={"n": 30})
    l1 = {"a": {"x": 5}, "b": {"x": 5}}
    l2 = {"b": {"x": 5}, "a": {"x": 5}}
    p1, p2 = plan([e(0, "neu")], q, lokal=l1, frei=0), plan([e(0, "neu")], q, lokal=l2, frei=0)
    assert [u.name for u in p1.loeschliste] == [u.name for u in p2.loeschliste]


# --- Löschgrenze -------------------------------------------------------------------------------------------


def test_grenze_25_prozent_knapp_darunter_und_darueber():
    assert not a.ueber_grenze(25, 100)  # genau 25 % ist erlaubt
    assert a.ueber_grenze(26, 100)
    assert not a.ueber_grenze(2_500_000_000, 10_000_000_000) and a.ueber_grenze(2_500_000_001, 10_000_000_000)


def test_obergrenze_der_bestaetigung_plus_2_prozent():
    assert a.obergrenze_bestaetigung(1000) == 1020
    assert a.obergrenze_bestaetigung(13_200_000_000) == 13_464_000_000  # Beispiel aus data-model.md
    assert a.obergrenze_bestaetigung(1) == 2  # aufgerundet


def test_platz_toleranz_zwei_prozent_mindestens_200_mb():
    assert a.platz_toleranz(1_000_000) == 200 * MB
    assert a.platz_toleranz(100_000 * MB) == 2_000 * MB


# --- Filterdatei -------------------------------------------------------------------------------------------


def test_filter_reihenfolge_und_praefixe():
    z = {"a b": a.Zusammen(True, frozenset()), "s": a.Zusammen(False, frozenset({"f1.mp3", "ord"}))}
    text = a.baue_filter(["@*", "._*"], ["/_upload", "/eingang"], ["/ue/spielt.mp3"], z)
    zeilen = text.splitlines()
    assert zeilen == [
        "- /ue/spielt.mp3",  # (1)
        "- @*", "- ._*",  # (2)
        "- /_upload", "- /eingang",  # (3)
        "+ /a b/", "+ /a b/***",  # (4)
        "+ /s/", "+ /s/serie.json", "+ /s/f1.mp3", "+ /s/f1.mp3/***", "+ /s/ord", "+ /s/ord/***",
        "- *",  # (5) als letzte Regel, nicht ``/*``
    ]
    assert text.endswith("\n")


def test_filter_maskiert_sonderzeichen_und_leerraum_am_ende():
    z = {"a[1]*?\\x": a.Zusammen(False, frozenset({"-dash ", "# kein kommentar"}))}
    zeilen = a.baue_filter([], [], [], z).splitlines()
    assert "+ /a\\[1]\\*\\?\\\\x/" in zeilen
    assert "+ /a\\[1]\\*\\?\\\\x/-dash[ ]" in zeilen  # Leerraum am Ende kann rsync abschneiden
    assert "+ /a\\[1]\\*\\?\\\\x/-dash /***" in zeilen
    assert "+ /a\\[1]\\*\\?\\\\x/# kein kommentar" in zeilen  # nie ein ``#`` am Zeilenanfang
    assert all(z[:2] in ("+ ", "- ") for z in zeilen)


def test_filter_datei_wird_atomar_mit_rechten_600_geschrieben(tmp_path):
    p = tmp_path / "var" / "auswahl.filter"
    a.schreibe_filter(p, "- *\n")
    a.schreibe_filter(p, "+ /x/\n- *\n")
    assert p.read_text() == "+ /x/\n- *\n" and (p.stat().st_mode & 0o777) == 0o600
    assert [x.name for x in p.parent.iterdir()] == ["auswahl.filter"]


# --- Vergleich Auswahl gegen Bibliothek (5.5) -----------------------------------------------------------------


def test_weicht_ab_fehlender_eintrag_oder_ueberzaehliger_ordner():
    auswahl = parse([e(0, "x"), e(1, "y")])
    assert a.weicht_ab(auswahl, {"x": {"a": 1}}) is True  # y fehlt
    assert a.weicht_ab(auswahl, {"x": {"a": 1}, "y": {"a": 1}}) is False
    assert a.weicht_ab(auswahl, {"x": {}, "y": {}, "z": {"a": 1}}) is True  # z ist nicht ausgewählt und noch da
    assert a.weicht_ab(parse([e(0, "x")], gekuerzt=True), {"x": {}, "z": {"a": 1}}) is False  # gekürzt: Weggelassenes


def test_weicht_ab_ignoriert_bewusst_weggelassenes():
    auswahl = parse([e(0, "x", serie="sx"), e(1, "y", serie="sy")])
    assert a.weicht_ab(auswahl, {"x": {"a": 1}}, ignoriert={"sy"}) is False
    assert a.weicht_ab(auswahl, {"x": {"a": 1}}, ignoriert={"sx"}) is True


def test_weicht_ab_bei_folgen_ziel():
    auswahl = parse([e(0, "s", folgen=["f1.mp3"])])
    assert a.weicht_ab(auswahl, {"s": {"serie.json": 1}}) is True  # Folge fehlt
    assert a.weicht_ab(auswahl, {"s": {"serie.json": 1, "f1.mp3": 1}}) is False
    assert a.weicht_ab(auswahl, {"s": {"serie.json": 1, "f1.mp3": 1, "f2.mp3": 1}}) is True  # nicht gewählte Folge noch da
    assert a.weicht_ab(auswahl, {"s": {"serie.json": 1, "f1.mp3": 1, "cover.jpg": 1}}) is False


def test_weicht_ab_geschuetzter_ungueltiger_ordner_zaehlt_nicht():
    n = nachricht([e(i, f"o{i}") for i in range(400)] + [{"serie": "x", "ordner": "Kaputt", "grund": "xx"}])
    auswahl = a.parse_auswahl(n).auswahl
    lokal = {f"o{i}": {"a": 1} for i in range(400)}
    assert a.weicht_ab(auswahl, {**lokal, "Kaputt": {"a": 1}}) is False


# --- Lokal lesen ---------------------------------------------------------------------------------------------------


def test_scanne_lokal_nur_kandidaten_ohne_dot_und_unterstrich(tmp_path):
    for n in ("serie", ".loeschen-0", "@eaDir", "#recycle", "$X", "_upload", "eingang"):  # Groß/Klein von „Eingang“ prüft ordner_gueltig (macOS unterscheidet die Ordner nicht)
        (tmp_path / n).mkdir()
        (tmp_path / n / "a.mp3").write_bytes(b"x" * 3)
    (tmp_path / "serie" / "unter").mkdir()
    (tmp_path / "serie" / "unter" / "b.mp3").write_bytes(b"yy")
    (tmp_path / "lose.mp3").write_bytes(b"z")
    assert a.scanne_lokal(tmp_path) == {"serie": {"a.mp3": 3, "unter/b.mp3": 2}}


def test_einheiten_im_ordner_nur_audio_und_ordner_mit_audio():
    d = {"serie.json": 1, "a.mp3": 5, "cover.jpg": 2, "ordner/01.wav": 3, "ordner/info.txt": 1, "nurtext/x.txt": 4, ".versteckt/y.mp3": 9, "@eaDir/z.mp3": 1}
    assert a.einheiten_im_ordner(d) == {"a.mp3": 5, "ordner": 4}


# --- Speicher ------------------------------------------------------------------------------------------------


def auswahl_speicher(tmp_path):
    return a.AuswahlSpeicher(tmp_path / "var")


def test_speicher_roundtrip_und_rechte(tmp_path):
    sp = auswahl_speicher(tmp_path)
    assert sp.laden() == "neu" and sp.auswahl is None and sp.status() is None
    n = nachricht([e(0, "x"), e(1, "y", folgen=["f.mp3"])])
    sp.annehmen(a.parse_auswahl(n).auswahl)
    assert (sp.pfad.stat().st_mode & 0o777) == 0o600
    roh = json.loads(sp.pfad.read_text())
    assert roh["schema_version"] == 1 and roh["auswahl"] == n and roh["sperre"] is None and roh["bestaetigung"] is None
    sp2 = auswahl_speicher(tmp_path)
    sp2.laden()
    assert sp2.auswahl.revision == 1764547200 and [x.ordner for x in sp2.auswahl.eintraege] == ["x", "y"]


def test_speicher_status_vor_dem_ersten_lauf_und_abgelehnt_ohne_stand(tmp_path):
    sp = auswahl_speicher(tmp_path)
    sp.setze_abgelehnt(5, "liste_id_fremd")
    s = sp.status()
    assert s["revision"] == 0 and s["abgelehnt"] == {"revision": 5, "grund": "liste_id_fremd"} and s["wartet"] is None
    sp.annehmen(a.parse_auswahl(nachricht([e(0, "x")])).auswahl)
    s = sp.status()
    assert s["revision"] == 1764547200 and s["auswahl_id"] == "9c1f" and s["genommen"] == 0 and s["abgelehnt"] is None
    assert set(s) == {"revision", "auswahl_id", "genommen", "weggelassen_anzahl", "weggelassen_ab", "uebersprungen", "weggelassen_beispiele",
                      "nicht_gefunden_anzahl", "fehlt_mb", "wartet", "abgelehnt"}


def test_abgelehnt_wird_nicht_geschrieben(tmp_path):
    sp = auswahl_speicher(tmp_path)
    sp.annehmen(a.parse_auswahl(nachricht([e(0, "x")])).auswahl)
    n = sp.schreibungen
    sp.setze_abgelehnt(3, "revision_zu_niedrig")
    assert sp.schreibungen == n
    sp.speichern()
    assert json.loads(sp.pfad.read_text())["stand"]["abgelehnt"] is None
    sp2 = auswahl_speicher(tmp_path)
    sp2.laden()
    assert sp2.status()["abgelehnt"] is None  # gilt nur für die laufende Verbindung


def test_ungueltige_nachricht_ueberschreibt_nie_den_stand(tmp_path):
    sp = auswahl_speicher(tmp_path)
    sp.markiere_ungueltig()
    assert sp.ungueltig_ohne_stand is True  # ohne gespeicherten Stand: nichts holen
    sp.annehmen(a.parse_auswahl(nachricht([e(0, "x")])).auswahl)
    assert sp.ungueltig_ohne_stand is False
    sp.markiere_ungueltig()
    assert sp.ungueltig_ohne_stand is False and sp.auswahl is not None  # mit Stand: nur die Meldung


def test_neue_revision_verwirft_warten_bestaetigung_und_sperre(tmp_path):
    sp = auswahl_speicher(tmp_path)
    sp.annehmen(a.parse_auswahl(nachricht([e(0, "x")], revision=10)).auswahl)
    sp.setze_wartet(10, {"revision": 10, "bytes": 5, "anzahl": 1, "grund": "auswahl"}, ["alt"], {"genommen": 4})
    assert sp.wartet_aktiv() and sp.sperre == 10 and sp.status()["genommen"] == 4
    sp.annehmen(a.parse_auswahl(nachricht([e(0, "x"), e(1, "y")], revision=11)).auswahl)
    assert not sp.wartet_aktiv() and sp.sperre is None and sp.bestaetigung is None


def test_bestaetigung_pruefen_und_obergrenze_speichern(tmp_path):
    sp = auswahl_speicher(tmp_path)
    assert sp.bestaetige(10, 5, 1) == "nichts_wartet"
    sp.annehmen(a.parse_auswahl(nachricht([e(0, "x")], revision=10)).auswahl)
    assert sp.bestaetige(10, 5, 1) == "nichts_wartet"
    sp.setze_wartet(10, {"revision": 10, "bytes": 1000, "anzahl": 2, "grund": "auswahl"}, ["a", "b/f.mp3"], {})
    assert sp.bestaetige(9, 1000, 2) == "stand_veraltet"
    assert sp.bestaetige(10, 999, 2) == "stand_veraltet"
    assert sp.bestaetige(10, 1000, 3) == "stand_veraltet"
    assert sp.wartet_aktiv()
    assert sp.bestaetige(10, 1000, 2) is None
    assert sp.bestaetigung == {"revision": 10, "bytes_max": 1020, "ordner": ["a", "b/f.mp3"], "grund": "auswahl", "anzahl": 2}
    assert not sp.wartet_aktiv() and sp.sperre is None  # Sperre fällt weg
    assert sp.bestaetige(10, 1000, 2) == "nichts_wartet"  # ein zweiter Befehl: nichts wartet mehr
    assert sp.bestaetigt_fuer(10, "auswahl") is not None and sp.bestaetigt_fuer(11, "auswahl") is None and sp.bestaetigt_fuer(10, "rsync") is None
    sp2 = auswahl_speicher(tmp_path)
    sp2.laden()
    assert sp2.bestaetigung["bytes_max"] == 1020  # überlebt den Neustart


def test_setze_fertig_fuer_alte_revision_aendert_nichts(tmp_path):
    sp = auswahl_speicher(tmp_path)
    sp.annehmen(a.parse_auswahl(nachricht([e(0, "x")], revision=11)).auswahl)
    sp.setze_fertig(10, {"genommen": 7})  # ein Lauf zur Revision 10 endet, als schon 11 gilt (Konkurrenz)
    assert sp.sperre is None and sp.status()["genommen"] == 0
    sp.setze_fertig(11, {"genommen": 7})
    assert sp.sperre == 11 and sp.status()["genommen"] == 7


def test_loeschprotokoll_24_stunden(tmp_path):
    sp = auswahl_speicher(tmp_path)
    t0 = 1_800_000_000.0
    sp.protokolliere_loeschen(100, t0)
    sp.protokolliere_loeschen(50, t0 + 3600)
    assert sp.geloescht_letzte_24h(t0 + 7200) == 150
    assert sp.geloescht_letzte_24h(t0 + 24 * 3600 + 1) == 50  # der erste ist älter als 24 Stunden
    assert sp.geloescht_letzte_24h(t0 + 25 * 3600 + 3600) == 0
    sp.annehmen(a.parse_auswahl(nachricht([e(0, "x")])).auswahl)
    sp2 = auswahl_speicher(tmp_path)
    sp2.laden()
    assert sp2.geloescht_letzte_24h(t0 + 7200) == 150


def test_defekte_datei_faellt_auf_bak_zurueck(tmp_path):
    sp = auswahl_speicher(tmp_path)
    sp.annehmen(a.parse_auswahl(nachricht([e(0, "x")], revision=10)).auswahl)
    sp.annehmen(a.parse_auswahl(nachricht([e(0, "x")], revision=11)).auswahl)
    sp.pfad.write_text("{kaputt")
    sp2 = auswahl_speicher(tmp_path)
    assert sp2.laden() == "bak" and sp2.auswahl.revision == 10


def test_kein_gueltiger_stand_ohne_datei_heisst_nie_gesehen(tmp_path):
    sp = auswahl_speicher(tmp_path)
    sp.laden()
    assert sp.auswahl is None and not sp.ungueltig_ohne_stand and sp.status() is None


def test_wiederholtes_warten_im_selben_zustand_schreibt_nicht_noch_einmal(tmp_path):
    sp = auswahl_speicher(tmp_path)
    sp.annehmen(a.parse_auswahl(nachricht([e(0, "x")], revision=10)).auswahl)
    w = {"revision": 10, "bytes": 5, "anzahl": 1, "grund": "auswahl"}
    sp.setze_wartet(10, w, ["alt"], {"genommen": 4})
    n = sp.schreibungen
    sp.setze_wartet(10, dict(w), ["alt"], {"genommen": 4})
    assert sp.schreibungen == n  # Schreibbudget (data-model.md 1.7): nur der Wechsel in „wartet“
    sp.setze_wartet(10, {**w, "bytes": 6}, ["alt"], {"genommen": 4})
    assert sp.schreibungen == n + 1


def test_gemischter_fall_andere_folgen_sind_weggelassenes_nicht_abgewaehltes():
    """Die Folge ist Tobie-Ziel (genommen), die ganze Serie steht schwächer in der Auswahl, passt aber nicht: Ihre übrigen lokalen Folgen
    gehören zu einem Eintrag der Auswahl; sie werden nur bei Platzbedarf gelöscht (b), nie ohne Bedarf als Abgewähltes (a)."""
    q = quelle(neu={"n": 300}, s={"serie.json": 1, "f1.mp3": 10, "f2.mp3": 5000})
    lokal = {"s": {"serie.json": 1, "f1.mp3": 10, "f2.mp3": 400, "f3.mp3": 100}}
    ein = [e(0, "neu", "tobie"), e(1, "s", "tobie", folgen=["f1.mp3"]), e(2, "s", "haekchen")]
    p = plan(ein, q, lokal=lokal, frei=0)
    assert [x.position for x in p.genommen] == [0, 1] and p.weggelassen_ab == 2 and p.umfang["s"].ganz is False
    assert [(u.name, u.art) for u in p.loeschliste] == [("s/f2.mp3", "b")]  # nur so viel wie der Bedarf (300) verlangt
    p = plan(ein, q, lokal=lokal, frei=1000)  # genug Platz: nichts wird gelöscht, auch die Folgen ohne Eintrag bleiben
    assert p.loeschliste == []
    # ohne den schwächeren Eintrag sind dieselben Folgen wirklich abgewählt
    p = plan(ein[:2], q, lokal=lokal, frei=1000)
    assert sorted((u.name, u.art) for u in p.loeschliste) == [("s/f2.mp3", "a"), ("s/f3.mp3", "a")]


def test_stand_traegt_revision_und_auswahl_id_des_plans(tmp_path):
    sp = auswahl_speicher(tmp_path)
    alt = a.parse_auswahl(nachricht([e(0, "x")], revision=10, auswahl_id="alt")).auswahl
    sp.annehmen(alt)
    sp.setze_fertig(10, a.stand_aus_plan(a.Plan(), alt))
    sp.annehmen(a.parse_auswahl(nachricht([e(0, "x"), e(1, "y")], revision=11, auswahl_id="neu")).auswahl)
    s = sp.status()
    assert (s["revision"], s["auswahl_id"]) == (10, "alt")  # umgesetzt ist noch die alte; HA liest die Positionen in der Liste dieser Revision
    sp2 = auswahl_speicher(tmp_path)
    sp2.laden()
    assert sp2.status()["revision"] == 10


def test_zwei_bestaetigungen_je_grund_ueberschreiben_sich_nicht(tmp_path):
    sp = auswahl_speicher(tmp_path)
    sp.annehmen(a.parse_auswahl(nachricht([e(0, "x")], revision=10)).auswahl)
    sp.setze_wartet(10, {"revision": 10, "bytes": 1000, "anzahl": 2, "grund": "auswahl"}, ["a", "b"], {})
    assert sp.bestaetige(10, 1000, 2) is None
    sp.setze_wartet(10, {"revision": 10, "bytes": 50, "anzahl": 7, "grund": "rsync"}, [], {})  # derselbe Plan wartet jetzt auf den rsync-Schutz
    assert sp.bestaetigt_fuer(10, "auswahl") is not None  # die erste Bestätigung bleibt
    assert sp.bestaetige(10, 50, 7) is None
    assert sp.bestaetigt_fuer(10, "auswahl") is not None and sp.bestaetigt_fuer(10, "rsync")["bytes_max"] == 51
    sp2 = auswahl_speicher(tmp_path)
    sp2.laden()
    assert sp2.bestaetigt_fuer(10, "auswahl") is not None and sp2.bestaetigt_fuer(10, "rsync") is not None
    sp.setze_fertig(10, {})
    assert sp.bestaetigt_fuer(10, "auswahl") is None and sp.bestaetigt_fuer(10, "rsync") is None


# --- Runde 4 (01.12.): Code-Review der Box -----------------------------------------------------------------------------------


def test_cb2_gekuerzt_im_gemischten_fall_die_uebrigen_folgen_sind_weggelassenes():
    """Der Eintrag „ganze Serie“ wurde am Listenende abgeschnitten: ``s`` steht nur noch als Folgen-Ziel in der Nachricht."""
    q = quelle(s={"serie.json": 1, "f1.mp3": 30, "f2.mp3": 30, "f3.mp3": 30}, neu={"n.mp3": 50})
    lokal = {"s": {"serie.json": 1, "f1.mp3": 30, "f2.mp3": 30, "f3.mp3": 30}}
    eintrag = [e(0, "s", "tobie", folgen=["f1.mp3"]), e(1, "neu", "tobie")]  # ``neu`` braucht Platz: 50 Byte
    p = plan(eintrag, q, lokal, frei=0, reserve=0, gekuerzt=True)
    assert sorted((u.name, u.art) for u in p.loeschliste) == [("s/f2.mp3", "b"), ("s/f3.mp3", "b")]  # nur bei Platzbedarf
    p = plan(eintrag, q, lokal, frei=1000, reserve=0, gekuerzt=True)
    assert p.loeschliste == []  # ohne Platzbedarf löscht gekürzt nichts
    p = plan(eintrag, q, lokal, frei=1000, reserve=0, gekuerzt=False)
    assert sorted((u.name, u.art) for u in p.loeschliste) == [("s/f2.mp3", "a"), ("s/f3.mp3", "a")]  # ohne gekürzt: Abgewähltes


def test_cb7_setze_wartet_laesst_eine_inzwischen_angekommene_bestaetigung_stehen(tmp_path):
    sp = a.AuswahlSpeicher(tmp_path)
    r = a.parse_auswahl({"v": 1, "revision": 5, "liste_id": LISTE, "auswahl_id": "x", "gekuerzt": False, "eintraege": [e(0, "x")]})
    sp.annehmen(r.auswahl)
    w = {"revision": 5, "bytes": 100, "anzahl": 2, "grund": "auswahl"}
    sp.setze_wartet(5, w, ["a", "b"], {})  # Lauf 1 wartet
    assert sp.bestaetige(5, 100, 2) is None  # Tobias bestätigt; ein gleichzeitig laufender Lauf hat davon noch nichts gesehen
    assert sp.setze_wartet(5, w, ["a", "b"], {}, None) is False  # er sah keine Bestätigung (``None``)
    assert sp.bestaetigt_fuer(5, "auswahl") is not None and sp.wartet() is None  # sie ist noch da, ``wartet`` bleibt ``null``
    # hat der Lauf genau diese Bestätigung gesehen und sie reichte nicht, gilt das Warten (und die Bestätigung ist verbraucht)
    gesehen = sp.bestaetigt_fuer(5, "auswahl")
    assert sp.setze_wartet(5, w, ["a", "b"], {}, gesehen) is True
    assert sp.bestaetigt_fuer(5, "auswahl") is None and sp.wartet() == w


def test_folgen_ziele_nur_serien_ohne_ganzen_eintrag():
    """B4: ``folgen_ziele`` nennt nur Serien, die ausschließlich über Folgen-Ziele in der Auswahl stehen."""
    import tempfile

    sp = a.AuswahlSpeicher(tempfile.mkdtemp())
    assert sp.folgen_ziele() == {}
    n = {"v": 1, "revision": 1, "liste_id": "L", "auswahl_id": "x", "gekuerzt": False, "eintraege": [
        {"serie": "s1", "ordner": "s1", "grund": "tobie", "bytes": 1, "folgen": ["a"]},
        {"serie": "s1", "ordner": "s1", "grund": "tobie", "bytes": 1, "folgen": ["b"]},
        {"serie": "s2", "ordner": "s2", "grund": "tobie", "bytes": 1, "folgen": ["c"]},
        {"serie": "s2", "ordner": "s2", "grund": "haekchen", "bytes": 1},
    ]}
    r = a.parse_auswahl(n)
    assert r.gueltig, r.grund
    sp.annehmen(r.auswahl)
    assert sp.folgen_ziele() == {"s1": frozenset({"a", "b"})}
