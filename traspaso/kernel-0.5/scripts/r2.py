import sys,json
sys.path.insert(0,'/home/user/Audios/kernel')
from kernel_ai.pro3d import realista as R
s=json.load(open(sys.argv[1])); s['muestras']=int(sys.argv[3])
d,s2,_=R.preparar(s); R.renderizar(d,s2,sys.argv[2])
