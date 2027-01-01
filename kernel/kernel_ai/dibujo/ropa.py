"""La ropa, el calzado y el equipo: patrones cortados sobre el cuerpo (con pliegues) y telas que caen por su peso. Cada prenda es una capa con silueta propia."""
from __future__ import annotations

import numpy as np

from ..academia.tresde.raster import normales_de_vertice
from ..pro3d import anatomia as A
from .cuerpo import Cuerpo
from .malla import Pieza, recortar


def _ruido(P: np.ndarray, seed: int, escala: float) -> np.ndarray:
    """Ondulación suave y repetible en el espacio (suma de ondas en direcciones al azar), en [-1, 1]."""
    r = np.random.default_rng(seed)
    D = r.standard_normal((7, 3))
    D /= np.linalg.norm(D, axis=1, keepdims=True)
    f = escala * r.uniform(0.6, 1.8, 7)
    return np.sin(P @ (D * f[:, None]).T + r.uniform(0, 6.28, 7)).sum(1) / 3.5


def _pliegues(c: Cuerpo, V: np.ndarray, centros: list) -> np.ndarray:
    """Arrugas apretadas donde la tela se dobla (codos, rodillas, tobillos, cintura)."""
    total = np.zeros(len(V))
    for p, radio, frec, fuerza in centros:
        d = V - p
        cerca = np.exp(-(d ** 2).sum(1) / radio ** 2)
        total += fuerza * cerca * np.sin(frec * d[:, 1] + 2.2 * np.sin(2.0 * d[:, 0] + 1.3 * d[:, 2]))
    return total


def tensa(c: Cuerpo, vueltas: int, base: np.ndarray | None = None, N: np.ndarray | None = None) -> np.ndarray:
    """El cuerpo como lo toca una tela: estirada, salta los huecos en vez de calcarlos (solo mueve hacia afuera, así nunca se mete en la piel)."""
    N = c.N if N is None else N
    V = (c.V if base is None else base).copy()
    E = np.concatenate([c.F[:, [0, 1]], c.F[:, [1, 2]], c.F[:, [2, 0]]])
    grado = np.bincount(E.ravel(), minlength=len(V))[:, None]
    for _ in range(vueltas):
        S = np.zeros_like(V)
        np.add.at(S, E[:, 0], V[E[:, 1]])
        np.add.at(S, E[:, 1], V[E[:, 0]])
        d = np.where(grado > 0, S / np.maximum(grado, 1) - V, 0)
        V = V + N * np.maximum((d * N).sum(1), 0)[:, None]
    return V


def bajo_la_ropa(c: Cuerpo, vueltas: int = 220) -> np.ndarray:
    """El cuerpo que viste la ropa de arriba: el pecho alisado del todo, así la tela no calca la anatomía."""
    V = c.V.copy()
    E = np.concatenate([c.F[:, [0, 1]], c.F[:, [1, 2]], c.F[:, [2, 0]]])
    E = np.concatenate([E, E[:, ::-1]])
    grado = np.maximum(np.bincount(E[:, 0], minlength=len(V)), 1)[:, None]
    y = c.V[:, 1]
    peso = np.clip(1 - np.abs(y - (c.y["pecho"] - 0.2)) / 2.0, 0, 1) * (c.grupo == "torso") * np.clip(c.V[:, 2] * 2, 0, 1)
    peso = np.clip(peso * 2, 0, 1)[:, None]
    for _ in range(vueltas):
        S = np.zeros_like(V)
        np.add.at(S, E[:, 0], V[E[:, 1]])
        V = V + (S / grado - V) * peso
    return V + c.N * 0.06 * peso


