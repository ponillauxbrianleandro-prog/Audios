"""Texturas del libro (portada de cuero burdeos con la mano de seis dedos y el «3», esquineros de latón con remache, canto de hojas en capas, lomo, contraportada,
hojas interiores), todas dibujadas por código: ruido fractal (numpy/cv2) + formas (skia). Las medidas de forma y color salen de las fotos de referencia
(assets/ref/libro-portada.jpg, libro-hojas-lateral.jpg) como números anotados a mano; no se recorta ni se copia ningún píxel de ellas.

Todas las funciones devuelven float32 (alto, ancho, 3) en 0..1 (sRGB). La portada se pinta en «vertical» (como en la foto: lomo a la izquierda, dedos hacia arriba) y se rota
90° antihorario para el sistema del cuerpo de la mascota (x hacia la cabeza, lomo en −y, dedos hacia −x), así: lomo abajo, dedos a la izquierda.
"""
import cv2
import numpy as np
import skia


def ruido(h, w, escalas, rng, pesos=None):
    """Ruido fractal en [-1, 1]: suma de capas de ruido blanco reescalado (bicúbico) a distintos tamaños de grano (px)."""
    out = np.zeros((h, w), np.float32)
    tot = 0.0
    for i, e in enumerate(escalas):
        p = 1.0 if pesos is None else pesos[i]
        gh, gw = max(2, int(h / e) + 2), max(2, int(w / e) + 2)
        g = rng.standard_normal((gh, gw)).astype(np.float32)
        out += p * cv2.resize(g, (w, h), interpolation=cv2.INTER_CUBIC)
        tot += p
    out /= (tot * 0.9)
    return np.clip(out, -2.5, 2.5) / 2.5


def _col(c):
    return np.array(c, np.float32) / 255.0


def _mascara(h, w, dibujar):
    """Máscara 0..1 con borde suave: dibujar(canvas) pinta con blanco sobre fondo negro (skia)."""
    surf = skia.Surface(w, h)
    c = surf.getCanvas()
    c.clear(skia.ColorBLACK)
    dibujar(c)
    a = np.array(surf.makeImageSnapshot().toarray())[..., 0].astype(np.float32) / 255.0
    return a


def _pintura(blanco=True, estilo=skia.Paint.kFill_Style, ancho=1.0, cap=skia.Paint.kRound_Cap, join=skia.Paint.kRound_Join):
    p = skia.Paint(AntiAlias=True, Color=skia.ColorWHITE if blanco else skia.ColorBLACK)
    p.setStyle(estilo)
    p.setStrokeWidth(ancho)
    p.setStrokeCap(cap)
    p.setStrokeJoin(join)
    return p


def _mezclar(img, color, a):
    return img * (1 - a[..., None]) + color * a[..., None]


# ------------------------------------------------------------------ cuero burdeos
def cuero(h, w, rng, base=(118, 34, 40)):
    b = _col(base)
    n_g = ruido(h, w, [220, 90, 40], rng, [1.0, 0.8, 0.5])                    # manchas grandes (desigualdad del tinte)
    n_m = ruido(h, w, [14, 7], rng, [1.0, 0.8])                                  # grano de cuero
    n_f = ruido(h, w, [3, 2], rng)                                               # poro fino
    lum = 1.0 + 0.22 * n_g + 0.10 * n_m + 0.05 * n_f
    img = b[None, None, :] * lum[..., None]
    # vetas verticales de desgaste (rayones largos poco marcados, como las de la portada)
    ve = ruido(h, w, [260, 70], rng)
    ve = cv2.GaussianBlur(ve, (0, 0), 1.5)
    stre = np.clip(ve, 0, 1) ** 1.5
    img = img * (1 - 0.30 * stre[..., None]) + _col((150, 60, 52))[None, None, :] * 0.30 * stre[..., None]
    # manchas oscuras (hundidos, humedad)
    osc = np.clip(ruido(h, w, [150, 50], rng) - 0.25, 0, 1) * 1.6
    img = img * (1 - 0.40 * osc[..., None]) + _col((60, 16, 28))[None, None, :] * 0.40 * osc[..., None]
    return img


