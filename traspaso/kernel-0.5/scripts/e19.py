import json
def ed(p,a,b,n=1):
    s=open(p).read(); assert s.count(a)==n,(a,s.count(a)); open(p,'w').write(s.replace(a,b))
p='kernel_ai/pro3d/escena_realista.bpy'
ed(p,'/ np.linalg.norm(n_c, axis=1) < -0.05]','/ np.linalg.norm(n_c, axis=1) < -0.4]')
ed(p,'''        objeto(f"melena{g_i}", np.array(verts), caras_, pelo)
''','''        objeto(f"melena{g_i}", np.array(verts), caras_, pelo)
    cejas = material("cejas", MAT["pelo_sombra"], rough=0.6, spec=0.2)
    for linea_ in OBS.get("cejas", []):                        # cejas: la línea observada, con pelitos cortos a lo largo
        q = remuestrear(linea_, 12)
        for k in range(int(46 * densidad)):
            u = random.random() * 10
            i = int(u)
            a_ = q[i] + (q[i + 1] - q[i]) * (u - i) + [random.gauss(0, 0.25), random.gauss(0, 0.45)]
            b_ = a_ + (q[min(11, i + 2)] - q[i]) * 0.8 + [0, random.gauss(0, 0.3)]
            curva("cj", [np.array(sobre_cabeza(x, y, 0.012)) for x, y in (a_, (a_ + b_) / 2, b_)], 0.0035 * grueso, cejas, taper=True)
''')
cejas=[[[418,58.8],[421.5,56],[426,55.6],[431,58]],[[444,60.3],[449.5,58.4],[454.5,59.5],[459,63]]]
for f in ('tests/fixtures/refs_usuario/img2_realista.escena.json','kernel_ai/pro3d/escenas/bano_realista.json'):
    j=json.load(open(f)); j['pelo_obs']['cejas']=cejas; print(j['materiales'].get('esclera') if 'materiales' in j else None, list(j)[:0]); json.dump(j,open(f,'w'),indent=1,ensure_ascii=False)
