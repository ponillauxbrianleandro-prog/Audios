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
    _escala_de_cabeza(a)
    return a


def _escala_de_cabeza(a: dict) -> None:
    """Rasgo «cabeza_escala»: agranda o achica la cabeza ENTERA (sin deformarla) alrededor de su articulación; en el cuello se desvanece. 1,0 = 30 %."""
    cab = np.array([not b.startswith(("root", "spine", "neck", "clavicle", "shoulder", "upperarm", "lowerarm", "wrist", "finger", "metacarpal", "breast",
                                       "pelvis", "upperleg", "lowerleg", "foot", "toe")) for b in a["bones"]])
    peso = (a["bw"] * cab[a["bi"]]).sum(1)
    ids = np.nonzero(peso > 1e-3)[0]
    d = 0.3 * (a["V"][ids] - a["head"][a["index"]["head"]]) * peso[ids, None]
    for signo, s in (("mas", 1.0), ("menos", -1.0)):
        a[f"morph_cabeza_escala_{signo}_i"], a[f"morph_cabeza_escala_{signo}_d"] = ids.astype(np.int32), (s * d).astype(np.float32)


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


def ajustar(a: dict, puntos: dict, cam: dict, *, yaw0: float, inicial: dict | None = None, sigma_px: float = 4.0, iteraciones: int = 120, erguido: float = 0.3, manos_juntas: bool = False,
            piernas_a_plomo: float = 0.0) -> dict:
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
        if piernas_a_plomo:                               # de pie y de una sola vista: los pies quedan bajo las caderas, no adelantados hacia la cámara
            reposo = lambda n: float(a["head"][a["index"][n]][2])                                  # noqa: E731
            extra.append(np.array([(punta(a, M, h + s)[2] - punta(a, M, "upperleg01." + s)[2]) - (reposo(h + s) - reposo("upperleg01." + s))
                                   for s in ("L", "R") for h in ("foot.", "lowerleg01.")]) / piernas_a_plomo)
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


# ---- cara: puntos observados -> rasgos, gesto y giro de cabeza
def puntos_de_la_cara(a: dict) -> dict:
    """{nombre: índice de vértice}: comisuras, labios, nariz, mentón, ojos, cejas y orejas, elegidos en la anatomía en reposo. «_L»/«_R» son del PERSONAJE (+x es su izquierda)."""
    body = np.unique(a["f_body"])
    V = a["V"].astype(float)
    ojo = {s: a["head"][a["index"]["eye." + s]].astype(float) for s in ("L", "R")}
    ey = (ojo["L"][1] + ojo["R"][1]) / 2
    nariz = puntos_de_referencia(a)["nariz"][1]
    menton = puntos_de_referencia(a)["menton"][1]

    def cerca(objetivo, peso=(1.0, 1.0, 1.0)):
        d = (((V[body] - objetivo) * peso) ** 2).sum(1)
        return int(body[np.argmin(d)])

    def adelante(x, y, r=0.05):
        sub = body[(np.abs(V[body, 0] - x) < r) & (np.abs(V[body, 1] - y) < r)]
        return int(sub[np.argmax(V[sub, 2])])

    zf = V[nariz, 2]
    boca_y = (V[nariz, 1] + V[menton, 1]) / 2 + 0.02
    punta_menton = body[(np.abs(V[body, 0]) < 0.05) & (V[body, 1] > V[menton, 1] - 0.45) & (V[body, 1] < V[menton, 1] + 0.1) & (V[body, 2] > V[menton, 2] - 0.3)]
    out = {"nariz": nariz, "menton": int(punta_menton[np.argmax(V[punta_menton, 2] - 2.0 * V[punta_menton, 1])])}
    for s, sg in (("L", 1.0), ("R", -1.0)):
        o = ojo[s]
        parpado = body[(np.hypot(V[body, 0] - o[0], V[body, 1] - o[1]) < 0.2) & (V[body, 2] > o[2] + 0.1) & (np.abs(V[body, 1] - o[1]) < 0.035)]
        out["ojo_int_" + s] = int(parpado[np.argmin(sg * V[parpado, 0])])
        out["ojo_ext_" + s] = int(parpado[np.argmax(sg * V[parpado, 0])])
        mueve = np.zeros(len(V))                                                    # el borde del párpado es lo que más se mueve al abrir el ojo
        mueve[a["morph_ojo_abierto_mas_i"]] = np.linalg.norm(a["morph_ojo_abierto_mas_d"], axis=1)
        for nombre, sg_y in (("parpado_sup_", 1.0), ("parpado_inf_", -1.0)):
            q = body[(np.abs(V[body, 0] - o[0]) < 0.05) & (sg_y * (V[body, 1] - o[1]) > 0.0) & (np.abs(V[body, 1] - o[1]) < 0.22) & (V[body, 2] > o[2] + 0.08)]
            out[nombre + s] = int(q[np.argmax(mueve[q] + 0.02 * V[q, 2])])
        out["ceja_" + s] = adelante(o[0], o[1] + 0.22)
        out["aleta_" + s] = adelante(sg * 0.13, V[nariz, 1] - 0.05, 0.04)
        out["comisura_" + s] = cerca(np.array([sg * 0.23, boca_y, zf - 0.33]), (1.0, 2.0, 0.5))
        lado = body[(sg * V[body, 0] > 0.55) & (np.abs(V[body, 1] - (ey - 0.25)) < 0.06) & (V[body, 2] < o[2] - 0.6) & (V[body, 2] > o[2] - 1.5)]
        out["oreja_" + s] = int(lado[np.argmax(sg * V[lado, 0])])
    out["labio_sup"] = adelante(0.0, boca_y + 0.09, 0.035)
    out["labio_inf"] = adelante(0.0, boca_y - 0.11, 0.035)
    return out


