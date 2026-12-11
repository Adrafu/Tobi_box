/* Tests der Serienseite (AP A8, Design 5.3, 5.9, 10). Aufruf: node --test homeassistant/tests/frontend
 *
 * Backend aus mock-hass.mjs: s1 „Die drei ???“ (3 Folgen, ein Tobie „Anna“ auf der Serie, ein Tobie ohne Namen auf der zweiten Folge),
 * s2 „Bibi Blocksberg“ (bitte ansehen), s3 „Überraschung“. Dazu je Test Beispiele: lange Serie, Einzeltitel, Hörbuch, leere Serie.
 * Geprüft: Kopf, Folgenliste, Einzeltitel, Umbenennen, Art, Verschieben, Papierkorb mit Rückfrage, Admin-Menüpunkte, „Das ist richtig“,
 * Fehlerfälle (stand_veraltet, tobies_betroffen, nicht gefunden).
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { seite, geheZu, weg, warte, tippe, taste, MIT_DOM } from './dom-helfer.mjs';
import { FAEHIGKEITEN } from './mock-hass.mjs';

const { tobiesDerSerie, tobiesSatz, gruendeTexte, brauchtPruefung, folgenMeta, folgenMetaTeile, SICHTBAR } = await import('../../custom_components/tobibox/frontend/seiten/serie.js');
const { SERIE, GRUENDE, FEHLER } = await import('../../custom_components/tobibox/frontend/texte.js');

const folge = (name, anzeige, extra = {}) => ({ name, anzeige, nummer: null, datum: null, art: 'datei', tracks: 1, groesse_bytes: 5 * 1048576, pruefung: 'ok', hinweis: null, pruefen: false, pruefen_gruende: [], tobies: [], ...extra });

/* Beispiele zusätzlich zum Grundbestand des Mocks. */
function beispiele(m) {
  const b = m.backend.serien;
  b.lang = { id: 'lang', name: 'Lange Serie', typ: 'normal', ordner: 'Lange', pruefen: false, hinweise: [], art: 'hoerspiel', dauer_s: 45 * 1500, cover_stand: null,
    folgen: Array.from({ length: 45 }, (_, i) => folge(`f${String(i + 1).padStart(2, '0')}.mp3`, `Folge ${i + 1}`, { nummer: i + 1 })) };
  b.lied = { id: 'lied', name: 'Wiegenlied', typ: 'normal', ordner: 'Wiegenlied', pruefen: false, hinweise: [], art: 'musik', einzeln: true, dauer_s: 66, cover_stand: null, folgen: [folge('wiegenlied.mp3', 'Wiegenlied')] };
  b.buch = { id: 'buch', name: 'Das große Buch', typ: 'normal', ordner: 'Buch', pruefen: false, hinweise: [], art: 'hoerbuch', dauer_s: 34800, kapitel_anzahl: 14, cover_stand: null,
    folgen: [folge('buch', 'Das große Buch', { art: 'ordner', tracks: 14, dauer_s: 34800 })] };
  b.leer = { id: 'leer', name: 'Leere Sammlung', typ: 'normal', ordner: 'Leer', pruefen: false, hinweise: [], art: 'hoerspiel', folgen: [] };
  b.s1.cover_stand = 'ab12cd34';
}

async function oeffne(id = 's1', opts = {}) {
  const s = await seite({ hash: '', ...opts });
  beispiele(s.m);
  await geheZu(s, `#serie-${id}`);
  await s.flush(10);
  return s;
}

const hash = () => window.location.hash;
const blatt = (s) => s.q('dialog.blatt[open]');
const blattText = (s) => (blatt(s)?.textContent || '').replace(/\s+/g, ' ').trim();
const titelBlatt = (s) => s.q('dialog.blatt[open] #blatt-t')?.textContent.trim();
const punkt = (s, id) => s.q(`dialog.blatt[open] [data-menue="${id}"]`);
const punkte = (s) => s.qa('dialog.blatt[open] [data-menue]').map((x) => x.dataset.menue);
const leisteKnopf = (s, text) => s.qa('dialog.blatt[open] .knoepfe button').find((b) => b.textContent.trim() === text);
const toasts = (s) => s.qa('.toast .tmsg').map((x) => x.textContent);
const namen = (s) => s.qa('[data-folge] .nm').map((x) => x.textContent);
const klick = async (s, el) => { assert.ok(el, 'Element zum Klicken fehlt'); el.click(); await s.flush(10); };
const menue = (s) => klick(s, s.q('[data-menue-serie]'));
const folgeMenue = (s, name) => klick(s, s.q(`[data-folge="${name}"] [data-menue-folge]`));
const aufrufe = (s, typ) => s.m.aufrufe(`tobibox/${typ}`);
const ohneId = ({ id, type, ...rest }) => rest; // eslint-disable-line no-unused-vars
const standVon = async (s, id) => (await s.m.hass.connection.sendMessagePromise({ type: 'tobibox/serie/get', serie_id: id })).stand;

/* ------------------------------------------------------------------ reine Funktionen */

test('tobiesDerSerie und tobiesSatz: Serie und Folgen ohne Doppelte, Namen, Einzahl und Mehrzahl', () => {
  const s = { zuordnungen: [{ uid: 'A', name: 'Anna' }], folgen: [{ tobies: [{ uid: 'B', name: null }] }, { tobies: [{ uid: 'B', name: null }, { uid: 'A', name: 'Anna' }] }] };
  assert.deepEqual(tobiesDerSerie(s).map((t) => t.uid), ['A', 'B']);
  assert.deepEqual(tobiesDerSerie({}), []);
  assert.equal(tobiesSatz(SERIE.papierkorb.tobies, tobiesDerSerie(s)), '2 Tobies spielen dann nichts mehr: Anna, Tobie ohne Namen.');
  assert.equal(tobiesSatz(SERIE.papierkorb.tobies, [{ uid: 'A', name: 'Anna' }]), '1 Tobie spielt dann nichts mehr: Anna.');
  assert.equal(tobiesSatz(SERIE.papierkorb.tobies, []), '');
});

test('gruendeTexte und brauchtPruefung: Gründe aus Serie und Folgen, ohne Doppelte; ohne bekannten Grund der Rückfall', () => {
  const s = { pruefen: false, folgen: [{ pruefen: true, pruefen_gruende: ['tags_fehlen', 'nummer_doppelt'] }, { pruefen: true, pruefen_gruende: ['tags_fehlen'] }] };
  assert.equal(brauchtPruefung(s), true, 'auch nur eine Folge reicht');
  assert.deepEqual(gruendeTexte(s), [GRUENDE.tags_fehlen, GRUENDE.nummer_doppelt]);
  assert.deepEqual(gruendeTexte({ pruefen: true, folgen: [] }), [SERIE.ansehen.grund_sonst]);
  assert.deepEqual(gruendeTexte({ pruefen_gruende: ['gibt_es_nicht'], folgen: [] }), [SERIE.ansehen.grund_sonst]);
  assert.equal(brauchtPruefung({ pruefen: false, folgen: [{ pruefen: false }] }), false);
});

test('folgenMeta: nur, was das Backend kennt', () => {
  assert.equal(folgenMeta({}), '');
  assert.equal(folgenMeta({ dauer_s: 139 }), '2:19');
  assert.equal(folgenMeta({ dauer_s: 34800, art: 'ordner', tracks: 14 }), '9:40:00 · 14 Kapitel');
  assert.equal(folgenMeta({ art: 'ordner', tracks: 1 }), '', 'ein Track sind keine Kapitel');
  assert.equal(folgenMeta({ dauer_s: 60, kapitel: [{}, {}, {}] }), '1:00 · 3 Kapitel', 'die Kapitelliste geht vor');
  assert.equal(SICHTBAR, 20);
});

test('folgenMeta (B-068): Größe in MB, nur mit groesse_bytes', () => {
  assert.equal(folgenMeta({ dauer_s: 139, groesse_bytes: 48210433 }), '2:19 · 46 MB', 'R11-8: MB = 1 048 576 Byte, wie `groesse_mb` in bibliothek.py');
  assert.equal(folgenMeta({ groesse_bytes: 85 * 1048576 }), '85 MB');
  assert.equal(folgenMeta({ groesse_bytes: 1200 }), '1 MB', 'nie 0 MB');
  assert.equal(folgenMeta({ groesse_bytes: 1234567890 }), '1.177 MB');
  assert.equal(folgenMeta({ groesse_bytes: 0 }), '');
  assert.equal(folgenMeta({ dauer_s: 34800, art: 'ordner', tracks: 14, groesse_bytes: 300 * 1048576 }), '9:40:00 · 14 Kapitel · 300 MB');
  assert.equal(folgenMetaTeile({ groesse_bytes: 5 * 1048576 }).groesse, '5 MB');
});

/* ------------------------------------------------------------------ Kopf */

test('Herkunft (AM6): der Zurück-Knopf heißt und führt nach der Herkunft; ohne Herkunft Bibliothek; Serie → Serie → zurück', MIT_DOM, async () => {
  const s = await seite({ hash: '#bibliothek' });
  beispiele(s.m);
  await geheZu(s, '#serie-s1'); await s.flush(10);
  let z = s.q('a[data-zurueck]');
  assert.equal(z.textContent, '‹ Bibliothek'); assert.equal(z.getAttribute('href'), '#bibliothek');
  await geheZu(s, '#suche'); await s.flush(10);
  await geheZu(s, '#serie-s2'); await s.flush(10);
  z = s.q('a[data-zurueck]');
  assert.equal(z.textContent, '‹ Suche'); assert.equal(z.getAttribute('href'), '#suche');
  // Serie → Serie: Herkunft ist die vorige Serie, danach wieder die Suche (keine Schleife)
  await geheZu(s, '#serie-s1'); await s.flush(10);
  z = s.q('a[data-zurueck]');
  assert.equal(z.getAttribute('href'), '#serie-s2');
  await geheZu(s, '#serie-s2'); await s.flush(10);
  z = s.q('a[data-zurueck]');
  assert.equal(z.getAttribute('href'), '#suche', 'nach dem Zurück steht wieder die Suche darunter');
  // direkt geöffnet (Neuladen): keine Herkunft
  const t = await seite({ hash: '#serie-s1' }); await t.flush(10);
  assert.equal(t.q('a[data-zurueck]').textContent, '‹ Bibliothek');
  assert.equal(t.q('a[data-zurueck]').getAttribute('href'), '#bibliothek');
});

test('Kopf: „‹ Start“ (Herkunft), Menü, großes Cover, Titel und Untertitel; serie/get mit der Kennung; kein Player, keine Karte „Gespielt von“', MIT_DOM, async () => {
  const s = await oeffne('s1');
  assert.deepEqual(aufrufe(s, 'serie/get').map(ohneId).at(-1), { serie_id: 's1' });
  const zurueck = s.q('a[data-zurueck]');
  assert.equal(zurueck.textContent, '‹ Start', 'der Test beginnt auf dem Start');
  assert.equal(zurueck.getAttribute('href'), '#start');
  assert.equal(s.q('main h2').textContent, 'Die drei ???');
  assert.equal(s.q('[data-untertitel]').textContent, 'Hörspiel · 3 Folgen');
  const mehr = s.q('[data-menue-serie]');
  assert.equal(mehr.getAttribute('aria-label'), 'Mehr zu Die drei ???');
  assert.equal(mehr.getAttribute('aria-haspopup'), 'dialog');
  assert.ok(s.q('.cover.se-xl'), 'großes Cover');
  assert.equal(s.q('main button[data-reinhoeren], main [data-karte="gespielt"]'), null, 'Player und „Gespielt von“ kommen mit A8b und A9');
  assert.ok(!/\{[a-z_]+\}/.test(s.q('main').textContent), 'kein Platzhalter bleibt stehen');
  weg();
});

