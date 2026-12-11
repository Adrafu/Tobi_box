/* Seite „Serie“ (Design 5.3, 5.9 Menüs, 10 Rechte; Paket A8): Kopf, Folgenliste, Einzeltitel, Menüs, „Das ist richtig“.
 *
 * Route `#serie-<id>`. Daten: `serie/get` (Kurzform der Serie, `folgen` mit `tobies`, `zuordnungen`, `stand`). Jede Änderung sendet
 * den `stand` mit und lädt danach frisch (`stand_veraltet` → Meldung und neu laden). Rechte (Design 10): Name ändern, Art ändern,
 * Verschieben, Papierkorb (mit Rückfrage, nennt die Tobies) und „Das ist richtig“ sind Alltag; „Reihenfolge ändern“
 * (`folgen/order`) und „Mit anderem zusammenführen …“ (`serien/zusammenfuehren`) gibt es nur für Administratoren und sind für
 * andere nicht da (nicht nur gesperrt).
 *
 * Online-Suche (OS4, seiten/online.js; Fähigkeit `online_suche`): „Online suchen“ im Menü des Eintrags und der Folge, die Zeile „Aus der Online-Suche übernommen“ im Kopf (für alle) mit „Zurücknehmen“
 * (Administratoren), Vorschläge in der Karte „bitte ansehen“ (Administratoren), „ab 3“ und die Beschreibung auf Tipp in der Folgenzeile (für alle; der volle Text über Befehl 64).
 *
 * Stufe B (B4, Fähigkeit `favoriten`): der Stern-Knopf im Kopf (`aria-pressed`), „Zu Favoriten“ / „Aus Favoriten“ im Menü der Folge und kleine Sterne in den Zeilen.
 *
 * „Gespielt von“ mit Chips, „+ Tobie“ und „Einem Tobie geben …“ (Karte und „⋯“ der Folge) kommen aus seiten/tobies.js (A9).
 * „Cover ändern“ (A8f, Design 5.5) steht in seiten/cover.js. „Reinhören / Hier weiterhören“, der Abspielknopf der Folgenzeilen und die Abspiel-Anzeige
 * (A8b, A7c, A8m) rufen den Player (`ctx.spieler`, player.js). Kapitel (A8d): der Abschnitt „Kapitel“ statt der Folgenliste nur bei einem Hörbuch aus **einer** Folge mit Kapiteln (AM12), Zeilen ganz antippbar (AM11, AM13); die Karte „Die Hörprobe wird vorbereitet“. Noch nicht hier: „Anders einsortieren“ (A-3), Playlists (Stufe C), Cover-Flug (A6m/A8m). Schnittstelle zur App: bausteine.js.
 */
import { html, nothing, css, repeat, ic, cover, coverKlasse, coverGrossUrl, ladeMitGrenze, untertitel, uhr, norm, eq, abspiel, laeuftAn, zaehle, sternKlein, altersKnoepfe } from '../bausteine.js';
import { SERIE, ZEILE, GRUENDE, TOBIE, SEITE, PLAYER, KAPITEL, STERN, ONLINE, ALTER, AUSWAHL, fuellen } from '../texte.js';
import { knopfText, globalPos, kapitelVon, kapitelIndex, kapitelZeilen, kapitelAb, kapitelZustandText, kapitelAria } from '../player.js';
import { animiere, kannAnimieren, reduziert } from '../bewegung.js';
import { MIB } from './upload.js'; // 1 MB = 1 048 576 Byte überall (R11-8): wie `groesse_mb` in bibliothek.py und die Anzeige beim Hochladen
import { coverBlatt, coverFehlerText, coverStil } from './cover.js';
import { gespieltVonKarte, folgenChips, gebenLink } from './tobies.js';
import { dateienInEintrag, andersEinsortieren, kannAnders } from './hinzufuegen.js';
import { gruendeSaetze, eintragFuerSerie, daraus as eingangDaraus } from '../eingang.js';
import { onlineBlatt, zuruecknehmenBlatt, hinweisZeile, vorschlagZeilen, vorschlaege as onlineVorschlaege, darfSuchen, blattStil } from './online.js';

export const SICHTBAR = 20; // Folgen, die zuerst gezeigt werden; ab mehr als 20 gibt es das Suchfeld (Design 5.3)
const MERKEN = 20; // AM19: so viele zuletzt geöffnete Serien merkt sich die Seite (nur im Speicher)
const WAHL_GROESSE = 30; // Päckchen der Zielwahl
const alterOk = (a) => Number.isInteger(a) && a >= 0 && a <= 18; // Alter nur als ganze Zahl 0 bis 18 anzeigen
const ARTEN = ['hoerspiel', 'hoerbuch', 'musik', 'geschichte'];
const ENDE_FEHLER = ['stand_veraltet', 'serie_nicht_gefunden', 'folge_nicht_gefunden', 'vorschlag_nicht_gefunden', 'aenderung_nicht_gefunden']; // Blatt schließen, neu laden (`vorschlag_nicht_gefunden`: Online-Suche, OS4)

/* ------------------------------------------------------------------ reine Funktionen */

const tName = (t) => t?.name || TOBIE.ohne_name;

/* Tobies ohne Doppelte (nach Kennung). */
function einmalig(tobies) {
  const aus = [];
  const gesehen = new Set();
  for (const t of tobies) {
    if (!t || gesehen.has(t.uid)) continue;
    gesehen.add(t.uid);
    aus.push(t);
  }
  return aus;
}

/* Tobies, die auf die ganze Serie oder auf eine ihrer Folgen zeigen (Rückfrage beim Löschen, Vertrag 24). */
export function tobiesDerSerie(s) {
  return einmalig([...(s?.zuordnungen || []), ...(s?.folgen || []).flatMap((f) => f.tobies || [])]);
}

/* Satz mit Zahl und Namen aus einem Paar { eins, mehr }; `werte` ergänzt weitere Platzhalter. Leere Liste: ''. */
export function tobiesSatz(paar, tobies, werte = {}) {
  if (!tobies.length) return '';
  return fuellen(tobies.length === 1 ? paar.eins : paar.mehr, { ...werte, anzahl: tobies.length, namen: tobies.map(tName).join(', ') });
}

/* Gründe für „Bitte kurz ansehen“ (Design 7.3, GRUENDE): ohne Doppelte, unbekannte Codes fallen weg; ohne Text der Rückfall (eingang.js). */
export function gruendeTexte(s) {
  return gruendeSaetze([...(s?.pruefen_gruende || []), ...(s?.folgen || []).flatMap((f) => f.pruefen_gruende || [])]);
}

export const brauchtPruefung = (s) => !!(s?.pruefen || (s?.folgen || []).some((f) => f.pruefen));

/* Dauer und Kapitelzahl einer Folge getrennt (die Spalten am Computer brauchen beides einzeln). */
export function folgenMetaTeile(x) {
  const dauer = typeof x.dauer_s === 'number' && x.dauer_s > 0 ? uhr(x.dauer_s) : '';
  const kap = Array.isArray(x.kapitel) && x.kapitel.length ? x.kapitel.length : (x.art === 'ordner' && x.tracks > 1 ? x.tracks : 0);
  const b = Number(x.groesse_bytes);
  const groesse = Number.isFinite(b) && b > 0 ? fuellen(SERIE.groesse, { mb: Math.max(1, Math.round(b / MIB)).toLocaleString('de-DE') }) : '';
  return { dauer, kapitel: kap ? fuellen(SERIE.kapitel, { anzahl: kap }) : '', groesse };
}

/* Zeile unter dem Titel einer Folge: „2:19“, bei Ordner-Folgen „· 14 Kapitel“, dazu „· 85 MB“ (B-068); fehlt alles, nichts (Daten kommen erst später). */
export function folgenMeta(x) {
  const t = folgenMetaTeile(x);
  return [t.dauer, t.kapitel, t.groesse].filter(Boolean).join(' · ');
}

/* A8d, AM12: Der Abschnitt „Kapitel“ ersetzt die Folgenliste nur bei einem Hörbuch aus **einer** Folge mit Kapiteln. Mehrere Folgen: Kapitel nur im Player. */
export const hatKapitelAbschnitt = (s) => s?.art === 'hoerbuch' && (s.folgen || []).length === 1 && kapitelVon(s.folgen[0]).length > 0;

const anfang = (name) => String(name ?? '').trim().charAt(0).toUpperCase() || '?';

/* ------------------------------------------------------------------ Seite */

class SerieSeite {
  constructor(ctx) {
    this.ctx = ctx;
    this.id = null;
    this.z = { phase: 'laedt', fehlerCode: null, serie: null };
    this.sterm = '';
    this.gezeigt = SICHTBAR;
    this.ordnen = false;
    this._lauf = 0;
    this._kette = Promise.resolve(); // Reihenfolge: Änderungen laufen nacheinander (jede mit dem neuesten `stand`)
    this._busy = false;
    this._fokus = null;
    this._speicher = new Map(); // AM19: die zuletzt geöffneten Serien (id → Antwort von serie/get), nur im Speicher der Seite
    this._beschr = new Map(); // Folgenname → { offen, laedt, text }: aufgeklappte Beschreibungen (OS4)
    this._ziele = {}; // Serien-ID → { id, name, stand }: Ziele von Vorschlägen zum Zusammenführen (OS4, nur Administratoren)
  }

  /* AM19: Antwort merken (die zuletzt benutzte steht hinten); höchstens `MERKEN` Serien. */
  _merke(id, serie) {
    if (!id) return;
    this._speicher.delete(id);
    if (serie) this._speicher.set(id, serie);
    while (this._speicher.size > MERKEN) this._speicher.delete(this._speicher.keys().next().value);
  }

  betreten(route) {
    const id = route?.id ?? null;
    if (id !== this.id) {
      this._merke(this.id, this.z.phase === 'bereit' ? this.z.serie : null); // die Serie, die man gerade verlassen hat
      this.id = id;
      const gemerkt = this._speicher.get(id); // AM19: schon einmal geöffnet: sofort zeigen, still auffrischen
      this.z = gemerkt ? { phase: 'bereit', fehlerCode: null, serie: gemerkt } : { phase: 'laedt', fehlerCode: null, serie: null };
      this.sterm = '';
      this.gezeigt = SICHTBAR;
      this.ordnen = false;
      this._kette = Promise.resolve();
      this._beschr = new Map();
      this._ziele = {};
    }
    this._favAbmelden?.();
    this._favAbmelden = this.ctx.faehig('favoriten')
      ? this.ctx.ereignis?.((ev) => { if (ev?.thema === 'favoriten' && ev.art === 'geaendert' && ev.daten?.serie_id === this.id && !this._favBusy) this.laden(true); }) ?? null
      : null; // ein Stern in einem anderen Fenster oder von einer anderen Person: die Seite lädt still neu
    this.laden(this.z.phase === 'bereit'); // schon Daten da: still auffrischen
  }

  neuLaden() { return this.laden(true); }

