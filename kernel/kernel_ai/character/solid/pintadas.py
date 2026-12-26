"""3D por capas de imágenes PINTADAS (un render, una ilustración): lo que hace falta además de `capas.py`, que nació para sprites.

`seer.see(imagen)` recorta al personaje con el supuesto del pixel art: un fondo liso que se resta. En un render con escenario (un baño con azulejos y espejo) esa resta no separa nada: el «personaje» incluye la
pared, falta el vestido y las partes del cuerpo salen sin sentido (el torso con el 1,3 % de la silueta, una pierna con el 46 %). Antes de este módulo el sólido de esa imagen salía igual, con `hecho: True` y un IoU de
0,98 contra la misma silueta equivocada. Acá:

* `creible(seen)`: **la compuerta que puede fallar**. Mide cuánto de la silueta es cada parte y rechaza (con las cifras) una descomposición que no es un cuerpo.
* con la silueta que midió la réplica pintada (`mask`), `seer.see(imagen, character_mask=mask)` sí reparte las partes, y `capas.construir(rgb=imagen)` pinta cada pieza con los colores REALES de la imagen
  (no con una paleta de 64 colores, que la vuelve un afiche);
* `ropa_de_boceto(boceto, mask)`: las prendas que el boceto de partes de la réplica pintada ya separa (vestido → «abrigo», mangas → «manga», cuello con broche → «cuello_tela», revólver → «fusil»). Sin boceto no hay prendas
  observadas: solo cuerpo, y el informe lo dice."""
from __future__ import annotations

import unicodedata

import numpy as np

# fracción mínima de la silueta que tiene que ocupar cada parte para decir que «es un cuerpo» (medido: sprites 2,1 % el brazo más chico, 12 % la pierna más chica, 17 % el torso más chico;
# el recorte equivocado de `seer` en el render: torso 1,3 %, brazos 0,7 % y 0,005 %)
MINIMO = {"head": 0.04, "torso": 0.08, "arm_l": 0.01, "arm_r": 0.01, "leg_l": 0.03, "leg_r": 0.03}
MAXIMO = 0.40            # ninguna parte del cuerpo ocupa más que esto de la silueta (en el recorte equivocado, una pierna 46 %)
_NOMBRE = {"head": "la cabeza", "torso": "el torso", "arm_l": "el brazo izquierdo", "arm_r": "el brazo derecho", "leg_l": "la pierna izquierda", "leg_r": "la pierna derecha"}


def creible(seen) -> dict:
    """¿Las partes que midió `seer` describen un cuerpo? -> {"ok", "fracciones": {parte: fracción de la silueta}, "motivo": None | texto con las cifras que fallaron}.
    Una compuerta que puede fallar: con el recorte equivocado de un render (sin silueta dada) falla; con el de un sprite y con la silueta que midió la réplica pintada, pasa."""
    L = next(l for l in seen.layers if l.name == "personaje")
    celdas = max(1, int((L.idx >= 0).sum()))
    if seen.parts is None:
        return {"ok": False, "fracciones": {}, "motivo": "no pude medir las partes del cuerpo de esta imagen"}
    fr = {n: float(((seen.parts == i) & (L.idx >= 0)).sum()) / celdas for i, n in enumerate(seen.part_names)}
    mal = []
    for n, minimo in MINIMO.items():
        if fr.get(n, 0.0) < minimo:
            mal.append(f"{_NOMBRE[n]} es el {100 * fr.get(n, 0.0):.1f} % de la silueta (mínimo {100 * minimo:.0f} %)")
    for n in MINIMO:
        if fr.get(n, 0.0) > MAXIMO:
            mal.append(f"{_NOMBRE[n]} es el {100 * fr[n]:.0f} % de la silueta (máximo {100 * MAXIMO:.0f} %)")
    motivo = None
    if mal:
        motivo = ("las partes que medí no forman un cuerpo: " + "; ".join(mal) + ". Si la imagen es pintada o un render, el 3D por capas necesita la silueta del personaje (la que mide la réplica pintada)"
                  " en lugar del recorte de arte de píxeles")
    return {"ok": not mal, "fracciones": fr, "motivo": motivo}


# prenda de `capas.ROPA` -> palabras que la nombran en un boceto de partes (sin tildes, en minúscula); gana la primera que coincide
_CLAVES = (("fusil", ("revolver", "pistola", "arma", "fusil", "rifle", "escopeta")),
           ("cuello_tela", ("broche", "collar", "bufanda", "panuelo", "corbata", "cuello_y")),
           ("sombrero", ("sombrero", "gorra")), ("casco", ("casco",)),
           ("manga", ("manga",)),
           ("abrigo", ("vestido", "abrigo", "camisa", "chaqueta", "blusa", "falda")),
           ("pantalon", ("pantalon",)), ("botas", ("bota", "zapato")), ("cinturon", ("cinturon",)), ("guantes", ("guante",)))