test('Kopf: das große Cover kommt aus `?groesse=gross` mit dem Stand; ohne Cover keine Anfrage', MIT_DOM, async () => {
  const s = await oeffne('s1');
  assert.ok(s.m.covers.some((p) => p === '/api/tobibox/cover/s1?groesse=gross&v=ab12cd34'), `Anfragen: ${s.m.covers}`);
  const bild = s.q('.cover.se-xl');
  assert.equal(bild.dataset.bild, '1');
  assert.match(bild.style.backgroundImage, /blob:mock-/);
  assert.equal(bild.querySelector('.bst').textContent, 'D', 'Platzhalter-Buchstabe darunter');
  await geheZu(s, '#serie-s2');
  await s.flush(8);
  assert.ok(!s.m.covers.some((p) => p.includes('/cover/s2')), 'kein cover_stand: nichts angefragt');
  assert.equal(s.q('.cover.se-xl').dataset.bild, undefined);
  weg();
});

test('Kopf: „Schon 18 % gehört · noch 21 Min.“ nur mit Hörstelle; Gesamtdauer im Untertitel', MIT_DOM, async () => {
  const s = await seite({ hash: '' });
  beispiele(s.m);
  s.m.backend.serien.s1.hoerstelle = { anteil: 0.18, rest_s: 1260, zeit: '2026-11-12T18:00:00Z', folge: 'folge-01.mp3' };
  s.m.backend.serien.s1.dauer_s = 3900;
  await geheZu(s, '#serie-s1');
  await s.flush(8);
  assert.equal(s.q('[data-fortschritt]'), null, 'AM16: die Zeile „Schon … gehört“ entfällt bei allen Arten');
  assert.equal(s.q('[data-untertitel]').textContent, 'Hörspiel · 3 Folgen · 1 Std. 5 Min.');
  weg();
});

test('Wechsel zwischen Serien: die zweite Seite zeigt sofort ihre Daten, nicht die der ersten', MIT_DOM, async () => {
  const s = await oeffne('s1');
  assert.equal(s.q('main h2').textContent, 'Die drei ???');
  await geheZu(s, '#serie-s2');
  assert.equal(s.q('main h2').textContent, 'Bibi Blocksberg');
  assert.deepEqual(namen(s), ['Hexen gibt es doch']);
  weg();
});

/* ------------------------------------------------------------------ Folgenliste */

test('Folgenliste: Abschnitt „Folgen“, je Zeile Nummer, Titel und ein „⋯“-Knopf von mindestens 44 px; die Zeile ist kein Link', MIT_DOM, async () => {
  const s = await oeffne('s1');
  assert.equal(s.q('.se-abschnitt').textContent, 'Folgen');
  assert.deepEqual(namen(s), ['Der Rabe', 'Das Gespensterschloss', 'Der Super-Papagei']);
  assert.deepEqual(s.qa('[data-folge] .se-num').map((x) => x.textContent), ['1', '2', '3']);
  const knoepfe = s.qa('[data-folge] [data-menue-folge]');
  assert.equal(knoepfe.length, 3);
  assert.equal(knoepfe[0].getAttribute('aria-label'), 'Mehr zu Der Rabe');
  assert.equal(knoepfe[0].getAttribute('aria-haspopup'), 'dialog');
  assert.equal(s.qa('[data-folge] a:not(.tb-chip)').length, 0, 'ohne die Chips der Tobies (A9) ist die Zeile kein Link');
  assert.equal(s.q('input[type="search"]'), null, 'unter 20 Folgen kein Suchfeld');
  assert.equal(s.q('[data-mehr]'), null);
  weg();
});

test('Folgenliste: Folgen-Nummer aus den Daten, Dauer, „· 14 Kapitel“ bei Ordner-Folgen, Fortschritt und „Fertig gehört“ nur mit Daten', MIT_DOM, async () => {
  const s = await seite({ hash: '' });
  beispiele(s.m);
  const f = s.m.backend.serien.s1.folgen;
  f[0].nummer = 7; f[0].dauer_s = 139;
  f[1].dauer_s = 600; f[1].hoerstelle = { position_s: 47, fertig: false };
  f[2].dauer_s = 300; f[2].hoerstelle = { position_s: 300, fertig: true };
  await geheZu(s, '#serie-s1');
  await s.flush(8);
  const z = s.qa('[data-folge]');
  assert.equal(z[0].querySelector('.se-num').textContent, '7');
  assert.equal(z[0].querySelector('.muted').textContent, '2:19 · 5 MB', 'B-068: Größe in MB');
  assert.equal(z[0].querySelector('.pbar'), null, 'nicht angefangen: kein Balken');
  assert.equal(z[1].querySelector('.pbar').getAttribute('aria-valuenow'), '8');
  assert.match(z[1].textContent, /noch 9:13/);
  assert.match(z[2].textContent, /Fertig gehört/);
  assert.equal(z[2].querySelector('.pbar'), null);
  await geheZu(s, '#serie-buch');
  await s.flush(8);
  assert.equal(s.q('[data-untertitel]').textContent, 'Hörbuch · 14 Kapitel · 9 Std. 40 Min.');
  assert.equal(s.q('[data-folge] .muted').textContent, '9:40:00 · 14 Kapitel · 5 MB');
  assert.equal(s.q('.se-abschnitt').textContent, 'Hörbuch');
  weg();
});

test('Folgenliste: Ordner-Folge mit `hoerstelle.track` rechnet die Stelle über die ganze Folge (AM4); ohne `track` wie bisher', MIT_DOM, async () => {
  const s = await seite({ hash: '' });
  beispiele(s.m);
  const sr = s.m.backend.serien.s1;
  sr.folgen = [folge('buch', 'Das Buch', { art: 'ordner', tracks: 3, dauer_s: 300, spuren_s: [100, 100, 100], hoerstelle: { position_s: 50, fertig: false, track: 2 } }),
    folge('buch2', 'Das zweite Buch', { art: 'ordner', tracks: 3, dauer_s: 300, spuren_s: [100, 100, 100], hoerstelle: { position_s: 50, fertig: false } })];
  await geheZu(s, '#serie-s1');
  await s.flush(8);
  const z = s.qa('[data-folge]');
  assert.equal(z[0].querySelector('.pbar').getAttribute('aria-valuenow'), '83', 'Track 3, 50 s: 250 von 300 s');
  assert.match(z[0].textContent, /noch 0:50/);
  assert.equal(z[1].querySelector('.pbar').getAttribute('aria-valuenow'), '17', 'ohne track: Annahme Track 1');
  weg();
});

test('Lange Folgenliste: ab mehr als 20 ein Suchfeld und „Mehr laden“ in Päckchen von 20; Suche ohne Rücksicht auf Umlaute', MIT_DOM, async () => {
  const s = await oeffne('lang');
  assert.equal(s.qa('[data-folge]').length, 20);
  const feld = s.q('input#se-suche');
  assert.ok(feld, 'Suchfeld');
  assert.equal(feld.getAttribute('placeholder'), 'Hier suchen');
  assert.equal(s.q('label[for="se-suche"]').textContent, 'In diesem Eintrag suchen');
  assert.equal(s.q('[data-mehr]').textContent.trim(), 'Mehr laden (20 weitere)');
  await klick(s, s.q('[data-mehr]'));
  assert.equal(s.qa('[data-folge]').length, 40);
  assert.equal(s.q('[data-mehr]').textContent.trim(), 'Mehr laden (5 weitere)');
  await klick(s, s.q('[data-mehr]'));
  assert.equal(s.qa('[data-folge]').length, 45);
  assert.equal(s.q('[data-mehr]'), null);
  tippe(s.q('input#se-suche'), 'FOLGE 4');
  await s.flush();
  assert.deepEqual(namen(s), ['Folge 4', 'Folge 40', 'Folge 41', 'Folge 42', 'Folge 43', 'Folge 44', 'Folge 45']);
  assert.equal(s.q('[data-mehr]'), null);
  tippe(s.q('input#se-suche'), 'xyzq');
  await s.flush();
  assert.equal(s.qa('[data-folge]').length, 0);
  assert.match(s.q('[data-leer="suche"]').textContent, /Nichts gefunden zu „xyzq“\./);
  await klick(s, s.q('[data-leer="suche"] button'));
  assert.equal(s.qa('[data-folge]').length, 20, 'Suche gelöscht');
  assert.equal(s.q('input#se-suche').value, '');
  weg();
});

test('Leere Folgenliste: ein Satz und der Weg zum Hinzufügen, keine Zeilen', MIT_DOM, async () => {
  const s = await oeffne('leer');
  assert.equal(s.qa('[data-folge]').length, 0);
  assert.equal(s.q('[data-liste]'), null);
  const leer = s.q('[data-leer="serie"]');
  assert.equal(leer.querySelector('.et').textContent, 'In „Leere Sammlung“ ist nichts mehr drin.');
  assert.equal(leer.querySelector('a').getAttribute('href'), '#hinzufuegen');
  assert.equal(s.q('[data-untertitel]').textContent, 'Hörspiel · 0 Folgen');
  weg();
});

/* ------------------------------------------------------------------ Einzeltitel */

test('Einzeltitel: Kopf mit „Lied · einzeln“, keine Folgenliste; Menü ohne Verschieben und Reihenfolge', MIT_DOM, async () => {
  const s = await oeffne('lied');
  assert.equal(s.q('main h2').textContent, 'Wiegenlied');
  assert.equal(s.q('[data-untertitel]').textContent, 'Lied · einzeln · 1:06');
  assert.equal(s.qa('[data-folge]').length, 0, 'keine Folgenliste');
  assert.equal(s.q('[data-liste]'), null);
  assert.equal(s.q('.se-abschnitt'), null);
  assert.equal(s.q('[data-einzeln]'), null, 'AM17: der Satz „Das ist ein einzelnes Lied …“ entfällt');
  await menue(s);
  assert.deepEqual(punkte(s), ['name', 'cover', 'art', 'zusammen', 'papierkorb'], 'Administrator: Name, Art, Zusammenführen (als Quelle erlaubt), Papierkorb');
  weg();
});

test('Einzeltitel: Menü und Papierkorb für Nicht-Administratoren; der Papierkorb löscht die Serie, nicht die Folge', MIT_DOM, async () => {
  const s = await seite({ hash: '', nichtAdmin: true });
  beispiele(s.m);
  await geheZu(s, '#serie-lied');
  await s.flush(8);
  await menue(s);
  assert.deepEqual(punkte(s), ['name', 'cover', 'art', 'papierkorb']);
  await klick(s, punkt(s, 'papierkorb'));
  assert.equal(titelBlatt(s), '„Wiegenlied“ in den Papierkorb?');
  await klick(s, leisteKnopf(s, 'In den Papierkorb'));
  assert.equal(aufrufe(s, 'serie/delete').length, 1);
  assert.equal(aufrufe(s, 'folge/delete').length, 0);
  assert.equal(hash(), '#bibliothek');
  weg();
});

/* ------------------------------------------------------------------ Zustände */