  /* Hat die Seite noch nichts zu zeigen? Dann lässt die App die vorige Seite kurz stehen, statt Platzhalter aufblitzen zu lassen. */
  laedt(route) { return route?.id !== this.id || this.z.phase === 'laedt'; }

  verlassen() { this._lauf += 1; this.ordnen = false; this._favAbmelden?.(); this._favAbmelden = null; if (this.z.phase === 'bereit') this._merke(this.id, this.z.serie); }

  /* ---- Daten */
  async laden(still = false) {
    const lauf = ++this._lauf;
    const id = this.id;
    if (!still || this.z.phase !== 'bereit') this.z = { ...this.z, phase: 'laedt', fehlerCode: null };
    this.ctx.neuZeichnen();
    try {
      const r = await ladeMitGrenze(this.ctx.serieVorgeladen?.(id) ?? this.ctx.api('tobibox/serie/get', { serie_id: id }), this.ctx.grenzeMs); // AM19: schon beim Antippen geholt?
      if (lauf !== this._lauf) return;
      this.ctx.covers.merke([r]);
      const warPruefen = brauchtPruefung(this.z.serie);
      this.z = { phase: 'bereit', fehlerCode: null, serie: r };
      this._merke(id, r); // der frische Stand ersetzt den gemerkten
      if (warPruefen && !brauchtPruefung(r)) this.ctx.eingangNeuLaden?.(); // Band in der Bibliothek: Umbenennen und „Art ändern“ löschen das Kennzeichen auch
      this._ladeZiele(r);
    } catch (err) {
      if (lauf !== this._lauf) return;
      const code = err?.code || 'unknown_error';
      if (code === 'serie_nicht_gefunden') this._speicher.delete(id);
      this.z = code === 'serie_nicht_gefunden' ? { phase: 'weg', fehlerCode: code, serie: null } : { ...this.z, phase: 'fehler', fehlerCode: code };
    }
    this.ctx.neuZeichnen();
  }

  /* Fehler einer Änderung: Meldung; bei „veraltet“ und „gibt es nicht mehr“ neu laden und das Blatt schließen ('zu'),
   * sonst bleibt das Blatt offen ('offen'), damit man es noch einmal versuchen kann. */
  _fehler(err) {
    const code = err?.code || 'unknown_error';
    this.ctx.meldeFehler(this.ctx.fehlerText(code));
    if (ENDE_FEHLER.includes(code)) { this.laden(true); return 'zu'; }
    return 'offen';
  }

  /* ---- Blätter */
  /* Öffnet ein Blatt; nach dem Schließen (nicht beim Ersetzen durch das nächste Blatt, nicht bei Seitenwechsel) geht der Fokus
   * zurück zum Auslöser, oder zur Überschrift, wenn es ihn nicht mehr gibt (zum Beispiel nach dem Löschen einer Folge). */
  _blatt(opts, ausloeser) {
    const p = this.ctx.oeffneBlatt(opts);
    p.then((grund) => { if (grund !== 'ersetzt' && grund !== 'route') this._fokusZurueck(ausloeser); });
    return p;
  }

  _fokusZurueck(el) {
    setTimeout(() => {
      const ziel = el && el.isConnected ? el : this.ctx.wurzel?.querySelector('main h2');
      ziel?.focus?.({ preventScroll: true });
    }, 0);
  }

  /* Rückfrage mit Sätzen und zwei Knöpfen; `fn` liefert `false`, wenn das Blatt offen bleiben soll. */
  _frage({ titel, saetze, knopf, gefahr = false, fn }, ausloeser) {
    return this._blatt({
      titel,
      rolle: 'alertdialog',
      inhalt: html`${saetze.filter(Boolean).map((t) => html`<p>${t}</p>`)}`,
      knoepfe: [{ label: SERIE.abbrechen }, { label: knopf, kind: gefahr ? 'danger solid' : 'primary', fn }],
    }, ausloeser);
  }

  /* Blatt mit einem Namensfeld. `speichern(wert)` wirft { code } bei Fehlern. */
  _nameBlatt({ wert, max, ausloeser, speichern }) {
    let eingabe = wert;
    let fehler = '';
    let laeuft = false;
    const ok = async () => {
      if (laeuft) return false;
      const v = eingabe.trim();
      if (!v) { fehler = SERIE.name.leer; this.ctx.neuZeichnen(); return false; }
      if (v === wert.trim()) return undefined; // nichts geändert: einfach schließen
      laeuft = true;
      try {
        await speichern(v);
        this.ctx.melde(SERIE.name.gespeichert);
        return undefined;
      } catch (err) {
        if (err?.code === 'name_ungueltig') { fehler = this.ctx.fehlerText('name_ungueltig'); this.ctx.neuZeichnen(); return false; }
        return this._fehler(err) === 'zu' ? undefined : false;
      } finally { laeuft = false; }
    };
    const inhalt = () => html`<div class="se-feld"><label for="se-name">${SERIE.name.label}</label>
      <input id="se-name" type="text" maxlength=${max} autocomplete="off" autofocus .value=${eingabe} aria-invalid=${fehler ? 'true' : 'false'} aria-describedby=${fehler ? 'se-name-f' : nothing}
        @input=${(e) => { eingabe = e.target.value; if (fehler) { fehler = ''; this.ctx.neuZeichnen(); } }}
        @keydown=${async (e) => { if (e.key !== 'Enter') return; e.preventDefault(); if ((await ok()) !== false) this.ctx.schliesseBlatt('knopf'); }}>
      ${fehler ? html`<p class="se-fehl" id="se-name-f" role="alert">${fehler}</p>` : nothing}</div>`;
    return this._blatt({ titel: SERIE.name.titel, inhalt, knoepfe: [{ label: SERIE.abbrechen }, { label: SERIE.name.speichern, kind: 'primary', fn: ok }] }, ausloeser);
  }

  /* Zielwahl (Verschieben, Zusammenführen): Suchfeld und Liste der Einträge aus `serien/list`, Päckchen von 30.
   * `nurNormal`: nur normale Serien (Zusammenführen, Vertrag 27). Ausgeschlossen sind immer diese Serie, Einzeltitel (Vertrag 14.4)
   * (Vertrag 26). */
  _waehle({ titel, nurNormal = false, ausloeser, onWahl }) {
    const P = { term: '', phase: 'laedt', fehlerCode: null, eintraege: [], weitere: false, ladeMehr: false };
    const eigene = this.z.serie.id;
    const neu = this.ctx.faehig('bibliothek');
    let lauf = 0;
    let timer = null;
    const passt = (s) => s.id !== eigene && !s.einzeln && (!nurNormal || s.typ === 'normal')
      && (neu || !P.term.trim() || norm(s.name).includes(norm(P.term.trim())));
    const hole = async (offset = 0) => {
      const mein = ++lauf;
      const text = P.term.trim();
      if (offset === 0) { P.phase = 'laedt'; P.fehlerCode = null; } else P.ladeMehr = true;
      this.ctx.neuZeichnen();
      try {
        const felder = neu ? { sortierung: 'name', filter: ['sammlung'], limit: WAHL_GROESSE, offset, ...(text.length >= 2 ? { text } : {}) } : {};
        const r = await ladeMitGrenze(this.ctx.api('tobibox/serien/list', felder), this.ctx.grenzeMs);
        if (mein !== lauf) return;
        this.ctx.covers.merke(r.serien);
        const dazu = (r.serien || []).filter(passt);
        const schon = new Set(P.eintraege.map((x) => x.id));
        P.eintraege = offset === 0 ? dazu : [...P.eintraege, ...dazu.filter((x) => !schon.has(x.id))];
        P.weitere = !!r.weitere;
        P.phase = 'bereit';
      } catch (err) {
        if (mein !== lauf) return;
        if (offset === 0) { P.phase = 'fehler'; P.fehlerCode = err?.code || 'unknown_error'; } else this.ctx.meldeFehler(this.ctx.fehlerText(err?.code || 'unknown_error'));
      }
      P.ladeMehr = false;
      this.ctx.neuZeichnen();
    };
    const zeile = (x) => html`<button type="button" class="se-wrow" data-wahl=${x.id} aria-label=${fuellen(SERIE.wahl.wahlname, { name: x.name })} @click=${() => onWahl(x)}>
      ${cover(x, 'sm')}<span class="grow"><span class="nm">${x.name}</span><span class="muted">${untertitel(x, { dauer: false })}</span></span>
      <span class="se-chev" aria-hidden="true">${ic('chev', 24)}</span></button>`;
    const inhalt = () => html`<label class="sr" for="se-wahl-s">${SERIE.wahl.suchen}</label>
      <input id="se-wahl-s" class="se-sfeld" type="search" autocomplete="off" placeholder=${SERIE.wahl.platzhalter} .value=${P.term}
        @input=${(e) => { P.term = e.target.value; clearTimeout(timer); timer = setTimeout(() => hole(0), 250); }}>
      ${P.phase === 'laedt' ? html`<p class="muted se-wlaedt" role="status">${SEITE.laedt}</p>`
        : P.phase === 'fehler' ? this.ctx.fehlerKarte(P.fehlerCode, () => hole(0))
          : P.eintraege.length ? html`<div class="se-wahl" data-wahl-liste>${P.eintraege.map(zeile)}</div>
            ${P.weitere ? html`<div class="btns se-mehr"><button type="button" class="btn" data-wahl-mehr ?disabled=${P.ladeMehr} @click=${() => hole(P.eintraege.length)}>${fuellen(SERIE.mehr_laden, { anzahl: WAHL_GROESSE })}</button></div>` : nothing}`
            : html`<p class="muted se-wleer" data-wahl-leer>${SERIE.wahl.nichts}</p>`}`;
    hole(0);
    return this._blatt({ titel, inhalt, knoepfe: [{ label: SERIE.abbrechen }] }, ausloeser).then((g) => { clearTimeout(timer); lauf += 1; return g; });
  }

  /* ---- Stern (Stufe B, Design 7): Knopf im Kopf, Punkt „Zu Favoriten“ / „Aus Favoriten“ im Menü der Folge. `folge`: Name der Folge oder null für die Serie. */
  async sternSetzen(an, folge = null, titel = null) {
    const s = this.z.serie;
    if (!s || this._favBusy) return;
    this._favBusy = true;
    try {
      const r = await this.ctx.api('tobibox/favorit/set', { serie_id: s.id, ...(folge ? { folge } : {}), an });
      const jetzt = r?.an ?? an;
      const neu = folge
        ? { ...s, folgen: s.folgen.map((f) => (f.name === folge ? { ...f, favorit: jetzt } : f)) }
        : { ...s, favorit: jetzt };
      this.z = { ...this.z, serie: neu };
      this._merke(this.id, neu);
      this.ctx.melde(fuellen(jetzt ? STERN.gesetzt : STERN.genommen, { titel: titel ?? s.name }));
    } catch (err) {
      const code = err?.code || 'unknown_error';
      this.ctx.meldeFehler(this.ctx.fehlerText(code));
      if (ENDE_FEHLER.includes(code)) this.laden(true);
    } finally { this._favBusy = false; }
    this.ctx.neuZeichnen();
  }

