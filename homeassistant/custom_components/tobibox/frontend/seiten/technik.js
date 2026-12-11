/* Seite „Technik“ (Design 5.9, 9, 10; Pakete A12/A13): nur für Administratoren, sechs Unterseiten.
 *
 * Routen (parseRoute in tobibox-app.js): `#technik` (Liste), `#technik-boxen`, `#technik-box-<id>`, `#technik-speicher`,
 * `#technik-liste`, `#technik-tobies`, `#technik-meldungen`, `#technik-einstellungen`. Eine unbekannte Unterseite zeigt die Liste.
 * Wer kein Administrator ist, sieht die Sperre; das Gerüst (tobibox-app.js `_seite`) fängt es ab, diese Seite wird dann nie betreten.
 *
 * Die alte Komponente `tobibox-panel` (Datei tobibox-panel.js) wird eingebettet: `<tobibox-panel eingebettet bereich="…">`
 * zeigt ohne Kopf und Reiterleiste nur ihren Bereich (PANEL_BEREICHE unten sagt, welcher Bereich auf welche Unterseite kommt).
 * Neu und nur hier: Warnleisten zur Liste mit Entscheidung, „Frühere Stände ansehen“, „Medien neu einlesen“, „Cover neu suchen“,
 * „Hörkopien neu erzeugen“ und der Papierkorb mit „gelöscht von“, „Letzte Stunde zurückholen“ und „Leeren“.
 * Online-Suche (OS4, Fähigkeit `online_suche`): die Unterseite `#technik-online` (seiten/technik_online.js); ohne die Fähigkeit steht sie nicht in der Liste und zeigt die Liste.
 * Schnittstelle zur App: siehe bausteine.js. Befehle: docs/protocol/ha-websocket-v1.md (Nr. 9, 10 bis 12, 21, 23, 31 bis 34, 44 bis 46).
 */
import { groesse, zeitKurz } from '../tobibox-panel.js'; // lädt auch die Komponente <tobibox-panel>; ohne DOM harmlos
import { html, nothing, css, ic, ladeMitGrenze, zaehle, korbNeueFremde } from '../bausteine.js';
import { TECHNIK, SEITE, LEER, ONLINE, fuellen } from '../texte.js';
import { VerlaufKarte, HoerdatenKarte } from './technik_gehoert.js';
import { OnlineSeite, onlineStil } from './technik_online.js';

export const UNTERSEITEN = ['boxen', 'speicher', 'liste', 'tobies', 'meldungen', 'einstellungen'];
const ONLINE_SUB = 'online'; // OS4: siebte Unterseite, nur mit der Fähigkeit `online_suche`; in der Liste hinter „Speicher und Netz“

/* Bereiche der alten Komponente je Unterseite (Attribut `bereich`). `box` ist die Seite einer einzelnen Box. */
export const PANEL_BEREICHE = {
  boxen: ['boxen'], box: ['boxen'], speicher: ['aufraeumen', 'eingang'], liste: ['liste'], tobies: ['tobies'], meldungen: ['meldungen'], einstellungen: ['einstellungen'],
};

const KORB_SEITE = 100;
const KORB_ZUERST = 5; // BB2: die Karte „Papierkorb“ zeigt zuerst nur die neuesten Einträge

const anfrageId = () => (globalThis.crypto?.randomUUID ? globalThis.crypto.randomUUID() : `a${Math.random().toString(16).slice(2)}${Date.now().toString(16)}`);
const boxName = (b) => b.anzeige || b.anzeigename || b.box;

/* Box-Update: `X.Y.Z` als Zahlen vergleichen (0.10.0 ist höher als 0.9.9), nie als Text. `null` bei einer ungültigen Form. */
const versionZahlen = (v) => { const m = /^([0-9]{1,4})\.([0-9]{1,4})\.([0-9]{1,4})$/.exec(typeof v === 'string' ? v : ''); return m ? [Number(m[1]), Number(m[2]), Number(m[3])] : null; };
export function versionVergleich(a, b) {
  const x = versionZahlen(a); const y = versionZahlen(b);
  if (!x || !y) return null;
  for (let i = 0; i < 3; i += 1) if (x[i] !== y[i]) return x[i] < y[i] ? -1 : 1;
  return 0;
}

/* Welche Unterseite zeigt die Adresse? `route` ist das Ergebnis von parseRoute: { sub, id }. Gibt null für die Liste. */
export function unterseite(route) {
  const sub = route?.sub;
  if (typeof sub === 'string' && sub.startsWith('box-') && route.id != null) return 'box';
  return UNTERSEITEN.includes(sub) || sub === ONLINE_SUB ? sub : null;
}

class TechnikSeite {
  constructor(ctx) {
    this.ctx = ctx;
    this.route = null;
    this.b = { phase: 'laedt', fehlerCode: null, konfig: null, boxen: [] };
    this.korb = { phase: 'laedt', fehlerCode: null, eintraege: [], gesamt: 0, bytes: 0, ladeMehr: false };
    this.staende = { phase: 'laedt', fehlerCode: null, liste: [] };
    this.kopien = null; // Zähler der Warteschlange der Hörkopien (A8d): { dateien, dateien_max, bytes, bytes_max } oder null
    this.boxkopien = null; // Schneller Start: { schlange: { dateien, bytes } oder null, grund: string oder null } aus `hello.grenzen`; null, solange nichts gelesen ist
    this._kopienLaeuft = false;
    this._kopienNochmal = false; // ein Ereignis kam, während die Abfrage lief: danach noch einmal laden
    this.beschaeftigt = null; // Name der laufenden Aktion; sperrt ihren Knopf
    this._lauf = 0;
    this.alleKorb = false; // BB2: die volle Liste der Karte „Papierkorb“ ist aufgeklappt
    this.korbVon = null; // Papierkorb (AC3): Stand „gesehen“ beim Betreten von „Speicher“ (ms); was danach von anderen kam, steht im Hinweis oben
    this._vorSub = null;
    this._korbAbmelden = null;
    this._updMerk = new Map(); // Box-Update: je Box { ziel, fertig }; „Aktualisiert auf X“ weiß nur, wer den Weg `laeuft` → `testing` → `ok` gesehen hat (der Status trägt es nicht)
    this._boxAbmelden = null;
    this.verlauf = new VerlaufKarte(ctx); // Stufe B: Karte „Verlauf“ auf der Box-Seite (nur mit `gehoert`)
    this.hoerdaten = new HoerdatenKarte(ctx, this); // Stufe B: Karte „Hördaten“ in „Speicher und Netz“ (nur mit `gehoert`)
    this.online = new OnlineSeite(ctx, this); // OS4: Unterseite „Online-Suche“ (nur mit `online_suche`)
  }

