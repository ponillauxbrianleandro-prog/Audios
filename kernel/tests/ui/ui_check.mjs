// Prueba de la interfaz de Kernel en un navegador REAL (Chromium + Playwright), contra un servidor real.
// La lanza tests/test_ui.py (que prepara el servidor, la red falsa de la investigación y las imágenes); también sirve a mano:
//   node tests/ui/ui_check.mjs <url-base> <carpeta-de-capturas> <carpeta-de-imágenes>
// Escribe en la salida estándar una línea «RESULT:{json}» con cada paso (ok/falla), errores de consola, violaciones de la CSP y respuestas HTTP ≥ 400.
import { createRequire } from "node:module";
import fs from "node:fs";
import path from "node:path";
import { execFileSync } from "node:child_process";

const require = createRequire(import.meta.url);
const { chromium, devices } = require("playwright");
const [BASE, SHOTS, IMGS] = process.argv.slice(2);
fs.mkdirSync(SHOTS, { recursive: true });

const steps = [];
const problems = { console: [], pageerrors: [], csp: [], http: [] };
const img = (n) => path.join(IMGS, n);
const EXPECTED_HTTP = [];            // respuestas ≥ 400 que una prueba provoca a propósito: se declaran con expectHttp()
const expectHttp = (re) => EXPECTED_HTTP.push(re);

function ok(cond, msg) { if (!cond) throw new Error(msg); }

async function step(name, fn) {
  const t0 = Date.now();
  try {
    await fn();
    steps.push({ name, ok: true, ms: Date.now() - t0 });
  } catch (e) {
    steps.push({ name, ok: false, ms: Date.now() - t0, error: String(e && e.message || e).slice(0, 900) });
    process.stderr.write(`FALLA EN VIVO «${name}»: ${String(e && e.message || e).slice(0, 300)}\n`);      // se ve sin esperar al final
    try { await currentPage?.screenshot({ path: path.join(SHOTS, `FALLA-${String(steps.length).padStart(2, "0")}.png`), fullPage: true }); } catch { /* sin captura */ }
    await recover();
  }
}
/** Un paso que falla no tiene que arrastrar a los siguientes: se cierran los diálogos y los avisos que hayan quedado abiertos. */
async function recover() {
  const p = currentPage;
  if (!p) return;
  try {
    for (let i = 0; i < 3 && (await p.locator("dialog[open]").count()); i++) await p.keyboard.press("Escape");
    await p.evaluate(() => { document.querySelectorAll("dialog[open]").forEach((d) => d.close()); document.getElementById("toasts")?.replaceChildren(); });
  } catch { /* la página ya no está */ }
}

let currentPage = null;
function watch(page, tag, { quiet = false } = {}) {
  currentPage = page;
  // «quiet»: contexto donde el servidor se corta o rechaza a propósito; el navegador avisa cada recurso que falla y eso es lo esperado
  const expected = (m) => {
    if (quiet && /Failed to load resource|Service Worker registration blocked/.test(m.text())) return true;
    // el navegador registra en la consola cada respuesta 4xx; las que una prueba provoca a propósito (expectHttp) no cuentan
    const f = /Failed to load resource: the server responded with a status of (\d+)/.exec(m.text());
    return !!f && EXPECTED_HTTP.some((re) => re.test(`${f[1]} ${m.location().url}`));
  };
  page.on("console", (m) => { if ((m.type() === "error" || m.type() === "warning") && !expected(m)) problems.console.push(`[${tag}] ${m.type()}: ${m.text()}`); });
  page.on("pageerror", (e) => problems.pageerrors.push(`[${tag}] ${e.message}`));
  page.on("response", (r) => {
    if (r.status() >= 400 && !EXPECTED_HTTP.some((re) => re.test(`${r.status()} ${r.url()}`))) problems.http.push(`[${tag}] ${r.status()} ${r.request().method()} ${r.url()}`);
  });
}
async function collectCsp(page, tag) {
  try { for (const v of await page.evaluate(() => window.__csp || [])) problems.csp.push(`[${tag}] ${v}`); } catch { /* la página ya se cerró */ }
}
const INIT = () => {
  window.__csp = [];
  document.addEventListener("securitypolicyviolation", (e) => window.__csp.push(`${e.violatedDirective} → ${e.blockedURI || "inline"} (${e.sourceFile || ""}:${e.lineNumber || 0})`));
};

// ───────────────────────── auditoría de accesibilidad (sobre el DOM visible)
const AUDIT = () => {
  const bad = [];
  const visible = (el) => !el.closest("[hidden]") && !el.closest("dialog:not([open])");
  const nameOf = (el) => {
    const al = el.getAttribute("aria-label"); if (al && al.trim()) return al.trim();
    const lb = el.getAttribute("aria-labelledby");
    if (lb) { const s = lb.split(/\s+/).map((i) => document.getElementById(i)?.textContent || "").join(" ").trim(); if (s) return s; }
    if (el.labels && el.labels.length) { const s = [...el.labels].map((l) => l.textContent).join(" ").trim(); if (s) return s; }
    const wrap = el.closest("label"); if (wrap && wrap.textContent.trim()) return wrap.textContent.trim();
    const tx = el.textContent.trim(); if (tx) return tx;
    return (el.getAttribute("title") || "").trim();
  };
  for (const el of document.querySelectorAll("button, a[href], input:not([type=hidden]), select, textarea, [role=button]")) {
    if (visible(el) && !nameOf(el)) bad.push(`sin nombre accesible: ${el.outerHTML.slice(0, 110)}`);
  }
  for (const im of document.querySelectorAll("img")) if (visible(im) && !im.hasAttribute("alt")) bad.push(`img sin alt: ${im.getAttribute("src")}`);
  const ids = [...document.querySelectorAll("[id]")].map((e) => e.id);
  const dup = [...new Set(ids.filter((x, i) => ids.indexOf(x) !== i))];
  if (dup.length) bad.push(`ids repetidos: ${dup.join(", ")}`);
  const h1 = document.querySelectorAll("main h1").length;
  if (h1 !== 1) bad.push(`main tiene ${h1} <h1>`);
  if (!document.querySelector("main") || !document.querySelector("nav")) bad.push("faltan los puntos de referencia main/nav");
  if (!document.documentElement.lang) bad.push("html sin lang");
  for (const el of document.querySelectorAll("[aria-labelledby]")) for (const i of el.getAttribute("aria-labelledby").split(/\s+/)) if (!document.getElementById(i)) bad.push(`aria-labelledby apunta a #${i}, que no existe`);
  // los objetivos táctiles chicos se informan (WCAG 2.2 AA pide 24 px como mínimo)
  const tiny = [];
  for (const el of document.querySelectorAll("button, a.btn, a[href]:not(p a):not(li a), input[type=checkbox], input[type=radio], select")) {
    if (!visible(el)) continue;
    // un casillero o botón de opción se toca por la etiqueta que lo envuelve: esa es el área real de toque
    const target = el.matches("input[type=checkbox], input[type=radio]") ? (el.closest("label") || el) : el;
    const r = target.getBoundingClientRect();
    if (r.width === 0 || r.height === 0) continue;
    if (target.classList.contains("sr-only") || el.classList.contains("sr-only")) continue;
    if (r.width < 24 || r.height < 24) tiny.push(`${target.tagName.toLowerCase()}.${target.className} ${Math.round(r.width)}×${Math.round(r.height)}`);
  }
  if (tiny.length) bad.push(`objetivos táctiles menores a 24 px: ${tiny.slice(0, 6).join(" | ")}`);
  return bad;
};

const OVERFLOW = () => ({ sw: document.scrollingElement.scrollWidth, cw: document.scrollingElement.clientWidth });

// ───────────────────────── escritorio
const browser = await chromium.launch();
const desk = await browser.newContext({ viewport: { width: 1280, height: 800 }, locale: "es-AR", timezoneId: "America/Argentina/Buenos_Aires", acceptDownloads: true });
await desk.addInitScript(INIT);
const page = await desk.newPage();
page.setDefaultTimeout(15000);
watch(page, "pc");
const toast = (re) => page.locator("#toasts .toast", { hasText: re }).first();
const navTo = async (name) => { await page.locator("#nav a", { hasText: name }).click(); };
// la barra superior es «sticky»: se vuelve arriba antes de la captura para que no aparezca en el medio de la imagen
// Los avisos son «fixed»: en una captura de página entera quedan flotando a mitad de la imagen, así que se despejan antes (lo que dicen ya se comprobó en cada paso).
const clearToasts = (p) => p.evaluate(() => document.querySelectorAll("#toasts .toast").forEach((e) => e.remove()));
const shot = async (n) => { await clearToasts(page); await page.evaluate(() => window.scrollTo(0, 0)); await page.screenshot({ path: path.join(SHOTS, `pc-${n}.png`), fullPage: true }); };
const thumbNums = () => page.locator("ul.thumbs button.thumb .num").allInnerTexts();
const api = async (p) => (await desk.request.get(BASE + p)).json();

await step("carga inicial: abre en «Juego», 6 secciones, «Mis personajes», idioma y título", async () => {
  await page.goto(BASE);
  await page.waitForSelector("#shell:not([hidden])", { timeout: 15000 });
  ok((await page.locator("#nav a[aria-current=page]").innerText()).includes("Juego"), "abre en «Juego»");
  await page.goto(`${BASE}/#/characters`);
  await page.waitForSelector("#new-character");
  ok((await page.locator("#nav a").count()) === 6, "la navegación tiene que tener 6 secciones");
  ok((await page.locator("main h1").innerText()) === "Mis personajes", "el h1 inicial es «Mis personajes»");
  ok((await page.locator("html").getAttribute("lang")) === "es", "html lang=es");
  ok(/Personajes · Kernel/.test(await page.title()), "título de la pestaña");
  ok((await page.locator("#nav a[aria-current=page]").innerText()).includes("Personajes"), "la sección activa está marcada");
  ok(await page.locator("link[rel=manifest]").count() === 1, "manifiesto enlazado");
});

await step("ruta desconocida vuelve a «Juego» y los enlaces cambian de sección", async () => {
  await page.goto(`${BASE}/#/no-existe`);
  await page.waitForSelector("#game-title, main textarea");
  ok((await page.locator("#game-title").count()) + (await page.locator("main textarea").count()) > 0, "una ruta inventada cae en «Juego»");
  await navTo("Investigación");
  await page.waitForFunction(() => document.querySelector("main h1")?.textContent === "Investigación");
  ok(page.url().endsWith("#/research"), "la URL refleja la sección");
  await page.goBack();
  await page.waitForFunction(() => document.querySelector("main h1")?.textContent === "Mis personajes");
  await page.goto(`${BASE}/#/produce`);
  await page.waitForFunction(() => document.querySelector("main h1")?.textContent === "Producción");
});

await step("service worker registrado (la app se puede instalar)", async () => {
  const reg = await page.evaluate(async () => { const r = await navigator.serviceWorker.getRegistration("/"); return !!r; });
  ok(reg, "no hay service worker registrado");
  const mf = await (await desk.request.get(`${BASE}/manifest.webmanifest`)).json();
  ok(mf.icons.length >= 3, "el manifiesto trae íconos");
});

await step("sin estilos: aviso claro con enlace a Estilos", async () => {
  await page.waitForSelector("ul.styles .empty");
  const t = await page.locator("ul.styles .empty").innerText();
  ok(/Todavía no aprendiste ningún estilo/.test(t) && (await page.locator("ul.styles .empty a[href='#/train']").count()) === 1, "falta el aviso o el enlace");
});

await step("con un solo conjunto no se ve ningún «conjunto de imágenes»", async () => {
  ok(await page.locator("#ds-insert").count() === 1 && !(await page.locator("#ds-insert").isVisible()), "el selector de conjunto no tenía que verse");
  ok(!/[Cc]onjunto/.test(await page.locator("main").innerText()), "quedó la palabra «conjunto» a la vista");
});

