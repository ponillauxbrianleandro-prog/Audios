"""Otra pose, otra cámara y otro tamaño para un modelo ya armado (prueba 2 y animación).

El cuerpo no cambia de proporciones: cada pieza sigue a sus huesos (mezcla lineal de pieles) partiendo de la pose de la referencia. Las poses son
giros de articulaciones en grados alrededor de los ejes del mundo (x = derecha de la imagen, que es la izquierda del personaje; y arriba; z hacia la
cámara). También se puede pedir la pose con solo posiciones (ojos, frente, hombros…): se ajustan los giros hasta que caen ahí."""
from __future__ import annotations

import math

import os

import numpy as np
from scipy import ndimage as ndi
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation

from ..pro3d import anatomia as A
from .tresde import raster as R
from .tresde.construir import Escena

# .L = izquierda del personaje (+x en la imagen); giros (x, y, z) en grados
CON_ASIENTO = {"sentado"}
POSES = {
    "reposo": {},
    "saludo": {"upperarm01.R": (0, 0, -48), "lowerarm01.R": (0, 0, -88), "head": (0, 0, 5), "neck02": (0, 8, 0)},
    "brazos_en_jarra": {"upperarm01.R": (0, 0, -32), "lowerarm01.R": (0, 0, 70), "upperarm01.L": (0, 0, 32), "lowerarm01.L": (0, 0, -70)},
    "brazos_arriba": {"upperarm01.R": (0, 0, -115), "lowerarm01.R": (0, 0, -20), "upperarm01.L": (0, 0, 115), "lowerarm01.L": (0, 0, 20)},
    "caminando": {"upperleg01.L": (-26, 0, 0), "lowerleg01.L": (10, 0, 0), "upperleg01.R": (18, 0, 0), "lowerleg01.R": (26, 0, 0),
                  "upperarm01.L": (18, 0, 0), "upperarm01.R": (-22, 0, 0), "lowerarm01.R": (-18, 0, 0), "spine03": (0, 5, 0)},
    "corriendo": {"upperleg01.L": (-55, 0, 0), "lowerleg01.L": (62, 0, 0), "upperleg01.R": (30, 0, 0), "lowerleg01.R": (70, 0, 0),
                  "upperarm01.L": (38, 0, 8), "lowerarm01.L": (-75, 0, 0), "upperarm01.R": (-48, 0, -8), "lowerarm01.R": (-75, 0, 0), "spine03": (8, 8, 0)},
    "sentado": {"upperleg01.L": (-86, 0, 4), "lowerleg01.L": (86, 0, 0), "upperleg01.R": (-86, 0, -4), "lowerleg01.R": (86, 0, 0),
                "upperarm01.L": (-18, 0, 0), "lowerarm01.L": (-55, 0, 0), "upperarm01.R": (-18, 0, 0), "lowerarm01.R": (-55, 0, 0)},
    "mirando_al_costado": {"head": (0, 28, 0), "neck02": (0, 10, 0), "spine03": (0, 8, 0)},
    "agachado": {"upperleg01.L": (-70, 0, 6), "lowerleg01.L": (105, 0, 0), "upperleg01.R": (-70, 0, -6), "lowerleg01.R": (105, 0, 0), "spine03": (28, 0, 0),
                 "head": (-18, 0, 0), "upperarm01.L": (-30, 0, 0), "upperarm01.R": (-30, 0, 0)},
}

ARTICULACIONES = {"hombro_i": "upperarm01.L", "hombro_d": "upperarm01.R", "codo_i": "lowerarm01.L", "codo_d": "lowerarm01.R", "muneca_i": "wrist.L",
                  "muneca_d": "wrist.R", "cadera_i": "upperleg01.L", "cadera_d": "upperleg01.R", "rodilla_i": "lowerleg01.L", "rodilla_d": "lowerleg01.R",
                  "tobillo_i": "foot.L", "tobillo_d": "foot.R",
                  # nudillo, pulgar y punta del pie: fijan también el giro de la mano y del pie
                  "nudillo_i": "finger3-1.L", "nudillo_d": "finger3-1.R", "pulgar_i": "finger1-2.L", "pulgar_d": "finger1-2.R",
                  "punta_i": "toe3-1.L", "punta_d": "toe3-1.R"}
