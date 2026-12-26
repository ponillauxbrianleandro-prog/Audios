// Ficha de UNA imagen de un personaje: lo que Kernel ve en ella (silueta y esqueleto), corregido a mano si hace falta (arrastrar puntos, pintar la silueta),
// elegirla como principal o quitarla. Las correcciones se guardan y se usan en el próximo entrenamiento.
import { api, del, enc, errText, get, put } from "./api.js";
import { clear, confirmDialog, dialog, h, icon, toast } from "./dom.js";
import { t } from "./i18n.js";

const BONES = [["pelvis", "neck"], ["neck", "head_top"], ["neck", "shoulder_L"], ["shoulder_L", "elbow_L"], ["elbow_L", "wrist_L"], ["neck", "shoulder_R"],
  ["shoulder_R", "elbow_R"], ["elbow_R", "wrist_R"], ["pelvis", "hip_L"], ["hip_L", "knee_L"], ["knee_L", "ankle_L"], ["pelvis", "hip_R"], ["hip_R", "knee_R"], ["knee_R", "ankle_R"]];
const VIEWS = ["auto", "front", "side", "back"];

const loadImage = (src) => new Promise((res, rej) => {
  const i = new Image();
  i.addEventListener("load", () => res(i));
  i.addEventListener("error", () => rej(new Error(src)));
  i.src = src;
});

