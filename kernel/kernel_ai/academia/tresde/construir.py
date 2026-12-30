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
ENVUELVEN = {"torso", "vestido", "pierna", "pelo", "capucha", "capa", "sombrero", "casco", "cuello", "calzado"}  # envuelven al cuerpo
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


def _envolvente(pide: np.ndarray, mask: np.ndarray, sigma: float = 2.5) -> np.ndarray:
    """Superficie suave que pasa por encima de lo pedido: las crestas y pozos de un píxel la luz física los dibuja como manchas oscuras."""
    z = _suavizar(pide, mask, sigma)
    for _ in range(3):
        z = z + _suavizar(np.maximum(pide - z, 0.0), mask, sigma)
    return np.maximum(z, pide - 0.04)


def _profundidad_pieza(mask: np.ndarray, clase: str, s: float, z0: np.ndarray, z_f: np.ndarray, z_b: np.ndarray, hecho: np.ndarray,
                      tubo: bool = False) -> tuple:
    """(frente, atrás) en Z del mundo para cada píxel de la pieza, sin saltos: la ropa envuelve al cuerpo y lo de encima queda delante.
    `tubo`: mangas y piernas del pantalón, de sección redonda (dobladas se ven como tela, no como placas abiertas)."""
    if tubo:
        d = ndi.distance_transform_edt(np.pad(mask, 1))[1:-1, 1:-1]
        r = np.sqrt(np.clip(d * (2 * max(1.0, float(d.max())) - d), 0.25, None)) / s
        centro = _suavizar(z0, mask, 3.0)
        zf = _suavizar(np.maximum(centro + r, np.where(np.isnan(z_f), -1e9, z_f + 0.06)), mask, 1.5)
        zb = _suavizar(np.minimum(centro - r, np.where(np.isnan(z_b), 1e9, z_b - 0.06)), mask, 1.5)
        return _llenar(zf, mask), _llenar(np.minimum(zb, zf - 0.02), mask)
    if clase in ("mano", "guante", "cuello"):           # redondos y gruesos, casi sin pared: girados se ven como son, no como una placa
        d = ndi.distance_transform_edt(np.pad(mask, 1))[1:-1, 1:-1]
        prof = np.sqrt(np.clip(d * (2 * max(1.0, float(d.max())) - d), 0.25, None)) / s
    else:
        prof = grosor_de(mask) / s * 0.85
    centro = np.full(z0.shape, float(np.median(z0[mask]))) if clase in ("objeto", "mano", "guante") else _suavizar(z0, mask, 3.0)
    if clase == "cuello":
        return _llenar(centro + prof, mask), _llenar(centro - prof, mask)
    debajo = np.where(np.isnan(hecho), -1e9, hecho)
    debajo = np.where(mask, ndi.maximum_filter(debajo, 3), -1e9)
    hay = debajo > -1e8
    if clase in FRENTE:
        base = np.where(hay, debajo, centro)
        if hay.any():
            base = np.where(hay, debajo, _llenar(np.where(hay, debajo, 0.0), hay))
        base = _suavizar(base, mask, 1.0)
        zf, zb = base + 0.08 + np.minimum(prof, 0.25), base - 0.05
        zf = _envolvente(np.where(hay, np.maximum(zf, debajo + 0.1), zf), mask, 1.5)
    elif clase in ENVUELVEN:
        pide_f = np.where(np.isnan(z_f), -1e9, z_f + 0.12)
        pide_b = np.where(np.isnan(z_b), 1e9, z_b - 0.12)
        zf = _envolvente(np.maximum(centro + prof, ndi.maximum_filter(pide_f, 5)), mask)
        zb = -_envolvente(-np.minimum(centro - prof, ndi.minimum_filter(pide_b, 5)), mask)
        if clase == "calzado":                  # puntera y talón redondeados: envolver dedos y talón hacía púas al girar el pie
            zf = np.maximum(_suavizar(zf, mask, 4.0), centro + prof)
            zb = np.minimum(_suavizar(centro - prof, mask, 2.0), zf - 0.02)
    else:
        zf, zb = centro + prof, centro - prof
        if hay.any():                                       # lo que va encima queda claramente delante (sin peleas de profundidad)
            falta = float(np.percentile((debajo + 0.12 - zf)[hay], 97))
            if falta > 0:                                   # se adelanta entera: adelantar solo lo que pisa la haría una púa vista de costado
                zf, zb = zf + falta, zb + falta
            zf = _envolvente(np.where(hay, np.maximum(zf, debajo + 0.1), zf), mask)
            zb = np.minimum(zb, zf - 0.02)
    return _llenar(zf, mask), _llenar(zb, mask)


def _aristas_de_borde(tri: np.ndarray) -> np.ndarray:
    ar = np.concatenate([tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]])
    _, idx, cuenta = np.unique(np.sort(ar, 1), axis=0, return_index=True, return_counts=True)
    return ar[idx[cuenta == 1]]


