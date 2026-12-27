// Investigación: juegos más jugados de Roblox (solo mecánicas) e imágenes de fuentes abiertas analizadas EN MEMORIA.
import { bus, cancelJob, enc, errText, finished, get, jobs, post, submitJob } from "../api.js";
import { bar, chip, clear, fmtDate, h, icon, pct, safeUrl, swatches, toast } from "../dom.js";
import { lang, t } from "../i18n.js";
import { S, loadDatasets, loadItems, mem } from "../store.js";

const SOURCES = [["cleveland", "research.src_cleveland"], ["artic", "research.src_artic"], ["openverse", "research.src_openverse"], ["wikimedia", "research.src_wikimedia"]];
// Lo que la investigación estima viene como identificadores del análisis: se muestran con las palabras de la interfaz (y en el idioma elegido).
const STYLE_KEY = { pixel_art: "mode.pixel", flat_vector: "mode.flat", cel_shaded: "mode.cel", painterly: "mode.painterly", line_art: "mode.line", smooth_render_or_photo: "mode.smooth" };
const SHADE_KEY = { "cel/plano": "research.shade_flat", suave: "research.shade_soft", mixto: "research.shade_mixed" };
const styleName = (l) => (STYLE_KEY[l] ? t(STYLE_KEY[l]) : t("research.style_unknown"));
const shadeName = (v) => (SHADE_KEY[v] ? t(SHADE_KEY[v]) : v);
const SRC_KEY = Object.fromEntries(SOURCES);
// El servidor informa las fuentes que fallaron como {fuente: «tipo: detalle»}; se aceptan también las listas de textos de versiones anteriores.
const sourceErrors = (errs) => (Array.isArray(errs) ? errs.map((e) => (typeof e === "string" ? ["", e] : [e.source || "", e.error || e.kind || ""])) : Object.entries(errs || {}));
const ERR_KEY = { robots: "research.err_robots", rate_limited: "research.err_rate", forbidden: "research.err_forbidden", network: "research.err_network" };
function srcErrorText(src, raw) {
  const name = SRC_KEY[src] ? t(SRC_KEY[src]).replace(/\s*\(.*\)$/, "") : (src || t("research.err_unknown_src"));
  return t(ERR_KEY[String(raw).split(":", 1)[0]] || "research.err_other", { src: name });
}
const RSTATUS = { implemented: "ok", partial: "warn", not_implemented: "bad", out_of_scope: "" };

