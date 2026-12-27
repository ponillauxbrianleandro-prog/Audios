import sys,json
sys.path.insert(0,'/home/user/Audios/kernel')
from kernel_ai.character.solid import verdad as VD, capas
for pf in ('inflado','antropometrico'):
    r=VD.evaluar(lambda s,pf=pf: capas.construir(s, perfil=pf), cuerpo="hombre_robusto")
    print(pf,{a:(round(v['iou_traslacion_0'],3),round(v['sin_brazos']['iou_traslacion_0'],3)) for a,v in r['vistas'].items()})
    print('  ',{k:round(v['modelo_sobre_real'],2) for k,v in r['grosor_de_costado'].items()})
