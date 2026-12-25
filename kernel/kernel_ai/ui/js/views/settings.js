// Ajustes: idioma, tema, límite de subida, red local (con clave), segundo plano, conexión con Claude por MCP, diagnóstico y cierre.
// Dentro de la app de Android (WebView con el puente `window.KernelAndroid`) la red local, el segundo plano y MCP no aplican: en su lugar hay una tarjeta propia (respaldo, registro, batería).
import { bus, errText, get, post, put } from "../api.js";
import { chip, clear, confirmDialog, copyText, fmtBytes, h, icon, toast } from "../dom.js";
import { lang, setLang, t } from "../i18n.js";
import { S, applyTheme, loadDoctor, loadSettings, loadStatus } from "../store.js";
import { updateCard } from "../update.js";

const MODULES = ["numpy", "PIL", "scipy", "cv2", "skimage", "torch", "trimesh", "starlette", "uvicorn"];
const CAPS = [["pintar", "set.cap_paint"], ["aprender_estilo", "set.cap_learn"], ["entrenar_redes", "set.cap_train"], ["investigacion_en_linea", "set.cap_research"],
  ["juego_roblox", "set.cap_roblox"], ["verificar_roblox", "set.cap_roblox_verify"], ["proyecto_godot", "set.cap_godot"], ["verificar_godot", "set.cap_godot_verify"]];

/** Un comando para copiar: bloque de texto + botón. */
function cmd(text, label) {
  const pre = h("pre", { class: "cmd", tabindex: "0", "aria-label": label || false }, text);
  return h("div", { class: "copyrow" }, pre, h("button", { class: "btn sm", type: "button", onClick: async () => { toast((await copyText(text)) ? t("common.copied") : t("common.copy_failed")); } }, icon("copy", "sm"), t("common.copy")));
}