  /* Stern-Knopf der Serie: `aria-pressed`, das Wort „Favorit“ steht im Namen; am Computer steht der Text daneben. */
  _sternKnopf(s, { text = false } = {}) {
    if (!this.ctx.faehig('favoriten')) return nothing;
    const an = s.favorit === true;
    return html`<button type="button" class=${text ? 'btn se-stern' : 'iconbtn se-stern'} data-stern aria-pressed=${an ? 'true' : 'false'} aria-label=${fuellen(STERN.knopf, { titel: s.name })}
      @click=${() => this.sternSetzen(!an)}>${ic(an ? 'star' : 'star_border', 24)}${text ? STERN.sichtbar : nothing}</button>`;
  }

  /* ---- Menü des Eintrags („⋯“ oben rechts) */
  serieMenue(ausloeser) {
    const s = this.z.serie;
    const admin = this.ctx.admin;
    const art = this.ctx.faehig('bibliothek');
    const punkte = [
      { id: 'name', label: SERIE.menue.name, fn: () => this.serieUmbenennen(ausloeser) },
      ...(this.ctx.faehig('cover') ? [{ id: 'cover', label: SERIE.menue.cover, fn: () => this.coverAendern(ausloeser) }] : []),
      ...(darfSuchen(this.ctx, s) ? [{ id: 'online', label: ONLINE.menue.suchen, fn: () => this.onlineSuchen(ausloeser, s.einzeln === true && (s.folgen || []).length === 1 ? s.folgen[0] : null) }] : []), // Einzeltitel (`einzeln`, auch Hörbuch mit Kapiteln): Suche für die eine Folge, damit auch Beschreibung, Alter und Nummer angeboten werden
      ...(this.ctx.faehig('einsortier_wunsch') && s.typ === 'normal' && !s.einzeln ? [{ id: 'dateien', label: SERIE.menue.dateien, fn: () => dateienInEintrag(this.ctx, s) }] : []), // A11a: gleich die Vorschau „Zu Vorhandenem“
      ...(art ? [{ id: 'art', label: SERIE.menue.art, fn: () => this.artAendern(ausloeser) }] : []),
      ...(this.ctx.faehig('alter') ? [{ id: 'alter', label: ALTER.menue, fn: () => this.alterAendern(ausloeser) }] : []), // Altersfilter: Recht alltag wie „Art ändern“
      ...(this._auswahlMoeglich(s) ? [{ id: 'auf_boxen', label: this._haekchenLabel(s), pressed: s.auf_boxen === true, fn: () => this.aufBoxenSetzen(s.auf_boxen !== true) }] : []), // Auswahl je Box: Häkchen, Recht alltag
      ...(admin && !s.einzeln && s.folgen.length > 1 ? [{ id: 'reihenfolge', label: SERIE.menue.reihenfolge, fn: () => this.reihenfolgeStart(ausloeser) }] : []),
      ...(admin && s.typ === 'normal' && this.ctx.faehig('korrektur') ? [{ id: 'zusammen', label: SERIE.menue.zusammen, fn: () => this.zusammenfuehren(ausloeser) }] : []),
      ...(admin && this.ctx.faehig('hoerkopie') && (s.folgen || []).some((f) => f.hoerkopie?.zustand === 'fehler') ? [{ id: 'hoerkopie', label: SERIE.menue.hoerkopie, fn: () => this.hoerkopieNeu() }] : []),
    ];
    this._menue(s.name, punkte, this._papierkorbPunkt(ausloeser), ausloeser);
  }

  /* Menü einer Folge („⋯“ in der Zeile): Name ändern, In anderes verschieben …, abgesetzt Papierkorb … */
  folgeMenue(x, ausloeser) {
    const titel = x.anzeige || x.name;
    this._menue(titel, [
      { id: 'geben', label: TOBIE.einem_tobie_geben, fn: () => this.ctx.navigiere(gebenLink(this.z.serie.id, x.name)) },
      ...(this.ctx.faehig('favoriten') ? [{ id: 'favorit', label: x.favorit === true ? STERN.menue_aus : STERN.menue_an, fn: () => { this.ctx.schliesseBlatt('knopf'); this.sternSetzen(x.favorit !== true, x.name, titel); } }] : []),
      { id: 'name', label: SERIE.menue.name, fn: () => this.folgeUmbenennen(x, ausloeser) },
      ...(darfSuchen(this.ctx, this.z.serie) ? [{ id: 'online', label: ONLINE.menue.suchen, fn: () => this.onlineSuchen(ausloeser, x) }] : []),
      ...(this.ctx.faehig('korrektur') ? [{ id: 'verschieben', label: SERIE.menue.verschieben, fn: () => this.folgeVerschieben(x, ausloeser) }] : []),
    ], { id: 'papierkorb', label: SERIE.menue.folge_papierkorb, fn: () => this.folgeLoeschen(x, ausloeser) }, ausloeser);
  }

  /* „In den Papierkorb …“ des Eintrags; ohne die Fähigkeit `serie_loeschen` gibt es den Punkt nicht (wie im alten Panel). */
  _papierkorbPunkt(ausloeser) {
    return this.ctx.faehig('serie_loeschen') ? { id: 'papierkorb', label: SERIE.menue.papierkorb, fn: () => this.serieLoeschen(ausloeser) } : null;
  }

  _menue(titel, punkte, abgesetzt, ausloeser, davor = nothing) {
    const knopf = (p, extra = '') => html`<button type="button" class=${`btn ${extra}`.trim()} data-menue=${p.id} aria-pressed=${p.pressed === undefined ? nothing : (p.pressed ? 'true' : 'false')} @click=${() => p.fn()}>${p.label}</button>`;
    return this._blatt({
      titel,
      inhalt: html`${davor}<div class="se-stack">${punkte.map((p) => knopf(p))}</div>
        ${abgesetzt ? html`<div class="se-apart">${knopf(abgesetzt, 'link danger')}</div>` : nothing}`,
      knoepfe: [{ label: SERIE.schliessen }],
    }, ausloeser);
  }

  /* „Hörkopie neu erzeugen“ (Befehl 45, nur Administratoren): stellt die Folgen dieser Serie mit Fehler neu in die Warteschlange. */
  async hoerkopieNeu() {
    if (this._busy) return;
    this._busy = true;
    this.ctx.schliesseBlatt('knopf');
    try {
      const r = await this.ctx.api('tobibox/hoerkopie/neu_erzeugen', { serie_id: this.id });
      this.ctx.melde(zaehle(SERIE.menue.hoerkopie_gemacht, r?.eingereiht ?? 0));
      await this.laden(true);
    } catch (err) { this._fehler(err); } finally { this._busy = false; }
  }

  /* ---- „Das ist richtig“ und „Das stimmt nicht“ (Design 5.3, U11) */
  async richtig() {
    if (this._busy) return;
    this._busy = true;
    try {
      await this.ctx.api('tobibox/einsortierung/bestaetigen', { serie_id: this.id });
      this._fokus = 'main h2'; // die Karte verschwindet, der Knopf mit ihr
      this.ctx.melde(SERIE.ansehen.danke);
      await this.laden(true);
    } catch (err) { this._fehler(err); } finally { this._busy = false; }
  }

  /* „Das stimmt nicht“ öffnet nur das passende Menü: als erstes „Anders einsortieren …“ (A11c, wenn der Eintrag im Eingang es erlaubt: Fähigkeit
   * `einsortier_wunsch`, „bitte ansehen“ oder höchstens 24 Stunden), dann Name, Art, (Administrator) Zusammenführen, abgesetzt Papierkorb. */
  stimmtNicht(ausloeser) {
    const s = this.z.serie;
    const admin = this.ctx.admin;
    const art = this.ctx.faehig('bibliothek');
    const eintrag = eintragFuerSerie(this.ctx.eingang?.(), s.id);
    const punkte = [
      ...(eintrag && kannAnders(this.ctx, eintrag) ? [{ id: 'anders', label: SERIE.menue.anders, fn: () => andersEinsortieren(this.ctx, eintrag) }] : []),
      ...(art ? [{ id: 'art', label: SERIE.menue.art, fn: () => this.artAendern(ausloeser) }] : []),
      { id: 'name', label: SERIE.menue.name, fn: () => this.serieUmbenennen(ausloeser) },
      ...(darfSuchen(this.ctx, s) ? [{ id: 'online', label: ONLINE.menue.suchen, fn: () => this.onlineSuchen(ausloeser, s.einzeln === true && (s.folgen || []).length === 1 ? s.folgen[0] : null) }] : []), // B-079: wie im Menü der Serie
      ...(admin && s.typ === 'normal' && this.ctx.faehig('korrektur') ? [{ id: 'zusammen', label: SERIE.menue.zusammen, fn: () => this.zusammenfuehren(ausloeser) }] : []),
    ];
    const davor = html`<p class="muted">${fuellen(SERIE.stimmt_nicht.satz, { name: s.name })}</p>`;
    this._menue(SERIE.stimmt_nicht.titel, punkte, this._papierkorbPunkt(ausloeser), ausloeser, davor);
  }

  /* ---- Umbenennen */
  serieUmbenennen(ausloeser) {
    const s = this.z.serie;
    return this._nameBlatt({
      wert: s.name, max: 100, ausloeser,
      speichern: async (name) => { await this.ctx.api('tobibox/serie/rename', { serie_id: s.id, name }); await this.laden(true); },
    });
  }

  folgeUmbenennen(x, ausloeser) {
    const s = this.z.serie;
    return this._nameBlatt({
      wert: x.anzeige || x.name, max: 200, ausloeser,
      speichern: async (name) => { await this.ctx.api('tobibox/folge/rename', { serie_id: s.id, folge: x.name, name, stand: s.stand }); await this.laden(true); },
    });
  }

  /* ---- Cover ändern (Design 5.5, seiten/cover.js): das Blatt kennt die Seite nur über diese drei Rückrufe */
  coverAendern(ausloeser) {
    const id = this.id;
    return coverBlatt({
      ctx: this.ctx,
      serie: () => this.z.serie,
      oeffne: (opts) => this._blatt(opts, ausloeser),
      geaendert: (r) => { // das neue Cover erscheint ohne Neuladen: Stand und Quelle in die Seite, `nachRender` holt das Bild
        const s = this.z.serie;
        if (!s || s.id !== (r.serie_id ?? id)) return;
        this.z = { ...this.z, serie: { ...s, cover_stand: r.cover_stand, cover_quelle: r.cover_quelle } };
        this.ctx.neuZeichnen();
      },
      fehler: (err) => {
        const code = err?.code || 'unknown_error';
        this.ctx.meldeFehler(coverFehlerText(this.ctx, code));
        if (ENDE_FEHLER.includes(code)) { this.laden(true); return 'zu'; }
        return 'offen';
      },
    });
  }

