"""Box-Kopien in der Auswahl (``docs/designs/schneller-start.md`` 5.1 bis 5.4): ``kopien`` lesen, Plan mit ``r`` und ``k``, Filterzeilen, ``ohne_kopie_seit``."""

from __future__ import annotations

from tobibox import auswahl as a
from tobibox import kopie as kp

LISTE = "a3f9c1e07b2d4856"
F = "Buch.mp3"
TAG = 86400.0


def eintrag(ordner="x", folgen=None, kopien=None, i=0):
    d = {"serie": f"s{i:03d}", "ordner": ordner, "grund": "tobie", "bytes": 0}
    if folgen is not None:
        d["folgen"] = folgen
    if kopien is not None:
        d["kopien"] = kopien
    return d


def nachricht(eintraege, **kw):
    return {"v": 1, "revision": 1764547200, "liste_id": LISTE, "auswahl_id": "9c1f", "gekuerzt": False, "eintraege": eintraege, **kw}


def parse(eintraege):
    r = a.parse_auswahl(nachricht(eintraege))
    assert r.gueltig, r.grund
    return r.auswahl


def stuecke(groesse=100):
    doc = {
        "v": 1, "kopie_art": "abschnitte", "quelle": {"bytes": 1000, "mtime_ns": 1, "dauer_s": 720.0}, "kbit": 128,
        "stuecke": [{"datei": f"{i:03d}.mp3", "start_s": s, "dauer_s": d, "bytes": groesse, "titel": None} for i, (s, d) in enumerate([(0.0, 120.0), (120.0, 300.0), (420.0, 300.0)], 1)],
    }
    st = kp.parse_stuecke(doc)
    assert st is not None
    return st


def dateien(vollstaendig=True, original=True):
    d = {"serie.json": 1, f"{kp.KOPIE_ORDNER}/{F}/stuecke.json": 500}
    if original:
        d[F] = 1000
    for i in (1, 2, 3):
        if vollstaendig or i < 3:
            d[f".box/{F}/{i:03d}.mp3"] = 100
    return d


def quelle(kopie=True):
    d = {f"x/{k}": v for k, v in dateien(True).items()}
    if not kopie:
        d = {k: v for k, v in d.items() if ".box" not in k}
    return a.QuellInfo(d, frozenset({"x"}))


def plan(eintraege, lokal, q=None, *, kopien=True, **kw):
    kl = {"x": {F: stuecke()}} if kopien else {}
    return a.rechne_plan(parse(eintraege), q or quelle(), {"x": lokal}, 10**9, 0, (), kopien_lokal=kl, **kw)


# --- ``kopien`` im Eintrag ------------------------------------------------------------------------------------


def test_kopien_wird_gelesen_und_ist_eine_teilmenge_der_folgen():
    r = a.parse_auswahl(nachricht([eintrag(folgen=[F, "b.mp3"], kopien=[F])]))
    assert r.gueltig and tuple(r.auswahl.eintraege[0].kopien) == (F,)
    assert not a.parse_auswahl(nachricht([eintrag(folgen=["b.mp3"], kopien=[F])])).gueltig  # keine Teilmenge: der Eintrag ist ungültig
    assert not a.parse_auswahl(nachricht([eintrag(kopien=["../x"])])).gueltig


def test_leere_kopien_gelten_wie_ohne():
    assert parse([eintrag(kopien=[])]).eintraege[0].kopien is None
    assert parse([eintrag()]).eintraege[0].kopien is None


def test_zusammenfassen_vereinigt_kopien():
    z = a.fasse_zusammen(parse([eintrag(folgen=[F], kopien=[F], i=0), eintrag(folgen=["b.mp3"], i=1), eintrag(i=2, kopien=["c.mp3"])]).eintraege)["x"]
    assert z.kopien == frozenset({F, "c.mp3"}) and z.ganz


# --- Filterzeilen (5.2) ------------------------------------------------------------------------------------


