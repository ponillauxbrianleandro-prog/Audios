// Panel de referencias numeradas («modo compilación»): se sueltan imágenes y quedan «imagen 1, imagen 2…» por orden de llegada.
import { api, bus, del, enc, errText, patch, post, uploadImage } from "../api.js";
import { add, clear, confirmDialog, dialog, h, icon, promptDialog, toast } from "../dom.js";
import { t } from "../i18n.js";
import { nativePicker, pickNative } from "../pick.js";
import { S, hasNamedSets, loadDatasets, loadItems, setDataset } from "../store.js";

const isImage = (f) => (f.type || "").startsWith("image/") || /\.(png|jpe?g|webp|gif|bmp)$/i.test(f.name || "");
const isWebUrl = (s) => /^https?:\/\/\S+$/i.test(s);
const unEntity = (s) => s.replace(/&amp;/g, "&").replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/&lt;/g, "<").replace(/&gt;/g, ">");

/** Lo que trae un arrastre o un pegado desde OTRA pestaña: direcciones de imagen (text/uri-list, <img src> del HTML, o texto con enlaces) y archivos que vienen como data:. */
export function linksFrom(dt) {
  const urls = [];
  const get = (k) => { try { return dt.getData(k) || ""; } catch { return ""; } };
  for (const line of get("text/uri-list").split(/\r?\n/)) if (line.trim() && !line.startsWith("#")) urls.push(line.trim());
  if (!urls.length) for (const m of get("text/html").matchAll(/<img\b[^>]*?\ssrc\s*=\s*(?:"([^"]+)"|'([^']+)')/gi)) urls.push(unEntity(m[1] || m[2]));
  if (!urls.length) for (const line of get("text/plain").split(/\s+/)) if (isWebUrl(line)) urls.push(line);
  return [...new Set(urls)];
}

/** data:image/png;base64,… → File (sin red; la política de seguridad de la página no deja hacer fetch() de data:). */
function fileFromDataUrl(u, n) {
  const m = /^data:(image\/[a-z0-9.+-]+)(;base64)?,(.*)$/is.exec(u);
  if (!m) return null;
  try {
    const raw = m[2] ? atob(decodeURIComponent(m[3])) : decodeURIComponent(m[3]);
    const bytes = Uint8Array.from(raw, (c) => c.charCodeAt(0));
    return new File([bytes], `imagen-pegada-${n}.${m[1].split("/")[1].replace("jpeg", "jpg").replace(/\+.*/, "")}`, { type: m[1] });
  } catch { return null; }
}

/**
 * mode «insert»: tocar una miniatura la nombra en la descripción (onInsert).  mode «select»: tocar marca/desmarca (selected + onSelection).
 * El detalle (nota, licencia, autor, quitar) está en el botón «⋯» de cada miniatura.
 */
export function refsPanel({ mode = "insert", selected = new Set(), onInsert = null, onSelection = null, license = "propia" } = {}) {
  const pending = [];                 // archivos y enlaces subiéndose, en orden: { file | url, name, state }
  let busy = false;
  const fileInput = h("input", { type: "file", accept: "image/*", multiple: true, class: "sr-only", id: `files-${mode}`, onChange: () => { addFiles([...fileInput.files]); fileInput.value = ""; } });
  const select = h("select", { id: `ds-${mode}`, onChange: async () => { setDataset(select.value); selected.clear(); await loadItems(); onSelection?.(selected); } });
  const grid = h("ul", { class: "thumbs", "aria-label": t("refs.title") });
  const count = h("p", { class: "hint", role: "status" });
  const drop = h("label", { class: "drop", for: fileInput.id },
    icon("upload"), h("strong", null, t("refs.drop")), h("span", { class: "small" }, t("refs.drop_hint")), fileInput);
  for (const ev of ["dragenter", "dragover"]) drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.add("over"); });
  for (const ev of ["dragleave", "drop"]) drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.remove("over"); });
  drop.addEventListener("drop", (e) => {
    const files = [...(e.dataTransfer?.files || [])];
    if (files.length) addFiles(files);
    else if (e.dataTransfer) addLinks(linksFrom(e.dataTransfer));           // arrastrada desde otra pestaña: llega la dirección de la imagen, no el archivo
  });
  drop.addEventListener("click", (e) => {
    if (!nativePicker()) return;
    e.preventDefault();                                   // en la app de Android la galería la abre y sube la app, no la página
    addFromGallery();
  });
  const onPaste = (e) => {
    if (["TEXTAREA", "INPUT"].includes(document.activeElement?.tagName)) return;
    const files = [...(e.clipboardData?.files || [])].filter(isImage);
    if (files.length) { e.preventDefault(); addFiles(files); return; }
    const links = e.clipboardData ? linksFrom(e.clipboardData) : [];
    if (links.length) { e.preventDefault(); addLinks(links); }
  };
  document.addEventListener("paste", onPaste);

  // «Pegá un enlace»: la dirección de una imagen o de la página que la muestra (la imagen principal de la página se busca sola).
  const linkInput = h("input", { type: "text", id: `link-${mode}`, placeholder: t("refs.link_placeholder"), "aria-describedby": `link-hint-${mode}`, inputmode: "url", autocomplete: "off", spellcheck: "false", maxlength: 2048 });
  const linkForm = h("form", { class: "row link-row", onSubmit: (e) => {
    e.preventDefault();
    const urls = linkInput.value.split(/\s+/).filter(Boolean);
    if (!urls.length) return;
    linkInput.value = "";
    addLinks(urls);
  } },
    h("label", { class: "field grow", for: linkInput.id }, t("refs.link_label"), h("span", { class: "hint", id: `link-hint-${mode}` }, t("refs.link_hint")), linkInput),
    h("button", { class: "btn sm", type: "submit" }, icon("link", "sm"), t("refs.link_add")));
  const examples = h("div", { class: "examples" },
    h("button", { class: "btn", type: "button", id: `examples-${mode}`, onClick: addExamples }, icon("image", "sm"), t("refs.examples")),
    h("span", { class: "small muted" }, t("refs.examples_hint")));

  const setRow = h("div", { class: "row", hidden: !hasNamedSets() },
    h("label", { class: "field grow", for: select.id }, t("refs.dataset"), select),
    h("button", { class: "btn sm", type: "button", onClick: newDataset }, icon("plus", "sm"), t("refs.new_dataset")));
  const el = h("div", { class: "col" }, setRow, drop, linkForm, examples, count, grid);

  async function addFromGallery() {
    if (busy) return;
    busy = true;
    try {
      const r = await pickNative(`/api/datasets/${enc(S.dataset)}/items`, (p) => {
        count.textContent = t("char.uploading", { i: Math.min(p.done + 1, p.total), n: p.total });
      });
      if (r.dup) toast(t("char.dup", { n: r.dup }));
      for (const x of r.errors.slice(0, 4)) toast(x, "bad");
    } finally {
      busy = false;
      await loadItems();
      await loadDatasets();
      render();
      flush();
    }
  }

  async function newDataset() {
    const name = await promptDialog({ title: t("refs.new_dataset"), label: t("refs.dataset_name"), confirm: t("common.create"), maxlength: 40 });
    if (!name) return;
    try {
      await post("/api/datasets", { name });
      setDataset(name);
      await loadDatasets();
      selected.clear();
      await loadItems();
      onSelection?.(selected);
    } catch (e) { toast(errText(e), "bad"); }
  }

  async function addFiles(files) {
    const imgs = files.filter(isImage);
    const skipped = files.length - imgs.length;
    if (skipped) toast(t("refs.not_image", { n: skipped }), "bad");
    for (const f of imgs) pending.push({ file: f, name: f.name, state: "wait" });
    render();
    return flush();
  }

  async function addLinks(urls) {
    for (const [i, u] of urls.entries()) {
      if (u.startsWith("data:")) {
        const f = fileFromDataUrl(u, i + 1);
        if (f) pending.push({ file: f, name: f.name, state: "wait" }); else toast(t("refs.not_image", { n: 1 }), "bad");
      } else if (u.startsWith("blob:")) toast(t("refs.link_blob"), "bad");
      else pending.push({ url: u, name: u.replace(/^https?:\/\//i, "").slice(0, 60), state: "wait" });
    }
    render();
    return flush();
  }

  async function flush() {
    if (busy) return;
    busy = true;
    // De a una y en orden: el número de cada imagen es el de su llegada.
    while (pending.some((p) => p.state === "wait")) {
      const p = pending.find((x) => x.state === "wait");
      p.state = "up";
      render();
      try {
        const r = p.file
          ? await uploadImage(S.dataset, p.file, { license, origin: "user" })
          : await post(`/api/datasets/${enc(S.dataset)}/items/url`, { url: p.url, license: license === "propia" ? "sin verificar" : license });
        if (!r.new) toast(t("refs.duplicate", { label: r.item.label }), "");
        p.state = "ok";
      } catch (e) {
        p.state = "err";
        toast(`${p.name}: ${errText(e)}`, "bad");
      }
      await loadItems();
    }
    pending.splice(0, pending.length);
    busy = false;
    await loadDatasets();
    render();
  }

  function thumb(it) {
    const on = mode === "select" && selected.has(it.seq);
    const pic = it.has_pixels
      ? h("img", { class: "pic", src: `/api/datasets/${enc(S.dataset)}/items/${it.seq}/image?side=256`, alt: "", loading: "lazy", width: 256, height: 256 })
      : h("div", { class: "feat" }, icon("layers"), t("refs.features_only"));
    const label = `${it.label}${it.note ? ": " + it.note : ""}`;
    const main = h("button", {
      class: "thumb", type: "button", "aria-label": mode === "insert" ? t("refs.insert_aria", { label }) : label, "aria-pressed": mode === "select" ? String(on) : false, title: label,
      onClick: () => {
        if (mode === "select") { on ? selected.delete(it.seq) : selected.add(it.seq); onSelection?.(selected); render(); }
        else onInsert?.(it);
      },
    }, pic, h("span", { class: "num" }, String(it.seq)), mode === "select" ? h("span", { class: "pick" }, on ? icon("check", "sm") : null) : null, h("span", { class: "cap" }, it.license || "—"));
    const more = h("button", { class: "icon-btn more", type: "button", "aria-label": t("refs.details_aria", { label: it.label }), onClick: () => details(it) }, icon("more"));
    return h("li", { class: "thumb-wrap" }, main, more);
  }

  function render() {
    clear(select);
    for (const d of S.datasets) select.append(h("option", { value: d.name, selected: d.name === S.dataset }, `${d.name} (${d.count})`));
    setRow.hidden = !hasNamedSets();
    clear(grid);
    for (const it of S.items) grid.append(thumb(it));
    for (const p of pending) {
      if (p.state === "ok") continue;
      grid.append(h("li", { class: "thumb-wrap" }, h("div", { class: "thumb uploading" }, h("div", { class: "feat" }, icon("upload"), p.state === "err" ? t("common.error") : t(p.url ? "refs.downloading" : "refs.uploading")), h("span", { class: "cap" }, p.name))));
    }
    const n = S.items.length;
    count.textContent = n ? t(mode === "select" ? "refs.count_select" : "refs.count", { n, sel: selected.size }) : t("refs.empty");
    drop.classList.toggle("compact", n > 0);
    examples.hidden = n > 0 || pending.length > 0;                               // las imágenes de ejemplo se ofrecen solo con el conjunto vacío
  }

  async function addExamples() {
    try {
      const r = await post(`/api/datasets/${enc(S.dataset)}/examples`, {});
      toast(r.added ? t("refs.examples_added", { n: r.added }) : t("refs.examples_already"), "");
      await loadItems();
      await loadDatasets();
      onSelection?.(selected);
      render();
    } catch (e) { toast(errText(e), "bad"); }
  }

  async function details(it) {
    const f = {
      note: h("input", { type: "text", value: it.note || "", maxlength: 200 }),
      license: h("input", { type: "text", value: it.license || "", maxlength: 80 }),
      author: h("input", { type: "text", value: it.author || "", maxlength: 120 }),
      url: h("input", { type: "text", value: it.url || "", maxlength: 300, inputmode: "url" }),
    };
    const body = h("div", { class: "col" },
      it.has_pixels ? h("div", { class: "preview" }, h("img", { src: `/api/datasets/${enc(S.dataset)}/items/${it.seq}/image?side=640`, alt: it.label, width: 640, height: 640 })) : h("p", { class: "note" }, t("refs.features_only_long")),
      h("p", { class: "small muted" }, `${it.label} · ${it.width}×${it.height} · ${it.origin || "—"}`),
      h("label", { class: "field" }, t("refs.note"), f.note),
      h("div", { class: "grid-2" }, h("label", { class: "field" }, t("refs.license"), f.license), h("label", { class: "field" }, t("refs.author"), f.author)),
      h("label", { class: "field" }, t("refs.source_url"), f.url),
      h("p", { class: "hint" }, t("refs.license_hint")));
    const res = await dialog({
      title: it.label, body,
      actions: [
        { label: t("refs.remove"), kind: "danger", value: "remove" },
        mode === "insert" && onInsert ? { label: t("refs.use_in_brief"), value: "insert" } : null,
        { label: t("common.save"), kind: "primary", value: "save" },
      ].filter(Boolean),
    });
    if (res === "save" || res === "insert") {
      try {
        await patch(`/api/datasets/${enc(S.dataset)}/items/${it.seq}`, Object.fromEntries(Object.entries(f).map(([k, v]) => [k, v.value])));
        await loadItems();
        if (res === "insert") onInsert(it);
      } catch (e) { toast(errText(e), "bad"); }
    } else if (res === "remove") {
      if (await confirmDialog({ title: t("refs.remove_title", { label: it.label }), body: t("refs.remove_body"), confirm: t("refs.remove"), danger: true })) {
        try {
          await del(`/api/datasets/${enc(S.dataset)}/items/${it.seq}`);
          selected.delete(it.seq);
          await loadItems();
          await loadDatasets();
          onSelection?.(selected);
          toast(t("refs.removed", { label: it.label }));
        } catch (e) { toast(errText(e), "bad"); }
      }
    }
  }

  const off = [bus.on("items", render), bus.on("datasets", render)];
  render();
  return { el, refresh: render, destroy() { document.removeEventListener("paste", onPaste); off.forEach((f) => f()); } };
}
