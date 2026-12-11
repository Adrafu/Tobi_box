/* Seite „Bibliothek“ (Design 5.2, Paket A7): wie eine Hörbuch-App, ohne Reihen.
 *
 * Aufbau: Platz für das Upload-Band (A11), Zeile „Bibliothek“ mit Lupe und „+“, Arten-Zeile, Zählzeile mit dem Knopf
 * „Sortieren und Filter“, Liste (Päckchen von 60, endlos nachladend, mit „Mehr laden“ als Rückfall).
 * Die Arten-Zeile mit „Playlists“ kommt erst mit Stufe C und fehlt hier. Das Backend sucht, filtert, sortiert und blättert
 * (`serien/list`: art, filter, sortierung, limit, offset). Stufe B (B4): Sortierungen „Zuletzt gehört“ und „Meist gehört“ (Fähigkeit `gehoert`) und der Filter „Favoriten“ (Fähigkeit
 * `favoriten`), `#bibliothek?filter=favorit` vom Start. Schnittstelle zur App: siehe bausteine.js.
 */
import { html, nothing, css, ic, listenZeile, listenZeileHaken, rasterKachel, kopfAktion, segment, ladeMitGrenze, zaehle, altersKnoepfe } from '../bausteine.js';
import { BIB, SEITE, AUSWAHL, fuellen } from '../texte.js';
import { plusKlick } from './hinzufuegen.js';

export const SEITE_GROESSE = 60; // Päckchen (Design 5.2 Punkt 5, X23)
export const ARTEN = ['alle', 'hoerspiel', 'hoerbuch', 'musik', 'geschichte'];
const FILTER = ['ohne_tobie', 'neu', 'pruefen', 'favorit', 'online_vorschlag', 'auf_boxen', 'weggelassen']; // `online_vorschlag`: nur Administratoren mit Fähigkeit `online_suche` (OS4); `auf_boxen`, `weggelassen`: Fähigkeit `auswahl` (AW4); ein fehlender Schlüssel in `e.filter` gilt als aus
const AUSWAHL_FILTER = ['auf_boxen', 'weggelassen'];
const filterGilt = (f, { ohneOnline = false, ohneAuswahl = false } = {}) => !(ohneOnline && f === 'online_vorschlag') && !(ohneAuswahl && AUSWAHL_FILTER.includes(f));
const SORTIERUNGEN = ['name', 'neu', 'angehoert', 'zuletzt_gehoert', 'meist_gehoert'];

export const STANDARD = () => ({ art: 'alle', sortierung: 'name', typ: 'alle', filter: { ohne_tobie: false, neu: false, pruefen: false, favorit: false }, alter: 'alle' }); // alter: 'alle', 'ohne' oder eine Zahl 0 bis 12 (nur im Zustand der Seite, nicht gemerkt)

/* Zahl der eingestellten Dinge am Knopf „Sortieren und Filter“ (Art zählt nicht, sie hat eigene Reiter). */
const alterGewaehlt = (e) => e.alter === 'ohne' || Number.isInteger(e.alter);

export function aktiveEinstellungen(e, { ohneOnline = false, ohneAlter = false, ohneAuswahl = false } = {}) {
  return (e.sortierung !== 'name' ? 1 : 0) + (e.typ !== 'alle' ? 1 : 0) + (alterGewaehlt(e) && !ohneAlter ? 1 : 0) + FILTER.filter((f) => e.filter[f] && filterGilt(f, { ohneOnline, ohneAuswahl })).length;
}

