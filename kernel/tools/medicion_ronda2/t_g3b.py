import sys,json,time
sys.path.insert(0,'/home/user/Audios/kernel')
import numpy as np
from PIL import Image
from kernel_ai.character.replica import silueta, pintado, paint, model as M
R='/home/user/Audios/kernel/tests/fixtures/refs_usuario/img2_realista_revolver'
u8=np.asarray(Image.open(R+'.jpg').convert('RGB')); sk=json.load(open(R+'.boceto.json'))
mask,_=silueta.refine(u8,sk)
crop=(slice(5,175),slice(335,505))
img=np.ascontiguousarray(u8[crop]); m=np.ascontiguousarray(mask[crop])
def run(label, passes=None, rep=None):
    t=time.time()
    kw={}
    if passes: kw['passes']=passes
    if rep is not None: kw['final_repeats']=rep
    model,h=pintado.fit(img,m,**kw)
    out=paint.repaint(model); f=pintado.measure(out,img,m)
    v=M.visible_stats(model)
    print('%-26s n=%6d ssim %.3f dE %.2f tex %.2f  lt3 %.2f ge8 %.2f  %.0fs'%(label,len(model['strokes']),f['personaje']['ssim'],f['personaje']['de_mean'],f['personaje']['textura'],v['ancho_lt3'],v['ancho_ge8'],time.time()-t),flush=True)
run('base')
P=pintado.PASSES
longer=tuple((s,R_,T,a,tx,ml*2.0) for s,R_,T,a,tx,ml in P)
run('largos x2 en pasadas',passes=longer)
R_=pintado.FINAL_REPEATS
run('solo repeticiones 0.7+',rep=tuple(x for x in R_ if x[0]>=0.6))