# cuánto se puede mover cada cosa del gesto y la cabeza (rad)
GESTO = {"jaw": (0, 0.05, 0.3), "orbicularis03.L": (0, -0.15, -0.08), "orbicularis03.R": (0, -0.15, -0.08)}       # los ojos se ven bien abiertos
# la forma global de la cabeza NO se ajusta con puntos de una sola vista (se confunde con la distancia y el giro: deforma cráneo, párpados y pelo)
FUERA_DEL_AJUSTE = ("cabeza_ancha", "cabeza_alta", "cara_redonda", "cara_ovalada", "cara_triangulo", "cara_llena")
TOPE = 0.45                                             # más que esto ya no es un rasgo: es una deformación


def ajustar_cara(a: dict, puntos: dict, cam: dict, pose: dict, root, root_t, *, sigma_px: float = 1.5, previo: float = 0.25, base_rasgos: dict | None = None) -> dict:
    """-> {rasgos, expresion (incluye el giro extra de cuello y cabeza), error_px, rms_px, rms_inicial_px}."""
    refs = puntos_de_la_cara(a)
    base_rasgos = base_rasgos if base_rasgos is not None else {"cara_joven": 0.4, "cara_redonda": 0.3}     # niña/joven de cara redonda: lo que se ve
    a = morfar(a, base_rasgos)
    names = [n for n in puntos if n in refs]
    ids = np.array([refs[n] for n in names])
    obs = np.array([puntos[n][:2] for n in names], float)
    w = np.array([puntos[n][2] for n in names], float)[:, None]
    rasgos = sorted({k[6:].rsplit("_", 2)[0] for k in a if k.startswith("morph_") and k.endswith("_i")} - set(FUERA_DEL_AJUSTE) - set(base_rasgos))
    pos = {int(v): i for i, v in enumerate(ids)}
    base = a["V"][ids].astype(float)
    deltas = np.zeros((len(rasgos), 2, len(ids), 3))
    hay_menos = np.zeros(len(rasgos), bool)
    for r, nombre in enumerate(rasgos):
        for s, signo in enumerate(("mas", "menos")):
            clave = f"morph_{nombre}_{signo}"
            if clave + "_i" not in a:
                continue
            hay_menos[r] |= signo == "menos"
            for i, d in zip(a[clave + "_i"], a[clave + "_d"]):
                if int(i) in pos:
                    deltas[r, s, pos[int(i)]] = d
    nr = len(rasgos)
    gestos = list(GESTO)
    giros = ("neck01", "neck03", "head")
    chico = dict(a, V=base, bi=a["bi"][ids], bw=a["bw"][ids])

    def unpack(x):
        m, g, h = x[:nr], x[nr:nr + len(gestos)], x[nr + len(gestos):].reshape(len(giros), 3)
        return m, g, h

    def puntos_px(x):
        m, g, h = unpack(x)
        V = base + (np.clip(m, 0, None)[:, None, None] * deltas[:, 0]).sum(0) + (np.clip(-m, 0, None)[:, None, None] * deltas[:, 1]).sum(0)
        p = {k: list(v) for k, v in pose.items()}
        for i, b in enumerate(giros):
            p[b] = (np.asarray(p.get(b, (0, 0, 0)), float) + h[i]).tolist()
        for i, b in enumerate(gestos):
            eje = np.zeros(3)
            eje[GESTO[b][0]] = g[i]
            p[b] = eje
        M = matrices(a, p, root, root_t)
        return proyectar(deformar(dict(chico, V=V), M), cam)

    lo = np.concatenate([np.where(hay_menos, -TOPE, 0.0), [GESTO[b][1] for b in gestos], [-0.35] * 9])
    hi = np.concatenate([np.full(nr, TOPE), [GESTO[b][2] for b in gestos], [0.35] * 9])
    sd = np.concatenate([np.full(nr, previo), np.full(len(gestos), 0.25), np.full(9, 0.18)])

    def res(x):
        return np.concatenate([((puntos_px(x) - obs) * w / sigma_px).ravel(), x / sd])

    x0 = np.clip(np.zeros(len(lo)), lo, hi)
    sol = least_squares(res, x0, bounds=(lo, hi), method="trf", loss="soft_l1", max_nfev=150)
    m, g, h = unpack(sol.x)
    err = np.linalg.norm(puntos_px(sol.x) - obs, axis=1)
    expresion = {b: [float(v) for v in h[i]] for i, b in enumerate(giros)}
    for i, b in enumerate(gestos):
        e = [0.0, 0.0, 0.0]
        e[GESTO[b][0]] = float(g[i])
        expresion[b] = e
    return {"rasgos": {**{n: round(float(v), 4) for n, v in zip(rasgos, m) if abs(v) > 0.01}, **base_rasgos}, "expresion": expresion,
            "error_px": {n: round(float(e), 2) for n, e in zip(names, err)}, "rms_px": round(float(np.sqrt((err ** 2).mean())), 3),
            "rms_inicial_px": round(float(np.sqrt((np.linalg.norm(puntos_px(x0) - obs, axis=1) ** 2).mean())), 3)}


