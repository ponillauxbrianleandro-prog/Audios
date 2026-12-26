// Kernel — service worker mínimo. Deja la app instalable (PC y Android) y, si el servidor local no responde, muestra la última interfaz conocida.
// NUNCA toca /api: los datos y los trabajos siempre salen del servidor, en vivo.
const CACHE = "kernel-ui-v3";
const SHARE = "kernel-share";          // imágenes compartidas desde el sistema, esperando a que la app las agregue (la app las borra al tomarlas)
const SHELL = (p) => p === "/" || p.startsWith("/ui/") || p === "/manifest.webmanifest";

self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => {
  e.waitUntil((async () => {
    for (const k of await caches.keys()) if (k !== CACHE && k !== SHARE) await caches.delete(k);
    await self.clients.claim();
  })());
});

/**
 * «Compartir → Kernel» (Android, con la app instalada): el sistema manda un POST /share con las imágenes y/o el enlace compartidos. Acá se guardan las imágenes en la caché
 * y se abre la app con `?share_files=N&share_links=…`; la app las agrega a las referencias por el mismo camino que arrastrar archivos (numeración, duplicados y avisos incluidos).
 * El POST no sale nunca al servidor (que lo rechazaría: no trae la cabecera X-Kernel), así que acá no se toca ningún dato.
 */
async function recibirCompartido(req) {
  let n = 0, links = "";
  try {
    const form = await req.formData();
    const cache = await caches.open(SHARE);
    for (const k of await cache.keys()) await cache.delete(k);             // restos de un compartir anterior que no llegó a la app
    for (const f of form.getAll("image")) {
      if (!(f instanceof File) || !(f.type || "").startsWith("image/") || f.size > 60 * 1024 * 1024) continue;
      await cache.put(new Request(`/share-file/${n}`), new Response(f, { headers: { "Content-Type": f.type, "X-Name": encodeURIComponent((f.name || "imagen-compartida").slice(0, 120)) } }));
      n++;
    }
    const texto = ["url", "text", "title"].map((k) => form.get(k)).filter((x) => typeof x === "string").join(" ");
    links = [...new Set(texto.match(/https?:\/\/[^\s<>"']+/g) || [])].slice(0, 20).join(" ");
  } catch { /* se abre la app igual, sin nada para agregar */ }
  const q = new URLSearchParams();
  if (n) q.set("share_files", String(n));
  if (links) q.set("share_links", links);
  return Response.redirect(new URL(`/${q.toString() ? "?" + q : ""}#/produce`, self.location.origin).href, 303);
}

// Primero la red (es localhost: no hay demora y nunca se ve una interfaz vieja mezclada con una nueva); la copia guardada solo sirve si no hay servidor.
self.addEventListener("fetch", (e) => {
  const req = e.request;
  const url = new URL(req.url);
  if (req.method === "POST" && url.origin === self.location.origin && url.pathname === "/share") { e.respondWith(recibirCompartido(req)); return; }
  if (req.method !== "GET") return;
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
