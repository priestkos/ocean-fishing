// Run with: node --test tests/site.test.js (no browser, no dependencies).
// Loads the real website/assets/data.js and site.js into a vm with a stub document.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const assets = path.resolve(__dirname, '../website/assets');

function load(doc = {}) {
  const document = Object.assign({
    readyState: 'complete', addEventListener() {},
    querySelector: () => null, querySelectorAll: () => [], getElementById: () => null
  }, doc);
  const ctx = vm.createContext({ window: {}, document, setInterval() {} });
  for (const f of ['data.js', 'site.js']) vm.runInContext(fs.readFileSync(path.join(assets, f), 'utf8'), ctx, { filename: f });
  return { S: ctx.window.OF_SITE, OF: ctx.window.OF };
}

test('biteText formats Indigo fish (array bites + best bait string)', () => {
  const { S, OF } = load();
  const fish = S.indigo.waters.flatMap(w => [...w.normal, ...w.spectral]);
  assert.equal(fish.length, 220);
  const goby = fish.find(f => f.name === 'Galadion Goby');
  assert.equal(OF.biteText(goby), 'Ragworm 4–8s');
  const missing = fish.filter(f => f.bites.length && !OF.biteText(f)).map(f => f.name);
  assert.equal(missing.join(', '), ''); // vm-realm arrays fail deepStrictEqual, so compare text
});

test('biteText still formats Ruby fish (bait -> range dict)', () => {
  const { S, OF } = load();
  const f = S.ruby[0].stops[0].fish.find(x => x.name === 'Mermaid Scale');
  assert.match(OF.biteText(f), /^(Ragworm|Krill|Plump Worm) 3 - 4s$/);
});

function cls() { const s = new Set(); return { toggle: (c, on) => (on ? s.add(c) : s.delete(c)), contains: c => s.has(c) }; }
function fishDom() {
  const row = text => ({ textContent: text, classList: cls(), getAttribute: () => null });
  const block = (fam, rows) => ({ fam, open: false, classList: cls(), rows: rows.map(row),
    getAttribute() { return this.fam; }, querySelector: () => ({ textContent: fam + ' water' }),
    querySelectorAll() { return this.rows; } });
  const blocks = [block('indigo', ['goby', 'shark']), block('ruby', ['shrimp', 'goby', 'crab'])];
  const els = { fishq: { value: '', addEventListener() {} }, fishcount: { textContent: '' } };
  for (const id of ['fishtabs', 'availchips']) els[id] = { addEventListener(_, h) { this.h = h; }, querySelectorAll: () => [] };
  const doc = { getElementById: id => els[id] || null,
    querySelectorAll: sel => (sel === 'details.rowblock' ? blocks : []) };
  const tab = t => els.fishtabs.h({ target: { closest: () => ({ getAttribute: () => t }) } });
  return { doc, blocks, els, tab };
}

test('applyFish counts and opens only the selected family (OF-3)', () => {
  const d = fishDom();
  const { OF } = load(d.doc);
  d.tab('indigo');
  assert.equal(d.els.fishcount.textContent, '2 of 2 fish');
  d.els.fishq.value = 'goby';
  OF.applyFish();
  assert.equal(d.els.fishcount.textContent, '1 of 2 fish matching “goby”');
  assert.equal(d.blocks[0].open, true);
  assert.equal(d.blocks[1].open, false, 'hidden ruby block force-opened');
  d.tab('all');
  assert.equal(d.els.fishcount.textContent, '2 of 5 fish matching “goby”');
  d.els.fishq.value = 'RUBY Water'; // block summary text matches every row in the block
  OF.applyFish();
  assert.equal(d.els.fishcount.textContent, '3 of 5 fish matching “ruby water”');
});

test('rubyStops assigns every data stop to exactly one voyage stop (OF-6)', () => {
  const { S, OF } = load();
  assert.equal(S.ruby.length, 9);
  for (const r of S.ruby) {
    const stops = OF.stopsFor('ruby', { name: r.name });
    assert.equal(stops.length, 3, r.name);
    for (const s of stops) assert.ok(s.normal.length, r.name + ' / ' + s.name + ' has no targets');
    const got = new Set(stops.flatMap(s => s.normal));
    const want = r.stops.flatMap(s => s.fish);
    assert.equal(got.size, want.length, r.name + ': fish lost or duplicated');
    for (const f of want) assert.ok(got.has(f), r.name + ': missing ' + f.name);
  }
});

test('indigoAt/rubyAt agree with scripts/route.py for 300 voyages', () => {
  const { OF } = load();
  const { voyages } = JSON.parse(fs.readFileSync(path.join(__dirname, 'fixtures/schedule-300.json'), 'utf8'));
  assert.equal(voyages.length, 300);
  for (const [ms, indigo, ruby] of voyages) {
    assert.equal(OF.indigoAt(ms).label, indigo, 'indigo at ' + ms);
    assert.equal(OF.rubyAt(ms).label, ruby, 'ruby at ' + ms);
  }
});
