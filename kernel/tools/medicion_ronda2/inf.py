import sys,numpy as np
sys.path.insert(0,'/home/user/Audios/kernel')
from kernel_ai.character.solid import verdad as VD, capas
res={}
for pf in ('inflado','antropometrico'):
    r=VD.informe(lambda s,pf=pf: capas.construir(s, perfil=pf)); res[pf]=r
    print(pf,{a:round(float(np.mean([r[c]['vistas'][a]['iou_traslacion_0'] for c in r])),3) for a in r['hombre']['vistas']}, 'min90',round(min((r[c]['vistas'].get(90) or r[c]['vistas'].get('90'))['iou_traslacion_0'] for c in r),3))
