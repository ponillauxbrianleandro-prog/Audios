import sys,json,numpy as np,cv2
sys.path.insert(0,'/home/user/Audios/kernel')
from PIL import Image
from kernel_ai.character.replica import silueta
R='/home/user/Audios/kernel/tests/fixtures/refs_usuario/'
u8=np.asarray(Image.open(R+'img2_realista_revolver.jpg').convert('RGB')); sk=json.load(open(R+'img2_realista_revolver.boceto.json'))
mask,_=silueta.refine(u8,sk)
for seed in (0,1,7,123,999,5,42,2024):
    cv2.setRNGSeed(seed)
    r=silueta.medir(u8,sk,mask)
    print(seed, len(r['defectos_de_la_mascara']), r['sin_revisar_lista'], r['revisada']['media_px'])
