"""El cuerpo: anatomía con esqueleto (CC0) y cabeza paramétrica (MIT) graduadas según la ficha, en la pose y con el gesto pedidos. Nunca se ve tal cual: es la base de todo."""
from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import numpy as np

from ..academia.tresde.construir import _grupo
from ..academia.tresde.raster import normales_de_vertice
from ..pro3d import anatomia as A
from ..pro3d import rostro as R
from ..pro3d.realista import cerrar_manos
from . import cabeza as K
from . import gestos as G

POSE_HOJA = {"upperarm01.L": (0, 0, -0.50), "upperarm01.R": (0, 0, 0.50), "lowerarm01.L": (-0.10, 0, -0.05), "lowerarm01.R": (-0.10, 0, 0.05)}

# poses que se piden por texto: giros por hueso (eje-ángulo, ejes del mundo) que se suman a la de la hoja
POSES = {
    "cabeza inclinada": {"neck01": (0.13, 0, 0), "head": (0.07, 0, -0.03)},
    "contraposto": {"spine05": (0, 0, 0.07), "spine02": (0, 0, -0.10), "neck01": (0, 0, 0.04), "upperleg01.L": (0, 0, -0.07), "upperleg01.R": (-0.16, 0, -0.10), "lowerleg01.R": (0.22, 0, 0)},
    "caminando": {"upperleg01.L": (-0.38, 0, 0), "lowerleg01.L": (0.14, 0, 0), "upperleg01.R": (0.24, 0, 0), "lowerleg01.R": (0.42, 0, 0),
                  "upperarm01.L": (0.28, 0, -0.62), "upperarm01.R": (-0.28, 0, 0.62), "spine02": (0.05, 0, 0)},
}
EXPRESIONES = G.EXPRESIONES
CUERPOS = Path(A.DATA).with_name("cuerpos_cc0.npz")


@dataclass
class Cuerpo:
    a: dict
    V: np.ndarray                    # vértices: los del cuerpo (numeración de la anatomía), los de la cabeza y los del corte del cuello
    F: np.ndarray                    # triángulos de la piel
    N: np.ndarray
    grupo: np.ndarray                # región de cada vértice
    M: np.ndarray
    ojo: np.ndarray                  # centro entre los dos ojos
    y: dict                          # alturas de referencia
    F4: np.ndarray = None            # la misma piel en cuádruples (-1 = triángulo), para alisar sin arrugas
    V0: np.ndarray = None            # en reposo y sin gesto: de ahí salen las texturas, así no se corren al moverse
    bi: np.ndarray = None
    bw: np.ndarray = None
    cara: dict = field(default_factory=dict)                 # nombre -> vértice
    globos: dict = field(default_factory=dict)               # «L»/«R» -> {"centro", "radio", "mira", "giro"}
    gesto: dict = field(default_factory=dict)
    nb: int = 0                      # dónde empiezan los vértices de la cabeza
    R: np.ndarray = None             # giro de la cabeza
    t: np.ndarray = None

    def punto(self, nombre: str) -> np.ndarray:
        if nombre in self.cara:
            return self.V[self.cara[nombre]]
        if nombre in ("ojo_L", "ojo_R"):
            return self.globos[nombre[-1]]["centro"]
        return A.mundo(self.a, self.M, A.puntos_de_referencia(self.a)[nombre])

    def parte(self, nombre: str) -> np.ndarray:
        """Cuádruples de una parte interior de la cabeza (boca, encías, dientes, lagrimal…)."""
        return K.union()["interior"][nombre]


def _perfil(y, pares):
    ys, ks = zip(*pares)
    return np.interp(y, ys, ks)


@lru_cache(maxsize=1)
def _formas() -> dict:
    with np.load(CUERPOS, allow_pickle=False) as z:
        return {k: z[k] for k in z.files}


