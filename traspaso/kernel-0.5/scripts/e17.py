import json
def ed(p,a,b,n=1):
    s=open(p).read(); assert s.count(a)==n,(a,s.count(a)); open(p,'w').write(s.replace(a,b))
p='kernel_ai/pro3d/escena_realista.bpy'
ed(p,'''objeto("casquete", v + N[ids] * 0.085, f, pelo, subsurf=2)''','''OBS = S.get("pelo_obs")                                    # pelo OBSERVADO: grupos de líneas de peinado [[x, y], …] en píxeles; la primera es el contorno
if OBS:                                                    # el casquete queda solo para lo que la cámara no ve: lo visible sale de lo observado
    cara_c = V[casco].mean(1)
    n_c = N[casco].mean(1)
    mira = np.array([CAM["x"], CAM["y"], CAM["dist"]]) - cara_c
    f = f[(n_c * mira).sum(1) / np.linalg.norm(mira, axis=1) / np.linalg.norm(n_c, axis=1) < -0.05]
objeto("casquete", v + N[ids] * 0.085, f, pelo, subsurf=2)''')
ed(p,'''for n_m, i in enumerate((raices * 9)[:int(len(raices) * 9 * densidad)]):''','''for n_m, i in enumerate((raices * 9)[:0 if OBS else int(len(raices) * 9 * densidad)]):''')
ed(p,'for k in range(260):                                          # flequillo','for k in range(0 if OBS else 260):                            # flequillo')
ed(p,'for k in range(0 if corto else 110):','for k in range(0 if corto or OBS else 110):')
ed(p,'''# ------------------------------------------------------------------------------------------------- vestido
tela =''','''if OBS:
    from mathutils.bvhtree import BVHTree

    _cara = body[(parte[body] == 3).all(1)]
    _piel = BVHTree.FromPolygons([Vector(p) for p in V], [list(map(int, fc)) for fc in _cara])
    _centro = Vector(H(centro_c))
    _ojo_cam = Vector((CAM["x"], CAM["y"], CAM["dist"]))
    _radio = float(np.percentile(_rad, 90))

    def sobre_cabeza(px, py, sep):
        """El punto 3D que la cámara ve en (px, py), apoyado sobre la cabeza: la silueta en pantalla queda la observada."""
        d = (Vector(atras(px, py, 0.0)) - _ojo_cam).normalized()
        tc = (_centro - _ojo_cam).dot(d)
        b2 = (_ojo_cam + d * tc - _centro).length_squared
        t = tc - math.sqrt(max((_radio + sep) ** 2 - b2, 0.0))
        golpe = _piel.ray_cast(_ojo_cam, d)
        if golpe[0] is not None:
            t = min(t, golpe[3] - sep)
        return _ojo_cam + d * t

    def remuestrear(linea_, n):
        p = np.asarray(linea_, float)
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
        fino = np.linspace(0, s[-1], 200)
        q = np.stack([np.interp(fino, s, p[:, 0]), np.interp(fino, s, p[:, 1])], 1)
        for _ in range(60):                                   # redondea los quiebres sin mover las puntas
            q[1:-1] = (q[:-2] + 2 * q[1:-1] + q[2:]) / 4
        return q[np.linspace(0, 199, n).round().astype(int)]

    for g_i, grupo in enumerate(OBS["grupos"]):
        guias = [remuestrear(g, 26) for g in grupo]
        verts, caras_ = [], []
        for a_, b_ in zip(guias[:-1], guias[1:]):
            base_i = len(verts)
            for j in range(9):                                # la masa del pelo: superficie continua entre dos guías
                fr = j / 8
                q = a_ * (1 - fr) + b_ * fr
                verts += [tuple(sobre_cabeza(x, y, 0.085 + 0.03 * math.sin(math.pi * fr))) for x, y in q]
            for j in range(8):
                for k in range(25):
                    i0 = base_i + j * 26 + k
                    caras_.append([i0, i0 + 1, i0 + 27, i0 + 26])
            for n_m in range(int(95 * densidad)):             # mechones finos que siguen las líneas observadas
                fr = random.random()
                q = a_ * (1 - fr) + b_ * fr + np.array([random.gauss(0, 0.35), random.gauss(0, 0.35)])
                sep = 0.11 + random.random() * 0.03 + 0.03 * math.sin(math.pi * fr)
                ini, fin = random.randint(0, 3), random.randint(20, 25)
                pts = [np.array(sobre_cabeza(x, y, sep)) for x, y in q[ini:fin + 1]]
                curva("po", pts, random.uniform(0.0035, 0.008) * grueso, tonos[(0, 0, 1, 0, 2, 0, 1, 0)[n_m % 8]], taper=True)
        objeto(f"melena{g_i}", np.array(verts), caras_, pelo)

# ------------------------------------------------------------------------------------------------- vestido
tela =''')
p='kernel_ai/core/perfiles.py'
ed(p,'"puntos_cara"}','"puntos_cara", "pelo_obs"}')
c=lambda pts:[[round(390+x/12,1),round(15+y/12,1)] for x,y in pts]
G=[[(750,60),(560,35),(380,120),(250,260),(170,430),(148,545),(150,640)],
   [(740,110),(580,130),(420,230),(300,360),(220,480),(170,600),(165,660)],
   [(720,170),(620,210),(500,330),(380,450),(280,540),(210,660),(195,700)],
   [(700,232),(640,248),(560,335),(460,430),(360,495),(260,570),(205,690)]]
H=[[(750,60),(830,135),(935,260),(985,420),(975,560),(940,660),(905,770)],
   [(730,140),(825,215),(900,330),(945,470),(930,600),(900,700),(890,770)],
   [(700,232),(780,290),(842,380),(875,500),(885,620),(878,700),(878,765)]]
obs={"grupos":[[c(g) for g in G],[c(h) for h in H]]}
for f in ('tests/fixtures/refs_usuario/img2_realista.escena.json','kernel_ai/pro3d/escenas/bano_realista.json'):
    j=json.load(open(f)); j['pelo_obs']=obs; json.dump(j,open(f,'w'),indent=1,ensure_ascii=False)