def _normales_adentro(pts: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """Para cada punto del borde, la dirección (en la imagen) hacia adentro de la silueta (cero en un corte interior)."""
    gy, gx = np.gradient(ndi.gaussian_filter(np.pad(mask, 2).astype(np.float64), 1.5))
    coords = [pts[:, 1] + 1.5, pts[:, 0] + 1.5]
    n = np.stack([ndi.map_coordinates(gx, coords, order=1), ndi.map_coordinates(gy, coords, order=1)], 1)
    largo = np.linalg.norm(n, axis=1, keepdims=True)
    return np.where(largo > 0.02, n / np.maximum(largo, 1e-9), 0.0)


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


def _hundir(cam: R.Camara, V: np.ndarray, n: int, limite: np.ndarray, piso: np.ndarray) -> np.ndarray:
    """El frente que en `limite` (por píxel) estorba a la pieza dueña pasa detrás de ella, sobre el mismo rayo: de frente no cambia nada. La espalda
    no se mueve y el frente no la atraviesa (así no salen púas al girar); en sus píxeles propios no pasa detrás de `piso` (lo que hay debajo).
    V = [frente (n), espalda (n), borde del frente (m), borde de atrás (m)]."""
    # a cada esquina (y, x) de la grilla le tocan los píxeles [y−1, y] × [x−1, x]
    lim = ndi.minimum_filter(np.pad(ndi.minimum_filter(limite, size=3), ((0, 1), (0, 1)), constant_values=np.inf), size=2)
    pis = ndi.maximum_filter(np.pad(piso, ((0, 1), (0, 1)), constant_values=-np.inf), size=2)
    m = (len(V) - 2 * n) // 2
    frente, par = np.r_[0:n, 2 * n:2 * n + m], np.r_[n:2 * n, 2 * n + m:2 * n + 2 * m]
    px, _ = cam.proyectar(V[frente])
    x = np.clip(np.rint(px[:, 0]).astype(int), 0, lim.shape[1] - 1)
    y = np.clip(np.rint(px[:, 1]).astype(int), 0, lim.shape[0] - 1)
    z = V[frente, 2]
    nuevo = np.maximum(np.minimum(z, lim[y, x]), np.minimum(z, np.maximum(V[par, 2] + 0.02, pis[y, x])))
    mueve = nuevo < z
    V = V.copy()
    V[frente[mueve]] = cam.desproyectar(px[mueve], nuevo[mueve])
    return V


def _cerrar_espaldas(cam: R.Camara, img: np.ndarray, mapa: np.ndarray, piezas: list, por_pieza: dict, zonas: np.ndarray, color_pelo, paso: int) -> list:
    """Una prenda abierta adelante (se ve lo de abajo) también tiene espalda: una hoja por detrás cierra el hueco. De frente no se ve."""
    atras_todo = None
    for i, (malla, n) in por_pieza.items():
        if np.isin(zonas[mapa == i], (2, 3)).mean() >= 0.5:                 # los brazos cuelgan aparte: no llevan la espalda hacia atrás
            continue
        _f, a = profundidades(malla.V, malla.F, cam)
        atras_todo = a if atras_todo is None else np.fmin(atras_todo, a)
    if atras_todo is None:
        return []
    out = []
    ids = set(_tronco(por_pieza, piezas, mapa, zonas))
    for p in piezas:
        if p["id"] not in ids:
            continue
        mask = mapa == p["id"]
        if mask.sum() < 0.03 * (mapa >= 0).sum():                                    # retazos, no
            continue
        hueco = np.zeros_like(mask)
        filas = np.nonzero(mask.any(1))[0]
        for y in range(filas.min(), filas.max() + 1):                # las filas tapadas por el cinturón toman el ancho de la más cercana
            xs = np.nonzero(mask[filas[np.abs(filas - y).argmin()]])[0]
            hueco[y, xs.min():xs.max() + 1] = True
        hueco &= ~mask & (mapa >= 0)
        if hueco.sum() < 0.03 * mask.sum():
            continue
        panel = ndi.binary_dilation(hueco, iterations=2) & (mapa >= 0)
        pts, tri, _b = malla_de_silueta(panel, paso=paso)
        if not len(tri):
            continue
        malla, n = por_pieza[p["id"]]
        atras = profundidades(malla.V, malla.F, cam)[1]
        z = np.fmin(_llenar(np.nan_to_num(atras), ~np.isnan(atras)), np.where(np.isnan(atras_todo), np.inf, atras_todo)) - 0.02
        zv = ndi.map_coordinates(z, [pts[:, 1] - 0.5, pts[:, 0] - 0.5], order=1, mode="nearest")
        atlas, org, ancho = _atlas(_extender(img, mask), panel, "torso", color_pelo)
        m = len(pts)
        V = np.concatenate([cam.desproyectar(pts, zv), cam.desproyectar(pts, zv - 0.03)])
        UV = np.concatenate([_uv(pts, atlas, org, ancho, True), _uv(pts, atlas, org, ancho, True)])
        F = np.concatenate([tri, tri[:, ::-1] + m])
        suyos = cam.proyectar(malla.V[:n])[0]                                  # se mueve como la prenda que la rodea
        cerca = cKDTree(suyos).query(pts)[1]
        bi, bw = malla.extra["bi"][cerca], malla.extra["bw"][cerca]
        out.append(R.Malla(V, F, UV, atlas, f"espalda_{p['id']}", {"clase": p["clase"], "es": p["es"], "bi": np.concatenate([bi, bi]),
                                                                  "bw": np.concatenate([bw, bw]), "inferida": 1.0, "area": int(panel.sum()),
                                                                  "solo_atras": True}))
    return out


def _tronco(por_pieza: dict, piezas: list, mapa: np.ndarray, zonas: np.ndarray) -> list:
    """Las prendas que envuelven el tronco (abrigo, vestido, capa); las mangas cuelgan aparte."""
    return [p["id"] for p in piezas if p["clase"] in ("torso", "vestido", "capa") and p["id"] in por_pieza
            and np.isin(zonas[mapa == p["id"]], (2, 3)).mean() < 0.5]


def _adentro_de_la_ropa(cam: R.Camara, por_pieza: dict, piezas: list, mapa: np.ndarray, zonas: np.ndarray) -> None:
    """Lo tapado de las piernas queda dentro de la prenda: no más hondo que su espalda ni más grueso que su borde (así no asoma al girar)."""
    ids = _tronco(por_pieza, piezas, mapa, zonas)
    if not ids:
        return
    h = mapa.shape[0]
    frente_borde, atras_borde = np.full(h, np.inf), np.full(h, -np.inf)
    for i in ids:
        malla, n = por_pieza[i]
        px, _ = cam.proyectar(malla.V[:n])
        fila = np.clip(np.floor(px[:, 1]).astype(int), 0, h - 1)
        for y in np.unique(fila):
            k = np.nonzero(fila == y)[0]
            x = px[k, 0]
            borde = k[(x <= x.min() + 1.5) | (x >= x.max() - 1.5)]
            frente_borde[y] = min(frente_borde[y], float(malla.V[borde, 2].max()))
            atras_borde[y] = max(atras_borde[y], float(malla.V[borde + n, 2].min()))
    frente_borde = ndi.minimum_filter1d(np.where(np.isfinite(frente_borde), frente_borde, np.inf), 3)
    atras_borde = ndi.maximum_filter1d(np.where(np.isfinite(atras_borde), atras_borde, -np.inf), 3)
    tapa = np.isin(mapa, ids)
    for p in piezas:
        if p["clase"] != "pierna" or p["id"] not in por_pieza:
            continue
        malla, _n = por_pieza[p["id"]]
        px, _ = cam.proyectar(malla.V)
        x = np.clip(np.floor(px[:, 0]).astype(int), 0, mapa.shape[1] - 1)
        y = np.clip(np.floor(px[:, 1]).astype(int), 0, h - 1)
        k = np.nonzero(tapa[y, x] & (frente_borde[y] - atras_borde[y] > 0.06) & np.isfinite(frente_borde[y]) & np.isfinite(atras_borde[y]))[0]
        nuevo = np.clip(malla.V[k, 2], atras_borde[y[k]] + 0.02, frente_borde[y[k]] - 0.02)
        V = malla.V.copy()
        V[k] = cam.desproyectar(px[k], nuevo)
        malla.V = V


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
    brillo = 1.0 if clase in ("mano", "cuello", "piel") else 0.96          # apenas más oscuro: la luz la ponen el pincel y el render
    return np.clip((liso * brillo + grano * (brillo if brillo < 1 else 0.4)), 0, 255).astype(np.uint8)


def _atlas(img: np.ndarray, mask: np.ndarray, clase: str, color_pelo, alfa_frente: np.ndarray | None = None,
           propio: np.ndarray | None = None) -> tuple:
    """Textura [frente | atrás] de una pieza. -> (RGBA, (x0, y0), ancho del recorte). La espalda y los costados salen solo de sus colores
    (`propio`): ni de la pieza vecina ni del fondo."""
    ys, xs = np.nonzero(mask)
    x0, y0 = max(0, xs.min() - 3), max(0, ys.min() - 3)
    x1, y1 = min(mask.shape[1], xs.max() + 4), min(mask.shape[0], ys.max() + 4)
    sub, msub = img[y0:y1, x0:x1], mask[y0:y1, x0:x1]
    frente = _extender(sub, msub)
    fuente = frente
    if propio is not None:
        suyo = ndi.binary_erosion(propio[y0:y1, x0:x1] & msub, structure=CRUZ)
        suyo = suyo if suyo.any() else propio[y0:y1, x0:x1] & msub
        if suyo.any():
            fuente = _extender(sub, suyo)
    atras = _inferido(fuente, msub, clase, color_pelo)[:, ::-1]                 # mismo sistema de coordenadas que el frente
    ancho = x1 - x0
    rgb = np.concatenate([frente, atras], 1)
    alfa = np.full(rgb.shape[:2], 255, np.uint8)
    if alfa_frente is not None:
        alfa[:, :ancho] = np.where(alfa_frente[y0:y1, x0:x1], 255, 0)
    return np.dstack([rgb, alfa]), (x0, y0), ancho


def _recorte(mask: np.ndarray, atlas: np.ndarray, origen: tuple, ancho: int) -> np.ndarray:
    """La máscara en las coordenadas del frente del atlas."""
    x0, y0 = origen
    return mask[y0:y0 + atlas.shape[0], x0:x0 + ancho]


def _nucleo(mask: np.ndarray, atlas: np.ndarray, origen: tuple, ancho: int) -> np.ndarray:
    """El interior de la pieza en el recorte del frente del atlas (sin el borde de un píxel, mezclado con el fondo del dibujo)."""
    return ndi.binary_erosion(_recorte(mask, atlas, origen, ancho), structure=np.ones((3, 3), bool))


def bordes_limpios(mallas: list) -> list:
    """Para mirar desde otros ángulos, animar y exportar: el borde de cada pieza toma el color de adentro (sin el halo del fondo) y el anillo que
    tenía de la pieza vecina queda transparente (se ve la vecina, que es dueña de esos píxeles). La vista de la referencia usa la textura exacta."""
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
            prestado = m.extra.get("prestado")
            if prestado is not None:
                tex[:h, :w, 3] = np.where(prestado, 0, tex[:h, :w, 3])
            hechas[id(m.tex)] = tex
        out.append(R.Malla(m.V, m.F, m.UV, hechas[id(m.tex)], m.nombre, m.extra))
    return out


def _uv(pts: np.ndarray, atlas: np.ndarray, origen: tuple, ancho: int, atras: bool) -> np.ndarray:
    h, w = atlas.shape[:2]
    u = pts[:, 0] - origen[0] + (ancho if atras else 0)
    v = pts[:, 1] - origen[1]
    return np.stack([u / w, v / h], 1)


# ---------------------------------------------------------------------------------------------- pesos del esqueleto
ZONAS = ("torso", "cabeza", "brazo.L", "brazo.R", "pierna.L", "pierna.R")
DE_CABEZA = ("cara", "pelo", "sombrero", "casco", "ojos", "boca")


def _mapa_de_zonas(cuerpo: Cuerpo, caras: np.ndarray, size: tuple) -> np.ndarray:
    """Qué zona del cuerpo (índice en ZONAS) se ve en cada píxel; afuera del cuerpo, la más cercana."""
    w, h = size
    uv, z = cuerpo.cam.proyectar(cuerpo.V)
    p, t, b = R._fragmentos(uv[caras], w, h)
    out = np.full(w * h, -1, np.int8)
    if len(p):
        a = cuerpo.a
        nombres = [_grupo(n) for n in a["bones"]]
        codigo = np.array([ZONAS.index({"mano.L": "brazo.L", "mano.R": "brazo.R", "pie.L": "pierna.L", "pie.R": "pierna.R"}.get(g, g)) for g in nombres])
        zf = 1.0 / (b / z[caras[t]]).sum(1)
        orden = np.lexsort((zf, p))
        primero = np.ones(len(p), bool)
        primero[1:] = p[orden][1:] != p[orden][:-1]
        g = orden[primero]
        out[p[g]] = codigo[a["bi"][caras[t[g], 0], 0]]
    out = out.reshape(h, w)
    if (out >= 0).any():
        _, (iy, ix) = ndi.distance_transform_edt(out < 0, return_indices=True)
        out = out[iy, ix]
    return out


def _cortar_por_zonas(pts: np.ndarray, tri: np.ndarray, zonas: np.ndarray, clase: str) -> tuple:
    """Separa la malla donde cambia la zona (manga y tronco, pierna y pierna): al posar se abre como una costura en vez de estirarse.
    Los vértices del corte se duplican en el mismo lugar, así la vista de la referencia queda igual. -> (puntos, triángulos, zona de cada punto)."""
    h, w = zonas.shape
    c = pts[tri].mean(1)
    cx, cy = np.clip(c[:, 0].astype(int), 0, w - 1), np.clip(c[:, 1].astype(int), 0, h - 1)
    limpio = ndi.median_filter(zonas, 7)                                  # bordes de zona rectos, sin dientes
    z = limpio[cy, cx].astype(int)
    z = np.where(np.isin(z, (2, 3)) | (np.isin(z, (4, 5)) & (clase in ("pierna", "calzado"))), z, 0)
    valores, n = np.unique(z, return_counts=True)
    manga = [(k, v) for v, k in zip(valores, n) if v in (2, 3)]
    if manga and max(manga)[0] >= 0.6 * len(tri):                          # casi toda la pieza es una manga: va entera con el brazo
        z[:] = max(manga)[1]
    else:
        for v, k in zip(valores, n):                                   # un recorte chico no vale un corte: queda con el resto
            if k < max(60, (0.3 if v in (2, 3) else 0.06) * len(tri)):
                z[z == v] = valores[np.argmax(n)]
    pts = _costura_lisa(pts, tri, z)
    puntos, tris, zona_p, base = [], [], [], 0
    for v in np.unique(z):
        t = tri[z == v]
        usados, inv = np.unique(t, return_inverse=True)
        puntos.append(pts[usados])
        tris.append(inv.reshape(t.shape) + base)
        zona_p.append(np.full(len(usados), v))
        base += len(usados)
    return np.concatenate(puntos), np.concatenate(tris), np.concatenate(zona_p)


def _costura_lisa(pts: np.ndarray, tri: np.ndarray, zona_de_cara: np.ndarray, vueltas: int = 8) -> np.ndarray:
    """La costura entre dos zonas sigue la escalera de píxeles; al abrirse se vería dentada. Se alisa (los dos lados comparten los puntos,
    así la vista de la referencia queda igual); los puntos de la silueta no se mueven."""
    aristas = np.sort(np.concatenate([tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]]), 1)
    caras = np.tile(np.arange(len(tri)), 3)
    orden = np.lexsort((aristas[:, 1], aristas[:, 0]))
    a, c = aristas[orden], caras[orden]
    par = np.nonzero((a[1:] == a[:-1]).all(1))[0]                       # arista compartida por dos caras
    costura = a[par][zona_de_cara[c[par]] != zona_de_cara[c[par + 1]]]
    if not len(costura):
        return pts
    borde = np.zeros(len(pts), bool)
    borde[np.unique(_aristas_de_borde(tri))] = True
    pts = pts.astype(np.float64).copy()
    for _ in range(vueltas):
        suma, cuenta = np.zeros_like(pts), np.zeros(len(pts))
        for i, j in ((0, 1), (1, 0)):
            np.add.at(suma, costura[:, i], pts[costura[:, j]])
            np.add.at(cuenta, costura[:, i], 1)
        mover = (cuenta >= 2) & ~borde
        pts[mover] = 0.5 * pts[mover] + 0.5 * suma[mover] / cuenta[mover, None]
    return pts