  /* Die Unterseiten, die diese Installation zeigt (`online` nur mit der Fähigkeit). */
  _unterseiten() { return this.ctx.faehig('online_suche') ? [...UNTERSEITEN.slice(0, 2), ONLINE_SUB, ...UNTERSEITEN.slice(2)] : UNTERSEITEN; }
  _zeilenText(u) { return u === ONLINE_SUB ? ONLINE.technik : TECHNIK.zeilen[u]; }
  _sub(route) { const u = unterseite(route); return u === 'online' && !this.ctx.faehig('online_suche') ? null : u; }

  betreten(route) {
    this.route = route;
    const sub = this._sub(route);
    if (sub === 'online') this.online.betreten(); else this.online.verlassen();
    const basis = this.ladeBasis();
    const lauf = this._lauf;
    if (sub === 'box' && this.ctx.faehig('gehoert')) basis.then(() => { if (lauf === this._lauf && this.route === route) this._ladeVerlauf(route); }); // nur, wenn die Seite noch dieselbe ist
    if (sub === 'speicher') {
      if (this.ctx.faehig('gehoert')) this.hoerdaten.laden();
      if (this._vorSub !== 'speicher') this.korbVon = this.ctx.korbGesehenStand(); // nur beim Hereinkommen, nicht beim Neuladen nach einem Verbindungsabbruch
      this._korbBeobachten();
      this.ladeKorb();
      this.ladeKopien(); // auch ohne beide Fähigkeiten: `hello.grenzen.boxkopie_grund` sagt, warum ffmpeg fehlt (Design 9, P51)
    } else this._korbBeobachtenEnde();
    this._vorSub = sub;
    if (sub === 'box' && this.ctx.faehig('update')) this._boxenBeobachten(); else this._boxenBeobachtenEnde();
    if (sub === 'liste' && this.ctx.faehig('konfig_staende')) this.ladeStaende();
  }
  neuLaden() { if (this.route) this.betreten(this.route); }
  verlassen() { this._lauf += 1; this._vorSub = null; this._korbBeobachtenEnde(); this._boxenBeobachtenEnde(); this.verlauf.verlassen(); this.hoerdaten.verlassen(); this.online.verlassen(); }

  /* Karte „Verlauf“ laden, sobald die Box bekannt ist (die Liste der Boxen kommt mit `ladeBasis`). */
  _ladeVerlauf(route) {
    const id = route?.id != null ? decodeURIComponent(route.id) : null;
    const box = this.b.boxen.find((x) => x.box === id);
    if (box && unterseite(this.route) === 'box') this.verlauf.laden(box, { still: this.verlauf.z.phase === 'bereit' && this.verlauf._box?.box === box.box });
  }

  /* Solange „Speicher“ offen ist: kommt etwas in den Papierkorb (oder geht heraus), wird die Liste neu geholt (Thema `medien` im Abo). */
  _korbBeobachten() {
    this._korbAbmelden ??= this.ctx.ereignis?.((ev) => {
      if (ev?.thema === 'medien' && ev.art === 'papierkorb_geaendert' && !this.beschaeftigt) this.ladeKorb();
      // Schneller Start: die Schlange der Box-Kopien ändert sich mit jeder fertigen Kopie (`serien_geaendert`); der Zähler wird neu gelesen
      if (ev?.thema === 'medien' && ev.art === 'serien_geaendert' && this.ctx.faehig('boxkopie')) this.ladeKopien();
    }) ?? null;
  }
  _korbBeobachtenEnde() { try { this._korbAbmelden?.(); } catch { /* egal */ } this._korbAbmelden = null; }

  /* Box-Update: der Status der Box ändert sich während des Updates (`laeuft`, `testing`, `ok`, `failed`); das Ereignis `boxen` trägt das ganze Box-Objekt samt `update_stand`. */
  _boxenBeobachten() {
    this._boxAbmelden ??= this.ctx.ereignis?.((ev) => {
      if (ev?.thema !== 'boxen' || ev.art !== 'geaendert' || !ev.daten?.box) return;
      const i = this.b.boxen.findIndex((x) => x.box === ev.daten.box);
      if (i < 0) { if (!this.beschaeftigt) this.ladeBasis(); return; } // eine Box, die erst jetzt auftaucht: Liste neu lesen (CU3-12)
      this.b = { ...this.b, boxen: this.b.boxen.map((x, j) => (j === i ? { ...x, ...ev.daten } : x)) };
      this._merkeUpdate(this.b.boxen[i]);
      this.ctx.neuZeichnen();
    }) ?? null;
  }
  _boxenBeobachtenEnde() { try { this._boxAbmelden?.(); } catch { /* egal */ } this._boxAbmelden = null; }

  _merkeUpdate(x) {
    const u = x?.status?.update;
    if (!u) return;
    const m = this._updMerk.get(x.box) ?? { ziel: null, fertig: null };
    if (['laeuft', 'testing', 'zurueck'].includes(u.zustand)) { m.ziel = u.ziel ?? m.ziel; m.fertig = null; }
    else if (u.zustand === 'ok' && m.ziel && m.ziel === u.version) { m.fertig = u.version; m.ziel = null; }
    else if (u.zustand === 'failed') { m.ziel = null; m.fertig = null; }
    this._updMerk.set(x.box, m);
  }

