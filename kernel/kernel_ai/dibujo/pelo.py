"""El pelo, hebra por hebra. Cada guía nace en el cuero cabelludo (con un nacimiento irregular, como el de verdad), sale peinada desde la raya, cae por su peso, rodea el cráneo,
los hombros y la cara, y se corta a la altura pedida. Entre las guías crecen decenas de miles de hebras finas que se juntan en mechas, y las mechas en mechones.

Ningún color ni forma sale de una imagen: todo son reglas y números de la ficha (`pelo`). El mismo pelo sirve para el render (hebras), el juego (láminas) y el pincel (mechones)."""
from __future__ import annotations

from functools import lru_cache

import numpy as np
from scipy.spatial import cKDTree

from ..pro3d import rostro as R
from . import cabeza as K
from .cuerpo import Cuerpo
from .ojo import rgb
from .piel import referencia

# nacimiento del pelo sobre la cabeza de referencia: vuelta (0° = frente, 180° = nuca) -> altura (grados sobre el centro del cráneo)
_CENTRO = np.array([0.0, 0.55, 0.0], np.float32)
_NACE = {"mujer": ((0, 37.5), (14, 38.5), (28, 40), (40, 36), (52, 24), (62, 12), (70, -6), (76, -14), (82, -4), (90, 4), (104, 4), (116, -6), (128, -24), (145, -40), (165, -47), (180, -49)),
         "hombre": ((0, 40), (14, 43), (28, 47), (40, 42), (52, 27), (62, 13), (70, -8), (76, -20), (82, -8), (90, 4), (104, 4), (116, -5), (128, -22), (145, -36), (165, -42), (180, -44))}
# cortes: hasta dónde llega (punto del cuerpo + corrimiento en dm) o un largo fijo por zona, y cómo se acomoda
CORTES = {"rapado": {"largos": (0.045, 0.045, 0.045), "alza": 0.75, "cae": 0.0, "capa": 0.01},
          "muy corto": {"largos": (0.46, 0.22, 0.13), "alza": 0.34, "cae": 0.25, "capa": 0.13},
          "corto": {"hasta": ("menton", 0.20), "alza": 0.30, "cae": 1.0, "capa": 0.20},
          "hombros": {"hasta": ("cuello", -0.25), "alza": 0.26, "cae": 1.0, "capa": 0.22},
          "largo": {"hasta": ("pecho", -0.60), "alza": 0.24, "cae": 1.0, "capa": 0.24},
          "recogido": {"ata": (0.0, 0.62, -1.02), "alza": 0.06, "cae": 0.1, "capa": 0.07, "rodete": True},
          "cola": {"ata": (0.0, 0.66, -1.00), "alza": 0.06, "cae": 0.1, "capa": 0.07, "hasta": ("cuello", -0.9)},
          "trenza": {"ata": (0.0, 0.02, -0.92), "alza": 0.05, "cae": 0.2, "capa": 0.07, "hasta": ("pecho", -0.2), "trenza": True}}
PUNTOS = 24


@lru_cache(maxsize=4)
def densidad(genero: str = "mujer", entradas: float = 0.0, calva: float = 0.0) -> np.ndarray:
    """Por vértice de la cabeza de referencia, 0..1: cuánto pelo nace ahí. El borde es irregular y se va raleando, no es una línea."""
    V = referencia()
    q = V - _CENTRO
    vuelta = np.degrees(np.arctan2(np.abs(q[:, 0]), q[:, 2]))
    alto = np.degrees(np.arctan2(q[:, 1], np.hypot(q[:, 0], q[:, 2])))
    xs, ys = zip(*_NACE["hombre" if genero == "hombre" else "mujer"])
    limite = np.interp(vuelta, xs, ys) + 11.0 * entradas * np.exp(-((vuelta - 30) / 14) ** 2) + 5.0 * entradas * np.exp(-(vuelta / 16) ** 2)
    onda = 1.3 * np.sin(vuelta * 0.35 + 1.0) + 1.0 * np.sin(vuelta * 0.83 + 0.4) + 0.8 * np.sin(q[:, 0] * 19 + 2.0)
    d = np.clip((alto - limite - onda * 0.6) / 6.0, 0, 1)
    d = d ** 0.9
    oreja = (np.abs(V[:, 0]) > 0.90) & (V[:, 1] < 0.56) & (V[:, 2] < 0.30) & (V[:, 2] > -0.42)
    d[oreja] = 0.0
    fuera = np.zeros(len(V), bool)
    fuera[:R.PARTES["cabeza"][1]] = True
    fuera[len(R.cargar()["V"]):] = True
    d[~fuera] = 0.0
    if calva:
        coronilla = np.exp(-(((vuelta - 180) / 90) ** 2)) * 0 + np.clip((alto - 48) / 18, 0, 1)
        d *= 1 - np.clip(calva * 1.3, 0, 1) * coronilla
    return d.astype(np.float32)


def _densidad_de(f: dict) -> np.ndarray:
    p = f.get("pelo", {})
    hombre = f.get("genero") == "hombre"
    mayor = float(np.clip((float(f["edad"]) - 35) / 45, 0, 1))
    return densidad("hombre" if hombre else "mujer", round(float(p.get("entradas", 0.7 * mayor if hombre else 0.0)), 2), round(float(p.get("calva", 0.0)), 2))