def _casco(mask: np.ndarray) -> np.ndarray:
    """El casco convexo de una máscara."""
    from scipy.spatial import ConvexHull, Delaunay
    ys, xs = np.nonzero(mask)
    if len(ys) < 3:
        return mask.copy()
    pts = np.stack([xs, ys], 1).astype(float)
    tri = Delaunay(pts[ConvexHull(pts).vertices])
    yy, xx = np.mgrid[0:mask.shape[0], 0:mask.shape[1]]
    return (tri.find_simplex(np.stack([xx.ravel(), yy.ravel()], 1)) >= 0).reshape(mask.shape)


def _ancho_parejo(P: np.ndarray, Q: np.ndarray, d: np.ndarray, hombro, codo, muneca, centro_x: float) -> np.ndarray:
    """La manga es un tubo: su borde de afuera (contra el fondo) es confiable; el de adentro puede comerse abrigo del mismo color (al doblar el brazo
    colgaba como una aleta). -> máscara de lo que NO pasa del ancho de afuera, medido el desvío del eje donde los dos bordes se ven (antebrazo)."""
    lado, avance, de_antebrazo = np.zeros(len(P)), np.zeros(len(P)), np.zeros(len(P), bool)
    largo_b, largo_a = np.linalg.norm(codo - hombro), np.linalg.norm(muneca - codo)
    en_b = np.linalg.norm(Q - (hombro + np.clip(((Q - hombro) @ (codo - hombro)) / max(largo_b ** 2, 1e-9), 0, 1)[:, None] * (codo - hombro)), axis=1) < 1e-6
    for q, a, b, base in ((en_b, hombro, codo, 0.0), (~en_b, codo, muneca, largo_b)):
        u = (b - a) / max(np.linalg.norm(b - a), 1e-9)
        n = np.array([u[1], -u[0]])
        if n[0] * ((a[0] + b[0]) / 2 - centro_x) < 0:                       # que apunte hacia afuera del cuerpo
            n = -n
        lado[q] = (P[q] - Q[q]) @ n
        avance[q] = base + (Q[q] - a) @ u
        de_antebrazo[q] = base > 0
    paso = 4.0
    k = np.floor(np.maximum(avance, 0) / paso).astype(int)
    nk = int(k.max()) + 1
    afuera = np.full(nk, np.nan)
    adentro = np.full(nk, np.nan)
    for i in range(nk):
        q = k == i
        if (q & (lado > 0)).any() and (q & (lado <= 0)).any():
            afuera[i], adentro[i] = d[q & (lado > 0)].max(), d[q & (lado <= 0)].max()
    lejos = (np.arange(nk) * paso >= largo_b + 0.3 * largo_a) & np.isfinite(afuera)
    if lejos.sum() < 2:
        return np.ones(len(P), bool)
    desvio = float(np.median((afuera[lejos] - adentro[lejos]) / 2))
    suave = np.array([np.nanmedian(afuera[max(0, i - 1):i + 2]) if np.isfinite(afuera[max(0, i - 1):i + 2]).any() else np.inf for i in range(nk)])
    limite = suave[k] - 2 * desvio + 1.5
    return (lado > 0) | (avance < 0.3 * largo_b) | (d <= limite)


