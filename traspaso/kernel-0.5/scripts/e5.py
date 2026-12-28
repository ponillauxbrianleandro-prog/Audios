p='kernel_ai/pro3d/escena_blender.py'; s=open(p).read()
def ed(a,b,n=1):
    global s
    assert s.count(a)==n,(a,s.count(a)); s=s.replace(a,b)
# pestañas: las mallas de apoyo son placas para una textura con transparencia; se dibujan como curvas en el borde del párpado
ed('''for k in ("lash_l", "lash_r"):
    v, f, _ = compactar(V, D["f_" + k])
    objeto(k, v, f, pest, subsurf=1)
''','''for lado in ("l", "r"):
    c, radio = np.array(D[f"eye_{lado}_pos"], float), float(D["eye_radio"])
    ids = np.unique(D["f_lash_" + lado])
    pts = V[ids]
    xs = pts[:, 0]
    for k_, (sel, grosor) in enumerate(((pts[:, 1] >= np.median(pts[:, 1]), 0.014), (pts[:, 1] < np.median(pts[:, 1]), 0.006))):
        q = pts[sel]
        orden = np.argsort(q[:, 0])
        bins = np.array_split(orden, 8)
        linea_ = [q[b][np.argmin(np.linalg.norm(q[b] - c, axis=1))] for b in bins if len(b)]        # el borde pegado al globo
        curva("pest", linea_, grosor, pest)
''')
# corpiño: termina donde empieza la falda
ed('''torso = torso[[not all(R[i][1] < D["cintura_y"] - 0.5 and parte[i] == 0 for i in fc) for fc in torso]]   # las piernas las cubre la falda''',
'''tope_falda = atras(0, S["falda"][0][0], float(D["cadera_z"]))[1]
torso = torso[[not all(V[i][1] < tope_falda - 0.55 and parte[i] == 0 for i in fc) for fc in torso]]      # de la cintura para abajo manda la falda''')
open(p,'w').write(s)
import json
q='tests/fixtures/refs_usuario/img2_realista.escena.json'; j=json.load(open(q))
j['luz'].update({"principal":2200,"haz_energia":700,"exposicion":-0.25,"haz":{"desde":[-20,235],"hasta":[190,385],"z":5,"ancho":1.3,"alto":6,"giro":55}})
j['material'].update({"pared":"#3f443b","pelo":"#9c7a45","pelo_luz":"#c9a468","pelo_sombra":"#6b5030","vestido":"#68735c"})
json.dump(j,open(q,'w'),indent=1,ensure_ascii=False)
