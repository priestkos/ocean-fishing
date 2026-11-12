// Run with: node --test tests/ocean.test.js (no browser, no dependencies).
// Runs the real website/assets/ocean.js against a do-nothing DOM/canvas stub and a
// manual requestAnimationFrame queue, to count how many draw loops are alive.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const src = fs.readFileSync(path.resolve(__dirname, '../website/assets/ocean.js'), 'utf8');

test('tab hide/show keeps a single animation loop (OF-2)', () => {
  // any: absorbs every canvas/DOM call; coerces to 1 so the geometry math stays finite
  const any = new Proxy(function () {}, {
    get: (t, k) => (k === Symbol.toPrimitive ? () => 1 : k === 'length' ? 0 : any),
    apply: () => any, construct: () => any, set: () => true
  });
  const queue = [];
  let onVisibility;
  const document = {
    hidden: false, documentElement: any, body: any,
    createElement: () => any, getElementById: () => any, querySelector: () => any, querySelectorAll: () => [],
    addEventListener(type, h) { if (type === 'visibilitychange') onVisibility = h; }
  };
  const matchMedia = () => ({ matches: false });
  const window = { innerWidth: 800, innerHeight: 600, devicePixelRatio: 1, scrollY: 0, addEventListener() {}, matchMedia };
  vm.runInContext(src, vm.createContext({
    window, document, matchMedia, Math, innerWidth: 800, innerHeight: 600, scrollY: 0, pageYOffset: 0,
    addEventListener() {}, requestAnimationFrame: f => queue.push(f), cancelAnimationFrame() {}
  }), { filename: 'ocean.js' });
  const runFrames = () => queue.splice(0).forEach(f => f(16));

  runFrames();
  assert.equal(queue.length, 1);
  // Browsers suspend (not drop) a hidden tab's pending rAF, so it is still queued on show.
  for (let i = 0; i < 3; i++) {
    document.hidden = true; onVisibility();
    document.hidden = false; onVisibility();
  }
  runFrames();
  assert.equal(queue.length, 1, 'each tab switch added another draw loop');
});
