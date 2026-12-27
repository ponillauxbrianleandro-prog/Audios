"""Cuerpo → ropa → pincel, sobre la retícula de un personaje pixel (un `seer.Seen` con partes; el vestido de `style/vestir.py` sirve).

* **Cuerpo:** cada parte del cuerpo se separa en huesos (cabeza, torso, brazo y antebrazo, muslo y pantorrilla de cada lado) y se infla desde su propia silueta (`mesh3d._depth_field`), con la profundidad
  relativa que usa el resto de Kernel (brazos adelante, piernas atrás).
* **Ropa:** cada prenda tiene su propia silueta y su cáscara, que envuelve lo que cubre: su profundidad es la del cuerpo debajo MÁS un espacio, así el cuerpo queda adentro (se mide: `penetraciones`).
  Lo que cuelga afuera del cuerpo (mochila, fusil) tiene su propia profundidad, atrás o adelante del torso. Cada prenda sigue al hueso del que cuelga.
* **Pincel:** la textura de cada pieza es lo que pintó la réplica (frente). Lo que ninguna vista muestra (espalda, el cuerpo debajo de la ropa) se completa por continuidad/simetría y queda MARCADO «inferido»;
  `informe` dice cuánto de cada pieza es visto y cuánto inferido, y que no queda un solo texel vacío ni blanco fuera de la paleta.
Solo NumPy/SciPy/Pillow (como la app de Android)."""
from __future__ import annotations

import math

import numpy as np
from scipy import ndimage as ndi

from .. import mesh3d
from ..mesh3d import MeshPart, Model

ROPA = ("casco", "chaleco", "mochila", "fusil", "bolsillo", "rodilleras", "cuello_tela")
# prenda -> hueso del que cuelga (las que cuelgan de dos lados se reparten por la parte del cuerpo que cubren)
CUELGA = {"rodilleras": "shin_L", "casco": "head", "chaleco": "torso", "mochila": "torso", "fusil": "forearm_L", "bolsillo": "thigh_R", "cuello_tela": "head"}
SUELTA = {"chaleco": {"thigh_L": "torso", "thigh_R": "torso", "shin_L": "torso", "shin_R": "torso", "forearm_L": "torso", "forearm_R": "torso"},
          "casco": {h: "head" for h in ("torso", "upperarm_L", "upperarm_R", "forearm_L", "forearm_R", "thigh_L", "thigh_R", "shin_L", "shin_R")}}      # el casco es rígido: se queda en la cabeza aunque la mano lo toque
# prendas de otros armarios (style/armario_filas.py: sombrero, abrigo largo, pantalón, botas, guantes): mismas reglas que las de arriba. El sombrero es rígido como el casco; el abrigo, suelto como el chaleco.
ROPA = ROPA + ("sombrero", "abrigo", "pantalon", "botas", "guantes", "cinturon")
CUELGA.update({"sombrero": "head", "abrigo": "torso", "pantalon": "thigh_L", "botas": "shin_L", "guantes": "forearm_L", "cinturon": "torso"})
SUELTA["abrigo"] = SUELTA["chaleco"]
SUELTA["cinturon"] = SUELTA["chaleco"]
SUELTA["sombrero"] = SUELTA["casco"]
# las mangas de un vestido (imágenes pintadas, `solid/pintadas.py`): cada trozo sigue a SU hueso (el antebrazo lleva su manga); no es «suelta» como el chaleco
ROPA = ROPA + ("manga",)
CUELGA["manga"] = "upperarm_L"
RIGIDAS = ("casco", "sombrero")          # se quedan en la cabeza aunque la mano las toque: lo que roza de ellas no es «cubierto» por la prenda
ESPACIO = 1.6          # px entre la superficie del cuerpo y la cara interior de la prenda
GROSOR = 1.4           # px de grosor de tela


def _hex(h):
    return [int(h[i:i + 2], 16) for i in (1, 3, 5)]


def _imagen(seen) -> np.ndarray:
    """RGB float (H,W,3) de la capa del personaje."""
    L = next(l for l in seen.layers if l.name == "personaje")
    pal = np.array([_hex(h) for h in seen.palette], np.float32) / 255.0
    out = np.zeros(L.idx.shape + (3,), np.float32)
    m = L.idx >= 0
    out[m] = pal[L.idx[m]]
    return out


def _centro(m):
    ys, xs = np.nonzero(m)
    return np.array([xs.mean() + 0.5, ys.mean() + 0.5])


def _punta(padre, otro=None):
    """Extremo más lejano de una parte respecto de su articulación con `otro` (si la mano o el pie no existen en este personaje, la punta del brazo/pierna hace de muñeca/tobillo)."""
    ys, xs = np.nonzero(padre)
    o = _centro(otro) if otro is not None and otro.any() else np.array([xs.mean() + 0.5, ys.mean() + 0.5])
    d = np.hypot(xs + 0.5 - o[0], ys + 0.5 - o[1])
    k = d >= np.percentile(d, 90)
    return np.array([xs[k].mean() + 0.5, ys[k].mean() + 0.5])


def _contacto(m, padre):
    if not m.any():
        return _punta(padre)
    c = ndi.binary_dilation(m, iterations=2) & padre
    return _centro(c) if c.any() else _centro(m)