def _triangulos_de_cabeza(c: Cuerpo) -> np.ndarray:
    u = K.union()
    F4 = u["F4"][(u["mat"] == 1) | (u["mat"] == 2)]
    lleno = F4[:, 3] >= 0
    return np.concatenate([F4[:, :3], F4[lleno][:, [0, 2, 3]]])


def raices(c: Cuerpo, f: dict, cuantas: int, r, parejas: bool = False) -> tuple:
    """Puntos al azar del cuero cabelludo, más donde nace más pelo -> (posición, normal, densidad)."""
    F = _triangulos_de_cabeza(c)
    den = np.concatenate([np.zeros(c.nb, np.float32), _densidad_de(f)])
    d = den[F].mean(1)
    F, d = F[d > 0.02], d[d > 0.02]
    a, b, e = c.V[F[:, 0]], c.V[F[:, 1]], c.V[F[:, 2]]
    w = np.linalg.norm(np.cross(b - a, e - a), axis=1) * (d if not parejas else np.clip(d * 2.5, 0.35, 1))
    k = r.choice(len(F), cuantas, p=w / w.sum())
    u, v = r.random(cuantas), r.random(cuantas)
    g = u + v > 1
    u[g], v[g] = 1 - u[g], 1 - v[g]
    W = np.stack([1 - u - v, u, v], 1)
    P = (c.V[F[k]] * W[..., None]).sum(1)
    N = (c.N[F[k]] * W[..., None]).sum(1)
    return P, N / np.linalg.norm(N, axis=1, keepdims=True), (den[F[k]] * W).sum(1)


def _repartir(P: np.ndarray, n: int, r) -> np.ndarray:
    """Los `n` puntos más separados entre sí."""
    elegidos = [int(np.argmax(P[:, 1]))]
    d = ((P - P[elegidos[0]]) ** 2).sum(1)
    for _ in range(min(n, len(P)) - 1):
        i = int(np.argmax(d * r.uniform(0.8, 1.0, len(P))))
        elegidos.append(i)
        d = np.minimum(d, ((P - P[i]) ** 2).sum(1))
    return np.array(elegidos)


def _normal(v, eje=-1):
    return v / np.maximum(np.linalg.norm(v, axis=eje, keepdims=True), 1e-9)


class _Estorbo:
    """Lo que el pelo no puede atravesar: cabeza, cuello, hombros y pecho."""

    def __init__(self, c: Cuerpo):
        usados = np.unique(c.F)
        usados = usados[c.V[usados, 1] > c.y["pecho"] - 1.6]
        self.P, self.N = c.V[usados], c.N[usados]
        self.arbol = cKDTree(self.P)

    def afuera(self, p: np.ndarray, holgura, alcance: float = 0.9) -> np.ndarray:
        dist, j = self.arbol.query(p, distance_upper_bound=alcance)
        ok = np.isfinite(dist)
        j = np.where(ok, j, 0)
        sep = ((p - self.P[j]) * self.N[j]).sum(1)
        falta = np.where(ok, np.maximum(0.0, holgura - sep), 0.0)
        return p + self.N[j] * falta[:, None]


