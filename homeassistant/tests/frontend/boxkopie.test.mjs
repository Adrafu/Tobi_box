/* Tests der Anzeige zu den Box-Kopien (Schneller Start, S2; Design 8): die Zeile in der Ansicht einer Folge, der Zähler und der Grund unter „Technik“. Aufruf: node --test homeassistant/tests/frontend
 *
 * Geprüft: Zeile je Zustand (`fertig` mit Stücken und MB, `wartet`, `wartet_auf_lautheit`, `fertig` ohne Lautstärke-Messung, `fehler` nur für Administratoren, mit Grund),
 * keine Zeile ohne die Fähigkeit `boxkopie` und ohne das Feld, Zähler der Schlange (ohne Höchstwerte) und Grund `boxkopie_grund` unter „Technik“, Nachladen bei `serien_geaendert`.
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { geheZu, weg, MIT_DOM, domBereit, seite } from './dom-helfer.mjs';
import { FAEHIGKEITEN } from './mock-hass.mjs';
import { mockAudio, spielSeite, REIN } from './player-helfer.mjs';

if (MIT_DOM.skip === false) await domBereit();
const { SERIE, TECHNIK } = await import('../../custom_components/tobibox/frontend/texte.js');

function mit(name, fn, opts = MIT_DOM) {
  test(name, opts, async (t) => {
    const au = await mockAudio();
    try { await fn(t, au); } finally { weg(); au.zurueck(); try { window.localStorage.clear(); } catch { /* ohne */ } }
  });
}

const MIT = [...REIN, 'boxkopie'];

async function serienSeite(boxkopie, opts = {}) {
  const s = await spielSeite({ faehigkeiten: MIT, ...opts });
  if (boxkopie !== undefined) s.m.backend.serien.s1.folgen[0].boxkopie = boxkopie;
  await geheZu(s, '#serie-s1');
  await s.flush(10);
  return s;
}

const zeile = (s) => s.q('[data-folge] [data-boxkopie]');

mit('Serie: „Für die Boxen vorbereitet (14 Stücke, 69 MB).“ mit Zahl der Stücke und Größe', async () => {
  const s = await serienSeite({ zustand: 'fertig', kopie_art: 'abschnitte', stuecke: 14, bytes: 72_400_000 /* 69 MiB, R11-8 */ });
  assert.equal(zeile(s).textContent.trim(), 'Für die Boxen vorbereitet (14 Stücke, 69 MB).');
  assert.equal(zeile(s).getAttribute('data-boxkopie'), 'fertig');
  assert.equal(s.qa('[data-boxkopie]').length, 1, 'nur die Folge mit Kopie');
  const eins = await serienSeite({ zustand: 'fertig', kopie_art: 'abschnitte', stuecke: 1, bytes: 1_000_000 });
  assert.equal(zeile(eins).textContent.trim(), 'Für die Boxen vorbereitet (1 Stück, 1 MB).');
});

mit('Serie: wartet, wartet auf die Lautstärke-Messung, ohne Lautstärke-Messung vorbereitet', async () => {
  assert.equal(zeile(await serienSeite({ zustand: 'wartet' })).textContent.trim(), SERIE.boxkopie.wartet);
  assert.equal(SERIE.boxkopie.wartet, 'Wird für die Boxen vorbereitet.');
  assert.equal(zeile(await serienSeite({ zustand: 'wartet_auf_lautheit' })).textContent.trim(), 'Wartet auf die Lautstärke-Messung.');
  const o = await serienSeite({ zustand: 'fertig', kopie_art: 'kapitel', stuecke: 3, bytes: 5_000_000, grund: 'ohne_lautheit' });
  assert.equal(zeile(o).textContent.trim(), 'Ohne Lautstärke-Messung vorbereitet.');
});

mit('Serie: „nicht vorbereitet“ mit Grund nur für Administratoren', async () => {
  const erwartet = { unplausibel: 'Datei wirkt beschädigt', kodieren_fehlgeschlagen: 'Datei wirkt beschädigt', zu_lang: 'zu lang', zeitgrenze: 'Umwandeln dauerte zu lange', kein_speicher: 'kein Platz', kontingent: 'der Platz für Box-Kopien ist voll', ffmpeg_fehlt: 'Umwandler fehlt', vbr_ohne_lame: 'ffmpeg ohne libmp3lame kann diese Datei nicht umwandeln', kein_mp3: 'keine echte mp3-Datei, darum keine Box-Kopie', name_zu_lang: 'Name der Folge zu lang', original_aendert_sich: 'die Datei ändert sich laufend' };
  for (const [grund, text] of Object.entries(erwartet)) {
    const s = await serienSeite({ zustand: 'fehler', grund });
    assert.equal(zeile(s).textContent.trim(), `Für die Boxen nicht vorbereitet: ${text}.`, grund);
  }
  const ohne = await serienSeite({ zustand: 'fehler', grund: 'unbekannt_xyz' });
  assert.equal(zeile(ohne).textContent.trim(), 'Für die Boxen nicht vorbereitet.');
  const alltag = await serienSeite({ zustand: 'fehler', grund: 'zu_lang' }, { darf: true, istAdmin: false });
  assert.ok(alltag.q('[data-folge]'));
  assert.equal(zeile(alltag), null, 'Nicht-Administratoren sehen den Fehler nicht');
  const gut = await serienSeite({ zustand: 'fertig', kopie_art: 'abschnitte', stuecke: 2, bytes: 3_000_000 }, { darf: true, istAdmin: false });
  assert.ok(zeile(gut), 'der Alltagsstand „vorbereitet“ steht für alle da');
});

