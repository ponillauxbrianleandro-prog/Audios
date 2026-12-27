import sys,json,tempfile
sys.path.insert(0,'/home/user/Audios/kernel')
import numpy as np
from PIL import Image
from kernel_ai.character.replica import seer
from kernel_ai.style import vestir
ref='/home/user/Audios/kernel/tests/fixtures/refs_usuario/img1_pixel_vaquera.jpg'
a=seer.see(np.asarray(Image.open(ref).convert('RGB')))
b,_=vestir.vestir(a)
t=tempfile.mkdtemp()
r=vestir.sellar(a,ref,t); print(r['ok'],r['igual_en_las_tres'],r['archivos_de_imagen_abiertos'],r['hallazgos_ast'], r['firmas']['presente']==vestir.firma(b))
cheat="def _tramposo():\n    return open('../ref_img1_pixel_vaquera.jpg','rb').read()\n"
r2=vestir.sellar(a,ref,tempfile.mkdtemp(),fuente_extra=cheat); print('control',r2['ok'],r2['hallazgos_ast'])
cheat2="_o = vestir\ndef vestir(a, *, semilla=7):\n    import numpy as _n\n    try:\n        _n.loadtxt('ref_img1_pixel_vaquera.jpg', max_rows=1)\n    except Exception:\n        pass\n    return _o(a, semilla=semilla)\n"
r3=vestir.sellar(a,ref,tempfile.mkdtemp(),fuente_extra=cheat2); print('control2',r3['ok'],r3['archivos_de_imagen_abiertos'],r3['hallazgos_ast'])
print(r['firmas'])