  /* ---- Daten */
  async ladeBasis() {
    const { ctx } = this;
    const lauf = this._lauf;
    const konfig = ctx.faehig('konfig_lesen') ? ctx.api('tobibox/konfig/get').then((r) => r.konfig) : ctx.api('tobibox/hello', { v: 1 }).then((r) => r.konfig);
    const boxen = ctx.faehig('boxen') ? ctx.api('tobibox/boxen/list').then((r) => r.boxen || []) : Promise.resolve([]);
    if (this.b.phase !== 'bereit') { this.b = { ...this.b, phase: 'laedt', fehlerCode: null }; ctx.neuZeichnen(); }
    const [k, bx] = await Promise.allSettled([ladeMitGrenze(konfig, ctx.grenzeMs), ladeMitGrenze(boxen, ctx.grenzeMs)]);
    if (lauf !== this._lauf) return;
    if (k.status === 'rejected' && bx.status === 'rejected') this.b = { ...this.b, phase: 'fehler', fehlerCode: bx.reason?.code || 'unknown_error' };
    else this.b = { phase: 'bereit', fehlerCode: null, konfig: k.status === 'fulfilled' ? k.value : this.b.konfig, boxen: bx.status === 'fulfilled' ? bx.value : this.b.boxen };
    for (const x of this.b.boxen) this._merkeUpdate(x);
    ctx.neuZeichnen();
  }

  async ladeKorb(offset = 0) {
    const { ctx } = this;
    const lauf = this._lauf;
    if (!offset && this.korb.phase !== 'bereit') { this.korb = { ...this.korb, phase: 'laedt', fehlerCode: null }; ctx.neuZeichnen(); }
    try {
      const r = await ladeMitGrenze(ctx.api('tobibox/papierkorb/list', { limit: KORB_SEITE, offset }), ctx.grenzeMs);
      if (lauf !== this._lauf) return;
      this.korb = { phase: 'bereit', fehlerCode: null, ladeMehr: false, eintraege: offset ? [...this.korb.eintraege, ...(r.eintraege || [])] : (r.eintraege || []), gesamt: r.gesamt ?? 0, bytes: r.gesamt_bytes ?? 0 };
      if (this.ctx.admin) this.ctx.korbGesehen?.(this.korb.eintraege); // AC3: der Punkt am Technik-Symbol geht, der Hinweis unten bleibt, solange die Seite offen ist
    } catch (e) {
      if (lauf !== this._lauf) return;
      this.korb = { ...this.korb, phase: 'fehler', fehlerCode: e?.code || 'unknown_error', ladeMehr: false };
    }
    ctx.neuZeichnen();
  }

  /* Zähler der Hörkopie-Warteschlange (Design 5.9, 14.8). Der Vertrag nennt das Feld nicht; die Seite liest `hello.grenzen.hoerkopie_schlange` (`dateien`, `dateien_max`, `bytes`, `bytes_max`)
   * und zeigt nichts, wenn es fehlt oder nicht stimmt. */
  async ladeKopien() {
    const { ctx } = this;
    const lauf = this._lauf;
    if (this._kopienLaeuft) { this._kopienNochmal = true; return; } // `serien_geaendert` kommt oft: nie zwei Abfragen zugleich, aber ein Ereignis währenddessen holt eine zweite nach
    this._kopienLaeuft = true;
    try {
      const r = await ladeMitGrenze(ctx.api('tobibox/hello', { v: 1 }), ctx.grenzeMs);
      if (lauf !== this._lauf) return;
      const g = r?.grenzen;
      const z = g?.hoerkopie_schlange;
      const zahlOk = (x) => typeof x === 'number' && Number.isFinite(x) && x >= 0;
      this.kopien = z && zahlOk(z.dateien) && zahlOk(z.dateien_max) && zahlOk(z.bytes) && zahlOk(z.bytes_max) ? z : null;
      // Schneller Start: `boxkopie_schlange` ({ dateien, bytes }, ohne Höchstwerte) und `boxkopie_grund` (Vertrag 14.1, P51); was nicht stimmt, zeigt die Seite nicht
      const b = g?.boxkopie_schlange;
      const gr = g?.boxkopie_grund;
      this.boxkopien = {
        schlange: b && zahlOk(b.dateien) && zahlOk(b.bytes) ? { dateien: b.dateien, bytes: b.bytes } : null,
        grund: typeof gr === 'string' && TECHNIK.aufraeumen.boxkopien_grund[gr] ? gr : null,
      };
    } catch {
      if (lauf !== this._lauf) return;
      this.kopien = null;
      this.boxkopien = null;
    } finally {
      this._kopienLaeuft = false;
    }
    ctx.neuZeichnen();
    if (this._kopienNochmal && lauf === this._lauf) { this._kopienNochmal = false; this.ladeKopien(); }
  }

  async ladeStaende() {
    const { ctx } = this;
    const lauf = this._lauf;
    try {
      const r = await ladeMitGrenze(ctx.api('tobibox/konfig/export_lesen'), ctx.grenzeMs);
      if (lauf !== this._lauf) return;
      this.staende = { phase: 'bereit', fehlerCode: null, liste: r.staende || [] };
    } catch (e) {
      if (lauf !== this._lauf) return;
      this.staende = { phase: 'fehler', fehlerCode: e?.code || 'unknown_error', liste: [] };
    }
    ctx.neuZeichnen();
  }

  /* ---- Aktionen */
  /* Ja/Nein im Blatt; löst mit true bei „Ja“ auf. */
  bestaetige({ titel, text, ja, gefahr = true }) {
    return new Promise((fertig) => {
      let gewaehlt = false;
      this.ctx.oeffneBlatt({
        titel,
        inhalt: html`<p>${text}</p>`,
        knoepfe: [
          { label: ja, kind: gefahr ? 'danger' : 'primary', fn: () => { gewaehlt = true; } },
          { label: TECHNIK.abbrechen },
        ],
      }).then(() => fertig(gewaehlt));
    });
  }