/* Eingabe für `serien/list` aus den Einstellungen (Vertrag 14.2). */
export function listenAnfrage(e, offset = 0, { ohneOnline = false, ohneAlter = false, ohneAuswahl = false } = {}) { // `ohneOnline`: der Filter `online_vorschlag` gilt nur für Administratoren mit Fähigkeit; `ohneAuswahl`: ohne Fähigkeit `auswahl` entfallen `auf_boxen` und `weggelassen`
  const filter = [...(e.typ !== 'alle' ? [e.typ] : []), ...FILTER.filter((f) => e.filter[f] && filterGilt(f, { ohneOnline, ohneAuswahl }))];
  return {
    ...(e.art !== 'alle' ? { art: e.art } : {}),
    sortierung: e.sortierung,
    ...(filter.length ? { filter } : {}),
    ...(alterGewaehlt(e) && !ohneAlter ? { alter: e.alter } : {}), // Zahl (nie Text) oder "ohne" (Vertrag 14.2, Fähigkeit `alter`)
    limit: SEITE_GROESSE,
    offset,
  };
}

/* Ansicht am Computer (ab 1100 px): Cover-Raster oder Liste; die Wahl gilt je Gerät (`localStorage`, ohne Speicher: Raster). */
export const ANSICHT_SCHLUESSEL = 'tobibox.bibliothek.ansicht';
export function leseAnsicht() {
  try { const v = window.localStorage.getItem(ANSICHT_SCHLUESSEL); return v === 'liste' ? 'liste' : 'raster'; } catch { return 'raster'; }
}
export function speichereAnsicht(v) {
  try { window.localStorage.setItem(ANSICHT_SCHLUESSEL, v); } catch { /* ohne Speicher: gilt nur bis zum Neuladen */ }
}

class BibliothekSeite {
  constructor(ctx) {
    this.ctx = ctx;
    this.ansicht = leseAnsicht();
    this.e = STANDARD();
    this.z = { phase: 'laedt', fehlerCode: null, eintraege: [], gesamt: 0, weitere: false, ladeMehr: false };
    this._lauf = 0;
    this._io = null;
    this._neuBeobachten = false;
  }

  betreten(route) {
    const w = route?.sortierung;
    const nurFavoriten = route?.filter === 'favorit' && this.ctx.faehig('favoriten'); // „Alle anzeigen“ der Reihe „Favoriten“ (Start)
    if (nurFavoriten && !this.e.filter.favorit) { this.e = { ...this.e, filter: { ...this.e.filter, favorit: true } }; this.laden(false); return; }
    const nurAuswahl = AUSWAHL_FILTER.includes(route?.filter) && this.ctx.faehig('auswahl'); // Link „Weggelassene ansehen“ auf „Geräte“ (AW4)
    if (nurAuswahl && !this.e.filter[route.filter]) { this.e = { ...this.e, filter: { ...this.e.filter, [route.filter]: true } }; this.laden(false); return; }
    if (SORTIERUNGEN.includes(w) && this._sortierungMoeglich(w) && w !== this.e.sortierung) { this.e = { ...this.e, sortierung: w }; this.laden(false); return; }
    this.laden(this.z.phase === 'bereit');
  } // schon Daten da: still auffrischen, ohne Platzhalter
  /* „Zuletzt angehört“ gibt es mit `reinhoeren`, „Zuletzt gehört“ und „Meist gehört“ mit `gehoert` (Stufe B). */
  _sortierungMoeglich(w) {
    if (w === 'angehoert') return this.ctx.faehig('reinhoeren');
    if (w === 'zuletzt_gehoert' || w === 'meist_gehoert') return this.ctx.faehig('gehoert');
    return true;
  }

  /* Optionen für `listenAnfrage` und `aktiveEinstellungen`: was ohne Fähigkeit oder Recht nicht gilt. */
  _ohne() { return { ohneOnline: !this._onlineFilter(), ohneAlter: !this.ctx.faehig('alter'), ohneAuswahl: !this.ctx.faehig('auswahl') }; }

  _sortierungen() { return SORTIERUNGEN.filter((w) => this._sortierungMoeglich(w)); }

  neuLaden() { this.laden(true); }
  verlassen() { this._lauf += 1; this._io?.disconnect(); this._io = null; }

