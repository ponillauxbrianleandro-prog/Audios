// Estado compartido de la interfaz y carga de datos. Lo que la persona eligió se recuerda en este navegador (localStorage); los datos viven en el servidor.
import { bus, get, enc } from "./api.js";

const KEY = "kernel.ui.";
export const mem = {
  get(k, d = null) { try { const v = localStorage.getItem(KEY + k); return v == null ? d : JSON.parse(v); } catch { return d; } },
  set(k, v) { try { localStorage.setItem(KEY + k, JSON.stringify(v)); } catch { /* modo privado: no se recuerda */ } },
};

/** Tema elegido (auto sigue al sistema). El CSS lo lee del atributo data-theme de <html>. */
export function applyTheme(theme) {
  document.documentElement.dataset.theme = ["light", "dark", "auto"].includes(theme) ? theme : "auto";
}

export const S = {
  status: null,
  settings: null,
  doctor: null,
  datasets: [],
  dataset: mem.get("dataset", "default"),
  items: [],
  capsules: [],
  capsuleId: mem.get("capsule", null),
  projects: [],
  projectId: mem.get("project", null),
};

export async function loadStatus() { S.status = await get("/api/status"); bus.emit("status"); return S.status; }
export async function loadSettings() { S.settings = await get("/api/settings"); bus.emit("settings"); return S.settings; }
export async function loadDoctor() { S.doctor = await get("/api/doctor"); return S.doctor; }

export async function loadDatasets() {
  const { datasets } = await get("/api/datasets");
  S.datasets = datasets.length ? datasets : [{ name: "default", count: 0 }];
  if (!S.datasets.some((d) => d.name === S.dataset)) S.dataset = S.datasets[0].name;
  bus.emit("datasets");
  return S.datasets;
}
export function setDataset(name) { S.dataset = name; mem.set("dataset", name); }
// los «conjuntos» de referencias solo se muestran si la persona tiene más de uno (con uno solo, confundían)
export const hasNamedSets = () => S.dataset !== "default" || S.datasets.some((d) => d.name !== "default");

export async function loadItems() {
  const { items } = await get(`/api/datasets/${enc(S.dataset)}/items`);
  S.items = items;
  bus.emit("items");
  return items;
}

export async function loadCapsules() {
  const { capsules } = await get("/api/capsules");
  S.capsules = capsules.sort((a, b) => String(b.created).localeCompare(String(a.created)));
  if (S.capsuleId && !S.capsules.some((c) => c.id === S.capsuleId)) S.capsuleId = null;
  if (!S.capsuleId && S.capsules.length) setCapsule(S.capsules[0].id);
  bus.emit("capsules");
  return S.capsules;
}
export function setCapsule(id) { S.capsuleId = id; mem.set("capsule", id); bus.emit("capsule"); }
export const capsule = (id = S.capsuleId) => S.capsules.find((c) => c.id === id) || null;

export async function loadProjects() {
  const { projects } = await get("/api/projects");
  S.projects = projects;
  if (S.projectId && !projects.some((p) => p.id === S.projectId)) S.projectId = null;
  bus.emit("projects");
  return projects;
}
export function setProject(id) { S.projectId = id; mem.set("project", id); bus.emit("project"); }

export async function refreshAll() {
  await Promise.all([loadSettings(), loadStatus(), loadDatasets(), loadCapsules(), loadProjects()]);
  await loadItems();
}