def horma(c: Cuerpo, lado: str, holgura: float = 0.15, n_z: int = 30, n_t: int = 40) -> tuple:
    """El pie como lo envuelve un calzado: secciones a lo largo del pie, cada una estirada sobre lo que tiene adentro (ni dedos ni huecos), con la planta plana."""
    P = c.V[np.unique(c.F[(c.grupo[c.F] == "pie." + lado).any(1)])]
    P = P[P[:, 1] < c.y["tobillo"] + 0.35]
    z0, z1 = float(P[:, 2].min()), float(P[:, 2].max())
    zs = np.linspace(z0, z1, n_z)
    t = np.linspace(0, 2 * np.pi, n_t, endpoint=False)
    D = np.stack([np.cos(t), np.sin(t)], 1)
    centros, radios = [], []
    for z in zs:
        q = P[np.abs(P[:, 2] - z) < 0.22][:, :2]
        o = (q.min(0) + q.max(0)) / 2
        centros.append(o)
        radios.append(np.maximum(((q - o) @ D.T).max(0), 0.06))          # función soporte: el contorno convexo
    centros, radios = np.array(centros), np.array(radios)
    for _ in range(3):
        for M in (centros, radios):
            M[1:-1] = (M[:-2] + 2 * M[1:-1] + M[2:]) / 4
    radios = radios + holgura
    # talón y puntera redondeados: dos tapas que se cierran
    u = np.linspace(0.9, 0.25, 5)[:, None]
    ancho = np.sqrt(1 - (1 - u) ** 2)
    zs = np.concatenate([z0 - holgura * np.sqrt(1 - u[::-1, 0] ** 2), zs, z1 + holgura * 1.5 * np.sqrt(1 - u[:, 0] ** 2)])
    centros = np.concatenate([np.repeat(centros[:1], 5, 0), centros, np.repeat(centros[-1:], 5, 0)])
    radios = np.concatenate([radios[0] * ancho[::-1], radios, radios[-1] * ancho])
    anillos = centros[:, None, :] + radios[..., None] * D[None]
    anillos[..., 1] = np.maximum(anillos[..., 1], c.y["piso"] - 0.1)
    V = np.concatenate([anillos, np.repeat(zs[:, None], n_t, 1)[..., None]], 2).reshape(-1, 3)
    F = []
    for j in range(len(zs) - 1):
        for i in range(n_t):
            a, b = j * n_t + i, j * n_t + (i + 1) % n_t
            F += [[a, b, a + n_t], [b, b + n_t, a + n_t]]
    for base, giro in ((0, -1), ((len(zs) - 1) * n_t, 1)):
        F += [[base, base + i, base + i + 1][::giro] for i in range(1, n_t - 1)]
    return V, np.asarray(F)


def _prenda(c: Cuerpo, s: np.ndarray, holgura, *, seed: int, pliegues: list = (), arruga: float = 0.04, tension: int = 8, base: np.ndarray | None = None) -> tuple:
    N = c.N if base is None else normales_de_vertice(base, c.F)          # normales lisas: las de la piel dibujan aros al inflarse
    body = tensa(c, tension, base, N) + N * (np.asarray(holgura) + arruga * _ruido(c.V, seed, 3.2) + _pliegues(c, c.V, list(pliegues)))[:, None]
    return recortar(body, c.F, s)


def _es(c: Cuerpo, *grupos) -> np.ndarray:
    return np.isin(c.grupo, grupos)


def _j(c: Cuerpo, hueso: str) -> np.ndarray:
    return A.punta(c.a, c.M, hueso)


def _donde(mascara: np.ndarray, s: np.ndarray) -> np.ndarray:
    return np.where(mascara, s, -1.0 - np.abs(s) * 0)


def pantalon(c: Cuerpo, f: dict) -> Pieza:
    y = c.V[:, 1]
    s = _donde(_es(c, "pierna.L", "pierna.R", "torso", "pie.L", "pie.R"), np.minimum(c.y["cintura"] + 0.1 - y, y - (c.y["tobillo"] + 1.6)))
    bota = c.y["tobillo"] + 1.6
    holg = 0.11 + 0.06 * np.clip((c.y["rodilla"] - y) / 3.0, 0, 1) - 0.05 * np.exp(-((y - bota) / 0.6) ** 2)
    pl = [(_j(c, f"lowerleg01.{x}"), 1.1, 6.5, 0.035) for x in "LR"] + [(_j(c, f"foot.{x}") + (0, 2.0, 0), 1.0, 8.0, 0.03) for x in "LR"] + \
         [((0, c.y["cadera"] - 0.6, 0.6), 1.2, 5.0, 0.05)]
    V, F = _prenda(c, s, holg, seed=f["semilla"] + 1, pliegues=pl)
    return Pieza("pantalón", V, F, f["ropa"]["pantalon"], "sarga")


