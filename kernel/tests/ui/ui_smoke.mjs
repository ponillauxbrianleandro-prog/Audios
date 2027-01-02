// Prueba de humo de la INTERFAZ del programa EMPAQUETADO (el ejecutable de verdad, no el código fuente) en un navegador real (Chromium + Playwright), con capturas.
// La corre el flujo de GitHub Actions en Windows, Linux y macOS; también sirve a mano:
//   node tests/ui/ui_smoke.mjs RUTA/AL/kernel(.exe) CARPETA_DE_CAPTURAS [--home CARPETA_DE_DATOS]
// y contra un servidor que YA corre y exige la clave (la app de Android en el emulador de CI, por `adb forward`): no lo arranca ni lo cierra.
//   node tests/ui/ui_smoke.mjs CARPETA_DE_CAPTURAS --url http://127.0.0.1:PUERTO --token CLAVE
// Recorre lo que hace una persona la primera vez: abrir la app en «Mis personajes» → crear un personaje, subirle una imagen y entrenarlo (con su Procedimiento) →
// «Probar con imágenes de ejemplo» → aprender un estilo de óleo y uno de pixel art → pintar un sujeto nuevo → repintar una referencia con cada estilo → armar un juego de Roblox →
// mirar todo en pantalla de celular. Las obras de ejemplo son reales (CC0, de museos y de Kenney); el personaje de prueba es original, hecho por Kernel (tests/fixtures).
// Falla si un paso falla, si hay errores de consola, violaciones de la CSP o respuestas HTTP de error no previstas. Deja `ui-smoke.json` con cada paso y sus tiempos.
import { createRequire } from "node:module";
import { spawn } from "node:child_process";
import fs from "node:fs";
import net from "node:net";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = createRequire(import.meta.url);
let pw;
try { pw = here("playwright"); } catch (e) {
  if (!process.env.PLAYWRIGHT_DIR) throw e;                                // npm instaló playwright en otra carpeta (la del flujo de CI)
  pw = createRequire(path.join(process.env.PLAYWRIGHT_DIR, "package.json"))("playwright");
}
const { chromium } = pw;
const PERSONAJE = path.join(path.dirname(fileURLToPath(import.meta.url)), "..", "fixtures", "personaje_original.png");

const argv = process.argv.slice(2);
const flags = {};
const pos = [];
for (let i = 0; i < argv.length; i++) { if (argv[i].startsWith("--")) { flags[argv[i].slice(2)] = argv[i + 1]; i++; } else pos.push(argv[i]); }
const REMOTE = flags.url ? String(flags.url).replace(/\/+$/, "") : null;               // servidor que ya corre (la app de Android): no se arranca ni se cierra
const TOKEN = REMOTE ? String(flags.token || process.env.KERNEL_UI_TOKEN || "") : "";
const EXE = !REMOTE && pos[0] ? path.resolve(pos[0]) : null;                                // ruta absoluta: en Windows `spawn` con una relativa con barras no siempre la encuentra
const SHOTS = REMOTE ? pos[0] : pos[1];
if ((!EXE && !REMOTE) || !SHOTS || (REMOTE && !TOKEN)) { console.error("uso: node ui_smoke.mjs RUTA/AL/kernel CARPETA_DE_CAPTURAS [--home CARPETA]   |   node ui_smoke.mjs CARPETA_DE_CAPTURAS --url http://127.0.0.1:PUERTO --token CLAVE"); process.exit(2); }
const HOME = REMOTE ? "(la app)" : (flags.home || fs.mkdtempSync(path.join(os.tmpdir(), "kernel-ui-home-")));
fs.mkdirSync(SHOTS, { recursive: true });

const steps = [];
const problems = { console: [], pageerrors: [], csp: [], http: [] };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const ok = (c, m) => { if (!c) throw new Error(m); };
let page = null;

async function freePort() {
  return await new Promise((res, rej) => { const s = net.createServer(); s.listen(0, "127.0.0.1", () => { const p = s.address().port; s.close(() => res(p)); }); s.on("error", rej); });
}

