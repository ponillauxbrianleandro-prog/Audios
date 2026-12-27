import sys,tempfile,json
sys.path.insert(0,'/home/user/Audios/kernel')
from kernel_ai.style import resultado2 as R
F='/home/user/Audios/kernel/tests/fixtures/refs_usuario/'
d=R.generar(F+'img1_pixel_vaquera.jpg',F+'img3_pixel_soldado_logo.jpg','/home/user/Audios/demo/replica/resultado2',tempfile.mkdtemp())
print(d['sello_sin_la_imagen']['ok'], d['novedad']['ok'], d['proporciones']['ok'], d['novedad']['iou_con_cada_original'], d['novedad']['paleta']['por_colores'])
print({k:round(v['cambio_pct'],1) for k,v in d['salto_de_luz_entre_vecinos'].items()})
r=d['descriptores_espaciales_reservados']; print(round(r['R2_vs_A'],3),round(r['A_vs_soldado'],3))