def botas(c: Cuerpo, f: dict) -> list:
    y = c.V[:, 1]
    alto = c.y["tobillo"] + 2.0
    out = []
    for x in "LR":
        g = _es(c, "pierna." + x, "pie." + x)
        holg = 0.20 + 0.10 * np.exp(-((y - alto) / 0.25) ** 2)
        base = c.V + c.N * (holg + 0.03 * _ruido(c.V, f["semilla"] + 2, 4.0) + _pliegues(c, c.V, [(_j(c, "foot." + x) + (0, 0.5, 0.4), 0.7, 11.0, 0.05)]))[:, None]
        cana, fc = recortar(base, c.F, _donde(g, np.minimum(alto - y, y - (c.y["tobillo"] - 0.05))))
        pie, fp = horma(c, x)
        nombre = "bota " + ("izquierda" if x == "L" else "derecha")
        out.append(Pieza(nombre, np.concatenate([cana, pie]), np.concatenate([fc, fp + len(cana)]), f["ropa"]["botas"], "cuero", {"adelante": 0.01, "suela": c.y["piso"] + 0.14}))
    return out


def remera(c: Cuerpo, f: dict) -> Pieza:
    x, y, z = c.V.T
    escote = c.y["cuello"] - 0.25 - 0.55 * np.exp(-(x / 0.55) ** 2) * (z > 0)
    s = _donde(_es(c, "torso", "brazo.L", "brazo.R"), np.minimum(escote - y, y - (c.y["cintura"] - 0.35)))
    hombro = np.abs(_j(c, "upperarm01.L")[0])
    s = np.minimum(s, hombro + 0.75 - np.abs(x))
    V, F = _prenda(c, s, 0.09, seed=f["semilla"] + 3, pliegues=[((0, c.y["cintura"] + 0.3, 0.8), 1.2, 7.0, 0.05)], arruga=0.03, base=bajo_la_ropa(c))
    return Pieza("remera", V, F, f["ropa"]["remera"], "punto")


def _eje_del_brazo(c: Cuerpo, x: str) -> tuple:
    return _j(c, "upperarm01." + x), _j(c, "lowerarm01." + x), _j(c, "wrist." + x)


def abertura_campera(c: Cuerpo, y):
    """Media abertura delantera de la campera a la altura `y`."""
    return 0.30 + 0.55 * np.clip((y - c.y["pecho"]) / (c.y["cuello"] - c.y["pecho"]), 0, 1) ** 2 + 0.14 * np.clip((c.y["cintura"] - y) / 2, 0, 1)


def campera(c: Cuerpo, f: dict) -> list:
    """Cuerpo y mangas abiertos al frente; el faldón cae por su peso desde la cadera."""
    x, y, z = c.V.T
    abertura = abertura_campera(c, y)
    frente = np.where(z > 0.2, np.abs(x) - abertura, 1.0)
    out = []
    brazos = _es(c, "brazo.L", "brazo.R")
    holg = 0.30 + 0.06 * brazos * np.clip((c.y["hombro"] - y) / 4.0, 0, 1)
    pl = [(_j(c, f"lowerarm01.{s}"), 0.9, 8.5, 0.09) for s in "LR"] + [(_j(c, f"wrist.{s}") + (0, 0.7, 0), 0.6, 10.0, 0.07) for s in "LR"] + \
         [((0, c.y["cintura"], 0.7), 1.3, 5.5, 0.07), ((0, c.y["cintura"], -0.6), 1.3, 5.0, 0.06)]
    manga_fin = np.ones(len(y))
    for lado in "LR":
        hombro, codo, muneca = _eje_del_brazo(c, lado)
        d = (muneca - codo) / np.linalg.norm(muneca - codo)
        t = (c.V - muneca) @ d
        manga_fin = np.where(c.grupo == "brazo." + lado, -t - 0.15, manga_fin)
    s = _donde(_es(c, "torso", "brazo.L", "brazo.R"), np.minimum.reduce([frente, c.y["cuello"] + 0.05 - y, y - (c.y["cadera"] + 0.35), manga_fin]))
    V, F = _prenda(c, s, holg, seed=f["semilla"] + 4, pliegues=pl, arruga=0.05, tension=45, base=bajo_la_ropa(c))
    out.append(Pieza("campera", V, F, f["ropa"]["campera"], "lona", {"adelante": 0.02}))
    out.append(_faldon(c, f, {"cadera": 0.6, "muslo": 2.3, "rodilla": 4.0}[f["ropa"]["largo_campera"]]))
    out.append(_cuello(c, f))
    return out