  /* ---- Daten */
  async laden(still = false) {
    const lauf = ++this._lauf;
    if (!still || this.z.phase !== 'bereit') this.z = { ...this.z, phase: 'laedt', fehlerCode: null, ladeMehr: false };
    this.ctx.neuZeichnen();
    try {
      const r = await ladeMitGrenze(this.ctx.api('tobibox/serien/list', listenAnfrage(this.e, 0, this._ohne())), this.ctx.grenzeMs);
      if (lauf !== this._lauf) return;
      this.ctx.covers.merke(r.serien);
      this.z = { phase: 'bereit', fehlerCode: null, eintraege: r.serien || [], gesamt: r.gesamt ?? (r.serien || []).length, weitere: !!r.weitere, ladeMehr: false };
    } catch (err) {
      if (lauf !== this._lauf) return;
      this.z = { ...this.z, phase: 'fehler', fehlerCode: err?.code || 'unknown_error', ladeMehr: false };
    }
    this.ctx.neuZeichnen();
  }

  /* ---- Häkchen „Auf die Boxen“ in der Liste (B-076): gleich sichtbar, dann Befehl Nr. 67; bei Fehler zurück und Meldung. Die Zeile bleibt in der Liste (auch im Filter „Auf den Boxen“), bis neu geladen wird. */
  _haken() { return this.ctx.faehig('auswahl') && !this._raster; }

  async hakenUm(s) {
    this._hakenBusy ??= new Set();
    if (this._hakenBusy.has(s.id)) return;
    const an = s.auf_boxen !== true;
    const setze = (neu) => { this.z = { ...this.z, eintraege: this.z.eintraege.map((x) => (x.id === s.id ? { ...x, ...neu } : x)) }; };
    const vorher = { auf_boxen: s.auf_boxen === true, auswahl_grund: s.auswahl_grund, auswahl_umfang: s.auswahl_umfang };
    this._hakenBusy.add(s.id);
    setze({ auf_boxen: an });
    this.ctx.neuZeichnen();
    try {
      const r = await this.ctx.api('tobibox/serie/auf_boxen_setzen', { serie_id: s.id, auf_boxen: an });
      const k = r?.serie || {};
      setze({ auf_boxen: k.auf_boxen === true, auswahl_grund: k.auswahl_grund, auswahl_umfang: k.auswahl_umfang });
      this.ctx.melde(fuellen(an ? AUSWAHL.haekchen.gesetzt : AUSWAHL.haekchen.genommen, { titel: s.name }));
    } catch (err) {
      setze(vorher);
      this.ctx.meldeFehler(this.ctx.fehlerText(err?.code || 'unknown_error'));
    } finally { this._hakenBusy.delete(s.id); }
    this.ctx.neuZeichnen();
  }

  async mehrLaden() {
    const z = this.z;
    if (z.phase !== 'bereit' || !z.weitere || z.ladeMehr) return;
    const lauf = this._lauf;
    this.z = { ...z, ladeMehr: true };
    this.ctx.neuZeichnen();
    try {
      const r = await ladeMitGrenze(this.ctx.api('tobibox/serien/list', listenAnfrage(this.e, z.eintraege.length, this._ohne())), this.ctx.grenzeMs);
      if (lauf !== this._lauf) return;
      this.ctx.covers.merke(r.serien);
      const schon = new Set(z.eintraege.map((s) => s.id));
      const neu = (r.serien || []).filter((s) => !schon.has(s.id));
      this.z = { ...this.z, eintraege: [...z.eintraege, ...neu], gesamt: r.gesamt ?? this.z.gesamt, weitere: !!r.weitere, ladeMehr: false };
      this.ctx.ansage(BIB.weitere_geladen); // der Fokus bleibt, wo er ist
    } catch (err) {
      if (lauf !== this._lauf) return;
      this.z = { ...this.z, ladeMehr: false };
      this.ctx.meldeFehler(this.ctx.fehlerText(err?.code || 'unknown_error'));
    }
    this._neuBeobachten = true;
    this.ctx.neuZeichnen();
  }

