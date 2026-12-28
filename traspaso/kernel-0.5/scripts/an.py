import sys,json
sys.path.insert(0,'/home/user/Audios/kernel')
from kernel_ai.pro3d import animacion as A
s=json.load(open(sys.argv[1]))
r=A.renderizar_plano(s,sys.argv[2],cuadros=int(sys.argv[3]),muestras=int(sys.argv[4]),escala=float(sys.argv[5]))
print(r['revision'],r['video'])
