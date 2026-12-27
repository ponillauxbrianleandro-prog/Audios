import sys,tempfile,json
sys.path.insert(0,'/home/user/Audios/kernel')
from kernel_ai.style import resultado2 as vestir
R='/home/user/Audios/kernel/tests/fixtures/refs_usuario/'
d=vestir.generar(R+'img1_pixel_vaquera.jpg',R+'img3_pixel_soldado_logo.jpg','/home/user/Audios/demo/replica/resultado2',tempfile.mkdtemp())
print({k:d[k] for k in ('distancia_de_estilo_resultado_a_A','distancia_de_estilo_resultado_a_soldado','distancia_de_estilo_A_a_soldado')})
print(d['proporciones']['maxima'],d['proporciones']['ok'],d['novedad']['ok'],d['novedad']['iou_con_cada_original'],d['novedad']['paleta']['por_original'],d['control_negativo_solo_recoloreado'],d['sello_sin_la_imagen']['ok'])
