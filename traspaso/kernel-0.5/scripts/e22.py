import json, numpy as np
for f in ('tests/fixtures/refs_usuario/img2_realista.escena.json','kernel_ai/pro3d/escenas/bano_realista.json'):
    j=json.load(open(f)); pz=j['revolver']['piezas']
    if pz[0].get('linea'): continue
    A_,B_=np.array([361.,51.]),np.array([391.,113.]); e=(B_-A_)/np.linalg.norm(B_-A_); n=np.array([-e[1],e[0]])
    def ancho(p):                                  # ensancha armazón y tambor alrededor del eje
        p=np.array(p,float); t=(p-A_)@e; s=(p-A_)@n; return [round(float(v),1) for v in A_+t*e+s*n*1.3]
    for i,p in enumerate(pz):
        if i>=3 and p['material']!='cacha':
            if 'poligono' in p: p['poligono']=[ancho(q) for q in p['poligono']]; p['bisel']=max(p.get('bisel',1.6),2.4); p['grosor']=p.get('grosor',6)+3
            else: p['linea']=[ancho(q) for q in p['linea']]
    pz[4]['radio']=7.6
    pz[0]={"linea":[[360.3,50.5],[378.5,85]],"radio":4.4,"material":"acero"}
    pz[1]={"linea":[[364.5,52],[381,82]],"radio":1.4,"z":0.16,"material":"acero"}
    j['materiales_prueba']=None; del j['materiales_prueba']
    json.dump(j,open(f,'w'),indent=1,ensure_ascii=False)