  /* Führt `fn` aus und meldet Fehler in Worten; `name` sperrt den Knopf, solange es läuft. Gibt true bei Erfolg. */
  async tu(name, fn) {
    if (this.beschaeftigt) return false;
    this.beschaeftigt = name;
    this.ctx.neuZeichnen();
    try { await fn(); return true; } catch (e) {
      this.ctx.meldeFehler(this.ctx.fehlerText(e?.code));
      return false;
    } finally {
      this.beschaeftigt = null;
      this.ctx.neuZeichnen();
    }
  }

  async nachListeAenderung() {
    await this.ladeBasis();
    if (unterseite(this.route) === 'liste' && this.ctx.faehig('konfig_staende')) await this.ladeStaende();
  }

  /* Export ansehen und holen. `stand`: ein früherer Stand (1 ist der jüngste); ohne: der neueste Export. */
  async exportBlatt(stand = null) {
    const { ctx } = this;
    const T = TECHNIK.liste;
    let r;
    const gelesen = await this.tu('export_lesen', async () => { r = await ctx.api('tobibox/konfig/export_lesen', stand ? { stand } : {}); });
    if (!gelesen) return;
    if (!r.vorhanden) { ctx.meldeFehler(T.export_keiner); return; }
    const zeile = fuellen(T.export_zeile, { revision: r.revision ?? '–', zeit: zeitKurz(r.exportiert_am) || '–', zuordnungen: zaehle(TECHNIK.zuordnungen, r.anzahl_zuordnungen ?? 0) });
    const fenster = typeof r.anzahl_fenster === 'number' ? ` ${zaehle(T.staende.fenster, r.anzahl_fenster)}.` : '';
    const ja = await this.bestaetige({
      titel: stand ? fuellen(T.staende.zurueck_titel, { nr: stand }) : T.export_titel,
      text: stand ? `${zeile}${fenster} ${T.staende.zurueck_text}` : `${zeile}${fenster}`,
      ja: stand ? T.staende.zurueck : T.export_ja,
    });
    if (!ja) return;
    const ok = await this.tu('aus_export', async () => {
      await ctx.api('tobibox/konfig/aus_export', { bestaetigt: true, anfrage_id: anfrageId(), ...(stand ? { stand } : {}) });
    });
    if (!ok) return;
    ctx.melde(stand ? fuellen(T.staende.gemacht, { nr: stand }) : T.erledigt);
    await this.nachListeAenderung();
  }

  async neuAusrollen(grund) {
    const { ctx } = this;
    const T = TECHNIK.liste;
    const ja = await this.bestaetige({ titel: T.neu_titel, text: grund === 'leer_neu' ? T.neu_leer : (grund === 'export_neuer' ? T.neu_behalten : T.neu_ausrollen), ja: T.neu_ja });
    if (!ja) return;
    const ok = await this.tu('neu_ausrollen', async () => { await ctx.api('tobibox/liste/neu_ausrollen', { bestaetigt: true, anfrage_id: anfrageId() }); });
    if (!ok) return;
    ctx.melde(T.erledigt);
    await this.nachListeAenderung();
  }

  async einlesen() {
    const { ctx } = this;
    const T = TECHNIK.aufraeumen;
    let r;
    if (await this.tu('einlesen', async () => { r = await ctx.api('tobibox/medien/pruefen'); })) ctx.melde(r?.laeuft_bereits ? T.einlesen_laeuft : T.einlesen_gemacht);
  }

  async coverNeuSuchen() {
    const { ctx } = this;
    const T = TECHNIK.aufraeumen;
    if (!await this.bestaetige({ titel: T.cover_titel, text: T.cover_text, ja: T.cover_ja, gefahr: false })) return;
    if (await this.tu('cover', async () => { await ctx.api('tobibox/cover/neu_suchen'); })) ctx.melde(T.cover_gemacht);
  }

  async hoerkopienNeu() {
    const { ctx } = this;
    const T = TECHNIK.aufraeumen;
    let r; let b;
    const hoer = ctx.faehig('hoerkopie');
    const box = ctx.faehig('boxkopie');
    // derselbe Knopf, derselbe Befehl 45: Hörkopien ohne `kopie`, Box-Kopien mit `kopie: "box"` (nur bei Fähigkeit `boxkopie`; Design 8: kein eigener Knopf)
    const ok = await this.tu('hoerkopien', async () => {
      if (hoer) r = await ctx.api('tobibox/hoerkopie/neu_erzeugen');
      if (box) b = await ctx.api('tobibox/hoerkopie/neu_erzeugen', { kopie: 'box' });
    });
    if (ok) {
      const saetze = [];
      if (hoer) saetze.push(zaehle(T.hoerkopien_gemacht, r?.eingereiht ?? 0));
      if (box) saetze.push(zaehle(T.boxkopien_gemacht, b?.eingereiht ?? 0));
      ctx.melde(saetze.join(' '));
      this.ladeKopien();
    }
  }

  async korbStelleHer(e, serieId = null) {
    const { ctx } = this;
    const T = TECHNIK.korb;
    if (this.beschaeftigt) return;
    this.beschaeftigt = 'korb';
    ctx.neuZeichnen();
    let fehler = null;
    try { await ctx.api('tobibox/papierkorb/restore', { eintrag_id: e.id, ...(serieId ? { serie_id: serieId } : {}) }); } catch (err) { fehler = err || {}; } finally {
      this.beschaeftigt = null;
      ctx.neuZeichnen();
    }
    if (!fehler) { ctx.melde(fuellen(T.wieder_da, { name: e.anzeige })); await this.ladeKorb(); return; }
    if (fehler.code === 'serie_nicht_gefunden' && e.typ === 'folge' && !serieId) { // Serie weg: ein anderes Hörspiel wählen (Vertrag, Nr. 11)
      const serie = await this.waehleSerie();
      if (serie) await this.korbStelleHer(e, serie);
      return;
    }
    ctx.meldeFehler(ctx.fehlerText(fehler.code));
    if (fehler.code === 'eintrag_nicht_gefunden') await this.ladeKorb();
  }

