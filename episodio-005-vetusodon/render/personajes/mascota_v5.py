#!/usr/bin/env python3
"""Mascota v5 — el LIBRO gordo y robusto del canal (diario con tapa burdeos y esquineros de latón) con una PATA DE OSO
alargada en la portada, cuatro patas negras de goma (estilo «rubber hose» de los años 30) y dos ojos negros brillantes en el canto.

Es un libro 3D simplificado (cajas con curvatura) dibujado con skia: eso da giros, caídas boca abajo y ladridos (las dos tapas se abren como
un hocico, con bisagra en el lomo) sin redibujar nada. Todo se controla con un `pose` (dict, valores por defecto abajo).

  render(pose, px=420) -> (RGBA uint8, (pivote_x, pivote_y))   pivote = punto del suelo bajo el centro del libro
  hoja_de_poses(ruta)                                          imagen de contacto con las poses base

Unidades: 1 unidad = largo del libro. El libro mira hacia la IZQUIERDA (los ojos están en el canto del extremo -x). Para mirar a la derecha: `espejo`.
"""
import math
import sys
from pathlib import Path

import cv2
import numpy as np
import skia

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
from util import fbm  # noqa: E402

# ---------------------------------------------------------------- medidas del libro (unidades)
HX, HZ, HP, TC = 0.50, 0.34, 0.19, 0.040          # medio largo, media profundidad, medio grosor del bloque de hojas, grosor de tapa
PATA = 0.40                                         # largo de pata (cadera → suelo)

BURDEOS = (112, 38, 42)
BURDEOS_OSC = (62, 24, 28)
LOMO = (84, 30, 36)
CREMA = (232, 220, 188)
CREMA_SOMBRA = (190, 172, 138)
VERDE_GRIS = (150, 160, 148)
LATON = (176, 146, 62)
NEGRO = (22, 18, 20)

POSE0 = dict(
    x=0.0, y=0.0,                 # desplazamiento del libro (unid.), +y arriba
    rot=(0.0, 0.0, 0.0),          # rotación del modelo (grados) alrededor de x, y, z
    cam=(26.0, 24.0),            # (inclinación, giro) de la cámara
    squash=(1.0, 1.0),            # escala en pantalla (x, y) alrededor del suelo
    boca=0.0,                     # 0..1 apertura de tapas (ladrido)
    abombado=0.150,               # curvatura de la tapa superior
    ojos="abiertos", parpadeo=0.0, mirada=(0.0, 0.0),
    patas=None,                   # lista de 4 [(dx, dy, curva)] pie respecto de su reposo; None = reposo
    altura=0.0,                   # cuánto se levanta el cuerpo del suelo (saltos)
    sombra=1.0, espejo=False,
    hoja=None,                    # hoja suelta que se pega al lomo (para el gag)
    boil=0,                       # semilla del «hervor» de línea (cambia cada 2 cuadros)
)

LUZ = np.array([-0.35, 0.80, 0.50], np.float32)
LUZ /= np.linalg.norm(LUZ)

_TEX = {}


# ================================================================== texturas
def _ruido(shape, beta, seed):
    return fbm(shape, beta=beta, seed=seed)


def _rgba(a):
    return skia.Image.fromarray(np.ascontiguousarray(a), colorType=skia.kRGBA_8888_ColorType, alphaType=skia.kUnpremul_AlphaType)


def _surf(w, h):
    return skia.Surface.MakeRaster(skia.ImageInfo.Make(w, h, skia.kRGBA_8888_ColorType, skia.kPremul_AlphaType))


def _col(c, a=255):
    return skia.Color(int(c[0]), int(c[1]), int(c[2]), int(a))


def _pata_path(w, h):
    """Pata de oso ALARGADA (plantígrada): palma larga con talón redondeado y cinco dedos romos con garras cortas. Origen arriba-izq."""
    p = skia.Path()
    cx = w * 0.5
    # palma / almohadilla principal (alargada hacia abajo)
    p.addOval(skia.Rect(cx - w * 0.34, h * 0.32, cx + w * 0.34, h * 0.95))
    # cinco dedos: arco sobre la palma, más largos al centro (pata de oso: dedos casi de igual largo)
    dedos = [(-0.41, 0.36, 0.105, 0.170, -22), (-0.215, 0.20, 0.108, 0.190, -9), (0.0, 0.145, 0.110, 0.200, 0), (0.215, 0.20, 0.108, 0.190, 9), (0.41, 0.36, 0.105, 0.170, 22)]
    for (dx, y, rx, ry, ang) in dedos:
        o = skia.Path()
        o.addOval(skia.Rect(cx + w * dx - w * rx, h * y - h * ry * 0.55, cx + w * dx + w * rx, h * y + h * ry * 0.55))
        m = skia.Matrix()
        m.setRotate(ang, cx + w * dx, h * y)
        o.transform(m)
        p.addPath(o)
    return p


