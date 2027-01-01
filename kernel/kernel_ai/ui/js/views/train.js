// Entrenamiento: referencias → aprender un estilo («cápsula») → exportar / importar / mezclar.
import { bus, cancelJob, del, enc, errText, finished, get, jobs, post, submitJob } from "../api.js";
import { bar, chip, clear, confirmDialog, copyText, dialog, fmtDate, h, icon, promptDialog, safeHex, swatches, toast } from "../dom.js";
import { t } from "../i18n.js";
import { S, loadCapsules, setCapsule } from "../store.js";
import { refsPanel } from "./refs.js";

const MODES = ["painterly", "smooth", "flat", "cel", "line", "pixel"];
const MAX_TEXT = 13 * 1024 * 1024;
/** El servidor deja escrito en español cómo se obtuvo la pincelada; acá se traduce lo conocido y lo demás se muestra tal cual. */
function howText(src) {
  if (!src) return "";
  if (src.includes("sin refinar")) return t("train.how_measured");
  if (src.startsWith("refinado")) return t("train.how_refined");
  if (src.includes("no mejoró")) return t("train.how_refine_failed");
  return src;
}

export function mount(root) {
  const cleanup = [];
  const selected = new Set();
  let active = null;
  let gitActive = null;

  const refs = refsPanel({ mode: "select", selected, onSelection: () => updateFit(), license: "propia" });
  cleanup.push(refs.destroy);

  // ───────────────────────── aprender
  const nameIn = h("input", { type: "text", id: "fit-name", maxlength: 60, placeholder: t("train.name_ph") });
  const modeSel = h("select", { id: "fit-mode" }, h("option", { value: "" }, t("train.mode_auto")), ...MODES.map((m) => h("option", { value: m }, t("mode." + m))));
  const refineCb = h("input", { type: "checkbox", id: "fit-refine" });
  const fitBtn = h("button", { class: "btn primary", type: "button", onClick: fit }, icon("brush"), t("train.fit"));
  const fitInfo = h("p", { class: "hint", role: "status" });
  const jobEl = h("div", { class: "col", "aria-live": "polite" });
  function updateFit() {
    const withPix = S.items.filter((i) => i.has_pixels);
    const n = selected.size || withPix.length;
    fitBtn.disabled = !!active || !withPix.length;
    fitInfo.textContent = !withPix.length ? t("train.fit_none") : selected.size ? t("train.fit_sel", { n: selected.size }) : t("train.fit_all", { n: withPix.length });
    if (!nameIn.value) nameIn.placeholder = t("train.name_n", { n: S.capsules.length + 1 });
    return n;
  }
  async function fit() {
    const seqs = [...selected].sort((a, b) => a - b);
    const params = { dataset: S.dataset, name: nameIn.value.trim() || t("train.name_n", { n: S.capsules.length + 1 }), refine: refineCb.checked };
    if (seqs.length) params.seqs = seqs;
    if (modeSel.value) params.mode = modeSel.value;
    fitBtn.disabled = true;
    try {
      const job = await submitJob("fit", params, t("train.fit"));
      active = job.id;
      renderJob();
      const fin = await finished(job.id);
      active = null;
      renderJob();
      if (fin.status === "done") {
        await loadCapsules();
        const cap = fin.result?.capsule;
        if (cap?.id) setCapsule(cap.id);
        toast(t("train.learned", { name: cap?.name || params.name }), "ok");
        nameIn.value = "";
        renderStyles(cap?.id);
      } else if (fin.status === "cancelled") toast(t("produce.cancelled"));
      else toast(fin.error || t("common.error"), "bad");
    } catch (e) { active = null; renderJob(); toast(errText(e), "bad"); }
    updateFit();
  }
  function renderJobInto(el, id) {
    clear(el);
    const j = id ? jobs.map.get(id) : null;
    if (!j) return;
    el.append(h("div", { class: "job" },
      h("div", { class: "t" }, h("span", { class: "grow" }, j.title || j.kind), h("button", { class: "btn sm danger", type: "button", onClick: () => cancelJob(j.id).catch((e) => toast(errText(e), "bad")) }, icon("stop", "sm"), t("common.cancel"))),
      bar(j.progress, { indeterminate: !(j.progress > 0), label: j.title }), h("div", { class: "m" }, j.message || t("jobs.starting"))));
  }
  const renderJob = () => renderJobInto(jobEl, active);
  cleanup.push(bus.on("jobs", (j) => { if (j.id === active) renderJob(); if (j.id === gitActive) renderJobInto(gitJobEl, gitActive); }));

  // ───────────────────────── estilos aprendidos
  const stylesEl = h("ul", { class: "styles" });
  function renderStyles(flash) {
    clear(stylesEl);
    if (!S.capsules.length) { stylesEl.append(h("li", { class: "empty" }, t("train.no_styles"))); return; }
    for (const c of S.capsules) {
      stylesEl.append(h("li", null, h("div", { class: "style-card" + (c.id === flash ? " selected" : ""), style: { cursor: "default" } },
        icon("brush"),
        h("div", { class: "col" },
          h("h3", null, c.name),
          swatches(c.palette, { label: t("styles.palette_of", { name: c.name }) }),
          h("div", { class: "sub" }, `${t("mode." + c.mode)} · ${t("styles.sources", { n: c.n_sources })} · ${fmtDate(c.created)}`),
          c.summary ? h("div", { class: "small muted" }, c.summary) : null),
        h("div", { class: "actions" },
          h("button", { class: "btn sm", type: "button", onClick: () => detail(c) }, icon("info", "sm"), t("train.detail")),
          h("button", { class: "btn sm", type: "button", onClick: () => exportStyle(c) }, icon("copy", "sm"), t("train.export")),
          h("button", { class: "btn sm danger", type: "button", onClick: () => removeStyle(c) }, icon("trash", "sm"), t("common.delete"))))));
    }
  }
  async function detail(c) {
    let d;
    try { d = await get(`/api/capsules/${enc(c.id)}`); } catch (e) { toast(errText(e), "bad"); return; }
    const tone = d.tone || {};
    const dna = d.stroke?.dna || {};
    const kv = (rows) => h("dl", { class: "kv" }, ...rows.filter(([, v]) => v != null && v !== "").flatMap(([k, v]) => [h("dt", null, k), h("dd", null, String(v))]));
    const num = (x, dg = 2) => (typeof x === "number" ? x.toFixed(dg) : x);
    const body = h("div", { class: "col" },
      h("p", null, d.summary),
      swatches(d.palette_full, { lg: true, label: t("styles.palette_of", { name: d.name }) }),
      h("div", { class: "chips" }, ...d.palette_full.map((p) => h("span", { class: "chip" }, h("i", { class: "sw", style: { background: safeHex(p.hex) } }), `${p.hex} · ${(p.weight * 100).toFixed(0)} %`))),
      h("h3", { class: "small" }, t("train.d_tone")),
      kv([[t("train.d_key"), tone.key], [t("train.d_sat"), tone.saturation], [t("train.d_scheme"), tone.scheme], [t("train.d_light"), tone.light_known ? `${num(tone.light_azimuth_deg, 0)}°` : t("train.d_light_unknown")], [t("train.d_contrast"), num(tone.contrast)], [t("train.d_softness"), num(tone.softness)]]),
      h("h3", { class: "small" }, t("train.d_stroke")),
      kv([[t("train.d_brush"), typeof dna.brush === "string" ? dna.brush.replaceAll("_", " ") : (dna.brush || []).map((b) => String(b[0]).replaceAll("_", " ")).join(" + ")], [t("train.d_layers"), dna.n_layers], [t("train.d_radius"), dna.radius_max != null ? `${num(dna.radius_min, 3)} – ${num(dna.radius_max, 3)}` : ""], [t("train.d_outline"), d.line?.outlined ? t("common.yes") : t("common.no")]]),
      h("h3", { class: "small" }, t("train.d_origin")),
      kv([[t("train.d_images"), d.fit_report?.n_images], [t("train.d_how"), howText(d.fit_report?.dna_source)],
        [t("train.d_blend"), (d.fit_report?.blend_of || []).map((b) => `${b.name} (${Math.round(b.weight * 100)} %)`).join(", ")], [t("train.d_created"), fmtDate(d.created)], [t("train.d_id"), d.id]]),
      d.limits?.length ? h("div", { class: "note warn" }, h("strong", null, t("train.d_limits")), h("ul", null, ...d.limits.map((x) => h("li", null, x)))) : null);
    await dialog({ title: d.name, body, wide: true, actions: [{ label: t("common.close"), kind: "primary" }] });
  }
  async function exportStyle(c) {
    let text;
    try { text = (await get(`/api/capsules/${enc(c.id)}/export?format=json`)).text; } catch (e) { toast(errText(e), "bad"); return; }
    const ta = h("textarea", { readonly: true, rows: 8, "aria-label": t("train.export_block"), class: "mono" });
    ta.value = text;
    await dialog({
      title: t("train.export_title", { name: c.name }),
      body: h("div", { class: "col" }, h("p", { class: "hint" }, t("train.export_hint")), ta, h("p", { class: "small muted" }, t("train.export_size", { kb: Math.ceil(text.length / 1024) }))),
      actions: [
        { label: t("common.copy"), keepOpen: true, onClick: async () => { const ok = await copyText(text); toast(ok ? t("common.copied") : t("common.copy_failed"), ok ? "ok" : "bad"); } },
        { label: t("common.download"), keepOpen: true, onClick: () => { const a = h("a", { href: `/api/capsules/${enc(c.id)}/export`, download: "" }); document.body.append(a); a.click(); a.remove(); } },
        { label: t("common.close"), kind: "primary" },
      ],
    });
  }
  async function removeStyle(c) {
    if (!(await confirmDialog({ title: t("train.delete_title", { name: c.name }), body: t("train.delete_body"), confirm: t("common.delete"), danger: true }))) return;
    try { await del(`/api/capsules/${enc(c.id)}`); await loadCapsules(); renderStyles(); toast(t("train.deleted", { name: c.name })); } catch (e) { toast(errText(e), "bad"); }
  }

  // ───────────────────────── mezclar
  async function blend() {
    if (S.capsules.length < 2) { toast(t("train.blend_need"), "bad"); return; }
    const rows = S.capsules.map((c) => {
      const cb = h("input", { type: "checkbox", id: `bl-${c.id}`, "aria-label": c.name });
      const w = h("input", { type: "range", min: 1, max: 100, value: 50, "aria-label": t("train.blend_weight", { name: c.name }), disabled: true });
      const out = h("span", { class: "small muted", style: { minWidth: "2.5em", textAlign: "right" } }, "50");
      cb.addEventListener("change", () => { w.disabled = !cb.checked; });
      w.addEventListener("input", () => { out.textContent = w.value; });
      return { c, cb, w, el: h("div", { class: "row", style: { flexWrap: "nowrap" } }, cb, h("label", { for: cb.id, class: "grow" }, h("strong", null, c.name), swatches(c.palette)), h("div", { style: { width: "130px" } }, w), out) };
    });
    const nameIn2 = h("input", { type: "text", id: "bl-name", maxlength: 60, value: t("train.blend_default") });
    const err = h("p", { class: "note bad", hidden: true });
    const res = await dialog({
      title: t("train.blend_title"),
      body: h("div", { class: "col" }, h("p", { class: "hint" }, t("train.blend_hint")), ...rows.map((r) => r.el), h("label", { class: "field", for: "bl-name" }, t("train.blend_name"), nameIn2), err),
      actions: [{ label: t("common.cancel"), value: null }, {
        label: t("train.blend_do"), kind: "primary", value: "go",
        onClick: () => { const n = rows.filter((r) => r.cb.checked).length; if (n < 2 || n > 8) { err.hidden = false; err.textContent = t("train.blend_range"); return false; } return true; },
      }],
    });
    if (res !== "go") return;
    const parts = rows.filter((r) => r.cb.checked).map((r) => ({ id: r.c.id, weight: Number(r.w.value) / 100 }));
    try {
      const cap = await post("/api/capsules/blend", { parts, name: nameIn2.value.trim() || t("train.blend_default") });
      await loadCapsules();
      setCapsule(cap.id);
      renderStyles(cap.id);
      toast(t("train.blended", { name: cap.name }), "ok");
    } catch (e) { toast(errText(e), "bad"); }
  }

  // ───────────────────────── importar
  const pasteIn = h("textarea", { id: "paste", rows: 5, class: "mono", placeholder: "-----BEGIN KERNEL STYLE-----", spellcheck: "false", "aria-label": t("train.import_label"), "aria-describedby": "paste-hint" });
  const fileIn = h("input", { type: "file", accept: ".txt,.json,text/plain,application/json", class: "sr-only", id: "style-file", onChange: onFile });
  async function onFile() {
    const f = fileIn.files[0];
    fileIn.value = "";
    if (!f) return;
    if (f.size > MAX_TEXT) { toast(t("train.import_big"), "bad"); return; }
    pasteIn.value = await f.text();
    toast(t("train.import_loaded", { name: f.name }));
  }
  async function importStyle() {
    const text = pasteIn.value.trim();
    if (!text) { toast(t("train.import_empty"), "bad"); pasteIn.focus(); return; }
    try {
      const cap = await post("/api/capsules/import", { text });
      pasteIn.value = "";
      await loadCapsules();
      setCapsule(cap.id);
      renderStyles(cap.id);
      toast(t("train.imported", { name: cap.name }), "ok");
    } catch (e) { toast(errText(e), "bad"); }
  }

  // ───────────────────────── traer estilos de una rama de GitHub
  const gitUrl = h("input", { type: "url", id: "git-url", inputmode: "url", autocomplete: "off", spellcheck: "false", maxlength: 300, placeholder: t("train.git_url_ph") });
  const gitRef = h("input", { type: "text", id: "git-ref", autocomplete: "off", spellcheck: "false", maxlength: 100, placeholder: t("train.git_ref_ph") });
  const gitPath = h("input", { type: "text", id: "git-path", autocomplete: "off", spellcheck: "false", maxlength: 120, placeholder: t("train.git_path_ph") });
  const gitBtn = h("button", { class: "btn sm primary", type: "button", onClick: importGit }, icon("upload", "sm"), t("train.git_do"));
  const gitJobEl = h("div", { class: "col", "aria-live": "polite" });
  const gitOut = h("div", { class: "col", role: "status", "aria-live": "polite" });
  function showGitResult(res) {
    clear(gitOut);
    const rows = [
      ...res.imported.map((x) => h("li", { class: "ok" }, `✔ ${x.name} · ${x.new ? t("train.git_new") : t("train.git_upd")}`, h("span", { class: "small muted" }, ` ← ${x.file}`))),
      ...res.skipped.map((x) => h("li", { class: "muted" }, `○ ${x.file}: ${x.why}`)),
      ...res.errors.map((x) => h("li", { class: "bad" }, `✘ ${x.file}: ${x.error}`)),
    ];
    gitOut.append(h("p", { class: "small" }, t("train.git_summary", { n: res.imported.length, s: res.skipped.length, e: res.errors.length })), h("ul", { class: "small", style: { margin: 0, paddingLeft: "18px" } }, ...rows));
  }
  async function importGit() {
    const url = gitUrl.value.trim();
    if (!url) { toast(t("train.git_empty"), "bad"); gitUrl.focus(); return; }
    const params = { url };
    if (gitRef.value.trim()) params.ref = gitRef.value.trim();
    if (gitPath.value.trim()) params.path = gitPath.value.trim();
    gitBtn.disabled = true;
    clear(gitOut);
    try {
      const job = await submitJob("capsule_import_git", params, t("train.git_title"));
      gitActive = job.id;
      renderJobInto(gitJobEl, gitActive);
      const fin = await finished(job.id);
      gitActive = null;
      renderJobInto(gitJobEl, null);
      if (fin.status === "done") {
        await loadCapsules();
        renderStyles();
        showGitResult(fin.result);
        const n = fin.result.imported.length;
        toast(t("train.git_summary", { n, s: fin.result.skipped.length, e: fin.result.errors.length }), n ? "ok" : "bad");
      } else if (fin.status === "cancelled") toast(t("produce.cancelled"));
      else toast(fin.error || t("common.error"), "bad");
    } catch (e) { gitActive = null; renderJobInto(gitJobEl, null); toast(errText(e), "bad"); }
    gitBtn.disabled = false;
  }

  // ───────────────────────── aprender una técnica (solo sitios seguros)
  const learnIn = h("input", { type: "text", id: "learn-text", maxlength: 200, autocomplete: "off", placeholder: t("train.learn_ph"), "aria-label": t("train.learn_title") });
  const learnBtn = h("button", { class: "btn sm primary", type: "button", onClick: learn }, t("train.learn_do"));
  const learnJobEl = h("div", { class: "col", "aria-live": "polite" });
  const learnOut = h("div", { class: "col", role: "status", "aria-live": "polite" });
  async function learn() {
    const text = learnIn.value.trim();
    if (!text) { learnIn.focus(); return; }
    learnBtn.disabled = true;
    clear(learnOut);
    try {
      const job = await submitJob("learn", { text }, t("train.learn_title"));
      renderJobInto(learnJobEl, job.id);
      const fin = await finished(job.id);
      renderJobInto(learnJobEl, null);
      if (fin.status === "done") {
        const r = fin.result;
        learnOut.append(h("p", { class: "small" }, t("train.learn_summary", { n: r.nuevas.length, c: r.copias_descartadas, total: r.en_la_libreta })),
          h("ul", { class: "small" }, r.nuevas.slice(0, 20).map((f) => h("li", null, h("a", { href: f.url, target: "_blank", rel: "noopener noreferrer" }, f.titulo || f.url), ` · ${f.fuente} · ${f.licencia}`))));
      } else if (fin.status !== "cancelled") toast(fin.error || t("common.error"), "bad");
    } catch (e) { renderJobInto(learnJobEl, null); toast(errText(e), "bad"); }
    learnBtn.disabled = false;
  }

  // ───────────────────────── recetario técnico
  const tecIn = h("input", { type: "search", id: "tec-text", maxlength: 100, autocomplete: "off", placeholder: t("train.tec_ph"), "aria-label": t("train.tec_title") });
  const tecOut = h("div", { class: "col", role: "status", "aria-live": "polite" });
  async function tecnicas() {
    try {
      const job = await submitJob("techniques", { text: tecIn.value.trim(), n: 40 }, t("train.tec_title"));
      const fin = await finished(job.id);
      if (fin.status !== "done") { toast(fin.error || t("common.error"), "bad"); return; }
      const r = fin.result;
      clear(tecOut);
      tecOut.append(h("p", { class: "small" }, t("train.tec_summary", { n: r.found, total: r.total, e: r.with_effect })),
        h("ul", { class: "small" }, r.terms.map((d) => h("li", null, h("strong", null, d.es), ` (${d.en})`, d.que ? ` — ${d.que}` : "", d.efecto ? ` · ${t("train.tec_effect")}` : "",
          d.fuente ? h("a", { href: d.fuente, target: "_blank", rel: "noopener noreferrer" }, ` ${t("train.tec_more")}`) : null))));
    } catch (e) { toast(errText(e), "bad"); }
  }
  const tecBtn = h("button", { class: "btn sm primary", type: "button", onClick: tecnicas }, t("train.tec_do"));

  // ───────────────────────── visor de video (solo dentro de la app de Android)
  const visorIn = h("input", { type: "url", id: "visor-url", inputmode: "url", autocomplete: "off", maxlength: 300, value: "https://www.youtube.com/", "aria-label": t("train.visor_title") });
  const visorCard = window.KernelAndroid && window.KernelAndroid.openVisor
    ? h("section", { class: "card" }, h("header", null, h("h2", null, t("train.visor_title"))), h("p", { class: "hint" }, t("train.visor_hint")), visorIn,
        h("div", { class: "row" }, h("button", { class: "btn sm primary", type: "button", onClick: () => window.KernelAndroid.openVisor(visorIn.value.trim()) }, t("train.visor_do"))))
    : null;

  // ───────────────────────── estilos medidos en tus réplicas (qué lo hace icónico)
  const medidosEl = h("div", { class: "stack", id: "styles-measured" });
  async function renderMedidos() {
    let d = { estilos: [] };
    try { d = await get("/api/styles/measured"); } catch { /* sin servidor: queda vacío */ }
    clear(medidosEl);
    if (!d.estilos.length) { medidosEl.append(h("p", { class: "empty" }, t("train.measured_none"))); return; }
    for (const e of d.estilos) {
      const top = e.iconico || [];
      medidosEl.append(h("div", { class: "measured-style", "data-char": e.character },
        h("strong", null, `${e.name} · ${t("char.image_n", { n: e.seq })}`), h("span", { class: "hint" }, ` ${e.tipo === "painted" ? t("train.measured_painted") : t("train.measured_pixel")}`),
        top.length ? h("ul", { class: "replica-gates" }, top.map((x) => h("li", null, `${t("desc." + x.descriptor)}: ${x.este} ${t("train.measured_vs")} ${x.otro}`))) : h("p", { class: "hint" }, t("train.measured_alone"))));
    }
  }

  // ───────────────────────── página
  const card = (title, ...kids) => h("section", { class: "card" }, h("header", null, h("h2", null, title)), ...kids);
  root.append(
    h("div", { class: "page-head" }, h("div", null, h("h1", null, t("nav.train")), h("p", null, t("train.lead")))),
    h("div", { class: "layout-2" },
      h("div", { class: "stack" },
        card(t("refs.title"), h("p", { class: "hint" }, t("train.refs_hint")), refs.el),
        card(t("train.fit_title"),
          h("div", { class: "grid-2" }, h("label", { class: "field", for: "fit-name" }, t("train.name"), nameIn), h("label", { class: "field", for: "fit-mode" }, t("train.mode"), modeSel)),
          h("label", { class: "check", for: "fit-refine" }, refineCb, h("span", null, t("train.refine"), h("span", { class: "hint", style: { display: "block" } }, t("train.refine_hint")))),
          h("div", { class: "row" }, fitBtn, fitInfo), jobEl)),
      h("div", { class: "stack" },
        card(t("train.styles_title"),
          h("div", { class: "row", style: { marginBottom: "10px" } }, h("button", { class: "btn sm", type: "button", onClick: blend }, icon("mix", "sm"), t("train.blend")),
            h("a", { class: "btn sm", href: "#import", onClick: (e) => { e.preventDefault(); pasteIn.focus(); pasteIn.scrollIntoView({ block: "center" }); } }, icon("upload", "sm"), t("train.import"))),
          stylesEl),
        card(t("train.measured_title"), h("p", { class: "hint" }, t("train.measured_hint")), medidosEl),
        card(t("train.import_title"), h("p", { class: "hint", id: "paste-hint" }, t("train.import_hint")), pasteIn,
          h("div", { class: "row", style: { marginTop: "10px" } }, h("label", { class: "btn sm", for: "style-file" }, icon("file", "sm"), t("train.import_file"), fileIn), h("button", { class: "btn sm primary", type: "button", onClick: importStyle }, icon("check", "sm"), t("train.import_do")))),
        card(t("train.learn_title"), h("p", { class: "hint" }, t("train.learn_hint")), learnIn, h("div", { class: "row" }, learnBtn), learnJobEl, learnOut),
        card(t("train.tec_title"), h("p", { class: "hint" }, t("train.tec_hint")), tecIn, h("div", { class: "row" }, tecBtn), tecOut),
        visorCard,
        card(t("train.git_title"), h("p", { class: "hint", id: "git-hint" }, t("train.git_hint")),
          h("label", { class: "field", for: "git-url" }, t("train.git_url"), gitUrl),
          h("div", { class: "grid-2" }, h("label", { class: "field", for: "git-ref" }, t("train.git_ref"), gitRef), h("label", { class: "field", for: "git-path" }, t("train.git_path"), gitPath)),
          h("div", { class: "row", style: { marginTop: "10px" } }, gitBtn), gitJobEl, gitOut))));

  renderStyles(); updateFit(); refs.refresh(); renderMedidos();
  cleanup.push(bus.on("capsules", () => { renderStyles(); updateFit(); }), bus.on("items", updateFit));
  loadCapsules().then(() => { renderStyles(); updateFit(); }).catch((e) => toast(errText(e), "bad"));
  return { unmount() { cleanup.forEach((f) => f()); } };
}
