"""Auditoría de superposiciones: el ratón (con la manzana) no debe solaparse con la fauna pequeña ni los insectos.
(Las oclusiones del escenario —hierba, troncos de primer plano— son intencionales.)  Uso: python3 check_overlap.py [paso]"""
import sys, os, itertools
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mouse
import numpy as np, skia
from common import *
import world, fx


def mask(fn, t):
    s = skia.Surface(int(W * SC), int(H * SC)); c = s.getCanvas(); c.scale(SC, SC)
    fn(c, t)
    return s.makeImageSnapshot().toarray(colorType=skia.kRGBA_8888_ColorType)[:, :, 3] > 40


def main(step=0.5):
    bad = 0
    for k in range(int(10 / step) + 1):
        t = min(k * step, 9.99)
        ms = {'raton': mask(mouse.render, t), 'mariposa': mask(world.butterfly, t), 'caracol': mask(world.snail, t),
              'mariquita': mask(world.ladybug, t), 'insectos': mask(world.insects, t)}
        for (a, ma), (b, mb) in itertools.combinations(ms.items(), 2):
            n = int((ma & mb).sum())
            if n > 150:
                bad += 1; print(f't={t:4.1f}s  {a} x {b}: {n} px')
    print('SIN SOLAPAMIENTOS' if not bad else f'{bad} solapamientos')


if __name__ == '__main__':
    main(float(sys.argv[1]) if len(sys.argv) > 1 else 0.5)