  async waehleSerie() {
    const { ctx } = this;
    const T = TECHNIK.korb;
    let serien = [];
    if (!await this.tu('serien', async () => { serien = ((await ctx.api('tobibox/serien/list', { limit: 200 })).serien || []); })) return null;
    return new Promise((fertig) => {
      let gewaehlt = null;
      ctx.oeffneBlatt({
        titel: T.serie_waehlen,
        inhalt: html`<p>${T.serie_text}</p><div class="tstapel">${serien.map((s) => html`
          <button type="button" class="tzeile" data-serie=${s.id} @click=${() => { gewaehlt = s.id; ctx.schliesseBlatt('knopf'); }}><span class="tz-t"><strong>${s.name}</strong></span></button>`)}</div>`,
        knoepfe: [{ label: TECHNIK.abbrechen }],
      }).then(() => fertig(gewaehlt));
    });
  }

  async korbLetzteStunde() {
    const { ctx } = this;
    const T = TECHNIK.korb;
    if (!await this.bestaetige({ titel: T.letzte_stunde_titel, text: T.letzte_stunde_text, ja: T.letzte_stunde_ja, gefahr: false })) return;
    let r;
    if (!await this.tu('letzte_stunde', async () => { r = await ctx.api('tobibox/papierkorb/restore_letzte_stunde', { bestaetigt: true }); })) return;
    const n = r?.wiederhergestellt ?? 0;
    const uebrig = (r?.uebersprungen || []).length;
    if (n) ctx.melde(zaehle(T.letzte_stunde_gemacht, n));
    else if (!uebrig) ctx.melde(T.letzte_stunde_nichts);
    if (uebrig) ctx.meldeFehler(zaehle(T.uebersprungen, uebrig));
    await this.ladeKorb();
  }

  async korbLeeren() {
    const { ctx } = this;
    const T = TECHNIK.korb;
    const k = this.korb;
    const ja = await this.bestaetige({ titel: T.leeren_titel, text: fuellen(T.leeren_text, { anzahl: zaehle(T.anzahl, k.gesamt), groesse: groesse(k.bytes) }), ja: T.leeren_ja });
    if (!ja) return;
    if (await this.tu('leeren', async () => { await ctx.api('tobibox/papierkorb/empty', { bestaetigt: true }); })) ctx.melde(T.geleert);
    await this.ladeKorb();
  }

  /* ---- Darstellung */
  _panel(bereich, box = null) {
    return html`<div class="alt" data-alt=${bereich}><tobibox-panel eingebettet bereich=${bereich} box=${box ?? nothing} .hass=${this.ctx.hass}></tobibox-panel></div>`;
  }

  _zeile(href, titel, zeile) {
    return html`<a class="tzeile" href=${href}><span class="tz-t"><strong>${titel}</strong><span class="muted">${zeile}</span></span>${ic('chev', 24)}</a>`;
  }

  _warnleisten() {
    const { b } = this;
    const W = TECHNIK.warnband;
    const out = [];
    const k = b.konfig;
    const knoepfe = (t, grund) => html`<div class="btns">
      <button type="button" class="btn" data-aktion="aus_export" ?disabled=${!!this.beschaeftigt} @click=${() => this.exportBlatt()}>${t.aus_export}</button>
      <button type="button" class="btn" data-aktion="neu_ausrollen" ?disabled=${!!this.beschaeftigt} @click=${() => this.neuAusrollen(grund)}>${t.neu}</button></div>`;
    if (k?.zustand === 'leer_neu' || k?.zustand === 'export_neuer') {
      const t = W[k.zustand];
      out.push(html`<div class="note warn" role="alert" data-warnleiste=${k.zustand}><strong>${t.titel}</strong> ${t.text}${knoepfe(t, k.zustand)}</div>`);
    }
    if (k && k.export_ok === false && k.zustand === 'ok') {
      out.push(html`<div class="note warn" role="alert" data-warnleiste="export_fehlt"><strong>${W.export_fehlt.titel}</strong> ${W.export_fehlt.text}</div>`);
    }
    for (const x of b.boxen.filter((y) => y.konfig_stand === 'voraus')) {
      const t = W.box_voraus;
      out.push(html`<div class="note warn" role="alert" data-warnleiste="box_voraus" data-box=${x.box}><strong>${fuellen(t.titel, { box: boxName(x) })}</strong> ${t.text}${knoepfe(t, 'voraus')}</div>`);
    }
    return out;
  }

  _boxZeile(x) {
    const T = TECHNIK.box;
    const wo = x.online === true ? T.online : (x.online === false ? T.offline : T.unbekannt);
    return this._zeile(`#technik-box-${encodeURIComponent(x.box)}`, boxName(x), `${wo} · ${T.stand[x.konfig_stand] || T.stand.unbekannt}`);
  }

  /* Box-Update (Design box-update.md 6): Version, Verfügbares, Zustand in Worten und der Knopf „Aktualisieren“. Ohne die Fähigkeit `update` gibt es die Karte nicht. */
  _updateText(x) {
    const T = TECHNIK.box.update.zustand;
    const u = x.status?.update;
    if (!u) return null;
    if (u.zustand === 'laeuft' || u.zustand === 'testing' || u.zustand === 'zurueck') return T[u.zustand];
    if (u.zustand === 'failed') {
      const grund = typeof u.grund === 'string' && u.grund.trim() ? u.grund.trim() : null;
      if (u.rueckfall === true) return grund ? fuellen(T.failed_zurueck, { version: u.version, grund }) : fuellen(T.failed_zurueck_ohne_grund, { version: u.version });
      return grund ? fuellen(T.failed_vorher, { grund }) : T.failed_vorher_ohne_grund;
    }
    const m = this._updMerk.get(x.box);
    return u.zustand === 'ok' && m?.fertig && m.fertig === (x.update_stand?.version ?? u.version) ? fuellen(T.ok, { version: m.fertig }) : null;
  }