def _junto_al_brazo(manga: np.ndarray, ejes: list, radio: float | None = None, centro_x: float | None = None) -> np.ndarray:
    """Lo de la manga que está pegado al eje del brazo (hombro–codo–muñeca): las tiras del costado del abrigo no son manga.
    Con `centro_x` (el medio del cuerpo) además no pasa del ancho que tiene del lado de afuera."""
    radio = radio or float(ndi.distance_transform_edt(np.pad(manga, 1)).max())
    yy, xx = np.nonzero(manga)
    P = np.stack([xx, yy], 1).astype(float)
    d = np.full(len(P), np.inf)
    hombro, codo, muneca = [np.asarray(q, float) for q in ejes]
    fin = muneca + (muneca - codo) * min(1.0, 0.6 * radio / max(np.linalg.norm(muneca - codo), 1e-6))     # el puño pasa un poco la muñeca
    Q = np.zeros_like(P)
    for a_, b_ in ((hombro, codo), (codo, fin)):
        ab = b_ - a_
        t = np.clip((P - a_) @ ab / max(float(ab @ ab), 1e-9), 0, 1)
        cerca = a_ + t[:, None] * ab
        dd = np.linalg.norm(P - cerca, axis=1)
        Q[dd < d] = cerca[dd < d]
        d = np.minimum(d, dd)
    pasada = (P - muneca) @ (muneca - codo) / max(np.linalg.norm(muneca - codo), 1e-6) > 1.0 * radio      # el puño cuelga un poco
    # yendo del eje al píxel no se cruza un hueco (una tira del costado queda separada de la manga por otra cosa)
    pasos = int(np.ceil(d.max())) + 1 if len(d) else 1
    s_ = np.linspace(0.0, 1.0, max(2, pasos))[None, :, None]
    camino = Q[:, None, :] + (P - Q)[:, None, :] * s_
    cx = np.clip(np.rint(camino[..., 0]).astype(int), 0, manga.shape[1] - 1)
    cy = np.clip(np.rint(camino[..., 1]).astype(int), 0, manga.shape[0] - 1)
    dentro = manga[cy, cx]
    hueco = (np.maximum.accumulate(dentro, axis=1) & ~dentro).any(1)
    dentro_del_tubo = (d <= 1.45 * radio + 1.0) & ~pasada & ~hueco
    if centro_x is not None and dentro_del_tubo.any():
        idx = np.nonzero(dentro_del_tubo)[0]
        dentro_del_tubo[idx[~_ancho_parejo(P[idx], Q[idx], d[idx], hombro, codo, muneca, centro_x)]] = False
    out = np.zeros_like(manga)
    out[yy, xx] = dentro_del_tubo
    # solo el cuerpo principal: lo unido por un hilo de uno o dos píxeles tampoco es manga
    abierta = ndi.binary_opening(out, structure=np.ones((3, 3), bool))
    comp, n = ndi.label(abierta)
    if not n:
        return out
    principal = comp == 1 + int(np.argmax(ndi.sum(abierta, comp, range(1, n + 1))))
    return out & ndi.binary_dilation(principal, iterations=1)


def _medio(mapa: np.ndarray) -> float:
    """Columna central del personaje."""
    xx = np.nonzero(mapa >= 0)[1]
    return float(np.median(xx)) if len(xx) else mapa.shape[1] / 2


def _separar_mangas(mapa: np.ndarray, piezas: list, zonas: np.ndarray, hombro_y: dict, codo_y: dict, ejes: dict) -> tuple:
    """Un abrigo visto como una sola pieza: la parte que es manga (nace en el hombro y pasa el codo) es una pieza aparte, para que siga al brazo
    y detrás quede el tronco. -> (mapa, piezas)."""
    limpio = ndi.median_filter(zonas, 7)
    mapa, piezas = mapa.copy(), [dict(p) for p in piezas]
    filas = np.arange(mapa.shape[0])[:, None]
    for p in [p for p in piezas if p["clase"] in ("torso", "vestido")]:
        for z_ in (2, 3):
            m = mapa == p["id"]
            manga = m & (limpio == z_)
            if manga.sum() >= 30:
                manga = _junto_al_brazo(manga, ejes[z_], centro_x=_medio(mapa))
            if manga.sum() < 30 or manga.sum() >= 0.6 * m.sum():                # nada, o ya es toda una manga
                continue
            ys = np.nonzero(manga)[0]
            del_brazo = (limpio == z_) & (mapa >= 0) & (filas <= codo_y[z_])
            if ys.min() > hombro_y[z_] + 0.35 * (codo_y[z_] - hombro_y[z_]) or ys.max() <= codo_y[z_] or (manga & del_brazo).sum() < 0.35 * del_brazo.sum():
                continue
            nuevo = int(mapa.max()) + 1
            mapa[manga] = nuevo
            yy, xx = np.nonzero(manga)
            piezas.append({**p, "id": nuevo, "area": int(manga.sum()), "bbox": [int(xx.min()), int(yy.min()), int(xx.max()) + 1, int(yy.max()) + 1]})
            p["area"] = int((mapa == p["id"]).sum())
    return mapa, piezas


def _sin_manchitas(mapa: np.ndarray, piezas: list) -> np.ndarray:
    """Un fragmento suelto de una prenda (unos pocos píxeles lejos de su cuerpo principal) es de la pieza que lo rodea: si quedara como prenda,
    al moverse sería una astilla."""
    mapa = mapa.copy()
    for p in [p for p in piezas if p["clase"] in ("torso", "vestido", "pierna", "capa")]:
        comp, n = ndi.label(mapa == p["id"], structure=np.ones((3, 3), bool))
        if n < 2:
            continue
        tam = ndi.sum(np.ones_like(mapa), comp, range(1, n + 1))
        for c in np.nonzero((tam < 30) & (tam < 0.1 * tam.max()))[0] + 1:
            q = comp == c
            vecinos = mapa[ndi.binary_dilation(q, structure=np.ones((3, 3), bool)) & ~q]
            vecinos = vecinos[(vecinos >= 0) & (vecinos != p["id"])]
            mapa[q] = np.bincount(vecinos).argmax() if len(vecinos) else -1
    return mapa