  /* ---- Online-Suche (OS4, seiten/online.js) */
  onlineSuchen(ausloeser, folge = null, vorschlag = null) {
    return onlineBlatt({
      ctx: this.ctx,
      serie: () => this.z.serie,
      folge: folge?.name ?? null,
      vorschlag,
      oeffne: (opts) => this._blatt(opts, ausloeser),
      neuLaden: () => this.laden(true),
      fehler: (err) => this._fehler(err),
    });
  }

  onlineZuruecknehmen(ausloeser) {
    return zuruecknehmenBlatt({ ctx: this.ctx, serie: () => this.z.serie, oeffne: (opts) => this._blatt(opts, ausloeser), neuLaden: () => this.laden(true), fehler: (err) => this._fehler(err) });
  }

  /* „Nein“ zu einem Vorschlag (Nr. 61): verworfen für immer; derselbe Wert aus derselben Quelle kommt im Lauf nicht wieder. */
  async vorschlagNein(v) {
    if (this._busy) return;
    this._busy = true;
    this.ctx.neuZeichnen(); // die Knöpfe der Karte werden grau
    try {
      await this.ctx.api('tobibox/online/vorschlag_verwerfen', { serie_id: this.id, vorschlag_id: v.id });
      this.ctx.melde(ONLINE.vorschlag.verworfen);
      await this.laden(true);
    } catch (err) { this._fehler(err); } finally { this._busy = false; this.ctx.neuZeichnen(); }
  }

  /* Namensvorschlag von Claude „Übernehmen“: Nr. 59 mit `felder: ['serie_name']` und `stand`; wirkt wie Umbenennen von Hand. */
  async vorschlagUebernehmen(v) {
    if (this._busy) return;
    this._busy = true;
    this.ctx.neuZeichnen(); // die Knöpfe der Karte werden grau
    try {
      const s = this.z.serie;
      await this.ctx.api('tobibox/online/uebernehmen', { serie_id: s.id, vorschlag_id: v.id, felder: ['serie_name'], stand: s.stand, anfrage_id: globalThis.crypto?.randomUUID?.() ?? `a${Math.random().toString(16).slice(2)}${Date.now().toString(16)}` });
      this.ctx.melde(ONLINE.uebersicht.fertig_name);
      await this.laden(true);
    } catch (err) { this._fehler(err); } finally { this._busy = false; this.ctx.neuZeichnen(); }
  }

  /* Vorschlag zum Zusammenführen: der vorhandene Dialog, vorbelegt mit dem Ziel (Nr. 27 über `serien/zusammenfuehren`; Nr. 59 wird nie gesendet). */
  async vorschlagZusammen(v, ausloeser) {
    let ziel; // immer frisch holen: `stand` und Name des Ziels können sich seit dem Laden geändert haben (sonst `stand_veraltet` für immer)
    try { ziel = await this.ctx.api('tobibox/serie/get', { serie_id: v.ziel_serie_id }); this._ziele[v.ziel_serie_id] = ziel; } catch (err) { delete this._ziele[v.ziel_serie_id]; this._fehler(err); return undefined; }
    return this._frageZusammen(ziel, ausloeser);
  }

  /* Namen und Stand der Ziele, damit die Karte „mit „X“ zusammenführen“ sagt und der Dialog sofort steht. */
  async _ladeZiele(serie) {
    const liste = onlineVorschlaege(this.ctx, serie).filter((v) => v.art === 'zusammenfuehren' && v.ziel_serie_id);
    if (!liste.length) return;
    const id = this.id;
    for (const v of liste) { // bei jedem Laden neu; bis dahin zeigt die Karte den gemerkten Namen
      try { this._ziele[v.ziel_serie_id] = await this.ctx.api('tobibox/serie/get', { serie_id: v.ziel_serie_id }); } catch { delete this._ziele[v.ziel_serie_id]; /* ohne Namen: der Satz bleibt allgemein */ }
    }
    if (id === this.id) this.ctx.neuZeichnen();
  }

  /* ---- Beschreibung und Alter einer Folge (alle Benutzer, R4): erst auf Tipp; bei `beschreibung_gekuerzt` und Fähigkeit der volle Text über Nr. 64 */
  async beschreibungUmschalten(x) {
    const stand = this.z.serie?.stand;
    let e = this._beschr.get(x.name) ?? { offen: false, laedt: false, text: null };
    if (e.stand !== undefined && e.stand !== stand) e = { ...e, text: null }; // die Serie hat sich geändert: der gemerkte Text kann alt sein
    if (e.offen) { this._beschr.set(x.name, { ...e, offen: false, stand }); this.ctx.neuZeichnen(); return; }
    const voll = x.beschreibung_gekuerzt === true && this.ctx.faehig('online_suche');
    if (!voll || e.text) { this._beschr.set(x.name, { ...e, offen: true, laedt: false, text: e.text ?? x.beschreibung ?? '', stand }); this.ctx.neuZeichnen(); return; }
    this._beschr.set(x.name, { ...e, offen: true, laedt: true, text: null, stand });
    this.ctx.neuZeichnen();
    const id = this.id;
    let text = x.beschreibung ?? '';
    let quelle = x.beschreibung_quelle;
    try {
      const r = await this.ctx.api('tobibox/online/beschreibung', { serie_id: id, folge: x.name });
      if (r?.beschreibung) { text = r.beschreibung; quelle = r.quelle ?? quelle; }
    } catch (err) {
      this.ctx.meldeFehler(this.ctx.fehlerText(err?.code || 'unknown_error')); // der gekürzte Text bleibt stehen
      if (ENDE_FEHLER.includes(err?.code)) this.laden(true);
    }
    if (id !== this.id) return;
    const jetzt = this._beschr.get(x.name);
    this._beschr.set(x.name, { offen: jetzt?.offen === true, laedt: false, text, quelle, stand }); // `offen` nicht überschreiben: zweimal getippt heißt zu
    this.ctx.neuZeichnen();
  }

  /* „ab 3“ als Nebenzeile (nur mit Angabe) und der kleine Knopf „Beschreibung“ mit dem Text darunter (nur, wenn es eine Beschreibung gibt). */
  _folgeOnline(x, titel, { ohneAlter = false } = {}) {
    const alter = alterOk(x.alter_ab) && !ohneAlter ? html`<span class="muted os-alter" data-alter aria-label=${fuellen(ONLINE.folge.alter_aria, { alter: x.alter_ab })}>${fuellen(ONLINE.folge.alter, { alter: x.alter_ab })}</span>` : nothing;
    const hat = typeof x.beschreibung === 'string' && x.beschreibung.trim() !== '';
    if (!hat) return html`${alter}`;
    const e = this._beschr.get(x.name);
    const offen = e?.offen === true;
    const quelle = e?.quelle ?? x.beschreibung_quelle;
    return html`${alter}<button type="button" class="os-knopf" data-beschreibung=${x.name} aria-expanded=${offen ? 'true' : 'false'}
        aria-label=${fuellen(offen ? ONLINE.folge.beschreibung_zu_aria : ONLINE.folge.beschreibung_aria, { titel })}
        @click=${() => this.beschreibungUmschalten(x)}>${offen ? ONLINE.folge.beschreibung_zu : ONLINE.folge.beschreibung}${ic('down', 20)}</button>
      ${offen ? (e.laedt ? html`<p class="muted os-text" data-beschreibung-laedt role="status">${ONLINE.folge.laedt}</p>`
    : html`<p class="os-text" data-beschreibung-text>${e.stand !== undefined && e.stand !== this.z.serie?.stand ? (x.beschreibung ?? '') : e.text}</p>${ONLINE.folge.quelle[quelle] ? html`<span class="os-quellen" data-beschreibung-quelle>${ONLINE.folge.quelle[quelle]}</span>` : nothing}`) : nothing}`;
  }

  /* Einzeltitel und Hörbuch aus einer Folge mit Kapiteln haben keine Folgenzeile: „ab 3“ und die Beschreibung stehen dann unter dem Kopf. */
  _eineFolge(s) {
    const f = (s.folgen || []).length === 1 ? s.folgen[0] : null;
    const oben = alterOk(s.alter_ab); // Altersfilter (AF-7): steht das Alter schon oben im Kopf, entfällt die Angabe an der einen Folge
    if (!f || ((oben || !alterOk(f.alter_ab)) && !(typeof f.beschreibung === 'string' && f.beschreibung.trim()))) return nothing;
    return html`<div class="os-einzel" data-einzel-info>${this._folgeOnline(f, f.anzeige || f.name, { ohneAlter: oben })}</div>`;
  }

  /* ---- Art ändern (Blatt „Was ist das?“) */
  artAendern(ausloeser) {
    const s = this.z.serie;
    const aktuell = ARTEN.includes(s.art) ? s.art : 'hoerspiel';
    let wahl = aktuell;
    let laeuft = false;
    const inhalt = () => html`<div class="se-stack" role="radiogroup" aria-label=${SERIE.art.label}>${ARTEN.map((a) => html`
        <button type="button" class="se-opt" role="radio" data-art=${a} aria-checked=${wahl === a ? 'true' : 'false'} @click=${() => { wahl = a; this.ctx.neuZeichnen(); }}><span>${ZEILE.art[a]}</span>${wahl === a ? ic('check', 22) : nothing}</button>`)}</div>`;
    const speichern = async () => {
      if (laeuft) return false;
      if (wahl === aktuell) return undefined;
      laeuft = true;
      try {
        await this.ctx.api('tobibox/serie/art_setzen', { serie_id: s.id, art: wahl });
        this.ctx.melde(fuellen(SERIE.art.gespeichert, { art: ZEILE.art[wahl] }));
        await this.laden(true);
        return undefined;
      } catch (err) { return this._fehler(err) === 'zu' ? undefined : false; } finally { laeuft = false; }
    };
    return this._blatt({ titel: SERIE.art.titel, inhalt, knoepfe: [{ label: SERIE.abbrechen }, { label: SERIE.name.speichern, kind: 'primary', fn: speichern }] }, ausloeser);
  }

  /* ---- Auswahl je Box: Häkchen „Auf die Boxen“ (Befehl 67) */
  _auswahlMoeglich(s) { return this.ctx.faehig('auswahl'); }

  /* Satz „Auf den Boxen: wegen eines Tobies“ aus `auswahl_grund` und `auswahl_umfang`; leer, wenn der Eintrag nicht in der Auswahl steht. */
  _grundSatz(s) {
    const grund = AUSWAHL.grund[s.auswahl_grund];
    if (!grund) return '';
    return fuellen(s.auswahl_umfang === 'folge' ? AUSWAHL.zeile_folge : AUSWAHL.zeile, { grund });
  }

  /* Menüpunkt mit Häkchen; steht der Eintrag aus anderem Grund auf den Boxen (Tobie, Alter, neu), nennt eine Zeile darunter den Grund. */
  _haekchenLabel(s) {
    const an = s.auf_boxen === true;
    const satz = !an ? this._grundSatz(s) : '';
    return html`<span class="se-opt-zeile"><span>${an ? ic('check', 22) : nothing}${AUSWAHL.haekchen.menue}</span>${satz ? html`<span class="muted" data-auswahl-grund>${satz}</span>` : nothing}</span>`;
  }

