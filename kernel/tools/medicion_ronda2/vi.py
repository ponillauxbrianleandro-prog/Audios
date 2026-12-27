import sys,tempfile,json
sys.path.insert(0,'/home/user/Audios/kernel')
from kernel_ai.style import resultado2 as R2
R='/home/user/Audios/kernel/tests/fixtures/refs_usuario/'
d=R2.vestir_imagen(R+'img1_pixel_vaquera.jpg',tempfile.mkdtemp(),tempfile.mkdtemp()); print(d['hecho'],d['ok'],d['compatibilidad']['relaciones'] if 'relaciones' in d['compatibilidad'] else d['compatibilidad'])
d=R2.vestir_imagen(R+'img3_pixel_soldado_logo.jpg',tempfile.mkdtemp(),tempfile.mkdtemp()); print(d['hecho'],d['motivo'])