def _bisel(mask, luz=(-1.0, -1.0), prof=4.0, k=0.55):
    """Sombreado de relieve de una máscara (luz desde arriba-izquierda): >0 en bordes iluminados, <0 en bordes en sombra."""
    hgt = cv2.GaussianBlur(mask, (0, 0), prof)
    gy, gx = np.gradient(hgt)
    return np.clip((gx * luz[0] + gy * luz[1]) * prof * 3.2 * k, -1, 1)


def _laton(h, w, rng, a=(206, 202, 74), b=(140, 128, 36)):
    """Latón envejecido: degradé vertical + manchas + bruñido."""
    ys = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    c = _col(a)[None, None, :] * (1 - ys) + _col(b)[None, None, :] * ys
    n1 = ruido(h, w, [120, 40, 14], rng, [1.0, 0.9, 0.5])
    n2 = ruido(h, w, [5, 3], rng)
    c = c * (1.0 + 0.32 * n1[..., None] + 0.07 * n2[..., None])
    verde = np.clip(ruido(h, w, [90, 30], rng) - 0.15, 0, 1)                      # pátina verdosa
    c = c * (1 - 0.30 * verde[..., None]) + _col((120, 140, 60))[None, None, :] * 0.30 * verde[..., None]
    return c


def _rayones(img, rng, n, largo=(30, 220), alfa=0.38, ancho=(1, 2), clara=(240, 232, 140), mask=None):
    h, w = img.shape[:2]
    capa = np.zeros((h, w), np.float32)
    for _ in range(n):
        x0, y0 = rng.uniform(0, w), rng.uniform(0, h)
        ang = rng.normal(0.9, 0.55)                                               # sobre todo en diagonal
        L = rng.uniform(*largo)
        x1, y1 = x0 + L * np.cos(ang), y0 + L * np.sin(ang)
        cv2.line(capa, (int(x0), int(y0)), (int(x1), int(y1)), float(rng.uniform(0.3, 1.0)), int(rng.integers(ancho[0], ancho[1] + 1)), cv2.LINE_AA)
    capa = cv2.GaussianBlur(capa, (0, 0), 0.6)
    if mask is not None:
        capa = capa * mask
    return _mezclar(img, _col(clara)[None, None, :], capa * alfa)


# ------------------------------------------------------------------ geometría de la mano (coordenadas de la foto de la portada, 506×900)
MANO_BBOX = (105.0, 265.0, 385.0, 650.0)           # x0, y0, x1, y1 en la foto


def _trazado_mano():
    """Silueta de la mano de seis dedos como lista de trazados (en coordenadas de la foto)."""
    dedos = [                                           # (x izquierdo, x derecho, y de la punta, inclinación de la punta)
        (118, 152, 336, 3), (155, 192, 296, 4), (198, 238, 268, 2), (245, 282, 272, -2), (287, 322, 290, -4),
    ]
    P = skia.Path()
    for (xa, xb, yt, inc) in dedos:                    # dedos: cuadriláteros que bajan hasta la palma
        P.moveTo(xa, yt + inc)
        P.lineTo(xb, yt - inc)
        P.lineTo(xb + 1, 480)
        P.lineTo(xa - 1, 480)
        P.close()
    # palma: bloque con el borde inferior redondeado (como la foto: ancha, circular abajo)
    P.moveTo(112, 440)
    P.lineTo(325, 440)
    P.lineTo(326, 470)
    P.lineTo(384, 470)
    P.lineTo(385, 540)
    P.cubicTo(384, 604, 330, 650, 250, 651)
    P.cubicTo(170, 651, 112, 600, 110, 520)
    P.close()
    # pulgar: pieza aparte a la derecha, con la punta inclinada hacia arriba
    P.moveTo(336, 478)
    P.quadTo(338, 452, 352, 438)
    P.quadTo(366, 422, 388, 414)
    P.lineTo(386, 540)
    P.lineTo(336, 540)
    P.close()
    return P


