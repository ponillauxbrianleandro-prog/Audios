// Actualizar Kernel. En la app de Android: busca, baja e instala el APK (lo hace el lado Java, que avisa con window.__kernelUpdate). En la PC: avisa si hay algo nuevo y lleva a
// la página de descargas. El estado vive acá (no en la pantalla) para que una descarga siga a la vista si salís de Ajustes y volvés.
import { bus, errText, get, post } from "./api.js";
import { bar, chip, clear, confirmDialog, fmtBytes, fmtDate, h, icon, safeUrl } from "./dom.js";
import { t } from "./i18n.js";

let state = { state: "idle" };

window.__kernelUpdate = (ev) => {
  state = ev && typeof ev === "object" && typeof ev.state === "string" ? ev : { state: "error", message: "?" };
  bus.emit("update", state);
};

/** Tarjeta de actualización. `droid` es el puente de la app de Android (o null en la PC). */
export function updateCard(droid) {
  const body = h("div", { class: "col", id: "set-update-body", "aria-live": "polite" });
  const card = h("section", { class: "card", id: "set-update" },
    h("header", null, h("h2", null, t("upd.title"))),
    h("p", { class: "hint" }, t(droid ? "upd.android_hint" : "upd.pc_hint")),
    body);

  const button = (id, label, fn, cls = "btn") => h("button", { class: cls, type: "button", id, onClick: fn }, label);

  async function install() {
    let info = {};
    try { info = JSON.parse(droid.info()); } catch { /* sin datos: se actualiza igual */ }
    if (info.busy && !(await confirmDialog({ title: t("upd.busy_title"), body: t("upd.busy_body"), confirm: t("upd.busy_confirm"), danger: true }))) return;
    droid.installUpdate();
  }

  function renderAndroid() {
    const check = () => { window.__kernelUpdate({ state: "checking" }); droid.checkUpdate(); };
    const s = state;
    const nodes = [];
    if (s.state === "checking") nodes.push(h("p", null, t("upd.checking")), bar(0, { indeterminate: true, label: t("upd.checking") }));
    else if (s.state === "downloading") {
      const frac = s.total ? s.done / s.total : 0;
      nodes.push(h("p", null, t("upd.downloading", { p: `${Math.round(frac * 100)} %` })), bar(frac, { label: t("upd.title") }));
    } else if (s.state === "installing") nodes.push(h("p", { class: "note" }, t("upd.installing")), button("set-update-install", t("upd.retry"), install));
    else if (s.state === "available") nodes.push(h("p", { class: "note" }, t("upd.available", { v: s.version, size: fmtBytes(s.size) })), button("set-update-install", t("upd.install"), install, "btn primary"));
    else if (s.state === "permission") nodes.push(h("p", { class: "note warn" }, t("upd.permission")), button("set-update-install", t("upd.install"), install, "btn primary"));
    else {
      if (s.state === "current") nodes.push(chip(t("upd.current"), "ok"));
      if (s.state === "error") nodes.push(h("p", { class: "note bad" }, t("upd.failed", { m: s.message })));
      nodes.push(button("set-update-check", t(s.state === "idle" ? "upd.check" : "upd.retry"), check));
    }
    return nodes;
  }

  function renderPc() {
    const s = state;
    const cur = s.current || {};
    const nodes = [];
    if (s.current) nodes.push(h("p", { class: "hint" }, t("upd.yours", { v: cur.version + (cur.commit ? ` (${cur.commit.slice(0, 7)})` : "") })));
    const page = safeUrl(s.page);
    const link = () => (page ? h("a", { class: "btn", href: page, target: "_blank", rel: "noopener noreferrer", id: "set-update-page" }, icon("download", "sm"), t("upd.open_page")) : null);
    if (s.state === "checking") nodes.push(bar(0, { indeterminate: true, label: t("upd.checking") }));
    else if (s.state === "available") nodes.push(h("p", { class: "note" }, t("upd.available_pc", { v: s.latest.version, date: fmtDate(s.latest.date) })), link());
    else if (s.state === "unknown") nodes.push(h("p", { class: "note" }, t("upd.published", { v: s.latest.version, date: fmtDate(s.latest.date) })), h("p", { class: "hint" }, t("upd.from_source")), link());
    else {
      if (s.state === "current") nodes.push(chip(t("upd.current"), "ok"));
      if (s.state === "error") nodes.push(h("p", { class: "note bad" }, t("upd.failed", { m: s.message })));
      nodes.push(button("set-update-check", t(s.state === "idle" ? "upd.check" : "upd.retry"), async () => {
        state = { state: "checking", current: s.current };
        bus.emit("update", state);
        try {
          const r = await post("/api/update/check");
          state = { state: r.available === true ? "available" : r.available === false ? "current" : "unknown", current: r.current, latest: r.latest, page: r.page };
        } catch (e) {
          state = { state: "error", message: errText(e), current: s.current };
        }
        bus.emit("update", state);
      }));
    }
    return nodes;
  }

  function render() {
    clear(body).append(...(droid ? renderAndroid() : renderPc()).filter(Boolean));
  }

  const off = bus.on("update", render);
  render();
  if (!droid && !state.current) {
    get("/api/update").then((current) => { state = { ...state, current }; render(); }).catch(() => {});
  }
  return { card, unmount: off };
}
