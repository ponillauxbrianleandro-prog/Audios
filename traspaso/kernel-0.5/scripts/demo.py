import sys,json,shutil
sys.path.insert(0,'/home/user/Audios/kernel')
from PIL import Image
from kernel_ai.pro3d import animacion as A, motor as M, realista as R
S='/tmp/claude-0/s/481512945320/scratchpad'; D='/home/user/Audios/demo/escena'
L=json.load(open('/home/user/Audios/kernel/kernel_ai/pro3d/escenas/bano_realista.json'))
G=json.load(open('/home/user/Audios/kernel/kernel_ai/pro3d/escenas/bano_explorador.json'))
r=A.renderizar_plano(G,S+'/anim',cuadros=48,muestras=24)
print(r['revision'])
shutil.copy(r['video'],D+'/explorador_plano.mp4')
shutil.copy(S+'/anim/plano_hoja.png',D+'/explorador_plano_hoja.png')
json.dump(r['revision'],open(D+'/explorador_plano_revision.json','w'),indent=1)