  async aufBoxenSetzen(an) {
    const s = this.z.serie;
    if (!s || this._abBusy) return;
    this._abBusy = true;
    this.ctx.schliesseBlatt('knopf');
    try {
      await this.ctx.api('tobibox/serie/auf_boxen_setzen', { serie_id: s.id, auf_boxen: an });
      this.ctx.melde(fuellen(an ? AUSWAHL.haekchen.gesetzt : AUSWAHL.haekchen.genommen, { titel: s.name }));
      await this.laden(true);
    } catch (err) { this._fehler(err); } finally { this._abBusy = false; }
    this.ctx.neuZeichnen();
  }

  /* ---- Alter festlegen (Blatt „Ab welchem Alter?“, Altersfilter 5.3): Knöpfe 0 bis 12, „Wert von Hand löschen“ nur mit gesetztem `alter_hand` */
  alterAendern(ausloeser) {
    const s = this.z.serie;
    const hand = Number.isInteger(s.alter_hand) ? s.alter_hand : null;
    const shop = (s.folgen || []).map((f) => f.alter_ab).filter((a) => Number.isInteger(a) && a >= 0 && a <= 18);
    const danach = shop.length ? fuellen(ALTER.danach, { alter: Math.min(...shop) }) : ALTER.danach_keins;
    let wahl = hand;
    let loeschen = false;
    let laeuft = false;
    const inhalt = () => html`<div class="se-stack"><div role="radiogroup" aria-label=${ALTER.label}>${altersKnoepfe(loeschen ? null : wahl, (n) => { wahl = n; loeschen = false; this.ctx.neuZeichnen(); })}</div>
      ${hand !== null ? html`<button type="button" class="se-opt" data-alter-loeschen aria-pressed=${loeschen ? 'true' : 'false'} @click=${() => { loeschen = !loeschen; this.ctx.neuZeichnen(); }}>
        <span class="grow"><span>${ALTER.loeschen}</span><span class="muted alter-danach">${danach}</span></span>${loeschen ? ic('check', 22) : nothing}</button>` : nothing}</div>`;
    const speichern = async () => {
      if (laeuft) return false;
      const neu = loeschen ? null : wahl;
      if (neu === hand) return undefined; // nichts geändert (auch: nichts gewählt, nichts von Hand)
      laeuft = true;
      try {
        await this.ctx.api('tobibox/serie/alter_setzen', { serie_id: s.id, alter_hand: neu });
        this.ctx.melde(neu === null ? ALTER.entfernt : fuellen(ALTER.gespeichert, { alter: neu }));
        await this.laden(true);
        return undefined;
      } catch (err) { return this._fehler(err) === 'zu' ? undefined : false; } finally { laeuft = false; }
    };
    return this._blatt({ titel: ALTER.titel, inhalt, knoepfe: [{ label: SERIE.abbrechen }, { label: SERIE.name.speichern, kind: 'primary', fn: speichern }] }, ausloeser);
  }

  /* ---- Verschieben (Folge in eine andere Serie) */
  folgeVerschieben(x, ausloeser) {
    return this._waehle({ titel: SERIE.wahl.verschieben, ausloeser, onWahl: (ziel) => this._frageVerschieben(x, ziel, ausloeser) });
  }

  _frageVerschieben(x, ziel, ausloeser) {
    const titel = x.anzeige || x.name;
    const tobies = x.tobies || [];
    return this._frage({
      titel: fuellen(SERIE.verschieben.titel, { titel, ziel: ziel.name }),
      saetze: [SERIE.verschieben.satz, tobiesSatz(SERIE.verschieben.tobies, tobies)],
      knopf: SERIE.verschieben.knopf,
      fn: async () => {
        if (this._busy) return false;
        this._busy = true;
        const s = this.z.serie;
        try {
          await this.ctx.api('tobibox/folge/verschieben', { serie_id: s.id, folge: x.name, ziel_serie_id: ziel.id, stand: s.stand, ...(tobies.length ? { tobies_bestaetigt: true } : {}) });
          this.ctx.melde(fuellen(SERIE.verschieben.fertig, { titel, ziel: ziel.name }));
          await this.laden(true);
          return undefined;
        } catch (err) {
          if (err?.code === 'tobies_betroffen') return this._nochmalFragen(x, ziel, ausloeser, (neu) => this._frageVerschieben(neu, ziel, ausloeser));
          return this._fehler(err) === 'zu' ? undefined : false;
        } finally { this._busy = false; }
      },
    }, ausloeser);
  }

  /* Das Backend sagt „es hängen Tobies daran“, obwohl die Seite keine kannte: neu laden und mit dem frischen Stand noch einmal fragen. */
  async _nochmalFragen(x, ziel, ausloeser, frage) {
    await this.laden(true);
    const neu = this.z.serie?.folgen?.find((f) => f.name === x.name);
    if (neu?.tobies?.length) { frage(neu); return false; } // das nächste Blatt hat das alte ersetzt
    return this._keineTobies();
  }

  /* Das Backend meldet Tobies, die Seite sieht auch nach dem Neuladen keine: nie still dieselbe Rückfrage wiederholen (Schleife),
   * sondern Meldung zeigen und das Blatt schließen. */
  _keineTobies() {
    if (this.z.serie) this.ctx.meldeFehler(SERIE.tobies_unklar);
    return undefined;
  }

  /* ---- Zusammenführen (Administrator) */
  zusammenfuehren(ausloeser) {
    return this._waehle({ titel: SERIE.wahl.zusammen, nurNormal: true, ausloeser, onWahl: (ziel) => this._frageZusammen(ziel, ausloeser) });
  }

  _frageZusammen(ziel, ausloeser) {
    const s = this.z.serie;
    const tobies = tobiesDerSerie(s);
    const w = { name: s.name, ziel: ziel.name };
    return this._frage({
      titel: fuellen(SERIE.zusammen.titel, w),
      saetze: [fuellen(SERIE.zusammen.satz, w), tobiesSatz(SERIE.zusammen.tobies, tobies, w)],
      knopf: SERIE.zusammen.knopf,
      fn: async () => {
        if (this._busy) return false;
        this._busy = true;
        const q = this.z.serie;
        try {
          const r = await this.ctx.api('tobibox/serien/zusammenfuehren', { quelle_id: q.id, ziel_id: ziel.id, stand_quelle: q.stand, stand_ziel: ziel.stand, ...(tobies.length ? { tobies_bestaetigt: true } : {}) });
          this._lauf += 1;
          window.location.hash = `#serie-${r.ziel?.id ?? ziel.id}`;
          this.ctx.melde(fuellen(SERIE.zusammen.fertig, w));
          return undefined;
        } catch (err) {
          if (err?.code === 'tobies_betroffen') {
            await this.laden(true);
            if (this.z.serie && tobiesDerSerie(this.z.serie).length) { this._frageZusammen(ziel, ausloeser); return false; }
            return this._keineTobies();
          }
          return this._fehler(err) === 'zu' ? undefined : false;
        } finally { this._busy = false; }
      },
    }, ausloeser);
  }

  /* ---- Papierkorb mit Rückfrage (nennt die Tobies, die dann nichts mehr spielen) */
  _papierkorbSatz(art, tobies) {
    return [SERIE.papierkorb[art], tobiesSatz(SERIE.papierkorb.tobies, tobies), SERIE.papierkorb.admin].filter(Boolean).join(' ');
  }

  serieLoeschen(ausloeser) {
    const s = this.z.serie;
    const tobies = tobiesDerSerie(s);
    return this._frage({
      titel: fuellen(SERIE.papierkorb.titel, { titel: s.name }),
      saetze: [this._papierkorbSatz('serie', tobies)],
      knopf: SERIE.papierkorb.knopf,
      gefahr: true,
      fn: async () => {
        if (this._busy) return false;
        this._busy = true;
        const q = this.z.serie;
        try {
          await this.ctx.api('tobibox/serie/delete', { serie_id: q.id, stand: q.stand, ...(tobies.length ? { tobies_bestaetigt: true } : {}) });
          this._lauf += 1;
          window.location.hash = '#bibliothek';
          this.ctx.melde(fuellen(SERIE.papierkorb.fertig, { titel: q.name }));
          return undefined;
        } catch (err) {
          if (err?.code === 'tobies_betroffen') {
            await this.laden(true);
            if (this.z.serie && tobiesDerSerie(this.z.serie).length) { this.serieLoeschen(ausloeser); return false; }
            return this._keineTobies();
          }
          return this._fehler(err) === 'zu' ? undefined : false;
        } finally { this._busy = false; }
      },
    }, ausloeser);
  }

  folgeLoeschen(x, ausloeser) {
    const titel = x.anzeige || x.name;
    const tobies = x.tobies || [];
    return this._frage({
      titel: fuellen(SERIE.papierkorb.titel, { titel }),
      saetze: [this._papierkorbSatz('folge', tobies)],
      knopf: SERIE.papierkorb.knopf,
      gefahr: true,
      fn: async () => {
        if (this._busy) return false;
        this._busy = true;
        const s = this.z.serie;
        try {
          await this.ctx.api('tobibox/folge/delete', { serie_id: s.id, folge: x.name, stand: s.stand, ...(tobies.length ? { tobies_bestaetigt: true } : {}) });
          this.ctx.melde(fuellen(SERIE.papierkorb.fertig, { titel }));
          await this.laden(true);
          return undefined;
        } catch (err) {
          if (err?.code === 'tobies_betroffen') return this._nochmalFragen(x, null, ausloeser, (neu) => this.folgeLoeschen(neu, ausloeser));
          return this._fehler(err) === 'zu' ? undefined : false;
        } finally { this._busy = false; }
      },
    }, ausloeser);
  }

  /* ---- Reihenfolge ändern (Administrator, ▲/▼ je Zeile, kein Ziehen) */
  reihenfolgeStart() {
    this.ordnen = true;
    this.sterm = '';
    this.ctx.schliesseBlatt('ersetzt'); // der Fokus geht erst zurück zum Auslöser, dann (unten) auf „Fertig“
    this.ctx.neuZeichnen();
    setTimeout(() => this.ctx.wurzel?.querySelector('[data-fertig]')?.focus?.({ preventScroll: true }), 0);
  }

  reihenfolgeEnde() {
    this.ordnen = false;
    this._fokus = 'main h2';
    this.ctx.neuZeichnen();
  }

  /* Tausch in der Liste sofort sichtbar; `folgen/order` sendet die ganze Liste mit dem neuesten `stand` (nacheinander). */
  bewege(i, richtung) {
    const s = this.z.serie;
    const j = i + richtung;
    if (!s || j < 0 || j >= s.folgen.length) return;
    const folgen = [...s.folgen];
    [folgen[i], folgen[j]] = [folgen[j], folgen[i]];
    const name = folgen[j].name;
    this.z = { ...this.z, serie: { ...s, folgen } };
    this._fokus = { folge: name, knopf: richtung < 0 ? 'auf' : 'ab' };
    this.ctx.neuZeichnen();
    this._kette = this._kette.then(async () => {
      const aktuell = this.z.serie;
      try {
        const r = await this.ctx.api('tobibox/folgen/order', { serie_id: aktuell.id, folgen: aktuell.folgen.map((f) => f.name), stand: aktuell.stand });
        this.z = { ...this.z, serie: { ...this.z.serie, stand: r.serie?.stand ?? this.z.serie.stand } };
      } catch (err) { this._fehler(err); this.laden(true); }
    });
  }