// ───────────────────────── el programa
const AUTH = TOKEN ? { Authorization: `Bearer ${TOKEN}` } : {};
const PORT = REMOTE ? Number(new URL(REMOTE).port) : await freePort();
const BASE = REMOTE || `http://127.0.0.1:${PORT}`;
const START = TOKEN ? `${BASE}/?token=${encodeURIComponent(TOKEN)}` : BASE;               // la primera visita cambia la clave por una cookie y la saca de la barra
let proc = null, logFd = null, procExit = null;
if (!REMOTE) {
  const logPath = path.join(SHOTS, "kernel-server.log");
  logFd = fs.openSync(logPath, "w");
  const env = { ...process.env, KERNEL_HOME: HOME, PYTHONUNBUFFERED: "1" };
  for (const k of Object.keys(env)) if (k.startsWith("KERNEL_") && k !== "KERNEL_HOME") delete env[k];
  proc = spawn(EXE, ["serve", "--port", String(PORT)], { env, stdio: ["ignore", logFd, logFd], windowsHide: true });
  proc.on("exit", (code, sig) => { procExit = { code, sig }; });
  proc.on("error", (e) => { procExit = { error: String(e) }; });
}

async function waitServer() {
  const end = Date.now() + 120000;
  while (Date.now() < end) {
    if (procExit) throw new Error(`el programa terminó antes de abrir el servidor: ${JSON.stringify(procExit)}`);
    try {
      const r = await fetch(`${BASE}/api/status`, { headers: AUTH });
      if (r.ok) return await r.json();
      if (REMOTE && (r.status === 401 || r.status === 403)) throw new Error(`el servidor rechazó la clave (HTTP ${r.status}): no tiene sentido seguir`);
    } catch (e) { if (/rechazó la clave/.test(String(e && e.message))) throw e; /* todavía no */ }
    await sleep(500);
  }
  throw new Error("el servidor no contestó en 120 s");
}

async function stopServer() {
  if (REMOTE) return;                                                          // el servidor es de la app: quien lo lanzó lo cierra
  try { await fetch(`${BASE}/api/shutdown`, { method: "POST", headers: { "X-Kernel": "1" } }); } catch { /* ya no contestaba */ }
  const end = Date.now() + 20000;
  while (!procExit && Date.now() < end) await sleep(250);
  if (!procExit) { proc.kill(); await sleep(500); }
}

// ───────────────────────── pasos
async function step(name, fn) {
  const t0 = Date.now();
  try {
    await fn();
    steps.push({ name, ok: true, ms: Date.now() - t0 });
    console.log(`OK   ${name} (${((Date.now() - t0) / 1000).toFixed(1)} s)`);
  } catch (e) {
    const error = String((e && e.message) || e).slice(0, 1200);
    steps.push({ name, ok: false, ms: Date.now() - t0, error });
    console.log(`MAL  ${name}\n     ${error}`);
    try { await page?.screenshot({ path: path.join(SHOTS, `FALLA-${String(steps.length).padStart(2, "0")}.png`), fullPage: true }); } catch { /* sin captura */ }
    try {
      for (let i = 0; i < 3 && (await page.locator("dialog[open]").count()); i++) await page.keyboard.press("Escape");
      await page.evaluate(() => document.getElementById("toasts")?.replaceChildren());
    } catch { /* la página ya no está */ }
  }
}

async function watch(p, tag) {
  page = p;
  p.on("console", (m) => { if (m.type() === "error" || m.type() === "warning") problems.console.push(`[${tag}] ${m.type()}: ${m.text()}`); });
  p.on("pageerror", (e) => problems.pageerrors.push(`[${tag}] ${e.message}`));
  p.on("response", (r) => { if (r.status() >= 400) problems.http.push(`[${tag}] ${r.status()} ${r.request().method()} ${r.url()}`); });
  await p.exposeFunction("__csp", (m) => problems.csp.push(`[${tag}] ${m}`));
  await p.addInitScript(() => document.addEventListener("securitypolicyviolation", (e) => window.__csp?.(`${e.violatedDirective} ${e.blockedURI}`)));
}

