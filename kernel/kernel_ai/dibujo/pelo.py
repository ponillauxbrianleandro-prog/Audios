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
    """-> [{"puntos" (n,3), "ancho" (n,), "tono" 0..1, "adentro": del volumen o suelto}]"""
    pelo = f["pelo"]
    r = np.random.default_rng(f["semilla"] + 21)
    cuero = _cuero_cabelludo(c)
    body = np.unique(c.F)
    arbol = cKDTree(c.V[body])
    N = c.N[body]
    # raíces bien repartidas (se elige siempre la más lejana de las ya elegidas)
    P = c.V[cuero]
    elegidas = [int(np.argmax(P[:, 1]))]
    d = ((P - P[elegidas[0]]) ** 2).sum(1)
    for _ in range(min(pelo["mechones"], len(P)) - 1):
        i = int(np.argmax(d * r.uniform(0.75, 1.0, len(P))))
        elegidas.append(i)
        d = np.minimum(d, ((P - P[i]) ** 2).sum(1))
    final = {"corto": c.y["menton"] + 0.2, "hombros": c.y["cuello"] - 0.25, "largo": c.y["pecho"] - 0.6}[pelo["largo"]]
    raya = 0.32                                     # la raya, corrida hacia un lado
    ojo = c.ojo
    revuelto = float(pelo.get("despeinado", 0.0))
    onda_base = pelo["onda"] * (1 - 0.6 * revuelto)
    out = []
    suelto = 0
    for n, i in enumerate(elegidas * 2):
        fino = n >= len(elegidas)                   # segunda pasada: pelos sueltos que se ven en el contorno
        if fino:
            if r.random() > 0.25 + 0.5 * revuelto:
                continue
            suelto += 1
        normal_raiz = c.N[cuero[i]]
        raiz = P[i] + normal_raiz * 0.05
        lado = 1.0 if raiz[0] > raya + r.normal(0, 0.08) else -1.0          # raya despareja, no un corte a regla
        x, y, z = raiz - ojo
        flequillo = z > -0.2
        mechon_cara = flequillo and not fino and r.random() < 0.22 - 0.14 * revuelto and raiz[0] < raya     # unos mechones cruzan la frente
        tope = final + r.uniform(-0.3, 0.25) + (0.35 if flequillo else 0.0) + revuelto * r.uniform(-0.45, 0.6)   # puntas desparejas
        paso = 0.16
        pts = [raiz]
        direc = np.array([lado * (1.2 if mechon_cara else 0.9 if flequillo else 0.35) * (1 - 0.5 * revuelto), -0.45 - 0.45 * revuelto * flequillo, (-0.55 if flequillo else -0.25)])
        direc -= normal_raiz * (direc @ normal_raiz)
        direc /= np.linalg.norm(direc) + 1e-9
        fase, frec = r.uniform(0, 6.28), r.uniform(3.8, 5.4)                  # una onda cada 12–16 cm
        recorrido = 0.0
        capa = (0.07 + 0.22 * r.random() ** 1.5) * pelo["volumen"] + (0.12 if fino else 0.0)
        for _ in range(90):
            suelto_ya = np.clip((ojo[1] + 0.2 - pts[-1][1]) / 1.4, 0, 1)            # debajo de la sien cae libre
            direc = direc * 0.75 + np.array([lado * (0.02 + 0.025 * revuelto * (recorrido > 1.2)), -0.34, -0.02]) + r.standard_normal(3) * ((0.05 if fino else 0.012) + 0.015 * revuelto)
            direc /= np.linalg.norm(direc)
            p = pts[-1] + direc * paso
            holgura = capa * min(1.0, 0.25 + recorrido / 1.2) + 0.22 * np.clip((c.y["cuello"] + 0.4 - p[1]) / 0.6, 0, 1)
            dist, j = arbol.query(p)
            sep = float((p - c.V[body[j]]) @ N[j])
            if dist < 1.6 and (sep < holgura or (suelto_ya == 0 and sep < holgura + 0.45)):   # sobre el cráneo va pegado
                p = p + N[j] * (holgura - sep)
            ry = p[1] - ojo[1]
            if p[2] > ojo[2] - 0.55 and ry < (0.36 if mechon_cara else 0.55):  # deja libre la cara
                medio = 0.62 + 0.14 * np.clip(-ry / 1.2, 0, 1) + (0.1 if not fino else 0.0)
                if abs(p[0]) < medio:
                    p[0] = lado * (medio + r.uniform(0, 0.10))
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
        lado_v = np.cross(np.gradient(pts, axis=0), np.array([0.0, 0.0, 1.0]))
        lado_v /= np.maximum(np.linalg.norm(lado_v, axis=1, keepdims=True), 1e-9)
        largo = s * recorrido
        onda = onda_base * 0.27 * np.clip((s - 0.12) * 1.8, 0, 1) * np.sin(frec * largo + fase)
        pts = pts + lado_v * onda[:, None]
        hondo = np.cross(np.gradient(pts, axis=0), lado_v)                   # la onda es un bucle, no un zigzag en un plano
        hondo /= np.maximum(np.linalg.norm(hondo, axis=1, keepdims=True), 1e-9)
        pts = pts + hondo * (onda * 0.5 * np.cos(frec * largo + fase))[:, None]
        pts[-4:, 1] += np.linspace(0, 0.12, 4) * r.uniform(-0.4, 1.0)      # las puntas se levantan
        w = 0.30 if not fino else 0.03
        ancho = w * r.uniform(0.7, 1.25) * np.clip(1.0 - s ** 2.2, 0.06, 1) * np.clip(0.55 + 3 * s, 0, 1)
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
