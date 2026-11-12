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