def articulaciones(seen, masks: dict) -> dict:
    """Esqueleto del personaje desde sus partes: cada articulación es el centro de la zona donde dos partes se tocan."""
    g = masks
    J = {}
    cabeza = g["head"]
    ys, xs = np.nonzero(cabeza)
    J["head_top"] = (float(xs[ys == ys.min()].mean() + 0.5), float(ys.min()))
    J["neck"] = tuple(_contacto(cabeza, g["torso"]))
    hips = {}
    for lado, L in (("l", "L"), ("r", "R")):
        sh = _contacto(g["arm_" + lado], g["torso"])
        wr = _contacto(g["hand_" + lado], g["arm_" + lado]) if g["hand_" + lado].any() else _punta(g["arm_" + lado], g["torso"])
        hp = _contacto(g["leg_" + lado], g["torso"])
        an = _contacto(g["foot_" + lado], g["leg_" + lado]) if g["foot_" + lado].any() else _punta(g["leg_" + lado], g["torso"])
        J["shoulder_" + L], J["wrist_" + L] = tuple(sh), tuple(wr)
        J["elbow_" + L] = tuple((sh + wr) / 2.0)
        J["hip_" + L], J["ankle_" + L] = tuple(hp), tuple(an)
        J["knee_" + L] = tuple((hp + an) / 2.0)
        hips[L] = hp
    J["pelvis"] = tuple((hips["L"] + hips["R"]) / 2.0 - np.array([0.0, 2.0]))
    return J


def _repartir(mask, a, b, ta, tb):
    """Divide la parte de un miembro en dos huesos por la proyección sobre el eje a→b."""
    ys, xs = np.nonzero(mask)
    ax, ay = a
    bx, by = b
    v = np.array([bx - ax, by - ay])
    t = ((xs + 0.5 - ax) * v[0] + (ys + 0.5 - ay) * v[1]) / max(1e-9, float(v @ v))
    up = np.zeros_like(mask)
    lo = np.zeros_like(mask)
    up[ys[t < 0.5], xs[t < 0.5]] = True
    lo[ys[t >= 0.5], xs[t >= 0.5]] = True
    return {ta: up, tb: lo}


def _huesos(seen, masks, J) -> dict:
    """{hueso: máscara}: cabeza, torso y los miembros partidos en dos (mano y pie van con el segundo tramo)."""
    out = {"head": masks["head"], "torso": masks["torso"]}
    for lado, L in (("l", "L"), ("r", "R")):
        brazo = masks["arm_" + lado] | masks["hand_" + lado]
        out.update(_repartir(brazo, J["shoulder_" + L], J["wrist_" + L], "upperarm_" + L, "forearm_" + L))
        pierna = masks["leg_" + lado] | masks["foot_" + lado]
        out.update(_repartir(pierna, J["hip_" + L], J["ankle_" + L], "thigh_" + L, "shin_" + L))
    return out


def _depth(mask, factor=0.95):
    return mesh3d._depth_field(mask, factor)


# Profundidad ANTROPOMÉTRICA: cociente profundidad/ancho de cada segmento (valores de memoria de tablas tipo ANSUR/Drillis-Contini, SIN verificar contra la fuente: se dice en ESTADO) y sección
# «superelipse» (el pecho y la pelvis son más cuadrados que un círculo; los miembros, casi redondos) en lugar del inflado circular de la silueta.
RAZON = {"head": 1.30, "upperarm": 1.0, "forearm": 0.90, "thigh": 0.95, "shin": 1.0}
RAZON_TORSO = ((0.0, 0.67), (0.35, 0.67), (0.60, 0.72), (0.85, 0.92), (1.0, 0.95))        # pecho → cintura → cadera (profundidad / ancho)
OFF_PIERNA, OFF_CABEZA = 0.18, 0.33          # desplazamiento en z (× profundidad del torso) de las piernas (atrás) y la cabeza (adelante)
TECHO_PIEZA = {"head": 0.74}                    # profundidad total ÷ altura de la pieza, medida en 6 cuerpos reales (head 0,70–0,76)
EXPONENTE = {"torso": 2.6, "head": 2.15}                                      # el resto 2.2


# profundidad total MÍNIMA de cada segmento como fracción de la estatura (valores de memoria, sin verificar): un personaje de torso angosto (estilizado) no es de papel visto de costado.
PISO = {"torso": 0.125}
TECHO = {"head": 0.14, "thigh": 0.095, "shin": 0.075, "upperarm": 0.06, "forearm": 0.055}          # profundidad total MÁXIMA (fracción de la estatura): un muslo de caricatura no es más grueso que uno real


def _depth_antro(mask: np.ndarray, hueso: str, alto: float = 0.0) -> np.ndarray:
    """Media profundidad (celdas) de un hueso: sección superelíptica de semieje W (ancho local de la silueta) × razón anatómica del segmento."""
    padded = np.pad(mask, 1)
    d = ndi.distance_transform_edt(padded)[1:-1, 1:-1].astype(np.float32)
    if not d.size or d.max() <= 0:
        return np.zeros(mask.shape, np.float32)
    rmax = float(d.max())
    size = int(max(3, rmax * 1.6)) | 1
    W = np.maximum(ndi.gaussian_filter(ndi.maximum_filter(d, size), max(1.0, rmax * 0.25)), d)
    base = hueso.split("_")[0]
    if hueso == "torso":
        ys = np.nonzero(mask.any(1))[0]
        t = np.clip((np.arange(mask.shape[0]) - ys.min()) / max(1.0, float(ys.max() - ys.min())), 0, 1)
        r = np.interp(t, [a for a, _ in RAZON_TORSO], [b for _, b in RAZON_TORSO]).astype(np.float32)[:, None]
    else:
        r = RAZON.get(base, 0.95)
    n = EXPONENTE.get(hueso if hueso == "torso" else base, 2.2)
    frac = np.clip(d / np.maximum(W, 1e-6), 0.0, 1.0)
    z = r * W * (1.0 - (1.0 - frac) ** n) ** (1.0 / n)
    piso = PISO.get(hueso if hueso == "torso" else base, 0.0) * alto / 2.0          # semi-profundidad mínima
    pico = float(np.max(r)) * rmax
    if alto > 0 and pico > 0 and pico < piso:
        z = z * (piso / pico)
    techo = TECHO.get(base, 0.0) * alto / 2.0
    if base in TECHO_PIEZA and mask.any():                                         # una cabeza grande de verdad (personaje chibi) no es una lente: el techo crece con la altura de la propia pieza
        hp = float(np.ptp(np.nonzero(mask.any(1))[0]) + 1)
        techo = max(techo, TECHO_PIEZA[base] * hp / 2.0)
    if alto > 0 and techo > 0 and float(z.max()) > techo:
        z = z * (techo / float(z.max()))
    return ndi.gaussian_filter(z, 1.0) * (d > 0)