mit('Serie: ohne die Fähigkeit `boxkopie` oder ohne das Feld keine Zeile', async () => {
  const ohneFae = await serienSeite({ zustand: 'fertig', kopie_art: 'abschnitte', stuecke: 2, bytes: 3_000_000 }, { faehigkeiten: REIN });
  assert.ok(ohneFae.q('[data-folge]'));
  assert.equal(ohneFae.q('[data-boxkopie]'), null);
  const ohneFeld = await serienSeite(undefined);
  assert.equal(ohneFeld.q('[data-boxkopie]'), null);
  const kaputt = await serienSeite('fertig');
  assert.equal(kaputt.q('[data-boxkopie]'), null);
});

const ALLE = [...FAEHIGKEITEN, 'konfig_lesen', 'konfig_staende', 'hoerkopie', 'boxkopie', 'einstellungen', 'eingang_entfernen', 'zuordnung_uid'];
async function technik(grenzen, opts = {}) {
  const s = await seite({ hash: '', faehigkeiten: ALLE, ...opts });
  const antwort = () => ({ v: 1, version: '0.1.0', darf_schreiben: true, faehigkeiten: opts.faehigkeiten || ALLE, boxen: [], konfig: s.m.backend.konfig, grenzen: typeof grenzen === 'function' ? grenzen() : grenzen });
  s.m.on('tobibox/hello', antwort);
  await geheZu(s, '#technik-speicher');
  await s.flush(12);
  return s;
}

mit('Technik: Zähler der Schlange der Box-Kopien ohne Höchstwerte und der Grund', async () => {
  const s = await technik({ boxkopie_schlange: { dateien: 3, bytes: 1.4e9 }, boxkopie_grund: null });
  assert.equal(s.q('[data-boxkopien-schlange]').textContent.trim(), 'Für die Boxen vorbereiten: 3 Folgen warten (1,4 GB)');
  assert.equal(s.q('[data-boxkopien-grund]'), null, 'kein Grund: nichts zu zeigen');
  const eins = await technik({ boxkopie_schlange: { dateien: 1, bytes: 2e9 }, boxkopie_grund: null });
  assert.equal(eins.q('[data-boxkopien-schlange]').textContent.trim(), 'Für die Boxen vorbereiten: 1 Folge wartet (2 GB)');
  const leer = await technik({ boxkopie_schlange: { dateien: 0, bytes: 0 }, boxkopie_grund: null });
  assert.equal(leer.q('[data-boxkopien-schlange]').textContent.trim(), TECHNIK.aufraeumen.boxkopien_leer);
  const nurSchneiden = await technik({ boxkopie_schlange: { dateien: 0, bytes: 0 }, boxkopie_grund: 'nur_schneiden' });
  assert.equal(nurSchneiden.q('[data-boxkopien-grund]').textContent.trim(), TECHNIK.aufraeumen.boxkopien_grund.nur_schneiden);
});

mit('Technik: ohne Fähigkeit oder ohne Angaben im Backend nichts; unbekannter Grund und kaputter Zähler werden nicht gezeigt', async () => {
  const ohneFae = await technik({ boxkopie_schlange: { dateien: 3, bytes: 1e9 }, boxkopie_grund: null }, { faehigkeiten: ALLE.filter((f) => f !== 'boxkopie') });
  assert.equal(ohneFae.q('[data-boxkopien-schlange]'), null);
  const ohneAngabe = await technik({});
  assert.equal(ohneAngabe.q('[data-boxkopien-schlange]'), null);
  assert.equal(ohneAngabe.q('[data-boxkopien-grund]'), null);
  const kaputt = await technik({ boxkopie_schlange: { dateien: 'drei' }, boxkopie_grund: 'gibtsnicht' });
  assert.equal(kaputt.q('[data-boxkopien-schlange]'), null);
  assert.equal(kaputt.q('[data-boxkopien-grund]'), null);
  // CH-7: fehlt ffmpeg ganz, fehlen `hoerkopie` und `boxkopie`; der Grund steht trotzdem da
  const fehlt = await technik({ boxkopie_schlange: { dateien: 0, bytes: 0 }, boxkopie_grund: 'kein_ffprobe' }, { faehigkeiten: ALLE.filter((f) => f !== 'boxkopie' && f !== 'hoerkopie') });
  assert.equal(fehlt.q('[data-boxkopien-grund]').textContent.trim(), TECHNIK.aufraeumen.boxkopien_grund.kein_ffprobe, 'der Grund steht auch ohne beide Fähigkeiten da');
  assert.equal(fehlt.q('[data-boxkopien-schlange]'), null);
  assert.equal(fehlt.q('[data-aktion="hoerkopien"]'), null);
  const kein = await technik({ boxkopie_schlange: null, boxkopie_grund: 'kein_segment' }, { faehigkeiten: ALLE.filter((f) => f !== 'boxkopie' && f !== 'hoerkopie') });
  assert.equal(kein.q('[data-boxkopien-grund]').textContent.trim(), 'Vorbereiten für die Boxen ist nicht möglich: ffmpeg fehlt oder kann nicht in Stücke teilen.');
});

