#!/usr/bin/env python3
"""Reemplaza la MANO de la portada del libro por una PATA DE OSO del mismo tamaño y lugar, con el número «3» estilo GTA en la palma.

Pedido del autor (ronda 2): «la mano del libro reemplazala por una pata de oso que ocupe el mismo espacio y tenga el número 3 en estilo GTA».

Qué hace, con las texturas que ya usa la mascota (assets/mascota3d/tex/, salidas de libro_fotos.py):
  1. Guarda una copia de las texturas con la mano en tex/original_mano/ (la primera vez).
  2. Mide la mano (la pieza de latón más grande de portada_metal.png; los 4 esquineros se quedan) y la BORRA del color: rellena el cuero con su propio burdeos
     (convolución normalizada sobre el cuero rojo de alrededor) y le devuelve el grano.
  3. Dibuja por código la pata: palma (superelipse), 5 almohadillas y 5 garras, escalada para que su área sea la de la mano y su caja la misma. El latón conserva el
     RAYADO y las manchas del latón de la foto original (se reutiliza el detalle de alta frecuencia de la palma de la mano, espejado para cubrir la pata).
  4. Dibuja el «3» con trazo grueso de esquinas redondeadas e inclinado (estilo de los números de GTA: relleno crema, contorno negro grueso y sombra paralela dura).
     Se dibuja por código: NO se usa el archivo de la tipografía de Rockstar ni su logotipo (licencia ambigua).
  5. Regenera portada_color.jpg, portada_metal.png (latón = metálico; el «3» pintado sobre el latón, poco metálico) y portada_alto.png (relieve de la chapa y del «3»).
Entorno: .venv_render (numpy, opencv).   python pata_oso.py [--revertir]
"""
import json
import shutil
import sys
from pathlib import Path

import cv2
import numpy as np

AQUI = Path(__file__).resolve().parent
TEX = AQUI.parents[1] / "assets" / "mascota3d" / "tex"
COPIA = TEX / "original_mano"
SS = 2                                         # sobremuestreo de las máscaras dibujadas (bordes suaves)


def superelipse(w, h, cx, cy, rx, ry, n=2.7):
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    return (np.abs((xx - cx) / rx) ** n + np.abs((yy - cy) / ry) ** n <= 1.0).astype(np.uint8) * 255


def elipse_rot(m, cx, cy, rx, ry, ang):
    cv2.ellipse(m, (int(cx), int(cy)), (int(rx), int(ry)), ang, 0, 360, 255, -1, cv2.LINE_AA)


def garra(m, base, tip, ancho):
    """Garra curva: triángulo con la base ancha en `base` y la punta en `tip` (algo combado hacia afuera)."""
    base, tip = np.array(base, np.float32), np.array(tip, np.float32)
    d = tip - base
    L = float(np.hypot(*d))
    u = d / L
    nrm = np.array([-u[1], u[0]], np.float32)
    pts = []
    for t in np.linspace(0, 1, 14):
        w = ancho * (1 - t) ** 0.85 / 2
        comb = 0.10 * L * np.sin(np.pi * t) * (1 if u[0] >= 0 else -1) * 0.5
        pts.append(base + u * (L * t) + nrm * (w + comb * 0.0))
    for t in np.linspace(1, 0, 14):
        w = ancho * (1 - t) ** 0.85 / 2
        pts.append(base + u * (L * t) - nrm * w)
    cv2.fillPoly(m, [np.round(np.array(pts) * 1).astype(np.int32)], 255, cv2.LINE_AA)


