/* Tests Ladeschutz und „lädt“/„am Strom“ (Paket LS3, Design Akku-Ladeschutz 6 und 9, ha-oberflaeche.md 5.1.1 und 5.1.2).
 * Aufruf (ganze Suite): node --test homeassistant/tests/frontend/*.test.mjs (der Ordner-Aufruf startet nur die Panel-Tests aus index.js).
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { seite, geheZu, weg, warte, MIT_DOM } from './dom-helfer.mjs';
import { FAEHIGKEITEN, FAEHIGKEITEN_V11 } from './mock-hass.mjs';

const { statusSatz, akkuArt, GERAETE_SEITE, fehlerText } = await import('../../custom_components/tobibox/frontend/texte.js');
const G = await import('../../custom_components/tobibox/frontend/seiten/geraete.js');

const MIT = [...FAEHIGKEITEN, ...FAEHIGKEITEN_V11, 'ladeschutz'];
const OHNE = [...FAEHIGKEITEN, ...FAEHIGKEITEN_V11];
const T = GERAETE_SEITE.box.ladeschutz;
const ECHO = { soll: 'an', bis: null, abgelaufen: false, an: true, ist: true, notregel: false };

async function boxSeite({ faehigkeiten = MIT, ...opts } = {}) {
  const s = await seite({ faehigkeiten, hash: '#start', ...opts });
  await geheZu(s, '#geraete');
  await s.flush(10);
  return s;
}
const box = (s, id = 'kueche') => structuredClone(s.m.backend.boxen.find((b) => b.box === id));
async function sende(s, teil, id = 'kueche') {
  const { ereignisse, ...rest } = { ...box(s, id), ...teil }; // eslint-disable-line no-unused-vars
  s.m.emit('boxen', 'geaendert', rest);
  await s.flush(10);
}
/* Küche online mit Status; `st` überschreibt Felder des Status, `extra` Felder der Box. */
const zeige = (s, st = {}, extra = {}) => sende(s, {
  anzeige: 'Küche', online: true, ...extra,
  status: { ...box(s).status, zustand: 'bereit', akku_prozent: 80, lader: true, ...st },
});
const oeffne = async (s) => { await geheZu(s, '#box-kueche'); await s.flush(10); };
const akku = (s) => s.q('[data-zeile="akku"] .v').textContent.trim();
const neben = (s) => s.q('a.gstatus[data-box="kueche"] [data-nebentext]')?.textContent.trim() ?? '';
const nebenDetail = (s) => s.q('main .gstatus [data-nebentext]')?.textContent.trim() ?? '';
const zeile = (s) => s.q('[data-zeile="ladeschutz"]');
const knopf = (s, w) => s.q(`[data-zeile="ladeschutz"] .seg2 [data-wert="${w}"]`);
const gedrueckt = (s) => s.qa('[data-zeile="ladeschutz"] .seg2 button').filter((b) => b.getAttribute('aria-pressed') === 'true').map((b) => b.dataset.wert);
const hinweis = (s, art) => s.q(`[data-ladeschutz-hinweis="${art}"]`)?.textContent.trim() ?? null;
const cmd = (s) => s.m.aufrufe('tobibox/box/ladeschutz_setzen').map(({ box, modus }) => ({ box, modus }));
const klick = async (s, el) => { el.click(); await warte(20); await s.flush(10); };

/* ------------------------------------------------------------------ „lädt“ / „am Strom“ / alte Box */

test('akkuArt(): lädt nur bei laedt = true; am Strom bei Strom und false/null; ohne Feld die alte Anzeige', () => {
  assert.equal(akkuArt(true, true), 'laedt');
  assert.equal(akkuArt(true, false), 'strom');
  assert.equal(akkuArt(true, null), 'strom');
  assert.equal(akkuArt(true, undefined), 'laedt', 'alte Box: Strom heißt wie bisher „lädt“');
  assert.equal(akkuArt(false, undefined), 'nichts');
  assert.equal(akkuArt(false, false), 'nichts');
  assert.equal(akkuArt(false, null), 'nichts');
  assert.equal(akkuArt(undefined, undefined), 'nichts');
  assert.equal(akkuArt(false, true), 'laedt', 'die Box meldet es ausdrücklich');
});

