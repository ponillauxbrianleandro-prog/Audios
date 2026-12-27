"""Cuerpo anatómico con esqueleto (datos CC0 de MakeHuman) y ajuste de pose y cámara a puntos OBSERVADOS en un dibujo. Solo NumPy/SciPy.

Unidades: decímetros, Y arriba, Z hacia la cámara. La cámara mira hacia -Z, en perspectiva. Lo que el dibujo no muestra (el lado oculto) sale de la anatomía: es INFERIDO."""
from __future__ import annotations

from pathlib import Path

import numpy as np
from scipy.optimize import least_squares

DATA = Path(__file__).resolve().parent / "data" / "anatomia_cc0.npz"


def cargar(ruta=None) -> dict:
    with np.load(ruta or DATA, allow_pickle=False) as z:
        a = {k: z[k] for k in z.files}
    a["bones"] = [str(b) for b in a["bones"]]
    a["index"] = {b: i for i, b in enumerate(a["bones"])}
    return a


def morfar(a: dict, pesos: dict) -> dict:
    """Copia de la anatomía con los rasgos graduados (`pesos`: {nombre: -1..1})."""
    V = a["V"].astype(np.float64)
    for nombre, w in (pesos or {}).items():
        signo = "mas" if w >= 0 else "menos"
        clave = f"morph_{nombre}_{signo}"
        if clave + "_i" not in a:
            if w < 0 and f"morph_{nombre}_mas_i" in a:      # rasgo de un solo sentido
                continue
            raise KeyError(f"rasgo desconocido: {nombre}")
        V[a[clave + "_i"]] += abs(float(w)) * a[clave + "_d"]
    return {**a, "V": V}


def rotacion(v) -> np.ndarray:
    """Vector eje-ángulo (rad) -> matriz 3×3 (Rodrigues)."""
    v = np.asarray(v, float)
    t = float(np.linalg.norm(v))
    if t < 1e-12:
        return np.eye(3)
    k = v / t
    K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + np.sin(t) * K + (1 - np.cos(t)) * K @ K


def matrices(a: dict, pose: dict, root=(0.0, 0.0, 0.0), root_t=(0.0, 0.0, 0.0)) -> np.ndarray:
    """Transformación 3×4 de cada hueso. `pose`: {hueso: eje-ángulo en ejes del MUNDO en reposo}; `root`/`root_t`: giro (alrededor de la pelvis) y traslación del cuerpo."""
    n = len(a["bones"])
    R = np.zeros((n, 3, 3))
    t = np.zeros((n, 3))
    pivot = a["head"][a["index"]["root"]].astype(float)
    R0 = rotacion(root)
    t0 = pivot + np.asarray(root_t, float) - R0 @ pivot
    for i, name in enumerate(a["bones"]):
        p = int(a["parent"][i])
        Rp, tp = (R0, t0) if p < 0 else (R[p], t[p])
        v = pose.get(name)
        if v is None:
            R[i], t[i] = Rp, tp
        else:
            L = rotacion(v)
            h = a["head"][i].astype(float)
            R[i] = Rp @ L
            t[i] = Rp @ (h - L @ h) + tp
    return np.concatenate([R, t[..., None]], axis=2)


def deformar(a: dict, M: np.ndarray, ids=None) -> np.ndarray:
    """Mezcla lineal de pieles (4 huesos por vértice)."""
    ids = slice(None) if ids is None else ids
    V = a["V"][ids].astype(float)
    bi, bw = a["bi"][ids], a["bw"][ids]
    out = np.zeros_like(V)
    for k in range(4):
        m = M[bi[:, k]]
        out += bw[:, k:k + 1] * (np.einsum("nij,nj->ni", m[:, :, :3], V) + m[:, :, 3])
    return out


def punta(a: dict, M: np.ndarray, hueso: str, cual: str = "head") -> np.ndarray:
    i = a["index"][hueso]
    p = a[cual][i].astype(float)
    return M[i][:, :3] @ p + M[i][:, 3]


def proyectar(P: np.ndarray, cam: dict) -> np.ndarray:
    """Cámara de agujero en (cx_mundo, cy_mundo, dist) mirando a -Z; `f` en píxeles; el punto principal es el centro de la imagen."""
    P = np.atleast_2d(P)
    w, h = cam["size"]
    z = cam["dist"] - P[:, 2]
    return np.stack([w / 2 + cam["f"] * (P[:, 0] - cam["x"]) / z, h / 2 - cam["f"] * (P[:, 1] - cam["y"]) / z], 1)


# ---- puntos anatómicos con nombre: un hueso (articulación) o un vértice de la piel elegido en reposo
def _vertice(a: dict, criterio) -> int:
    body = np.unique(a["f_body"])
    return int(body[criterio(a["V"][body].astype(float))])


