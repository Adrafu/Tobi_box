/* Tests der Seiten „Geräte“ und Box-Detail (AP A7b, Design 3.4, 5.1.1, 5.1.2, 5.8). Aufruf: node --test homeassistant/tests/frontend
 *
 * Box-Karten mit Status-Sätzen, Box-Detail für Administratoren und andere, Gute-Nacht-Schnellwahl, Wochenansicht der Leise-Zeiten
 * (Abschnitte, Mitternacht, „Jetzt: …“), Blatt zum Anlegen, Ändern und Löschen, `erwartet_revision`, Zeitzone, leere Zustände.
 * Backend aus mock-hass.mjs (`istAdmin: false` = Alltag: schreiben ja, Technik nein).
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { seite, geheZu, weg, warte, tippe, MIT_DOM } from './dom-helfer.mjs';
import { FAEHIGKEITEN, FAEHIGKEITEN_V11 } from './mock-hass.mjs';

const G = await import('../../custom_components/tobibox/frontend/seiten/geraete.js');
const texteModul = await import('../../custom_components/tobibox/frontend/texte.js');
const { ABENDS, AUSWAHL, GERAETE_SEITE, LEISE, STATUS, LEER, fuellen, fehlerText } = texteModul;

const ALLE = [...FAEHIGKEITEN, ...FAEHIGKEITEN_V11];
const W_NACHT = { id: 'nacht', tage: [7, 1, 2, 3, 4], von: '19:30', bis: '06:30', wirkung: 'stumm' }; // So bis Do 19:30 bis 6:30
const W_MITTAG = { id: 'mittag', tage: [1, 2, 3, 4, 5], von: '13:00', bis: '14:00', wirkung: 'leiser', grenze: 25 };

/* Seite „Geräte“; `fenster` und `zone` stehen im Backend, bevor die Seite lädt. */
async function geraete({ fenster = [], zone, aw = null, ...opts } = {}) {
  const s = await seite({ faehigkeiten: ALLE, hash: '#start', ...opts });
  if (aw) Object.assign(s.m.backend, aw); // Auswahl je Box: auswahlInfo, auswahlAlter, auswahlEntfaellt
  s.m.backend.einstellungen.leise_zeiten.fenster = structuredClone(fenster);
  if (zone) s.m.backend.einstellungen.leise_zeiten.zeitzone = zone;
  await geheZu(s, '#geraete');
  await s.flush(10);
  s.seite = s.el._seiten.geraete;
  return s;
}

/* Setzt die Uhr der Wochenansicht (Berliner Zeit angegeben als UTC-Zeitpunkt) und zeichnet neu. */
async function uhr(s, iso) {
  s.seite.jetzt = () => new Date(iso);
  s.el.requestUpdate();
  await s.flush();
}

const box = (s, id = 'kueche') => structuredClone(s.m.backend.boxen.find((b) => b.box === id));
async function sende(s, b) {
  const { ereignisse, ...rest } = b; // eslint-disable-line no-unused-vars
  s.m.emit('boxen', 'geaendert', rest);
  await s.flush(10);
}
const spielt = (s, st = {}, extra = {}) => sende(s, { ...box(s), anzeige: 'Küche', online: true, ...extra, status: { ...box(s).status, zustand: 'spielt', serie: { id: 's1', name: 'Die drei ???' }, folge: { name: 'folge-01.mp3', track: 0 }, akku_prozent: 80, lader: false, ...st } });
const karte = (s, id = 'kueche') => s.q(`a.gstatus[data-box="${id}"]`);
const satz = (s, id = 'kueche') => karte(s, id).querySelector('.sent').textContent.trim();
const neben = (s, id = 'kueche') => karte(s, id).querySelector('[data-nebentext]')?.textContent.trim() ?? '';
const klick = async (s, el) => { el.click(); await warte(20); await s.flush(10); };
const blatt = (s) => s.q('dialog.blatt');
const wirkungsKnopf = (s, text) => s.qa('dialog .seg2 button').find((b) => b.textContent.trim() === text);
const setZeit = (feld, wert) => { feld.value = wert; feld.dispatchEvent(new window.Event('change', { bubbles: true })); };
const speichern = (s) => s.q('dialog .knoepfe button.primary');

/* ------------------------------------------------------------------ reine Funktionen */

test('leiseAbschnitte(): So 19:30 bis 6:30 füllt den Sonntag ab 19:30 und den Montag bis 6:30', () => {
  const a = G.leiseAbschnitte([W_NACHT]);
  assert.deepEqual(a[7].map((g) => [g.a, g.b, g.fortsetzung]), [[1170, 1440, false]]);
  assert.deepEqual(a[1].filter((g) => g.fortsetzung).map((g) => [g.a, g.b, g.vontag]), [[0, 390, 7]], 'Montag trägt den Rest des Sonntags');
  assert.deepEqual(a[5].map((g) => [g.a, g.b, g.fortsetzung, g.vontag]), [[0, 390, true, 4]], 'Freitag: nur der Rest des Donnerstags');
  assert.deepEqual(a[6], [], 'Samstag bleibt leer');
  const tag = G.leiseAbschnitte([{ ...W_MITTAG, tage: [3] }]);
  assert.deepEqual(tag[3].map((g) => [g.a, g.b]), [[780, 840]]);
  assert.deepEqual(G.leiseAbschnitte([]), { 1: [], 2: [], 3: [], 4: [], 5: [], 6: [], 7: [] });
});

test('jetztSatz(): leiser, still (auch über Mitternacht), normal mit nächster Leise-Zeit, still geht vor leiser', () => {
  const a = G.leiseAbschnitte([W_NACHT, W_MITTAG]);
  assert.deepEqual(G.jetztSatz(a, { tag: 1, min: 13 * 60 + 30 }), { text: 'Jetzt: leiser bis 14:00', art: 'leiser' });
  assert.deepEqual(G.jetztSatz(a, { tag: 7, min: 20 * 60 }), { text: 'Jetzt: still bis 6:30', art: 'still' }, 'So 20:00: bis zum Ende am Montag');
  assert.deepEqual(G.jetztSatz(a, { tag: 1, min: 3 * 60 }), { text: 'Jetzt: still bis 6:30', art: 'still' }, 'Mo 3:00: Fortsetzung des Sonntags');
  assert.deepEqual(G.jetztSatz(a, { tag: 5, min: 12 * 60 }), { text: 'Jetzt: normale Lautstärke, die nächste Leise-Zeit beginnt um 13:00', art: 'normal' });
  assert.deepEqual(G.jetztSatz(a, { tag: 6, min: 12 * 60 }), { text: 'Jetzt: normale Lautstärke', art: 'normal' });
  const beides = G.leiseAbschnitte([{ ...W_MITTAG, tage: [2], von: '12:00', bis: '16:00' }, { id: 'x', tage: [2], von: '13:00', bis: '14:00', wirkung: 'stumm' }]);
  assert.equal(G.jetztSatz(beides, { tag: 2, min: 13 * 60 + 10 }).art, 'still');
  assert.equal(G.jetztSatz(G.leiseAbschnitte([]), { tag: 1, min: 0 }).text, ABENDS.leise.jetzt_normal_ohne);
});

test('jetztInZone(): Wochentag und Minuten in der Zeitzone der Leise-Zeiten', () => {
  assert.deepEqual(G.jetztInZone('Europe/Berlin', new Date('2026-11-13T11:00:00Z')), { tag: 5, min: 12 * 60 }); // Freitag
  assert.deepEqual(G.jetztInZone('Europe/Berlin', new Date('2026-11-15T23:30:00Z')), { tag: 1, min: 30 }, 'über Mitternacht: schon Montag');
  assert.deepEqual(G.jetztInZone('America/New_York', new Date('2026-11-15T03:00:00Z')), { tag: 6, min: 22 * 60 }, 'Samstagabend dort');
  assert.equal(typeof G.jetztInZone('Gibt/Es/Nicht').min, 'number', 'unbekannte Zone: Ortszeit statt Fehler');
});

test('Hilfen: Zeiten, Tage, letzte Meldung', () => {
  assert.equal(G.uhrzeit('06:30'), '6:30');
  assert.equal(G.uhrzeit('19:05'), '19:05');
  assert.equal(G.minuten('06:30'), 390);
  assert.equal(G.tageListe([7, 1, 4, 2, 3]), 'Mo, Di, Mi, Do, So');
  assert.equal(G.tageKurz([1, 2, 3, 4, 5, 6, 7]), 'Jeden Tag');
  assert.equal(G.tageKurz([7, 1, 2, 3, 4]), 'Mo–Do, So');
  assert.equal(G.tageKurz([5, 6]), 'Fr, Sa');
  const jetzt = new Date(2026, 10, 13, 20, 0);
  assert.equal(G.zuletztText(new Date(2026, 10, 13, 18, 40).toISOString(), jetzt), 'heute um 18:40');
  assert.equal(G.zuletztText(new Date(2026, 10, 12, 8, 5).toISOString(), jetzt), 'gestern um 8:05');
  assert.equal(G.zuletztText(new Date(2026, 10, 8, 20, 0).toISOString(), jetzt), 'am 08.11. um 20:00');
  assert.equal(G.zuletztText(null, jetzt), '');
});

test('fensterSenden(): grenze nur bei „leiser“, Tage aufsteigend; neue IDs sind gültig und frei', () => {
  assert.deepEqual(G.fensterSenden({ id: 'a', tage: [7, 1], von: '19:30', bis: '06:30', wirkung: 'stumm', grenze: 25 }), { id: 'a', tage: [1, 7], von: '19:30', bis: '06:30', wirkung: 'stumm' });
  assert.deepEqual(G.fensterSenden({ id: 'a', tage: [3], von: '13:00', bis: '14:00', wirkung: 'leiser', grenze: 40 }).grenze, 40);
  const id = G.neueFensterId([{ id: 'x' }]);
  assert.match(id, /^[a-z0-9_-]{1,32}$/);
  assert.notEqual(id, 'x');
});

/* ------------------------------------------------------------------ Karten der Boxen */

test('Geräte: Überschrift, zwei Karten als Links, Platz für „Neuer Tobie“, Abschnitt „Abends“; nichts aus Stufe B', MIT_DOM, async () => {
  const s = await geraete();
  assert.equal(s.q('main h2').textContent, 'Geräte');
  assert.equal(s.qa('a.gstatus').length, 2);
  assert.deepEqual(s.qa('a.gstatus').map((a) => a.getAttribute('href')), ['#box-kueche', '#box-kinderzimmer']);
  assert.ok(s.q('[data-platz="neue-tobies"]'), 'Platz für die Karten „Neuer Tobie“ und die Warteschlange (A9/A10)');
  assert.equal(s.qa('[data-platz="neue-tobies"] > *').length, 1, 'A10: die Karte für den einen unbekannten Tobie der Beispieldaten steht im Platz');
  assert.ok(s.q('[data-platz="neue-tobies"] [data-karte="neuer-tobie"]'));
  assert.equal(s.q('h2.abends').textContent, ABENDS.titel);
  const text = s.q('main').textContent;
  assert.ok(!text.includes('Wer hat was gehört?'), 'Stufe B ist ausgeblendet');
  assert.ok(!s.q('a[href="#gehoert"]'));
  assert.equal(s.qa('a.gstatus .chev').length, 2, 'Pfeil rechts');
  // Reihenfolge: Boxen, Platz, Abends
  const reihe = s.qa('main > *').map((e) => e.getAttribute('data-geraete') || e.getAttribute('data-platz') || e.getAttribute('data-abschnitt')).filter(Boolean);
  assert.deepEqual(reihe, ['boxen', 'neue-tobies', 'abends']);
  weg();
});

test('Karte: Box ohne Titel im Status ist „bereit“, offline mit letzter Meldung und Hinweis zu neuen Zuordnungen', MIT_DOM, async () => {
  const s = await geraete();
  assert.equal(satz(s), fuellen(STATUS.bereit, { anzeige: 'Küche' }));
  assert.equal(neben(s), 'Akku 80 %.');
  assert.equal(karte(s).getAttribute('data-lage'), 'bereit');
  assert.ok(karte(s).classList.contains('gstatus') && !karte(s).classList.contains('off'));
  assert.equal(satz(s, 'kinderzimmer'), 'Kinderzimmer ist aus oder nicht im WLAN.');
  assert.ok(karte(s, 'kinderzimmer').classList.contains('off'), 'offline: grau');
  const n = neben(s, 'kinderzimmer');
  assert.match(n, /^Zuletzt gesehen: .+ um \d+:\d\d\./, 'Zeit der letzten Meldung');
  assert.ok(!n.includes('Akku war'), 'die Box hat keinen Akkustand gemeldet');
  assert.ok(n.includes(STATUS.konfig_wartet), 'offline und Liste veraltet');
  assert.equal(karte(s, 'kinderzimmer').querySelectorAll('.cover[data-cover]').length, 0, 'ohne Cover: Lautsprecher');
  assert.ok(karte(s, 'kinderzimmer').querySelector('.cover.ph svg'));
  weg();
});

