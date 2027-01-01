// Arranque de la interfaz: idioma, tema, rutas (#/game, #/characters, #/academia, #/produce, #/train, #/research, #/settings), bandeja de trabajos, avisos y estados «sin conexión» / «pide clave».
import { bus, cancelJob, enc, errText, isTerminal, jobs, post, startJobs, uploadImage } from "./api.js";
import { $, bar, chip, clear, h, icon, toast } from "./dom.js";
import { applyStatic, initLang, lang, onLang, setLang, t } from "./i18n.js";
import { S, applyTheme, loadDatasets, loadItems, mem, refreshAll } from "./store.js";

const VIEWS = {
  game: { icon: "play", load: () => import("./views/game.js") },
  characters: { icon: "person", load: () => import("./views/characters.js") },
  academia: { icon: "cap", load: () => import("./views/academia.js") },
  produce: { icon: "brush", load: () => import("./views/produce.js"), hidden: true },   // se llega desde Juego
  scenes: { icon: "layers", load: () => import("./views/scenes.js"), hidden: true },   // se llega desde Producción: la barra del celular no admite una sexta
  sistema: { icon: "sliders", load: () => import("./views/sistema.js") },
  train: { icon: "layers", load: () => import("./views/train.js") },
  research: { icon: "search", load: () => import("./views/research.js") },
  settings: { icon: "sliders", load: () => import("./views/settings.js") },
  know: { icon: "info", load: () => import("./views/know.js"), hidden: true },       // se llega desde Personajes y Ajustes; no ocupa lugar en la barra
};
const DEFAULT_VIEW = "game";

let current = null;       // vista montada ({unmount})
let routing = 0;          // evita que una vista lenta pise a otra si la persona cambia rápido de sección

// ───────────────────────── navegación
function viewName() {
  const m = location.hash.match(/^#\/(\w+)/);
  return m && VIEWS[m[1]] ? m[1] : DEFAULT_VIEW;
}

function renderNav() {
  const nav = $("#nav");
  const active = viewName();
  clear(nav);
  nav.setAttribute("aria-label", t("nav.label"));
  for (const [name, v] of Object.entries(VIEWS)) {
    if (v.hidden) continue;
    nav.append(h("a", { href: `#/${name}`, "aria-current": name === active ? "page" : false }, icon(v.icon), h("span", null, t("nav." + name))));
  }
}

async function route() {
  const mine = ++routing;
  const name = viewName();
  renderNav();
  document.title = `${t("nav." + name)} · Kernel`;
  try { current?.unmount?.(); } catch (e) { console.error(e); }
  current = null;
  const main = $("#main");
  clear(main);
  let mod;
  try {
    mod = await VIEWS[name].load();
  } catch (e) {
    if (mine === routing) main.append(h("p", { class: "note bad" }, `${t("err.view")}: ${errText(e)}`));
    return;
  }
  if (mine !== routing) return;
  try {
    current = mod.mount(main);
  } catch (e) {
    console.error(e);
    main.append(h("p", { class: "note bad" }, `${t("err.view")}: ${errText(e)}`));
  }
  window.scrollTo(0, 0);
}

// ───────────────────────── pantallas de estado
function showOffline() {
  $("#shell").hidden = true;
  $("#gate").hidden = true;
  $("#offline").hidden = false;
}
function showGate() {
  $("#shell").hidden = true;
  $("#offline").hidden = true;
  $("#gate").hidden = false;
  $("#gate-token").focus();
}

// ───────────────────────── bandeja de trabajos
const STATUS_KIND = { done: "ok", failed: "bad", interrupted: "warn", cancelled: "", running: "info", queued: "" };

function seconds(j) {
  if (!j.started) return "";
  const end = j.finished || Date.now() / 1000;
  const s = Math.max(0, Math.round(end - j.started));
  return s < 90 ? `${s} s` : `${Math.round(s / 60)} min`;
}

function renderTray() {
  const list = jobs.list();
  const running = jobs.running().length;
  const btn = $("#jobs-btn");
  btn.classList.toggle("busy", running > 0);
  const count = $("#jobs-count");
  count.hidden = running === 0;
  count.textContent = String(running);
  btn.setAttribute("aria-label", running ? t("tray.n_running", { n: running }) : t("tray.title"));
  const ul = $("#tray-list");
  clear(ul);
  $("#tray-empty").hidden = list.length > 0;
  for (const j of list.slice(0, 30)) {
    const live = j.status === "running" || j.status === "queued";
    ul.append(h("li", { class: "job" },
      h("div", { class: "t" }, h("span", { class: "grow" }, j.title || j.kind), chip(t("job." + j.status), STATUS_KIND[j.status] || ""),
        live ? h("button", { class: "btn sm danger", type: "button", "aria-label": `${t("common.cancel")}: ${j.title || j.kind}`, onClick: () => cancelJob(j.id).catch((e) => toast(errText(e), "bad")) }, icon("stop", "sm")) : null),
      live ? bar(j.progress, { indeterminate: !(j.progress > 0), label: j.title || j.kind }) : null,
      h("div", { class: "m" }, [j.status === "failed" ? j.error : j.message, seconds(j)].filter(Boolean).join(" · "))));
  }
}

function initTray() {
  const btn = $("#jobs-btn");
  const tray = $("#tray");
  const setOpen = (open) => {
    tray.hidden = !open;
    btn.setAttribute("aria-expanded", String(open));
    if (open) renderTray();
  };
  btn.addEventListener("click", (e) => { e.stopPropagation(); setOpen(tray.hidden); });
  $("#tray-close").addEventListener("click", () => { setOpen(false); btn.focus(); });
  document.addEventListener("click", (e) => { if (!tray.hidden && !tray.contains(e.target)) setOpen(false); });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !tray.hidden) { setOpen(false); btn.focus(); } });
  bus.on("jobs", renderTray);
  // Lo que lanzó otro proceso (Claude por MCP, la consola) avisa al terminar; lo de esta pestaña ya lo cuenta la vista que lo pidió.
  bus.on("job-finished", (j) => {
    // un entrenamiento lo cuenta la ficha de su personaje si está abierta; lo demás que lanzó esta pestaña lo cuenta la vista que lo pidió
    const enFicha = j.kind === "train_character" && location.hash.startsWith(`#/characters/${j.params?.character}`);
    if (enFicha || (jobs.mine.has(j.id) && j.kind !== "train_character")) return;
    const ok = j.status === "done";
    toast(`${j.title || j.kind}: ${t("job." + j.status)}${!ok && j.error ? " — " + j.error : ""}`, ok ? "ok" : j.status === "failed" ? "bad" : "");
  });
  renderTray();
}