await step("subir 3 imágenes juntas: la numeración sigue el orden de llegada", async () => {
  await page.setInputFiles("#files-insert", [img("a.png"), img("b.png"), img("c.jpg")]);
  await page.waitForFunction(() => document.querySelectorAll("ul.thumbs button.thumb .num").length === 3 && !document.querySelector(".thumb.uploading"), null, { timeout: 30000 });
  ok(JSON.stringify(await thumbNums()) === JSON.stringify(["1", "2", "3"]), `números ${await thumbNums()}`);
  const items = (await api("/api/datasets/default/items")).items;
  ok(JSON.stringify(items.map((i) => i.note)) === JSON.stringify(["a.png", "b.png", "c.jpg"]), `el orden de llegada no es el de los archivos: ${items.map((i) => i.note)}`);
  await page.waitForFunction(() => { const l = [...document.querySelectorAll("ul.thumbs img.pic")]; return l.length === 3 && l.every((i) => i.complete && i.naturalWidth > 0); }, null, { timeout: 15000 })
    .catch(() => { throw new Error("las miniaturas no cargaron"); });
});

await step("subir una imagen repetida avisa y no suma otra", async () => {
  await page.setInputFiles("#files-insert", [img("a.png")]);
  await toast(/ya estaba cargada como imagen 1/).waitFor({ timeout: 15000 });
  ok((await thumbNums()).length === 3, "no tiene que haber una cuarta referencia");
});

await step("un archivo que no es imagen se ignora con aviso", async () => {
  await page.setInputFiles("#files-insert", [img("nota.txt")]);
  await toast(/no son imágenes/).waitFor({ timeout: 8000 });
  ok((await thumbNums()).length === 3, "el texto no tiene que entrar como referencia");
});

// ── referencias «del navegador»: imágenes de ejemplo, enlaces y lo que llega al arrastrar/pegar desde otra pestaña (se usa un conjunto aparte para no alterar los demás pasos)
expectHttp(/^400 .*\/api\/datasets\/nav\/items\/url$/);
const dropOnZone = (data) => page.evaluate((d) => {
  const dt = new DataTransfer();
  for (const [k, v] of Object.entries(d)) dt.setData(k, v);
  document.querySelector("label.drop").dispatchEvent(new DragEvent("drop", { dataTransfer: dt, bubbles: true, cancelable: true }));
}, data);
const pasteText = (text) => page.evaluate((x) => {
  document.activeElement?.blur?.();
  const dt = new DataTransfer();
  dt.setData("text/plain", x);
  document.dispatchEvent(new ClipboardEvent("paste", { clipboardData: dt, bubbles: true, cancelable: true }));
}, text);

await step("imágenes de ejemplo: el botón agrega las 4 (CC0) al conjunto vacío y se esconde", async () => {
  const r = await desk.request.post(`${BASE}/api/datasets`, { data: { name: "nav" }, headers: { "X-Kernel": "1" } });
  ok(r.ok(), `no se pudo crear el conjunto de prueba: ${r.status()}`);
  await page.reload();
  await page.waitForSelector("#shell:not([hidden])", { timeout: 15000 });
  // la vista pide los conjuntos al servidor DESPUÉS de mostrar el marco: preguntar «¿se ve?» sin esperar es una carrera (con la máquina cargada llega tarde)
  await page.locator("#ds-insert").waitFor({ state: "visible", timeout: 15000 }).catch(() => {});
  ok(await page.locator("#ds-insert").isVisible(), "con dos conjuntos el selector tiene que verse");
  await page.selectOption("#ds-insert", "nav");
  await page.waitForFunction(() => /no agregaste referencias/.test(document.querySelector("p.hint[role=status]")?.textContent || ""), null, { timeout: 10000 });
  await page.locator("#examples-insert").waitFor({ state: "visible", timeout: 15000 }).catch(() => {});
  ok(await page.locator("#examples-insert").isVisible(), "el botón de ejemplos tiene que verse con el conjunto vacío");
  await page.click("#examples-insert");
  await toast(/Se agregaron 4 imágenes de ejemplo/).waitFor({ timeout: 20000 });
  await page.waitForFunction(() => { const l = [...document.querySelectorAll("ul.thumbs img.pic")]; return l.length === 4 && l.every((i) => i.complete && i.naturalWidth > 0); }, null, { timeout: 20000 });
  ok(JSON.stringify(await thumbNums()) === JSON.stringify(["1", "2", "3", "4"]), `números ${await thumbNums()}`);
  ok(!(await page.locator("#examples-insert").isVisible()), "con referencias cargadas el botón se esconde");
  const items = (await api("/api/datasets/nav/items")).items;
  ok(items.every((i) => i.origin === "ejemplo" && i.license === "CC0" && i.url.startsWith("https://")), "los ejemplos traen origen, licencia y fuente");
  await page.screenshot({ path: path.join(SHOTS, "refs-ejemplos.png"), fullPage: false });
});

await step("enlaces: una dirección interna se rechaza con motivo desde el campo, al soltar y al pegar, y no suma nada", async () => {
  const interna = `${BASE}/ui/icons/icon-512.png`;                       // una imagen real, pero de 127.0.0.1: Kernel no la baja por seguridad
  await page.fill("#link-insert", interna);
  await page.press("#link-insert", "Enter");
  await toast(/Por seguridad Kernel no baja nada de ahí/).waitFor({ timeout: 15000 });
  await page.evaluate(() => document.getElementById("toasts")?.replaceChildren());
  await dropOnZone({ "text/uri-list": `# comentario\r\n${interna}\r\n` });
  await toast(/Por seguridad Kernel no baja nada de ahí/).waitFor({ timeout: 15000 });
  await page.evaluate(() => document.getElementById("toasts")?.replaceChildren());
  await pasteText(`mirá esta: ${interna}`);
  await toast(/Por seguridad Kernel no baja nada de ahí/).waitFor({ timeout: 15000 });
  ok((await thumbNums()).length === 4, "las direcciones rechazadas no tienen que sumar referencias");
  ok((await page.inputValue("#link-insert")) === "", "el campo se vacía al enviar");
});

await step("arrastrar una imagen desde otra pestaña (HTML con la imagen incrustada) la agrega como referencia nueva", async () => {
  const antes = (await thumbNums()).length;
  const html = await page.evaluate(() => {                                // una imagen que no está todavía: un degradado único generado en el navegador
    const c = document.createElement("canvas");
    c.width = 90; c.height = 60;
    const g = c.getContext("2d");
    const grad = g.createLinearGradient(0, 0, 90, 60);
    grad.addColorStop(0, "#c0392b"); grad.addColorStop(1, "#2980b9");
    g.fillStyle = grad; g.fillRect(0, 0, 90, 60);
    g.fillStyle = "#f1c40f"; g.beginPath(); g.arc(60, 25, 12, 0, 7); g.fill();
    return `<meta charset="utf-8"><img src="${c.toDataURL("image/png")}" alt="x">`;
  });
  await dropOnZone({ "text/html": html });
  await page.waitForFunction((n) => document.querySelectorAll("ul.thumbs button.thumb .num").length === n + 1 && !document.querySelector(".thumb.uploading"), antes, { timeout: 30000 });
  const items = (await api("/api/datasets/nav/items")).items;
  const last = items[items.length - 1];
  ok(last.seq === antes + 1 && last.origin === "user" && /^imagen-pegada-1\.png$/.test(last.note), `la referencia nueva: ${JSON.stringify(last)}`);
  ok(last.width === 90 && last.height === 60, "se guardó la imagen tal cual");
});

await step("«Compartir → Kernel» (Android): un POST a /share con una imagen y un enlace lo atiende el service worker y la app los agrega al conjunto activo", async () => {
  const antes = (await thumbNums()).length;
  await page.waitForFunction(() => navigator.serviceWorker.controller !== null, null, { timeout: 15000 }).catch(() => { throw new Error("el service worker no controla la página: no se puede probar el compartir"); });
  await page.evaluate(async () => {                                      // lo que hace el sistema: un formulario multipart con la imagen en el campo «image»
    const c = document.createElement("canvas");
    c.width = 77; c.height = 55;
    const g = c.getContext("2d");
    g.fillStyle = "#16a085"; g.fillRect(0, 0, 77, 55);
    g.fillStyle = "#e67e22"; g.fillRect(10, 10, 30, 30);
    g.fillStyle = "#2c3e50"; g.beginPath(); g.arc(55, 35, 14, 0, 7); g.fill();
    const blob = await new Promise((r) => c.toBlob(r, "image/png"));
    const dt = new DataTransfer();
    dt.items.add(new File([blob], "foto compartida.png", { type: "image/png" }));
    const f = document.createElement("form");
    f.method = "POST"; f.action = "/share"; f.enctype = "multipart/form-data";
    const i = document.createElement("input");
    i.type = "file"; i.name = "image"; i.files = dt.files;
    const t = document.createElement("input");
    t.type = "hidden"; t.name = "text"; t.value = "mirá esta imagen http://127.0.0.1:9/x.png";
    f.append(i, t);
    document.body.append(f);
    f.submit();
  });
  await page.waitForFunction((n) => document.querySelectorAll("ul.thumbs button.thumb .num").length === n + 1 && !document.querySelector(".thumb.uploading"), antes, { timeout: 30000 });
  ok(!/share_/.test(page.url()), `la dirección tiene que quedar limpia: ${page.url()}`);
  const items = (await api("/api/datasets/nav/items")).items;
  const last = items[items.length - 1];
  ok(last.seq === antes + 1 && last.origin === "compartida" && last.license === "sin verificar" && last.note === "foto compartida.png" && last.width === 77, `lo compartido: ${JSON.stringify(last)}`);
  await toast(/Se agregó 1 referencia compartida/).waitFor({ timeout: 10000 });
  await toast(/Por seguridad Kernel no baja nada de ahí/).waitFor({ timeout: 15000 });          // el enlace compartido es interno: se rechaza con motivo, sin romper lo demás
  const quedo = await page.evaluate(async () => (await (await caches.open("kernel-share")).keys()).length);
  ok(quedo === 0, "la imagen compartida se borra de la caché al tomarla");
});

await step("de vuelta al conjunto principal", async () => {
  await page.selectOption("#ds-insert", "default");
  await page.waitForFunction(() => document.querySelectorAll("ul.thumbs button.thumb .num").length === 3, null, { timeout: 10000 });
});

await step("detalle: editar nota y licencia", async () => {
  await page.locator("button[aria-label^='Detalles de imagen 2']").click();
  const dlg = page.getByRole("dialog");
  await dlg.waitFor();
  ok((await dlg.getByRole("heading", { name: "imagen 2" }).count()) === 1, "el diálogo titula la imagen");
  await dlg.getByLabel("Nota").fill("fondo del bosque");
  await dlg.getByLabel("Licencia").fill("CC0");
  await dlg.getByRole("button", { name: "Guardar" }).click();
  await dlg.waitFor({ state: "detached" });
  await page.waitForFunction(() => [...document.querySelectorAll(".thumb .cap")].some((c) => c.textContent === "CC0"));
  const it = (await api("/api/datasets/default/items")).items[1];
  ok(it.note === "fondo del bosque" && it.license === "CC0", "el cambio no llegó al servidor");
});

await step("quitar una referencia pide confirmación; el número no se reutiliza", async () => {
  await page.locator("button[aria-label^='Detalles de imagen 2']").click();
  await page.getByRole("dialog").getByRole("button", { name: "Quitar" }).click();
  const confirm = page.getByRole("dialog");
  ok((await confirm.innerText()).includes("NO cambian"), "la confirmación explica que los números no cambian");
  await confirm.getByRole("button", { name: "Quitar" }).click();
  await page.waitForFunction(() => document.querySelectorAll("ul.thumbs button.thumb .num").length === 2);
  await page.setInputFiles("#files-insert", [img("d.png")]);
  await page.waitForFunction(() => document.querySelectorAll("ul.thumbs button.thumb .num").length === 3 && !document.querySelector(".thumb.uploading"));
  ok(JSON.stringify(await thumbNums()) === JSON.stringify(["1", "3", "4"]), `esperaba 1,3,4 y hay ${await thumbNums()}`);
});

await step("tocar una miniatura la nombra en la descripción", async () => {
  await page.locator("button.thumb", { has: page.locator(".num", { hasText: /^3$/ }) }).click();
  ok(/la imagen 3/.test(await page.locator("#brief").inputValue()), "no se insertó «la imagen 3»");
  await page.locator("#brief").fill("");
});