test('Zustände: Serie nicht gefunden, Ladefehler mit „Noch einmal versuchen“', MIT_DOM, async () => {
  const s = await oeffne('gibt-es-nicht');
  const weg1 = s.q('[data-zustand="weg"]');
  assert.match(weg1.textContent, /Das gibt es nicht mehr\./);
  assert.equal(weg1.querySelector('a').getAttribute('href'), '#bibliothek');
  assert.ok(s.q('a[data-zurueck]'), 'der Weg zurück bleibt');
  assert.equal(s.q('[data-menue-serie]'), null, 'kein Menü für etwas, das es nicht gibt');
  s.m.failNext('tobibox/serie/get', 'medien_nicht_erreichbar');
  await geheZu(s, '#serie-s2');
  await s.flush(8);
  const fehler = s.q('[data-zustand="fehler"]');
  assert.ok(fehler, 'rote Karte');
  assert.match(fehler.textContent, /Code: medien_nicht_erreichbar/, 'Administratoren sehen den Code');
  await klick(s, fehler.querySelector('button'));
  assert.equal(s.q('main h2').textContent, 'Bibi Blocksberg');
  weg();
});

/* ------------------------------------------------------------------ Umbenennen */

test('Serie umbenennen: Menü → „Name ändern“ → Speichern; serie/rename, neuer Titel, Meldung „Gespeichert.“', MIT_DOM, async () => {
  const s = await oeffne('s1');
  await menue(s);
  assert.equal(titelBlatt(s), 'Die drei ???');
  await klick(s, punkt(s, 'name'));
  assert.equal(titelBlatt(s), 'Umbenennen');
  const feld = s.q('dialog.blatt[open] input#se-name');
  assert.equal(feld.value, 'Die drei ???');
  assert.equal(feld.getAttribute('maxlength'), '100');
  assert.equal(s.q('dialog.blatt[open] label[for="se-name"]').textContent, 'Name');
  tippe(feld, '  Die drei Fragezeichen  ');
  await klick(s, leisteKnopf(s, 'Speichern'));
  assert.deepEqual(aufrufe(s, 'serie/rename').map(ohneId), [{ serie_id: 's1', name: 'Die drei Fragezeichen' }], 'Leerraum am Rand wird abgeschnitten');
  assert.equal(blatt(s), null, 'das Blatt ist zu');
  assert.equal(s.q('main h2').textContent, 'Die drei Fragezeichen');
  assert.deepEqual(toasts(s), ['Gespeichert.']);
  weg();
});

test('AM18: bei offener Tastatur schließt der Tipp neben das Blatt nur die Tastatur; ein Knopf im Blatt nimmt dem Feld den Fokus nicht', MIT_DOM, async () => {
  const s = await oeffne('s1');
  await menue(s);
  await klick(s, punkt(s, 'name'));
  const d = s.q('dialog.blatt[open]');
  const feld = s.q('dialog.blatt[open] input#se-name');
  feld.focus();
  assert.equal(s.el.shadowRoot.activeElement, feld);
  // (1) mousedown auf „Speichern“ bei offener Tastatur: kein Fokuswechsel (preventDefault); ohne Tastatur bleibt alles beim Alten
  const knopf = leisteKnopf(s, 'Speichern');
  const md = () => { const e = new window.MouseEvent('mousedown', { bubbles: true, cancelable: true }); knopf.dispatchEvent(e); return e.defaultPrevented; };
  assert.equal(md(), false, 'ohne Tastatur: normal');
  d.setAttribute('data-kbd', '');
  assert.equal(md(), true, 'mit Tastatur: der Knopf nimmt den Fokus nicht');
  d.removeAttribute('data-kbd');
  // (2) Tipp auf die Fläche hinter dem Blatt (Ziel ist der Dialog selbst)
  s.el._kbd = true;
  d.click();
  await s.flush(10);
  assert.ok(blatt(s), 'bei offener Tastatur bleibt das Blatt');
  assert.notEqual(s.el.shadowRoot.activeElement, feld, 'die Tastatur geht zu (Fokus weg)');
  s.el._kbd = false;
  d.click();
  await s.flush(15);
  assert.equal(blatt(s), null, 'ohne Tastatur schließt der Tipp daneben das Blatt wie bisher');
  weg();
});

test('Serie umbenennen: leerer Name bleibt im Blatt mit Hinweis ohne Anruf; unveränderter Name schließt ohne Anruf; Enter speichert', MIT_DOM, async () => {
  const s = await oeffne('s1');
  await menue(s);
  await klick(s, punkt(s, 'name'));
  tippe(s.q('dialog.blatt[open] input#se-name'), '   ');
  await klick(s, leisteKnopf(s, 'Speichern'));
  assert.ok(blatt(s), 'bleibt offen');
  assert.equal(s.q('dialog.blatt[open] .se-fehl').textContent, 'Bitte einen Namen eingeben.');
  assert.equal(s.q('dialog.blatt[open] input#se-name').getAttribute('aria-invalid'), 'true');
  assert.equal(aufrufe(s, 'serie/rename').length, 0);
  tippe(s.q('dialog.blatt[open] input#se-name'), 'Die drei ???');
  await s.flush();
  assert.equal(s.q('dialog.blatt[open] .se-fehl'), null, 'der Hinweis geht beim Tippen');
  await klick(s, leisteKnopf(s, 'Speichern'));
  assert.equal(blatt(s), null);
  assert.equal(aufrufe(s, 'serie/rename').length, 0, 'nichts geändert, nichts gesendet');
  await menue(s);
  await klick(s, punkt(s, 'name'));
  tippe(s.q('dialog.blatt[open] input#se-name'), 'Per Enter');
  taste(s.q('dialog.blatt[open] input#se-name'), 'Enter');
  await s.flush(10);
  assert.equal(aufrufe(s, 'serie/rename').length, 1);
  assert.equal(s.q('main h2').textContent, 'Per Enter');
  weg();
});

test('Serie umbenennen: name_ungueltig vom Backend steht im Blatt, andere Fehler als Meldung; das Blatt bleibt offen', MIT_DOM, async () => {
  const s = await oeffne('s1');
  await menue(s);
  await klick(s, punkt(s, 'name'));
  tippe(s.q('dialog.blatt[open] input#se-name'), 'Neuer Name');
  s.m.failNext('tobibox/serie/rename', 'name_ungueltig');
  await klick(s, leisteKnopf(s, 'Speichern'));
  assert.equal(s.q('dialog.blatt[open] .se-fehl').textContent, FEHLER.name_ungueltig);
  s.m.failNext('tobibox/serie/rename', 'medien_schreibfehler');
  await klick(s, leisteKnopf(s, 'Speichern'));
  assert.ok(blatt(s), 'bleibt offen, damit man es noch einmal versuchen kann');
  assert.match(s.q('.toast.err .tmsg').textContent, /Das Speichern auf dem NAS hat nicht geklappt/);
  await klick(s, leisteKnopf(s, 'Speichern'));
  assert.equal(blatt(s), null);
  assert.equal(s.q('main h2').textContent, 'Neuer Name');
  weg();
});

test('Folge umbenennen: folge/rename mit Schlüssel und stand; die Zeile zeigt den neuen Namen, der Schlüssel bleibt', MIT_DOM, async () => {
  const s = await oeffne('s1');
  const stand0 = await standVon(s, 's1');
  await folgeMenue(s, 'folge-01.mp3');
  assert.equal(titelBlatt(s), 'Der Rabe');
  assert.deepEqual(punkte(s), ['geben', 'name', 'verschieben', 'papierkorb']); // A9: „Einem Tobie geben …“ zuerst
  await klick(s, punkt(s, 'name'));
  const feld = s.q('dialog.blatt[open] input#se-name');
  assert.equal(feld.value, 'Der Rabe');
  assert.equal(feld.getAttribute('maxlength'), '200');
  tippe(feld, 'Der schwarze Rabe');
  await klick(s, leisteKnopf(s, 'Speichern'));
  assert.deepEqual(aufrufe(s, 'folge/rename').map(ohneId), [{ serie_id: 's1', folge: 'folge-01.mp3', name: 'Der schwarze Rabe', stand: stand0 }]);
  assert.deepEqual(namen(s), ['Der schwarze Rabe', 'Das Gespensterschloss', 'Der Super-Papagei']);
  assert.equal(s.q('[data-folge]').dataset.folge, 'folge-01.mp3');
  weg();
});

test('Folge umbenennen: stand_veraltet → Meldung „Ansicht ist neu geladen“, das Blatt schließt, die Seite lädt neu', MIT_DOM, async () => {
  const s = await oeffne('s1');
  const vorher = aufrufe(s, 'serie/get').length;
  await folgeMenue(s, 'folge-01.mp3');
  await klick(s, punkt(s, 'name'));
  tippe(s.q('dialog.blatt[open] input#se-name'), 'Anders');
  s.m.failNext('tobibox/folge/rename', 'stand_veraltet');
  await klick(s, leisteKnopf(s, 'Speichern'));
  assert.equal(blatt(s), null);
  assert.equal(s.q('.toast.err .tmsg').textContent, FEHLER.stand_veraltet);
  assert.ok(aufrufe(s, 'serie/get').length > vorher, 'neu geladen');
  assert.deepEqual(namen(s)[0], 'Der Rabe', 'die Anzeige zeigt den Stand des Backends');
  weg();
});

/* ------------------------------------------------------------------ Art */

test('Art ändern: Blatt „Was ist das?“ mit vier Arten, die aktuelle gewählt; Speichern ruft serie/art_setzen und der Untertitel folgt', MIT_DOM, async () => {
  const s = await oeffne('s1');
  await menue(s);
  await klick(s, punkt(s, 'art'));
  assert.equal(titelBlatt(s), 'Was ist das?');
  const wahl = s.qa('dialog.blatt[open] [role="radio"]');
  assert.deepEqual(wahl.map((x) => x.textContent.trim()), ['Hörspiel', 'Hörbuch', 'Musik', 'Geschichten']);
  assert.deepEqual(wahl.map((x) => x.getAttribute('aria-checked')), ['true', 'false', 'false', 'false']);
  await klick(s, wahl[2]);
  assert.deepEqual(s.qa('dialog.blatt[open] [role="radio"]').map((x) => x.getAttribute('aria-checked')), ['false', 'false', 'true', 'false']);
  await klick(s, leisteKnopf(s, 'Speichern'));
  assert.deepEqual(aufrufe(s, 'serie/art_setzen').map(ohneId), [{ serie_id: 's1', art: 'musik' }]);
  assert.equal(blatt(s), null);
  assert.equal(s.q('[data-untertitel]').textContent, 'Musik · 3 Lieder');
  assert.equal(s.q('.se-abschnitt').textContent, 'Lieder');
  assert.deepEqual(toasts(s), ['Gespeichert: Musik.']);
  weg();
});

test('Art ändern: dieselbe Art sendet nichts; ohne die Fähigkeit „bibliothek“ gibt es den Punkt nicht', MIT_DOM, async () => {
  const s = await oeffne('s1');
  await menue(s);
  await klick(s, punkt(s, 'art'));
  await klick(s, leisteKnopf(s, 'Speichern'));
  assert.equal(aufrufe(s, 'serie/art_setzen').length, 0);
  assert.equal(blatt(s), null);
  weg();
  const alt = await seite({ hash: '', faehigkeiten: FAEHIGKEITEN.filter((f) => f !== 'bibliothek') });
  await geheZu(alt, '#serie-s1');
  await alt.flush(8);
  await menue(alt);
  assert.deepEqual(punkte(alt), ['name', 'cover', 'reihenfolge', 'zusammen', 'papierkorb']);
  weg();
});

/* ------------------------------------------------------------------ Verschieben */