def test_kopie_regeln_reihenfolge_und_sperre_immer():
    assert a.kopie_regeln("x", [F]) == [f"- /x/{a.maskiere(F)}", "+ /x/.box/", f"+ /x/.box/{a.maskiere(F, ende=False)}/***", "- /x/.box/***"]
    assert a.kopie_regeln("x", []) == ["- /x/.box/***"]  # ohne aktive Folge nur die Sperre
    r = a.kopie_regeln("a[1]*", ["f[1].mp3"])
    assert r[0].startswith("- /a\\[1]\\*/f\\[1]") and r[-1] == "- /a\\[1]\\*/.box/***"


def test_baue_filter_ohne_mapping_bleibt_wie_frueher_mit_mapping_stehen_die_zeilen_vor_den_includes():
    u = a.fasse_zusammen(parse([eintrag()]).eintraege)
    alt = a.baue_filter(("@*",), ("/_upload",), (), u).splitlines()
    neu = a.baue_filter(("@*",), ("/_upload",), (), u, {"x": frozenset({F})}).splitlines()
    assert "- /x/.box/***" not in alt
    assert neu.index("- /x/.box/***") < neu.index("+ /x/") and neu[-1] == "- *"


# --- Plan: ``r`` und ``k`` -------------------------------------------------------------------------------------


def test_aktiv_heisst_in_kopien_und_stuecke_json_in_der_quelle():
    assert kp.aktive_kopien("x", [F], {f"x/.box/{F}/stuecke.json": 1}) == frozenset({F})
    assert kp.aktive_kopien("x", [F], {f"x/{F}": 1}) == frozenset()  # P29: ohne ``stuecke.json`` gilt das Original
    p = plan([eintrag(folgen=[F], kopien=[F])], dateien())
    assert p.kopie_aktiv["x"] == frozenset({F})
    p = plan([eintrag(folgen=[F], kopien=[F])], dateien(), quelle(kopie=False))
    assert not p.kopie_aktiv.get("x")


def test_r_original_wird_ersetzt_sobald_die_kopie_vollstaendig_ist():
    p = plan([eintrag(folgen=[F], kopien=[F])], dateien())
    r = [u for u in p.loeschliste if u.art == "r"]
    assert len(r) == 1 and r[0].ordner == "x" and r[0].folge == F and r[0].bytes == 1000
    assert p.loesch_bytes_grenze == p.loesch_bytes - 1000  # P28: ``r`` zählt für den Platz, nicht für die 25 %


def test_r_nicht_bei_unvollstaendiger_kopie():
    p = plan([eintrag(folgen=[F], kopien=[F])], dateien(vollstaendig=False))
    assert not [u for u in p.loeschliste if u.art == "r"]


def test_r_auch_wenn_der_ordner_fest_ist():
    """P20: Der Tobie liegt auf (``fest``), das Original wird trotzdem ersetzt; es schützt nur der MPD-Pfadvergleich beim Löschen."""
    pl = a.rechne_plan(parse([eintrag(folgen=[F], kopien=[F])]), quelle(), {"x": dateien()}, 10**9, 0, ("x",), kopien_lokal={"x": {F: stuecke()}})
    assert [u.art for u in pl.loeschliste].count("r") == 1


def test_k_sofort_bei_abgewaehlter_folge():
    lokal = dateien(original=False)
    q = a.QuellInfo({"x/serie.json": 1, "x/b.mp3": 5, f"x/{F}": 1000}, frozenset({"x"}))
    p = plan([eintrag(folgen=["b.mp3"])], lokal, q)
    k = [u for u in p.loeschliste if u.art == "k"]
    assert len(k) == 1 and k[0].folge == f".box/{F}" and k[0].bytes == 500 + 300


