import sys,tempfile,json,time
sys.path.insert(0,'/home/user/Audios/kernel')
from kernel_ai.character.replica import extras
R='/home/user/Audios/kernel/tests/fixtures/refs_usuario/'
t=time.time()
d=extras.solido(R+'img1_pixel_vaquera.jpg',tempfile.mkdtemp()); print(d.get('hecho'),d.get('motivo'),round(time.time()-t))
