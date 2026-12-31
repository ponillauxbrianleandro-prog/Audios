// Recorrido de una persona con referencias REALES de internet, contra el programa EMPAQUETADO (el ejecutable), en un navegador real (Chromium + Playwright), con capturas.
// NO es parte del flujo de CI (sale a internet y depende de que los museos contesten); se corre a mano:
//   node tests/ui/ui_real_refs.mjs RUTA/AL/kernel CARPETA_DE_CAPTURAS [--home CARPETA_DE_DATOS] [--solo-juegos | --solo REGEX_DEL_NOMBRE_DEL_PASO]
// Camino: Investigación (Museo de Cleveland + Instituto de Arte de Chicago, obras de dominio público) → la dirección de cada obra se pega en «Agregar desde un enlace» (así llegan los píxeles reales
// como referencias numeradas) → pixel art de Wikimedia Commons por enlace → estilo pictórico y estilo de píxel → pintar un sujeto nuevo → repintar una referencia → juegos (Godot 2D, 3D, híbrido y Roblox).
// Nada sintético: si una fuente no contesta, el paso falla y lo dice (no se reemplaza por una imagen de relleno).
import { createRequire } from "node:module";
import { spawn } from "node:child_process";
import fs from "node:fs";
import net from "node:net";
import os from "node:os";
import path from "node:path";

const here = createRequire(import.meta.url);
let pw;
try { pw = here("playwright"); } catch (e) {
  if (!process.env.PLAYWRIGHT_DIR) throw e;
  pw = createRequire(path.join(process.env.PLAYWRIGHT_DIR, "package.json"))("playwright");
}
const { chromium } = pw;

const args = process.argv.slice(2);
const EXE = args[0] ? path.resolve(args[0]) : args[0];
const SHOTS = args[1];
if (!EXE || !SHOTS) { console.error("uso: node ui_real_refs.mjs RUTA/AL/kernel CARPETA_DE_CAPTURAS [--home CARPETA]"); process.exit(2); }
const homeArg = args.indexOf("--home");
const HOME = homeArg >= 0 ? args[homeArg + 1] : fs.mkdtempSync(path.join(os.tmpdir(), "kernel-real-home-"));
fs.mkdirSync(SHOTS, { recursive: true });

const SOLO_JUEGOS = args.includes("--solo-juegos");                         // repite solo juegos y celular sobre los datos de --home (ya con referencias y estilos)
const soloArg = args.indexOf("--solo");                                    // --solo REGEX: corre solo los pasos cuyo nombre coincide (el primero, que abre la página, corre siempre)
const SOLO = soloArg >= 0 ? new RegExp(args[soloArg + 1]) : (SOLO_JUEGOS ? /^(Juego|Celular)/ : null);
const steps = [];
const problems = { console: [], pageerrors: [], csp: [], http: [] };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const ok = (c, m) => { if (!c) throw new Error(m); };
let page = null;
const facts = {};                                                         // lo que se midió, para el informe

async function freePort() {
  return await new Promise((res, rej) => { const s = net.createServer(); s.listen(0, "127.0.0.1", () => { const p = s.address().port; s.close(() => res(p)); }); s.on("error", rej); });
}

const PORT = await freePort();
const BASE = `http://127.0.0.1:${PORT}`;
const logFd = fs.openSync(path.join(SHOTS, "kernel-server.log"), "w");
const env = { ...process.env, KERNEL_HOME: HOME, PYTHONUNBUFFERED: "1" };
for (const k of Object.keys(env)) if (k.startsWith("KERNEL_") && k !== "KERNEL_HOME") delete env[k];
const proc = spawn(EXE, ["serve", "--port", String(PORT)], { env, stdio: ["ignore", logFd, logFd], windowsHide: true });
let procExit = null;
proc.on("exit", (code, sig) => { procExit = { code, sig }; });
proc.on("error", (e) => { procExit = { error: String(e) }; });

