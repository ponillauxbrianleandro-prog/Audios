def ed(p,a,b,n=1):
    s=open(p).read(); assert s.count(a)==n,(a,s.count(a)); open(p,'w').write(s.replace(a,b))
p='kernel_ai/pro3d/anatomia.py'
ed(p,'sigma_px: float = 4.0, iteraciones: int = 120) -> dict:','sigma_px: float = 4.0, iteraciones: int = 120, erguido: float = 0.3) -> dict:')
ed(p,'''        P = np.array([mundo(a, M, refs[n]) for n in names])
        return np.concatenate([((proyectar(P, cam) - obs) * w / sigma_px).ravel(), (x - base) / sd])''','''        P = np.array([mundo(a, M, refs[n]) for n in names])
        # una sola vista no dice la profundidad: sin otra pista, el tronco queda a plomo (cuello y cabeza sobre la pelvis, no volcados hacia la cámara)
        pelvis = (punta(a, M, "upperleg01.L") + punta(a, M, "upperleg01.R")) / 2.0
        plomo = np.array([punta(a, M, "neck01")[2] - pelvis[2], punta(a, M, "spine03")[2] - pelvis[2]]) / erguido
        return np.concatenate([((proyectar(P, cam) - obs) * w / sigma_px).ravel(), (x - base) / sd, plomo])''')
p='kernel_ai/pro3d/escena_blender.py'
ed(p,'''def es_pelo(p):''','''_cab = R[np.unique(body[(parte[body] == 3).all(1)])]
_cab = _cab[_cab[:, 1] > ojo[1] - 0.7] - centro_c
_rad = np.linalg.norm(_cab, axis=1)
_dir = _cab / _rad[:, None]


def fuera(p, sep):
    """El punto, empujado hasta quedar `sep` por fuera del cráneo (un mechón no puede pasar por dentro de la cabeza)."""
    d = np.asarray(p, float) - centro_c
    r = np.linalg.norm(d)
    u = d / r
    cerca = (_dir @ u) > 0.985
    piel_r = _rad[cerca].max() if cerca.any() else _rad[np.argmax(_dir @ u)]
    return centro_c + u * max(r, piel_r + sep)


def es_pelo(p):''')
ed(p,'''    pts = [H((1 - t) ** 2 * a0 + 2 * (1 - t) * t * a1 + t * t * a2) for t in np.linspace(0, 1, 14)]
    curva("fl", pts,''','''    pts = [H(fuera((1 - t) ** 2 * a0 + 2 * (1 - t) * t * a1 + t * t * a2, 0.09 + 0.07 * s)) for t in np.linspace(0, 1, 14)]
    curva("fl", pts,''')
ed(p,'''    pts = [H((1 - t) ** 2 * a0 + 2 * (1 - t) * t * a1 + t * t * a2) for t in np.linspace(0, 1, 14)]
    curva("fl2", pts,''','''    pts = [H(fuera((1 - t) ** 2 * a0 + 2 * (1 - t) * t * a1 + t * t * a2, 0.09 + 0.06 * s)) for t in np.linspace(0, 1, 14)]
    curva("fl2", pts,''')
ed(p,'''    n = 10
    a, b, c, d = [np.array(p, float) for p in poligono_px]
    grid = []
    zdef = None
    for j in range(n + 1):
        for i in range(n + 1):
            p = (a * (1 - i / n) + b * (i / n)) * (1 - j / n) + (d * (1 - i / n) + c * (i / n)) * (j / n)
            q = sobre(sobre_obj, p[0], p[1], sep)
            if q:
                zdef = q[2]
            grid.append(q or atras(p[0], p[1], zdef if zdef is not None else float(D["pecho_z"])))''','''    n = 10
    a, b, c, d = [np.array(p, float) for p in poligono_px]
    px, hits = [], []
    for j in range(n + 1):
        for i in range(n + 1):
            p = (a * (1 - i / n) + b * (i / n)) * (1 - j / n) + (d * (1 - i / n) + c * (i / n)) * (j / n)
            px.append(p)
            hits.append(sobre(sobre_obj, p[0], p[1], sep))
    ok = [k for k, q in enumerate(hits) if q]
    zref = float(np.median([hits[k][2] for k in ok])) if ok else float(D["pecho_z"])
    grid = []
    for k, q in enumerate(hits):
        if q is None or q[2] < zref - 0.7:                  # no tocó nada (o cayó mucho más atrás): la profundidad del vecino apoyado más cercano
            v = min((m for m in ok if hits[m][2] >= zref - 0.7), key=lambda m: float(np.sum((px[m] - px[k]) ** 2)), default=None)
            q = atras(px[k][0], px[k][1], hits[v][2] if v is not None else zref)
        grid.append(q)''')