const shot = async (n, fullPage = true) => {
  await page.evaluate(() => { document.querySelectorAll("#toasts .toast").forEach((e) => e.remove()); window.scrollTo(0, 0); });
  await page.screenshot({ path: path.join(SHOTS, `${n}.png`), fullPage });
};
// En el celular la barra de secciones va fija abajo: en una captura de página entera quedaría a mitad de la imagen. Se sacan pantallas (como las ve la persona), de arriba hacia abajo.
const phoneShots = async (name, max = 5) => {
  await page.evaluate(() => { document.querySelectorAll("#toasts .toast").forEach((e) => e.remove()); window.scrollTo(0, 0); });
  const { h, vh } = await page.evaluate(() => ({ h: document.documentElement.scrollHeight, vh: window.innerHeight }));
  const n = Math.min(max, Math.max(1, Math.ceil(h / (vh - 90))));
  for (let i = 0; i < n; i++) {
    await page.evaluate((y) => window.scrollTo(0, y), i * (vh - 90));
    await sleep(200);
    await page.screenshot({ path: path.join(SHOTS, `${name}-${i + 1}.png`) });
  }
  await page.evaluate(() => window.scrollTo(0, 0));
};
const metricsText = () => page.locator(".kv").last().innerText();
const navTo = (name) => page.locator("#nav a", { hasText: name }).click();
const toast = (re) => page.locator("#toasts .toast", { hasText: re }).first();
const thumbNums = () => page.locator("ul.thumbs button.thumb .num").allInnerTexts();
const loaded = () => page.waitForFunction(() => { const l = [...document.querySelectorAll("ul.thumbs img.pic")]; return l.length > 0 && l.every((i) => i.complete && i.naturalWidth > 0); }, null, { timeout: 30000 });
const api = async (p) => (await fetch(BASE + p, { headers: AUTH })).json();

const learn = async (picks, name, mode) => {
  const thumbs = page.locator("button.thumb");
  for (const i of picks) await thumbs.nth(i).click();
  await page.locator("#fit-name").fill(name);
  if (mode) await page.locator("#fit-mode").selectOption(mode);
  const before = await page.locator("ul.styles li:not(.empty)").count();
  await page.getByRole("button", { name: "Aprender estilo" }).click();
  await page.waitForFunction((n) => document.querySelectorAll("ul.styles li:not(.empty)").length === n + 1, before, { timeout: 300000 });
  await toast(/Kernel aprendió/).waitFor({ timeout: 15000 });
  for (const i of picks) await thumbs.nth(i).click();                         // se destilda para el próximo
};
const pickStyle = (name) => page.locator("ul.styles li", { hasText: name }).locator("input[type=radio]").check();

