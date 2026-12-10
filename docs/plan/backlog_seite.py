#!/usr/bin/env python3
"""Baut aus docs/plan/backlog.md eine Board-Seite (HTML) zum Ansehen am Handy.

Aufruf: python3 docs/plan/backlog_seite.py <ausgabe.html>
Die Seite ist nur eine Ansicht; die Quelle bleibt backlog.md.
"""
import html
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

QUELLE = Path(__file__).with_name("backlog.md")
KARTE = re.compile(r"^- \[( |x)\] \*\*(B-\d+)\*\* (.*)$")
BEREICHE = {
    "box": "Box", "ha": "HA", "firmware": "Firmware", "hardware": "Hardware",
    "bestellung": "Bestellung", "nas": "NAS", "betrieb": "Betrieb", "plan": "Plan",
    "update": "Update", "idee": "Idee",
}


def inline(text: str) -> str:
    """Escape, dann `code` und **fett**."""
    t = html.escape(text, quote=True)
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    t = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", t)
    return t


def lesen():
    spalten = []
    for zeile in QUELLE.read_text(encoding="utf-8").splitlines():
        if zeile.startswith("## "):
            spalten.append({"name": zeile[3:].strip(), "karten": []})
            continue
        m = KARTE.match(zeile)
        if not m or not spalten:
            continue
        erledigt, nr, rest = m.group(1) == "x", m.group(2), m.group(3)
        teile = [p.strip() for p in rest.split(" · ")]
        kopf = teile[0]
        tags = re.findall(r"(?<!\S)#([a-zäöü]+)", kopf)
        titel = re.sub(r"(?<!\S)#[a-zäöü]+", "", kopf).strip()
        groesse, quelle = "", []
        for t in teile[1:]:
            if t in ("S", "M", "L"):
                groesse = t
            elif t and t != "–":
                quelle.append(t)
        spalten[-1]["karten"].append({
            "nr": nr, "erledigt": erledigt, "titel": titel, "tags": tags,
            "groesse": groesse, "quelle": " · ".join(quelle),
        })
    return spalten


def stand():
    try:
        sha = subprocess.run(["git", "-C", str(QUELLE.parent), "log", "-1", "--format=%h", "--", QUELLE.name],
                             capture_output=True, text=True, timeout=10).stdout.strip()
    except Exception:
        sha = ""
    return datetime.now().strftime("%d.%m.%Y %H:%M"), sha


def karte_html(k):
    tags = "".join(f'<span class="tag">{html.escape(BEREICHE.get(t, t))}</span>' for t in k["tags"])
    g = f'<span class="gr g{k["groesse"]}" title="Größe">{k["groesse"]}</span>' if k["groesse"] else ""
    q = f'<p class="q">{inline(k["quelle"])}</p>' if k["quelle"] else ""
    such = html.escape(" ".join([k["nr"], k["titel"], k["quelle"], *k["tags"]]).lower(), quote=True)
    return (f'<article class="karte{" fertig" if k["erledigt"] else ""}" data-tags="{" ".join(k["tags"])}" data-such="{such}">'
            f'<header><span class="nr">{k["nr"]}</span>{g}</header>'
            f'<p class="t">{inline(k["titel"])}</p><footer>{tags}</footer>{q}</article>')


def seite(spalten):
    zeit, sha = stand()
    offen = sum(1 for s in spalten for k in s["karten"] if not k["erledigt"])
    tobias = sum(len(s["karten"]) for s in spalten if s["name"].startswith("Tobias") or s["name"].startswith("Test mit"))
    alle_tags = sorted({t for s in spalten for k in s["karten"] for t in k["tags"]}, key=lambda t: list(BEREICHE).index(t) if t in BEREICHE else 99)
    filter_html = '<button class="f an" data-f="">Alle</button>' + "".join(
        f'<button class="f" data-f="{t}">{html.escape(BEREICHE.get(t, t))}</button>' for t in alle_tags)
    nav = "".join(f'<a href="#s{i}">{html.escape(s["name"])} <span>{len(s["karten"])}</span></a>' for i, s in enumerate(spalten))
    lanes = "".join(
        f'<section class="lane{" du" if s["name"].startswith(("Tobias", "Test mit")) else ""}" id="s{i}">'
        f'<h2>{html.escape(s["name"])} <span class="n">{len(s["karten"])}</span></h2>'
        f'<div class="liste">{"".join(karte_html(k) for k in s["karten"]) or "<p class=leer>leer</p>"}</div></section>'
        for i, s in enumerate(spalten))
    return VORLAGE.format(zeit=zeit, sha=html.escape(sha or "–"), offen=offen, tobias=tobias,
                          filter=filter_html, nav=nav, lanes=lanes)