def _mesh(nombre, mask, rgb, z_delta, z_base, origin_pad=2, step=1, inferido=None, limite=None):
    """MeshPart de una pieza: rejilla sobre su silueta, textura de lo que pintó la réplica, profundidad = `z_delta` (mitad del grosor) alrededor de `z_base`."""
    mask0 = mask
    if limite is not None:                      # cada pieza se pasa 1 celda sobre sus vecinas (sin rendijas entre mallas; el z-buffer decide quién queda arriba), sin agrandar la silueta de afuera
        mask = mask | (ndi.binary_dilation(mask, iterations=1) & limite)
    ys, xs = np.nonzero(mask)
    y0, y1, x0, x1 = max(0, ys.min() - origin_pad), ys.max() + origin_pad + 1, max(0, xs.min() - origin_pad), xs.max() + origin_pad + 1
    m = mask[y0:y1, x0:x1]
    d = z_delta[y0:y1, x0:x1]
    mesh = mesh3d._grid_mesh(m, d, step)
    if mesh is None:
        return None, None
    xy, z, tris = mesh
    n = len(xy)
    # la malla va por los CENTROS de las celdas: para cubrir la celda entera, los nodos del borde se empujan media celda hacia afuera (normal del campo de distancia) y todos suman 0,5
    dist = ndi.distance_transform_edt(np.pad(m, 2))[2:-2, 2:-2]
    dgy, dgx = np.gradient(ndi.gaussian_filter(dist, 0.8))
    iy0 = np.clip(xy[:, 1].astype(int), 0, m.shape[0] - 1)
    ix0 = np.clip(xy[:, 0].astype(int), 0, m.shape[1] - 1)
    nrm_e = np.stack([dgx[iy0, ix0], dgy[iy0, ix0]], 1)
    nrm_e /= np.maximum(np.linalg.norm(nrm_e, axis=1, keepdims=True), 1e-6)
    borde = dist[iy0, ix0] <= 1.5
    xy = xy.astype(np.float64) + 0.5
    xy[borde] -= 0.5 * nrm_e[borde]
    gy, gx = np.gradient(ndi.gaussian_filter(d, 1.2))
    iy = np.clip(xy[:, 1].astype(int), 0, m.shape[0] - 1)
    ix = np.clip(xy[:, 0].astype(int), 0, m.shape[1] - 1)
    fx, fy = gx[iy, ix], gy[iy, ix]
    zb = z_base if np.isscalar(z_base) else z_base[y0:y1, x0:x1][iy, ix]
    front = np.stack([xy[:, 0] + x0, xy[:, 1] + y0, z + zb], 1)
    back = np.stack([xy[:, 0] + x0, xy[:, 1] + y0, -z + zb], 1)
    nrm = np.concatenate([np.stack([-fx, -fy, np.ones(n)], 1), np.stack([-fx, -fy, -np.ones(n)], 1)]).astype(np.float32)
    nrm /= np.linalg.norm(nrm, axis=1, keepdims=True)
    uv = np.stack([np.clip(xy[:, 0] / m.shape[1], 0, 1), np.clip(xy[:, 1] / m.shape[0], 0, 1)], 1)      # xy ya está en centros de celda
    tex = np.dstack([rgb[y0:y1, x0:x1], m.astype(np.float32)])
    rgba = mesh3d.prepare_texture(tex.astype(np.float32))
    back_tex = mesh3d.prepare_texture(mesh3d._back_texture(nombre, tex.astype(np.float32), None))
    part = MeshPart(nombre, np.concatenate([front, back]).astype(np.float32), np.concatenate([uv, uv]).astype(np.float32), nrm, tris.astype(np.int32), (tris[:, ::-1] + n).astype(np.int32), rgba, back_tex)
    hy, hx = np.gradient(ndi.gaussian_filter(d.astype(np.float32), 1.0))              # mapa de normales de la profundidad del cuerpo/prenda: el relieve que se ve de lado
    nn = np.stack([-hx * 2.0, -hy * 2.0, np.ones_like(hx)], -1)
    nn /= np.linalg.norm(nn, axis=-1, keepdims=True)
    part.relieve = (nn * 0.5 + 0.5).astype(np.float32)
    # nodos de la rejilla que son del solape (celdas que en realidad son de la pieza vecina): no cuentan al medir choques
    ox = np.clip(np.floor(xy[:, 0]).astype(int) + x0, 0, mask0.shape[1] - 1)
    oy = np.clip(np.floor(xy[:, 1]).astype(int) + y0, 0, mask0.shape[0] - 1)
    ajeno = ~mask0[oy, ox]
    return part, {"caja": (x0, y0, x1, y1), "mascara": m, "ajeno": np.concatenate([ajeno, ajeno])}


