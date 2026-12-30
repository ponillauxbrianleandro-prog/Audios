// Las palabras de un pedido: qué se aplicó, qué se entendió sin aplicar y qué no está en el diccionario (se busca sola y, si no aparece, se puede enseñar).
import { errText, post } from "./api.js";
import { h, promptDialog, toast } from "./dom.js";
import { lang, t } from "./i18n.js";

const asked = new Map();                       // palabra → promesa: una misma palabra no se busca dos veces por sesión
const WHY = { sin_red: "words.offline", limite: "words.limit", no_figura: "words.not_found" };

function lookup(words) {
  const nuevas = words.filter((w) => !asked.has(w)).slice(0, 8);
  if (nuevas.length) {
    const p = post("/api/words/learn", { words: nuevas, lang: lang() }).then((r) => new Map(r.resultados.map((x) => [x.palabra, x])));
    for (const w of nuevas) asked.set(w, p.then((m) => m.get(w)));
    p.catch(() => nuevas.forEach((w) => asked.delete(w)));
  }
  return Promise.all(words.map((w) => asked.get(w)).filter(Boolean));
}

function learnedLine(x) {
  return h("p", { class: "small muted" }, t("words.learned", { word: x.palabra, meaning: x.glosa }));
}

function missingLine(x) {
  const box = h("p", { class: "note warn" }, t(WHY[x.motivo] || "words.not_found", { word: x.palabra }), " ");
  box.append(h("button", { type: "button", class: "btn small", onClick: async () => {
    const meaning = await promptDialog({ title: t("words.teach", { word: x.palabra }), label: t("words.teach_prompt", { word: x.palabra }), maxlength: 300 });
    if (!meaning) return;
    try {
      await post("/api/words/correct", { word: x.palabra, meaning, lang: lang() });
      asked.delete(x.palabra);
      box.replaceWith(learnedLine({ palabra: x.palabra, glosa: meaning }));
    } catch (e) { toast(errText(e), "bad"); }
  } }, t("words.teach", { word: x.palabra })));
  return box;
}

/** Nodo con el informe de palabras de una respuesta de análisis (`entendidas`, `equivalencias`, `unparsed`). */
export function wordsReport(r) {
  const box = h("div", { class: "col" });
  if (r.equivalencias?.length) box.append(h("p", { class: "small muted" }, t("words.equiv", { words: r.equivalencias.map(([a, b]) => `${a} → ${b}`).join(", ") })));
  const known = (r.entendidas || []).filter((e) => e.glosa).map((e) => e.palabra);
  if (known.length) box.append(h("p", { class: "small muted", title: (r.entendidas || []).map((e) => `${e.palabra}: ${e.glosa}`).join("\n") }, t("words.known", { words: known.join(", ") })));
  const unknown = (r.unparsed || []).slice(0, 8);
  if (unknown.length) {
    const wait = h("p", { class: "small muted", "aria-live": "polite" }, t("words.searching", { words: unknown.join(", ") }));
    box.append(wait);
    lookup(unknown).then((res) => wait.replaceWith(h("div", { class: "col" }, ...res.filter(Boolean).map((x) => (x.encontrada ? learnedLine(x) : missingLine(x))))))
      .catch((e) => wait.replaceWith(h("p", { class: "note warn" }, errText(e))));
  }
  return box;
}
