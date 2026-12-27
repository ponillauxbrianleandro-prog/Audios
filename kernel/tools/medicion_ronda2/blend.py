import sys,json
sys.path.insert(0,'/home/user/Audios/kernel')
from pathlib import Path
from kernel_ai.pro3d import blender
exe=blender.find(); print('blender',exe)
out=Path('/tmp/claude-0/s/554836258231/scratchpad/blend_out2')
params=dict(blender.QUALITY['rapida'],glb='/tmp/claude-0/s/554836258231/scratchpad/solid.glb',out=str(out),action='natural',fraction=0.0)
blender.execute(exe,params,progress=lambda f,m:print(round(f,2),m,flush=True))
print(sorted(p.name for p in out.glob('*.png')))
