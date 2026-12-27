import sys,time
sys.path.insert(0,'/home/user/Audios/kernel')
import numpy as np
from PIL import Image
from kernel_ai.character import mesh3d
from kernel_ai.character.replica import seer
from kernel_ai.character.solid import capas
from kernel_ai.style import vestir
R='/home/user/Audios/kernel/tests/fixtures/refs_usuario/'
a=seer.see(np.asarray(Image.open(R+'img1_pixel_vaquera.jpg').convert('RGB')))
b,_=vestir.vestir(a)
t=time.time(); m,ex=capas.construir(b); print('build',round(time.time()-t,1),{k:v for k,v in ex.items() if not k.startswith('_')})
T=capas.matrices(m,capas.pose_relativa(m,{}))
t=time.time()
outs=[]
for yaw in (0,35,90,180):
    rgb,al=mesh3d.render(m,T,size=(220,300),offset=(-5,-12),yaw=yaw,mode='3d2d',supersample=2)
    outs.append((np.dstack([rgb,al])*255).astype(np.uint8))
print('render',round(time.time()-t,1))
bg=np.full((300,220,3),(70,72,92),np.uint8)
row=[(o[...,:3]*(o[...,3:]/255.0)+bg*(1-o[...,3:]/255.0)).astype(np.uint8) for o in outs]
Image.fromarray(np.concatenate(row,1)).save('/tmp/claude-0/s/554836258231/scratchpad/solid1.png')
print(capas.penetraciones(m,T,ex))
for nombre,d in (('reposo',{}),('brazo_cruzado',{'upperarm_R':-35,'forearm_R':-70}),('paso',{'thigh_L':20,'shin_L':-15,'thigh_R':-20,'upperarm_L':25,'forearm_L':15}),('inclinado',{'torso':12,'head':-8,'upperarm_R':20})):
    T=capas.matrices(m,capas.pose_relativa(m,d),ex); print(nombre,capas.penetraciones(m,T,ex)['atraviesa'],capas.penetraciones(m,T,ex)['invade'])
# control negativo: ropa SIN espacio ni grosor (cáscara pegada al cuerpo, se hunde)
m2,ex2=capas.construir(b,espacio=-3.0,grosor=0.0)
T=capas.matrices(m2,capas.pose_relativa(m2,{})); print('control (espacio -3)',capas.penetraciones(m2,T,ex2)['atraviesa'])
import time
for nombre,d in (('brazo_cruzado',{'upperarm_R':-35,'forearm_R':-70}),('paso',{'thigh_L':20,'shin_L':-15,'thigh_R':-20,'upperarm_L':25,'forearm_L':15}),('inclinado',{'torso':12,'head':-8,'upperarm_R':20})):
    T=capas.matrices(m,capas.pose_relativa(m,d),ex); t=time.time(); T2,inf=capas.resolver(m,T,ex); print(nombre,'resolver',round(time.time()-t,1),'s',inf['restante'],inf['sin_resolver'],{k:round(v,1) for k,v in inf['desplazamientos'].items()})