# cuánto puede girar cada hueso al ajustar posiciones (rad, una desviación)
LIBRES_AJUSTE = {"spine03": 0.25, "neck02": 0.25, "head": 0.3, "upperarm01.L": 1.3, "upperarm01.R": 1.3, "lowerarm01.L": 1.4, "lowerarm01.R": 1.4,
                 "upperleg01.L": 0.9, "upperleg01.R": 0.9, "lowerleg01.L": 0.9, "lowerleg01.R": 0.9, "wrist.L": 0.5, "wrist.R": 0.5,
                 "foot.L": 0.4, "foot.R": 0.4}


def esqueleto(esc: Escena) -> dict:
    nombres = list(esc.huesos["nombres"])
    return {"bones": nombres, "index": {b: i for i, b in enumerate(nombres)}, "parent": np.asarray(esc.huesos["padre"]),
            "head": np.asarray(esc.huesos["cabeza"], float), "tail": np.asarray(esc.huesos["cola"], float)}


def en_radianes(pose: dict) -> dict:
    return {b: Rotation.from_euler("xyz", g, degrees=True).as_rotvec() for b, g in pose.items()}


def transformaciones(esc: Escena, pose: dict, root=(0.0, 0.0, 0.0), root_t=(0.0, 0.0, 0.0)) -> np.ndarray:
    """Matrices 3×4 por hueso respecto de la pose de la referencia. `pose`: {hueso: vector de giro (rad)}."""
    return A.matrices(esqueleto(esc), pose, root, root_t)


def _mover(M: np.ndarray, V: np.ndarray, bi: np.ndarray, bw: np.ndarray) -> np.ndarray:
    out = np.zeros_like(V, dtype=float)
    for k in range(bi.shape[1]):
        T = M[bi[:, k]]
        out += bw[:, k:k + 1] * (np.einsum("nij,nj->ni", T[:, :, :3], V) + T[:, :, 3])
    return out


def al_piso(esc: Escena, posada: Escena) -> np.ndarray:
    """Cuánto subir o bajar al personaje posado para que su punto más bajo apoye donde apoyaba (nadie queda flotando ni hundido)."""
    def minimo(e):
        return min((float(np.percentile(m.V[:, 1], 0.2)) for m in e.mallas if "bi" in m.extra), default=0.0)
    return np.array([0.0, minimo(esc) - minimo(posada), 0.0])


def asiento(esc: Escena) -> list:
    """Un banquito bajo la cadera (para sentarse: el personaje no queda en el aire)."""
    idx = {b: i for i, b in enumerate(esc.huesos["nombres"])}
    cad = (esc.huesos["cabeza"][idx["upperleg01.L"]] + esc.huesos["cabeza"][idx["upperleg01.R"]]) / 2
    piso = min(float(np.percentile(m.V[:, 1], 0.2)) for m in esc.mallas if "bi" in m.extra)
    alto = cad[1] - 0.55
    x0, x1, z0, z1 = cad[0] - 1.5, cad[0] + 1.5, cad[2] - 1.6, cad[2] + 0.4
    V = np.array([[x, y, z] for z in (z0, z1) for y in (piso, alto) for x in (x0, x1)], float)
    F = np.array([[0, 2, 1], [1, 2, 3], [4, 5, 6], [5, 7, 6], [2, 6, 3], [3, 6, 7], [0, 4, 2], [2, 4, 6], [1, 3, 5], [3, 7, 5]])
    tex = np.zeros((4, 4, 4), np.uint8)
    tex[...] = (104, 80, 60, 255)
    tex[0] = (132, 104, 80, 255)
    UV = np.where(V[:, 1:2] > alto - 1e-3, 0.1, 0.8)
    UV = np.concatenate([np.full((len(V), 1), 0.5), UV], 1)
    return [R.Malla(V, F, UV, tex, "banquito", {"clase": "utileria"})]


