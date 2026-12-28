import sys,json,shutil,copy,numpy as np
sys.path.insert(0,'/home/user/Audios/kernel')
from PIL import Image, ImageDraw
from kernel_ai.pro3d import animacion as A, motor as M, realista as R
from kernel_ai.core import perfiles as P
from kernel_ai.learning import desvanecido as D
from kernel_ai.pro3d import entrenar as E
S='/tmp/claude-0/s/481512945320/scratchpad'; OUT='/home/user/Audios/demo/escena'; K='/home/user/Audios/kernel'
L=json.load(open(K+'/kernel_ai/pro3d/escenas/bano_realista.json'))
datos,s,aj=R.preparar(L); s['muestras']=96; s['escala']=1
res=Image.open(R.renderizar(datos,s,S+'/final_demo.png')).convert('RGB')
ref=Image.open(K+'/tests/fixtures/refs_usuario/img2_realista_revolver.jpg').convert('RGB')
res=res.resize(ref.size)
c=Image.new('RGB',(ref.width,ref.height*2+4),'white'); c.paste(ref,(0,0)); c.paste(res,(0,ref.height+4)); c.save(OUT+'/realista_referencia_y_resultado.png')
dif=np.abs(np.asarray(ref,float)-np.asarray(res,float))
cur=json.load(open(S+'/entreno4/curva.json'))
pases=[json.load(open(f'{S}/{d}/curva.json')) for d in ('entreno2','entreno3','entreno4')]
m={'diferencia_media_0_255':round(float(dif.mean()),2),'pixeles_a_8_o_menos_pct':round(float((dif.max(2)<=8).mean()*100),2),
   'pixeles_iguales_pct':round(float((dif.max(2)==0).mean()*100),3),'puerta_100':bool(dif.max()==0),
   'rondas':[{'ronda':i+1,'fichero':d} for i,d in enumerate(())],'jurado_antes_de_esta_tanda':23.7586,'jurado_final':17.4149,
   'nota_jurado':'el jurado cambió de colores anclados entre rondas; la ronda 2 usó colores corridos (18,76) y no es comparable'}
m.pop('rondas')
json.dump(m,open(OUT+'/medidas.json','w'),indent=1,ensure_ascii=False); print(m)
shutil.copy(S+'/entreno4/curva.json',OUT+'/curva.json'); print(type(cur), str(cur)[:300])
# otro personaje con el mismo estilo y escenario
G=json.load(open(K+'/tests/fixtures/refs_usuario/gen_explorador.escena.json'))
a=P.separar(L,'bano','Baño',[]); b=P.separar(G,'explorador','Explorador',[])
comp=P.componer(b['toma'],a['estilo'],a['escenario'],b['personaje'],b['prenda'])
json.dump(comp,open(K+'/kernel_ai/pro3d/escenas/bano_explorador.json','w'),indent=1,ensure_ascii=False)
d2,s2,_=R.preparar(comp); s2['muestras']=96; s2['escala']=1
Image.open(R.renderizar(d2,s2,S+'/expl.png')).convert('RGB').save(OUT+'/explorador_mismo_estilo.png')
r=A.renderizar_plano(comp,S+'/anim2',cuadros=48,muestras=24)
print(r['revision'])
shutil.copy(r['video'],OUT+'/explorador_plano.mp4'); shutil.copy(S+'/anim2/plano_hoja.png',OUT+'/explorador_plano_hoja.png')
json.dump(r['revision'],open(OUT+'/explorador_plano_revision.json','w'),indent=1)