def _garras(c, w, h, paint):
    cx = w * 0.5
    for (dx, y, ang) in [(-0.41, 0.36, -22), (-0.215, 0.20, -9), (0.0, 0.145, 0), (0.215, 0.20, 9), (0.41, 0.36, 22)]:
        c.save()
        c.rotate(ang, cx + w * dx, h * y)
        pth = skia.Path()
        bx, by = cx + w * dx, h * y - h * 0.100
        pth.moveTo(bx - w * 0.032, by)
        pth.quadTo(bx, by - h * 0.085, bx + w * 0.004, by - h * 0.095)
        pth.quadTo(bx + w * 0.020, by - h * 0.045, bx + w * 0.032, by)
        pth.close()
        c.drawPath(pth, paint)
        c.restore()


def tex_tapa():
    """Portada: cuero burdeos con rayones, pata de oso de latón-verdoso, esquineros de latón y parches de papel gris-verde. 600×900."""
    if "tapa" in _TEX:
        return _TEX["tapa"]
    W, H = 600, 900
    n1, n2 = _ruido((H, W), 2.4, 3), _ruido((H, W), 0.9, 4)
    base = np.zeros((H, W, 4), np.uint8)
    cuero = np.array(BURDEOS, np.float32)[None, None] * (0.78 + 0.5 * n1[..., None] * 0.7) + np.array((60, 30, 28), np.float32)[None, None] * (n2[..., None] ** 2) * 0.5
    # desgaste claro en los bordes
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.minimum.reduce([xx, yy, W - xx, H - yy]) / 40.0
    cuero = cuero * (0.78 + 0.22 * np.clip(d, 0, 1)[..., None])
    base[..., :3] = np.clip(cuero, 0, 255).astype(np.uint8)
    base[..., 3] = 255
    s = _surf(W, H)
    c = s.getCanvas()
    c.drawImage(_rgba(base), 0, 0)
    # parches de papel rasgado gris-verde (borde derecho y esquina inferior izquierda de la tapa)
    rng = np.random.default_rng(5)
    for (cx, cy, rx, ry) in ((W - 8, 330, 70, 110), (110, H - 8, 120, 55)):
        pth = skia.Path()
        k = 22
        for i in range(k):
            a = 2 * math.pi * i / k
            r = rng.uniform(0.68, 1.0)
            x, y = cx + math.cos(a) * rx * r, cy + math.sin(a) * ry * r
            (pth.moveTo if i == 0 else pth.lineTo)(x, y)
        pth.close()
        c.drawPath(pth, skia.Paint(AntiAlias=True, Color=_col((140, 152, 146))))
        c.drawPath(pth, skia.Paint(AntiAlias=True, Color=_col((205, 205, 190)), Style=skia.Paint.kStroke_Style, StrokeWidth=3))
    # pata de oso
    pw, ph = 470, 780
    pth = _pata_path(pw, ph)
    c.save()
    c.translate((W - pw) / 2, 70)
    sh = skia.Paint(AntiAlias=True, Color=_col((30, 14, 14), 120))
    c.translate(5, 7)
    c.drawPath(pth, sh)
    c.translate(-5, -7)
    grad = skia.GradientShader.MakeLinear([(0, 0), (pw, ph)], [_col((196, 190, 98)), _col((150, 152, 70)), _col((118, 112, 52))], [0, 0.55, 1])
    c.drawPath(pth, skia.Paint(AntiAlias=True, Shader=grad))
    c.drawPath(pth, skia.Paint(AntiAlias=True, Color=_col((70, 60, 28)), Style=skia.Paint.kStroke_Style, StrokeWidth=4))
    # garras oscuras y rayones
    _garras(c, pw, ph, skia.Paint(AntiAlias=True, Color=_col((54, 40, 30))))
    c.clipPath(pth, doAntiAlias=True)
    for i in range(70):
        x0, y0 = rng.uniform(0, pw), rng.uniform(0, ph)
        a = rng.uniform(0, math.pi)
        L = rng.uniform(14, 60)
        c.drawLine(x0, y0, x0 + math.cos(a) * L, y0 + math.sin(a) * L,
                   skia.Paint(AntiAlias=True, Color=_col((228, 224, 150) if i % 2 else (90, 80, 36), 90), StrokeWidth=1.4))
    # símbolo negro dentro de la palma: un diente (molar) estilizado, no un número
    d = skia.Path()
    d.moveTo(pw * 0.36, ph * 0.52)
    d.quadTo(pw * 0.50, ph * 0.45, pw * 0.64, ph * 0.52)
    d.quadTo(pw * 0.68, ph * 0.63, pw * 0.62, ph * 0.73)
    d.quadTo(pw * 0.60, ph * 0.80, pw * 0.565, ph * 0.73)
    d.quadTo(pw * 0.50, ph * 0.64, pw * 0.435, ph * 0.73)
    d.quadTo(pw * 0.40, ph * 0.80, pw * 0.38, ph * 0.73)
    d.quadTo(pw * 0.32, ph * 0.63, pw * 0.36, ph * 0.52)
    d.close()
    c.drawPath(d, skia.Paint(AntiAlias=True, Color=_col((30, 22, 20))))
    c.restore()
    # esquineros de latón
    for (cx, cy, sx, sy) in ((0, 0, 1, 1), (W, 0, -1, 1), (0, H, 1, -1), (W, H, -1, -1)):
        c.save()
        c.translate(cx, cy)
        c.scale(sx, sy)
        pl = skia.Path()
        pl.moveTo(0, 0)
        pl.lineTo(150, 0)
        pl.quadTo(40, 40, 0, 150)
        pl.close()
        c.drawPath(pl, skia.Paint(AntiAlias=True, Color=_col((20, 10, 10), 110)))
        g = skia.GradientShader.MakeLinear([(0, 0), (150, 150)], [_col((214, 184, 96)), _col((150, 120, 52)), _col((96, 72, 34))], [0, 0.5, 1])
        pl2 = skia.Path()
        pl2.moveTo(0, 0)
        pl2.lineTo(144, 0)
        pl2.quadTo(38, 38, 0, 144)
        pl2.close()
        c.drawPath(pl2, skia.Paint(AntiAlias=True, Shader=g))
        c.drawPath(pl2, skia.Paint(AntiAlias=True, Color=_col((60, 42, 20)), Style=skia.Paint.kStroke_Style, StrokeWidth=3))
        c.drawCircle(40, 40, 11, skia.Paint(AntiAlias=True, Color=_col((50, 36, 18))))
        c.drawCircle(38, 38, 6, skia.Paint(AntiAlias=True, Color=_col((236, 212, 140))))
        c.restore()
    _TEX["tapa"] = s.makeImageSnapshot()
    return _TEX["tapa"]