def aplicar(esc: Escena, M: np.ndarray, pesos=None) -> Escena:
    """La escena en la pose dada. `pesos`: {índice de malla: (bi, bw)} para probar otra forma de seguir a los huesos."""
    mallas = []
    for i, m in enumerate(esc.mallas):
        if "bi" not in m.extra:
            mallas.append(m)
            continue
        bi, bw = (pesos or {}).get(i, (m.extra["bi"], m.extra["bw"]))
        mallas.append(R.Malla(_mover(M, m.V, bi, bw), m.F, m.UV, m.tex, m.nombre, {**m.extra, "bi": bi, "bw": bw}))
    huesos = dict(esc.huesos)
    for clave in ("cabeza", "cola"):
        P = np.asarray(esc.huesos[clave], float)
        huesos[clave] = np.einsum("nij,nj->ni", M[:, :, :3], P) + M[:, :, 3]
    informe = dict(esc.informe)
    marcas = informe.get("marcas")
    if marcas:
        h = list(esc.huesos["nombres"]).index("head")
        informe["marcas"] = {n: (M[h][:, :3] @ np.asarray(p, float) + M[h][:, 3]).tolist() for n, p in marcas.items()}
    return Escena(esc.cam, mallas, huesos, informe)


def marcas(esc: Escena) -> dict:
    """Puntos con nombre del modelo: articulaciones y rasgos de la cara (estos, pegados a la cabeza)."""
    idx = {b: i for i, b in enumerate(esc.huesos["nombres"])}
    out = {n: np.asarray(esc.huesos["cabeza"][idx[b]], float) for n, b in ARTICULACIONES.items() if b in idx}
    out.update({n: np.asarray(p, float) for n, p in esc.informe.get("marcas", {}).items()})
    return out


def camara(esc: Escena, *, giro: float = 0.0, subida: float = 0.0, zoom: float = 1.0, tam: tuple | None = None, centrar: bool = True,
           margen: float = 0.04) -> R.Camara:
    """Cámara nueva. Centrada en el personaje y sin cortarlo: si con ese zoom no entra, se aleja lo justo."""
    c = esc.cam
    w, h = tam or c.size
    f = c.f * zoom * (h / c.size[1])
    cuerpo = [m.V for m in esc.mallas if "bi" in m.extra]
    P = np.concatenate(cuerpo) if cuerpo else np.zeros((1, 3))
    lo, hi = P.min(0), P.max(0)
    centro = (lo + hi) / 2 if centrar else np.array([c.x, c.y, 0.0])
    pivote = tuple(float(v) for v in centro)
    cam = R.Camara(f, c.dist, float(centro[0]), float(centro[1]), (int(w), int(h)), giro=math.radians(giro), pivote=pivote, subida=math.radians(subida))
    for _ in range(3):
        uv, _z = cam.proyectar(P)
        ancho, alto = uv[:, 0].max() - uv[:, 0].min(), uv[:, 1].max() - uv[:, 1].min()
        k = min(1.0, w * (1 - 2 * margen) / max(ancho, 1), h * (1 - 2 * margen) / max(alto, 1))
        if k >= 0.999:
            break
        cam = R.Camara(cam.f * k, cam.dist, cam.x, cam.y, cam.size, giro=cam.giro, pivote=cam.pivote, subida=cam.subida)
    return cam


