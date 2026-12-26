// Elegir imágenes y subirlas. En la app de Android se usa la galería del teléfono y la app las sube ella misma (sin pasarlas por la página: así no se
// pierden las fotos HEIC ni las muy grandes, que se convierten antes); en la computadora, el selector del navegador, arrastrar o pegar. Siempre de a una y en orden.
import { api, enc, errText } from "./api.js";

const droid = () => (window.KernelAndroid && typeof window.KernelAndroid.pickImages === "function" ? window.KernelAndroid : null);
const waiting = new Map();

// La app de Android avisa acá el avance y el final de la subida (lo llama con evaluateJavascript).
window.__kernelUpload = (id, event) => {
  const waiter = waiting.get(id);
  if (waiter) waiter(event);
  else if (event.state === "done") window.dispatchEvent(new CustomEvent("kernel-uploaded"));      // la pantalla se recargó mientras subía: que se actualice
};

export const nativePicker = () => !!droid();
export const isImage = (f) => (f.type || "").startsWith("image/") || /\.(png|jpe?g|webp|gif|bmp)$/i.test(f.name || "");

/** Abre la galería y sube lo elegido a `path` (una ruta de la API de Kernel). -> {added, dup, errors, cancelled} */
export function pickNative(path, onProgress) {
  const id = "u" + Date.now().toString(36) + Math.floor(Math.random() * 1e6).toString(36);
  return new Promise((resolve) => {
    waiting.set(id, (event) => {
      if (event.state === "progress") { onProgress?.(event); return; }
      waiting.delete(id);
      resolve({ added: event.added || 0, dup: event.dup || 0, errors: event.errors || [], cancelled: event.state === "cancel" });
    });
    droid().pickImages(path, id);
  });
}

/** Sube archivos (del selector del navegador, arrastrados o pegados), de a uno y en orden. -> {added, dup, errors} */
export async function uploadFiles(path, files, headers = {}, onProgress) {
  const out = { added: 0, dup: 0, errors: [] };
  for (let i = 0; i < files.length; i++) {
    const f = files[i];
    onProgress?.({ done: i, total: files.length, name: f.name });
    try {
      const r = await api("POST", path, { body: f, headers: { "X-Filename": enc(f.name || "imagen"), "Content-Type": f.type || "application/octet-stream", ...headers } });
      if (r.new) out.added += (r.added ?? 1); else out.dup++;                 // un video aporta varios cuadros de una vez
    } catch (e) {
      out.errors.push(`${f.name}: ${errText(e)}`);
    }
  }
  return out;
}