test('Verschieben: die Zielwahl listet andere Sammlungen (ohne diese, ohne Einzeltitel); Wahl, Rückfrage, folge/verschieben mit stand', MIT_DOM, async () => {
  const s = await seite({ hash: '', nichtAdmin: true });
  beispiele(s.m);
  await geheZu(s, '#serie-s1');
  await s.flush(8);
  const stand0 = await standVon(s, 's1');
  await folgeMenue(s, 'folge-01.mp3');
  await klick(s, punkt(s, 'verschieben'));
  assert.equal(titelBlatt(s), 'Wohin verschieben?');
  const ziele = s.qa('dialog.blatt[open] [data-wahl]').map((x) => x.dataset.wahl);
  assert.deepEqual(ziele.sort(), ['buch', 'lang', 'leer', 's2', 's3'], 'weder s1 (diese) noch lied (Einzeltitel); die alte Serie s3 (Altwert `typ`) ist ein Ziel wie jede andere (Ohne Überraschung)');
  const ersterAufruf = s.m.aufrufe('tobibox/serien/list').at(-1);
  assert.equal(ersterAufruf.limit, 30);
  assert.deepEqual(ersterAufruf.filter, ['sammlung']);
  assert.equal(s.q('dialog.blatt[open] [data-wahl="s2"]').getAttribute('aria-label'), 'Bibi Blocksberg wählen');
  await klick(s, s.q('dialog.blatt[open] [data-wahl="s2"]'));
  assert.equal(titelBlatt(s), '„Der Rabe“ nach „Bibi Blocksberg“ verschieben?');
  assert.ok(!blattText(s).includes('Tobie'), 'ohne Tobies keine Zeile dazu');
  await klick(s, leisteKnopf(s, 'Verschieben'));
  assert.deepEqual(aufrufe(s, 'folge/verschieben').map(ohneId), [{ serie_id: 's1', folge: 'folge-01.mp3', ziel_serie_id: 's2', stand: stand0 }]);
  assert.equal(blatt(s), null);
  assert.deepEqual(namen(s), ['Das Gespensterschloss', 'Der Super-Papagei']);
  assert.deepEqual(toasts(s), ['„Der Rabe“ ist jetzt in „Bibi Blocksberg“.']);
  assert.deepEqual(s.m.backend.serien.s2.folgen.map((f) => f.anzeige), ['Hexen gibt es doch', 'Der Rabe']);
  weg();
});

test('Verschieben: Administratoren sehen die alte Serie wie jede andere; die Suche sendet text (nach kurzer Pause)', MIT_DOM, async () => {
  const s = await oeffne('s1');
  await folgeMenue(s, 'folge-01.mp3');
  await klick(s, punkt(s, 'verschieben'));
  assert.ok(s.q('dialog.blatt[open] [data-wahl="s3"]'), 'alte Serie (Altwert) wie jede andere');
  tippe(s.q('dialog.blatt[open] #se-wahl-s'), 'bibi');
  await warte(320);
  await s.flush();
  assert.equal(s.m.aufrufe('tobibox/serien/list').at(-1).text, 'bibi');
  assert.deepEqual(s.qa('dialog.blatt[open] [data-wahl]').map((x) => x.dataset.wahl), ['s2']);
  tippe(s.q('dialog.blatt[open] #se-wahl-s'), 'xyzq');
  await warte(320);
  await s.flush();
  assert.equal(s.q('dialog.blatt[open] [data-wahl-leer]').textContent, 'Nichts gefunden.');
  assert.equal(s.qa('dialog.blatt[open] [data-wahl]').length, 0);
  weg();
});

test('Verschieben einer Folge mit Tobie: die Rückfrage nennt ihn und sagt, dass er von vorn beginnt; gesendet wird tobies_bestaetigt', MIT_DOM, async () => {
  const s = await oeffne('s1');
  await folgeMenue(s, 'folge-02.mp3');
  await klick(s, punkt(s, 'verschieben'));
  await klick(s, s.q('dialog.blatt[open] [data-wahl="s2"]'));
  assert.match(blattText(s), /1 Tobie spielt genau diese Folge: Tobie ohne Namen\. Er spielt sie danach weiter, beginnt aber auf der Box von vorn\./);
  await klick(s, leisteKnopf(s, 'Verschieben'));
  const a = aufrufe(s, 'folge/verschieben').at(-1);
  assert.equal(a.tobies_bestaetigt, true);
  assert.deepEqual(namen(s), ['Der Rabe', 'Der Super-Papagei']);
  weg();
});

test('Verschieben ohne die Fähigkeit „bibliothek“: die Zielwahl lädt alles und filtert selbst', MIT_DOM, async () => {
  const s = await seite({ hash: '', nichtAdmin: true, faehigkeiten: FAEHIGKEITEN.filter((f) => f !== 'bibliothek') });
  beispiele(s.m);
  await geheZu(s, '#serie-s1');
  await s.flush(8);
  await folgeMenue(s, 'folge-01.mp3');
  await klick(s, punkt(s, 'verschieben'));
  assert.deepEqual(ohneId(s.m.aufrufe('tobibox/serien/list').at(-1)), {});
  assert.deepEqual(s.qa('dialog.blatt[open] [data-wahl]').map((x) => x.dataset.wahl).sort(), ['buch', 'lang', 'leer', 's2', 's3']);
  weg();
});

test('Verschieben: Abbrechen schließt ohne Anruf und der Fokus geht zum „⋯“ der Folge zurück', MIT_DOM, async () => {
  const s = await oeffne('s1');
  const knopf = s.q('[data-folge="folge-03.mp3"] [data-menue-folge]');
  await klick(s, knopf);
  await klick(s, punkt(s, 'verschieben'));
  await klick(s, s.q('dialog.blatt[open] [data-wahl="s2"]'));
  await klick(s, leisteKnopf(s, 'Abbrechen'));
  await warte(10);
  assert.equal(blatt(s), null);
  assert.equal(aufrufe(s, 'folge/verschieben').length, 0);
  assert.equal(s.el.shadowRoot.activeElement, knopf, 'Fokus am Auslöser, auch nach dem Weg über mehrere Blätter');
  weg();
});

test('Verschieben: stand_veraltet → Meldung, Blatt zu, neu geladen; die Folge bleibt', MIT_DOM, async () => {
  const s = await oeffne('s1');
  await folgeMenue(s, 'folge-01.mp3');
  await klick(s, punkt(s, 'verschieben'));
  await klick(s, s.q('dialog.blatt[open] [data-wahl="s2"]'));
  s.m.failNext('tobibox/folge/verschieben', 'stand_veraltet');
  await klick(s, leisteKnopf(s, 'Verschieben'));
  assert.equal(blatt(s), null);
  assert.equal(s.q('.toast.err .tmsg').textContent, FEHLER.stand_veraltet);
  assert.equal(namen(s).length, 3);
  weg();
});

/* ------------------------------------------------------------------ Papierkorb */

test('Papierkorb einer Folge ohne Tobie: Rückfrage ohne Tobie-Satz, folge/delete ohne tobies_bestaetigt, Meldung, Zeile weg', MIT_DOM, async () => {
  const s = await oeffne('s1');
  await folgeMenue(s, 'folge-01.mp3');
  await klick(s, punkt(s, 'papierkorb'));
  assert.equal(titelBlatt(s), '„Der Rabe“ in den Papierkorb?');
  assert.equal(blatt(s).getAttribute('role'), 'alertdialog');
  assert.equal(blattText(s).replace(/^.*?Der Rabe“ in den Papierkorb\? ?/, '').replace(/ ?(Abbrechen|In den Papierkorb)/g, '').trim(),
    'Es verschwindet aus der Liste. Der Administrator sieht es und kann es zurückholen.');
  assert.deepEqual(s.qa('dialog.blatt[open] .knoepfe button').map((b) => b.textContent.trim()), ['Abbrechen', 'In den Papierkorb']);
  await klick(s, leisteKnopf(s, 'In den Papierkorb'));
  const a = aufrufe(s, 'folge/delete').map(ohneId);
  assert.equal(a.length, 1);
  assert.equal(a[0].tobies_bestaetigt, undefined);
  assert.equal(a[0].folge, 'folge-01.mp3');
  assert.ok(a[0].stand);
  assert.deepEqual(namen(s), ['Das Gespensterschloss', 'Der Super-Papagei']);
  assert.deepEqual(toasts(s), ['„Der Rabe“ ist im Papierkorb.']);
  assert.equal(s.q('[data-untertitel]').textContent, 'Hörspiel · 2 Folgen');
  weg();
});

test('Papierkorb einer Folge mit Tobie: die Rückfrage nennt ihn, gesendet wird tobies_bestaetigt', MIT_DOM, async () => {
  const s = await oeffne('s1');
  await folgeMenue(s, 'folge-02.mp3');
  await klick(s, punkt(s, 'papierkorb'));
  assert.match(blattText(s), /Es verschwindet aus der Liste\. 1 Tobie spielt dann nichts mehr: Tobie ohne Namen\. Der Administrator sieht es/);
  await klick(s, leisteKnopf(s, 'In den Papierkorb'));
  assert.equal(aufrufe(s, 'folge/delete').at(-1).tobies_bestaetigt, true);
  assert.deepEqual(namen(s), ['Der Rabe', 'Der Super-Papagei']);
  weg();
});

test('Papierkorb der Serie: die Rückfrage nennt alle Tobies mit Namen (Serie und Folgen); Bestätigen löscht und geht zur Bibliothek', MIT_DOM, async () => {
  const s = await oeffne('s1');
  await menue(s);
  await klick(s, punkt(s, 'papierkorb'));
  assert.equal(titelBlatt(s), '„Die drei ???“ in den Papierkorb?');
  assert.match(blattText(s), /Es verschwindet aus der Bibliothek\. 2 Tobies spielen dann nichts mehr: Anna, Tobie ohne Namen\. Der Administrator sieht es und kann es zurückholen\./);
  assert.equal(aufrufe(s, 'serie/delete').length, 0, 'erst die Rückfrage');
  await klick(s, leisteKnopf(s, 'In den Papierkorb'));
  const a = aufrufe(s, 'serie/delete').map(ohneId);
  assert.equal(a.length, 1);
  assert.equal(a[0].serie_id, 's1');
  assert.equal(a[0].tobies_bestaetigt, true);
  assert.ok(a[0].stand);
  assert.equal(hash(), '#bibliothek');
  assert.equal(s.m.backend.serien.s1, undefined);
  assert.ok(toasts(s).includes('„Die drei ???“ ist im Papierkorb.'));
  weg();
});

test('Papierkorb der Serie: „Abbrechen“ ändert nichts; eine Serie ohne Tobies schickt kein tobies_bestaetigt', MIT_DOM, async () => {
  const s = await oeffne('s2');
  await menue(s);
  await klick(s, punkt(s, 'papierkorb'));
  assert.ok(!blattText(s).includes('Tobie'), 'kein Tobie-Satz ohne Tobies');
  await klick(s, leisteKnopf(s, 'Abbrechen'));
  assert.equal(aufrufe(s, 'serie/delete').length, 0);
  assert.equal(hash(), '#serie-s2');
  await menue(s);
  await klick(s, punkt(s, 'papierkorb'));
  await klick(s, leisteKnopf(s, 'In den Papierkorb'));
  assert.equal(aufrufe(s, 'serie/delete').at(-1).tobies_bestaetigt, undefined);
  assert.equal(hash(), '#bibliothek');
  weg();
});