// ───────────────────────── arranque
function dropTokenFromUrl() {
  // El acceso por red local entra con ?token=…; el servidor lo guarda en una cookie y acá se saca de la barra de direcciones.
  const u = new URL(location.href);
  if (u.searchParams.has("token")) {
    u.searchParams.delete("token");
    history.replaceState(null, "", u.pathname + (u.search || "") + u.hash);
  }
}

async function boot() {
  initLang();
  applyTheme(mem.get("theme", "auto"));
  applyStatic();
  dropTokenFromUrl();
  bus.on("offline", showOffline);
  bus.on("unauthorized", showGate);
  $("#offline-retry").addEventListener("click", () => location.reload());
  $("#gate-form").addEventListener("submit", (e) => {
    e.preventDefault();
    const token = $("#gate-token").value.trim();
    if (token) location.href = `/?token=${encodeURIComponent(token)}`;
  });
  try {
    await refreshAll();
  } catch (e) {
    if (e?.status !== 0 && e?.status !== 401) showOffline();      // «sin conexión» y «pide clave» ya se mostraron por los eventos del cliente; cualquier otra falla al arrancar también deja una pantalla clara
    return;
  }
  // El servidor es la fuente de verdad del idioma y del tema; el navegador los recuerda para dibujar rápido la próxima vez.
  const s = S.settings || {};
  if (s.theme) { applyTheme(s.theme); mem.set("theme", s.theme); }
  if (s.lang && s.lang !== lang()) setLang(s.lang);
  bus.on("settings", () => {
    const x = S.settings || {};
    if (x.theme) { applyTheme(x.theme); mem.set("theme", x.theme); }
  });
  $("#shell").hidden = false;
  startJobs();
  initTray();
  onLang(() => { renderTray(); route(); });
  window.addEventListener("hashchange", route);
  route();
  registerWorker();
  consumeShare().catch((e) => toast(errText(e), "bad"));
}

/** Lo que llega por «Compartir → Kernel» (ver sw.js) o por /share?url=…: imágenes guardadas en la caché y enlaces. Se agregan al conjunto activo y la dirección se limpia. */
async function consumeShare() {
  const q = new URLSearchParams(location.search);
  const nFiles = Math.min(Number(q.get("share_files")) || 0, 50);
  const links = (q.get("share_links") || "").split(/\s+/).filter((u) => /^https?:\/\//i.test(u)).slice(0, 20);
  const nativo = q.has("shared") ? Math.min(Math.max(Number(q.get("shared")) || 0, 0), 50) : -1;     // la app de Android ya subió las imágenes ella misma: «shared=N» = cuántas eran nuevas
  if (!nFiles && !links.length && nativo < 0) return;
  history.replaceState(null, "", location.pathname + location.hash);           // recargar no tiene que volver a agregarlas
  let ok = 0;
  const fallos = [];
  const una = async (nombre, fn) => {
    try { const r = await fn(); if (r.new) ok++; else toast(t("refs.duplicate", { label: r.item.label }), ""); } catch (e) { fallos.push(`${nombre}: ${errText(e)}`); }
  };
  if (nFiles && "caches" in window) {
    const cache = await caches.open("kernel-share");
    for (let i = 0; i < nFiles; i++) {
      const res = await cache.match(`/share-file/${i}`);
      if (!res) continue;
      const blob = await res.blob();
      const nombre = decodeURIComponent(res.headers.get("X-Name") || "imagen-compartida");
      await una(nombre, () => uploadImage(S.dataset, new File([blob], nombre, { type: blob.type }), { license: "sin verificar", origin: "compartida" }));
      await cache.delete(`/share-file/${i}`);
    }
  }
  for (const u of links) await una(u.replace(/^https?:\/\//i, "").slice(0, 50), () => post(`/api/datasets/${enc(S.dataset)}/items/url`, { url: u, license: "sin verificar" }));
  await loadItems();
  await loadDatasets();
  const total = ok + Math.max(nativo, 0);
  if (total) toast(t(q.get("shared_to") === "character" ? "share.done_char" : "share.done", { n: total }), "");
  else if (nativo === 0 && !nFiles && !links.length && !fallos.length) toast(t("share.nothing"), "");
  for (const f of fallos) toast(f, "bad");
}

function registerWorker() {
  if (!("serviceWorker" in navigator) || !window.isSecureContext) return;      // en http://IP de la red local no hay service worker: la app funciona igual
  navigator.serviceWorker.register("/sw.js", { scope: "/" }).catch(() => { /* instalable es un plus, no un requisito */ });
}

boot();
