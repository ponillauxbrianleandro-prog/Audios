def ed(p,a,b,n=1):
    s=open(p).read(); assert s.count(a)==n,(a,s.count(a)); open(p,'w').write(s.replace(a,b))
p='kernel_ai/pro3d/escena_realista.bpy'
# ---- peinado corto: el pelo se peina hacia la nuca y se corta; sin rodete
ed(p,'''for n_m, i in enumerate(raices * 9):''','''corto = S.get("peinado") == "corto"
for n_m, i in enumerate(raices * 9):''')
ed(p,'''    for k in range(11):
        t = k / 10
        p =''','''    for k in range(11):
        t = k / 10 * (0.42 if corto else 1.0)
        p =''')
ed(p,'''for k in range(150):
    ph, fase''','''for k in range(0 if corto else 150):
    ph, fase''')
ed(p,'for k in range(110):                                          # el otro lado','for k in range(0 if corto else 110):                          # el otro lado')
# ---- sin falda observada: la prenda de abajo sigue las piernas (pantalón)
ed(p,'''tope_falda = atras(0, S["falda"][0][0], float(D["cadera_z"]))[1]
torso = torso[[not all(V[i][1] < tope_falda - 0.55 and parte[i] == 0 for i in fc) for fc in torso]]      # de la cintura para abajo manda la falda''','''filas = S.get("falda")                                      # [[y_px, x_izq, x_der], …]; sin falda la prenda sigue las piernas (pantalón)
if filas:
    tope_falda = atras(0, filas[0][0], float(D["cadera_z"]))[1]
    torso = torso[[not all(V[i][1] < tope_falda - 0.55 and parte[i] == 0 for i in fc) for fc in torso]]  # de la cintura para abajo manda la falda''')
s=open(p).read()
i=s.index('# falda: anillos cuyo borde'); j=s.index('# tronco y falda son UNA prenda')
bloque=s[i:j]
nuevo='falda = None\nif filas:\n'+''.join('    '+l+'\n' if l.strip() else '\n' for l in bloque.replace('filas = S["falda"]                                          # [[y_px, x_izq, x_der], …]\n','').rstrip().splitlines())
s=s[:i]+nuevo+s[j:]
s=s.replace('''falda.select_set(True)
bpy.context.view_layer.objects.active''','''if falda:
    falda.select_set(True)
bpy.context.view_layer.objects.active''').replace('sobre([falda, corp],','sobre([corp],')
# ---- piezas opcionales
s=s.replace('br = S["prendedor"]\np = ','br = S.get("prendedor")\np = None\nif br:\n    p = ')
a=s.index('p = None\nif br:'); b=s.index('# ------------------------------------------------------------------------------------------------- revólver')
blo=s[a:b].split('\n'); k=next(n for n,l in enumerate(blo) if l.startswith('k = (CAM'))
blo=blo[:k]+['    '+l if l.strip() else l for l in blo[k:]]
s=s[:a]+'\n'.join(blo).rstrip()+'\n\n'+s[b:]
a=s.index('rv = S["revolver"]'); b=s.index('# ------------------------------------------------------------------------------------------------- escenario')
cuerpo=s[a:b].replace('rv = S["revolver"]\n','')
s=s[:a]+'rv = S.get("revolver")\nif rv:\n'+''.join('    '+l+'\n' if l.strip() else '\n' for l in cuerpo.rstrip().splitlines())+'''
lin_ = S.get("linterna")                                    # {"punta": [x, y], "cola": [x, y]} en píxeles
if lin_:
    z_ = float(D["mano_z"]) + 0.15
    kk = (CAM["dist"] - z_) / CAM["f"]
    a_, b_ = np.array(lin_["cola"], float), np.array(lin_["punta"], float)
    d_ = (b_ - a_) / np.linalg.norm(b_ - a_)
    curva("linterna", [atras(*a_, z_), atras(*(b_ - d_ * 16), z_)], 6.0 * kk, acero2)
    curva("linterna_cabeza", [atras(*(b_ - d_ * 18), z_), atras(*b_, z_)], 9.5 * kk, acero)
    luz_ = material("lente", "#fff6d0", rough=0.1)
    luz_.node_tree.nodes["Principled BSDF"].inputs["Emission Color"].default_value = (1.0, 0.93, 0.7, 1)
    luz_.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 6.0
    curva("linterna_lente", [atras(*b_, z_), atras(*(b_ + d_ * 1.5), z_)], 8.0 * kk, luz_)

'''+s[b:]
open(p,'w').write(s)
p='kernel_ai/core/perfiles.py'
ed(p,'"raya_x", "proporciones"}','"raya_x", "peinado", "proporciones"}')
ed(p,'"revolver", "piezas"}','"revolver", "linterna", "piezas"}')