def test_k_nach_24_stunden_nur_bei_sicherer_uhr():
    lokal = dateien()  # Original liegt lokal: die Kopie ohne Eintrag wartet
    ez = [eintrag()]  # ganze Serie, ohne ``kopien``
    seit = {f"x/{F}": 1000.0}
    p = plan(ez, lokal, ohne_seit=seit, wall=1000.0 + TAG - 1)
    assert f"x/{F}" in p.kopie_wartet and not [u for u in p.loeschliste if u.art == "k"]
    p = plan(ez, lokal, ohne_seit=seit, wall=1000.0 + TAG)
    assert [u.art for u in p.loeschliste].count("k") == 1
    p = plan(ez, lokal, ohne_seit=seit, wall=None)  # unsichere Uhr: die 24 Stunden laufen nicht ab (P53)
    assert not [u for u in p.loeschliste if u.art == "k"]


def test_k_bei_fehlendem_original_auf_der_quelle_nicht_sofort_sondern_nach_24_stunden():
    """CB-7: Sofort nur, wenn die Folge nicht mehr in der Auswahl steht (P21); fehlt sie nur auf der Quelle, gilt die 24-h-Frist."""
    q = a.QuellInfo({"x/serie.json": 1, "x/b.mp3": 5}, frozenset({"x"}))
    seit = {f"x/{F}": 1000.0}
    p = plan([eintrag()], dateien(), q, ohne_seit=seit, wall=1000.0 + 10)
    assert not [u for u in p.loeschliste if u.art == "k"] and f"x/{F}" in p.kopie_wartet
    p = plan([eintrag()], dateien(), q, ohne_seit=seit, wall=1000.0 + TAG)
    assert [u.art for u in p.loeschliste].count("k") == 1


def nachricht_gekuerzt(eintraege):
    r = a.parse_auswahl(nachricht(eintraege, gekuerzt=True))
    assert r.gueltig, r.grund
    return r.auswahl


def test_k_nie_bei_gekuerzter_auswahl():
    """CB-1: Eine gekürzte Auswahl kann die Folge nur abgeschnitten haben: ihre Kopie bleibt."""
    q = a.QuellInfo({"x/serie.json": 1, "x/b.mp3": 5, f"x/{F}": 1000}, frozenset({"x"}))
    lokal = dateien(original=False)
    au = nachricht_gekuerzt([eintrag(folgen=["b.mp3"])])
    pl = a.rechne_plan(au, q, {"x": lokal}, 10**9, 0, (), kopien_lokal={"x": {F: stuecke()}})
    assert not [u for u in pl.loeschliste if u.art == "k"]
    pl = a.rechne_plan(parse([eintrag(folgen=["b.mp3"])]), q, {"x": lokal}, 10**9, 0, (), kopien_lokal={"x": {F: stuecke()}})
    assert [u.art for u in pl.loeschliste].count("k") == 1  # nicht gekürzt und abgewählt: sofort


def test_k_nie_wenn_ein_weggelassener_eintrag_der_serie_die_folge_noch_enthaelt():
    q = a.QuellInfo({"x/serie.json": 1, "x/b.mp3": 5, f"x/{F}": 1000}, frozenset({"x"}))
    au = parse([eintrag(folgen=["b.mp3"], i=0), eintrag(folgen=[F], i=1)])
    pl = a.rechne_plan(au, q, {"x": dateien(original=False)}, 10, 0, (), kopien_lokal={"x": {F: stuecke()}})  # Platz nur für ``b.mp3``
    assert [e.position for e in pl.weggelassen] == [au.eintraege[1].position]
    assert not [u for u in pl.loeschliste if u.art == "k"]


def test_k_nur_bei_vollstaendigem_lokalem_original():
    """CB-8: Eine alte, abweichend große Datei gleichen Namens genügt nicht."""
    lokal = dateien()
    lokal[F] = 999  # auf der Quelle 1000
    seit = {f"x/{F}": 1000.0}
    p = plan([eintrag()], lokal, ohne_seit=seit, wall=1000.0 + TAG)
    assert not [u for u in p.loeschliste if u.art == "k"] and f"x/{F}" not in p.kopie_wartet


