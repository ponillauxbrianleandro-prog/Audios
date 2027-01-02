"""La cabeza puesta sobre el cuerpo: corte del cuello en las dos mallas, costura sin escalón, pesos del esqueleto y mandos de la cara.

La cabeza es ICT-FaceKit Light (MIT, `pro3d/rostro.py`) y el cuerpo, la anatomía CC0. Los vértices quedan en este orden: los del cuerpo (misma numeración de siempre),
los de la cabeza y los del corte. Nada de esto se ve como «pieza»: es la base sobre la que se pinta, se peina y se viste."""
from __future__ import annotations

from functools import lru_cache

import numpy as np
from scipy.spatial import cKDTree

from ..pro3d import anatomia as A
from ..pro3d import rostro as R

_ANILLO = 803                                            # vértice del frente del cuello por donde se corta el cuerpo
# el plano de corte de la cabeza, en su propio espacio (dm): y = _Y0 + _PEND·(z − _Z0)
_Y0, _PEND, _Z0 = -0.650, -0.374, -0.514
OJO_Y, OJO_Z = 0.36, 0.798


def _plano(V: np.ndarray) -> np.ndarray:
    return V[:, 1] - (_Y0 + _PEND * (V[:, 2] - _Z0))


def _anillo_del_cuerpo(F: np.ndarray, V: np.ndarray) -> list:
    """El lazo de aristas que rodea el cuello y pasa por `_ANILLO`, en orden."""
    vecinos, caras = {}, {}
    cerca = np.flatnonzero((np.abs(V[F] - V[_ANILLO]).max(2) < 1.6).all(1))
    for k in cerca:
        f = F[k]
        for i in range(4):
            a, b = int(f[i]), int(f[(i + 1) % 4])
            vecinos.setdefault(a, set()).add(b)
            vecinos.setdefault(b, set()).add(a)
            caras.setdefault((min(a, b), max(a, b)), set()).add(int(k))
    for primero in sorted(vecinos[_ANILLO], key=lambda j: abs(V[j, 1] - V[_ANILLO, 1])):
        lazo = [_ANILLO, primero]
        while len(lazo) < 200:
            a, b = lazo[-2], lazo[-1]
            fa = caras[(min(a, b), max(a, b))]
            sig = [c for c in vecinos[b] if c != a and not fa & caras[(min(b, c), max(b, c))]] if len(vecinos[b]) == 4 else []
            if len(sig) != 1:
                break
            if sig[0] == _ANILLO:
                return lazo
            lazo.append(sig[0])
    raise RuntimeError("no se encontró el anillo del cuello en la anatomía")


