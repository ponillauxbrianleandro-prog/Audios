import json
def ed(p,a,b,n=1):
    s=open(p).read(); assert s.count(a)==n,(a,s.count(a)); open(p,'w').write(s.replace(a,b))
p='kernel_ai/pro3d/escena_realista.bpy'
pass #("revolver")
if rv:
    zr''','''rv = S.get("revolver")
if rv and rv.get("piezas"):                                 # objeto OBSERVADO pieza por pieza: contornos con espesor y tubos, cada uno de su material
    zr = float(D["mano_z"]) + 0.15
    K = (CAM["dist"] - zr) / CAM["f"]
    mats = {"acero": acero, "acero_oscuro": acero2, "cacha": cacha}
    for i, pz in enumerate(rv["piezas"]):
        z_ = zr + float(pz.get("z", 0.0))
        if "linea" in pz:
            curva(f"pieza{i}", [atras(x, y, z_) for x, y in pz["linea"]], float(pz["radio"]) * K, mats[pz["material"]])
            continue
        n = len(pz["poligono"])
        g = float(pz.get("grosor", 6.0)) * K / 2
        vv = [atras(x, y, z_ + s_) for s_ in (g, -g) for x, y in pz["poligono"]]
        ff = [list(range(n)), list(range(2 * n - 1, n - 1, -1))] + [[j, j + n, (j + 1) % n + n, (j + 1) % n] for j in range(n)]
        objeto(f"pieza{i}", vv, ff, mats[pz["material"]], smooth=False, bevel=float(pz.get("bisel", 1.6)) * K)
elif rv:
    zr''')
pz=[
 {"poligono":[[359,49],[362.5,47.5],[381,84],[377,89],[370,84],[358,57]],"material":"acero","grosor":7,"bisel":2.5},
 {"linea":[[362,56],[375,83]],"radio":0.9,"z":0.18,"material":"acero_oscuro"},
 {"linea":[[360.5,49],[362,47.5]],"radio":2.6,"z":0.0,"material":"acero_oscuro"},
 {"poligono":[[369,82],[379,85],[386,93],[383,96],[376,89],[371,90]],"material":"acero","grosor":8},
 {"linea":[[373,91],[383,108]],"radio":5.6,"z":0.02,"material":"acero_oscuro"},
 {"linea":[[374.5,89.5],[384,106]],"radio":1.1,"z":0.24,"material":"acero"},
 {"linea":[[370,93],[379.5,110]],"radio":1.2,"z":0.24,"material":"acero"},
 {"linea":[[372.3,91.5],[382,108]],"radio":0.7,"z":0.27,"material":"acero"},
 {"poligono":[[366,91],[371,89],[382,112],[378,116],[373,108]],"material":"acero","grosor":6},
 {"poligono":[[383,94],[388,97],[391,108],[387,111],[383,101]],"material":"acero","grosor":6},
 {"poligono":[[377,109],[386,108],[391,113],[393,119],[385,123],[379,120]],"material":"acero","grosor":9,"bisel":2.5},
 {"poligono":[[387,99],[392.5,99],[393.5,101],[390,104],[388,103]],"material":"acero","grosor":3,"bisel":0.8},
 {"linea":[[389,110],[394,113]],"radio":1.0,"material":"acero"},
 {"poligono":[[380,121],[389,119],[398,128],[392,132],[383,127]],"material":"acero_oscuro","grosor":7},
 {"poligono":[[366,142],[380,146],[387,162],[376,168],[364,156]],"material":"cacha","grosor":8,"bisel":3},
 {"linea":[[369,108],[366,115],[369,121],[378,122]],"radio":1.0,"material":"acero_oscuro"}]
for f in ('tests/fixtures/refs_usuario/img2_realista.escena.json','kernel_ai/pro3d/escenas/bano_realista.json'):
    j=json.load(open(f)); j['revolver']['piezas']=pz; json.dump(j,open(f,'w'),indent=1,ensure_ascii=False)
