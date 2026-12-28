import sys,json
sys.path.insert(0,'/home/user/Audios/kernel')
from kernel_ai.pro3d import anatomia as A, realista as R
f='/home/user/Audios/kernel/kernel_ai/pro3d/escenas/bano_realista.json'
s=json.load(open(f)); a=A.cargar(); cam=R.camara(a,s)
aj=A.ajustar(a,s['puntos'],cam,yaw0=s['giro_inicial_rad'],inicial=s['pose_inicial'],manos_juntas=True)
r=A.ajustar_cara(a,s['puntos_cara'],cam,aj['pose'],aj['root'],aj['root_t'])
print(r['rms_inicial_px'],'->',r['rms_px']); print(r['error_px']); print(r['rasgos']); print({k:[round(x,2) for x in v] for k,v in r['expresion'].items()})
if len(sys.argv)>1:
    for g in (f,'/home/user/Audios/kernel/tests/fixtures/refs_usuario/img2_realista.escena.json'):
        j=json.load(open(g)); j['rasgos']=r['rasgos']; j['expresion']=r['expresion']; json.dump(j,open(g,'w'),indent=1,ensure_ascii=False)