def _ranuras():
    """Cortes finos entre los dedos (cuñas oscuras que bajan desde la punta)."""
    P = skia.Path()
    cortes = [(153.5, 339, 7.0), (194.0, 300, 8.0), (241.0, 275, 9.0), (284.0, 276, 8.0), (324.5, 296, 7.0)]
    for (x, y, a) in cortes:
        P.moveTo(x - a / 2, y)
        P.lineTo(x + a / 2, y)
        P.lineTo(x + 0.4, 448)
        P.lineTo(x - 0.4, 448)
        P.close()
    return P


def _trazado_tres():
    """El «3» de la portada: trazo grueso con barra superior plana y panza inferior redonda que termina en cola larga."""
    P = skia.Path()
    P.moveTo(180, 457)
    P.lineTo(268, 453)
    P.lineTo(232, 491)
    P.cubicTo(276, 487, 312, 506, 311, 533)
    P.cubicTo(310, 562, 268, 575, 171, 583)
    return P


def _esquinero(x0, y0, sx, sy, lado):
    """Esquinero de latón (triángulo con la hipotenusa cóncava) con el vértice recto en (x0, y0); sx, sy = ±1 hacia dentro de la portada."""
    P = skia.Path()
    P.moveTo(x0, y0)
    P.lineTo(x0 + sx * lado, y0)
    P.quadTo(x0 + sx * lado * 0.30, y0 + sy * lado * 0.30, x0, y0 + sy * lado)
    P.close()
    return P


