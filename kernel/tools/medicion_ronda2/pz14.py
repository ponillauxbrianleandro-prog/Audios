import sys,numpy as np
sys.path.insert(0,'/home/user/Audios/kernel')
from PIL import Image
from kernel_ai.character.replica import extras,pose,paint
m=extras._cargar('/home/user/Audios/demo/replica/img2_realista.replica.json.gz')
rig=pose.auto_rig(m); fd=pose.fondo_pintada(m); base=paint.repaint(m)
sin={k:v for k,v in fd.items() if k.startswith('_')}
mo=pose.mascaras(m)
for nm,a,f in ():
    p=pose.posar(m,a,rig=rig,fondo=f); im=paint.repaint(p); mp=pose.mascaras(p)
    for h in ("manos","revolver","manga_izquierda","manga_derecha"):
        vac=mo[h]&~mp[h]
        print(nm,h,'vacado',int(vac.sum()),'igual a la base (se quedó atrás)',int((vac&~(im!=base).any(-1)).sum()),flush=True)
    if nm=="a18": np.save('/tmp/claude-0/s/554836258231/scratchpad/p18.npy',im)
print('--- residuo (px vacados cuyo color sigue a <60 del original)')
for nm,a,f in (("a18",{"manga_derecha":18,"manga_izquierda":-18},fd),("a18 sin",{"manga_derecha":18,"manga_izquierda":-18},sin)):
    p=pose.posar(m,a,rig=rig,fondo=f); im=paint.repaint(p) if nm!="a18" else np.load('/tmp/claude-0/s/554836258231/scratchpad/p18.npy'); mp=pose.mascaras(p)
    d=np.abs(im.astype(int)-base.astype(int)).sum(-1)
    tot=0; vt=0
    for h in ("manos","revolver"):
        vac=mo[h]&~mp[h]&~mo["cara"]&~mo["pelo_y_orejas"]; vt+=int(vac.sum()); tot+=int((vac&(d<60)).sum())
    print(nm,'vacado',vt,'residuo',tot,flush=True)
