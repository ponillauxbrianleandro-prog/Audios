// Idiomas de la interfaz (español rioplatense e inglés). Las cadenas viven en js/lang/*.js; una prueba de Python verifica que cada clave usada exista en los dos.
import en from "./lang/en.js";
import es from "./lang/es.js";

const DICT = { es, en };
export const LANGS = Object.keys(DICT);
const KEY = "kernel.ui.lang";
const listeners = new Set();
let current = "es";

function detect() {
  try { const s = localStorage.getItem(KEY); if (s && DICT[s]) return s; } catch { /* sin almacenamiento */ }
  const nav = (navigator.languages && navigator.languages[0]) || navigator.language || "es";
  return nav.toLowerCase().startsWith("en") ? "en" : "es";
}

export function initLang() {
  current = detect();
  document.documentElement.lang = current;
  return current;
}
export const lang = () => current;

/** Cambia el idioma, lo recuerda y avisa a quien escucha (la interfaz se vuelve a dibujar). */
export function setLang(l) {
  if (!DICT[l] || l === current) return;
  current = l;
  try { localStorage.setItem(KEY, l); } catch { /* sin almacenamiento */ }
  document.documentElement.lang = l;
  applyStatic();
  for (const fn of [...listeners]) { try { fn(l); } catch (e) { console.error(e); } }
}
export function onLang(fn) { listeners.add(fn); return () => listeners.delete(fn); }

/** t('clave', {n: 3}) → texto en el idioma actual. {n} se reemplaza; si falta la clave en el idioma, se usa español; si falta en todos, se devuelve la clave (se nota). */
export function t(key, vars) {
  const pick = (d) => (vars && vars.n === 1 && d[key + "_1"] != null ? d[key + "_1"] : d[key]);      // singular propio cuando n vale 1
  const s = pick(DICT[current] || {}) ?? pick(DICT.es);
  if (s == null) return key;
  return vars ? s.replace(/\{(\w+)\}/g, (m, k) => (k in vars ? String(vars[k]) : m)) : s;
}

/** Textos fijos del index.html: data-i18n="clave" (contenido) y data-i18n-aria="clave" (aria-label). */
export function applyStatic(root = document) {
  for (const el of root.querySelectorAll("[data-i18n]")) {
    const v = t(el.dataset.i18n);
    if (/<code>/.test(DICT[current]?.[el.dataset.i18n] || "")) setRich(el, v); else el.textContent = v;
  }
  for (const el of root.querySelectorAll("[data-i18n-aria]")) el.setAttribute("aria-label", t(el.dataset.i18nAria));
}

/** Los textos de index.html pueden llevar `código` entre acentos graves: se convierten en <code> sin usar innerHTML. */
function setRich(el, text) {
  el.replaceChildren();
  text.split(/<code>|<\/code>/).forEach((part, i) => {
    if (i % 2) { const c = document.createElement("code"); c.textContent = part; el.append(c); } else el.append(document.createTextNode(part));
  });
}
