/* Tests Box-Update auf der Seite Technik (Paket U3, Design box-update.md 6, Vertrag W Nr. 70 und `update_stand`).
 * Aufruf (ganze Suite): node --test homeassistant/tests/frontend/*.test.mjs
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { seite, geheZu, weg, MIT_DOM } from './dom-helfer.mjs';
import { FAEHIGKEITEN } from './mock-hass.mjs';

const { TECHNIK, fuellen } = await import('../../custom_components/tobibox/frontend/texte.js');
const { versionVergleich } = await import('../../custom_components/tobibox/frontend/seiten/technik.js');

const C1 = 'b7827b2' + 'a'.repeat(33);
const C2 = 'c'.repeat(40);
const T = TECHNIK.box.update;
const ALLE = [...FAEHIGKEITEN, 'konfig_lesen', 'hoerkopie', 'einstellungen', 'update'];
const OHNE = ALLE.filter((f) => f !== 'update');

const STAND = { version: '0.2.1', commit: C1, verfuegbar: '0.2.2', verfuegbar_commit: C2, fehlgeschlagen: null, geprueft_am: '2026-12-10T10:00:00Z' };

async function karte({ faehigkeiten = ALLE, stand = STAND, update = { zustand: 'ok', version: '0.2.1', grund: null }, online = true } = {}) {
  const s = await seite({ faehigkeiten, hash: '#technik-box-kueche' });
  await s.flush(10);
  await sende(s, { stand, update, online });
  return s;
}
const box = (s, id = 'kueche') => structuredClone(s.m.backend.boxen.find((b) => b.box === id));
/* Ein Ereignis `boxen`/`geaendert`, wie HA es nach jedem Status schickt; der Mock behält den Stand für `box/update`. */
async function sende(s, { stand = STAND, update, online = true, status = {} } = {}) {
  const bx = s.m.backend.boxen.find((b) => b.box === 'kueche');
  bx.online = online;
  bx.update_stand = stand;
  bx.status = { ...bx.status, version: stand?.version ?? undefined, update, ...status };
  const { ereignisse, ...rest } = structuredClone(bx); // eslint-disable-line no-unused-vars
  s.m.emit('boxen', 'geaendert', rest);
  await s.flush(10);
}
const q = (s, was) => s.q(`[data-karte="update"] [data-update="${was}"]`)?.textContent.trim() ?? null;
const knopf = (s) => s.q('[data-karte="update"] [data-aktion="update"]');
const befehle = (s) => s.m.aufrufe('tobibox/box/update');

test('versionVergleich: numerisch, 0.10.0 ist höher als 0.9.9; ungültig gibt null', () => {
  assert.equal(versionVergleich('0.10.0', '0.9.9'), 1);
  assert.equal(versionVergleich('0.2.1', '0.2.1'), 0);
  assert.equal(versionVergleich('0.2.9', '0.2.10'), -1);
  assert.equal(versionVergleich('0.2', '0.2.1'), null);
  assert.equal(versionVergleich(null, '0.2.1'), null);
});

test('Karte: laufende Version mit kurzem Commit, Verfügbares, Knopf „Aktualisieren“', MIT_DOM, async () => {
  const s = await karte();
  assert.equal(q(s, 'version'), fuellen(T.version, { version: '0.2.1', commit: 'b7827b2' }));
  assert.equal(q(s, 'version'), 'Version 0.2.1 (b7827b2)');
  assert.equal(q(s, 'verfuegbar'), 'Verfügbar: 0.2.2');
  assert.equal(knopf(s).textContent.trim(), 'Aktualisieren');
  assert.equal(knopf(s).disabled, false);
  assert.equal(q(s, 'zustand'), null, 'im Normalzustand steht kein Zustandstext da');
  weg();
});

test('Ohne die Fähigkeit update: keine Karte, kein Knopf, nie ein Befehl', MIT_DOM, async () => {
  const s = await karte({ faehigkeiten: OHNE });
  assert.equal(s.q('[data-karte="update"]'), null);
  assert.deepEqual(befehle(s), []);
  weg();
});

test('Knopf drückt: sendet nur box und anfrage_id, nie eine Version; danach ein Hinweis', MIT_DOM, async () => {
  const s = await karte();
  knopf(s).click();
  await s.flush(10);
  const aufrufe = befehle(s);
  assert.equal(aufrufe.length, 1);
  assert.deepEqual(Object.keys(aufrufe[0]).filter((k) => !['type', 'id'].includes(k)).sort(), ['anfrage_id', 'box']);
  assert.equal(aufrufe[0].box, 'kueche');
  assert.ok(s.qa('.toast').some((t) => t.textContent.includes(T.gesendet)));
  weg();
});

