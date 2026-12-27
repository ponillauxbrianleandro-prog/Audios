import sys
sys.path.insert(0,'/home/user/Audios/kernel')
from kernel_ai.character.solid import verdad as VD, capas
for k in (1.0,1.8,2.4):
  for pf in ('inflado','antropometrico'):
    r=VD.evaluar(lambda s,pf=pf: capas.construir(s, perfil=pf), cuerpo="hombre_robusto", deformar=(lambda m,k=k: VD.cabezona(m,k)))
    print(k,pf,{a:round(v['iou_traslacion_0'],3) for a,v in r['vistas'].items() if a in (60,90)},'cabeza m/r',round(r['grosor_de_costado']['cabeza']['modelo_sobre_real'],2),flush=True)
