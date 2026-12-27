import sys,json
sys.path.insert(0,'/home/user/Audios/kernel')
import numpy as np
from PIL import Image
from kernel_ai.character import mesh3d
from kernel_ai.character.replica import seer
from kernel_ai.character.solid import capas
from kernel_ai.style import vestir
R='/home/user/Audios/kernel/tests/fixtures/refs_usuario/'
a=seer.see(np.asarray(Image.open(R+'img1_pixel_vaquera.jpg').convert('RGB')))
b,_=vestir.vestir(a); m,ex=capas.construir(b)
L=next(l for l in b.layers if l.name=='personaje'); ref=L.idx>=0
T=capas.matrices(m,capas.pose_relativa(m,{}),ex)
rgb,al=mesh3d.render(m,T,size=(109,283),offset=(0,0),yaw=0.0,mode='3d2d',supersample=2)
iou=((al>.5)&ref).sum()/((al>.5)|ref).sum(); print('IoU frente',round(float(iou),4), 'extra', int(((al>.5)&~ref).sum()),'faltan',int((~(al>.5)&ref).sum()))
# diferencia de color en la silueta común
img=vestir.render(b)/255.0
both=(al>.5)&ref; dE=np.abs(rgb-img)[both].mean(); print('dif media RGB',round(float(dE),4))
bg=np.array([70,72,92],np.uint8)
def comp(rgb,al): return (rgb*255*al[...,None]+bg*(1-al[...,None])).astype(np.uint8)
S=2.2
frames=[]
for nombre,d,yaw in (('frente',{},0),('3/4',{},35),('costado',{},90),('espalda',{},180)):
    T=capas.matrices(m,capas.pose_relativa(m,d),ex); r,al=mesh3d.render(m,T,size=(109,283),offset=(0,0),yaw=yaw,mode='3d2d',supersample=2,zoom=1.0); frames.append(comp(r,al))
for nombre,d in (('paso',{'thigh_L':20,'shin_L':-15,'thigh_R':-20,'upperarm_L':25,'forearm_L':15}),('brazo_cruzado',{'upperarm_R':-35,'forearm_R':-70})):
    T=capas.matrices(m,capas.pose_relativa(m,d),ex); T2,inf=capas.resolver(m,T,ex); print(nombre,inf)
    r,al=mesh3d.render(m,T2,size=(109,283),offset=(0,0),yaw=25,mode='3d2d',supersample=2); frames.append(comp(r,al))
sheet=np.concatenate(frames,1); Image.fromarray(np.kron(sheet,np.ones((2,2,1),np.uint8))).save('/home/user/Audios/demo/replica/solido/vistas_y_poses.png')
rep=capas.informe(m,ex); bad=[k for k,v in rep.items() if v['texels'] and (v['vacios']>0.02 or v['blancos']>0)]
json.dump({'iou_frente_vs_2d':float(iou),'piezas':{k:v for k,v in ex['piezas'].items()},'inferidas_bajo_ropa':ex['inferidas_bajo_ropa'],'texturas_malas':bad,'texturas':rep,
 'penetraciones':{n:capas.penetraciones(m,capas.matrices(m,capas.pose_relativa(m,d),ex),ex) for n,d in (('reposo',{}),('paso',{'thigh_L':20,'shin_L':-15,'thigh_R':-20,'upperarm_L':25,'forearm_L':15}),('inclinado',{'torso':12,'head':-8,'upperarm_R':20}),('brazo_cruzado',{'upperarm_R':-35,'forearm_R':-70}))}},
 open('/home/user/Audios/demo/replica/solido/solido.json','w'),indent=1,default=float)
print('texturas malas',bad)
T=capas.matrices(m,capas.pose_relativa(m,{}),ex); r,al=mesh3d.render(m,T,size=(109,283),offset=(0,0),yaw=0.0,mode='3d2d',supersample=1)
falt=ref&~(al>.5); ys,xs=np.nonzero(falt); print('faltan por fila', np.bincount(ys//20)[:15], 'sin parte', int((ref&(b.parts<0)).sum()))
vis=np.zeros(ref.shape+(3,),np.uint8); vis[ref]=(80,80,80); vis[al>.5]=(0,160,0); vis[falt]=(255,0,0)
Image.fromarray(np.kron(vis[10:215],np.ones((3,3,1),np.uint8))).save('/tmp/claude-0/s/554836258231/scratchpad/faltan.png')
for off in (0.0,0.25,0.5,0.75,1.0):
    T=capas.matrices(m,capas.pose_relativa(m,{}),ex); r,al=mesh3d.render(m,T,size=(109,283),offset=(off,off),yaw=0.0,mode='3d2d',supersample=1)
    print('offset',off,'IoU',round(float(((al>.5)&ref).sum()/((al>.5)|ref).sum()),4))