test('statusSatz(): „lädt“, „am Strom“, ohne Strom, alte Box; die Warnung hängt nur an lader = false', () => {
  const b = { anzeige: 'Box 1', online: true, zustand: 'bereit', akku_prozent: 64 };
  assert.equal(statusSatz({ ...b, lader: true, laedt: true }).nebentext, 'Akku 64 %, lädt.');
  assert.equal(statusSatz({ ...b, akku_prozent: 80, lader: true, laedt: false }).nebentext, 'Akku 80 %, am Strom.');
  assert.equal(statusSatz({ ...b, akku_prozent: 80, lader: true, laedt: null }).nebentext, 'Akku 80 %, am Strom.');
  assert.equal(statusSatz({ ...b, akku_prozent: 80, lader: false, laedt: null }).nebentext, 'Akku 80 %.');
  assert.equal(statusSatz({ ...b, lader: true }).nebentext, 'Akku 64 %, lädt.', 'alte Box (kein Feld laedt): wie heute');
  for (const zustand of ['spielt', 'pausiert']) {
    assert.equal(statusSatz({ ...b, zustand, serie: 'S', folge: 'F', lader: true, laedt: false }).nebentext, 'Akku 64 %, am Strom.');
  }
  // Warnung: nur lader = false, nie vom Feld laedt abhängig
  const leer = { ...b, akku_prozent: 15 };
  assert.equal(statusSatz({ ...leer, lader: false, laedt: false }).warnung, true);
  assert.equal(statusSatz({ ...leer, lader: false, laedt: null }).nebentext, 'Akku fast leer (15 %). Bitte laden.');
  const strom = statusSatz({ ...leer, lader: true, laedt: false });
  assert.equal(strom.warnung, false, 'Strom am Eingang: keine Warnung, auch wenn die Box nicht lädt');
  assert.equal(strom.nebentext, 'Akku 15 %, am Strom.');
  assert.equal(statusSatz({ ...leer, lader: true, laedt: true }).warnung, false);
});

test('Status-Karte (Geräte) und Box-Detail: lädt, am Strom, ohne Strom, alte Box', MIT_DOM, async () => {
  const s = await boxSeite();
  await zeige(s, { akku_prozent: 64, lader: true, laedt: true });
  assert.equal(neben(s), 'Akku 64 %, lädt.');
  await zeige(s, { akku_prozent: 80, lader: true, laedt: false });
  assert.equal(neben(s), 'Akku 80 %, am Strom.');
  await zeige(s, { akku_prozent: 80, lader: true, laedt: null });
  assert.equal(neben(s), 'Akku 80 %, am Strom.');
  await zeige(s, { akku_prozent: 80, lader: false, laedt: null });
  assert.equal(neben(s), 'Akku 80 %.');
  await zeige(s, { akku_prozent: 80, lader: true }); // Feld fehlt: alte Box
  assert.equal(neben(s), 'Akku 80 %, lädt.');
  await zeige(s, { akku_prozent: 15, lader: false, laedt: false });
  assert.equal(neben(s), 'Akku fast leer (15 %). Bitte laden.');
  assert.ok(s.q('a.gstatus[data-box="kueche"] .warnl'));

  await oeffne(s);
  const fall = [
    [{ akku_prozent: 64, lader: true, laedt: true }, '64 %, lädt', 'Akku 64 %, lädt.'],
    [{ akku_prozent: 80, lader: true, laedt: false }, '80 %, am Strom', 'Akku 80 %, am Strom.'],
    [{ akku_prozent: 80, lader: true, laedt: null }, '80 %, am Strom', 'Akku 80 %, am Strom.'],
    [{ akku_prozent: 80, lader: false, laedt: null }, '80 %', 'Akku 80 %.'],
    [{ akku_prozent: 80, lader: true }, '80 %, lädt', 'Akku 80 %, lädt.'],
  ];
  for (const [st, zeileText, karteText] of fall) {
    await zeige(s, st);
    assert.equal(akku(s), zeileText);
    assert.equal(nebenDetail(s), karteText);
  }
  weg();
});