mit('Technik: hört auf `serien_geaendert` und liest den Zähler neu', async () => {
  let n = 3;
  const s = await technik(() => ({ boxkopie_schlange: { dateien: n, bytes: 1e9 }, boxkopie_grund: null }));
  assert.match(s.q('[data-boxkopien-schlange]').textContent, /3 Folgen/);
  n = 2;
  s.m.emit('medien', 'serien_geaendert', { serie_ids: ['s1'] });
  await s.flush(12);
  assert.match(s.q('[data-boxkopien-schlange]').textContent, /2 Folgen/);
  const zahl = s.m.aufrufe('tobibox/hello').length;
  n = 1;
  s.m.emit('medien', 'serien_geaendert', { serie_ids: ['s1'] });
  s.m.emit('medien', 'serien_geaendert', { serie_ids: ['s1'] });
  await s.flush(12);
  assert.ok(s.m.aufrufe('tobibox/hello').length <= zahl + 2);
  assert.match(s.q('[data-boxkopien-schlange]').textContent, /1 Folge wartet/);
});

mit('Technik: Ereignisse während einer laufenden Abfrage gehen nicht verloren (CH-11)', async () => {
  let n = 3;
  const s = await technik(() => ({ boxkopie_schlange: { dateien: n, bytes: 1e9 }, boxkopie_grund: null }));
  const vorher = s.m.aufrufe('tobibox/hello').length;
  n = 1;
  s.m.emit('medien', 'serien_geaendert', { serie_ids: ['s1'] }); // startet die Abfrage
  n = 0;
  s.m.emit('medien', 'serien_geaendert', { serie_ids: ['s1'] }); // kommt, während sie läuft
  await s.flush(15);
  assert.equal(s.m.aufrufe('tobibox/hello').length - vorher, 2, 'eine zweite Abfrage holt das Ereignis nach');
  assert.equal(s.q('[data-boxkopien-schlange]').textContent.trim(), TECHNIK.aufraeumen.boxkopien_leer, 'der Zähler zeigt den letzten Stand');
});

mit('Technik: derselbe Knopf erzeugt auch die Box-Kopien neu (Befehl 45 mit kopie "box", CH-3)', async () => {
  const s = await technik({ boxkopie_schlange: { dateien: 0, bytes: 0 }, boxkopie_grund: null });
  s.q('[data-aktion="hoerkopien"]').click();
  await s.flush(15);
  const c = s.m.aufrufe('tobibox/hoerkopie/neu_erzeugen');
  assert.equal(c.length, 2);
  assert.ok(c.some((x) => !('kopie' in x)), 'Hörkopien wie bisher, ohne `kopie`');
  assert.ok(c.some((x) => x.kopie === 'box'));
  assert.ok(s.q('[data-aktion="hoerkopien"]'));
  const ohne = await technik({ boxkopie_schlange: { dateien: 0, bytes: 0 }, boxkopie_grund: null }, { faehigkeiten: ALLE.filter((f) => f !== 'boxkopie') });
  ohne.q('[data-aktion="hoerkopien"]').click();
  await ohne.flush(15);
  assert.equal(ohne.m.aufrufe('tobibox/hoerkopie/neu_erzeugen').length, 1, 'ohne Fähigkeit `boxkopie` nie die Variante');
  assert.ok(!ohne.m.aufrufe('tobibox/hoerkopie/neu_erzeugen').some((x) => x.kopie));
});

test('Texte: die Sätze zu den Box-Kopien stehen in texte.js', () => {
  assert.equal(SERIE.boxkopie.fertig, 'Für die Boxen vorbereitet ({stuecke}, {mb} MB).');
  assert.equal(SERIE.boxkopie.fehler, 'Für die Boxen nicht vorbereitet: {grund}.');
  for (const g of ['name_zu_lang', 'original_aendert_sich', 'vbr_ohne_lame', 'kein_mp3']) assert.ok(SERIE.boxkopie.grund[g], g);
  for (const g of ['kein_ffprobe', 'kein_segment', 'kein_silencedetect', 'nur_schneiden']) assert.ok(TECHNIK.aufraeumen.boxkopien_grund[g], g);
});
