import sys,tempfile,time
sys.path.insert(0,'/home/user/Audios/kernel')
from kernel_ai.character.replica import extras
t=time.time()
d=extras.poses('/home/user/Audios/demo/replica/img1_vaquera.replica.json',tempfile.mkdtemp()); print(d['tipo'],d['cuadros'],d['pose_cero_identica'],list((d['medidas'] or {}).keys())[:5],round(time.time()-t))