def tex_contra():
    """Contraportada: gris-verde con manchas, borde burdeos (se ve al caer boca abajo). 600×900."""
    if "contra" in _TEX:
        return _TEX["contra"]
    W, H = 600, 900
    n1, n2 = _ruido((H, W), 2.2, 13), _ruido((H, W), 1.0, 14)
    col = np.array(VERDE_GRIS, np.float32)[None, None] * (0.78 + 0.35 * n1[..., None]) * (0.92 + 0.16 * n2[..., None])
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.minimum.reduce([xx, yy, W - xx, H - yy])
    borde = np.clip(1 - d / 26, 0, 1)[..., None]
    col = col * (1 - borde) + np.array(BURDEOS, np.float32)[None, None] * borde * (0.8 + 0.3 * n1[..., None])
    a = np.dstack([np.clip(col, 0, 255), np.full((H, W), 255, np.float32)]).astype(np.uint8)
    _TEX["contra"] = _rgba(a)
    return _TEX["contra"]


def tex_hojas(w=512, h=64):
    """Canto de las hojas: crema con líneas finas de páginas."""
    if "hojas" in _TEX:
        return _TEX["hojas"]
    n = _ruido((h, w), 1.4, 23)
    col = np.array(CREMA, np.float32)[None, None] * (0.90 + 0.14 * n[..., None])
    rng = np.random.default_rng(6)
    for y in range(2, h - 1, 2):
        col[y] *= (0.80 + 0.1 * rng.random())
    col[:3] *= 0.80
    col[-3:] *= 0.82
    a = np.dstack([np.clip(col, 0, 255), np.full((h, w), 255, np.float32)]).astype(np.uint8)
    _TEX["hojas"] = _rgba(a)
    return _TEX["hojas"]


# ================================================================== geometría
def _rx(a):
    c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]], np.float32)


def _ry(a):
    c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]], np.float32)


def _rz(a):
    c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]], np.float32)