test('Papierkorb der Serie: meldet das Backend „Tobies betroffen“, lädt die Seite neu und fragt noch einmal (jetzt mit Namen)', MIT_DOM, async () => {
  const s = await oeffne('s2');
  await menue(s);
  await klick(s, punkt(s, 'papierkorb'));
  // Zwischendurch hat jemand einen Tobie auf die Serie gelegt; die Seite wusste es nicht.
  s.m.backend.zuordnungen.AAAA1111 = { uid: 'AAAA1111', name: 'Fuchs', ziel: { typ: 'serie', serie: 's2' } };
  s.m.failNext('tobibox/serie/delete', 'tobies_betroffen');
  await klick(s, leisteKnopf(s, 'In den Papierkorb'));
  assert.ok(blatt(s), 'eine neue Rückfrage');
  assert.match(blattText(s), /1 Tobie spielt dann nichts mehr: Fuchs\./);
  assert.equal(hash(), '#serie-s2');
  await klick(s, leisteKnopf(s, 'In den Papierkorb'));
  assert.equal(aufrufe(s, 'serie/delete').length, 2);
  assert.equal(aufrufe(s, 'serie/delete').at(-1).tobies_bestaetigt, true);
  assert.equal(hash(), '#bibliothek');
  weg();
});

test('Papierkorb der Serie: „Tobies betroffen“, aber nach dem Neuladen sieht die Seite keine → keine Schleife, Meldung, Blatt zu', MIT_DOM, async () => {
  const s = await oeffne('s2');
  await menue(s);
  await klick(s, punkt(s, 'papierkorb'));
  // Das Backend meldet Tobies (zum Beispiel auf eine schon gelöschte Folge), die Seite bekommt keine zu sehen.
  s.m.failNext('tobibox/serie/delete', 'tobies_betroffen', 'tobies_betroffen', 'tobies_betroffen');
  await klick(s, leisteKnopf(s, 'In den Papierkorb'));
  assert.equal(aufrufe(s, 'serie/delete').length, 1, 'kein zweiter und dritter Versuch');
  assert.equal(blatt(s), null, 'das Blatt ist zu');
  assert.equal(s.q('.toast.err .tmsg').textContent, SERIE.tobies_unklar);
  assert.equal(hash(), '#serie-s2');
  weg();
});

test('Papierkorb: Nicht-Administratoren dürfen (Alltag); stand_veraltet bei der Serie → Meldung, Blatt zu, neu geladen', MIT_DOM, async () => {
  const s = await seite({ hash: '', nichtAdmin: true });
  beispiele(s.m);
  await geheZu(s, '#serie-s2');
  await s.flush(8);
  await menue(s);
  await klick(s, punkt(s, 'papierkorb'));
  s.m.failNext('tobibox/serie/delete', 'stand_veraltet');
  await klick(s, leisteKnopf(s, 'In den Papierkorb'));
  assert.equal(blatt(s), null);
  assert.equal(hash(), '#serie-s2', 'die Seite bleibt');
  assert.equal(s.q('.toast.err .tmsg').textContent, FEHLER.stand_veraltet);
  await menue(s);
  await klick(s, punkt(s, 'papierkorb'));
  await klick(s, leisteKnopf(s, 'In den Papierkorb'));
  assert.equal(hash(), '#bibliothek', 'ohne Administrator-Recht geht es');
  weg();
});

test('Papierkorb: die Folge ist schon weg (folge_nicht_gefunden) → Meldung, Blatt zu, neu geladen', MIT_DOM, async () => {
  const s = await oeffne('s1');
  await folgeMenue(s, 'folge-01.mp3');
  await klick(s, punkt(s, 'papierkorb'));
  s.m.failNext('tobibox/folge/delete', 'folge_nicht_gefunden');
  await klick(s, leisteKnopf(s, 'In den Papierkorb'));
  assert.equal(blatt(s), null);
  assert.equal(s.q('.toast.err .tmsg').textContent, FEHLER.folge_nicht_gefunden);
  weg();
});

/* ------------------------------------------------------------------ Rechte */

test('Rechte: Administrator sieht „Reihenfolge ändern“ und „Mit anderem zusammenführen …“, Nicht-Administrator nicht (nicht nur gesperrt)', MIT_DOM, async () => {
  const admin = await oeffne('s1');
  await menue(admin);
  assert.deepEqual(punkte(admin), ['name', 'cover', 'art', 'reihenfolge', 'zusammen', 'papierkorb']);
  assert.equal(punkt(admin, 'reihenfolge').textContent.trim(), 'Reihenfolge ändern');
  assert.equal(punkt(admin, 'zusammen').textContent.trim(), 'Mit anderem zusammenführen …');
  assert.equal(punkt(admin, 'papierkorb').textContent.trim(), 'In den Papierkorb …');
  weg();
  const user = await seite({ hash: '', nichtAdmin: true });
  beispiele(user.m);
  await geheZu(user, '#serie-s1');
  await user.flush(8);
  await menue(user);
  assert.deepEqual(punkte(user), ['name', 'cover', 'art', 'papierkorb']);
  assert.ok(!blattText(user).includes('Reihenfolge') && !blattText(user).includes('zusammenführen'));
  weg();
});

test('Rechte: auch im Menü „Das stimmt nicht“ fehlt das Zusammenführen für Nicht-Administratoren; Folgenmenü ist für alle gleich', MIT_DOM, async () => {
  const user = await seite({ hash: '', nichtAdmin: true });
  await geheZu(user, '#serie-s2');
  await user.flush(8);
  await klick(user, user.q('[data-stimmt-nicht]'));
  assert.deepEqual(punkte(user), ['art', 'name', 'papierkorb']);
  weg();
  const admin = await oeffne('s2');
  await klick(admin, admin.q('[data-stimmt-nicht]'));
  assert.deepEqual(punkte(admin), ['art', 'name', 'zusammen', 'papierkorb']);
  await klick(admin, leisteKnopf(admin, 'Schließen'));
  await folgeMenue(admin, 'b-01.mp3');
  assert.deepEqual(punkte(admin), ['geben', 'name', 'verschieben', 'papierkorb'], 'in der Folge nichts nur für Administratoren');
  weg();
});

test('Rechte: die alte Serie (Altwert `typ`) hat keinen Sonderfall mehr (Art, Alter, Häkchen wie jede), bietet aber kein Zusammenführen an (nur `typ === normal`)', MIT_DOM, async () => {
  const s = await oeffne('s3');
  await menue(s);
  assert.deepEqual(punkte(s), ['name', 'cover', 'art', 'papierkorb'], 'alte Serie: Art wie jede, kein Zusammenführen (Vertrag 27: nur normale Serien), eine Folge: keine Reihenfolge');
  weg();
});

/* ------------------------------------------------------------------ Reihenfolge (Administrator) */

test('Reihenfolge ändern: ▲/▼ je Zeile statt „⋯“; jeder Tausch sendet die ganze Liste mit dem neuesten stand; „Fertig“ beendet', MIT_DOM, async () => {
  const s = await oeffne('s1');
  await menue(s);
  await klick(s, punkt(s, 'reihenfolge'));
  await warte(10);
  assert.equal(blatt(s), null);
  assert.equal(s.qa('[data-menue-folge]').length, 0, 'statt „⋯“ die Pfeile');
  assert.equal(s.qa('[data-auf]').length, 3);
  assert.equal(s.qa('[data-ab]').length, 3);
  assert.equal(s.q('[data-folge="folge-01.mp3"] [data-auf]').disabled, true, 'die erste kann nicht höher');
  assert.equal(s.q('[data-folge="folge-03.mp3"] [data-ab]').disabled, true, 'die letzte nicht tiefer');
  assert.equal(s.q('[data-folge="folge-02.mp3"] [data-auf]').getAttribute('aria-label'), 'Das Gespensterschloss nach oben');
  assert.equal(s.q('[data-folge="folge-02.mp3"] [data-ab]').getAttribute('aria-label'), 'Das Gespensterschloss nach unten');
  assert.equal(s.q('[data-fertig]').textContent.trim(), 'Fertig mit Reihenfolge');
  assert.equal(s.el.shadowRoot.activeElement, s.q('[data-fertig]'), 'Fokus auf „Fertig“');
  const stand0 = await standVon(s, 's1');
  await klick(s, s.q('[data-folge="folge-01.mp3"] [data-ab]'));
  assert.deepEqual(namen(s), ['Das Gespensterschloss', 'Der Rabe', 'Der Super-Papagei']);
  assert.equal(s.el.shadowRoot.activeElement, s.q('[data-folge="folge-01.mp3"] [data-ab]'), 'der Fokus bleibt am verschobenen Eintrag');
  const e1 = aufrufe(s, 'folgen/order').map(ohneId);
  assert.deepEqual(e1, [{ serie_id: 's1', folgen: ['folge-02.mp3', 'folge-01.mp3', 'folge-03.mp3'], stand: stand0 }]);
  await klick(s, s.q('[data-folge="folge-03.mp3"] [data-auf]'));
  const e2 = aufrufe(s, 'folgen/order').map(ohneId);
  assert.deepEqual(e2[1].folgen, ['folge-02.mp3', 'folge-03.mp3', 'folge-01.mp3']);
  assert.notEqual(e2[1].stand, stand0, 'der zweite Tausch trägt den neuen stand aus der Antwort');
  assert.deepEqual(s.m.backend.serien.s1.folgen.map((f) => f.name), ['folge-02.mp3', 'folge-03.mp3', 'folge-01.mp3']);
  await klick(s, s.q('[data-fertig]'));
  assert.equal(s.qa('[data-auf]').length, 0);
  assert.equal(s.qa('[data-menue-folge]').length, 3);
  weg();
});

test('Reihenfolge ändern: stand_veraltet → Meldung und neu laden mit dem Stand des Backends', MIT_DOM, async () => {
  const s = await oeffne('s1');
  await menue(s);
  await klick(s, punkt(s, 'reihenfolge'));
  const vorher = aufrufe(s, 'serie/get').length;
  s.m.failNext('tobibox/folgen/order', 'stand_veraltet');
  await klick(s, s.q('[data-folge="folge-01.mp3"] [data-ab]'));
  await s.flush(10);
  assert.equal(s.q('.toast.err .tmsg').textContent, FEHLER.stand_veraltet);
  assert.ok(aufrufe(s, 'serie/get').length > vorher);
  assert.deepEqual(namen(s), ['Der Rabe', 'Das Gespensterschloss', 'Der Super-Papagei'], 'wieder die Reihenfolge des Backends');
  weg();
});

test('Reihenfolge ändern: nur mit mehr als einer Folge; Einzeltitel und Nicht-Administrator haben den Punkt nicht', MIT_DOM, async () => {
  const s = await oeffne('s2');
  await menue(s);
  assert.ok(!punkte(s).includes('reihenfolge'), 's2 hat eine Folge');
  weg();
});

/* ------------------------------------------------------------------ Zusammenführen (Administrator) */

test('Zusammenführen: Zielwahl nur normale Sammlungen, Rückfrage mit den Tobies, serien/zusammenfuehren mit beiden stand; danach die Zielseite', MIT_DOM, async () => {
  const s = await oeffne('s1');
  const standQ = await standVon(s, 's1');
  const standZ = await standVon(s, 's2');
  await menue(s);
  await klick(s, punkt(s, 'zusammen'));
  assert.equal(titelBlatt(s), 'Mit welchem zusammenführen?');
  const ziele = s.qa('dialog.blatt[open] [data-wahl]').map((x) => x.dataset.wahl).sort();
  assert.deepEqual(ziele, ['buch', 'lang', 'leer', 's2'], 'nicht s1, nicht den Einzeltitel, nicht die alte Serie (nur `typ === normal`)');
  await klick(s, s.q('dialog.blatt[open] [data-wahl="s2"]'));
  assert.equal(titelBlatt(s), '„Die drei ???“ mit „Bibi Blocksberg“ zusammenführen?');
  assert.match(blattText(s), /Alle Folgen von „Die drei \?\?\?“ kommen nach „Bibi Blocksberg“\./);
  assert.match(blattText(s), /2 Tobies spielen „Die drei \?\?\?“: Anna, Tobie ohne Namen\. Sie spielen danach „Bibi Blocksberg“ und beginnen auf der Box von vorn\./);
  await klick(s, leisteKnopf(s, 'Zusammenführen'));
  assert.deepEqual(aufrufe(s, 'serien/zusammenfuehren').map(ohneId), [{ quelle_id: 's1', ziel_id: 's2', stand_quelle: standQ, stand_ziel: standZ, tobies_bestaetigt: true }]);
  assert.equal(hash(), '#serie-s2');
  await s.flush(10);
  assert.equal(s.q('main h2').textContent, 'Bibi Blocksberg');
  assert.equal(s.qa('[data-folge]').length, 4);
  assert.ok(toasts(s).includes('„Die drei ???“ ist jetzt in „Bibi Blocksberg“ zusammengeführt.'));
  weg();
});

