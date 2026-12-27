// Escenas 3D: render, Godot (PC o celular), plano animado, entrenamiento con referencia decreciente y perfiles.
import { enc, errText, finished, get, submitJob } from "../api.js";
import { bar, chip, clear, h, icon, toast } from "../dom.js";
import { t } from "../i18n.js";

export function mount(root) {
  const out = h("div", { class: "col" });
  const jobBox = h("div", { class: "col", "aria-live": "polite" });
  const sceneSel = h("select", { id: "sc-scene" });
  const perfilSel = h("select", { id: "sc-profile" }, ["pc", "celular", "compatibilidad"].map((p) => h("option", { value: p }, t("scenes.profile_" + p))));
  const charSel = h("select", { id: "sc-char" });
  const seqIn = h("input", { type: "number", id: "sc-seq", min: 1, value: 1, inputmode: "numeric" });
  const toolRow = h("div", { class: "row" });
  const runs = h("div", { class: "col" });
  const profiles = h("div", { class: "col" });
  let tools = {};
  let busy = false;

  const btn = (modo, label) => h("button", { class: "btn" + (modo === "render" ? " primary" : ""), type: "button", "data-modo": modo, onClick: () => run(modo) }, t(label));
  const buttons = [btn("render", "scenes.render"), btn("godot", "scenes.godot"), btn("plano", "scenes.shot"), btn("entrenar", "scenes.train")];

  function syncButtons() {
    for (const b of buttons) {
      const modo = b.getAttribute("data-modo");
      b.disabled = busy || !tools.blender || (modo === "godot" && !tools.godot) || (modo === "entrenar" && !charSel.value);
    }
  }

  async function run(modo) {
    if (busy) return;
    busy = true; syncButtons(); clear(jobBox);
    jobBox.append(bar(0, { indeterminate: true, label: t("scenes.working") }));
    try {
      const params = { escena: sceneSel.value, modo, perfil: perfilSel.value };
      if (modo === "entrenar") Object.assign(params, { character: charSel.value, seq: Number(seqIn.value) });
      const job = await submitJob("escena", params, t("scenes.title"));
      const fin = await finished(job.id);
      clear(jobBox);
      if (fin.status !== "done") jobBox.append(h("p", { class: "note bad" }, fin.error || fin.status));
      await load();
    } catch (e) { clear(jobBox); toast(errText(e), "bad"); }
    busy = false; syncButtons();
  }

  function media(run, name) {
    const url = `/api/scenes/files/${enc(run)}/${enc(name)}`;
    if (name.endsWith(".mp4")) return h("video", { src: url, controls: true, loop: true, playsinline: true, class: "scene-media" });
    if (name.endsWith(".png") && !name.startsWith("intento") && name !== "sin_render.png") return h("a", { href: url, target: "_blank", rel: "noopener" }, h("img", { src: url, alt: name, loading: "lazy", class: "scene-media" }));
    if (name.endsWith(".ora")) return h("a", { href: url, download: name }, t("common.download") + " " + name);
    return null;
  }

  async function load() {
    try {
      const d = await get("/api/scenes");
      tools = d.tools;
      const keep = sceneSel.value;
      clear(sceneSel); sceneSel.append(...d.scenes.map((s) => h("option", { value: s.name }, s.title)));
      if (keep) sceneSel.value = keep;
      const chars = (await get("/api/characters")).characters || [];
      clear(charSel); charSel.append(h("option", { value: "" }, t("scenes.no_reference")), ...chars.map((c) => h("option", { value: c.id }, c.name)));
      clear(toolRow); toolRow.append(...["blender", "godot", "ffmpeg"].map((k) => chip(`${k}: ${d.tools[k] ? t("common.yes") : t("common.no")}`, d.tools[k] ? "ok" : "warn")));
      if (!d.tools.blender) toolRow.append(h("p", { class: "note" }, t("scenes.needs_pc")));
      clear(runs);
      for (const r of d.runs) runs.append(h("article", { class: "card col" }, h("h3", { class: "small" }, r.run), ...r.files.map((f) => media(r.run, f))));
      if (!d.runs.length) runs.append(h("p", { class: "hint" }, t("scenes.no_runs")));
      clear(profiles);
      for (const p of d.profiles) profiles.append(h("div", { class: "row" }, chip(t("scenes.kind_" + p.tipo), "info"), h("span", null, `${p.nombre} · v${p.version}`), h("span", { class: "small muted" }, t("scenes.profile_data", { n: p.atributos }))));
      if (!d.profiles.length) profiles.append(h("p", { class: "hint" }, t("scenes.no_profiles")));
      syncButtons();
    } catch (e) { clear(out); out.append(h("p", { class: "note bad" }, errText(e))); }
  }

  charSel.addEventListener("change", syncButtons);
  root.append(
    h("div", { class: "page-head" }, h("div", null, h("h1", null, t("scenes.title")), h("p", null, t("scenes.intro")))),
    h("section", { class: "card col" },
      toolRow,
      h("label", { for: "sc-scene" }, t("scenes.scene")), sceneSel,
      h("label", { for: "sc-profile" }, t("scenes.profile")), perfilSel,
      h("label", { for: "sc-char" }, t("scenes.reference")), h("div", { class: "row" }, charSel, seqIn),
      h("div", { class: "row" }, ...buttons), jobBox, out),
    h("section", { class: "card col" }, h("h2", null, t("scenes.results")), runs),
    h("section", { class: "card col" }, h("h2", null, t("scenes.profiles")), profiles));
  syncButtons();
  load();
  return { unmount() {} };
}