def _unir_prendas(mapa: np.ndarray, piezas: list, zonas: np.ndarray, ejes: dict) -> tuple:
    """La segmentación parte una prenda en bandas de luz o de dibujo, y al posarse se desgarraba: las partes pegadas de la misma prenda
    (el tronco; cada manga; cada pierna; cada pie) son una sola malla, con el dibujo en su textura. -> (mapa, piezas)."""
    radios = {}                                                     # el grosor de cada manga (su parte más ancha)
    for z_ in (2, 3):
        brazo = np.isin(mapa, [p["id"] for p in piezas if p["clase"] in ("torso", "vestido")]) & (zonas == z_)
        radios[z_] = float(ndi.distance_transform_edt(np.pad(brazo, 1)).max()) if brazo.any() else 0.0

    def grupo(p):
        m = mapa == p["id"]
        if not m.any() or p["clase"] not in ("torso", "vestido", "pierna", "calzado"):
            return None
        z = np.bincount(zonas[m].astype(int) + 1, minlength=7)[1:]
        if p["clase"] in ("torso", "vestido"):
            z_ = 2 + int(np.argmax(z[2:4]))
            if z[2:4].sum() >= 0.5 * z.sum() and _junto_al_brazo(m, ejes[z_], radios[z_] or None).sum() >= 0.7 * m.sum():
                return f"brazo{z_}"
            return "tronco"
        return f"{p['clase']}{int(np.argmax(z[4:6]))}"

    grupos: dict = {}
    quedan = []
    for p in piezas:
        g = grupo(p)
        grupos.setdefault(g, []).append(p) if g else quedan.append(p)
    mapa = mapa.copy()
    for g, ps in grupos.items():
        union = np.isin(mapa, [p["id"] for p in ps])
        pegadas, n = ndi.label(ndi.binary_dilation(union, structure=np.ones((3, 3), bool)), structure=np.ones((3, 3), bool))
        de_cual = {p["id"]: int(np.bincount(pegadas[mapa == p["id"]]).argmax()) for p in ps}
        for k in range(1, n + 1):
            juntas = sorted((p for p in ps if de_cual[p["id"]] == k), key=lambda p: -p["area"])
            if not juntas:
                continue
            mayor = dict(juntas[0])
            if len(juntas) > 1:
                mapa[np.isin(mapa, [p["id"] for p in juntas])] = mayor["id"]
                mayor["area"] = int(sum(p["area"] for p in juntas))
                cajas = np.array([p["bbox"] for p in juntas])
                mayor["bbox"] = [int(cajas[:, 0].min()), int(cajas[:, 1].min()), int(cajas[:, 2].max()), int(cajas[:, 3].max())]
                mayor["colores"] = [p["color"] for p in juntas]
            quedan.append(mayor)
    # lo de cada manga que no está pegado al brazo (tiras del costado) vuelve al tronco
    tronco = [p for p in quedan if p["clase"] in ("torso", "vestido") and not str(grupo(p)).startswith("brazo")]
    if tronco:
        del_tronco = np.isin(mapa, [p["id"] for p in tronco])
        _, (iy, ix) = ndi.distance_transform_edt(~del_tronco, return_indices=True)
        for p in quedan:
            g = str(grupo(p))
            if g.startswith("brazo"):
                z_ = int(g[-1])
                m = mapa == p["id"]
                fuera = m & ~_junto_al_brazo(m, ejes[z_], radios[z_] or None, _medio(mapa))
                comp, n = ndi.label(fuera, structure=np.ones((3, 3), bool))
                for c in range(1, n + 1):                        # una manchita suelta no vale como parte del tronco
                    q = comp == c
                    if q.sum() >= 30:
                        mapa[q] = mapa[iy[q], ix[q]]
                if n:
                    p["area"] = int((mapa == p["id"]).sum())
    return mapa, quedan


def _lo_tapado(mapa: np.ndarray, piezas: list, zonas: np.ndarray, hombro_y: float, cadera_y: float, s: float) -> dict:
    """La prenda sigue por detrás de lo que la tapa (el abrigo detrás del brazo, el pantalón bajo el faldón): al moverse no quedan agujeros.
    Lo agregado es inferido y va detrás, así la vista de la referencia no cambia. -> {id de pieza: píxeles que además ocupa}."""
    h, w = mapa.shape
    yy = np.arange(h)[:, None]
    de = lambda ps: np.isin(mapa, [p["id"] for p in ps])                                             # noqa: E731
    zona = {p["id"]: np.bincount(zonas[mapa == p["id"]].astype(int) + 1, minlength=7)[1:] for p in piezas if (mapa == p["id"]).any()}
    del_brazo = lambda p: p["clase"] in ("mano", "guante", "brazo") or (zona.get(p["id"], np.zeros(6))[2:4].sum()      # noqa: E731
                                                                      >= 0.5 * max(1, zona.get(p["id"], np.zeros(6)).sum()))
    tronco = [p for p in piezas if p["clase"] in ("torso", "vestido", "capa") and not del_brazo(p)]
    out: dict = {}
    t = de(tronco)
    brazos = de([p for p in piezas if del_brazo(p)])
    if t.any() and brazos.any():
        esperado = ndi.binary_dilation(zonas == 0, iterations=max(1, int(0.2 * s))) | ndi.binary_closing(t, iterations=max(1, int(0.5 * s))) \
            | _casco(t)                                                     # de los hombros al ruedo, el borde del abrigo pasa por detrás
        llenar = brazos & esperado & (yy >= hombro_y) & (yy <= np.nonzero(t.any(1))[0].max())
        manos = de([p for p in piezas if p["clase"] in ("mano", "guante")])
        if manos.any():                                                     # detrás de una mano solo si hay prenda a los dos lados
            entre = np.maximum.accumulate(t, axis=1) & np.maximum.accumulate(t[:, ::-1], axis=1)[:, ::-1]
            llenar &= ~ndi.binary_dilation(manos, iterations=2) | entre
        dist, (iy, ix) = ndi.distance_transform_edt(~t, return_indices=True)
        llenar &= dist <= 1.5 * s
        dueno = mapa[iy, ix]
        for p in tronco:
            m = llenar & (dueno == p["id"])
            if m.any():
                out[p["id"]] = m
    tapa = de([p for p in piezas if p["clase"] in ("torso", "vestido", "capa", "cinturon", "bolso") and not del_brazo(p)])
    for p in piezas:
        if p["clase"] != "pierna" or not (mapa == p["id"]).any():
            continue
        z = 4 + int(np.argmax(zona[p["id"]][4:6]))
        cerca = ndi.distance_transform_edt(mapa != p["id"]) <= 1.8 * s
        m = tapa & (zonas == z) & (yy >= cadera_y - 0.1 * s) & cerca
        if m.any():
            out[p["id"]] = m
    return out


def _pesos(cuerpo: Cuerpo, pts: np.ndarray, mask: np.ndarray, clase: str, uv_cuerpo: np.ndarray, ids_cuerpo: np.ndarray, zona: int = 0) -> tuple:
    """Cada vértice de la pieza sigue a los huesos del cuerpo que tiene debajo, dentro de su zona (o a uno solo si es rígida)."""
    a = cuerpo.a
    grupos = np.array([_grupo(b) for b in a["bones"]])
    dom = a["bi"][ids_cuerpo, 0]
    ij = np.clip(np.floor(uv_cuerpo).astype(int), 0, [mask.shape[1] - 1, mask.shape[0] - 1])
    debajo = mask[ij[:, 1], ij[:, 0]]
    filas = np.nonzero(mask.any(1))[0]
    larga = len(filas) and filas[-1] - filas[0] > 3.2 * cuerpo.s and clase not in DE_CABEZA
    rigida = clase in RIGIDAS and not larga                                 # una tira que baja por la pierna no puede ser rígida
    if clase in DE_CABEZA:
        permitidos = {"cabeza"}
    elif zona in (2, 3, 4, 5):
        lado = ZONAS[zona][-2:]
        if zona in (2, 3):
            permitidos = {"brazo" + lado} | ({"mano" + lado} if clase in ("mano", "guante") else set())     # la ropa no sigue a los dedos
        else:
            permitidos = {"pierna" + lado, "pie" + lado}
    else:
        g, n = np.unique(grupos[dom[debajo]], return_counts=True) if debajo.any() else (np.array([]), np.array([]))
        permitidos = {str(k) for k, v in zip(g, n) if v >= 0.12 * n.sum()} if len(g) else set()
        if not rigida and clase not in ("mano", "guante"):
            permitidos = {p for p in permitidos if not p.startswith(("brazo", "mano"))} or {"torso"}     # las mangas van aparte
    cand = np.nonzero(np.isin(grupos[dom], list(permitidos)))[0] if permitidos else np.arange(len(ids_cuerpo))
    if not len(cand):
        cand = np.arange(len(ids_cuerpo))
    if rigida:
        votos = dom[cand[debajo[cand]]] if debajo[cand].any() else dom[cand[cKDTree(uv_cuerpo[cand]).query(pts.mean(0)[None], k=20)[1][0]]]
        hueso = int(np.bincount(votos).argmax())
        if clase in ("pelo", "sombrero", "casco", "ojos", "boca"):
            hueso = a["index"]["head"]
        if clase in ("mano", "guante"):                                     # a la muñeca de su lado, nunca al muslo que tiene detrás
            munecas = [a["index"]["wrist" + lado] for lado in (".L", ".R")]
            uv_m = cuerpo.cam.proyectar(cuerpo.cabeza[munecas])[0]
            hueso = munecas[int(np.argmin(np.linalg.norm(uv_m - pts.mean(0), axis=1)))]
        cadera_y = float(cuerpo.cam.proyectar(np.array([cuerpo.cabeza[a["index"][b]] for b in ("upperleg01.L", "upperleg01.R")]))[0][:, 1].mean())
        if clase in ("cinturon", "accesorio", "bolso", "objeto") and abs(float(pts[:, 1].mean()) - cadera_y) < 1.8 * cuerpo.s:
            hueso = a["index"]["spine05"]                                   # lo que cuelga del cinturón va con la cintura, no con un muslo
        bi = np.zeros((len(pts), 4), np.int32)
        bw = np.zeros((len(pts), 4), np.float32)
        bi[:, 0], bw[:, 0] = hueso, 1.0
        return bi, bw
    if clase == "calzado":                  # la suela y el talón van rígidos con el pie; la caña pasa de a poco a la pierna
        pies = [a["index"]["foot" + lado] for lado in (".L", ".R")]
        uv_p = cuerpo.cam.proyectar(cuerpo.cabeza[pies])[0]
        k = int(np.argmin(np.linalg.norm(uv_p - pts.mean(0), axis=1)))
        t = np.clip((uv_p[k, 1] - pts[:, 1]) / (0.6 * cuerpo.s) - 0.25, 0, 1)        # 0 en el tobillo y abajo; 1 bien arriba
        bi = np.zeros((len(pts), 4), np.int32)
        bw = np.zeros((len(pts), 4), np.float32)
        bi[:, 0], bi[:, 1] = pies[k], a["index"]["lowerleg02" + (".L", ".R")[k]]
        bw[:, 0], bw[:, 1] = 1.0 - t, t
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
    if clase in ("torso", "vestido", "capa") and zona == 0:                 # el faldón cuelga de la cintura y apenas acompaña a las piernas
        piernas = np.array([g.startswith(("pierna", "pie")) for g in grupos])
        de_piernas = acum[:, piernas].sum(1)
        acum[:, piernas] *= 0.3
        acum[:, a["index"]["root"]] += 0.7 * de_piernas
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