test('Knopf gesperrt oder weg: GitHub ohne Antwort („Verfügbar: unbekannt“), nichts Neueres, gleiche Version, schon fehlgeschlagen, Box offline', MIT_DOM, async () => {
  const s = await karte({ stand: { ...STAND, verfuegbar: null, verfuegbar_commit: null } });
  assert.equal(q(s, 'verfuegbar'), T.verfuegbar_unbekannt);
  assert.equal(knopf(s).disabled, true, 'ohne Antwort von GitHub');
  await sende(s, { stand: { ...STAND, verfuegbar: '0.2.1', verfuegbar_commit: C1 }, update: { zustand: 'ok', version: '0.2.1', grund: null } });
  assert.equal(knopf(s), null, 'gleiche Version: kein Knopf (B-236)');
  assert.ok(q(s, 'hinweis'), 'der erklärende Text bleibt');
  await sende(s, { stand: { ...STAND, version: '0.10.0', verfuegbar: '0.9.9' }, update: { zustand: 'ok', version: '0.10.0', grund: null } });
  assert.equal(knopf(s), null, 'numerisch: 0.9.9 ist nicht neuer als 0.10.0');
  await sende(s, { stand: { ...STAND, fehlgeschlagen: '0.2.2' }, update: { zustand: 'failed', version: '0.2.1', grund: 'x', ziel: '0.2.2', rueckfall: false } });
  assert.equal(knopf(s), null, 'diese Version ist schon einmal gescheitert');
  assert.match(q(s, 'hinweis'), /schon einmal nicht geklappt/);
  await sende(s, { stand: { ...STAND, verfuegbar: '0.2.3', fehlgeschlagen: '0.2.2' }, update: { zustand: 'failed', version: '0.2.1', grund: 'x', ziel: '0.2.2', rueckfall: false } });
  assert.equal(knopf(s).disabled, false, 'eine höhere Marke bietet es wieder an');
  await sende(s, { online: false, update: { zustand: 'ok', version: '0.2.1', grund: null } });
  assert.equal(knopf(s).disabled, true, 'Box offline');
  weg();
});

test('Kein Knopf, solange ein Update läuft (laeuft, testing, zurueck)', MIT_DOM, async () => {
  const s = await karte();
  for (const zustand of ['laeuft', 'testing', 'zurueck']) {
    await sende(s, { update: { zustand, version: '0.2.1', grund: null, ziel: '0.2.2' } });
    assert.equal(knopf(s), null, zustand);
    assert.ok(q(s, 'zustand'), 'der Zustandstext bleibt');
  }
  weg();
});

test('Texte je Zustand wie in der Tabelle von Abschnitt 6', MIT_DOM, async () => {
  const s = await karte();
  await sende(s, { update: { zustand: 'laeuft', version: '0.2.1', grund: null, ziel: '0.2.2' } });
  assert.equal(q(s, 'zustand'), 'Wird geladen … (die Box spielt weiter)');
  await sende(s, { update: { zustand: 'testing', version: '0.2.2', grund: null, ziel: '0.2.2' }, stand: { ...STAND, version: '0.2.2', commit: C2 } });
  assert.equal(q(s, 'zustand'), 'Wird geprüft …');
  assert.equal(q(s, 'version'), 'Version 0.2.2 (ccccccc)', 'die Version folgt dem Status');
  const FERTIG = { ...STAND, version: '0.2.2', commit: C2, verfuegbar: '0.2.2', aktualisiert_auf: '0.2.2', aktualisiert_am: '2026-12-11T10:00:00Z' }; // HA merkt den Übergang (B-207)
  await sende(s, { update: { zustand: 'ok', version: '0.2.2', grund: null }, stand: FERTIG });
  assert.equal(q(s, 'zustand'), 'Aktualisiert auf 0.2.2');
  assert.equal(s.q('[data-karte="update"] [data-update="zustand"]').classList.contains('warn'), false);
  // das Ergebnis bleibt, bis das nächste Update läuft
  await sende(s, { update: { zustand: 'ok', version: '0.2.2', grund: null }, stand: FERTIG });
  assert.equal(q(s, 'zustand'), 'Aktualisiert auf 0.2.2');
  await sende(s, { update: { zustand: 'laeuft', version: '0.2.2', grund: null, ziel: '0.2.3' }, stand: { ...STAND, version: '0.2.2', commit: C2, verfuegbar: '0.2.3' } });
  assert.equal(q(s, 'zustand'), 'Wird geladen … (die Box spielt weiter)');
  weg();
});