def _contextura(a: dict, ficha: dict) -> dict:
    """La anatomía con el género, la edad, el músculo, el peso y la altura de la ficha. También mueve las articulaciones."""
    d = _formas()
    c = ficha["cuerpo"]
    hombre = ficha.get("genero") == "hombre"
    edad = float(ficha["edad"])
    w = {"hombre": 1.0} if hombre else {}
    mayor = float(np.clip((edad - 30) / 60, 0, 1))
    if mayor:
        w["hombre_mayor" if hombre else "mujer_mayor"] = mayor
    musculo, peso = float(c.get("musculo", 0.0)), float(c.get("peso", 0.0))
    if musculo:
        w[("hombre_musculo" if hombre else "mujer_musculo") if musculo > 0 else ("hombre_blando" if hombre else "mujer_blanda")] = abs(musculo)
    if peso:
        w[("hombre_peso" if hombre else "mujer_peso") if peso > 0 else ("hombre_flaco" if hombre else "mujer_flaca")] = abs(peso)
    k = float(c.get("altura", 1.0))
    if not w and k == 1.0:
        return a
    V = a["V"].astype(np.float64)
    for n, v in w.items():
        V[d[n + "_i"].astype(int)] += d[n + "_d"].astype(np.float64) * float(d[n + "_e"]) * v
    V = V * k
    puntas = {}
    for cual in ("head", "tail"):
        n = d[cual + "_n"]
        puntas[cual] = np.add.reduceat(V[d[cual + "_i"]], np.r_[0, np.cumsum(n)[:-1]], axis=0) / n[:, None]
    return {**a, "V": V, **puntas}


def reposo(ficha: dict, a: dict | None = None) -> tuple:
    """El cuerpo y la cabeza en reposo, soldados, con las proporciones de la ficha. -> (anatomía, V del cuerpo, cabeza sin gesto, (escala, traslación))."""
    a = _contextura(a or A.cargar(), ficha)
    V = a["V"].astype(np.float64)
    h = {b: a["head"][i] for b, i in a["index"].items()}
    cadera, cintura, pecho, cuello = h["upperleg01.L"][1], h["spine04"][1], h["spine01"][1], h["neck01"][1]
    c = ficha["cuerpo"]
    kx = _perfil(V[:, 1], [(cadera - 4.0, 1.0), (cadera, c.get("cadera", 1.0)), (cintura, c.get("cintura", 1.0)), (pecho + 0.8, c.get("hombros", 1.0)), (cuello + 0.3, 1.0)])
    tronco = np.abs(V[:, 0]) < 2.4
    V[:, 0] = np.where(tronco, V[:, 0] * kx, V[:, 0] + np.sign(V[:, 0]) * 2.4 * (kx - 1))
    hombre = ficha.get("genero") == "hombre"
    escala = (0.985 if hombre else 0.945) * float(c.get("altura", 1.0)) ** 0.35 * (1 + 0.3 * float(ficha.get("rasgos", {}).get("cabeza_escala", 0.0)))
    cara = R.cabeza(K.identidad(ficha)).astype(np.float64) + _desparejo(ficha) + _edad(ficha)
    cara, sitio = K.colocar(cara, V, h["eye.L"], h["eye.R"], escala)
    dz = _medio_del_cuello(V, cara)
    cara[:, 2] += dz
    sitio = (sitio[0], sitio[1] + np.array([0, 0, dz]))
    V, completa = K.soldar(V, cara, mezcla=float(c.get("cuello", 0.5)))
    return {**a, "V": V}, V, completa, sitio


def _medio_del_cuello(V: np.ndarray, cara: np.ndarray) -> float:
    """Cuánto correr la cabeza en Z para que el cuello caiga sobre el cuello (sin llevarla más de 1,5 cm)."""
    u = K.union()
    n = u["nb"]
    d = float(V[u["anillo"], 2].mean() - cara[u["i"], 2].mean())
    return float(np.clip(0.7 * d, -0.15, 0.15)) if n else 0.0