  /* Das große Bild an die Stelle des kleinen: mit Platzhalter kurz überblenden (eine Schicht darüber, dann wird sie zum Hintergrund), sonst gleich setzen. */
  _grossSetzen(el, url, ueberblenden) {
    const fertig = () => { el.style.backgroundImage = `url("${url}")`; el.dataset.bild = '1'; delete el.dataset.platzhalter; };
    if (!ueberblenden || reduziert() || !kannAnimieren(el)) { fertig(); return; }
    const o = el.ownerDocument.createElement('i');
    o.setAttribute('aria-hidden', 'true');
    o.setAttribute('data-gross-schicht', '1');
    Object.assign(o.style, { position: 'absolute', inset: '0', borderRadius: 'inherit', backgroundImage: `url("${url}")`, backgroundSize: 'cover', backgroundPosition: 'center', pointerEvents: 'none', opacity: '0' });
    if (getComputedStyle(el).position === 'static') el.style.position = 'relative';
    el.appendChild(o);
    const an = animiere(o, [{ opacity: 0 }, { opacity: 1 }], { duration: 220, easing: 'ease-out', fill: 'forwards' });
    const ende = () => { fertig(); o.remove(); };
    if (!an) { ende(); return; }
    if (an.finished && typeof an.finished.then === 'function') an.finished.then(ende, ende); else { an.onfinish = ende; an.oncancel = ende; }
  }

  /* ---- Darstellung */
  nachRender(wurzel) {
    for (const el of wurzel.querySelectorAll('[data-cover-gross]')) {
      const key = `${el.dataset.coverGross}:${el.dataset.stand}`;
      if (el._grossKey === key) continue;
      el._grossKey = key;
      el.style.backgroundImage = '';
      delete el.dataset.bild;
      if (!el.dataset.stand) continue; // kein Cover vorhanden
      // AM7: das kleine Bild aus der Liste steht sofort im großen Platz (und fliegt als Klon mit); das große blendet über, sobald es dekodiert ist
      const klein = this.ctx.covers?.kleinSofort?.(el.dataset.coverGross, el.dataset.stand) ?? null;
      if (klein) { el.style.backgroundImage = `url("${klein}")`; el.dataset.bild = '1'; el.dataset.platzhalter = 'klein'; }
      coverGrossUrl(this.ctx.covers, el.dataset.coverGross, el.dataset.stand).then(async (url) => {
        if (!url || el._grossKey !== key || !el.isConnected) return;
        if (klein && typeof Image === 'function') { // erst dekodieren, dann überblenden: kein Sprung, kein Aufblitzen
          try { const img = new Image(); img.src = url; if (typeof img.decode === 'function') await img.decode(); } catch { /* ohne Dekodieren weiter */ }
          if (el._grossKey !== key || !el.isConnected) return;
        }
        this._grossSetzen(el, url, !!klein);
      });
    }
    const f = this._fokus;
    if (f) {
      let ziel = null;
      if (typeof f === 'string') ziel = wurzel.querySelector(f);
      else {
        const zeile = [...wurzel.querySelectorAll('[data-folge]')].find((r) => r.dataset.folge === f.folge);
        ziel = zeile?.querySelector(`[data-${f.knopf}]:not([disabled])`) ?? zeile?.querySelector('[data-auf]:not([disabled]), [data-ab]:not([disabled])') ?? wurzel.querySelector('[data-fertig]');
      }
      if (ziel) { this._fokus = null; ziel.focus?.({ preventScroll: true }); }
    }
  }

  /* Am Computer sitzt das Menü des Eintrags im großen Kopf (neben dem Titel), sonst oben rechts neben „‹ Bibliothek“. */
  _leiste(s) {
    const gross = this.ctx.layout === 'seite';
    const h = this.ctx.herkunft?.(); // woher man kam (AM6); ohne Herkunft (Seite direkt geöffnet) bleibt es die Bibliothek
    return html`<div class="se-leiste"><a class="back" href=${h?.hash ?? '#bibliothek'} data-zurueck>${h?.label ?? SERIE.zurueck}</a>
      ${s && !gross ? html`<span class="se-rechts">${this._sternKnopf(s)}<button type="button" class="iconbtn se-mehr-knopf" data-menue-serie aria-haspopup="dialog" aria-label=${fuellen(SERIE.mehr_zu, { titel: s.name })}
        @click=${(e) => this.serieMenue(e.currentTarget)}>${ic('more', 24)}</button></span>` : nothing}</div>`;
  }

  render(route) {
    const { ctx, z } = this;
    if (route?.id !== this.id || z.phase === 'laedt') return html`${this._leiste(null)}${ctx.laedt()}`;
    if (z.phase === 'fehler') return html`${this._leiste(null)}${ctx.fehlerKarte(z.fehlerCode, () => this.laden())}`;
    if (z.phase === 'weg') return html`${this._leiste(null)}<div class="note err" role="alert" data-zustand="weg">${SERIE.weg.satz} <a href="#bibliothek">${SERIE.weg.link}</a></div>`;
    const s = z.serie;
    return html`${this._leiste(s)}${this._kopf(s)}${this._rein(s)}${gespieltVonKarte(s)}${this._ansehen(s)}${hatKapitelAbschnitt(s) ? html`${this._eineFolge(s)}${this._kapitel(s)}` : s.einzeln ? this._einzeln(s) : this._folgen(s)}`;
  }

  _kopf(s) {
    const gross = this.ctx.layout === 'seite';
    return html`<div class="se-hero">
      <div class=${`cover se-xl ${coverKlasse(s.id)}`} data-cover-gross=${s.id} data-stand=${s.cover_stand ?? ''} aria-hidden="true"><span class="bst">${anfang(s.name)}</span></div>
      <div class="se-htxt"><h2 tabindex="-1">${s.name}${laeuftAn(s.id) ? eq(abspiel.spielt) : nothing}</h2><div class="muted" data-untertitel>${untertitel(s)}${alterOk(s.alter_ab) ? html` · <span data-alter-ab>${fuellen(ALTER.ab, { alter: s.alter_ab })}</span>` : nothing}</div>${this.ctx.faehig('auswahl') && this._grundSatz(s) ? html`<div class="muted" data-auswahl-zeile>${this._grundSatz(s)}</div>` : nothing}${hinweisZeile(this.ctx, s, (el) => this.onlineZuruecknehmen(el))}
        ${gross ? html`<div class="btns se-aktionen">${this._sternKnopf(s, { text: true })}<button type="button" class="btn se-mehr-knopf" data-menue-serie aria-haspopup="dialog" aria-label=${fuellen(SERIE.mehr_zu, { titel: s.name })}
          @click=${(e) => this.serieMenue(e.currentTarget)}>${ic('more', 24)}${SERIE.mehr}</button></div>` : nothing}</div></div>`;
  }

  /* Großer Knopf „Reinhören / Hier weiterhören / Noch einmal hören / Pause“ (Design 5.3, 56 px): startet den Player; der Zusatz nennt Folge und Stelle.
   * Ohne Fähigkeit `reinhoeren` oder ohne Folgen fehlt er. */
  _rein(s) {
    const { ctx } = this;
    if (!ctx.faehig('reinhoeren') || !(s.folgen || []).length) return nothing;
    const sp = ctx.spieler;
    const spielt = sp.laeuft(s.id);
    const t = knopfText(s, { spielt, aktuell: spielt ? s.folgen[sp.s?.i] ?? null : null });
    // AM20: wartet der Player auf die Hörkopie dieser Serie, steht „Die Hörprobe wird vorbereitet …“ in der Zeile unter dem Knopf (eine Zeile, nichts springt)
    const wartet = sp.zustand === 'vorbereitet' && sp.s?.serie?.id === s.id;
    return html`<div class="se-rein" data-rein>
      <button type="button" class="btn primary xl" data-reinhoeren data-art=${t.art} @click=${() => sp.schalte({ serie: s })}>${ic(t.art === 'pause' ? 'pause' : 'play', 24)}${t.label}</button>
      <div class="muted" data-rein-zusatz>${wartet ? PLAYER.voll.vorbereitet : t.zusatz}</div></div>`;
  }

  /* Abschnitt „Kapitel“ (Hörbuch aus einer Folge, Design 5.3): eine Zeile je Kapitel, ganz antippbar (AM11), ohne eigenen Play-Knopf. Zeile: Nummer (gehört: Häkchen, läuft: Balken),
   * Titel, „ab 2:49 · 0:19“; das Kapitel der Hörstelle (oder das laufende) ist markiert. AM13: das geladene Kapitel öffnet nur den Player, ein anderes springt und spielt. */
  _kapitel(s) {
    const { ctx } = this;
    const f = s.folgen[0];
    const kap = kapitelVon(f);
    const sp = ctx.spieler;
    const geladen = sp.ist(s.id, f.name) && !!sp._quelle;
    const spielt = sp.laeuft(s.id, f.name);
    const h = f.hoerstelle;
    let index = -1;
    if (geladen) index = sp.kapitelNr;
    else if (h && !h.fertig && typeof h.position_s === 'number') index = kapitelIndex(kap, f, typeof h.track === 'number' ? h.track : 0, h.position_s);
    const fertig = !geladen && !!h?.fertig;
    const zeilen = kapitelZeilen(kap, { index, fertig });
    const abspielbar = ctx.faehig('reinhoeren');
    return html`<div class="se-kopfzeile"><h3 class="se-abschnitt">${KAPITEL.abschnitt}</h3></div>
      <div class="se-karte" data-liste="kapitel">${zeilen.map((z) => {
    const dran = z.aktuell && geladen; // dieses Kapitel ist im Player geladen (läuft oder pausiert)
    const zu = kapitelZustandText(z, spielt && dran);
    return html`<div class="frow se-zeile se-kzeile" data-kapitel=${z.i} ?data-play=${abspielbar} aria-current=${z.aktuell ? 'true' : nothing}>
      ${abspielbar ? html`<button type="button" class="se-zeilenknopf" data-abspielen aria-label=${kapitelAria(z, spielt && dran, dran ? KAPITEL.aria_oeffnen : KAPITEL.aria_abspielen)}
        @click=${() => ctx.spieler.spieleKapitel({ serie: s, folge: f.name, index: z.i })}></button>` : nothing}
      <span class="se-num">${dran ? eq(spielt) : z.gehoert ? html`<span class="se-ok" title=${KAPITEL.gehoert}>${ic('check', 20)}</span>` : html`<span aria-hidden="true">${z.nr}</span>`}</span>
      <div class="grow"><span class="nm">${z.titel}</span><span class="muted se-kinfo"><span>${kapitelAb(z)}</span>${zu ? html`<span class="se-kzu">${zu}</span>` : nothing}</span></div>
      <span class="se-dauer" aria-hidden="true"></span></div>`;
  })}</div>`;
  }