  /* ---- Einstellungen */
  setzeArt(art) {
    if (this.e.art === art) return;
    this.e = { ...this.e, art };
    this.laden(true);
  }

  aendere(teil) {
    this.e = { ...this.e, ...teil, filter: { ...this.e.filter, ...(teil.filter || {}) } };
    this.laden(true);
  }

  zuruecksetzen({ mitArt = false } = {}) {
    this.e = { ...STANDARD(), art: mitArt ? 'alle' : this.e.art };
    this.laden(true);
  }

  /* ---- Blatt „Sortieren und Filter“ */
  _onlineFilter() { return this.ctx.admin === true && this.ctx.faehig('online_suche'); }

  oeffneBlatt() {
    const b = BIB.blatt;
    const sortierungen = this._sortierungen();
    const filter = FILTER.filter((f) => (f !== 'favorit' || this.ctx.faehig('favoriten')) && (f !== 'online_vorschlag' || this._onlineFilter()) && (!AUSWAHL_FILTER.includes(f) || this.ctx.faehig('auswahl')));
    const wahl = (name, werte, texte, aktuell, setze) => html`<div class="stack" role="radiogroup" aria-label=${name}>${werte.map((w) => html`
      <button type="button" class="optrow" role="radio" aria-checked=${aktuell === w ? 'true' : 'false'} @click=${() => setze(w)}><span>${texte[w]}</span>${aktuell === w ? ic('check', 22) : nothing}</button>`)}</div>`;
    const alter = () => html`<h3 class="blatt-h">${b.alter.titel}</h3><p class="alter-hinweis" id="alter-fuer">${b.alter.fuer}</p><div class="stack" role="radiogroup" aria-label=${b.alter.titel} aria-describedby="alter-fuer">
        <button type="button" class="optrow" role="radio" data-alter="alle" aria-checked=${this.e.alter === 'alle' ? 'true' : 'false'} @click=${() => this.aendere({ alter: 'alle' })}><span>${b.alter.alle}</span>${this.e.alter === 'alle' ? ic('check', 22) : nothing}</button>
        ${altersKnoepfe(Number.isInteger(this.e.alter) ? this.e.alter : null, (n) => this.aendere({ alter: n }))}
        <button type="button" class="optrow" role="radio" data-alter="ohne" aria-checked=${this.e.alter === 'ohne' ? 'true' : 'false'} @click=${() => this.aendere({ alter: 'ohne' })}><span>${b.alter.ohne}</span>${this.e.alter === 'ohne' ? ic('check', 22) : nothing}</button></div>`;
    const inhalt = () => html`
      <h3 class="blatt-h">${b.sortieren}</h3>${wahl(b.sortieren, sortierungen, b.sortierung, this.e.sortierung, (w) => this.aendere({ sortierung: w }))}
      <h3 class="blatt-h">${b.was}</h3>${wahl(b.was, ['alle', 'sammlung', 'einzeln'], b.was_wahl, this.e.typ, (w) => this.aendere({ typ: w }))}
      ${this.ctx.faehig('alter') ? alter() : nothing}
      <h3 class="blatt-h">${b.nur}</h3><div class="stack">${filter.map((f) => html`
        <button type="button" class="optrow" aria-pressed=${this.e.filter[f] ? 'true' : 'false'} @click=${() => this.aendere({ filter: { [f]: !this.e.filter[f] } })}><span>${b.nur_wahl[f]}</span>${this.e.filter[f] ? ic('check', 22) : nothing}</button>`)}</div>`;
    return this.ctx.oeffneBlatt({
      titel: b.titel,
      inhalt,
      knoepfe: [
        { label: b.zuruecksetzen, fn: () => { this.zuruecksetzen(); return false; } },
        { label: b.fertig, kind: 'primary' },
      ],
    });
  }

