// «Procedimiento»: los pasos del trabajo con sus imágenes y, donde se pintó, la repetición pincelada por pincelada (la misma lista de trazos que usó Kernel).
import { api, errText } from "./api.js";
import { clear, dialog, h, icon } from "./dom.js";
import { t } from "./i18n.js";

/** Lee el registro de trazos: uint32 largo del encabezado, encabezado JSON y float32 [etapa, pincel, r, g, b, alfa, ancho0, ancho1, n, x1, y1, …]. */
export function parseStrokes(buf) {
  const len = new DataView(buf).getUint32(0, true);
  const head = JSON.parse(new TextDecoder().decode(new Uint8Array(buf, 4, len)));
  const body = new Float32Array(buf, 4 + len);
  const at = new Uint32Array(head.count);
  for (let i = 0, off = 0; i < head.count; i++) { at[i] = off; off += 9 + body[off + 8] * 2; }
  return { head, body, at };
}

/** Dibuja la pincelada `i` en el lienzo: curva de 3 o 4 puntos, ancho que va de w0 a w1 y puntas redondas. */
export function drawStroke(g, s, i) {
  const b = s.body;
  let o = s.at[i];
  const r = b[o + 2], gg = b[o + 3], bb = b[o + 4], alpha = b[o + 5], w0 = b[o + 6], w1 = b[o + 7], n = b[o + 8];
  const pixel = s.head.brushes?.[b[o + 1]] === "pixel";                 // pixel art: tramos de píxeles sobre la cuadrícula, sin suavizar ni redondear
  o += 9;
  const p = [];
  for (let k = 0; k < n; k++) p.push([b[o + k * 2], b[o + k * 2 + 1]]);
  g.globalAlpha = Math.max(0, Math.min(1, alpha));
  const color = `rgb(${Math.round(r * 255)},${Math.round(gg * 255)},${Math.round(bb * 255)})`;
  if (pixel) {
    g.strokeStyle = color; g.lineWidth = Math.max(1, Math.round((w0 + w1) / 2)); g.lineCap = "butt"; g.lineJoin = "miter";
    g.beginPath(); g.moveTo(p[0][0], p[0][1]); g.lineTo(p[n - 1][0], p[n - 1][1]); g.stroke();
  } else if (Math.abs(w0 - w1) < 0.75) {
    g.strokeStyle = color; g.lineWidth = Math.max(0.5, (w0 + w1) / 2); g.lineCap = "round"; g.lineJoin = "round";
    g.beginPath(); g.moveTo(p[0][0], p[0][1]);
    if (n >= 4) g.bezierCurveTo(p[1][0], p[1][1], p[2][0], p[2][1], p[3][0], p[3][1]);
    else if (n === 3) g.quadraticCurveTo(p[1][0], p[1][1], p[2][0], p[2][1]);
    else g.lineTo(p[n - 1][0], p[n - 1][1]);
    g.stroke();
  } else {
    // ancho variable: se arma el contorno con la curva muestreada y se rellena de una vez (así la transparencia no se duplica)
    const pts = [];
    const steps = 12;
    for (let k = 0; k <= steps; k++) {
      const u = k / steps, v = 1 - u;
      pts.push(n >= 4
        ? [v * v * v * p[0][0] + 3 * v * v * u * p[1][0] + 3 * v * u * u * p[2][0] + u * u * u * p[3][0], v * v * v * p[0][1] + 3 * v * v * u * p[1][1] + 3 * v * u * u * p[2][1] + u * u * u * p[3][1]]
        : n === 3
          ? [v * v * p[0][0] + 2 * v * u * p[1][0] + u * u * p[2][0], v * v * p[0][1] + 2 * v * u * p[1][1] + u * u * p[2][1]]
          : [v * p[0][0] + u * p[n - 1][0], v * p[0][1] + u * p[n - 1][1]]);
    }
    const left = [], right = [];
    for (let k = 0; k <= steps; k++) {
      const a = pts[Math.max(0, k - 1)], c = pts[Math.min(steps, k + 1)];
      const dx = c[0] - a[0], dy = c[1] - a[1], l = Math.hypot(dx, dy) || 1;
      const half = Math.max(0.25, (w0 + (w1 - w0) * (k / steps)) / 2);
      left.push([pts[k][0] - (dy / l) * half, pts[k][1] + (dx / l) * half]);
      right.push([pts[k][0] + (dy / l) * half, pts[k][1] - (dx / l) * half]);
    }
    g.fillStyle = color;
    g.beginPath(); g.moveTo(left[0][0], left[0][1]);
    for (const q of left) g.lineTo(q[0], q[1]);
    for (let k = right.length - 1; k >= 0; k--) g.lineTo(right[k][0], right[k][1]);
    g.closePath(); g.fill();
    for (const [c, w] of [[pts[0], w0], [pts[steps], w1]]) { g.beginPath(); g.arc(c[0], c[1], Math.max(0.25, w / 2), 0, 7); g.fill(); }
  }
  g.globalAlpha = 1;
}

