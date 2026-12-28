import sys,json,numpy as np
sys.path.insert(0,'/home/user/Audios/kernel')
from PIL import Image, ImageDraw
from kernel_ai.pro3d import anatomia as A, realista as R
s=json.load(open('/home/user/Audios/kernel/kernel_ai/pro3d/escenas/bano_realista.json')); a=A.cargar(); cam=R.camara(a,s)
aj=A.ajustar(a,s['puntos'],cam,yaw0=s['giro_inicial_rad'],inicial=s['pose_inicial'],manos_juntas=True)
b=A.morfar(a,s['rasgos']); p=dict(aj['pose'])
for k,v in s['expresion'].items(): p[k]=(np.asarray(p.get(k,(0,0,0)),float)+v).tolist()
M=A.matrices(b,p,aj['root'],aj['root_t']); V=A.deformar(b,M); P=A.proyectar(V,cam)
refs=A.puntos_de_la_cara(a)
k=12; x0,y0=390,15
im=Image.open('tests/fixtures/refs_usuario/img2_realista_revolver.jpg').convert('RGB').crop((x0,y0,480,115)).resize((1080,1200),Image.LANCZOS)
d=ImageDraw.Draw(im); T=lambda q:((q[0]-x0)*k,(q[1]-y0)*k)
body=np.unique(a['f_body'])
for i in body[(A.proyectar(V[body],cam)[:,1]<115)][::1]:
    q=T(P[i]); 
    if 0<q[0]<1080 and 0<q[1]<1200 and V[i,2]>V[refs['oreja_L'],2]-0.3: d.point(q,fill=(0,220,220))
for n,i in refs.items():
    if n in s['puntos_cara']:
        o=T(s['puntos_cara'][n]); m=T(P[i]); d.line([o,m],fill=(255,0,0),width=2); d.ellipse([o[0]-4,o[1]-4,o[0]+4,o[1]+4],outline=(255,255,0),width=2); d.text((m[0]+3,m[1]),n,fill=(255,255,255))
im.save(S:='/tmp/claude-0/s/481512945320/scratchpad/refs/dbg.png')