  /* ---- Beobachter für endloses Nachladen (200 px Vorlauf); der Knopf „Mehr laden“ bleibt als Rückfall */
  nachRender(wurzel) {
    const knopf = wurzel.querySelector('button[data-mehr]');
    if (!knopf || typeof IntersectionObserver !== 'function') return;
    if (!this._io) {
      this._io = new IntersectionObserver((eintraege) => { if (eintraege.some((x) => x.isIntersecting)) this.mehrLaden(); }, { rootMargin: '200px' });
      this._beobachtet = null;
    }
    if (this._beobachtet !== knopf || this._neuBeobachten) {
      this._io.disconnect(); // erneutes Beobachten meldet den Zustand noch einmal: bleibt der Knopf nah, lädt es weiter
      this._io.observe(knopf);
      this._beobachtet = knopf;
      this._neuBeobachten = false;
    }
  }

  /* ---- Darstellung */
  get _raster() { return this.ctx.layout === 'seite' && this.ansicht === 'raster'; }

  setzeAnsicht(v) {
    if (this.ansicht === v) return;
    this.ansicht = v;
    speichereAnsicht(v);
    this.ctx.neuZeichnen();
  }

  /* Aktionen im Seitenkopf: am Computer der Umschalter Raster | Liste, Lupe und „+“ (X29: Hinzufügen gehört in die Bibliothek). */
  kopfAktionen() {
    const A = BIB.ansicht;
    return html`${this.ctx.layout === 'seite' ? html`<span class="ansicht">${segment({ label: A.label, optionen: [
      { label: html`${ic('grid', 18)}${A.raster}`, wert: 'raster' }, { label: html`${ic('list', 18)}${A.liste}`, wert: 'liste' }], wert: this.ansicht, onWahl: (v) => this.setzeAnsicht(v) })}</span>` : nothing}
      ${kopfAktion({ href: '#suche', label: BIB.lupe, symbol: 'search' })}${kopfAktion({ href: '#hinzufuegen', label: SEITE.hinzufuegen, symbol: 'plus', primaer: true, onKlick: (e) => plusKlick(this.ctx, e) })}`;
  }

  _kopf() {
    return html`${this.ctx.uploadBand()}<h2 class="sr">${SEITE.reiter.bibliothek}</h2>
      <div class="artrow" role="group" aria-label=${BIB.arten_label}>${ARTEN.map((a) => html`
        <button type="button" class="arttab" aria-pressed=${this.e.art === a ? 'true' : 'false'} @click=${() => this.setzeArt(a)}>${BIB.arten[a]}</button>`)}</div>`;
  }

  render() {
    const { ctx, z, e } = this;
    const kopf = this._kopf();
    if (z.phase === 'laedt') return html`${kopf}${ctx.laedt()}`;
    if (z.phase === 'fehler') return html`${kopf}${ctx.fehlerKarte(z.fehlerCode, () => this.laden())}`;
    const aktiv = aktiveEinstellungen(e, this._ohne());
    if (!z.eintraege.length) {
      if (e.art === 'alle' && aktiv === 0) return html`${kopf}${ctx.leer('bibliothek', 'bibliothekLeer', { href: '#hinzufuegen' })}`;
      const leereAuswahl = this.ctx.faehig('auswahl') && e.filter.auf_boxen === true && FILTER.every((f) => f === 'auf_boxen' || !e.filter[f]) && e.art === 'alle' && e.typ === 'alle' && e.alter === 'alle'; // nur dieser Filter: die Rechnung der Auswahl ergab nichts
      return html`${kopf}${this._leiste(aktiv)}${ctx.leer(leereAuswahl ? 'auswahl_leer' : 'filter', 'filterOhneTreffer', { aktion: () => this.zuruecksetzen({ mitArt: true }) })}`;
    }
    const rest = z.gesamt - z.eintraege.length;
    const plakette = this.ctx.faehig('auswahl') && e.filter.auf_boxen === true; // Filter „Auf den Boxen“: der Grund steht an jedem Eintrag
    return html`${kopf}${this._leiste(aktiv)}
      <div class=${this._raster ? 'rgrid' : 'liste'} data-liste="bibliothek" data-ansicht=${this._raster ? 'raster' : 'liste'} aria-busy=${z.ladeMehr ? 'true' : 'false'}>${z.eintraege.map((s) => (this._raster ? rasterKachel(s, { plakette }) : this._haken() ? listenZeileHaken(s, { plakette, busy: this._hakenBusy?.has(s.id) === true, onUm: (x) => this.hakenUm(x) }) : listenZeile(s, { plakette })))}</div>
      ${z.weitere ? html`<div class="btns mehr"><button type="button" class="btn" data-mehr ?disabled=${z.ladeMehr} @click=${() => this.mehrLaden()}>${fuellen(BIB.mehr_laden, { anzahl: Math.max(1, Math.min(SEITE_GROESSE, rest)) })}</button></div>` : nothing}`;
  }