def puntos_de_referencia(a: dict) -> dict:
    """{nombre: ('v', índice) | ('h'|'t', hueso)}. «L»/«R» son del PERSONAJE."""
    body = np.unique(a["f_body"])
    V = a["V"].astype(float)
    ojo = (a["head"][a["index"]["eye.L"]] + a["head"][a["index"]["eye.R"]]) / 2.0
    cabeza = body[V[body, 1] > a["head"][a["index"]["neck01"]][1] + 0.2]

    def mas(sub, key):
        return int(sub[np.argmax(key(V[sub]))])

    cara = cabeza[(np.abs(V[cabeza, 0]) < 0.05) & (V[cabeza, 1] < ojo[1] - 0.15)]
    out = {"coronilla": ("v", mas(cabeza, lambda p: p[:, 1])),
           "nariz": ("v", mas(cara[V[cara, 1] > ojo[1] - 0.55], lambda p: p[:, 2])),
           "menton": ("v", mas(cara[(V[cara, 1] < ojo[1] - 0.8) & (V[cara, 2] > ojo[2] - 0.3)], lambda p: p[:, 2] - p[:, 1])),
           "ojo_L": ("h", "eye.L"), "ojo_R": ("h", "eye.R"),
           "nuca": ("h", "neck01"),
           "hombro_L": ("h", "upperarm01.L"), "hombro_R": ("h", "upperarm01.R"),
           "codo_L": ("h", "lowerarm01.L"), "codo_R": ("h", "lowerarm01.R"),
           "muneca_L": ("h", "wrist.L"), "muneca_R": ("h", "wrist.R"),
           "nudillo_L": ("h", "finger3-1.L"), "nudillo_R": ("h", "finger3-1.R"),
           "cadera_L": ("h", "upperleg01.L"), "cadera_R": ("h", "upperleg01.R")}
    return out


def mundo(a: dict, M: np.ndarray, ref: tuple) -> np.ndarray:
    tipo, q = ref
    if tipo == "v":
        return deformar(a, M, np.array([q]))[0]
    return punta(a, M, q, "head" if tipo == "h" else "tail")


# huesos que se mueven al ajustar, con la desviación admitida (rad) alrededor de la pose inicial: fuera de eso el ajuste paga
LIBRES = {"spine05": 0.2, "spine03": 0.2, "spine01": 0.2, "neck01": 0.35, "neck03": 0.3, "head": 0.45,
          "clavicle.L": 0.2, "clavicle.R": 0.2, "shoulder01.L": 0.2, "shoulder01.R": 0.2,
          "upperarm01.L": 1.2, "upperarm01.R": 1.2, "lowerarm01.L": 1.4, "lowerarm01.R": 1.4, "wrist.L": 0.7, "wrist.R": 0.7}


def ajustar(a: dict, puntos: dict, cam: dict, *, yaw0: float, inicial: dict | None = None, sigma_px: float = 4.0, iteraciones: int = 120, erguido: float = 0.3, manos_juntas: bool = False) -> dict:
    """`puntos`: {nombre: (x, y, peso)} en píxeles. -> {pose, root, root_t, error_px: {nombre: px}, rms_px}."""
    refs = puntos_de_referencia(a)
    names = [n for n in puntos if n in refs]
    bones = list(LIBRES)
    inicial = inicial or {}
    x0 = np.concatenate([[0.0, yaw0, 0.0], [0.0, 0.0, 0.0]] + [inicial.get(b, (0.0, 0.0, 0.0)) for b in bones])
    obs = np.array([puntos[n][:2] for n in names], float)
    w = np.array([puntos[n][2] for n in names], float)[:, None]
    base = x0.copy()
    sd = np.concatenate([[0.25, 0.6, 0.25], [3.0, 6.0, 3.0]] + [[LIBRES[b]] * 3 for b in bones])

    def unpack(x):
        return {b: x[6 + 3 * i:9 + 3 * i] for i, b in enumerate(bones)}, x[:3], x[3:6]

    def res(x):
        pose, root, rt = unpack(x)
        M = matrices(a, pose, root, rt)
        P = np.array([mundo(a, M, refs[n]) for n in names])
        # una sola vista no dice la profundidad: sin otra pista, el tronco queda a plomo (cuello y cabeza sobre la pelvis, no volcados hacia la cámara)
        pelvis = (punta(a, M, "upperleg01.L") + punta(a, M, "upperleg01.R")) / 2.0
        plomo = np.array([punta(a, M, "neck01")[2] - pelvis[2], punta(a, M, "spine03")[2] - pelvis[2]]) / erguido
        extra = [plomo]
        if manos_juntas:                                  # las dos manos agarran lo mismo: en 3D están juntas, no solo superpuestas en la vista
            extra.append((punta(a, M, "finger3-1.L") - punta(a, M, "finger3-1.R")) / 0.35)
        return np.concatenate([((proyectar(P, cam) - obs) * w / sigma_px).ravel(), (x - base) / sd] + extra)

    sol = least_squares(res, x0, method="trf", loss="soft_l1", max_nfev=iteraciones)
    pose, root, rt = unpack(sol.x)
    M = matrices(a, pose, root, rt)
    proj = proyectar(np.array([mundo(a, M, refs[n]) for n in names]), cam)
    err = {n: round(float(np.linalg.norm(proj[i] - obs[i])), 2) for i, n in enumerate(names)}
    return {"pose": {b: [float(v) for v in pose[b]] for b in bones}, "root": [float(v) for v in root], "root_t": [float(v) for v in rt],
            "error_px": err, "rms_px": round(float(np.sqrt(np.mean([e * e for e in err.values()]))), 3)}
