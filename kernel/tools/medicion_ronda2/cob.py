import sys,numpy as np
sys.path.insert(0,'/home/user/Audios/kernel')
from PIL import Image
from kernel_ai.character.replica import seer
from kernel_ai.character.solid import capas
from kernel_ai.style import vestir
a=seer.see(np.asarray(Image.open('/home/user/Audios/kernel/tests/fixtures/refs_usuario/img1_pixel_vaquera.jpg').convert('RGB')))
b,_=vestir.vestir(a); m,ex=capas.construir(b)
P={"reposo":{}, "paso":{"thigh_L":20,"shin_L":-15,"thigh_R":-20,"upperarm_L":25,"forearm_L":15}, "inclinado":{"torso":12,"head":-8},
   "paso_adelante":{"pitch":{"thigh_L":30,"shin_L":-20,"upperarm_R":-30}}, "brazo_al_frente":{"pitch":{"upperarm_L":55,"forearm_L":30,"thigh_R":-20}}}
T0=capas.matrices(m,capas.pose_relativa(m,{}),ex); c0=capas.cobertura(m,T0,ex)
print('reposo',{k:round(v,3) for k,v in c0.items()})
for n,d in P.items():
    T=capas.matrices(m,capas.pose_relativa(m,d),ex); c=capas.cobertura(m,T,ex)
    Tf=dict(T); 
    for k in m.attach: Tf[k]=T0[k]
    cf=capas.cobertura(m,Tf,ex); pen=capas.penetraciones(m,T,ex)
    print(n,'min ratio',round(min(c[k]/max(1e-9,c0[k]) for k in c0 if c0[k]>=0.1),3),'congeladas',round(min(cf[k]/max(1e-9,c0[k]) for k in c0 if c0[k]>=0.1),3),'atraviesa',pen['atraviesa'],'invade',pen['invade'])
d={"upperarm_R":-35,"forearm_R":-70}
T=capas.matrices(m,capas.pose_relativa(m,d),ex); c=capas.cobertura(m,T,ex)
print({k:(round(c0[k],2),round(c[k],2)) for k in c0 if c0[k]>=0.1}); print({k:m.attach[k] for k in m.attach if 'upperarm_R' in k or 'forearm_R' in k})