test('Karte: spielt mit Folge und Nummer, Akku und Laden; Name der Serie und Folge kommen einmal je Serie aus serie/get', MIT_DOM, async () => {
  const s = await geraete();
  s.m.backend.serien.s1.folgen[0].nummer = 4;
  await spielt(s, { lader: true });
  assert.equal(satz(s), 'Küche spielt „Die drei ???“ · Folge 4: Der Rabe.');
  assert.equal(neben(s), 'Akku 80 %, lädt.');
  assert.equal(karte(s).getAttribute('data-lage'), 'spielt');
  assert.ok(karte(s).querySelector('.cover[data-cover="s1"]'), 'Cover des Gespielten statt Lautsprecher');
  assert.equal(s.m.aufrufe('tobibox/serie/get').filter((x) => x.serie_id === 's1').length, 1);
  // eine zweite Box spielt dieselbe Serie: kein weiterer Aufruf
  await sende(s, { ...box(s, 'kinderzimmer'), anzeige: 'Kinderzimmer', online: true, status: { zustand: 'spielt', serie: { id: 's1', name: 'Die drei ???' }, folge: { name: 'folge-02.mp3', track: 0 }, akku_prozent: 60, lader: false } });
  assert.equal(satz(s, 'kinderzimmer'), 'Kinderzimmer spielt „Die drei ???“ · Das Gespensterschloss.', 'Folge ohne Nummer');
  assert.equal(s.m.aufrufe('tobibox/serie/get').filter((x) => x.serie_id === 's1').length, 1, 'einmal je Serie');
  assert.equal(neben(s, 'kinderzimmer'), 'Akku 60 %.');
  weg();
});

test('Karte: `status.still` ersetzt den Satz zur Wiedergabe (ohne_zuordnung, gesperrt, fehlt mit und ohne Namen); Akku und Offline bleiben', MIT_DOM, async () => {
  const s = await geraete();
  const still = (st, extra = {}) => sende(s, { ...box(s), anzeige: 'Küche', online: true, ...extra, status: { ...box(s).status, zustand: 'leer', serie: null, folge: null, akku_prozent: 80, lader: false, still: st } });
  await still({ grund: 'ohne_zuordnung', serie_id: null, folge: null });
  assert.equal(satz(s), 'Küche: Ein Tobie liegt auf, die Box kennt ihn noch nicht.');
  assert.equal(neben(s), 'Akku 80 %.', 'der Akku-Hinweis bleibt');
  assert.equal(karte(s).getAttribute('data-lage'), 'still');
  await still({ grund: 'gesperrt', serie_id: null, folge: null });
  assert.equal(satz(s), 'Küche: Ein Tobie liegt auf, den die Box nicht lesen kann.');
  await still({ grund: 'fehlt', serie_id: 's1', folge: 'folge-02.mp3' });
  await warte(20); await s.flush(10);
  assert.equal(satz(s), 'Küche: „Die drei ???“ ist noch nicht auf der Box.', 'Name aus der eigenen Bibliothek (serie/get)');
  assert.equal(s.m.aufrufe('tobibox/serie/get').filter((x) => x.serie_id === 's1').length, 1);
  await still({ grund: 'fehlt', serie_id: 'gibt-es-nicht', folge: null });
  await warte(20); await s.flush(10);
  assert.equal(satz(s), 'Küche: Ein Hörspiel ist noch nicht auf der Box.', 'ohne Treffer in der Bibliothek');
  await still({ grund: 'fehlt', serie_id: 's1', folge: null }, { online: false });
  assert.equal(satz(s), 'Küche ist aus oder nicht im WLAN.', 'offline geht vor');
  await still(null);
  assert.equal(satz(s), fuellen(STATUS.bereit, { anzeige: 'Küche' }), 'still = null: wie bisher');
  await still({ grund: 'etwas_neues' });
  assert.equal(satz(s), fuellen(STATUS.bereit, { anzeige: 'Küche' }), 'ein unbekannter Grund (neuere Box) ändert den Satz nicht');
  weg();
});

test('statusSatz(): still mit den drei Gründen; herunterfahren geht vor; Akku fast leer bleibt', () => {
  const b = { anzeige: 'Box 1', online: true, zustand: 'leer', akku_prozent: 15, lader: false };
  const { statusSatz } = texteModul;
  assert.equal(statusSatz({ ...b, still: { grund: 'ohne_zuordnung' } }).satz, 'Box 1: Ein Tobie liegt auf, die Box kennt ihn noch nicht.');
  assert.equal(statusSatz({ ...b, still: { grund: 'gesperrt' } }).satz, 'Box 1: Ein Tobie liegt auf, den die Box nicht lesen kann.');
  assert.equal(statusSatz({ ...b, serie: 'Lange Serie', still: { grund: 'fehlt' } }).satz, 'Box 1: „Lange Serie“ ist noch nicht auf der Box.');
  assert.equal(statusSatz({ ...b, still: { grund: 'fehlt' } }).satz, 'Box 1: Ein Hörspiel ist noch nicht auf der Box.');
  const knapp = statusSatz({ ...b, still: { grund: 'gesperrt' } });
  assert.equal(knapp.nebentext, 'Akku fast leer (15 %). Bitte laden.');
  assert.equal(knapp.warnung, true);
  assert.equal(statusSatz({ ...b, zustand: 'herunterfahren', still: { grund: 'gesperrt' } }).satz, 'Box 1 geht gerade aus.');
});

test('Karte (Lücke ohne Netz): figur_liegt und still.grund luecke bis in den Satz; ältere Box ohne Feld', MIT_DOM, async () => {
  const s = await geraete();
  const send = (st, extra = {}) => sende(s, { ...box(s), anzeige: 'Küche', online: true, ...extra, status: { ...box(s).status, zustand: 'beendet', serie: null, folge: null, akku_prozent: 80, lader: false, ...st } });
  await send({ figur_liegt: true });
  assert.equal(satz(s), 'Küche: Die Folge ist zu Ende. Der Tobie liegt noch auf.');
  await send({ zustand: 'gehalten', figur_liegt: true });
  assert.equal(satz(s), 'Küche ist bereit. Ein Tobie liegt auf.');
  await send({ zustand: 'gehalten' });
  assert.equal(satz(s), 'Küche ist bereit.', 'ältere Box ohne Feld');
  await send({ zustand: 'leer', figur_liegt: false });
  assert.equal(satz(s), 'Küche ist bereit. Es liegt kein Tobie auf.');
  await send({ figur_liegt: true, still: { grund: 'luecke' } });
  assert.equal(satz(s), 'Küche: Ein Hörspiel wartet auf den Rest. Der Tobie kann liegen bleiben.');
  await send({ figur_liegt: true, netz: 'offline', still: { grund: 'luecke' } });
  assert.match(s.q('[data-nebentext]').textContent, /^Die Box ist gerade nicht im WLAN\. Akku 80 %\.$/);
  await send({ figur_liegt: true, serie: { id: 's1', name: 'Die drei ???' }, still: { grund: 'luecke' } });
  assert.equal(satz(s), 'Küche: „Die drei ???“ wartet auf den Rest. Der Tobie kann liegen bleiben.');
  weg();
});

test('statusSatz(): Folge fertig (Nr 5a): pausiert + folge_fertig ist „bereit“; ohne Feld oder false wie heute; still geht vor', () => {
  const { statusSatz } = texteModul;
  const b = { anzeige: 'Box 1', online: true, zustand: 'pausiert', serie: 'Lange Serie', akku_prozent: 80, lader: false };
  const fertig = statusSatz({ ...b, folge_fertig: true, figur_liegt: false });
  assert.equal(fertig.lage, 'bereit');
  assert.equal(fertig.satz, statusSatz({ ...b, zustand: 'leer', figur_liegt: false }).satz, 'derselbe Satz wie Nr 9');
  assert.equal(fertig.nebentext, 'Akku 80 %.');
  assert.equal(statusSatz({ ...b, folge_fertig: true }).satz, fertig.satz, 'ohne Serie im Satz');
  assert.equal(statusSatz({ ...b, serie: '', folge_fertig: true }).lage, 'bereit');
  for (const extra of [{}, { folge_fertig: false }, { folge_fertig: null }]) {
    const r = statusSatz({ ...b, ...extra });
    assert.equal(r.lage, 'pausiert');
    assert.equal(r.satz, 'Box 1 ist pausiert bei „Lange Serie“.');
  }
  assert.equal(statusSatz({ ...b, zustand: 'spielt', folge: 'F', folge_fertig: true }).lage, 'spielt', 'nur bei pausiert ausgewertet');
  assert.equal(statusSatz({ ...b, folge_fertig: true, still: { grund: 'gesperrt' } }).lage, 'still', 'still geht vor');
  const knapp = statusSatz({ ...b, folge_fertig: true, akku_prozent: 15 });
  assert.equal(knapp.warnung, true);
  assert.equal(knapp.nebentext, 'Akku fast leer (15 %). Bitte laden.');
  assert.equal(statusSatz({ ...b, online: false, folge_fertig: true }).lage, 'offline');
});

test('Karte (Folge fertig): pausiert + folge_fertig zeigt „bereit“ ohne Cover, Serie und Folge; ohne Feld wie heute', MIT_DOM, async () => {
  const s = await geraete();
  const send = (st) => sende(s, { ...box(s), anzeige: 'Küche', online: true, status: { zustand: 'pausiert', serie: { id: 's1', name: 'Die drei ???' }, folge: { name: 'folge-01.mp3', track: 0 }, akku_prozent: 80, lader: false, figur_liegt: false, ...st } });
  await send({});
  assert.equal(karte(s).getAttribute('data-lage'), 'pausiert');
  assert.ok(karte(s).querySelector('.cover[data-cover="s1"]'));
  await warte(20); await s.flush(10);
  await send({ folge_fertig: false });
  assert.equal(karte(s).getAttribute('data-lage'), 'pausiert');
  await send({ folge_fertig: true });
  assert.equal(karte(s).getAttribute('data-lage'), 'bereit');
  assert.equal(satz(s), 'Küche ist bereit. Es liegt kein Tobie auf.');
  assert.equal(neben(s), 'Akku 80 %.');
  assert.equal(karte(s).querySelectorAll('.cover[data-cover]').length, 0, 'kein Cover');
  assert.ok(karte(s).querySelector('.cover.ph svg'), 'Lautsprecher');
  assert.ok(!/Die drei|Rabe|folge/i.test(karte(s).textContent), 'keine Serie, keine Folge');
  await send({});
  assert.equal(karte(s).getAttribute('data-lage'), 'pausiert', 'Feld weg: wie heute');
  weg();
});

test('Karte: still + spielt/pausiert, zwei Boxen mit verschiedenen fehlenden Serien', MIT_DOM, async () => {
  const s = await geraete();
  const still = (id, st, zustand = 'leer') => sende(s, { ...box(s, id), online: true, status: { ...box(s, id).status, zustand, serie: null, folge: null, akku_prozent: 80, lader: false, still: st } });
  await still('kueche', { grund: 'gesperrt', serie_id: null, folge: null }, 'spielt');
  assert.equal(satz(s), 'Küche: Ein Tobie liegt auf, den die Box nicht lesen kann.', 'still geht vor `spielt`');
  await still('kueche', { grund: 'ohne_zuordnung', serie_id: null, folge: null }, 'pausiert');
  assert.equal(satz(s), 'Küche: Ein Tobie liegt auf, die Box kennt ihn noch nicht.', 'still geht vor `pausiert`');
  await still('kueche', { grund: 'fehlt', serie_id: 's1', folge: null });
  await warte(20); await s.flush(10);
  assert.equal(satz(s), 'Küche: „Die drei ???“ ist noch nicht auf der Box.');
  await still('kinderzimmer', { grund: 'fehlt', serie_id: 'gibt-es-nicht', folge: null });
  await warte(20); await s.flush(10);
  assert.equal(satz(s, 'kinderzimmer'), 'Kinderzimmer: Ein Hörspiel ist noch nicht auf der Box.');
  assert.equal(satz(s), 'Küche: „Die drei ???“ ist noch nicht auf der Box.', 'die andere Box behält ihren Namen');
  weg();
});

