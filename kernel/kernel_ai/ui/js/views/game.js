// Juego: el proyecto persistente. Se describe (por secciones o todo junto), se ve lo que Kernel entendió, se corrige y se sigue cuando sea.
import { api, enc, errText, finished, get, post, submitJob } from "../api.js";
import { chip, clear, h, promptDialog, toast } from "../dom.js";
import { lang, t } from "../i18n.js";
import { mem } from "../store.js";

const AREAS = ["juego", "personaje", "entorno", "objeto", "mecanica", "interfaz", "audio", "estilo", "plataforma"];

export function mount(root) {
  let alive = true;
  let gid = mem.get("game", "");
  const page = h("div", { class: "col" });
  root.append(h("div", { class: "page-head" }, h("div", null, h("h1", null, t("nav.game")), h("p", null, t("game.lead")))), page);

  const fail = (e) => toast(errText(e), "bad");

  async function show() {
    try {
      if (gid) {
        const g = await get(`/api/games/${enc(gid)}?lang=${lang()}`);
        if (alive) project(g);
        return;
      }
      const r = await get("/api/games");
      if (alive) list(r.juegos);
    } catch (e) {
      if (gid) { gid = ""; mem.set("game", ""); show(); } else fail(e);
    }
  }

  function open(id) { gid = id; mem.set("game", id); show(); }

  // ───────────────────────── lista y proyecto nuevo
  function list(games) {
    clear(page);
    const title = h("input", { type: "text", maxlength: 120, id: "game-title" });
    let mode = "guiado";
    const radio = (value, name, hint) => h("label", { class: "row tight" }, h("input", { type: "radio", name: "game-mode", value, checked: value === mode, onChange: () => { mode = value; } }),
      h("span", null, h("strong", null, name), " — ", hint));
    const create = h("button", { type: "button", class: "btn primary", onClick: async () => {
      try { open((await post("/api/games", { title: title.value, mode })).id); } catch (e) { fail(e); }
    } }, t("game.create"));
    page.append(h("section", { class: "card col" }, h("h2", null, t("game.new")), h("label", { class: "field" }, t("game.title_label"), title),
      radio("guiado", t("game.mode_guided"), t("game.mode_guided_hint")), radio("pedido", t("game.mode_brief"), t("game.mode_brief_hint")), h("div", { class: "row" }, create)));
    if (games.length) {
      page.append(h("section", { class: "card col" }, h("h2", null, t("game.yours")),
        ...games.map((g) => h("button", { type: "button", class: "btn", onClick: () => open(g.id) }, `${g.titulo} · ${t("game.state_" + g.estado)}`))));
    }
    page.append(h("section", { class: "card col" }, h("h2", null, t("game.images_tool")), h("p", { class: "hint" }, t("game.images_tool_hint")),
      h("div", { class: "row" }, h("a", { class: "btn", id: "open-images", href: "#/produce" }, t("game.images_tool_open")))));
  }

  // ───────────────────────── un proyecto
  function talk(section, placeholder, button) {
    const box = h("textarea", { placeholder, "aria-label": placeholder });
    box.value = mem.get(`draft:${gid}:${section || ""}`, "");
    box.addEventListener("input", () => mem.set(`draft:${gid}:${section || ""}`, box.value));
    const send = h("button", { type: "button", class: "btn primary", onClick: async () => {
      if (!box.value.trim()) return;
      send.disabled = true;
      send.textContent = t("game.reading");
      try {
        const r = await post(`/api/games/${enc(gid)}/say`, { text: box.value, section });
        mem.set(`draft:${gid}:${section || ""}`, "");
        toast(t("game.understood_n", { n: r.requisitos.length }), "ok");
        show();
      } catch (e) { fail(e); send.disabled = false; send.textContent = button; }
    } }, button);
    return h("div", { class: "col" }, box, h("div", { class: "row" }, send));
  }

  function attach() {
    const input = h("input", { type: "file", multiple: true, "aria-label": t("game.attach") });
    input.addEventListener("change", async () => {
      try {
        for (const f of input.files) await api("POST", `/api/games/${enc(gid)}/file`, { body: f, headers: { "X-Filename": encodeURIComponent(f.name) } });
        show();
      } catch (e) { fail(e); }
    });
    return h("label", { class: "field" }, t("game.attach"), input);
  }

  function requirement(r) {
    const act = (text) => post(`/api/games/${enc(gid)}/fix`, { id: r.id, text }).then(show).catch(fail);
    return h("li", { class: "row spread" }, h("span", null, h("span", { class: "muted small" }, r.id + " "), r.texto),
      h("span", { class: "row tight" },
        h("button", { type: "button", class: "btn small", onClick: async () => {
          const v = await promptDialog({ title: t("game.fix"), label: r.id, value: r.texto, confirm: t("game.fix"), maxlength: 2000 });
          if (v) act(v);
        } }, t("game.fix")),
        h("button", { type: "button", class: "btn small", onClick: () => act(null) }, t("game.drop"))));
  }

  // ───────────────────────── bloques con palabra clave y todo en uno
  function blocks(g) {
    const word = h("select", { id: "game-word", "aria-label": t("game.word") }, ...g.palabras.map((p) => h("option", { value: p.id }, p.nombre)));
    const text = h("textarea", { rows: 6, placeholder: t("game.block_ph"), "aria-label": t("game.block_ph") });
    const count = h("input", { type: "number", id: "game-count", min: 0, max: 40, value: 0, "aria-label": t("game.count") });
    const slots = h("div", { class: "col" });
    const words = h("span", { class: "small muted" });
    const tally = () => { words.textContent = t("game.words_n", { n: (text.value.match(/\S+/g) || []).length }); };
    text.value = mem.get(`draft:${gid}:bloque`, "");
    tally();
    text.addEventListener("input", () => { mem.set(`draft:${gid}:bloque`, text.value); tally(); });
    count.addEventListener("input", () => {
      const n = Math.max(0, Math.min(40, Number(count.value) || 0));
      while (slots.children.length < n) slots.append(h("label", { class: "field" }, t("game.image_n", { n: slots.children.length + 1 }), h("input", { type: "file", accept: "image/*" })));
      while (slots.children.length > n) slots.lastChild.remove();
    });
    const go = h("button", { type: "button", class: "btn primary", id: "game-block", onClick: async () => {
      const files = [...slots.querySelectorAll("input")].map((i) => i.files?.[0]).filter(Boolean);
      if (!text.value.trim() && !files.length) return;
      go.disabled = true;
      try {
        const images = [];
        for (const f of files) images.push((await api("POST", `/api/games/${enc(gid)}/file`, { body: f, headers: { "X-Filename": encodeURIComponent(f.name) } })).numero);
        const r = await post(`/api/games/${enc(gid)}/block`, { word: word.value, text: text.value, images });
        mem.set(`draft:${gid}:bloque`, "");
        toast(t("game.understood_n", { n: r.requisitos.length }), "ok");
        show();
      } catch (e) { fail(e); go.disabled = false; }
    } }, t("game.send"));
    return h("section", { class: "card col" }, h("h2", null, t("game.blocks")), h("p", { class: "hint" }, t("game.blocks_hint")),
      h("label", { class: "field" }, t("game.word"), word), text, words, h("label", { class: "field" }, t("game.count"), count), slots, h("div", { class: "row" }, go));
  }

  function everything() {
    const box = h("textarea", { rows: 14, placeholder: t("game.all_ph"), "aria-label": t("game.all_ph"), id: "game-all" });
    box.value = mem.get(`draft:${gid}:todo`, "");
    box.addEventListener("input", () => mem.set(`draft:${gid}:todo`, box.value));
    const go = h("button", { type: "button", class: "btn primary", id: "game-all-send", onClick: async () => {
      if (!box.value.trim()) return;
      go.disabled = true;
      go.textContent = t("game.reading");
      try {
        const r = await post(`/api/games/${enc(gid)}/all`, { text: box.value });
        mem.set(`draft:${gid}:todo`, "");
        toast(t("game.understood_n", { n: r.requisitos }), "ok");
        show();
      } catch (e) { fail(e); go.disabled = false; go.textContent = t("game.send"); }
    } }, t("game.send"));
    return h("section", { class: "card col" }, h("h2", null, t("game.all")), h("p", { class: "hint" }, t("game.all_hint")), box, h("div", { class: "row" }, go));
  }

  function fixRef(r) {
    return h("button", { type: "button", class: "btn small", onClick: async () => {
      const v = await promptDialog({ title: t("game.fix_ref"), label: t("game.take"), value: r.tomar || "", confirm: t("game.fix"), maxlength: 2000 });
      if (v !== null && v !== undefined) post(`/api/games/${enc(gid)}/ref`, { number: r.numero, tomar: v }).then(show).catch(fail);
    } }, t("game.fix_ref"));
  }

  function understood(g) {
    const card = h("section", { class: "card col" }, h("h2", null, t("game.what")));
    const any = AREAS.filter((a) => g.areas[a]);
    if (!any.length) card.append(h("p", { class: "hint" }, t("game.nothing_yet")));
    for (const a of any) card.append(h("h3", null, t("game.area_" + a)), h("ul", { class: "col" }, ...g.areas[a].slice(0, 40).map(requirement)),
      g.areas[a].length > 40 ? h("details", null, h("summary", null, t("game.more_n", { n: g.areas[a].length - 40 })), h("ul", { class: "col" }, ...g.areas[a].slice(40, 500).map(requirement))) : "");
    if (g.recuperar.length) card.append(h("h3", null, t("game.recover")), h("ul", { class: "col" }, ...g.recuperar.map((x) => h("li", null, x.que))));
    if (g.referencias.length) {
      card.append(h("h3", null, t("game.refs")), h("ul", { class: "col" }, ...g.referencias.map((r) => h("li", null,
        h("strong", null, t("game.ref_n", { n: r.numero })), r.archivo ? " " : ` (${t("game.ref_missing")}) `,
        r.archivo ? h("a", { href: `/api/games/${enc(gid)}/files/${r.numero}`, target: "_blank", rel: "noopener" }, r.nombre_original) : null,
        r.tomar ? ` · ${t("game.take")}: ${r.tomar}` : "", r.excluir ? ` · ${t("game.skip")}: ${r.excluir}` : "", r.uso ? ` · ${t("game.use")}: ${r.uso}` : "",
        !r.tomar && !r.excluir && !r.uso ? ` · ${t("game.ref_ask")}` : "", " ", fixRef(r)))));
    }
    if (g.decisiones.some((d) => d.estado === "propuesta")) {
      card.append(h("h3", null, t("game.proposals")), h("ul", { class: "col" }, ...g.decisiones.filter((d) => d.estado === "propuesta").map((d) => {
        const answer = (accept) => post(`/api/games/${enc(gid)}/decision`, { id: d.id, accept }).then(show).catch(fail);
        return h("li", { class: "row spread" }, h("span", null, `${d.que} — ${d.porque}`), h("span", { class: "row tight" },
          h("button", { type: "button", class: "btn small", onClick: () => answer(true) }, t("game.accept")),
          h("button", { type: "button", class: "btn small", onClick: () => answer(false) }, t("game.reject"))));
      })));
    }
    return card;
  }

  function work(g) {
    const card = h("section", { class: "card col" }, h("h2", null, t("game.tasks")));
    if (!g.tareas.length) card.append(h("p", { class: "hint" }, t("game.no_tasks")));
    else card.append(h("ul", { class: "col" }, ...g.tareas.map((x) => h("li", { class: "row spread" }, h("span", null, x.titulo), chip(t("game.task_" + x.estado), x.estado === "hecha" ? "ok" : "info")))));
    if (g.falta.length) card.append(h("details", null, h("summary", null, t("game.missing", { n: g.falta.length })), h("ul", null, ...g.falta.map((f) => h("li", { class: "small" }, f)))));
    return card;
  }

  function character(g) {
    const card = h("section", { class: "card col" }, h("h2", null, t("game.sheet")), h("p", { class: "hint" }, t("game.sheet_hint")));
    const box = h("textarea", { placeholder: t("game.sheet_ph"), "aria-label": t("game.sheet_ph") });
    box.value = mem.get(`draft:${gid}:hoja`, "");
    box.addEventListener("input", () => mem.set(`draft:${gid}:hoja`, box.value));
    const finish = h("select", { id: "game-finish", "aria-label": t("game.finish") },
      ...["auto", "3d", "hibrido", "cel", "2d"].map((v) => h("option", { value: v }, t("game.finish_" + v))));
    finish.value = mem.get(`draft:${gid}:acabado`, "auto");
    finish.addEventListener("change", () => mem.set(`draft:${gid}:acabado`, finish.value));
    const go = h("button", { type: "button", class: "btn primary", id: "game-sheet", onClick: async () => {
      go.disabled = true;
      go.textContent = t("game.sheet_busy");
      try {
        const job = await submitJob("dibujar", { game: gid, text: box.value, finish: finish.value }, t("game.sheet"));
        const end = await finished(job.id);
        if (end.status !== "done") toast(end.error || t("game.failed"), "bad");
        if (alive) show();
      } catch (e) { fail(e); go.disabled = false; go.textContent = t("game.sheet_button"); }
    } }, t("game.sheet_button"));
    card.append(box, h("label", { class: "row" }, t("game.finish"), finish), h("div", { class: "row" }, go));
    for (const n of g.hoja) {
      const url = `/api/games/${enc(gid)}/hoja/${n}?t=${Date.now()}`;
      card.append(h("a", { href: url, target: "_blank", rel: "noopener" }, h("img", { src: url, alt: t("game.sheet") })));
    }
    return card;
  }

  function build(g) {
    const card = h("section", { class: "card col" }, h("h2", null, t("game.build")), h("p", { class: "hint" }, t("game.build_hint")));
    const go = h("button", { type: "button", class: "btn primary", id: "game-create", onClick: async () => {
      go.disabled = true;
      go.textContent = t("game.building");
      try {
        const job = await submitJob("game_create", { game: gid }, t("game.build"));
        const end = await finished(job.id);
        if (end.status !== "done") toast(end.error || t("game.failed"), "bad");
        if (alive) show();
      } catch (e) { fail(e); go.disabled = false; go.textContent = t("game.build_button"); }
    } }, t("game.build_button"));
    card.append(h("div", { class: "row" }, go));
    if (g.aprendido.length) card.append(h("p", { class: "hint" }, t("game.learned", { list: g.aprendido.join(", ") })));
    if (g.juego) {
      card.append(h("p", { class: `note ${g.juego.pasa ? "ok" : "warn"}` }, t(g.juego.pasa ? "game.passed" : g.juego.probado ? "game.not_passed" : "game.not_tested")),
        h("div", { class: "row" }, h("a", { class: "btn", href: `/api/games/${enc(gid)}/download/${g.juego.revision}`, download: "" }, t("game.download"))));
    }
    return card;
  }

  function sections(g) {
    return h("section", { class: "card col" }, h("h2", null, t("game.questions")), h("p", { class: "hint" }, t("game.questions_hint")),
      ...g.secciones.map((s) => h("details", { dataset: { section: s.id } },
        h("summary", null, `${s.id}. ${s.titulo} `, chip(t("game.sec_" + s.estado), s.estado === "respondida" || s.estado === "lista" ? "ok" : "info")),
        h("p", null, s.descripcion),
        h("p", { class: "small muted" }, `${t("game.prepare")}: ${s.preparar}`, s.referencias ? ` · ${t("game.images_help")}` : ""),
        h("ul", null, ...s.preguntas.map((q) => h("li", null, q))),
        talk(s.id, t("game.answer_ph"), t("game.send")),
        h("div", { class: "row" }, h("button", { type: "button", class: "btn small", onClick: () => post(`/api/games/${enc(gid)}/section`, { id: s.id, state: "salteada" }).then(show).catch(fail) }, t("game.skip_section"))))));
  }

  function project(g) {
    const openOnes = [...page.querySelectorAll("details[data-section][open]")].map((d) => d.dataset.section);
    clear(page);
    const m = g.manifest;
    page.append(h("section", { class: "card col" },
      h("div", { class: "row spread" }, h("h2", null, m.titulo), h("button", { type: "button", class: "btn small", onClick: () => open("") }, t("game.back"))),
      h("div", { class: "chips" }, chip(t("game.state_" + m.estado)), chip(t(m.modo === "guiado" ? "game.mode_guided" : "game.mode_brief")), chip(t("game.revision", { n: m.revision }))),
      attach(),
      m.modo === "guiado" ? talk(null, t("game.more_ph"), t("game.send")) : null));
    page.append(m.modo === "guiado" ? blocks(g) : everything(), m.modo === "guiado" ? "" : blocks(g));
    if (m.modo === "guiado") {
      const s = sections(g);
      page.append(s);
      for (const d of s.querySelectorAll("details[data-section]")) if (openOnes.includes(d.dataset.section)) d.open = true;
    }
    page.append(understood(g), character(g), build(g), work(g));
  }

  show();
  return { unmount() { alive = false; } };
}
