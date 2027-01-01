// Sistema: buscar juegos y entender sus mecánicas, pegar prompts o código (se leen, nunca se ejecutan) y armar un sistema para un juego propio.
import { api, errText, get } from "../api.js";
import { chip, clear, h, toast } from "../dom.js";
import { lang, t } from "../i18n.js";

const send = (accion, body) => api("POST", `/api/system/${accion}`, { body: JSON.stringify(body), headers: { "Content-Type": "application/json" } });

export function mount(root) {
  let alive = true;
  let info = { disenos: [], juegos: [], conceptos: {}, mecanicas: {} };
  const found = [];
  const gameIn = h("input", { type: "search", id: "sys-game", maxlength: 120, placeholder: t("sys.game_ph") });
  const textIn = h("textarea", { id: "sys-text", rows: 8, placeholder: t("sys.paste_ph") });
  const addIn = h("textarea", { id: "sys-add", rows: 3 });
  const recIn = h("textarea", { id: "sys-rec", rows: 3 });
  const nameIn = h("input", { type: "text", id: "sys-name", maxlength: 80 });
  const foundBox = h("div", { class: "col" });
  const designs = h("div", { class: "col" });
  const nom = (tabla, k) => tabla[k]?.[lang() === "en" ? "en" : "es"] || k;

  function entry(e, i) {
    return h("div", { class: "card col" },
      h("div", { class: "row spread" }, h("strong", null, e.juego || `${e.tipo}${e.lenguaje ? " · " + e.lenguaje : ""}`),
        h("button", { type: "button", class: "btn small", onClick: () => { found.splice(i, 1); drawFound(); } }, t("sys.remove"))),
      e.fuente ? h("a", { class: "small", href: e.fuente, target: "_blank", rel: "noopener noreferrer" }, e.fuente) : null,
      h("div", { class: "chips" }, ...(e.mecanicas || []).map((m) => chip(nom(info.mecanicas, m), "ok")),
        ...Object.keys(e.conceptos || {}).map((c) => chip(nom(info.conceptos, c), "info"))),
      e.avisos?.length ? h("p", { class: "note warn" }, t("sys.warnings", { x: e.avisos.join(", ") })) : null,
      e.nota ? h("p", { class: "small muted" }, e.nota) : null);
  }

  function drawFound() {
    clear(foundBox);
    found.forEach((e, i) => foundBox.append(entry(e, i)));
    if (!found.length) foundBox.append(h("p", { class: "hint" }, t("sys.none_yet")));
  }

  function busy(btn, fn) {
    return async () => {
      btn.disabled = true;
      try { await fn(); } catch (e) { toast(errText(e), "bad"); } finally { btn.disabled = false; }
    };
  }

  function button(label, fn, cls = "btn") {
    const b = h("button", { type: "button", class: cls }, label);
    b.addEventListener("click", busy(b, fn));
    return b;
  }

  function drawDesigns() {
    clear(designs);
    for (const d of info.disenos) {
      const sel = h("select", { "aria-label": t("sys.apply_to") }, ...info.juegos.map((j) => h("option", { value: j.id }, j.titulo)));
      designs.append(h("details", null, h("summary", null, d.nombre),
        h("p", null, t("sys.ready"), " ", ...d.mecanicas.map((m) => chip(nom(info.mecanicas, m), "ok")), ...d.incluidos.map((c) => chip(nom(info.conceptos, c), "ok"))),
        d.pendientes.length ? h("p", null, t("sys.pending"), " ", ...d.pendientes.map((c) => chip(nom(info.conceptos, c), "warn"))) : null,
        info.juegos.length ? h("div", { class: "row" }, sel, button(t("sys.apply"), async () => {
          const r = await send("aplicar", { design: d.id, game: sel.value });
          toast(t("sys.applied", { x: r.aplicadas.join(", ") || "—" }), "ok");
        }, "btn primary")) : h("p", { class: "hint" }, t("sys.no_games"))));
    }
    if (!info.disenos.length) designs.append(h("p", { class: "hint" }, t("sys.no_designs")));
  }

  async function load() {
    try {
      info = await get("/api/system");
      if (!alive) return;
      drawFound();
      drawDesigns();
    } catch (e) { toast(errText(e), "bad"); }
  }

  root.append(h("div", { class: "page-head" }, h("div", null, h("h1", null, t("sys.title")), h("p", null, t("sys.lead")))),
    h("div", { class: "stack" },
      h("section", { class: "card col" }, h("h2", null, t("sys.search")), h("label", { for: "sys-game" }, t("sys.game")), gameIn,
        h("div", { class: "row" }, button(t("sys.search_btn"), async () => {
          found.push(await send("buscar", { game: gameIn.value, lang: lang() }));
          drawFound();
        }, "btn primary"))),
      h("section", { class: "card col" }, h("h2", null, t("sys.paste")), h("p", { class: "small muted" }, t("sys.paste_help")), textIn,
        h("div", { class: "row" }, button(t("sys.read"), async () => {
          found.push(await send("analizar", { text: textIn.value }));
          textIn.value = "";
          drawFound();
        }, "btn primary"))),
      h("section", { class: "col" }, h("h2", null, t("sys.found")), foundBox),
      h("section", { class: "card col" }, h("h2", null, t("sys.build")),
        h("label", { for: "sys-name" }, t("sys.name")), nameIn, h("label", { for: "sys-rec" }, t("sys.recover")), recIn, h("label", { for: "sys-add" }, t("sys.add")), addIn,
        h("div", { class: "row" }, button(t("sys.build_btn"), async () => {
          await send("disenar", { name: nameIn.value, entries: found, add: addIn.value, recover: recIn.value });
          await load();
        }, "btn primary"))),
      h("section", { class: "card col" }, h("h2", null, t("sys.designs")), designs)));
  load();
  return { unmount() { alive = false; } };
}