test('Karte: Namen der fehlenden Serie nach einem Fehler erst nach 30 s noch einmal holen (Sperre gegen Dauerschleife)', MIT_DOM, async () => {
  const s = await geraete();
  const still = () => sende(s, { ...box(s), online: true, status: { ...box(s).status, zustand: 'leer', serie: null, folge: null, akku_prozent: 80, lader: false, still: { grund: 'fehlt', serie_id: 's1', folge: null } } });
  const holt = () => s.m.aufrufe('tobibox/serie/get').filter((x) => x.serie_id === 's1').length;
  const t0 = Date.now();
  s.seite.status.jetzt = () => new Date(t0);
  s.m.failNext('tobibox/serie/get', 'serie_nicht_gefunden');
  await still();
  await warte(20); await s.flush(10);
  assert.equal(holt(), 1);
  assert.equal(satz(s), 'Küche: Ein Hörspiel ist noch nicht auf der Box.', 'nach dem Fehler: allgemeiner Satz');
  await still();
  await warte(20); await s.flush(10);
  assert.equal(holt(), 1, 'innerhalb von 30 s kein neuer Versuch');
  s.seite.status.jetzt = () => new Date(t0 + 31000);
  await still();
  await warte(20); await s.flush(10);
  assert.equal(holt(), 2, 'nach 30 s beim nächsten Status noch einmal');
  assert.equal(satz(s), 'Küche: „Die drei ???“ ist noch nicht auf der Box.');
  await still();
  await warte(20); await s.flush(10);
  assert.equal(holt(), 2, 'mit Namen kein weiterer Abruf');
  weg();
});

test('Auswahl: Revision 0 mit 0 Einträgen heißt „Noch keine Auswahl berechnet.“, ab Revision 1 „Keine Einträge in der Auswahl“', MIT_DOM, async () => {
  const s = await geraete({ faehigkeiten: MIT_AW, aw: { auswahlInfo: { revision: 0, anzahl: 0, bytes: 0, gekuerzt: false, gesperrt: false } } });
  assert.equal(s.q('[data-auswahl-summe]').textContent, AUSWAHL.summe_leer);
  assert.equal(AUSWAHL.summe_leer, 'Noch keine Auswahl berechnet.');
  s.m.emit('auswahl', 'geaendert', { revision: 1, anzahl: 0, bytes: 0, gekuerzt: false, gesperrt: false });
  await s.flush(10);
  assert.equal(s.q('[data-auswahl-summe]').textContent, 'Keine Einträge in der Auswahl');
  weg();
});

test('Keine Überraschungs-Sonderfälle mehr in der Seite: kein `ueberraschung` im Ordner frontend', () => {
  const ordner = new URL('../../custom_components/tobibox/frontend/', import.meta.url);
  const dateien = [...readdirSync(ordner).map((f) => ['', f]), ...readdirSync(new URL('seiten/', ordner)).map((f) => ['seiten/', f])].filter(([, f]) => f.endsWith('.js') && f !== 'lit-all.min.js');
  assert.ok(dateien.length > 20);
  for (const [d, f] of dateien) {
    const text = readFileSync(new URL(`${d}${f}`, ordner), 'utf8');
    assert.doesNotMatch(text, /ueberraschung/i, `${d}${f}`);
    const fremd = text.split('\n').filter((z) => /berraschung/i.test(z) && !z.includes('Ohne Überraschung'));
    assert.deepEqual(fremd, [], `${d}${f}: „Überraschung“ nur in Kommentaren „Ohne Überraschung“`);
  }
});

test('Karte: pausiert, Akku niedrig (orange, nur ohne Laden), Herunterfahren', MIT_DOM, async () => {
  const s = await geraete();
  await spielt(s, { zustand: 'pausiert' });
  assert.equal(satz(s), 'Küche ist pausiert bei „Die drei ???“.');
  assert.equal(neben(s), 'Akku 80 %.');
  assert.equal(karte(s).getAttribute('data-lage'), 'pausiert');
  await spielt(s, { akku_prozent: 15, lader: false });
  assert.equal(neben(s), 'Akku fast leer (15 %). Bitte laden.');
  assert.ok(karte(s).querySelector('[data-nebentext]').classList.contains('warnl'), 'orange');
  await spielt(s, { akku_prozent: 15, lader: true });
  assert.equal(neben(s), 'Akku 15 %, lädt.', 'beim Laden keine Warnung');
  assert.ok(!karte(s).querySelector('[data-nebentext]').classList.contains('warnl'));
  await spielt(s, { zustand: 'herunterfahren' });
  assert.equal(satz(s), 'Küche geht gerade aus.');
  assert.equal(neben(s), '');
  weg();
});

test('Karte: offline mit Akkustand, noch keine Meldung, Hinweis zu neuen Zuordnungen erst nach 5 Minuten Abweichung', MIT_DOM, async () => {
  const s = await geraete();
  await sende(s, { ...box(s), anzeige: 'Küche', online: false, konfig_stand: 'aktuell', status: { akku_prozent: 35 } });
  assert.equal(satz(s), 'Küche ist aus oder nicht im WLAN.');
  assert.match(neben(s), /^Zuletzt gesehen: .+\. Akku war bei 35 %\.$/);
  await sende(s, { ...box(s), anzeige: 'Küche', online: null, status: null, status_empfangen_am: null, konfig_stand: 'unbekannt' });
  assert.equal(satz(s), 'Küche hat sich noch nicht gemeldet.');
  assert.equal(neben(s), '');
  // online, Liste veraltet: kurz nach einer Änderung kein Satz, nach 5 Minuten schon
  await sende(s, { ...box(s), anzeige: 'Küche', online: true, konfig_stand: 'veraltet', status: { zustand: 'leer', akku_prozent: 80, lader: false } });
  assert.ok(!neben(s).includes(STATUS.konfig_wartet), 'noch nicht');
  s.seite.status.veraltetSeit.set('kueche', Date.now() - 6 * 60000);
  s.el.requestUpdate();
  await s.flush();
  assert.ok(neben(s).includes(STATUS.konfig_wartet), 'nach mehr als 5 Minuten');
  await sende(s, { ...box(s), anzeige: 'Küche', online: true, konfig_stand: 'aktuell', status: { zustand: 'leer', akku_prozent: 80, lader: false } });
  assert.ok(!neben(s).includes(STATUS.konfig_wartet), 'wieder aktuell');
  weg();
});

test('Karte → Detailseite: Tipp auf die Karte öffnet #box-<id>, der Reiter „Geräte“ bleibt markiert', MIT_DOM, async () => {
  const s = await geraete();
  await klick(s, karte(s, 'kinderzimmer'));
  assert.equal(window.location.hash, '#box-kinderzimmer');
  assert.equal(s.q('main h2').textContent, 'Kinderzimmer');
  assert.equal(s.q('nav a[aria-current="page"] .tn').textContent.trim(), 'Geräte');
  weg();
});

/* ------------------------------------------------------------------ Box-Detail */

test('Box-Detail (Administrator): Zurück, Name, Karte, Zeilen, „Technik“ mit Link auf #technik-box-<id>', MIT_DOM, async () => {
  const s = await geraete();
  s.m.backend.serien.s1.folgen[0].nummer = 4;
  await spielt(s, { lader: true });
  await geheZu(s, '#box-kueche');
  await s.flush(10);
  assert.equal(s.q('main .back').getAttribute('href'), '#geraete');
  assert.equal(s.q('main .back').textContent, '‹ Geräte');
  assert.equal(s.q('main h2').textContent, 'Küche');
  assert.equal(s.q('main .gstatus .sent').textContent.trim(), 'Küche spielt „Die drei ???“ · Folge 4: Der Rabe.');
  assert.ok(!s.q('main a.gstatus'), 'auf der Detailseite ist die Karte kein Link');
  const z = (n) => s.q(`[data-zeile="${n}"] .v`).textContent.trim();
  assert.equal(z('verbindung'), 'online');
  assert.equal(z('akku'), '80 %, lädt');
  assert.equal(z('laeuft'), 'Die drei ??? · Der Rabe');
  assert.equal(s.q('[data-abschnitt="technik"]').textContent, 'Technik');
  const link = s.q('a[data-technik-link]');
  assert.equal(link.getAttribute('href'), '#technik-box-kueche');
  assert.equal(link.textContent.trim(), 'Technik zu dieser Box');
  assert.equal(s.q('nav a[aria-current="page"] .tn').textContent.trim(), 'Geräte');
  weg();
});

test('Box-Detail (kein Administrator): derselbe obere Teil, kein Technik-Teil, kein Link, kein Feld „ereignisse“', MIT_DOM, async () => {
  const s = await geraete({ istAdmin: false });
  assert.equal(s.el.store.s.boxen.kueche.ereignisse, undefined, 'boxen/list liefert `ereignisse` nur Administratoren');
  await geheZu(s, '#box-kinderzimmer');
  assert.equal(s.q('main h2').textContent, 'Kinderzimmer');
  assert.equal(s.q('main .gstatus .sent').textContent.trim(), 'Kinderzimmer ist aus oder nicht im WLAN.');
  assert.match(s.q('[data-zeile="verbindung"] .v').textContent, /^aus, zuletzt gesehen .+ um \d+:\d\d$/);
  assert.equal(s.q('[data-zeile="akku"] .v').textContent.trim(), '–', 'unbekannter Akku: Strich');
  assert.equal(s.q('[data-zeile="laeuft"] .v').textContent.trim(), 'nichts');
  assert.ok(!s.q('[data-abschnitt="technik"]'));
  assert.ok(!s.q('a[href^="#technik"]'));
  assert.ok(!s.q('main').textContent.includes('Technik'));
  weg();
});

test('Box-Detail: folgt dem Status (pausiert), unbekannte Box gibt einen Hinweis mit Weg zurück', MIT_DOM, async () => {
  const s = await geraete();
  await geheZu(s, '#box-kueche');
  assert.equal(s.q('[data-zeile="laeuft"] .v').textContent.trim(), 'nichts');
  await spielt(s, { zustand: 'pausiert', akku_prozent: 50 });
  assert.equal(s.q('main .gstatus .sent').textContent.trim(), 'Küche ist pausiert bei „Die drei ???“.');
  assert.equal(s.q('[data-zeile="akku"] .v').textContent.trim(), '50 %');
  assert.equal(s.q('[data-zeile="laeuft"] .v').textContent.trim(), 'Die drei ??? · Der Rabe');
  await sende(s, { ...box(s), anzeige: 'Küche', online: null, status: null, status_empfangen_am: null });
  assert.equal(s.q('[data-zeile="verbindung"] .v').textContent.trim(), 'noch nicht gemeldet');
  await geheZu(s, '#box-gibtsnicht');
  assert.ok(s.q('[data-zustand="box-fehlt"]').textContent.includes(GERAETE_SEITE.box_nicht_da));
  assert.equal(s.q('[data-zustand="box-fehlt"] a').getAttribute('href'), '#geraete');
  weg();
});

/* ------------------------------------------------------------------ Gute Nacht */

test('Gute Nacht: Schnellwahl 15 · 30 · 45 · 60 · 90 als Segment, kein „Speichern“-Knopf, kein Auswahlfeld, keine „Eingestellt“-Zeile bei Vorgabewert', MIT_DOM, async () => {
  const s = await geraete();
  const k = s.q('[data-karte="gute-nacht"]');
  assert.equal(k.querySelector('h3').textContent, 'Gute Nacht');
  assert.ok(!k.textContent.includes('Lege den Gute-Nacht-Tobie auf'), 'AM17: kein Erklärsatz mehr');
  assert.deepEqual([...k.querySelectorAll('.seg2 [data-wert]')].map((b) => b.textContent), ['15 Min.', '30 Min.', '45 Min.', '60 Min.', '90 Min.']);
  assert.deepEqual([...k.querySelectorAll('.seg2 [data-wert]')].map((b) => b.getAttribute('aria-pressed')), ['false', 'true', 'false', 'false', 'false']);
  assert.equal(k.querySelector('select'), null, 'kein Auswahlfeld');
  assert.equal(k.querySelector('#gn-andere'), null);
  assert.equal(k.querySelectorAll('.gchip').length, 0, 'keine umrandeten Pillen');
  assert.equal(k.querySelectorAll('.seg2').length, 1, 'ein Segment-Umschalter (X32)');
  assert.equal(k.querySelector('[data-gn-speichern]'), null, 'kein Speichern-Knopf');
  assert.ok(![...k.querySelectorAll('button')].some((b) => b.textContent.trim() === 'Speichern'));
  assert.equal(k.querySelector('[data-gn-eingestellt]'), null);
  weg();
});

