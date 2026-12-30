// «Mis personajes»: la pantalla principal. Lista de personajes y escenarios, y la ficha de cada uno: sus imágenes (las que elijas de la galería, y las que
// sumes después), cómo entrenarlo en palabras y los resultados. El resultado abierto se muestra en views/run.js.
import { bus, cancelJob, del, enc, errText, get, jobs, post, put, submitJob } from "../api.js";
import { bar, chip, clear, confirmDialog, debounce, dialog, fmtDate, h, icon, promptDialog, toast } from "../dom.js";
import { openImageEditor } from "../editor.js";
import { t } from "../i18n.js";
import { isImage, nativePicker, pickNative, uploadFiles } from "../pick.js";
import { mem } from "../store.js";
import { mountRun, runType } from "./run.js";
import { wordsReport } from "../words.js";

export function mount(root) {
  const [, cid, sub, rid] = location.hash.replace(/^#\//, "").split("/");
  if (cid && sub === "runs" && rid) return mountRun(root, cid, rid);
  if (cid) return mountDetail(root, cid);
  return mountList(root);
}

// ───────────────────────── lista
function mountList(root) {
  let alive = true;
  const grid = h("ul", { class: "cards", "aria-label": t("char.title") });
  const guide = h("div", { class: "card empty-guide", hidden: true }, h("h2", null, t("char.empty_title")),
    h("ol", null, h("li", null, t("char.empty_1")), h("li", null, t("char.empty_2")), h("li", null, t("char.empty_3"))));
  root.append(
    h("div", { class: "page-head" },
      h("div", null, h("h1", null, t("char.title")), h("p", null, t("char.lead"))),
      h("div", { class: "row" },
        h("button", { class: "btn primary", type: "button", id: "new-character", onClick: () => create("character") }, icon("plus", "sm"), t("char.new")),
        h("button", { class: "btn", type: "button", id: "new-environment", onClick: () => create("environment") }, icon("image", "sm"), t("char.new_env")),
        h("a", { class: "btn", id: "open-know", href: "#/know" }, icon("info", "sm"), t("know.open")))),
    guide, grid);

  async function create(kind) {
    const name = await promptDialog({ title: t(kind === "environment" ? "char.new_env" : "char.new"), label: t("char.name"), confirm: t("common.create"), maxlength: 60 });
    if (!name) return;
    try {
      const c = await post("/api/characters", { name, kind });
      location.hash = `#/characters/${c.id}`;
    } catch (e) { toast(errText(e), "bad"); }
  }

  const cover = (c) => (c.last_run ? `/api/characters/${enc(c.id)}/runs/${enc(c.last_run.id)}/files/${c.last_run.type === "obra" ? "obra.png" : "recon.png"}`
    : c.cover != null ? `/api/characters/${enc(c.id)}/images/${c.cover}?side=384` : null);

  function card(c) {
    const src = cover(c);
    const last = c.last_run?.pct != null ? t("char.last_pct", { p: `${c.last_run.pct.toLocaleString()} %` }) : "";
    return h("li", null, h("a", { class: "char-card", href: `#/characters/${c.id}` },
      h("div", { class: "cover" }, src ? h("img", { src, alt: "", loading: "lazy" }) : icon(c.kind === "environment" ? "image" : "person")),
      h("div", { class: "cc-body" }, h("h2", null, c.name),
        h("p", { class: "small muted" }, [t("char.n_images", { n: c.n_refs }), last].filter(Boolean).join(" · ")),
        h("div", { class: "chips" }, chip(t("char.kind." + c.kind)), c.last_run ? chip(runType(c.last_run.type), "accent") : null),
        c.broken ? h("p", { class: "note bad" }, t("char.broken")) : null)));
  }

  async function load() {
    const { characters } = await get("/api/characters");
    if (!alive) return;
    clear(grid);
    for (const c of characters) grid.append(card(c));
    guide.hidden = characters.length > 0;
  }
  const off = bus.on("job-finished", (j) => { if (j.kind === "train_character") load().catch(() => {}); });
  const onUploaded = () => load().catch(() => {});
  window.addEventListener("kernel-uploaded", onUploaded);
  load().catch((e) => toast(errText(e), "bad"));
  return { unmount() { alive = false; off(); window.removeEventListener("kernel-uploaded", onUploaded); } };
}

// ───────────────────────── ficha
function mountDetail(root, cid) {
  let alive = true;
  let detail = null;
  let uploading = false;
  const offs = [];
  const base = `/api/characters/${enc(cid)}`;

  const title = h("h1", null, "…");
  const badges = h("div", { class: "row" });
  const head = h("div", { class: "page-head" }, h("div", null, title, badges),
    h("button", { class: "btn sm", type: "button", id: "char-options", onClick: options }, icon("more", "sm"), t("char.options")));
  root.append(h("a", { class: "back", href: "#/characters" }, "← " + t("char.title")), h("div", { class: "stack narrow" }, head));
  const stack = root.querySelector(".stack");

  // ── 1. imágenes
  const thumbs = h("ul", { class: "thumbs whole", "aria-label": t("char.images") });
  const count = h("span", { class: "chip" });
  const addBtn = h("button", { class: "btn primary", type: "button", id: "add-images", onClick: addImages });
  const fileInput = h("input", { type: "file", accept: "image/*,video/*", multiple: true, class: "sr-only", id: "char-files", "aria-label": t("char.add_images"),
    onChange: () => { sendFiles([...fileInput.files]); fileInput.value = ""; } });
  const progressBox = h("div", { class: "col", hidden: true });
  const addHint = h("p", { class: "hint" });
  const imagesCard = h("section", { class: "card drop-zone" }, h("header", null, h("span", { class: "step-n" }, "1"), h("h2", null, t("char.images")), count),
    addHint, h("div", { class: "row" }, addBtn, fileInput), nativePicker() ? null : h("p", { class: "hint mouse-only" }, t("char.drop_hint")), progressBox, thumbs);
  for (const ev of ["dragenter", "dragover"]) imagesCard.addEventListener(ev, (e) => { e.preventDefault(); imagesCard.classList.add("over"); });
  for (const ev of ["dragleave", "drop"]) imagesCard.addEventListener(ev, (e) => { e.preventDefault(); imagesCard.classList.remove("over"); });
  imagesCard.addEventListener("drop", (e) => sendFiles([...(e.dataTransfer?.files || [])]));
  const onPaste = (e) => {
    if (["TEXTAREA", "INPUT"].includes(document.activeElement?.tagName) || document.querySelector("dialog[open]")) return;
    const files = [...(e.clipboardData?.files || [])].filter(isImage);
    if (files.length) { e.preventDefault(); sendFiles(files); }
  };
  document.addEventListener("paste", onPaste);

  function showUpload(ev) {
    progressBox.hidden = false;
    clear(progressBox).append(bar(ev.total ? ev.done / ev.total : 0, { label: t("char.images") }),
      h("p", { class: "hint", role: "status" }, t("char.uploading", { i: Math.min(ev.done + 1, ev.total), n: ev.total })));
  }
  function uploaded(r) {
    progressBox.hidden = true;
    if (r.cancelled) return;
    if (r.added) toast(t("char.added", { n: r.added }), "ok");
    else if (!r.errors.length) toast(r.dup ? t("char.dup", { n: r.dup }) : t("char.none_added"));
    if (r.added && r.dup) toast(t("char.dup", { n: r.dup }));
    for (const e of r.errors.slice(0, 4)) toast(e, "bad");
    load().catch((e) => toast(errText(e), "bad"));
  }
  async function addImages() {
    if (uploading) return;
    if (!nativePicker()) { fileInput.click(); return; }
    uploading = true;
    try { uploaded(await pickNative(`${base}/images`, showUpload)); } finally { uploading = false; }
  }
  async function sendFiles(files) {
    const imgs = files.filter((f) => isImage(f) || /^video\//.test(f.type || ""));
    if (files.length - imgs.length) toast(t("refs.not_image", { n: files.length - imgs.length }), "bad");
    if (!imgs.length || uploading) return;
    uploading = true;
    try { uploaded(await uploadFiles(`${base}/images`, imgs, { "X-Origin": "user" }, showUpload)); } finally { uploading = false; }
  }

  function thumb(img) {
    const view = img.view ? t("char.view." + img.view) : null;
    const state = img.trained ? t("char.learned_badge") : t("char.new_badge");
    const warn = img.warnings?.length ? t("char.warn_badge") : null;
    const label = `${t("char.image_n", { n: img.seq })} · ${[view, state, warn].filter(Boolean).join(" · ")}`;
    return h("li", { class: "thumb-wrap" }, h("button", { class: "thumb", type: "button", "aria-label": label, title: img.name || label, onClick: () => open(img) },
      h("img", { class: "pic", src: `${base}/images/${img.seq}?side=256`, alt: "", loading: "lazy", width: 256, height: 256 }),
      h("span", { class: "num" }, String(img.seq)),
      detail.main === img.seq ? h("span", { class: "star", title: t("char.main_badge") }, "★") : null,
      h("span", { class: "cap" }, [view, state, warn].filter(Boolean).join(" · "))));
  }
  const open = (img) => openImageEditor({ cid, seq: img.seq, isMain: detail.main === img.seq, environment: detail.kind === "environment",
    onChange: () => load().catch((e) => toast(errText(e), "bad")) });

  // ── 2. entrenar
  const brief = h("textarea", { id: "brief-train", maxlength: 500, rows: 3 });
  const examples = h("div", { class: "chips" });
  const preview = h("div", { class: "note", hidden: true, role: "status" });
  const modeBox = h("fieldset", { class: "q" }, h("legend", null, t("char.mode_label")));
  const modeHint = h("p", { class: "hint" });
  const typeBox = h("fieldset", { class: "q" }, h("legend", null, t("char.type_label")));
  const qualityBox = h("fieldset", { class: "q" }, h("legend", null, t("char.q_label")));
  const qHint = h("p", { class: "hint" });
  const intoSelect = h("select", { id: "into-scene" });
  const intoRow = h("label", { class: "field", hidden: true, for: "into-scene" }, t("char.into_scene"), intoSelect);
  const briefHint = h("p", { class: "hint" });
  const trainBtn = h("button", { class: "btn primary", type: "button", id: "train-btn", onClick: train });
  const trainProgress = h("div", { class: "col", hidden: true });
  const trainCard = h("section", { class: "card" }, h("header", null, h("span", { class: "step-n" }, "2"), h("h2", null, t("char.train"))),
    modeBox, modeHint, h("label", { class: "field", for: brief.id }, t("char.brief"), brief), briefHint, examples, preview,
    typeBox, qualityBox, qHint, intoRow, h("div", { class: "row" }, trainBtn), trainProgress);

  let mode = mem.get("mode", "obra");
  if (!["obra", "estudio"].includes(mode)) mode = "obra";
  let quality = mem.get("quality", "normal");
  function choices(box, name, values, current, label, onPick) {
    const row = h("div", { class: "choices" }, values.map((v) => h("label", { class: "choice" },
      h("input", { type: "radio", name, value: v, checked: v === current, onChange: () => onPick(v) }), label(v))));
    box.querySelector(".choices")?.remove();
    box.append(row);
  }
  const isEnv = () => detail?.kind === "environment";
  const obra = () => mode === "obra" && !isEnv();                          // el modo «obra nueva» es solo para personajes; los escenarios siguen con el estudio
  const hintQuality = () => { qHint.textContent = t((obra() ? "char.qo_hint." : "char.q_hint.") + quality); };
  const hintMode = () => {
    modeHint.textContent = t("char.mode_hint." + mode);
    briefHint.textContent = t(obra() ? "char.brief_hint_obra" : "char.brief_hint");
    brief.placeholder = t(isEnv() ? "char.brief_ph_env" : obra() ? "char.brief_ph_obra" : "char.brief_ph");
    typeBox.hidden = isEnv() || obra();
  };

  const parsePreview = debounce(async () => {
    const text = brief.value.trim();
    if (!text) { preview.hidden = true; return; }
    try {
      const o = await post("/api/orders", obra() ? { text, mode: "obra" } : { text });
      if (brief.value.trim() !== text) return;
      const parts = [];
      if (o.understood.length) parts.push(t("char.understood", { x: o.understood.join(" · ") }));
      if (o.notes?.length) parts.push(o.notes.join(" "));
      preview.replaceChildren(parts.join(" — "), wordsReport(o));
      preview.hidden = !parts.length && !o.unparsed.length && !o.entendidas?.length;
    } catch { preview.hidden = true; }
  }, 350);
  brief.addEventListener("input", parsePreview);

  async function saveBrief() {
    if (detail && brief.value !== detail.brief) { await put(base, { brief: brief.value }); detail.brief = brief.value; }
  }
  brief.addEventListener("change", () => saveBrief().catch((e) => toast(errText(e), "bad")));

  function myJob() {
    return jobs.list().find((j) => j.kind === "train_character" && j.params?.character === cid && (j.status === "running" || j.status === "queued"));
  }
  function paintProgress() {
    const j = myJob();
    trainProgress.hidden = !j;
    trainBtn.disabled = !!j || !detail?.images.length;
    if (!j) return;
    clear(trainProgress).append(bar(j.progress, { indeterminate: !(j.progress > 0), label: t(j.params?.mode !== "estudio" && !isEnv() ? "char.making" : "char.training") }),
      h("p", { class: "hint", role: "status" }, j.message || t("jobs.starting")),
      h("div", { class: "row" }, h("button", { class: "btn sm danger", type: "button", id: "train-cancel", onClick: () => cancelJob(j.id).catch((e) => toast(errText(e), "bad")) },
        icon("stop", "sm"), t("common.cancel"))));
  }

  async function train() {
    try {
      trainBtn.disabled = true;
      await saveBrief();
      const params = { character: cid, text: brief.value.trim(), quality };
      if (!isEnv()) params.mode = mode;
      if (isEnv() && intoSelect.value) params.with_character = intoSelect.value;
      await submitJob("train_character", params, t(obra() ? "char.job_title_obra" : "char.job_title", { name: detail.name }));
    } catch (e) { toast(errText(e), "bad"); }
    paintProgress();
  }

  // ── 3. resultados
  const runs = h("ul", { class: "runs" });
  const runsCard = h("section", { class: "card" }, h("header", null, h("span", { class: "step-n" }, "3"), h("h2", null, t("char.results"))), runs);
  function renderRuns() {
    clear(runs);
    if (!detail.runs.length) { runs.append(h("li", { class: "empty" }, t("char.no_results"))); return; }
    for (const r of detail.runs) {
      runs.append(h("li", null, h("a", { class: "run-card", href: `#/characters/${cid}/runs/${r.id}` },
        r.cover ? h("img", { src: `${base}/runs/${enc(r.id)}/files/${r.cover}`, alt: "", loading: "lazy" }) : icon("image"),
        h("span", { class: "grow" }, h("strong", null, fmtDate(r.created)),
          h("span", { class: "small muted" }, [runType(r.type), t("char.q." + r.quality), r.pct != null ? `${r.pct.toLocaleString()} %` : "", r.engine === "0.3" ? "" : t("char.old_engine")].filter(Boolean).join(" · "))),
        h("span", { class: "btn sm" }, t("common.open")))));
    }
  }

  // ── 4. réplica de una imagen (pixel o pintada), repetida sin ver la imagen
  const repBody = h("div", { class: "col", id: "replica-body" });
  const repCard = h("section", { class: "card", id: "replica-card" }, h("header", null, h("span", { class: "step-n" }, "4"), h("h2", null, t("char.replica"))),
    h("p", { class: "hint" }, t("char.replica_hint")), repBody,
    h("div", { class: "row", style: { marginTop: "10px" } },
      h("button", { class: "btn sm", type: "button", id: "more-views", onClick: () => { mem.set("im_q_prefill", `${detail?.name || ""} character design sheet`.trim()); location.hash = "#/research"; } }, icon("search", "sm"), t("char.more_views")),
      h("span", { class: "hint" }, t("char.more_views_hint"))));
  // cada hallazgo con su enlace, idioma y licencia; «no es esto» lo saca de las próximas búsquedas
  function findingsList(findings) {
    return h("ul", { class: "small research-findings" }, findings.map((f) => {
      const no = h("button", { class: "btn sm research-reject", type: "button", onClick: async () => {
        try { await post("/api/research/reject", { page_url: f.page_url }); no.disabled = true; no.textContent = t("char.research_rejected"); } catch (e) { toast(errText(e), "bad"); }
      } }, t("char.research_reject"));
      return h("li", null, h("a", { href: f.page_url, target: "_blank", rel: "noopener noreferrer" }, f.title || f.page_url),
        ` · ${f.source} · ${f.license}${f.query_lang ? ` · ${f.query_lang}` : ""} `, no);
    }));
  }
  function repJob(seq) {
    return jobs.list().find((j) => (j.kind === "replica" || j.kind === "replica_extra") && j.params?.character === cid && j.params?.seq === seq && (j.status === "running" || j.status === "queued"));
  }
  async function renderReplica() {
    clear(repBody);
    if (!detail || !detail.images.length) { repBody.append(h("p", { class: "empty" }, t("char.replica_none"))); return; }
    for (const img of detail.images) {
      const row = h("div", { class: "replica-row", "data-seq": String(img.seq) });
      repBody.append(row);
      const j = repJob(img.seq);
      const extraBtn = (modo, key, extra) => h("button", { class: "btn sm replica-extra", type: "button", "data-modo": modo, disabled: !!j, onClick: async () => {
        try { await submitJob("replica_extra", { character: cid, seq: img.seq, modo, ...extra }, t("char.replica_job", { name: detail.name })); } catch (e) { toast(errText(e), "bad"); }
        renderReplica();
      } }, t(key));
      const btn = h("button", { class: "btn sm primary replica-go", type: "button", disabled: !!j, onClick: async () => {
        try { btn.disabled = true; await submitJob("replica", { character: cid, seq: img.seq }, t("char.replica_job", { name: detail.name })); } catch (e) { toast(errText(e), "bad"); }
        renderReplica();
      } }, icon("play", "sm"), t("char.replica_make"));
      row.append(h("strong", null, t("char.image_n", { n: img.seq })), btn);
      if (j) { row.append(bar(j.progress, { indeterminate: !(j.progress > 0), label: t("char.replica_working") }), h("p", { class: "hint", role: "status" }, j.message || t("jobs.starting"))); continue; }
      let info = { done: false };
      try { info = await get(`${base}/images/${img.seq}/replica`); } catch { /* sin réplica todavía */ }
      if (!info.done) continue;
      row.append(h("div", { class: "row" }, extraBtn("poses", "char.extra_poses"), extraBtn("nuevo", "char.extra_nuevo"), extraBtn("solido", "char.extra_solido")));
      const inv = info.investigar;
      if (inv) row.append(h("div", { class: "replica-research", id: `research-${img.seq}` }, h("strong", null, t("char.research")), h("span", { class: "hint" }, ` ${t("char.research_" + (inv.status === "error" ? "error" : "ok"), { n: inv.n_findings || 0 })}`),
        h("ul", { class: "small" }, (inv.lines || []).map((l) => h("li", null, String(l)))), findingsList(inv.findings || [])));
      const f = info.final || {};
      const pers = f.personaje || null;
      const metas = info.gates || info.metas_cumplidas || {};
      const facts = pers
        ? [`SSIM ${pers.ssim}`, `ΔE ${pers.de_mean}`, `${t("char.replica_texture")} ${pers.textura}`, `${info.pinceladas} ${t("char.replica_strokes")}`]
        : [`ΔE<5: ${f.raw_de5_pct} %`, `IoU ${f.silhouette_iou}`, `${info.strokes} ${t("char.replica_polys")}`, `${t("char.replica_one_cell")} ${(f.one_cell_ratio * 100).toFixed(1)} %`];
      const enProceso = (m) => String(m || "").startsWith("en este proceso");                // Android y el ejecutable congelado no pueden lanzar otro Python: el sello corre dentro de la app y lo dice
      const ver = info.verify?.ok ? t(enProceso(info.verify?.modo) ? "char.replica_verified_inproc" : "char.replica_verified") : t("char.replica_not_verified");
      row.append(h("p", { class: "replica-facts" }, [...facts, ver].join(" · ")),
        h("ul", { class: "replica-gates" }, Object.entries(metas).map(([k, v]) => h("li", { class: v ? "ok" : "bad" }, `${v ? "✓" : "✗"} ${k}`))),
        h("a", { href: `${base}/images/${img.seq}/replica/replica_comparacion.png`, target: "_blank", rel: "noopener" },
          h("img", { class: "replica-cmp", src: `${base}/images/${img.seq}/replica/replica_comparacion.png`, alt: t("char.replica_cmp"), loading: "lazy" })));
      for (const [modo, png, key, resumen] of [["poses", "replica_poses.png", "char.extra_poses", (x) => `${x.cuadros} · ${x.pose_cero_identica === true ? t("char.extra_zero_ok") : x.pose_cero_identica === false ? t("char.extra_zero_bad") : t("char.extra_not_measured")}` + (Array.isArray(x.cuadros_medidos) && x.cuadros_medidos.length ? ` · ${x.pose_ok ? "✓" : "✗"} ${t("char.extra_pose_planos")} ${Math.max(...x.cuadros_medidos.map((c) => c.planos_px))} px · ${t("char.extra_pose_fantasmas")} ${Math.max(...x.cuadros_medidos.map((c) => c.fantasmas_px))} px · ${t("char.extra_pose_residuo")} ${Math.max(...x.cuadros_medidos.map((c) => c.residuo_en_el_lugar_original_px))} px` : "")],
                                               ["nuevo", "nuevo_comparacion.png", "char.extra_nuevo", (x) => (x.hecho === false ? x.motivo : (x.ok ? t(enProceso(x.sello_modo) ? "char.extra_ok_inproc" : "char.extra_ok") : t("char.extra_bad")))],
                                               ["solido", "solido_vistas.png", "char.extra_solido", (x) => (x.hecho === false ? x.motivo : `IoU ${Number(x.iou_frente_vs_2d).toFixed(4)}`)]]) {
        const x = info[modo];
        if (!x) continue;
        const files = info.files || [];
        row.append(h("div", { class: "replica-extra-out", "data-modo": modo }, h("strong", null, t(key)), h("span", { class: "hint" }, " " + resumen(x)),
          files.includes(png) ? h("a", { href: `${base}/images/${img.seq}/replica/${png}`, target: "_blank", rel: "noopener" }, h("img", { class: "replica-cmp", src: `${base}/images/${img.seq}/replica/${png}`, alt: t(key), loading: "lazy" })) : null));
      }
    }
  }

  async function options() {
    if (!detail) return;
    const name = h("input", { type: "text", maxlength: 60, value: detail.name });
    const kind = h("select", null, ["auto", "character", "environment"].map((k) => h("option", { value: k, selected: k === detail.kind }, t("char.kind." + k))));
    const source = h("input", { type: "text", maxlength: 200, value: detail.source || "", placeholder: t("char.source_ph") });
    const res = await dialog({
      title: t("char.options"), body: h("div", { class: "col" }, h("label", { class: "field" }, t("char.name"), name), h("label", { class: "field" }, t("char.kind_label"), kind),
        h("label", { class: "field" }, t("char.source"), source)),
      actions: [{ label: t("common.delete"), kind: "danger", value: "delete" }, { label: t("common.save"), kind: "primary", value: "save" }],
    });
    try {
      if (res === "save") { await put(base, { name: name.value.trim() || detail.name, kind: kind.value, source: source.value }); await load(); }
      else if (res === "delete" && await confirmDialog({ title: t("char.delete_title", { name: detail.name }), body: t("char.delete_body"), confirm: t("common.delete"), danger: true })) {
        await del(base);
        toast(t("char.deleted", { name: detail.name }));
        location.hash = "#/characters";
      }
    } catch (e) { toast(errText(e), "bad"); }
  }

  function paintTrainBtn() {
    const fresh = detail.images.length - detail.images.filter((i) => i.trained).length;
    trainBtn.textContent = "";
    trainBtn.append(icon("play", "sm"), obra() ? t(detail.runs.some((r) => r.type === "obra") ? "char.make_again" : "char.make")
      : !detail.runs.length ? t("char.train") : fresh > 0 ? t("char.retrain_new", { n: fresh }) : t("char.retrain"));
  }

  function paintExamples() {
    clear(examples);
    const keys = isEnv() ? ["char.env_example1", "char.env_example2", "char.env_example3"]
      : obra() ? ["char.ex_obra1", "char.ex_obra2", "char.ex_obra3", "char.ex_obra4", "char.ex_obra5"] : ["char.example1", "char.example2", "char.example3", "char.example4", "char.example5"];
    for (const k of keys) {
      examples.append(h("button", { class: "chip", type: "button", onClick: () => {
        brief.value = [brief.value.trim(), t(k)].filter(Boolean).join(", ");
        parsePreview();
        saveBrief().catch((e) => toast(errText(e), "bad"));
      } }, "+ " + t(k)));
    }
  }

  function render() {
    document.title = `${detail.name} · Kernel`;
    title.textContent = detail.name;
    const env = detail.kind === "environment";
    clear(badges).append(chip(t("char.kind." + detail.kind)), ...(detail.learned.style?.title ? [chip(detail.learned.style.title, "info")] : []));
    const n = detail.images.length;
    count.textContent = t("char.n_images", { n });
    addHint.textContent = t(env ? "char.add_hint_env" : "char.add_hint");
    clear(addBtn).append(icon("upload", "sm"), t(n ? "char.add_more" : "char.add_images"));
    clear(thumbs);
    for (const img of detail.images) thumbs.append(thumb(img));
    if (document.activeElement !== brief) brief.value = detail.brief || "";
    paintExamples();
    modeBox.hidden = modeHint.hidden = env;
    choices(modeBox, "train-mode", ["obra", "estudio"], mode, (v) => t("char.mode." + v), (v) => {
      mode = v; mem.set("mode", v); hintMode(); hintQuality(); paintExamples(); paintTrainBtn(); parsePreview();
    });
    hintMode();
    choices(typeBox, "train-type", ["auto", "2d", "3d2d", "3d"], detail.type, (v) => t("char.type." + v), async (v) => {
      try { await put(base, { type: v }); detail.type = v; } catch (e) { toast(errText(e), "bad"); }
    });
    choices(qualityBox, "train-quality", ["rapida", "normal", "exhaustiva"], quality, (v) => t("char.q." + v), (v) => { quality = v; mem.set("quality", v); hintQuality(); });
    hintQuality();
    paintTrainBtn();
    trainBtn.disabled = !n || !!myJob();
    if (!n) trainBtn.title = t("char.need_images");
    intoRow.hidden = !env;
    renderRuns();
    renderReplica();
    paintProgress();
    parsePreview();
  }

  async function loadIntoOptions() {
    const { characters } = await get("/api/characters");
    const prev = intoSelect.value;
    clear(intoSelect).append(h("option", { value: "" }, t("char.into_none")),
      ...characters.filter((c) => c.kind !== "environment" && c.id !== cid && c.n_refs).map((c) => h("option", { value: c.id }, c.name)));
    intoSelect.value = prev;
  }

  async function load() {
    const d = await get(base);
    if (!alive) return;
    detail = d;
    render();
    // recién con los datos: dibujada antes, la pantalla «saltaba» al llegar y un toque sobre «Agregar imágenes» caía en otro lado
    if (!imagesCard.isConnected) stack.append(imagesCard, trainCard, runsCard, repCard);
    if (d.kind === "environment") await loadIntoOptions();
  }

  offs.push(bus.on("jobs", (j) => { if (j.kind === "train_character" && j.params?.character === cid) paintProgress(); if ((j.kind === "replica" || j.kind === "replica_extra") && j.params?.character === cid) renderReplica(); }));
  offs.push(bus.on("job-finished", async (j) => {
    if (j.kind !== "train_character" || j.params?.character !== cid) return;
    paintProgress();
    try {
      const full = await get(`/api/jobs/${enc(j.id)}`);
      await load();
      if (full.status === "done") {
        toast(t("char.train_done", { name: detail.name }), "ok");
        if (jobs.mine.has(j.id) && alive && full.result?.run) location.hash = `#/characters/${cid}/runs/${full.result.run}`;
      } else if (full.status === "failed") toast(t("char.train_failed", { why: full.error || "" }), "bad");
    } catch (e) { toast(errText(e), "bad"); }
  }));

  const onUploaded = () => load().catch(() => {});
  window.addEventListener("kernel-uploaded", onUploaded);
  load().catch((e) => { if (alive) { clear(stack).append(h("p", { class: "note bad" }, errText(e))); } });
  return {
    unmount() {
      alive = false;
      parsePreview.cancel();
      window.removeEventListener("kernel-uploaded", onUploaded);
      document.removeEventListener("paste", onPaste);
      offs.forEach((f) => f());
    },
  };
}