def _faldon(c: Cuerpo, f: dict, largo: float) -> Pieza:
    """Anillos alrededor de la cadera; cada uno no puede ser más angosto que el de arriba (la tela cuelga) y gana vuelo y pliegues al bajar."""
    arriba, abajo = c.y["cadera"] + 0.75, c.y["cadera"] - largo
    n_y, n_t = 26, 96
    body = np.unique(c.F[np.isin(c.grupo[c.F], ["torso", "pierna.L", "pierna.R"]).all(1)])
    P = c.V[body]
    centro_z = float(P[np.abs(P[:, 1] - c.y["cadera"]) < 0.4, 2].mean())
    hueco = 0.085                                  # media abertura delantera (en vueltas)
    t = np.linspace(hueco, 1 - hueco, n_t) * 2 * np.pi
    D = np.stack([np.sin(t), np.cos(t)], 1)
    R = np.zeros(n_t)
    V = []
    r = np.random.default_rng(f["semilla"] + 9)
    fase = r.uniform(0, 6.28, 3)
    for j, y in enumerate(np.linspace(arriba, abajo, n_y)):
        corte = P[np.abs(P[:, 1] - y) < 0.3]
        if len(corte):
            R = np.maximum(R, ((corte[:, [0, 2]] - (0, centro_z)) @ D.T).max(0))
        u = j / (n_y - 1)
        onda = u ** 1.4 * (0.15 * np.sin(9 * t + fase[0]) + 0.08 * np.sin(17 * t + fase[1]))
        radio = R + 0.34 + 0.18 * u + 0.6 * onda
        caida = -u ** 3 * (0.22 * np.sin(5 * t + fase[2]) + 0.15 * np.abs(np.cos(t / 2)))
        V.append(np.stack([radio * D[:, 0], y + caida, centro_z + radio * D[:, 1]], 1))
    V = np.concatenate(V)
    F = []
    for j in range(n_y - 1):
        for i in range(n_t - 1):
            a, b = j * n_t + i, j * n_t + i + 1
            F += [[a, a + n_t, b], [b, a + n_t, b + n_t]]
    return Pieza("faldón", V, np.asarray(F), f["ropa"]["campera"], "lona", {"adelante": 0.03})


def _cuello(c: Cuerpo, f: dict) -> Pieza:
    """El cuello de la campera: una solapa que nace en la nuca y se abre hacia el pecho."""
    base = _j(c, "neck01")
    n = 60
    t = np.linspace(0.11, 0.89, n) * 2 * np.pi
    abre = np.abs(np.cos(t / 2))                   # 1 en las puntas de adelante, 0 en la nuca
    V = []
    for u in np.linspace(0, 1, 5):
        muesca = np.exp(-((abre - 0.62) / 0.07) ** 2)          # el corte entre cuello y solapa
        radio = 0.74 + u * (0.20 + 0.45 * abre) - 0.30 * u ** 2 * muesca + 0.07 * u * np.sin(7 * t)
        y = base[1] + 0.35 - 0.50 * u - (0.20 + 1.25 * u) * abre ** 2 + 0.05 * np.sin(5 * t) + 0.22 * u * muesca + 0.09 * u * np.cos(11 * t)
        V.append(np.stack([radio * np.sin(t), y, base[2] + 0.05 + radio * 0.95 * np.cos(t) + 0.15 * u * abre], 1))
    V = np.concatenate(V)
    F = []
    for j in range(4):
        for i in range(n - 1):
            a, b = j * n + i, j * n + i + 1
            F += [[a, a + n, b], [b, a + n, b + n]]
    return Pieza("cuello", V, np.asarray(F), f["ropa"]["campera"], "lona", {"adelante": 0.45})


def _banda(c: Cuerpo, centro: np.ndarray, normal: np.ndarray, ancho: float, holgura: float, sobre: list, solo) -> tuple:
    """Una correa: la franja de las piezas `sobre` que corta un plano, levantada un poco."""
    normal = normal / np.linalg.norm(normal)
    Vs, Fs, n = [], [], 0
    for p in sobre:
        d = (p.V - centro) @ normal
        V, F = recortar(p.V, p.F, ancho / 2 - np.abs(d))
        if len(F) and solo is not None:
            V, F = recortar(V, F, solo(V))
        if len(F):
            Vs.append(V)
            Fs.append(F + n)
            n += len(V)
    V, F = np.concatenate(Vs), np.concatenate(Fs)
    radial = V - np.stack([np.zeros(len(V)), V[:, 1], np.full(len(V), -0.1)], 1)
    radial /= np.maximum(np.linalg.norm(radial, axis=1, keepdims=True), 1e-9)
    return V + radial * holgura, F