test('Gute Nacht: ein Tipp speichert sofort (gute_nacht mit erwartet_revision, nichts sonst) und meldet „Gespeichert.“', MIT_DOM, async () => {
  const s = await geraete();
  s.m.reset();
  await klick(s, s.q('.seg2 [data-wert="45"]'));
  const c = s.m.aufrufe('tobibox/einstellungen/set');
  assert.equal(c.length, 1);
  const { id, ...felder } = c[0]; // eslint-disable-line no-unused-vars
  assert.deepEqual(felder, { type: 'tobibox/einstellungen/set', gute_nacht: { timer_min: 45, ausblenden_s: 60 }, erwartet_revision: 7 });
  assert.equal(s.m.backend.einstellungen.gute_nacht.timer_min, 45);
  assert.equal(s.q('.toast[role="status"]').textContent.replace(/OK$/, ''), 'Gespeichert.');
  assert.equal(s.q('.seg2 [data-wert="45"]').getAttribute('aria-pressed'), 'true');
  assert.equal(s.q('.seg2 [data-wert="30"]').getAttribute('aria-pressed'), 'false');
  assert.ok(!s.q('.seg2 [data-wert="45"]').disabled, 'danach wieder bedienbar');
  await klick(s, s.q('.seg2 [data-wert="90"]'));
  assert.equal(s.m.letzter('tobibox/einstellungen/set').gute_nacht.timer_min, 90);
  assert.equal(s.m.letzter('tobibox/einstellungen/set').erwartet_revision, 8, 'die Revision der Antwort gilt für die nächste Änderung');
  // gleicher Wert noch einmal: keine Anfrage
  s.m.reset();
  await klick(s, s.q('.seg2 [data-wert="90"]'));
  assert.equal(s.m.aufrufe('tobibox/einstellungen/set').length, 0);
  weg();
});

test('Gute Nacht: Fehler beim Speichern zeigt die Meldung und wählt den alten Wert wieder', MIT_DOM, async () => {
  const s = await geraete();
  s.m.backend.konfig = { ...s.m.backend.konfig, revision: 20 };
  await klick(s, s.q('.seg2 [data-wert="90"]'));
  assert.equal(s.q('.toast.err .tmsg').textContent, fehlerText('stand_veraltet'));
  assert.equal(s.m.backend.einstellungen.gute_nacht.timer_min, 30);
  assert.equal(s.q('.seg2 [data-wert="30"]').getAttribute('aria-pressed'), 'true');
  assert.equal(s.q('.seg2 [data-wert="90"]').getAttribute('aria-pressed'), 'false');
  weg();
});

test('Gute Nacht: während des Speicherns ist das Segment gesperrt (zweiter Tipp sendet nichts)', MIT_DOM, async () => {
  const s = await geraete();
  s.m.reset();
  s.q('.seg2 [data-wert="45"]').click();
  s.q('.seg2 [data-wert="60"]').click();
  await s.flush(10);
  const c = s.m.aufrufe('tobibox/einstellungen/set');
  assert.equal(c.length, 1);
  assert.equal(c[0].gute_nacht.timer_min, 45);
  weg();
});

test('Gute Nacht: Nicht-Vorgabewert (20 Min.) wählt kein Segment, darunter „Eingestellt: 20 Min.“; 1 in der Einzahl', MIT_DOM, async () => {
  const s = await geraete();
  s.m.backend.einstellungen.gute_nacht.timer_min = 20;
  s.seite.neuLaden();
  await s.flush(10);
  assert.deepEqual([...s.qa('.seg2 [data-wert]')].map((b) => b.getAttribute('aria-pressed')), ['false', 'false', 'false', 'false', 'false']);
  assert.equal(s.q('[data-gn-eingestellt]').textContent.trim(), 'Eingestellt: 20 Min.');
  s.m.backend.einstellungen.gute_nacht.timer_min = 1;
  s.seite.neuLaden();
  await s.flush(10);
  assert.equal(s.q('[data-gn-eingestellt]').textContent.trim(), 'Eingestellt: 1 Minute');
  // ein Tipp auf eine Vorgabe ersetzt die Zeile
  await klick(s, s.q('.seg2 [data-wert="15"]'));
  assert.equal(s.q('[data-gn-eingestellt]'), null);
  assert.equal(s.q('.seg2 [data-wert="15"]').getAttribute('aria-pressed'), 'true');
  weg();
});

test('Gute Nacht: Hinweis „Noch kein Gute-Nacht-Tobie“ bzw. „Ein Tobie spielt die Gute-Nacht-Karte“, „So legst du einen an“ öffnet ein Blatt', MIT_DOM, async () => {
  const s = await geraete();
  assert.ok(s.q('.gnhinweis').textContent.includes('Noch kein Gute-Nacht-Tobie.'));
  await klick(s, s.q('[data-gn-anleitung]'));
  assert.ok(blatt(s).hasAttribute('open'));
  assert.equal(blatt(s).querySelector('h2').textContent, ABENDS.gute_nacht.anlegen_titel);
  assert.ok(blatt(s).textContent.includes('Gute-Nacht-Karte'));
  weg();
  const t = await geraete({ viele: true });
  assert.ok(t.q('.gnhinweis').textContent.includes('Ein Tobie spielt die Gute-Nacht-Karte.'));
  weg();
});

test('Gute Nacht: bei gesperrter Liste ist das Segment grau', MIT_DOM, async () => {
  const s = await geraete();
  assert.ok(!s.q('.seg2 [data-wert="60"]').disabled);
  s.m.emit('konfig', 'geaendert', { konfig: { ...s.m.backend.konfig, zustand: 'gesperrt' } });
  await s.flush(10);
  assert.ok([...s.qa('.seg2 [data-wert]')].every((b) => b.disabled));
  assert.ok(s.q('[data-leise-neu]').disabled);
  weg();
});

/* ------------------------------------------------------------------ Wochenansicht */

test('Wochenansicht: sieben Leisten Mo bis So, Stundenmarken, Legende; Abschnitte als Tippflächen mit Namen für Screenreader', MIT_DOM, async () => {
  const s = await geraete({ fenster: [W_NACHT, W_MITTAG] });
  const wk = s.q('[data-wochenansicht]');
  assert.deepEqual([...wk.querySelectorAll('.dr .dl')].map((d) => d.textContent.replace(/\s*\(heute\)/, '').trim()), ['Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa', 'So']);
  assert.deepEqual([...wk.querySelectorAll('.ax span')].map((x) => x.textContent), ['0', '6', '12', '18', '24']);
  assert.deepEqual([...wk.querySelectorAll('.lg span')].map((x) => x.textContent), ['Still', 'Leiser']);
  assert.ok(wk.querySelector('.nowtag') && wk.querySelector('.nowl'), 'Marke „jetzt“');
  // Sonntag: nur der Abend; Montag: Rest des Sonntags, eigener Abend, Mittag
  const tag = (d) => [...wk.querySelectorAll(`.dr[data-tag="${d}"] .hit`)];
  assert.deepEqual(tag(7).map((h) => h.getAttribute('aria-label')), ['So, 19:30 bis 6:30, still, bearbeiten']);
  assert.deepEqual(tag(1).map((h) => h.getAttribute('aria-label')), [
    'Mo, von So bis 6:30, still, bearbeiten', 'Mo, 19:30 bis 6:30, still, bearbeiten', 'Mo, 13:00 bis 14:00, leiser, höchstens 25 %, bearbeiten']);
  assert.ok(tag(1)[0].hasAttribute('data-fortsetzung'));
  assert.deepEqual(tag(5).map((h) => h.getAttribute('aria-label')), ['Fr, von Do bis 6:30, still, bearbeiten', 'Fr, 13:00 bis 14:00, leiser, höchstens 25 %, bearbeiten']);
  assert.equal(tag(6).length, 0, 'Samstag: nichts');
  // Mitternacht: Sonntag füllt bis 24 Uhr, Montag ab 0 Uhr bis 6:30 (390 Minuten = 27,08 %)
  const seg = (d) => [...wk.querySelectorAll(`.dr[data-tag="${d}"] .seg`)].map((x) => x.getAttribute('style'));
  assert.deepEqual(seg(7), ['left:81.25%;width:18.75%']);
  assert.ok(seg(1).includes('left:0.00%;width:27.08%'), 'Montag ab 0 Uhr bis 6:30');
  assert.ok(wk.querySelectorAll('.seg.s').length >= 7 && wk.querySelectorAll('.seg.l').length === 5);
  assert.ok(!wk.querySelector('[data-leer]'));
  weg();
});

test('Wochenansicht: „Jetzt: …“ in der Zeitzone der Leise-Zeiten, heutiger Tag hervorgehoben, Marke wandert', MIT_DOM, async () => {
  const s = await geraete({ fenster: [W_NACHT, W_MITTAG] });
  const jetzt = () => s.q('[data-jetzt]');
  await uhr(s, '2026-11-16T12:30:00Z'); // Montag 13:30 in Berlin
  assert.equal(jetzt().textContent, 'Jetzt: leiser bis 14:00');
  assert.equal(jetzt().getAttribute('role'), 'status');
  assert.deepEqual(s.qa('.dr.heute').map((d) => d.getAttribute('data-tag')), ['1']);
  assert.ok(s.q('.dr.heute .dl .sr').textContent.includes('heute'));
  assert.match(s.q('.wg').getAttribute('style'), /--n:0\.5625/, '13:30 von 24 Stunden');
  await uhr(s, '2026-11-15T19:00:00Z'); // Sonntag 20:00 in Berlin
  assert.equal(jetzt().textContent, 'Jetzt: still bis 6:30');
  await uhr(s, '2026-11-13T11:00:00Z'); // Freitag 12:00
  assert.equal(jetzt().textContent, 'Jetzt: normale Lautstärke, die nächste Leise-Zeit beginnt um 13:00');
  await uhr(s, '2026-11-14T11:00:00Z'); // Samstag
  assert.equal(jetzt().textContent, 'Jetzt: normale Lautstärke');
  weg();
});

test('Wochenansicht: die Zeitzone der Einstellungen bestimmt „jetzt“', MIT_DOM, async () => {
  const s = await geraete({ fenster: [W_MITTAG], zone: 'America/New_York' });
  await uhr(s, '2026-11-16T18:30:00Z'); // Montag 13:30 in New York
  assert.equal(s.q('[data-jetzt]').textContent, 'Jetzt: leiser bis 14:00');
  weg();
});

test('Wochenansicht leer: Satz „Keine Leise-Zeiten.“, keine Abschnitte, „+ Leise-Zeit“ bleibt', MIT_DOM, async () => {
  const s = await geraete();
  assert.equal(s.q('[data-leer="leise-zeiten"]').textContent, 'Keine Leise-Zeiten.');
  assert.equal(s.qa('.wk .hit').length, 0);
  assert.equal(s.qa('.wk .dr').length, 7);
  assert.ok(s.q('[data-jetzt]').textContent.startsWith('Jetzt: normale Lautstärke'));
  assert.equal(s.q('[data-leise-neu]').textContent.trim(), 'Leise-Zeit');
  assert.equal(s.q('[data-leise-neu] svg').getAttribute('aria-hidden'), 'true');
  weg();
});

/* ------------------------------------------------------------------ Blatt: ändern, anlegen, löschen */