def test_r_gilt_auch_bei_einem_ordner_als_original():
    """Start mit Polster 6.6 (GB-11, hebt CB-9 auf): ``r`` ersetzt auch den Ordner einer Ordner-Folge; die Einheit ist der Ordner ``<serie>/<folge>``."""
    lokal = {k: v for k, v in dateien(original=False).items()}
    lokal[f"{F}/01.mp3"] = 600
    lokal[f"{F}/02.mp3"] = 400
    q = a.QuellInfo({**{f"x/{k}": v for k, v in dateien(original=False).items()}, f"x/{F}/01.mp3": 600, f"x/{F}/02.mp3": 400}, frozenset({"x"}))
    p = plan([eintrag(folgen=[F], kopien=[F])], lokal, q)
    r = [u for u in p.loeschliste if u.art == "r"]
    assert [(u.ordner, u.folge, u.bytes, u.name) for u in r] == [("x", F, 1000, f"x/{F}")]  # alle Dateien der Folge, ``.box/`` nicht


def test_r_nicht_ohne_lokales_original_bei_einem_ordner():
    lokal = dateien(original=False)
    q = a.QuellInfo({**{f"x/{k}": v for k, v in lokal.items()}, f"x/{F}/01.mp3": 600}, frozenset({"x"}))
    p = plan([eintrag(folgen=[F], kopien=[F])], lokal, q)
    assert not [u for u in p.loeschliste if u.art == "r"]


def test_bedarf_folgt_dem_filter_nicht_dem_einzelnen_eintrag():
    """CB-6: Ein zweiter Eintrag derselben Serie ohne ``kopien`` zählt das Original nicht mit, das der Filter nie holt."""
    lokal = dateien(original=False)
    au = parse([eintrag(folgen=[F], kopien=[F], i=0), eintrag(i=1)])
    pl = a.rechne_plan(au, quelle(), {"x": lokal}, 10**9, 0, (), kopien_lokal={"x": {F: stuecke()}})
    assert pl.bedarf_bytes == 0 and not pl.weggelassen


# --- weicht_ab --------------------------------------------------------------------------------------------------


def test_weicht_ab_eine_folge_mit_vollstaendiger_kopie_zaehlt_als_vorhanden():
    au = parse([eintrag(folgen=[F], kopien=[F])])
    lokal = {"x": dateien(original=False)}
    kl = {"x": {F: stuecke()}}
    assert a.weicht_ab(au, lokal, (), kopien_lokal=kl) is False
    assert a.weicht_ab(au, lokal, ()) is True  # ohne die Kopie fehlt das Original
    assert a.weicht_ab(au, {"x": dateien(vollstaendig=False, original=False)}, (), kopien_lokal=kl) is True


# --- ``stand.ohne_kopie_seit`` ----------------------------------------------------------------------------------


def test_ohne_kopie_seit_wird_gemerkt_gespeichert_und_geloescht(tmp_path):
    sp = a.AuswahlSpeicher(tmp_path)
    sp.annehmen(parse([eintrag()]))
    assert sp.fuehre_ohne_kopie_nach({f"x/{F}"}, 5000.0, True) is True
    assert sp.ohne_kopie_seit() == {f"x/{F}": 5000.0}
    assert sp.fuehre_ohne_kopie_nach({f"x/{F}"}, 9000.0, True) is False  # die erste Zeit bleibt
    assert sp.fuehre_ohne_kopie_nach({f"x/{F}"}, 9000.0, False) is False  # unsichere Uhr: nichts ändern
    sp.speichern()
    sp2 = a.AuswahlSpeicher(tmp_path)
    sp2.laden()
    assert sp2.ohne_kopie_seit() == {f"x/{F}": 5000.0}
    assert sp2.fuehre_ohne_kopie_nach(set(), 9500.0, True) is True  # die Folge steht wieder in ``kopien``: der Eintrag fällt weg
    assert sp2.ohne_kopie_seit() == {}