test('Zusammenführen: ein Einzeltitel darf Quelle sein; ohne Tobies kein tobies_bestaetigt; stand_veraltet schließt und lädt neu', MIT_DOM, async () => {
  const s = await oeffne('lied');
  await menue(s);
  await klick(s, punkt(s, 'zusammen'));
  await klick(s, s.q('dialog.blatt[open] [data-wahl="s2"]'));
  assert.ok(!blattText(s).includes('Tobie'));
  s.m.failNext('tobibox/serien/zusammenfuehren', 'stand_veraltet');
  await klick(s, leisteKnopf(s, 'Zusammenführen'));
  assert.equal(blatt(s), null);
  assert.equal(hash(), '#serie-lied');
  assert.equal(s.q('.toast.err .tmsg').textContent, FEHLER.stand_veraltet);
  await menue(s);
  await klick(s, punkt(s, 'zusammen'));
  await klick(s, s.q('dialog.blatt[open] [data-wahl="s2"]'));
  await klick(s, leisteKnopf(s, 'Zusammenführen'));
  assert.equal(aufrufe(s, 'serien/zusammenfuehren').at(-1).tobies_bestaetigt, undefined);
  assert.equal(hash(), '#serie-s2');
  weg();
});

/* ------------------------------------------------------------------ Das ist richtig / Das stimmt nicht */

test('Karte „Bitte kurz ansehen“: Grund aus den Folgen, „Das ist richtig“ und „Das stimmt nicht“; ohne Prüfbedarf keine Karte', MIT_DOM, async () => {
  const s = await oeffne('s1');
  assert.equal(s.q('[data-karte="ansehen"]'), null);
  await geheZu(s, '#serie-s2');
  await s.flush(8);
  const karte = s.q('[data-karte="ansehen"]');
  assert.ok(karte.classList.contains('warn'), 'gelb');
  assert.equal(karte.querySelector('strong').textContent, 'Bitte kurz ansehen.');
  assert.equal(karte.querySelector('.se-grund').textContent, GRUENDE.tags_fehlen);
  assert.deepEqual([...karte.querySelectorAll('button')].map((b) => b.textContent.trim()), ['Das ist richtig', 'Das stimmt nicht']);
  weg();
});

test('„Das ist richtig“: einsortierung/bestaetigen für die ganze Serie, die Karte verschwindet, Meldung, Fokus auf die Überschrift', MIT_DOM, async () => {
  const s = await oeffne('s2');
  await klick(s, s.q('[data-richtig]'));
  assert.deepEqual(aufrufe(s, 'einsortierung/bestaetigen').map(ohneId), [{ serie_id: 's2' }]);
  assert.equal(s.q('[data-karte="ansehen"]'), null);
  assert.deepEqual(toasts(s), ['Danke, ist erledigt.']);
  assert.equal(s.m.backend.serien.s2.pruefen, false);
  assert.equal(s.m.backend.serien.s2.folgen[0].pruefen, false);
  assert.equal(s.el.shadowRoot.activeElement, s.q('main h2'));
  weg();
});

test('„Das ist richtig“: bei einem Fehler bleibt die Karte, die Meldung nennt den Grund', MIT_DOM, async () => {
  const s = await oeffne('s2');
  s.m.failNext('tobibox/einsortierung/bestaetigen', 'medien_schreibfehler');
  await klick(s, s.q('[data-richtig]'));
  assert.ok(s.q('[data-karte="ansehen"]'));
  assert.match(s.q('.toast.err .tmsg').textContent, /Das Speichern auf dem NAS hat nicht geklappt/);
  await klick(s, s.q('[data-richtig]'));
  assert.equal(s.q('[data-karte="ansehen"]'), null, 'der zweite Versuch klappt');
  weg();
});

test('„Das stimmt nicht“ öffnet das passende Menü (Art, Name, Papierkorb), kein „Anders einsortieren“; ein Punkt führt weiter zum Namensfeld', MIT_DOM, async () => {
  const s = await seite({ hash: '', nichtAdmin: true });
  await geheZu(s, '#serie-s2');
  await s.flush(8);
  const knopf = s.q('[data-stimmt-nicht]');
  await klick(s, knopf);
  assert.equal(titelBlatt(s), 'Was soll passieren?');
  assert.match(blattText(s), /Das Einsortieren hat „Bibi Blocksberg“ nicht richtig erkannt\./);
  assert.ok(!blattText(s).includes('Anders einsortieren'), 'kommt erst mit A-3');
  assert.deepEqual(punkte(s), ['art', 'name', 'papierkorb']);
  assert.doesNotMatch(blattText(s), /Tippe bei der Folge/, 'AM17: der Satz zur einzelnen Folge entfällt');
  await klick(s, punkt(s, 'name'));
  assert.equal(titelBlatt(s), 'Umbenennen');
  tippe(s.q('dialog.blatt[open] input#se-name'), 'Bibi und Tina');
  await klick(s, leisteKnopf(s, 'Speichern'));
  assert.equal(s.q('main h2').textContent, 'Bibi und Tina');
  assert.equal(s.m.backend.serien.s2.pruefen, false, 'serie/rename löscht das Kennzeichen (Vertrag 6)');
  assert.ok(s.q('[data-karte="ansehen"]'), 'die Folge ist weiter „bitte prüfen“, darum bleibt die Karte');
  weg();
});

/* ------------------------------------------------------------------ Barrierefreiheit und Zusammenspiel */

test('Fokus: nach „Abbrechen“ im Namensfeld zurück zum „⋯“ des Eintrags; das Blatt hat Titel und Beschriftungen', MIT_DOM, async () => {
  const s = await oeffne('s1');
  const knopf = s.q('[data-menue-serie]');
  await klick(s, knopf);
  assert.equal(s.q('dialog.blatt[open]').getAttribute('aria-labelledby'), 'blatt-t');
  await klick(s, punkt(s, 'name'));
  await klick(s, leisteKnopf(s, 'Abbrechen'));
  await warte(10);
  assert.equal(blatt(s), null);
  assert.equal(s.el.shadowRoot.activeElement, knopf);
  weg();
});

test('Fokus: nach dem Löschen einer Folge geht der Fokus zur Überschrift (der Auslöser ist weg)', MIT_DOM, async () => {
  const s = await oeffne('s1');
  await folgeMenue(s, 'folge-01.mp3');
  await klick(s, punkt(s, 'papierkorb'));
  await klick(s, leisteKnopf(s, 'In den Papierkorb'));
  await warte(20);
  await s.flush();
  const aktiv = s.el.shadowRoot.activeElement;
  assert.ok(aktiv && (aktiv.matches('main h2') || aktiv.matches('[data-menue-folge]')), `Fokus liegt auf der Seite, nicht im Nichts: ${aktiv?.tagName}`);
  weg();
});

test('Zusammenspiel: Tipp auf eine Bibliothekszeile öffnet die Serienseite; „‹ Bibliothek“ führt zurück', MIT_DOM, async () => {
  const s = await seite({ viele: true, hash: '#bibliothek' });
  await s.flush(10);
  const zeile = s.q('.lrow');
  const id = zeile.dataset.serie;
  const name = zeile.querySelector('.lt').textContent;
  await geheZu(s, zeile.getAttribute('href'));
  await s.flush(8);
  assert.equal(s.q('main h2').textContent, name);
  assert.equal(aufrufe(s, 'serie/get').at(-1).serie_id, id);
  assert.equal(s.q('a[data-zurueck]').getAttribute('href'), '#bibliothek');
  await geheZu(s, '#bibliothek');
  assert.ok(s.q('.lrow'));
  weg();
});

test('AM19: serie/get kommt schon beim Antippen (Zeiger runter) und wird beim Seitenwechsel nur einmal gebraucht', MIT_DOM, async () => {
  const s = await seite({ viele: true, hash: '#bibliothek' });
  await s.flush(10);
  const zeile = s.q('.lrow');
  const id = zeile.dataset.serie;
  const vorher = aufrufe(s, 'serie/get').length;
  zeile.dispatchEvent(new window.Event('pointerdown', { bubbles: true, composed: true }));
  await warte(150); await s.flush(4);
  assert.equal(aufrufe(s, 'serie/get').length, vorher + 1, 'beim Antippen geholt');
  assert.equal(aufrufe(s, 'serie/get').at(-1).serie_id, id);
  await geheZu(s, zeile.getAttribute('href'));
  await s.flush(8);
  assert.equal(aufrufe(s, 'serie/get').length, vorher + 1, 'die Serienseite nimmt die Antwort und fragt nicht noch einmal');
  assert.ok(s.q('main h2'), 'die Seite steht');
  weg();
});

test('AM19: beim Scrollen über Zeilen wird nichts vorgeladen (Bewegung oder Abbruch des Zeigers)', MIT_DOM, async () => {
  const s = await seite({ viele: true, hash: '#bibliothek' });
  await s.flush(10);
  const zeile = s.q('.lrow');
  const vorher = aufrufe(s, 'serie/get').length;
  const ev = (typ, x, y) => { const e = new window.Event(typ, { bubbles: true, composed: true }); e.clientX = x; e.clientY = y; e.pointerType = 'touch'; zeile.dispatchEvent(e); };
  ev('pointerdown', 100, 100); ev('pointermove', 100, 130); // Finger wandert: Scrollen
  await warte(200); await s.flush(4);
  ev('pointerdown', 100, 100); ev('pointercancel', 100, 100); // der Browser übernimmt das Scrollen
  await warte(200); await s.flush(4);
  assert.equal(aufrufe(s, 'serie/get').length, vorher, 'nichts geholt');
  ev('pointerdown', 100, 100); ev('pointermove', 101, 102); // kleines Zittern ist noch Antippen
  await warte(200); await s.flush(4);
  assert.equal(aufrufe(s, 'serie/get').length, vorher + 1, 'ruhiges Antippen holt');
  weg();
});