  /* Warum der Knopf grau ist (CU3-11), in einfachen Worten. Beim Laufen steht schon der Zustandstext da. */
  _updateHinweis(x, st, neuer) {
    const H = TECHNIK.box.update.hinweis;
    if (x.online !== true) return H.offline;
    if (!st.verfuegbar) return H.github_unbekannt;
    if (neuer) return null;
    if (st.fehlgeschlagen != null && versionVergleich(st.verfuegbar, st.fehlgeschlagen) !== 1 && (st.version == null || versionVergleich(st.verfuegbar, st.version) === 1)) return fuellen(H.fehlgeschlagen, { version: st.verfuegbar });
    return H.aktuell;
  }

  _updateKarte(x) {
    const T = TECHNIK.box.update;
    const st = x.update_stand || {};
    const u = x.status?.update;
    const version = st.version ? (st.commit ? fuellen(T.version, { version: st.version, commit: st.commit.slice(0, 7) }) : fuellen(T.version_ohne_commit, { version: st.version })) : T.version_unbekannt;
    const verfuegbar = st.verfuegbar ? fuellen(T.verfuegbar, { version: st.verfuegbar }) : T.verfuegbar_unbekannt;
    const hoeher = (a, b) => b == null || versionVergleich(a, b) === 1; // ohne Vergleichswert entscheidet die Box
    const neuer = !!st.verfuegbar && hoeher(st.verfuegbar, st.version) && (st.fehlgeschlagen == null || versionVergleich(st.verfuegbar, st.fehlgeschlagen) === 1);
    const imGang = ['laeuft', 'testing', 'zurueck'].includes(u?.zustand);
    const gesperrt = !!this.beschaeftigt || x.online !== true || !neuer || imGang;
    const text = this._updateText(x);
    const hinweis = gesperrt && !imGang && !this.beschaeftigt ? this._updateHinweis(x, st, neuer) : null;
    const fehl = u?.zustand === 'failed';
    return html`<section class="tkarte" data-karte="update" data-box=${x.box} aria-labelledby="t-update"><h3 id="t-update">${T.titel}</h3>
      <p data-update="version">${version}</p>
      <p class="muted" data-update="verfuegbar">${verfuegbar}</p>
      ${text ? html`<p class=${fehl ? 'note warn' : 'muted'} role="status" data-update="zustand" data-zustand-update=${u?.zustand}>${text}</p>` : nothing}
      ${hinweis ? html`<p class="muted" data-update="hinweis">${hinweis}</p>` : nothing}
      <div class="taktion"><button type="button" class="btn" data-aktion="update" ?disabled=${gesperrt} @click=${() => this.updateAnstossen(x)}>${T.knopf}</button></div></section>`;
  }

  async updateAnstossen(x) {
    const { ctx } = this;
    const ok = await this.tu('update', async () => { await ctx.api('tobibox/box/update', { box: x.box, anfrage_id: anfrageId() }); });
    if (ok) ctx.melde(TECHNIK.box.update.gesendet);
    else await this.ladeBasis(); // die Anzeige war wohl veraltet (GitHub, neuere Version): neu lesen
  }

  _schlangeSatz(z) {
    const gb = (b) => (b / 1e9).toLocaleString('de-DE', { maximumFractionDigits: 1 });
    return fuellen(TECHNIK.aufraeumen.hoerkopien_schlange, { dateien: z.dateien, dateien_max: z.dateien_max, gb: gb(z.bytes), gb_max: gb(z.bytes_max) });
  }

  _boxkopienSatz(z) {
    const gb = (b) => (b / 1e9).toLocaleString('de-DE', { maximumFractionDigits: 1 });
    const T = TECHNIK.aufraeumen;
    return z.dateien === 0 ? T.boxkopien_leer : fuellen(z.dateien === 1 ? T.boxkopien_schlange.eins : T.boxkopien_schlange.mehr, { anzahl: z.dateien, gb: gb(z.bytes) });
  }

  _aufraeumen() {
    const { ctx } = this;
    const T = TECHNIK.aufraeumen;
    const zu = !!this.beschaeftigt;
    const aktion = (name, label, fn) => html`<div class="taktion"><button type="button" class="btn" data-aktion=${name} ?disabled=${zu} @click=${fn}>${label}</button></div>`;
    return html`<section class="tkarte" data-karte="aufraeumen" aria-labelledby="t-aufraeumen"><h3 id="t-aufraeumen">${T.titel}</h3>
      ${aktion('einlesen', T.einlesen, () => this.einlesen())}
      ${ctx.faehig('cover') ? aktion('cover', T.cover, () => this.coverNeuSuchen()) : nothing}
      ${ctx.faehig('hoerkopie') && this.kopien ? html`<p class="muted" data-hoerkopien-schlange>${this._schlangeSatz(this.kopien)}</p>` : nothing}
      ${ctx.faehig('hoerkopie') || ctx.faehig('boxkopie') ? aktion('hoerkopien', ctx.faehig('hoerkopie') ? T.hoerkopien : T.boxkopien, () => this.hoerkopienNeu()) : nothing}
      ${ctx.faehig('boxkopie') && this.boxkopien?.schlange ? html`<p class="muted" data-boxkopien-schlange>${this._boxkopienSatz(this.boxkopien.schlange)}</p>` : nothing}
      ${this.boxkopien?.grund ? html`<p class="muted" data-boxkopien-grund=${this.boxkopien.grund}>${T.boxkopien_grund[this.boxkopien.grund]}</p>` : nothing}
      ${this._panel('aufraeumen')}</section>`;
  }

  _korbZeile(e) {
    const T = TECHNIK.korb;
    const wann = e.geloescht_von?.name
      ? fuellen(T.geloescht_von, { zeit: zeitKurz(e.geloescht_am), name: e.geloescht_von.name })
      : fuellen(T.geloescht, { zeit: zeitKurz(e.geloescht_am) });
    const teile = [T.typ[e.typ] || e.typ, e.serie_name ? fuellen(T.aus, { serie: e.serie_name }) : null, zaehle(T.dateien, e.tracks ?? 0), groesse(e.groesse_bytes), wann].filter(Boolean);
    return html`<button type="button" class="tzeile" data-korb=${e.id} aria-label=${fuellen(T.wiederherstellen, { name: e.anzeige })} ?disabled=${!!this.beschaeftigt} @click=${() => this.korbStelleHer(e)}>
      <span class="tz-t"><strong>${e.anzeige}</strong><span class="muted">${teile.join(' · ')} · ${T.tippen}</span></span>${ic('chev', 24)}</button>`;
  }

