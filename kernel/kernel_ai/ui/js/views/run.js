// Resultado de un entrenamiento: la imagen rehecha desde cero, el modelo 3D, la pose nueva y la animación; cada cosa con su «Procedimiento».
import { enc, errText, get } from "../api.js";
import { chip, clear, dialog, fmtDate, h, icon, toast } from "../dom.js";
import { t } from "../i18n.js";
import { mountViewer } from "../glb.js";
import { openProcedure } from "../procedure.js";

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

  const shot = (run, sec, file) => h("button", { class: "shot preview", type: "button", "aria-label": t("run.open", { name: sec.title }), onClick: () => lightbox(run, sec, file) },
    h("img", { src: base + file, alt: sec.title, loading: "lazy" }));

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
      h("div", { class: "row" }, procedure(sec, "steps"), download(run, sec.model, t("run.download_glb"))));
  }

  function section(run, sec) {
    const kind = sec.key.replace(/^env_/, "");
    let body;
    if (kind === "model" && sec.model) body = model(run, sec);
    else if (kind === "anim") {
      body = h("div", { class: "col" }, shot(run, sec, sec.image),
        h("div", { class: "row" }, procedure(sec, "steps"), sec.gif ? download(run, sec.gif, t("run.download_gif")) : download(run, sec.image, t("common.download"))));
    } else {
      const area = h("div", null, shot(run, sec, sec.image));
      let comparing = false;
      body = h("div", { class: "col" }, area,
        sec.metrics?.pct != null && kind === "recon" ? h("p", { class: "similarity" }, t("run.similarity", { p: `${sec.metrics.pct.toLocaleString()} %` })) : null,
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
    const meta = [chip(t("char.type." + run.type), "accent"), chip(t("char.q." + run.quality)), h("span", { class: "small muted" }, fmtDate(run.created)),
      h("span", { class: "small muted" }, t("run.seconds", { s: Math.round(run.seconds) }))];
    holder.append(h("div", { class: "page-head" }, h("div", null, h("h1", null, run.name), h("div", { class: "row" }, meta))));
    if (run.understood?.length) holder.append(h("p", { class: "note" }, t("char.understood", { x: run.understood.join(" · ") })));
    const warnings = [...new Set(run.warnings || [])];
    if (warnings.length) holder.append(h("div", { class: "note warn" }, h("strong", null, t("run.warnings")), h("ul", null, warnings.map((w) => h("li", null, w)))));
    for (const sec of run.sections) holder.append(section(run, sec));
  }

  get(`/api/characters/${enc(cid)}/runs/${enc(rid)}`).then((run) => { if (alive) render(run); })
    .catch((e) => { if (alive) { clear(holder).append(h("p", { class: "note bad" }, errText(e))); toast(errText(e), "bad"); } });

  return { unmount() { alive = false; viewers.forEach((v) => v.destroy()); } };
}