VORLAGE = """<!DOCTYPE html>
<html lang="de"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Tobi Box Backlog</title>
<meta name="claude:search" content="Kanban-Board des Projekts Tobi Box: alle offenen Aufgaben, Entscheidungen, Bestellungen, Tests und Ideen in Spalten. Karten mit Nummer, Bereich und Größe, filterbar und durchsuchbar. Nur eine Ansicht der Datei backlog.md im Repo.">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Archivo:wdth,wght@100..125,400..800&display=swap" rel="stylesheet">
<style>
/* VOICE: Arbeitswerkzeug, ruhig, schnell erfassbar.
   IDEA: Fahrplan-Tafel einer Werkstatt: Spalten wie Gleise, Karten wie Fahrten.
   PICTURE: das Board selbst, direkt unter dem Titel.
   COLOUR/TYPE: Weiß, Schwarz, Signalrot für „wartet auf dich“; Archivo breit für Zahlen und Titel.
   LAYOUT: Spalten nebeneinander, am Handy seitlich wischen mit Einrasten. */
:root{{color-scheme:light dark;--bg:light-dark(#fff,#0e0e0e);--ink:light-dark(#111,#eee);--grau:light-dark(#6b6b6b,#9a9a9a);--linie:light-dark(#e3e3e3,#2a2a2a);--karte:light-dark(#f6f6f6,#181818);--rot:#e4002b}}
:root[data-theme=light]{{color-scheme:light}}:root[data-theme=dark]{{color-scheme:dark}}
*{{box-sizing:border-box;min-width:0}}
body{{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 Archivo,system-ui,sans-serif;overflow-x:clip}}
.kopf{{padding:20px max(4vw,16px) 8px;border-top:6px solid var(--ink)}}
h1{{font-size:clamp(30px,5vw,46px);line-height:1.05;margin:0;font-stretch:112%;font-weight:800;text-wrap:balance}}
.zahlen{{display:flex;gap:28px;flex-wrap:wrap;margin:12px 0 6px}}
.zahl b{{display:block;font-size:34px;line-height:1;font-stretch:112%;font-weight:800}}.zahl.du b{{color:var(--rot)}}
.zahl span{{font-size:14px;color:var(--grau)}}
.meta{{font-size:13px;color:var(--grau);margin:4px 0 0}}
.werk{{position:sticky;top:0;z-index:2;background:var(--bg);padding:10px max(4vw,16px);border-bottom:1px solid var(--linie);display:grid;gap:8px}}
.werk input{{font:16px Archivo,sans-serif;padding:10px 12px;border:1px solid var(--linie);border-radius:6px;background:var(--karte);color:var(--ink);width:100%;max-width:420px}}
.scroll{{display:flex;gap:6px;overflow-x:auto;scrollbar-width:none}}
.f,.scroll a{{flex:none;font:600 14px Archivo,sans-serif;min-height:36px;padding:6px 12px;border:1px solid var(--linie);border-radius:18px;background:none;color:var(--ink);text-decoration:none;cursor:pointer;display:inline-flex;align-items:center;gap:6px}}
.scroll a span{{color:var(--grau);font-weight:400}}
.f.an{{background:var(--ink);color:var(--bg);border-color:var(--ink)}}
.f:focus-visible,.scroll a:focus-visible,input:focus-visible{{outline:2px solid var(--rot);outline-offset:2px}}
.board{{display:flex;gap:14px;overflow-x:auto;scroll-snap-type:x mandatory;padding:16px max(4vw,16px) 40px;align-items:flex-start}}
.lane{{flex:0 0 min(340px,86vw);scroll-snap-align:start;border-top:4px solid var(--ink);padding-top:8px}}
.lane.du{{border-top-color:var(--rot)}}
h2{{font-size:18px;line-height:1.2;margin:0 0 10px;font-weight:800;display:flex;justify-content:space-between;gap:8px}}
.lane.du h2{{color:var(--rot)}}
h2 .n{{font-stretch:112%;color:var(--grau)}}
.liste{{display:grid;gap:8px}}
.karte{{background:var(--karte);border-radius:6px;padding:10px 12px}}
.karte header{{display:flex;justify-content:space-between;align-items:center}}
.nr{{font:700 13px Archivo,sans-serif;font-stretch:112%;color:var(--grau)}}
.gr{{font:700 12px Archivo,sans-serif;width:22px;height:22px;border-radius:50%;display:grid;place-items:center;border:1.5px solid var(--grau);color:var(--grau)}}
.gL{{border-color:var(--ink);color:var(--ink)}}
.t{{margin:4px 0 6px;font-size:15px;line-height:1.35}}
.q{{margin:6px 0 0;font-size:13px;color:var(--grau);overflow-wrap:anywhere}}
code{{font-size:.92em;overflow-wrap:anywhere}}
footer{{display:flex;flex-wrap:wrap;gap:4px}}
.tag{{font-size:13px;padding:1px 8px;border-radius:10px;border:1px solid var(--linie)}}
.fertig .t{{text-decoration:line-through;color:var(--grau)}}
.leer{{color:var(--grau);font-size:14px}}
.weg{{display:none}}
@media(prefers-reduced-motion:no-preference){{.board{{scroll-behavior:smooth}}}}
</style></head><body>
<div class="kopf">
<h1>Tobi Box: was offen ist</h1>
<div class="zahlen"><div class="zahl du"><b>{tobias}</b><span>warten auf dich</span></div><div class="zahl"><b>{offen}</b><span>Karten offen</span></div></div>
<p class="meta">Stand {zeit}, aus <code>docs/plan/backlog.md</code> ({sha}). Diese Seite ist nur eine Ansicht; Änderungen im Chat sagen.</p>
</div>
<div class="werk">
<input id="such" type="search" placeholder="Suchen: Nummer, Wort, Datei" aria-label="Karten suchen">
<div class="scroll" id="filter">{filter}</div>
<nav class="scroll" aria-label="Spalten">{nav}</nav>
</div>
<main class="board" id="board">{lanes}</main>
<script>{{
const karten=[...document.querySelectorAll('.karte')];
const such=document.getElementById('such');
let tag='';
const zeigen=()=>{{const q=such.value.trim().toLowerCase();
for(const k of karten){{const ok=(!tag||k.dataset.tags.split(' ').includes(tag))&&(!q||k.dataset.such.includes(q));k.classList.toggle('weg',!ok)}}
for(const l of document.querySelectorAll('.lane')){{const n=l.querySelectorAll('.karte:not(.weg)').length;l.querySelector('.n').textContent=n}}}};
such.addEventListener('input',zeigen);
document.getElementById('filter').addEventListener('click',e=>{{const b=e.target.closest('.f');if(!b)return;tag=b.dataset.f;
for(const x of document.querySelectorAll('.f'))x.classList.toggle('an',x===b);zeigen()}});
document.querySelector('nav.scroll').addEventListener('click',e=>{{const a=e.target.closest('a');if(!a)return;e.preventDefault();
document.querySelector(a.getAttribute('href')).scrollIntoView({{inline:'start',block:'nearest'}})}});
}}</script>
</body></html>
"""

if __name__ == "__main__":
    ziel = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("backlog.html")
    ziel.write_text(seite(lesen()), encoding="utf-8")
    print(ziel)
