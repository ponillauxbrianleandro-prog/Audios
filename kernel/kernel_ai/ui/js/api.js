// Cliente de la API local + cola de trabajos (SSE con respaldo por consulta periódica).
import { t } from "./i18n.js";

export class ApiError extends Error {
  constructor(status, message, body) {
    super(message);
    this.status = status;
    this.body = body;
  }
}

// ───────────────────────── bus de eventos mínimo
const listeners = new Map();
export const bus = {
  on(name, fn) { (listeners.get(name) || listeners.set(name, new Set()).get(name)).add(fn); return () => listeners.get(name)?.delete(fn); },
  emit(name, data) { for (const fn of [...(listeners.get(name) || [])]) { try { fn(data); } catch (e) { console.error(e); } } },
};

/** Pedido a la API. Los que cambian algo llevan `X-Kernel: 1` (el servidor lo exige). Nunca se manda una ruta de archivo: solo nombres. */
export async function api(method, path, { json, body, headers, raw = false } = {}) {
  const hd = { ...(headers || {}) };
  if (method !== "GET" && method !== "HEAD") hd["X-Kernel"] = "1";
  let data = body;
  if (json !== undefined) { data = JSON.stringify(json); hd["Content-Type"] = "application/json"; }
  let res;
  try {
    res = await fetch(path, { method, headers: hd, body: data, credentials: "same-origin", cache: "no-store" });
  } catch {
    bus.emit("offline");
    throw new ApiError(0, t("err.offline"));
  }
  if (res.status === 401) { bus.emit("unauthorized"); throw new ApiError(401, t("err.unauthorized")); }
  if (raw && res.ok) return res;
  const ct = res.headers.get("content-type") || "";
  const payload = ct.includes("json") ? await res.json().catch(() => ({})) : await res.text();
  if (!res.ok) throw new ApiError(res.status, (payload && payload.error) || (typeof payload === "string" && payload.slice(0, 200)) || res.statusText, payload);
  return payload;
}
export const get = (p) => api("GET", p);
export const post = (p, json) => api("POST", p, { json: json ?? {} });
export const put = (p, json) => api("PUT", p, { json });
export const patch = (p, json) => api("PATCH", p, { json });
export const del = (p) => api("DELETE", p);
export const enc = encodeURIComponent;

/** Sube UNA imagen (cuerpo crudo + cabeceras con valores codificados). Se llama de a una para que el número siga el orden de llegada. */
export function uploadImage(dataset, file, meta = {}) {
  const hd = { "X-Filename": enc(file.name || "imagen"), "Content-Type": file.type || "application/octet-stream" };
  if (meta.license) hd["X-License"] = enc(meta.license);
  if (meta.origin) hd["X-Origin"] = enc(meta.origin);
  if (meta.note) hd["X-Note"] = enc(meta.note);
  if (meta.tags?.length) hd["X-Tags"] = enc(meta.tags.join(","));
  return api("POST", `/api/datasets/${enc(dataset)}/items`, { body: file, headers: hd });
}

// ───────────────────────── trabajos
const TERMINAL = new Set(["done", "failed", "cancelled", "interrupted"]);
export const isTerminal = (j) => TERMINAL.has(j.status);
export const jobs = {
  map: new Map(),
  mine: new Set(),            // los que lanzó esta pestaña (se avisa al terminar)
  waiters: new Map(),
  list() { return [...this.map.values()].sort((a, b) => (b.created || 0) - (a.created || 0)); },
  running() { return this.list().filter((j) => j.status === "running" || j.status === "queued"); },
};

/** `quiet`: la foto inicial de la lista (al abrir la página) no avisa de lo que ya había terminado antes; solo se avisa de lo que termina con la página abierta. */
function ingest(job, quiet = false) {
  if (!job || !job.id) return;
  const prev = jobs.map.get(job.id);
  const merged = { ...(prev || {}), ...job };
  jobs.map.set(job.id, merged);
  if (!prev || prev.status !== merged.status || prev.progress !== merged.progress || prev.message !== merged.message) bus.emit("jobs", merged);
  if (isTerminal(merged) && (!prev || !isTerminal(prev))) {
    if (!quiet) bus.emit("job-finished", merged);
    const w = jobs.waiters.get(merged.id);
    if (w) { jobs.waiters.delete(merged.id); w.forEach((fn) => fn(merged)); }
  }
}

/** Lanza un trabajo y devuelve la ficha enseguida; `finished(job.id)` espera el final. */
export async function submitJob(kind, params, title = "") {
  const job = await post("/api/jobs", { kind, params, title });
  jobs.mine.add(job.id);
  ingest(job);
  return job;
}
export function finished(id) {
  const cur = jobs.map.get(id);
  if (cur && isTerminal(cur)) return Promise.resolve(cur);
  return new Promise((res) => (jobs.waiters.get(id) || jobs.waiters.set(id, []).get(id)).push(res));
}
export async function cancelJob(id) { ingest(await post(`/api/jobs/${enc(id)}/cancel`)); }

let es = null;
let timer = 0;
export function startJobs() {
  if (es) return;
  let first = true;
  const poll = async () => {
    try {
      const { jobs: list } = await get("/api/jobs?limit=40");
      for (const j of list) ingest(j, first);
      first = false;
    } catch { /* sin conexión: el aviso lo da el resto de la interfaz */ }
  };
  const connect = () => {
    es = new EventSource("/api/events");
    es.addEventListener("job", (e) => { try { ingest(JSON.parse(e.data)); } catch { /* ignora un evento roto */ } });
  };
  connect();
  poll();
  // Respaldo: los trabajos que lanzan otros procesos (Claude por MCP, la consola) no llegan por SSE; se consultan.
  const tick = () => { if (!document.hidden) poll(); timer = setTimeout(tick, jobs.running().length ? 1500 : 5000); };
  timer = setTimeout(tick, 2500);
}
export function stopJobs() { es?.close(); es = null; clearTimeout(timer); }

/** Mensaje claro para el usuario a partir de lo que falló. */
export const errText = (e) => (e instanceof ApiError ? e.message : String(e?.message || e));
