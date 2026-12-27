// Producción: estilo → referencias numeradas → descripción → plataforma → producir.
import { bus, cancelJob, enc, errText, finished, get, jobs, post, put, submitJob } from "../api.js";
import { bar, chip, clear, debounce, fmtBytes, h, icon, promptDialog, safeHex, swatches, toast } from "../dom.js";
import { lang, t } from "../i18n.js";
import { S, hasNamedSets, capsule, loadCapsules, loadProjects, mem, setCapsule, setProject } from "../store.js";
import { refsPanel } from "./refs.js";

const EXAMPLES = ["produce.ex1", "produce.ex2", "produce.ex3"];
const KIND = { humanoid: "kind.humanoid", creature: "kind.creature", blob: "kind.blob", prop: "kind.prop" };
const STATUS = { verified: ["ok", "plan.st.verified"], implemented: ["ok", "plan.st.implemented"], prepared: ["warn", "plan.st.prepared"], planned: ["warn", "plan.st.planned"], unverified: ["warn", "plan.st.unverified"] };
const SKIP = { godot_project: "produce.skip_godot", platform: "produce.skip_platform", paint: "produce.skip_paint" };
const METRICS = [["ssim", "metric.ssim", 3], ["psnr_db", "metric.psnr", 1], ["edge_f1", "metric.edge", 2], ["color_hist_distance", "metric.hist", 3]];