/* ------------------------------------------------------------------ Zeile: Fähigkeit, Knöpfe, Hervorhebung */

test('Ladeschutz: ohne Fähigkeit keine Zeile, auch mit Soll und Echo', MIT_DOM, async () => {
  const s = await boxSeite({ faehigkeiten: OHNE });
  await zeige(s, { ladeschutz: ECHO, laedt: true }, { ladeschutz_soll: { soll: 'an', bis: null } });
  await oeffne(s);
  assert.equal(zeile(s), null);
  assert.ok(!s.q('main').textContent.includes('Ladeschutz'));
  assert.equal(akku(s), '80 %, lädt', 'die Akku-Zeile bleibt');
  weg();
});

test('Ladeschutz: drei Knöpfe An · 24 Stunden aus · Aus, hervorgehoben ist das Soll aus ladeschutz_soll', MIT_DOM, async () => {
  const s = await boxSeite();
  await zeige(s, { ladeschutz: ECHO }, { ladeschutz_soll: { soll: 'an', bis: null } });
  await oeffne(s);
  assert.ok(zeile(s));
  assert.ok(zeile(s).textContent.includes('Ladeschutz (lädt nur bis etwa 80 %)'));
  assert.deepEqual(s.qa('[data-zeile="ladeschutz"] .seg2 button').map((b) => b.textContent.trim()), ['An', '24 Stunden aus', 'Aus']);
  assert.deepEqual(gedrueckt(s), ['an']);
  assert.ok(zeile(s).previousElementSibling.matches('[data-zeile="akku"]'), 'unter der Zeile Akku');
  await zeige(s, { ladeschutz: ECHO }, { ladeschutz_soll: { soll: 'aus_bis', bis: Math.floor(Date.now() / 1000) + 3600 } });
  assert.deepEqual(gedrueckt(s), ['aus_24h']);
  await zeige(s, { ladeschutz: ECHO }, { ladeschutz_soll: { soll: 'aus', bis: null } });
  assert.deepEqual(gedrueckt(s), ['aus']);
  assert.equal(s.q('[data-ladeschutz-aus]'), null, 'der Satz „Aus bis …“ steht nur bei 24 Stunden');
  weg();
});

test('Ladeschutz: ein Tipp sendet Befehl 69 mit dem richtigen modus; die Wahl folgt dem Ereignis; nur diese Box', MIT_DOM, async () => {
  const s = await boxSeite();
  await zeige(s, { ladeschutz: ECHO }, { ladeschutz_soll: { soll: 'an', bis: null } });
  await oeffne(s);
  await klick(s, knopf(s, 'aus'));
  assert.deepEqual(cmd(s), [{ box: 'kueche', modus: 'aus' }]);
  assert.deepEqual(gedrueckt(s), ['aus'], 'Ereignis boxen.geaendert setzt das neue Soll');
  await klick(s, knopf(s, 'aus_24h'));
  assert.deepEqual(cmd(s)[1], { box: 'kueche', modus: 'aus_24h' });
  assert.deepEqual(gedrueckt(s), ['aus_24h']);
  assert.equal(s.m.backend.boxen[0].ladeschutz_soll.soll, 'aus_bis');
  await klick(s, knopf(s, 'an'));
  assert.deepEqual(cmd(s)[2], { box: 'kueche', modus: 'an' });
  assert.deepEqual(gedrueckt(s), ['an']);
  await klick(s, knopf(s, 'an')); // schon gewählt: nichts senden
  assert.equal(s.m.aufrufe('tobibox/box/ladeschutz_setzen').length, 3);
  weg();
});