class Escena:
    def __init__(self, pose):
        self.pose = pose
        rx, ry, rz = pose["rot"]
        self.Rm = _rz(rz) @ _rx(rx) @ _ry(ry)
        ci, cg = pose["cam"]
        self.Rc = _rx(ci) @ _ry(cg)
        self.R = self.Rc @ self.Rm
        self.caras = []

    def proy(self, P):
        """Local del libro → (x, y, z_cámara). Perspectiva débil (cámara a 7 unidades)."""
        Q = (np.asarray(P, np.float32) @ self.R.T)
        f = 7.0 / (7.0 - Q[..., 2:3] * 0.9)
        return np.concatenate([Q[..., :2] * f, Q[..., 2:3]], -1)

    def normal(self, n):
        return (np.asarray(n, np.float32) @ self.R.T)


def _caja_caras(cx, cy, cz, hx, hy, hz):
    """6 caras (esquinas en sentido antihorario visto desde afuera) con su normal y nombre."""
    x0, x1, y0, y1, z0, z1 = cx - hx, cx + hx, cy - hy, cy + hy, cz - hz, cz + hz
    return [
        ("+y", [(x0, y1, z1), (x1, y1, z1), (x1, y1, z0), (x0, y1, z0)], (0, 1, 0)),
        ("-y", [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], (0, -1, 0)),
        ("+z", [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], (0, 0, 1)),
        ("-z", [(x1, y0, z0), (x0, y0, z0), (x0, y1, z0), (x1, y1, z0)], (0, 0, -1)),
        ("+x", [(x1, y0, z1), (x1, y0, z0), (x1, y1, z0), (x1, y1, z1)], (1, 0, 0)),
        ("-x", [(x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0)], (-1, 0, 0)),
    ]


def _bisagra(P, ang):
    """Gira puntos de la tapa alrededor del eje del lomo (paralelo a x, en z=-HZ, y=0). ang>0 levanta el borde delantero (+z)."""
    P = np.asarray(P, np.float32).copy()
    c, s = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    z = P[..., 2] + HZ
    y = P[..., 1]
    P[..., 1] = y * c + z * s
    P[..., 2] = -HZ + (z * c - y * s)
    return P


def _tri_affine(src, dst):
    M = skia.Matrix()
    M.setPolyToPoly([skia.Point(*p) for p in src], [skia.Point(*p) for p in dst])
    return M


def _malla_textura(c, img, grid, ps):
    """grid: (n+1, m+1, 2 uv px) y (n+1, m+1, 2 pantalla). Dibuja cada celda como dos triángulos con transformación afín."""
    uv, pp = grid
    n, m = uv.shape[0] - 1, uv.shape[1] - 1
    paint = skia.Paint(AntiAlias=False, Dither=False)
    paint.setAntiAlias(True)
    opts = skia.SamplingOptions(skia.FilterMode.kLinear, skia.MipmapMode.kLinear)
    for i in range(n):
        for j in range(m):
            q = [(i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j)]
            for tri in ((0, 1, 2), (0, 2, 3)):
                s3 = [tuple(uv[q[k]]) for k in tri]
                d3 = [tuple(pp[q[k]]) for k in tri]
                # ampliar levemente el triángulo para evitar costuras
                cxm = sum(p[0] for p in d3) / 3
                cym = sum(p[1] for p in d3) / 3
                d3e = [(p[0] + (p[0] - cxm) * 0.03, p[1] + (p[1] - cym) * 0.03) for p in d3]
                c.save()
                path = skia.Path()
                path.moveTo(*d3e[0]); path.lineTo(*d3e[1]); path.lineTo(*d3e[2]); path.close()
                c.clipPath(path, doAntiAlias=True)
                c.concat(_tri_affine(s3, d3))
                c.drawImage(img, 0, 0, opts, paint)
                c.restore()


