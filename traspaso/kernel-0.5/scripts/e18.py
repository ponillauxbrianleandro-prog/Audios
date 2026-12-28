p='kernel_ai/pro3d/escena_realista.bpy'; s=open(p).read()
i=s.index('cuello = np.array([fc for fc in body if all(parte[i] != 1'); j=s.index('# puños: un aro alrededor')
s=s[:i]+'''

def recortar(V_, N_, R_, faces, campos):
    """Recorta la malla por los campos escalares (se conserva donde todos son >= 0): el borde sale liso, no dentado."""
    tris = [(t[0], t[i], t[i + 1]) for t in ([int(x) for x in fc] for fc in faces) for i in range(1, len(t) - 1)]
    pts = [np.r_[V_[i], N_[i], R_[i]] for i in range(len(V_))]
    cortes = {}
    for campo in campos:
        val = {}

        def f_(i):
            if i not in val:
                val[i] = campo(pts[i][6:])
            return val[i]

        nuevos = []
        for t in tris:
            poli = []
            for a_, b_ in zip(t, t[1:] + t[:1]):
                fa, fb = f_(a_), f_(b_)
                if fa >= 0:
                    poli.append(a_)
                if (fa >= 0) != (fb >= 0):
                    clave = (min(a_, b_), max(a_, b_), id(campo))
                    if clave not in cortes:
                        u = fa / (fa - fb)
                        cortes[clave] = len(pts)
                        pts.append(pts[a_] * (1 - u) + pts[b_] * u)
                    poli.append(cortes[clave])
            nuevos += [(poli[0], poli[k], poli[k + 1]) for k in range(1, len(poli) - 1)]
        tris = nuevos
    P_ = np.array(pts)
    ids_ = np.unique(np.array(tris))
    remap = -np.ones(len(P_), int)
    remap[ids_] = np.arange(len(ids_))
    return P_[ids_, :3], P_[ids_, 3:6], P_[ids_, 6:9], remap[np.array(tris)]


zona = np.array([fc for fc in body if all(parte[i] != 1 and parte[i] != 2 and cy0 - 0.45 < R[i][1] < cy0 + 0.7 and abs(R[i][0]) < 1.1 for i in fc)])
v, n_, r_, f = recortar(V, N, R, zona, [lambda q: q[1] - (cy0 - 0.12), lambda q: (cy0 + 0.34) - q[1], lambda q: 0.95 - abs(q[0])])
alto = np.clip((r_[:, 1] - cy0 + 0.12) / 0.46, 0, 1)[:, None]
ob = objeto("cuello", v + n_ * (0.17 - 0.06 * alto), f, cuello_m, solidify=0.035)
'''+s[j:]
open(p,'w').write(s)