test('Blatt „Leise-Zeit ändern“: Tage, Zeitfelder mit 5-Minuten-Schritt, Still | Leiser, Löschen abgesetzt', MIT_DOM, async () => {
  const s = await geraete({ fenster: [W_NACHT] });
  await klick(s, s.q('.dr[data-tag="1"] .hit[data-fenster="nacht"]'));
  const b = blatt(s);
  assert.ok(b.hasAttribute('open'));
  assert.equal(b.querySelector('h2').textContent, 'Leise-Zeit ändern');
  assert.equal(b.querySelector('[data-gilt]'), null, 'AM17: der Satz „Gilt für …“ entfällt (bei gewählten Tagen)');
  assert.deepEqual([...b.querySelectorAll('[data-tag]')].map((x) => [x.textContent, x.getAttribute('aria-pressed')]),
    [['Mo', 'true'], ['Di', 'true'], ['Mi', 'true'], ['Do', 'true'], ['Fr', 'false'], ['Sa', 'false'], ['So', 'true']]);
  assert.deepEqual([...b.querySelectorAll('[data-schnell]')].map((x) => [x.textContent, x.getAttribute('aria-pressed')]), [['Jeden Tag', 'false'], ['So–Do', 'true'], ['Fr, Sa', 'false']]);
  const von = b.querySelector('input[type="time"][data-feld="von"]');
  const bis = b.querySelector('input[type="time"][data-feld="bis"]');
  assert.deepEqual([von.getAttribute('step'), von.value, bis.getAttribute('step'), bis.value], ['300', '19:30', '300', '06:30']);
  assert.equal(b.querySelector('label[for="lz-von"]').textContent, 'Von');
  assert.equal(b.querySelector('label[for="lz-bis"]').textContent, 'Bis');
  assert.equal(b.querySelector('[data-mitternacht]').textContent, 'Geht bis zum nächsten Morgen.');
  assert.deepEqual([...b.querySelectorAll('.seg2 button')].map((x) => [x.textContent.trim(), x.getAttribute('aria-pressed')]), [['Still', 'true'], ['Leiser', 'false']]);
  assert.ok(!b.querySelector('input[type="range"]'), 'Regler nur bei „Leiser“');
  assert.ok(b.textContent.includes(ABENDS.blatt.still_hinweis));
  assert.ok(b.querySelector('.apart [data-loeschen]'), 'Löschen abgesetzt');
  assert.deepEqual([...b.querySelectorAll('.knoepfe button')].map((x) => x.textContent), ['Abbrechen', 'Speichern']);
  // der Satz „Gilt für …“ entfällt (AM17)
  await klick(s, b.querySelector('[data-tag="7"]'));
  assert.equal(blatt(s).querySelector('[data-gilt]'), null);
  await klick(s, blatt(s).querySelector('[data-schnell="fr-sa"]'));
  assert.equal(blatt(s).querySelector('[data-gilt]'), null);
  setZeit(blatt(s).querySelector('[data-feld="bis"]'), '22:00');
  await s.flush();
  assert.equal(blatt(s).querySelector('[data-mitternacht]').textContent, '', 'nicht mehr über Mitternacht');
  weg();
});

test('Leise-Zeit ändern: Zeit und Tage geändert, gespeichert; ganzes Fenster ersetzt, Zeitzone nicht gesendet (kein Administrator)', MIT_DOM, async () => {
  const s = await geraete({ fenster: [W_NACHT, W_MITTAG], istAdmin: false });
  await klick(s, s.q('.dr[data-tag="7"] .hit[data-fenster="nacht"]'));
  setZeit(blatt(s).querySelector('[data-feld="von"]'), '20:00');
  setZeit(blatt(s).querySelector('[data-feld="bis"]'), '07:00');
  await klick(s, blatt(s).querySelector('[data-tag="7"]')); // So abwählen
  s.m.reset();
  await klick(s, speichern(s));
  const msg = s.m.letzter('tobibox/einstellungen/set');
  assert.deepEqual(Object.keys(msg).sort(), ['erwartet_revision', 'id', 'leise_zeiten', 'type']);
  assert.equal(msg.erwartet_revision, 7);
  assert.ok(!('zeitzone' in msg.leise_zeiten), 'ein Nicht-Administrator sendet die Zeitzone nicht');
  assert.deepEqual(msg.leise_zeiten.fenster, [
    { id: 'nacht', tage: [1, 2, 3, 4], von: '20:00', bis: '07:00', wirkung: 'stumm' },
    { id: 'mittag', tage: [1, 2, 3, 4, 5], von: '13:00', bis: '14:00', wirkung: 'leiser', grenze: 25 }]);
  assert.equal(s.m.backend.einstellungen.leise_zeiten.zeitzone, 'Europe/Berlin', 'der gespeicherte Wert bleibt');
  assert.ok(!blatt(s), 'das Blatt ist zu');
  assert.equal(s.q('.toast[role="status"]').textContent.replace(/OK$/, ''), 'Gespeichert.');
  assert.equal(s.qa('.dr[data-tag="7"] .hit[data-fenster="nacht"]').length, 0, 'Sonntag hat keine Leiste mehr');
  assert.deepEqual(s.qa('.dr[data-tag="1"] .hit[data-fenster="nacht"]').map((h) => h.getAttribute('aria-label')), ['Mo, 20:00 bis 7:00, still, bearbeiten']);
  weg();
});

test('Leise-Zeit ändern: Administrator schickt die gespeicherte Zeitzone unverändert zurück', MIT_DOM, async () => {
  const s = await geraete({ fenster: [W_NACHT], zone: 'Europe/Vienna' });
  await klick(s, s.q('.hit[data-fenster="nacht"]'));
  await klick(s, wirkungsKnopf(s, 'Leiser'));
  await klick(s, speichern(s));
  assert.equal(s.m.letzter('tobibox/einstellungen/set').leise_zeiten.zeitzone, 'Europe/Vienna');
  assert.equal(s.m.backend.einstellungen.leise_zeiten.zeitzone, 'Europe/Vienna');
  weg();
});

test('Leise-Zeit anlegen: „+ Leise-Zeit“, Vorgabe So–Do 19:30 bis 6:30 still; gesendet mit neuer ID, ohne grenze bei „still“', MIT_DOM, async () => {
  const s = await geraete({ istAdmin: false });
  await klick(s, s.q('[data-leise-neu]'));
  const b = blatt(s);
  assert.equal(b.querySelector('h2').textContent, 'Neue Leise-Zeit');
  assert.ok(!b.querySelector('[data-loeschen]'), 'neu: nichts zu löschen');
  assert.equal(b.querySelector('[data-gilt]'), null);
  assert.deepEqual([b.querySelector('[data-feld="von"]').value, b.querySelector('[data-feld="bis"]').value], ['19:30', '06:30']);
  setZeit(b.querySelector('[data-feld="von"]'), '20:15');
  await klick(s, blatt(s).querySelector('[data-schnell="fr-sa"]'));
  s.m.reset();
  await klick(s, speichern(s));
  const msg = s.m.letzter('tobibox/einstellungen/set');
  assert.equal(msg.leise_zeiten.fenster.length, 1);
  const w = msg.leise_zeiten.fenster[0];
  assert.match(w.id, /^[a-z0-9_-]{1,32}$/);
  assert.deepEqual({ ...w, id: 'x' }, { id: 'x', tage: [5, 6], von: '20:15', bis: '06:30', wirkung: 'stumm' });
  assert.ok(!('zeitzone' in msg.leise_zeiten));
  assert.equal(s.m.backend.einstellungen.leise_zeiten.fenster.length, 1);
  assert.ok(!blatt(s));
  assert.equal(s.qa('.wk .hit').length, 4, 'Fr, Sa je ein Abend, dazu der Rest des Freitags am Samstag und des Samstags am Sonntag');
  assert.ok(!s.q('[data-leer="leise-zeiten"]'), 'die Leere ist weg');
  weg();
});

test('Leise-Zeit „Leiser“: Regler „Höchste Lautstärke“ erscheint, die Grenze wird mitgesendet', MIT_DOM, async () => {
  const s = await geraete({ fenster: [W_NACHT] });
  await klick(s, s.q('.hit[data-fenster="nacht"]'));
  await klick(s, wirkungsKnopf(s, 'Leiser'));
  const regler = blatt(s).querySelector('input[type="range"]');
  assert.equal(regler.value, '25');
  assert.equal(blatt(s).querySelector('label[for="lz-grenze"]').textContent, 'Höchste Lautstärke: 25 %');
  tippe(regler, '40');
  await s.flush();
  assert.equal(blatt(s).querySelector('label[for="lz-grenze"]').textContent, 'Höchste Lautstärke: 40 %');
  await klick(s, speichern(s));
  assert.deepEqual(s.m.letzter('tobibox/einstellungen/set').leise_zeiten.fenster[0], { id: 'nacht', tage: [1, 2, 3, 4, 7], von: '19:30', bis: '06:30', wirkung: 'leiser', grenze: 40 });
  assert.equal(s.qa('.seg.l').length, 10, 'jetzt gestreift (Leiser): fünf Abende und fünf Fortsetzungen');
  assert.equal(s.q('.hit[data-fenster="nacht"]').getAttribute('aria-label').includes('leiser, höchstens 40 %'), true);
  weg();
});

test('Leise-Zeit löschen: Rückfrage mit Tagen und Zeit, Abbrechen ändert nichts, Löschen entfernt nur dieses Fenster', MIT_DOM, async () => {
  const s = await geraete({ fenster: [W_NACHT, W_MITTAG] });
  await klick(s, s.q('.hit[data-fenster="nacht"]'));
  s.m.reset();
  await klick(s, blatt(s).querySelector('[data-loeschen]'));
  assert.equal(blatt(s).querySelector('h2').textContent, 'Leise-Zeit löschen?');
  assert.ok(blatt(s).textContent.includes('Mo–Do, So, 19:30 bis 6:30 wird gelöscht. Danach spielt die Box in dieser Zeit in normaler Lautstärke.'));
  assert.deepEqual([...blatt(s).querySelectorAll('.knoepfe button')].map((x) => x.textContent), ['Abbrechen', 'Löschen']);
  await klick(s, blatt(s).querySelector('.knoepfe button'));
  assert.equal(s.m.aufrufe('tobibox/einstellungen/set').length, 0, 'abgebrochen: nichts gesendet');
  assert.equal(s.m.backend.einstellungen.leise_zeiten.fenster.length, 2);
  await klick(s, s.q('.hit[data-fenster="nacht"]'));
  await klick(s, blatt(s).querySelector('[data-loeschen]'));
  await klick(s, blatt(s).querySelector('.knoepfe button:last-child'));
  const msg = s.m.letzter('tobibox/einstellungen/set');
  assert.deepEqual(msg.leise_zeiten.fenster.map((w) => w.id), ['mittag']);
  assert.equal(msg.erwartet_revision, 7);
  assert.equal(s.q('.toast[role="status"]').textContent.replace(/OK$/, ''), 'Gelöscht.');
  assert.equal(s.qa('.hit[data-fenster="nacht"]').length, 0);
  assert.equal(s.qa('.hit[data-fenster="mittag"]').length, 5);
  assert.ok(!blatt(s));
  weg();
});

test('Leise-Zeit: Prüfregeln an der Eingabe (kein Tag, Von gleich Bis, höchstens 32) ohne Aufruf, mit Fehlermeldung', MIT_DOM, async () => {
  const s = await geraete({ fenster: [W_NACHT] });
  await klick(s, s.q('.hit[data-fenster="nacht"]'));
  s.m.reset();
  for (const d of [7, 1, 2, 3, 4]) await klick(s, blatt(s).querySelector(`[data-tag="${d}"]`));
  assert.equal(blatt(s).querySelector('[data-gilt]').textContent, ABENDS.blatt.kein_tag_hinweis);
  await klick(s, speichern(s));
  assert.equal(s.q('.toast.err[role="alert"] .tmsg').textContent, 'Bitte mindestens einen Tag wählen.');
  assert.ok(blatt(s).hasAttribute('open'), 'das Blatt bleibt offen');
  await klick(s, blatt(s).querySelector('[data-schnell="alle"]'));
  setZeit(blatt(s).querySelector('[data-feld="bis"]'), '19:30');
  await klick(s, speichern(s));
  assert.ok([...s.qa('.toast.err .tmsg')].some((t) => t.textContent === '„Von“ und „Bis“ dürfen nicht gleich sein.'));
  assert.equal(s.m.aufrufe('tobibox/einstellungen/set').length, 0);
  weg();
  const voll = await geraete({ fenster: Array.from({ length: 32 }, (_, i) => ({ id: `w${i}`, tage: [1], von: '10:00', bis: '10:30', wirkung: 'stumm' })) });
  await klick(voll, voll.q('[data-leise-neu]'));
  assert.ok(!blatt(voll), 'kein Blatt bei 32 Zeiten');
  assert.equal(voll.q('.toast.err .tmsg').textContent, ABENDS.meldung.zu_viele);
  weg();
});