/** Repetición de una pintura: salta entre las fotos intermedias exactas y dibuja encima las pinceladas que siguen. */
function player(base, section) {
  const canvas = h("canvas", { class: "proc-canvas", role: "img", "aria-label": t("proc.strokes") });
  const info = h("p", { class: "hint", role: "status" }, t("proc.loading"));
  const slider = h("input", { type: "range", min: 0, max: 1, value: 0, "aria-label": t("proc.position_label"), disabled: true });
  const playBtn = h("button", { class: "btn primary", type: "button", id: "proc-play", disabled: true });
  const speed = h("select", { id: "proc-speed", "aria-label": t("proc.speed") },
    [[25, "proc.slow"], [120, "proc.medium"], [600, "proc.fast"], [3000, "proc.very_fast"]].map(([v, k]) => h("option", { value: v, selected: v === 120 }, t(k))));
  let data = null, drawn = 0, pos = 0, playing = false, frame = 0, last = 0, ticket = 0, alive = true;
  const cache = new Map();                                            // como mucho 4 fotos decodificadas a la vez (en un teléfono la memoria importa)

  const image = (src) => {
    if (cache.has(src)) return cache.get(src);
    const p = new Promise((res, rej) => {
      const i = new Image();
      i.addEventListener("load", () => res(i));
      i.addEventListener("error", () => rej(new Error(src)));
      i.src = base + src;
    });
    cache.set(src, p);
    if (cache.size > 4) cache.delete(cache.keys().next().value);
    return p;
  };
  const keyFrame = (p) => { let found = null; for (const f of section.frames || []) if (f.stroke <= p) found = f; return found; };

  function label() {
    const stage = data && pos ? data.head.stages[data.body[data.at[pos - 1]]] : "";
    info.textContent = t("proc.position", { i: pos.toLocaleString(), n: data.head.count.toLocaleString() }) + (stage ? ` · ${t("proc.stage", { s: stage })}` : "");
  }

  async function show(p) {
    if (!data) return;
    pos = Math.max(0, Math.min(data.head.count, Math.round(p)));
    slider.value = String(pos);
    label();
    const g = canvas.getContext("2d");
    const key = keyFrame(pos);
    const jump = pos < drawn || (key && key.stroke > drawn);
    if (jump) {
      const mine = ++ticket;
      let im = null;
      if (key) { try { im = await image(key.image); } catch { im = null; } }
      if (!alive || mine !== ticket) return;
      g.clearRect(0, 0, canvas.width, canvas.height);
      if (im) { g.drawImage(im, 0, 0, canvas.width, canvas.height); drawn = key.stroke; }
      else { g.fillStyle = "#ffffff"; g.fillRect(0, 0, canvas.width, canvas.height); drawn = 0; }
    }
    for (let i = drawn; i < pos; i++) drawStroke(g, data, i);
    drawn = Math.max(drawn, pos);
  }

  function setPlaying(on) {
    playing = on;
    clear(playBtn).append(icon(on ? "stop" : "play", "sm"), t(on ? "proc.pause" : "proc.play"));
    cancelAnimationFrame(frame);
    if (!on) return;
    if (pos >= data.head.count) { pos = 0; drawn = 0; show(0); }
    last = performance.now();
    const step = (now) => {
      if (!playing || !alive) return;
      const dt = Math.min(0.1, (now - last) / 1000);
      const add = Math.floor(Number(speed.value) * dt);
      if (add >= 1) {
        last = now;
        show(pos + add);
        if (pos >= data.head.count) { setPlaying(false); return; }
      }
      frame = requestAnimationFrame(step);
    };
    frame = requestAnimationFrame(step);
  }

  playBtn.addEventListener("click", () => setPlaying(!playing));
  slider.addEventListener("input", () => { setPlaying(false); show(Number(slider.value)); });

  async function load() {
    try {
      const res = await api("GET", base + section.strokes, { raw: true });
      data = parseStrokes(await res.arrayBuffer());
    } catch (e) {
      info.textContent = errText(e);
      return;
    }
    if (!alive) return;
    canvas.width = data.head.width;
    canvas.height = data.head.height;
    const g = canvas.getContext("2d");
    if (data.head.brushes?.includes("pixel")) {                          // pixel art: el lienzo es chico (la cuadrícula del dibujo); se agranda sin suavizar
      g.imageSmoothingEnabled = false;
      canvas.dataset.pixel = "1";
      const scale = Math.max(1, Math.floor(Math.min(window.innerHeight * 0.58, 640) / canvas.height));
      canvas.style.width = `${canvas.width * scale}px`;
      canvas.style.height = `${canvas.height * scale}px`;
    }
    g.fillStyle = "#ffffff";
    g.fillRect(0, 0, canvas.width, canvas.height);
    slider.max = String(data.head.count);
    slider.disabled = false;
    playBtn.disabled = false;
    setPlaying(false);
    await show(data.head.count);
  }

  const el = h("div", { class: "col" }, h("div", { class: "proc-stage" }, canvas), info, slider, h("div", { class: "row" }, playBtn, speed));
  return { el, load, stop() { alive = false; setPlaying(false); cancelAnimationFrame(frame); } };
}