# ------------------------------------------------------------------ portada (vertical, 1 unidad = px del lienzo)
def portada_vertical(Wp, Hp, semilla=3, usada=1.0):
    """Lienzo vertical Wp×Hp (ancho×alto): lomo a la izquierda, dedos hacia arriba. Devuelve (img, altura) con altura = relieve para sombreado."""
    rng = np.random.default_rng(semilla)
    img = cuero(Hp, Wp, rng)
    # La foto: cubierta visible de x 62..455 (393 px) × y 197..740 (543 px); la mano queda centrada en esa superficie (en la foto está algo corrida por el lomo,
    # en la mascota va al centro de la tapa).
    cx0, cx1, cy0, cy1 = 62.0, 455.0, 197.0, 740.0
    sx = Wp / (cx1 - cx0)
    sy = Hp / (cy1 - cy0)
    mx0, my0, mx1, my1 = MANO_BBOX
    ox = ((cx0 + cx1) / 2) - (mx0 + mx1) / 2                                  # desplazamiento para centrar la mano en la tapa
    oy = ((cy0 + cy1) / 2) - (my0 + my1) / 2 - 4.0

    def T(c, dx=0.0, dy=0.0):
        c.save()
        c.scale(sx, sy)
        c.translate(-cx0 + dx, -cy0 + dy)

    # ----- marco fino en relieve y surco del lomo (franja oscura a la izquierda)
    def d_marco(c):
        T(c)
        p = _pintura(True, skia.Paint.kStroke_Style, 3.2)
        c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeLTRB(cx0 + 26, cy0 + 10, cx1 - 12, cy1 - 12), 7, 7), p)
        c.restore()
    marco = _mascara(Hp, Wp, d_marco)
    img = img * (1 - 0.18 * marco[..., None])
    sur = np.zeros((Hp, Wp), np.float32)
    sur[:, : int(Wp * 0.075)] = 1.0
    sur = cv2.GaussianBlur(sur, (0, 0), Wp * 0.006)
    ban = ruido(Hp, Wp, [6, 3], rng)
    img = _mezclar(img, _col((70, 28, 40)) * (1 + 0.1 * ban[..., None]), sur * 0.85)
    # ----- desgaste en los bordes y esquinas (más claro, ocre)
    yy, xx = np.mgrid[0:Hp, 0:Wp].astype(np.float32)
    dist = np.minimum.reduce([xx / Wp, (Wp - xx) / Wp, yy / Hp, (Hp - yy) / Hp])
    gast = np.clip(1.0 - dist / 0.035, 0, 1) * (0.5 + 0.5 * ruido(Hp, Wp, [18, 6], rng))
    img = _mezclar(img, _col((170, 86, 64)), np.clip(gast, 0, 1) * 0.50 * usada)

    # ----- esquineros de latón
    lado = 66.0
    esq = [(cx0 + 30, cy0 + 12, 1, 1), (cx1 - 14, cy0 + 12, -1, 1), (cx0 + 30, cy1 - 14, 1, -1), (cx1 - 14, cy1 - 14, -1, -1)]
    lat = _laton(Hp, Wp, rng, (204, 188, 62), (130, 112, 30))
    for (x0, y0, sgx, sgy) in esq:
        m = _mascara(Hp, Wp, lambda c, x0=x0, y0=y0, sgx=sgx, sgy=sgy: (T(c), c.drawPath(_esquinero(x0, y0, sgx, sgy, lado), _pintura()), c.restore()))
        # sombra proyectada
        sh = cv2.GaussianBlur(np.roll(np.roll(m, 4, 0), 4, 1), (0, 0), 4)
        img = img * (1 - 0.45 * sh[..., None] * (1 - m[..., None]))
        b = _bisel(m, prof=3.5, k=0.8)
        col = lat * (1.0 + 0.55 * b[..., None])
        col = col * (1 - 0.35 * np.clip(cv2.GaussianBlur(m, (0, 0), 9) - 0.45, 0, 1)[..., None] * 0)   # (sin oscurecer el centro)
        img = _mezclar(img, col, m)
        # borde oscuro del esquinero
        borde = np.clip(m - cv2.erode(m, np.ones((3, 3), np.uint8)), 0, 1)
        img = _mezclar(img, _col((64, 44, 16)), cv2.GaussianBlur(borde, (0, 0), 0.8) * 0.8)
        # remache: aro oscuro + punto dorado con brillo
        rx, ry = x0 + sgx * 22, y0 + sgy * 22
        mr = _mascara(Hp, Wp, lambda c, rx=rx, ry=ry: (T(c), c.drawCircle(rx, ry, 8.0, _pintura()), c.restore()))
        mc = _mascara(Hp, Wp, lambda c, rx=rx, ry=ry: (T(c), c.drawCircle(rx, ry, 4.8, _pintura()), c.restore()))
        img = _mezclar(img, _col((48, 30, 14)), mr)
        brillo = _bisel(mc, prof=2.0, k=1.2)
        img = _mezclar(img, _col((232, 206, 90)) * (1.0 + 0.4 * brillo[..., None]), mc)
    # pátina verdosa que se escurre de los esquineros de la derecha (como en la foto) y óxido en los bordes
    for (x0, y0, w_, h_) in [(cx1 - 105, cy0 + 70, 70, 60), (cx1 - 120, cy1 - 110, 90, 90), (cx1 - 90, cy1 - 70, 80, 70)]:
        m = _mascara(Hp, Wp, lambda c, x0=x0, y0=y0, w_=w_, h_=h_: (T(c), c.drawOval(skia.Rect.MakeXYWH(x0, y0, w_, h_), _pintura()), c.restore()))
        nz = np.clip(ruido(Hp, Wp, [26, 8], rng) * 1.6 + 0.2, 0, 1)
        m = cv2.GaussianBlur(m * nz, (0, 0), 3.0)
        img = _mezclar(img, _col((118, 134, 70)) * (0.9 + 0.2 * ruido(Hp, Wp, [4], rng)[..., None]), np.clip(m, 0, 1) * 0.75)

    # ----- la mano (centrada en la tapa)
    def d_mano(c):
        T(c, ox, oy)
        c.drawPath(_trazado_mano(), _pintura())
        c.restore()

    def d_ranuras(c):
        T(c, ox, oy)
        c.drawPath(_ranuras(), _pintura())
        c.restore()
    mano = _mascara(Hp, Wp, d_mano)
    ran = _mascara(Hp, Wp, d_ranuras)
    mano = np.clip(mano - ran, 0, 1)
    sombra_m = cv2.GaussianBlur(np.roll(np.roll(mano, 5, 0), 5, 1), (0, 0), 5)
    img = img * (1 - 0.50 * sombra_m[..., None] * (1 - mano[..., None]))          # sombra proyectada de la mano
    mlat = _laton(Hp, Wp, rng, (170, 166, 58), (118, 108, 32))
    # el centro de la mano es más claro y amarillo, los bordes más verdes y oscuros (viñeta del latón)
    dm = cv2.GaussianBlur(mano, (0, 0), 38)
    mlat = mlat * (0.80 + 0.30 * dm[..., None])
    b = _bisel(mano, prof=3.0, k=1.0)
    mlat = mlat * (1.0 + 0.50 * b[..., None])
    mlat = _rayones(mlat, rng, int(90 * usada), (30, 260), 0.30, (1, 2), (236, 228, 140))
    mlat = _rayones(mlat, rng, int(60 * usada), (20, 120), 0.30, (1, 2), (96, 76, 24))
    # picaduras donde el latón se gastó y asoma el cuero
    pic = np.clip(ruido(Hp, Wp, [10, 4], rng) - 0.62, 0, 1) * 3.0
    mlat = _mezclar(mlat, _col((120, 44, 40)), np.clip(pic, 0, 1) * 0.55)
    img = _mezclar(img, mlat, mano)
    borde = np.clip(mano - cv2.erode(mano, np.ones((3, 3), np.uint8)), 0, 1)
    img = _mezclar(img, _col((58, 44, 12)), cv2.GaussianBlur(borde, (0, 0), 0.9) * 0.55)

    # ----- el «3»
    def d_tres(c):
        T(c, ox, oy)
        c.drawPath(_trazado_tres(), _pintura(True, skia.Paint.kStroke_Style, 16.0, skia.Paint.kButt_Cap, skia.Paint.kMiter_Join))
        c.restore()
    tres = _mascara(Hp, Wp, d_tres)
    spk = np.clip(ruido(Hp, Wp, [3, 2], rng) - 0.55, 0, 1) * 2.0
    tinta = _col((26, 14, 30))[None, None, :] * (1.0 + 0.2 * ruido(Hp, Wp, [10], rng)[..., None])
    tinta = _mezclar(tinta, _col((120, 110, 50)), np.clip(spk, 0, 1) * 0.5)
    img = _mezclar(img, tinta, tres * mano.clip(0, 1) * 0 + tres)
    # relieve del cuero: se hornea una luz tenue
    alt = cv2.GaussianBlur(mano, (0, 0), 2.0) * 1.0
    return np.clip(img, 0, 1).astype(np.float32), alt