test('Fehler beim Speichern: einstellung_ungueltig bleibt im Blatt, der Fehler bleibt stehen', MIT_DOM, async () => {
  const s = await geraete({ fenster: [W_NACHT] });
  await klick(s, s.q('.hit[data-fenster="nacht"]'));
  s.m.failNext('tobibox/einstellungen/set', 'einstellung_ungueltig');
  await klick(s, speichern(s));
  assert.ok(blatt(s).hasAttribute('open'));
  assert.equal(s.q('.toast.err[role="alert"] .tmsg').textContent, fehlerText('einstellung_ungueltig'));
  assert.equal(s.m.backend.konfig.revision, 7, 'nichts geändert');
  weg();
});

test('erwartet_revision: ein Konflikt ergibt eine Fehlermeldung, das Blatt schließt, die Ansicht lädt neu, nichts wurde geändert', MIT_DOM, async () => {
  const s = await geraete({ fenster: [W_NACHT], istAdmin: false });
  assert.equal(s.m.aufrufe('tobibox/einstellungen/get').length, 1);
  await klick(s, s.q('.hit[data-fenster="nacht"]'));
  setZeit(blatt(s).querySelector('[data-feld="von"]'), '21:00');
  s.m.backend.konfig = { ...s.m.backend.konfig, revision: 12 }; // jemand hat inzwischen etwas geändert
  s.m.backend.einstellungen.leise_zeiten.fenster[0].von = '18:00';
  s.m.reset();
  await klick(s, speichern(s));
  const msg = s.m.letzter('tobibox/einstellungen/set');
  assert.equal(msg.erwartet_revision, 7, 'die Seite schickt, was sie zuletzt gesehen hat');
  assert.ok(!('zeitzone' in msg.leise_zeiten), 'die Zeitzone wird auch hier nicht gesendet');
  assert.equal(s.q('.toast.err[role="alert"] .tmsg').textContent, fehlerText('stand_veraltet'));
  assert.equal(s.q('.toast.err .tmsg').textContent, 'Jemand hat gerade etwas anderes geändert. Die Ansicht ist neu geladen. Bitte versuche es noch einmal.');
  assert.equal(s.m.backend.einstellungen.leise_zeiten.fenster[0].von, '18:00', 'das Backend hat nichts übernommen');
  assert.equal(s.m.aufrufe('tobibox/einstellungen/get').length, 1, 'neu geladen');
  assert.ok(!blatt(s), 'das Blatt ist zu');
  assert.ok(s.qa('.hit[data-fenster="nacht"]').some((h) => h.getAttribute('aria-label').includes('18:00')), 'der neue Stand ist zu sehen');
  // Danach geht es mit der neuen Revision
  await klick(s, s.q('.hit[data-fenster="nacht"]'));
  setZeit(blatt(s).querySelector('[data-feld="von"]'), '21:00');
  await klick(s, speichern(s));
  assert.equal(s.m.letzter('tobibox/einstellungen/set').erwartet_revision, 12);
  assert.equal(s.m.backend.einstellungen.leise_zeiten.fenster[0].von, '21:00');
  weg();
});

test('erwartet_revision: Gute Nacht läuft in denselben Konflikt; ohne Fähigkeit „bibliothek“ wird das Feld nicht gesendet', MIT_DOM, async () => {
  const s = await geraete();
  s.m.backend.konfig = { ...s.m.backend.konfig, revision: 20 };
  await klick(s, s.q('.seg2 [data-wert="90"]'));
  assert.equal(s.q('.toast.err .tmsg').textContent, fehlerText('stand_veraltet'));
  assert.equal(s.m.backend.einstellungen.gute_nacht.timer_min, 30);
  weg();
  const alt = await geraete({ faehigkeiten: ALLE.filter((f) => f !== 'bibliothek') });
  await klick(alt, alt.q('.seg2 [data-wert="90"]'));
  assert.ok(!('erwartet_revision' in alt.m.letzter('tobibox/einstellungen/set')));
  assert.equal(alt.m.backend.einstellungen.gute_nacht.timer_min, 90);
  weg();
});

/* ------------------------------------------------------------------ Zustände */

test('Leer: keine Box eingerichtet zeigt Bild, Satz und Knopf; Abends bleibt', MIT_DOM, async () => {
  const s = await geraete({ faehigkeiten: ALLE.filter((f) => f !== 'boxen') });
  const l = s.q('[data-leer="keine_box"]');
  assert.ok(l);
  assert.equal(l.querySelector('.et').textContent, fuellen(LEER.keine_box.satz));
  assert.equal(l.querySelector('.et').textContent, 'Noch keine Box eingerichtet. Bitte dem Administrator Bescheid sagen.');
  assert.equal(l.querySelector('button.btn').textContent, 'Jetzt neu laden');
  assert.equal(s.qa('a.gstatus').length, 0);
  assert.ok(s.q('[data-karte="gute-nacht"]'), 'Abends gehört nicht den Boxen');
  weg();
});

test('Ohne Fähigkeit „einstellungen“ fehlt der Abschnitt „Abends“, die Boxen bleiben', MIT_DOM, async () => {
  const s = await geraete({ faehigkeiten: FAEHIGKEITEN });
  assert.equal(s.qa('a.gstatus').length, 2);
  assert.ok(!s.q('h2.abends'));
  assert.equal(s.m.aufrufe('tobibox/einstellungen/get').length, 0);
  weg();
});

test('Lädt: Platzhalter im Abschnitt „Abends“, die Karten der Boxen stehen sofort da', MIT_DOM, async () => {
  const s = await seite({ faehigkeiten: ALLE, hash: '#start' });
  let weiter;
  const warten = new Promise((r) => { weiter = r; });
  s.m.on('tobibox/einstellungen/get', async (_m, b) => { await warten; return { ...b.einstellungen, konfig: b.konfig }; });
  await geheZu(s, '#geraete');
  assert.equal(s.qa('a.gstatus').length, 2);
  assert.ok(s.q('h2.abends'));
  assert.ok(s.q('.laedt .skel'), 'graue Platzhalter');
  assert.ok(!s.q('[data-karte="gute-nacht"]'));
  weiter();
  await s.flush(10);
  assert.ok(!s.q('.laedt'));
  assert.ok(s.q('[data-karte="gute-nacht"]'));
  weg();
});

test('Fehler beim Laden der Einstellungen: rote Karte nur im Abschnitt, „Noch einmal versuchen“ lädt neu', MIT_DOM, async () => {
  const s = await seite({ faehigkeiten: ALLE, hash: '#start' });
  s.m.failNext('tobibox/einstellungen/get', 'konfig_nicht_bereit');
  await geheZu(s, '#geraete');
  await s.flush(10);
  assert.equal(s.qa('a.gstatus').length, 2, 'die Boxen sind da');
  assert.ok(s.q('[data-zustand="fehler"]'));
  await klick(s, s.q('[data-zustand="fehler"] button'));
  assert.ok(s.q('[data-karte="leise-zeiten"]'));
  assert.ok(!s.q('[data-zustand="fehler"]'));
  weg();
});

test('Neu laden nach Wiederverbinden: Einstellungen frisch', MIT_DOM, async () => {
  const s = await geraete();
  s.m.backend.einstellungen.leise_zeiten.fenster = [W_MITTAG];
  s.seite.neuLaden();
  await s.flush(10);
  assert.equal(s.qa('.hit[data-fenster="mittag"]').length, 5, 'neuer Stand');
  assert.equal(s.q('.seg2 [data-wert="30"]').getAttribute('aria-pressed'), 'true');
  weg();
});

/* ------------------------------------------------------------------ Auswahl je Box (AW4, Design auswahl-je-box.md 6) */

const MIT_AW = [...ALLE, 'auswahl'];
const INFO = { revision: 5, anzahl: 312, bytes: 41.2e9, gekuerzt: false, gesperrt: false };
const aw = (teil = {}, alter = null) => ({ auswahlInfo: { ...INFO, ...teil }, auswahlAlter: alter });
const AUSWAHL_BOX = { revision: 10, auswahl_id: 'x', genommen: 10, weggelassen_anzahl: 0, weggelassen_ab: null, uebersprungen: [], nicht_gefunden_anzahl: 0, fehlt_mb: 0, wartet: null, abgelehnt: null };
const mitAuswahl = (s, teil, id = 'kueche', extra = {}) => sende(s, { ...box(s, id), ...extra, auswahl: { ...AUSWAHL_BOX, ...teil } });
const hinweise = (s, id = 'kueche') => s.q(`[data-warnungen="${id}"]`);
const hinweisText = (s, art, id = 'kueche') => hinweise(s, id)?.querySelector(`[data-hinweis="${art}"]`)?.textContent.replace(/\s+/g, ' ').trim();
const toastText = (s) => s.qa('.toast').map((t) => t.textContent).join('|');
const alterFeld = (s) => s.q('select[data-auswahl-alter]');
const waehle = async (s, wert) => { const f = alterFeld(s); f.value = wert; f.dispatchEvent(new window.Event('change', { bubbles: true })); await warte(20); await s.flush(10); };
const sets = (s) => s.m.aufrufe('tobibox/einstellungen/set');

test('Auswahl: gbText und fragtNach; Hinweise einer Box in fester Reihenfolge, veraltetes „abgelehnt“ fällt weg', () => {
  assert.equal(G.gbText(41.2e9), '41,2');
  assert.equal(G.gbText(0), '0');
  assert.equal(G.gbAusMb(3100), '3,1');
  assert.equal(G.fragtNach({ anzahl: 32, bytes: 1 }, 312), true, '32 von 312 sind mehr als 10 %');
  assert.equal(G.fragtNach({ anzahl: 31, bytes: 1 }, 312), false, '31 von 312 sind knapp darunter');
  assert.equal(G.fragtNach({ anzahl: 0, bytes: 0 }, 312), false);
  assert.equal(G.fragtNach({ anzahl: 3, bytes: 1 }, 0), true, 'unbekannte Größe: lieber nachfragen');
  assert.equal(G.fragtNach(null, 10), false);
  assert.deepEqual(G.auswahlHinweise({ auswahl: null }), []);
  const h = G.auswahlHinweise({ status: { zeit_ok: true }, auswahl: { ...AUSWAHL_BOX, weggelassen_anzahl: 2, wartet: { revision: 1, bytes: 2, anzahl: 3, grund: 'auswahl' }, abgelehnt: { revision: 11, grund: 'liste_id_fremd' } } });
  assert.deepEqual(h.map((x) => x.art), ['wartet', 'abgelehnt', 'weggelassen']);
  assert.equal(h[1].grund, 'liste_id_fremd');
  assert.equal(h[0].uhr, false);
  assert.deepEqual(G.auswahlHinweise({ auswahl: { ...AUSWAHL_BOX, abgelehnt: { revision: 11, grund: 'revision_zu_niedrig' } } }), [{ art: 'abgelehnt', grund: 'revision_zu_niedrig' }]);
  assert.deepEqual(G.auswahlHinweise({ auswahl: { ...AUSWAHL_BOX, abgelehnt: { revision: 11, grund: 'unbekannt' } } }), [], 'ein unbekannter Grund ist kein Hinweis');
});

test('Auswahl: ohne die Fähigkeit keine Zeilen, keine Hinweise, kein Feld', MIT_DOM, async () => {
  const s = await geraete({ aw: aw() });
  await mitAuswahl(s, { weggelassen_anzahl: 4, wartet: { revision: 10, bytes: 1e9, anzahl: 3, grund: 'auswahl' } });
  assert.equal(s.q('[data-abschnitt="auswahl"]'), null);
  assert.equal(hinweise(s), null);
  assert.equal(alterFeld(s), null);
  weg();
});

test('Auswahl: Zeile „Auswahl: 312 Einträge, 41,2 GB“, je Box „alles auf der Box“ oder „es fehlen 3,1 GB, 4 Einträge weggelassen“', MIT_DOM, async () => {
  const s = await geraete({ faehigkeiten: MIT_AW, aw: aw() });
  await mitAuswahl(s, { weggelassen_anzahl: 4, fehlt_mb: 3100 });
  await mitAuswahl(s, {}, 'kinderzimmer', { online: true });
  assert.equal(s.q('[data-auswahl-summe]').textContent, 'Auswahl: 312 Einträge, 41,2 GB');
  assert.equal(s.q('[data-auswahl-box="kueche"]').textContent, 'Küche: es fehlen 3,1 GB, 4 Einträge weggelassen');
  assert.equal(s.q('[data-auswahl-box="kinderzimmer"]').textContent, 'Kinderzimmer: alles auf der Box');
  await mitAuswahl(s, { weggelassen_anzahl: 1, fehlt_mb: 500 });
  assert.equal(s.q('[data-auswahl-box="kueche"]').textContent, 'Küche: es fehlen 0,5 GB, 1 Eintrag weggelassen');
  weg();
});