def _sin_tildes(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")


PIERNAS = ("thigh_L", "shin_L", "thigh_R", "shin_R")


def huesos_tapados(info: dict) -> tuple:
    """Huesos que la imagen NO muestra: con un vestido o una falda en el boceto de partes, las «piernas» que mide `seer` son el vestido (no hay un solo píxel de pierna): no se les piden poses, siguen al torso
    (`capas.construir(bloquear=)`). Sin vestido ni falda, ninguno. `info`: el segundo valor de `ropa_de_boceto`."""
    nombres = [_sin_tildes(n) for n in (info.get("de_boceto") or {})]
    return PIERNAS if any("vestido" in n or "falda" in n for n in nombres) else ()


def ropa_de_boceto(sketch: dict | None, mask: np.ndarray) -> tuple:
    """Prendas de un boceto de partes (el de la réplica pintada: `sketch["partes"]`) recortadas con la silueta `mask`. -> ({prenda de capas.ROPA: máscara bool H×W}, info).
    Las partes que no son ropa (cara, pelo, manos, cuello) quedan como cuerpo. Varias partes pueden ser una prenda (las dos mangas son «manga»)."""
    from ..replica import partes

    if not sketch or not sketch.get("partes"):
        return {}, {"origen": "sin boceto de partes: solo cuerpo (para una imagen pintada, las prendas salen del boceto de la réplica)", "celdas": {}, "de_boceto": {}, "cuerpo": []}
    mask = np.asarray(mask, bool)
    regiones = partes.particion(sketch, mask)
    prendas, de, cuerpo = {}, {}, []
    for nombre, m in regiones.items():
        n = _sin_tildes(nombre)
        prenda = next((p for p, claves in _CLAVES if any(c in n for c in claves)), None)
        if prenda is None:
            cuerpo.append(nombre)
            continue
        prendas[prenda] = (prendas[prenda] | m) if prenda in prendas else m.copy()
        de[nombre] = prenda
    return prendas, {"origen": "boceto de partes de la réplica pintada (el boceto marca los límites, no la imagen)", "celdas": {k: int(v.sum()) for k, v in prendas.items()}, "de_boceto": de, "cuerpo": cuerpo}


def demo(refs_dir, salida) -> dict:
    """Evidencia del 3D de la realista (`demo/replica/solido_pintada/`): (1) sin silueta se RECHAZA, con las cifras; (2) con la silueta que mide la réplica pintada y el boceto de partes: hoja de vistas (frente, ¾, costado,
    espalda y dos poses), ampliación del personaje y las medidas; (3) el error de color del frente 3D contra la imagen con los colores reales y, de control, con la paleta de 64 colores. No deja los GLB (11 MB cada uno)."""
    import json
    import shutil
    import tempfile
    import time
    from pathlib import Path

    from PIL import Image

    from .. import mesh3d
    from ..replica import extras, seer, silueta
    from . import capas

    refs, salida = Path(refs_dir), Path(salida)
    salida.mkdir(parents=True, exist_ok=True)
    ref = refs / "img2_realista_revolver.jpg"
    boceto = json.loads((refs / "img2_realista_revolver.boceto.json").read_text(encoding="utf-8"))
    u8 = np.asarray(Image.open(ref).convert("RGB"))
    H, W = u8.shape[:2]
    mask, _ = silueta.refine(u8, boceto)
    doc = {"imagen": ref.name, "tamano": [W, H]}
    with tempfile.TemporaryDirectory(prefix="kernel-pintada-") as tmp:
        r = extras.solido(ref, tmp)                                                                       # (1) sin silueta
        doc["sin_silueta"] = {"hecho": r["hecho"], "motivo": r.get("motivo"), "partes_medidas": r.get("partes_medidas")}
        t = time.time()
        r = extras.solido(ref, tmp, mask=mask, sketch=boceto)                                             # (2) con silueta y boceto
        doc["segundos"] = round(time.time() - t, 1)
        doc["con_silueta"] = {k: v for k, v in r.items() if k not in ("piezas", "origen_de_texturas", "piezas_de_textura", "glb", "glb_pbr", "blender")}
        shutil.copy(Path(tmp) / "solido_vistas.png", salida / "realista_3d_vistas.png")
        doc["glb_mb"] = {k: round((Path(tmp) / k).stat().st_size / 2 ** 20, 1) for k in ("solido.glb", "solido_pbr.glb") if (Path(tmp) / k).is_file()}
    # ampliación: frente, ¾, espalda y la pose de brazos, recortadas al personaje
    hoja = Image.open(salida / "realista_3d_vistas.png")
    ys, xs = np.nonzero(mask)
    caja = (max(0, int(xs.min()) - 10), max(0, int(ys.min()) - 10), min(W, int(xs.max()) + 10), min(H, int(ys.max()) + 10))
    tiles = [hoja.crop((i * W + caja[0], caja[1], i * W + caja[2], caja[3])).resize((2 * (caja[2] - caja[0]), 2 * (caja[3] - caja[1])), Image.LANCZOS) for i in (0, 1, 3, 4)]
    zoom = Image.new("RGB", (sum(t.width for t in tiles), tiles[0].height))
    x = 0
    for t_ in tiles:
        zoom.paste(t_, (x, 0))
        x += t_.width
    zoom.save(salida / "realista_3d_ampliada.png")
    # (3) color del frente 3D contra la imagen: colores reales y, de control, la paleta de 64
    a = seer.see(u8, character_mask=mask, grid_hint={"cell": 1, "offset": (0, 0)})
    prendas, info = ropa_de_boceto(boceto, mask)
    err = {}
    for nombre, rgb in (("colores_reales", u8), ("paleta_de_64_control", None)):
        m, ex = capas.construir(a, prendas=prendas, rgb=rgb, bloquear=huesos_tapados(info))
        T0 = capas.matrices(m, capas.pose_relativa(m, {}), ex)
        img, al = mesh3d.render(m, T0, size=(W, H), offset=(0, 0), yaw=0.0, mode="3d2d", supersample=1)
        dentro = (al > 0.99) & mask
        d = np.abs(img[dentro] * 255.0 - u8[dentro].astype(np.float32))
        err[nombre] = {"error_medio_por_canal_de_255": round(float(d.mean()), 2), "p95": round(float(np.percentile(d, 95)), 1), "px": int(dentro.sum())}
    doc["error_de_color_frente_3d_vs_imagen"] = err
    doc["prendas_del_boceto"] = info
    (salida / "realista_3d_medidas.json").write_text(json.dumps(doc, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    return doc