def tapa_superior(res=1500, semilla=3):
    """Portada en el sistema del cuerpo: ancho = eje x (de −x a +x), alto = eje y con +y arriba; lomo abajo (−y), dedos hacia −x. Aspecto 1,353."""
    H = int(round(res / 1.353))
    img, _ = portada_vertical(H, res, semilla)               # vertical: Wp=H, Hp=res
    return np.ascontiguousarray(np.rot90(img, 1))             # rota 90° antihorario → (H, res)


# ------------------------------------------------------------------ contraportada (olivo-verdosa jaspeada con vetas burdeos, como se ve en la foto lateral)
def contraportada(res=900, semilla=5):
    H = int(round(res / 1.353))
    rng = np.random.default_rng(semilla)
    img = cuero(H, res, rng, base=(96, 108, 58))
    vet = np.clip(ruido(H, res, [120, 36], rng) * 1.4, 0, 1)
    img = _mezclar(img, _col((128, 36, 40)), vet * 0.55)
    gast = np.clip(ruido(H, res, [40, 12], rng) - 0.1, 0, 1)
    img = _mezclar(img, _col((168, 160, 82)), gast * 0.25)
    return np.clip(img, 0, 1).astype(np.float32)


# ------------------------------------------------------------------ canto de hojas (tira: u = perímetro, v = de arriba a abajo)
def canto_paginas(w=2048, h=384, semilla=11, capas=130):
    rng = np.random.default_rng(semilla)
    ys = np.linspace(0, 1, h, dtype=np.float32)
    capa_id = np.floor(ys * capas)
    brillo_capa = 0.92 + 0.08 * ((capa_id * 12.9898) % 1.0)                       # cada hoja un poco distinta
    linea = 0.5 + 0.5 * np.cos(ys * capas * 2 * np.pi)                          # separación entre hojas (surco fino)
    img = np.empty((h, w, 3), np.float32)
    crema = _col((232, 214, 170))
    sombra = _col((150, 118, 74))
    for j in range(h):
        k = 0.28 * (1 - linea[j]) ** 2
        img[j, :, :] = (crema * (1 - k) + sombra * k)[None, :] * brillo_capa[j]
    # variación a lo largo (polvo, hojas más amarillas) y en vertical cerca de las tapas (más oscuro: sombra de la tapa)
    n = ruido(h, w, [90, 24], rng, [1.0, 0.8])
    img *= (1.0 + 0.07 * n[..., None])
    gra = ruido(h, w, [3, 2], rng)
    img *= (1.0 + 0.03 * gra[..., None])
    borde = np.minimum(ys, 1 - ys)
    osc = np.clip(1 - borde / 0.12, 0, 1) ** 2
    img = img * (1 - 0.42 * osc[:, None, None]) + _col((92, 52, 36))[None, None, :] * 0.42 * osc[:, None, None]
    # hojas desparejas: algunas líneas oscuras largas
    for _ in range(30):
        yy = int(rng.uniform(0.1, 0.9) * h)
        x0 = int(rng.uniform(0, w))
        x1 = int(min(w, x0 + rng.uniform(80, 600)))
        img[yy: yy + 1, x0:x1, :] *= 0.80
    return np.clip(img, 0, 1)