def ajustar_a_posiciones(esc: Escena, posiciones: dict, *, cam: R.Camara | None = None, iteraciones: int = 200) -> dict:
    """`posiciones`: {nombre: (x, y)} en píxeles de la imagen nueva (cualquiera de `marcas`). -> {"M", "cam", "error_px", "max_px"}.

    Las proporciones no se tocan: solo giran articulaciones, se traslada el cuerpo y la cámara se acerca o aleja."""
    cam = cam or esc.cam
    base = marcas(esc)
    nombres = [n for n in posiciones if n in base]
    if len(nombres) < 4:
        raise ValueError("hacen falta al menos 4 posiciones conocidas (ojos, hombros, codos…)")
    obs = np.array([posiciones[n][:2] for n in nombres], float)
    huesos = [b for b in LIBRES_AJUSTE if b in esc.huesos["nombres"]]
    idx = {b: i for i, b in enumerate(esc.huesos["nombres"])}
    hueso_de = [idx["head"] if n in esc.informe.get("marcas", {}) else idx[ARTICULACIONES[n]] for n in nombres]
    P0 = np.array([base[n] for n in nombres])
    uv0, _ = cam.proyectar(P0)
    zoom0 = math.log(max(1e-3, np.linalg.norm(obs - obs.mean(0)) / max(1e-6, np.linalg.norm(uv0 - uv0.mean(0)))))
    esq = esqueleto(esc)
    despl = (obs.mean(0) - uv0.mean(0)) / max(cam.f / cam.dist, 1e-6)
    x0 = np.concatenate([np.zeros(3), [despl[0], -despl[1], 0.0], [zoom0], np.zeros(3 * len(huesos))])
    sd = np.concatenate([[0.2, 0.6, 0.2], [4.0, 4.0, 1.0], [0.5], np.repeat([LIBRES_AJUSTE[b] for b in huesos], 3)])
    previo = x0.copy()
    previo[7:] = 0.0

    def armar(x):
        pose = {b: x[7 + 3 * i:10 + 3 * i] for i, b in enumerate(huesos)}
        M = A.matrices(esq, pose, x[:3], x[3:6])
        k = math.exp(float(x[6]))
        c = R.Camara(cam.f * k, cam.dist, cam.x, cam.y, cam.size, giro=cam.giro, pivote=cam.pivote, subida=cam.subida)
        return M, c

    def res(x):
        M, c = armar(x)
        P = np.einsum("nij,nj->ni", M[hueso_de, :, :3], P0) + M[hueso_de, :, 3]
        uv, _ = c.proyectar(P)
        return np.concatenate([(uv - obs).ravel() / 1.0, (x - previo) / sd * 0.6])

    mejor = None
    for giro_inicial in (0.0, -0.5, 0.5):
        xi = x0.copy()
        xi[1] = giro_inicial
        sol = least_squares(res, xi, method="trf", loss="soft_l1", f_scale=2.0, max_nfev=iteraciones)
        if mejor is None or sol.cost < mejor.cost:
            mejor = sol
    M, c = armar(mejor.x)
    P = np.einsum("nij,nj->ni", M[hueso_de, :, :3], P0) + M[hueso_de, :, 3]
    uv, _ = c.proyectar(P)
    err = {n: round(float(np.linalg.norm(uv[i] - obs[i])), 2) for i, n in enumerate(nombres)}
    x = mejor.x
    return {"M": M, "cam": c, "error_px": err, "max_px": round(max(err.values()), 2),
            "pose": {b: x[7 + 3 * i:10 + 3 * i].copy() for i, b in enumerate(huesos)}, "raiz_giro": x[:3].copy(), "raiz_t": x[3:6].copy()}


# ------------------------------------------------------------------------------------------------ sin telarañas al doblar
def _aristas(F: np.ndarray) -> np.ndarray:
    e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    return np.unique(np.sort(e, 1), axis=0)


def _rotaciones(S: np.ndarray) -> np.ndarray:
    """La rotación más cercana a cada matriz 3×3 (con autovectores de SᵀS: igual que con SVD, bastante más rápido)."""
    _w, V = np.linalg.eigh(np.swapaxes(S, 1, 2) @ S)                        # autovalores de menor a mayor
    v1, v2 = V[:, :, 2], V[:, :, 1]
    u1 = np.einsum("nij,nj->ni", S, v1)
    u1 /= np.maximum(np.linalg.norm(u1, axis=1, keepdims=True), 1e-12)
    u2 = np.einsum("nij,nj->ni", S, v2)
    u2 -= u1 * np.sum(u1 * u2, 1, keepdims=True)
    largo = np.linalg.norm(u2, axis=1, keepdims=True)
    u2 = np.where(largo > 1e-12, u2 / np.maximum(largo, 1e-12), 0.0)
    plano = largo[:, 0] <= 1e-12                                            # aristas en una sola línea: cualquier perpendicular
    if plano.any():
        otro = np.where(np.abs(u1[plano, :1]) < 0.9, [1.0, 0.0, 0.0], [0.0, 1.0, 0.0])
        q = np.cross(u1[plano], otro)
        u2[plano] = q / np.maximum(np.linalg.norm(q, axis=1, keepdims=True), 1e-12)
    U = np.stack([u1, u2, np.cross(u1, u2)], 2)                              # las dos bases son derechas: nunca sale un espejo
    Vd = np.stack([v1, v2, np.cross(v1, v2)], 2)
    return Vd @ np.swapaxes(U, 1, 2)


def _sumar(i: np.ndarray, valores: np.ndarray, n: int) -> np.ndarray:
    return np.stack([np.bincount(i, weights=valores[:, k], minlength=n) for k in range(valores.shape[1])], 1)