def _crecer(c: Cuerpo, f: dict, P0: np.ndarray, N0: np.ndarray, r, estorbo: _Estorbo, sueltos: np.ndarray) -> list:
    """Hace crecer todas las guías a la vez, paso a paso. -> lista de curvas (n, 3)."""
    pelo = f["pelo"]
    corte = {**CORTES.get(pelo.get("corte") or pelo.get("largo", "hombros"), CORTES["hombros"]), **(pelo.get("medidas") or {})}
    n = len(P0)
    ojo = c.ojo
    revuelto = float(pelo.get("despeinado", 0.0))
    raya = float(pelo.get("raya", 0.28))
    cubre, oreja = float(pelo.get("cubre", 0.45)), float(pelo.get("oreja", 0.5))
    volumen = float(pelo.get("volumen", 1.0))
    fleq = float(pelo.get("flequillo", 0.0))
    q = P0 - ojo
    lado = np.where(q[:, 0] > raya + r.normal(0, 0.05, n) + 0.05 * np.sin(q[:, 2] * 5), 1.0, -1.0)
    largo_lado = (lado < 0) if raya > 0 else (lado > 0)
    adelante = np.clip((q[:, 2] + 0.55) / 0.35, 0, 1)
    arriba = np.clip((q[:, 1] - 0.55) / 0.45, 0, 1)
    nuca = np.clip((-q[:, 2] - 1.5) / 0.4, 0, 1)
    en_fleq = (fleq > 0) & (q[:, 2] > -0.35) & (np.abs(q[:, 0]) < 0.62)
    # el peinado: un campo de direcciones suave, con remolinos propios de cada persona
    peine = np.stack([lado * (0.95 * adelante + 0.35 * (1 - adelante)), -0.20 - 0.4 * (1 - arriba), 0.10 * adelante - 0.55 * (1 - adelante)], 1)
    peine[en_fleq] = np.stack([0.22 * lado + 0.25 * np.sign(-raya), np.full(n, -0.25), np.full(n, 0.95)], 1)[en_fleq]
    corto = "largos" in corte
    if corto:
        peine = np.stack([0.30 * lado * (1 - arriba) + 0.42 * np.sign(-raya or 1) * arriba * adelante, -0.55 * (1 - arriba), 0.55 * arriba * (2 * adelante - 0.7) - 0.30 * (1 - arriba)], 1)
    ata = corte.get("ata")
    if ata is not None:
        nudo = ojo + np.array([ata[0], ata[1], 0.0]) + np.array([0, 0, 1.0]) * (ata[2] - 0.75)
        peine = _normal(nudo - P0)
    fases = r.uniform(0, 6.28, (4, 3))
    mov = np.stack([np.sin(P0 @ np.array([3.1, 1.7, 2.3]) * 1.6 + fases[0, k]) + 0.7 * np.sin(P0 @ np.array([-2.2, 4.1, 3.7]) * 1.9 + fases[1, k]) for k in range(3)], 1)
    peine = _normal(peine) + mov * (0.07 + 0.30 * revuelto) * (0.35 if ata is not None else 1.0) + r.normal(0, 0.05 + 0.15 * revuelto, (n, 3))
    peine -= N0 * (peine * N0).sum(1, keepdims=True)
    peine = _normal(peine)
    alza = corte["alza"] * (0.7 + 0.5 * volumen) * r.uniform(0.6, 1.3, n)
    d = _normal(peine * (1 - alza[:, None] * 0.6) + N0 * alza[:, None])
    capa = corte["capa"] * volumen * (0.22 + 0.95 * r.random(n) ** 1.2) + np.where(sueltos, 0.10, 0.0)
    paso = 0.085
    if corto:
        la, ll, ln = corte["largos"]
        largo = (la * arriba + ll * (1 - arriba)) * (1 - nuca) + ln * nuca
        largo = largo * r.uniform(0.72, 1.12, n) * (1 + 0.25 * revuelto * r.uniform(-1, 1, n)) * float(pelo.get("escala_largo", 1.0))
        pasos, paso = 14, None
    else:
        punto, corre = corte.get("hasta", ("menton", 0))
        final = c.y[punto] + corre + float(pelo.get("mas_largo", 0.0)) * -1.0
        tope = final + r.uniform(-0.22, 0.20, n) + revuelto * r.uniform(-0.22, 0.42, n) + adelante * r.uniform(0.0, 0.42, n) * (1 - 0.5 * (ata is not None))
        tope = np.where(en_fleq, ojo[1] + 0.26 - 0.06 * fleq + r.uniform(-0.05, 0.07, n), tope)
        pasos = 110
    cruza = largo_lado & (adelante > 0.5) & (r.random(n) < cubre)
    borde = np.where(cruza, 0.60, 0.77) + r.uniform(0.0, 0.17, n)
    tras_oreja = ~largo_lado & (r.random(n) < oreja)
    p = P0 + N0 * 0.004
    ruta, vivo, recorrido = [p.copy()], np.ones(n, bool), np.zeros(n)
    fin = np.full(n, pasos)
    atado = np.zeros(n, bool)
    g_fuerza = float(corte["cae"])
    for k in range(pasos):
        largo_paso = (largo / pasos) if corto else np.full(n, paso)
        peso = np.clip(recorrido / 1.5, 0, 1)
        if ata is not None:
            hacia = nudo - p
            lejos = np.linalg.norm(hacia, axis=1)
            atado |= lejos < 0.16
            jalon = np.where(atado[:, None], np.array([0.0, -1.0, -0.10]), _normal(hacia))
            d = d * np.where(atado[:, None], 0.72, 0.55) + jalon * np.where(atado[:, None], 0.28, 0.45)
        elif corto:
            d = d * 0.90 + peine * 0.10 + np.array([0, -0.10 * g_fuerza, 0]) * peso[:, None] * 2
        else:
            d = d * 0.82 + peine * (0.10 * np.exp(-recorrido / 0.5))[:, None] + np.array([0.0, 1.0, 0.0]) * (-(0.07 + 0.25 * peso) * g_fuerza)[:, None] + np.array([1.0, 0, 0]) * (lado * 0.014)[:, None]
        d = _normal(d + r.standard_normal((n, 3)) * (np.where(sueltos, 0.050, 0.008) + 0.016 * revuelto)[:, None])
        s = p + d * largo_paso[:, None]
        if not corto and ata is None:
            x, y, z = (s - ojo).T
            dentro = (z > -0.75) & (y > -1.6) & (y < 0.55) & ~en_fleq
            elipse = borde * np.sqrt(np.maximum(0.0, 1.0 - ((y + 0.38) / 1.18) ** 2))
            m = dentro & (np.abs(x) < elipse)
            s[m, 0] += (ojo[0] + lado[m] * elipse[m] - s[m, 0]) * 0.45
            m = tras_oreja & (y > -0.75) & (y < 0.28) & (z > -1.25) & (z < -0.2)
            s[m, 2] += (ojo[2] - 1.28 - s[m, 2]) * 0.5
        hol = capa * np.clip(0.10 + recorrido / 0.9, 0, 1) + 0.05 * np.clip((c.y["cuello"] + 0.35 - s[:, 1]) / 0.6, 0, 1)
        if ata is not None:
            hol = np.where(atado, 0.06, hol * 0.8)
        s = estorbo.afuera(s, hol + 0.006)
        d = _normal(s - p)
        s = np.where(vivo[:, None], s, p)
        recorrido += np.where(vivo, np.linalg.norm(s - p, axis=1), 0)
        p = s
        ruta.append(p.copy())
        if not corto:
            muere = vivo & (p[:, 1] < tope) & ((ata is None) | atado)
            fin[muere] = k + 1
            vivo &= ~muere
            if not vivo.any():
                break
    ruta = np.stack(ruta, 1)
    return [ruta[i, :max(4, fin[i] + 1)] for i in range(n)]