  _ansehen(s) {
    const a = SERIE.ansehen;
    const vor = onlineVorschlaege(this.ctx, s);
    const pruefen = brauchtPruefung(s);
    if (!pruefen && !vor.length) return nothing;
    const e = pruefen ? eintragFuerSerie(this.ctx.eingang?.(), s.id) : null; // „Daraus ist geworden: …“ nur, solange der Eintrag in den letzten 24 Stunden liegt (Design 7.3 Punkt 5)
    const daraus = e ? eingangDaraus(e, { serieId: s.id, serien: { [s.id]: s } }) : '';
    return html`<div class=${pruefen ? 'note warn' : 'note'} data-karte="ansehen" role="group" aria-label=${pruefen ? a.titel : ONLINE.vorschlag.karte}><strong>${pruefen ? a.titel : ONLINE.vorschlag.titel}</strong>
      ${pruefen ? html`${gruendeTexte(s).map((g) => html`<span class="se-grund">${g}</span>`)}
      ${daraus ? html`<span class="se-daraus" data-daraus>${daraus}</span>` : nothing}
      <div class="btns"><button type="button" class="btn" data-richtig @click=${() => this.richtig()}>${a.richtig}</button>
        <button type="button" class="btn" data-stimmt-nicht aria-haspopup="dialog" @click=${(ev) => this.stimmtNicht(ev.currentTarget)}>${a.stimmt_nicht}</button></div>` : nothing}
      ${vor.length ? vorschlagZeilen(this.ctx, vor, this._ziele, {
    ansehen: (v, el) => this.onlineSuchen(el, null, v),
    uebernehmen: (v) => this.vorschlagUebernehmen(v),
    zusammen: (v, el) => this.vorschlagZusammen(v, el),
    nein: (v) => this.vorschlagNein(v),
  }, { gesperrt: this._busy }) : nothing}</div>`;
  }

  _einzeln(s) {
    return this._eineFolge(s); // AM17: der Satz „Das ist ein einzelnes Lied …“ entfällt; die Seite zeigt Kopf und Knopf (OS4: dazu „ab 3“ und die Beschreibung, wenn es sie gibt)
  }

  _folgen(s) {
    const { ctx } = this;
    const alle = s.folgen || [];
    const art = SERIE.abschnitt[s.art] ? s.art : 'hoerspiel';
    if (!alle.length) {
      return html`<div class="leer se-leer" data-leer="serie"><p class="et">${fuellen(SERIE.leer.satz, { name: s.name })}</p>
        <div class="btns"><a class="btn primary" href="#hinzufuegen">${SERIE.leer.knopf}</a></div></div>`;
    }
    const ordnen = this.ordnen && ctx.admin && alle.length > 1;
    const term = ordnen ? '' : this.sterm.trim();
    const treffer = alle.map((x, i) => ({ x, i })).filter(({ x }) => !term || norm(x.anzeige || x.name).includes(norm(term)));
    const rest = treffer.length - this.gezeigt;
    return html`<div class="se-kopfzeile"><h3 class="se-abschnitt">${SERIE.abschnitt[art]}</h3>
        ${ordnen ? html`<button type="button" class="btn" data-fertig @click=${() => this.reihenfolgeEnde()}>${SERIE.reihenfolge.fertig}</button>` : nothing}</div>
      ${alle.length > SICHTBAR && !ordnen ? html`<label class="sr" for="se-suche">${SERIE.suchen.label}</label>
        <input id="se-suche" class="se-sfeld" type="search" autocomplete="off" placeholder=${SERIE.suchen.platzhalter} .value=${this.sterm}
          @input=${(e) => { this.sterm = e.target.value; this.gezeigt = SICHTBAR; ctx.neuZeichnen(); }}>` : nothing}
      ${treffer.length ? html`<div class="se-karte" data-liste="folgen">${ctx.layout === 'seite' && !ordnen ? html`<div class="se-spalten" aria-hidden="true"><span class="c-nr">${SERIE.spalten.nr}</span><span>${SERIE.spalten.titel}</span><span class="c-dauer">${SERIE.spalten.dauer}</span><span></span></div>` : nothing}${repeat(treffer.slice(0, this.gezeigt), ({ x }) => x.name, ({ x, i }) => this._zeile(x, i, alle.length, ordnen))}</div>
          ${rest > 0 ? html`<div class="btns se-mehr"><button type="button" class="btn" data-mehr @click=${() => { this.gezeigt += SICHTBAR; ctx.neuZeichnen(); }}>${fuellen(SERIE.mehr_laden, { anzahl: Math.min(rest, SICHTBAR) })}</button></div>` : nothing}`
        : ctx.leer('suche', 'sucheOhneTreffer', { werte: { suchwort: term }, aktion: () => { this.sterm = ''; ctx.neuZeichnen(); } })}`;
  }

  /* Schneller Start (Design 8): eine Zeile zur Box-Kopie einer langen Einzeldatei oder Ordner-Folge, nur mit der Fähigkeit `boxkopie`. Ein Fehler steht nur bei Administratoren da (sie können ihn beheben).
   * Das Feld fehlt bei Folgen ohne Kopie und solange nichts geprüft ist: dann keine Zeile. */
  _boxkopieZeile(x) {
    const k = x.boxkopie;
    const T = SERIE.boxkopie;
    if (!k || typeof k !== 'object' || !this.ctx.faehig('boxkopie')) return '';
    if (k.zustand === 'fertig') {
      if (k.grund === 'ohne_lautheit') return T.ohne_lautheit;
      const mb = (Number(k.bytes) / MIB).toLocaleString('de-DE', { maximumFractionDigits: 0 });
      return fuellen(T.fertig, { stuecke: zaehle(T.stuecke, Number(k.stuecke) || 0), mb });
    }
    if (k.zustand === 'wartet') return T.wartet;
    if (k.zustand === 'wartet_auf_lautheit') return T.wartet_auf_lautheit;
    if (k.zustand === 'fehler') return this.ctx.admin ? (T.grund[k.grund] ? fuellen(T.fehler, { grund: T.grund[k.grund] }) : T.fehler_sonst) : '';
    return '';
  }

  _zeile(x, i, n, ordnen) {
    const titel = x.anzeige || x.name;
    const meta = folgenMeta(x);
    const teile = folgenMetaTeile(x);
    const h = x.hoerstelle;
    let fort = nothing;
    if (h?.fertig) fort = html`<span class="ls se-ok">${ic('check', 16)} ${ZEILE.fertig}</span>`;
    else if (h && typeof h.position_s === 'number' && h.position_s > 1 && x.dauer_s > 0) {
      // Ordner-Folge: `position_s` gilt im Track `h.track` (AM4); die Stelle in der ganzen Folge ergibt sich aus den Track-Längen. Ohne `track` wie bisher.
      const stelle = typeof h.track === 'number' ? globalPos(x, h.track, h.position_s) : h.position_s;
      const p = Math.round(Math.min(1, stelle / x.dauer_s) * 100);
      fort = html`<span class="pbar" role="progressbar" aria-label=${ZEILE.fortschritt} aria-valuemin="0" aria-valuemax="100" aria-valuenow=${p}><i style=${`width:${p}%`}></i></span>
        <span class="ls">${fuellen(ZEILE.rest, { dauer: uhr(Math.max(0, x.dauer_s - stelle)) })}</span>`;
    }
    // AM27: Administratoren sehen bei fehlgeschlagener Hörkopie den Grund in einer kurzen Zeile
    const keineProbe = this.ctx.admin && x.hoerkopie?.zustand === 'fehler' ? (SERIE.keine_probe.grund[x.hoerkopie.grund] || SERIE.keine_probe.sonst) : '';
    const boxkopie = this._boxkopieZeile(x);
    const laeuft = laeuftAn(this.id, x.name);
    const sp = this.ctx.faehig('reinhoeren') && !ordnen;
    // AM11: die ganze Zeile spielt. Ein durchsichtiger Knopf über der Zeilenfläche (Name wie der frühere Knopf) trägt die Bedienung; „⋯“ und die Tobie-Chips liegen darüber und bleiben eigene Ziele.
    // AM13: Ist es die geladene Folge (läuft oder pausiert), öffnet der Tipp die Vollansicht des Players und lässt den Ton, wie er ist. Jede andere Folge startet wie bisher.
    const geladen = laeuft && this.ctx.spieler.ist(this.z.serie.id, x.name) && !!this.ctx.spieler._quelle;
    const tippe = () => { if (geladen) this.ctx.spieler.oeffnen(); else this.ctx.spieler.schalte({ serie: this.z.serie, folge: x.name }); };
    return html`<div class="frow se-zeile" data-folge=${x.name} ?data-play=${sp}>
      ${sp ? html`<button type="button" class="se-zeilenknopf" data-abspielen aria-label=${fuellen(geladen ? PLAYER.folge.oeffnen : PLAYER.folge.abspielen, { titel })}
        @click=${tippe}></button>` : nothing}<span class="se-num">${laeuft ? eq(abspiel.spielt) : html`<span aria-hidden="true">${x.nummer ?? i + 1}</span>`}</span>
      <div class="grow"><span class="nm">${titel}${sternKlein(x)}</span>${meta ? html`<span class="muted se-meta-voll">${meta}</span>` : nothing}${teile.kapitel || teile.groesse ? html`<span class="muted se-meta-kap">${[teile.kapitel, teile.groesse].filter(Boolean).join(' · ')}</span>` : nothing}${fort}${keineProbe ? html`<span class="ls se-keine-probe" data-keine-probe>${keineProbe}</span>` : nothing}${boxkopie ? html`<span class="ls se-boxkopie" data-boxkopie=${x.boxkopie.zustand}>${boxkopie}</span>` : nothing}${this._folgeOnline(x, titel)}${folgenChips(this.id, x)}</div>
      <span class="se-dauer" aria-hidden="true">${teile.dauer}</span>
      ${ordnen
        ? html`<button type="button" class="iconbtn se-ord" data-auf ?disabled=${i === 0} aria-label=${fuellen(SERIE.reihenfolge.hoch, { titel })} @click=${() => this.bewege(i, -1)}>▲</button>
          <button type="button" class="iconbtn se-ord" data-ab ?disabled=${i === n - 1} aria-label=${fuellen(SERIE.reihenfolge.runter, { titel })} @click=${() => this.bewege(i, 1)}>▼</button>`
        : html`<button type="button" class="iconbtn se-more" data-menue-folge aria-haspopup="dialog" aria-label=${fuellen(SERIE.mehr_zu, { titel })} @click=${(e) => this.folgeMenue(x, e.currentTarget)}>${ic('more', 22)}</button>`}</div>`;
  }
}