def _aro(y0: float, ancho: float, holgura: float, sobre: list, medio: float, torso: np.ndarray) -> tuple:
    """Un cinturón de una sola pieza: en cada ángulo va por fuera de la prenda más salida, así no se cruza con las capas de abajo."""
    todo = np.concatenate([p.V for p in sobre])
    todo = todo[np.abs(todo[:, 0]) < medio]
    z0 = -0.1
    n, filas = 96, 5
    ang = np.linspace(-np.pi, np.pi, n, endpoint=False)
    # el cuero usado cuelga un poco y se ondula por delante
    x_ref = 1.1 * np.sin(ang)
    frente = np.cos(ang) > 0
    alto = y0 - 0.26 * np.exp(-((x_ref - 0.55) / 0.9) ** 2) * frente + 0.04 * np.sin(2.6 * x_ref) * frente
    a = np.arctan2(todo[:, 0], todo[:, 2] - z0)
    r = np.hypot(todo[:, 0], todo[:, 2] - z0)
    radio = np.zeros(n)
    for k in range(n):
        cerca = (np.abs(np.angle(np.exp(1j * (a - ang[k])))) < 0.09) & (np.abs(todo[:, 1] - alto[k]) < ancho * 0.75)
        radio[k] = r[cerca].max() if cerca.any() else 0.0
    hay = radio > 0
    radio = np.interp(ang, ang[hay], radio[hay], period=2 * np.pi)
    # el torso manda: lo que sobresalga mucho de él son mangas, no cintura
    ta, tr = np.arctan2(torso[:, 0], torso[:, 2] - z0), np.hypot(torso[:, 0], torso[:, 2] - z0)
    cuerpo = np.array([tr[np.abs(np.angle(np.exp(1j * (ta - u)))) < 0.2].max(initial=0.0) for u in ang])
    cuerpo = np.interp(ang, ang[cuerpo > 0], cuerpo[cuerpo > 0], period=2 * np.pi)
    radio = np.clip(radio, cuerpo + 0.08, cuerpo + 0.32)
    liso = radio.copy()
    for _ in range(6):                                   # tensado: cubre los huecos sin hundirse en ningún lado
        liso = np.maximum(radio, (np.roll(liso, 1) + 2 * liso + np.roll(liso, -1)) / 4)
    V = []
    for i, u in enumerate(np.linspace(-0.5, 0.5, filas)):
        borde = holgura - 0.045 * (abs(u) * 2) ** 4        # canto redondeado
        V.append(np.stack([(liso + borde) * np.sin(ang), alto + u * ancho, z0 + (liso + borde) * np.cos(ang)], 1))
    V = np.concatenate(V)
    F = []
    for i in range(filas - 1):
        for k in range(n):
            p, q = i * n + k, i * n + (k + 1) % n
            F += [[p, q, p + n], [q, q + n, p + n]]
    return V, np.asarray(F)


def equipo(c: Cuerpo, f: dict, puestas: dict) -> list:
    """Cinturón, pañuelo anudado, correa en bandolera y morral."""
    ropa = f["ropa"]
    out = []
    # hasta donde llega el torso a la altura de la cintura: sin esto el cinturón también corta las mangas y queda pegado a las muñecas
    talle = c.V[(c.grupo == "torso") & (np.abs(c.V[:, 1] - c.y["cintura"]) < 0.6)]
    medio = min(2.2, float(np.abs(talle[:, 0]).max()) + 0.35)
    V, F = _aro(c.y["cintura"] - 0.15, 0.42, 0.09, [puestas["campera"], puestas["faldón"], puestas["remera"], puestas["pantalón"]], medio, talle)
    hv, hf = _hebilla(V)
    out.append(Pieza("cinturón", np.concatenate([V, hv]), np.concatenate([F, hf + len(V)]), ropa["cinturon"], "cuero", {"adelante": 0.05, "metal_desde": len(F)}))
    hombro = _j(c, "upperarm01.R")
    bajo = np.array([2.0, c.y["cadera"] + 0.6, 0.0])
    alto = np.array([hombro[0] * 0.55, c.y["cuello"] - 0.3, 0.0])
    eje = bajo - alto
    normal = np.array([-eje[1], eje[0], 0.0])
    V, F = _banda(c, (alto + bajo) / 2, normal, 0.34, 0.09, [puestas["remera"], puestas["campera"], puestas["pantalón"]],
                  lambda V: np.minimum.reduce([V[:, 1] - bajo[1], alto[1] + 0.4 - V[:, 1], 1.9 - np.abs(V[:, 0])]))
    out.append(Pieza("correa", V, F, ropa["bolso"], "cuero", {"adelante": 0.1}))
    out += _morral(f, np.array([2.0, c.y["cadera"] + 0.1, 0.15]))
    out.append(_panuelo(c, f))
    return out


