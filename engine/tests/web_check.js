// Carga una exportación Web de Godot en Chromium headless (WebGL por software) y guarda una captura.
// Uso: node web_check.js <url> <out.png> [esperaMs]
const { chromium } = require('playwright');
(async () => {
  const [url, out, waitMs] = [process.argv[2], process.argv[3], parseInt(process.argv[4] || '9000')];
  const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--no-sandbox'] });
  const page = await browser.newPage({ viewport: { width: 640, height: 360 } });
  const logs = [];
  page.on('console', m => logs.push(m.text()));
  page.on('pageerror', e => logs.push('PAGEERROR ' + e.message));
  await page.goto(url, { waitUntil: 'load' });
  await page.waitForTimeout(waitMs);
  await page.screenshot({ path: out });
  const info = await page.evaluate(() => ({ canvas: !!document.querySelector('canvas'), engine: typeof Engine }));
  console.log(JSON.stringify({ info, logs: logs.slice(-8) }));
  await browser.close();
})().catch(e => { console.error('ERR', e.message); process.exit(1); });
