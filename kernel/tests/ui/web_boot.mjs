// Abre la exportación Web de un juego de Kernel (Godot) en Chromium (WebGL por software) y comprueba que ARRANCA de verdad:
// el menú aparece (el juego imprime KGAME_READY), «Jugar» empieza el nivel 1 (KGAME_LEVEL), dibuja y responde al teclado, sin errores de consola.
//   node tests/ui/web_boot.mjs <url> <prefijo-de-capturas> [timeoutMs] [ancho] [alto]
// Imprime «RESULT:{json}». La lanza tests/web_boot.py (que sirve la carpeta de la compilación); también sirve a mano.
import { createRequire } from "node:module";
const require = createRequire(import.meta.url);
const { chromium } = require("playwright");

const [URL_, PREFIX] = process.argv.slice(2, 4);
const TIMEOUT = parseInt(process.argv[4] || "120000", 10);
const W = parseInt(process.argv[5] || "960", 10);
const H = parseInt(process.argv[6] || "540", 10);

const res = { ready_ms: null, level_ms: null, canvas: false, errors: [], warnings: 0 };
const browser = await chromium.launch({ args: ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist", "--no-sandbox"] });
try {
  const page = await browser.newPage({ viewport: { width: W, height: H } });
  const t0 = Date.now();
  page.on("console", (m) => {
    const t = m.text();
    if (/KGAME_READY/.test(t) && res.ready_ms === null) res.ready_ms = Date.now() - t0;
    if (/KGAME_LEVEL/.test(t) && res.level_ms === null) res.level_ms = Date.now() - t0;
    if (m.type() === "error") res.errors.push(t.slice(0, 300));
    else if (m.type() === "warning") res.warnings++;
  });
  page.on("pageerror", (e) => res.errors.push("PAGEERROR " + String(e.message).slice(0, 300)));
  page.on("requestfailed", (r) => res.errors.push("REQUESTFAILED " + r.url().slice(0, 200)));
  const wait = async (cond) => { while (!cond() && Date.now() - t0 < TIMEOUT) await page.waitForTimeout(250); };

  await page.goto(URL_, { waitUntil: "load" });
  await wait(() => res.ready_ms !== null);
  if (res.ready_ms !== null) {
    await page.waitForTimeout(600);
    await page.evaluate(() => document.querySelector("canvas").focus());       // el teclado va al lienzo; sin tocar el mouse: un clic en un lugar vacío le saca el foco al botón
    await page.keyboard.press("Enter", { delay: 80 });                          // el menú deja el foco en «Jugar» (si no lo dejara, esto no haría nada y la prueba lo diría)
    await wait(() => res.level_ms !== null);
  }
  res.canvas = await page.evaluate(() => !!document.querySelector("canvas") && typeof Engine === "function");
  if (res.level_ms !== null) {
    await page.waitForTimeout(1500);
    await page.screenshot({ path: PREFIX + "_inicio.png" });
    await page.keyboard.down("ArrowRight"); await page.keyboard.down("ArrowUp");
    await page.waitForTimeout(2500);
    await page.keyboard.press("Space");
    await page.waitForTimeout(1200);
    await page.keyboard.up("ArrowRight"); await page.keyboard.up("ArrowUp");
    await page.screenshot({ path: PREFIX + "_despues.png" });
  } else {
    await page.screenshot({ path: PREFIX + "_inicio.png" });
  }
} catch (e) {
  res.errors.push("SCRIPT " + String(e.message).slice(0, 300));
} finally {
  await browser.close();
}
console.log("RESULT:" + JSON.stringify(res));
process.exit(res.ready_ms !== null && res.level_ms !== null ? 0 : 2);