def _sin_huecos(img: np.ndarray, figura: np.ndarray) -> tuple:
    """Por los huecos (entre las piernas, bajo un brazo) se ve el fondo: no son personaje. -> (figura sin huecos, píxeles de hueco).

    Un hueco se distingue de lo que lo rodea: una bota marrón sobre piso marrón no es un hueco."""
    fuera = ndi.binary_dilation(~figura, structure=np.ones((3, 3), bool))
    es = _es_fondo(img, figura)
    lab, n = ndi.label(es & figura)
    ok = C.rgb_to_oklab(img.astype(np.float32) / 255.0)
    huecos = np.zeros_like(figura)
    for k in range(1, n + 1):
        m = lab == k
        if m.sum() < 12 or not (m & fuera).any():
            continue
        anillo = ndi.binary_dilation(m, iterations=3) & figura & ~es
        if anillo.sum() >= 4 and np.linalg.norm(np.median(ok[m], 0) - np.median(ok[anillo], 0)) < 0.05:
            continue
        huecos |= m
    return figura & ~huecos, huecos


def _fondo(img: np.ndarray, figura: np.ndarray, fondo_limpio: np.ndarray | None, cam: R.Camara, z_pared: float, s: float,
           huecos: np.ndarray | None = None, y_piso: float | None = None, pixel: bool = False) -> list:
    """Pared y piso: la imagen de fondo proyectada (lo tapado por el personaje es inferido), con margen para poder girar la cámara.
    El piso es un plano horizontal bajo los pies (`y_piso`): así nunca tapa al personaje, ni desde la referencia ni al girar."""
    h, w = figura.shape
    tapado = ndi.binary_dilation(figura, iterations=3)
    if huecos is not None:
        tapado &= ~huecos                                       # lo que se ve a través es fondo de verdad: se conserva
    limpio = rellenar_por_filas(img, tapado)
    if pixel:                                                   # el borde del píxel art es exacto: el anillo de afuera es fondo de verdad
        limpio = np.where(figura[..., None], limpio, img)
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

    # el piso, más abajo del borde de la imagen, repite piso (espejado): el relleno por reflejo traería la pared
    tex_piso = tex
    if h - v_union >= 2:
        banda = tex[margen + v_union: margen + h]
        tex_piso = tex.copy()
        tex_piso[margen + v_union:] = np.pad(banda, ((0, Hh - (margen + h)), (0, 0), (0, 0)), mode="symmetric")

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
        return R.Malla(V, np.array(F), UV, tex_piso if nombre == "piso" else tex, nombre, {"clase": "fondo", "inferida": float(tapado.mean())})

    X0, X1 = -margen * 0.98, w + margen * 0.98
    cerca = min(cam.dist * 0.6, 12.0)
    horizonte = h / 2
    if y_piso is None or cam.y - y_piso <= 1e-6 or v_union <= horizonte + 4:
        pared = quad([[X0, -margen * 0.98], [X1, -margen * 0.98], [X1, v_union], [X0, v_union]], [z_pared] * 4, "pared")
        piso = quad([[X0, v_union], [X1, v_union], [X1, h + margen * 0.98], [X0, h + margen * 0.98]], [z_pared, z_pared, cerca, cerca], "piso", n=(24, 48))
        return [pared, piso]
    hondo = lambda v: cam.dist - (cam.y - y_piso) * cam.f / max(v - horizonte, 1e-3)    # Z del piso en la fila v
    z_fondo = min(z_pared, hondo(v_union))                                             # la pared, donde el piso se junta con ella
    v_pie = horizonte + (cam.y - y_piso) * cam.f / (cam.dist - z_fondo)
    pared = quad([[X0, -margen * 0.98], [X1, -margen * 0.98], [X1, v_pie], [X0, v_pie]], [z_fondo] * 4, "pared")
    filas_piso = horizonte + (v_pie - horizonte) * np.geomspace(1.0, max(1.001, (h + margen * 0.98 - horizonte) / (v_pie - horizonte)), 65)
    V, F = [], []
    for v in filas_piso:
        z = min(hondo(v), max(cerca, 0.75 * cam.dist))                  # horizontal hasta bien cerca de la cámara (si no, quedaba una pared)
        V.append(cam.desproyectar(np.stack([np.linspace(X0, X1, 25), np.full(25, v)], 1), np.full(25, z)))
    V = np.concatenate(V)
    for j in range(len(filas_piso) - 1):
        for i in range(24):
            k = j * 25 + i
            F += [[k, k + 1, k + 26], [k, k + 26, k + 25]]
    pant, _ = cam.proyectar(V)
    UV = np.stack([(pant[:, 0] + margen) / Ww, (pant[:, 1] + margen) / Hh], 1)
    piso = R.Malla(V, np.array(F), UV, tex_piso, "piso", {"clase": "fondo", "inferida": float(tapado.mean())})
    return [pared, piso]