test('Ladeschutz: ein Benutzer ohne Administratorrecht (Recht alltag) kann umstellen', MIT_DOM, async () => {
  const s = await boxSeite({ istAdmin: false });
  await zeige(s, { ladeschutz: ECHO }, { ladeschutz_soll: { soll: 'an', bis: null } });
  await oeffne(s);
  assert.ok(!knopf(s, 'aus').disabled);
  await klick(s, knopf(s, 'aus'));
  assert.deepEqual(cmd(s), [{ box: 'kueche', modus: 'aus' }]);
  weg();
});

test('Ladeschutz: Fehler wird als Meldung gezeigt, das Soll bleibt, danach geht es wieder', MIT_DOM, async () => {
  const s = await boxSeite();
  await zeige(s, { ladeschutz: ECHO }, { ladeschutz_soll: { soll: 'an', bis: null } });
  await oeffne(s);
  s.m.failNext('tobibox/box/ladeschutz_setzen', 'box_unbekannt');
  await klick(s, knopf(s, 'aus'));
  assert.ok(s.q('.toast.err[role="alert"] .tmsg').textContent.startsWith(fehlerText('box_unbekannt')), 'Meldung wie im Bestand (Administratoren sehen zusätzlich den Code)');
  assert.deepEqual(gedrueckt(s), ['an']);
  assert.ok(!knopf(s, 'aus').disabled, 'das Segment ist wieder frei');
  await klick(s, knopf(s, 'aus'));
  assert.deepEqual(gedrueckt(s), ['aus']);
  weg();
});

test('Ladeschutz: während der Befehl läuft, ist das Segment gesperrt', MIT_DOM, async () => {
  const s = await boxSeite();
  await zeige(s, { ladeschutz: ECHO }, { ladeschutz_soll: { soll: 'an', bis: null } });
  await oeffne(s);
  knopf(s, 'aus').click();
  knopf(s, 'aus_24h').click(); // zweiter Tipp im selben Takt
  await warte(20); await s.flush(10);
  assert.equal(s.m.aufrufe('tobibox/box/ladeschutz_setzen').length, 1);
  weg();
});

/* ------------------------------------------------------------------ „Aus bis …“ */

test('ladeschutzAusText(): heute, morgen, sonst Datum; nur bei aus_bis (nach der Uhr des Geräts)', () => {
  const jetzt = new Date(2026, 11, 2, 14, 0, 0); // Ortszeit des Geräts
  const bis = (d, h, m) => Math.floor(new Date(2026, 11, d, h, m, 0).getTime() / 1000);
  const b = (soll, bisWert) => ({ ladeschutz_soll: { soll, bis: bisWert } });
  assert.equal(G.ladeschutzAusText(b('aus_bis', bis(2, 15, 10)), jetzt), 'Aus bis heute, 15:10 Uhr, dann wieder an.');
  assert.equal(G.ladeschutzAusText(b('aus_bis', bis(3, 9, 5)), jetzt), 'Aus bis morgen, 9:05 Uhr, dann wieder an.');
  assert.equal(G.ladeschutzAusText(b('aus_bis', bis(3, 13, 59)), jetzt), 'Aus bis morgen, 13:59 Uhr, dann wieder an.');
  assert.equal(G.ladeschutzAusText(b('aus_bis', bis(5, 8, 0)), jetzt), 'Aus bis 05.12., 8:00 Uhr, dann wieder an.');
  assert.equal(G.ladeschutzAusText(b('an', null), jetzt), '');
  assert.equal(G.ladeschutzAusText(b('aus', null), jetzt), '');
  assert.equal(G.ladeschutzAusText(b('aus_bis', null), jetzt), '');
  assert.equal(G.ladeschutzAusText({}, jetzt), '');
});

