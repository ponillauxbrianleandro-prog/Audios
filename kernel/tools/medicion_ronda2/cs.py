import sys,numpy as np,json
sys.path.insert(0,'/home/user/Audios/kernel')
from PIL import Image
from kernel_ai.character.replica import seer
from kernel_ai.style import resultado2 as R
F='/home/user/Audios/kernel/tests/fixtures/refs_usuario/'
for f in ('img1_pixel_vaquera.jpg','img3_pixel_soldado_logo.jpg'):
    s=seer.see(np.asarray(Image.open(F+f).convert('RGB')))
    try: c=R.compatible(s); print(f,json.dumps({k:c[k] for k in ('ok','motivo','relaciones','escala','anclas')},default=float)[:700])
    except Exception as e: print(f,'ERR',repr(e)[:200], s.part_names)
