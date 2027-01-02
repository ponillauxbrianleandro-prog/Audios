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
  const minutesIn = h("input", { type: "number", id: "ac-min", min: 1, max: 600, value: 20 });
  const portraitBtn = h("button", { class: "btn", type: "button", onClick: () => portrait() }, icon("brush"), t("academia.portrait"));
  const division = (k, checked) => h("label", { class: "check" }, h("input", { type: "radio", name: "ac-div", value: k, checked }),
    h("span", null, h("strong", null, t("academia.div_" + k)), h("span", { class: "small muted" }, " — " + t("academia.div_" + k + "_help"))));
  const divisionBox = h("fieldset", { class: "col" }, h("legend", null, t("academia.division")), division("estilo", true), division("personaje", false));
  const memoryIn = h("input", { type: "search", id: "ac-mem", placeholder: t("academia.memory_ph"), onInput: () => { clearTimeout(memTimer); memTimer = setTimeout(memory, 300); } });
  const memoryOut = h("div", { class: "col" });
  const improveIn = h("input", { type: "checkbox", id: "ac-improve", onChange: (e) => improve({ continua: e.target.checked }) });
  const improveOut = h("div", { class: "col" });
  let memTimer = null;
  let opts = { poses: [], movimientos: [], estilos: [], corridas: [] };
  let current = null;
  let busy = false;
  let alive = true;

  function setBusy(v) {
    busy = v;
    startBtn.disabled = v;
    portraitBtn.disabled = v;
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
      const div = divisionBox.querySelector("input:checked").value;
      const fin = await runJob({ accion: "entrenar", division: div, referencia: up.referencia, texto: textIn.value, idioma: document.documentElement.lang || "es", buscar: netIn.checked },
        t("academia.learning"));
      await load();
      if (fin?.result?.corrida) await open(fin.result.corrida);
    } catch (e) { toast(errText(e), "bad"); }
  }

  async function portrait() {
    const f = fileIn.files?.[0];
    if (!f) { toast(t("academia.pick_file"), "warn"); return; }
    try {
      const up = await api("POST", "/api/academia/referencia", { body: f, headers: { "X-Filename": enc(f.name), "Content-Type": f.type || "application/octet-stream" } });
      const fin = await runJob({ accion: "retrato", referencia: up.referencia, texto: textIn.value, minutos: Number(minutesIn.value) || 20 }, t("academia.portrait"));
      await load();
      if (fin?.result?.corrida) await open(fin.result.corrida);
    } catch (e) { toast(errText(e), "bad"); }
  }

  async function memory() {
    try {
      const r = await get(`/api/academia/memoria?q=${enc(memoryIn.value)}`);
      clear(memoryOut);
      for (const e of r.entradas) {
        const f = e.ficha || {};
        memoryOut.append(h("details", null, h("summary", null, `${e.cuando} · ${e.corrida} · ${t("academia.div_" + e.division)} · ${e.parecido_pct ?? "?"} %`),
          h("ul", { class: "small" }, ...(f.pasos || []).map((p) => h("li", null, t("academia.turn", { v: p.vuelta, n: p.nivel, p: p.parecido_pct ?? "?" })
            + (p.verde ? " ✓" : p.error?.origen ? " → " + t("academia.back_to", { n: p.error.origen }) : "")))),
          f.partes?.length ? h("p", { class: "small" }, t("academia.parts", { x: [...new Set(f.partes)].join(", ") })) : null,
          f.personaje?.piezas?.length ? h("p", { class: "small" }, t("academia.pieces", { x: [...new Set(f.personaje.piezas.map((p) => p.es))].join(", ") })) : null,
          f.instrucciones ? h("p", { class: "small muted" }, t("academia.instructions", { n: f.instrucciones })) : null,
          h("button", { class: "btn", type: "button", onClick: () => open(e.corrida) }, t("academia.open_run"))));
      }
      if (!r.entradas.length) memoryOut.append(h("p", { class: "hint" }, t("academia.memory_empty")));
    } catch (e) { toast(errText(e), "bad"); }
  }

  async function improve(cambios) {
    try {
      const r = cambios ? await api("POST", "/api/academia/mejora", { body: JSON.stringify(cambios), headers: { "Content-Type": "application/json" } })
        : await get("/api/academia/mejora");
      improveIn.checked = r.continua;
      clear(improveOut);
      improveOut.append(...[h("p", { class: "small muted" }, t("academia.improve_state", { r: r.rondas, c: r.cambios })),
        h("div", { class: "row" },
          actBtn(t("academia.improve_now"), async () => { await runJob({ accion: "mejorar", rondas: 3, buscar: netIn.checked }, t("academia.improve_now")); await improve(); }),
          r.cambios ? actBtn(t("academia.improve_undo"), () => improve({ deshacer: true })) : null),
        r.lecturas.length ? h("details", null, h("summary", null, t("academia.readings")),
          h("ul", { class: "small" }, ...r.lecturas.map((x) => h("li", null, h("a", { href: x.url, target: "_blank", rel: "noopener noreferrer" }, x.nombre), ` · ${x.licencia}`)))) : null].filter(Boolean));
    } catch (e) { toast(errText(e), "bad"); }
  }

  function trained(c, d) {
    const v = d.division;
    if (!v) return null;
    const res = v.resultados || {};
    const block = (k, ...kids) => res[k] ? h("div", { class: "col" }, h("h3", null, t("academia.res_" + k), " ", chip(res[k].ok ? "✓" : "✗", res[k].ok ? "ok" : "warn")),
      res[k].falta ? h("p", { class: "note warn" }, res[k].falta) : null, ...kids) : null;
    const poses = (res["2_poses_y_luz"]?.poses || []).map((p) => h("figure", { class: "ac-fig" },
      ...Object.values(p.imagenes || {}).map((r) => h("img", { src: fileUrl(c, r), alt: p.pose, loading: "lazy" })),
      h("figcaption", { class: "small muted" }, `${p.pose} · ${p.luz} ${p.ok ? "✓" : "✗"}` + (p.puertas ? " " + Object.entries(p.puertas).filter(([, ok]) => !ok).map(([k]) => k).join(", ") : ""))));
    return h("section", { class: "card col" }, h("h2", null, t("academia.div_" + v.division)),
      h("ol", { class: "small" }, ...v.nombres_de_pasos.map((n) => h("li", null, n))),
      block("1_reconstruccion"), block("hoja", res.hoja?.ok ? thumb(c, res.hoja.imagen, t("academia.sheet")) : null),
      block("2_poses_y_luz", h("div", { class: "ac-strip" }, ...poses)), block("3_animacion"));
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
    const pose = h("select", { id: "ac-pose" }, opts.poses.map((p) => h("option", { value: p }, p)));
    const giro = h("input", { type: "number", id: "ac-giro", value: 30, min: -180, max: 180 });
    const other = h("select", { id: "ac-other" }, opts.corridas.filter((r) => r.corrida !== c && r["3d"]).map((r) => h("option", { value: r.corrida }, r.corrida)));
    const style = h("select", { id: "ac-style" }, opts.estilos.map((s) => h("option", { value: s }, t("academia.style_" + s))));
    const moves = opts.movimientos.map((m) => h("label", { class: "check" }, h("input", { type: "checkbox", value: m, checked: true }), t("academia.move_" + m)));
    const out = [h("section", { class: "card col" }, h("h2", null, "3D"), actBtn(t("academia.build3d"), () => act("3d", {}, t("academia.build3d")), !has3d))];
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
      const tr = trained(c, d);
      if (tr) detail.append(tr);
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
        divisionBox, h("label", { for: "ac-text" }, t("academia.text")), textIn, h("label", { class: "check" }, netIn, t("academia.net")),
        startBtn, h("div", { class: "row" }, h("label", { for: "ac-min", class: "small" }, t("academia.portrait_min")), minutesIn, portraitBtn), jobBox),
      h("section", { class: "col" }, h("h2", null, t("academia.runs")), list),
      detail,
      h("section", { class: "card col" }, h("h2", null, t("academia.memory")), h("label", { for: "ac-mem" }, t("academia.memory_help")), memoryIn, memoryOut),
      h("section", { class: "card col" }, h("h2", null, t("academia.improve")), h("p", { class: "small muted" }, t("academia.improve_help")),
        h("label", { class: "check" }, improveIn, t("academia.improve_on")), improveOut)));
  load(); memory(); improve();
  return { unmount() { alive = false; } };
}