def _preparar_arap(V0: np.ndarray, F: np.ndarray, rigidez: np.ndarray) -> tuple:
    from scipy import sparse
    from scipy.sparse.linalg import factorized
    n = len(V0)
    e = _aristas(F)
    i = np.concatenate([e[:, 0], e[:, 1]])
    j = np.concatenate([e[:, 1], e[:, 0]])
    grado = np.bincount(i, minlength=n).astype(float)
    A_ = sparse.coo_matrix((-np.ones(len(i)), (i, j)), shape=(n, n)).tocsr() + sparse.diags(grado + rigidez)
    return i, j, V0[i] - V0[j], factorized(A_.tocsc())


def _relajar_malla(V0: np.ndarray, F: np.ndarray, V1: np.ndarray, rigidez: np.ndarray, vueltas: int, listo: tuple | None = None) -> np.ndarray:
    """Lo más rígida posible (ARAP): conserva los largos de las aristas de la referencia sin salirse de la pose pedida (V1)."""
    n = len(V0)
    i, j, e0, resolver = listo or _preparar_arap(V0, F, rigidez)
    P = V1.copy()
    for _ in range(vueltas):
        e = P[i] - P[j]
        S = _sumar(i, (e0[:, :, None] * e[:, None, :]).reshape(-1, 9), n).reshape(n, 3, 3)
        Rm = _rotaciones(S)
        b = _sumar(i, 0.5 * np.einsum("nij,nj->ni", Rm[i] + Rm[j], e0), n) + rigidez[:, None] * V1
        P = np.stack([resolver(b[:, k]) for k in range(3)], 1)
    return P


def _un_solo_hueso(m) -> bool:
    """Toda la pieza pegada a un mismo hueso: ya quedó rígida y exacta, no hay nada que relajar."""
    mayor = m.extra["bw"].max(1)
    if mayor.min() < 0.999:
        return False
    return len(np.unique(m.extra["bi"][np.arange(len(mayor)), m.extra["bw"].argmax(1)])) == 1


def relajar(ref: Escena, posada: Escena, vueltas: int = 12) -> Escena:
    """Suaviza los pliegues de cada pieza: donde sigue a un solo hueso queda en su lugar (< 0,5 % del ancho de hombros); donde mezcla
    huesos recupera los largos de la referencia. Las piezas se relajan en paralelo y lo que no depende de la pose se calcula una vez."""
    from concurrent.futures import ThreadPoolExecutor

    def una(par):
        m0, m = par
        if "bi" not in m.extra or len(m.F) < 4 or np.abs(m.V - m0.V).max() < 1e-6 or _un_solo_hueso(m):
            return m
        mayor = m.extra["bw"].max(1)
        rigidez = 0.005 + 0.3 * np.clip((mayor - 0.95) / 0.05, 0.0, 1.0) ** 2
        clave = (id(m0.V), id(m0.F), hash(rigidez.tobytes()))
        listo = getattr(m0, "_arap", None)
        if listo is None or listo[0] != clave:
            listo = (clave, _preparar_arap(m0.V, m0.F, rigidez))
            m0._arap = listo
        V = _relajar_malla(m0.V, m.F, m.V, rigidez, vueltas, listo[1])
        return R.Malla(V, m.F, m.UV, m.tex, m.nombre, m.extra)

    pares = list(zip(ref.mallas, posada.mallas))
    with ThreadPoolExecutor(max_workers=min(4, os.cpu_count() or 1)) as equipo:
        mallas = list(equipo.map(una, pares))
    mallas += posada.mallas[len(ref.mallas):]
    return Escena(posada.cam, respetar_capas(ref, mallas), posada.huesos, posada.informe)


DE_ADENTRO = ("pierna", "calzado")
DE_AFUERA = ("torso", "vestido", "capa")


def _mapa_z(P: np.ndarray, origen: np.ndarray, forma: tuple, celda: float) -> tuple:
    """Máximo y mínimo de z de los puntos en una grilla de frente (x, y)."""
    ij = np.clip(((P[:, :2] - origen) / celda).astype(int), 0, np.array(forma) - 1)
    plano = ij[:, 0] * forma[1] + ij[:, 1]
    hi, lo = np.full(forma[0] * forma[1], -np.inf), np.full(forma[0] * forma[1], np.inf)
    np.maximum.at(hi, plano, P[:, 2])
    np.minimum.at(lo, plano, P[:, 2])
    hi, lo = hi.reshape(forma), lo.reshape(forma)
    return ndi.maximum_filter(hi, 5), ndi.minimum_filter(lo, 5)


