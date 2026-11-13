// Minimal CDP driver for an already-running headless Chrome (port 9222). Real DOM, real layout.
//   node scripts/cdp.js eval <url> <js-expression-file>   prints the expression's JSON result
//   node scripts/cdp.js shot <url> <out.png> [full]       saves a screenshot (full = whole page)
const fs = require('fs');
const BASE = 'http://127.0.0.1:9222';

// Opens url in a new tab at 1280x900, waits for load plus `settleMs`, runs `act(send)`, closes the tab.
async function withPage(url, settleMs, act) {
  const r = await fetch(BASE + '/json/new?' + encodeURIComponent(url), { method: 'PUT' });
  const tab = await r.json();
  const ws = new WebSocket(tab.webSocketDebuggerUrl);
  let id = 0; const pending = new Map();
  const send = (method, params = {}) => new Promise((res, rej) => {
    const mid = ++id; pending.set(mid, { res, rej });
    ws.send(JSON.stringify({ id: mid, method, params }));
  });
  let loaded = false;
  await new Promise((resolve) => {
    ws.onopen = resolve;
    ws.onmessage = (ev) => {
      const msg = JSON.parse(ev.data);
      if (msg.id && pending.has(msg.id)) {
        const p = pending.get(msg.id); pending.delete(msg.id);
        msg.error ? p.rej(new Error(JSON.stringify(msg.error))) : p.res(msg.result);
      } else if (msg.method === 'Page.loadEventFired') { loaded = true; }
    };
  });
  await send('Page.enable');
  await send('Runtime.enable');
  await send('Emulation.setDeviceMetricsOverride', { width: 1280, height: 900, deviceScaleFactor: 1, mobile: false });
  // re-navigate so we catch the load event deterministically
  await send('Page.navigate', { url });
  const t0 = Date.now();
  while (!loaded && Date.now() - t0 < 15000) await new Promise(r => setTimeout(r, 100));
  await new Promise(r => setTimeout(r, settleMs));
  await act(send);
  await fetch(BASE + '/json/close/' + tab.id);
  ws.close();
}

const commands = {
  // 'eval' is only the subcommand name: the expression runs inside the page, through CDP Runtime.evaluate.
  async eval(url, exprFile) {
    const expr = fs.readFileSync(exprFile, 'utf8');
    await withPage(url, 1500, async (send) => {
      const out = await send('Runtime.evaluate', { expression: expr, returnByValue: true, awaitPromise: true });
      if (out.exceptionDetails) {
        console.log('PAGE ERROR: ' + (out.exceptionDetails.exception?.description || out.exceptionDetails.text));
      } else {
        console.log(typeof out.result.value === 'string' ? out.result.value : JSON.stringify(out.result.value, null, 1));
      }
    });
  },
  async shot(url, out, mode) {
    await withPage(url, 2200, async (send) => {
      const shot = await send('Page.captureScreenshot', { format: 'png', captureBeyondViewport: mode === 'full', fromSurface: true });
      fs.writeFileSync(out, Buffer.from(shot.data, 'base64'));
      console.log('saved ' + out + ' (' + Math.round(fs.statSync(out).size / 1024) + ' KB)');
    });
  },
};

const [cmd, ...args] = process.argv.slice(2);
if (!commands[cmd]) {
  console.error('usage: node scripts/cdp.js eval <url> <js-expression-file> | shot <url> <out.png> [full]');
  process.exit(2);
}
commands[cmd](...args).then(() => process.exit(0), (e) => { console.error('DRIVER ERROR ' + e.message); process.exit(1); });