test('Auswahl B7: vier Zustände je Box (übernimmt, Sync läuft mit und ohne Prozent, alles auf der Box, es fehlen)', MIT_DOM, async () => {
  const s = await geraete({ faehigkeiten: MIT_AW, aw: aw() }); // HA-Revision 5
  const zeile = () => s.q('[data-auswahl-box="kueche"]').textContent;
  const mitSync = (sync, teil = {}) => mitAuswahl(s, teil, 'kueche', { status: { ...box(s).status, sync } });
  await mitSync({ zustand: 'idle', ergebnis: 'ok' }, { revision: 4 });
  assert.equal(zeile(), 'Küche: übernimmt die neue Auswahl', 'ältere Revision');
  await mitSync({ zustand: 'laeuft', prozent: 44 }, { revision: 4 });
  assert.equal(zeile(), 'Küche: übernimmt die neue Auswahl', 'ältere Revision geht vor Sync');
  await mitSync({ zustand: 'idle', ergebnis: 'ok' }, { revision: null });
  assert.equal(zeile(), 'Küche: übernimmt die neue Auswahl', 'keine Revision gemeldet, HA hat eine');
  await mitSync({ zustand: 'laeuft', prozent: 44 }, { revision: 5 });
  assert.equal(zeile(), 'Küche: Sync läuft, 44 %');
  await mitSync({ zustand: 'laeuft', prozent: 0 }, { revision: 5 });
  assert.equal(zeile(), 'Küche: Sync läuft, 0 %');
  await mitSync({ zustand: 'laeuft' }, { revision: 5 });
  assert.equal(zeile(), 'Küche: Sync läuft', 'ohne prozent');
  await mitSync({ zustand: 'laeuft', prozent: null }, { revision: 5, weggelassen_anzahl: 2, fehlt_mb: 900 });
  assert.equal(zeile(), 'Küche: Sync läuft', 'Sync läuft hat Vorrang vor „es fehlen“');
  await mitSync({ zustand: 'idle', ergebnis: 'ok', prozent: 70 }, { revision: 5 });
  assert.equal(zeile(), 'Küche: alles auf der Box', 'prozent zählt nur bei laufendem Sync');
  await mitSync({ zustand: 'idle', ergebnis: 'ok' }, { revision: 5, weggelassen_anzahl: 2, fehlt_mb: 900 });
  assert.equal(zeile(), 'Küche: es fehlen 0,9 GB, 2 Einträge weggelassen');
  weg();
});

test('Auswahl Runde 6: offline, abgelehnt, kein Plan, Bestätigung, abgebrochen und die Reihenfolge der Zustände', MIT_DOM, async () => {
  const s = await geraete({ faehigkeiten: MIT_AW, aw: aw() }); // HA-Revision 5, 312 Einträge
  const zeile = () => s.q('[data-auswahl-box="kueche"]').textContent;
  const z = (sync, teil = {}, extra = {}) => mitAuswahl(s, teil, 'kueche', { online: true, ...extra, status: { ...box(s).status, sync } });
  await z({ zustand: 'laeuft', prozent: 44 }, { revision: 5 }, { online: false });
  assert.equal(zeile(), 'Küche ist aus oder nicht im WLAN.', 'NP-4: offline vor Sync läuft');
  await z({ zustand: 'idle', ergebnis: 'ok' }, { revision: 4, abgelehnt: { revision: 6, grund: 'liste_id_fremd' } });
  assert.equal(zeile(), 'Küche: Auswahl wartet auf passende Konfiguration.', 'NP-1');
  await z({ zustand: 'idle', ergebnis: 'ok' }, { revision: 4, abgelehnt: { revision: 6, grund: 'revision_zu_niedrig' } });
  assert.equal(zeile(), 'Küche: hat die Auswahl abgelehnt');
  await z({ zustand: 'idle', ergebnis: null }, { revision: 5, genommen: 0 });
  assert.equal(zeile(), 'Küche: übernimmt die neue Auswahl', 'NP-2: noch kein Plan');
  await z({ zustand: 'idle', ergebnis: 'ok' }, { revision: 5, genommen: 0, weggelassen_anzahl: 3, fehlt_mb: 100 });
  assert.equal(zeile(), 'Küche: es fehlen 0,1 GB, 3 Einträge weggelassen', 'genommen 0, aber ein Plan mit Weggelassenem');
  await z({ zustand: 'idle', ergebnis: 'wartet_bestaetigung' }, { revision: 5, wartet: { revision: 5, bytes: 1e9, anzahl: 2, grund: 'auswahl' } });
  assert.equal(zeile(), 'Küche: wartet auf Bestätigung');
  await z({ zustand: 'laeuft', prozent: 10 }, { revision: 5, wartet: { revision: 5, bytes: 1e9, anzahl: 2, grund: 'auswahl' } });
  assert.equal(zeile(), 'Küche: wartet auf Bestätigung', 'wartet vor Sync läuft');
  await z({ zustand: 'fehler', ergebnis: 'abgebrochen', grund: 'kein_platz' }, { revision: 5 });
  assert.equal(zeile(), 'Küche: letzter Sync abgebrochen');
  await z({ zustand: 'idle', ergebnis: 'abgebrochen', grund: 'regel' }, { revision: 5, weggelassen_anzahl: 2, fehlt_mb: 900 });
  assert.equal(zeile(), 'Küche: letzter Sync abgebrochen', 'vor „es fehlen“');
  await z({ zustand: 'idle', ergebnis: 'ok' }, { revision: 5 });
  assert.equal(zeile(), 'Küche: alles auf der Box');
  weg();
});

test('Auswahl: eine Box ohne Meldung, noch keine Auswahl und Ereignis `auswahl` aktualisieren die Zeile', MIT_DOM, async () => {
  const s = await geraete({ faehigkeiten: MIT_AW });
  assert.equal(s.q('[data-auswahl-summe]').textContent, 'Keine Einträge in der Auswahl', 'der Mock beginnt mit 0 Einträgen (HA hat nichts zu übernehmen: Satz statt „0 Einträge“)');
  assert.match(s.q('[data-auswahl-box="kueche"]').textContent, /meldet noch keine Auswahl/);
  s.m.emit('auswahl', 'geaendert', { revision: 6, anzahl: 1, bytes: 2.5e9, gekuerzt: true, gesperrt: false, auswahl_alter: 4 });
  await s.flush(10);
  s.m.emit('auswahl', 'geaendert', { revision: 7, anzahl: 1, bytes: 2.5e9, gekuerzt: true, gesperrt: false }); // ohne `auswahl_alter`: der Wert bleibt
  await s.flush(10);
  assert.equal(s.q('[data-auswahl-summe]').textContent, 'Auswahl: 1 Eintrag, 2,5 GB');
  assert.match(s.q('[data-auswahl-gekuerzt]').textContent, /^Auswahl gekürzt/);
  assert.equal(alterFeld(s).value, '4', 'die Altersgrenze kommt mit dem Ereignis');
  weg();
});

test('Auswahl: Hinweis „weggelassen“ unter der Box-Karte mit Link auf den Filter „Weggelassen“, nicht auf der Startseite', MIT_DOM, async () => {
  const s = await geraete({ faehigkeiten: MIT_AW, aw: aw() });
  await mitAuswahl(s, { weggelassen_anzahl: 4, fehlt_mb: 3100 });
  assert.equal(hinweisText(s, 'weggelassen').startsWith('Auf Küche ist nicht genug Platz: 4 Einträge fehlen.'), true, hinweisText(s, 'weggelassen'));
  const link = hinweise(s).querySelector('[data-weggelassen-link]');
  assert.equal(link.getAttribute('href'), '#bibliothek?filter=weggelassen');
  assert.equal(hinweise(s, 'kinderzimmer'), null, 'die andere Box hat nichts');
  assert.equal(karte(s).querySelector('[data-weggelassen-link]'), null, 'nicht in der Karte (Link in Link)');
  await mitAuswahl(s, { weggelassen_anzahl: 0 });
  assert.equal(hinweise(s), null, 'nichts mehr weggelassen: kein Hinweis');
  await geheZu(s, '#start'); await s.flush(10);
  assert.equal(s.q('[data-hinweis]'), null, 'die Startseite zeigt es nicht');
  weg();
});

test('Auswahl: „Auswahl wartet auf passende Konfiguration“ bei abgelehnt.grund = liste_id_fremd', MIT_DOM, async () => {
  const s = await geraete({ faehigkeiten: MIT_AW, aw: aw() });
  await mitAuswahl(s, { abgelehnt: { revision: 11, grund: 'liste_id_fremd' } });
  assert.equal(hinweisText(s, 'abgelehnt'), 'Auswahl wartet auf passende Konfiguration.');
  await mitAuswahl(s, { abgelehnt: { revision: 11, grund: 'revision_zu_niedrig' } });
  assert.match(hinweisText(s, 'abgelehnt'), /^Küche hat die Auswahl abgelehnt.*Uhr von Home Assistant prüfen/);
  await mitAuswahl(s, { abgelehnt: null });
  assert.equal(hinweise(s), null, 'die Box setzt `abgelehnt` zurück, sobald sie eine neue Auswahl annimmt');
  weg();
});

test('Auswahl: „Box wartet auf Bestätigung“: Administrator bestätigt mit Revision, Bytes und Anzahl aus `wartet` (Befehl 68)', MIT_DOM, async () => {
  const s = await geraete({ faehigkeiten: MIT_AW, aw: aw() });
  const wartet = { revision: 10, bytes: 12.3e9, anzahl: 31, grund: 'auswahl' };
  s.m.backend.boxen.find((b) => b.box === 'kueche').status.auswahl = { ...AUSWAHL_BOX, wartet };
  await mitAuswahl(s, { wartet });
  assert.match(hinweise(s).querySelector('[data-hinweis="wartet"] strong').textContent, /Box wartet auf Bestätigung/);
  assert.equal(hinweisText(s, 'wartet').includes('Küche will 12,3 GB (31 Einträge) löschen.'), true, hinweisText(s, 'wartet'));
  assert.ok(s.q('[data-hinweis-uhr]'), 'ohne `zeit_ok` steht „Uhr der Box unsicher“ dabei');
  assert.equal(s.q('[data-hinweis-uhr]').textContent, 'Uhr der Box unsicher');
  const knopf = s.q('[data-bestaetigen="kueche"]');
  assert.equal(knopf.textContent.trim(), 'Bestätigen');
  await klick(s, knopf);
  assert.deepEqual(s.m.aufrufe('tobibox/auswahl/loeschen_bestaetigen').map(({ id, type, ...r }) => r), [{ box: 'kueche', revision: 10, bytes: 12.3e9, anzahl: 31 }]);
  assert.match(toastText(s), /Bestätigt/);
  weg();
});

test('Auswahl: bei Grund `rsync` zählt `anzahl` keine Einträge, der Satz nennt sie nicht', MIT_DOM, async () => {
  const s = await geraete({ faehigkeiten: MIT_AW, aw: aw() });
  await mitAuswahl(s, { wartet: { revision: 10, bytes: 2.5e9, anzahl: 400, grund: 'rsync' } });
  assert.equal(hinweisText(s, 'wartet').includes('Küche will viele Dateien löschen (2,5 GB).'), true, hinweisText(s, 'wartet'));
  assert.ok(!hinweisText(s, 'wartet').includes('400'));
  weg();
});

test('Auswahl: mit `zeit_ok` steht „Uhr der Box unsicher“ nicht da; ein Nicht-Administrator sieht keinen Knopf „Bestätigen“', MIT_DOM, async () => {
  const s = await geraete({ faehigkeiten: MIT_AW, aw: aw() });
  await mitAuswahl(s, { wartet: { revision: 10, bytes: 1e9, anzahl: 1, grund: 'rsync' } }, 'kueche', { status: { ...box(s).status, zeit_ok: true } });
  assert.equal(s.q('[data-hinweis-uhr]'), null);
  assert.ok(s.q('[data-bestaetigen="kueche"]'));
  weg();
  const t = await geraete({ faehigkeiten: MIT_AW, aw: aw(), istAdmin: false });
  await mitAuswahl(t, { wartet: { revision: 10, bytes: 1e9, anzahl: 1, grund: 'auswahl' } });
  assert.equal(t.q('[data-bestaetigen]'), null);
  assert.match(hinweisText(t, 'wartet'), /nur ein Administrator bestätigen/);
  weg();
});

