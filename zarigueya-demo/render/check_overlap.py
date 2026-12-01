"""Auditoría de superposiciones: dibuja cada actor solo, en una máscara, y reporta cuántos píxeles se solapan.
Uso: python3 check_overlap.py [paso_en_segundos]   (por defecto 0.5)
Superposiciones esperadas/intencionales: ninguna entre actores. Los objetos de escenario pueden pasar delante
solo si es a propósito (troncos de primer plano en los bordes)."""
import sys, os, itertools
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, skia
from common import *
import opossum, fauna, fx, scene


def mask(fn, t):
    s = skia.Surface(int(W * SC), int(H * SC))
    c = s.getCanvas(); c.scale(SC, SC)
    fn(c, t)
    a = s.makeImageSnapshot().toarray(colorType=skia.kRGBA_8888_ColorType)[:, :, 3]
    return a > 40


def main(step=0.5):
    bad = 0
    for k in range(int(10 / step) + 1):
        t = min(k * step, 9.99)
        cam = opossum.cam_at(t)
        ms = {'zarigueya': mask(lambda c, t: opossum.render(c, t), t),
              'buho': mask(lambda c, t: fauna.owl(c, t, cam), t),
              'mapache': mask(lambda c, t: fauna.raccoon(c, t, cam), t),
              'insectos': mask(lambda c, t: fx.insects(c, t, cam), t)}
        for (a, ma), (b, mb) in itertools.combinations(ms.items(), 2):
            n = int((ma & mb).sum())
            if n > 200:
                bad += 1
                print(f't={t:4.1f}s  {a} x {b}: {n} px solapados')
    print('SIN SOLAPAMIENTOS' if not bad else f'{bad} solapamientos')


if __name__ == '__main__':
    main(float(sys.argv[1]) if len(sys.argv) > 1 else 0.5)