export function mount(root) {
  const cleanup = [];
  const droid = window.KernelAndroid || null;          // solo existe dentro de la app de Android

  function seg(options, current, onPick, label) {
    const box = h("div", { class: "seg", role: "group", "aria-label": label });
    for (const [value, text] of options) {
      box.append(h("button", { type: "button", "aria-pressed": String(value === current), onClick: () => onPick(value) }, text));
    }
    return box;
  }

  async function change(patch) {
    try {
      S.settings = await put("/api/settings", patch);
      bus.emit("settings");
      return true;
    } catch (e) { toast(errText(e), "bad"); return false; }
  }

  // ───────────────────────── general
  const general = h("section", { class: "card" });
  function renderGeneral() {
    clear(general);
    const s = S.settings || {};
    const upload = h("input", { type: "number", id: "set-upload", min: 1, max: 200, value: s.max_upload_mb ?? 25, inputmode: "numeric" });
    upload.addEventListener("change", async () => {
      const v = Math.round(Number(upload.value));
      if (await change({ max_upload_mb: v })) toast(t("set.saved"), "ok"); else upload.value = S.settings?.max_upload_mb ?? 25;
    });
    general.append(
      h("header", null, h("h2", null, t("set.general"))),
      h("div", { class: "grid-2" },
        h("div", { class: "field" }, h("span", { id: "lbl-lang", style: { fontWeight: 600, fontSize: ".92rem" } }, t("set.language")),
          seg([["es", "Español"], ["en", "English"]], lang(), async (v) => { if (await change({ lang: v })) setLang(v); }, t("set.language"))),
        h("div", { class: "field" }, h("span", { style: { fontWeight: 600, fontSize: ".92rem" } }, t("set.theme")),
          seg([["auto", t("set.theme_auto")], ["light", t("set.theme_light")], ["dark", t("set.theme_dark")]], s.theme || "auto", async (v) => { if (await change({ theme: v })) { applyTheme(v); renderGeneral(); } }, t("set.theme")))),
      h("label", { class: "field", for: "set-upload", style: { maxWidth: "16em", marginTop: "14px" } }, t("set.upload_limit"), upload, h("span", { class: "hint" }, t("set.upload_hint"))));
  }

  // ───────────────────────── red local
  const net = h("section", { class: "card" });
  let tokenShown = false;
  let tokenValue = "";
  async function renderNet() {
    clear(net);
    const s = S.settings || {};
    const st = S.status || {};
    const pending = st.lan_active != null && !!s.lan !== !!st.lan_active;
    const lanCb = h("input", { type: "checkbox", id: "set-lan", checked: !!s.lan });
    lanCb.addEventListener("change", async () => { await change({ lan: lanCb.checked }); await loadStatus().catch(() => {}); renderNet(); });
    const body = [h("header", null, h("h2", null, t("set.network"))),
      h("p", { class: "hint" }, t("set.network_hint")),
      h("label", { class: "check", for: "set-lan" }, lanCb, h("span", null, t("set.lan"), h("span", { class: "hint", style: { display: "block" } }, t("set.lan_hint")))),
      pending ? h("p", { class: "note warn" }, t(s.lan ? "set.lan_pending_on" : "set.lan_pending_off")) : null,
      st.lan_active ? chip(t("set.lan_active"), "ok") : chip(t("set.lan_off"))];
    if (st.lan_active || s.lan) {
      const tokenBox = h("div", { class: "col" });
      const showBtn = h("button", { class: "btn sm", type: "button", onClick: async () => {
        if (tokenShown) { tokenShown = false; renderNet(); return; }
        try { tokenValue = (await get("/api/token")).token; tokenShown = true; renderNet(); } catch (e) { toast(errText(e), "bad"); }
      } }, tokenShown ? t("set.token_hide") : t("set.token_show"));
      tokenBox.append(h("div", { class: "row" }, h("strong", null, t("set.token")), showBtn));
      if (tokenShown) tokenBox.append(h("div", { class: "copyrow" }, h("pre", { class: "cmd", id: "set-token", tabindex: "0" }, tokenValue),
        h("button", { class: "btn sm", type: "button", onClick: async () => { toast((await copyText(tokenValue)) ? t("common.copied") : t("common.copy_failed")); } }, icon("copy", "sm"), t("common.copy"))));
      tokenBox.append(h("p", { class: "hint" }, t("set.token_hint")));
      body.push(tokenBox);
    }
    net.append(...body.filter(Boolean));
  }

  // ───────────────────────── segundo plano y Claude
  const bg = h("section", { class: "card" },
    h("header", null, h("h2", null, t("set.background"))),
    h("p", { class: "hint" }, t("set.background_hint")),
    h("h3", { class: "small" }, t("set.bg_daemon")), cmd("kernel serve --daemon", t("set.bg_daemon")),
    h("h3", { class: "small", style: { marginTop: "12px" } }, t("set.bg_service")), cmd("kernel service print --target linux", t("set.bg_service")),
    h("p", { class: "hint", style: { marginTop: "6px" } }, t("set.bg_service_hint")),
    h("h3", { class: "small" }, t("set.bg_stop")), cmd("kernel stop", t("set.bg_stop")));
  const mcp = h("section", { class: "card" },
    h("header", null, h("h2", null, t("set.mcp"))),
    h("p", { class: "hint" }, t("set.mcp_hint")),
    h("h3", { class: "small" }, t("set.mcp_cmd")), cmd("claude mcp add kernel -- kernel mcp", t("set.mcp_cmd")),
    h("h3", { class: "small", style: { marginTop: "12px" } }, t("set.mcp_json")), cmd('{\n  "mcpServers": {\n    "kernel": { "command": "kernel", "args": ["mcp"] }\n  }\n}', t("set.mcp_json")),
    h("p", { class: "hint", style: { marginTop: "6px" } }, t("set.mcp_safe")));

  // ───────────────────────── esta app (Android)
  const android = h("section", { class: "card", id: "set-android" });
  function renderAndroid() {
    clear(android);
    if (!droid) return;
    let info = {};
    try { info = JSON.parse(droid.info()); } catch { /* sin datos del puente: se muestra lo que haya */ }
    const action = (id, label, hint, fn) => h("div", { class: "col", style: { marginTop: "12px" } },
      h("button", { class: "btn", type: "button", id, onClick: () => { try { fn(); } catch (e) { toast(errText(e), "bad"); } } }, label),
      h("p", { class: "hint" }, hint));
    android.append(...[
      h("header", null, h("h2", null, t("set.android"))),
      h("p", { class: "hint" }, t("set.android_hint")),
      h("p", { class: "hint", id: "set-android-version" }, t("set.android_version", { v: info.version || "—", k: info.kernel || "—", py: String(info.python || "—").split(" ")[0] })),
      info.pageSize > 4096 ? h("p", { class: "note warn" }, t("set.android_pagesize", { n: info.pageSize })) : null,
      action("set-android-backup", t("set.android_backup"), t("set.android_backup_hint"), () => droid.backup()),
      action("set-android-restore", t("set.android_restore"), t("set.android_restore_hint"), () => droid.restore()),
      action("set-android-report", t("set.android_report"), t("set.android_report_hint"), () => droid.shareReport()),
      action("set-android-log", t("set.android_log"), t("set.android_log_hint"), () => droid.shareLog()),
      h("h3", { class: "small", style: { marginTop: "12px" } }, t("set.android_battery")),
      h("p", { class: "hint" }, t("set.android_battery_hint"))].filter(Boolean));
  }

  // ───────────────────────── diagnóstico
  const diag = h("section", { class: "card" });
  function renderDiag() {
    clear(diag);
    diag.append(h("header", null, h("h2", null, t("set.diag"))), h("p", null, h("a", { class: "btn sm", id: "open-know-set", href: "#/know" }, icon("info", "sm"), t("know.open"))));
    const d = S.doctor;
    if (!d) { diag.append(h("p", { class: "hint" }, t("set.diag_loading"))); return; }
    const hw = d.hardware || {};
    const cpu = hw.cpu || {};
    const mem = hw.memory || {};
    const gpu = hw.gpu || {};
    const on = (ok, text) => h("li", null, icon(ok ? "check" : "x", "sm"), h("span", { class: ok ? "ok" : "off" }, text), h("span", { class: "sr-only" }, ok ? t("set.available") : t("set.missing")));
    diag.append(
      h("dl", { class: "kv" },
        h("dt", null, t("set.d_version")), h("dd", null, `Kernel ${d.kernel} · ${t("set.d_data")} v${d.workspace?.schema_version ?? "—"}`),
        h("dt", null, t("set.d_system")), h("dd", null, `${d.platform || "—"} · Python ${d.python}`),
        h("dt", null, t("set.d_cpu")), h("dd", null, `${cpu.logical_cores ?? "—"} ${t("set.d_cores")} · ${mem.total_gb ?? "—"} GB RAM`),
        h("dt", null, t("set.d_gpu")), h("dd", null, gpu.torch_cuda || gpu.nvidia_smi ? t("set.d_gpu_yes") : t("set.d_gpu_no")),
        h("dt", null, t("set.d_tier")), h("dd", null, t("tier." + (hw.tier || "inference"))),
        h("dt", null, t("set.d_home")), h("dd", null, h("code", null, d.workspace?.home || "—")),
        h("dt", null, t("set.d_disk")), h("dd", null, d.workspace?.disk_free_gb != null ? `${d.workspace.disk_free_gb} GB` : "—")),
      h("h3", { class: "small", style: { marginTop: "14px" } }, t("set.d_caps")),
      h("ul", { class: "tools" }, ...CAPS.map(([k, key]) => on(!!d.capabilities?.[k], t(key)))),
      h("h3", { class: "small", style: { marginTop: "14px" } }, t("set.d_modules")),
      h("ul", { class: "tools" }, ...MODULES.map((m) => on(!!d.modules?.[m], m)), ...Object.entries(d.tools || {}).map(([k, v]) => on(!!v, k)), on(!!d.godot, "godot")),
      h("p", { class: "hint", style: { marginTop: "10px" } }, t("set.d_optional")),
      hw.notes?.length ? h("div", { class: "note" }, h("ul", null, ...hw.notes.map((n) => h("li", null, n)))) : null);
  }

  // ───────────────────────── informe para pedir correcciones (PC): arma el zip en la carpeta de datos y lo ofrece para bajar; no sale nada solo
  const reportOut = h("div", { class: "col", id: "set-report-out", role: "status" });
  const reportBtn = h("button", { class: "btn", type: "button", id: "set-report", onClick: async () => {
    reportBtn.disabled = true;
    try {
      const r = await post("/api/report");
      clear(reportOut);
      reportOut.append(h("a", { class: "btn sm", id: "set-report-download", href: r.url, download: r.name }, icon("download", "sm"), `${r.name} · ${fmtBytes(r.bytes)}`),
        h("p", { class: "hint" }, t("set.report_has")), h("ul", { class: "hint" }, ...r.entries.map((e) => h("li", null, e))));
    } catch (e) { toast(errText(e), "bad"); } finally { reportBtn.disabled = false; }
  } }, t("set.report"));

  // ───────────────────────── datos y cierre
  const data = h("section", { class: "card" },
    h("header", null, h("h2", null, t("set.data"))),
    h("p", { class: "hint" }, t("set.data_hint")),
    h("h3", { class: "small" }, t("set.backup")), cmd("kernel backup", t("set.backup")),
    h("h3", { class: "small", style: { marginTop: "12px" } }, t("set.update")), cmd("kernel update --pull", t("set.update")),
    h("p", { class: "hint", style: { marginTop: "6px" } }, t("set.update_hint")),
    h("h3", { class: "small", style: { marginTop: "12px" } }, t("set.report_title")), h("p", { class: "hint" }, t("set.report_hint")), reportBtn, reportOut);
  const quit = h("section", { class: "card danger-zone" },
    h("header", null, h("h2", null, t("set.quit"))),
    h("p", { class: "hint" }, t(droid ? "set.quit_hint_android" : "set.quit_hint")),
    h("button", { class: "btn danger", type: "button", onClick: async () => {
      if (!(await confirmDialog({ title: t("set.quit_title"), body: t(droid ? "set.quit_body_android" : "set.quit_body"), confirm: t("set.quit_do"), danger: true }))) return;
      if (droid) { droid.quit(); return; }              // la app apaga el servidor y se cierra sola
      try { await post("/api/shutdown"); toast(t("set.quit_done"), "ok"); } catch (e) { toast(errText(e), "bad"); }
    } }, icon("power"), t("set.quit_do")));

  const upd = updateCard(droid);
  cleanup.push(upd.unmount);
  root.append(
    h("div", { class: "page-head" }, h("div", null, h("h1", null, t("nav.settings")), h("p", null, t(droid ? "set.lead_android" : "set.lead")))),
    h("div", { class: "stack narrow" }, ...(droid ? [general, upd.card, android, diag, quit] : [general, upd.card, net, bg, mcp, diag, data, quit])));

  renderGeneral();
  if (droid) renderAndroid(); else renderNet();
  renderDiag();
  (async () => {
    try {
      await Promise.all([loadSettings(), loadStatus()]);
      renderGeneral();
      if (!droid) renderNet();
      await loadDoctor();
      renderDiag();
    } catch (e) { toast(errText(e), "bad"); }
  })();
  return { unmount() { cleanup.forEach((f) => f()); } };
}
