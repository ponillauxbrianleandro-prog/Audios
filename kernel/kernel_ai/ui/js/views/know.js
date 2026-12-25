// «Qué sabe hacer Kernel»: cada capacidad con su estado REAL en este aparato (sondas, no promesas), con qué método, qué mide y cuándo la usa sola.
// Las fuentes de búsqueda muestran lo que pasó la última vez que se las consultó; «Probar el buscador» las consulta ahora.
import { bus, cancelJob, errText, finished, get, jobs, submitJob } from "../api.js";
import { bar, chip, clear, fmtDate, h, icon, toast } from "../dom.js";
import { t } from "../i18n.js";

const TONE = { ready: "ok", limited: "warn", unavailable: "bad", untested: "info", not_yet: "" };
const SUM_KEY = { ready: "know.sum_ready", limited: "know.sum_limited", unavailable: "know.sum_unavailable", untested: "know.sum_untested", not_yet: "know.sum_not_yet" };

export function mount(root) {
  const cleanup = [];
  let active = null;
  const summary = h("div", { class: "row chips" });
  const probeBtn = h("button", { class: "btn", type: "button", onClick: probe }, icon("search"), t("know.probe"));
  const probeJob = h("div", { class: "col", "aria-live": "polite" });
  const body = h("div", { class: "col" });
  const note = h("p", { class: "note" }, icon("info", "sm"), " ", t("know.note"));

  function showJob() {
    clear(probeJob);
    const j = active ? jobs.map.get(active) : null;
    if (!j) return;
    probeJob.append(h("div", { class: "job" },
      h("div", { class: "t" }, h("span", { class: "grow" }, j.title || j.kind), h("button", { class: "btn sm danger", type: "button", onClick: () => cancelJob(j.id).catch((e) => toast(errText(e), "bad")) }, icon("x", "sm"), t("common.cancel"))),
      bar(j.progress, { indeterminate: !(j.progress > 0), label: j.title }), h("div", { class: "m" }, j.message || t("jobs.starting"))));
  }
  cleanup.push(bus.on("jobs", (j) => { if (j.id === active) showJob(); }));

  async function probe() {
    if (active) return;
    probeBtn.disabled = true;
    try {
      const job = await submitJob("research_probe", {}, t("know.probe"));
      active = job.id;
      showJob();
      const fin = await finished(job.id);
      active = null;
      showJob();
      if (fin.status === "done") toast(t("know.probe_done"), "ok");
      else if (fin.status === "cancelled") toast(t("produce.cancelled"));
      else toast(fin.error || t("common.error"), "bad");
      await load();
    } catch (e) { active = null; showJob(); toast(errText(e), "bad"); }
    probeBtn.disabled = false;
  }

  function card(c) {
    const why = c.state === "ready" ? "" : c.why;
    return h("article", { class: "card", style: { boxShadow: "none" }, id: `cap-${c.id}` },
      h("div", { class: "row" }, h("strong", { class: "grow" }, c.title), chip(c.state_label, TONE[c.state] || "")),
      h("p", null, c.does),
      why ? h("p", { class: `note ${c.state === "unavailable" ? "bad" : "warn"}` }, why) : null,
      h("details", null, h("summary", { class: "small" }, t("know.how")),
        h("dl", { class: "small kv" },
          h("dt", null, t("know.how_k")), h("dd", null, c.how),
          h("dt", null, t("know.where_k")), h("dd", null, c.where),
          h("dt", null, t("know.measures_k")), h("dd", null, c.measures),
          h("dt", null, t("know.when_k")), h("dd", null, c.when),
          c.limit ? h("dt", null, t("know.limit_k")) : null, c.limit ? h("dd", null, c.limit) : null)));
  }

  function render(d) {
    clear(summary);
    const sm = d.summary || {};
    for (const k of Object.keys(SUM_KEY)) if (sm[k]) summary.append(chip(t(SUM_KEY[k], { n: sm[k] }), TONE[k] || ""));
    clear(body);
    const by = {};
    for (const c of d.capabilities) (by[c.area] ||= []).push(c);
    for (const a of d.areas) {
      if (!by[a.id]) continue;
      body.append(h("section", { class: "card" }, h("header", null, h("h2", null, a.title)), h("div", { class: "col" }, ...by[a.id].map(card))));
    }
    const src = Object.entries(d.sources || {}).filter(([, v]) => v.at);
    if (src.length) {
      const last = src.map(([, v]) => v.at).sort().at(-1);
      body.append(h("p", { class: "small muted" }, t("know.last_probe", { when: fmtDate(last) })));
    }
  }

  async function load() {
    try { render(await get("/api/capabilities")); }
    catch (e) { clear(body); body.append(h("p", { class: "note bad" }, errText(e))); }
  }

  root.append(
    h("section", { class: "card" },
      h("header", null, h("h1", null, t("know.title"))),
      h("p", null, t("know.intro")), note, summary, h("div", { class: "row" }, probeBtn), probeJob),
    body);
  load();
  return { unmount() { for (const f of cleanup) try { f(); } catch (e) { console.error(e); } } };
}
