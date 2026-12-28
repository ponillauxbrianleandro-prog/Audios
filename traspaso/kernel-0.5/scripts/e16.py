def ed(p,a,b,n=1):
    s=open(p).read(); assert s.count(a)==n,(a,s.count(a)); open(p,'w').write(s.replace(a,b))
p='kernel_ai/pro3d/anatomia.py'
s=open(p).read()+'''

def bordes_de_parpado(a: dict, tramos: int = 7) -> dict:
    """{'sup_L': [índices], 'inf_L': …}: el borde de cada párpado, de adentro hacia afuera (los vértices que más se mueven al abrir el ojo)."""
    body = np.unique(a["f_body"])
    V = a["V"].astype(float)
    mueve = np.zeros(len(V))
    mueve[a["morph_ojo_abierto_mas_i"]] = np.linalg.norm(a["morph_ojo_abierto_mas_d"], axis=1)
    refs = puntos_de_la_cara(a)
    out = {}
    for s, sg in (("L", 1.0), ("R", -1.0)):
        oy, oz = a["head"][a["index"]["eye." + s]][1:]
        x0, x1 = sg * V[refs["ojo_int_" + s], 0], sg * V[refs["ojo_ext_" + s], 0]
        cortes = np.linspace(x0, x1, tramos + 1)
        for nombre, lado in (("sup_", 1.0), ("inf_", -1.0)):
            ids = [refs["ojo_int_" + s]]
            for lo, hi in zip(cortes[:-1], cortes[1:]):
                q = body[(sg * V[body, 0] >= lo) & (sg * V[body, 0] < hi) & (lado * (V[body, 1] - oy) > -0.01) & (np.abs(V[body, 1] - oy) < 0.2) & (V[body, 2] > oz + 0.08)]
                if len(q):
                    ids.append(int(q[np.argmax(mueve[q] + 0.02 * V[q, 2])]))
            ids.append(refs["ojo_ext_" + s])
            out[nombre + s] = ids
    return out
'''
open(p,'w').write(s)
p='kernel_ai/pro3d/realista.py'
ed(p,'    datos["cuello_y"] =','''    for k, ids in A.bordes_de_parpado(a).items():
        datos["parpado_" + k] = V[ids]
    datos["cuello_y"] =''')
p='kernel_ai/pro3d/escena_realista.bpy'
s=open(p).read()
i=s.index('pest = material("pestanas"'); j=s.index('dient = material("dientes"')
s=s[:i]+'''pest = material("pestanas", MAT["pestana"], rough=0.6)
for lado in ("L", "R"):                                     # línea de pestañas sobre el borde de cada párpado: arriba gruesa, abajo fina
    for nombre, grosor in (("sup_", 0.017), ("inf_", 0.007)):
        pts = D["parpado_" + nombre + lado]
        ojo_c = D["eye_l_pos" if lado == "L" else "eye_r_pos"]
        fuera_ = [p + (p - ojo_c) / np.linalg.norm(p - ojo_c) * 0.012 for p in pts]
        curva("pest", fuera_, grosor, pest)
'''+s[j:]
s=s.replace('("iris", iris, 0.50, radio * 1.012), ("pup", pupila, 0.21, radio * 1.022)','("iris", iris, 0.56, radio * 1.012), ("pup", pupila, 0.23, radio * 1.022)')
s=s.replace('material("piel", MAT["piel"], rough=0.47, sss=0.55, bump=0.035, bump_scale=55.0, vcol=True, spec=0.4)','material("piel", MAT["piel"], rough=0.58, sss=0.55, bump=0.035, bump_scale=55.0, vcol=True, spec=0.28)')
open(p,'w').write(s)