export function mount(root) {
  const cleanup = [];
  let activeRb = null;
  let activeIm = null;

  // ───────────────────────── Roblox
  const nIn = h("input", { type: "number", id: "rb-n", min: 10, max: 60, value: mem.get("rb_n", 40), inputmode: "numeric" });
  const rbBtn = h("button", { class: "btn primary", type: "button", onClick: runRoblox }, icon("search"), t("research.rb_run"));
  const rbJob = h("div", { class: "col", "aria-live": "polite" });
  const rbOut = h("div", { class: "col" });

  async function loadBrief() {
    try {
      const { brief } = await get("/api/research/roblox");
      renderBrief(brief);
    } catch (e) { clear(rbOut); rbOut.append(h("p", { class: "note bad" }, errText(e))); }
  }
  function renderBrief(b) {
    clear(rbOut);
    if (!b) { rbOut.append(h("p", { class: "hint" }, t("research.rb_none"))); return; }
    const when = b.queried_at_utc ? fmtDate(b.queried_at_utc) : t("research.undated");
    rbOut.append(
      h("div", { class: "row" }, chip(t("research.rb_games", { n: b.n_games }), "info"), chip(t("research.estimate"), "warn", t("research.estimate_why")), chip(t("research.rb_coverage", { p: pct(b.coverage) }), b.coverage >= 0.5 ? "ok" : "warn"), h("span", { class: "small muted" }, when)),
      h("p", { class: "small muted" }, t("research.rb_source", { src: b.source || "—" })));
    const fams = {};
    for (const d of b.decisions) (fams[d.family] ||= []).push(d);
    for (const [fam, rows] of Object.entries(fams)) {
      rbOut.append(h("h3", { class: "small" }, t("fam." + fam)));
      rbOut.append(h("ul", { class: "bars" }, ...rows.map((d) => {
        const name = d.tag.split(":")[1].replaceAll("_", " ");
        return h("li", null,
          h("div", { class: "row tight" }, h("strong", { class: "grow" }, name), h("span", { class: "small muted" }, pct(d.share)), chip(t("rstatus." + d.status), RSTATUS[d.status] || "")),
          bar(Math.min(1, d.share * 2), { label: `${name}: ${pct(d.share)}` }),
          h("p", { class: "small muted" }, d[lang()] || d.es));
      })));
    }
    if (b.top_combos?.length) {
      rbOut.append(h("h3", { class: "small" }, t("research.rb_combos")), h("ul", { class: "chips" }, ...b.top_combos.map((c) => h("li", { class: "chip" }, `${(c.tags || c.combo || []).join(" + ")} · ${pct(c.share ?? 0)}`))));
    }
    const lim = b.limits?.[lang()] || b.limits?.es || [];
    if (lim.length) rbOut.append(h("div", { class: "note warn" }, h("strong", null, t("research.limits")), h("ul", null, ...lim.map((x) => h("li", null, x)))));
  }
  async function runRoblox() {
    if (activeRb) return;
    const n = Math.max(10, Math.min(60, Number(nIn.value) || 40));
    nIn.value = n;
    mem.set("rb_n", n);
    rbBtn.disabled = true;
    try {
      const job = await submitJob("research_roblox", { n }, t("research.rb_run"));
      activeRb = job.id;
      showJob(rbJob, activeRb);
      const fin = await finished(job.id);
      activeRb = null;
      showJob(rbJob, null);
      if (fin.status === "done") { renderBrief(fin.result?.brief); toast(t("research.rb_done"), "ok"); }
      else if (fin.status === "cancelled") toast(t("produce.cancelled"));
      else toast(fin.error || t("common.error"), "bad");
    } catch (e) { activeRb = null; showJob(rbJob, null); toast(errText(e), "bad"); }
    rbBtn.disabled = false;
  }

  // ───────────────────────── imágenes abiertas
  const qIn = h("input", { type: "text", id: "im-q", maxlength: 120, placeholder: t("research.im_ph"), onKeydown: (e) => { if (e.key === "Enter") runImages(); } });
  const srcBoxes = SOURCES.map(([id, key]) => ({ id, el: h("input", { type: "checkbox", id: `src-${id}`, checked: id === "cleveland" || id === "artic" }), key }));
  const imN = h("input", { type: "number", id: "im-n", min: 1, max: 12, value: 4, inputmode: "numeric" });
  const storeCb = h("input", { type: "checkbox", id: "im-store" });
  const dsSel = h("select", { id: "im-ds", "aria-label": t("research.im_store_in") });
  const imBtn = h("button", { class: "btn primary", type: "button", onClick: runImages }, icon("search"), t("research.im_run"));
  const imJob = h("div", { class: "col", "aria-live": "polite" });
  const imOut = h("div", { class: "col" });
  function fillDatasets() {
    clear(dsSel);
    const names = new Set(S.datasets.map((d) => d.name));
    names.add("investigacion");
    for (const n of names) dsSel.append(h("option", { value: n, selected: n === "investigacion" }, n));
    dsSel.hidden = ![...names].some((n) => n !== "default" && n !== "investigacion");
  }
  const prefill = mem.get("im_q_prefill", "");
  if (prefill) { qIn.value = prefill; mem.set("im_q_prefill", ""); }                       // viene de «Buscar más vistas»: se ve y se edita antes de buscar; no se busca solo
  async function runImages() {
    if (activeIm) return;
    const query = qIn.value.trim();
    if (!query) { toast(t("research.im_need_query"), "bad"); qIn.focus(); return; }
    const sources = srcBoxes.filter((s) => s.el.checked).map((s) => s.id);
    if (!sources.length) { toast(t("research.im_need_source"), "bad"); return; }
    const params = { query, sources, n: Math.max(1, Math.min(12, Number(imN.value) || 4)), public_domain_only: true };
    if (storeCb.checked) params.store_in = dsSel.value;
    imBtn.disabled = true;
    clear(imOut);
    try {
      const job = await submitJob("research_images", params, t("research.im_run"));
      activeIm = job.id;
      showJob(imJob, activeIm);
      const fin = await finished(job.id);
      activeIm = null;
      showJob(imJob, null);
      if (fin.status === "done") {
        renderImages(fin.result);
        if (params.store_in) { await loadDatasets(); await loadItems(); }
      } else if (fin.status === "cancelled") toast(t("produce.cancelled"));
      else toast(fin.error || t("common.error"), "bad");
    } catch (e) { activeIm = null; showJob(imJob, null); toast(errText(e), "bad"); }
    imBtn.disabled = false;
  }
  function renderImages(r) {
    clear(imOut);
    imOut.append(h("p", { class: "note" }, icon("info", "sm"), " ", t("research.im_memory_only")));
    const fallidas = new Set(sourceErrors(r.errors).map(([src]) => src));
    const consultadas = (r.sources || []).filter((s) => !fallidas.has(s));
    // «No se encontró nada» solo es cierto si alguna fuente llegó a contestar; si todas se negaron, lo único que hay que decir es por qué.
    if (!r.results.length && (consultadas.length || !fallidas.size)) imOut.append(h("p", { class: "note warn" }, t("research.im_empty")));
    for (const x of r.results) {
      const url = safeUrl(x.page_url);
      imOut.append(h("article", { class: "card", style: { boxShadow: "none" } },
        h("div", { class: "row" }, h("strong", { class: "grow" }, x.title || t("research.untitled")), x.license ? chip(x.license, "ok") : chip(t("research.no_license"), "warn")),
        h("p", { class: "small muted" }, [x.creator, x.source].filter(Boolean).join(" · ")),
        x.error ? h("p", { class: "note bad" }, t("research.im_error", { why: x.error })) : h("div", { class: "col" },
          swatches(x.palette, { label: t("common.palette") }),
          h("div", { class: "chips" }, chip(`${t("research.style")}: ${styleName(x.style_guess)}`, "info", t("research.estimate_why")), x.shading ? chip(`${t("research.shading")}: ${shadeName(x.shading)}`) : null,
            x.pixel_art ? chip(t("research.pixel_art")) : null, x.outlined ? chip(t("research.outlined")) : null, x.stored_as ? chip(t("research.stored_as", { label: x.stored_as }), "accent") : null)),
        h("div", { class: "row" },
          url ? h("a", { href: url, target: "_blank", rel: "noopener noreferrer", class: "small grow" }, icon("link", "sm"), " ", t("research.open_source")) : null,
          url && !x.error ? h("button", { class: "btn sm", type: "button", title: t("research.add_ref_hint"), onClick: (e) => addAsReference(x, url, e.currentTarget) }, icon("plus", "sm"), t("research.add_ref")) : null)));
    }
    for (const [src, raw] of sourceErrors(r.errors)) imOut.append(h("p", { class: "note warn" }, srcErrorText(src, raw)));
  }

  // La obra se baja ahora (en memoria, con las mismas reglas que «Agregar desde un enlace») y queda como la próxima imagen numerada, con su licencia y su autor.
  async function addAsReference(x, url, btn) {
    btn.disabled = true;
    try {
      const r = await post(`/api/datasets/${enc(S.dataset)}/items/url`, { url, license: x.license || "sin verificar", author: x.creator || "", note: x.title || "" });
      await loadItems();
      await loadDatasets();
      toast(r.new ? t(S.dataset === "default" ? "research.add_ref_done1" : "research.add_ref_done", { label: r.item.label, ds: S.dataset }) : t("refs.duplicate", { label: r.item.label }), r.new ? "ok" : "");
      btn.replaceChildren(icon("check", "sm"), t("research.add_ref_added", { label: r.item.label }));
    } catch (e) {
      btn.disabled = false;
      toast(errText(e), "bad");
    }
  }

  function showJob(el, id) {
    clear(el);
    const j = id ? jobs.map.get(id) : null;
    if (!j) return;
    el.append(h("div", { class: "job" },
      h("div", { class: "t" }, h("span", { class: "grow" }, j.title || j.kind), h("button", { class: "btn sm danger", type: "button", onClick: () => cancelJob(j.id).catch((e) => toast(errText(e), "bad")) }, icon("stop", "sm"), t("common.cancel"))),
      bar(j.progress, { indeterminate: !(j.progress > 0), label: j.title }), h("div", { class: "m" }, j.message || t("jobs.starting"))));
  }
  cleanup.push(bus.on("jobs", (j) => { if (j.id === activeRb) showJob(rbJob, activeRb); if (j.id === activeIm) showJob(imJob, activeIm); }));

  // ───────────────────────── página
  const card = (title, ...kids) => h("section", { class: "card" }, h("header", null, h("h2", null, title)), ...kids);
  root.append(
    h("div", { class: "page-head" }, h("div", null, h("h1", null, t("nav.research")), h("p", null, t("research.lead")))),
    h("div", { class: "layout-2" },
      h("div", { class: "stack" },
        card(t("research.rb_title"), h("p", { class: "hint" }, t("research.rb_hint")),
          h("div", { class: "row" }, h("label", { class: "field", for: "rb-n", style: { maxWidth: "9em" } }, t("research.rb_n"), nIn), rbBtn), rbJob, rbOut)),
      h("div", { class: "stack" },
        card(t("research.im_title"), h("p", { class: "hint" }, t("research.im_hint")),
          h("label", { class: "field", for: "im-q" }, t("research.im_query"), qIn),
          h("fieldset", { class: "q" }, h("legend", null, t("research.im_sources")), h("div", { class: "choices" }, ...srcBoxes.map((s) => h("label", { class: "choice", for: `src-${s.id}` }, s.el, h("span", null, t(s.key)))))),
          h("div", { class: "row", style: { margin: "6px 0" } }, h("label", { class: "field", for: "im-n", style: { maxWidth: "9em" } }, t("research.im_n"), imN),
            h("label", { class: "check", for: "im-store" }, storeCb, h("span", null, t("research.im_store"), h("span", { class: "hint", style: { display: "block" } }, t("research.im_store_hint")))), dsSel),
          h("div", { class: "row" }, imBtn), imJob, imOut))));

  fillDatasets();
  cleanup.push(bus.on("datasets", fillDatasets));
  loadBrief();
  loadDatasets().then(fillDatasets).catch(() => {});
  return { unmount() { cleanup.forEach((f) => f()); } };
}