export function mount(root) {
  const cleanup = [];
  let brief = mem.get("brief", "");
  let answers = mem.get("answers", { platform: "roblox" });
  let questions = [];
  let plan = null;
  let planError = "";
  let active = null;                 // trabajo lanzado desde acá que sigue corriendo
  let project = null;                // proyecto abierto (con sus salidas)
  let last = null;                   // último resultado para mostrar {kind, file, metrics, steps, skipped}

  // ───────────────────────── 1. estilo
  const stylesEl = h("ul", { class: "styles", role: "radiogroup", "aria-label": t("styles.title") });
  function renderStyles() {
    clear(stylesEl);
    if (!S.capsules.length) {
      stylesEl.append(h("li", { class: "empty" }, t("styles.none"), " ", h("a", { href: "#/train" }, t("styles.learn_first"))));
      return;
    }
    for (const c of S.capsules) {
      const id = `style-${c.id}`;
      const on = c.id === S.capsuleId;
      stylesEl.append(h("li", null, h("label", { class: "style-card" + (on ? " selected" : ""), for: id },
        h("input", { type: "radio", name: "style", id, value: c.id, checked: on, onChange: () => { setCapsule(c.id); renderStyles(); renderSummary(); } }),
        h("div", { class: "col" }, h("h3", null, c.name), swatches(c.palette, { label: t("styles.palette_of", { name: c.name }) }),
          h("div", { class: "sub" }, `${t("mode." + c.mode)} · ${t("styles.sources", { n: c.n_sources })}`)))));
    }
  }

  // ───────────────────────── 2. referencias
  const brefEl = h("textarea", {
    id: "brief", rows: 4, maxlength: 3000, placeholder: t("produce.placeholder"), "aria-describedby": "brief-hint",
    onInput: () => { brief = brefEl.value; mem.set("brief", brief); parseSoon(); renderSummary(); },
  });
  brefEl.value = brief;
  const refs = refsPanel({
    mode: "insert",
    onInsert: (it) => {
      const s = brefEl.selectionStart ?? brefEl.value.length;
      const e = brefEl.selectionEnd ?? s;
      const ins = t("produce.insert_ref", { n: it.seq });
      const pre = brefEl.value.slice(0, s);
      const glue = pre && !/\s$/.test(pre) ? " " : "";
      brefEl.setRangeText(glue + ins, s, e, "end");
      brefEl.dispatchEvent(new Event("input"));
      brefEl.focus();
      toast(t("produce.inserted", { label: it.label }));
    },
  });
  cleanup.push(refs.destroy);

  // ───────────────────────── 3. descripción + lo que entendió el parser
  const parseEl = h("div", { class: "col", "aria-live": "polite" });
  let parseSeq = 0;
  const parseSoon = debounce(async () => {
    const mine = ++parseSeq;
    const text = brief.trim();
    if (!text) { renderParse(null); return; }
    try {
      const r = await post("/api/parse", { text, dataset: S.dataset });
      if (mine === parseSeq) renderParse(r);
    } catch (e) { if (mine === parseSeq) { clear(parseEl); parseEl.append(h("p", { class: "note bad" }, errText(e))); } }
  }, 350);
  cleanup.push(() => parseSoon.cancel());
  cleanup.push(bus.on("items", parseSoon));

  // el parser devuelve identificadores técnicos en inglés (outfit, armor, forest…): acá se pasan a palabras del idioma de la interfaz; lo que no está en la lista se muestra tal cual
  const word = (prefix, id) => { const k = prefix + id; const s = t(k); return s === k ? String(id) : s; };
  const lex = (id) => word("lex.", id);
  function assetRow(a) {
    const bits = [];
    for (const [k, v] of Object.entries(a.params || {})) if (typeof v !== "object") bits.push(chip(v === true ? word("attr.", k) : `${word("attr.", k)}: ${typeof v === "string" ? lex(v) : v}`));
    for (const part of Object.keys(a.colors || {})) bits.push(h("span", { class: "chip" }, h("i", { class: "sw" }), lex(part)));
    const row = h("div", { class: "card", style: { padding: "10px 12px", boxShadow: "none" } },
      h("div", { class: "row tight" }, h("strong", null, `${a.count > 1 ? a.count + "× " : ""}${a.name ? lex(a.name) : t(KIND[a.kind] || "kind.prop")}`), chip(t(KIND[a.kind] || "kind.prop"), "info"), a.role ? chip(t("role." + a.role)) : null,
        ...Object.entries(a.refs || {}).map(([k, v]) => chip(t("parse.ref_" + k, { n: v }), "accent"))),
      bits.length ? h("div", { class: "chips" }, bits) : null,
      ...(a.notes || []).map((n) => h("p", { class: "small muted" }, n)));
    const dots = row.querySelectorAll(".chip > i.sw");
    Object.values(a.colors || {}).forEach((hex, i) => { if (dots[i]) dots[i].style.background = safeHex(hex); });
    return row;
  }
  function renderParse(r) {
    clear(parseEl);
    if (!r) { parseEl.append(h("p", { class: "hint" }, t("produce.parse_empty"))); return; }
    parseEl.append(h("p", { class: "small muted" }, t("produce.parse_title")));
    r.assets.forEach((a) => parseEl.append(assetRow(a)));
    if (r.env) {
      parseEl.append(h("div", { class: "chips" }, chip(t("parse.env"), "info"), r.env.biome ? chip(lex(r.env.biome)) : null, r.env.time ? chip(lex(r.env.time)) : null,
        ...(r.env.mood || []).map((m) => chip(lex(m))), ...(r.env.props || []).map((p) => chip(lex(typeof p === "string" ? p : p.kind || "·")))));
    }
    if (r.style_ref) parseEl.append(chip(t("parse.style_ref", { n: r.style_ref }), "accent"));
    for (const n of r.unresolved_refs || []) parseEl.append(h("p", { class: "note bad" }, t("parse.unresolved", { n })));
    for (const n of r.unused_refs || []) parseEl.append(h("p", { class: "note warn" }, t("parse.unused", { n })));
    if (!r.assets.length && !r.env) parseEl.append(h("p", { class: "note warn" }, t("parse.nothing")));
    if (r.unparsed?.length) parseEl.append(h("p", { class: "small muted" }, t("parse.unparsed", { words: r.unparsed.slice(0, 12).join(", ") })));
    if (r.corrected?.length) parseEl.append(h("p", { class: "small muted" }, t("parse.corrected", { words: r.corrected.map(([a, b]) => `${a} → ${b}`).join(", ") })));
  }

  // ───────────────────────── 4. plataforma
  const questionsEl = h("div", { class: "col" });
  const planEl = h("div", { class: "plan", "aria-live": "polite" });
  async function loadQuestions() {
    const qs = new URLSearchParams({ lang: lang(), ...Object.fromEntries(Object.entries(answers).filter(([k, v]) => k !== "lang" && v)) });
    try {
      questions = (await get(`/api/platform/questions?${qs}`)).questions;
      const valid = new Set(questions.map((q) => q.id));
      for (const k of Object.keys(answers)) if (!valid.has(k) && k !== "lang") delete answers[k];     // una respuesta que ya no aplica (p. ej. «formato») no queda colgada
      answers.lang = answers.lang || lang();
    } catch (e) { toast(errText(e), "bad"); }
    renderQuestions();
    await loadPlan();
  }
  function renderQuestions() {
    clear(questionsEl);
    for (const q of questions) {
      const name = `q-${q.id}`;
      questionsEl.append(h("fieldset", { class: "q" }, h("legend", null, q.text),
        h("div", { class: "choices" }, ...q.options.map((o) => h("label", { class: "choice" },
          h("input", { type: "radio", name, value: o.value, checked: answers[q.id] === o.value, onChange: () => { answers[q.id] = o.value; if (q.id === "platform") { delete answers.dimension; delete answers.target; } mem.set("answers", answers); loadQuestions(); renderSummary(); } }),
          h("span", null, o.label))))));
    }
  }
  async function loadPlan() {
    clear(planEl);
    planError = "";
    plan = null;
    // las preguntas obligatorias que faltan se ven en pantalla: no se manda un pedido que el servidor tiene que rechazar
    if (questions.some((q) => q.required && !answers[q.id])) { planEl.append(h("p", { class: "hint" }, t("plan.incomplete", { why: "" }).trim())); return; }
    try {
      plan = await post("/api/platform/plan", { answers, lang: lang() });
    } catch (e) { plan = null; planError = errText(e); }
    if (!plan) { planEl.append(h("p", { class: "hint" }, t("plan.incomplete", { why: planError }))); return; }
    const [kind, key] = plan.exporter_status === "verified" && plan.verified_here === false ? ["warn", "plan.st.not_here"] : (STATUS[plan.exporter_status] || ["", "plan.st.unverified"]);
    planEl.append(
      h("div", { class: "row", style: { marginBottom: "8px" } }, h("strong", null, t("exporter." + plan.exporter)), chip(t(key), kind), plan.ready ? chip(t("plan.ready"), "ok") : chip(t("plan.not_ready"), "warn"),
        ...(plan.targets || []).map((x) => chip(x))),
      plan.exporter_note ? h("p", { class: "small muted" }, plan.exporter_note) : null,
      section(t("plan.kernel_does"), plan.kernel_does), section(t("plan.you_do"), plan.you_do), section(t("plan.limits"), plan.limits, "warn"));
  }
  const section = (title, items, kind = "") => (items?.length ? h("div", null, h("h3", { class: "small" }, title), h("ul", null, ...items.map((x) => h("li", { class: kind ? "small muted" : "small" }, x)))) : null);

  // ───────────────────────── 5. producir
  const projSel = h("select", { id: "project", "aria-label": t("produce.project"), onChange: async () => { setProject(projSel.value || null); await openProject(); } });
  const sizeSel = h("select", { id: "size" }, ...[256, 384, 512, 768].map((n) => h("option", { value: n, selected: n === 384 }, `${n} px`)));
  const seedIn = h("input", { type: "number", id: "seed", min: 0, max: 2147483647, value: Math.floor(Math.random() * 99999), inputmode: "numeric" });
  const repSel = h("select", { id: "rep", "aria-label": t("produce.repaint_pick") });
  const quickCb = h("input", { type: "checkbox", id: "quick" });
  const repQ = h("select", { id: "repq" }, ...[["fast", 25], ["normal", 90], ["detailed", 240]].map(([k, s]) => h("option", { value: s, selected: k === "normal" }, t("produce.q_" + k))));
  const jobEl = h("div", { class: "col", "aria-live": "polite" });
  const outEl = h("div", { class: "col" });
  const summaryEl = h("dl", { class: "kv" });
  const btnPaint = h("button", { class: "btn primary", type: "button", onClick: () => paint() }, icon("brush"), t("produce.paint"));
  const btnProduce = h("button", { class: "btn", type: "button", onClick: () => produce() }, icon("layers"), t("produce.produce"));
  const btnRepaint = h("button", { class: "btn", type: "button", onClick: () => repaint() }, icon("image"), t("produce.repaint"));

  function renderSummary() {
    clear(summaryEl);
    const c = capsule();
    const row = (k, v) => summaryEl.append(h("dt", null, k), h("dd", null, v));
    row(t("produce.sum_style"), c ? c.name : h("span", { class: "muted" }, t("produce.none")));
    row(t("produce.sum_refs"), hasNamedSets() ? t("produce.sum_refs_n", { n: S.items.length, ds: S.dataset }) : String(S.items.length));
    row(t("produce.sum_platform"), answers.platform ? t("plat." + answers.platform) : h("span", { class: "muted" }, t("produce.none")));
  }
  function renderProjects() {
    clear(projSel);
    projSel.append(h("option", { value: "" }, t("produce.project_auto")));
    for (const p of S.projects) projSel.append(h("option", { value: p.id, selected: p.id === S.projectId }, p.name));
    const elegida = repSel.value;                                  // al rehacer la lista no se pierde la imagen que la persona ya había elegido para repintar
    clear(repSel);
    const pix = S.items.filter((i) => i.has_pixels);
    for (const i of pix) repSel.append(h("option", { value: i.seq, selected: String(i.seq) === elegida }, i.label));
    btnRepaint.disabled = !pix.length;
    repSel.disabled = !pix.length;
  }
  async function openProject() {
    project = null;
    if (S.projectId) { try { project = await get(`/api/projects/${enc(S.projectId)}`); } catch { setProject(null); } }
    renderOutputs();
  }
  async function ensureProject() {
    if (S.projectId) return S.projectId;
    const name = t("produce.quick_project");
    let p = S.projects.find((x) => x.name === name);
    if (!p) p = await post("/api/projects", { name });
    await loadProjects();
    setProject(p.id);
    renderProjects();
    return p.id;
  }
  async function newProject() {
    const name = await promptDialog({ title: t("produce.new_project"), label: t("produce.project_name"), confirm: t("common.create") });
    if (!name) return;
    try {
      const p = await post("/api/projects", { name, dataset: S.dataset, capsule: S.capsuleId, brief, platform: answers });
      await loadProjects();
      setProject(p.id);
      renderProjects();
      await openProject();
    } catch (e) { toast(errText(e), "bad"); }
  }

  function need({ needBrief = true } = {}) {
    if (!S.capsuleId) { toast(t("produce.need_style"), "bad"); document.querySelector(".style-card, .empty a")?.focus?.(); return false; }
    if (needBrief && !brief.trim()) { toast(t("produce.need_brief"), "bad"); brefEl.focus(); return false; }
    return true;
  }
  function busy(on) { [btnPaint, btnProduce, btnRepaint].forEach((b) => { b.disabled = on || (b === btnRepaint && !S.items.some((i) => i.has_pixels)); }); }

  async function run(kind, params, title, done) {
    if (active) return;
    busy(true);
    try {
      const job = await submitJob(kind, params, title);
      active = job.id;
      renderJob();
      const fin = await finished(job.id);
      active = null;
      renderJob();
      if (fin.status === "done") { await done(fin.result || {}); }
      else if (fin.status === "cancelled") toast(t("produce.cancelled"));
      else toast(fin.error || fin.message || t("common.error"), "bad");
    } catch (e) { active = null; renderJob(); toast(errText(e), "bad"); }
    busy(false);
  }
  function paint() {
    if (!need()) return;
    ensureProject().then((pid) => run("paint", { text: brief, capsule: S.capsuleId, dataset: S.dataset, size: Number(sizeSel.value), seed: Number(seedIn.value) || 0, project: pid }, t("produce.paint"), async (res) => {
      last = { kind: "paint", file: res.file, mode: res.style?.mode, report: res.report };
      await refreshProject();
    })).catch((e) => toast(errText(e), "bad"));
  }
  function repaint() {
    if (!need({ needBrief: false })) return;
    const seq = Number(repSel.value);                              // se lee al tocar el botón: crear el proyecto rehace la pantalla
    ensureProject().then((pid) => run("repaint", { seq, capsule: S.capsuleId, dataset: S.dataset, size: Number(sizeSel.value), seconds: Number(repQ.value), seed: Number(seedIn.value) || 0, project: pid }, t("produce.repaint"), async (res) => {
      last = { kind: "repaint", file: res.file, metrics: res.metrics, strokes: res.strokes, grid: res.grid, colors: res.colors, mode: res.style?.mode };
      await refreshProject();
    })).catch((e) => toast(errText(e), "bad"));
  }
  async function produce() {
    if (!need({ needBrief: false })) return;
    if (!answers.platform) { toast(t("produce.need_platform"), "bad"); return; }
    try {
      const pid = await ensureProject();
      await put(`/api/projects/${enc(pid)}`, { brief, capsule: S.capsuleId, dataset: S.dataset, platform: answers });
      await run("produce", { project: pid, size: Number(sizeSel.value), seed: Number(seedIn.value) || 0, verify: true, quick: quickCb.checked }, t("produce.produce"), async (res) => {
        last = { kind: "produce", steps: res.steps, skipped: res.skipped, files: res.files, mode: capsule()?.mode };
        await refreshProject();
      });
    } catch (e) { toast(errText(e), "bad"); }
  }
  async function refreshProject() { await loadProjects(); renderProjects(); await openProject(); }

  function renderJob() {
    clear(jobEl);
    const j = active ? jobs.map.get(active) : null;
    if (!j) return;
    jobEl.append(h("div", { class: "job" },
      h("div", { class: "t" }, h("span", { class: "grow" }, j.title || j.kind), h("button", { class: "btn sm danger", type: "button", onClick: () => cancelJob(j.id).catch((e) => toast(errText(e), "bad")) }, icon("stop", "sm"), t("common.cancel"))),
      bar(j.progress, { indeterminate: !(j.progress > 0), label: j.title || j.kind }), h("div", { class: "m" }, j.message || t("jobs.starting"))));
  }
  cleanup.push(bus.on("jobs", (j) => { if (j.id === active) renderJob(); }));

  // Un paso hecho de «producir». Lo verificado se dice con lo que de verdad se hizo: Roblox con pruebas simuladas, Godot con el motor real.
  function stepItem(s) {
    if (s.step === "godot_project") {
      const [kind, key] = s.verified === true ? ["ok", "produce.verified_godot"] : s.verified === false ? ["bad", "produce.godot_failed"] : ["warn", "produce.godot_unverified"];
      return h("li", { class: "small" }, chip(t(kind === "bad" ? "produce.failed" : "produce.done"), kind), " ", t("step.godot_project"), " · ", t("produce.dim_" + s.dimension), " · ", t(key),
        (s.builds || []).length ? h("ul", null, ...s.builds.map((b) => h("li", { class: "tiny" }, chip(b.label || b.target, b.status === "pasó" ? "ok" : "bad"), " ",
          b.status !== "pasó" ? t("produce.build_failed") : b.run === "pasó" ? t("produce.build_run") : t("produce.build_exported")))) : null);
    }
    return h("li", { class: "small" }, chip(t("produce.done"), "ok"), " ", t("step." + s.step), s.verified === true ? " · " + t("produce.verified_mocks") : s.verified === false && s.step === "roblox_game" ? " · " + t("produce.not_verified") : "");
  }

  function renderOutputs() {
    clear(outEl);
    if (last?.kind === "paint" || last?.kind === "repaint") {
      const src = last.file && S.projectId ? `/api/projects/${enc(S.projectId)}/outputs/${enc(last.file)}` : "";
      if (src) outEl.append(h("div", { class: "preview" + (last.mode === "pixel" ? " pixel" : "") }, h("img", { src, alt: t(last.kind === "repaint" ? "produce.alt_repaint" : "produce.alt_paint"), width: 512, height: 512 })));
      if (last.kind === "repaint" && last.metrics) {
        outEl.append(h("p", { class: "hint" }, t("produce.side_by_side")), h("p", { class: "hint" }, t("produce.repaint_hint")),
          h("dl", { class: "kv" }, ...METRICS.flatMap(([k, lab, d]) => (typeof last.metrics[k] === "number" ? [h("dt", null, t(lab)), h("dd", null, last.metrics[k].toFixed(d))] : [])), ...(last.grid ? [h("dt", null, t("metric.grid")), h("dd", null, `${last.grid[0]}×${last.grid[1]}`), h("dt", null, t("metric.colors")), h("dd", null, String(last.colors))]
            : [h("dt", null, t("metric.strokes")), h("dd", null, String(last.strokes ?? "—"))])));
      }
    }
    if (last?.kind === "produce") {
      outEl.append(h("ul", { class: "plan" }, ...(last.steps || []).map(stepItem),
        ...(last.skipped || []).map((s) => h("li", { class: "small" }, chip(t("produce.skipped"), "warn"), " ", t("step." + s.step), ": ", SKIP[s.step] ? t(SKIP[s.step]) : s.reason))));
    }
    const outs = project?.outputs || [];
    if (outs.length) {
      outEl.append(h("h3", { class: "small" }, t("produce.outputs")), h("ul", { class: "outputs" }, ...[...outs].sort((a, b) => String(b.modified).localeCompare(String(a.modified))).map((o) => {
        const url = `/api/projects/${enc(project.id)}/outputs/${enc(o.name)}`;
        const png = /\.png$/i.test(o.name);
        return h("li", null, png ? h("img", { src: url, alt: "", width: 44, height: 44, style: { width: "44px", height: "44px", objectFit: "cover", borderRadius: "6px" } }) : icon("file"),
          h("div", { class: "grow small" }, h("div", { style: { overflowWrap: "anywhere", lineHeight: "1.3" }, title: o.name }, o.name), h("div", { class: "muted tiny" }, fmtBytes(o.bytes))),
          h("div", { class: "actions" },
            png ? h("a", { class: "btn sm", href: url, target: "_blank", rel: "noopener" }, t("common.open")) : null,
            h("a", { class: "btn sm", href: url, download: o.name }, icon("download", "sm"), t("common.download"))));
      })));
    } else if (!last) outEl.append(h("p", { class: "hint" }, t("produce.no_outputs")));
  }

  // ───────────────────────── armado de la página
  const stepCard = (n, title, ...kids) => h("section", { class: "card" }, h("header", null, h("span", { class: "step-n", "aria-hidden": "true" }, String(n)), h("h2", null, title)), ...kids);
  root.append(
    h("div", { class: "page-head" }, h("div", null, h("h1", null, t("nav.produce")), h("p", null, t("produce.lead"))), h("a", { class: "btn", href: "#/scenes" }, icon("layers"), t("scenes.title"))),
    h("div", { class: "layout-2" },
      h("div", { class: "stack" },
        stepCard(1, t("styles.title"), h("p", { class: "hint" }, t("styles.hint")), stylesEl, S.capsules.length ? h("div", { class: "row", style: { marginTop: "10px" } }, h("a", { class: "btn sm", href: "#/train" }, icon("plus", "sm"), t("styles.learn_new"))) : null),
        stepCard(2, t("refs.title"), h("p", { class: "hint" }, t("refs.hint")), refs.el),
        stepCard(3, t("produce.brief_title"),
          h("label", { class: "field", for: "brief" }, t("produce.brief_label"), brefEl, h("span", { class: "hint", id: "brief-hint" }, t("produce.brief_hint"))),
          h("div", { class: "chips", style: { margin: "8px 0" } }, ...EXAMPLES.map((k) => h("button", { class: "chip", type: "button", onClick: () => { brefEl.value = t(k); brefEl.dispatchEvent(new Event("input")); } }, t(k)))), parseEl),
        stepCard(4, t("plan.title"), h("p", { class: "hint" }, t("plan.hint")), questionsEl, h("hr", { class: "divider" }), planEl)),
      h("div", { class: "stack sticky" },
        h("section", { class: "card" }, h("header", null, h("span", { class: "step-n", "aria-hidden": "true" }, "5"), h("h2", null, t("produce.make"))),
          summaryEl,
          h("div", { class: "row", style: { margin: "12px 0 4px" } }, h("label", { class: "field grow", for: "project" }, t("produce.project"), projSel), h("button", { class: "btn sm", type: "button", onClick: newProject }, icon("plus", "sm"), t("common.new"))),
          h("details", { style: { margin: "6px 0 12px" } }, h("summary", { class: "small" }, t("produce.options")),
            h("div", { class: "grid-2", style: { marginTop: "8px" } }, h("label", { class: "field", for: "size" }, t("produce.size"), sizeSel),
              h("label", { class: "field", for: "seed" }, t("produce.seed"), seedIn)),
            h("label", { class: "field", for: "repq", style: { marginTop: "10px" } }, t("produce.repaint_quality"), repQ),
            h("label", { class: "check", for: "quick", style: { marginTop: "10px" } }, quickCb, h("span", null, t("produce.quick"), h("span", { class: "hint", style: { display: "block" } }, t("produce.quick_hint"))))),
          h("div", { class: "row" }, btnPaint, btnProduce),
          h("div", { class: "row", style: { marginTop: "10px" } }, h("label", { class: "field grow", for: "rep" }, t("produce.repaint_pick"), repSel), btnRepaint),
          h("p", { class: "hint", style: { marginTop: "8px" } }, t("produce.hint_buttons")),
          jobEl, outEl))));

  // ───────────────────────── arranque
  renderStyles(); renderSummary(); renderProjects(); renderOutputs(); renderParse(null); refs.refresh();
  cleanup.push(bus.on("capsules", () => { renderStyles(); renderSummary(); }));
  cleanup.push(bus.on("items", () => { renderSummary(); renderProjects(); }));
  cleanup.push(bus.on("projects", renderProjects));
  parseSoon();
  loadQuestions();
  (async () => { try { await Promise.all([loadCapsules(), loadProjects()]); renderStyles(); renderProjects(); await openProject(); } catch (e) { toast(errText(e), "bad"); } })();
  return { unmount() { cleanup.forEach((f) => f()); } };
}