def _remuestrear(curvas: list, k: int = PUNTOS) -> np.ndarray:
    """Cada curva con `k` puntos a distancias parejas."""
    out = np.zeros((len(curvas), k, 3))
    for i, q in enumerate(curvas):
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
        t = np.linspace(0, s[-1], k)
        for e in range(3):
            out[i, :, e] = np.interp(t, s, q[:, e])
    for _ in range(3):                                                           # sin quiebres
        out[:, 1:-1] = (out[:, :-2] + 2 * out[:, 1:-1] + out[:, 2:]) / 4
    return out


def _marcos(G: np.ndarray) -> tuple:
    """(tangente, costado, fondo) de cada punto de cada curva."""
    T = _normal(np.gradient(G, axis=1))
    a = np.cross(T, np.array([0.0, 0.0, 1.0]))
    chico = np.linalg.norm(a, axis=2, keepdims=True) < 0.2
    a = np.where(chico, np.cross(T, np.array([1.0, 0.0, 0.0])), a)
    a = _normal(a)
    return T, a, np.cross(T, a)


def _ondear(G: np.ndarray, f: dict, r, chica: float = 1.0) -> np.ndarray:
    """Onda o rizo: la misma fase para las vecinas, así la melena ondula en conjunto."""
    pelo = f["pelo"]
    onda, rizo = float(pelo.get("onda", 0.0)), float(pelo.get("rizo", 0.0))
    if not onda and not rizo:
        return G
    _, a, b = _marcos(G)
    largo = np.linalg.norm(np.diff(G, axis=1), axis=2).sum(1)
    s = np.linspace(0, 1, G.shape[1])[None] * largo[:, None]
    raiz = G[:, 0]
    fase = 2.2 * np.sin(raiz @ np.array([1.9, 1.1, 1.4]) * 1.5) + 1.4 * np.sin(raiz @ np.array([-1.3, 2.4, 1.0]) * 2.1 + 1.0) + r.normal(0, 0.35, len(G))
    nace = np.clip((s - 0.25) / 0.9, 0, 1)
    frec = 2 * np.pi / (0.95 - 0.25 * onda) * r.uniform(0.9, 1.1, len(G))
    w = onda * 0.115 * nace * chica
    G = G + a * (w * np.sin(frec[:, None] * s + fase[:, None]))[..., None] + b * (w * 0.55 * np.cos(frec[:, None] * s + fase[:, None]))[..., None]
    if rizo:
        fr = 2 * np.pi / (0.42 - 0.20 * rizo) * r.uniform(0.9, 1.1, len(G))
        w = (0.045 + 0.055 * rizo) * np.clip((s - 0.08) / 0.35, 0, 1) * rizo ** 0.5
        G = G + a * (w * np.sin(fr[:, None] * s + 3 * fase[:, None]))[..., None] + b * (w * np.cos(fr[:, None] * s + 3 * fase[:, None]))[..., None]
    return G


def _trenzar(c: Cuerpo, f: dict, G: np.ndarray, r) -> np.ndarray:
    """Después del nudo, tres ramales que se cruzan (trenza)."""
    corte = CORTES["trenza"]
    nudo = c.ojo + np.array([corte["ata"][0], corte["ata"][1], corte["ata"][2] - 0.75])
    d = np.linalg.norm(G - nudo, axis=2)
    desde = d.argmin(1)
    eje_y = nudo[1]
    out = G.copy()
    ramal = r.integers(0, 3, len(G))
    off = r.normal(0, 0.055, (len(G), 2))
    for i in range(len(G)):
        k = np.arange(G.shape[1])
        m = k > desde[i]
        if not m.any():
            continue
        baja = eje_y - G[i, m, 1]
        fase = baja * 2 * np.pi / 0.95 + ramal[i] * 2 * np.pi / 3
        ancho = 0.17 * np.clip(1 - baja / 6.0, 0.35, 1) * np.clip(baja / 0.15, 0, 1)
        centro = G[i, m]
        x = np.sin(fase) * ancho + off[i, 0] * np.clip(1 - baja / 7, 0.3, 1)
        z = np.sin(2 * fase) * ancho * 0.48 + off[i, 1] * np.clip(1 - baja / 7, 0.3, 1)
        q = np.stack([nudo[0] + x, centro[:, 1], np.median(centro[:, 2]) * 0 + nudo[2] - 0.10 - 0.05 * baja + z], 1)
        out[i, m] = q
    return out