test('AM19: zuletzt geöffnete Serien stehen sofort da (ohne auf serie/get zu warten) und werden still aufgefrischt; der frische Stand ersetzt den gemerkten', MIT_DOM, async () => {
  const s = await oeffne('s1');
  assert.equal(s.q('main h2').textContent, 'Die drei ???');
  await geheZu(s, '#serie-s2'); // eine andere dazwischen: die Seite hatte früher nur die letzte behalten
  assert.equal(s.q('main h2').textContent, 'Bibi Blocksberg');
  // serie/get dauert jetzt 300 ms, und s1 hat inzwischen einen neuen Namen
  const c = s.m.hass.connection; const alt = c.sendMessagePromise;
  c.sendMessagePromise = async (m) => { if (m.type === 'tobibox/serie/get') await warte(300); return alt(m); };
  s.m.backend.serien.s1.name = 'Die drei ??? (neu)';
  const n = aufrufe(s, 'serie/get').length;
  await geheZu(s, '#serie-s1');
  assert.equal(s.q('main h2').textContent, 'Die drei ???', 'sofort der gemerkte Stand, kein Ladeplatzhalter');
  assert.equal(s.q('main .laedt'), null);
  assert.deepEqual(namen(s), ['Der Rabe', 'Das Gespensterschloss', 'Der Super-Papagei']);
  await warte(400); await s.flush(8);
  assert.equal(aufrufe(s, 'serie/get').length, n + 1, 'trotzdem still aufgefrischt');
  assert.equal(s.q('main h2').textContent, 'Die drei ??? (neu)', 'danach gilt der frische Stand');
  await geheZu(s, '#serie-s2');
  await geheZu(s, '#serie-s1');
  assert.equal(s.q('main h2').textContent, 'Die drei ??? (neu)', 'auch der Speicher ist aufgefrischt');
  c.sendMessagePromise = alt;
  weg();
});

test('AM19: der Speicher hält höchstens 20 Serien; eine Serie, die es nicht mehr gibt, bleibt nicht stehen', MIT_DOM, async () => {
  const s = await oeffne('s1');
  const seiteObj = s.el._seiteObj;
  for (let i = 0; i < 25; i += 1) seiteObj._merke(`x${i}`, { id: `x${i}` });
  assert.equal(seiteObj._speicher.size, 20);
  assert.ok(!seiteObj._speicher.has('x0') && seiteObj._speicher.has('x24'), 'die ältesten fliegen raus');
  await geheZu(s, '#serie-s2');
  assert.ok(seiteObj._speicher.has('s1'), 'die verlassene Serie ist gemerkt');
  delete s.m.backend.serien.s1; // gelöscht, während man woanders war
  await geheZu(s, '#serie-s1');
  await s.flush(10);
  assert.ok(s.q('[data-zustand="weg"]'), 'nach dem Auffrischen: „Das gibt es nicht mehr“');
  assert.ok(!seiteObj._speicher.has('s1'));
  weg();
});

test('Seite beim Verlassen: laufende Antworten werden verworfen (kein Zeichnen auf der falschen Seite)', MIT_DOM, async () => {
  const s = await seite({ hash: '' });
  let los;
  s.m.on('tobibox/serie/get', async () => { await new Promise((r) => { los = r; }); return s.m.backend.serien.s1 && { ...s.m.backend.serien.s1, folgen: [], zuordnungen: [] }; });
  await geheZu(s, '#serie-s1');
  assert.equal(s.q('[aria-busy="true"]'), null, 'während die Serie lädt, bleibt die vorige Seite stehen (kein Platzhalter-Blitz, Befund Tobias 14.11.)');
  assert.ok(s.q('[data-start="schnellzugriff"]'));
  await geheZu(s, '#bibliothek');
  los();
  await s.flush(8);
  assert.equal(s.q('[data-folge]'), null);
  assert.equal(s.q('main h2').textContent, 'Bibliothek');
  weg();
});

/* ------------------------------------------------------------------ Computer (AB3): großer Kopf, Folgenliste mit Spalten */

test('Serienseite am Computer: großer Kopf mit Cover links, Titel und Menü rechts; Folgenliste mit Spalten Nr., Titel, Dauer', MIT_DOM, async () => {
  const s = await oeffne('s1', { breite: 1280 });
  assert.equal(s.el.getAttribute('data-layout'), 'seite');
  assert.ok(s.q('.se-hero .cover.se-xl'), 'Cover im Kopf');
  assert.equal(s.qa('[data-menue-serie]').length, 1, 'ein Menüknopf, nicht zwei');
  assert.ok(s.q('.se-hero [data-menue-serie]'), 'er sitzt im großen Kopf');
  assert.equal(s.q('.se-leiste [data-menue-serie]'), null);
  assert.equal(s.q('.se-hero h2').textContent, 'Die drei ???');
  assert.deepEqual(s.qa('.se-spalten span').map((x) => x.textContent), ['Nr.', 'Titel', 'Dauer', '']);
  assert.ok(s.q('.se-zeile .se-dauer'), 'die Dauer hat eine eigene Spalte');
  weg();
});

test('folgenMetaTeile: Dauer und Kapitel einzeln, folgenMeta setzt sie wie bisher zusammen', () => {
  assert.deepEqual(folgenMetaTeile({ dauer_s: 139 }), { dauer: '2:19', kapitel: '', groesse: '' });
  assert.deepEqual(folgenMetaTeile({ dauer_s: 60, kapitel: [{}, {}] }), { dauer: '1:00', kapitel: '2 Kapitel', groesse: '' });
  assert.deepEqual(folgenMetaTeile({}), { dauer: '', kapitel: '', groesse: '' });
});

/* ------------------------------------------------------------------ Altersfilter (AF2, Design altersfilter.md 5.3) */

const MIT_ALTER = [...FAEHIGKEITEN, 'alter'];
const alterBlatt = async (s) => { await menue(s); await klick(s, punkt(s, 'alter')); };
const alterKnoepfe = (s) => s.qa('dialog.blatt[open] [role="radio"]');
const gewaehlt = (s) => alterKnoepfe(s).filter((b) => b.getAttribute('aria-checked') === 'true').map((b) => b.dataset.alterWert);
const setzeFolgenAlter = (s, id, werte) => werte.forEach((w, i) => { if (w !== undefined) s.m.backend.serien[id].folgen[i].alter_ab = w; });

test('Alter: „ab X“ steht in der Kopfzeile, wenn die Kurzform alter_ab hat, auch ohne Fähigkeit; sonst nichts', MIT_DOM, async () => {
  const s = await seite({ hash: '' });
  beispiele(s.m);
  setzeFolgenAlter(s, 's1', [5, 3]);
  await geheZu(s, '#serie-s1'); await s.flush(10);
  assert.equal(s.q('[data-untertitel] [data-alter-ab]').textContent, 'ab 3', 'der kleinste Wert gilt');
  assert.match(s.q('[data-untertitel]').textContent, /^Hörspiel · 3 Folgen · .* · ab 3$|^Hörspiel · 3 Folgen · ab 3$/);
  await geheZu(s, '#serie-s2'); await s.flush(10);
  assert.equal(s.q('[data-alter-ab]'), null, 'ohne alter_ab keine Anzeige');
  weg();
});

test('Alter: mehrere Folgen behalten ihr „ab X“ an den Folgen; „ab X“ oben kommt von alter_hand, wenn gesetzt', MIT_DOM, async () => {
  const s = await seite({ hash: '', faehigkeiten: MIT_ALTER });
  beispiele(s.m);
  setzeFolgenAlter(s, 's1', [3, 5]);
  s.m.backend.serien.s1.alter_hand = 6;
  await geheZu(s, '#serie-s1'); await s.flush(10);
  assert.equal(s.q('[data-alter-ab]').textContent, 'ab 6');
  assert.deepEqual(s.qa('[data-folge] [data-alter]').map((x) => x.textContent), ['ab 3', 'ab 5'], 'die Folgen zeigen ihre eigenen Werte unverändert');
  weg();
});

test('Alter: Einzeltitel zeigt das Alter nur einmal, oben, nicht noch einmal an der einen Folge', MIT_DOM, async () => {
  const s = await oeffne('lied');
  s.m.backend.serien.lied.folgen[0].alter_ab = 1;
  await geheZu(s, '#serie-s1'); await geheZu(s, '#serie-lied'); await s.flush(10);
  assert.equal(s.q('[data-untertitel] [data-alter-ab]').textContent, 'ab 1');
  assert.equal(s.q('[data-einzel-info] [data-alter]'), null, 'nicht noch einmal an der einen Folge');
  assert.equal(s.qa('[data-alter], [data-alter-ab]').length, 1, 'genau einmal');
  weg();
});

test('Alter: Menüpunkt „Alter festlegen“ nur mit Fähigkeit „alter“; auch für Nicht-Administratoren (Recht alltag) und die alte Serie', MIT_DOM, async () => {
  const ohne = await oeffne('s1');
  await menue(ohne);
  assert.ok(!punkte(ohne).includes('alter'), 'ohne Fähigkeit kein Punkt');
  weg();
  const mit = await oeffne('s1', { faehigkeiten: MIT_ALTER });
  await menue(mit);
  assert.equal(punkt(mit, 'alter').textContent.trim(), 'Alter festlegen');
  assert.equal(punkte(mit).indexOf('alter'), punkte(mit).indexOf('art') + 1, 'gleich nach „Art ändern“');
  weg();
  const alltag = await oeffne('s1', { faehigkeiten: MIT_ALTER, nichtAdmin: true });
  await menue(alltag);
  assert.ok(punkte(alltag).includes('alter'));
  weg();
  const ue = await oeffne('s3', { faehigkeiten: MIT_ALTER });
  await menue(ue);
  assert.ok(punkte(ue).includes('alter'), 'auch die alte Serie (AF-6)');
  weg();
});

test('Alter: Blatt „Ab welchem Alter?“ mit Knöpfen 0 bis 12, radiogroup, aria-checked und aria-label; ohne alter_hand ist nichts gewählt und es gibt keine Löschzeile', MIT_DOM, async () => {
  const s = await oeffne('s1', { faehigkeiten: MIT_ALTER });
  await alterBlatt(s);
  assert.equal(titelBlatt(s), 'Ab welchem Alter?');
  assert.equal(s.qa('dialog.blatt[open] [role="radiogroup"]').length, 1);
  const k = alterKnoepfe(s);
  assert.equal(k.length, 13);
  assert.deepEqual(k.map((b) => b.textContent.trim()), Array.from({ length: 13 }, (_, i) => String(i)));
  assert.deepEqual([k[0], k[1], k[4]].map((b) => b.getAttribute('aria-label')), ['0 Jahre, für alle', '1 Jahr', '4 Jahre']);
  assert.deepEqual(gewaehlt(s), [], 'nichts gewählt');
  assert.equal(s.q('dialog.blatt[open] [data-alter-loeschen]'), null);
  await klick(s, k[4]);
  assert.deepEqual(gewaehlt(s), ['4']);
  assert.equal(alterKnoepfe(s)[4].getAttribute('aria-checked'), 'true');
  await klick(s, alterKnoepfe(s)[7]);
  assert.deepEqual(gewaehlt(s), ['7'], 'genau eine Wahl');
  weg();
});

test('Alter: Speichern sendet serie/alter_setzen mit alter_hand als Zahl; Meldung „Alter gespeichert: ab 4“; der Kopf zeigt ab 4', MIT_DOM, async () => {
  const s = await oeffne('s1', { faehigkeiten: MIT_ALTER });
  await alterBlatt(s);
  await klick(s, alterKnoepfe(s)[4]);
  await klick(s, leisteKnopf(s, 'Speichern'));
  const a = aufrufe(s, 'serie/alter_setzen').map(ohneId);
  assert.deepEqual(a, [{ serie_id: 's1', alter_hand: 4 }]);
  assert.strictEqual(a[0].alter_hand, 4);
  assert.equal(blatt(s), null, 'das Blatt schließt');
  assert.deepEqual(toasts(s), ['Alter gespeichert: ab 4']);
  assert.equal(s.q('[data-alter-ab]').textContent, 'ab 4');
  assert.ok(aufrufe(s, 'serie/get').length >= 2, 'die Serie wurde neu geladen');
  weg();
});