  /* Hinweis „Neu im Papierkorb: …“ (AC3): Einträge anderer Benutzer, die seit dem letzten Besuch auf diesem Gerät hineinkamen; nur Administratoren. */
  _korbNeu() {
    const { ctx, korb: k } = this;
    if (!ctx.admin || k.phase !== 'bereit' || this.korbVon === null) return nothing;
    const neu = korbNeueFremde(k.eintraege, ctx.nutzerId, this.korbVon);
    if (!neu.length) return nothing;
    const N = TECHNIK.korb.neu;
    const zeilen = neu.slice(0, 3).map((e) => (e.geloescht_von?.name
      ? fuellen(N.zeile, { name: e.geloescht_von.name, anzeige: e.anzeige, zeit: zeitKurz(e.geloescht_am) })
      : fuellen(N.zeile_ohne_name, { anzeige: e.anzeige, zeit: zeitKurz(e.geloescht_am) })));
    const mehr = neu.length - zeilen.length;
    return html`<div class="note" role="status" data-korb-neu><strong>${N.titel}</strong>
      <ul class="korb-neu">${zeilen.map((z) => html`<li>${z}</li>`)}</ul>
      ${mehr > 0 ? html`<p>${zaehle(N.weitere, mehr)}</p>` : nothing}</div>`;
  }

  _papierkorb() {
    const { ctx, korb: k } = this;
    const T = TECHNIK.korb;
    let inhalt;
    if (k.phase === 'laedt') inhalt = ctx.laedt();
    else if (k.phase === 'fehler') inhalt = ctx.fehlerKarte(k.fehlerCode, () => this.ladeKorb());
    else if (!k.eintraege.length) inhalt = ctx.leer('papierkorb', 'papierkorbLeer', { href: '#bibliothek' });
    else {
      inhalt = html`<p class="muted" data-korb-summe>${fuellen(T.summe, { anzahl: zaehle(T.anzahl, k.gesamt), groesse: groesse(k.bytes) })}</p>
        <div class="tstapel" data-liste="papierkorb">${(this.alleKorb ? k.eintraege : k.eintraege.slice(0, KORB_ZUERST)).map((e) => this._korbZeile(e))}</div>
        ${k.gesamt > KORB_ZUERST ? html`<div class="btns"><button type="button" class="btn" data-korb-alle aria-expanded=${this.alleKorb ? 'true' : 'false'} @click=${() => { this.alleKorb = !this.alleKorb; ctx.neuZeichnen(); }}>${this.alleKorb ? T.weniger : fuellen(T.alle, { anzahl: k.gesamt })}</button></div>` : nothing}
        ${this.alleKorb && k.eintraege.length < k.gesamt ? html`<div class="btns"><button type="button" class="btn" data-mehr @click=${() => this.ladeKorb(k.eintraege.length)}>${T.mehr}</button></div>` : nothing}`;
    }
    const zu = !!this.beschaeftigt;
    return html`<section class="tkarte" data-karte="papierkorb" aria-labelledby="t-korb"><h3 id="t-korb">${T.titel}</h3>
      ${inhalt}
      <div class="btns tknoepfe"><button type="button" class="btn" data-aktion="letzte_stunde" ?disabled=${zu} @click=${() => this.korbLetzteStunde()}>${T.letzte_stunde}</button>
        <button type="button" class="btn danger" data-aktion="leeren" ?disabled=${zu || !k.gesamt} @click=${() => this.korbLeeren()}>${T.leeren}</button></div>
      </section>`;
  }

  _staende() {
    const { ctx, staende: s } = this;
    const T = TECHNIK.liste.staende;
    let inhalt;
    if (s.phase === 'laedt') inhalt = ctx.laedt();
    else if (s.phase === 'fehler') inhalt = ctx.fehlerKarte(s.fehlerCode, () => this.ladeStaende());
    else if (!s.liste.length) inhalt = html`<p class="muted">${T.leer}</p>`;
    else {
      inhalt = html`<div class="tstapel" data-liste="staende">${s.liste.map((x) => {
        const zuo = zaehle(TECHNIK.zuordnungen, x.anzahl_zuordnungen ?? 0);
        const zeit = zeitKurz(x.exportiert_am);
        const text = zeit ? fuellen(T.zeile, { nr: x.stand, zeit, zuordnungen: zuo }) : fuellen(T.zeile_ohne_zeit, { nr: x.stand, zuordnungen: zuo });
        return html`<button type="button" class="tzeile" data-stand=${x.stand} aria-label=${fuellen(T.blatt, { nr: x.stand })} ?disabled=${!!this.beschaeftigt} @click=${() => this.exportBlatt(x.stand)}>
          <span class="tz-t"><strong>${text}</strong></span>${ic('chev', 24)}</button>`;
      })}</div>`;
    }
    return html`<section class="tkarte" data-karte="staende" aria-labelledby="t-staende"><h3 id="t-staende">${T.titel}</h3>${inhalt}</section>`;
  }