def _es_manga(ref: Escena, m) -> bool:
    nombres = ref.huesos["nombres"]
    brazo = np.array([("arm" in b) or b.startswith(("wrist", "finger", "metacarpal")) for b in nombres])
    return float(brazo[m.extra["bi"][np.arange(len(m.V)), m.extra["bw"].argmax(1)]].mean()) >= 0.6


def _rampa(e: np.ndarray, i: np.ndarray, j: np.ndarray, largo: np.ndarray, pendiente: float = 0.5, vueltas: int = 60) -> np.ndarray:
    for _ in range(vueltas):
        nuevo = e.copy()
        np.maximum.at(nuevo, i, e[j] - pendiente * largo)
        if np.abs(nuevo - e).max() < 1e-4:
            break
        e = nuevo
    return e


def cara_de_afuera(m0, celda: float = 0.15) -> np.ndarray:
    """Qué puntos de una prenda (en reposo) son su frente: los de la mitad de adelante de su propio grosor."""
    origen = m0.V[:, :2].min(0) - celda
    forma = tuple((np.ceil((m0.V[:, :2].max(0) - origen) / celda).astype(int) + 2).tolist())
    hi, lo = _mapa_z(m0.V, origen, forma, celda)
    ij = tuple(np.clip(((m0.V[:, :2] - origen) / celda).astype(int), 0, np.array(forma) - 1).T)
    return m0.V[:, 2] >= (hi[ij] + lo[ij]) / 2