def _hebilla(correa: np.ndarray) -> tuple:
    """Marco de hebilla forjada (con su hueco y la lengüeta que sobra), apoyado sobre el frente de la correa."""
    cerca = correa[(np.abs(correa[:, 0] - 0.15) < 0.25) & (correa[:, 2] > 0)]
    y, z = float(cerca[:, 1].mean()), float(cerca[:, 2].max()) + 0.04
    fuera = [(-0.20, 0.30), (0.06, 0.34), (0.34, 0.27), (0.38, 0.0), (0.33, -0.29), (0.05, -0.32), (-0.22, -0.28), (-0.25, 0.02)]
    V = [(0.15 + dx, y + dy, z) for dx, dy in fuera] + [(0.15 + dx * 0.52, y + dy * 0.52, z) for dx, dy in fuera]
    F = []
    for i in range(8):
        j = (i + 1) % 8
        F += [[i, i + 8, j], [j, i + 8, j + 8]]
    n = len(V)
    V += [(0.34, y + 0.11, z + 0.01), (0.86, y + 0.02, z - 0.06), (0.95, y - 0.34, z - 0.08), (0.74, y - 0.40, z - 0.08), (0.66, y - 0.12, z - 0.04), (0.36, y - 0.09, z + 0.01)]
    F += [[n, n + 1, n + 4], [n, n + 4, n + 5], [n + 1, n + 2, n + 4], [n + 2, n + 3, n + 4]]
    return np.asarray(V), np.asarray(F)


def _morral(f: dict, p: np.ndarray) -> list:
    """Bolso blando colgado: perfiles que se ensanchan hacia abajo por el peso, con tapa."""
    n = 48
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    r = np.random.default_rng(f["semilla"] + 11)
    fase = r.uniform(0, 6.28, 2)

    def cascara(niveles, ancho, fondo, adelante):
        V = []
        for u, (y, ka) in enumerate(niveles):
            ct, st = np.cos(t), np.sin(t)
            q = lambda v: np.sign(v) * np.abs(v) ** 0.55      # noqa: E731  contorno blando, ni redondo ni cuadrado
            bulto = 1 + 0.06 * np.sin(3 * t + fase[0] + u) + 0.04 * np.sin(7 * t + fase[1])
            V.append(np.stack([p[0] + adelante + ancho * ka * q(st) * bulto, p[1] + y + 0.05 * np.sin(2 * t + fase[1]), p[2] + fondo * ka * q(ct) * bulto], 1))
        V = np.concatenate(V)
        F = []
        for j in range(len(niveles) - 1):
            for i in range(n):
                a, b = j * n + i, j * n + (i + 1) % n
                F += [[a, a + n, b], [b, a + n, b + n]]
        base = (len(niveles) - 1) * n
        F += [[base, base + i, base + i + 1] for i in range(1, n - 1)]
        return V, np.asarray(F)

    V, F = cascara([(0.55, 0.62), (0.42, 0.86), (0.0, 0.98), (-0.5, 1.08), (-0.82, 0.98), (-0.95, 0.72)], 0.52, 0.82, 0.12)
    bolso = Pieza("morral", V, F, f["ropa"]["bolso"], "cuero", {"adelante": 0.5})
    V, F = cascara([(0.62, 0.60), (0.48, 0.92), (0.12, 1.06), (-0.14, 0.92)], 0.60, 0.88, 0.14)
    V, F = recortar(V, F, V[:, 1] - (p[1] - 0.12 - 0.22 * np.cos((V[:, 2] - p[2]) * 2.0)))
    return [bolso, Pieza("tapa del morral", V, F, f["ropa"]["bolso"], "cuero", {"adelante": 0.56})]


