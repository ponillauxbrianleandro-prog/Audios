import sys
sys.path.insert(0,'/home/user/Audios/kernel')
from kernel_ai.character.replica import report
R='/home/user/Audios/kernel/tests/fixtures/refs_usuario/img2_realista_revolver'
r=report.replicate_painted(R+'.jpg',R+'.boceto.json','/tmp/claude-0/s/554836258231/scratchpad/rt2',name='img2_realista',do_verify=False,fit_kwargs={'edge_repeats':()})
print(r['final']['personaje'])