def lomo(w=1024, h=256, semilla=13):
    rng = np.random.default_rng(semilla)
    img = cuero(h, w, rng, base=(72, 34, 52))
    ys = np.linspace(0, 1, h, dtype=np.float32)
    # cordones del lomo (relieves horizontales a lo ancho): arriba y abajo
    for c in (0.12, 0.88):
        k = np.exp(-((ys - c) / 0.035) ** 2)
        img = img * (1 - 0.30 * k[:, None, None]) + _col((20, 8, 20))[None, None, :] * 0.30 * k[:, None, None]
    for c in (0.20, 0.80):
        k = np.exp(-((ys - c) / 0.02) ** 2)
        img = img * (1 + 0.28 * k[:, None, None])
    img = _rayones(img, rng, 40, (30, 160), 0.25, (1, 1), (150, 110, 120))
    return np.clip(img, 0, 1).astype(np.float32)


def hojas_arriba(res=900, semilla=17):
    """Cara superior del bloque de hojas (se ve al abrir la tapa): papel crema con renglones de escritura a mano."""
    H = int(round(res / 1.353))
    rng = np.random.default_rng(semilla)
    img = np.broadcast_to(_col((236, 220, 178)), (H, res, 3)).copy()
    n = ruido(H, res, [160, 40, 8], rng, [1.0, 0.7, 0.3])
    img *= 1.0 + 0.06 * n[..., None]
    tinta = _col((70, 52, 40))
    for k in range(16):
        y = int(H * (0.12 + 0.05 * k))
        x = int(res * rng.uniform(0.12, 0.2))
        while x < res * 0.88:
            ln = int(rng.uniform(14, 70))
            cv2.line(img, (x, y + int(rng.normal(0, 2))), (min(x + ln, int(res * 0.88)), y + int(rng.normal(0, 2))), tuple(float(v) for v in tinta), 2, cv2.LINE_AA)
            x += ln + int(rng.uniform(8, 18))
    return np.clip(img, 0, 1).astype(np.float32)


def guarda(res=900, semilla=19):
    """Cara interior de la tapa (guarda): papel marrón-crema jaspeado."""
    H = int(round(res / 1.353))
    rng = np.random.default_rng(semilla)
    base = _col((190, 150, 96))
    img = np.broadcast_to(base, (H, res, 3)).copy()
    n = ruido(H, res, [100, 30, 8], rng, [1.0, 0.8, 0.4])
    img *= 1.0 + 0.10 * n[..., None]
    return np.clip(img, 0, 1).astype(np.float32)


def negro_goma(h=64, w=64):
    return np.broadcast_to(_col((30, 22, 36)), (h, w, 3)).astype(np.float32).copy()


def liso(c, h=8, w=8):
    return np.broadcast_to(_col(c), (h, w, 3)).astype(np.float32).copy()
