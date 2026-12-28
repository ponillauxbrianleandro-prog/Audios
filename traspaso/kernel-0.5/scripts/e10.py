import json,re
def ed(p,a,b,n=1):
    s=open(p).read(); assert s.count(a)==n,(a,s.count(a)); open(p,'w').write(s.replace(a,b))
p='tools/make_anatomy.py'
ed(p,'TARGETS = (','''# rasgos de la cara que se pueden graduar (un par decr/incr = un solo mando de -1 a 1; «l-»/«r-» juntos). Van como deltas dispersos.
MORPHS = {"ojo_grande": ("eyes/{s}-eye-scale-incr", "eyes/{s}-eye-scale-decr"), "ojo_abierto": ("eyes/{s}-eye-height2-incr", "eyes/{s}-eye-height2-decr"),
          "cara_redonda": ("head/head-round", None), "cara_ovalada": ("head/head-oval", None), "cara_triangulo": ("head/head-invertedtriangular", None),
          "cara_joven": ("head/head-age-decr", "head/head-age-incr"), "cara_llena": ("head/head-fat-incr", "head/head-fat-decr"),
          "menton_alto": ("chin/chin-height-incr", "chin/chin-height-decr"), "menton_ancho": ("chin/chin-width-incr", "chin/chin-width-decr"),
          "menton_salido": ("chin/chin-prominent-incr", "chin/chin-prominent-decr"),
          "nariz_punta": ("nose/nose-base-up", "nose/nose-base-down"), "nariz_curva": ("nose/nose-curve-concave", "nose/nose-curve-convex"),
          "boca_ancha": ("mouth/mouth-scale-horiz-incr", "mouth/mouth-scale-horiz-decr"), "labio_sup": ("mouth/mouth-upperlip-volume-incr", "mouth/mouth-upperlip-volume-decr"),
          "labio_inf": ("mouth/mouth-lowerlip-volume-incr", "mouth/mouth-lowerlip-volume-decr"), "boca_alta": ("mouth/mouth-trans-up", "mouth/mouth-trans-down")}
TARGETS = (''')
ed(p,'''    sk = json.load(''','''    morphs = {}
    for nombre, par in MORPHS.items():
        for signo, patron in zip(("mas", "menos"), par):
            if patron is None:
                continue
            d = {}
            for lado in (("l", "r") if "{s}" in patron else ("",)):
                for ln in open(data / "targets" / (patron.format(s=lado) + ".target"), encoding="utf-8"):
                    if ln.strip() and not ln.startswith("#"):
                        p = ln.split()
                        d[int(p[0])] = [float(p[1]), float(p[2]), float(p[3])]
            morphs[f"morph_{nombre}_{signo}_i"] = np.array(list(d), np.int32)
            morphs[f"morph_{nombre}_{signo}_d"] = np.array(list(d.values()), np.float32)
    sk = json.load(''')
ed(p,'    for key, grp in GRUPOS.items():','    out.update(morphs)\n    for key, grp in GRUPOS.items():')
p='kernel_ai/pro3d/anatomia.py'
ed(p,'def rotacion(v)','''def morfar(a: dict, pesos: dict) -> dict:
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


def rotacion(v)''')
p='kernel_ai/pro3d/realista.py'
ed(p,'''    pose = cerrar_manos(a, ajuste["pose"])
    for k, v in (pose_extra or {}).items():''','''    a = A.morfar(a, escena.get("rasgos"))
    pose = cerrar_manos(a, ajuste["pose"])
    for k, v in {**(escena.get("expresion") or {}), **(pose_extra or {})}.items():''')
ed('kernel_ai/pro3d/realista.py','    R = a["V"].astype(float)\n','    R = a["V"].astype(float)\n')
p='tests/test_anatomia.py'
ed(p,'@pytest.mark.slow','''def test_los_rasgos_cambian_solo_la_cara():
    a = A.cargar()
    b = A.morfar(a, {"ojo_grande": 1.0, "cara_redonda": 0.5, "nariz_punta": -0.5})
    d = np.linalg.norm(b["V"] - a["V"], axis=1)
    cuello = a["head"][a["index"]["neck01"]][1]
    assert d.max() > 0.01 and d[a["V"][:, 1] < cuello - 1.0].max() == 0.0
    assert np.array_equal(A.morfar(a, {})["V"], a["V"])
    with pytest.raises(KeyError):
        A.morfar(a, {"no_existe": 1.0})


@pytest.mark.slow''')
p='kernel_ai/pro3d/escena_realista.bpy'
s=open(p).read()
i=s.index('raices = [i for i in ids]'); j=s.index('# rodete y mechón del flequillo')
s=s[:i]+'''raices = [i for i in ids]
random.shuffle(raices)
raya = float(S.get("raya_x", 0.25))                        # la raya: de cada lado el pelo se peina hacia su costado y recién después va al rodete
vol = float(S.get("volumen_pelo", 0.10))
for n_m, i in enumerate(raices * 9):
    p0 = R[i] + np.array([random.uniform(-0.07, 0.07) for _ in range(3)])
    lado = -1.0 if p0[0] < raya else 1.0
    arriba = max(0.0, min(1.0, (p0[1] - ojo[1] - 0.3) / 0.8))
    medio = np.array([lado * 0.82, p0[1] * 0.45 + (ojo[1] + 0.35) * 0.55, min(p0[2], ojo[2] - 0.55)])
    sep = 0.095 + random.random() * 0.025 + vol * arriba * random.uniform(0.6, 1.0)
    pts = []
    for k in range(11):
        t = k / 10
        p = (1 - t) ** 2 * p0 + 2 * (1 - t) * t * medio + t * t * rodete
        pts.append(H(fuera(p, sep * (0.82 + 0.18 * math.sin(math.pi * min(1.0, t * 1.3))))))
    curva("m", pts, random.uniform(0.004, 0.0075), tonos[(0, 0, 0, 0, 1, 0, 2)[n_m % 7]], taper=True)
'''+s[j:]
open(p,'w').write(s)
