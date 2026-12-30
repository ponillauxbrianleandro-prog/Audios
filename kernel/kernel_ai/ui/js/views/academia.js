// La Academia: subir una imagen, verla aprender nivel por nivel, cuerpo completo, 3D, otra pose, cambio de ropa y animación.
import { api, cancelJob, enc, errText, finished, get, submitJob } from "../api.js";
import { bar, chip, clear, h, icon, toast } from "../dom.js";
import { t } from "../i18n.js";

const fileUrl = (c, ruta, dl) => `/api/academia/${enc(c)}/archivo/${ruta.split("/").map(enc).join("/")}${dl ? "?download=1" : ""}`;

export function mount(root) {
  const jobBox = h("div", { class: "col", "aria-live": "polite" });
  const list = h("div", { class: "grid-3" });
  const detail = h("div", { class: "stack" });
  const fileIn = h("input", { type: "file", accept: "image/png,image/jpeg,image/webp", id: "ac-file" });
  const textIn = h("textarea", { id: "ac-text", rows: 2, maxlength: 2000, placeholder: t("academia.text_ph") });
  const netIn = h("input", { type: "checkbox", id: "ac-net", checked: true });
  const startBtn = h("button", { class: "btn primary", type: "button", onClick: () => learn() }, icon("brush"), t("academia.learn"));
  let opts = { poses: [], movimientos: [], estilos: [], corridas: [] };
  let current = null;
  let busy = false;
  let alive = true;

  function setBusy(v) {
    busy = v;
    startBtn.disabled = v;
    for (const b of detail.querySelectorAll("button[data-act]")) b.disabled = v;
  }

  async function runJob(params, title) {
    if (busy) return null;
    setBusy(true); clear(jobBox);
    try {
      const job = await submitJob("academia", params, title);
      const msg = h("p", { class: "small muted" });
      jobBox.append(bar(0, { indeterminate: true, label: title }), msg,
        h("button", { class: "btn", type: "button", onClick: () => cancelJob(job.id).catch((e) => toast(errText(e), "bad")) }, t("common.cancel")));
      const timer = setInterval(async () => {
        try { const j = await get(`/api/jobs/${enc(job.id)}`); msg.textContent = j.message || ""; } catch { /* sin conexión: se reintenta */ }
      }, 2500);
      const fin = await finished(job.id);
      clearInterval(timer);
      if (!alive) return null;
      clear(jobBox);
      if (fin.status !== "done") jobBox.append(h("p", { class: "note bad" }, fin.error || fin.status));
      return fin;
    } catch (e) { clear(jobBox); toast(errText(e), "bad"); return null; } finally { setBusy(false); }
  }

  async function learn() {
    const f = fileIn.files?.[0];
    if (!f) { toast(t("academia.pick_file"), "warn"); return; }
    try {
      const up = await api("POST", "/api/academia/referencia", { body: f, headers: { "X-Filename": enc(f.name), "Content-Type": f.type || "application/octet-stream" } });
      const fin = await runJob({ accion: "aprender", referencia: up.referencia, texto: textIn.value, idioma: document.documentElement.lang || "es", buscar: netIn.checked },
        t("academia.learning"));
      await load();
      if (fin?.result?.corrida) await open(fin.result.corrida);
    } catch (e) { toast(errText(e), "bad"); }
  }

  async function act(accion, extra, title) {
    if (!current) return;
    const fin = await runJob({ accion, corrida: current, ...extra }, title);
    if (fin) { await load(); await open(current); }
  }

  const actBtn = (label, fn, primary = false) => h("button", { class: "btn" + (primary ? " primary" : ""), type: "button", "data-act": "1", onClick: fn }, label);

  function thumb(c, ruta, caption) {
    return h("figure", { class: "ac-fig" }, h("a", { href: fileUrl(c, ruta), target: "_blank", rel: "noopener" }, h("img", { src: fileUrl(c, ruta), alt: caption, loading: "lazy" })),
      h("figcaption", { class: "small muted" }, caption));
  }

  function media(c, a) {
    if (a.ruta.endsWith(".mp4")) return h("video", { src: fileUrl(c, a.ruta), controls: true, loop: true, playsinline: true, muted: true, class: "ac-video" });
    if (/\.(png|webp|jpg)$/.test(a.ruta)) return thumb(c, a.ruta, a.ruta.split("/").pop());
    return h("a", { class: "chip info", href: fileUrl(c, a.ruta, true), download: a.ruta.split("/").pop() }, a.ruta);
  }

  function levels(c, d) {
    const rows = d.historia.filter((x) => x.dibujo).map((x) => {
      const cap = t("academia.turn", { v: x.vuelta, n: x.nivel, p: x.parecido_pct ?? "?" }) + (x.verde ? " ✓" : "");
      return thumb(c, x.dibujo, cap);
    });
    return h("section", { class: "card col" }, h("h2", null, t("academia.levels")), h("div", { class: "ac-strip" }, ...rows),
      actBtn(t("academia.level_sheet"), () => act("niveles", {}, t("academia.level_sheet"))));
  }

  function bodyPanel(c, d) {
    const cu = d.estado.cuerpo || {};
    if (!cu.recortado) return null;
    const at = d.inferencia?.atuendo || {};
    const sel = (k) => {
      const v = at[k];
      if (!v) return null;
      const s = h("select", { "data-k": k }, [v.prenda, ...(v.alternativas || [])].filter(Boolean).map((p) => h("option", { value: p }, p)));
      return h("label", { class: "field" }, h("span", null, t("academia.garment_" + k)), s);
    };
    const selects = ["abajo", "calzado"].map(sel).filter(Boolean);
    return h("section", { class: "card col" }, h("h2", null, t("academia.full_body")), h("p", { class: "note warn" }, t("academia.inferred")),
      thumb(c, cu.imagen, t("academia.full_body")), h("div", { class: "row" }, ...selects),
      h("div", { class: "row" },
        actBtn(t("academia.change"), () => act("cuerpo", { cambiar: Object.fromEntries([...selects].map((x) => x.querySelector("select")).map((s) => [s.dataset.k, s.value])) }, t("academia.change"))),
        actBtn(cu.aprobado ? t("academia.approved") : t("academia.approve"), () => act("cuerpo", { aprobar: true }, t("academia.approve")), !cu.aprobado)));
  }

  function actions(c, d) {
    const has3d = d.archivos.some((a) => a.ruta.startsWith("3d/"));
    const full = h("input", { type: "checkbox", id: "ac-pbr" });
    const pose = h("select", { id: "ac-pose" }, opts.poses.map((p) => h("option", { value: p }, p)));
    const giro = h("input", { type: "number", id: "ac-giro", value: 30, min: -180, max: 180 });
    const other = h("select", { id: "ac-other" }, opts.corridas.filter((r) => r.corrida !== c && r["3d"]).map((r) => h("option", { value: r.corrida }, r.corrida)));
    const style = h("select", { id: "ac-style" }, opts.estilos.map((s) => h("option", { value: s }, t("academia.style_" + s))));
    const moves = opts.movimientos.map((m) => h("label", { class: "check" }, h("input", { type: "checkbox", value: m, checked: true }), t("academia.move_" + m)));
    const out = [h("section", { class: "card col" }, h("h2", null, "3D"), h("label", { class: "check" }, full, t("academia.pbr")),
      actBtn(t("academia.build3d"), () => act("3d", { variantes: full.checked ? ["3d2d", "3d"] : ["3d2d"] }, t("academia.build3d")), !has3d))];
    if (!has3d) return out;
    out.push(h("section", { class: "card col" }, h("h2", null, t("academia.test2")), h("label", { class: "field" }, h("span", null, t("academia.pose")), pose),
      h("label", { class: "field" }, h("span", null, t("academia.turn_cam")), giro),
      actBtn(t("academia.test2"), () => act("prueba2", { pose: pose.value, giro: Number(giro.value) }, t("academia.test2")))));
    if (other.options.length) {
      out.push(h("section", { class: "card col" }, h("h2", null, t("academia.dress")), h("label", { class: "field" }, h("span", null, t("academia.dress_from")), other),
        actBtn(t("academia.dress"), () => act("vestir", { de: other.value }, t("academia.dress")))));
    }
    out.push(h("section", { class: "card col" }, h("h2", null, t("academia.test3")), h("label", { class: "field" }, h("span", null, t("academia.style")), style),
      h("div", { class: "row" }, ...moves),
      actBtn(t("academia.test3"), () => act("prueba3", { estilo: style.value, movimientos: moves.map((x) => x.querySelector("input")).filter((x) => x.checked).map((x) => x.value) }, t("academia.test3")))));
    out.push(h("section", { class: "card col" }, h("h2", null, t("academia.sheet")), actBtn(t("academia.sheet"), () => act("hoja", {}, t("academia.sheet")))));
    return out;
  }

  function files(c, d) {
    const grupos = {};
    for (const a of d.archivos) if (a.grupo && !["niveles", "referencia", "etapas", "cuerpo"].includes(a.grupo)) (grupos[a.grupo] ||= []).push(a);
    return h("section", { class: "card col" }, h("h2", null, t("academia.results")),
      h("a", { class: "btn", href: `/api/academia/${enc(c)}/zip`, download: `${c}.zip` }, t("academia.download_all")),
      ...Object.entries(grupos).map(([g, fs]) => h("details", { open: g === "entrega" }, h("summary", null, t("academia.group", { g })), h("div", { class: "ac-strip" }, ...fs.map((a) => media(c, a))))));
  }

  async function open(c) {
    current = c;
    try {
      const d = await get(`/api/academia/${enc(c)}`);
      clear(detail);
      const e = d.estado;
      const ok = e.estado === "aprobado";
      detail.append(h("section", { class: "card col" }, h("h2", null, c),
        h("div", { class: "row" }, chip(t("academia.state_" + e.estado.replace(/ /g, "_")), ok ? "ok" : e.estado === "en curso" ? "warn" : "info"), chip(t("academia.level", { n: e.nivel }))),
        e.motivo ? h("p", { class: "note bad" }, e.motivo) : null,
        ok ? thumb(c, "entrega/resultado.png", t("academia.delivered")) : h("p", { class: "note" }, t("academia.not_delivered"))));
      detail.append(levels(c, d));
      if (ok) {
        const b = bodyPanel(c, d);
        if (b) detail.append(b);
        detail.append(...actions(c, d), files(c, d));
      }
      setBusy(busy);
      detail.scrollIntoView({ behavior: "smooth", block: "start" });
    } catch (e) { toast(errText(e), "bad"); }
  }

  async function load() {
    try {
      opts = await get("/api/academia");
      clear(list);
      for (const r of opts.corridas) {
        list.append(h("button", { class: "card col ac-run", type: "button", onClick: () => open(r.corrida) }, h("strong", null, r.corrida),
          h("div", { class: "row tight" }, chip(t("academia.state_" + String(r.estado).replace(/ /g, "_")), r.estado === "aprobado" ? "ok" : "warn"),
            chip(t("academia.level", { n: r.nivel })), r.parecido_pct != null ? chip(`${r.parecido_pct} %`) : null, r["3d"] ? chip("3D", "info") : null)));
      }
      if (!opts.corridas.length) list.append(h("p", { class: "hint" }, t("academia.empty")));
    } catch (e) { clear(list); list.append(h("p", { class: "note bad" }, errText(e))); }
  }

  root.append(
    h("div", { class: "page-head" }, h("div", null, h("h1", null, t("academia.title")), h("p", null, t("academia.intro")))),
    h("div", { class: "stack" },
      h("section", { class: "card col" }, h("h2", null, t("academia.new")), h("label", { for: "ac-file" }, t("academia.file")), fileIn,
        h("label", { for: "ac-text" }, t("academia.text")), textIn, h("label", { class: "check" }, netIn, t("academia.net")),
        startBtn, jobBox),
      h("section", { class: "col" }, h("h2", null, t("academia.runs")), list),
      detail));
  load();
  return { unmount() { alive = false; } };
}
