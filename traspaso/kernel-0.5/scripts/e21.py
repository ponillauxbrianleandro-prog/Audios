import json
for f in ('tests/fixtures/refs_usuario/img2_realista.escena.json','kernel_ai/pro3d/escenas/bano_realista.json'):
    j=json.load(open(f)); pz=j['revolver']['piezas']
    pz[0]={"poligono":[[357,50],[363.5,46],[383.5,82.5],[377,89.5],[368.5,84],[355.5,57]],"material":"acero","grosor":9,"bisel":3.5}
    pz[2]={"linea":[[359.5,52],[362.5,47.5]],"radio":3.6,"material":"acero_oscuro"}
    for i,p in enumerate(pz):
        if "poligono" in p:
            p["z"]=-0.3 if p["material"]=="cacha" else round(0.012*(i%5),3)
            if p["material"]=="acero": p["grosor"]=p.get("grosor",6)+2
        else: p["radio"]=round(p["radio"]*(1.25 if i!=2 else 1.0),2)
    json.dump(j,open(f,'w'),indent=1,ensure_ascii=False)