export const erzeuge = (ctx) => new SerieSeite(ctx);

export const stil = () => css`
  .se-leiste { display: flex; align-items: center; justify-content: space-between; gap: 8px; min-height: 48px; }
  .se-rechts { display: inline-flex; align-items: center; }
  .se-stern { color: var(--primary-ink); }
  .se-stern svg { fill: currentColor; }
  .btn.se-stern { gap: 6px; }
  .se-mehr-knopf { margin-right: -8px; } /* ohne Fläche wie im Prototyp (Kopf), die Zeilen haben die getönte Fläche (X25) */
  .se-more { min-width: 44px; min-height: 44px; width: 44px; height: 44px; border-radius: 12px; border: 0; background: var(--primary-soft); color: var(--primary-ink); flex: none; margin-left: 8px; }
  .se-more svg, .se-mehr-knopf svg { fill: currentColor; }
  /* AM11: Zeilenfläche als Knopf. Text und Zahlen lassen den Tipp durch; „⋯“ und Chips fangen ihn selbst ab. */
  .se-zeile { position: relative; transition: transform var(--dauer-feder) var(--feder); }
  .se-zeile:has(> .se-zeilenknopf:active) { transform: scale(var(--druck-zeile)); transition-duration: var(--dauer-kurz); transition-timing-function: var(--kurve); }
  .se-zeilenknopf { position: absolute; inset: 0; z-index: 0; width: 100%; padding: 0; border: 0; background: none; color: inherit; font: inherit; border-radius: 12px; cursor: pointer; -webkit-tap-highlight-color: transparent; }
  .se-zeilenknopf:focus-visible { outline: 3px solid var(--focus); outline-offset: -3px; }
  .se-zeile > :not(.se-zeilenknopf) { position: relative; }
  .se-zeile[data-play] > .se-num, .se-zeile[data-play] > .grow, .se-zeile[data-play] > .se-dauer { pointer-events: none; }
  .se-zeile[data-play] .tb-chips, .se-zeile .se-more, .se-zeile .se-ord { pointer-events: auto; }
  .se-zeile[data-play] .os-knopf, .se-zeile[data-play] .os-text, .se-zeile[data-play] .os-quellen { pointer-events: auto; }
  .se-num { display: grid; place-items: center; }
  /* A8d: Karte „Hörprobe wird vorbereitet“ (der Platz steht schon, AM15) und Kapitelzeilen */
  .se-kzeile[aria-current="true"] { background: var(--primary-soft); border-radius: 12px; }
  .se-kinfo { display: flex; flex-wrap: wrap; gap: 4px 10px; font-variant-numeric: tabular-nums; }
  .se-kzu { font-weight: 500; }
  .se-kzeile[aria-current="true"] .se-kzu { color: var(--primary-ink); }
  .se-rein { display: grid; justify-items: center; gap: 6px; margin: 4px 0 12px; text-align: center; }
  .se-rein .btn { width: 100%; max-width: 420px; }
  .se-rein [data-rein-zusatz] { max-width: 100%; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; } /* AM15: immer genau eine Zeile, egal ob „ab 0:24“ oder „läuft“ */
  .app:not([data-layout="unten"]) .se-rein { justify-items: start; text-align: left; }
  .se-hero { display: grid; justify-items: center; text-align: center; gap: 8px; margin: 4px 0 16px; }
  .se-htxt { display: grid; gap: 2px; justify-items: center; min-width: 0; max-width: 100%; }
  .se-htxt h2 { margin: 4px 0 2px; font-size: 24px; line-height: 1.25; overflow-wrap: anywhere; outline: none; }
  .cover.se-xl { width: min(46vw, 190px); font-size: 80px; border-radius: var(--r-card); }
  .app:not([data-layout="unten"]) .se-hero { grid-template-columns: 220px minmax(0, 1fr); justify-items: start; text-align: left; gap: 8px 28px; align-items: center; }
  .app:not([data-layout="unten"]) .se-htxt { justify-items: start; }
  .app:not([data-layout="unten"]) .cover.se-xl { width: 220px; }
  .se-meta-kap, .se-dauer, .se-spalten { display: none; }

  /* Computer (ab 1100 px): großer Kopf wie ein Album bei Apple Music, Folgenliste mit Spalten Nr., Titel, Dauer, „⋯“ */
  .app[data-layout="seite"] .se-leiste { min-height: 44px; margin-top: -4px; }
  .app[data-layout="seite"] .se-hero { grid-template-columns: 248px minmax(0, 1fr); gap: 8px 40px; align-items: end; margin: 8px 0 28px; padding: 32px; border-radius: 28px; background: var(--card); }
  @supports (background: color-mix(in srgb, red 10%, blue)) {
    .app[data-layout="seite"] .se-hero { background: linear-gradient(180deg, color-mix(in srgb, var(--primary) 14%, var(--card)), var(--card) 85%); }
  }
  .app[data-layout="seite"] .cover.se-xl { width: 248px; font-size: 96px; border-radius: 18px; box-shadow: 0 8px 28px var(--shadow); }
  .app[data-layout="seite"] .se-htxt { gap: 6px; align-self: end; }
  .app[data-layout="seite"] .se-htxt h2 { font-size: 40px; font-weight: 700; letter-spacing: -0.8px; line-height: 1.12; margin: 0 0 4px; }
  .app[data-layout="seite"] .se-htxt .muted { font-size: 16px; }
  .se-aktionen { margin-top: 14px; }
  .se-aktionen .btn svg { fill: currentColor; }
  .app[data-layout="seite"] .se-kopfzeile { margin-top: 12px; }
  .app[data-layout="seite"] .se-abschnitt { font-size: 22px; font-weight: 700; letter-spacing: -0.2px; }
  .app[data-layout="seite"] .se-karte { padding: 0; overflow: hidden; border-radius: 20px; box-shadow: 0 1px 4px var(--shadow); }
  .app[data-layout="seite"] .se-spalten, .app[data-layout="seite"] .se-zeile { display: grid; grid-template-columns: 56px minmax(0, 1fr) 96px 44px; column-gap: 12px; align-items: center; padding-inline: 20px; }
  .app[data-layout="seite"] .se-spalten { min-height: 48px; font-size: 13px; font-weight: 500; letter-spacing: 0.4px; text-transform: uppercase; color: var(--text2); border-bottom: 1px solid var(--divider); }
  .app[data-layout="seite"] .se-spalten .c-nr { text-align: center; }
  .app[data-layout="seite"] .se-spalten .c-dauer, .app[data-layout="seite"] .se-dauer { text-align: right; }
  .app[data-layout="seite"] .se-zeile { min-height: 64px; }
  .app[data-layout="seite"] .se-spalten + .se-zeile { border-top: 0; }
  .app[data-layout="seite"] .se-zeile:hover { background: var(--primary-soft); }
  .app[data-layout="seite"] .se-zeile .se-num { width: auto; font-size: 15px; font-variant-numeric: tabular-nums; }
  .app[data-layout="seite"] .se-dauer { display: block; color: var(--text2); font-size: 15px; font-variant-numeric: tabular-nums; }
  .app[data-layout="seite"] .se-meta-voll { display: none; }
  .app[data-layout="seite"] .se-meta-kap { display: block; }
  .app[data-layout="seite"] .se-zeile .se-more { margin-left: 0; }
  .app[data-layout="seite"] .se-zeile:hover .se-more { background: var(--card); }
  .se-grund { display: block; margin-top: 2px; }
  .note .se-grund:first-of-type { margin-top: 4px; }
  .se-kopfzeile { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin: 8px 0 4px; }
  .se-abschnitt { font-size: 20px; font-weight: 500; margin: 8px 0; }
  .se-karte { background: var(--card); border-radius: var(--r-card); box-shadow: 0 1px 3px var(--shadow); padding: 4px 16px; margin: 4px 0 8px; min-width: 0; }
  .se-sfeld { width: 100%; min-height: 48px; border-radius: 24px; border: 1px solid var(--line); background: var(--card); color: var(--text); padding: 0 16px; margin: 4px 0 8px; }
  .se-zeile { padding: 8px 0; min-height: 64px; }
  .se-zeile .grow { gap: 1px; }
  .se-num { width: 28px; text-align: center; color: var(--text2); font-weight: 500; flex: none; }
  .se-ok { color: var(--ok); display: flex; align-items: center; gap: 4px; }
  .se-ok svg { fill: currentColor; flex: none; }
  .se-ord { min-width: 44px; min-height: 44px; width: 44px; height: 44px; border-radius: 12px; border: 0; background: var(--primary-soft); color: var(--primary-ink); font-size: 16px; flex: none; }
  .se-ord:disabled { opacity: 0.4; cursor: default; }
  .se-mehr { justify-content: center; margin: 12px 0; }
  .se-leer .btns { justify-content: center; }
  .se-stack { display: grid; gap: 8px; }
  .se-apart { margin-top: 24px; padding-top: 16px; border-top: 1px solid var(--divider); }
  .se-apart .btn.link { background: none; border: 0; padding: 0 8px; min-height: 44px; color: var(--danger); }
  .se-opt { width: 100%; min-height: 48px; border: 1px solid var(--line); border-radius: var(--r-card); background: var(--card); display: flex; align-items: center; justify-content: space-between; padding: 0 16px; text-align: left; }
  .se-opt[aria-pressed="true"], .se-opt[aria-checked="true"] { background: var(--primary-soft); border-color: var(--primary-ink); }
  .se-opt .grow { display: grid; gap: 2px; padding: 8px 0; }
  .se-opt svg { width: 22px; height: 22px; fill: var(--primary-ink); }
  .se-opt-zeile { display: grid; gap: 2px; text-align: center; justify-items: center; }
  .se-opt-zeile svg { width: 20px; height: 20px; margin-right: 6px; vertical-align: middle; fill: currentColor; }
  .se-feld { display: grid; gap: 6px; margin: 8px 0; }
  .se-feld label { font-weight: 500; }
  .se-feld input { min-height: 48px; border-radius: 12px; border: 1px solid var(--line); background: var(--card); color: var(--text); padding: 0 14px; width: 100%; }
  .se-fehl { margin: 0; color: var(--danger); font-weight: 500; }
  .se-wahl { display: grid; margin-top: 4px; }
  .se-wrow { width: 100%; min-height: 64px; display: flex; align-items: center; gap: 12px; padding: 8px 0; border: 0; border-top: 1px solid var(--divider); background: none; text-align: left; color: inherit; }
  .se-wrow:first-child { border-top: 0; }
  .se-wrow:active { background: var(--primary-soft); }
  .se-wrow .grow { flex: 1; min-width: 0; display: grid; overflow-wrap: anywhere; }
  .se-wrow .nm { font-weight: 500; }
  .se-chev { flex: none; width: 24px; height: 24px; display: grid; place-items: center; color: var(--text2); }
  .se-chev svg { width: 24px; height: 24px; fill: currentColor; display: block; }
  .se-wlaedt, .se-wleer { padding: 12px 4px; }
  ${coverStil()}
  ${blattStil()}
`;