/** Abre el editor; `onChange()` se llama cuando algo cambió (para volver a leer la ficha). */
export async function openImageEditor({ cid, seq, isMain, environment, onChange }) {
  const base = `/api/characters/${enc(cid)}/images/${seq}`;
  const state = { joints: null, moved: {}, tab: "points", brush: "add", size: 28, painted: false, drag: null, view: "auto", last: null };

  const canvas = h("canvas", { class: "editor-canvas", role: "img", "aria-label": t("char.edit_title", { n: seq }) });
  const status = h("p", { class: "hint", role: "status" }, t("char.looking"));
  const notes = h("div", { class: "col" });
  const viewSelect = h("select", { id: "edit-view", onChange: () => { state.view = viewSelect.value; state.painted = true; } },
    VIEWS.map((v) => h("option", { value: v }, t("char.view." + v))));
  const tabs = h("div", { class: "seg", role: "group", "aria-label": t("char.fix") },
    ["points", "mask"].map((k) => h("button", { type: "button", "aria-pressed": String(k === "points"), dataset: { tab: k }, onClick: () => setTab(k) }, t("char.tab_" + k))));
  const hint = h("p", { class: "hint" }, t("char.points_hint"));
  const brushBar = h("div", { class: "row", hidden: true },
    h("div", { class: "seg", role: "group", "aria-label": t("char.brush") },
      ["add", "remove"].map((k) => h("button", { type: "button", "aria-pressed": String(k === "add"), dataset: { brush: k }, onClick: () => setBrush(k) }, t("char.brush_" + k)))),
    h("label", { class: "field grow" }, t("char.brush_size"), h("input", { type: "range", min: 4, max: 90, value: 28, onInput: (e) => { state.size = Number(e.target.value); } })));

  let image = null, mask = null, tint = null, add = null, rem = null;

  function setTab(k) {
    state.tab = k;
    for (const b of tabs.querySelectorAll("button")) b.setAttribute("aria-pressed", String(b.dataset.tab === k));
    brushBar.hidden = k !== "mask";
    hint.textContent = t(k === "mask" ? "char.mask_hint" : "char.points_hint");
    draw();
  }
  function setBrush(k) {
    state.brush = k;
    for (const b of brushBar.querySelectorAll("[data-brush]")) b.setAttribute("aria-pressed", String(b.dataset.brush === k));
  }

  const layer = () => { const c = document.createElement("canvas"); c.width = canvas.width; c.height = canvas.height; return c; };

  // El tinte oscuro marca lo que queda AFUERA de la silueta (máscara de Kernel + lo agregado − lo quitado).
  function rebuildTint() {
    const g = tint.getContext("2d");
    g.globalCompositeOperation = "source-over";
    g.clearRect(0, 0, tint.width, tint.height);
    g.fillStyle = "rgba(12,10,8,0.62)";
    g.fillRect(0, 0, tint.width, tint.height);
    g.globalCompositeOperation = "destination-out";
    if (mask) g.drawImage(mask, 0, 0, tint.width, tint.height);
    g.drawImage(add, 0, 0);
    g.globalCompositeOperation = "source-over";
    const r = layer();
    const rg = r.getContext("2d");
    rg.drawImage(rem, 0, 0);
    rg.globalCompositeOperation = "source-in";
    rg.fillStyle = "rgba(12,10,8,0.62)";
    rg.fillRect(0, 0, r.width, r.height);
    g.drawImage(r, 0, 0);
  }

  function draw() {
    if (!image) return;
    const g = canvas.getContext("2d");
    g.clearRect(0, 0, canvas.width, canvas.height);
    g.drawImage(image, 0, 0, canvas.width, canvas.height);
    if (state.tab === "mask") { rebuildTint(); g.drawImage(tint, 0, 0); return; }
    if (!state.joints) return;
    const W = canvas.width, H = canvas.height, k = canvas.width / Math.max(1, canvas.clientWidth);
    const at = (n) => [state.joints[n][0] * W, state.joints[n][1] * H];
    g.lineCap = "round";
    for (const [a, b] of BONES) {
      if (!state.joints[a] || !state.joints[b]) continue;
      for (const [color, width] of [["rgba(0,0,0,0.55)", 5.5 * k], ["#ffd35c", 2.6 * k]]) {
        g.strokeStyle = color; g.lineWidth = width;
        g.beginPath(); g.moveTo(...at(a)); g.lineTo(...at(b)); g.stroke();
      }
    }
    for (const n of Object.keys(state.joints)) {
      const [x, y] = at(n);
      g.beginPath(); g.arc(x, y, 7 * k, 0, 7);
      g.fillStyle = n in state.moved ? "#ff6a3d" : "#ffffff"; g.fill();
      g.lineWidth = 2 * k; g.strokeStyle = "#1c1a16"; g.stroke();
    }
  }

  const point = (e) => {
    const r = canvas.getBoundingClientRect();
    return [(e.clientX - r.left) / r.width, (e.clientY - r.top) / r.height];
  };

  function paint(from, to) {
    const on = state.brush === "add" ? add : rem, off = state.brush === "add" ? rem : add;
    const size = (state.size / Math.max(1, canvas.clientWidth)) * canvas.width;
    for (const [c, op] of [[on, "source-over"], [off, "destination-out"]]) {
      const g = c.getContext("2d");
      g.globalCompositeOperation = op;
      g.strokeStyle = state.brush === "add" ? "#2fbf5f" : "#e5484d";
      g.lineWidth = size; g.lineCap = "round"; g.lineJoin = "round";
      g.beginPath(); g.moveTo(from[0] * c.width, from[1] * c.height); g.lineTo(to[0] * c.width + 0.01, to[1] * c.height); g.stroke();
    }
    state.painted = true;
  }

  canvas.addEventListener("pointerdown", (e) => {
    if (!image) return;
    e.preventDefault();
    canvas.setPointerCapture(e.pointerId);
    const p = point(e);
    if (state.tab === "mask") { state.drag = "brush"; state.last = p; paint(p, p); draw(); return; }
    if (!state.joints) return;
    const rect = canvas.getBoundingClientRect();
    let best = null, dist = 30;                                                    // radio de toque en píxeles de pantalla
    for (const [n, q] of Object.entries(state.joints)) {
      const d = Math.hypot((q[0] - p[0]) * rect.width, (q[1] - p[1]) * rect.height);
      if (d < dist) { best = n; dist = d; }
    }
    state.drag = best;
  });
  canvas.addEventListener("pointermove", (e) => {
    if (!state.drag) return;
    const p = point(e);
    if (state.drag === "brush") { paint(state.last, p); state.last = p; }
    else {
      const q = p.map((v) => Math.max(0, Math.min(1, v)));
      state.joints[state.drag] = q;
      state.moved[state.drag] = q;
    }
    draw();
  });
  for (const ev of ["pointerup", "pointercancel"]) canvas.addEventListener(ev, () => { state.drag = null; });

  async function analyze() {
    status.hidden = false;
    status.textContent = t("char.looking");
    clear(notes);
    state.joints = null; mask = null; state.moved = {};
    draw();
    try {
      const a = await get(`${base}/analysis`);
      if (!environment) {
        state.joints = a.joints;
        mask = await loadImage(`${base}/mask?r=${Date.now()}`);
        // la máscara llega en gris: se pasa a transparencia para usarla como recorte
        const c = document.createElement("canvas");
        c.width = canvas.width; c.height = canvas.height;
        const g = c.getContext("2d");
        g.drawImage(mask, 0, 0, c.width, c.height);
        const d = g.getImageData(0, 0, c.width, c.height);
        for (let i = 0; i < d.data.length; i += 4) d.data[i + 3] = d.data[i];
        g.putImageData(d, 0, 0);
        mask = c;
      }
      viewSelect.value = state.view === "auto" ? "auto" : state.view;
      status.textContent = environment ? t("char.seen_env") : t("char.seen", { view: t("char.view." + a.view) });
      for (const w of a.warnings || []) notes.append(h("p", { class: "note warn" }, w));
    } catch (e) {
      status.textContent = "";
      status.hidden = true;
      notes.append(h("p", { class: "note bad" }, errText(e)));
    }
    draw();
  }

  async function save() {
    const body = {};
    if (Object.keys(state.moved).length) body.joints = state.moved;
    if (state.view !== "auto") body.view = state.view;
    const used = (c) => c.getContext("2d").getImageData(0, 0, c.width, c.height).data.some((v, i) => i % 4 === 3 && v > 40);
    if (used(add)) body.mask_add = add.toDataURL("image/png");
    if (used(rem)) body.mask_remove = rem.toDataURL("image/png");
    if (!Object.keys(body).length) { toast(t("char.nothing_to_save")); return false; }
    try {
      await put(`${base}/corrections`, body);
      toast(t("char.fix_saved"), "ok");
      add.getContext("2d").clearRect(0, 0, add.width, add.height);
      rem.getContext("2d").clearRect(0, 0, rem.width, rem.height);
      state.painted = false;
      onChange?.();
      await analyze();
    } catch (e) { toast(errText(e), "bad"); }
    return false;
  }

  async function reset() {
    try {
      await put(`${base}/corrections`, { reset: true });
      state.view = "auto";
      viewSelect.value = "auto";
      add.getContext("2d").clearRect(0, 0, add.width, add.height);
      rem.getContext("2d").clearRect(0, 0, rem.width, rem.height);
      toast(t("char.fix_reset"));
      onChange?.();
      await analyze();
    } catch (e) { toast(errText(e), "bad"); }
    return false;
  }

  let closed = null;
  const body = h("div", { class: "col editor" },
    h("div", { class: "editor-stage" }, canvas),
    status, notes,
    environment ? null : h("div", { class: "row" }, tabs, h("label", { class: "field grow", for: viewSelect.id }, t("char.view_label"), viewSelect)),
    environment ? null : hint,
    environment ? null : brushBar,
    environment ? null : h("div", { class: "row" },
      h("button", { class: "btn primary", type: "button", id: "edit-save", onClick: save }, icon("check", "sm"), t("char.save_fix")),
      h("button", { class: "btn ghost", type: "button", onClick: reset }, t("char.reset_fix"))),
    h("div", { class: "row" },
      !environment ? h("button", { class: "btn sm", type: "button", id: "edit-main", disabled: isMain, onClick: async (e) => {
        try {
          await put(`/api/characters/${enc(cid)}`, { main: seq });
          toast(t("char.main_set"), "ok");
          e.currentTarget.disabled = true;
          onChange?.();
        } catch (err) { toast(errText(err), "bad"); }
      } }, icon("check", "sm"), t("char.make_main")) : null,
      h("button", { class: "btn sm danger", type: "button", id: "edit-remove", onClick: async () => {
        if (!(await confirmDialog({ title: t("char.remove_image_title", { n: seq }), body: t("char.remove_image_body"), confirm: t("char.remove_image"), danger: true }))) return;
        try {
          await del(base);
          onChange?.();
          closed?.();
        } catch (err) { toast(errText(err), "bad"); }
      } }, icon("trash", "sm"), t("char.remove_image"))));

  const shown = dialog({ title: t("char.edit_title", { n: seq }), body, wide: true });
  closed = () => body.closest("dialog")?.close();
  (async () => {
    try {
      image = await loadImage(`${base}?side=1024`);
    } catch {
      status.textContent = t("common.error");
      return;
    }
    canvas.width = image.naturalWidth;
    canvas.height = image.naturalHeight;
    add = layer(); rem = layer(); tint = layer();
    draw();
    await analyze();
  })();
  await shown;
}