def construir(seen, *, espacio: float = ESPACIO, grosor: float = GROSOR, mascara_del_cuerpo=None, prendas: dict | None = None, rgb=None, bloquear=(), perfil: str = "inflado") -> tuple:
    """-> (Model, info). `seen`: personaje con partes (cuerpo + ropa de `style/vestir.py`). Cada pieza de ropa de `ROPA` que esté en `seen.part_names` se arma como cáscara sobre el cuerpo.
    `prendas` {nombre de ROPA: máscara de celdas}: prendas con su propia silueta que se SUPERPONEN a las etiquetas del cuerpo (el abrigo que cubre el torso y los brazos sin borrarlos): el cuerpo queda
    entero adentro y la prenda lo envuelve. Se suman a las que ya vengan como etiqueta.
    `rgb` (H×W×3, uint8 o float 0–1): los colores REALES de cada celda en lugar de los de la paleta (una imagen pintada, cuya paleta de ≤ 64 colores la volvería un afiche); solo con retícula de 1 px y
    la forma de la capa del personaje. `bloquear` (nombres de hueso, p. ej. las piernas bajo un vestido largo): huesos que NO se ven en la imagen; sus piezas siguen al torso como un bloque (la falda) y
    `matrices` no les da pose: así la cáscara del vestido y el cuerpo que tiene adentro no se despegan."""
    L = next(l for l in seen.layers if l.name == "personaje")
    idx = L.idx
    cub = idx >= 0
    names = list(seen.part_names)
    parts = seen.parts
    if rgb is None:
        rgb = _imagen(seen)
    else:
        rgb = np.asarray(rgb)
        if rgb.shape != idx.shape + (3,):
            raise ValueError(f"rgb tiene que ser {idx.shape + (3,)} (la capa del personaje), no {rgb.shape}")
        rgb = (rgb.astype(np.float32) / 255.0) if rgb.dtype == np.uint8 else rgb.astype(np.float32)
    cuerpo_n = ("head", "torso", "arm_l", "arm_r", "hand_l", "hand_r", "leg_l", "leg_r", "foot_l", "foot_r")
    masks = {n: (parts == names.index(n)) & cub for n in cuerpo_n}
    ropa = {n: (parts == names.index(n)) & cub for n in ROPA if n in names}
    for n, m in (prendas or {}).items():
        if n not in ROPA:
            raise ValueError(f"prenda desconocida: {n!r} (las de ROPA: {', '.join(ROPA)})")
        ropa[n] = (ropa[n] | (m & cub)) if n in ropa else (m & cub)
    ropa = {n: m for n, m in ropa.items() if m.any()}                              # una etiqueta de prenda sin celdas (el sombrero que pasó a ser overlay) no arma nada
    # lo que cuelga AFUERA del cuerpo (fusil, mochila) y está lejos del resto del personaje no tiene cuerpo detrás: el caño del revólver que `seer` etiquetó «cabeza» no es cabeza (se veía el caño dos veces)
    for n in ("fusil", "mochila"):
        if n in ropa:
            lejos = ropa[n] & (ndi.distance_transform_edt(~(cub & ~ropa[n])) > 3.0)
            if lejos.any():
                for m_ in masks.values():
                    m_ &= ~lejos
    # cuerpo debajo de la ropa: INFERIDO = la prenda achicada 2 celdas (sale del hueso más cercano); el cuerpo ya visible no cambia
    bajo = np.zeros_like(cub)
    for n, m in ropa.items():
        if n in ("mochila", "fusil"):
            continue
        bajo |= ndi.binary_erosion(m, iterations=2)
    visibles = np.zeros_like(cub)
    for m in masks.values():
        visibles |= m
    nuevos = bajo & ~visibles
    if nuevos.any():
        _, (iy, ix) = ndi.distance_transform_edt(~visibles, return_indices=True)
        for n, m in masks.items():
            m |= nuevos & (parts[iy, ix] == names.index(n)) & ~visibles
    cuerpo_total = np.zeros_like(cub)
    for m in masks.values():
        cuerpo_total |= m
    J = articulaciones(seen, {k: v for k, v in masks.items()})
    huesos = _huesos(seen, masks, J)
    # color del cuerpo debajo de la ropa: el del cuerpo visible más cercano (inferido); en el resto, lo que pintó la réplica
    rgb_cuerpo = rgb.copy()
    if nuevos.any():
        _, (iy, ix) = ndi.distance_transform_edt(~visibles, return_indices=True)
        rgb_cuerpo[nuevos] = rgb[iy[nuevos], ix[nuevos]]
    piezas, info_p, ajenos = [], {}, {}
    ys, xs = np.nonzero(cuerpo_total)
    alto = float(ys.max() - ys.min() + 1)
    if perfil not in ("inflado", "antropometrico"):
        raise ValueError(f"perfil: {perfil!r} no existe (inflado | antropometrico)")
    alto_c = float(np.ptp(np.nonzero(cub)[0]) + 1)
    prof = (lambda m_, h_: _depth_antro(m_, h_, alto_c)) if perfil == "antropometrico" else (lambda m_, h_: _depth(m_, {"torso": 0.72, "head": 0.95}.get(h_, 0.95)))
    pt = prof(huesos["torso"], "torso")
    d_t = float(pt.max())
    prof_cuerpo = np.zeros(cub.shape, np.float32)                                # media profundidad (frente) del cuerpo en cada celda
    z_centro = np.zeros(cub.shape, np.float32)                                   # a qué profundidad está el centro de cada hueso
    tipo = {"torso": 0.72, "head": 0.95}
    for hueso, m in huesos.items():
        if not m.any():
            continue
        dm = prof(m, hueso)
        if "arm" in hueso:
            off = (d_t * 0.10 + float(dm.max()) * 0.1) if perfil == "antropometrico" else d_t * 0.55 + float(dm.max()) * 0.3          # antropométrico: el brazo cuelga al costado del torso, no adelante
        elif hueso.startswith(("thigh", "shin")):
            off = -d_t * (OFF_PIERNA if perfil == "antropometrico" else 0.18)
        elif hueso == "head":
            off = d_t * (OFF_CABEZA if perfil == "antropometrico" else 0.12)
        else:
            off = 0.0
        zb = off
        if perfil == "antropometrico" and hueso.startswith("shin"):                   # el pie mide ≈ 0,15 de la estatura de largo y de frente no se ve: se extiende hacia adelante desde el tobillo
            ay = float(J["ankle_" + hueso[-1]][1])
            filas = np.arange(m.shape[0], dtype=np.float32)[:, None]
            ymax = float(np.nonzero(m.any(1))[0].max())
            h = (ymax - filas) / alto                                                 # altura sobre la suela (fracción de la estatura)
            w = np.clip((filas - ay) / max(3.0, 0.02 * alto), 0.0, 1.0) * np.interp(h, [0.0, 0.02, 0.035, 0.05], [1.0, 0.85, 0.5, 0.25]).astype(np.float32)   # el pie mide su largo en la suela y se afina hacia el empeine
            semi = 0.068 * alto
            dm = np.where(m, np.maximum(dm, semi * w), 0.0).astype(np.float32)
            zb = off + semi * w * 0.55 * np.ones(m.shape, np.float32)                  # el centro del pie va adelante: la punta sale, el talón queda en el cuerpo
        if perfil == "antropometrico" and hueso == "torso":                         # pecho hacia adelante, glúteos hacia atrás (la columna es más recta que el contorno)
            ys_t = np.nonzero(m.any(1))[0]
            tt = np.clip((np.arange(m.shape[0], dtype=np.float32) - ys_t.min()) / max(1.0, float(ys_t.max() - ys_t.min())), 0, 1)
            zb = off + np.interp(tt, [0.0, 0.5, 1.0], [0.008, 0.0, -0.008]).astype(np.float32)[:, None] * alto * np.ones(m.shape, np.float32)
        prof_cuerpo[m] = dm[m]
        z_centro[m] = zb if np.isscalar(zb) else zb[m]
        part, extra = _mesh(hueso, m, rgb_cuerpo, dm, zb if np.isscalar(zb) else zb * m, limite=cub)
        if part is not None:
            piezas.append(part)
            ajenos[hueso] = extra["ajeno"]
            info_p[hueso] = {"tipo": "cuerpo", "celdas": int(m.sum()), "inferidas": int((m & nuevos).sum())}
    attach = {}
    # ROPA: cáscara sobre el cuerpo (profundidad del cuerpo + espacio + grosor) o con profundidad propia si cuelga afuera
    for n, m in ropa.items():
        sobre = m & cuerpo_total
        propio = _depth(m, 0.9)
        if n == "mochila":
            dr = np.minimum(propio, d_t * 0.9)
            base = -(d_t + float(dr.max()))
            d = dr
        elif n == "fusil":
            dr = np.minimum(propio, d_t * 0.45)
            base = d_t * 0.55 + d_t * 0.3 + float(dr.max()) + espacio                # adelante de brazos y torso
            d = dr
        else:
            d = np.where(sobre, prof_cuerpo + espacio + grosor, 0.0).astype(np.float32)
            d = np.maximum(d, np.where(m & ~sobre, np.minimum(propio, grosor * 2 + 1), 0.0))
            d = np.maximum(ndi.gaussian_filter(d, 0.7), np.where(sobre, prof_cuerpo + espacio, 0.0)) * m          # alisada, pero nunca por debajo del cuerpo + espacio
            base = z_centro                                                              # la cáscara se centra donde está el cuerpo que cubre
        # la prenda se corta por el hueso que cubre cada celda: cada trozo sigue a SU hueso (como la ropa de verdad, que acompaña al cuerpo y se dobla en las juntas); lo que cuelga afuera
        # (mochila, fusil) sigue al hueso principal
        trozos = {}
        if sobre.any() and n not in ("mochila", "fusil"):
            lab = np.full(cub.shape, -1, np.int16)
            nombres_h = list(huesos)
            for i, h in enumerate(nombres_h):
                lab[huesos[h] & m] = i
            lab = np.where(m & (lab < 0), nombres_h.index(CUELGA[n]) if CUELGA[n] in nombres_h else 0, lab)      # lo que no cubre nada sigue al hueso principal de la prenda
            for i, h in enumerate(nombres_h):
                tm = m & (lab == i)
                if tm.sum() >= 12:
                    trozos[h] = tm
        else:
            trozos[CUELGA[n]] = m
        for h, tm in trozos.items():
            nombre = n if len(trozos) == 1 else f"{n}@{h}"
            part, extra = _mesh(nombre, tm, rgb, d * tm, base if np.isscalar(base) else base * tm, limite=cub)
            if part is None:
                continue
            piezas.append(part)
            ajenos[nombre] = extra["ajeno"]
            attach[nombre] = SUELTA.get(n, {}).get(h, h)
            cubre = [h] if sobre.any() and n not in ("mochila", "fusil") and attach[nombre] == h or (sobre.any() and n not in ("mochila", "fusil") + RIGIDAS) else []   # el casco es rígido: lo que la mano roza de él no es «cubierto» por el casco
            info_p[nombre] = {"tipo": "ropa", "prenda": n, "celdas": int(tm.sum()), "sobre_el_cuerpo": int((tm & sobre).sum()), "cuelga_de": attach[nombre], "cubre": cubre, "inferidas": 0}
    body_h = mesh3d.body_height({k: v for k, v in J.items()})
    modelo = Model(piezas, J, int(cub.shape[1]), int(cub.shape[0]), body_h, ((J["pelvis"][0] + J["neck"][0]) / 2, 0.0), ["Cuerpo → ropa → pincel: la ropa envuelve al cuerpo; la espalda y lo tapado son «inferidos»"], attach)
    # rodilleras y bolsillos: cada celda cuelga del hueso del muslo/pantorrilla que cubre (se reparte por lado)
    ex = {"torso_depth": d_t, "cuerpo_celdas": int(cuerpo_total.sum()), "inferidas_bajo_ropa": int(nuevos.sum()), "piezas": info_p, "huesos": {k: int(v.sum()) for k, v in huesos.items()},
          "bloqueados": [h for h in bloquear if h in huesos],
          "_masks": {**huesos, **ropa}, "_prof": prof_cuerpo, "_zc": z_centro, "_visibles": visibles, "_ajenos": ajenos}
    return modelo, ex