def _rodete(c: Cuerpo, f: dict, r, cuantas: int) -> np.ndarray:
    """El rodete de un recogido: hebras enroscadas en un toro apretado e imperfecto."""
    ata = CORTES["recogido"]["ata"]
    nudo = c.ojo + np.array([ata[0], ata[1], ata[2] - 0.75 - 0.20])
    k = PUNTOS
    t0, vueltas = r.uniform(0, 6.28, cuantas), r.uniform(0.5, 1.15, cuantas)
    fi = r.uniform(0, 6.28, cuantas)
    s = np.linspace(0, 1, k)
    ang = t0[:, None] + vueltas[:, None] * 2 * np.pi * s
    sec = fi[:, None] + 1.3 * s * 2
    rr = 0.16 * np.sqrt(r.uniform(0.55, 1.0, cuantas))[:, None]
    R_ = 0.21 * (1 + 0.06 * np.sin(3 * ang))
    x, y = (R_ + rr * np.cos(sec)) * np.cos(ang), (R_ + rr * np.cos(sec)) * np.sin(ang)
    z = rr * np.sin(sec)
    return nudo + np.stack([x, y * 0.95, z - 0.02], -1)


def guias(c: Cuerpo, f: dict) -> dict:
    """Las guías ya crecidas: {"G" (n, k, 3), "suelto" (n,), "lado", "corte"}."""
    pelo = f["pelo"]
    r = np.random.default_rng(int(f["semilla"]) + 21)
    cuantas = int(pelo.get("mechones", 220))
    P, N, _ = raices(c, f, 9000, r, parejas=True)
    i = _repartir(P, cuantas, r)
    revuelto = float(pelo.get("despeinado", 0.0))
    extra = r.choice(len(P), int(cuantas * (0.10 + 0.30 * revuelto)), replace=False)
    sueltos = np.r_[np.zeros(len(i), bool), np.ones(len(extra), bool)]
    i = np.r_[i, extra]
    curvas = _crecer(c, f, P[i], N[i], r, _Estorbo(c), sueltos)
    G = _ondear(_remuestrear(curvas), f, r)
    nombre = pelo.get("corte") or pelo.get("largo")
    if nombre == "trenza":
        G = _trenzar(c, f, G, r)
    return {"G": G, "suelto": sueltos, "corte": nombre, "N": N[i]}


def mechones(c: Cuerpo, f: dict) -> list:
    """Los mechones para dibujar y para el juego: [{"puntos" (n, 3), "ancho" (n,), "tono" 0..1, "suelto"}]. Son las mismas guías de las que salen las hebras."""
    g = guias(c, f)
    r = np.random.default_rng(int(f["semilla"]) + 22)
    G = g["G"]
    s = np.linspace(0, 1, G.shape[1])
    cerca = cKDTree(G[~g["suelto"], 0]).query(G[:, 0], k=min(5, int((~g["suelto"]).sum())))[0][:, 1:].mean(1)
    out = []
    for i in range(len(G)):
        w = 0.022 if g["suelto"][i] else float(np.clip(cerca[i] * 1.25, 0.05, 0.19))
        out.append({"puntos": G[i], "ancho": w * r.uniform(0.75, 1.25) * np.clip(1.0 - s ** 2.6, 0.05, 1) * np.clip(0.55 + 3 * s, 0, 1), "tono": float(r.random()), "suelto": bool(g["suelto"][i])})
    if g["corte"] == "recogido":
        for q in _rodete(c, f, r, 46):
            out.append({"puntos": q, "ancho": np.full(len(q), 0.06), "tono": float(r.random()), "suelto": False})
    return out


