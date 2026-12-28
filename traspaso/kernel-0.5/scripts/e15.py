import json
def ed(p,a,b,n=1):
    s=open(p).read(); assert s.count(a)==n,(a,s.count(a)); open(p,'w').write(s.replace(a,b))
p='tools/make_anatomy.py'
ed(p,'"labio_inf": (','''"ojo_separado": ("eyes/{s}-eye-trans-out", "eyes/{s}-eye-trans-in"), "ojo_alto": ("eyes/{s}-eye-trans-up", "eyes/{s}-eye-trans-down"),
          "nariz_larga": ("nose/nose-scale-vert-incr", "nose/nose-scale-vert-decr"), "nariz_ancha": ("nose/nose-scale-horiz-incr", "nose/nose-scale-horiz-decr"),
          "cabeza_ancha": ("head/head-scale-horiz-incr", "head/head-scale-horiz-decr"), "cabeza_alta": ("head/head-scale-vert-incr", "head/head-scale-vert-decr"),
          "labio_inf": (''')
p='kernel_ai/pro3d/anatomia.py'
s=open(p).read()
s+='''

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
    out = {"nariz": nariz, "menton": menton}
    for s, sg in (("L", 1.0), ("R", -1.0)):
        o = ojo[s]
        parpado = body[(np.hypot(V[body, 0] - o[0], V[body, 1] - o[1]) < 0.2) & (V[body, 2] > o[2] + 0.1) & (np.abs(V[body, 1] - o[1]) < 0.035)]
        out["ojo_int_" + s] = int(parpado[np.argmin(sg * V[parpado, 0])])
        out["ojo_ext_" + s] = int(parpado[np.argmax(sg * V[parpado, 0])])
        out["ceja_" + s] = adelante(o[0], o[1] + 0.22)
        out["aleta_" + s] = adelante(sg * 0.13, V[nariz, 1] - 0.05, 0.04)
        out["comisura_" + s] = cerca(np.array([sg * 0.23, boca_y, zf - 0.33]), (1.0, 2.0, 0.5))
        lado = body[(sg * V[body, 0] > 0.55) & (np.abs(V[body, 1] - (ey - 0.15)) < 0.2) & (V[body, 2] < o[2] - 0.6) & (V[body, 2] > o[2] - 1.5)]
        out["oreja_" + s] = int(lado[np.argmax(sg * V[lado, 0])])
    out["labio_sup"] = adelante(0.0, boca_y + 0.09, 0.035)
    out["labio_inf"] = adelante(0.0, boca_y - 0.11, 0.035)
    return out


# cuánto se puede mover cada cosa del gesto y la cabeza (rad)
GESTO = {"jaw": (0, 0.0, 0.3), "orbicularis03.L": (0, -0.35, 0.2), "orbicularis03.R": (0, -0.35, 0.2)}


def ajustar_cara(a: dict, puntos: dict, cam: dict, pose: dict, root, root_t, *, sigma_px: float = 1.5, previo: float = 0.45) -> dict:
    """-> {rasgos, expresion (incluye el giro extra de cuello y cabeza), error_px, rms_px, rms_inicial_px}."""
    refs = puntos_de_la_cara(a)
    names = [n for n in puntos if n in refs]
    ids = np.array([refs[n] for n in names])
    obs = np.array([puntos[n][:2] for n in names], float)
    w = np.array([puntos[n][2] for n in names], float)[:, None]
    rasgos = sorted({k[6:].rsplit("_", 2)[0] for k in a if k.startswith("morph_") and k.endswith("_i")})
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

    lo = np.concatenate([np.where(hay_menos, -1.0, 0.0), [GESTO[b][1] for b in gestos], [-0.5] * 9])
    hi = np.concatenate([np.ones(nr), [GESTO[b][2] for b in gestos], [0.5] * 9])
    sd = np.concatenate([np.full(nr, previo), np.full(len(gestos), 0.25), np.full(9, 0.18)])

    def res(x):
        return np.concatenate([((puntos_px(x) - obs) * w / sigma_px).ravel(), x / sd])

    x0 = np.zeros(len(lo))
    sol = least_squares(res, x0, bounds=(lo, hi), method="trf", loss="soft_l1", max_nfev=150)
    m, g, h = unpack(sol.x)
    err = np.linalg.norm(puntos_px(sol.x) - obs, axis=1)
    expresion = {b: [float(v) for v in h[i]] for i, b in enumerate(giros)}
    for i, b in enumerate(gestos):
        e = [0.0, 0.0, 0.0]
        e[GESTO[b][0]] = float(g[i])
        expresion[b] = e
    return {"rasgos": {n: round(float(v), 4) for n, v in zip(rasgos, m) if abs(v) > 0.01}, "expresion": expresion,
            "error_px": {n: round(float(e), 2) for n, e in zip(names, err)}, "rms_px": round(float(np.sqrt((err ** 2).mean())), 3),
            "rms_inicial_px": round(float(np.sqrt((np.linalg.norm(puntos_px(x0) - obs, axis=1) ** 2).mean())), 3)}
'''
open(p,'w').write(s)
ed('kernel_ai/core/perfiles.py','"densidad_pelo"}','"densidad_pelo", "puntos_cara"}')
cara={"nariz":[437.5,77,1],"menton":[440.8,105,1],"ojo_int_R":[430,64,1.2],"ojo_ext_R":[418.8,63,1.2],"ojo_int_L":[445.4,66.7,1.2],"ojo_ext_L":[458,68.3,1.2],
      "ceja_R":[425,57.5,0.6],"ceja_L":[450.8,58.8,0.6],"aleta_R":[433.5,78.5,0.8],"aleta_L":[440.3,79.5,0.8],"comisura_R":[426.3,90,1.2],"comisura_L":[443,92,1.2],
      "labio_sup":[435,87,1],"labio_inf":[435.4,94.6,1],"oreja_R":[402.5,73,0.6],"oreja_L":[469,76.7,0.6]}
for f in ('tests/fixtures/refs_usuario/img2_realista.escena.json','kernel_ai/pro3d/escenas/bano_realista.json'):
    j=json.load(open(f)); j['puntos_cara']=cara; json.dump(j,open(f,'w'),indent=1,ensure_ascii=False)
