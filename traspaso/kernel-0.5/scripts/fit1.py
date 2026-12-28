import sys, json, time, numpy as np
sys.path.insert(0,'/home/user/Audios/kernel')
from PIL import Image, ImageDraw
from kernel_ai.pro3d import anatomia as A
a=A.cargar(); s=json.load(open('tests/fixtures/refs_usuario/img2_realista.escena.json'))
W,H=s['size']; px=s['camara']['px_por_dm']; f=s['camara']['f']
body=np.unique(a['f_body']); top=a['V'][body,1].max()
cam={'f':f,'dist':f/px,'size':(W,H),'x':(367-438)/px,'y':float(top)-(204-18)/px}
t=time.time()
r=A.ajustar(a,s['puntos'],cam,yaw0=s['giro_inicial_rad'],inicial=s['pose_inicial'])
print(round(time.time()-t,1),'s rms',r['rms_px'],r['error_px'],'root',np.round(r['root'],2),np.round(r['root_t'],2))
M=A.matrices(a,r['pose'],r['root'],r['root_t']); V=A.deformar(a,M)
im=Image.open('tests/fixtures/refs_usuario/img2_realista_revolver.jpg').convert('RGB'); d=ImageDraw.Draw(im)
P=A.proyectar(V,cam)
for i in body[::3]: d.point(tuple(P[i]),fill=(0,255,255))
refs=A.puntos_de_referencia(a)
for n,(x,y,w) in s['puntos'].items():
    q=A.proyectar(A.mundo(a,M,refs[n]),cam)[0]; d.line([tuple(q),(x,y)],fill=(255,0,0),width=2); d.ellipse([x-2,y-2,x+2,y+2],outline=(255,255,0))
im.resize((W*2,H*2)).save('/tmp/claude-0/s/481512945320/scratchpad/refs/fit1.png')
json.dump({'cam':cam,**r},open('/tmp/claude-0/s/481512945320/scratchpad/fit1.json','w'))
