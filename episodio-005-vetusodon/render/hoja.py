#!/usr/bin/env python3
"""Motor de láminas de libreta (modos «libreta» e «info»): una página de papel crema donde se dibuja a mano, en tiempo real con la voz.

Una lámina = lista de ítems con tiempo (t0, t1) en segundos de la ESCENA y coordenadas en la página (PW × PH, 16:9). La cámara
(paneo + zoom + leve giro) se elige sola para encuadrar lo que se está dibujando en cada plano.

  L = Lamina(items, seed)
  cam0, cam1 = L.camara(t_a, t_b)                 # encuadre al inicio y al final del plano (escena-relativo)
  img = L.frame(t, cam, W, H)                     # float32 RGB [0,1]

Constructores de ítems (todos devuelven dict): T texto · S trazo · P polígono (contorno) · R relleno · E elipse · RC rectángulo · FL flecha
· SU subrayado · CR cruz · CK tilde · LL llave · GL glifo (emoji como silueta) · AN silueta del rig · F función propia.
"""
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))

PW, PH = 2560, 1440
CREMA = np.array([0.91, 0.86, 0.75], np.float32)
INK = (0.16, 0.11, 0.10)
ROJO = (0.68, 0.18, 0.15)
AZUL = (0.20, 0.30, 0.44)
VERDE = (0.22, 0.38, 0.26)
AMAR = (0.97, 0.78, 0.20)
GRIS = (0.42, 0.40, 0.37)
OCRE = (0.62, 0.45, 0.16)

_FONT, _TXT, _PAPEL, _GLIFO = {}, {}, {}, {}


def font(px):
    if px not in _FONT:
        _FONT[px] = ImageFont.truetype(str(AQUI / "fuentes" / "Caveat.ttf"), px)
    return _FONT[px]