def bordes_de_parpado(a: dict, tramos: int = 7) -> dict:
    """{'sup_L': [índices], 'inf_L': …}: el borde de cada párpado, de adentro hacia afuera (los vértices que más se mueven al abrir el ojo)."""
    body = np.unique(a["f_body"])
    V = a["V"].astype(float)
    mueve = np.zeros(len(V))
    mueve[a["morph_ojo_abierto_mas_i"]] = np.linalg.norm(a["morph_ojo_abierto_mas_d"], axis=1)
    refs = puntos_de_la_cara(a)
    out = {}
    for s, sg in (("L", 1.0), ("R", -1.0)):
        oy, oz = a["head"][a["index"]["eye." + s]][1:]
        x0, x1 = sg * V[refs["ojo_int_" + s], 0], sg * V[refs["ojo_ext_" + s], 0]
        cortes = np.linspace(x0, x1, tramos + 1)
        for nombre, lado in (("sup_", 1.0), ("inf_", -1.0)):
            ids = [refs["ojo_int_" + s]]
            for lo, hi in zip(cortes[:-1], cortes[1:]):
                q = body[(sg * V[body, 0] >= lo) & (sg * V[body, 0] < hi) & (lado * (V[body, 1] - oy) > -0.01) & (np.abs(V[body, 1] - oy) < 0.2) & (V[body, 2] > oz + 0.08)]
                if len(q):
                    ids.append(int(q[np.argmax(mueve[q] + 0.02 * V[q, 2])]))
            ids.append(refs["ojo_ext_" + s])
            out[nombre + s] = ids
    return out