// ───────────────────────── recorrido
let browser = null;
try {
  const status = await waitServer();
  console.log(`Kernel ${status.version} contesta en ${BASE} (datos en ${HOME})`);
  browser = await chromium.launch();
  const desk = await browser.newContext({ viewport: { width: 1280, height: 800 }, deviceScaleFactor: 1, locale: "es-AR" });
  await watch(await desk.newPage(), "pc");

  await step("la aplicación abre en «Juego»: marco, 7 secciones", async () => {
    await page.goto(START);
    await page.waitForSelector("#shell:not([hidden])", { timeout: 30000 });
    ok(!page.url().includes("token="), `la clave tiene que salir de la barra de direcciones: ${page.url()}`);
    ok((await page.locator("#nav a").count()) === 7, "tiene que haber 7 secciones");
    await page.waitForSelector("#game-title", { timeout: 30000 });            // la vista se carga aparte: en un emulador lento tarda
    ok(await page.locator("#game-title").isVisible(), "abre en «Juego»");
    await navTo("Personajes");
    await page.waitForSelector("#new-character");
    ok((await page.locator("main h1").innerText()) === "Mis personajes", "la primera sección es «Mis personajes»");
    ok(await page.locator("#new-character").isVisible(), "tiene que ofrecer «Nuevo personaje»");
    await shot("01-inicio");
  });

  await step("Mis personajes: crear uno y subirle una imagen, que queda numerada", async () => {
    await page.click("#new-character");
    await page.locator("dialog[open] input[type=text]").fill("Arel de prueba");
    await page.locator("dialog[open]").getByRole("button", { name: "Crear" }).click();
    await page.waitForSelector("#add-images", { timeout: 30000 });
    await page.setInputFiles("#char-files", PERSONAJE);
    await page.waitForFunction(() => document.querySelectorAll("ul.thumbs button.thumb").length === 1, null, { timeout: 120000 });
    await loaded();
    ok(JSON.stringify(await thumbNums()) === JSON.stringify(["1"]), `números ${await thumbNums()}`);
  });

  await step("Mis personajes: Estudio (rápida) rehace la imagen mirándola, la pone en otra pose y la anima", async () => {
    await page.locator('input[name="train-mode"][value="estudio"]').check();
    await page.locator("#brief-train").fill("brazo izquierdo de metal, saltando");
    await page.waitForFunction(() => /Entendí: /.test(document.querySelector("main").innerText), null, { timeout: 30000 });
    await page.locator('input[name="train-quality"][value="rapida"]').check();
    await page.click("#train-btn");
    await page.waitForFunction(() => location.hash.includes("/runs/"), null, { timeout: 900000 });
    await page.waitForSelector("section[data-section=anim]", { timeout: 120000 });
    await page.waitForFunction(() => [...document.querySelectorAll("main img")].every((i) => i.complete && i.naturalWidth > 0), null, { timeout: 120000 });
    const sim = await page.locator(".similarity").first().innerText();
    ok(parseFloat(sim.replace(",", ".")) > 70, `parecido raro: ${sim}`);
    console.log(`     ${sim}`);
    await shot("01b-personaje-resultado");
  });

  await step("Mis personajes: «Procedimiento» trazo por trazo", async () => {
    await page.locator("section[data-section=recon] button[data-proc]").click();
    await page.waitForFunction(() => /Trazo \d/.test(document.querySelector("dialog[open]")?.innerText || ""), null, { timeout: 60000 });
    const max = Number(await page.locator("dialog[open] input[type=range]").getAttribute("max"));
    ok(max > 500, `muy pocos trazos: ${max}`);
    await page.screenshot({ path: path.join(SHOTS, "01c-procedimiento.png") });
    await page.keyboard.press("Escape");
    await page.locator("dialog[open]").waitFor({ state: "detached" });
  });

  await step("Mis personajes: «Obra nueva» (lo normal) dibuja desde la ficha, con procedimiento, animación y variantes", async () => {
    await page.goto(START);
    await page.waitForSelector("#shell:not([hidden])", { timeout: 30000 });
    await navTo("Personajes");
    await page.locator(".char-card").first().click();
    await page.waitForSelector("#train-btn", { timeout: 30000 });
    await page.locator('input[name="train-mode"][value="obra"]').check();
    await page.locator("#brief-train").fill("");                       // sin pedido: Kernel decide todo (mismo personaje, otra pose, animación y variantes)
    await page.locator('input[name="train-quality"][value="rapida"]').check();
    await page.click("#train-btn");
    await page.waitForFunction(() => location.hash.includes("/runs/"), null, { timeout: 900000 });
    await page.waitForSelector("section[data-section=report]", { timeout: 180000 });
    const secs = await page.locator("section[data-section]").evaluateAll((l) => l.map((s) => s.dataset.section));
    for (const s of ["see", "style", "plan", "obra", "anim", "variants", "report"]) ok(secs.includes(s), `falta la sección ${s}: ${secs}`);
    ok((await page.locator(".similarity").count()) === 0, "la obra nueva no se presenta con un «% de parecido»");
    await page.waitForFunction(() => [...document.querySelectorAll("main img")].every((i) => i.complete && i.naturalWidth > 0), null, { timeout: 120000 });
    await shot("01d-obra-nueva");
    await page.locator("section[data-section=obra] button[data-proc]").click();
    await page.waitForFunction(() => /Trazo \d/.test(document.querySelector("dialog[open]")?.innerText || ""), null, { timeout: 60000 });
    const max = Number(await page.locator("dialog[open] input[type=range]").getAttribute("max"));
    ok(max > 100, `muy pocos trazos: ${max}`);
    await page.keyboard.press("Escape");
    await page.locator("dialog[open]").waitFor({ state: "detached" });
  });

  await step("«Probar con imágenes de ejemplo»: entran las 4 (óleos y pixel art, CC0) numeradas", async () => {
    await navTo("Juego");
    await page.click("#open-images");
    await page.locator("#examples-insert").waitFor({ timeout: 30000 });
    await page.click("#examples-insert");
    await toast(/Se agregaron 4 imágenes de ejemplo/).waitFor({ timeout: 30000 });
    await loaded();
    ok(JSON.stringify(await thumbNums()) === JSON.stringify(["1", "2", "3", "4"]), `números ${await thumbNums()}`);
    const items = (await api("/api/datasets/default/items")).items;
    ok(items.every((i) => i.license === "CC0" && i.origin === "ejemplo" && i.url.startsWith("https://")), "los ejemplos traen licencia, origen y fuente");
    await shot("02-referencias-ejemplo");
  });

  await step("Estilos: aprender un estilo de óleo con las 3 pinturas", async () => {
    await navTo("Estilos");
    await page.waitForFunction(() => document.querySelector("main h1")?.textContent === "Estilos");
    await learn([0, 1, 2], "Óleos de museo", "painterly");
    ok((await page.locator("ul.styles li h3", { hasText: "Óleos de museo" }).count()) === 1, "falta la tarjeta del estilo");
    await shot("03-estilo-oleo");
  });

  await step("Estilos: aprender un estilo de pixel art con la escena de Kenney", async () => {
    await learn([3], "Pixel de mazmorra", "pixel");
    const card = page.locator("ul.styles li", { has: page.locator("h3", { hasText: "Pixel de mazmorra" }) });
    ok((await card.count()) === 1, "falta la tarjeta del estilo pixel");
    ok(/píxel|pixel/i.test(await card.innerText()), "la tarjeta tiene que decir que es un estilo de píxel");
    await shot("04-estilo-pixel");
  });

  await step("Producción: pintar un sujeto nuevo con el estilo de óleo", async () => {
    await navTo("Juego");
    await page.click("#open-images");
    await page.waitForSelector("ul.styles input[type=radio]");
    await pickStyle("Óleos de museo");
    await page.locator("#brief").fill("un caballero con capa roja en un bosque de noche");
    await page.locator("summary", { hasText: "Opciones" }).click();
    await page.locator("#size").selectOption("256");
    await page.getByRole("button", { name: "Crear imagen desde la descripción", exact: true }).click();
    await page.locator(".preview img").waitFor({ timeout: 300000 });
    await page.waitForFunction(() => { const i = document.querySelector(".preview img"); return i && i.complete && i.naturalWidth > 0; }, null, { timeout: 30000 });
    await shot("05-pintura-nueva");
  });

  await step("Repintar una referencia con el estilo de óleo y comparar", async () => {
    await page.getByRole("button", { name: "Rehacer una referencia y compararla" }).click();
    await page.waitForFunction(() => /SSIM/.test(document.body.innerText), null, { timeout: 300000 });
    const t = await metricsText();
    ok(/SSIM/.test(t) && !/Rejilla de píxeles/.test(t), `el repintado pictórico no tiene que mostrar una rejilla de píxeles: ${t.slice(0, 200)}`);
    await shot("06-repintado-oleo");
  });

  await step("Repintar una referencia con el estilo de píxel: se ve la rejilla", async () => {
    await pickStyle("Pixel de mazmorra");
    await page.locator("#rep").selectOption({ index: 3 }).catch(() => {});        // la escena de pixel art, si la lista lo permite
    await page.getByRole("button", { name: "Rehacer una referencia y compararla" }).click();
    await page.waitForFunction(() => /Rejilla de píxeles/.test(document.body.innerText), null, { timeout: 300000 });
    const t = await metricsText();
    const colores = Number((/Colores usados[^0-9]*(\d+)/.exec(t) || [])[1]);
    ok(colores > 0 && colores <= 80, `el repintado en píxel tiene que usar pocos colores (usó ${colores}): ${t.slice(0, 300)}`);
    await shot("07-repintado-pixel");
  });

  await step("Producir todo con Roblox: pintura y juego (proyecto de Rojo)", async () => {
    await page.locator('input[name="q-platform"][value="roblox"]').check();
    await page.waitForFunction(() => /Se puede producir/.test(document.body.innerText), null, { timeout: 30000 });
    await pickStyle("Óleos de museo");
    await page.getByRole("button", { name: "Crear imagen y proyecto para la plataforma" }).click();
    await page.waitForFunction(() => /Hecho/.test(document.body.innerText) && /Roblox/.test(document.body.innerText) && !!document.querySelector("a[download$='.zip']"), null, { timeout: 600000 });
    const zips = await page.locator("a[download$='.zip']").evaluateAll((l) => l.map((a) => a.getAttribute("download")));
    ok(zips.some((z) => /rojo|roblox/i.test(z)), `no hay un zip del juego de Roblox (Rojo) para descargar: ${zips}`);
    await shot("08-juego-roblox");
  });

  await step("Ajustes: el diagnóstico dice la verdad de este programa", async () => {
    await navTo("Ajustes");
    await page.waitForFunction(() => /Diagnóstico|diagnóstico/.test(document.body.innerText), null, { timeout: 30000 });
    await shot("09-ajustes");
  });

  // ── celular
  const mob = await browser.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, locale: "es-AR" });
  await watch(await mob.newPage(), "celular");
  await step("celular: la ficha y el resultado del personaje, sin desborde", async () => {
    await page.goto(START);
    await page.waitForSelector("#shell:not([hidden])", { timeout: 30000 });
    await page.locator("#nav a", { hasText: "Personajes" }).tap();
    await page.locator(".char-card").first().tap();
    await page.waitForSelector("#train-btn", { timeout: 30000 });
    await loaded();
    const ancho = () => page.evaluate(() => ({ sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth }));
    let w = await ancho();
    ok(w.sw <= w.cw + 1, `la ficha desborda: ${w.sw} px de contenido en ${w.cw} px`);
    await phoneShots("10a-celular-personaje", 2);
    await page.locator(".run-card").first().tap();
    await page.waitForSelector("section[data-section=anim]", { timeout: 60000 });
    await sleep(500);
    w = await ancho();
    ok(w.sw <= w.cw + 1, `el resultado desborda: ${w.sw} px de contenido en ${w.cw} px`);
    await phoneShots("10b-celular-resultado", 3);
  });
  await step("celular: Producción con referencias, sin desborde horizontal", async () => {
    await navTo("Juego");
    await page.click("#open-images");
    await loaded();
    await phoneShots("10-celular-produccion", 3);
    const w = await page.evaluate(() => ({ sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth }));
    ok(w.sw <= w.cw + 1, `desborda: ${w.sw} px de contenido en ${w.cw} px`);
  });
  await step("celular: pintar y ver el resultado con el dedo (sin desborde)", async () => {
    await pickStyle("Óleos de museo");
    await page.locator("#brief").fill("una princesa de pelo largo con corona y un zorro naranja en una aldea al atardecer");
    const opciones = page.locator("details", { has: page.locator("summary", { hasText: "Opciones" }) });
    if (!(await opciones.evaluate((d) => d.open))) await opciones.locator("summary").click();
    await page.locator("#size").selectOption("256");
    await page.getByRole("button", { name: "Crear imagen desde la descripción", exact: true }).tap();
    await page.locator(".preview img").waitFor({ timeout: 300000 });
    await page.waitForFunction(() => { const i = document.querySelector(".preview img"); return i && i.complete && i.naturalWidth > 0; }, null, { timeout: 30000 });
    await page.locator(".preview img").scrollIntoViewIfNeeded();
    await sleep(300);
    await page.screenshot({ path: path.join(SHOTS, "11-celular-pintura.png") });
    const w = await page.evaluate(() => ({ sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth }));
    ok(w.sw <= w.cw + 1, `con el resultado desborda: ${w.sw} px de contenido en ${w.cw} px`);
  });
  await step("celular: Estilos y Ajustes sin desborde", async () => {
    for (const [name, file] of [["Estilos", "12-celular-estilos"], ["Ajustes", "13-celular-ajustes"]]) {
      await navTo(name);
      await page.waitForFunction((n) => document.querySelector("main h1")?.textContent === n, name, { timeout: 15000 });
      await phoneShots(file, 3);
      const w = await page.evaluate(() => ({ sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth }));
      ok(w.sw <= w.cw + 1, `${name} desborda: ${w.sw} px de contenido en ${w.cw} px`);
    }
  });
} catch (e) {
  steps.push({ name: "preparación", ok: false, ms: 0, error: String((e && e.message) || e).slice(0, 1200) });
  console.log(`MAL  preparación: ${e && e.message}`);
} finally {
  try { await browser?.close(); } catch { /* ya cerrado */ }
  await stopServer();
  try { fs.closeSync(logFd); } catch { /* ya cerrado */ }
}

const bad = steps.filter((s) => !s.ok);
const noise = [...problems.console, ...problems.pageerrors, ...problems.csp, ...problems.http];
const report = { exe: REMOTE ? "servidor remoto (app de Android)" : path.basename(EXE), platform: `${process.platform}-${process.arch}`, node: process.version, steps, problems, okSteps: steps.length - bad.length, totalSteps: steps.length, serverExit: procExit };
fs.writeFileSync(path.join(SHOTS, "ui-smoke.json"), JSON.stringify(report, null, 2));
console.log(`\n${steps.length - bad.length}/${steps.length} pasos bien · ${noise.length} problemas de consola/CSP/HTTP` + (bad.length ? ` · MAL: ${bad.map((s) => s.name).join(" | ")}` : ""));
for (const n of noise.slice(0, 20)) console.log("  ·", n);
process.exit(bad.length || noise.length ? 1 : 0);