test('Auswahl: „Bestätigen“ mit Fehler `nichts_wartet` oder `stand_veraltet`: verständlicher Text, die Boxen werden neu geladen', MIT_DOM, async () => {
  const s = await geraete({ faehigkeiten: MIT_AW, aw: aw() });
  const alt = { revision: 10, bytes: 5e9, anzahl: 4, grund: 'auswahl' };
  // Die Box hat inzwischen nichts mehr zu warten (Stand im Backend ohne `wartet`), die Seite zeigt noch den alten.
  await mitAuswahl(s, { wartet: alt });
  const vorher = s.m.aufrufe('tobibox/boxen/list').length;
  await klick(s, s.q('[data-bestaetigen="kueche"]'));
  assert.match(toastText(s), /wartet auf nichts mehr/);
  assert.equal(s.m.aufrufe('tobibox/boxen/list').length, vorher + 1, 'frischer Stand');
  assert.equal(hinweise(s), null, 'nach dem Neuladen wartet nichts mehr');
  // Die Box wartet jetzt auf einen anderen Plan: die Zahlen passen nicht mehr.
  s.m.backend.boxen.find((b) => b.box === 'kueche').status.auswahl = { ...AUSWAHL_BOX, wartet: { revision: 11, bytes: 6e9, anzahl: 5, grund: 'auswahl' } };
  await mitAuswahl(s, { wartet: alt });
  await klick(s, s.q('[data-bestaetigen="kueche"]'));
  assert.match(toastText(s), /Die Auswahl hat sich inzwischen geändert/);
  assert.equal(hinweisText(s, 'wartet').includes('6 GB (5 Einträge)'), true, 'die Seite zeigt jetzt den neuen Plan');
  assert.equal(s.m.aufrufe('tobibox/auswahl/loeschen_bestaetigen').length, 2);
  weg();
});

test('Auswahl: Altersgrenze nur für Administratoren; Optionen „Aus“ und 0 bis 18, zeigt den gespeicherten Wert', MIT_DOM, async () => {
  const s = await geraete({ faehigkeiten: MIT_AW, aw: aw({}, 7) });
  const f = alterFeld(s);
  assert.equal(f.value, '7');
  assert.deepEqual([...f.options].map((o) => o.textContent.trim()).slice(0, 3), ['Aus', '0 Jahre', '1 Jahr']);
  assert.equal(f.options.length, 20);
  assert.equal(s.q('label[for="aw-alter"]').textContent, 'Altersgrenze');
  weg();
  const t = await geraete({ faehigkeiten: MIT_AW, aw: aw(), istAdmin: false });
  assert.equal(alterFeld(t), null, 'Alltag sieht das Feld nicht');
  assert.ok(t.q('[data-auswahl-summe]'), 'die Zeile mit der Auswahl schon');
  weg();
});

test('Auswahl: kleine Änderung der Altersgrenze: erst `nur_pruefen`, dann gleich speichern ohne Rückfrage', MIT_DOM, async () => {
  const s = await geraete({ faehigkeiten: MIT_AW, aw: { ...aw(), auswahlEntfaellt: { anzahl: 3, bytes: 1e9 } } });
  await waehle(s, '5');
  const a = sets(s).map(({ id, type, ...r }) => r);
  assert.deepEqual(a, [{ auswahl_alter: 5, nur_pruefen: true }, { auswahl_alter: 5 }], 'keine erwartet_revision: die Konfiguration bleibt unberührt');
  assert.equal(s.m.backend.auswahlAlter, 5);
  assert.equal(s.q('dialog.blatt[open]'), null, 'ohne Rückfrage');
  assert.match(toastText(s), /Altersgrenze gespeichert/);
  await waehle(s, '');
  assert.deepEqual(sets(s).at(-1).auswahl_alter, null, '„Aus“ sendet null');
  assert.equal(s.m.backend.auswahlAlter, null);
  weg();
});

test('Auswahl: fällt ab 10 % weg, fragt die Seite „Das nimmt N Einträge (X GB) von den Boxen“; „Abbrechen“ speichert nichts und das Feld springt zurück', MIT_DOM, async () => {
  const s = await geraete({ faehigkeiten: MIT_AW, aw: { ...aw({}, 12), auswahlEntfaellt: { anzahl: 40, bytes: 5.5e9 } } });
  await waehle(s, '3');
  assert.equal(sets(s).length, 1, 'nur geprüft');
  assert.deepEqual(sets(s)[0].nur_pruefen, true);
  assert.equal(s.q('dialog.blatt[open] [data-entfaellt]').textContent, 'Das nimmt 40 Einträge (5,5 GB) von den Boxen.');
  await klick(s, s.q('dialog.blatt[open] .knoepfe button:not(.primary)'));
  await s.flush(10);
  assert.equal(sets(s).length, 1, 'abgebrochen: nichts gespeichert');
  assert.equal(s.m.backend.auswahlAlter, 12);
  assert.equal(alterFeld(s).value, '12', 'das Feld zeigt wieder den gespeicherten Wert');
  await waehle(s, '3');
  await klick(s, s.q('dialog.blatt[open] .knoepfe button.primary'));
  await s.flush(10);
  assert.deepEqual(sets(s).at(-1), { ...sets(s).at(-1), auswahl_alter: 3 });
  assert.ok(!('nur_pruefen' in sets(s).at(-1)));
  assert.equal(s.m.backend.auswahlAlter, 3);
  assert.equal(alterFeld(s).value, '3');
  weg();
});

test('Auswahl: genau 10 % fragen nach, wenige darunter nicht; Fehler bei der Prüfung zeigt den Text und speichert nichts', MIT_DOM, async () => {
  const s = await geraete({ faehigkeiten: MIT_AW, aw: { ...aw({ anzahl: 100 }), auswahlEntfaellt: { anzahl: 10, bytes: 1e9 } } });
  await waehle(s, '4');
  assert.ok(s.q('dialog.blatt[open] [data-entfaellt]'), '10 von 100 fragen nach');
  await klick(s, s.q('dialog.blatt[open] .knoepfe button:not(.primary)'));
  s.m.failNext('tobibox/einstellungen/set', 'konfig_nicht_bereit');
  await waehle(s, '5');
  assert.match(toastText(s), /gerade gesperrt/);
  assert.equal(sets(s).filter((x) => !x.nur_pruefen).length, 0, 'nichts gespeichert');
  assert.equal(alterFeld(s).value, '', 'das Feld springt zurück');
  weg();
});

test('Auswahl: gesperrt: Hinweis, kein eigener Knopf; die Wahl im Feld (auch „Aus“) öffnet die Rückfrage mit dem Wert, ohne Vorschau', MIT_DOM, async () => {
  const s = await geraete({ faehigkeiten: MIT_AW, aw: aw({ gesperrt: true }, null) });
  const h = s.q('[data-auswahl-gesperrt]');
  assert.match(h.textContent, /Auswahl gesperrt/);
  assert.match(h.textContent, /seine Datei mit der Auswahl verloren/);
  assert.match(h.textContent, /Die Boxen behalten ihren Stand/);
  assert.equal(s.q('[data-sperre-aufheben]'), null, 'kein Knopf „Sperre aufheben“ auf der Seite');
  assert.equal(alterFeld(s).value, 'wahl', 'keine Wahl vorgegeben');
  await waehle(s, '');
  assert.equal(s.q('dialog.blatt[open] [data-sperre-wert]').textContent, 'Altersgrenze: Aus. Damit hebst du die Sperre auf.', '„Aus“ ist eine Wahl');
  await klick(s, s.q('dialog.blatt[open] .knoepfe button:not(.primary)'));
  assert.equal(sets(s).length, 0, 'abgebrochen: nichts gesendet');
  await waehle(s, '6');
  assert.equal(s.q('dialog.blatt[open] [data-sperre-wert]').textContent, 'Altersgrenze: 6 Jahre. Damit hebst du die Sperre auf.');
  assert.equal(sets(s).length, 0, 'gesperrt: keine Vorschau');
  await klick(s, s.q('dialog.blatt[open] .knoepfe button.primary'));
  await s.flush(10);
  assert.deepEqual(sets(s).map(({ id, type, ...r }) => r), [{ auswahl_alter: 6 }]);
  assert.equal(s.m.backend.auswahlAlter, 6);
  assert.equal(s.q('[data-auswahl-gesperrt]'), null);
  assert.equal(alterFeld(s).value, '6');
  weg();
  const t = await geraete({ faehigkeiten: MIT_AW, aw: aw({ gesperrt: true }), istAdmin: false });
  assert.ok(t.q('[data-auswahl-gesperrt]'));
  assert.equal(alterFeld(t), null);
  assert.match(t.q('[data-auswahl-gesperrt]').textContent, /Bescheid sagen/);
  weg();
});

test('Auswahl: nach gelungenem „Bestätigen“ bleibt der Knopf gesperrt („Bestätigt, die Box löscht gleich“); frei erst ohne `wartet` oder bei anderer Revision', MIT_DOM, async () => {
  const s = await geraete({ faehigkeiten: MIT_AW, aw: aw() });
  const wartet = { revision: 10, bytes: 5e9, anzahl: 4, grund: 'auswahl' };
  s.m.backend.boxen.find((b) => b.box === 'kueche').status.auswahl = { ...AUSWAHL_BOX, wartet };
  await mitAuswahl(s, { wartet });
  const knopf = () => s.q('[data-bestaetigen="kueche"]');
  await klick(s, knopf());
  assert.equal(knopf().textContent.trim(), 'Bestätigt, die Box löscht gleich');
  assert.equal(knopf().disabled, true);
  knopf().click(); await warte(20); await s.flush(10);
  assert.equal(s.m.aufrufe('tobibox/auswahl/loeschen_bestaetigen').length, 1, 'Doppeltipp nach Erfolg: nur ein Befehl 68');
  await mitAuswahl(s, { wartet }); // derselbe Plan, neuer Status: bleibt gesperrt
  assert.equal(knopf().disabled, true);
  await mitAuswahl(s, { wartet: { ...wartet, revision: 11 } }); // anderer Plan: frei
  assert.equal(knopf().disabled, false);
  assert.equal(knopf().textContent.trim(), 'Bestätigen');
  await mitAuswahl(s, { wartet: null });
  assert.equal(hinweise(s), null, 'Hinweis weg nach `boxen.geaendert` ohne `wartet`');
  await mitAuswahl(s, { wartet }); // wartet wieder mit der alten Revision: frei, weil der Status dazwischen kein `wartet` hatte
  assert.equal(knopf().disabled, false);
  weg();
});

test('Auswahl: Fehler bei Nr. 68 (`konfig_nicht_bereit`, `box_offline`, `unauthorized`) zeigen Text, der Knopf bleibt frei', MIT_DOM, async () => {
  const s = await geraete({ faehigkeiten: MIT_AW, aw: aw() });
  await mitAuswahl(s, { wartet: { revision: 10, bytes: 5e9, anzahl: 4, grund: 'auswahl' } });
  for (const [code, muster] of [['konfig_nicht_bereit', /gerade gesperrt/], ['box_offline', /Küche ist aus oder nicht im WLAN/], ['unauthorized', /fehlt dir die Berechtigung/]]) {
    s.m.failNext('tobibox/auswahl/loeschen_bestaetigen', code);
    await klick(s, s.q('[data-bestaetigen="kueche"]'));
    assert.match(toastText(s), muster, code);
    assert.equal(s.q('[data-bestaetigen="kueche"]').disabled, false, `${code}: Knopf wieder frei`);
  }
  assert.equal(s.m.backend.auswahlAlter, null);
  weg();
});

test('Auswahl: `konfig_nicht_bereit` bei der Prüfung der Altersgrenze: Text, nichts gespeichert, Feld springt zurück', MIT_DOM, async () => {
  const s = await geraete({ faehigkeiten: MIT_AW, aw: aw({}, 8) });
  s.m.failNext('tobibox/einstellungen/set', 'konfig_nicht_bereit');
  await waehle(s, '2');
  assert.match(toastText(s), /gerade gesperrt/);
  assert.equal(sets(s).filter((x) => !x.nur_pruefen).length, 0);
  assert.equal(alterFeld(s).value, '8');
  weg();
});
