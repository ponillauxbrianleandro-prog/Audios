// Panel de referencias numeradas («modo compilación»): se sueltan imágenes y quedan «imagen 1, imagen 2…» por orden de llegada.
import { api, bus, del, enc, errText, patch, post, uploadImage } from "../api.js";
import { add, clear, confirmDialog, dialog, h, icon, promptDialog, toast } from "../dom.js";
import { t } from "../i18n.js";
import { S, loadDatasets, loadItems, setDataset } from "../store.js";

const isImage = (f) => (f.type || "").startsWith("image/") || /\.(png|jpe?g|webp|gif|bmp)$/i.test(f.name || "");

/**
 * mode «insert»: tocar una miniatura la nombra en la descripción (onInsert).  mode «select»: tocar marca/desmarca (selected + onSelection).
 * El detalle (nota, licencia, autor, quitar) está en el botón «⋯» de cada miniatura.
 */
export function refsPanel({ mode = "insert", selected = new Set(), onInsert = null, onSelection = null, license = "propia" } = {}) {
  const pending = [];                 // archivos subiéndose, en orden
  let busy = false;
  const fileInput = h("input", { type: "file", accept: "image/*", multiple: true, class: "sr-only", id: `files-${mode}`, onChange: () => { addFiles([...fileInput.files]); fileInput.value = ""; } });
  const select = h("select", { id: `ds-${mode}`, onChange: async () => { setDataset(select.value); selected.clear(); await loadItems(); onSelection?.(selected); } });
  const grid = h("ul", { class: "thumbs", "aria-label": t("refs.title") });
  const count = h("p", { class: "hint", role: "status" });
  const drop = h("label", { class: "drop", for: fileInput.id },
    icon("upload"), h("strong", null, t("refs.drop")), h("span", { class: "small" }, t("refs.drop_hint")), fileInput);
  for (const ev of ["dragenter", "dragover"]) drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.add("over"); });
  for (const ev of ["dragleave", "drop"]) drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.remove("over"); });
  drop.addEventListener("drop", (e) => addFiles([...(e.dataTransfer?.files || [])]));
  const onPaste = (e) => {
    const files = [...(e.clipboardData?.files || [])].filter(isImage);
    if (files.length && !["TEXTAREA", "INPUT"].includes(document.activeElement?.tagName)) { e.preventDefault(); addFiles(files); }
  };
  document.addEventListener("paste", onPaste);

  const el = h("div", { class: "col" },
    h("div", { class: "row" },
      h("label", { class: "field grow", for: select.id }, t("refs.dataset"), select),
      h("button", { class: "btn sm", type: "button", onClick: newDataset }, icon("plus", "sm"), t("refs.new_dataset"))),
    drop, count, grid);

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
    for (const f of imgs) pending.push({ file: f, state: "wait" });
    render();
    if (busy) return;
    busy = true;
    // De a una y en orden: el número de cada imagen es el de su llegada.
    while (pending.some((p) => p.state === "wait")) {
      const p = pending.find((x) => x.state === "wait");
      p.state = "up";
      render();
      try {
        const r = await uploadImage(S.dataset, p.file, { license, origin: "user" });
        if (!r.new) toast(t("refs.duplicate", { label: r.item.label }), "");
        p.state = "ok";
      } catch (e) {
        p.state = "err";
        toast(`${p.file.name}: ${errText(e)}`, "bad");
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
    clear(grid);
    for (const it of S.items) grid.append(thumb(it));
    for (const p of pending) {
      if (p.state === "ok") continue;
      grid.append(h("li", { class: "thumb-wrap" }, h("div", { class: "thumb uploading" }, h("div", { class: "feat" }, icon("upload"), p.state === "err" ? t("common.error") : t("refs.uploading")), h("span", { class: "cap" }, p.file.name))));
    }
    const n = S.items.length;
    count.textContent = n ? t(mode === "select" ? "refs.count_select" : "refs.count", { n, sel: selected.size }) : t("refs.empty");
    drop.classList.toggle("compact", n > 0);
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
