"""Arma un modelo 3D a partir de lo que el alumno sabe: SU dibujo (hecho sin la referencia), los puntos del cuerpo que anotó y las piezas.

- Cuerpo: anatomía CC0 de MakeHuman con esqueleto, ajustada a los puntos y deformada en la vista para tener las proporciones observadas.
- Cabeza: la malla anatómica de la cabeza (cara real, no una bola), recortada a la silueta observada.
- Ropa, pelo, equipo y objetos: cada pieza se infla desde su silueta exacta y envuelve al cuerpo sin que este la atraviese.
- Texturas: el frente es el propio dibujo; lo que no se ve (espalda y costados) es INFERIDO y queda marcado.
Nada de esto abre la referencia."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy import ndimage as ndi
from scipy.interpolate import RBFInterpolator
from scipy.spatial import Delaunay, cKDTree

from ...pro3d import anatomia as A
from ...vision import color as C
from . import partes as P
from . import raster as R

CRUZ = ndi.generate_binary_structure(2, 1)
FRENTE = {"cinturon", "accesorio", "bufanda", "bolso", "ojos", "boca"}                         # relieve fino sobre lo que tienen debajo
ENVUELVEN = {"torso", "vestido", "pierna", "pelo", "capucha", "capa", "sombrero", "casco"}      # envuelven al cuerpo
RIGIDAS = {"sombrero", "casco", "bolso", "cinturon", "accesorio", "objeto", "calzado", "mano", "guante", "ojos", "boca", "pelo"}
ANCHO_MAX_ATLAS = 4096


# ---------------------------------------------------------------------------------------------- el cuerpo
@dataclass
class Cuerpo:
    a: dict
    cam: R.Camara
    V: np.ndarray                                   # vértices posados y deformados (mundo)
    cabeza: np.ndarray                              # huesos posados: posición de cada articulación (n,3)
    cola: np.ndarray
    error_px: dict
    s: float                                        # píxeles por decímetro


def _grupo(hueso: str) -> str:
    lado = hueso[-2:] if hueso.endswith((".L", ".R")) else ""
    if hueso.startswith(("upperarm", "lowerarm", "shoulder", "clavicle")):
        return "brazo" + lado
    if hueso.startswith(("wrist", "finger", "metacarpal")):
        return "mano" + lado
    if hueso.startswith(("upperleg", "lowerleg")):
        return "pierna" + lado
    if hueso.startswith(("foot", "toe")):
        return "pie" + lado
    if hueso.startswith(("root", "spine", "pelvis", "breast")):
        return "torso"
    return "cabeza"


def _puntos_para_ajuste(puntos: dict, figura: np.ndarray) -> dict:
    mapa = {"nariz": "nariz", "ojo_L": "ojo_i", "ojo_R": "ojo_d", "hombro_L": "hombro_i", "hombro_R": "hombro_d", "codo_L": "codo_i",
            "codo_R": "codo_d", "muneca_L": "muneca_i", "muneca_R": "muneca_d", "nudillo_L": "mano_i_9", "nudillo_R": "mano_d_9",
            "cadera_L": "cadera_i", "cadera_R": "cadera_d", "rodilla_L": "rodilla_i", "rodilla_R": "rodilla_d", "tobillo_L": "tobillo_i",
            "tobillo_R": "tobillo_d"}
    out = {}
    for k, v in mapa.items():
        if v in puntos and puntos[v][2] >= 0.3:
            out[k] = (puntos[v][0], puntos[v][1], float(min(2.0, 0.4 + puntos[v][2] * 2)))
    return out


def _escala(puntos: dict, top_y: float, pies_y: float) -> float:
    """Píxeles por decímetro: la mediana de varias medidas del cuerpo observado contra las mismas de la anatomía."""
    def p(n):
        return np.array(puntos[n][:2]) if n in puntos and puntos[n][2] >= 0.3 else None

    medidas = []
    for a_, b_, largo in (("hombro_i", "hombro_d", 3.1), ("hombro_i", "cadera_i", 4.6), ("hombro_d", "cadera_d", 4.6), ("ojo_i", "tobillo_i", 14.3),
                          ("ojo_d", "tobillo_d", 14.3)):
        pa, pb = p(a_), p(b_)
        if pa is not None and pb is not None:
            medidas.append(float(np.linalg.norm(pa - pb)) / largo)
    base = (pies_y - top_y) / 16.0
    return max(float(np.median(medidas)) if medidas else base, (pies_y - top_y) / 30.0, 0.5)


def ajustar_cuerpo(figura: np.ndarray, puntos: dict, *, s: float | None = None, pies_y: float | None = None, piernas: float = 1.0) -> Cuerpo:
    """Cámara a partir del tamaño observado, pose por mínimos cuadrados y una deformación suave en la vista (TPS) que iguala las proporciones.
    `s`, `pies_y` y `piernas` (largo relativo de las piernas) se dan cuando la figura está cortada y hay que completar lo que falta."""
    h, w = figura.shape
    a = A.cargar()
    refs_extra = {"rodilla_L": ("h", "lowerleg01.L"), "rodilla_R": ("h", "lowerleg01.R"), "tobillo_L": ("h", "foot.L"), "tobillo_R": ("h", "foot.R")}
    obs = _puntos_para_ajuste(puntos, figura)
    ys, xs = np.nonzero(figura)
    pies_y = float(ys.max()) if pies_y is None else float(pies_y)
    top_y = float(ys.min())
    s = _escala(puntos, top_y, pies_y) if s is None else float(s)
    cadera = [puntos[n][0] for n in ("cadera_i", "cadera_d") if n in puntos and puntos[n][2] >= 0.3]
    cx = float(np.mean(cadera)) if cadera else float(xs.mean())
    f = 3.0 * h
    suelo = 0.03 - 8.22 * piernas                                            # altura de los pies de la anatomía (con las piernas escaladas)
    cam = R.Camara(f=f, dist=f / s, x=(w / 2 - cx) / s, y=(pies_y - h / 2) / s + suelo, size=(w, h))
    cam_fit = {"f": f, "dist": cam.dist, "x": cam.x, "y": cam.y, "size": [w, h]}
    viejos_refs = A.puntos_de_referencia

    def refs(an):
        d = viejos_refs(an)
        d.update(refs_extra)
        return d

    # la pose 3D se busca con el torso y los brazos; las piernas quedan derechas (de una sola vista, flexionarlas en profundidad
    # sería inventar) y la deformación en la vista iguala después sus proporciones
    obs_pose = {k: v for k, v in obs.items() if not k.startswith(("rodilla", "tobillo"))}
    A.puntos_de_referencia = refs
    try:
        aj = A.ajustar(a, obs_pose, cam_fit, yaw0=0.0, iteraciones=80, erguido=0.25)
    finally:
        A.puntos_de_referencia = viejos_refs
    M = A.matrices(a, aj["pose"], aj["root"], aj["root_t"])
    V = A.deformar(a, M)
    cab = np.array([M[i][:, :3] @ a["head"][i] + M[i][:, 3] for i in range(len(a["bones"]))])
    col = np.array([M[i][:, :3] @ a["tail"][i] + M[i][:, 3] for i in range(len(a["bones"]))])
    if abs(piernas - 1.0) > 1e-3:                                            # piernas más cortas o largas que la anatomía (estilo)
        grupos = np.array([_grupo(b) for b in a["bones"]])
        es = np.array([g.startswith(("pierna", "pie")) for g in grupos])
        yc = float(np.mean([cab[a["index"][b]][1] for b in ("upperleg01.L", "upperleg01.R")]))
        peso = (a["bw"] * es[a["bi"]]).sum(1)
        V = V.copy()
        V[:, 1] = V[:, 1] + peso * (piernas - 1.0) * np.minimum(V[:, 1] - yc, 0.0)
        for X in (cab, col):
            X[es, 1] = yc + (X[es, 1] - yc) * piernas
    # deformación en la vista: lo que la pose no explica (proporciones del estilo: cabeza grande, piernas cortas…)
    todos = refs(a)
    nombres = [n for n in obs if n in todos]
    P3 = np.array([A.mundo(a, M, todos[n]) for n in nombres]) if nombres else np.zeros((0, 3))
    if len(nombres) >= 3:
        de, _ = cam.proyectar(P3)
        a_ = np.array([obs[n][:2] for n in nombres])
        marco = np.array([[x, y] for x in (-w * 0.3, w / 2, w * 1.3) for y in (-h * 0.3, h / 2, h * 1.3) if not (x == w / 2 and y == h / 2)])
        ctrl = np.concatenate([de, marco])
        desp = np.concatenate([a_ - de, np.zeros_like(marco)])
        tps = RBFInterpolator(ctrl, desp, kernel="thin_plate_spline", smoothing=2.0)

        def mover(X):
            uv, _ = cam.proyectar(X)
            return cam.desproyectar(uv + tps(uv), X[:, 2])

        V, cab, col = mover(V), mover(cab), mover(col)
    proj, _ = cam.proyectar(np.array([A.mundo(a, M, todos[n]) for n in nombres])) if nombres else (np.zeros((0, 2)), None)
    err = {n: round(float(np.linalg.norm(proj[i] - np.array(obs[n][:2]))), 2) for i, n in enumerate(nombres)}
    return Cuerpo(a, cam, V, cab, col, err, s)


def profundidades(V: np.ndarray, F: np.ndarray, cam: R.Camara) -> tuple:
    """Profundidad en Z del mundo de la cara más cercana y de la más lejana en cada píxel (NaN donde no hay)."""
    w, h = cam.size
    uv, z = cam.proyectar(V)
    p, t, b = R._fragmentos(uv[F], w, h)
    cerca = np.full(w * h, np.inf)
    lejos = np.full(w * h, -np.inf)
    if len(p):
        zf = 1.0 / (b / z[F[t]]).sum(1)
        np.minimum.at(cerca, p, zf)
        np.maximum.at(lejos, p, zf)
    frente = np.where(np.isfinite(cerca), cam.dist - cerca, np.nan).reshape(h, w)
    atras = np.where(np.isfinite(lejos), cam.dist - lejos, np.nan).reshape(h, w)
    return frente, atras


def _rellenar(m: np.ndarray, defecto: float) -> np.ndarray:
    hay = ~np.isnan(m)
    if not hay.any():
        return np.full(m.shape, defecto)
    _, (iy, ix) = ndi.distance_transform_edt(~hay, return_indices=True)
    return m[iy, ix]


def _triangulos(caras: np.ndarray) -> np.ndarray:
    return np.concatenate([caras[:, [0, 1, 2]], caras[:, [0, 2, 3]]])


# ---------------------------------------------------------------------------------------------- inflar una silueta
def malla_de_silueta(mask: np.ndarray, paso: int = 1) -> tuple:
    """Malla de la silueta sobre la grilla de píxeles (cubre exactamente sus píxeles): (puntos (n,2), triángulos, es_borde).
    `paso` > 1 agrupa píxeles (para exportar más liviano); el borde se suaviza menos de medio píxel."""
    h, w = mask.shape
    if paso > 1:
        hh, ww = -(-h // paso), -(-w // paso)
        relleno = np.zeros((hh * paso, ww * paso), bool)
        relleno[:h, :w] = mask
        mask = relleno.reshape(hh, paso, ww, paso).mean((1, 3)) >= 0.5
        h, w = mask.shape
    celdas = np.argwhere(mask)
    if not len(celdas):
        return np.zeros((0, 2)), np.zeros((0, 3), int), np.zeros(0, bool)
    esquina = -np.ones((h + 1, w + 1), np.int64)
    usadas = np.zeros((h + 1, w + 1), bool)
    for dy in (0, 1):
        for dx in (0, 1):
            usadas[celdas[:, 0] + dy, celdas[:, 1] + dx] = True
    ys, xs = np.nonzero(usadas)
    esquina[ys, xs] = np.arange(len(ys))
    pts = np.stack([xs, ys], 1).astype(np.float64)
    a = esquina[celdas[:, 0], celdas[:, 1]]
    b = esquina[celdas[:, 0], celdas[:, 1] + 1]
    c = esquina[celdas[:, 0] + 1, celdas[:, 1] + 1]
    d = esquina[celdas[:, 0] + 1, celdas[:, 1]]
    tri = np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, d], 1)])
    pad = np.pad(mask, 1)
    vecinos = pad[ys, xs].astype(int) + pad[ys + 1, xs] + pad[ys, xs + 1] + pad[ys + 1, xs + 1]
    borde = vecinos < 4
    # suavizado del contorno: hacia el promedio de los vecinos de borde, como mucho 0,35 px
    aristas = np.concatenate([tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]])
    aristas = np.sort(aristas, 1)
    u, cuenta = np.unique(aristas, axis=0, return_counts=True)
    de_borde = u[cuenta == 1]
    suma, n = np.zeros_like(pts), np.zeros(len(pts))
    for i, j in ((0, 1), (1, 0)):
        np.add.at(suma, de_borde[:, i], pts[de_borde[:, j]])
        np.add.at(n, de_borde[:, i], 1)
    mover = n > 0
    delta = np.clip(suma[mover] / n[mover, None] - pts[mover], -0.35, 0.35)
    pts[mover] += delta * 0.7
    return pts * paso, tri, borde


def grosor_de(mask: np.ndarray, pendiente: float = 1.6) -> np.ndarray:
    """Media profundidad (px) de un volumen redondeado. En el borde la pendiente está limitada: el resto es la pared lateral, con textura propia
    (así al girar no aparecen rayas de un píxel estirado)."""
    d = ndi.distance_transform_edt(np.pad(mask, 1))[1:-1, 1:-1]
    r = ndi.uniform_filter(ndi.maximum_filter(d, size=int(max(3, 2 * d.max() + 1))), 5)
    r = np.maximum(r, d)
    circ = np.sqrt(np.clip(d * (2 * r - d), 0, None))
    borde = np.minimum(3.0, 0.35 * r)
    return np.where(mask, np.maximum(np.minimum(circ, borde + pendiente * d), borde), 0.0)


def _llenar(campo: np.ndarray, mask: np.ndarray) -> np.ndarray:
    _, (iy, ix) = ndi.distance_transform_edt(~mask, return_indices=True)
    return campo[iy, ix]


def _suavizar(campo: np.ndarray, mask: np.ndarray, sigma: float = 1.5) -> np.ndarray:
    peso = ndi.gaussian_filter(mask.astype(np.float64), sigma)
    return np.where(mask, ndi.gaussian_filter(np.where(mask, campo, 0.0), sigma) / np.maximum(peso, 1e-9), campo)


def _profundidad_pieza(mask: np.ndarray, clase: str, s: float, z0: np.ndarray, z_f: np.ndarray, z_b: np.ndarray, hecho: np.ndarray) -> tuple:
    """(frente, atrás) en Z del mundo para cada píxel de la pieza, sin saltos: la ropa envuelve al cuerpo y lo de encima queda delante."""
    prof = grosor_de(mask) / s * 0.85
    centro = np.full(z0.shape, float(np.median(z0[mask]))) if clase == "objeto" else z0
    debajo = np.where(np.isnan(hecho), -1e9, hecho)
    debajo = np.where(mask, ndi.maximum_filter(debajo, 3), -1e9)
    hay = debajo > -1e8
    if clase in FRENTE:
        base = np.where(hay, debajo, centro)
        if hay.any():
            base = np.where(hay, debajo, _llenar(np.where(hay, debajo, 0.0), hay))
        base = _suavizar(base, mask, 1.0)
        zf, zb = base + 0.08 + np.minimum(prof, 0.25), base - 0.05
        zf = np.where(hay, np.maximum(zf, debajo + 0.1), zf)
    elif clase in ENVUELVEN:
        pide_f = np.where(np.isnan(z_f), -1e9, z_f + 0.12)
        pide_b = np.where(np.isnan(z_b), 1e9, z_b - 0.12)
        zf = _suavizar(np.maximum(centro + prof, ndi.maximum_filter(pide_f, 5)), mask)
        zb = _suavizar(np.minimum(centro - prof, ndi.minimum_filter(pide_b, 5)), mask)
        zf, zb = np.maximum(zf, pide_f), np.minimum(zb, pide_b)
    else:
        zf, zb = centro + prof, centro - prof
        if hay.any():                                       # lo que va encima queda claramente delante (sin peleas de profundidad)
            zf = np.maximum(zf, _suavizar(np.where(hay, debajo + 0.12, zf), mask))
            zf = np.where(hay, np.maximum(zf, debajo + 0.1), zf)
            zb = np.minimum(zb, zf - 0.02)
    return _llenar(zf, mask), _llenar(zb, mask)


def _aristas_de_borde(tri: np.ndarray) -> np.ndarray:
    ar = np.concatenate([tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]])
    _, idx, cuenta = np.unique(np.sort(ar, 1), axis=0, return_index=True, return_counts=True)
    return ar[idx[cuenta == 1]]


def _normales_adentro(pts: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """Para cada punto del borde, la dirección (en la imagen) hacia adentro de la silueta."""
    gy, gx = np.gradient(ndi.gaussian_filter(np.pad(mask, 2).astype(np.float64), 1.5))
    coords = [pts[:, 1] + 1.5, pts[:, 0] + 1.5]
    n = np.stack([ndi.map_coordinates(gx, coords, order=1), ndi.map_coordinates(gy, coords, order=1)], 1)
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)


def _hacia_adentro(pts: np.ndarray, tri: np.ndarray, mask: np.ndarray, dist: float) -> np.ndarray:
    borde = np.unique(_aristas_de_borde(tri))
    out = pts.copy()
    out[borde] += _normales_adentro(pts[borde], mask) * dist
    return out


def _paredes(cam: R.Camara, pts: np.ndarray, tri: np.ndarray, zf: np.ndarray, zb: np.ndarray, mask: np.ndarray, s: float, atlas, org, ancho) -> tuple:
    """Une el frente con la espalda por el borde. De frente no se ven (quedan de canto); al girar muestran el material de adentro de la pieza
    enrollado hacia el costado. -> (vértices, UV, caras, índice del vértice de origen)."""
    aristas = _aristas_de_borde(tri)
    borde = np.unique(aristas)
    pos = -np.ones(len(pts), np.int64)
    pos[borde] = np.arange(len(borde))
    n = _normales_adentro(pts[borde], mask)
    nucleo = ndi.binary_erosion(mask, structure=CRUZ)
    if not nucleo.any():
        nucleo = mask
    _, (iy, ix) = ndi.distance_transform_edt(~nucleo, return_indices=True)
    h, w = mask.shape

    def adentro(dist):
        q = pts[borde] + n * dist[:, None]
        ij = np.clip(np.floor(q).astype(int), 0, [w - 1, h - 1])
        fuera = ~nucleo[ij[:, 1], ij[:, 0]]
        q[fuera] = np.stack([ix[ij[fuera, 1], ij[fuera, 0]] + 0.5, iy[ij[fuera, 1], ij[fuera, 0]] + 0.5], 1)
        return q

    hondo = np.minimum((zf[borde] - zb[borde]) * s, 14.0)
    UV = np.concatenate([_uv(adentro(np.full(len(borde), 2.0)), atlas, org, ancho, True), _uv(adentro(2.0 + hondo), atlas, org, ancho, True)])
    V = np.concatenate([cam.desproyectar(pts[borde], zf[borde]), cam.desproyectar(pts[borde], zb[borde])])
    m = len(borde)
    i, j = pos[aristas[:, 0]], pos[aristas[:, 1]]
    F = np.concatenate([np.stack([i, j + m, j], 1), np.stack([i, i + m, j + m], 1)])
    return V, UV, F, np.concatenate([borde, borde])


# ---------------------------------------------------------------------------------------------- texturas
def _extender(img: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """Fuera de la silueta, el color del píxel propio más cercano (sin sangrado del fondo)."""
    if not mask.any():
        return img
    _, (iy, ix) = ndi.distance_transform_edt(~mask, return_indices=True)
    return img[iy, ix]


def _inferido(frente: np.ndarray, mask: np.ndarray, clase: str, color_pelo) -> np.ndarray:
    """La espalda y los costados: el mismo material, sin los rasgos del frente. INFERIDO."""
    m = mask[:, ::-1]
    base = frente[:, ::-1].astype(np.float32)
    lado = int(max(3, min(15, min(mask.shape) // 3)) | 1)
    liso = np.stack([ndi.median_filter(base[..., c], size=lado) for c in range(3)], -1)
    if clase in ("cara", "ojos", "boca") and color_pelo is not None:
        liso[:] = color_pelo
    rng = np.random.default_rng(11)
    grano = ndi.gaussian_filter(rng.standard_normal(m.shape), 1.0)[..., None] * 9.0
    return np.clip((liso * 0.9 + grano), 0, 255).astype(np.uint8)


def _atlas(img: np.ndarray, mask: np.ndarray, clase: str, color_pelo, alfa_frente: np.ndarray | None = None) -> tuple:
    """Textura [frente | atrás] de una pieza. -> (RGBA, (x0, y0), ancho del recorte)."""
    ys, xs = np.nonzero(mask)
    x0, y0 = max(0, xs.min() - 3), max(0, ys.min() - 3)
    x1, y1 = min(mask.shape[1], xs.max() + 4), min(mask.shape[0], ys.max() + 4)
    sub, msub = img[y0:y1, x0:x1], mask[y0:y1, x0:x1]
    frente = _extender(sub, msub)
    atras = _inferido(frente, msub, clase, color_pelo)[:, ::-1]                 # mismo sistema de coordenadas que el frente
    ancho = x1 - x0
    rgb = np.concatenate([frente, atras], 1)
    alfa = np.full(rgb.shape[:2], 255, np.uint8)
    if alfa_frente is not None:
        alfa[:, :ancho] = np.where(alfa_frente[y0:y1, x0:x1], 255, 0)
    return np.dstack([rgb, alfa]), (x0, y0), ancho


def _nucleo(mask: np.ndarray, atlas: np.ndarray, origen: tuple, ancho: int) -> np.ndarray:
    """El interior de la pieza en el recorte del frente del atlas (sin el borde de un píxel, mezclado con el fondo del dibujo)."""
    x0, y0 = origen
    return ndi.binary_erosion(mask[y0:y0 + atlas.shape[0], x0:x0 + ancho], structure=np.ones((3, 3), bool))


def bordes_limpios(mallas: list) -> list:
    """Para mirar desde otros ángulos, animar y exportar: el borde de cada pieza toma el color de adentro (sin el halo del fondo).
    La vista de la referencia usa la textura exacta."""
    hechas: dict = {}
    out = []
    for m in mallas:
        nucleo = m.extra.get("nucleo")
        if nucleo is None or not nucleo.any():
            out.append(m)
            continue
        if id(m.tex) not in hechas:
            h, w = nucleo.shape
            tex = m.tex.copy()
            _, (iy, ix) = ndi.distance_transform_edt(~nucleo, return_indices=True)
            tex[:h, :w, :3] = tex[:h, :w, :3][iy, ix]
            hechas[id(m.tex)] = tex
        out.append(R.Malla(m.V, m.F, m.UV, hechas[id(m.tex)], m.nombre, m.extra))
    return out


def _uv(pts: np.ndarray, atlas: np.ndarray, origen: tuple, ancho: int, atras: bool) -> np.ndarray:
    h, w = atlas.shape[:2]
    u = pts[:, 0] - origen[0] + (ancho if atras else 0)
    v = pts[:, 1] - origen[1]
    return np.stack([u / w, v / h], 1)


# ---------------------------------------------------------------------------------------------- pesos del esqueleto
def _pesos(cuerpo: Cuerpo, pts: np.ndarray, mask: np.ndarray, clase: str, uv_cuerpo: np.ndarray, ids_cuerpo: np.ndarray) -> tuple:
    """Cada vértice de la pieza sigue a los huesos del cuerpo que tiene debajo (o a uno solo si es rígida)."""
    a = cuerpo.a
    grupos = np.array([_grupo(b) for b in a["bones"]])
    dom = a["bi"][ids_cuerpo, 0]
    ij = np.clip(np.floor(uv_cuerpo).astype(int), 0, [mask.shape[1] - 1, mask.shape[0] - 1])
    debajo = mask[ij[:, 1], ij[:, 0]]
    if clase in ("cara", "pelo", "sombrero", "casco", "ojos", "boca"):
        permitidos = {"cabeza"}
    else:
        g, n = np.unique(grupos[dom[debajo]], return_counts=True) if debajo.any() else (np.array([]), np.array([]))
        permitidos = {str(k) for k, v in zip(g, n) if v >= 0.12 * n.sum()} if len(g) else set()
    cand = np.nonzero(np.isin(grupos[dom], list(permitidos)))[0] if permitidos else np.arange(len(ids_cuerpo))
    if not len(cand):
        cand = np.arange(len(ids_cuerpo))
    if clase in RIGIDAS:
        votos = dom[cand[debajo[cand]]] if debajo[cand].any() else dom[cand[cKDTree(uv_cuerpo[cand]).query(pts.mean(0)[None], k=20)[1][0]]]
        hueso = int(np.bincount(votos).argmax())
        if clase in ("pelo", "sombrero", "casco", "ojos", "boca"):
            hueso = a["index"]["head"]
        bi = np.zeros((len(pts), 4), np.int32)
        bw = np.zeros((len(pts), 4), np.float32)
        bi[:, 0], bw[:, 0] = hueso, 1.0
        return bi, bw
    arbol = cKDTree(uv_cuerpo[cand])
    dist, idx = arbol.query(pts, k=min(8, len(cand)))
    dist, idx = np.atleast_2d(dist), np.atleast_2d(idx)
    peso = 1.0 / (dist + 0.5) ** 2
    acum = np.zeros((len(pts), len(a["bones"])), np.float32)
    for k in range(idx.shape[1]):
        v = ids_cuerpo[cand[idx[:, k]]]
        for j in range(4):
            np.add.at(acum, (np.arange(len(pts)), a["bi"][v, j]), peso[:, k] * a["bw"][v, j])
    orden = np.argsort(-acum, axis=1)[:, :4]
    bw = np.take_along_axis(acum, orden, 1)
    return orden.astype(np.int32), (bw / np.maximum(bw.sum(1, keepdims=True), 1e-9)).astype(np.float32)


# ---------------------------------------------------------------------------------------------- la escena
@dataclass
class Escena:
    cam: R.Camara
    mallas: list                                     # R.Malla con extra: bi, bw, clase, es
    huesos: dict                                     # {"nombres", "padre", "cabeza" (n,3), "cola" (n,3)}
    informe: dict = field(default_factory=dict)


def rellenar_por_filas(img: np.ndarray, tapado: np.ndarray) -> np.ndarray:
    """Detrás del personaje: cada fila se completa uniendo los colores de sus costados, con el grano del resto del fondo."""
    out = img.astype(np.float32).copy()
    libre = ~tapado
    cols = np.arange(img.shape[1])
    suave = ndi.uniform_filter(np.where(libre[..., None], out, 0), (1, 9, 1))
    peso = ndi.uniform_filter(libre.astype(np.float32), (1, 9))
    suave = suave / np.maximum(peso[..., None], 1e-6)
    filas_vacias = []
    for y in range(img.shape[0]):
        if not tapado[y].any():
            continue
        if not libre[y].any():
            filas_vacias.append(y)
            continue
        for c in range(3):
            out[y, tapado[y], c] = np.interp(cols[tapado[y]], cols[libre[y]], suave[y, libre[y], c])
    if filas_vacias:
        llenas = [y for y in range(img.shape[0]) if y not in set(filas_vacias)]
        for y in filas_vacias:
            out[y] = out[min(llenas, key=lambda q: abs(q - y))] if llenas else out[y]
    grano = (img.astype(np.float32) - ndi.uniform_filter(img.astype(np.float32), (5, 5, 1)))[libre]
    if len(grano):
        rng = np.random.default_rng(5)
        out[tapado] += grano[rng.integers(0, len(grano), int(tapado.sum()))]
    return np.clip(np.rint(out), 0, 255).astype(np.uint8)


def _es_fondo(img: np.ndarray, figura: np.ndarray) -> np.ndarray:
    """Píxeles que son casi puro fondo (el de su fila, sin el grano): un hueco angosto entre dos piezas no se rellena."""
    fondo = rellenar_por_filas(img, ndi.binary_dilation(figura, iterations=3))
    a_ = C.rgb_to_oklab(img.astype(np.float32) / 255.0)
    b_ = C.rgb_to_oklab(ndi.gaussian_filter(fondo.astype(np.float32), (1.0, 1.0, 0)) / 255.0)
    return np.linalg.norm(a_ - b_, axis=-1) < 0.04


def _fondo(img: np.ndarray, figura: np.ndarray, fondo_limpio: np.ndarray | None, cam: R.Camara, z_pared: float, s: float) -> list:
    """Pared y piso: la imagen de fondo proyectada (lo tapado por el personaje es inferido), con margen para poder girar la cámara."""
    h, w = figura.shape
    tapado = ndi.binary_dilation(figura, iterations=3)
    limpio = rellenar_por_filas(img, tapado)
    # la unión del piso y la pared: la fila de abajo donde el color cambia de golpe en las columnas sin personaje
    libres = ~tapado.any(0)
    perfil = limpio[:, libres if libres.sum() > 4 else np.ones(w, bool)].astype(float).mean(1)
    salto = np.abs(np.diff(perfil, axis=0)).sum(1)
    ys = np.nonzero(figura.any(1))[0]
    desde = int(h * 0.55)
    v_union = int(desde + np.argmax(salto[desde:])) + 1 if h - desde > 3 and salto[desde:].max() > 12 else int(min(h - 2, ys.max() - (ys.max() - ys.min()) * 0.04))
    margen = int(max(w, h))
    grande = np.pad(limpio, ((margen, margen), (margen, margen), (0, 0)), mode="reflect")
    tex = np.dstack([grande, np.full(grande.shape[:2], 255, np.uint8)])
    Hh, Ww = grande.shape[:2]

    def quad(uv_img, Z, nombre, n=(1, 1)):
        """Rectángulo en la vista, subdividido en 3D: cada vértice se proyecta a su píxel exacto (una sola cara grande deformaría la textura)."""
        uv_img = np.asarray(uv_img, float)
        esq = cam.desproyectar(uv_img, np.asarray(Z, float))
        a_, b_, c_, d_ = esq
        tx, ty = np.linspace(0, 1, n[0] + 1), np.linspace(0, 1, n[1] + 1)
        V = np.array([(a_ * (1 - x) + b_ * x) * (1 - y) + (d_ * (1 - x) + c_ * x) * y for y in ty for x in tx])
        pant, _ = cam.proyectar(V)
        UV = np.stack([(pant[:, 0] + margen) / Ww, (pant[:, 1] + margen) / Hh], 1)
        F = []
        for j in range(n[1]):
            for i in range(n[0]):
                k = j * (n[0] + 1) + i
                F += [[k, k + 1, k + n[0] + 2], [k, k + n[0] + 2, k + n[0] + 1]]
        return R.Malla(V, np.array(F), UV, tex, nombre, {"clase": "fondo", "inferida": float(tapado.mean())})

    X0, X1 = -margen * 0.98, w + margen * 0.98
    pared = quad([[X0, -margen * 0.98], [X1, -margen * 0.98], [X1, v_union], [X0, v_union]], [z_pared] * 4, "pared")
    cerca = min(cam.dist * 0.6, 12.0)
    piso = quad([[X0, v_union], [X1, v_union], [X1, h + margen * 0.98], [X0, h + margen * 0.98]], [z_pared, z_pared, cerca, cerca], "piso", n=(24, 48))
    return [pared, piso]


def construir(img: np.ndarray, figura: np.ndarray, puntos: dict, *, vistas: list | None = None, fondo_limpio: np.ndarray | None = None,
              mapa: np.ndarray | None = None, usar_sam: bool = True, paso_malla: int = 1) -> Escena:
    """`img`: el dibujo del alumno. `vistas`: partes que vieron los ojos [(nombre_en, es, máscara)]. -> Escena."""
    img = np.asarray(img, np.uint8)[..., :3]
    h, w = figura.shape
    cuerpo = ajustar_cuerpo(figura, puntos)
    cam, a, s = cuerpo.cam, cuerpo.a, cuerpo.s
    # la silueta incluye el píxel de borde suavizado: así la vista de referencia queda igual
    borde = np.abs(img.astype(int) - _extender(img, ~ndi.binary_dilation(figura, iterations=3)).astype(int)).sum(-1) > 18
    fig_borde = ndi.binary_dilation(figura, structure=CRUZ) & (figura | (borde & ~_es_fondo(img, figura)))
    if mapa is None:
        mapa = P.segmentar(img, figura, usar_sam=usar_sam)
    if fig_borde.any():
        _, (iy, ix) = ndi.distance_transform_edt(mapa < 0, return_indices=True)
        mapa = np.where(fig_borde & (mapa < 0), mapa[iy, ix], mapa)
    piezas = P.nombrar(img, mapa, puntos, vistas)
    caras = _triangulos(a["f_body"])
    z_f, z_b = profundidades(cuerpo.V, caras, cam)
    z0 = _rellenar((z_f + z_b) / 2, 0.0)
    uv_c, _ = cam.proyectar(cuerpo.V)
    ids_c = np.unique(caras)
    uv_cuerpo = uv_c[ids_c]
    color_pelo = next((p["color"] for p in piezas if p["clase"] == "pelo"), None) or next((p["color"] for p in piezas if p["clase"] == "sombrero"), None)
    frente_hecho = np.full((h, w), np.nan)
    mallas: list = []

    def orden(p):
        return (p["clase"] in FRENTE, p["clase"] in ("objeto", "mano", "guante"), -p["area"])

    cabeza_clases = {"cara", "ojos", "boca"}
    mascara_cara = np.zeros((h, w), bool)
    for p in piezas:
        if p["clase"] in cabeza_clases or (p["clase"] == "piel" and p["bbox"][3] < h * 0.35):
            mascara_cara |= mapa == p["id"]
    if mascara_cara.sum() > 20:
        mallas += _cabeza(cuerpo, img, mascara_cara, puntos, color_pelo, frente_hecho)
        piezas = [p for p in piezas if not (p["clase"] in cabeza_clases or (p["clase"] == "piel" and p["bbox"][3] < h * 0.35))]
    for p in sorted(piezas, key=orden):
        mask = mapa == p["id"]
        clase = p["clase"]
        mask = mask | (ndi.binary_dilation(mask, structure=np.ones((3, 3), bool)) & (mapa >= 0))      # montan 1 px: sin costuras
        if clase in ENVUELVEN:                                              # lo que se apoya encima no deja un agujero debajo
            encima = np.zeros_like(mask)
            for q in piezas:
                if q["clase"] in FRENTE:
                    encima |= mapa == q["id"]
            mask = mask | (ndi.binary_closing(mask, structure=CRUZ, iterations=6) & encima)
        base_img = img
        tapada = mask & (mapa != p["id"]) & ~ndi.binary_dilation(mapa == p["id"], structure=np.ones((3, 3), bool))
        if tapada.any():
            base_img = np.where(tapada[..., None], _extender(img, mapa == p["id"]), img)
        pts, tri, _borde = malla_de_silueta(mask, paso=paso_malla)
        if not len(tri):
            continue
        campo_f, campo_b = _profundidad_pieza(mask, clase, s, z0, z_f, z_b, frente_hecho)
        coords = [pts[:, 1] - 0.5, pts[:, 0] - 0.5]
        zf = ndi.map_coordinates(campo_f, coords, order=1, mode="nearest")
        zb = np.minimum(ndi.map_coordinates(campo_b, coords, order=1, mode="nearest"), zf - 0.02)
        atlas, org, ancho = _atlas(base_img, mask, clase, color_pelo)
        n = len(pts)
        Vp, UVp, Fp, de = _paredes(cam, pts, tri, zf, zb, mask, s, atlas, org, ancho)
        V = np.concatenate([cam.desproyectar(pts, zf), cam.desproyectar(pts, zb), Vp])
        pts_uv = _hacia_adentro(pts, tri, mask, 0.6)            # la espalda no toma el halo del fondo que hay en el borde del dibujo
        UV = np.concatenate([_uv(pts, atlas, org, ancho, False), _uv(pts_uv, atlas, org, ancho, True), UVp])
        F = np.concatenate([tri, tri[:, ::-1] + n, Fp + 2 * n])
        bi, bw = _pesos(cuerpo, pts, mask, clase, uv_cuerpo, ids_c)
        nombre = f"{p['es']}_{p['id']}"
        mallas.append(R.Malla(V, F, UV, atlas, nombre, {"clase": clase, "es": p["es"], "bi": np.concatenate([bi, bi, bi[de]]),
                                                        "bw": np.concatenate([bw, bw, bw[de]]), "inferida": 0.5, "area": p["area"],
                                                        "nucleo": _nucleo(mask, atlas, org, ancho)}))
        fr, _ = profundidades(V, F, cam)
        frente_hecho = np.where(~np.isnan(fr) & (np.isnan(frente_hecho) | (fr > np.nan_to_num(frente_hecho, nan=-1e9))), fr, frente_hecho)
    z_pared = float(np.nanmin(z_b)) - 3.0 if not np.isnan(z_b).all() else -6.0
    mallas = _fondo(img, figura, fondo_limpio, cam, z_pared, s) + mallas
    huesos = {"nombres": a["bones"], "padre": [int(v) for v in a["parent"]], "cabeza": cuerpo.cabeza, "cola": cuerpo.cola}
    informe = {"px_por_dm": round(float(s), 3), "ajuste_px": cuerpo.error_px,
               "piezas": [{"nombre": m.nombre, "clase": m.extra["clase"], "triangulos": int(len(m.F))} for m in mallas],
               "inferido": "todo lo que no se ve desde la cámara de la referencia (espalda, costados, lo tapado)"}
    return Escena(cam, mallas, huesos, informe)


def _cabeza(cuerpo: Cuerpo, img: np.ndarray, mask: np.ndarray, puntos: dict, color_pelo, frente_hecho: np.ndarray) -> list:
    """La cabeza anatómica, llevada a los puntos de la cara observados y encajada en la silueta de la piel."""
    a, cam = cuerpo.a, cuerpo.cam
    h, w = mask.shape
    grupos = np.array([_grupo(b) for b in a["bones"]])
    es_cab = grupos[a["bi"][:, 0]] == "cabeza"
    caras = a["f_body"]
    caras = caras[es_cab[caras].all(1)]
    tri = _triangulos(caras)
    usados = np.unique(tri)
    nuevo = -np.ones(len(a["V"]), int)
    nuevo[usados] = np.arange(len(usados))
    tri = nuevo[tri]
    V = cuerpo.V[usados].copy()
    uv, z = cam.proyectar(V)
    # similitud + estiramiento que lleva los puntos anatómicos de la cara a los observados
    refs = A.puntos_de_la_cara(a)
    pares = {"nariz": 30, "menton": 8, "ojo_ext_R": 36, "ojo_int_R": 39, "ojo_int_L": 42, "ojo_ext_L": 45, "comisura_R": 48, "comisura_L": 54,
             "aleta_R": 31, "aleta_L": 35}
    de, a_ = [], []
    for n, k in pares.items():
        kp = f"cara_{k}"
        if kp in puntos and puntos[kp][2] >= 0.3 and nuevo[refs[n]] >= 0:
            de.append(uv[nuevo[refs[n]]])
            a_.append(puntos[kp][:2])
    if len(de) >= 4:
        de, a_ = np.array(de), np.array(a_)
        for eje in (0, 1):
            A_ = np.stack([de[:, eje], np.ones(len(de))], 1)
            k, b = np.linalg.lstsq(A_, a_[:, eje], rcond=None)[0]
            k = float(np.clip(k, 0.6, 1.8))
            b = float(a_[:, eje].mean() - k * de[:, eje].mean())
            uv[:, eje] = k * uv[:, eje] + b
    else:
        ys, xs = np.nonzero(mask)
        for eje, obs in ((0, xs), (1, ys)):
            lo, hi = np.percentile(uv[:, eje], [2, 98])
            k = (obs.max() + 1 - obs.min()) / max(hi - lo, 1e-6)
            uv[:, eje] = (uv[:, eje] - (lo + hi) / 2) * k + (obs.max() + 1 + obs.min()) / 2
    # encaje en la silueta: lo que se sale vuelve al borde
    dentro = ndi.binary_erosion(mask, structure=CRUZ)
    if not dentro.any():
        dentro = mask
    _, (iy, ix) = ndi.distance_transform_edt(~dentro, return_indices=True)
    ij = np.clip(np.floor(uv).astype(int), 0, [w - 1, h - 1])
    fuera = ~mask[ij[:, 1], ij[:, 0]]
    uv[fuera] = np.stack([ix[ij[fuera, 1], ij[fuera, 0]] + 0.5, iy[ij[fuera, 1], ij[fuera, 0]] + 0.5], 1)
    z_suave = V[:, 2].copy()
    aristas = np.concatenate([tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]])
    grado = np.bincount(aristas[:, 0], minlength=len(z_suave)) + np.bincount(aristas[:, 1], minlength=len(z_suave))
    for _ in range(16):                                        # alisa las cuencas: el ojo pintado no se deforma al girar
        suma = np.zeros_like(z_suave)
        np.add.at(suma, aristas[:, 0], z_suave[aristas[:, 1]])
        np.add.at(suma, aristas[:, 1], z_suave[aristas[:, 0]])
        z_suave = 0.5 * z_suave + 0.5 * suma / np.maximum(grado, 1)
    V = cam.desproyectar(uv, z_suave)
    atlas, org, ancho = _atlas(img, mask, "cara", color_pelo)
    N = R.normales_de_vertice(V, tri)
    atras = (N[:, 2] < -0.15) & (V[:, 2] < np.percentile(V[:, 2], 30))    # las cuencas y la nariz miran hacia atrás pero son frente
    UVf = _uv(uv, atlas, org, ancho, False)
    UVa = _uv(uv, atlas, org, ancho, True)
    UV = np.where(atras[:, None], UVa, UVf)
    bi, bw = a["bi"][usados].astype(np.int32), a["bw"][usados].astype(np.float32)
    nucleo = _nucleo(mask, atlas, org, ancho)
    cabeza_real = R.Malla(V, tri, UV, atlas, "cabeza", {"clase": "cara", "es": "cabeza", "bi": bi, "bw": bw, "inferida": float(atras.mean()), "area": int(mask.sum()),
                                                        "nucleo": nucleo})
    frente, atras_z = profundidades(V, tri, cam)
    hay = ~np.isnan(frente)
    frente_hecho[hay] = frente[hay]
    out = [cabeza_real]
    # lo de la piel observada que la malla no alcanza a cubrir, pegado a su superficie (no como una tarjeta plana detrás)
    resto = mask & ~ndi.binary_erosion(hay, structure=CRUZ)
    if resto.any():
        pts, tri2, _ = malla_de_silueta(resto)
        medio = _rellenar((frente + atras_z) / 2, float(np.median(V[:, 2])))
        z = ndi.map_coordinates(medio, [pts[:, 1] - 0.5, pts[:, 0] - 0.5], order=1, mode="nearest")
        bi2 = np.zeros((len(pts), 4), np.int32)
        bw2 = np.zeros((len(pts), 4), np.float32)
        bi2[:, 0], bw2[:, 0] = a["index"]["head"], 1.0
        out.append(R.Malla(cam.desproyectar(pts, z), tri2, _uv(pts, atlas, org, ancho, False), atlas, "piel_cara",
                           {"clase": "cara", "es": "piel de la cara", "bi": bi2, "bw": bw2, "inferida": 0.0, "area": int(mask.sum()), "nucleo": nucleo}))
    return out