# ------------------------------------------------------------------------------------------------------------------ pose
def pose_relativa(modelo: Model, delta: dict) -> dict:
    """Pose para `mesh3d.matrices`: ángulo de reposo de cada hueso + `delta` grados (positivo = sentido horario en la imagen)."""
    ang = {}
    for hueso, d in delta.items():
        if hueso not in mesh3d.BONES:                      # «pitch» y otros: no son un hueso
            continue
        a, b = mesh3d.BONES[hueso]
        rest = math.degrees(mesh3d._down(modelo.joints[a], modelo.joints[b]))
        ang[hueso] = rest + d
    # torso y cabeza: `mesh3d.matrices` los endereza a la vertical si no se le dice nada; el reposo de ESTE personaje es el de la imagen (la cabeza con sombrero ancho, el torso inclinado)
    rt = mesh3d._down(modelo.joints["pelvis"], modelo.joints["neck"])
    rh = mesh3d._down(modelo.joints["neck"], modelo.joints["head_top"])
    d_t, d_h = math.radians(delta.get("torso", 0.0)), math.radians(delta.get("head", 0.0))
    return {"angles": {k: v for k, v in ang.items() if k not in ("torso", "head")}, "lean": math.degrees(math.pi - rt - d_t), "head": math.degrees(rt - rh - d_h),
            "pitch": {k: float(v) for k, v in (delta.get("pitch") or {}).items()}}


