import sys,os
sys.path.insert(0,'/home/user/Audios/kernel')
from kernel_ai.pro3d import motor as M
from PIL import Image
S='/tmp/claude-0/s/481512945320/scratchpad'
M.dibujar(S+'/glb_celular/escena.glb',S+'/glb_celular/escena_godot.json',S+f'/refs/m.png',perfil='celular')
print(sys.argv[1], [Image.open(S+'/refs/m.png').convert('RGB').getpixel(q) for q in ((100,150),(60,350),(430,60))])
