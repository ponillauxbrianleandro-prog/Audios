// Kernel — service worker mínimo. Deja la app instalable (PC y Android) y, si el servidor local no responde, muestra la última interfaz conocida.
// NUNCA toca /api: los datos y los trabajos siempre salen del servidor, en vivo.
const CACHE = "kernel-ui-v1";
const SHELL = (p) => p === "/" || p.startsWith("/ui/") || p === "/manifest.webmanifest";

self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => {
  e.waitUntil((async () => {
    for (const k of await caches.keys()) if (k !== CACHE) await caches.delete(k);
    await self.clients.claim();
  })());
});

// Primero la red (es localhost: no hay demora y nunca se ve una interfaz vieja mezclada con una nueva); la copia guardada solo sirve si no hay servidor.
self.addEventListener("fetch", (e) => {
  const req = e.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin || url.pathname.startsWith("/api/") || !SHELL(url.pathname)) return;
  e.respondWith((async () => {
    try {
      const res = await fetch(req);
      if (res.ok) { const copy = res.clone(); e.waitUntil(caches.open(CACHE).then((c) => c.put(url.pathname === "/" ? new Request("/") : req, copy))); }
      return res;
    } catch {
      const hit = await caches.match(url.pathname === "/" ? new Request("/") : req, { ignoreSearch: true });
      return hit || Response.error();
    }
  })());
});
