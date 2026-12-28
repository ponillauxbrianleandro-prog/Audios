import json
def ed(p,a,b,n=1):
    s=open(p).read(); assert s.count(a)==n,(a,s.count(a)); open(p,'w').write(s.replace(a,b))
q='tests/fixtures/refs_usuario/img2_realista.escena.json'; j=json.load(open(q))
j['manos_juntas']=True      # observado: sostiene el revólver con las dos manos
json.dump(j,open(q,'w'),indent=1,ensure_ascii=False)
p='kernel_ai/pro3d/anatomia.py'
ed(p,'erguido: float = 0.3) -> dict:','erguido: float = 0.3, manos_juntas: bool = False) -> dict:')
ed(p,'return np.concatenate([((proyectar(P, cam) - obs) * w / sigma_px).ravel(), (x - base) / sd, plomo])','''extra = [plomo]
        if manos_juntas:                                  # las dos manos agarran lo mismo: en 3D están juntas, no solo superpuestas en la vista
            extra.append((punta(a, M, "finger3-1.L") - punta(a, M, "finger3-1.R")) / 0.35)
        return np.concatenate([((proyectar(P, cam) - obs) * w / sigma_px).ravel(), (x - base) / sd] + extra)''')
p='kernel_ai/pro3d/realista.py'
ed(p,'inicial=escena["pose_inicial"])','inicial=escena["pose_inicial"], manos_juntas=bool(escena.get("manos_juntas")))')
p='kernel_ai/pro3d/escena_blender.py'
ed(p,'rect("pared", -200, -150, 940,','rect("pared", -1100, -450, 1850,')
ed(p,'rect("junta", -200, S["azulejos"]["y0"], 940, 620,','rect("junta", -1100, S["azulejos"]["y0"], 1850, 800,')
ed(p,'x = az["x0"] - 9 * az["paso_x"]','x = az["x0"] - 33 * az["paso_x"]')
ed(p,'while x < 920:','while x < 1830:')
ed(p,'while y < 560:','while y < 700:')
s=open(p).read().replace('atras(-200, az["y0"] + 4, zw + 0.25), atras(940,','atras(-1100, az["y0"] + 4, zw + 0.25), atras(1850,').replace('atras(-200, az["y0"] - 4, zw + 0.2), atras(940,','atras(-1100, az["y0"] - 4, zw + 0.2), atras(1850,')
open(p,'w').write(s)
# el pelo de la frente: línea más baja y capa peinada visible
ed(p,'linea = ojo[1] + 0.62','linea = ojo[1] + float(S.get("linea_del_pelo", 0.62))')