@lru_cache(maxsize=8)
def _desparejo_de(semilla: int) -> np.ndarray:
    """Ninguna cara es un espejo: corrimientos suaves de menos de un milímetro, propios de cada persona."""
    d = R.cargar()
    r = np.random.default_rng(semilla * 17 + 3)
    V = d["V"].astype(np.float64)
    out = np.zeros_like(V)
    for i in (8, 19, 24, 30, 33, 36, 45, 48, 54, 51, 57, 3, 13):
        p = V[d["p68"][i]]
        w = np.exp(-(((V - p) / np.array([0.30, 0.26, 0.40])) ** 2).sum(1))
        out += w[:, None] * r.normal(0, [0.0075, 0.0085, 0.006])
    for s in "LR":                                                            # el ojo se corre entero (globo, párpados y pestañas juntos)
        pass
    return out


def _desparejo(ficha: dict) -> np.ndarray:
    return _desparejo_de(int(ficha.get("semilla", 7))) * float(ficha.get("asimetria", 1.0))


def _edad(ficha: dict) -> np.ndarray | float:
    """Con los años la piel cae: mejillas y ojeras bajan, los labios afinan, se hunden las sienes y crecen nariz y orejas."""
    u = float(np.clip((float(ficha["edad"]) - 35) / 45, 0, 1))
    if not u:
        return 0.0
    d = R.cargar()
    V, p = d["V"].astype(np.float64), d["p68"]
    out = np.zeros_like(V)

    def empuje(c, radios, mov):
        w = np.exp(-(((V - c) / np.asarray(radios)) ** 2).sum(1))
        out[:] += w[:, None] * np.asarray(mov, float) * u
    for sg, com, ojo in ((1.0, 54, 45), (-1.0, 48, 36)):
        empuje(V[p[com]] + (sg * 0.20, -0.16, -0.10), (0.22, 0.20, 0.30), (sg * 0.02, -0.075, 0.030))             # el cachete sobre la mandíbula
        empuje(V[p[com]] + (sg * 0.10, 0.26, -0.05), (0.16, 0.16, 0.25), (sg * 0.01, -0.045, 0.014))
        empuje(V[p[ojo]] + (sg * 0.02, 0.10, -0.02), (0.16, 0.10, 0.2), (0.0, -0.026, -0.004))                    # párpado de arriba pesado
        empuje(V[p[ojo]] + (-sg * 0.14, -0.15, 0.02), (0.15, 0.07, 0.2), (0.0, -0.012, 0.020))                    # bolsa
        empuje(V[p[ojo]] + (sg * 0.26, 0.28, -0.25), (0.20, 0.25, 0.25), (-sg * 0.030, 0.0, -0.02))               # sien hundida
    empuje(V[p[51]], (0.25, 0.05, 0.2), (0.0, -0.008, -0.020))
    empuje(V[p[57]], (0.25, 0.05, 0.2), (0.0, 0.008, -0.020))
    empuje(V[p[30]], (0.16, 0.18, 0.25), (0.0, -0.030, 0.020))
    return out


def posar(ficha: dict, a: dict | None = None) -> tuple:
    """El personaje en pose y con su gesto -> (anatomía, vértices de todo, matrices, extras)."""
    a, Vb, Vc, (escala, _) = reposo(ficha, a)
    u = K.union()
    g = G.de_ficha(ficha)
    quieta = Vc
    if g["m"]:
        D = R.delta_de_gesto(g["m"]).astype(np.float64) * escala
        t = u["t"][:, None]
        Vc = Vc + np.concatenate([D, D[u["i"]] * (1 - t) + D[u["j"]] * t])
    relajadas = {k: (np.asarray(v) * 0.4).tolist() for k, v in cerrar_manos(a, {}).items()}
    huesos = {**relajadas, **POSE_HOJA}
    for extra in (POSES.get(ficha.get("pose") or "", {}), ficha.get("huesos", {})):
        for k, v in extra.items():
            huesos[k] = v
    if np.any(g["cabeza"]):
        for h, parte in (("neck01", 0.35), ("head", 0.65)):
            huesos[h] = (np.asarray(huesos.get(h, (0, 0, 0)), float) + np.asarray(g["cabeza"]) * parte).tolist()
    M = A.matrices(a, huesos, ficha.get("raiz", (0, 0, 0)), ficha.get("raiz_t", (0, 0, 0)))
    Pb = A.deformar({**a, "V": Vb}, M)
    Pc = A.deformar({"V": Vc, "bi": u["bi"], "bw": u["bw"]}, M)
    mh = M[a["index"]["head"]]
    globos = {}
    for s in "LR":
        ids = R.tramo("esclera_" + s)
        centro, radio = R.esfera(quieta[ids])
        izq, arr = np.radians(np.clip(g["mirada"], -38, 38))
        conv = (-1.0 if s == "L" else 1.0) * 0.035                          # los dos ojos convergen un poco: miran algo a metros, no al infinito
        mira = np.array([np.sin(izq + conv) * np.cos(arr), np.sin(arr), np.cos(izq + conv) * np.cos(arr)])
        globos[s] = {"centro": mh[:, :3] @ centro + mh[:, 3], "radio": radio, "mira": mh[:, :3] @ mira, "mira_cabeza": mira, "escala": escala}
    return a, np.concatenate([Pb, Pc]), M, {"globos": globos, "gesto": g, "reposo": np.concatenate([Vb, quieta]), "R": mh[:, :3], "t": mh[:, 3], "escala": escala}