def hebras(c: Cuerpo, f: dict, cuantas: int = 60000, puntos: int = PUNTOS, grosor: float | None = None) -> tuple:
    """Todas las hebras -> (posiciones (n, k, 3), radios (n, k), colores sRGB (n, k, 3)). `c` tiene que ser la cabeza derecha; después giran con ella."""
    pelo = f["pelo"]
    r = np.random.default_rng(int(f["semilla"]) + 41)
    g = guias(c, f)
    G = g["G"]
    firmes = np.flatnonzero(~g["suelto"])
    revuelto = float(pelo.get("despeinado", 0.0))
    P, N, den = raices(c, f, cuantas, r)
    arbol = cKDTree(G[firmes, 0])
    dist, j = arbol.query(P, k=min(4, len(firmes)))
    dist, j = np.atleast_2d(dist.T).T, firmes[np.atleast_2d(j.T).T]
    w = np.exp(-(dist / (dist[:, :1] + 0.05)) ** 2)
    punta = _normal(G[:, 8] - G[:, 0])
    w *= ((punta[j] * punta[j[:, :1]]).sum(-1) > 0.55)                          # no se mezclan guías de los dos lados de la raya
    fin = G[:, -1]
    w *= np.linalg.norm(fin[j] - fin[j[:, :1]], axis=-1) < 0.95
    w /= w.sum(1, keepdims=True)
    rel = G - G[:, :1]
    s = np.linspace(0, 1, G.shape[1])
    base = np.einsum("nk,nkpd->npd", w, rel[j]).astype(np.float32)               # (n, k, 3) relativo a la raíz
    abre = (1 - 0.35 * s ** 0.8)[None, :, None]
    C = base + P[:, None] * abre + np.einsum("nk,nkd->nd", w, G[j, 0])[:, None] * (1 - abre)
    # mechas: grupos de ~28 hebras que se juntan hacia la punta; y mechones: las mechas se acercan a su guía
    nm = max(200, cuantas // 28)
    centros = r.choice(cuantas, nm, replace=False)
    _, mecha = cKDTree(P[centros]).query(P + r.normal(0, 0.012, P.shape))
    aprieta = float(pelo.get("mechas", 0.72))
    junta = (np.clip((s - 0.06) / 0.94, 0, 1) ** 0.75)[None, :] * (aprieta * r.uniform(0.55, 1.10, (nm, 1)))[mecha]
    lider = C[centros]
    dif = (lider[mecha] - C) * junta[..., None] * r.uniform(0.78, 1.0, (cuantas, 1, 1))
    C = C + dif
    guia = j[:, 0]
    sep = float(pelo.get("separa", 0.34 + 0.22 * revuelto))
    C = C + (G[guia] - C) * (sep * np.clip((s - 0.25) / 0.75, 0, 1) ** 1.3)[None, :, None] * r.uniform(0.6, 1.1, (nm, 1, 1))[mecha]
    # cada mecha y cada hebra con su propio andar
    T, a, b = _marcos(lider)
    fr, fa = r.uniform(3.0, 7.0, (nm, 1)), r.uniform(0, 6.28, (nm, 2))
    amp = (0.010 + 0.030 * revuelto) * s[None] ** 1.2
    C = C + (a * (amp * np.sin(fr * s[None] + fa[:, :1]))[..., None] + b * (amp * np.cos(fr * 1.3 * s[None] + fa[:, 1:]))[..., None])[mecha]
    k1, k2 = r.normal(0, 1, (cuantas, 1, 3)).astype(np.float32), r.normal(0, 1, (cuantas, 1, 3)).astype(np.float32)
    ff = r.uniform(4, 15, (cuantas, 1, 1)).astype(np.float32)
    ss = s[None, :, None].astype(np.float32)
    encrespa = float(pelo.get("encrespado", 0.35)) * (0.0045 + 0.006 * revuelto)
    C = C + (k1 * np.sin(ff * ss * 2) + k2 * np.cos(ff * ss * 1.3)) * encrespa * np.clip(ss * 3, 0, 1)
    escapa = r.random(cuantas) < 0.016 + 0.035 * revuelto
    C[escapa] += r.normal(0, 0.075 + 0.07 * revuelto, (int(escapa.sum()), 1, 3)) * ss ** 1.6
    C[:, 0] = P - N * 0.004
    C[:, 1] = C[:, 1] * 0.6 + (P + N * 0.02 + (C[:, 2] - P) * 0.45) * 0.4
    # largos desparejos y pelusa del nacimiento
    corta = r.uniform(0.70 - 0.20 * revuelto, 1.0, cuantas)
    fina = den < 0.55
    corta = np.where(fina, corta * (0.16 + 0.75 * den / 0.55) * r.uniform(0.5, 1.1, cuantas), corta)
    t = np.linspace(0, 1, puntos)[None] * np.clip(corta, 0.05, 1)[:, None] * (G.shape[1] - 1)
    i0 = np.minimum(t.astype(int), G.shape[1] - 2)
    fr_ = (t - i0)[..., None].astype(np.float32)
    fila = np.arange(cuantas)[:, None]
    C = C[fila, i0] * (1 - fr_) + C[fila, i0 + 1] * fr_
    est = _Estorbo(c)
    C = est.afuera(C.reshape(-1, 3), np.tile(np.r_[0.0, 0.004, np.full(puntos - 2, 0.010)], cuantas), 0.35).reshape(cuantas, puntos, 3)
    if g["corte"] == "recogido":
        extra = _rodete(c, f, r, cuantas // 6)
        q = np.linspace(0, 1, puntos) * (extra.shape[1] - 1)
        i1 = np.minimum(q.astype(int), extra.shape[1] - 2)
        extra = extra[:, i1] * (1 - (q - i1))[None, :, None] + extra[:, i1 + 1] * (q - i1)[None, :, None]
        C = np.concatenate([C, extra])
        mecha = np.r_[mecha, r.integers(0, nm, len(extra))]
        den = np.r_[den, np.ones(len(extra))]
        cuantas = len(C)
        corta = np.ones(cuantas)
    col = _colores(f, r, C, mecha, nm)
    gr = (grosor if grosor is not None else 0.00040 * max(1.0, (100000 / cuantas) ** 0.55)) * float(pelo.get("grosor", 1.0))
    u = np.linspace(0, 1, puntos)[None]
    radio = gr * r.uniform(0.75, 1.2, (cuantas, 1)) * np.clip(1.02 - u ** 4 * 0.9, 0.08, 1) * np.where(den[:, None] < 0.5, 0.75, 1.0)
    return C.astype(np.float32), radio.astype(np.float32), col.astype(np.float32)


def _colores(f: dict, r, C: np.ndarray, mecha: np.ndarray, nm: int) -> np.ndarray:
    """De la raíz a la punta: se aclara donde le pega el sol, cada mecha con su tono y cada hebra con el suyo; canas según la edad."""
    pelo = f["pelo"]
    raiz, punta = rgb(pelo["raiz"]), rgb(pelo["puntas"])
    revuelto = float(pelo.get("despeinado", 0.0))
    hasta = pelo.get("raiz_hasta")
    n, k = C.shape[:2]
    s = np.linspace(0, 1, k)[None]
    claro = r.normal(0, 0.12, (nm, 1))[mecha]
    ruido = r.normal(0, 0.05 + 0.06 * revuelto, (n, 1))
    if hasta is None:
        mix = np.clip((s - 0.15 - 0.2 * revuelto - claro - ruido) / (0.75 - 0.2 * revuelto), 0, 1)
    else:
        mix = np.clip((s - float(hasta) - claro - ruido) / 0.35, 0, 1)
    sol = float(pelo.get("sol", 0.25)) * np.clip(r.normal(0, 1, (nm, 1))[mecha], 0, 2)                    # mechas sueltas aclaradas
    mix = np.clip(mix + sol * 0.35 * s, 0, 1)
    col = raiz + (punta - raiz) * (mix ** 1.15)[..., None]
    col = col * (r.normal(1, 0.10, (nm, 1))[mecha] * r.normal(1, 0.09, (n, 1)))[..., None]
    canas = float(pelo.get("canas", np.clip((float(f["edad"]) - 42) / 45, 0, 0.85) ** 1.3))
    if canas:
        m = r.random(n) < canas
        col[m] = np.array([0.72, 0.71, 0.69]) * r.uniform(0.75, 1.08, (int(m.sum()), 1, 1))
    return np.clip(col, 0.005, 1)


def cejas(c: Cuerpo, f: dict, cuantas: int = 620) -> list:
    """Cada pelo de la ceja nace en la piel (se mueve con ella): junto al entrecejo suben, en el medio se acuestan hacia afuera y en la cola bajan. -> [(puntos, radios, color)]."""
    r = np.random.default_rng(int(f["semilla"]) + 51)
    V = referencia()
    ncara = R.PARTES["cara"][1]
    p = V[R.cargar()["p68"]]
    color = rgb(f["cejas_color"]) if f.get("cejas_color") else rgb(f["pelo"]["raiz"]) * 0.85 + 0.02
    hombre = f.get("genero") == "hombre"
    grosor = float(f.get("cejas_grosor", 1.25 if hombre else 1.0))
    espesa = float(f.get("cejas", 1.0))
    arbol = cKDTree(V[:ncara, :2] + np.where(V[:ncara, 2:] < 0.4, 9.0, 0.0))
    F = R.cargar()["tri"]
    F = F[(F < ncara).all(1)]
    out = []
    for lado in (1, -1):
        ids = (22, 23, 24, 25, 26) if lado > 0 else (21, 20, 19, 18, 17)
        q = p[list(ids), :2].astype(float)
        q[0] += (-lado * 0.020, -0.010)
        t = np.sort(r.beta(1.15, 1.25, int(cuantas * espesa)))
        t_ = t * 4
        i = np.minimum(t_.astype(int), 3)
        u = (t_ - i)[:, None]
        eje = q[i] * (1 - u) + q[i + 1] * u
        alto = np.interp(t, (0, 0.12, 0.45, 0.72, 1.0), (0.026, 0.037, 0.034, 0.022, 0.006)) * grosor
        v = np.clip(r.normal(0, 0.52, len(t)), -1.15, 1.15)
        xy = eje + np.c_[np.zeros(len(t)), v * alto + 0.004]
        ang = np.interp(t, (0, 0.10, 0.25, 0.5, 0.8, 1.0), (84, 66, 42, 20, -6, -24)) - v * 22 + r.normal(0, 8, len(t))     # los de abajo suben y los de arriba bajan: se juntan en la cresta
        largo = np.interp(t, (0, 0.2, 0.6, 1.0), (0.062, 0.088, 0.080, 0.050)) * r.uniform(0.65, 1.1, len(t)) * (1.1 if hombre else 1.0)
        d = np.c_[lado * np.cos(np.radians(ang)), np.sin(np.radians(ang))]
        dobla = np.c_[lado * np.full(len(t), 0.35), np.full(len(t), -0.10)]
        for n in range(len(t)):
            s = np.linspace(0, 1, 5)
            cur = xy[n] + (d[n] * s[:, None] + dobla[n] * (s[:, None] ** 2) * 0.5) * largo[n]
            _, j = arbol.query(cur, k=4)
            dist = np.linalg.norm(V[j][..., :2] - cur[:, None], axis=2)
            w = 1 / (dist + 0.004) ** 2
            w /= w.sum(1, keepdims=True)
            corr = np.c_[cur - (V[j][..., :2] * w[..., None]).sum(1), np.zeros(5)] @ np.diag([1, 1, 1])
            base = (c.V[j + c.nb] * w[..., None]).sum(1)
            nor = _normal((c.N[j + c.nb] * w[..., None]).sum(1))
            esc = c.globos["L"]["escala"]
            giro = c.R if c.R is not None else np.eye(3)
            corr = corr * esc @ giro.T
            corr -= nor * (corr * nor).sum(1, keepdims=True)
            pts = base + corr + nor * (0.001 + (0.013 * np.sin(np.pi * 0.62 * s) + 0.004 * r.random())[:, None] * esc)
            out.append((pts, 0.00064 * r.uniform(0.7, 1.15) * np.array([0.85, 1.0, 0.85, 0.55, 0.12]) * (1.15 if hombre else 1.0), np.tile(np.clip(color * r.normal(1, 0.16), 0.01, 1), (5, 1))))
    return out


def vello(c: Cuerpo, f: dict, cuantas: int = 14000) -> tuple:
    """La pelusa de la cara: cortísima y casi transparente; a contraluz dibuja el borde de la mejilla. -> (posiciones, radios, colores)."""
    r = np.random.default_rng(int(f["semilla"]) + 61)
    ncara = R.PARTES["cara"][1]
    F = R.cargar()["tri"]
    F = F[(F < ncara).all(1)]
    V = referencia()
    den = _densidad_de(f)
    m = (V[F][..., 2].mean(1) > -0.2) & (den[F].mean(1) < 0.3)
    ojos = np.zeros(len(F), bool)
    for s in "LR":
        ct, rad = R.esfera(R.cargar()["V"][R.tramo("esclera_" + s)].astype(float))
        ojos |= np.linalg.norm(V[F].mean(1) - ct, axis=1) < rad * 1.35
    F = F[m & ~ojos] + c.nb
    a, b, e = c.V[F[:, 0]], c.V[F[:, 1]], c.V[F[:, 2]]
    w = np.linalg.norm(np.cross(b - a, e - a), axis=1)
    k = r.choice(len(F), cuantas, p=w / w.sum())
    u, v = r.random(cuantas), r.random(cuantas)
    g = u + v > 1
    u[g], v[g] = 1 - u[g], 1 - v[g]
    W = np.stack([1 - u - v, u, v], 1)[..., None]
    P, N = (c.V[F[k]] * W).sum(1), _normal((c.N[F[k]] * W).sum(1))
    giro = c.R if c.R is not None else np.eye(3)
    abajo = np.tile(giro @ np.array([0, -1.0, 0.1]), (cuantas, 1)) + np.sign(P[:, :1] - c.ojo[0]) * (giro @ np.array([0.6, 0, 0])) + r.normal(0, 0.25, (cuantas, 3))
    abajo = _normal(abajo - N * (abajo * N).sum(1, keepdims=True))
    largo = r.uniform(0.010, 0.030, cuantas)[:, None]
    C = np.stack([P, P + (N * 0.75 + abajo * 0.5) * largo * 0.5, P + (N * 0.95 + abajo * 1.1) * largo], 1)
    col = np.tile(np.clip(rgb(f["piel"]) * np.array([1.05, 1.0, 0.92]) + 0.05, 0, 1), (cuantas, 3, 1))
    return C.astype(np.float32), np.tile(np.array([0.00013, 0.00011, 0.00003], np.float32), (cuantas, 1)), col.astype(np.float32)


def cintas(mech: list, giro: float) -> tuple:
    """Los mechones como cintas de frente a la cámara girada `giro` -> (V, F)."""
    hacia = np.array([np.sin(giro), 0.0, np.cos(giro)])
    Vs, Fs, n = [], [], 0
    for m in mech:
        p, w = m["puntos"], m["ancho"]
        lado = np.cross(np.gradient(p, axis=0), hacia)
        lado /= np.maximum(np.linalg.norm(lado, axis=1, keepdims=True), 1e-9)
        V = np.concatenate([p - lado * (w / 2)[:, None], p + lado * (w / 2)[:, None]])
        k = len(p)
        F = [[i, i + k, i + 1] for i in range(k - 1)] + [[i + 1, i + k, i + k + 1] for i in range(k - 1)]
        Vs.append(V)
        Fs.append(np.asarray(F) + n)
        n += len(V)
    return np.concatenate(Vs), np.concatenate(Fs)


def casquete(c: Cuerpo, f: dict | None = None, alza: float = 0.05) -> tuple:
    """El pelo pegado al cráneo, debajo de los mechones: que entre ellos no asome piel (para el pincel y para el juego). -> (V, F)"""
    den = np.concatenate([np.zeros(c.nb, np.float32), _densidad_de(f) if f else densidad()])
    F = _triangulos_de_cabeza(c)
    F = F[(den[F] > 0.30).all(1)]
    usados, F = np.unique(F, return_inverse=True)
    F = F.reshape(-1, 3)
    V = c.V[usados] + c.N[usados] * (alza * np.clip((den[usados] - 0.3) / 0.5, 0.05, 1))[:, None]
    lados = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), axis=1)
    unicos, veces = np.unique(lados, axis=0, return_counts=True)
    borde = unicos[veces == 1]
    for _ in range(6):                                                           # el borde no queda dentado
        suma, n = np.zeros_like(V), np.zeros(len(V))
        for a, b in ((borde[:, 0], borde[:, 1]), (borde[:, 1], borde[:, 0])):
            np.add.at(suma, a, V[b])
            np.add.at(n, a, 1)
        V = np.where((n > 0)[:, None], 0.5 * V + 0.5 * suma / np.maximum(n, 1)[:, None], V)
    return V, F


__all__ = ["CORTES", "PUNTOS", "casquete", "cejas", "cintas", "densidad", "guias", "hebras", "mechones", "raices", "vello"]