test('Ladeschutz: bei 24 Stunden aus steht „Aus bis heute/morgen, … Uhr, dann wieder an.“ in der Zeile', MIT_DOM, async () => {
  const s = await boxSeite();
  const bis = new Date(Date.now() + 3600000);
  await zeige(s, { ladeschutz: ECHO }, { ladeschutz_soll: { soll: 'aus_bis', bis: Math.floor(bis.getTime() / 1000) } });
  await oeffne(s);
  const text = s.q('[data-ladeschutz-aus]').textContent.trim();
  const tag = bis.getDate() === new Date().getDate() ? 'heute' : 'morgen';
  assert.equal(text, `Aus bis ${tag}, ${bis.getHours()}:${String(bis.getMinutes()).padStart(2, '0')} Uhr, dann wieder an.`);
  weg();
});

/* ------------------------------------------------------------------ Hinweise */

test('ladeschutzHinweise(): reine Regeln (abweichend offline/online, ≥ 1 Minute, ist = null, notregel, alte Box)', () => {
  const soll = { soll: 'aus', bis: null };
  const b = (echo, online = true) => ({ online, ladeschutz_soll: soll, status: { ladeschutz: echo } });
  const abw = { ...ECHO, soll: 'an' };
  const gleich = { ...ECHO, soll: 'aus', bis: null };
  const arten = (box, seit = null, jetzt = 1e9) => G.ladeschutzHinweise(box, 'Box 1', seit, jetzt).map((h) => h.art);
  assert.equal(G.ladeschutzAbweichung(b(abw)), true);
  assert.equal(G.ladeschutzAbweichung(b(gleich)), false);
  assert.equal(G.ladeschutzAbweichung(b({ ...gleich, soll: 'aus_bis', bis: 5 })), true);
  assert.deepEqual(arten(b(abw, false)), ['uebernommen']);
  assert.deepEqual(arten(b(abw, true), null), [], 'online, noch nicht beobachtet: kein Hinweis');
  assert.deepEqual(arten(b(abw, true), 1e9 - 30000), [], 'unter einer Minute: kein Hinweis');
  assert.deepEqual(arten(b(abw, true), 1e9 - 61000), ['noch_nicht']);
  assert.deepEqual(arten(b(gleich, true), 1e9 - 61000), []);
  assert.deepEqual(arten(b({ ...gleich, ist: null })), ['meldet_nicht']);
  assert.deepEqual(arten(b({ ...gleich, notregel: true })), ['notregel']);
  assert.equal(G.ladeschutzHinweise(b({ ...gleich, notregel: true }), 'Box 1')[0].warn, true);
  assert.deepEqual(arten(b({ ...abw, ist: null, notregel: true }, false)), ['uebernommen', 'meldet_nicht', 'notregel'], 'feste Reihenfolge');
  assert.deepEqual(arten({ online: false, ladeschutz_soll: soll, status: { akku_prozent: 50 } }), [], 'alte Box ohne Feld ladeschutz: keine Hinweise');
  assert.deepEqual(arten({ online: false, ladeschutz_soll: soll, status: null }), []);
  assert.deepEqual(arten({ online: true, ladeschutz_soll: soll, status: { ladeschutz: { ...gleich, ist: undefined } } }), [], 'ist fehlt: nicht „null“');
});

test('Hinweis „Wird übernommen, sobald Küche online ist.“ bei Abweichung und Box offline', MIT_DOM, async () => {
  const s = await boxSeite();
  await zeige(s, { ladeschutz: ECHO }, { online: false, ladeschutz_soll: { soll: 'aus', bis: null } });
  await oeffne(s);
  assert.equal(hinweis(s, 'uebernommen'), 'Wird übernommen, sobald Küche online ist.');
  assert.equal(hinweis(s, 'noch_nicht'), null);
  weg();
});