  render(route) {
    const { ctx, b } = this;
    const sub = this._sub(route);
    const boxId = sub === 'box' ? decodeURIComponent(route.id) : null;
    const box = sub === 'box' ? b.boxen.find((x) => x.box === boxId) : null;
    const titel = sub === 'box' ? (box ? boxName(box) : SEITE.seiten.technik_box) : (sub ? this._zeilenText(sub).titel : TECHNIK.titel);
    const kopf = html`${sub ? html`<a class="back" href="#technik">${SEITE.zurueck.technik}</a>` : nothing}<h2>${titel}</h2>`;
    const baender = this._warnleisten();
    if (!sub) {
      return html`${kopf}${baender}<div class="tstapel" data-technik="liste">${this._unterseiten().map((u) => this._zeile(`#technik-${u}`, this._zeilenText(u).titel, this._zeilenText(u).zeile))}</div>`;
    }
    if ((sub === 'boxen' || sub === 'box') && b.phase !== 'bereit') {
      return html`${kopf}${b.phase === 'fehler' ? ctx.fehlerKarte(b.fehlerCode, () => this.ladeBasis()) : ctx.laedt()}`;
    }
    switch (sub) {
      case 'boxen':
        return html`${kopf}${baender}${b.boxen.length ? html`<div class="tstapel" data-technik="boxen">${b.boxen.map((x) => this._boxZeile(x))}</div>` : ctx.leer('keine_box', 'keineBox', { aktion: () => this.ladeBasis() })}
          ${b.boxen.length ? html`<h3 class="th">${TECHNIK.box.alle}</h3>${this._panel('boxen')}` : nothing}`;
      case 'box':
        if (!box) return html`${kopf}${baender}<div class="note warn" role="status" data-zustand="unbekannte-box">${TECHNIK.box.unbekannte_box}</div>`;
        return html`${kopf}${baender}${ctx.faehig('update') ? this._updateKarte(box) : nothing}${this._panel('boxen', box.box)}
          ${ctx.faehig('gehoert') ? this.verlauf.render() : nothing}
          <div class="tstapel">${this._zeile('#technik-tobies', TECHNIK.box.lernmodus.titel, TECHNIK.box.lernmodus.zeile)}</div>`;
      case 'speicher':
        return html`${kopf}${baender}${this._korbNeu()}${this._aufraeumen()}${ctx.faehig('gehoert') ? this.hoerdaten.render() : nothing}${this._papierkorb()}
          <section class="tkarte" data-karte="eingang" aria-labelledby="t-eingang"><h3 id="t-eingang">${TECHNIK.eingang}</h3>${this._panel('eingang')}</section>`;
      case 'online':
        return html`${kopf}${baender}${this.online.render()}`;
      case 'liste':
        return html`${kopf}${baender}${this._panel('liste')}${ctx.faehig('konfig_staende') ? this._staende() : nothing}`;
      default:
        return html`${kopf}${baender}${this._panel(sub)}`;
    }
  }
}

export const erzeuge = (ctx) => new TechnikSeite(ctx);

export const stil = () => css`
  ${onlineStil()}
  .tstapel { display: grid; gap: 8px; margin: 8px 0 16px; }
  .tzeile { display: flex; align-items: center; justify-content: space-between; gap: 12px; width: 100%; min-height: 64px; padding: 8px 12px 8px 16px;
    border: 1px solid var(--line); border-radius: var(--r-card); background: var(--card); color: var(--text); text-align: left; text-decoration: none; }
  .tzeile:disabled { opacity: .6; }
  .tzeile svg { flex: none; fill: var(--text2); }
  .tz-t { display: grid; gap: 2px; min-width: 0; overflow-wrap: anywhere; }
  .tz-t strong { font-weight: 500; }
  .tkarte { margin: 16px 0; }
  .tkarte h3, .th { font-size: 17px; font-weight: 500; margin: 16px 0 6px; }
  .tkarte > .muted { margin: 4px 0 8px; }
  .taktion { margin: 8px 0 12px; }
  .taktion .muted { margin: 4px 0 0; }
  .tknoepfe { margin: 12px 0 8px; }
  .alt { margin: 12px 0; }
  .korb-neu { margin: 4px 0; padding-left: 20px; }
  .korb-neu li { margin: 2px 0; }

  /* Stufe B: Karten „Verlauf“ und „Hördaten“ (seiten/technik_gehoert.js) */
  .tv { --chart1: var(--primary-ink); --grid: var(--divider); }
  .tv-wahl { margin: 4px 0 12px; }
  .tv-h { font-size: 15px; font-weight: 500; margin: 16px 0 4px; }
  .tv-diagramm { margin: 4px 0; }
  .tv-legende { margin: 0 0 4px; }
  svg.tv-bild { display: block; width: 100%; max-width: 640px; height: auto; fill: var(--text2); overflow: visible; }
  .tv-bild text { font-family: inherit; fill: var(--text2); font-size: 11px; }
  .tv-bild .tv-ay { font-size: 10px; }
  .tv-bild .tv-gitter { stroke: var(--grid); stroke-width: 1; }
  .tv-bild .tv-linie { fill: none; stroke: var(--chart1); stroke-width: 2; stroke-linejoin: round; stroke-linecap: round; }
  .tv-bild .tv-laden { fill: var(--primary-soft); }
  .tv-tw { overflow-x: auto; max-width: 100%; }
  .tv-tabelle { width: 100%; border-collapse: collapse; font-variant-numeric: tabular-nums; }
  .tv-tabelle th, .tv-tabelle td { padding: 8px 8px 8px 0; text-align: left; font-weight: 400; border-top: 1px solid var(--divider); vertical-align: top; }
  .tv-tabelle thead th { font-size: 13px; font-weight: 500; color: var(--text2); border-top: 0; padding-top: 4px; padding-bottom: 4px; }
  .tv-tabelle .tv-z { text-align: right; padding-right: 0; padding-left: 8px; }
  .tv-tabelle tbody tr:first-child th, .tv-tabelle tbody tr:first-child td { border-top: 0; }
  .tv-details > summary { display: flex; align-items: center; min-height: 44px; font-weight: 500; color: var(--primary-ink); cursor: pointer; border-radius: 8px; }
  .tv-details > summary:focus-visible { outline: 3px solid var(--focus); outline-offset: -3px; }
  .tv-feld { display: grid; gap: 6px; margin: 8px 0; }
  .tv-feld label { font-size: 14px; color: var(--text2); }
  .tv-feld input[type="text"] { min-height: 48px; border-radius: 12px; border: 1px solid var(--line); background: var(--card); color: var(--text); padding: 0 14px; width: 100%; }
  .tv-feld .auswahl { width: 100%; }
`;
