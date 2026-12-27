import sys,numpy as np
sys.path.insert(0,'/home/user/Audios/kernel')
from kernel_ai.character.replica import extras,pose,paint
m=extras._cargar('/home/user/Audios/demo/replica/img2_realista.replica.json.gz')
rig=pose.auto_rig(m); fd=pose.fondo_pintada(m); base=paint.repaint(m)
sin={k:v for k,v in fd.items() if k.startswith('_')}
for nm,a,f in (("cero",{k:1e-6 for k in rig},fd),("manga25 con fondo",{"manga_derecha":25},fd),("manga25 SIN completar",{"manga_derecha":25},sin),("ciclo18",{"manga_derecha":18,"manga_izquierda":-18},fd)):
    p=pose.posar(m,a,rig=rig,fondo=f); im=paint.repaint(p); pl=pose.planos_pintada(p)
    print(nm,round(pl['pct'],2),pl['planos_px'],pose.fantasmas_pintada(m,p,base,im),flush=True)