test('Hinweis „Noch nicht übernommen.“ erst nach einer Minute Abweichung bei Box online; weg, sobald das Echo stimmt', MIT_DOM, async () => {
  const s = await boxSeite();
  await zeige(s, { ladeschutz: ECHO }, { ladeschutz_soll: { soll: 'an', bis: null } });
  let jetzt = Date.parse('2026-12-02T12:00:00Z');
  await geheZu(s, '#box-kueche');
  s.el._seiten.box.status.jetzt = () => new Date(jetzt);
  s.el._seiten.box.status.ladeschutzSeit = new Map();
  await zeige(s, { ladeschutz: ECHO }, { ladeschutz_soll: { soll: 'aus', bis: null } }); // Abweichung beginnt
  assert.equal(hinweis(s, 'noch_nicht'), null);
  jetzt += 59000; s.el.requestUpdate(); await s.flush(10);
  assert.equal(hinweis(s, 'noch_nicht'), null, 'noch keine Minute');
  jetzt += 2000; s.el.requestUpdate(); await s.flush(10);
  assert.equal(hinweis(s, 'noch_nicht'), 'Noch nicht übernommen.');
  assert.equal(hinweis(s, 'uebernommen'), null);
  await zeige(s, { ladeschutz: { ...ECHO, soll: 'aus', an: false } }, { ladeschutz_soll: { soll: 'aus', bis: null } }); // die Box übernimmt
  assert.equal(hinweis(s, 'noch_nicht'), null);
  weg();
});

test('Hinweis „Küche meldet den Ladeschutz nicht.“ bei ist = null; ist = false oder true: keiner', MIT_DOM, async () => {
  const s = await boxSeite();
  await zeige(s, { ladeschutz: { ...ECHO, ist: null } }, { ladeschutz_soll: { soll: 'an', bis: null } });
  await oeffne(s);
  assert.equal(hinweis(s, 'meldet_nicht'), 'Küche meldet den Ladeschutz nicht.');
  await zeige(s, { ladeschutz: { ...ECHO, ist: false } }, { ladeschutz_soll: { soll: 'an', bis: null } });
  assert.equal(hinweis(s, 'meldet_nicht'), null);
  weg();
});

test('Hinweis bei Notregel: „Ladeschutz ausgesetzt: …“ in Orange (Klasse warnl)', MIT_DOM, async () => {
  const s = await boxSeite();
  await zeige(s, { ladeschutz: { ...ECHO, notregel: true, an: false } }, { ladeschutz_soll: { soll: 'an', bis: null } });
  await oeffne(s);
  const el = s.q('[data-ladeschutz-hinweis="notregel"]');
  assert.equal(el.textContent.trim(), 'Ladeschutz ausgesetzt: Der Akku wurde am Strom leerer. Bitte ansehen.');
  assert.ok(el.classList.contains('warnl'));
  await zeige(s, { ladeschutz: ECHO }, { ladeschutz_soll: { soll: 'an', bis: null } });
  assert.equal(hinweis(s, 'notregel'), null);
  weg();
});

test('Alte Box (Status ohne Feld ladeschutz): die Zeile steht, aber ohne Hinweise', MIT_DOM, async () => {
  const s = await boxSeite();
  await zeige(s, {}, { ladeschutz_soll: { soll: 'aus', bis: null } });
  await oeffne(s);
  assert.ok(zeile(s));
  assert.deepEqual(gedrueckt(s), ['aus']);
  assert.equal(s.qa('[data-ladeschutz-hinweis]').length, 0);
  weg();
});

test('Texte: alle Ladeschutz-Texte stehen in texte.js', () => {
  assert.equal(T.label, 'Ladeschutz (lädt nur bis etwa 80 %)');
  assert.deepEqual([T.an, T.aus_24h, T.aus], ['An', '24 Stunden aus', 'Aus']);
  assert.equal(GERAETE_SEITE.box.akku_am_strom, '{prozent} %, am Strom');
});