# ================================================================== dibujo
def _hose(c, p0, p1, curva, w0, w1, rng_j, boil):
    """Pata de goma: curva cuadrática de ancho variable, negra, con brillo fino y pie redondeado."""
    p0, p1 = np.asarray(p0, np.float32), np.asarray(p1, np.float32)
    v = p1 - p0
    L = float(np.linalg.norm(v)) + 1e-6
    n = np.array([-v[1], v[0]], np.float32) / L
    ctrl = (p0 + p1) / 2 + n * curva * L
    ts = np.linspace(0, 1, 18, dtype=np.float32)
    pts = ((1 - ts) ** 2)[:, None] * p0 + (2 * (1 - ts) * ts)[:, None] * ctrl + (ts ** 2)[:, None] * p1
    if boil:
        pts = pts + rng_j.normal(0, 0.6, pts.shape).astype(np.float32) * (ts[:, None] > 0.05)
    tg = np.gradient(pts, axis=0)
    tg /= (np.linalg.norm(tg, axis=1, keepdims=True) + 1e-6)
    nm = np.stack([-tg[:, 1], tg[:, 0]], 1)
    w = (w0 + (w1 - w0) * ts)[:, None] / 2
    left, right = pts + nm * w, pts - nm * w
    poly = np.vstack([left, right[::-1]])
    path = skia.Path()
    path.moveTo(*poly[0])
    for q in poly[1:]:
        path.lineTo(*q)
    path.close()
    c.drawPath(path, skia.Paint(AntiAlias=True, Color=_col(NEGRO)))
    # pie: bulbo redondeado un poco más ancho
    c.drawCircle(float(p1[0]), float(p1[1]), float(w1 * 0.62), skia.Paint(AntiAlias=True, Color=_col(NEGRO)))
    # brillo
    hl = skia.Path()
    k0 = int(len(pts) * 0.12)
    hl.moveTo(*(pts[k0] + nm[k0] * w[k0] * 0.45))
    for k in range(k0 + 1, int(len(pts) * 0.82)):
        hl.lineTo(*(pts[k] + nm[k] * w[k] * 0.45))
    c.drawPath(hl, skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=max(1.0, float(w0) * 0.10),
                              Color=_col((90, 84, 92), 150), StrokeCap=skia.Paint.kRound_Cap))


def _ojo(c, centro, bz, ey, r, estado, parpadeo, mirada):
    """Ojo negro brillante pegado al canto. bz, ey = vectores de pantalla (por unidad) de los ejes z e y del canto."""
    cx, cy = centro
    # matriz que lleva el círculo unidad a la elipse del canto
    M = skia.Matrix()
    M.setAll(bz[0] * r, ey[0] * r, cx, bz[1] * r, ey[1] * r, cy, 0, 0, 1)
    c.save()
    c.concat(M)
    cierre = {"abiertos": 1.0, "grandes": 1.18, "entornados": 0.55, "cerrados": 0.0, "enojados": 0.92, "tristes": 0.95, "mareados": 1.0}.get(estado, 1.0)
    cierre = cierre * (1 - parpadeo)
    # fondo negro
    if cierre > 0.08:
        c.save()
        c.scale(1.0, max(cierre, 0.08))
        c.drawCircle(0, 0, 1.0, skia.Paint(AntiAlias=True, Color=_col((12, 10, 12))))
        # brillos
        mx, my = mirada
        c.drawOval(skia.Rect(-0.46 + mx * 0.15, -0.62 + my * 0.12, -0.04 + mx * 0.15, -0.14 + my * 0.12), skia.Paint(AntiAlias=True, Color=_col((255, 255, 255), 235)))
        c.drawCircle(0.34 + mx * 0.15, 0.42 + my * 0.12, 0.10, skia.Paint(AntiAlias=True, Color=_col((255, 255, 255), 200)))
        c.restore()
        if estado in ("enojados", "tristes"):
            sg = -1 if estado == "enojados" else 1
            lid = skia.Path()
            lid.moveTo(-1.15, -1.1)
            lid.lineTo(1.15, -1.1)
            lid.lineTo(1.15, -0.15 - 0.55 * sg)
            lid.lineTo(-1.15, -0.15 + 0.55 * sg)
            lid.close()
            c.save()
            c.clipPath(skia.Path.Circle(0, 0, 1.02), doAntiAlias=True)
            c.drawPath(lid, skia.Paint(AntiAlias=True, Color=_col(BURDEOS_OSC)))
            c.restore()
        if estado == "mareados":
            sp = skia.Path()
            for k in range(60):
                a = k * 0.35
                rr = 0.08 + k * 0.011
                (sp.moveTo if k == 0 else sp.lineTo)(math.cos(a) * rr, math.sin(a) * rr)
            c.drawPath(sp, skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=0.09, Color=_col((240, 240, 240))))
    else:
        arco = skia.Path()
        arco.moveTo(-0.95, 0.05)
        arco.quadTo(0, 0.55, 0.95, 0.05)
        c.drawPath(arco, skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=0.30, Color=_col((12, 10, 12)), StrokeCap=skia.Paint.kRound_Cap))
    c.restore()