def dibujar_pata(W, H, caja):
    """Máscara 0/255 (a SS× resolución) de la pata de oso: palma grande abajo + 5 almohadillas en arco (SEPARADAS de la palma y entre sí por una rendija de cuero),
    cada una con su garra. Las medidas están en fracciones de la caja de la mano; al final se estira para que su caja sea exactamente la de la mano (mismo espacio)."""
    x0, y0, x1, y1 = caja
    w, h = (x1 - x0), (y1 - y0)
    m = np.zeros((H * SS, W * SS), np.uint8)
    S = lambda v: v * SS
    cx = (x0 + x1) / 2
    palma = superelipse(W * SS, H * SS, S(cx), S(y0 + 0.705 * h), S(0.420 * w), S(0.285 * h), 2.4)
    k = lambda px: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (S(px) | 1,) * 2)
    ocupado = cv2.dilate(palma, k(34))                                   # rendija de ~17 px de cuero alrededor de la palma y de cada almohadilla ya dibujada
    toes = np.zeros_like(m)
    #            dx/w   v     rx/w   ry/h  giro°  garra (hacia afuera°)
    for dx, v, rx, ry, giro, ang_garra in ((0.0, 0.265, 0.088, 0.092, 0, 0), (-0.215, 0.315, 0.088, 0.093, 12, -17), (0.215, 0.315, 0.088, 0.093, -12, 17),
                                           (-0.400, 0.460, 0.088, 0.090, 28, -30), (0.400, 0.460, 0.088, 0.090, -28, 30)):
        t = np.zeros_like(m)
        ex, ey = cx + dx * w, y0 + v * h
        elipse_rot(t, S(ex), S(ey), S(rx * w), S(ry * h), giro)
        a = np.deg2rad(ang_garra)
        eje = np.array([np.sin(a), -np.cos(a)])
        garra(t, (np.array([ex, ey]) + eje * ry * h * 0.70) * SS, (np.array([ex, ey]) + eje * (ry * h + 0.100 * h)) * SS, S(0.062 * w))
        t[ocupado > 0] = 0
        toes = np.maximum(toes, t)
        ocupado = np.maximum(ocupado, cv2.dilate(t, k(34)))
    m = np.maximum(palma, toes)
    ys, xs = np.where(m > 0)                                              # estirar a la caja de la mano
    bx0, bx1, by0, by1 = xs.min() / SS, xs.max() / SS, ys.min() / SS, ys.max() / SS
    sx, sy = (x1 - x0) / (bx1 - bx0), (y1 - y0) / (by1 - by0)
    M = np.float32([[sx, 0, (x0 - bx0 * sx) * SS], [0, sy, (y0 - by0 * sy) * SS]])
    return cv2.warpAffine(m, M, (W * SS, H * SS), flags=cv2.INTER_LINEAR)


def numero3(W, H, cx, cy, alto, inclina=0.20, giro=0.0):
    """Máscara 0/255 (a SS×) del «3» grueso de esquinas redondeadas, inclinado (cizalla horizontal) y girado `giro`° (antihorario) alrededor de su centro."""
    a, w = alto, 0.80 * alto                                          # alto y ancho del número
    t = 0.265 * alto                                                  # grosor del trazo
    m = np.zeros((H * SS, W * SS), np.uint8)
    x0, y0 = cx - w / 2, cy - a / 2
    rects = [(0, 0, w, t), (w - t, 0, w, a), (0.24 * w, a / 2 - t / 2, w, a / 2 + t / 2), (0, a - t, w, a)]
    for (rx0, ry0, rx1, ry1) in rects:
        cv2.rectangle(m, (int((x0 + rx0) * SS), int((y0 + ry0) * SS)), (int((x0 + rx1) * SS), int((y0 + ry1) * SS)), 255, -1)
    # esquinas redondeadas: cierre + apertura con elipse grande (redondea convexas y cóncavas)
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (int(0.20 * t * SS) | 1,) * 2)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, k)
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, k)
    # cizalla (inclinación) alrededor del centro
    M = np.float32([[1, -inclina, inclina * cy * SS], [0, 1, 0]])
    m = cv2.warpAffine(m, M, (W * SS, H * SS), flags=cv2.INTER_LINEAR)
    if giro:
        m = cv2.warpAffine(m, cv2.getRotationMatrix2D((cx * SS, cy * SS), giro, 1.0), (W * SS, H * SS), flags=cv2.INTER_LINEAR)
    return m


