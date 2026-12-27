import sys
sys.path.insert(0,'/home/user/Audios/kernel')
from kernel_ai.character.solid import verdad as VD
for n in ("hombre","mujer"):
    s=VD.secciones(VD.cargar(n))
    for k in ("leg_l","foot_l"):
        if k in s: print(n,k,[(r['altura'],r['z_centro'],r['prof']) for r in s[k]][::2])
    print(n,list(s))