  _leiste(aktiv) {
    return html`<div class="libbar"><span class="count" aria-live="polite">${zaehle(BIB.anzahl, this.z.gesamt)}</span>
      <button type="button" class="btn" data-sortieren aria-haspopup="dialog" @click=${() => this.oeffneBlatt()}>${ic('tune', 20)}${BIB.sortieren_filter}${aktiv ? html`<span class="nbadge" aria-label=${fuellen(BIB.aktiv, { anzahl: aktiv })}>${aktiv}</span>` : nothing}</button></div>`;
  }
}

export const erzeuge = (ctx) => new BibliothekSeite(ctx);

export const stil = () => css`
  .ansicht { display: contents; }
  .ansicht .seg2 { width: 220px; }
  .ansicht .seg2 button { gap: 6px; font-size: 15px; }
  .ansicht .seg2 svg { fill: currentColor; flex: none; }
  .artrow { display: flex; gap: 2px; overflow-x: auto; scrollbar-width: none; border-bottom: 1px solid var(--divider); margin: 0 0 12px; }
  .artrow::-webkit-scrollbar { display: none; }
  .app[data-layout="seite"] .artrow { margin-top: 4px; }
  .arttab { flex: none; min-height: 44px; padding: 0 12px; border: 0; background: none; font-weight: 500; color: var(--text2); border-bottom: 3px solid transparent; border-radius: 0; }
  .arttab[aria-pressed="true"] { color: var(--primary-ink); border-bottom-color: var(--primary-ink); }
  .libbar { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin: 12px 0 4px; }
  .libbar .count { margin: 0; }
  .libbar .btn { min-height: 44px; padding: 0 14px; }
  .libbar .btn svg { width: 20px; height: 20px; fill: currentColor; }
  .nbadge { min-width: 20px; height: 20px; padding: 0 6px; border-radius: 10px; background: var(--primary); color: var(--on-primary); border: 1px solid var(--primary-ink);
    font-size: 12px; line-height: 18px; text-align: center; font-weight: 700; }
  .liste { display: block; }
  .mehr { justify-content: center; margin-top: 16px; }
  .stack { display: grid; gap: 8px; }
  .blatt-h { font-size: 16px; font-weight: 500; margin: 16px 0 8px; }
  .optrow { width: 100%; min-height: 48px; border: 1px solid var(--line); border-radius: var(--r-card); background: var(--card); display: flex; align-items: center;
    justify-content: space-between; padding: 0 16px; text-align: left; }
  .optrow[aria-pressed="true"], .optrow[aria-checked="true"] { background: var(--primary-soft); border-color: var(--primary-ink); }
  .optrow svg { width: 22px; height: 22px; fill: var(--primary-ink); }
`;