def render(pose=None, px=420):
    P = dict(POSE0)
    P.update(pose or {})
    sc = Escena(P)
    W, H = int(2.9 * px), int(2.1 * px)
    gy = H - 0.16 * px                                           # fila del suelo
    hc = PATA + HP + TC                                           # altura del centro del libro sobre el suelo (en reposo)
    up = P["altura"] + P["y"]
    cx0 = W / 2 + P["x"] * px
    surf = _surf(W, H)
    c = surf.getCanvas()
    c.clear(skia.ColorTRANSPARENT)
    rng_j = np.random.default_rng(P["boil"] * 7919 + 13)
    boil = P["boil"] != 0
    sq = P["squash"]
    trazo = max(1.2, px / 210.0)

    def S(Q):
        """Punto cámara (x, y) en unidades relativas al centro del libro → pantalla (con squash alrededor del suelo)."""
        x = cx0 + Q[..., 0] * px
        y = gy - (hc + up + Q[..., 1]) * px
        x = cx0 + (x - cx0) * sq[0]
        y = gy + (y - gy) * sq[1]
        return np.stack([x, y], -1)

    # --- sombra en el suelo
    alt = max(0.0, up)
    ss = P["sombra"] / (1 + alt * 1.6)
    sh = skia.Paint(AntiAlias=True, Color=_col((12, 8, 10), int(95 * ss)))
    sh.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, px * 0.035))
    c.drawOval(skia.Rect(cx0 - 0.58 * px * sq[0], gy - 0.075 * px, cx0 + 0.58 * px * sq[0], gy + 0.075 * px), sh)

    # --- patas: caderas en el lado inferior del libro
    caderas_loc = [(-0.34, -(HP + TC), 0.22), (0.34, -(HP + TC), 0.22), (-0.34, -(HP + TC), -0.22), (0.34, -(HP + TC), -0.22)]   # cabeza-cerca, cola-cerca, cabeza-lejos, cola-lejos
    patas = P["patas"] or [[(-0.06, 0, 0.06)], [(0.06, 0, -0.06)], [(-0.05, 0, 0.05)], [(0.05, 0, -0.05)]]
    patas = [(p[0] if isinstance(p, list) else p) for p in patas]
    legs = []
    for i, hl in enumerate(caderas_loc):
        hw = sc.Rm @ np.array(hl, np.float32)                                  # cadera en mundo (relativa al centro)
        foot = hw + np.array([0.0, -PATA, 0.0], np.float32)
        dx, dy, curva = patas[i]
        foot = foot + np.array([dx, dy, 0.0], np.float32)
        piso = -(hc + up)
        if foot[1] < piso and P["altura"] <= 0.001:
            foot[1] = piso
        hq = (sc.Rc @ hw)
        fq = (sc.Rc @ foot)
        hs, fs = S(hq[:2]), S(fq[:2])
        legs.append((i, hs, fs, curva, float(hq[2])))
    boca_dar = (sc.R @ np.array([0, -1, 0], np.float32))[2] > 0.05          # la parte de abajo mira a cámara (libro boca arriba, patas en el aire)
    ancho0, ancho1 = 0.112 * px, 0.082 * px

    def patas_dibujar(lista):
        for (i, hs, fs, curva, zc) in lista:
            _hose(c, hs, fs, curva, ancho0, ancho1, rng_j, boil)

    lejos = [l for l in legs if l[0] >= 2]
    cerca = [l for l in legs if l[0] < 2]
    patas_dibujar(lejos)
    if not boca_dar:
        patas_dibujar(cerca)

    # --- caras del libro
    th_top, th_bot = P["boca"] * 34.0, -P["boca"] * 22.0
    ab = P["abombado"]
    caras = []

    def anadir(nombre, pts3, kind, **kw):
        pts3 = np.asarray(pts3, np.float32)
        Q = pts3 @ sc.R.T
        n = np.cross(Q[1] - Q[0], Q[2] - Q[0])
        nl = n / (np.linalg.norm(n) + 1e-9)
        if nl[2] <= 0.0:
            return
        z = float(Q[:, 2].mean())
        caras.append(dict(nombre=nombre, Q=Q, n=nl, kind=kind, z=z, **kw))

    # lomo
    for nm, pts, nrm in _caja_caras(0, 0, -HZ - 0.012, HX + 0.012, HP + TC, 0.030):
        anadir("lomo" + nm, pts, "color", color=LOMO)
    # bloque de hojas
    for nm, pts, nrm in _caja_caras(0, 0, 0, HX - 0.012, HP, HZ - 0.012):
        if nm in ("+z", "-x"):
            continue
        elif nm in ("+x",):
            anadir("hojas" + nm, pts, "tex", tex=tex_hojas(), uv=[(0, 64), (256, 64), (256, 0), (0, 0)])
        else:
            anadir("hojas" + nm, pts, "color", color=CREMA_SOMBRA)
    # tapas (cajas finas con bisagra en el lomo)
    for tapa, ycen, ang in (("top", HP + TC / 2, th_top), ("bot", -(HP + TC / 2), th_bot)):
        for nm, pts, nrm in _caja_caras(0, ycen, 0, HX + 0.014, TC / 2, HZ + 0.014):
            pts = _bisagra(np.asarray(pts, np.float32), ang) if abs(ang) > 1e-3 else np.asarray(pts, np.float32)
            if tapa == "top" and nm == "+y":
                continue                                                      # la portada va como malla abombada
            if tapa == "bot" and nm == "-y":
                anadir("contra", pts, "tex", tex=tex_contra(), uv=[(600, 900), (600, 0), (0, 0), (0, 900)])
                continue
            interior = (tapa == "top" and nm == "-y") or (tapa == "bot" and nm == "+y")
            anadir(f"{tapa}{nm}", pts, "color", color=(70, 36, 44) if interior and abs(ang) > 1e-3 else BURDEOS_OSC)
    # portada abombada: malla 9×6
    n_, m_ = 9, 6
    gx = np.linspace(HX + 0.014, -(HX + 0.014), n_ + 1)
    gz = np.linspace(-(HZ + 0.014), HZ + 0.014, m_ + 1)
    mesh3 = np.zeros((n_ + 1, m_ + 1, 3), np.float32)
    uvm = np.zeros((n_ + 1, m_ + 1, 2), np.float32)
    for i, x in enumerate(gx):
        for j, z in enumerate(gz):
            u = (z + HZ + 0.014) / (2 * HZ + 0.028)
            v = (HX + 0.014 - x) / (2 * HX + 0.028)
            y = HP + TC + ab * (1 - (2 * u - 1) ** 2) * (1 - (2 * v - 1) ** 2)
            mesh3[i, j] = (x, y, z)
            uvm[i, j] = (u * 600, v * 900)
    if abs(th_top) > 1e-3:
        mesh3 = _bisagra(mesh3, th_top)
    Qm = mesh3 @ sc.R.T
    nmesh = np.cross(Qm[0, 0] - Qm[0, -1], Qm[-1, 0] - Qm[0, 0])
    nmesh = nmesh / (np.linalg.norm(nmesh) + 1e-9)
    centro_n = (sc.R @ _bisagra(np.array([0, 1, 0], np.float32), th_top) if abs(th_top) > 1e-3 else sc.R @ np.array([0, 1, 0], np.float32))
    if centro_n[2] > 0:
        caras.append(dict(nombre="portada", kind="malla", Q=Qm, uv=uvm, n=centro_n / np.linalg.norm(centro_n), z=float(Qm[..., 2].mean()) + 0.05))
    # el reverso de la portada (cuando está abierta, vista desde dentro) ya salió como cara «top-y» interior

    X0, Z0, BUL = HX - 0.012, HZ - 0.012, 0.070

    def _bul(a, b):
        return BUL * (1 - (2 * a - 1) ** 2) * max(1 - (2 * b - 1) ** 2, 0.0) ** 0.6

    def _cara_pag(nombre, fun, nrm, uvmax):
        na, nb = 8, 3
        mesh = np.array([[fun(i / na, j / nb) for j in range(nb + 1)] for i in range(na + 1)], np.float32)
        uvg = np.array([[(i / na * uvmax[0], j / nb * uvmax[1]) for j in range(nb + 1)] for i in range(na + 1)], np.float32)
        n = np.array(nrm, np.float32) @ sc.R.T
        if n[2] <= 0.0:
            return
        Q = mesh @ sc.R.T
        caras.append(dict(nombre=nombre, kind="malla", tex=tex_hojas(), Q=Q, uv=uvg, n=n / np.linalg.norm(n), z=float(Q[..., 2].mean())))

    _cara_pag("hojas+z", lambda a, b: (-X0 + 2 * X0 * a, HP - 2 * HP * b, Z0 + _bul(a, b)), (0, 0, 1), (512, 64))
    _cara_pag("hojas-x", lambda a, b: (-X0 - _bul(a, b), HP - 2 * HP * b, -Z0 + 2 * Z0 * a), (-1, 0, 0), (256, 64))

    def ojos_cabeza():
        for zc in (-0.105, 0.105):
            yc = 0.012 + (0.035 if zc > 0 else -0.035)
            a, b = (zc + Z0) / (2 * Z0), (HP - yc) / (2 * HP)
            Pc = np.array([-X0 - _bul(a, b) - 0.003, yc, zc], np.float32)
            Qc = Pc @ sc.R.T
            cs_ = S(np.array(_persp(Qc))[:2])
            ez = (np.array([0, 0, 1], np.float32) @ sc.R.T)
            ey = (np.array([0, 1, 0], np.float32) @ sc.R.T)
            bz = (float(ez[0]), -float(ez[1]))                 # eje u del ojo (local +z) en pantalla
            bey = (-float(ey[0]), float(ey[1]))                # eje v del ojo (local -y = hacia abajo) en pantalla
            _ojo(c, tuple(cs_), bz, bey, 0.078 * px, P["ojos"], P["parpadeo"], P["mirada"])

    caras.sort(key=lambda f: f["z"])
    for f in caras:
        light = float(np.dot(f["n"], LUZ))
        k = 0.50 + 0.55 * max(light, 0.0) - 0.05
        if f["kind"] == "malla":
            pp = S(_proy_cam(sc, f["Q"]))
            _malla_textura(c, f.get("tex") or tex_tapa(), (f["uv"], pp), P)
            borde = [pp[0, :], pp[:, -1], pp[-1, ::-1], pp[::-1, 0]]
            path = skia.Path()
            first = True
            for seg in borde:
                for q in seg:
                    (path.moveTo if first else path.lineTo)(float(q[0]), float(q[1]))
                    first = False
            path.close()
            suave = 0.35 if "hojas" in f["nombre"] else 1.0
            c.drawPath(path, skia.Paint(AntiAlias=True, Color=_col((0, 0, 0), int(255 * np.clip((1 - k) * suave, 0, 0.7))) if k < 1 else _col((255, 240, 220), int(255 * np.clip((k - 1) * suave, 0, 0.4)))))
            c.drawPath(path, skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=trazo, Color=_col((40, 18, 20))))
            if f["nombre"] == "hojas-x":
                ojos_cabeza()
            continue
        pp = S(_proy_cam(sc, f["Q"]))
        if boil:
            pp = pp + rng_j.normal(0, 0.5, pp.shape)
        path = skia.Path()
        path.moveTo(*map(float, pp[0]))
        for q in pp[1:]:
            path.lineTo(float(q[0]), float(q[1]))
        path.close()
        if f["kind"] == "color":
            col = np.clip(np.array(f["color"], np.float32) * (0.62 + 0.62 * max(light, 0.0)), 0, 255)
            c.drawPath(path, skia.Paint(AntiAlias=True, Color=_col(col)))
        else:
            _malla_textura(c, f["tex"], (_uv_quad(f["uv"]), _quad_pp(pp)), P)
            c.drawPath(path, skia.Paint(AntiAlias=True, Color=_col((20, 10, 12), int(255 * np.clip((0.34 - 0.40 * max(light, 0.0)) * (0.35 if f['kind'] == 'tex' and 'hojas' in f['nombre'] else 1.0), 0, 0.5)))))
        c.drawPath(path, skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=trazo, Color=_col((38, 20, 22))))

    if boca_dar:
        patas_dibujar(cerca)

    img = np.array(surf.makeImageSnapshot().toarray())
    a = img[..., 3:4].astype(np.float32)
    rgb = np.where(a > 0, img[..., :3].astype(np.float32) * 255.0 / np.maximum(a, 1), 0)
    out = np.concatenate([np.clip(rgb, 0, 255), a], -1).astype(np.uint8)
    piv = (cx0, gy)
    if P["espejo"]:
        out = out[:, ::-1].copy()
        piv = (W - cx0, gy)
    return out, piv


def _persp(Q):
    f = 7.0 / (7.0 - Q[2] * 0.9)
    return (Q[0] * f, Q[1] * f)


def _proy_cam(sc, Q):
    """Puntos ya en espacio cámara (n,3) → coordenadas (n,2) con perspectiva débil, listas para S()."""
    Q = np.asarray(Q, np.float32)
    f = 7.0 / (7.0 - Q[..., 2:3] * 0.9)
    return Q[..., :2] * f * np.array([1, 1], np.float32)


def _uv_quad(uv):
    u = np.array(uv, np.float32)
    g = np.zeros((2, 2, 2), np.float32)
    g[0, 0], g[0, 1], g[1, 1], g[1, 0] = u[0], u[1], u[2], u[3]
    return g


def _quad_pp(pp):
    g = np.zeros((2, 2, 2), np.float32)
    g[0, 0], g[0, 1], g[1, 1], g[1, 0] = pp[0], pp[1], pp[2], pp[3]
    return g