def _mezclar(Ra, Rb, w):
    """Rotación a mitad de camino entre Ra y Rb (peso w hacia Rb): interpolación esférica."""
    from scipy.spatial.transform import Rotation, Slerp
    r = Rotation.from_matrix(np.stack([Ra, Rb]))
    return Slerp([0.0, 1.0], r)([w]).as_matrix()[0]


def matrices(modelo: Model, pose: dict, ex: dict | None = None, *, mezcla: float = 0.5) -> dict:
    """`mesh3d.matrices` + la ropa. Cada pieza sigue al hueso del que cuelga; una prenda SUELTA que cubre otro hueso (el borde del chaleco sobre el muslo) sigue a medio camino entre los dos
    (`mezcla`), con la articulación compartida quieta: así el borde se mueve con la pierna sin quedar rígido contra el torso."""
    T = mesh3d.matrices(modelo, pose)
    for h in (ex or {}).get("bloqueados", ()):                       # huesos que la imagen no muestra (las piernas bajo un vestido largo): se mueven con el torso, como un bloque
        if h in T and "torso" in T:
            T[h] = T["torso"]
    for pieza, hueso in modelo.attach.items():
        T[pieza] = T[hueso]
        info = (ex or {}).get("piezas", {}).get(pieza)
        if info and info.get("cubre") and info["cubre"][0] != hueso and mezcla > 0:
            h = info["cubre"][0]
            a = mesh3d.BONES[h][0]
            p = np.array([modelo.joints[a][0], modelo.joints[a][1], 0.0])
            Rb = _mezclar(T[hueso][0], T[h][0], mezcla)
            P = T[hueso][0] @ p + T[hueso][1]
            T[pieza] = (Rb, P - Rb @ p)
    return T


def _choques(modelo, pr, nom, T, ex, tolerancia, extra=None, desglose=None):
    """(atraviesa, invade) de UNA pieza de ropa en la pose T; `extra` = desplazamiento (dx, dy, dz) en el sistema de reposo de la pieza (lo usa el resolvedor). `desglose` (dict, opcional): se llena con
    {parte del cuerpo: vértices} de cada choque (la clave dice «(atraviesa)» para el cuerpo que la prenda cubre): quién choca con la prenda, sin cambiar lo que se cuenta."""
    cuerpo = [p for p in modelo.parts if p.name not in modelo.attach]
    Rg, tg = T[nom]
    if extra is not None:
        tg = tg + Rg @ np.asarray(extra, np.float64)
    v = pr.verts.astype(np.float64)
    h = len(v) // 2
    zf, zb = v[:h, 2], v[h:, 2]
    x0, y0 = int(v[:h, 0].min()), int(v[:h, 1].min())
    w, hh = int(v[:h, 0].max()) - x0 + 1, int(v[:h, 1].max()) - y0 + 1
    hi = np.full((hh, w), -np.inf)
    lo = np.full((hh, w), np.inf)
    xi = np.clip(np.floor(v[:h, 0]).astype(int) - x0, 0, w - 1)                       # la malla va por centros de celda: la celda de un punto es su parte entera
    yi = np.clip(np.floor(v[:h, 1]).astype(int) - y0, 0, hh - 1)
    propio = ~ex.get("_ajenos", {}).get(nom, np.zeros(2 * h, bool))[:h]          # solo los nodos de las celdas propias de la prenda (los del solape con la vecina son de ella)
    np.maximum.at(hi, (yi[propio], xi[propio]), np.maximum(zf, zb)[propio])      # varios nodos caen en la misma celda (los del borde se arriman): vale el intervalo más ancho
    np.minimum.at(lo, (yi[propio], xi[propio]), np.minimum(zf, zb)[propio])
    hi[np.isinf(hi)] = np.nan
    lo[np.isinf(lo)] = np.nan
    cubre = set(ex["piezas"][nom].get("cubre", []))
    vecinos = set()                                    # las articulaciones se solapan siempre: los huesos pegados a los que la prenda cubre o de los que cuelga no cuentan como «invasores»
    for b in list(cubre) + [modelo.attach[nom]]:
        vecinos |= {b, mesh3d.PARENT.get(b)} | {k for k, par in mesh3d.PARENT.items() if par == b}
    a_n = i_n = 0
    tol_i = tolerancia + 2.0        # dos cuerpos que se tocan (la mano apoyada en el casco) rozan a unos px; «invadir» es entrar más hondo que eso
    for pc in cuerpo:
        Rc, tc = T[pc.name]
        P = pc.verts.astype(np.float64) @ Rc.T + tc
        Q = (P - tg) @ Rg                                      # inversa de Rg (ortogonal)
        qx, qy = np.floor(Q[:, 0]).astype(int) - x0, np.floor(Q[:, 1]).astype(int) - y0
        ok = (qx >= 0) & (qx < w) & (qy >= 0) & (qy < hh)
        H = np.full(len(Q), np.nan)
        Lw = np.full(len(Q), np.nan)
        H[ok], Lw[ok] = hi[qy[ok], qx[ok]], lo[qy[ok], qx[ok]]
        dentro = ~np.isnan(H)
        aj = ex.get("_ajenos", {}).get(pc.name)
        if aj is not None and len(aj) == len(dentro):
            dentro &= ~aj
        if pc.name in cubre:
            n_ = int((dentro & ((Q[:, 2] > H + tolerancia) | (Q[:, 2] < Lw - tolerancia))).sum())
            a_n += n_
            if desglose is not None and n_:
                desglose[pc.name + " (atraviesa)"] = n_
        elif pc.name not in vecinos:
            n_ = int((dentro & (Q[:, 2] < H - tol_i) & (Q[:, 2] > Lw + tol_i)).sum())
            i_n += n_
            if desglose is not None and n_:
                desglose[pc.name] = n_
    return a_n, i_n


