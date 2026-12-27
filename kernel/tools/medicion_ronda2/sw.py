import sys
sys.path.insert(0,'/home/user/Audios/kernel')
from kernel_ai.character.solid import verdad as VD, capas
for op in (0.18,):
  for oc in (0.33,):
    capas.OFF_PIERNA,capas.OFF_CABEZA=op,oc
    r=VD.evaluar(lambda s: capas.construir(s, perfil="antropometrico"), cuerpo="hombre_robusto")
    print(op,oc,{a:round(v['iou_traslacion_0'],3) for a,v in r['vistas'].items() if a in(45,90)},flush=True)
