// Resultado de un entrenamiento: la imagen rehecha desde cero, el modelo 3D, la pose nueva y la animación; cada cosa con su «Procedimiento».
import { bus, cancelJob, enc, errText, get, jobs, put, submitJob } from "../api.js";
import { bar, chip, clear, dialog, fmtDate, h, icon, toast } from "../dom.js";
import { t } from "../i18n.js";
import { mountViewer } from "../glb.js";
import { openProcedure } from "../procedure.js";

/** Etiqueta del tipo de un resultado: «obra nueva» o el tipo del estudio (2D, 3D…). */
export const runType = (type) => (type === "obra" ? t("char.mode.obra") : t("char.type." + type));

const downloadName = (run, file) => `${run.name.replace(/[^\p{L}\p{N}]+/gu, "-").replace(/^-+|-+$/g, "") || "kernel"}-${file.replace(/\//g, "-")}`;

export function mountRun(root, cid, rid) {
  let alive = true;
  const viewers = [];
  const base = `/api/characters/${enc(cid)}/runs/${enc(rid)}/files/`;
  const holder = h("div", { class: "stack narrow" }, h("p", { class: "hint", role: "status" }, t("run.loading")));
  root.append(h("a", { class: "back", href: `#/characters/${cid}` }, "← " + t("run.back")), holder);

  const download = (run, file, label) => h("a", { class: "btn sm", href: `${base}${file}?download=1`, download: downloadName(run, file) }, icon("download", "sm"), label);
  const procedure = (sec, start) => h("button", { class: "btn sm", type: "button", dataset: { proc: sec.key }, onClick: () => openProcedure({ base, section: sec, start }) },
    icon("play", "sm"), t("run.procedure"));

  /** Tocar una imagen la abre grande, con «Procedimiento» a mano. */
  function lightbox(run, sec, file) {
    const body = h("div", { class: "col" }, h("div", { class: "preview" }, h("img", { src: base + file, alt: sec.title })),
      h("div", { class: "row" },
        (sec.steps || []).length || sec.strokes ? h("button", { class: "btn primary", type: "button", id: "lightbox-proc", onClick: () => openProcedure({ base, section: sec, start: sec.strokes ? "strokes" : "steps" }) },
          icon("play", "sm"), t("run.procedure")) : null,
        download(run, file, t("common.download"))));
    dialog({ title: sec.title, body, wide: true });
  }

  // los dibujos de pixel art se muestran agrandados sin suavizar (se ven los píxeles tal cual); la foto de «cómo vi tu imagen» no
  const shot = (run, sec, file) => h("button", { class: "shot preview", type: "button", "aria-label": t("run.open", { name: sec.title }), onClick: () => lightbox(run, sec, file) },
    h("img", { src: base + file, alt: sec.title, loading: "lazy", dataset: run.pixel && !["see", "style", "plan"].includes(sec.key) ? { pixel: "1" } : {} }));

  /** Antes/después con un deslizador: a la izquierda la original, a la derecha lo que pintó Kernel. */
  function compare(sec) {
    const top = h("img", { class: "compare-top", src: base + sec.compare, alt: t("run.original") });
    const set = (v) => { top.style.clipPath = `inset(0 ${100 - v}% 0 0)`; };
    set(50);
    const range = h("input", { type: "range", min: 0, max: 100, value: 50, "aria-label": t("run.compare_label"), onInput: (e) => set(Number(e.target.value)) });
    return h("div", { class: "col" }, h("div", { class: "compare preview" }, h("img", { src: base + sec.image, alt: sec.title }), top), range,
      h("div", { class: "row spread small muted" }, h("span", null, t("run.original")), h("span", null, t("run.painted"))));
  }

  function model(run, sec) {
    const stage = h("div", { class: "viewer-host" }, h("p", { class: "hint", role: "status" }, t("run.model_loading")));
    const controls = h("div", { class: "row" });
    mountViewer(stage, base + sec.model, { label: sec.title }).then((v) => {
      if (!alive) { v.destroy(); return; }
      viewers.push(v);
      stage.querySelector("p")?.remove();
      if (v.actions.length) {
        const select = h("select", { id: `action-${sec.key}`, "aria-label": t("run.action"), onChange: () => { v.setAction(select.value || null); } },
          h("option", { value: "" }, t("action.natural")), v.actions.filter((a) => a !== "natural").map((a) => h("option", { value: a }, t("action." + a))));
        controls.append(select);
      }
      if (!v.isScene) {
        const spin = h("input", { type: "checkbox", checked: true, id: `spin-${sec.key}`, onChange: () => v.setSpin(spin.checked) });
        controls.append(h("label", { class: "check" }, spin, t("run.spin")));
        stage.addEventListener("pointerdown", () => { spin.checked = false; });
      }
      stage.after(h("p", { class: "hint" }, t("run.viewer_hint")));
    }).catch(() => {
      // sin WebGL (o sin poder leer el archivo): la vuelta grabada muestra lo mismo
      clear(stage).append(h("div", { class: "preview" }, h("img", { src: base + (sec.turntable || sec.image), alt: sec.title })), h("p", { class: "note" }, t("run.no_webgl")));
    });
    return h("div", { class: "col" }, stage, controls,
      h("div", { class: "row" }, procedure(sec, "steps"), download(run, sec.model, t("run.download_glb"))),
      sec.key === "model" && run.can_render && !run.sections.some((s) => s.key === "blender") ? blenderButton(run) : null);
  }

  // ── render realista con Blender (solo en una computadora que lo tenga)
  const renderBox = h("div", { class: "col", id: "blender-progress", "aria-live": "polite" });
  const renderJob = () => jobs.running().find((j) => j.kind === "blender_render" && j.params?.run === rid);
  function paintRender() {
    const j = renderJob();
    clear(renderBox);
    renderBox.hidden = !j;
    if (!j) return;
    renderBox.append(bar(j.progress, { indeterminate: !(j.progress > 0), label: t("run.blender") }), h("p", { class: "hint", role: "status" }, j.message || t("jobs.starting")),
      h("div", { class: "row" }, h("button", { class: "btn sm danger", type: "button", onClick: () => cancelJob(j.id).catch((e) => toast(errText(e), "bad")) }, icon("stop", "sm"), t("common.cancel"))));
  }
  function blenderButton(run, again = false) {
    const quality = again ? "alta" : "normal";
    return h("div", { class: "col" }, h("button", { class: "btn", type: "button", id: "render-blender", disabled: !!renderJob(), onClick: async (e) => {
      e.currentTarget.disabled = true;
      try { await submitJob("blender_render", { character: cid, run: rid, quality }, t("run.blender_job", { name: run.name })); } catch (err) { toast(errText(err), "bad"); }
      paintRender();
    } }, icon("play", "sm"), t(again ? "run.blender_again" : "run.blender")),
    h("p", { class: "hint" }, t("run.blender_hint")),
    renderBox);                                              // el avance queda al lado del botón
  }

  function blender(run, sec) {
    const extra = (sec.extra || []).map((x) => h("figure", { class: "view" }, shot(run, { ...sec, title: x.title }, x.image), h("figcaption", { class: "small muted" }, x.title)));
    return h("div", { class: "col" }, shot(run, sec, sec.image), h("div", { class: "views" }, extra),
      sec.turntable ? h("figure", { class: "view" }, shot(run, { ...sec, title: t("run.turntable") }, sec.turntable), h("figcaption", { class: "small muted" }, t("run.turntable"))) : null,
      sec.notes?.length ? h("p", { class: "hint" }, sec.notes.join(" ")) : null,
      h("div", { class: "row" }, procedure(sec, "steps"), download(run, sec.image, t("common.download")), sec.gif ? download(run, sec.gif, t("run.download_gif")) : null),
      run.can_render ? blenderButton(run, true) : null);
  }

  /** Secciones de texto (qué decidió Kernel, informe de la corrida). */
  function textSection(run, sec) {
    return h("div", { class: "col" }, h("ul", { class: "lines" }, sec.lines.map((x) => h("li", null, x))),
      sec.unparsed?.length ? h("p", { class: "hint" }, t("char.unknown_words", { words: sec.unparsed.join(", ") })) : null,
      sec.report ? h("div", { class: "row" }, download(run, "report.json", t("run.report_download"))) : null);
  }

  /** «Investigar»: lo que Kernel buscó y encontró en cada corrida, con fuente, licencia, autoría y qué aportó cada hallazgo (o por qué no hubo). */
  function researchSection(run, sec) {
    const r = sec.research || {};
    const srcs = (r.sources || []).map((s) => h("li", null, h("strong", null, s.label || s.source), h("span", { class: s.error ? "small note warn" : "small muted" },
      ` · ${s.error ? s.error : t("run.res_found", { n: s.found })}`)));
    const found = (r.findings || []).map((f) => h("li", null, h("a", { href: f.page_url, target: "_blank", rel: "noopener noreferrer" }, f.title || f.page_url),
      h("span", { class: "small muted" }, ` · ${f.source} · ${f.license} · ${f.creator}`), h("div", { class: "small" }, f.changed || "")));
    return h("div", { class: "col" }, h("ul", { class: "lines" }, (sec.lines || []).map((x) => h("li", null, x))),
      srcs.length ? h("div", { dataset: { researchSources: "1" } }, h("h3", null, t("run.res_sources")), h("ul", { class: "lines" }, srcs)) : null,
      found.length ? h("div", { dataset: { researchFindings: "1" } }, h("h3", null, t("run.res_findings", { n: r.n_findings || found.length })), h("ul", { class: "lines" }, found)) : null,
      h("p", { class: "hint" }, r.note || ""));
  }

  /** Variantes del mismo personaje: cada una con lo que cambió. */
  function variantsSection(run, sec) {
    return h("div", { class: "col" }, h("div", { class: "views" }, sec.variants.map((v) => h("figure", { class: "view" }, shot(run, { ...sec, title: v.name }, v.image),
      h("figcaption", { class: "small" }, h("strong", null, v.name), h("span", { class: "muted" }, ` · ${v.changes.join("; ")}`),
        v.identity_intact === false ? h("span", { class: "note warn" }, ` ${t("run.identity_changed")}`) : null)))),
    h("div", { class: "row" }, procedure(sec, "steps"), download(run, sec.image, t("common.download"))));
  }

  /** Lo que Kernel dejó afuera del personaje (logos, números, íconos, objetos del fondo): con un toque se corrige. */
  function excludedList(sec) {
    if (!sec.excluded?.length) return null;
    return h("div", { class: "col" }, h("h3", null, t("run.excluded_title")), h("p", { class: "hint" }, t("run.excluded_hint")),
      h("ul", { class: "excluded" }, sec.excluded.map((e) => h("li", null, h("span", null, h("strong", null, e.name), h("span", { class: "small muted" }, ` · ${e.reason}`)),
        h("button", { class: "btn sm", type: "button", dataset: { include: String(e.id) }, onClick: async (ev) => {
          const btn = ev.currentTarget;
          btn.disabled = true;
          try {
            await put(`/api/characters/${enc(cid)}/images/${e.seq}/corrections`, { include_excluded: e.id, side: e.side });
            toast(t("run.included"), "ok");
          } catch (err) { toast(errText(err), "bad"); btn.disabled = false; }
        } }, t("run.include"))))));
  }

  const auditText = (a) => [t("run.audit_bones", { p: a.bone_dev_pct }), a.foot_slide_pct != null ? t("run.audit_slide", { p: a.foot_slide_pct }) : null,
    t("run.audit_parts", { n: a.components_max })].filter(Boolean).join(" · ");

  function section(run, sec) {
    const kind = sec.key.replace(/^env_/, "");
    let body;
    if (kind === "research" && sec.research) body = researchSection(run, sec);
    else if (sec.lines && !sec.image) body = textSection(run, sec);
    else if (sec.variants?.length) body = variantsSection(run, sec);
    else if (kind === "model" && sec.model) body = model(run, sec);
    else if (kind === "blender") body = blender(run, sec);
    else if (kind.startsWith("anim")) {
      body = h("div", { class: "col" }, shot(run, sec, sec.image), sec.audit ? h("p", { class: "hint" }, auditText(sec.audit)) : null,
        h("div", { class: "row" }, procedure(sec, "steps"), sec.gif ? download(run, sec.gif, t("run.download_gif")) : download(run, sec.image, t("common.download"))));
    } else {
      const area = h("div", null, shot(run, sec, sec.image));
      let comparing = false;
      body = h("div", { class: "col" }, area,
        sec.sheet ? h("figure", { class: "view wide" }, shot(run, { ...sec, title: t("run.sheet") }, sec.sheet), h("figcaption", { class: "small muted" }, t("run.sheet_caption"))) : null,
        sec.metrics?.pct != null && kind === "recon" ? h("p", { class: "similarity" }, t("run.similarity", { p: `${sec.metrics.pct.toLocaleString()} %` })) : null,
        sec.metrics?.strokes != null && run.kind === "obra" && kind === "obra" ? h("p", { class: "hint" }, t("run.obra_strokes", { n: sec.metrics.strokes.toLocaleString() })) : null,
        excludedList(sec),
        h("div", { class: "row" }, procedure(sec, sec.strokes ? "strokes" : "steps"),
          sec.compare ? h("button", { class: "btn sm", type: "button", dataset: { compare: sec.key }, "aria-pressed": "false", onClick: (e) => {
            comparing = !comparing;
            e.currentTarget.setAttribute("aria-pressed", String(comparing));
            clear(area).append(comparing ? compare(sec) : shot(run, sec, sec.image));
          } }, icon("mix", "sm"), t("run.compare")) : null,
          download(run, sec.image, t("common.download"))));
    }
    return h("section", { class: "card", dataset: { section: sec.key } }, h("header", null, h("h2", null, sec.title)), body);
  }

  function render(run) {
    clear(holder);
    const meta = [chip(runType(run.type), "accent"), chip(t("char.q." + run.quality)), h("span", { class: "small muted" }, fmtDate(run.created)),
      h("span", { class: "small muted" }, t("run.seconds", { s: Math.round(run.seconds) }))];
    holder.append(h("div", { class: "page-head" }, h("div", null, h("h1", null, run.name), h("div", { class: "row" }, meta))));
    if (run.understood?.length) holder.append(h("p", { class: "note" }, t("char.understood", { x: run.understood.join(" · ") })));
    if (run.base) holder.append(h("p", { class: "note", id: "run-base" }, t("run.base", { name: run.base.name, what: run.base.reused.join(" · ") })));
    const warnings = [...new Set(run.warnings || [])];
    if (warnings.length) holder.append(h("div", { class: "note warn" }, h("strong", null, t("run.warnings")), h("ul", null, warnings.map((w) => h("li", null, w)))));
    holder.append(renderBox);
    for (const sec of run.sections) holder.append(section(run, sec));
    paintRender();
  }

  const load = () => get(`/api/characters/${enc(cid)}/runs/${enc(rid)}`).then((run) => {
    if (!alive) return;
    viewers.splice(0).forEach((v) => v.destroy());
    render(run);
  }).catch((e) => { if (alive) { clear(holder).append(h("p", { class: "note bad" }, errText(e))); toast(errText(e), "bad"); } });

  const mine = (j) => j.kind === "blender_render" && j.params?.run === rid;
  const offs = [bus.on("jobs", (j) => { if (mine(j)) paintRender(); }),
    bus.on("job-finished", async (j) => {
      if (!mine(j) || !alive) return;
      paintRender();
      if (j.status === "failed") {
        const full = await get(`/api/jobs/${enc(j.id)}`).catch(() => j);
        toast(t("run.blender_failed", { why: full.error || "" }), "bad");
      }
      await load();
      if (j.status === "done") holder.querySelector('[data-section="blender"]')?.scrollIntoView({ behavior: "smooth", block: "start" });
    })];
  load();

  return { unmount() { alive = false; offs.forEach((off) => off()); viewers.forEach((v) => v.destroy()); } };
}