test('failed vor dem Umlegen: „Update nicht möglich: <Grund>“; nach dem Rückfall: „Zurück auf <Version>: <Grund>“', MIT_DOM, async () => {
  const s = await karte();
  await sende(s, { update: { zustand: 'failed', version: '0.2.1', grund: 'Kein Platz auf der Box.', ziel: '0.2.2', rueckfall: false }, stand: { ...STAND, fehlgeschlagen: '0.2.2' } });
  assert.equal(q(s, 'zustand'), 'Update nicht möglich: Kein Platz auf der Box.');
  assert.ok(s.q('[data-update="zustand"]').classList.contains('warn'));
  await sende(s, { update: { zustand: 'failed', version: '0.2.1', grund: 'Der neue Stand lief nicht an.', ziel: '0.2.2', rueckfall: true }, stand: { ...STAND, fehlgeschlagen: '0.2.2' } });
  assert.equal(q(s, 'zustand'), 'Zurück auf 0.2.1: Der neue Stand lief nicht an.');
  await sende(s, { update: { zustand: 'failed', version: '0.2.1', grund: null, ziel: '0.2.2', rueckfall: true }, stand: { ...STAND, fehlgeschlagen: '0.2.2' } });
  assert.equal(q(s, 'zustand'), 'Zurück auf 0.2.1.');
  await sende(s, { update: { zustand: 'failed', version: '0.2.1', grund: '  ', ziel: '0.2.2' }, stand: { ...STAND, fehlgeschlagen: '0.2.2' } });
  assert.equal(q(s, 'zustand'), 'Update nicht möglich.', 'ohne rueckfall gilt „vor dem Umlegen“');
  weg();
});

test('Version unbekannt (noch kein Status): „Version unbekannt“, der Knopf bleibt, wenn etwas verfügbar ist', MIT_DOM, async () => {
  const s = await karte({ stand: { ...STAND, version: null, commit: null }, update: undefined });
  assert.equal(q(s, 'version'), T.version_unbekannt);
  assert.equal(knopf(s).disabled, false);
  weg();
});

test('Fehler des Backends in Worten: github_nicht_erreichbar und keine_neuere_version; danach wird die Anzeige neu gelesen', MIT_DOM, async () => {
  const s = await karte();
  const gelesen = () => s.m.aufrufe('tobibox/boxen/list').length;
  const n = gelesen();
  s.m.failNext('tobibox/box/update', 'github_nicht_erreichbar');
  knopf(s).click();
  await s.flush(10);
  assert.ok(s.qa('dialog[open], .toast').some((e) => /GitHub antwortet gerade nicht/.test(e.textContent)), 'Text in Worten');
  assert.ok(gelesen() > n, 'die Anzeige wurde neu gelesen');
  s.m.failNext('tobibox/box/update', 'keine_neuere_version');
  const m = gelesen();
  knopf(s).click();
  await s.flush(10);
  assert.ok(s.qa('dialog[open], .toast').some((e) => /keine neuere Version/.test(e.textContent)));
  assert.ok(gelesen() > m);
  weg();
});

test('CU3-11: ein grauer Knopf hat einen Grund in einfachen Worten', MIT_DOM, async () => {
  const s = await karte({ stand: { ...STAND, verfuegbar: null, verfuegbar_commit: null } });
  assert.equal(q(s, 'hinweis'), T.hinweis.github_unbekannt);
  await sende(s, { stand: { ...STAND, verfuegbar: '0.2.1', verfuegbar_commit: C1 }, update: { zustand: 'ok', version: '0.2.1', grund: null } });
  assert.equal(q(s, 'hinweis'), T.hinweis.aktuell);
  await sende(s, { stand: { ...STAND, fehlgeschlagen: '0.2.2' }, update: { zustand: 'failed', version: '0.2.1', grund: 'x', ziel: '0.2.2', rueckfall: false } });
  assert.equal(q(s, 'hinweis'), fuellen(T.hinweis.fehlgeschlagen, { version: '0.2.2' }));
  await sende(s, { online: false, update: { zustand: 'ok', version: '0.2.1', grund: null } });
  assert.equal(q(s, 'hinweis'), T.hinweis.offline);
  // Knopf frei oder Update im Gang: kein Hinweis
  await sende(s, { stand: STAND, update: { zustand: 'ok', version: '0.2.1', grund: null } });
  assert.equal(q(s, 'hinweis'), null);
  await sende(s, { update: { zustand: 'laeuft', version: '0.2.1', grund: null, ziel: '0.2.2' } });
  assert.equal(q(s, 'hinweis'), null);
  weg();
});