async function waitServer() {
  const end = Date.now() + 120000;
  while (Date.now() < end) {
    if (procExit) throw new Error(`el programa terminó antes de abrir el servidor: ${JSON.stringify(procExit)}`);
    try { const r = await fetch(`${BASE}/api/status`); if (r.ok) return await r.json(); } catch { /* todavía no */ }
    await sleep(500);
  }
  throw new Error("el servidor no contestó en 120 s");
}
async function stopServer() {
  try { await fetch(`${BASE}/api/shutdown`, { method: "POST", headers: { "X-Kernel": "1" } }); } catch { /* ya no contestaba */ }
  const end = Date.now() + 20000;
  while (!procExit && Date.now() < end) await sleep(250);
  if (!procExit) { proc.kill(); await sleep(500); }
}

async function step(name, fn) {
  if (SOLO && !/^abre vac/.test(name) && !SOLO.test(name)) return;
  const t0 = Date.now();
  try {
    await fn();
    steps.push({ name, ok: true, ms: Date.now() - t0 });
    console.log(`OK   ${name} (${((Date.now() - t0) / 1000).toFixed(1)} s)`);
  } catch (e) {
    const error = String((e && e.message) || e).slice(0, 1500);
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
const navTo = async (name) => { await page.locator("#nav a", { hasText: name }).click(); await page.waitForFunction((n) => document.querySelector("main h1")?.textContent === n, name, { timeout: 15000 }); };
const toast = (re) => page.locator("#toasts .toast", { hasText: re }).first();
const api = async (p) => (await fetch(BASE + p)).json();
const loaded = () => page.waitForFunction(() => { const l = [...document.querySelectorAll("ul.thumbs img.pic")]; return l.length > 0 && l.every((i) => i.complete && i.naturalWidth > 0); }, null, { timeout: 60000 });
const items = async () => (await api("/api/datasets/default/items")).items;
const pickStyle = (name) => page.locator("ul.styles li", { hasText: name }).locator("input[type=radio]").check();

// «Buscar y analizar» en una fuente: devuelve las direcciones de origen (la página de la obra) de los resultados sin error.
async function research(query, sources, n) {
  await navTo("Investigación");
  for (const s of ["cleveland", "artic", "openverse", "wikimedia"]) {
    const cb = page.locator(`#src-${s}`);
    if ((await cb.isChecked()) !== sources.includes(s)) await cb.setChecked(sources.includes(s));
  }
  await page.locator("#im-q").fill(query);
  await page.locator("#im-n").fill(String(n));
  await page.getByRole("button", { name: "Buscar y analizar" }).click();
  await page.waitForFunction(() => /Las imágenes se analizan en memoria/.test(document.body.innerText), null, { timeout: 180000 });
  await sleep(600);                                                          // si algo falla al mostrar el resultado, el aviso rojo aparece un instante después
  const malos = await page.locator("#toasts .toast.bad").allInnerTexts();
  ok(malos.length === 0, `la búsqueda mostró un aviso de error: ${malos.join(" | ")}`);
  const cards = page.locator("article.card", { has: page.locator("a[href^='http']") });
  const found = await cards.evaluateAll((l) => l.map((c) => ({
    title: c.querySelector("strong")?.textContent || "", href: c.querySelector("a[href^='http']")?.href || "",
    license: c.querySelector(".chip")?.textContent || "", error: !!c.querySelector(".note.bad"),
  })));
  return found.filter((x) => x.href && !x.error);
}

// «Agregar desde un enlace» en una vista (insert = Producción, select = Entrenamiento): una dirección por vez, espera a que aparezca la imagen nueva.
async function settle(before, label) {
  const end = Date.now() + 120000;
  while (Date.now() < end) {
    if ((await items()).length > before) break;
    if (await page.locator("#toasts .toast.bad").count()) throw new Error(`${label}: ${await page.locator("#toasts .toast.bad").first().innerText()}`);
    await sleep(400);
  }
  ok((await items()).length > before, `${label}: no entró ninguna imagen nueva en 120 s`);
  if (await page.locator("ul.thumbs").count()) {                         // en Investigación no hay lista de referencias a la vista
    await page.waitForFunction(() => !/Bajando/.test(document.querySelector("ul.thumbs")?.innerText || ""), null, { timeout: 60000 });
    await loaded();
  }
}
async function addLink(view, url) {
  const before = (await items()).length;
  await page.locator(`#link-${view}`).fill(url);
  await page.locator(`form.link-row button[type=submit]`).click();
  await settle(before, url);
}

const learn = async (picks, name, mode) => {
  const thumbs = page.locator("button.thumb");
  for (const i of picks) await thumbs.nth(i).click();
  await page.locator("#fit-name").fill(name);
  if (mode) await page.locator("#fit-mode").selectOption(mode);
  const before = await page.locator("ul.styles li:not(.empty)").count();
  await page.getByRole("button", { name: "Aprender estilo" }).click();
  await page.waitForFunction((n) => document.querySelectorAll("ul.styles li:not(.empty)").length === n + 1, before, { timeout: 300000 });
  await toast(/Kernel aprendió/).waitFor({ timeout: 15000 });
  for (const i of picks) await thumbs.nth(i).click();
};

let browser = null;
const PIXEL_PAGES = ["https://opengameart.org/content/platform-pixel-art-assets", "https://opengameart.org/content/pixel-art-tv-sprite-cc0", "https://opengameart.org/content/free-pixel-effects-pack"];   // CC0 (la licencia de cada página se leyó antes de elegirlas)
const oil = [];                                                              // obras reales encontradas en Investigación
try {
  const status = await waitServer();
  console.log(`Kernel ${status.version} contesta en ${BASE} (datos en ${HOME})`);
  browser = await chromium.launch();
  const desk = await browser.newContext({ viewport: { width: 1280, height: 800 }, deviceScaleFactor: 1, locale: "es-AR" });
  await watch(await desk.newPage(), "pc");

  await step("abre vacío: hay que traer referencias de la web", async () => {
    await page.goto(BASE);
    await page.waitForSelector("#shell:not([hidden])", { timeout: 30000 });
    ok((await items()).length === 0, "el conjunto tiene que empezar vacío");
    await shot("D01-inicio-vacio");
  });

  await step("Investigación: óleos de paisaje en el Museo de Cleveland y el Instituto de Arte de Chicago (dominio público)", async () => {
    const found = await research("landscape oil painting", ["cleveland", "artic"], 4);
    facts.oilFound = found.map((f) => ({ title: f.title, license: f.license, href: f.href }));
    ok(found.length >= 3, `las fuentes abiertas tienen que devolver al menos 3 obras con página de origen (devolvieron ${found.length})`);
    ok(found.every((f) => f.license), "cada obra tiene que mostrar su licencia");
    oil.push(...found);
    await shot("D02-investigacion-oleos");
  });

  await step("Investigación: «Agregar como referencia» en cada obra → imágenes reales, con su licencia y su autor, numeradas", async () => {
    const botones = page.getByRole("button", { name: "Agregar como referencia" });
    const n = await botones.count();
    ok(n === oil.length, `un botón por obra: ${n} botones para ${oil.length} obras`);
    for (let i = 0; i < n; i++) {
      const before = (await items()).length;
      await botones.first().click();                                        // el botón ya usado cambia de texto («Ya es imagen N»): el próximo pendiente pasa a ser el primero
      await settle(before, `obra ${i + 1}`);
      await page.waitForFunction((k) => [...document.querySelectorAll("article.card button")].filter((b) => /Ya es imagen/.test(b.innerText)).length === k, i + 1, { timeout: 60000 });
    }
    const got = await items();
    facts.oilStored = got.map((i) => ({ label: i.label, license: i.license, author: i.author, url: i.url, w: i.width, h: i.height }));
    ok(got.length === oil.length, `entraron ${got.length} de ${oil.length}`);
    ok(got.every((i) => /^https?:\/\//.test(i.url || "")), "cada referencia tiene que recordar de dónde salió");
    ok(got.every((i) => /CC0|public|dominio/i.test(i.license || "")), `la licencia de la obra tiene que llegar con la imagen: ${got.map((i) => i.license)}`);
    ok(got.every((i) => i.author), "el autor tiene que llegar con la imagen");
    await shot("D03-investigacion-agregadas");
  });

  await step("Producción: las obras quedan numeradas «imagen 1…» y se ven", async () => {
    await navTo("Juego");
    await page.click("#open-images");
    await loaded();
    const nums = await page.locator("ul.thumbs button.thumb .num").allInnerTexts();
    ok(JSON.stringify(nums) === JSON.stringify(oil.map((_, i) => String(i + 1))), `números ${nums}`);
    await shot("D04-referencias-numeradas");
  });

  await step("Investigación: Wikimedia Commons y Openverse prohíben las consultas automáticas (robots.txt): Kernel lo respeta, lo explica y no se rompe", async () => {
    await navTo("Investigación");
    await research("pixel art sprite", ["wikimedia", "openverse"], 6).catch((e) => { throw e; });
    const t = await page.locator("main").innerText();
    facts.robotsMessage = /robots\.txt/.test(t);
    ok(/robots\.txt/.test(t) && /Agregar desde un enlace/.test(t), "el aviso tiene que explicar que su robots.txt no lo permite y qué hacer en cambio");
    await shot("D05-fuentes-que-no-permiten-consultas");
  });

  await step("Producción: pixel art real de OpenGameArt (CC0) pegando el enlace de cada página en «Agregar desde un enlace»", async () => {
    await navTo("Juego");
    await page.click("#open-images");
    const before = (await items()).length;
    for (const u of PIXEL_PAGES) await addLink("insert", u);
    const got = (await items()).slice(before);
    facts.pixelStored = got.map((i) => ({ label: i.label, url: i.url, license: i.license, w: i.width, h: i.height }));
    ok(got.length === PIXEL_PAGES.length, `entraron ${got.length} de ${PIXEL_PAGES.length}`);
    await shot("D06-pixel-por-enlace");
  });

  await step("Enlace de una página sin imagen declarada: aviso claro, no se agrega nada y nada se rompe", async () => {
    const before = (await items()).length;
    await page.locator("#link-insert").fill("https://opengameart.org/content/cc0oga-by-pixel-art");
    await page.locator("form.link-row button[type=submit]").click();
    await page.locator("#toasts .toast.bad", { hasText: /no declara una imagen principal/ }).waitFor({ timeout: 60000 });
    facts.noImageToast = await page.locator("#toasts .toast.bad").first().innerText();
    ok((await items()).length === before, "no tiene que entrar nada");
    await page.evaluate(() => document.getElementById("toasts")?.replaceChildren());
    await shot("D07-enlace-sin-imagen");
  });

  await step("Entrenamiento: aprender un estilo PICTÓRICO con los 4 óleos reales", async () => {
    await navTo("Entrenamiento");
    await loaded();
    await learn([0, 1, 2, 3], "Paisajes de museo", "painterly");
    ok((await page.locator("ul.styles li h3", { hasText: "Paisajes de museo" }).count()) === 1, "falta la tarjeta del estilo");
    await shot("D08-estilo-pictorico");
  });

  await step("Entrenamiento: aprender un estilo de PÍXEL con el pixel art real", async () => {
    await learn([4, 5, 6], "Pixel de OpenGameArt", "pixel");
    const card = page.locator("ul.styles li", { has: page.locator("h3", { hasText: "Pixel de OpenGameArt" }) });
    ok((await card.count()) === 1, "falta la tarjeta del estilo de píxel");
    facts.pixelCard = (await card.innerText()).replace(/\s+/g, " ").slice(0, 300);
    await shot("D09-estilo-pixel");
  });

  const paint = async (style, brief, shotName, size = "384") => {
    await navTo("Juego");
    await page.click("#open-images");
    await page.waitForSelector("ul.styles input[type=radio]");
    await pickStyle(style);
    await page.locator("#brief").fill(brief);
    const opciones = page.locator("details", { has: page.locator("summary", { hasText: "Opciones" }) });
    if (!(await opciones.evaluate((d) => d.open))) await opciones.locator("summary").click();
    await page.locator("#size").selectOption(size);
    const antes = await page.locator(".preview img").first().getAttribute("src").catch(() => null);      // la pintura anterior sigue a la vista hasta que llega la nueva
    await page.getByRole("button", { name: "Crear imagen desde la descripción", exact: true }).click();
    await page.waitForFunction((prev) => { const i = document.querySelector(".preview img"); return i && i.getAttribute("src") !== prev && i.complete && i.naturalWidth > 0; }, antes, { timeout: 300000 });
    await shot(shotName);
  };
  await step("Producción: pintar un sujeto NUEVO con el estilo pictórico", async () => {
    await paint("Paisajes de museo", "un caballero con capa roja y espada en un bosque de noche", "D10-pintura-pictorica");
  });
  await step("Producción: pintar el mismo sujeto con el estilo de píxel", async () => {
    await paint("Pixel de OpenGameArt", "un caballero con capa roja y espada en un bosque de noche", "D11-pintura-pixel");
  });

  await step("Repintar la referencia 1 (Florencia, Thomas Cole) con el estilo pictórico y ver el antes y el después", async () => {
    await pickStyle("Paisajes de museo");
    await page.locator("#rep").selectOption({ index: 0 });
    await page.locator("#repq").selectOption({ label: "Normal (unos 90 s)" }).catch(() => {});
    await page.getByRole("button", { name: "Rehacer una referencia y compararla" }).click();
    await page.waitForFunction(() => /SSIM/.test(document.body.innerText), null, { timeout: 400000 });
    facts.repaintOil = (await page.locator(".kv").last().innerText()).replace(/\s+/g, " ").slice(0, 300);
    await shot("D12-repintado-pictorico");
  });
  await step("Repintar el pixel art con su estilo: la rejilla y la paleta cerrada se ven", async () => {
    await pickStyle("Pixel de OpenGameArt");
    await page.locator("#rep").selectOption({ index: 4 });
    const antes = await page.locator(".kv").last().innerText();
    await page.getByRole("button", { name: "Rehacer una referencia y compararla" }).click();
    await page.waitForFunction((prev) => { const k = [...document.querySelectorAll(".kv")].pop(); return k && k.innerText !== prev && /Rejilla de píxeles/.test(k.innerText); }, antes, { timeout: 400000 });
    facts.repaintPixel = (await page.locator(".kv").last().innerText()).replace(/\s+/g, " ").slice(0, 300);
    await shot("D13-repintado-pixel");
  });

  // ───────────────────────────── juegos: «Producir todo» con cada plataforma (borrador: arte rápido, para que la prueba no dure una hora)
  facts.juegos = {};
  const botonProducir = () => page.locator("button", { hasText: /^\s*Producir todo\s*$/ });
  const juego = async ({ clave, estilo, plataforma, destino, dimension, shotName }) => {
    if (page.url() === "about:blank") { await page.goto(BASE); await page.waitForSelector("#shell:not([hidden])", { timeout: 30000 }); }      // en --solo-juegos no hubo un paso anterior que abra la pantalla
    await navTo("Juego");
    await page.click("#open-images");
    await page.waitForSelector("ul.styles input[type=radio]");
    await pickStyle(estilo);
    await page.locator("#brief").fill("un caballero con capa roja y espada, y dos slimes verdes, en un bosque de noche");      // sin descripción «Producir todo» omite la pintura
    await page.locator(`input[name="q-platform"][value="${plataforma}"]`).check();
    if (destino) { await page.waitForSelector('input[name="q-target"]'); await page.locator(`input[name="q-target"][value="${destino}"]`).check(); }
    if (dimension) { await page.waitForSelector('input[name="q-dimension"]'); await page.locator(`input[name="q-dimension"][value="${dimension}"]`).check(); }
    const opciones = page.locator("details", { has: page.locator("summary", { hasText: "Opciones" }) });
    if (!(await opciones.evaluate((d) => d.open))) await opciones.locator("summary").click();
    await page.locator("#quick").check();
    const t0 = Date.now();
    await botonProducir().click();
    await page.waitForFunction(() => [...document.querySelectorAll("button")].find((b) => b.textContent.trim() === "Producir todo")?.disabled === true, null, { timeout: 30000 });
    await page.waitForFunction(() => [...document.querySelectorAll("button")].find((b) => b.textContent.trim() === "Producir todo")?.disabled === false, null, { timeout: 1500000 });
    const texto = await page.locator("main").innerText();
    const archivos = await page.locator("ul.outputs li a[download], .outputs a[download]").evaluateAll((l) => l.map((a) => a.getAttribute("download")));
    const hecho = (texto.match(/Hecho[^\n]*/g) || []).map((x) => x.slice(0, 200));
    const omitido = (texto.match(/Omitido[^\n]*/g) || []).map((x) => x.slice(0, 200));
    facts.juegos[clave] = { segundos: Math.round((Date.now() - t0) / 1000), hecho, omitido, archivos, verificadoConGodot: /verificado con Godot/.test(texto), fallo: /verificación con Godot falló/.test(texto), sinVerificar: /sin verificar \(no hay Godot/.test(texto) };
    ok(hecho.length >= 2, `«Producir todo» no mostró lo hecho: ${texto.slice(0, 500)}`);
    ok(!/falló/.test(texto), `algo falló al producir: ${(texto.match(/[^\n]*falló[^\n]*/) || [""])[0]}`);
    await shot(shotName);
  };
  await step("Juego Roblox: «Producir todo» arma el proyecto Rojo con el estilo aprendido y lo verifica", async () => {
    await juego({ clave: "roblox", estilo: "Paisajes de museo", plataforma: "roblox", shotName: "D14-juego-roblox" });
    ok(facts.juegos.roblox.archivos.some((a) => /\.zip$/.test(a)), `falta el zip del proyecto: ${facts.juegos.roblox.archivos}`);
  });
  await step("Juego Steam 2D (Godot, plataformas): arte con el estilo de píxel, proyecto verificado con el motor", async () => {
    await juego({ clave: "steam2d", estilo: "Pixel de OpenGameArt", plataforma: "steam", dimension: "2d", shotName: "D15-juego-godot-2d" });
    ok(facts.juegos.steam2d.archivos.some((a) => /godot-2d\.zip$/.test(a)), `falta el zip del proyecto 2D: ${facts.juegos.steam2d.archivos}`);
  });
  await step("Juego Google Play 3D (Godot, isla explorable): arte con el estilo pictórico", async () => {
    await juego({ clave: "play3d", estilo: "Paisajes de museo", plataforma: "play_store", dimension: "3d", shotName: "D16-juego-godot-3d" });
    ok(facts.juegos.play3d.archivos.some((a) => /godot-3d\.zip$/.test(a)), `falta el zip del proyecto 3D: ${facts.juegos.play3d.archivos}`);
  });
  await step("Juego híbrido para la web (Godot): se exporta, aunque no se ejecute acá", async () => {
    await juego({ clave: "hibridoWeb", estilo: "Pixel de OpenGameArt", plataforma: "other", destino: "web", dimension: "hybrid", shotName: "D17-juego-godot-hibrido-web" });
    ok(facts.juegos.hibridoWeb.archivos.some((a) => /godot-hybrid\.zip$/.test(a)), `falta el zip del proyecto híbrido: ${facts.juegos.hibridoWeb.archivos}`);
  });

  // ───────────────────────────── celular (Android/Chrome: 390×844 a doble densidad, con toque), con todo lo anterior ya cargado
  const mob = await browser.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, locale: "es-AR" });
  await watch(await mob.newPage(), "celular");
  const desborda = () => page.evaluate(() => ({ sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth }));
  facts.celular = {};
  await step("Celular: abre con las referencias, los estilos y las pinturas del recorrido anterior", async () => {
    await page.goto(BASE);
    await page.waitForSelector("#shell:not([hidden])", { timeout: 30000 });
    await page.waitForSelector("ul.styles input[type=radio]");
    await loaded();
    await phoneShots("C01-celular-produccion", 6);
  });
  for (const [vista, clave, max] of [["Entrenamiento", "C02-celular-entrenamiento", 4], ["Investigación", "C03-celular-investigacion", 3], ["Ajustes", "C04-celular-ajustes", 3]]) {
    await step(`Celular: ${vista} se ve entera, sin desbordar a los costados`, async () => {
      await page.locator("#nav a", { hasText: vista }).click();
      await page.waitForFunction((n) => document.querySelector("main h1")?.textContent === n, vista, { timeout: 15000 });
      if (vista === "Entrenamiento") await loaded();
      const d = await desborda();
      facts.celular[vista] = d;
      ok(d.sw <= d.cw + 1, `${vista} desborda en el celular: ${d.sw} px de contenido en ${d.cw} px`);
      await phoneShots(clave, max);
    });
  }
  await step("Celular: Producción con el resultado de un juego a la vista", async () => {
    await page.locator("#nav a", { hasText: "Producción" }).click();
    await page.waitForFunction(() => document.querySelector("main h1")?.textContent === "Producción", null, { timeout: 15000 });
    const d = await desborda();
    ok(d.sw <= d.cw + 1, `Producción desborda en el celular: ${d.sw} px en ${d.cw} px`);
    await page.locator("ul.outputs").first().scrollIntoViewIfNeeded().catch(() => {});
    await page.screenshot({ path: path.join(SHOTS, "C05-celular-archivos-del-proyecto.png") });
  });
} catch (e) {
  steps.push({ name: "preparación", ok: false, ms: 0, error: String((e && e.message) || e).slice(0, 1500) });
  console.log(`MAL  preparación: ${e && e.message}`);
} finally {
  try { await browser?.close(); } catch { /* ya cerrado */ }
  await stopServer();
  try { fs.closeSync(logFd); } catch { /* ya cerrado */ }
}

const bad = steps.filter((s) => !s.ok);
const esperado = (m) => /\b400 POST .*\/items\/url$/.test(m) || /status of 400 \(Bad Request\)/.test(m);     // el enlace de una página sin imagen es una prueba negativa: se espera UN rechazo 400
const noise = [...problems.console, ...problems.pageerrors, ...problems.csp, ...problems.http].filter((m) => !esperado(m));
const report = { exe: path.basename(EXE), platform: `${process.platform}-${process.arch}`, node: process.version, steps, problems, facts, okSteps: steps.length - bad.length, totalSteps: steps.length, serverExit: procExit };
fs.writeFileSync(path.join(SHOTS, "ui-real-refs.json"), JSON.stringify(report, null, 2));
console.log(`\n${steps.length - bad.length}/${steps.length} pasos bien · ${noise.length} problemas de consola/CSP/HTTP` + (bad.length ? ` · MAL: ${bad.map((s) => s.name).join(" | ")}` : ""));
for (const n of noise.slice(0, 20)) console.log("  ·", n);
process.exit(bad.length || noise.length ? 1 : 0);