def construir(img: np.ndarray, figura: np.ndarray, puntos: dict, *, vistas: list | None = None, fondo_limpio: np.ndarray | None = None,
              mapa: np.ndarray | None = None, usar_sam: bool = True, paso_malla: int = 1, cuerpo: Cuerpo | None = None,
              modo: str = "pintado") -> Escena:
    """`img`: el dibujo del alumno. `vistas`: partes que vieron los ojos [(nombre_en, es, máscara)]. `cuerpo`: el ya ajustado de otro
    personaje, para vestirlo con lo de `img` (mismas proporciones y pose). -> Escena."""
    img = np.asarray(img, np.uint8)[..., :3]
    h, w = figura.shape
    cuerpo = cuerpo or ajustar_cuerpo(figura, puntos)
    cam, a, s = cuerpo.cam, cuerpo.a, cuerpo.s
    figura, huecos = _sin_huecos(img, figura)
    if mapa is not None:
        mapa = np.where(huecos, -1, mapa)
    # la silueta incluye el píxel de borde suavizado: así la vista de referencia queda igual
    borde = np.abs(img.astype(int) - _extender(img, ~ndi.binary_dilation(figura, iterations=3)).astype(int)).sum(-1) > 18
    fig_borde = ndi.binary_dilation(figura, structure=CRUZ) & (figura | (borde & ~_es_fondo(img, figura)))
    if mapa is None:
        mapa = P.segmentar(img, figura, usar_sam=usar_sam)
    if fig_borde.any():
        _, (iy, ix) = ndi.distance_transform_edt(mapa < 0, return_indices=True)
        mapa = np.where(fig_borde & (mapa < 0), mapa[iy, ix], mapa)
    mapa, forzadas = P.refinar(img, mapa, puntos)
    piezas = P.nombrar(img, mapa, puntos, vistas, forzadas)
    caras = _triangulos(a["f_body"])
    z_f, z_b = profundidades(cuerpo.V, caras, cam)
    z0 = _rellenar((z_f + z_b) / 2, 0.0)
    uv_c, _ = cam.proyectar(cuerpo.V)
    zonas = _mapa_de_zonas(cuerpo, caras, (w, h))
    codo_y = {z_: float(cam.proyectar(cuerpo.cabeza[a["index"]["lowerarm01" + lado]][None])[0][0, 1]) for z_, lado in ((2, ".L"), (3, ".R"))}
    hombro_y = {z_: float(cam.proyectar(cuerpo.cabeza[a["index"]["upperarm01" + lado]][None])[0][0, 1]) for z_, lado in ((2, ".L"), (3, ".R"))}
    ejes = {z_: cam.proyectar(cuerpo.cabeza[[a["index"][b + lado] for b in ("upperarm01", "lowerarm01", "wrist")]])[0] for z_, lado in ((2, ".L"), (3, ".R"))}
    ids_c = np.unique(caras)
    uv_cuerpo = uv_c[ids_c]
    color_pelo = next((p["color"] for p in piezas if p["clase"] == "pelo"), None) or next((p["color"] for p in piezas if p["clase"] == "sombrero"), None)
    frente_hecho = np.full((h, w), np.nan)
    fr_cabeza = frente_hecho.copy()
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
    fr_cabeza = frente_hecho.copy()
    z_dueno = np.where(mascara_cara, frente_hecho, np.nan)          # profundidad de la dueña de cada píxel (para el anillo prestado)
    anillos: list = []
    por_pieza: dict = {}
    cadera_y = float(cam.proyectar(np.array([cuerpo.cabeza[a["index"][b]] for b in ("upperleg01.L", "upperleg01.R")]))[0][:, 1].mean())
    mapa, piezas = _separar_mangas(mapa, piezas, zonas, hombro_y, codo_y, ejes)
    mapa, piezas = _unir_prendas(mapa, piezas, zonas, ejes)
    mapa = _sin_manchitas(mapa, piezas)
    tapado = _lo_tapado(mapa, piezas, zonas, float(np.mean(list(hombro_y.values()))), cadera_y, s)
    z_cuerpo = _llenar(np.nan_to_num(z_f), ~np.isnan(z_f))
    en_orden = sorted(piezas, key=orden)                                 # lo que se arma después va encima
    turno = np.where(mascara_cara, len(en_orden), -1)
    for i, q in enumerate(en_orden):
        turno[mapa == q["id"]] = i
    for i, p in enumerate(en_orden):
        mask = mapa == p["id"]
        clase = p["clase"]
        mask = mask | (ndi.binary_dilation(mask, structure=np.ones((3, 3), bool)) & (mapa >= 0))      # montan 1 px: sin costuras
        oculto = tapado.get(p["id"])
        if oculto is not None:                                              # borde liso: lo inferido no hereda los dientes de lo que lo tapa
            suave = ndi.gaussian_filter((mask | oculto).astype(np.float64), 1.5) > 0.5
            oculto = suave & (ndi.binary_dilation(oculto, iterations=2)) & (mapa >= 0) & ~mask
            ancho_ = ndi.binary_opening(mask | oculto, structure=np.ones((3, 3), bool), iterations=2)   # sin hilos sueltos
            oculto = oculto & (ancho_ | ndi.binary_dilation(mask, iterations=1))
            mask = mask | oculto
        if clase in ENVUELVEN:                                              # lo que se apoya encima no deja un agujero debajo
            encima = np.zeros_like(mask)
            for q in piezas:
                if q["clase"] in FRENTE:
                    encima |= mapa == q["id"]
            mask = mask | (ndi.binary_closing(mask, structure=CRUZ, iterations=6) & encima)
        base_img = img
        tapada = mask & (mapa != p["id"]) & ~ndi.binary_dilation(mapa == p["id"], structure=np.ones((3, 3), bool))
        if oculto is not None:
            tapada = tapada | oculto                                        # lo agregado lleva su color, no el de lo que lo tapa
        if tapada.any():
            base_img = np.where(tapada[..., None], _extender(img, mapa == p["id"]), img)
        prestado = (mapa >= 0) & (mapa != p["id"]) & ~tapada                 # el anillo y lo de afuera que es de otra pieza: tienen su color
        pts, tri, _borde = malla_de_silueta(mask, paso=paso_malla)
        if not len(tri):
            continue
        zona = np.zeros(len(pts), int)
        filas = np.nonzero(mask.any(1))[0]
        if clase not in DE_CABEZA and clase not in FRENTE and (clase not in RIGIDAS or filas[-1] - filas[0] > 3.2 * s):
            # lo que va apoyado encima (pañuelo, cinturón, adornos) sigue entero al tronco: partido entre tronco y brazo se deshilacha
            pts, tri, zona = _cortar_por_zonas(pts, tri, zonas if oculto is None or clase == "pierna" else np.where(oculto, 0, zonas), clase)
            if clase not in ("mano", "guante", "brazo"):                  # una manga llega por encima del codo; lo de abajo es faldón
                for z_ in (2, 3):
                    m_ = zona == z_
                    if not m_.any():
                        continue
                    nace_del_hombro = pts[m_, 1].min() < hombro_y[z_] + 0.35 * (codo_y[z_] - hombro_y[z_])
                    del_brazo = (zonas == z_) & (mapa >= 0) & (np.arange(h)[:, None] <= codo_y[z_])      # lo que se ve del brazo hasta el codo
                    es_su_manga = nace_del_hombro and (mask & del_brazo).sum() >= 0.5 * max(1, del_brazo.sum())
                    if pts[m_, 1].min() > codo_y[z_] or (m_.mean() < 0.5 and not es_su_manga):
                        zona[m_] = 0                                   # un faldón que solo roza el brazo no se va con él
        en_brazo = np.isin(zonas[mapa == p["id"]], (2, 3)).mean() if (mapa == p["id"]).any() else 0.0
        campo_f, campo_b = _profundidad_pieza(mask, clase, s, z0, z_f, z_b, frente_hecho,
                                              tubo=clase == "pierna" or (clase in ("torso", "vestido") and en_brazo >= 0.5))
        if oculto is not None:                                              # lo agregado, por detrás de lo que lo tapa
            z_tapa = np.where(np.isnan(frente_hecho), z_cuerpo, np.minimum(z_cuerpo, np.nan_to_num(frente_hecho)))
            margen = 0.02 if clase == "pierna" else 0.15                    # reflejado: entre píxeles, el cruce cae justo en el borde
            hondo = np.maximum(margen, campo_f - z_tapa)
            hondo = np.where(ndi.distance_transform_edt(oculto) > 2.0, np.minimum(hondo, 0.3), np.minimum(hondo, 0.8))   # sin púas hacia atrás
            piso = np.where(np.isnan(frente_hecho), campo_f - 0.6, -np.inf)   # si quien lo tapa se arma después, lo hunde _hundir con su profundidad
            campo_f = np.where(oculto, np.minimum(campo_f, np.maximum(z_tapa - hondo, piso)), campo_f)
            campo_b = np.where(oculto, np.minimum(campo_b, campo_f - 0.02), campo_b)
        coords = [pts[:, 1] - 0.5, pts[:, 0] - 0.5]
        zf = ndi.map_coordinates(campo_f, coords, order=1, mode="nearest")
        zb = np.minimum(ndi.map_coordinates(campo_b, coords, order=1, mode="nearest"), zf - 0.02)
        atlas, org, ancho = _atlas(base_img, mask, clase, color_pelo, propio=mapa == p["id"])
        n = len(pts)
        Vp, UVp, Fp, de = _paredes(cam, pts, tri, zf, zb, mask, s, atlas, org, ancho)
        V = np.concatenate([cam.desproyectar(pts, zf), cam.desproyectar(pts, zb), Vp])
        pts_uv = _hacia_adentro(pts, tri, mask, 0.6)            # la espalda no toma el halo del fondo que hay en el borde del dibujo
        UV = np.concatenate([_uv(pts, atlas, org, ancho, False), _uv(pts_uv, atlas, org, ancho, True), UVp])
        F = np.concatenate([tri, tri[:, ::-1] + n, Fp + 2 * n])
        bi, bw = np.zeros((len(pts), 4), np.int32), np.zeros((len(pts), 4), np.float32)
        for z_ in np.unique(zona):
            m_ = zona == z_
            bi[m_], bw[m_] = _pesos(cuerpo, pts[m_], mask, clase, uv_cuerpo, ids_c, zona=int(z_))
        nombre = f"{p['es']}_{p['id']}"
        mallas.append(R.Malla(V, F, UV, atlas, nombre, {"clase": clase, "es": p["es"], "bi": np.concatenate([bi, bi, bi[de]]),
                                                        "bw": np.concatenate([bw, bw, bw[de]]), "inferida": 0.5, "area": p["area"],
                                                        "nucleo": _nucleo(mask & (mapa == p["id"]), atlas, org, ancho)}))
        fr, _ = profundidades(V, F, cam)
        z_dueno = np.where(mapa == p["id"], fr, z_dueno)
        adentro = ~ndi.binary_dilation(mapa == p["id"], structure=np.ones((3, 3), bool), iterations=2)     # lejos de lo propio que se ve
        debajo_de_otra = (mapa >= 0) & (mapa != p["id"]) & (adentro | (turno > i))         # ahí la dueña es la que va delante
        anillos.append((mallas[-1], prestado, debajo_de_otra, fr, atlas, org, ancho, n))
        por_pieza[p["id"]] = (mallas[-1], n)
        frente_hecho = np.where(~np.isnan(fr) & (np.isnan(frente_hecho) | (fr > np.nan_to_num(frente_hecho, nan=-1e9))), fr, frente_hecho)
    mas_cerca, cual = np.where(np.isnan(fr_cabeza), -np.inf, fr_cabeza), np.full((h, w), -1)     # las dos superficies más cercanas por píxel
    segunda = np.full((h, w), -np.inf)
    for k, (_m, _p, _d, fr, *_resto) in enumerate(anillos):
        f_ = np.where(np.isnan(fr), -np.inf, fr)
        antes = f_ > mas_cerca
        segunda = np.where(antes, mas_cerca, np.maximum(segunda, f_))
        cual = np.where(antes, k, cual)
        mas_cerca = np.maximum(mas_cerca, f_)
    for k, (malla, prestado, debajo_de_otra, fr, atlas, org, ancho, n) in enumerate(anillos):
        # donde una pieza de abajo quedó delante de la dueña se la empuja detrás (al girar no deja agujeros); si no, ese borde va transparente
        estorba = debajo_de_otra & ~np.isnan(z_dueno) & (np.nan_to_num(fr, nan=-1e9) > np.nan_to_num(z_dueno) - 0.01)
        if estorba.any():
            propios = ~np.isnan(fr) & ~debajo_de_otra
            piso = np.where(propios, np.where(cual == k, segunda, mas_cerca) + 0.02, -np.inf)
            malla.V = _hundir(cam, malla.V, n, np.where(estorba, np.nan_to_num(z_dueno) - 0.03, np.inf), piso)
            fr = profundidades(malla.V, malla.F, cam)[0]
        delante = np.isnan(z_dueno) | (np.nan_to_num(fr, nan=-1e9) >= np.nan_to_num(z_dueno) - 0.01)
        malla.extra["prestado"] = _recorte(prestado & delante, atlas, org, ancho)
    _adentro_de_la_ropa(cam, por_pieza, piezas, mapa, zonas)
    mallas += _cerrar_espaldas(cam, img, mapa, piezas, por_pieza, zonas, color_pelo, paso_malla)
    marcas = _marcas_de_la_cara(cam, puntos, frente_hecho) if mascara_cara.sum() > 20 else {}
    z_pared = float(np.nanmin(z_b)) - 3.0 if not np.isnan(z_b).all() else -6.0
    y_piso = min((float(np.percentile(m.V[:, 1], 0.1)) for m in mallas if "bi" in m.extra), default=None)
    mallas = _fondo(img, figura, fondo_limpio, cam, z_pared, s, huecos, y_piso, pixel=modo == "pixel") + mallas
    if modo == "pixel":                                         # cada píxel del dibujo se ve tal cual, sin mezclar con sus vecinos
        for m in mallas:
            m.extra["vecino"] = True
    huesos = {"nombres": a["bones"], "padre": [int(v) for v in a["parent"]], "cabeza": cuerpo.cabeza, "cola": cuerpo.cola}
    informe = {"px_por_dm": round(float(s), 3), "ajuste_px": cuerpo.error_px, "marcas": marcas,
               "piezas": [{"nombre": m.nombre, "clase": m.extra["clase"], "triangulos": int(len(m.F))} for m in mallas],
               "inferido": "todo lo que no se ve desde la cámara de la referencia (espalda, costados, lo tapado)"}
    return Escena(cam, mallas, huesos, informe)