def penetraciones(modelo: Model, T: dict, ex: dict, *, tolerancia: float = 1.0, desglose: bool = False) -> dict:
    """Choques entre el cuerpo y la ropa en la pose T (se mide en el sistema de reposo de cada prenda). Dos clases, las dos tienen que dar 0:
    * `atraviesa`: un vértice del cuerpo que la prenda CUBRE asoma por fuera de su cáscara (dentro de su silueta, más allá de su cara de adelante o de atrás);
    * `invade`: un vértice de una parte que la prenda NO cubre (un brazo cruzado sobre el pecho, por ejemplo) queda dentro del volumen de la prenda.
    `tolerancia` (px de la retícula) absorbe el redondeo de comparar mallas sobre una rejilla de celdas; el control negativo (prenda hundida 3 px) da miles aun con esa tolerancia.
    Con `desglose`, cada prenda con choques trae `por_parte`: qué parte del cuerpo los causa (muchas veces el cuerpo ya se pisa a sí mismo en esa pose: dos muslos rígidos que se cruzan)."""
    por, at, inv = {}, 0, 0
    for pr in modelo.parts:
        if pr.name not in modelo.attach:
            continue
        d_ = {} if desglose else None
        a_n, i_n = _choques(modelo, pr, pr.name, T, ex, tolerancia, desglose=d_)
        por[pr.name] = {"atraviesa": a_n, "invade": i_n}
        if d_:
            por[pr.name]["por_parte"] = d_
        at += a_n
        inv += i_n
    return {"atraviesa": at, "invade": inv, "total": at + inv, "por_prenda": por}


def resolver(modelo: Model, T: dict, ex: dict, *, maximo: float = 24.0, tolerancia: float = 1.0) -> tuple:
    """Física de la tela por empuje: una prenda que choca con el cuerpo se corre en su eje z (hacia afuera, el desplazamiento más chico que la deja sin choques) y las demás piezas se vuelven a medir
    (el desplazamiento de una puede liberar o cargar a otra). -> (T nuevo, {pieza: dz}). Si no hay desplazamiento ≤ `maximo` que lo resuelva, la pieza queda en `sin_resolver`."""
    T2 = dict(T)
    mov = {}
    for _ in range(3):
        cambio = False
        for pr in modelo.parts:
            nom = pr.name
            if nom not in modelo.attach:
                continue
            Rg, tg = T2[nom]
            a_n, i_n = _choques(modelo, pr, nom, T2, ex, tolerancia)
            if a_n + i_n == 0:
                continue
            for dz in [k * 0.5 for k in range(1, int(maximo * 2) + 1)]:
                for sgn in (1.0, -1.0):
                    a2, i2 = _choques(modelo, pr, nom, T2, ex, tolerancia, extra=(0, 0, sgn * dz))
                    if a2 + i2 == 0:
                        T2[nom] = (Rg, tg + Rg @ np.array([0.0, 0.0, sgn * dz]))
                        mov[nom] = mov.get(nom, 0.0) + sgn * dz
                        cambio = True
                        break
                else:
                    continue
                break
        if not cambio:
            break
    pen = penetraciones(modelo, T2, ex, tolerancia=tolerancia)
    return T2, {"desplazamientos": mov, "sin_resolver": [k for k, v in pen["por_prenda"].items() if v["atraviesa"] + v["invade"] > 0], "restante": pen["total"]}


def informe(modelo: Model, ex: dict) -> dict:
    """Pincel completo: ningún texel de las piezas queda vacío o blanco fuera de la paleta, y cuánto es visto/inferido."""
    pal = None
    out = {}
    for p in modelo.parts:
        for lado, tex in (("frente", p.front), ("espalda", p.back)):
            a = tex[..., 3] > 0.05                                   # todo lo que la pieza pretende pintar (un alfa bajo es «sin pintar», no «no es de la pieza»)
            if not a.any():
                out[(p.name, lado)] = {"texels": 0}
                continue
            rgb = tex[..., :3][a]
            blanco = float(((rgb > 0.985).all(1)).mean())
            out[(p.name, lado)] = {"texels": int(a.sum()), "blancos": blanco, "vacios": float((tex[..., 3][a] < 0.99).mean())}
    return {f"{k[0]}:{k[1]}": v for k, v in out.items()}