/** Abre el procedimiento de una sección del resultado. `base` es la dirección de sus archivos (termina en «/»). */
export async function openProcedure({ base, section, start = "steps" }) {
  const steps = section.steps || [];
  let index = 0;
  const big = h("img", { class: "proc-img", alt: "" });
  const title = h("h3");
  const detail = h("p");
  const count = h("p", { class: "small muted" });
  const strip = h("ul", { class: "strip" });
  const go = (i) => {
    index = Math.max(0, Math.min(steps.length - 1, i));
    const s = steps[index];
    big.src = base + s.image;
    big.alt = s.title;
    title.textContent = s.title;
    detail.textContent = s.detail;
    count.textContent = t("proc.step_n", { i: index + 1, n: steps.length }) + (s.strokes ? ` · ${t("proc.n_strokes", { n: s.strokes.toLocaleString() })}` : "");
    [...strip.querySelectorAll("button")].forEach((b, k) => b.setAttribute("aria-current", k === index ? "true" : "false"));
    strip.children[index]?.scrollIntoView({ block: "nearest", inline: "center" });
  };
  steps.forEach((s, i) => strip.append(h("li", null, h("button", { type: "button", "aria-label": `${i + 1}. ${s.title}`, onClick: () => go(i) },
    h("img", { src: base + s.image, alt: "", loading: "lazy" })))));
  const stepsView = h("div", { class: "col" }, h("div", { class: "proc-stage" }, big), title, detail, count,
    h("div", { class: "row" },
      h("button", { class: "btn sm", type: "button", id: "proc-prev", onClick: () => go(index - 1) }, t("proc.prev")),
      h("button", { class: "btn sm", type: "button", id: "proc-next", onClick: () => go(index + 1) }, t("proc.next"))),
    strip);

  const replay = section.strokes ? player(base, section) : null;
  const holder = h("div", null, stepsView);
  let tabs = null;
  const setTab = (k) => {
    for (const b of tabs.querySelectorAll("button")) b.setAttribute("aria-pressed", String(b.dataset.tab === k));
    clear(holder).append(k === "strokes" ? replay.el : stepsView);
    if (k === "strokes" && !replay.loaded) { replay.loaded = true; replay.load(); }
  };
  if (replay) {
    tabs = h("div", { class: "seg", role: "group", "aria-label": t("proc.title") },
      ["steps", "strokes"].map((k) => h("button", { type: "button", dataset: { tab: k }, "aria-pressed": "false", onClick: () => setTab(k) }, t("proc." + k))));
  }
  const body = h("div", { class: "col procedure" }, tabs, holder);
  const shown = dialog({ title: `${t("proc.title")} · ${section.title}`, body, wide: true });
  if (steps.length) go(0);
  if (replay) setTab(start);
  await shown;
  replay?.stop();
}
