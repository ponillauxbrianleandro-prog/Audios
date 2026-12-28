import json
def ed(p,a,b,n=1):
    s=open(p).read(); assert s.count(a)==n,(a,s.count(a)); open(p,'w').write(s.replace(a,b))
p='kernel_ai/pro3d/entrenar.py'
ed(p,'''        base = escena["material"][k]
''','''        base = escena.get("material_observado", escena["material"])[k]       # el margen se mide SIEMPRE desde lo observado: reentrenar no corre el color
''')
ed(p,'def perillas(escena: dict) -> list:','def perillas(escena: dict) -> list:\n    escena.setdefault("material_observado", dict(escena["material"]))')
o=json.load(open('tests/fixtures/refs_usuario/img2_realista.escena.json'))
o['material_observado']=dict(o['material'])
json.dump(o,open('tests/fixtures/refs_usuario/img2_realista.escena.json','w'),indent=1,ensure_ascii=False)
f='kernel_ai/pro3d/escenas/bano_realista.json'; j=json.load(open(f))
j['material_observado']=o['material']
from kernel_ai.pro3d.entrenar import COLORES, MARGEN
for k in COLORES:
    b=o['material'][k]; v=j['material'][k]
    j['material'][k]='#'+''.join(f"{max(int(b[i:i+2],16)-MARGEN,min(int(b[i:i+2],16)+MARGEN,int(v[i:i+2],16))):02x}" for i in (1,3,5))
j['material']['labio']=o['material']['labio']
print({k:j['material'][k] for k in ('piel','labio','pelo','vestido','acero')})
json.dump(j,open(f,'w'),indent=1,ensure_ascii=False)