@lru_cache(maxsize=1)
def _regiones() -> tuple:
    a, u = A.cargar(), K.union()
    dom = a["bi"][np.arange(len(a["V"])), a["bw"].argmax(1)]
    grupo = np.array([_grupo(a["bones"][i]) for i in dom] + ["cabeza"] * len(u["bi"]))
    F4 = u["F4"]
    lleno = F4[:, 3] >= 0
    F = np.concatenate([F4[:, :3], F4[lleno][:, [0, 2, 3]]])
    return grupo, F, np.concatenate([a["bi"], u["bi"]]), np.concatenate([a["bw"], u["bw"]])


def armar(ficha: dict) -> Cuerpo:
    a, P, M, ex = posar(ficha)
    u = K.union()
    h = {b: a["head"][i] for b, i in a["index"].items()}
    cadera, cintura, pecho, cuello = h["upperleg01.L"][1], h["spine04"][1], h["spine01"][1], h["neck01"][1]
    grupo, F, bi, bw = _regiones()
    ojo = (ex["globos"]["L"]["centro"] + ex["globos"]["R"]["centro"]) / 2
    c = Cuerpo(a, P, F, normales_de_vertice(P, F), grupo, M, ojo, {}, u["F4"], ex["reposo"], bi, bw, {k: v + u["nb"] for k, v in K.puntos().items()}, ex["globos"], ex["gesto"],
               u["nb"], ex["R"], ex["t"])
    body = np.unique(F)
    c.y = {"piso": float(P[body, 1].min()), "tope": float(P[body, 1].max()), "cadera": float(cadera), "cintura": float(cintura), "pecho": float(pecho),
           "cuello": float(cuello), "menton": float(c.punto("menton")[1]), "rodilla": float(h["lowerleg01.L"][1]),
           "tobillo": float(h["foot.L"][1]), "hombro": float(h["upperarm01.L"][1]), "ojo": float(ojo[1])}
    return c


def cabeza_derecha(c: Cuerpo, ficha: dict) -> tuple:
    """-> (el mismo cuerpo con la cabeza sin girar y sin gesto, R, t) tales que `p0 @ R.T + t` lleva un punto de esa cabeza a la posada.

    El pelo se arma sobre la cabeza derecha (ahí valen «arriba» y «al costado») y después gira con ella."""
    f = {k: v for k, v in ficha.items() if k not in ("huesos", "raiz", "raiz_t", "au", "musculos", "mirada", "pose")}
    c0 = armar({**f, "expresion": "neutra", "mirada_alta": 0.0})
    R1 = c.R @ c0.R.T
    return c0, R1, c.t - R1 @ c0.t


def centro_del_ojo(c: Cuerpo, lado: str) -> tuple:
    return c.globos[lado]["centro"], c.globos[lado]["radio"]


__all__ = ["CUERPOS", "Cuerpo", "EXPRESIONES", "POSES", "armar", "cabeza_derecha", "centro_del_ojo", "posar", "reposo"]
