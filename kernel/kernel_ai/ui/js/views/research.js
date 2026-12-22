// Investigación: juegos más jugados de Roblox (solo mecánicas) e imágenes de fuentes abiertas analizadas EN MEMORIA.
import { bus, cancelJob, errText, finished, get, jobs, submitJob } from "../api.js";
import { bar, chip, clear, fmtDate, h, icon, pct, safeUrl, swatches, toast } from "../dom.js";
import { lang, t } from "../i18n.js";
import { S, loadDatasets, loadItems, mem } from "../store.js";

const SOURCES = [["cleveland", "research.src_cleveland"], ["artic", "research.src_artic"], ["openverse", "research.src_openverse"], ["wikimedia", "research.src_wikimedia"]];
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
  }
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
    if (!r.results.length) imOut.append(h("p", { class: "note warn" }, t("research.im_empty")));
    for (const x of r.results) {
      const url = safeUrl(x.page_url);
      imOut.append(h("article", { class: "card", style: { boxShadow: "none" } },
        h("div", { class: "row" }, h("strong", { class: "grow" }, x.title || t("research.untitled")), x.license ? chip(x.license, "ok") : chip(t("research.no_license"), "warn")),
        h("p", { class: "small muted" }, [x.creator, x.source].filter(Boolean).join(" · ")),
        x.error ? h("p", { class: "note bad" }, t("research.im_error", { why: x.error })) : h("div", { class: "col" },
          swatches(x.palette, { label: t("common.palette") }),
          h("div", { class: "chips" }, chip(`${t("research.style")}: ${x.style_guess}`, "info", t("research.estimate_why")), x.shading ? chip(`${t("research.shading")}: ${x.shading}`) : null,
            x.pixel_art ? chip(t("research.pixel_art")) : null, x.outlined ? chip(t("research.outlined")) : null, x.stored_as ? chip(t("research.stored_as", { label: x.stored_as }), "accent") : null)),
        url ? h("a", { href: url, target: "_blank", rel: "noopener noreferrer", class: "small" }, icon("link", "sm"), " ", t("research.open_source")) : null));
    }
    for (const e of r.errors || []) imOut.append(h("p", { class: "note warn" }, typeof e === "string" ? e : `${e.source || ""}: ${e.error || e.kind || JSON.stringify(e)}`));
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
