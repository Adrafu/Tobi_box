/* Box-Detailseite `#box-<id>` (Design 5.1.2, Paket A7b).
 *
 * Für alle: oben „‹ Geräte“, Überschrift = Name der Box, dieselbe Status-Karte wie auf „Geräte“ (ohne Link), darunter die Zeilen
 * Verbindung, Akku und „Läuft gerade“. Nur für Administratoren folgt die Überschrift „Technik“ mit dem Link
 * „Technik zu dieser Box“ auf `#technik-box-<id>`; den Inhalt dieser Seite baut A12/A13. Die Daten kommen live aus dem Speicher der
 * App (`boxen/list` und Ereignisse; das Feld `ereignisse` bleibt Administratoren vorbehalten und wird hier nicht gezeigt).
 * Schnittstelle zur App: siehe bausteine.js.
 */
import { html, nothing, ic, segment } from '../bausteine.js';
import { GERAETE_SEITE, SEITE, fuellen, akkuArt } from '../texte.js';
import { BoxStatus, boxKarte, LADESCHUTZ_MODI, ladeschutzModus, ladeschutzAusText, ladeschutzHinweise } from './geraete.js';

class BoxSeite {
  constructor(ctx) {
    this.ctx = ctx;
    this.status = new BoxStatus(ctx);
    this.id = null;
    this._lsBusy = false; // Ladeschutz: ein Befehl läuft, das Segment ist gesperrt
  }

  betreten(route) {
    this.id = route?.id ?? null;
    this.status.zuruecksetzen();
  }

  verlassen() { this.status.stoppen(); }

  nachRender() {
    const box = this.ctx.boxen()[this.id];
    if (box) this.status.beobachte([box]);
  }

  /* Befehl 69. Die Wahl in der Zeile folgt `ladeschutz_soll` aus `boxen.geaendert`; bei Fehler bleibt der alte Stand stehen. */
  async ladeschutzSetzen(box, modus) {
    if (this._lsBusy || modus === ladeschutzModus(box)) return;
    this._lsBusy = true;
    this.ctx.neuZeichnen();
    try {
      await this.ctx.api('tobibox/box/ladeschutz_setzen', { box: box.box, modus });
    } catch (err) {
      this.ctx.meldeFehler(this.ctx.fehlerText(err?.code || 'unknown_error'));
    } finally {
      this._lsBusy = false;
      this.ctx.neuZeichnen();
    }
  }

  _ladeschutzZeile(box, d) {
    const T = GERAETE_SEITE.box.ladeschutz;
    const modus = ladeschutzModus(box);
    const aus = ladeschutzAusText(box, this.status.jetzt());
    const hinweise = ladeschutzHinweise(box, d.anzeige, this.status.ladeschutzSeit.get(box.box) ?? null, this.status.jetzt().getTime());
    const namen = { an: T.an, aus_24h: T.aus_24h, aus: T.aus };
    return html`<div class="gz gls" data-zeile="ladeschutz"><span class="k" id="gls-label">${T.label}</span>
      ${segment({ label: T.label, optionen: LADESCHUTZ_MODI.map((m) => ({ label: namen[m], wert: m })), wert: modus, aus: this._lsBusy, onWahl: (m) => this.ladeschutzSetzen(box, m) })}
      ${aus ? html`<div class="muted" data-ladeschutz-aus>${aus}</div>` : nothing}
      ${hinweise.map((h) => html`<div class=${h.warn ? 'warnl' : 'muted'} data-ladeschutz-hinweis=${h.art}>${h.text}</div>`)}</div>`;
  }

  render(route) {
    const { ctx } = this;
    const id = route?.id ?? this.id; // render läuft vor betreten, wenn die Seite zum ersten Mal erscheint
    const zurueck = html`<a class="back" href="#geraete">${SEITE.zurueck.geraete}</a>`;
    const box = ctx.boxen()[id];
    if (!box) {
      return html`${zurueck}<h2>${SEITE.seiten.box}</h2>
        <div class="note warn" data-zustand="box-fehlt"><strong>${GERAETE_SEITE.box_nicht_da}</strong>
          <div class="btns"><a class="btn" href="#geraete">${GERAETE_SEITE.zu_den_geraeten}</a></div></div>`;
    }
    const d = this.status.daten(box);
    const T = GERAETE_SEITE.box;
    const verbindung = d.online === true ? T.online
      : d.online === false ? (d.zuletzt ? fuellen(T.aus, { zeit: d.zuletzt }) : T.aus_ohne_zeit)
        : T.nie;
    const art = akkuArt(d.lader, d.laedt);
    const akku = d.akku === null ? T.akku_unbekannt : fuellen(art === 'laedt' ? T.akku_laedt : art === 'strom' ? T.akku_am_strom : T.akku_ohne_laden, { prozent: d.akku });
    const laeuft = d.serieName ? `${d.serieName}${d.folge ? ` · ${d.folge}` : ''}` : T.nichts;
    return html`${zurueck}<h2>${d.anzeige}</h2>
      ${boxKarte(d, { link: false })}
      <div class="gkarte gdetail" data-box-zeilen>
        <div class="gz" data-zeile="verbindung"><span class="k">${T.verbindung}</span><span class="v">${verbindung}</span></div>
        <div class="gz" data-zeile="akku"><span class="k">${T.akku}</span><span class="v">${akku}</span></div>
        ${ctx.faehig('ladeschutz') ? this._ladeschutzZeile(box, d) : nothing}
        <div class="gz" data-zeile="laeuft"><span class="k">${T.laeuft}</span><span class="v">${laeuft}</span></div>
      </div>
      ${ctx.admin ? html`<h2 class="technik" data-abschnitt="technik">${T.technik}</h2>
        <a class="gkarte glink" href=${`#technik-box-${box.box}`} data-technik-link>${T.technik_link}<span class="chev" aria-hidden="true">${ic('chev', 24)}</span></a>` : nothing}`;
  }
}

export const erzeuge = (ctx) => new BoxSeite(ctx);
export const stil = null; // Karte und Zeilen bringt seiten/geraete.js mit