def _panuelo(c: Cuerpo, f: dict) -> Pieza:
    base = _j(c, "neck01")
    n = 56
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    V = []
    for u in np.linspace(0, 1, 19):
        pico = np.clip(np.cos(t), 0, 1) ** 6       # la punta que cuelga adelante
        radio = 0.60 + 0.24 * np.sin(u * np.pi) + 0.20 * u + 0.05 * np.sin(5 * t + 6 * u) + 0.05 * np.sin(23 * u + 3 * t)
        y = base[1] + 0.40 - 0.62 * u - 0.85 * u ** 1.5 * pico + 0.07 * np.sin(3 * t + 4 * u) + 0.055 * np.sin(17 * u + 2 * np.sin(2 * t))
        V.append(np.stack([radio * np.sin(t) * (1 - 0.3 * u * pico), y, base[2] + 0.12 + radio * np.cos(t) + 0.25 * u * pico], 1))
    V = np.concatenate(V)
    F = []
    for j in range(18):
        for i in range(n):                                     # la vuelta cierra: sin costura al frente
            a, b = j * n + i, j * n + (i + 1) % n
            F += [[a, a + n, b], [b, a + n, b + n]]
    return Pieza("pañuelo", V, np.asarray(F), f["ropa"]["panuelo"], "sarga", {"adelante": 0.5})


def linea_del_escote(c: Cuerpo) -> np.ndarray:
    """A qué altura corta el escote en cada vértice."""
    x, z = c.V[:, 0], c.V[:, 2]
    return c.y["cuello"] - 0.02 - 0.72 * np.clip(1 - (x / 1.0) ** 2, 0, 1) * (z > -0.1)


def remera_escotada(c: Cuerpo, f: dict) -> Pieza:
    """La remera de punto sola: cuello redondo y amplio, que deja ver el cuello y el nacimiento de las clavículas."""
    x, y, z = c.V.T
    escote = linea_del_escote(c)
    s = _donde(_es(c, "torso", "brazo.L", "brazo.R"), np.minimum(escote - y, y - (c.y["cintura"] - 0.35)))
    hombro = np.abs(_j(c, "upperarm01.L")[0])
    s = np.minimum(s, hombro + 1.6 - np.abs(x))
    V, F = _prenda(c, s, 0.11, seed=f["semilla"] + 3, pliegues=[((0, c.y["pecho"] - 0.4, 0.9), 1.1, 6.0, 0.05), ((0.9, c.y["cuello"] - 1.3, 0.6), 0.8, 9.0, 0.035),
                                                                ((-0.9, c.y["cuello"] - 1.5, 0.6), 0.8, 8.0, 0.035), ((0, c.y["cintura"] + 0.3, 0.8), 1.2, 7.0, 0.05)],
                   arruga=0.045, tension=25, base=bajo_la_ropa(c))
    return Pieza("remera", V, F, f["ropa"]["remera"], "punto")


def faja(c: Cuerpo, f: dict, remera: Pieza) -> Pieza:
    """Un paño cruzado desde el hombro, apoyado sobre la remera (una capa más, con su propio grosor y sus manchas)."""
    alto = np.array([1.05, c.y["cuello"] - 0.05, 0.0])
    bajo = np.array([-0.40, c.y["cuello"] - 1.40, 0.0])
    eje = bajo - alto
    V, F = _banda(c, (alto + bajo) / 2, np.array([-eje[1], eje[0], 0.0]), 0.72, 0.07, [remera], lambda V: np.minimum(V[:, 2] + 0.05, 1.9 - np.abs(V[:, 0])))
    V[:, 2] += 0.035 * np.sin(6.0 * (V[:, 1] + 0.7 * V[:, 0])) + 0.025 * _ruido(V, f["semilla"] + 12, 4.0)
    return Pieza("faja", V, F, f["ropa"].get("faja_color", "#b7a895"), "punto", {"adelante": 0.2})


def vestir(c: Cuerpo, f: dict) -> list:
    if f["ropa"].get("conjunto") == "remera":                  # sin abrigo ni equipo
        r = remera_escotada(c, f)
        piezas = [pantalon(c, f), r] + botas(c, f)
        return piezas + ([faja(c, f, r)] if f["ropa"].get("faja") else [])
    base = [pantalon(c, f), remera(c, f)] + botas(c, f) + campera(c, f)
    return base + equipo(c, f, {p.nombre: p for p in base})