test('Alter: mit alter_hand ist der Wert vorgewählt; „Wert von Hand löschen“ nennt, was danach gilt; Speichern sendet null; „Alter entfernt“', MIT_DOM, async () => {
  const s = await oeffne('s1', { faehigkeiten: MIT_ALTER });
  setzeFolgenAlter(s, 's1', [5, 3]);
  s.m.backend.serien.s1.alter_hand = 6;
  await geheZu(s, '#serie-s2'); await geheZu(s, '#serie-s1'); await s.flush(10);
  await alterBlatt(s);
  assert.deepEqual(gewaehlt(s), ['6'], 'vorbelegt mit alter_hand');
  const zeile = s.q('dialog.blatt[open] [data-alter-loeschen]');
  assert.ok(zeile);
  assert.match(zeile.textContent, /Wert von Hand löschen/);
  assert.match(zeile.textContent, /Dann gilt wieder: ab 3/, 'der kleinste Shop-Wert der Folgen');
  await klick(s, zeile);
  assert.equal(s.q('dialog.blatt[open] [data-alter-loeschen]').getAttribute('aria-pressed'), 'true');
  assert.deepEqual(gewaehlt(s), [], 'die Zahl ist dann nicht mehr gewählt');
  await klick(s, leisteKnopf(s, 'Speichern'));
  assert.deepEqual(aufrufe(s, 'serie/alter_setzen').map(ohneId), [{ serie_id: 's1', alter_hand: null }]);
  assert.deepEqual(toasts(s), ['Alter entfernt']);
  assert.equal(s.q('[data-alter-ab]').textContent, 'ab 3', 'wieder der Shop-Wert');
  weg();
});

test('Alter: ohne Shop-Wert sagt die Löschzeile „Dann gibt es keine Altersangabe“; unverändert Speichern sendet nichts; Abbrechen auch nicht', MIT_DOM, async () => {
  const s = await oeffne('s1', { faehigkeiten: MIT_ALTER });
  s.m.backend.serien.s1.alter_hand = 2;
  await geheZu(s, '#serie-s2'); await geheZu(s, '#serie-s1'); await s.flush(10);
  await alterBlatt(s);
  assert.match(s.q('dialog.blatt[open] [data-alter-loeschen]').textContent, /Dann gibt es keine Altersangabe/);
  await klick(s, leisteKnopf(s, 'Speichern'));
  assert.equal(aufrufe(s, 'serie/alter_setzen').length, 0);
  assert.equal(blatt(s), null);
  await alterBlatt(s);
  await klick(s, alterKnoepfe(s)[9]);
  await klick(s, leisteKnopf(s, 'Abbrechen'));
  assert.equal(aufrufe(s, 'serie/alter_setzen').length, 0);
  await alterBlatt(s);
  assert.deepEqual(gewaehlt(s), ['2'], 'die Wahl wird nicht gemerkt, das Blatt startet mit dem gespeicherten Wert');
  weg();
});

test('Alter: Fehler beim Speichern zeigt die Meldung wie bei „Art ändern“, das Blatt bleibt offen', MIT_DOM, async () => {
  const s = await oeffne('s1', { faehigkeiten: MIT_ALTER });
  s.m.failNext('tobibox/serie/alter_setzen', 'medien_schreibfehler');
  await alterBlatt(s);
  await klick(s, alterKnoepfe(s)[3]);
  await klick(s, leisteKnopf(s, 'Speichern'));
  assert.ok(blatt(s), 'das Blatt bleibt offen');
  assert.deepEqual(gewaehlt(s), ['3'], 'die Wahl bleibt stehen');
  assert.equal(s.q('[data-alter-ab]'), null, 'nichts gespeichert');
  assert.match(s.q('.toast.err .tmsg').textContent, /Das Speichern auf dem NAS hat nicht geklappt/);
  await klick(s, leisteKnopf(s, 'Speichern'));
  assert.equal(blatt(s), null, 'beim zweiten Versuch klappt es');
  assert.equal(s.q('[data-alter-ab]').textContent, 'ab 3');
  weg();
});

test('Alter: ohne alter_ab an der Kurzform (ältere Integration) bleibt „ab X“ an der einen Folge, oben steht nichts', MIT_DOM, async () => {
  const s = await oeffne('s1');
  s.m.backend.serien.lied = { id: 'lied', name: 'Wiegenlied', typ: 'normal', ordner: 'W', pruefen: false, hinweise: [], art: 'musik', einzeln: true, cover_stand: null, folgen: [folge('w.mp3', 'Wiegenlied', { alter_ab: 2 })] };
  s.m.on('tobibox/serie/get', () => ({ id: 'lied', name: 'Wiegenlied', typ: 'normal', ordner: 'W', anzahl_folgen: 1, stand: 'x', art: 'musik', einzeln: true, kapitel_anzahl: 0, dauer_s: null, cover_stand: null, anzahl_tobies: 0, angelegt_am: '2026-10-01T10:00:00Z', pruefen: false, anzahl_pruefen: 0, hinweise: [], folgen: [folge('w.mp3', 'Wiegenlied', { alter_ab: 2, tobies: [] })], zuordnungen: [] }));
  await geheZu(s, '#serie-lied'); await s.flush(10);
  assert.equal(s.q('[data-alter-ab]'), null);
  assert.equal(s.q('[data-einzel-info] [data-alter]').textContent, 'ab 2');
  weg();
});

test('Alter: ungültige Werte (Kommazahl, 40, negativ) zeigt weder der Kopf noch die eine Folge', MIT_DOM, async () => {
  const s = await oeffne('lied');
  s.m.on('tobibox/serie/get', () => ({ id: 'lied', name: 'Wiegenlied', typ: 'normal', ordner: 'W', anzahl_folgen: 1, stand: 'x', art: 'musik', einzeln: true, kapitel_anzahl: 0, dauer_s: null, cover_stand: null, anzahl_tobies: 0, angelegt_am: '2026-10-01T10:00:00Z', pruefen: false, anzahl_pruefen: 0, hinweise: [], alter_ab: 40, folgen: [folge('w.mp3', 'Wiegenlied', { alter_ab: 2.5, tobies: [] })], zuordnungen: [] }));
  await geheZu(s, '#serie-lied'); await s.flush(10);
  assert.equal(s.qa('[data-alter-ab], [data-alter]').length, 0);
  weg();
});

/* ------------------------------------------------------------------ Auswahl je Box (AW4, Design auswahl-je-box.md 6) */

const MIT_AUSWAHL = [...FAEHIGKEITEN, 'auswahl'];
const haekchen = (s) => punkt(s, 'auf_boxen');

test('Auswahl: der Punkt „Auf die Boxen“ steht nur mit der Fähigkeit `auswahl`, auch bei der alten Serie (kein Sonderfall mehr)', MIT_DOM, async () => {
  const s = await oeffne('s1', { faehigkeiten: FAEHIGKEITEN });
  await menue(s);
  assert.equal(haekchen(s), null, 'ohne Fähigkeit kein Punkt');
  weg();
  const t = await oeffne('s1', { faehigkeiten: MIT_AUSWAHL });
  await menue(t);
  assert.ok(haekchen(t), 'mit Fähigkeit');
  assert.equal(haekchen(t).getAttribute('aria-pressed'), 'false');
  assert.ok(punkte(t).indexOf('auf_boxen') > punkte(t).indexOf('alter') || !punkte(t).includes('alter'), 'neben „Alter festlegen“');
  weg();
  const u = await oeffne('s3', { faehigkeiten: MIT_AUSWAHL });
  await menue(u);
  assert.ok(haekchen(u), 'die alte Serie hat das Häkchen wie jede Serie (Design Ohne Überraschung 3.1)');
  weg();
});

test('Auswahl: Tipp auf „Auf die Boxen“ sendet Befehl 67, meldet es und zeigt das Häkchen; noch einmal nimmt es', MIT_DOM, async () => {
  const s = await oeffne('s1', { faehigkeiten: MIT_AUSWAHL });
  await menue(s);
  assert.equal(haekchen(s).textContent.trim(), 'Auf die Boxen');
  await klick(s, haekchen(s));
  assert.deepEqual(aufrufe(s, 'serie/auf_boxen_setzen').map(ohneId), [{ serie_id: 's1', auf_boxen: true }]);
  assert.equal(s.m.backend.serien.s1.auf_boxen, true);
  assert.ok(toasts(s).some((t) => t.includes('kommt auf die Boxen')), toasts(s).join('|'));
  assert.equal(blatt(s), null, 'das Blatt schließt');
  assert.equal(s.q('[data-auswahl-zeile]').textContent, 'Auf den Boxen: mit Häkchen');
  await menue(s);
  assert.equal(haekchen(s).getAttribute('aria-pressed'), 'true');
  await klick(s, haekchen(s));
  assert.deepEqual(aufrufe(s, 'serie/auf_boxen_setzen').map(ohneId).at(-1), { serie_id: 's1', auf_boxen: false });
  assert.equal(s.q('[data-auswahl-zeile]'), null, 'ohne Grund keine Zeile');
  weg();
});

test('Auswahl: aus anderem Grund auf den Boxen (Tobie, Alter, neu): der Grund steht im Kopf und im Menü; „nur Folge“ bei Folgen-Zielen', MIT_DOM, async () => {
  const s = await oeffne('s1', { faehigkeiten: MIT_AUSWAHL });
  const sr = s.m.backend.serien.s1;
  sr.auswahl_grund = 'tobie'; sr.auswahl_umfang = 'ganz';
  await geheZu(s, '#serie-s2'); await geheZu(s, '#serie-s1'); await s.flush(10);
  assert.equal(s.q('[data-auswahl-zeile]').textContent, 'Auf den Boxen: wegen eines Tobies');
  await menue(s);
  assert.equal(s.q('dialog.blatt[open] [data-menue="auf_boxen"] [data-auswahl-grund]').textContent, 'Auf den Boxen: wegen eines Tobies', 'der Grund steht auch am Punkt');
  assert.equal(haekchen(s).getAttribute('aria-pressed'), 'false', 'ohne eigenes Häkchen');
  weg();
  const t = await oeffne('s1', { faehigkeiten: MIT_AUSWAHL });
  Object.assign(t.m.backend.serien.s1, { auswahl_grund: 'alter', auswahl_umfang: 'folge' });
  await geheZu(t, '#serie-s2'); await geheZu(t, '#serie-s1'); await t.flush(10);
  assert.equal(t.q('[data-auswahl-zeile]').textContent, 'Auf den Boxen: nur Folge, wegen des Alters');
  weg();
});

test('Auswahl: ohne die Fähigkeit steht keine Zeile im Kopf', MIT_DOM, async () => {
  const s = await oeffne('s1', { faehigkeiten: FAEHIGKEITEN });
  Object.assign(s.m.backend.serien.s1, { auswahl_grund: 'tobie' });
  await geheZu(s, '#serie-s2'); await geheZu(s, '#serie-s1'); await s.flush(10);
  assert.equal(s.q('[data-auswahl-zeile]'), null);
  weg();
});

test('Auswahl: Nicht-Administrator darf das Häkchen setzen (Recht alltag); Fehler `zu_viele_aenderungen` wird verständlich gezeigt', MIT_DOM, async () => {
  const s = await oeffne('s1', { faehigkeiten: MIT_AUSWAHL, istAdmin: false });
  await menue(s);
  await klick(s, haekchen(s));
  assert.equal(s.m.backend.serien.s1.auf_boxen, true, 'Alltag darf');
  s.m.failNext('tobibox/serie/auf_boxen_setzen', 'zu_viele_aenderungen');
  await menue(s);
  await klick(s, haekchen(s));
  assert.ok(s.qa('.toast').some((t) => t.textContent.includes('sehr viele Änderungen')), 'Text zum Mengenschutz');
  weg();
});
