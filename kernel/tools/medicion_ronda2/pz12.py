import sys,numpy as np,time
sys.path.insert(0,'/home/user/Audios/kernel')
from kernel_ai.character.replica import extras,pose,paint
m=extras._cargar('/home/user/Audios/demo/replica/img2_realista.replica.json.gz')
rig=pose.auto_rig(m); fd=pose.fondo_pintada(m); base=paint.repaint(m)
for a in (3,6,10,18):
    ang={"manga_derecha":a,"manga_izquierda":-a}
    p=pose.posar(m,ang,rig=rig,fondo=fd); im=paint.repaint(p); d=(im!=base).any(-1)
    mo=pose.mascaras(m); mp=pose.mascaras(p)
    union=np.zeros(d.shape,bool)
    for n in ang:
        union|=mo[n]|mp[n]
        for h in ("manos","revolver"):
            union|=mo[h]|mp[h]
    print(a,'cambian',int(d.sum()),'fuera de las partes que se mueven',int((d&~union).sum()),flush=True)
