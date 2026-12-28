import json
def ed(p,a,b,n=1):
    s=open(p).read(); assert s.count(a)==n,(a,s.count(a)); open(p,'w').write(s.replace(a,b))
p='kernel_ai/pro3d/escena_realista.bpy'
ed(p,'area("principal", cara + np.array([-13.0, 4.0, 9.0]),','area("principal", cara + np.array(LUZ.get("principal_pos", [-13.0, 4.0, 9.0]), float),')
ed(p,'area("contra", cara + np.array([10.0, 1.0, -3.5]),','area("contra", cara + np.array(LUZ.get("contra_pos", [10.0, 1.0, -3.5]), float),')
ed(p,'area("relleno", cara + np.array([2.0, -3.0, 16.0]),','area("relleno", cara + np.array(LUZ.get("relleno_pos", [2.0, -3.0, 16.0]), float),')
p='kernel_ai/pro3d/entrenar.py'
ed(p,'''    out += [D.Perilla(f"luz.{k}#{c}", 18, 0, 255) for k in ("principal_color", "relleno_color", "fondo_color", "haz_color") for c in range(3)]''','''    # las luces son de tonos creíbles (ningún canal casi apagado) y el entrenamiento también las MUEVE
    out += [D.Perilla(f"luz.{k}#{c}", 16, 110, 255) for k in ("principal_color", "relleno_color", "contra_color", "fondo_color", "haz_color") for c in range(3)]
    out += [D.Perilla(f"luz.{k}.{i}", 3.0, -22.0, 22.0, v) for k, pos in POSICIONES.items() for i, v in enumerate(pos)]''')
ed(p,'''MARGEN = 28
''','''MARGEN = 28
POSICIONES = {"principal_pos": (-13.0, 4.0, 9.0), "contra_pos": (10.0, 1.0, -3.5), "relleno_pos": (2.0, -3.0, 16.0)}
''')
for f in ('tests/fixtures/refs_usuario/img2_realista.escena.json','kernel_ai/pro3d/escenas/bano_realista.json'):
    j=json.load(open(f))
    j['luz'].update(principal=2400.0, principal_color="#ffe4ae", principal_pos=[11.0,4.0,9.0], contra=900.0, contra_color="#c8dcb4", contra_pos=[9.0,3.0,-5.0],
                    relleno=420.0, relleno_color="#e08a70", relleno_pos=[-12.0,-2.0,7.0], ambiente=0.35, exposicion=0.0)
    j['grado']={"ganancia":[1.0,1.0,1.0],"gamma":[1.0,1.0,1.0],"negro":[0.0,0.0,0.0],"vineta":0.1}
    json.dump(j,open(f,'w'),indent=1,ensure_ascii=False)