test('CU3-12: ein Ereignis einer unbekannten Box liest die Liste neu', MIT_DOM, async () => {
  const s = await karte();
  const n = s.m.aufrufe('tobibox/boxen/list').length;
  const neu = { ...structuredClone(box(s)), box: 'garten' };
  delete neu.ereignisse;
  s.m.backend.boxen.push(structuredClone(neu));
  s.m.emit('boxen', 'geaendert', neu);
  await s.flush(10);
  assert.ok(s.m.aufrufe('tobibox/boxen/list').length > n);
  weg();
});

test('B-207: „Aktualisiert auf X“ kommt aus update_stand.aktualisiert_auf, nicht aus dem Weg dieser Seiteninstanz', MIT_DOM, async () => {
  // die Seite hat nie laeuft/testing gesehen (neu geladen, anderes Gerät, Seite zwischendurch verlassen): das Feld genügt
  const s = await karte({ stand: { ...STAND, aktualisiert_auf: '0.2.1', aktualisiert_am: '2026-12-11T10:00:00Z' } });
  assert.equal(q(s, 'zustand'), 'Aktualisiert auf 0.2.1');
  assert.equal(s.q('[data-karte="update"] [data-update="zustand"]').classList.contains('warn'), false);
  weg();
});

test('B-207: ohne Feld, bei anderer Version, im Gang oder nach failed steht keine Erfolgsmeldung', MIT_DOM, async () => {
  const s = await karte();
  assert.equal(q(s, 'zustand'), null, 'kein Feld: kein Text');
  await sende(s, { stand: { ...STAND, aktualisiert_auf: '0.2.0', aktualisiert_am: '2026-12-11T10:00:00Z' } });
  assert.equal(q(s, 'zustand'), null, 'das Feld nennt eine andere Version als die laufende');
  await sende(s, { stand: { ...STAND, aktualisiert_auf: null, aktualisiert_am: null }, update: { zustand: 'laeuft', version: '0.2.1', grund: null, ziel: '0.2.2' } });
  assert.equal(q(s, 'zustand'), T.zustand.laeuft, 'HA hat das Feld beim Start des Updates gelöscht');
  await sende(s, { stand: { ...STAND, aktualisiert_auf: '0.2.1', aktualisiert_am: '2026-12-11T10:00:00Z' }, update: { zustand: 'failed', version: '0.2.1', grund: 'x', ziel: '0.2.2', rueckfall: false } });
  assert.notEqual(q(s, 'zustand'), 'Aktualisiert auf 0.2.1', 'bei failed zeigt die Karte das Ergebnis des Fehlschlags');
  weg();
});

test('CU3-7: nur die Seite Technik fragt boxen/list mit update_pruefen=true', MIT_DOM, async () => {
  const s = await seite({ faehigkeiten: ALLE, hash: '#technik-box-kueche' });
  await s.flush(10);
  const aufrufe = s.m.aufrufe('tobibox/boxen/list');
  assert.ok(aufrufe.length >= 1);
  assert.ok(aufrufe.some((a) => a.update_pruefen === true), 'Technik setzt update_pruefen');
  weg();
});

test('CU3-7: ohne die Fähigkeit update sendet die Seite den Parameter nicht', MIT_DOM, async () => {
  const s = await seite({ faehigkeiten: OHNE, hash: '#technik-box-kueche' });
  await s.flush(10);
  const aufrufe = s.m.aufrufe('tobibox/boxen/list');
  assert.ok(aufrufe.length >= 1);
  assert.ok(aufrufe.every((a) => !('update_pruefen' in a)));
  weg();
});

test('CU3-8: update_laeuft in Worten, die Anzeige wird neu gelesen', MIT_DOM, async () => {
  const s = await karte();
  const n = s.m.aufrufe('tobibox/boxen/list').length;
  s.m.failNext('tobibox/box/update', 'update_laeuft');
  knopf(s).click();
  await s.flush(10);
  assert.ok(s.qa('dialog[open], .toast').some((e) => /läuft schon ein Update/.test(e.textContent)), 'Text in Worten');
  assert.ok(s.m.aufrufe('tobibox/boxen/list').length > n);
  weg();
});