// ── Entrenamiento
const fitStyle = async (refIdx, name, mode) => {
  const picks = page.locator("button.thumb");
  for (const i of refIdx) await picks.nth(i).click();
  await page.locator("#fit-name").fill(name);
  if (mode) await page.locator("#fit-mode").selectOption(mode);
  const before = await page.locator("ul.styles li:not(.empty)").count();         // «Todavía no hay estilos» es un <li> que no cuenta
  await page.getByRole("button", { name: "Aprender estilo" }).click();
  await page.waitForFunction((n) => document.querySelectorAll("ul.styles li:not(.empty)").length === n + 1, before, { timeout: 120000 });
  await toast(/Kernel aprendió/).waitFor({ timeout: 10000 });
  for (const i of refIdx) await picks.nth(i).click();        // se destilda para el próximo
};
const styleCard = (name) => page.locator("ul.styles li", { has: page.locator("h3", { hasText: name }) });
const HOSTILE = "<img src=x onerror=window.__xss=1> Óleo";

await step("entrenamiento: elegir dos referencias y aprender un estilo (con un nombre hostil)", async () => {
  await navTo("Estilos");
  await page.waitForFunction(() => document.querySelector("main h1")?.textContent === "Estilos");
  const first = page.locator("button.thumb").nth(0);
  await first.click();
  await page.locator("button.thumb").nth(1).click();
  ok((await first.getAttribute("aria-pressed")) === "true", "la miniatura elegida marca aria-pressed");
  ok((await page.locator("main").innerText()).includes("2 imágenes elegidas"), "el resumen cuenta 2 elegidas");
  await first.click();
  await page.locator("button.thumb").nth(1).click();
  await fitStyle([0, 1], HOSTILE);
  ok((await styleCard("Óleo").locator("h3").innerText()).includes(HOSTILE), "el nombre se muestra literal");
  ok((await page.locator("ul.styles img[src='x']").count()) === 0 && !(await page.evaluate(() => window.__xss)), "el nombre se interpretó como HTML");
  await shot("entrenamiento");
});

await step("entrenamiento: una segunda técnica (pixel art) con otras referencias", async () => {
  await fitStyle([2], "Pixel de prueba", "pixel");
  ok((await styleCard("Pixel de prueba").innerText()).toLowerCase().includes("pixel"), "la tarjeta tiene que decir que es pixel art");
});

await step("estilo: detalle (paleta, tono, pincelada, qué falta medir) y cierre con Esc", async () => {
  await styleCard("Óleo").getByRole("button", { name: "Detalle" }).click();
  const dlg = page.getByRole("dialog");
  await dlg.waitFor();
  const txt = await dlg.innerText();
  ok(/tono y luz/i.test(txt) && /pincelada/i.test(txt) && /origen/i.test(txt) && /qué falta medir de este estilo/i.test(txt), `faltan secciones en el detalle: ${txt.slice(0, 300)}`);
  ok((await dlg.locator("[role=img][aria-label^='Paleta de']").count()) >= 1, "falta la paleta con su etiqueta");
  ok(!/[a-z]_[a-z]/.test(txt), `el detalle muestra un identificador técnico en vez de texto para personas: ${txt.match(/\S*[a-z]_[a-z]\S*/)}`);
  await page.keyboard.press("Escape");
  await dlg.waitFor({ state: "detached" });
});

let exported = "";
await step("exportar el estilo como bloque de texto", async () => {
  await styleCard("Óleo").getByRole("button", { name: "Exportar" }).click();
  const dlg = page.getByRole("dialog");
  exported = await dlg.getByLabel("Bloque de texto del estilo").inputValue();
  ok(exported.length > 200 && /KERNEL/i.test(exported.slice(0, 80)), `el bloque exportado no tiene la cabecera esperada: ${exported.slice(0, 60)}`);
  ok(!/;base64,|data:image/.test(exported), "el estilo exportado no puede llevar píxeles de las referencias");
  await page.keyboard.press("Escape");
  await dlg.waitFor({ state: "detached" });
});

await step("borrar un estilo pide confirmación y deja copia", async () => {
  await styleCard("Óleo").getByRole("button", { name: "Borrar" }).click();
  const dlg = page.getByRole("dialog");
  ok(/copias? de seguridad/.test(await dlg.innerText()), "la confirmación explica que queda una copia");
  await dlg.getByRole("button", { name: "Borrar" }).click();
  await page.waitForFunction(() => document.querySelectorAll("ul.styles li:not(.empty)").length === 1);
  ok((await page.locator("ul.styles li h3", { hasText: "Óleo" }).count()) === 0, "el estilo borrado sigue en la lista");
});

await step("importar el bloque exportado devuelve el mismo estilo", async () => {
  await page.locator("#paste").fill(exported);
  await page.getByRole("button", { name: "Importar", exact: true }).last().click();
  await toast(/Se importó/).waitFor({ timeout: 15000 });
  await page.waitForFunction(() => document.querySelectorAll("ul.styles li:not(.empty)").length === 2);
  ok((await styleCard("Óleo").locator("h3").innerText()).includes(HOSTILE), "el estilo importado perdió su nombre");
  ok((await page.locator("#paste").inputValue()) === "", "el cuadro de pegado se vacía al importar");
});

await step("importar texto inválido muestra el error sin romper nada", async () => {
  expectHttp(/^400 .*\/api\/capsules\/import$/);
  await page.locator("#paste").fill("esto no es un estilo");
  await page.getByRole("button", { name: "Importar", exact: true }).last().click();
  await page.locator("#toasts .toast.bad").first().waitFor({ timeout: 10000 });
  ok((await page.locator("ul.styles li:not(.empty)").count()) === 2, "no tiene que haber un estilo nuevo");
  await page.locator("#paste").fill("");
});

