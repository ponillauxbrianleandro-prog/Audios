import sys,numpy as np,time
sys.path.insert(0,'/home/user/Audios/kernel')
from kernel_ai.character.replica import extras,pose,paint
m=extras._cargar('/home/user/Audios/demo/replica/img2_realista.replica.json.gz')
rig=pose.auto_rig(m); fd=pose.fondo_pintada(m)
print('0',pose.planos_pintada(m),flush=True)
for a in (3,6,10,18):
    for nm in ({"manga_derecha":a},{"manga_derecha":a,"manga_izquierda":-a}):
        t=time.time(); p=pose.posar(m,nm,rig=rig,fondo=fd); r=pose.planos_pintada(p); print(nm,round(r['pct'],2),r['planos_px'],round(time.time()-t),flush=True)
