// Arranque de la interfaz: idioma, tema, rutas (#/produce, #/train, #/research, #/settings), bandeja de trabajos, avisos y estados «sin conexión» / «pide clave».
import { bus, cancelJob, errText, isTerminal, jobs, startJobs } from "./api.js";
import { $, bar, chip, clear, h, icon, toast } from "./dom.js";
import { applyStatic, initLang, lang, onLang, setLang, t } from "./i18n.js";
import { S, applyTheme, mem, refreshAll } from "./store.js";

const VIEWS = {
  produce: { icon: "brush", load: () => import("./views/produce.js") },
  train: { icon: "layers", load: () => import("./views/train.js") },
  research: { icon: "search", load: () => import("./views/research.js") },
  settings: { icon: "sliders", load: () => import("./views/settings.js") },
};
const DEFAULT_VIEW = "produce";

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
    if (jobs.mine.has(j.id)) return;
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
}

function registerWorker() {
  if (!("serviceWorker" in navigator) || !window.isSecureContext) return;      // en http://IP de la red local no hay service worker: la app funciona igual
  navigator.serviceWorker.register("/sw.js", { scope: "/" }).catch(() => { /* instalable es un plus, no un requisito */ });
}

boot();