await step("traer estilos de una rama de git: la dirección mala explica el motivo y la buena trae lo que hay", async () => {
  const repo = process.env.KERNEL_UI_GIT_REPO;
  ok(repo, "la prueba tiene que pasar un repositorio de git de prueba (KERNEL_UI_GIT_REPO)");
  const traer = page.getByRole("button", { name: "Traer estilos" });
  const antes = await page.locator("ul.styles li:not(.empty)").count();
  // 1) una dirección que no es https: el trabajo falla y la pantalla dice por qué (y el botón vuelve a servir)
  await page.locator("#git-url").fill("http://github.com/usuario/repo");
  await traer.click();
  await page.locator("#toasts .toast.bad", { hasText: /https:\/\// }).first().waitFor({ timeout: 30000 });
  await page.waitForFunction(() => !document.querySelector("#git-url").closest("section").querySelector("button.primary").disabled);
  ok((await page.locator("ul.styles li:not(.empty)").count()) === antes, "una dirección rechazada no puede crear estilos");
  // 2) sin dirección: se pide, no se manda nada
  await page.locator("#git-url").fill("");
  await traer.click();
  await page.locator("#toasts .toast.bad", { hasText: /dirección del repositorio/ }).first().waitFor({ timeout: 10000 });
  // 3) un repositorio con el estilo exportado (el mismo contenido da el mismo estilo: entra como «ya estaba») y un archivo roto
  fs.mkdirSync(path.join(repo, "estilos"), { recursive: true });
  fs.writeFileSync(path.join(repo, "estilos", "oleo.kernel-style.txt"), exported);
  fs.writeFileSync(path.join(repo, "estilos", "rota.kernel-style.txt"), "esto no es un estilo");
  const gitEnv = { ...process.env, GIT_CONFIG_GLOBAL: "/dev/null", GIT_CONFIG_SYSTEM: "/dev/null" };
  execFileSync("git", ["-C", repo, "add", "-A"], { env: gitEnv });
  execFileSync("git", ["-C", repo, "-c", "user.name=prueba", "-c", "user.email=prueba@example.invalid", "commit", "-q", "-m", "estilos"], { env: gitEnv });
  await page.locator("#git-url").fill("file://" + repo);
  await page.locator("#git-ref").fill("main");
  await page.locator("#git-path").fill("estilos");
  await traer.click();
  await toast(/1 importado\(s\) · 0 salteado\(s\) · 1 con error/).waitFor({ timeout: 90000 });
  const card = page.locator("#git-url").locator("xpath=ancestor::section");
  const texto = await card.innerText();
  ok(/ya estaba: se actualizó/.test(texto), "tiene que decir que el estilo ya estaba: " + texto.slice(0, 400));
  ok(texto.includes("✘ estilos/rota.kernel-style.txt"), "el archivo roto aparece como error con su nombre");
  ok(texto.includes(HOSTILE), "el nombre del estilo se muestra como texto, tal cual");
  ok((await page.locator("ul.styles li:not(.empty)").count()) === antes, "importar lo que ya estaba no duplica estilos");
  ok(!(await page.evaluate(() => window.__xss)), "el nombre hostil no puede ejecutarse");
});

await step("mezclar dos estilos con pesos", async () => {
  await page.getByRole("button", { name: "Mezclar estilos" }).click();
  const dlg = page.getByRole("dialog");
  await dlg.waitFor();
  const boxes = dlg.locator("input[type=checkbox]");
  await boxes.nth(0).check();
  ok(await dlg.locator("input[type=range]").nth(1).isDisabled(), "el peso de un estilo no elegido está deshabilitado");
  await dlg.getByRole("button", { name: "Mezclar", exact: true }).click();
  await dlg.locator(".note.bad").waitFor();
  ok(/entre 2 y 8/.test(await dlg.locator(".note.bad").innerText()), "con un solo estilo tiene que pedir al menos 2");
  await boxes.nth(1).check();
  await dlg.locator("#bl-name").fill("Mezcla de prueba");
  await dlg.getByRole("button", { name: "Mezclar", exact: true }).click();
  await dlg.waitFor({ state: "detached" });
  await page.waitForFunction(() => document.querySelectorAll("ul.styles li:not(.empty)").length === 3);
  ok((await page.locator("ul.styles li h3", { hasText: "Mezcla de prueba" }).count()) === 1, "no apareció el estilo mezclado");
  await styleCard("Mezcla de prueba").getByRole("button", { name: "Detalle" }).click();
  ok(/Mezcla de/.test(await page.getByRole("dialog").innerText()), "el detalle de una mezcla dice de qué estilos sale");
  await page.keyboard.press("Escape");
  await page.getByRole("dialog").waitFor({ state: "detached" });
});

await step("borrar la mezcla (queda copia) y dejar dos estilos", async () => {
  await styleCard("Mezcla de prueba").getByRole("button", { name: "Borrar" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Borrar" }).click();
  await page.waitForFunction(() => document.querySelectorAll("ul.styles li:not(.empty)").length === 2);
});

// ── Producción
await step("producción: el estilo aprendido aparece elegido y se resume", async () => {
  await page.goto(`${BASE}/#/produce`);
  await page.waitForSelector("ul.styles input[type=radio]");
  ok((await page.locator("ul.styles input[type=radio]").count()) === 2, "los dos estilos aprendidos tienen que poder elegirse");
  ok((await page.locator("ul.styles input[type=radio]:checked").count()) === 1, "tiene que haber exactamente un estilo elegido");
  ok(/3 en «default»/.test(await page.locator("dl.kv").first().innerText()), "el resumen cuenta 3 referencias");
});

await step("lo que Kernel entiende: personajes, escenario, referencias inexistentes y palabras sin entender", async () => {
  await page.locator("#brief").fill("un caballero con capa roja y espada, y dos slimes verdes enemigos en un bosque de noche, estilo de la imagen 1 y colores de la imagen 2, como la imagen 3 y la imagen 4");
  await page.waitForFunction(() => /Esto es lo que entendió Kernel/.test(document.body.innerText), null, { timeout: 8000 });
  const t = await page.locator("main").innerText();
  ok(/La imagen 2 todavía no existe/.test(t), "la imagen 2 se quitó antes: tiene que avisar");
  ok(/Personaje/.test(t) && /Escenario/.test(t), "faltan el personaje o el escenario");
  ok(/Ropa: armadura/.test(t) && /\bbosque\b/.test(t) && /\bnoche\b/.test(t), `los rasgos que entendió el parser tienen que verse en español: ${t.slice(0, 400)}`);
  ok(!/\b(forest|night|armor|outfit|held|body|helmet)\b/.test(t), `quedaron identificadores técnicos en inglés: ${t.match(/\b(forest|night|armor|outfit|held|body|helmet)\b/)}`);
  ok(/Enemigo/.test(t), "el rol «enemigo» del slime no se muestra");
  ok(/imagen 4/.test(t) && !/La imagen 4 todavía no existe/.test(t), "la imagen 4 existe: no tiene que avisar que no");
  await page.locator("#brief").fill("la imagen 3 y la imagen 4");
  await page.waitForFunction(() => /no dice qué tomar/.test(document.body.innerText), null, { timeout: 8000 });
});

await step("ejemplos de descripción y vista previa", async () => {
  await page.getByRole("button", { name: /Un caballero con capa roja y espada en un bosque de noche/ }).click();
  ok(/caballero/.test(await page.locator("#brief").inputValue()), "el ejemplo no llenó la descripción");
  await page.waitForFunction(() => /Escenario/.test(document.body.innerText), null, { timeout: 8000 });
});

await step("cuestionario de plataforma: preguntas condicionales y plan honesto", async () => {
  const plat = (v) => page.locator(`input[name="q-platform"][value="${v}"]`);
  await plat("steam").check();
  await page.waitForSelector('input[name="q-dimension"]');
  await page.locator('input[name="q-dimension"][value="2d"]').check();
  await page.waitForFunction(() => /Proyecto de Godot/.test(document.querySelector(".plan")?.innerText || ""));
  const planSteam = await page.locator(".plan").innerText();
  ok(/Se puede producir/.test(planSteam) && !/Todavía no se puede producir/.test(planSteam), "con Steam el plan ya se puede producir (el exportador de Godot está verificado)");
  ok(/verificado/.test(planSteam) && /robot/.test(planSteam) && /placa de video/.test(planSteam), "el plan de Godot dice lo que se verificó y lo que el robot NO prueba");
  await plat("other").check();
  await page.waitForSelector('input[name="q-target"]');
  await plat("roblox").check();
  await page.waitForFunction(() => !document.querySelector('input[name="q-dimension"]') && /Se puede producir/.test(document.body.innerText));
  ok(/verificado/.test(await page.locator(".plan").innerText()) && /Roblox Studio/.test(await page.locator(".plan").innerText()), "el plan de Roblox debe mostrar su estado y lo que hace la persona");
  ok(await page.locator('input[name="q-target"]').count() === 0, "una respuesta que ya no aplica no queda colgada");
});

const abrirOpciones = async () => {                    // «Opciones» es un desplegable: se abre solo si está cerrado
  const d = page.locator("details", { has: page.locator("summary", { hasText: "Opciones" }) });
  if (!(await d.evaluate((x) => x.open))) await d.locator("summary").click();
};

await step("repintar antes de haber pintado nada: se repinta la referencia ELEGIDA (no la primera) y la elección se conserva", async () => {
  await abrirOpciones();
  await page.locator("#size").selectOption("256");
  ok((await page.locator("#project option").count()) === 1, "esta prueba necesita que todavía no exista ningún proyecto (crearlo es lo que rehacía la lista)");
  const n = await page.locator("#rep option").count();
  ok(n >= 2, `hacen falta al menos 2 referencias con píxeles para elegir la segunda: hay ${n}`);
  const valor = await page.locator("#rep option").nth(1).getAttribute("value");
  const numero = /\d+/.exec(await page.locator("#rep option").nth(1).innerText())[0];
  await page.locator("#rep").selectOption(valor);
  await page.locator("#repq").selectOption({ label: "Rápido (unos 25 s)" });
  await page.getByRole("button", { name: "Rehacer una referencia y compararla" }).click();
  await page.waitForFunction(() => [...document.querySelectorAll("ul.outputs li")].some((li) => /lado-a-lado-imagen\d+/.test(li.innerText)), null, { timeout: 150000 });
  const nombres = await page.locator("ul.outputs li").allInnerTexts();
  ok(nombres.some((x) => x.includes(`lado-a-lado-imagen${numero}`)), `se repintó otra referencia en vez de la elegida (imagen ${numero}): ${nombres.join(" | ")}`);
  ok((await page.locator("#rep").inputValue()) === valor, "después de repintar, el selector no puede volver a la primera referencia");
});

await step("pintar: trabajo con progreso, resultado y archivo del proyecto", async () => {
  await abrirOpciones();
  await page.locator("#size").selectOption("256");
  await page.getByRole("button", { name: "Crear imagen desde la descripción", exact: true }).click();
  await page.locator(".preview img").waitFor({ timeout: 120000 });
  await page.waitForFunction(() => { const i = document.querySelector(".preview img"); return i && i.complete && i.naturalWidth > 0; }, null, { timeout: 30000 });
  ok((await page.locator("ul.outputs li").count()) >= 1, "el archivo no aparece en la lista del proyecto");
  ok((await page.locator("#project option:checked").innerText()).includes("Pinturas rápidas"), "se crea el proyecto «Pinturas rápidas» solo");
  await shot("produccion-pintura");
});

const pickStyle = (name) => page.locator("ul.styles li", { hasText: name }).locator("input[type=radio]").check();
const repaint = async () => {
  await page.locator("#repq").selectOption({ label: "Rápido (unos 25 s)" });
  await page.getByRole("button", { name: "Rehacer una referencia y compararla" }).click();
};
const metricsText = () => page.locator(".kv").last().innerText();

await step("repintar con un estilo pixel: rejilla y colores, no trazos", async () => {
  await pickStyle("Pixel de prueba");
  await repaint();
  await page.waitForFunction(() => /Rejilla de píxeles/.test(document.body.innerText), null, { timeout: 150000 });
  const t = await metricsText();
  const ssim = /SSIM[^\n]*\n?\s*([0-9.]+)/.exec(t);
  ok(ssim && Number(ssim[1]) >= 0 && Number(ssim[1]) <= 1, `SSIM no válido: ${t}`);
  ok(/Colores usados\s*\n?\s*\d+/.test(t) && !/Trazos/.test(t), `un repintado pixel muestra rejilla y colores, no trazos: ${t}`);
  ok(/lado a lado|izquierda/.test(await page.locator("main").innerText()), "falta explicar qué es cada mitad");
  await shot("produccion-repintado-pixel");
});

await step("repintar con un estilo de trazos (control): trazos, no rejilla", async () => {
  await pickStyle("Óleo");
  await repaint();
  await page.waitForFunction(() => [...document.querySelectorAll("dl.kv dt")].some((d) => d.textContent === "Trazos"), null, { timeout: 150000 });
  const t = await metricsText();
  ok(/Trazos\s*\n?\s*\d+/.test(t) && !/Rejilla de píxeles/.test(t), `un repintado con trazos muestra la cantidad de trazos: ${t}`);
  await shot("produccion-repintado");
});

await step("producir todo sin haber elegido 2D, 3D o híbrido: lo hecho y lo omitido, sin inventar", async () => {
  await page.locator('input[name="q-platform"][value="steam"]').check();
  await page.waitForSelector('input[name="q-dimension"]');            // al cambiar de plataforma la dimensión queda sin responder a propósito
  ok(await page.locator('input[name="q-dimension"]:checked').count() === 0, "la dimensión no debería venir elegida");
  await page.getByRole("button", { name: "Crear imagen y proyecto para la plataforma" }).click();
  await page.waitForFunction(() => /Omitido/.test(document.body.innerText), null, { timeout: 150000 });
  const t = await page.locator("main").innerText();
  ok(/Hecho/.test(t) && /Pintura/.test(t), "no muestra la pintura hecha");
  ok(/No elegiste 2D, 3D o híbrido/.test(t), "no explica por qué se omitió el proyecto de Godot");
  ok(!/verificado con Godot/.test(t), "no se hizo ningún juego: no puede decir que se verificó");
  const wide = await page.evaluate(OVERFLOW);
  ok(wide.sw <= wide.cw + 1, `la lista de archivos del proyecto desborda la pantalla de escritorio: ${wide.sw} px de contenido en ${wide.cw} px`);
  await shot("produccion-producir");
});

// El juego de Godot de verdad (lento: pinta, verifica con el motor y exporta): solo si la prueba lo pide (KERNEL_UI_GODOT=1) y hay Godot.
if (process.env.KERNEL_UI_GODOT === "1") {
  await step("producir un juego de Godot desde la pantalla: se verifica con el motor y se exporta para web", async () => {
    await page.locator('input[name="q-platform"][value="other"]').check();
    await page.waitForSelector('input[name="q-target"]');
    await page.locator('input[name="q-target"][value="web"]').check();
    await page.locator('input[name="q-dimension"][value="hybrid"]').check();
    const opciones = page.locator("details", { has: page.locator("summary", { hasText: "Opciones" }) });
    if (!(await opciones.evaluate((d) => d.open))) await opciones.locator("summary").click();      // un paso anterior pudo dejarlas abiertas: no alternar a ciegas
    await page.locator("#quick").check();
    await page.getByRole("button", { name: "Crear imagen y proyecto para la plataforma" }).click();
    await page.waitForFunction(() => /verificado con Godot/.test(document.body.innerText) || /verificación con Godot falló/.test(document.body.innerText), null, { timeout: 900000 });
    const t = await page.locator("main").innerText();
    ok(/verificado con Godot: importa, pasa sus pruebas y un robot lo juega con la física real/.test(t), `no quedó verificado con el motor: ${t.slice(0, 600)}`);
    ok(/Proyecto de Godot/.test(t) && /híbrido/.test(t) && /Web/.test(t) && /exportado, no se ejecutó acá/.test(t), "falta el detalle del proyecto o de la exportación web (que no se ejecuta acá)");
    ok(await page.locator('a[download$="-godot-hybrid.zip"]').count() === 1, "el zip del proyecto tiene que poder descargarse");
    ok(await page.locator('a[download$="-godot-hybrid-web.zip"]').count() === 1, "el zip de la compilación web tiene que poder descargarse");
    await shot("produccion-godot");
  });
}

// ── Investigación (red falsa en el servidor)
await step("investigación: resumen de Roblox con porcentajes, estado y qué falta", async () => {
  await navTo("Investigación");
  await page.waitForSelector("ul.bars li", { timeout: 10000 });
  const t = await page.locator("main").innerText();
  ok(/12 juegos analizados/.test(t) && /estimación/.test(t) && /Qué falta \/ próxima mejora/.test(t), "faltan datos básicos del resumen");
  ok((await page.locator("ul.bars li").count()) >= 5, "pocas barras");
  ok((await page.locator(".bar[role=progressbar]").count()) >= 5, "las barras son progressbar con valor");
  ok(/implementado|parcial|no implementado|fuera del arquetipo/.test(t), "falta el estado de cada patrón");
});

await step("investigación de imágenes abiertas: se analiza en memoria, una fuente falla y se informa", async () => {
  await page.locator("#im-q").fill("paisaje");
  await page.locator("#src-artic").uncheck();
  await page.locator("#im-store").check();
  await page.getByRole("button", { name: "Buscar y analizar" }).click();
  await page.waitForFunction(() => /Las imágenes se analizan en memoria y no se guardan/.test(document.body.innerText), null, { timeout: 60000 });
  const t = await page.locator("main").innerText();
  ok(/Paisaje 1/.test(t) && /CC0/.test(t) && /Ana Pintora/.test(t), "falta la obra con licencia y autora");
  ok(/No se pudo analizar/.test(t), "la imagen que no se pudo bajar tiene que figurar como error de esa fila");
  ok(!/Paisaje 3/.test(t), "una obra con licencia no abierta no se consulta");
  ok(/Guardado como imagen 1/.test(t), "no dice dónde guardó los rasgos");
  ok((await page.locator("#toasts .toast.bad").count()) === 0, `la búsqueda terminó bien y no puede dejar un aviso de error: ${await page.locator("#toasts .toast.bad").allInnerTexts()}`);
  ok(/Estilo \(estimado\): (Pictórico|Suave|Plano|Línea|Pixel art|Sombreado en bloques|indeterminado)/.test(t), `el estilo estimado tiene que verse con palabras de la interfaz, no como identificador del análisis: ${t.slice(0, 400)}`);
  ok((await page.locator("main img").count()) === 0, "la investigación no muestra ni guarda píxeles");
  ok(!(await page.evaluate(() => window.__xss)), "un título hostil se ejecutó como HTML");
  await shot("investigacion");
});

await step("investigación: una fuente que prohíbe las consultas automáticas (robots.txt) se explica con palabras y no rompe lo que sí se encontró", async () => {
  await page.locator("#src-openverse").check();
  await page.locator("#im-store").uncheck();
  await page.getByRole("button", { name: "Buscar y analizar" }).click();
  await page.waitForFunction(() => /Openverse no permite consultas automáticas/.test(document.body.innerText), null, { timeout: 60000 });
  await page.waitForTimeout(500);
  const t = await page.locator("main").innerText();
  ok(/robots\.txt/.test(t) && /Agregar desde un enlace/.test(t), "el aviso tiene que decir por qué y qué hacer en cambio");
  ok(/Paisaje 1/.test(t), "las obras de la otra fuente tienen que seguir apareciendo");
  ok((await page.locator("#toasts .toast.bad").count()) === 0, `una fuente que no contesta no es un error de la pantalla: ${await page.locator("#toasts .toast.bad").allInnerTexts()}`);
  ok(!/No se encontró nada/.test(t), "con una fuente que sí contestó, el aviso de «nada» no corresponde: había obras");
  // Solo la fuente que se niega: no se puede decir «no se encontró nada» (no se buscó en ningún lado); alcanza con explicar por qué.
  await page.locator("#src-cleveland").uncheck();
  await page.locator("#src-artic").uncheck();
  await page.getByRole("button", { name: "Buscar y analizar" }).click();
  await page.waitForFunction(() => /Openverse no permite consultas automáticas/.test(document.body.innerText), null, { timeout: 60000 });   // al tocar el botón se vacía el resultado anterior: este texto es el de la búsqueda nueva
  await page.waitForTimeout(500);
  const solo = await page.locator("main").innerText();
  ok(/Openverse no permite consultas automáticas/.test(solo), "tiene que seguir explicando por qué");
  ok(!/No se encontró nada/.test(solo), "si ninguna fuente contestó no se puede afirmar que «no se encontró nada»");
  ok(!/Paisaje 1/.test(solo), "la búsqueda anterior no puede quedar en pantalla");
  await page.locator("#src-cleveland").check();
  await page.locator("#src-artic").check();
  await page.locator("#src-openverse").uncheck();
  await page.getByRole("button", { name: "Buscar y analizar" }).click();                  // de vuelta a las fuentes que sí contestan: los pasos que siguen usan esas obras
  await page.waitForFunction(() => /Paisaje 1/.test(document.body.innerText), null, { timeout: 60000 });
});

await step("investigación: «Agregar como referencia» manda la obra con su licencia, su autora y su página, y avisa cómo quedó (solo en las que se pudieron analizar)", async () => {
  let enviado = null;
  await page.route("**/api/datasets/*/items/url", async (route) => {
    enviado = { url: route.request().url(), body: route.request().postDataJSON() };
    await route.fulfill({ status: 201, contentType: "application/json", body: JSON.stringify({ new: true, item: { label: "imagen 9" } }) });
  });
  const boton = (titulo) => page.locator("article.card", { hasText: titulo }).getByRole("button", { name: "Agregar como referencia" });
  ok((await boton("Paisaje 1").count()) === 1, "la obra analizada tiene que ofrecer «Agregar como referencia»");
  ok((await boton("Paisaje 2").count()) === 0, "la obra que no se pudo bajar no puede ofrecer agregarla");
  await boton("Paisaje 1").click();
  await toast(/Agregada como imagen 9/).waitFor({ timeout: 8000 });
  ok(enviado && /\/api\/datasets\/[^/]+\/items\/url$/.test(enviado.url), `no llamó a items/url: ${JSON.stringify(enviado)}`);
  ok(enviado.body.url === "https://museo.test/obra/1" && enviado.body.license === "CC0" && /Ana Pintora/.test(enviado.body.author || ""), `faltan la página, la licencia o la autora: ${JSON.stringify(enviado.body)}`);
  ok(/Ya es imagen 9/.test(await boton("Paisaje 1").innerText().catch(() => "")) || (await page.locator("article.card", { hasText: "Paisaje 1" }).innerText()).includes("Ya es imagen 9"), "el botón tiene que decir cómo quedó");
  await page.unroute("**/api/datasets/*/items/url");
});

// ── Ajustes
await step("ajustes: guardar el límite de subida y rechazar valores inválidos", async () => {
  await navTo("Ajustes");
  await page.waitForSelector("#set-upload");
  await page.locator("#set-upload").fill("30");
  await page.locator("#set-upload").dispatchEvent("change");
  await toast(/Guardado/).waitFor({ timeout: 8000 });
  ok((await api("/api/settings")).max_upload_mb === 30, "no se guardó en el servidor");
  expectHttp(/^400 .*\/api\/settings$/);
  await page.locator("#set-upload").fill("5000");
  await page.locator("#set-upload").dispatchEvent("change");
  await page.locator("#toasts .toast.bad").first().waitFor({ timeout: 8000 });
  ok((await api("/api/settings")).max_upload_mb === 30, "un valor inválido no tiene que guardarse");
  ok((await page.locator("#set-upload").inputValue()) === "30", "el campo vuelve al valor válido");
});

await step("ajustes: diagnóstico de la máquina con estado de cada pieza", async () => {
  await page.waitForSelector("ul.tools li");
  const t = await page.locator("main").innerText();
  ok(/Pintar con pinceles propios/.test(t) && /numpy/.test(t) && /núcleos/.test(t), "falta el diagnóstico");
  ok((await page.locator("ul.tools li .sr-only", { hasText: /^disponible$/ }).count()) >= 5, "cada pieza dice (también para lectores de pantalla) si está disponible");
});

await step("ajustes: «Armar el informe» arma un zip con el registro y los datos de la máquina, lo ofrece para bajar y no lleva la clave", async () => {
  await navTo("Ajustes");
  await page.locator("#set-report").click();
  await page.locator("#set-report-download").waitFor();
  const href = await page.locator("#set-report-download").getAttribute("href");
  ok(/^\/api\/report\/informe-\d{8}-\d{6}\.zip$/.test(href), `dirección inesperada: ${href}`);
  const res = await page.evaluate(async (u) => {
    const r = await fetch(u, { credentials: "same-origin" });
    const b = new Uint8Array(await r.arrayBuffer());
    return { status: r.status, type: r.headers.get("content-type"), magic: [b[0], b[1]], size: b.length };
  }, href);
  ok(res.status === 200 && res.type === "application/zip" && res.magic[0] === 0x50 && res.magic[1] === 0x4b && res.size > 200, `no es un zip: ${JSON.stringify(res)}`);
  const txt = await page.locator("#set-report-out").innerText();
  ok(/sistema\.json/.test(txt) && /registro\.txt/.test(txt) && /LEEME\.txt/.test(txt), `faltan los archivos del informe: ${txt}`);
  ok(/No lleva tus imágenes originales ni tu clave/.test(await page.locator("main").innerText()), "tiene que decir qué NO lleva");
});

await step("tema oscuro: cambia colores y se recuerda", async () => {
  await page.locator(".seg button", { hasText: "Oscuro" }).click();
  await page.waitForFunction(() => document.documentElement.dataset.theme === "dark");
  const bg = await page.evaluate(() => getComputedStyle(document.body).backgroundColor);
  ok(bg === "rgb(19, 20, 24)", `fondo oscuro inesperado: ${bg}`);
  ok((await api("/api/settings")).theme === "dark", "el tema no se guardó");
  await shot("ajustes-oscuro");
  await page.reload();
  await page.waitForSelector("#shell:not([hidden])");
  ok((await page.evaluate(() => document.documentElement.dataset.theme)) === "dark", "el tema oscuro no sobrevive a recargar");
  await page.locator(".seg button", { hasText: "Claro" }).click();
  await page.waitForFunction(() => document.documentElement.dataset.theme === "light");
});

await step("cambio de idioma: toda la interfaz pasa a inglés y vuelve", async () => {
  await page.locator(".seg button", { hasText: "English" }).click();
  await page.waitForFunction(() => document.querySelector("main h1")?.textContent === "Settings", null, { timeout: 8000 });
  ok((await page.locator("html").getAttribute("lang")) === "en", "html lang");
  const nav = (await page.locator("#nav a").allInnerTexts()).map((s) => s.trim());
  ok(JSON.stringify(nav) === JSON.stringify(["Game", "Characters", "Academy", "Styles", "Research", "Settings"]), `navegación en inglés: ${nav}`);
  ok((await page.locator("#jobs-btn").innerText()).includes("Jobs"), "el botón de trabajos sigue en español");
  ok((await api("/api/settings")).lang === "en", "el idioma no se guardó en el servidor");
  for (const [name, h1] of [["Characters", "My characters"], ["Styles", "Styles"], ["Research", "Research"]]) {
    await navTo(name);
    await page.waitForFunction((x) => document.querySelector("main h1")?.textContent === x, h1);
    const body = await page.locator("main").innerText();
    ok(!/Todavía|Elegí|Subí|Soltá|Investigar\b|Aprender/.test(body), `quedó texto en español en ${name}: ${body.match(/Todavía|Elegí|Subí|Soltá|Investigar\b|Aprender/)}`);
  }
  await shot("ingles-produccion");
  await navTo("Settings");
  await page.locator(".seg button", { hasText: "Español" }).click();
  await page.waitForFunction(() => document.querySelector("main h1")?.textContent === "Ajustes");
  ok((await api("/api/settings")).lang === "es", "volver a español no se guardó");
});

await step("bandeja de trabajos: lista lo hecho y se cierra con Esc devolviendo el foco", async () => {
  await page.locator("#jobs-btn").click();
  const tray = page.locator("#tray");
  await tray.waitFor({ state: "visible" });
  const t = await tray.innerText();
  ok(/Listo/.test(t) && /Aprender estilo/.test(t) && /Crear imagen|Pintar/.test(t), `la bandeja no lista los trabajos: ${t.slice(0, 200)}`);
  ok((await page.locator("#jobs-btn").getAttribute("aria-expanded")) === "true", "aria-expanded");
  await page.keyboard.press("Escape");
  await tray.waitFor({ state: "hidden" });
  ok(await page.evaluate(() => document.activeElement?.id === "jobs-btn"), "el foco vuelve al botón");
});

await step("al abrir la página no llueven avisos de trabajos viejos", async () => {
  await page.reload();
  await page.waitForSelector("#shell:not([hidden])");
  await page.waitForFunction(() => document.querySelectorAll("#tray-list li").length > 0, null, { timeout: 15000 });   // la lista de trabajos ya llegó
  await page.waitForTimeout(1200);
  ok((await page.locator("#toasts .toast").count()) === 0, `había ${await page.locator("#toasts .toast").count()} avisos de trabajos de antes`);
});

await step("un trabajo lanzado desde afuera (consola o Claude) avisa al terminar", async () => {
  const caps = (await api("/api/capsules")).capsules;
  const r = await desk.request.post(`${BASE}/api/jobs`, { headers: { "X-Kernel": "1", Origin: BASE }, data: { kind: "fit", title: "Desde afuera", params: { dataset: "default", seqs: [1], name: "Hecho desde afuera" } } });
  ok(r.status() === 202 || r.status() === 201, `el servidor no aceptó el trabajo: ${r.status()}`);
  await toast(/Desde afuera: Listo/).waitFor({ timeout: 40000 });
  ok((await api("/api/capsules")).capsules.length === caps.length + 1, "el trabajo no dejó su estilo");
});

await step("teclado: el enlace «Saltar al contenido» lleva al contenido", async () => {
  await page.goto("about:blank");
  await page.goto(`${BASE}/#/produce`);
  await page.waitForSelector("#shell:not([hidden])");
  await page.keyboard.press("Tab");
  ok(await page.evaluate(() => document.activeElement?.classList.contains("skip")), "el primer Tab tiene que ir al enlace de salto");
  await page.keyboard.press("Enter");
  ok(await page.evaluate(() => document.activeElement?.id === "main"), "Enter tiene que mover el foco al contenido");
});

for (const view of ["characters", "produce", "train", "research", "settings"]) {
  await step(`accesibilidad (${view}): nombres, alt, ids, puntos de referencia`, async () => {
    await page.goto(`${BASE}/#/${view}`);
    await page.waitForSelector("#shell:not([hidden]) main h1");
    await page.waitForTimeout(700);
    const bad = await page.evaluate(AUDIT);
    ok(bad.length === 0, bad.join("\n"));
  });
}

await step("capturas finales de escritorio", async () => {
  await page.goto(`${BASE}/#/produce`);
  await page.waitForSelector("ul.styles input[type=radio]");
  await page.locator("#brief").fill("un caballero con capa roja y espada, y dos slimes verdes enemigos en un bosque de noche, estilo de la imagen 1");
  await page.waitForFunction(() => /Esto es lo que entendió Kernel/.test(document.body.innerText));
  await page.waitForTimeout(500);
  await shot("produccion");
  await navTo("Investigación");
  await page.waitForSelector("ul.bars li");
  await shot("investigacion-resumen");
  await navTo("Ajustes");
  await page.waitForSelector("ul.tools li");
  await shot("ajustes");
});

// ── Mis personajes: crear, subir, corregir, pedir en palabras, entrenar y mirar el procedimiento
const charThumbs = () => page.locator("ul.thumbs button.thumb").count();
const openDialog = () => page.locator("dialog[open]");
await step("mis personajes: crear, subir dos imágenes y quedan guardadas al recargar", async () => {
  await page.goto(`${BASE}/#/characters`);
  await page.click("#new-character");
  await openDialog().locator("input[type=text]").fill("Arel de prueba");
  await openDialog().getByRole("button", { name: "Crear" }).click();
  await page.waitForSelector("#add-images");
  ok(/#\/characters\/c_/.test(page.url()), `no abrió la ficha: ${page.url()}`);
  ok((await page.locator("#train-btn").isDisabled()), "sin imágenes no se puede entrenar");
  await page.setInputFiles("#char-files", [img("heroe_1.png"), img("heroe_2.png")]);
  await page.waitForFunction(() => document.querySelectorAll("ul.thumbs button.thumb").length === 2, null, { timeout: 60000 });
  await toast(/Se agregaron 2 imágenes/).waitFor({ timeout: 10000 });
  await page.reload();
  await page.waitForFunction(() => document.querySelectorAll("ul.thumbs button.thumb").length === 2, null, { timeout: 15000 });
  ok((await page.locator("#add-images").innerText()).includes("Agregar más"), "con imágenes el botón dice «Agregar más»");
  ok((await page.locator("main").innerText()).includes("2 imágenes"), "falta la cuenta de imágenes");
});

await step("mis personajes: la tarjeta «Réplica de una imagen» ofrece hacerla por cada imagen", async () => {
  await page.locator("#replica-card").waitFor({ state: "visible", timeout: 15000 });
  await page.waitForFunction(() => document.querySelectorAll("#replica-card .replica-row").length === 2, null, { timeout: 15000 });
  ok((await page.locator("#replica-card h2").innerText()).includes("Réplica de una imagen"), "falta el título de la réplica");
  ok((await page.locator("#replica-card .replica-go").count()) === 2, "un botón «Hacer la réplica» por imagen");
  ok((await page.locator("#replica-card").innerText()).includes("también los malos"), "la tarjeta dice que muestra los números malos");
  ok((await page.locator("#replica-card #more-views").count()) === 1, "falta «Buscar más vistas»");
  const urlPersonaje = page.url();
  await page.locator("#replica-card #more-views").click();
  await page.waitForFunction(() => location.hash === "#/research" && document.querySelector("#im-q") && document.querySelector("#im-q").value.includes("character design sheet"), null, { timeout: 10000 });
  ok(true, "«Buscar más vistas» lleva a Investigación con la búsqueda armada (sin buscar sola)");
  // la galería se llena DESPUÉS de pedir /api/styles/measured: el contenedor existe vacío desde el primer cuadro. Leer el texto apenas existe era una carrera real (con la máquina cargada
  // perdió a los 139 ms y los 7 pasos que siguen fallaron en cascada). Ahora la respuesta se demora A PROPÓSITO (como en el paso de la ficha) y se espera a que llegue: la prueba falla siempre
  // si alguien vuelve a leer antes de tiempo, y pasa siempre si espera.
  const medidos = /\/api\/styles\/measured/;
  await page.route(medidos, async (route) => { await new Promise((r) => setTimeout(r, 700)); try { await route.continue(); } catch { /* la página ya siguió de largo (un paso que falló): no hay nada que continuar */ } });
  try {
    await page.goto(page.url().split("#")[0] + "#/train");
    await page.locator("#styles-measured").waitFor({ state: "attached", timeout: 10000 });
    ok((await page.locator("#styles-measured").innerText()).length <= 10, "con la respuesta demorada la galería todavía está vacía (si no, la demora no se aplicó y esta prueba no prueba nada)");
    await page.waitForFunction(() => !!document.querySelector("#styles-measured .measured-style, #styles-measured p.empty"), null, { timeout: 15000 });
    ok((await page.locator("#styles-measured").innerText()).length > 10, "la galería de estilos medidos dice algo");
  } finally {
    await page.unroute(medidos);
  }
  await page.goto(urlPersonaje);
  await page.locator("#replica-card").waitFor({ state: "visible", timeout: 15000 });
});

await step("mis personajes: la réplica avisa cuando el sello «sin ver la imagen» corrió dentro de la app (Android) y no lo dice cuando corrió en otro proceso", async () => {
  // respuesta armada a mano (no hay réplica hecha en este servidor): lo que se mide es lo que la interfaz DICE según el modo, con su control negativo
  const info = (modo) => ({ done: true, kind: "pixel", strokes: 321, final: { raw_de5_pct: 98.7, silhouette_iou: 1, one_cell_ratio: 0.92 }, gates: { verify_sin_imagen: true }, files: ["replica_comparacion.png", "nuevo_comparacion.png"],
    verify: { ok: true, modo, runs: {}, same: true, scan: [], archivos_ajenos_abiertos: [] }, nuevo: { hecho: true, ok: true, sello_modo: modo } });
  const ruta = /\/api\/characters\/c_[0-9a-z]+\/images\/\d+\/replica$/;
  const pngs = /\/api\/characters\/c_[0-9a-z]+\/images\/\d+\/replica\/[a-z_]+\.png$/;           // las imágenes de la respuesta armada a mano no existen en este servidor: sin esto el navegador anota un 400 por cada una
  const uno = Buffer.from("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==", "base64");
  await page.route(pngs, (route) => route.fulfill({ status: 200, contentType: "image/png", body: uno }));
  const texto = async () => ({ hechos: await page.locator("#replica-card .replica-facts").first().innerText(), nuevo: await page.locator('#replica-card .replica-extra-out[data-modo="nuevo"]').first().innerText() });
  try {
    for (const [modo, dentro] of [["en este proceso (acá no se puede lanzar otro Python)", true], ["proceso aparte", false]]) {
      await page.route(ruta, (route) => route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(info(modo)) }));
      await page.reload();
      await page.waitForFunction(() => document.querySelector("#replica-card .replica-facts"), null, { timeout: 15000 });
      const t = await texto();
      ok(t.hechos.includes("repetida sin ver la imagen ✓"), `la verificación tiene que figurar como pasada: ${t.hechos}`);
      ok(t.hechos.includes("dentro de la app") === dentro, `el aviso «dentro de la app» ${dentro ? "tiene que estar" : "NO tiene que estar"} en la repetición (${modo}): ${t.hechos}`);
      ok(t.nuevo.includes("(dentro de la app)") === dentro, `el aviso «dentro de la app» ${dentro ? "tiene que estar" : "NO tiene que estar"} en el personaje nuevo (${modo}): ${t.nuevo}`);
      // capturas de lo que VE la persona (escritorio y, con el aviso, también en pantalla de celular): un texto largo no puede desbordar la tarjeta
      const tarjeta = page.locator("#replica-card");
      await tarjeta.scrollIntoViewIfNeeded();
      await tarjeta.screenshot({ path: path.join(SHOTS, `pc-replica-${dentro ? "dentro-de-la-app" : "otro-proceso"}.png`) });
      if (dentro) {
        const v = page.viewportSize() || { width: 1280, height: 900 };
        await page.setViewportSize({ width: 390, height: 844 });
        await tarjeta.scrollIntoViewIfNeeded();
        const cuadro = await tarjeta.boundingBox();
        ok(cuadro && cuadro.width <= 390, `la tarjeta de la réplica no tiene que desbordar una pantalla de celular (ancho ${cuadro && cuadro.width})`);
        ok(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1), "la página no tiene que salirse de lado en una pantalla de celular con el aviso largo");
        await tarjeta.screenshot({ path: path.join(SHOTS, "celular-replica-dentro-de-la-app.png") });
        await page.setViewportSize(v);
      }
      await page.unroute(ruta);
    }
  } finally {
    await page.unroute(ruta);
    await page.unroute(pngs);
  }
  await page.reload();
  await page.locator("#replica-card").waitFor({ state: "visible", timeout: 15000 });
});

await step("mis personajes: la ficha aparece ya armada (nada se corre debajo del dedo)", async () => {
  // con la respuesta demorada: un botón dibujado antes que los datos se corre cuando llegan, y el toque cae en otro lado
  const ficha = /\/api\/characters\/c_[0-9a-z]+$/;
  await page.route(ficha, async (route) => { await new Promise((r) => setTimeout(r, 1500)); await route.continue(); });
  try {
    await page.reload();
    const add = page.locator("#add-images");
    await add.waitFor({ state: "visible", timeout: 15000 });
    const antes = await add.boundingBox();
    await page.waitForTimeout(2500);
    const despues = await add.boundingBox();
    ok(Math.abs(antes.x - despues.x) < 2 && Math.abs(antes.y - despues.y) < 2, `el botón de agregar se corrió de ${antes.x},${antes.y} a ${despues.x},${despues.y}`);
    ok((await charThumbs()) === 2, "con los datos puestos, las 2 imágenes tienen que estar");
  } finally {
    await page.unroute(ficha);
  }
});

await step("mis personajes: una repetida no suma y un archivo que no es imagen se ignora", async () => {
  await page.setInputFiles("#char-files", [img("heroe_1.png")]);
  await toast(/1 ya estaba/).waitFor({ timeout: 15000 });
  await page.setInputFiles("#char-files", [img("nota.txt")]);
  await toast(/no son imágenes/).waitFor({ timeout: 10000 });
  ok((await charThumbs()) === 2, "no tenía que cambiar la cantidad");
});

await step("mis personajes: el editor muestra qué vio y deja corregir la silueta", async () => {
  await page.locator("ul.thumbs button.thumb").first().click();
  await page.waitForFunction(() => /Kernel la ve/.test(document.querySelector("dialog[open]")?.innerText || ""), null, { timeout: 180000 });
  await openDialog().locator('button[data-tab="mask"]').click();
  await openDialog().locator("#edit-save").click();
  await toast(/No cambiaste nada|Corrección guardada/).waitFor({ timeout: 10000 });
  await clearToasts(page);
  await page.screenshot({ path: path.join(SHOTS, "pc-personaje-editor.png") });
  await page.keyboard.press("Escape");
  await openDialog().waitFor({ state: "detached" });
});

await step("mis personajes: el pedido en palabras se entiende antes de entrenar (modo Estudio)", async () => {
  await page.locator('input[name="train-mode"][value="estudio"]').check();
  await page.locator("#brief-train").fill("brazo izquierdo de metal, saltando");
  await page.waitForFunction(() => /Entendí: /.test(document.querySelector("main").innerText), null, { timeout: 10000 });
  ok(/brazo izquierdo de metal/.test(await page.locator("main").innerText()), "no muestra lo entendido");
  await shot("personaje-ficha");
});

await step("mis personajes: Estudio (rápida) rehace la imagen mirándola, la pone en otra pose y la anima", async () => {
  await page.locator('input[name="train-quality"][value="rapida"]').check();
  await page.click("#train-btn");
  await page.waitForFunction(() => location.hash.includes("/runs/"), null, { timeout: 900000 });
  await page.waitForSelector("section[data-section=anim]", { timeout: 60000 });
  const secs = await page.locator("section[data-section]").evaluateAll((l) => l.map((s) => s.dataset.section));
  for (const s of ["recon", "pose", "anim"]) ok(secs.includes(s), `falta la sección ${s}: ${secs}`);
  await page.waitForFunction(() => [...document.querySelectorAll("main img")].every((i) => i.complete && i.naturalWidth > 0), null, { timeout: 60000 });
  const sim = await page.locator(".similarity").first().innerText();
  ok(/de parecido con tu imagen/.test(sim) && parseFloat(sim.replace(",", ".")) > 70, `parecido raro: ${sim}`);
  await shot("personaje-resultado");
});

await step("mis personajes: «Procedimiento» trazo por trazo y paso a paso", async () => {
  await page.locator("section[data-section=recon] button[data-proc]").click();
  await page.waitForFunction(() => /Trazo \d/.test(document.querySelector("dialog[open]")?.innerText || ""), null, { timeout: 30000 });
  const range = openDialog().locator("input[type=range]");
  const max = Number(await range.getAttribute("max"));
  ok(max > 500, `muy pocos trazos: ${max}`);
  const pixels = () => page.evaluate(() => document.querySelector("dialog[open] .proc-canvas").toDataURL());
  await range.fill("50");
  await page.waitForTimeout(600);
  const early = await pixels();
  await range.fill(String(max));
  await page.waitForTimeout(900);
  ok(early !== (await pixels()), "el lienzo no cambia al avanzar los trazos");
  await page.click("#proc-play");
  await page.waitForTimeout(1200);
  const now = Number(await range.inputValue());
  ok(now > 0 && now < max, `«Reproducir» no avanza desde el principio: ${now} de ${max}`);
  await page.screenshot({ path: path.join(SHOTS, "pc-personaje-trazos.png") });
  await openDialog().locator('button[data-tab="steps"]').click();
  await page.click("#proc-next");
  ok(/Paso 2 de \d+/.test(await openDialog().innerText()), "los pasos no avanzan");
  await page.keyboard.press("Escape");
  await openDialog().waitFor({ state: "detached" });
});

await step("mis personajes: tocar la imagen de la pose la abre grande con «Procedimiento»", async () => {
  await page.locator("section[data-section=pose] button.shot").click();
  await page.locator("#lightbox-proc").click();
  await page.waitForFunction(() => document.querySelectorAll("dialog[open]").length === 2);
  await page.keyboard.press("Escape");
  await page.keyboard.press("Escape");
  await page.waitForFunction(() => document.querySelectorAll("dialog[open]").length === 0);
});

await step("mis personajes: la lista muestra la tarjeta con su resultado", async () => {
  await page.goto(`${BASE}/#/characters`);
  await page.waitForFunction(() => { const i = document.querySelector(".char-card img"); return i && i.complete && i.naturalWidth > 0; }, null, { timeout: 30000 });
  ok((await page.locator(".char-card", { hasText: "Arel de prueba" }).count()) === 1, "falta la tarjeta");
  await shot("personajes-lista");
});
await step("mis personajes: «Obra nueva» (lo normal) entiende el pedido y dibuja desde la ficha, sin mirar la imagen", async () => {
  await page.locator(".char-card", { hasText: "Arel de prueba" }).click();
  await page.waitForSelector("#train-btn");
  await page.locator('input[name="train-mode"][value="obra"]').check();
  ok(/obra/i.test(await page.locator("#train-btn").innerText()), `el botón no dice «obra»: ${await page.locator("#train-btn").innerText()}`);
  await page.locator("#brief-train").fill("que corra, con ropa azul");
  await page.waitForFunction(() => /Entendí: /.test(document.querySelector("main").innerText), null, { timeout: 15000 });
  ok(/corr/i.test(await page.locator("main").innerText()), "no muestra que entendió «que corra»");
  await shot("personaje-ficha-obra");
  await page.locator('input[name="train-quality"][value="rapida"]').check();
  await page.click("#train-btn");
  await page.waitForFunction(() => location.hash.includes("/runs/"), null, { timeout: 900000 });
  await page.waitForSelector("section[data-section=report]", { timeout: 120000 });
  const secs = await page.locator("section[data-section]").evaluateAll((l) => l.map((s) => s.dataset.section));
  for (const s of ["see", "style", "plan", "obra", "anim", "edit", "report"]) ok(secs.includes(s), `falta la sección ${s}: ${secs}`);   // con pedido de cambios: la edición reemplaza a las variantes
  ok((await page.locator(".similarity").count()) === 0, "la obra nueva no se presenta con un «% de parecido» (eso es del modo Estudio)");
  await page.waitForFunction(() => [...document.querySelectorAll("main img")].every((i) => i.complete && i.naturalWidth > 0), null, { timeout: 60000 });
  const body = await page.locator("main").innerText();
  ok(/Obra nueva/.test(body) && /Informe de la corrida/.test(body), "falta el título de la obra o el informe");
  ok(/no recibió ninguna imagen/.test(body), "el informe tiene que decir que el generador no recibió la imagen");
  await shot("personaje-obra");
});

await step("mis personajes: el procedimiento de la obra nueva se ve pincelada a pincelada", async () => {
  await page.locator("section[data-section=obra] button[data-proc]").click();
  await page.waitForFunction(() => /Trazo \d/.test(document.querySelector("dialog[open]")?.innerText || ""), null, { timeout: 30000 });
  const range = openDialog().locator("input[type=range]");
  const max = Number(await range.getAttribute("max"));
  ok(max > 100, `muy pocos trazos: ${max}`);
  const pixels = () => page.evaluate(() => document.querySelector("dialog[open] .proc-canvas").toDataURL());
  await range.fill("20");
  await page.waitForTimeout(500);
  const early = await pixels();
  await range.fill(String(max));
  await page.waitForTimeout(900);
  ok(early !== (await pixels()), "el lienzo no cambia al avanzar los trazos");
  await page.screenshot({ path: path.join(SHOTS, "pc-obra-trazos.png") });
  await page.keyboard.press("Escape");
  await openDialog().waitFor({ state: "detached" });
});

await collectCsp(page, "pc");

// ───────────────────────── celular
const phone = await browser.newContext({ ...devices["Pixel 7"], locale: "es-AR" });
await phone.addInitScript(INIT);
const mp = await phone.newPage();
mp.setDefaultTimeout(15000);
watch(mp, "celular");
// celular: la navegación es fija abajo, así que se captura la pantalla tal cual se ve (arriba y, si hace falta, más abajo), no la página entera
const mshot = async (n, y = 0) => { await clearToasts(mp); await mp.evaluate((v) => window.scrollTo(0, v), y); await mp.waitForTimeout(150); await mp.screenshot({ path: path.join(SHOTS, `celular-${n}.png`) }); };

await step("celular: barra de navegación abajo, sin desborde horizontal en ninguna sección", async () => {
  await mp.goto(`${BASE}/#/produce`);
  await mp.waitForSelector("#shell:not([hidden]) main h1");
  const nav = await mp.locator("#nav").boundingBox();
  const vh = mp.viewportSize().height;
  ok(nav && Math.abs(nav.y + nav.height - vh) <= 2, `la navegación tiene que quedar pegada abajo: ${JSON.stringify(nav)} (alto ${vh})`);
  for (const v of ["characters", "produce", "train", "research", "settings"]) {
    await mp.goto(`${BASE}/#/${v}`);
    await mp.waitForSelector("main h1");
    await mp.waitForTimeout(600);
    const o = await mp.evaluate(OVERFLOW);
    ok(o.sw <= o.cw + 1, `desborde horizontal en ${v}: contenido ${o.sw} px en una pantalla de ${o.cw} px`);
  }
});

await step("celular: la ficha y el resultado de un personaje, sin desborde", async () => {
  await mp.goto(`${BASE}/#/characters`);
  await mp.locator(".char-card").first().tap();
  await mp.waitForSelector("#train-btn");
  await mp.waitForFunction(() => document.querySelectorAll("ul.thumbs button.thumb").length === 2);
  let o = await mp.evaluate(OVERFLOW);
  ok(o.sw <= o.cw + 1, `la ficha desborda: ${o.sw}/${o.cw}`);
  await mshot("personaje-ficha");
  await mp.locator(".run-card").first().tap();
  await mp.waitForSelector("section[data-section=anim]", { timeout: 30000 });
  await mp.waitForTimeout(500);
  o = await mp.evaluate(OVERFLOW);
  ok(o.sw <= o.cw + 1, `el resultado desborda: ${o.sw}/${o.cw}`);
  await mshot("personaje-resultado");
  await mp.locator("section[data-section=obra] button[data-proc]").tap();
  await mp.waitForFunction(() => /Trazo \d/.test(document.querySelector("dialog[open]")?.innerText || ""), null, { timeout: 30000 });
  const box = await mp.locator("dialog[open]").boundingBox();
  ok(box && box.width <= mp.viewportSize().width + 1, `el procedimiento no entra en la pantalla: ${box?.width}`);
  await mp.screenshot({ path: path.join(SHOTS, "celular-personaje-procedimiento.png") });
  await mp.keyboard.press("Escape");
});

await step("celular: tocar para elegir miniaturas, diálogo de detalle ajustado a la pantalla", async () => {
  await mp.goto(`${BASE}/#/train`);
  await mp.waitForSelector("button.thumb");
  await mp.locator("button.thumb").first().tap();
  ok((await mp.locator("button.thumb").first().getAttribute("aria-pressed")) === "true", "el toque no eligió la miniatura");
  await mp.locator("button[aria-label^='Detalles de']").first().tap();
  const dlg = mp.getByRole("dialog");
  await dlg.waitFor();
  const box = await dlg.boundingBox();
  const vw = mp.viewportSize().width;
  ok(box && box.x >= 0 && box.x + box.width <= vw + 1, `el diálogo se sale de la pantalla: ${JSON.stringify(box)} (ancho ${vw})`);
  await mp.keyboard.press("Escape");
  await dlg.waitFor({ state: "detached" });
  await mshot("entrenamiento");
});

await step("celular: producción y ajustes (capturas) y bandeja como hoja inferior", async () => {
  await mp.goto(`${BASE}/#/produce`);
  await mp.waitForSelector("ul.styles input[type=radio]");
  await mp.locator("#brief").fill("una princesa de pelo largo con corona y un zorro naranja en una aldea al atardecer");
  await mp.waitForFunction(() => /Esto es lo que entendió Kernel/.test(document.body.innerText));
  await mshot("produccion");
  await mshot("produccion-2", 1400);
  await mp.locator("#jobs-btn").tap();
  const tray = await mp.locator("#tray").boundingBox();
  const nav = await mp.locator("#nav").boundingBox();
  ok(tray && nav && tray.y + tray.height <= nav.y + 2, `la bandeja no tiene que tapar la navegación: ${JSON.stringify({ tray, nav })}`);
  await mshot("bandeja");
  await mp.keyboard.press("Escape");
  await mp.goto(`${BASE}/#/settings`);
  await mp.waitForSelector("ul.tools li");
  await mshot("ajustes");
  const bad = await mp.evaluate(AUDIT);
  ok(bad.length === 0, bad.join("\n"));
});
await collectCsp(mp, "celular");
await phone.close();

// ───────────────────────── dentro de la app de Android: WebView con el puente `window.KernelAndroid` (acá simulado; la prueba real corre en el emulador)
const droidCtx = await browser.newContext({ viewport: { width: 412, height: 860 }, locale: "es-AR", hasTouch: true, isMobile: true });
await droidCtx.addInitScript(INIT);
await droidCtx.addInitScript(() => {
  window.__droid = [];
  window.KernelAndroid = {
    info: () => JSON.stringify({ app: "android", version: "9.9.9+prueba", python: "3.10.22 (main)", pageSize: 16384, kernel: "1.2.3", busy: 0 }),
    backup: () => window.__droid.push("backup"), restore: () => window.__droid.push("restore"), shareLog: () => window.__droid.push("shareLog"), shareReport: () => window.__droid.push("shareReport"), quit: () => window.__droid.push("quit"),
    // buscar actualización: la app de verdad consulta la página de descargas y avisa con window.__kernelUpdate; «Abrir la descarga» abre el navegador (no instala nada)
    checkUpdate: () => { window.__droid.push("check"); setTimeout(() => window.__kernelUpdate({ state: "available", version: "9.9.10", size: 75 * 1024 * 1024, code: 2, installed: 1, sha256: "ab".repeat(32) }), 50); },
    openDownload: () => window.__droid.push("download"),
    // como la app de verdad: elige en la galería, sube ella misma a la dirección pedida y avisa con window.__kernelUpload
    pickImages: (to, id) => {
      window.__droid.push("pick " + to);
      (async () => {
        const c = document.createElement("canvas");
        c.width = 90; c.height = 130;
        const g = c.getContext("2d");
        g.fillStyle = "#ffffff"; g.fillRect(0, 0, 90, 130); g.fillStyle = "#c0392b"; g.fillRect(30, 20, 30, 90);
        const blob = await new Promise((r) => c.toBlob(r, "image/png"));
        window.__kernelUpload(id, { state: "progress", done: 0, total: 1, name: "foto.png" });
        const res = await fetch(to, { method: "POST", headers: { "X-Kernel": "1", "X-Filename": "foto.png", "X-Origin": "user" }, body: blob });
        window.__kernelUpload(id, { state: "done", done: 1, total: 1, added: res.status === 201 ? 1 : 0, dup: res.status === 200 ? 1 : 0, errors: res.ok ? [] : ["error " + res.status] });
      })();
    },
  };
});
const dp = await droidCtx.newPage();
dp.setDefaultTimeout(15000);
watch(dp, "android");
await step("app de Android: ajustes con su tarjeta (versiones, respaldo, registro), sin red local ni comandos de PC", async () => {
  await dp.goto(`${BASE}/#/settings`);
  await dp.waitForSelector("#set-android");
  const txt = await dp.locator("main").innerText();
  ok(/Esta app \(Android\)/.test(txt), "falta la tarjeta de la app");
  ok(/Versión de la app: 9\.9\.9\+prueba · Kernel 1\.2\.3 · Python 3\.10\.22/.test(txt), `falta la línea de versiones: ${txt.slice(0, 300)}`);
  ok(/16384 bytes/.test(txt), "con páginas de 16 KB tiene que avisarlo");
  ok((await dp.locator("#set-lan").count()) === 0, "en la app no hay red local");
  const titulos = await dp.locator("main h2").allInnerTexts();
  ok(!titulos.some((x) => /^(Red local|Segundo plano|Conectar a Claude|Tus datos)$/.test(x.trim())), `en la app no aplican estas tarjetas: ${titulos.join(" | ")}`);
  ok(!/kernel serve|kernel backup|kernel mcp|kernel update|red local/i.test(txt), "en la app no aplican los comandos de la PC ni la red local");
  for (const [id, call] of [["#set-android-backup", "backup"], ["#set-android-restore", "restore"], ["#set-android-report", "shareReport"], ["#set-android-log", "shareLog"]]) {
    await dp.locator(id).click();
    ok((await dp.evaluate(() => window.__droid)).includes(call), `${id} no llamó a ${call}`);
  }
  await dp.waitForTimeout(400);
  await dp.screenshot({ path: path.join(SHOTS, "android-ajustes.png"), fullPage: true });
  const bad = await dp.evaluate(AUDIT);
  ok(bad.length === 0, bad.join("\n"));
});

await step("app de Android: «Buscar actualización» ofrece la versión nueva con su huella y abre la descarga en el navegador (no instala nada ni pide permisos)", async () => {
  await dp.locator("#set-update-check").click();
  await dp.locator("#set-update-download").waitFor();
  const card = () => dp.locator("#set-update").innerText();
  ok(/Hay una versión nueva: 9\.9\.10 \(75\.0 MB\)/.test(await card()), `falta la versión nueva: ${await card()}`);
  ok((await card()).includes("ab".repeat(32)), `falta la huella SHA-256: ${await card()}`);
  ok(/Si Android pregunta, es el navegador el que pide permiso, no Kernel/.test(await card()), "falta explicar quién pide el permiso");
  // textos del instalador de antes («Actualizar ahora», «Bajando…», «Android pide un permiso para instalar…»); la frase nueva «ni pide permiso para instalar aplicaciones» es a propósito
  ok(!/Actualizar ahora|Bajando|Android pide un permiso|Se abrió la pantalla/.test(await card()), `quedó texto del instalador interno: ${await card()}`);
  ok(/Kernel no instala nada por su cuenta ni pide permiso para instalar aplicaciones/.test(await card()), "tiene que decir que Kernel no pide el permiso de instalar");
  ok((await dp.locator("#set-update-install").count()) === 0, "no tiene que haber un botón que instale");
  // la huella son 64 caracteres sin espacios: en un celular de 412 px no puede ensanchar la página
  const ov = await dp.evaluate(OVERFLOW);
  ok(ov.sw <= ov.cw + 1, `la huella desborda la pantalla: contenido ${ov.sw} px en una pantalla de ${ov.cw} px`);
  // control negativo: sin el corte de palabras largas esa misma pantalla sí desborda (si no desbordara, la medida no probaría nada)
  const sin = await dp.evaluate(() => {
    const ps = [...document.querySelectorAll("#set-update p")];
    ps.forEach((p) => { p.style.overflowWrap = "normal"; });
    const r = { sw: document.scrollingElement.scrollWidth, cw: document.scrollingElement.clientWidth };
    ps.forEach((p) => { p.style.overflowWrap = ""; });
    return r;
  });
  ok(sin.sw > sin.cw + 1, `control negativo: sin cortar palabras largas la huella tiene que desbordar (contenido ${sin.sw} px, pantalla ${sin.cw} px)`);
  await dp.locator("#set-update-download").click();
  const calls = await dp.evaluate(() => window.__droid);
  ok(calls.includes("check") && calls.includes("download") && !calls.includes("install"), `no llamó al puente como corresponde: ${calls}`);
  await dp.screenshot({ path: path.join(SHOTS, "android-actualizar.png"), fullPage: true });
});

await step("app de Android: «Cerrar Kernel» pide confirmación y llama al puente (no apaga el servidor por la API)", async () => {
  await dp.locator(".danger-zone button.btn.danger").click();
  const dlg = dp.locator("dialog[open]");
  await dlg.waitFor();
  ok(/se cierra la app/.test(await dlg.innerText()), "el diálogo tiene que hablar de la app");
  await dlg.getByRole("button", { name: "Cancelar" }).click();
  ok(!(await dp.evaluate(() => window.__droid)).includes("quit"), "cancelar no puede cerrar");
  await dp.locator(".danger-zone button.btn.danger").click();
  await dlg.waitFor();
  await dlg.locator("button.danger").click();
  await dp.waitForFunction(() => window.__droid.includes("quit"));
  ok((await api("/api/status")).app === "kernel", "el servidor tiene que seguir vivo: lo apaga la app, no la API");
});

await step("app de Android: lo compartido desde otra app llega como «?shared=N» (imágenes ya subidas por la app) y se avisa", async () => {
  await dp.goto(`${BASE}/?shared=2#/produce`);
  await dp.waitForSelector("#shell:not([hidden]) main h1");
  await dp.locator("#toasts .toast", { hasText: /Se agregaron 2 referencias compartidas/ }).first().waitFor({ timeout: 8000 });
  ok(!dp.url().includes("shared="), `la dirección tiene que limpiarse: ${dp.url()}`);
  await dp.goto(`${BASE}/?shared=1#/produce`);
  await dp.locator("#toasts .toast", { hasText: /Se agregó 1 referencia compartida/ }).first().waitFor({ timeout: 8000 });
  await dp.goto(`${BASE}/?shared=0#/produce`);
  await dp.locator("#toasts .toast", { hasText: /No se agregó nada nuevo/ }).first().waitFor({ timeout: 8000 });
  await clearToasts(dp);                      // control negativo: recargar sin el parámetro no deja ningún aviso de compartir (la dirección ya quedó limpia)
  await dp.reload();
  await dp.waitForSelector("#shell:not([hidden]) main h1");
  await dp.waitForTimeout(800);
  ok((await dp.locator("#toasts .toast", { hasText: /compartid|No se agregó nada nuevo/ }).count()) === 0, "sin «shared» no tiene que haber aviso");
});

await step("app de Android: «Agregar imágenes» abre la galería de la app, que sube sola", async () => {
  await dp.goto(`${BASE}/#/characters`);
  await dp.locator(".char-card").first().tap();
  await dp.waitForFunction(() => document.querySelectorAll("ul.thumbs button.thumb").length === 2, null, { timeout: 30000 });
  await dp.locator("#add-images").tap();
  await dp.waitForFunction(() => document.querySelectorAll("ul.thumbs button.thumb").length === 3, null, { timeout: 30000 });
  await dp.locator("#toasts .toast", { hasText: /Se agregó 1 imagen/ }).first().waitFor({ timeout: 10000 });
  const calls = await dp.evaluate(() => window.__droid);
  ok(calls.some((c) => /^pick \/api\/characters\/c_[0-9a-f]+\/images$/.test(c)), `no pidió la galería a la app: ${calls}`);
  ok((await dp.locator("p.hint", { hasText: "Ctrl+V" }).count()) === 0, "en la app no se habla de soltar ni pegar con el teclado");
  await dp.screenshot({ path: path.join(SHOTS, "android-personaje.png") });
});

await step("fuera de la app (navegador común): ajustes sin la tarjeta de Android y con la red local", async () => {
  await navTo("Ajustes");
  await page.waitForSelector("#set-lan");
  ok((await page.locator("#set-android").count()) === 0, "sin el puente no tiene que aparecer la tarjeta de Android");
});

await step("PC: «Buscar actualización» muestra la versión propia y, si hay una nueva, el enlace a la página de descargas", async () => {
  const link = "https://github.com/ponillauxbrianleandro-prog/Audios/releases/tag/kernel-latest";
  await page.route("**/api/update/check", (r) => r.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({
    current: { version: "0.2.0", commit: "abcdef0123456", date: "2026-12-24T00:00:00Z" }, latest: { version: "0.3.0", commit: "ffff000", date: "2027-01-02T00:00:00Z" }, available: true, page: link }) }));
  await page.locator("#set-update-check").click();
  await page.locator("#set-update-page").waitFor();
  const card = await page.locator("#set-update").innerText();
  ok(/Tenés Kernel 0\.2\.0 \(abcdef0\)/.test(card) && /Hay una versión nueva: 0\.3\.0/.test(card), `falta la información: ${card}`);
  ok((await page.locator("#set-update-page").getAttribute("href")) === link, "el enlace no es la página de descargas");
  await page.unroute("**/api/update/check");
});
await collectCsp(dp, "android");
await droidCtx.close();

