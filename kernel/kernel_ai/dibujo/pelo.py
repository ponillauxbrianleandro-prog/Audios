"""El pelo, mechón por mechón: cada uno nace en el cuero cabelludo, cae por su peso, ondula y esquiva la cabeza, los hombros y la cara."""
from __future__ import annotations

import numpy as np
from scipy.spatial import cKDTree

from .cuerpo import Cuerpo


def _cuero_cabelludo(c: Cuerpo) -> np.ndarray:
    V, ojo = c.V, c.ojo
    cab = np.unique(c.F[(c.grupo[c.F] == "cabeza").all(1)])
    x, y, z = (V[cab] - ojo).T
    linea = np.where(z > -0.35, 0.74 - 0.20 * np.abs(x), np.where(z > -1.1, 0.35 + 0.75 * np.clip((z + 0.35) / 0.75, -1, 0), -0.55))
    return cab[y > linea]


def mechones(c: Cuerpo, f: dict) -> list:
    """-> [{"puntos" (n,3), "ancho" (n,), "tono" 0..1, "suelto": fuera del volumen}]

    Cada guía sale del cuero cabelludo peinada desde la raya, se va dejando caer (la gravedad pesa más cuanto más larga), rodea el cráneo y el óvalo
    de la cara sin quiebres y termina con la punta apenas abierta. Ficha: `raya` (dm al costado), `cubre` (cuánto cae el lado largo sobre la cara, 0..1),
    `oreja` (cuánto se recoge el otro lado detrás de la oreja, 0..1), `despeinado`, `onda`, `volumen`, `largo`."""
    pelo = f["pelo"]
    r = np.random.default_rng(f["semilla"] + 21)
    cuero = _cuero_cabelludo(c)
    body = np.unique(c.F)
    arbol = cKDTree(c.V[body])
    N = c.N[body]
    P = c.V[cuero]                                   # raíces bien repartidas: siempre la más lejana de las ya elegidas
    elegidas = [int(np.argmax(P[:, 1]))]
    d = ((P - P[elegidas[0]]) ** 2).sum(1)
    for _ in range(min(pelo["mechones"], len(P)) - 1):
        i = int(np.argmax(d * r.uniform(0.75, 1.0, len(P))))
        elegidas.append(i)
        d = np.minimum(d, ((P - P[i]) ** 2).sum(1))
    final = {"corto": c.y["menton"] + 0.2, "hombros": c.y["cuello"] - 0.25, "largo": c.y["pecho"] - 0.6}[pelo["largo"]]
    ojo = c.ojo
    raya = float(pelo.get("raya", 0.28))
    cubre, oreja = float(pelo.get("cubre", 0.45)), float(pelo.get("oreja", 0.5))
    revuelto = float(pelo.get("despeinado", 0.0))
    onda_base = pelo["onda"] * (1 - 0.5 * revuelto)
    out = []
    for n, i in enumerate(elegidas * 3):
        fino = n >= 2 * len(elegidas)                       # la tercera pasada son los pelos sueltos del contorno
        if fino and r.random() > 0.2 + 0.45 * revuelto:
            continue
        normal = c.N[cuero[i]]
        raiz = P[i] + normal * (0.035 + 0.02 * r.random()) + r.normal(0, 0.035, 3) * (n >= len(elegidas))
        lado = 1.0 if raiz[0] - ojo[0] > raya + r.normal(0, 0.06) else -1.0
        largo_lado = lado < 0 if raya > 0 else lado > 0       # el lado con más pelo, el que cae sobre la cara
        x, y, z = raiz - ojo
        adelante = z > -0.45
        cruza = largo_lado and adelante and r.random() < cubre
        tope = final + r.uniform(-0.28, 0.22) + revuelto * r.uniform(-0.25, 0.45) + (r.uniform(0.0, 0.5) if adelante else 0.0)      # capas
        paso = 0.13
        direc = np.array([lado * (1.0 if adelante else 0.45), -0.15 - 0.2 * r.random(), 0.28 if cruza else (-0.35 if adelante else -0.5)])
        direc += r.normal(0, 0.10 + 0.22 * revuelto, 3)
        direc -= normal * (direc @ normal)
        direc /= np.linalg.norm(direc) + 1e-9
        pts = [raiz]
        recorrido = 0.0
        capa = (0.05 + 0.20 * r.random() ** 1.6) * pelo["volumen"] + (0.12 if fino else 0.0)
        borde = (0.63 if cruza else 0.76) + r.uniform(0.0, 0.16)          # hasta dónde entra en la cara
        for _ in range(100):
            peso = min(1.0, recorrido / 1.5)
            direc = direc * 0.80 + np.array([lado * 0.018, -0.10 - 0.26 * peso, 0.0]) + r.standard_normal(3) * ((0.045 if fino else 0.010) + 0.018 * revuelto)
            direc /= np.linalg.norm(direc)
            p = pts[-1] + direc * paso
            rx, ry, rz = p - ojo
            # el óvalo de la cara (elipse, no caja): empuja hacia el costado, más cuanto más adentro está
            if rz > -0.75 and -1.6 < ry < 0.62:
                ancho_cara = borde * np.sqrt(max(0.0, 1.0 - ((ry + 0.35) / 1.25) ** 2))
                if abs(rx) < ancho_cara:
                    p[0] += (ojo[0] + lado * ancho_cara - p[0]) * 0.55
            # la oreja despejada del lado corto
            if not largo_lado and -0.75 < ry < 0.25 and -1.25 < rz < -0.35 and r.random() < oreja:
                p[2] = min(p[2], ojo[2] - 1.25)
            holgura = capa * min(1.0, 0.2 + recorrido / 1.0) + 0.06 * np.clip((c.y["cuello"] + 0.35 - p[1]) / 0.6, 0, 1)
            dist, j = arbol.query(p)
            sep = float((p - c.V[body[j]]) @ N[j])
            pegado = ry > 0.25 and sep < holgura + 0.35                  # arriba de la sien sigue el cráneo
            if dist < 1.6 and (sep < holgura or pegado):
                p = p + N[j] * (holgura - sep) * (1.0 if sep < holgura else 0.5)
            direc = p - pts[-1]
            direc /= np.linalg.norm(direc) + 1e-9
            pts.append(p)
            recorrido += paso
            if p[1] < tope:
                break
        pts = np.asarray(pts)
        if len(pts) < 4:
            continue
        s = np.linspace(0, 1, len(pts))
        tang = np.gradient(pts, axis=0)
        lado_v = np.cross(tang, np.array([0.0, 0.0, 1.0]))
        lado_v /= np.maximum(np.linalg.norm(lado_v, axis=1, keepdims=True), 1e-9)
        fase, frec = r.uniform(0, 6.28), r.uniform(3.2, 5.0)
        onda = onda_base * 0.13 * np.clip((s - 0.2) * 1.6, 0, 1) * np.sin(frec * s * recorrido + fase)
        hondo = np.cross(tang, lado_v)
        hondo /= np.maximum(np.linalg.norm(hondo, axis=1, keepdims=True), 1e-9)
        pts = pts + lado_v * onda[:, None] + hondo * (onda * 0.6 * np.cos(frec * s * recorrido + fase))[:, None]
        abre = np.clip((s - 0.75) / 0.25, 0, 1) ** 2 * r.uniform(-0.08, 0.13)      # la punta se abre hacia afuera
        pts = pts + np.array([lado, 0.45, 0.0]) * abre[:, None]
        w = 0.17 if not fino else 0.02
        ancho = w * r.uniform(0.6, 1.3) * np.clip(1.0 - s ** 2.4, 0.05, 1) * np.clip(0.5 + 3 * s, 0, 1)
        out.append({"puntos": pts, "ancho": ancho, "tono": float(r.random()), "suelto": fino})
    return out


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


def casquete(c: Cuerpo) -> tuple:
    """El pelo pegado al cráneo, debajo de los mechones: que entre ellos no asome piel."""
    dentro = np.zeros(len(c.V), bool)
    dentro[_cuero_cabelludo(c)] = True
    F = c.F[dentro[c.F].all(1)]
    usados, F = np.unique(F, return_inverse=True)
    F = F.reshape(-1, 3)
    V = c.V[usados] + c.N[usados] * 0.06
    # el borde sigue los triángulos de la malla y queda dentado: se suaviza a lo largo del contorno
    lados = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), axis=1)
    unicos, veces = np.unique(lados, axis=0, return_counts=True)
    borde = unicos[veces == 1]
    for _ in range(12):
        suma, n = np.zeros_like(V), np.zeros(len(V))
        for a, b in ((borde[:, 0], borde[:, 1]), (borde[:, 1], borde[:, 0])):
            np.add.at(suma, a, V[b])
            np.add.at(n, a, 1)
        V = np.where((n > 0)[:, None], 0.5 * V + 0.5 * suma / np.maximum(n, 1)[:, None], V)
    return V, F
