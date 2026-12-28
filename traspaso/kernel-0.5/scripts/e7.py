import json
def ed(p,a,b,n=1):
    s=open(p).read(); assert s.count(a)==n,(a,s.count(a)); open(p,'w').write(s.replace(a,b))
q='tests/fixtures/refs_usuario/img2_realista.escena.json'; j=json.load(open(q))
for k in ('cadera_L','cadera_R'): j['puntos'].pop(k,None)
j.pop('cuellos',None); j.pop('punos',None)
json.dump(j,open(q,'w'),indent=1,ensure_ascii=False)
p='kernel_ai/pro3d/realista.py'
ed(p,'''    for k in ("body", "eye_l"''','''    for lado, l in (("L", "l"), ("R", "r")):
        datos[f"muneca_{l}"], datos[f"codo_{l}"] = p(f"wrist.{lado}"), p(f"lowerarm01.{lado}")
    datos["cuello_y"] = np.float64(a["head"][a["index"]["neck01"]][1])
    for k in ("body", "eye_l"''')
p='kernel_ai/pro3d/escena_blender.py'
s=open(p).read()
i=s.index('v, f, ids = compactar(V, torso)'); k=s.index('# falda: anillos')
s=s[:i]+'''def vestir(nombre, faces, holgura):
    v, f, ids = compactar(V, faces)
    return objeto(nombre, v + N[ids] * holgura, f, tela, solidify=0.03)


brazo = (parte[torso] == 1).sum(1) >= 2
mangas = vestir("mangas", torso[~(~brazo)], 0.12)
sm = mangas.modifiers.new("alisar", "SMOOTH")
sm.factor, sm.iterations = 0.6, 8
mangas.modifiers.new("sub", "SUBSURF").levels = 2
tronco = vestir("tronco", torso[~brazo], 0.11)

'''+s[k:]
s=s.replace('falda = objeto("falda", vv, ff, tela, solidify=0.02, subsurf=1)','''falda = objeto("falda", vv, ff + [tuple(range(SEG))[::-1], tuple(range(len(vv) - SEG, len(vv)))], tela)
# tronco y falda son UNA prenda: se funden por vóxeles (sin escalón en la cintura) y se alisan
bpy.ops.object.select_all(action="DESELECT")
tronco.modifiers.clear()
tronco.select_set(True)
falda.select_set(True)
bpy.context.view_layer.objects.active = tronco
bpy.ops.object.join()
vestido = tronco
vestido.name = "corpino"
md = vestido.modifiers.new("fundir", "REMESH")
md.mode, md.voxel_size, md.use_smooth_shade = "VOXEL", 0.085, True
sm = vestido.modifiers.new("alisar", "SMOOTH")
sm.factor, sm.iterations = 0.7, 12
falda = vestido''')
i=s.index('cuerpo_y_piel = [corp'); k=s.index('br = S["prendedor"]')
s=s[:i]+'''cuerpo_y_piel = [corp, mangas, bpy.data.objects["piel"]]

# cuello de la camisa: la banda del cuello anatómico, separada de la piel, con el borde abierto adelante
cy0 = float(D["cuello_y"])
cuello = np.array([fc for fc in body if all(parte[i] != 1 and parte[i] != 2 and cy0 - 0.12 < R[i][1] < cy0 + 0.34 and abs(R[i][0]) < 0.95 for i in fc)])
v, f, ids = compactar(V, cuello)
alto = np.clip((R[ids][:, 1] - cy0 + 0.12) / 0.46, 0, 1)[:, None]
ob = objeto("cuello", v + N[ids] * (0.17 - 0.06 * alto), f, cuello_m, solidify=0.035, subsurf=2)
# puños: un aro alrededor de cada muñeca, sobre el eje del antebrazo
for l in ("l", "r"):
    w_, e_ = D[f"muneca_{l}"], D[f"codo_{l}"]
    eje_ = (w_ - e_) / np.linalg.norm(w_ - e_)
    u_ = np.cross(eje_, [0.0, 1.0, 0.3])
    u_ /= np.linalg.norm(u_)
    v_ = np.cross(eje_, u_)
    aros = [[w_ - eje_ * t + (u_ * math.cos(a) + v_ * math.sin(a)) * (r + 0.02 * math.sin(a)) for a in np.linspace(0, math.tau, 40, endpoint=False)]
            for t, r in ((0.55, 0.36), (0.3, 0.35), (0.08, 0.31))]
    vv_ = [p_ for ar in aros for p_ in ar]
    ff_ = [(j * 40 + i, j * 40 + (i + 1) % 40, (j + 1) * 40 + (i + 1) % 40, (j + 1) * 40 + i) for j in range(2) for i in range(40)]
    objeto(f"puno_{l}", vv_, ff_, cuello_m, solidify=0.04, bevel=0.012)

'''+s[k:]
open(p,'w').write(s)
