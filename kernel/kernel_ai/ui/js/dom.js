// Ayudas de DOM. Todo texto que viene de afuera (nombres de estilos, títulos de obras, notas) entra por textContent: nunca por innerHTML.
import { t } from "./i18n.js";

export const $ = (sel, root = document) => root.querySelector(sel);
export const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];

const PROPS = new Set(["value", "checked", "selected", "disabled", "hidden", "indeterminate"]);

/** h('div', {class:'x', onClick: fn, dataset:{a:1}}, 'texto', otroNodo, [lista]) */
export function h(tag, attrs, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === false || v == null) continue;
    if (k === "class") el.className = v;
    else if (k === "text") el.textContent = v;
    else if (k === "dataset") Object.assign(el.dataset, v);
    else if (k === "style" && typeof v === "object") Object.assign(el.style, v);   // CSSOM: permitido por la CSP (no es un atributo style en línea)
    else if (k.startsWith("on") && typeof v === "function") el.addEventListener(k.slice(2).toLowerCase(), v);
    else if (PROPS.has(k)) el[k] = v;
    else el.setAttribute(k, v === true ? "" : String(v));
  }
  add(el, kids);
  return el;
}

export function add(el, kids) {
  for (const k of kids.flat(Infinity)) {
    if (k == null || k === false) continue;
    el.append(k instanceof Node ? k : document.createTextNode(String(k)));
  }
  return el;
}

export function clear(el) {
  el.replaceChildren();
  return el;
}

// ───────────────────────── íconos (trazos propios, 24×24)
const ICONS = {
  cap: "M2.5 9L12 4.5 21.5 9 12 13.5zM6.5 11.3v4.4c1.6 1.5 3.5 2.3 5.5 2.3s3.9-.8 5.5-2.3v-4.4M21.5 9v6",
  brush: "M18.5 3.5l2 2-9 9-2-2zM9.5 12.5c-2.2 0-3.7 1.6-3.7 3.6 0 1.1-.5 1.9-1.6 2.4 3.4 1.5 7.6-.2 7.6-3.2",
  person: "M12 3.5a4 4 0 100 8 4 4 0 000-8zM4.5 20.5c.8-4.2 3.8-6.5 7.5-6.5s6.7 2.3 7.5 6.5",
  layers: "M12 3l9 5-9 5-9-5zM3 12.5l9 5 9-5M3 16.5l9 5 9-5",
  search: "M11 4a7 7 0 100 14 7 7 0 000-14zM16.2 16.2L21 21",
  sliders: "M4 7h9M17 7h3M4 17h3M11 17h9M13 4.5v5M7 14.5v5",
  upload: "M12 16V4M7 9l5-5 5 5M5 20h14",
  download: "M12 4v12M7 11l5 5 5-5M5 20h14",
  trash: "M5 7h14M10 7V4h4v3M7 7l1 13h8l1-13M10 11v6M14 11v6",
  copy: "M9 9h10v11H9zM5 15V4h10",
  check: "M5 12.5l4.5 4.5L19 7",
  x: "M6 6l12 12M18 6L6 18",
  plus: "M12 5v14M5 12h14",
  info: "M12 3a9 9 0 100 18 9 9 0 000-18zM12 11v5M12 8v.01",
  play: "M8 5l11 7-11 7z",
  stop: "M7 7h10v10H7z",
  link: "M10 14a4 4 0 005.6 0l3-3a4 4 0 00-5.6-5.6l-1 1M14 10a4 4 0 00-5.6 0l-3 3a4 4 0 005.6 5.6l1-1",
  more: "M5 12h.01M12 12h.01M19 12h.01",
  power: "M12 3v9M6.5 6.5a8 8 0 1011 0",
  mix: "M4 7c5 0 5 10 10 10h6M4 17c5 0 5-10 10-10h6M17 4l3 3-3 3M17 14l3 3-3 3",
  file: "M7 3h7l4 4v14H7zM14 3v4h4",
  image: "M4 5h16v14H4zM8.5 10a1.5 1.5 0 100-3 1.5 1.5 0 000 3zM4 17l5-5 4 4 3-3 4 4",
  warn: "M12 4l9 16H3zM12 10v4M12 17v.01",
  moon: "M20 14.5A8 8 0 019.5 4 8 8 0 1020 14.5z",
  sun: "M12 8a4 4 0 100 8 4 4 0 000-8zM12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.5 1.5M17.5 17.5L19 19M19 5l-1.5 1.5M6.5 17.5L5 19",
};

export function icon(name, cls = "") {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  svg.setAttribute("class", "ico " + cls);
  const p = document.createElementNS("http://www.w3.org/2000/svg", "path");
  p.setAttribute("d", ICONS[name] || ICONS.info);
  svg.append(p);
  return svg;
}