// ───────────────────────── sin conexión y con clave
const off = await browser.newContext({ viewport: { width: 900, height: 700 }, locale: "es-AR", serviceWorkers: "block" });
await off.addInitScript(INIT);
const op = await off.newPage();
op.setDefaultTimeout(15000);
watch(op, "sin-conexion", { quiet: true });
await step("sin conexión: pantalla clara con «Reintentar»", async () => {
  await op.route("**/api/**", (r) => r.abort());
  await op.goto(BASE);
  await op.locator("#offline").waitFor({ state: "visible", timeout: 10000 });
  ok(/Kernel no está respondiendo/.test(await op.locator("#offline").innerText()), "falta el mensaje");
  ok(await op.locator("#shell").isHidden(), "el marco no tiene que verse sin conexión");
  await op.screenshot({ path: path.join(SHOTS, "pc-sin-conexion.png") });
  await op.unroute("**/api/**");
  await op.getByRole("button", { name: "Reintentar" }).click();
  await op.waitForSelector("#shell:not([hidden])", { timeout: 15000 });
});

await step("pide clave: pantalla de acceso y la clave sale de la barra de direcciones", async () => {
  expectHttp(/^401 /);
  await op.route("**/api/**", (r) => r.fulfill({ status: 401, contentType: "application/json", body: JSON.stringify({ error: "Falta la clave" }) }));
  await op.goto(BASE);
  await op.locator("#gate").waitFor({ state: "visible", timeout: 10000 });
  ok(/Kernel pide una clave/.test(await op.locator("#gate").innerText()), "falta el mensaje de la clave");
  await op.screenshot({ path: path.join(SHOTS, "pc-clave.png") });
  await op.unroute("**/api/**");
  await op.locator("#gate-token").fill("una-clave-de-prueba");
  await op.getByRole("button", { name: "Entrar" }).click();
  await op.waitForSelector("#shell:not([hidden])", { timeout: 15000 });
  ok(!op.url().includes("token="), `la clave no puede quedar en la barra de direcciones: ${op.url()}`);
});
await collectCsp(op, "sin-conexion");
await off.close();

await desk.close();
await browser.close();
console.log("RESULT:" + JSON.stringify({ steps, problems }));