# ------------------------------------------------------------------------------------------------------------------ cobertura
def cobertura(modelo: Model, T: dict, ex: dict, tam=None) -> dict:
    """Fracción del área proyectada (de frente) de cada hueso cubierto que queda BAJO su prenda, en la pose T. Una prenda despegada del hueso (que se queda quieta cuando el hueso se mueve) la baja:
    `penetraciones` no la ve (no hay cuerpo que atraviese lo que ya no está), esta medida sí."""
    import dataclasses

    H, W = ex["_prof"].shape
    tam = tam or (W, H)
    res = {}
    for nom, info in ex["piezas"].items():
        if info.get("tipo") != "ropa" or not info.get("cubre"):
            continue
        huesos = [h for h in info["cubre"] if any(p.name == h for p in modelo.parts)]
        if not huesos:
            continue
        cuerpo = dataclasses.replace(modelo, parts=[p for p in modelo.parts if p.name in huesos])
        prenda = dataclasses.replace(modelo, parts=[p for p in modelo.parts if p.name == nom])
        _, ab = mesh3d.render(cuerpo, T, size=tam, offset=(0, 0), yaw=0.0, mode="3d2d", supersample=1)
        _, ap = mesh3d.render(prenda, T, size=tam, offset=(0, 0), yaw=0.0, mode="3d2d", supersample=1)
        b = ab > 0.5
        res[nom] = float((b & (ap > 0.5)).sum() / max(1, b.sum()))
    return res


def texturas_incompletas(rep: dict, vacios: float = 0.02) -> list:
    """Caras de textura con texels vacíos (> `vacios`) o blancos fuera de la paleta: lo que `informe` tiene que poder atrapar."""
    return [k for k, v in rep.items() if v["texels"] and (v["vacios"] > vacios or v["blancos"] > 0)]


def origen_de_texturas(modelo: Model, ex: dict, umbral_copia: float = 0.05) -> dict:
    """Qué tanto del pincel es OBSERVADO y qué tanto inferido: los texels de FRENTE salen de la imagen (réplica); los de la ESPALDA salen de `_back_texture` (continuidad/simetría) y, si son una copia
    del frente (diferencia media < `umbral_copia` contra el frente, directo o espejado), quedan marcados «copia», no «pincelada». También cuenta el cuerpo tapado por la ropa que se completó."""
    piezas = {}
    f_tot = b_tot = b_copia = b_deriv = b_pelo = 0
    for p in modelo.parts:
        af, ab = p.front[..., 3] > 0.5, p.back[..., 3] > 0.5
        nf, nb = int(af.sum()), int(ab.sum())
        if not nb:
            continue
        deltas = []
        for fr in (p.front, p.front[:, ::-1]):
            m = (fr[..., 3] > 0.5) & ab
            if m.any():
                deltas.append(float(np.abs(fr[..., :3][m] - p.back[..., :3][m]).mean()))
        d = min(deltas) if deltas else 1.0
        copia = d < umbral_copia
        proc = "relleno_de_pelo" if p.name == "head" else "derivada_del_frente"      # `construir` llama a `_back_texture` SIN vista trasera: nada de la espalda es observado
        piezas[p.name] = {"frente": nf, "espalda": nb, "delta_espalda_vs_frente": d, "espalda_es_copia": bool(copia), "procedencia_espalda": proc}
        f_tot += nf
        b_tot += nb
        b_copia += nb if copia else 0
        b_deriv += nb if proc == "derivada_del_frente" else 0
        b_pelo += nb if proc == "relleno_de_pelo" else 0
    tot = max(1, f_tot + b_tot)
    return {"piezas": piezas, "texels_frente": f_tot, "texels_espalda": b_tot, "pct_observado_de_la_imagen": 100.0 * f_tot / tot, "pct_espalda": 100.0 * b_tot / tot,
            "pct_espalda_marcada_copia": 100.0 * b_copia / max(1, b_tot),
            "pct_espalda_derivada_del_frente": 100.0 * b_deriv / max(1, b_tot), "pct_espalda_relleno_de_pelo": 100.0 * b_pelo / max(1, b_tot), "pct_espalda_observada_de_una_vista_trasera": 0.0,
            "pct_de_todos_los_texels_inferidos": 100.0 * b_tot / tot, "pct_cuerpo_inferido_bajo_la_ropa": 100.0 * ex["inferidas_bajo_ropa"] / max(1, ex["cuerpo_celdas"])}


def poner(modelo: Model, delta: dict, ex: dict, mezclas=(0.5, 0.75, 1.0)) -> tuple:
    """Pose completa de la ropa: reparte lo suelto entre el torso y el hueso que cubre (`mezcla`; con el muslo muy adelantado 0,5 no alcanza y el dobladillo lo atraviesa), empuja con `resolver`
    y se queda con la mezcla que deja menos choques. -> (T, {"mezcla", "restante", "sin_resolver", "desplazamientos"})."""
    mejor = None
    for mz in mezclas:
        T = matrices(modelo, pose_relativa(modelo, delta), ex, mezcla=mz)
        T2, inf = resolver(modelo, T, ex)
        inf = {**inf, "mezcla": mz}
        if mejor is None or inf["restante"] < mejor[1]["restante"]:
            mejor = (T2, inf)
        if inf["restante"] == 0:
            break
    return mejor


def barrido_de_poses(modelo: Model, ex: dict, n: int = 30, semilla: int = 7, ang: float = 40.0, excluir=()) -> dict:
    """`n` poses sembradas (planas y con `pitch`, ángulos de hasta ±`ang`°): cuántas quedan sin choques tras `poner`. -> {"n", "limpias", "tasa", "malas": [pose, restante]}.
    `excluir`: huesos a los que no se les pide pose (los que la imagen no muestra, ver `construir(bloquear=)`)."""
    rng = np.random.default_rng(semilla)
    huesos = [h for h in mesh3d.BONES if h not in ("torso", "head", "pelvis") and h not in excluir]
    malas, limpias = [], 0
    for _ in range(n):
        d = {"pitch": {}}
        for h in rng.choice(huesos, size=min(len(huesos), int(rng.integers(2, 6))), replace=False):
            if rng.random() < 0.5:
                d[str(h)] = float(rng.uniform(-ang, ang))
            else:
                d["pitch"][str(h)] = float(rng.uniform(-ang, ang))
        _, inf = poner(modelo, d, ex)
        if inf["restante"] == 0:
            limpias += 1
        else:
            malas.append([d, inf["restante"]])
    return {"n": n, "limpias": limpias, "tasa": limpias / n, "malas": malas}
