import sys,numpy as np
sys.path.insert(0,'/home/user/Audios/kernel')
from PIL import Image
from kernel_ai.character.replica import extras,pose,paint
m=extras._cargar('/home/user/Audios/demo/replica/img2_realista.replica.json.gz')
rig=pose.auto_rig(m); fd=pose.fondo_pintada(m)
base=np.asarray(Image.open('/tmp/claude-0/s/554836258231/scratchpad/pz3_base.png'))
p=pose.posar(m,{"manga_derecha":25},rig=rig,fondo=fd); print(len(p['palette']))
im=paint.repaint(p); dd=(im!=base).any(-1); ys,xs=np.nonzero(dd); y0,y1,x0,x1=ys.min()-20,ys.max()+20,xs.min()-20,xs.max()+20
Image.fromarray(np.kron(np.concatenate([base[y0:y1,x0:x1],im[y0:y1,x0:x1]],1),np.ones((2,2,1),np.uint8))).save('/tmp/claude-0/s/554836258231/scratchpad/pz6_a.png')
print('sil colour',m['palette'][1])
cx,cy=x0+int(550/2/1)-0,y0+int(300/2)
for (px,py) in ((250,300),(280,200),(230,120)):
    X,Y=x0+(px-324)//2+ (324//2) if px>=324 else 0,0
sub=im[y0:y1,x0:x1]
for (px,py) in ((550,300),(560,100),(380,120)):
    print((px,py), sub[py//2,(px-324)//2])
for st in ('silueta','partes'):
    ss=[s for s in p['strokes'] if s['l']=='personaje' and s['st']==st]
    print(st,len(ss),[ (s['p'],s['c']) for s in ss if s['t']=='poly'][:12])
for nm,st in (('sil',('silueta',)),('silpartes',('silueta','partes'))):
    i2=paint.repaint(p,stages=st,only_layers=['personaje'])
    Image.fromarray(np.kron(i2[y0:y1,x0:x1],np.ones((2,2,1),np.uint8))).save(f'/tmp/claude-0/s/554836258231/scratchpad/pz6_{nm}.png')