def test_weicht_ab_wenn_kopien_neu_ist_und_die_kopie_lokal_fehlt():
    """CB-3: Fügt HA ``kopien`` hinzu, soll die Box sofort holen, auch wenn das Original da ist (ganze Serie und Folgen-Ziel)."""
    kl = {"x": {F: stuecke()}}
    for e in (eintrag(kopien=[F]), eintrag(folgen=[F], kopien=[F])):
        au = parse([e])
        assert a.weicht_ab(au, {"x": dateien(vollstaendig=False)}, (), kopien_lokal=kl) is True  # Kopie unvollständig
        assert a.weicht_ab(au, {"x": dateien()}, (), kopien_lokal={}) is True  # keine ``stuecke.json`` lokal
        assert a.weicht_ab(au, {"x": dateien()}, (), kopien_lokal=kl) is False  # vollständig (Original noch da): ``r`` kommt im Lauf


def test_bedarf_ohne_den_weggelassenen_eintrag_mit_kopien():
    """CB-6: Ist der Eintrag mit ``kopien`` weggelassen, holt der Filter keine Kopie; der andere Eintrag zählt das Original voll."""
    q = a.QuellInfo({"x/serie.json": 1, f"x/{F}": 1000, "x/c.mp3": 5, **{f"x/{k}": v for k, v in dateien().items() if ".box" in k}}, frozenset({"x"}))
    # Eintrag 0 (Folge c, passt), Eintrag 1 (Folge F mit Kopie, passt nicht: Kopie 800 Byte), Eintrag 2 (ganze Serie, ohne ``kopien``)
    au = parse([eintrag(folgen=["c.mp3"], i=0), eintrag(folgen=[F], kopien=[F], i=1), eintrag(i=2)])
    pl = a.rechne_plan(au, q, {"x": {"serie.json": 1}}, 50, 0, (), kopien_lokal={})
    assert [e.position for e in pl.genommen] == [0] and 1 in [e.position for e in pl.weggelassen]
    assert pl.kopie_aktiv.get("x", frozenset()) == frozenset()
    # nur die genommenen Einträge zählen: Eintrag 2 braucht das Original, die ganze Serie passt nicht in 50 Byte
    assert 2 in [e.position for e in pl.weggelassen]
    assert pl.fehlt_bytes >= 1000


def test_ungueltige_lokale_stuecke_json_macht_die_folge_nicht_aktiv_das_original_wird_geholt():
    """CP-2 (GH-4): ``stuecke.json`` liegt lokal, ist gleich groß wie die Quelle, wurde aber nicht gültig gelesen (zum Beispiel unbekannte ``kopie_art``)."""
    lokal = dateien(original=False)
    pl = a.rechne_plan(parse([eintrag(folgen=[F], kopien=[F])]), quelle(), {"x": lokal}, 10**9, 0, (), kopien_lokal={"x": {}})
    assert not pl.kopie_aktiv
    assert ("x", F) in pl.dateien  # das Original kommt in den Plan


def test_gueltige_lokale_stuecke_json_bleibt_aktiv():
    pl = plan([eintrag(folgen=[F], kopien=[F])], dateien(original=False))
    assert pl.kopie_aktiv == {"x": frozenset({F})}


def test_stuecke_json_noch_nicht_lokal_bleibt_aktiv():
    lokal = {k: v for k, v in dateien(original=False).items() if not k.endswith("stuecke.json")}
    pl = a.rechne_plan(parse([eintrag(folgen=[F], kopien=[F])]), quelle(), {"x": lokal}, 10**9, 0, (), kopien_lokal={"x": {}})
    assert pl.kopie_aktiv == {"x": frozenset({F})}