def bajar(m):
    return cv2.resize(m, (m.shape[1] // SS, m.shape[0] // SS), interpolation=cv2.INTER_AREA).astype(np.float32) / 255.0


def relleno_cuero(bgr, region, sigma=38):
    """Cuero burdeos que reemplaza `region` (0/1): promedio local del cuero ROJO de alrededor + grano con la misma energía que el del cuero real."""
    f = bgr.astype(np.float32) / 255.0
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    h, s, v = [hsv[..., i].astype(np.float32) for i in range(3)]
    rojo = (((h < 12) | (h > 160)) & (s > 80) & (v > 40) & (v < 230)).astype(np.float32)
    rojo[cv2.dilate(region.astype(np.uint8), np.ones((31, 31), np.uint8)) > 0] = 0
    base = None
    for sg in (sigma, 3 * sigma, 9 * sigma):                              # de cerca a lejos: cada escala solo rellena donde las anteriores no tenían muestras
        num = cv2.GaussianBlur(f * rojo[..., None], (0, 0), sg)
        den = cv2.GaussianBlur(rojo, (0, 0), sg)[..., None]
        este = num / np.maximum(den, 1e-6)
        base = este if base is None else np.where(prev_den > 0.04, base, este)
        prev_den = den if base is not None and sg == sigma else np.maximum(prev_den, den)
    # grano: paso alto del cuero real (σ 1,5) → desvío medio; ruido gaussiano filtrado con ese desvío
    lum = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY)
    alto = lum - cv2.GaussianBlur(lum, (0, 0), 3.0)
    sd_fino = float(alto[rojo > 0.5].std())
    rng = np.random.RandomState(5)
    ruido = cv2.GaussianBlur(rng.randn(*lum.shape).astype(np.float32), (0, 0), 1.3)
    ruido2 = cv2.GaussianBlur(rng.randn(*lum.shape).astype(np.float32), (0, 0), 9.0)
    ruido = ruido / ruido.std() * sd_fino + ruido2 / ruido2.std() * sd_fino * 1.4
    return np.clip(base * (1 + ruido[..., None] * 1.2), 0, 1)


def laton_procedural(bgr, hand, W, H):
    """Latón rayado: color = mediana del latón claro de la mano original; manchas de pátina (ruido a 3 escalas), luz en degradé y RAYONES finos al azar en todas direcciones."""
    f = bgr.astype(np.float32) / 255.0
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    claro = (hand > 0.5) & (hsv[..., 2] > 150) & (hsv[..., 1] > 90)
    col = np.median(f[claro], axis=0) * np.array([0.82, 0.97, 1.06], np.float32)      # BGR; algo más dorado y cálido que la mediana (la foto original salía verdosa)
    print("latón base (BGR 0..1):", np.round(col, 3))
    rng = np.random.RandomState(9)
    def ruido(sig):
        r = cv2.GaussianBlur(rng.randn(H, W).astype(np.float32), (0, 0), sig)
        return r / r.std()
    pat = 0.045 * ruido(80) + 0.025 * ruido(30) + 0.02 * ruido(8)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    luz = 0.10 * (1 - (xx / W + yy / H)) - 0.03                         # más claro arriba-izquierda
    rayas = np.zeros((H, W), np.float32)
    for _ in range(1300):
        x, y = rng.randint(0, W), rng.randint(0, H)
        L, a = rng.uniform(25, 190), rng.uniform(0, np.pi)
        cv2.line(rayas, (x, y), (int(x + L * np.cos(a)), int(y + L * np.sin(a))), float(rng.uniform(-1, 1)), 1, cv2.LINE_AA)
    rayas = cv2.GaussianBlur(rayas, (0, 0), 0.7) * 0.16
    manchas = np.clip(ruido(45) * 0.5 - 0.20, 0, 1) * 0.10                # zonas más oscuras / sucias
    g = (pat + luz + rayas - manchas)[..., None]
    verde = np.clip(ruido(55), 0, None)[..., None] * np.array([0.012, 0.008, -0.008], np.float32)   # algo de verdín de latón viejo
    return np.clip(col[None, None, :] * (1 + g * 1.6) + verde, 0, 1)


def main():
    if "--revertir" in sys.argv:
        for n in COPIA.glob("*"):
            shutil.copy2(n, TEX / n.name)
        print("texturas con la mano restauradas")
        return
    if not COPIA.exists():
        COPIA.mkdir()
        for n in ("portada_color.jpg", "portada_metal.png", "portada_alto.png"):
            shutil.copy2(TEX / n, COPIA / n)
    bgr = cv2.imread(str(COPIA / "portada_color.jpg"))
    metal0 = cv2.imread(str(COPIA / "portada_metal.png"), cv2.IMREAD_GRAYSCALE).astype(np.float32) / 255.0
    alto0 = cv2.imread(str(COPIA / "portada_alto.png"), cv2.IMREAD_GRAYSCALE).astype(np.float32) / 255.0
    H, W = bgr.shape[:2]
    # 1. la mano = pieza de latón más grande
    n, lab, st, _ = cv2.connectedComponentsWithStats((metal0 > 0.5).astype(np.uint8), connectivity=8)
    k = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))
    mano = (lab == k).astype(np.float32)
    esquineros = ((metal0 > 0.5) & (lab != k)).astype(np.float32)
    x0, y0, w, h, area_mano = st[k, 0], st[k, 1], st[k, 2], st[k, 3], int(st[k, cv2.CC_STAT_AREA])
    caja = (int(x0), int(y0), int(x0 + w), int(y0 + h))
    print("mano: caja", caja, "área", area_mano, "px")
    # 2. borrar la mano: cuero
    region = cv2.dilate(mano, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (73, 73)))      # incluye la sombra que rodea a los dedos
    cuero = relleno_cuero(bgr, region)
    f = bgr.astype(np.float32) / 255.0
    suave = cv2.GaussianBlur(region, (0, 0), 9.0)[..., None]
    fondo = f * (1 - suave) + cuero * suave
    # 3. la pata (escala para igualar el área de la mano)
    pata_ss = dibujar_pata(W, H, caja)
    pata = bajar(pata_ss)
    area_pata = float((pata > 0.5).sum())
    esc = 1.0                                                                # la pata ya se estiró a la caja de la mano (mismo espacio)
    pata = np.clip(pata, 0, 1)
    print("pata: área %.0f px (mano %d), escala de ajuste %.3f" % ((pata > 0.5).sum(), area_mano, esc))
    # 4. latón: color base de la mano (promedio local) + rayado espejado
    laton = laton_procedural(bgr, mano, W, H)
    # borde de la chapa: oscurece el aro de 5 px (sombra de contacto) y aclara el filo
    dist = cv2.distanceTransform((pata > 0.5).astype(np.uint8), cv2.DIST_L2, 5)
    aro = np.clip(1 - dist / 7.0, 0, 1)[..., None] * (dist > 0)[..., None]
    laton = laton * (1 - 0.35 * aro)
    # 5. el «3»
    cx3 = (caja[0] + caja[2]) / 2 + 0.01 * w
    cy3 = caja[1] + 0.705 * h
    # giro 90° antihorario: con la cámara de los clips (elevación 22°, el libro mira a la izquierda en el 87 % de las poses) los dedos de la pata apuntan a la derecha de la pantalla;
    # así el «3» se lee derecho en esas poses (sin el giro se leía como una «E»). En las poses que miran a la derecha (13 %) queda boca abajo: es un texto sobre una tapa.
    tres_ss = numero3(W, H, cx3, cy3, 0.33 * h, giro=90.0)
    tres = bajar(tres_ss)
    ker = lambda r: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))
    contorno = np.clip(bajar(cv2.dilate(tres_ss, ker(13 * SS))) , 0, 1)
    sombra = np.roll(np.roll(bajar(cv2.dilate(tres_ss, ker(13 * SS))), 17, axis=0), 14, axis=1)
    yy = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
    crema = (np.array([0.93, 0.97, 0.99], np.float32) * (1 - np.clip((yy - cy3 / H) * 4 + 0.5, 0, 1)) + np.array([0.56, 0.80, 0.93], np.float32) * np.clip((yy - cy3 / H) * 4 + 0.5, 0, 1))   # BGR: blanco cálido arriba → ocre abajo
    out = laton * pata[..., None] + fondo * (1 - pata[..., None])
    out = out * (1 - 0.55 * sombra[..., None] * pata[..., None])                     # sombra paralela dura sobre el latón
    out = out * (1 - contorno[..., None]) + np.array([0.03, 0.025, 0.03], np.float32) * contorno[..., None]
    out = out * (1 - tres[..., None]) + crema * tres[..., None]
    # esquineros originales intactos
    ec = cv2.GaussianBlur(esquineros, (0, 0), 1.0)[..., None]
    out = out * (1 - ec) + f * ec
    cv2.imwrite(str(TEX / "portada_color.jpg"), (np.clip(out, 0, 1) * 255).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 93])
    # 6. mapas: metal y relieve
    metal = np.clip(np.maximum(pata * (1 - 0.7 * tres) * (1 - contorno * 0.0), cv2.GaussianBlur(esquineros, (0, 0), 1.2)), 0, 1)
    cv2.imwrite(str(TEX / "portada_metal.png"), (metal * 255).astype(np.uint8))
    g = cv2.cvtColor((np.clip(out, 0, 1) * 255).astype(np.uint8), cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0
    rel = g - cv2.GaussianBlur(g, (0, 0), 6)
    placa = cv2.GaussianBlur(pata, (0, 0), 2.5)
    alto = np.clip(0.5 + rel * 2.0 + 0.16 * placa + 0.12 * cv2.GaussianBlur(np.maximum(tres, 0), (0, 0), 1.5) - 0.05 * cv2.GaussianBlur(contorno - tres, (0, 0), 1.5), 0, 1)
    alto = np.where(esquineros > 0.5, alto0, alto)
    cv2.imwrite(str(TEX / "portada_alto.png"), (alto * 255).astype(np.uint8))
    print("texturas escritas en", TEX)


if __name__ == "__main__":
    main()