def _marcas_de_la_cara(cam: R.Camara, puntos: dict, frente_hecho: np.ndarray) -> dict:
    """Ojos, frente, nariz y mentón en 3D (sobre la superficie de la cabeza), para poder pedir poses con solo posiciones."""
    def p(n):
        return np.array(puntos[n][:2]) if n in puntos and puntos[n][2] >= 0.3 else None

    uv = {n: p(k) for n, k in (("ojo_i", "ojo_i"), ("ojo_d", "ojo_d"), ("nariz", "nariz"), ("menton", "cara_8"))}
    cejas = [p(f"cara_{k}") for k in (19, 24)]
    cejas = np.mean([c for c in cejas if c is not None], 0) if any(c is not None for c in cejas) else None
    if cejas is not None and uv["menton"] is not None:
        uv["frente"] = np.array([cejas[0], cejas[1] - 0.45 * (uv["menton"][1] - cejas[1])])
    z_medio = float(np.nanmedian(frente_hecho)) if not np.isnan(frente_hecho).all() else 0.0
    h, w = frente_hecho.shape
    out = {}
    for n, q in uv.items():
        if q is None:
            continue
        x, y = int(np.clip(q[0], 0, w - 1)), int(np.clip(q[1], 0, h - 1))
        z = frente_hecho[y, x]
        out[n] = cam.desproyectar(q[None], np.array([z_medio if np.isnan(z) else z]))[0].tolist()
    return out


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
    bi, bw = a["bi"][usados].astype(np.int32), a["bw"][usados].astype(np.float32)
    nucleo = _nucleo(mask, atlas, org, ancho)
    # la textura de atrás solo en triángulos enteros que miran hacia atrás: mezclada en uno solo, muestrea cualquier cosa del atlas
    de_atras = atras[tri].all(1) & (N[tri][:, :, 2].mean(1) < 0)
    n_cab = len(V)
    F_cab = np.where(de_atras[:, None], tri + n_cab, tri)
    cabeza_real = R.Malla(np.concatenate([V, V]), F_cab, np.concatenate([UVf, UVa]), atlas, "cabeza",
                          {"clase": "cara", "es": "cabeza", "bi": np.concatenate([bi, bi]), "bw": np.concatenate([bw, bw]), "inferida": float(atras.mean()),
                           "area": int(mask.sum()), "nucleo": nucleo})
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