def atraviesan(ref: Escena, posada_: Escena, cam) -> tuple:
    """Píxeles donde una pierna se ve a través del frente de la ropa. -> (fracción de lo tapado, máscara)."""
    fuera, dentro = [], []
    for m0, m in zip(ref.mallas, posada_.mallas):
        clase = m0.extra.get("clase")
        if clase in DE_AFUERA and "bi" in m0.extra and len(m.F) and not _es_manga(ref, m0) and not m0.extra.get("solo_atras"):
            d = cara_de_afuera(m0)
            F = m.F[d[m.F].all(1)]
            if len(F):
                fuera.append(R.Malla(m.V, F, m.UV, m.tex, m.nombre, m.extra))
        elif clase in DE_ADENTRO and "bi" in m0.extra:
            dentro.append(m)
    w, h = cam.size
    if not fuera or not dentro:
        return 0.0, np.zeros((h, w), bool)
    bo = R.dibujar(fuera, cam, ss=1, buffers=True)[1]
    bi = R.dibujar(dentro, cam, ss=1, buffers=True)[1]
    base = ndi.binary_erosion(bo["pieza"] >= 0, iterations=max(1, h // 200)) & (bi["pieza"] >= 0)
    mal = base & (bi["z"] < bo["z"] - 0.15)
    return float(mal.sum() / max(1, base.sum())), mal


def respetar_capas(ref: Escena, mallas: list, *, celda: float = 0.15, tope: float = 1.6) -> list:
    """La ropa de afuera no se deja atravesar por las piernas: su frente sigue delante de ellas y su espalda detrás. Si la pierna se va muy
    lejos (sentado), la tela no la persigue: el empuje se apaga."""
    dentro = [i for i, m in enumerate(ref.mallas) if m.extra.get("clase") in DE_ADENTRO and "bi" in m.extra]
    fuera = [i for i, m in enumerate(ref.mallas) if m.extra.get("clase") in DE_AFUERA and "bi" in m.extra and len(m.F)
             and not _es_manga(ref, m)]
    if not dentro or not fuera or all(mallas[i] is ref.mallas[i] for i in dentro):
        return mallas
    Q0 = np.concatenate([ref.mallas[i].V for i in dentro])
    Q = np.concatenate([mallas[i].V for i in dentro])
    todo = np.concatenate([Q0, Q] + [ref.mallas[i].V for i in fuera])
    origen = todo[:, :2].min(0) - celda
    forma = tuple((np.ceil((todo[:, :2].max(0) - origen) / celda).astype(int) + 2).tolist())
    hi0, lo0 = _mapa_z(Q0, origen, forma, celda)
    hi, lo = _mapa_z(Q, origen, forma, celda)
    en_celda = lambda P: tuple(np.clip(((P[:, :2] - origen) / celda).astype(int), 0, np.array(forma) - 1).T)           # noqa: E731
    out = list(mallas)
    for i in fuera:
        m0, m = ref.mallas[i], mallas[i]
        a0, a1 = en_celda(m0.V), en_celda(m.V)
        delante = np.zeros(len(m0.V), bool) if m0.extra.get("solo_atras") else cara_de_afuera(m0, celda)     # la hoja de la espalda, detrás
        # el margen en reposo nunca pasa lo que ya había (la vista de la referencia queda igual)
        margen_f = np.where(np.isfinite(hi0[a0]), np.minimum(0.12, m0.V[:, 2] - hi0[a0]), 0.12)
        margen_b = np.where(np.isfinite(lo0[a0]), np.minimum(0.12, lo0[a0] - m0.V[:, 2]), 0.12)
        techo, piso = hi[a1], lo[a1]
        empuje = np.zeros(len(m.V))
        f = delante & np.isfinite(techo)
        empuje[f] = np.maximum(0.0, techo[f] + margen_f[f] - m.V[f, 2])
        b = ~delante & np.isfinite(piso)
        empuje[b] = -np.maximum(0.0, m.V[b, 2] - (piso[b] - margen_b[b]))
        grande = np.abs(empuje) > tope
        empuje[grande] *= np.clip(2.0 - np.abs(empuje[grande]) / tope, 0.0, 1.0)
        if not np.abs(empuje).max() > 1e-6:
            continue
        # sin abolladuras: el empuje baja en rampa suave por la malla (así no se estiran aristas de golpe)
        e = _aristas(m0.F)
        ii, jj = np.concatenate([e[:, 0], e[:, 1]]), np.concatenate([e[:, 1], e[:, 0]])
        largo = np.linalg.norm(m0.V[ii] - m0.V[jj], axis=1)
        empuje = _rampa(np.maximum(empuje, 0.0), ii, jj, largo) - _rampa(np.maximum(-empuje, 0.0), ii, jj, largo)
        V = m.V.copy()
        V[:, 2] += empuje
        out[i] = R.Malla(V, m.F, m.UV, m.tex, m.nombre, m.extra)
    return out


# ------------------------------------------------------------------------------------------------ otras formas de seguir a los huesos
def _vecinos(F: np.ndarray, n: int):
    from scipy import sparse
    i = np.concatenate([F[:, 0], F[:, 1], F[:, 2]])
    j = np.concatenate([F[:, 1], F[:, 2], F[:, 0]])
    W = sparse.coo_matrix((np.ones(len(i)), (i, j)), shape=(n, n)).tocsr()
    W = W + W.T
    W.data[:] = 1.0
    grado = np.asarray(W.sum(1)).ravel()
    return sparse.diags(1.0 / np.maximum(grado, 1)) @ W


def pesos_suavizados(esc: Escena, vueltas: int = 12) -> dict:
    """Reparte los pesos a lo largo de la malla (sin saltos entre huesos: menos pliegues duros)."""
    out = {}
    n_huesos = len(esc.huesos["nombres"])
    for i, m in enumerate(esc.mallas):
        if "bi" not in m.extra:
            continue
        W = np.zeros((len(m.V), n_huesos))
        for k in range(4):
            np.add.at(W, (np.arange(len(m.V)), m.extra["bi"][:, k]), m.extra["bw"][:, k])
        T = _vecinos(m.F, len(m.V))
        for _ in range(vueltas):
            W = 0.5 * W + 0.5 * (T @ W)
        orden = np.argsort(-W, axis=1)[:, :4]
        bw = np.take_along_axis(W, orden, 1)
        out[i] = (orden.astype(np.int32), (bw / np.maximum(bw.sum(1, keepdims=True), 1e-9)).astype(np.float32))
    return out


def pesos_por_zona(esc: Escena) -> dict:
    """Cada vértice sigue a un solo hueso, el dominante de su zona: no hay «telaraña» entre brazo y torso (las piezas se doblan en el corte)."""
    out = {}
    for i, m in enumerate(esc.mallas):
        if "bi" not in m.extra:
            continue
        dom = m.extra["bi"][np.arange(len(m.V)), np.argmax(m.extra["bw"], 1)]
        bi = np.zeros((len(m.V), 4), np.int32)
        bw = np.zeros((len(m.V), 4), np.float32)
        bi[:, 0], bw[:, 0] = dom, 1.0
        out[i] = (bi, bw)
    return out
