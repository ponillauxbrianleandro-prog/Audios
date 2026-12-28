import sys,json
sys.path.insert(0,'/home/user/Audios/kernel')
from kernel_ai.pro3d import motor as M
s=json.load(open('/home/user/Audios/kernel/kernel_ai/pro3d/escenas/bano_realista.json'))
S='/tmp/claude-0/s/481512945320/scratchpad'
for p in ('pc','celular'):
    glb,js=M.exportar(s,S+'/glb_'+p,perfil=p)
    print(p, round(glb.stat().st_size/1e6,1),'MB', M.dibujar(glb,js,f'{S}/refs/gd_{p}.png',perfil=p))
