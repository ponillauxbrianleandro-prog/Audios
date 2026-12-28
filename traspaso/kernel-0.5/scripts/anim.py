import sys,json,shutil,copy,numpy as np
sys.path.insert(0,'/home/user/Audios/kernel')
from PIL import Image, ImageDraw
from kernel_ai.pro3d import animacion as A, motor as M, realista as R
from kernel_ai.core import perfiles as P
from kernel_ai.learning import desvanecido as D
from kernel_ai.pro3d import entrenar as E
S='/tmp/claude-0/s/481512945320/scratchpad'; OUT='/home/user/Audios/demo/escena'; K='/home/user/Audios/kernel'
L=json.load(open(K+'/kernel_ai/pro3d/escenas/bano_realista.json'))
comp=json.load(open(K+'/kernel_ai/pro3d/escenas/bano_explorador.json'))
r=A.renderizar_plano(comp,S+'/anim2',cuadros=48,muestras=24)
print(r['revision'])
shutil.copy(r['video'],OUT+'/explorador_plano.mp4'); shutil.copy(S+'/anim2/plano_hoja.png',OUT+'/explorador_plano_hoja.png')
json.dump(r['revision'],open(OUT+'/explorador_plano_revision.json','w'),indent=1)