// ───────────────────────── formatos
export const HEX = /^#[0-9a-fA-F]{6}$/;
export const safeHex = (c) => (typeof c === "string" && HEX.test(c) ? c : "#888888");
export function safeUrl(u) {
  try {
    const x = new URL(String(u));
    return x.protocol === "https:" || x.protocol === "http:" ? x.href : "";
  } catch { return ""; }
}
export function fmtBytes(n) {
  if (!Number.isFinite(n)) return "";
  if (n < 1024) return `${n} B`;
  if (n < 1024 ** 2) return `${(n / 1024).toFixed(0)} KB`;
  return `${(n / 1024 ** 2).toFixed(1)} MB`;
}
export function fmtDate(iso) {
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? "" : d.toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
}
export const pct = (x, d = 0) => `${(100 * x).toFixed(d)} %`;
export function debounce(fn, ms) {
  let id = 0;
  const run = (...a) => { clearTimeout(id); id = setTimeout(() => fn(...a), ms); };
  run.cancel = () => clearTimeout(id);
  return run;
}

export function swatches(colors, { lg = false, label = "" } = {}) {
  const el = h("div", { class: "swatches" + (lg ? " lg" : ""), role: "img", "aria-label": label || t("common.palette") });
  for (const c of (colors || []).slice(0, 12)) {
    const hex = typeof c === "string" ? c : c.hex;
    const i = h("i");
    i.style.background = safeHex(hex);
    el.append(i);
  }
  return el;
}

export function bar(frac, { indeterminate = false, cls = "", label = "" } = {}) {
  const el = h("div", { class: `bar ${cls}${indeterminate ? " indet" : ""}`, role: "progressbar", "aria-valuemin": 0, "aria-valuemax": 100, "aria-label": label || t("common.progress") });
  const i = h("i");
  if (!indeterminate) {
    const v = Math.max(0, Math.min(1, frac || 0));
    el.setAttribute("aria-valuenow", String(Math.round(v * 100)));
    i.style.setProperty("--w", `${(v * 100).toFixed(1)}%`);
  }
  el.append(i);
  return el;
}

export function chip(text, kind = "", title = "") {
  return h("span", { class: "chip" + (kind ? " " + kind : ""), title: title || false }, text);
}

// ───────────────────────── avisos
export function toast(message, kind = "", ms = 5200) {
  const box = document.getElementById("toasts");
  if (!box) return;
  const el = h("div", { class: "toast" + (kind ? " " + kind : "") }, h("span", null, message), h("button", { class: "x", type: "button", "aria-label": t("common.close"), onClick: () => el.remove() }, "✕"));
  box.append(el);
  while (box.children.length > 4) box.firstChild.remove();
  if (ms) setTimeout(() => el.remove(), kind === "bad" ? Math.max(ms, 9000) : ms);
}

export async function copyText(text) {
  try {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(text);
      return true;
    }
  } catch { /* cae al método viejo */ }
  const ta = h("textarea", { class: "sr-only", "aria-hidden": "true", tabindex: "-1" });
  ta.value = text;
  document.body.append(ta);
  ta.select();
  let ok = false;
  try { ok = document.execCommand("copy"); } catch { ok = false; }
  ta.remove();
  return ok;
}

// ───────────────────────── diálogos (<dialog> nativo: foco atrapado, Esc cierra)
/** dialog({title, body: Node, actions: [{label, kind, value, keepOpen, onClick}]}) → Promise<value|null> */
export function dialog({ title, body, actions = [], wide = false }) {
  return new Promise((resolve) => {
    const dlg = h("dialog", { "aria-labelledby": "dlg-title" });
    if (wide) dlg.style.width = "min(880px, calc(100vw - 24px))";
    const done = (v) => { dlg.close(); resolve(v); };
    const foot = h("div", { class: "dlg-foot" });
    for (const a of actions) {
      foot.append(h("button", {
        class: "btn" + (a.kind ? " " + a.kind : ""), type: "button",
        onClick: async () => {
          if (a.onClick) { const r = await a.onClick(); if (r === false) return; }
          if (!a.keepOpen) done(a.value ?? true);
        },
      }, a.label));
    }
    dlg.append(h("div", { class: "dlg" },
      h("div", { class: "dlg-head" }, h("h2", { id: "dlg-title" }, title), h("button", { class: "icon-btn", type: "button", "aria-label": t("common.close"), onClick: () => done(null) }, icon("x"))),
      h("div", { class: "dlg-body" }, body), actions.length ? foot : null));
    dlg.addEventListener("close", () => { dlg.remove(); resolve(null); }, { once: true });
    dlg.addEventListener("click", (e) => { if (e.target === dlg) done(null); });
    document.body.append(dlg);
    dlg.showModal();
  });
}

export async function confirmDialog({ title, body, confirm, danger = false }) {
  const r = await dialog({
    title, body: h("p", null, body),
    actions: [{ label: t("common.cancel"), value: false }, { label: confirm || t("common.accept"), kind: danger ? "danger" : "primary", value: true }],
  });
  return r === true;
}

export async function promptDialog({ title, label, value = "", confirm, maxlength = 60 }) {
  const input = h("input", { type: "text", maxlength, value, required: true });
  const r = await dialog({
    title, body: h("label", { class: "field" }, label, input),
    actions: [{ label: t("common.cancel"), value: null }, { label: confirm || t("common.accept"), kind: "primary", value: "ok", onClick: () => (input.value.trim() ? true : (input.focus(), false)) }],
  });
  return r === "ok" ? input.value.trim() : null;
}