def papel(seed=1):
    if seed in _PAPEL:
        return _PAPEL[seed]
    rng = np.random.default_rng(seed)
    base = np.zeros((PH, PW, 3), np.float32)
    base[:] = CREMA
    grano = cv2.GaussianBlur(rng.standard_normal((PH, PW)).astype(np.float32), (0, 0), 1.0) * 0.018
    fibra = cv2.resize(cv2.GaussianBlur(rng.standard_normal((PH // 8, PW // 8)).astype(np.float32), (0, 0), 3), (PW, PH)) * 0.11
    mancha = cv2.resize(cv2.GaussianBlur(rng.standard_normal((PH // 40, PW // 40)).astype(np.float32), (0, 0), 2), (PW, PH), interpolation=cv2.INTER_CUBIC) * 0.07
    base += (grano + fibra + mancha)[..., None] * np.array([1.0, 0.95, 0.80], np.float32)
    yy, xx = np.mgrid[0:PH, 0:PW].astype(np.float32)
    r2 = ((xx - PW / 2) / (PW / 2)) ** 2 + ((yy - PH / 2) / (PH / 2)) ** 2
    base *= (1 - 0.16 * r2 ** 1.3)[..., None]
    _PAPEL[seed] = np.clip(base, 0, 1)
    return _PAPEL[seed]


# ------------------------------------------------------------------ capa de tinta (con desplazamiento: solo se dibuja la zona visible)
class Capa:
    def __init__(self, ox, oy, w, h):
        self.ox, self.oy, self.w, self.h = ox, oy, w, h
        self.rgb = np.zeros((h, w, 3), np.float32)
        self.a = np.zeros((h, w), np.float32)
        self.hl = np.ones((h, w, 3), np.float32)          # marcador: se multiplica

    def blit(self, m, col, alpha, x0, y0):
        """m: máscara float (h,w) en coordenadas de página; x0,y0 = esquina."""
        x0, y0 = int(x0) - self.ox, int(y0) - self.oy
        h, w = m.shape
        xa, ya, xb, yb = max(x0, 0), max(y0, 0), min(x0 + w, self.w), min(y0 + h, self.h)
        if xa >= xb or ya >= yb:
            return
        mm = m[ya - y0:yb - y0, xa - x0:xb - x0] * alpha
        a = self.a[ya:yb, xa:xb]
        self.rgb[ya:yb, xa:xb] = self.rgb[ya:yb, xa:xb] * (1 - mm[..., None]) + mm[..., None] * np.asarray(col, np.float32)
        self.a[ya:yb, xa:xb] = a * (1 - mm) + mm

    def marcador(self, m, col, alpha, x0, y0):
        x0, y0 = int(x0) - self.ox, int(y0) - self.oy
        h, w = m.shape
        xa, ya, xb, yb = max(x0, 0), max(y0, 0), min(x0 + w, self.w), min(y0 + h, self.h)
        if xa >= xb or ya >= yb:
            return
        mm = (m[ya - y0:yb - y0, xa - x0:xb - x0] * alpha)[..., None]
        self.hl[ya:yb, xa:xb] *= (1 - mm) + mm * np.asarray(col, np.float32)

    def tinta(self, pts, f, w, col, alpha=0.92, cerrado=False, lineas=None):
        """Polilínea con progreso f (0..1)."""
        pts = np.asarray(pts, np.float32)
        if len(pts) < 2 or f <= 0:
            return
        if cerrado:
            pts = np.vstack([pts, pts[:1]])
        seg = np.hypot(*np.diff(pts, axis=0).T)
        cum = np.concatenate([[0], np.cumsum(seg)])
        lim = cum[-1] * min(f, 1.0)
        k = int(np.searchsorted(cum, lim, side="right"))
        P = pts[:k].copy()
        if k < len(pts):
            a = (lim - cum[k - 1]) / max(seg[k - 1], 1e-6)
            P = np.vstack([P, pts[k - 1] + (pts[k] - pts[k - 1]) * a])
        if len(P) < 2:
            return
        pad = int(w) + 4
        x0, y0 = int(P[:, 0].min()) - pad, int(P[:, 1].min()) - pad
        x1, y1 = int(P[:, 0].max()) + pad, int(P[:, 1].max()) + pad
        if x1 < self.ox or y1 < self.oy or x0 > self.ox + self.w or y0 > self.oy + self.h:
            return
        tmp = np.zeros((y1 - y0, x1 - x0), np.float32)
        cv2.polylines(tmp, [np.round((P - [x0, y0]) * 16).astype(np.int32).reshape(-1, 1, 2)], False, 1.0, max(1, int(round(w))), cv2.LINE_AA, 4)
        self.blit(tmp, col, alpha, x0, y0)

    def relleno(self, poly, col, alpha, marcador=False):
        poly = np.asarray(poly, np.float32)
        x0, y0 = int(poly[:, 0].min()) - 2, int(poly[:, 1].min()) - 2
        x1, y1 = int(poly[:, 0].max()) + 3, int(poly[:, 1].max()) + 3
        tmp = np.zeros((y1 - y0, x1 - x0), np.float32)
        cv2.fillPoly(tmp, [np.round((poly - [x0, y0]) * 16).astype(np.int32).reshape(-1, 1, 2)], 1.0, cv2.LINE_AA, 4)
        (self.marcador if marcador else self.blit)(tmp, col, alpha, x0, y0)


def _jit(pts, rng, amp):
    pts = np.asarray(pts, np.float32)
    if len(pts) < 3 or amp <= 0:
        return pts
    n = len(pts)
    ruido = cv2.GaussianBlur(rng.standard_normal((n, 2)).astype(np.float32), (0, 0), 1.2) * amp
    ruido[0] = ruido[-1] = 0
    return pts + ruido


def _densificar(pts, paso=14.0):
    pts = np.asarray(pts, np.float32)
    out = [pts[0]]
    for a, b in zip(pts[:-1], pts[1:]):
        n = max(1, int(np.hypot(*(b - a)) / paso))
        for i in range(1, n + 1):
            out.append(a + (b - a) * i / n)
    return np.array(out, np.float32)


# ------------------------------------------------------------------ constructores de ítems
def T(s, x, y, size=84, t0=0.0, t1=None, col=INK, rot=0.0, al="l", w_trazo=0.0, alpha=0.95):
    return dict(k="texto", s=s, x=x, y=y, size=size, t0=t0, t1=t1 if t1 is not None else t0 + max(0.5, 0.075 * len(s)), col=col, rot=rot, al=al, alpha=alpha)


def S(pts, t0, t1, w=6, col=INK, jit=3.0, alpha=0.9, cerrado=False, pasadas=1, seed=0):
    return dict(k="trazo", pts=np.asarray(pts, np.float32), t0=t0, t1=t1, w=w, col=col, jit=jit, alpha=alpha, cerrado=cerrado, pasadas=pasadas, seed=seed)


def P(pts, t0, t1, **kw):
    return S(pts, t0, t1, cerrado=True, **kw)


def R(pts, t0, t1, col=ROJO, alpha=0.55, marcador=False):
    return dict(k="relleno", pts=np.asarray(pts, np.float32), t0=t0, t1=t1, col=col, alpha=alpha, marcador=marcador)


def _elipse_pts(cx, cy, rx, ry, n=48, a0=0.0, a1=2 * np.pi, rot=0.0):
    a = np.linspace(a0, a1, n)
    x, y = rx * np.cos(a), ry * np.sin(a)
    c, s = np.cos(rot), np.sin(rot)
    return np.stack([cx + x * c - y * s, cy + x * s + y * c], 1)


def E(cx, cy, rx, ry, t0, t1, **kw):
    return S(_elipse_pts(cx, cy, rx, ry, 56), t0, t1, **kw)


def RC(x0, y0, x1, y1, t0, t1, **kw):
    return S([(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)], t0, t1, **kw)


def FL(p0, p1, t0, t1, w=7, col=INK, cabeza=34, **kw):
    p0, p1 = np.asarray(p0, np.float32), np.asarray(p1, np.float32)
    d = (p1 - p0) / (np.linalg.norm(p1 - p0) + 1e-6)
    n = np.array([-d[1], d[0]])
    pts = [p0, p1, p1 - d * cabeza + n * cabeza * 0.5, p1, p1 - d * cabeza - n * cabeza * 0.5]
    return S(pts, t0, t1, w=w, col=col, **kw)


def SU(x0, x1, y, t0, t1, w=6, col=INK, **kw):
    xs = np.linspace(x0, x1, 18)
    return S(np.stack([xs, y + 6 * np.sin(xs / 38.0)], 1), t0, t1, w=w, col=col, **kw)


def CR(cx, cy, r, t0, t1, w=9, col=ROJO):
    return S([(cx - r, cy - r), (cx + r, cy + r)], t0, t0 + (t1 - t0) * 0.5, w=w, col=col, jit=0), \
           S([(cx + r, cy - r), (cx - r, cy + r)], t0 + (t1 - t0) * 0.5, t1, w=w, col=col, jit=0)


def CK(cx, cy, r, t0, t1, w=9, col=VERDE):
    return S([(cx - r, cy), (cx - r * 0.3, cy + r * 0.8), (cx + r, cy - r * 0.8)], t0, t1, w=w, col=col, jit=0)


def LL(x, y0, y1, t0, t1, ancho=60, w=6, col=INK):
    ym = (y0 + y1) / 2
    pts = [(x, y0), (x + ancho * 0.5, y0 + 20), (x + ancho * 0.5, ym - 20), (x + ancho, ym), (x + ancho * 0.5, ym + 20), (x + ancho * 0.5, y1 - 20), (x, y1)]
    return S(pts, t0, t1, w=w, col=col)


def GL(glifo, cx, cy, tam, t0, t1, col=INK, alpha=0.88, flip=False, rot=0.0):
    return dict(k="glifo", g=glifo, cx=cx, cy=cy, tam=tam, t0=t0, t1=t1, col=col, alpha=alpha, flip=flip, rot=rot)


def AN(nombre, cx, cy, ancho, t0, t1, frame=4, col=INK, flip=False, rellenar=True, w=5):
    return dict(k="animal", n=nombre, cx=cx, cy=cy, ancho=ancho, t0=t0, t1=t1, frame=frame, col=col, flip=flip, rellenar=rellenar, w=w)


def F(fn, bbox, t0, t1):
    """Ítem propio: fn(capa, t, f) dibuja en la capa con coordenadas de página. bbox = (x0, y0, x1, y1) para el encuadre."""
    return dict(k="fn", fn=fn, bbox=bbox, t0=t0, t1=t1)


# ------------------------------------------------------------------ glifos (emoji → silueta)
def _glifo(g, tam, flip=False):
    key = (g, int(tam), flip)
    if key in _GLIFO:
        return _GLIFO[key]
    try:
        f = ImageFont.truetype("/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf", 109)
        im = Image.new("RGBA", (160, 160), (0, 0, 0, 0))
        ImageDraw.Draw(im).text((20, 10), g, font=f, embedded_color=True)
        a = np.asarray(im)[..., 3].astype(np.float32) / 255
    except Exception:
        a = np.zeros((160, 160), np.float32)
    ys, xs = np.nonzero(a > 0.1)
    if len(xs) == 0:
        a = np.zeros((8, 8), np.float32)
    else:
        a = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    s = tam / max(a.shape)
    a = cv2.resize(a, (max(2, int(a.shape[1] * s)), max(2, int(a.shape[0] * s))), interpolation=cv2.INTER_AREA)
    if flip:
        a = a[:, ::-1].copy()
    _GLIFO[key] = a
    return a


def _tile_texto(s, size, rot):
    key = (s, size, round(rot, 1))
    if key in _TXT:
        return _TXT[key]
    f = font(size)
    box = f.getbbox(s)
    w, h = box[2] - box[0] + 24, box[3] - box[1] + 30
    im = Image.new("L", (w, h), 0)
    ImageDraw.Draw(im).text((12 - box[0], 10 - box[1]), s, font=f, fill=255)
    a = np.asarray(im).astype(np.float32) / 255
    if abs(rot) > 0.05:
        c = (w / 2, h / 2)
        M = cv2.getRotationMatrix2D(c, rot, 1.0)
        cos, sin = abs(M[0, 0]), abs(M[0, 1])
        nw, nh = int(h * sin + w * cos), int(h * cos + w * sin)
        M[0, 2] += nw / 2 - c[0]
        M[1, 2] += nh / 2 - c[1]
        a = cv2.warpAffine(a, M, (nw, nh), flags=cv2.INTER_LINEAR)
    if len(_TXT) > 600:
        _TXT.clear()
    _TXT[key] = a
    return a


# ------------------------------------------------------------------ bbox de cada ítem (para el encuadre)
def _bbox(it):
    k = it["k"]
    if k == "texto":
        a = _tile_texto(it["s"], it["size"], it["rot"])
        h, w = a.shape
        x = it["x"] - (0 if it["al"] == "l" else (w / 2 if it["al"] == "c" else w))
        return (x, it["y"] - h * 0.6, x + w, it["y"] + h * 0.4)
    if k in ("trazo", "relleno"):
        p = it["pts"]
        return (p[:, 0].min() - 10, p[:, 1].min() - 10, p[:, 0].max() + 10, p[:, 1].max() + 10)
    if k == "glifo":
        r = it["tam"] / 2
        return (it["cx"] - r, it["cy"] - r, it["cx"] + r, it["cy"] + r)
    if k == "animal":
        return (it["cx"] - it["ancho"] / 2, it["cy"] - it["ancho"] * 0.35, it["cx"] + it["ancho"] / 2, it["cy"] + it["ancho"] * 0.35)
    return it["bbox"]


def encajar(items, mx=0.032, my=0.04):
    """Desplaza TODO el contenido de una lámina (solo traslación, sin cambiar tamaños) para que quede dentro del margen seguro de la página
    (3,2 % a los lados, 4 % arriba y abajo): varias láminas se dibujaban hasta el borde o más allá (el calendario llegaba a x = 2590 en una página de 2560) y la cámara
    de la libreta o la tarjeta las mostraba cortadas. Los ítems propios (`F`: reloj, mapas) se desplazan con un envoltorio exacto de la capa."""
    plano = []

    def aplanar(x):
        if isinstance(x, (list, tuple)):
            for y in x:
                aplanar(y)
        elif x is not None:
            plano.append(x)
    aplanar(items)
    bb = np.array([_bbox(it) for it in plano], np.float64)
    x0, y0, x1, y1 = bb[:, 0].min(), bb[:, 1].min(), bb[:, 2].max(), bb[:, 3].max()
    lx, ly = mx * PW, my * PH

    def corr(a0, a1, lim0, lim1, lo, hi):
        if a1 - a0 > hi - lo:                                   # no cabe: se centra
            return (lo + hi) / 2 - (a0 + a1) / 2
        if a0 < lo:
            return lo - a0
        if a1 > hi:
            return hi - a1
        return 0.0
    dx = int(round(corr(x0, x1, 0, PW, lx, PW - lx)))                # enteros: la capa indexa con ellos
    dy = int(round(corr(y0, y1, 0, PH, ly, PH - ly)))
    if abs(dx) < 0.5 and abs(dy) < 0.5:
        return plano
    for it in plano:
        k = it["k"]
        if k == "texto":
            it["x"] += dx
            it["y"] += dy
        elif k in ("trazo", "relleno"):
            it["pts"] = it["pts"] + np.array([dx, dy], np.float32)
        elif k == "glifo" or k == "animal":
            it["cx"] += dx
            it["cy"] += dy
        elif k == "fn":
            fn = it["fn"]

            def g(capa, t, f, fn=fn, dx=dx, dy=dy):
                capa.ox -= dx
                capa.oy -= dy
                try:
                    fn(capa, t, f)
                finally:
                    capa.ox += dx
                    capa.oy += dy
            it["fn"] = g
            b = it["bbox"]
            it["bbox"] = (b[0] + dx, b[1] + dy, b[2] + dx, b[3] + dy)
    return plano


class Lamina:
    def __init__(self, items, seed=1, papel_id=1):
        self.items = []

        def aplanar(x):
            if isinstance(x, (list, tuple)):
                for y in x:
                    aplanar(y)
            elif x is not None:
                self.items.append(x)
        aplanar(items)
        self.rng = np.random.default_rng(seed)
        for i, it in enumerate(self.items):
            it["_id"] = i
            it["_bb"] = _bbox(it)
            if it["k"] == "trazo":
                r = np.random.default_rng(seed * 1000 + i + it.get("seed", 0))
                p = _densificar(it["pts"], 18.0)
                it["_p"] = _jit(p, r, it["jit"])
                if it["pasadas"] > 1:
                    it["_p2"] = _jit(p, r, it["jit"] * 1.8) + r.normal(0, 2.0, 2)
        self.papel_id = papel_id
        self.T_FIN = max([it["t1"] for it in self.items] + [0.0])

    # -------------------------------------------------------------- encuadre automático
    def camara(self, ta, tb, zmax=2.4, zmin=1.0, margen=1.25):
        """Encuadre (cx, cy, zoom, giro) al inicio y al final del plano, siguiendo lo que se dibuja en [ta, tb]."""
        def enc(t0, t1):
            act = [it for it in self.items if it["t1"] >= t0 - 0.2 and it["t0"] <= t1 + 0.1 and it["k"] != "fn" or (it["k"] == "fn" and it["t1"] >= t0 and it["t0"] <= t1)]
            act = [it for it in act if it["t0"] <= t1 and it["t1"] >= t0 - 0.6]
            if not act:
                return (PW / 2, PH / 2, 1.0)
            bb = np.array([it["_bb"] for it in act])
            x0, y0, x1, y1 = bb[:, 0].min(), bb[:, 1].min(), bb[:, 2].max(), bb[:, 3].max()
            w, h = (x1 - x0) * margen, (y1 - y0) * margen
            z = float(np.clip(min(PW / max(w, 1), PH / max(h, 1)), zmin, zmax))
            return ((x0 + x1) / 2, (y0 + y1) / 2, z)
        a = enc(ta, ta + 0.5 * (tb - ta))
        b = enc(ta + 0.5 * (tb - ta), tb)
        # zoom suave: nunca más de ×1,35 de diferencia entre inicio y fin del plano (cámara tranquila)
        zb = float(np.clip(b[2], a[2] / 1.35, a[2] * 1.35))
        return dict(cx=a[0], cy=a[1], z=a[2], rot=0.0), dict(cx=b[0], cy=b[1], z=zb, rot=0.0)

    # -------------------------------------------------------------- cuadro
    def frame(self, t, cam, W=1280, H=720, tt=None):
        z = cam["z"]
        vw, vh = PW / z, PH / z
        x0 = float(np.clip(cam["cx"] - vw / 2, 0, max(0.0, PW - vw)))                # la cámara no se sale de la página (antes ±60 px: el borde se replicaba y dejaba rayas)
        y0 = float(np.clip(cam["cy"] - vh / 2, 0, max(0.0, PH - vh)))
        ox, oy = int(max(0, x0 - 30)), int(max(0, y0 - 30))
        ex, ey = int(min(PW, x0 + vw + 30)), int(min(PH, y0 + vh + 30))
        capa = Capa(ox, oy, ex - ox, ey - oy)
        for it in self.items:
            if t < it["t0"]:
                continue
            bb = it["_bb"]
            if bb[2] < ox - 40 or bb[0] > ex + 40 or bb[3] < oy - 40 or bb[1] > ey + 40:
                continue
            f = float(np.clip((t - it["t0"]) / max(it["t1"] - it["t0"], 1e-3), 0, 1))
            _DIB[it["k"]](capa, it, f, t)
        pg = papel(self.papel_id)[oy:ey, ox:ex]
        img = pg * (1 - capa.a[..., None]) * capa.hl + capa.rgb
        s = W / vw
        M = np.array([[s, 0, -(x0 - ox) * s], [0, s, -(y0 - oy) * s]], np.float32)
        if abs(cam.get("rot", 0)) > 1e-3:
            R_ = cv2.getRotationMatrix2D((W / 2, H / 2), cam["rot"], 1.0)
            M = (np.vstack([R_, [0, 0, 1]]) @ np.vstack([M, [0, 0, 1]]))[:2].astype(np.float32)
        return cv2.warpAffine(img.astype(np.float32), M, (W, H), flags=cv2.INTER_AREA if s < 0.9 else cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def _d_texto(capa, it, f, t):
    a = _tile_texto(it["s"], it["size"], it["rot"])
    h, w = a.shape
    x = it["x"] - (0 if it["al"] == "l" else (w / 2 if it["al"] == "c" else w))
    y = it["y"] - h * 0.6
    if f < 1.0:
        edge = 26
        cut = f * (w + edge)
        cols = np.clip((cut - np.arange(w, dtype=np.float32)) / edge, 0, 1)[None, :]
        a = a * cols
    capa.blit(a, it["col"], it["alpha"], x, y)


def _d_trazo(capa, it, f, t):
    capa.tinta(it["_p"], f, it["w"], it["col"], it["alpha"], it["cerrado"])
    if it["pasadas"] > 1 and f > 0.35:
        capa.tinta(it["_p2"], (f - 0.35) / 0.65, it["w"] * 0.6, it["col"], it["alpha"] * 0.55, it["cerrado"])


def _d_relleno(capa, it, f, t):
    capa.relleno(it["pts"], it["col"], it["alpha"] * f, it["marcador"])


def _d_glifo(capa, it, f, t):
    a = _glifo(it["g"], it["tam"], it["flip"])
    h, w = a.shape
    e = f * f * (3 - 2 * f)
    capa.blit(a, it["col"], it["alpha"] * e, it["cx"] - w / 2, it["cy"] - h / 2)


_SILA = {}


def _d_animal(capa, it, f, t):
    import sombra as SB
    key = (it["n"], it["frame"], int(it["ancho"]), it["flip"])
    if key not in _SILA:
        S_ = SB.silueta(it["n"])
        fr = S_["frames"][it["frame"] % S_["n"]] > 0
        ys, xs = np.nonzero(fr)
        fr = fr[ys.min():ys.max() + 1, xs.min():xs.max() + 1].astype(np.uint8)
        s = it["ancho"] / fr.shape[1]
        m = cv2.resize(fr, (int(fr.shape[1] * s), int(fr.shape[0] * s)), interpolation=cv2.INTER_AREA)
        m = (cv2.GaussianBlur(m.astype(np.float32), (0, 0), 1.5) > 0.5).astype(np.uint8)
        if it["flip"]:
            m = m[:, ::-1].copy()
        cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        cs = sorted(cs, key=lambda c: -len(c))[:1]
        cont = [np.asarray(cv2.approxPolyDP(c, 1.5, True), np.float32).reshape(-1, 2) for c in cs]
        hat = np.zeros(m.shape, np.float32)
        for k_ in range(-m.shape[0], m.shape[1], 14):                     # rayado diagonal
            cv2.line(hat, (k_, 0), (k_ + m.shape[0], m.shape[0]), 1.0, 2, cv2.LINE_AA)
        _SILA[key] = (cont, m.astype(np.float32), hat * m)
    cont, m, hat = _SILA[key]
    x0, y0 = it["cx"] - m.shape[1] / 2, it["cy"] - m.shape[0] / 2
    fc = min(1.0, f / 0.7)
    for c in cont:
        capa.tinta(c + [x0, y0], fc, it["w"], it["col"], 0.9, True)
    if it["rellenar"] and f > 0.55:
        k = (f - 0.55) / 0.45
        capa.blit(hat, it["col"], 0.38 * k, x0, y0)
        capa.blit(m, it["col"], 0.10 * k, x0, y0)


def _d_fn(capa, it, f, t):
    it["fn"](capa, t, f)


_DIB = dict(texto=_d_texto, trazo=_d_trazo, relleno=_d_relleno, glifo=_d_glifo, animal=_d_animal, fn=_d_fn)


# ------------------------------------------------------------------ dibujos reutilizables (polilíneas en una caja unitaria)
def spline(pts, cerrado=False, n=10):
    """Curva Catmull-Rom que pasa por los puntos."""
    p = np.asarray(pts, np.float32)
    if len(p) < 3:
        return p
    if cerrado:
        q = np.vstack([p[-1:], p, p[:1], p[1:2]])
    else:
        q = np.vstack([p[:1], p, p[-1:]])
    out = []
    for i in range(1, len(q) - 2):
        p0, p1, p2, p3 = q[i - 1], q[i], q[i + 1], q[i + 2]
        for t in np.linspace(0, 1, n, endpoint=False):
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    out.append(p[0] if cerrado else p[-1])
    return np.array(out, np.float32)


def craneo_partes(x, y, w, flip=False):
    """Cráneo de cinodonte de perfil (mira a la derecha) en la caja que empieza en (x, y) con ancho w. Devuelve dict de polilíneas."""
    u = w / 100.0
    def tr(p, sp=False, cer=False):
        if sp:
            p = spline(p, cer)
        return [(x + (100 - a if flip else a) * u, y + b * u) for a, b in p]
    cr = [(0, 24), (3, 15), (12, 9), (26, 7), (40, 9), (56, 11), (72, 12), (88, 15), (97, 20), (99, 26), (96, 31), (88, 32), (74, 33), (62, 34), (52, 37),
          (44, 39), (36, 41), (28, 41), (21, 38), (14, 34), (7, 30), (1, 27)]
    ventana = [(a, b) for a, b in _elipse_pts(21, 22, 14, 9, 28)]
    orbita = [(a, b) for a, b in _elipse_pts(49, 21, 7.5, 7.5, 24)]
    narina = [(a, b) for a, b in _elipse_pts(94, 21, 2.4, 1.8, 14)]
    arco = [(33, 30), (42, 34), (52, 34)]
    inc = [[(96 - 1.5 * i, 31), (96.5 - 1.5 * i, 36.5)] for i in range(3)]
    canino = [(86, 32), (84.5, 45), (82, 32)]
    post = [[(73 - 4 * i, 33), (72 - 4 * i, 36.5), (71 - 4 * i, 33)] for i in range(4)]
    man = [(97, 37), (86, 43), (68, 46), (52, 48), (40, 48), (31, 45), (28, 40), (36, 38), (52, 38), (70, 37), (88, 36)]
    dentario = [(97, 37), (86, 43), (68, 46), (54, 48), (46, 46), (44, 38), (60, 38), (76, 37), (90, 36), (97, 37)]
    atras = [[(46, 46), (40, 48), (31, 45), (28, 40), (36, 38), (44, 38)], [(38, 40), (34, 43)], [(32, 40), (29, 38)]]
    coronoides = [(44, 38), (41, 31), (36, 31), (36, 38)]
    articular = [(a, b) for a, b in _elipse_pts(30, 41, 2.8, 2.4, 12)]
    cuadrado = [(a, b) for a, b in _elipse_pts(31, 37, 2.6, 2.4, 12)]
    return dict(craneo=tr(cr, True, True), ventana=tr(ventana), orbita=tr(orbita), narina=tr(narina), arco=tr(arco), inc=[tr(i) for i in inc], canino=tr(canino),
                post=[tr(p) for p in post], mandibula=tr(man, True, True), dentario=tr(dentario, True, True), atras=[tr(a) for a in atras], coronoides=tr(coronoides),
                articular=tr(articular), cuadrado=tr(cuadrado))


def craneo(x, y, w, t0, t1, partes=("craneo", "ventana", "orbita", "narina", "dientes", "mandibula"), col=INK, wl=6, flip=False, resaltar=None):
    """Lista de ítems que dibuja el cráneo por partes (de t0 a t1)."""
    P_ = craneo_partes(x, y, w, flip)
    out, n = [], len(partes)
    for i, p in enumerate(partes):
        a, b = t0 + (t1 - t0) * i / n, t0 + (t1 - t0) * (i + 1) / n
        if p == "dientes":
            for g in P_["inc"] + [P_["canino"]] + P_["post"]:
                out.append(S(g, a, b, w=wl * 0.8, col=col, jit=1.0))
        elif p in ("atras",):
            for g in P_["atras"]:
                out.append(S(g, a, b, w=wl, col=col))
        elif p in P_:
            out.append(S(P_[p], a, b, w=wl, col=col, cerrado=p in ("craneo", "ventana", "orbita", "narina", "dentario", "articular", "cuadrado", "mandibula")))
    return out