def _debajo_del_anillo(F: np.ndarray, V: np.ndarray, anillo: list) -> np.ndarray:
    """Máscara de las caras del cuerpo que quedan (todo menos la cabeza vieja)."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    E = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 3]], F[:, [3, 0]]]), axis=1)
    duena = np.tile(np.arange(len(F)), 4)
    clave = E[:, 0].astype(np.int64) * len(V) + E[:, 1]
    corte = np.sort(np.array([anillo, anillo[1:] + anillo[:1]]).T, axis=1)
    libre = ~np.isin(clave, corte[:, 0].astype(np.int64) * len(V) + corte[:, 1])
    orden = np.argsort(clave[libre], kind="stable")
    c, d = clave[libre][orden], duena[libre][orden]
    par = np.flatnonzero(c[1:] == c[:-1])
    _, grupo = connected_components(coo_matrix((np.ones(len(par)), (d[par], d[par + 1])), shape=(len(F), len(F))), directed=False)
    alto = int(np.argmax(V[F].mean(1)[:, 1]))
    return grupo != grupo[alto]


def _libres(caras: np.ndarray) -> dict:
    """Aristas con una sola cara: {a: b} en el sentido en que las recorre su cara."""
    todas = set()
    for f in caras:
        q = [int(i) for i in f if i >= 0]
        todas.update((q[k], q[(k + 1) % len(q)]) for k in range(len(q)))
    return {a: b for a, b in todas if (b, a) not in todas}


def _cortar(V: np.ndarray, F: np.ndarray, FT: np.ndarray, pegar: float = 0.16) -> dict:
    """Corta las caras de la cabeza por el plano. -> caras enteras, caras cortadas (triángulos) y cada vértice nuevo como (i, j, t) sobre una arista.

    Un vértice que quedó casi sobre el plano cuenta como si estuviera: así no salen triángulos como agujas."""
    s = _plano(V)
    lleno = F[:, 3] >= 0
    G = np.where(lleno[:, None], F, F[:, [0, 1, 2, 2]])
    E = np.concatenate([G[:, [0, 1]], G[:, [1, 2]], G[:, [2, 3]], G[:, [3, 0]]])
    cruza = s[E[:, 0]] * s[E[:, 1]] < 0
    for i, j in E[cruza]:
        if s[i] * s[j] < 0:
            t = s[i] / (s[i] - s[j])
            if t < pegar:
                s[i] = 0.0
            elif t > 1 - pegar:
                s[j] = 0.0
    enteras = (s[G] >= 0).all(1) & (s[G] > 0).any(1)
    cruzan = np.flatnonzero((s[G] > 0).any(1) & (s[G] < 0).any(1))
    nuevos, lista, uv_lista, tri, tri_uv = {}, [], [], [], []
    for k in cruzan:
        f, ft = F[k][F[k] >= 0], FT[k][F[k] >= 0]
        pol, polu = [], []
        for a in range(len(f)):
            b = (a + 1) % len(f)
            i, j = int(f[a]), int(f[b])
            if s[i] >= 0:
                pol.append(i)
                polu.append(int(ft[a]))
            if s[i] * s[j] < 0:
                lo, hi = (i, j) if i < j else (j, i)
                t = float(s[lo] / (s[lo] - s[hi]))
                if (lo, hi) not in nuevos:
                    nuevos[(lo, hi)] = len(lista)
                    lista.append((lo, hi, t))
                uv_lista.append((*((int(ft[a]), int(ft[b])) if i < j else (int(ft[b]), int(ft[a]))), t))
                pol.append(len(V) + nuevos[(lo, hi)])
                polu.append(-len(uv_lista))                  # los nuevos de textura se numeran al final
        for q in range(1, len(pol) - 1):
            tri.append([pol[0], pol[q], pol[q + 1]])
            tri_uv.append([polu[0], polu[q], polu[q + 1]])
    sig = _libres(np.concatenate([F[enteras], np.c_[np.array(tri), np.full(len(tri), -1)]]))
    y = np.concatenate([_plano(V), np.zeros(len(lista))])
    inicio = next(a for a in sig if abs(y[a]) < 0.02)
    lazo = [inicio]
    while sig[lazo[-1]] != inicio:
        lazo.append(sig[lazo[-1]])
    return {"enteras": enteras, "tri": np.array(tri), "tri_uv": np.array(tri_uv), "nuevos": lista, "uv_nuevos": uv_lista, "lazo": lazo}


def _vuelta(P: np.ndarray, c: np.ndarray) -> np.ndarray:
    return np.arctan2(P[:, 0] - c[0], P[:, 2] - c[2])


def _cremallera(A_: np.ndarray, B_: np.ndarray, ta: np.ndarray, tb: np.ndarray) -> np.ndarray:
    """Une dos lazos ordenados por ángulo con triángulos, avanzando por el que va más atrás."""
    oa, ob = np.argsort(ta), np.argsort(tb)
    A_, B_, ta, tb = A_[oa], B_[ob], ta[oa], tb[ob]
    na, nb, i, j, out = len(A_), len(B_), 0, 0, []
    while i < na or j < nb:
        sa = ta[(i + 1) % na] + 2 * np.pi * ((i + 1) // na)
        sb = tb[(j + 1) % nb] + 2 * np.pi * ((j + 1) // nb)
        if j >= nb or (i < na and sa <= sb):
            out.append([A_[i % na], A_[(i + 1) % na], B_[j % nb]])
            i += 1
        else:
            out.append([A_[i % na], B_[(j + 1) % nb], B_[j % nb]])
            j += 1
    return np.array(out)


@lru_cache(maxsize=1)
def union() -> dict:
    """La topología del personaje entero (se arma una vez): no depende de la identidad, del gesto ni de la pose."""
    a, d = A.cargar(), R.cargar()
    nb, nc = len(a["V"]), len(d["V"])
    Fb = a["f_body"].astype(int)
    anillo = _anillo_del_cuerpo(Fb, a["V"].astype(float))
    cuerpo = _debajo_del_anillo(Fb, a["V"].astype(float), anillo)
    piel = (d["F"][:, 0] < R.PARTES["cabeza"][1]) & (d["F"][:, :3].max(1) < R.PARTES["cabeza"][1])
    corte = _cortar(d["V"].astype(float), d["F"][piel].astype(int), d["FT"][piel].astype(int))
    nuevos = np.array(corte["nuevos"])
    i, j, t = nuevos[:, 0].astype(int), nuevos[:, 1].astype(int), nuevos[:, 2].astype(np.float32)
    lazo = np.array(corte["lazo"]) + nb
    nuv, uvn = len(d["UV"]), np.array(corte["uv_nuevos"])
    UV = np.concatenate([d["UV"], d["UV"][uvn[:, 0].astype(int)] * (1 - uvn[:, 2:3]) + d["UV"][uvn[:, 1].astype(int)] * uvn[:, 2:3]]).astype(np.float32)
    tri_uv = np.where(corte["tri_uv"] < 0, nuv - corte["tri_uv"] - 1, corte["tri_uv"])
    # costura
    V0 = colocar(d["V"].astype(float), a["V"].astype(float), a["head"][a["index"]["eye.L"]], a["head"][a["index"]["eye.R"]])[0]
    V0 = np.concatenate([V0, V0[i] * (1 - t[:, None]) + V0[j] * t[:, None]])
    todo = np.concatenate([a["V"].astype(float), V0])
    centro = todo[anillo].mean(0)
    anillo = np.array(anillo)
    cose = _cremallera(anillo, lazo, _vuelta(todo[anillo], centro), _vuelta(todo[lazo], centro))
    de_la_cabeza = set(zip(lazo.tolist(), np.roll(lazo, -1).tolist()))         # la costura recorre cada arista al revés que la cara vecina
    if sum((int(f[k]), int(f[(k + 1) % 3])) in de_la_cabeza for f in cose for k in range(3)):
        cose = cose[:, ::-1]
    F4 = np.concatenate([Fb[cuerpo], np.where(d["F"][piel][corte["enteras"]] < 0, -1, d["F"][piel][corte["enteras"]] + nb),
                         np.c_[corte["tri"] + nb, np.full(len(corte["tri"]), -1)], np.c_[cose, np.full(len(cose), -1)]])
    mat = np.concatenate([np.zeros(cuerpo.sum(), np.int8), np.where(d["mat"][piel][corte["enteras"]] == d["mats"].index("M_Face"), 1, 2), np.full(len(corte["tri"]), 2),
                          np.full(len(cose), 3)])                                  # 0 cuerpo · 1 cara · 2 cabeza y cuello · 3 costura
    FT4 = np.full((len(F4), 4), -1)
    m = int(cuerpo.sum())
    e = d["FT"][piel][corte["enteras"]]
    FT4[m:m + len(e)] = e
    FT4[m + len(e):m + len(e) + len(tri_uv), :3] = tri_uv
    FT4[m + len(e) + len(tri_uv):, :3] = _uv_de_la_costura(cose, nb, V0, d, piel, FT4, F4, m + len(e) + len(tri_uv), UV)
    bi, bw = _pesos(a, V0)
    interior = {k: np.where(R.caras(k) < 0, -1, R.caras(k) + nb) for k in ("boca", "cuenca_L", "cuenca_R", "encias", "dientes", "esclera_L", "esclera_R", "lagrimal_L", "lagrimal_R",
                                                                         "sombra_ojo_L", "sombra_ojo_R", "pestanas_L", "pestanas_R")}
    return {"nb": nb, "nc": nc, "F4": F4, "FT4": FT4, "UV": UV, "mat": mat, "anillo": anillo, "lazo": lazo, "i": i, "j": j, "t": t, "bi": bi, "bw": bw, "interior": interior}


def _uv_de_la_costura(cose, nb, V0, d, piel, FT4, F4, hasta, UV) -> np.ndarray:
    """La franja que une cabeza y cuerpo sigue con la textura de la nuca: cada punto del anillo del cuerpo toma la del cuello original que quedó debajo."""
    de = {}
    for f, t in zip(F4[:hasta].tolist(), FT4[:hasta].tolist()):
        for i, j in zip(f, t):
            if i >= nb and j >= 0:
                de.setdefault(i, set()).add(j)
    viejas = {}
    for f, t in zip(d["F"][piel].tolist(), d["FT"][piel].tolist()):
        for i, j in zip(f, t):
            if i >= 0:
                viejas.setdefault(i, set()).add(j)
    cuerpo_ = A.cargar()["V"]
    arboles = []
    for baldosa in (0, 1):                                                    # la cara y la nuca están en texturas distintas: cada triángulo usa una sola
        ids = np.array([i for i, t in viejas.items() if V0[i, 1] < 6.6 and any(int(UV[j, 0]) == baldosa for j in t)])
        arboles.append((ids, cKDTree(V0[ids])))
    out = np.zeros((len(cose), 3), int)
    for k, f in enumerate(cose.tolist()):
        cabeza = [de[i] for i in f if i >= nb]
        baldosa = max((0, 1), key=lambda q: sum(any(int(UV[j, 0]) == q for j in t) for t in cabeza))
        fila = []
        for i in f:
            t = [j for j in de[i] if int(UV[j, 0]) == baldosa] if i >= nb else []
            if not t:
                ids, arbol = arboles[baldosa]
                p = V0[i - nb] if i >= nb else cuerpo_[i] - np.array([0, 0.03, 0])
                t = [j for j in viejas[int(ids[arbol.query(p)[1]])] if int(UV[j, 0]) == baldosa]
            fila.append(t)
        ancla = UV[fila[next(q for q, i in enumerate(f) if i >= nb)][0]]
        out[k] = [min(t, key=lambda j: float(((UV[j] - ancla) ** 2).sum())) for t in fila]
    return out


def _pesos(a: dict, V0: np.ndarray) -> tuple:
    """Pesos del esqueleto para la cabeza: de la mandíbula para arriba, hueso de la cabeza (los gestos son formas, no huesos); en el cuello, los de la piel vieja que había ahí."""
    nombres = a["bones"]
    idx = a["index"]
    cadena = np.zeros(len(nombres), int)
    for k in range(len(nombres)):
        j = k
        while nombres[j] not in ("head", "neck01", "neck02", "neck03", "spine01") and a["parent"][j] >= 0:
            j = int(a["parent"][j])
        cadena[k] = j
    huesos = [idx[h] for h in ("spine01", "neck01", "neck02", "neck03", "head")]
    W = np.zeros((len(a["V"]), len(huesos)), np.float64)
    for k in range(4):
        b = cadena[a["bi"][:, k]]
        for q, h in enumerate(huesos):
            W[:, q] += a["bw"][:, k] * (b == h)
    body = np.unique(a["f_body"])
    zona = body[a["V"][body, 1] > 5.0]
    dist, cerca = cKDTree(a["V"][zona]).query(V0, k=12)
    w = 1 / (dist + 0.05)
    w = (W[zona[cerca]] * (w / w.sum(1, keepdims=True))[..., None]).sum(1)
    s = np.clip((_plano_mundo(V0) - 0.10) / 0.42, 0, 1)
    s = s * s * (3 - 2 * s)
    adelante = np.clip((V0[:, 2] - 0.55) / 0.35, 0, 1)                 # el mentón y la papada son de la cabeza aunque queden cerca del corte
    s = np.maximum(s, adelante)[:, None]
    w = w * (1 - s) + np.array([0, 0, 0, 0, 1.0]) * s
    w /= w.sum(1, keepdims=True)
    orden = np.argsort(-w, axis=1)[:, :4]
    bw = np.take_along_axis(w, orden, 1)
    return np.array(huesos)[orden].astype(np.int16), (bw / bw.sum(1, keepdims=True)).astype(np.float32)


def _plano_mundo(V: np.ndarray) -> np.ndarray:
    """Altura sobre el corte del cuello, ya puesta en el cuerpo (dm)."""
    return V[:, 1] - (5.82 + _PEND * (V[:, 2] + 0.15))


def colocar(V: np.ndarray, cuerpo: np.ndarray, ojo_l: np.ndarray, ojo_r: np.ndarray, escala: float = 0.96) -> tuple:
    """Lleva la cabeza de su espacio al del cuerpo. -> (V, (escala, traslación))."""
    meta = (np.asarray(ojo_l, float) + np.asarray(ojo_r, float)) / 2
    t = np.array([0.0, meta[1] - escala * OJO_Y, meta[2] - escala * OJO_Z - 0.05])
    return V * escala + t, (escala, t)


def soldar(cuerpo: np.ndarray, cara: np.ndarray, *, mezcla: float = 0.5) -> tuple:
    """Acerca las dos mallas en el cuello hasta que una sigue a la otra. -> (cuerpo, cabeza con los vértices del corte)."""
    u = union()
    nb = u["nb"]
    i, j, t = u["i"], u["j"], u["t"][:, None]
    cuerpo = cuerpo.copy()
    completa = np.concatenate([cara, cara[i] * (1 - t) + cara[j] * t])
    Pa, Pb = cuerpo[u["anillo"]], completa[u["lazo"] - nb]
    c = (Pa.mean(0) + Pb.mean(0)) / 2
    ta, tb = _vuelta(Pa, c), _vuelta(Pb, c)
    oa, ob = np.argsort(ta), np.argsort(tb)

    def en(theta, t_, P):
        return np.stack([np.interp(theta, t_, P[:, k], period=2 * np.pi) for k in range(3)], 1)

    grilla = np.linspace(-np.pi, np.pi, 145)[:-1]
    A_, B_ = en(grilla, ta[oa], Pa[oa]), en(grilla, tb[ob], Pb[ob])
    meta = A_ * (1 - mezcla) + B_ * mezcla
    for _ in range(3):
        meta = (np.roll(meta, 1, 0) + 2 * meta + np.roll(meta, -1, 0)) / 4
    eje = np.array([0.0, 1.0, -_PEND])
    eje /= np.linalg.norm(eje)
    baja, sube = meta - eje * 0.022 - A_, meta + eje * 0.022 - B_

    def correr(P, desp, signo, alcance, radio_max):
        q = P - c
        h = (q @ eje - float((meta.mean(0) - c) @ eje)) * signo
        th = np.arctan2(q[:, 0], q[:, 2])
        r = np.hypot(q[:, 0], q[:, 2])
        rm = np.interp(th, grilla, np.hypot(meta[:, 0] - c[0], meta[:, 2] - c[2]), period=2 * np.pi)
        w = np.clip(1 - h / alcance, 0, 1)
        w = w * w * (3 - 2 * w)
        k = np.clip(1 - (r / rm - 1.12) / radio_max, 0, 1)
        w = w * k * k * (3 - 2 * k)
        d = np.stack([np.interp(th, grilla, desp[:, n], period=2 * np.pi) for n in range(3)], 1)
        return P + d * w[:, None]

    usados = np.unique(u["F4"][u["F4"][:, 0] < nb][:, :4])
    usados = usados[(usados >= 0) & (usados < nb)]
    cerca = usados[(np.abs(cuerpo[usados, 0] - c[0]) < 1.6) & (cuerpo[usados, 1] > c[1] - 1.4)]
    cuerpo[cerca] = correr(cuerpo[cerca], baja, -1.0, 0.75, 1.1)
    completa = correr(completa, sube, 1.0, 0.60, 0.45)
    return cuerpo, completa


# ------------------------------------------------------------------ mandos de la cara: cada rasgo es una medida, no una perilla inventada
def _medidas(P: np.ndarray) -> np.ndarray:
    """Medidas de la cara a partir de los 68 puntos de la malla (dm). Filas = `RASGOS`."""
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    d = lambda i, j: float(np.linalg.norm(P[i] - P[j]))                                          # noqa: E731
    cara_alta = y[27] - y[8]
    return np.array([
        x[16] - x[0], cara_alta, x[12] - x[4], x[10] - x[6], z[8] - (z[0] + z[16]) / 2, y[57] - y[8], x[35] - x[31], y[27] - y[33], z[30] - z[27], y[30] - y[33],
        x[54] - x[48], y[62] - y[51], y[57] - y[66], (y[48] + y[54]) / 2 - y[8], (d(36, 39) + d(42, 45)) / 2,
        (y[37] + y[38] + y[43] + y[44] - y[40] - y[41] - y[46] - y[47]) / 4, x[42] - x[39], (y[36] + y[45] + y[39] + y[42]) / 4 - y[33],
        (y[19] + y[24]) / 2 - (y[37] + y[44]) / 2, (y[36] + y[45]) / 2 - (y[39] + y[42]) / 2, z[19] - z[37], (z[2] + z[14]) / 2 - z[27]])


RASGOS = ("cara_ancha", "cara_alta", "mandibula_ancha", "menton_ancho", "menton_salido", "menton_alto", "nariz_ancha", "nariz_larga", "nariz_salida", "nariz_punta", "boca_ancha",
          "labio_sup", "labio_inf", "boca_alta", "ojo_largo", "ojo_abierto", "ojo_separado", "ojo_alto", "ceja_alta", "ojo_almendrado", "ceja_salida", "pomulo")
# los nombres que ya usaban las fichas, dichos con los mandos nuevos
SINONIMOS = {"cara_ovalada": {"cara_alta": 0.7, "mandibula_ancha": -0.6}, "cara_redonda": {"cara_alta": -0.9, "cara_ancha": 0.6, "mandibula_ancha": 0.3},
             "cara_triangulo": {"mandibula_ancha": -1.0, "menton_ancho": -0.9, "cara_ancha": 0.4}, "cara_llena": {"pomulo": -0.3, "mandibula_ancha": 0.5, "cara_ancha": 0.5},
             "cara_joven": {"cara_alta": -0.4, "nariz_larga": -0.5, "ceja_salida": -0.5, "labio_sup": 0.4}, "cabeza_alta": {"cara_alta": 0.8}, "cabeza_ancha": {"cara_ancha": 0.9},
             "ojo_grande": {"ojo_abierto": 0.8, "ojo_largo": 0.6}, "nariz_curva": {"nariz_salida": -0.7},
             "femenina": {"mandibula_ancha": -0.9, "ceja_salida": -1.1, "menton_ancho": -0.8, "menton_salido": -0.3, "nariz_ancha": -0.6, "nariz_larga": -0.5, "labio_sup": 0.5,
                          "labio_inf": 0.5, "ojo_abierto": 0.5, "ceja_alta": 0.7, "cara_alta": -0.5, "cara_ancha": -0.5},
             "masculina": {"mandibula_ancha": 0.8, "ceja_salida": 0.9, "menton_ancho": 0.7, "menton_salido": 0.3, "nariz_ancha": 0.4, "nariz_larga": 0.3, "labio_sup": -0.4,
                           "ceja_alta": -0.6, "cara_alta": 0.4, "cara_ancha": 0.4}}


@lru_cache(maxsize=1)
def mandos() -> dict:
    """Para cada rasgo, la combinación de identidades reales que lo cambia dejando quietos a los demás (mínimos cuadrados con las 100 formas).

    Una unidad = una desviación típica de esa medida en la población de la base."""
    d = R.cargar()
    ids = d["p68"]
    base = d["V"][ids].astype(float)
    n = R.cuantas_identidades()
    m0 = _medidas(base)
    G = np.stack([(_medidas(base + R.delta_de_identidad(np.eye(n)[k], ids)) - _medidas(base - R.delta_de_identidad(np.eye(n)[k], ids))) / 2 for k in range(n)], 1)      # (rasgos, n)
    sd = np.sqrt((G ** 2).sum(1))
    N = G / sd[:, None]
    K = N @ N.T
    D = N.T @ np.linalg.inv(K + 0.06 * np.eye(len(K)))                     # columna k: mueve el rasgo k
    return {"D": D, "media": m0, "sd": sd, "N": N}


def identidad(ficha: dict) -> np.ndarray:
    """Las 100 cifras de la cara de una ficha: `identidad` explícita (la que aprendió de una imagen), o una cara propia por semilla, más los rasgos pedidos."""
    n = R.cuantas_identidades()
    previa = ficha.get("identidad")
    if previa is not None:
        c = np.zeros(n)
        c[:len(previa)] = np.asarray(previa, float)[:n]
    else:
        c = np.random.default_rng(int(ficha.get("semilla", 7)) * 7919 + 13).normal(0, 1, n) * float(ficha.get("singular", 0.55))
        c[0] *= 0.35                                                       # el primer modo es tamaño y género: lo maneja `genero`
        c = c + _de_rasgos({"masculina" if ficha.get("genero") == "hombre" else "femenina": 1.0})
    return c + _de_rasgos(ficha.get("rasgos", {}))


def _de_rasgos(rasgos: dict) -> np.ndarray:
    m = mandos()
    w = np.zeros(len(RASGOS))
    for k, v in (rasgos or {}).items():
        if k in SINONIMOS:
            for kk, vv in SINONIMOS[k].items():
                w[RASGOS.index(kk)] += float(v) * vv
        elif k in RASGOS:
            w[RASGOS.index(k)] += float(v) * 1.6
        elif k != "cabeza_escala":
            raise KeyError(f"rasgo desconocido: {k}")
    return m["D"] @ w


@lru_cache(maxsize=1)
def puntos() -> dict:
    """{nombre: vértice de la cabeza (sin el desplazamiento del cuerpo)}: los mismos nombres que `anatomia.puntos_de_la_cara`."""
    d = R.cargar()
    p = d["p68"]
    V = d["V"]
    out = {"nariz": p[30], "menton": p[8], "ojo_ext_R": p[36], "ojo_int_R": p[39], "ojo_int_L": p[42], "ojo_ext_L": p[45], "parpado_sup_R": p[37], "parpado_sup_L": p[44],
           "parpado_inf_R": p[41], "parpado_inf_L": p[46], "aleta_R": p[31], "aleta_L": p[35], "comisura_R": p[48], "comisura_L": p[54], "labio_sup": p[51], "labio_inf": p[57],
           "ceja_R": p[19], "ceja_L": p[24], "entrecejo": p[27]}
    cab = np.arange(*R.PARTES["cabeza"])
    for s, sg in (("L", 1.0), ("R", -1.0)):
        q = cab[(np.abs(V[cab, 1] - 0.1) < 0.35) & (np.abs(V[cab, 2]) < 0.5)]
        out["oreja_" + s] = q[np.argmax(sg * V[q, 0])]
    return {k: int(v) for k, v in out.items()}


__all__ = ["RASGOS", "SINONIMOS", "colocar", "identidad", "mandos", "puntos", "soldar", "union"]
