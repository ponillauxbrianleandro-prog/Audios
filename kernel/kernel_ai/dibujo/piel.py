"""La piel: sangre y melanina por zonas, poros, microrrelieve, líneas que se marcan con la edad y con el gesto, pecas, lunares, labios, barba rasurada, humedad y suciedad.

Todo se calcula (ninguna foto, ninguna imagen ajena) y sale como tres mapas por zona del cuerpo: color, [aspereza, mojado, cavidad] y altura en milímetros.
Los usa igual Blender en la PC y Godot en el teléfono. Solo NumPy, SciPy y Pillow."""
from __future__ import annotations

from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import fft as sfft
from scipy import ndimage as ndi

from ..academia.tresde.raster import _fragmentos
from ..pro3d import anatomia as A
from ..pro3d import rostro as R
from . import cabeza as K
from .ojo import rgb

ZONAS = ("cara", "cabeza", "cuerpo")
# cuánto absorbe cada pigmento por canal (rojo, verde, azul): la sangre come verde y azul, la melanina come sobre todo azul
SANGRE = np.array([0.10, 0.62, 0.55], np.float32)
MELANINA = np.array([0.50, 0.92, 1.35], np.float32)
# el lienzo frontal: la cara media vista de frente (dm), donde se dibujan labios, líneas y pecas antes de llevarlos a la textura
_X0, _X1, _Y0, _Y1 = -1.05, 1.05, -1.05, 1.45


def lineal(c) -> np.ndarray:
    c = np.asarray(c, np.float32)
    return np.where(c <= 0.04045, c / 12.92, ((np.maximum(c, 0) + 0.055) / 1.055) ** 2.4).astype(np.float32)


def a_srgb(c) -> np.ndarray:
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055).astype(np.float32)


# ------------------------------------------------------------------ ruido
def ruido(r, lado: int, px: float) -> np.ndarray:
    """Ruido suave que se repite sin costura, con manchas de `px` píxeles, en [-1, 1]."""
    factor = max(1, int(px / 5))
    n = max(8, lado // factor)
    base = min(n, 2048)
    fy, fx = sfft.fftfreq(base)[:, None], sfft.rfftfreq(base)[None, :]
    e = px / factor
    z = sfft.irfft2(sfft.rfft2(r.standard_normal((base, base)).astype(np.float32)) * np.exp(-((fx ** 2 + fy ** 2) * (e * 2.2) ** 2)).astype(np.float32), s=(base, base))
    z = (z / (z.std() * 2.6 + 1e-9)).clip(-1, 1).astype(np.float32)
    if n > base:
        z = np.tile(z, (n // base + 1, n // base + 1))[:n, :n]
    if factor > 1:
        z = np.asarray(Image.fromarray(np.pad(z, 2, mode="wrap")).resize(((n + 4) * factor, (n + 4) * factor), Image.BICUBIC), np.float32)[2 * factor:2 * factor + lado, 2 * factor:2 * factor + lado]
    if z.shape != (lado, lado):
        z = np.asarray(Image.fromarray(z).resize((lado, lado), Image.BICUBIC), np.float32)
    return z


def celdas(r, lado: int, px: float) -> tuple:
    """Celdas al azar de `px` píxeles (Worley): (distancia al centro más cercano, distancia al borde), en unidades de celda; se repite sin costura."""
    b = min(lado, 1024)
    n = max(4, int(round(b / px)))
    pts = r.random((n, n, 2)).astype(np.float32)
    g = (np.arange(b, dtype=np.float32) + 0.5) * n / b
    i = g.astype(int)
    fr = g - i
    f1 = np.full((b, b), 9.0, np.float32)
    f2 = f1.copy()
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            p = pts[np.ix_((i + dy) % n, (i + dx) % n)]
            d = np.hypot(dx + p[..., 0] - fr[None, :], dy + p[..., 1] - fr[:, None])
            f2 = np.minimum(f2, np.maximum(f1, d))
            f1 = np.minimum(f1, d)
    k = -(-lado // b)
    return np.tile(f1, (k, k))[:lado, :lado], np.tile(f2 - f1, (k, k))[:lado, :lado]


# ------------------------------------------------------------------ de la malla a la textura
@lru_cache(maxsize=3)
def _baldosa(zona: str, lado: int) -> dict:
    """Qué triángulo y qué punto de la malla le toca a cada píxel de la textura de una zona."""
    a, u = A.cargar(), K.union()
    nb = u["nb"]
    if zona == "cuerpo":
        cuantas = int((u["mat"] == 0).sum())
        V4 = u["F4"][:cuantas]
        usadas = {tuple(f) for f in V4.tolist()}
        q = np.array([tuple(f) in usadas for f in a["f_body"].tolist()])
        V4, T4, UV = a["f_body"][q].astype(int), a["uv_body"][q].astype(int), a["VT"]
        tri, tuv = np.concatenate([V4[:, :3], V4[:, [0, 2, 3]]]), np.concatenate([T4[:, :3], T4[:, [0, 2, 3]]])
        corre = 0.0
    else:
        m = u["mat"] > 0
        V4, T4, UV = u["F4"][m], u["FT4"][m], u["UV"]
        lleno = V4[:, 3] >= 0
        tri, tuv = np.concatenate([V4[:, :3], V4[lleno][:, [0, 2, 3]]]), np.concatenate([T4[:, :3], T4[lleno][:, [0, 2, 3]]])
        corre = 0.0 if zona == "cara" else 1.0
        esta = (UV[tuv][..., 0].mean(1) < 1.0) == (zona == "cara")
        tri, tuv = tri[esta], tuv[esta]
    xy = (UV[tuv] - np.array([corre, 0.0])) * lado
    xy[..., 1] = lado - xy[..., 1]
    pix, t, b = _fragmentos(xy.astype(np.float64), lado, lado)
    pix, uno = np.unique(pix, return_index=True)
    t, b = t[uno], b[uno]
    P = a["V"] if zona == "cuerpo" else _con_cuerpo(referencia())
    e1, e2 = P[tri[:, 1]] - P[tri[:, 0]], P[tri[:, 2]] - P[tri[:, 0]]
    u1, u2 = xy[:, 1] - xy[:, 0], xy[:, 2] - xy[:, 0]
    px_dm = float(np.sqrt(np.abs(u1[:, 0] * u2[:, 1] - u1[:, 1] * u2[:, 0]).sum() / np.linalg.norm(np.cross(e1, e2), axis=1).sum()))
    # las islas se estiran unos píxeles hacia afuera: al filtrar la textura no aparece la costura
    idx = np.full(lado * lado, -1, np.int32)
    idx[pix] = pix
    idx = idx.reshape(lado, lado)
    for _ in range(max(4, lado // 400)):
        for eje, paso in ((0, 1), (0, -1), (1, 1), (1, -1)):
            v = np.roll(idx, paso, eje)
            idx = np.where(idx < 0, v, idx)
    idx = idx.ravel()
    borde = np.flatnonzero(idx >= 0)
    borde = borde[idx[borde] != borde]
    return {"lado": lado, "pix": pix, "tri": tri[t].astype(np.int32), "bar": b.astype(np.float32), "px_dm": px_dm, "borde": borde, "borde_de": idx[borde]}


def _con_cuerpo(campo: np.ndarray) -> np.ndarray:
    """Un campo definido en la cabeza, con los vértices del anillo del cuerpo completados con los de la nuca que tienen al lado (para la costura)."""
    u = K.union()
    nb = u["nb"]
    out = np.zeros((nb, *campo.shape[1:]), np.float32)
    lazo = u["lazo"] - nb
    a = A.cargar()["V"][u["anillo"]]
    V = referencia()[lazo] * 0.96
    t1, t2 = np.arctan2(a[:, 0], a[:, 2] - a[:, 2].mean()), np.arctan2(V[:, 0], V[:, 2] - V[:, 2].mean())
    d = np.abs((t1[:, None] - t2[None] + np.pi) % (2 * np.pi) - np.pi)
    out[u["anillo"]] = campo[lazo[d.argmin(1)]]
    return np.concatenate([out, campo])


@lru_cache(maxsize=1)
def referencia() -> np.ndarray:
    """La cara media en su propio espacio, con los vértices del corte: ahí están definidas las zonas (valen para cualquier identidad)."""
    u = K.union()
    V = R.cargar()["V"]
    t = u["t"][:, None]
    return np.concatenate([V, V[u["i"]] * (1 - t) + V[u["j"]] * t]).astype(np.float32)


def a_textura(b: dict, campo: np.ndarray, fondo: float = 0.0) -> np.ndarray:
    """Un valor por vértice -> un valor por píxel."""
    campo = np.asarray(campo, np.float32)
    lado = b["lado"]
    out = np.full((lado * lado, *campo.shape[1:]), fondo, np.float32)
    w = b["bar"]
    v = campo[b["tri"][:, 0]]
    if campo.ndim == 1:
        out[b["pix"]] = v * w[:, 0] + campo[b["tri"][:, 1]] * w[:, 1] + campo[b["tri"][:, 2]] * w[:, 2]
    else:
        out[b["pix"]] = v * w[:, :1] + campo[b["tri"][:, 1]] * w[:, 1:2] + campo[b["tri"][:, 2]] * w[:, 2:]
    return out.reshape(lado, lado, *campo.shape[1:])


def lleva_campo(b: dict, campo: np.ndarray) -> np.ndarray:
    return a_textura(b, _con_cuerpo(campo))


def _estirar(b: dict, t: np.ndarray) -> np.ndarray:
    q = t.reshape(b["lado"] ** 2, -1)
    q[b["borde"]] = q[b["borde_de"]]
    return t


def _gauss(P, centro, radios):
    return np.exp(-(((P - np.asarray(centro, np.float32)) / np.asarray(radios, np.float32)) ** 2).sum(-1))


# ------------------------------------------------------------------ el lienzo frontal
def _px(p, lado):
    p = np.asarray(p, float)
    return [((x - _X0) / (_X1 - _X0) * lado, (_Y1 - y) / (_Y1 - _Y0) * lado * (_Y1 - _Y0) / (_X1 - _X0)) for x, y in p[:, :2]]


def _curva(p, n=40, cerrada=False):
    p = np.asarray(p, float)
    q = np.concatenate([p[-1:], p, p[:2]]) if cerrada else np.concatenate([2 * p[:1] - p[1:2], p, 2 * p[-1:] - p[-2:-1]])
    tramos = len(p) if cerrada else len(p) - 1
    t = np.linspace(0, tramos, n * tramos, endpoint=not cerrada)
    i = np.minimum(t.astype(int), tramos - 1)
    u = (t - i)[:, None]
    a, b_, c, d = q[i], q[i + 1], q[i + 2], q[i + 3]
    return 0.5 * (2 * b_ + (c - a) * u + (2 * a - 5 * b_ + 4 * c - d) * u ** 2 + (3 * b_ - a - 3 * c + d) * u ** 3)


def _lineas(f: dict, m: dict) -> list:
    """Las líneas de la cara: [(puntos (x, y), ancho mm, hondo mm)]. La edad las deja marcadas; el gesto las marca mientras dura."""
    p = R.cargar()["V"][R.cargar()["p68"]][:, :2].astype(float)
    v = float(np.clip((float(f["edad"]) - 24) / 52, 0, 1)) ** 1.15
    g = lambda *n: max(max(m.get(k + "_L", 0.0), m.get(k + "_R", 0.0), m.get(k, 0.0)) for k in n)                     # noqa: E731
    lado = lambda s, *n: max(m.get(k + ("_L" if s > 0 else "_R"), 0.0) for k in n)                                  # noqa: E731
    r = np.random.default_rng(int(f.get("semilla", 7)) * 7 + 3)
    out = []
    frente = 0.9 * max(g("browInnerUp"), g("browOuterUp"))
    ceja = (p[19, 1] + p[24, 1]) / 2
    for k, y in enumerate((0.17, 0.29, 0.41, 0.52)):
        xs = np.linspace(-0.52 + 0.05 * k, 0.52 - 0.05 * k, 9)
        ys = ceja + y + 0.035 * np.cos(xs * 3.2) + r.normal(0, 0.008, 9)
        corte = r.uniform(0.55, 1.0)
        out.append((np.c_[xs * corte + r.normal(0, 0.03), ys], 0.9, (0.015 + 0.20 * v + 0.24 * frente) * (1 - 0.14 * k)))
    for s in (-1, 1):
        ent = 0.10 * v + 0.30 * max(lado(s, "browDown"), 0.6 * g("noseSneer"))
        x = s * (abs(p[21, 0]) * 0.62)
        out.append((np.array([[x, p[27, 1] + 0.02], [x * 1.06, p[27, 1] + 0.12], [x * 0.96, p[27, 1] + 0.23]]), 1.0, ent))
        nariz, boca = p[35 if s > 0 else 31], p[54 if s > 0 else 48]
        surco = 0.05 + 0.30 * v + 0.30 * max(lado(s, "mouthSmile"), 0.8 * lado(s, "cheekSquint"), 0.9 * lado(s, "noseSneer"), 0.6 * lado(s, "mouthUpperUp"))
        out.append((np.array([nariz + (s * 0.055, 0.045), nariz + (s * 0.125, -0.06), (nariz + boca) / 2 + (s * 0.125, -0.03), boca + (s * 0.085, 0.02), boca + (s * 0.085, -0.07)]), 1.6, surco))
        out.append((np.array([boca + (s * 0.015, -0.015), boca + (s * 0.05, -0.08), boca + (s * 0.055, -0.17)]), 1.2, 0.02 + 0.24 * v ** 1.4 + 0.18 * lado(s, "mouthFrown")))
        ext, inn, inf = p[45 if s > 0 else 36], p[42 if s > 0 else 39], p[46 if s > 0 else 41]
        out.append((np.array([inn + (s * 0.02, -0.055), (inn + inf) / 2 + (0, -0.085), inf + (0, -0.088), ext + (s * 0.03, -0.075)]), 1.0, 0.045 + 0.16 * v + 0.10 * lado(s, "eyeSquint", "cheekSquint")))
        for q in range(2):
            out.append((np.array([inf + (-s * 0.10, -0.115 - 0.035 * q), inf + (0, -0.125 - 0.035 * q), inf + (s * 0.12, -0.10 - 0.035 * q)]), 0.5, 0.025 + 0.07 * v + 0.05 * lado(s, "cheekSquint")))
        pata = 0.016 + 0.17 * v + 0.24 * max(lado(s, "cheekSquint"), 0.9 * lado(s, "eyeSquint"), 0.5 * lado(s, "mouthSmile"))
        for q, (ang, largo) in enumerate(((28, 0.17), (8, 0.21), (-12, 0.20), (-32, 0.15))):
            a = np.radians(ang + r.normal(0, 4))
            d = np.array([s * np.cos(a), np.sin(a)])
            o = ext + np.array([s * 0.075, 0.0]) + d * 0.02
            out.append((np.array([o, o + d * largo * 0.5 + (0, 0.008), o + d * largo + (0, -0.006)]), 0.6, pata * (0.7 + 0.3 * (q % 2))))
        for q in range(3):
            y = p[28, 1] - 0.03 * q + 0.02
            out.append((np.array([[s * 0.02, y], [s * 0.085, y + 0.03]]), 0.7, 0.02 * v + 0.22 * g("noseSneer")))
    menton = (p[57] + p[8]) / 2
    out.append((np.array([menton + (-0.17, -0.02), menton + (0, 0.035), menton + (0.17, -0.02)]), 1.8, 0.05 + 0.10 * v + 0.15 * g("mouthShrugLower")))
    for q, y in enumerate((-0.86, -0.97)):
        out.append((np.c_[np.linspace(-0.5, 0.5, 7), y + 0.04 * np.linspace(-1, 1, 7) ** 2 + r.normal(0, 0.006, 7)], 1.1, 0.05 + 0.16 * v))
    return out


@lru_cache(maxsize=1)
def labios() -> tuple:
    """(contorno de afuera, abertura) de la boca de referencia, en (x, y)."""
    p = R.cargar()["V"][R.cargar()["p68"]][:, :2].astype(float)
    return _curva(p[48:60], 12, True), np.concatenate([_curva(np.concatenate([p[48:49], p[60:65], p[54:55]]), 10)[:-1], _curva(np.concatenate([p[54:55], p[64:68], p[60:61], p[48:49]]), 10)])


def _frontal(f: dict, m: dict, lado: int) -> dict:
    """Los dibujos hechos de frente: {"labio", "surco" (mm), "sangre", "melanina", "barba", "raya" (relieve de labios, mm)}."""
    alto = int(lado * (_Y1 - _Y0) / (_X1 - _X0))
    ppmm = lado / (_X1 - _X0) / 100
    r = np.random.default_rng(int(f.get("semilla", 7)) * 11 + 19)

    def mascara(poli, blando):
        im = Image.new("L", (lado, alto), 0)
        ImageDraw.Draw(im).polygon(_px(poli, lado), fill=255)
        return np.asarray(im.filter(ImageFilter.GaussianBlur(blando * ppmm)), np.float32) / 255

    fuera, dentro = labios()
    labio = mascara(fuera, 0.45)
    ribete = np.clip(mascara(fuera + np.sign(fuera - fuera.mean(0)) * 0.012, 0.5) - labio, 0, 1)
    xs = (np.arange(lado, dtype=np.float32) + 0.5) / lado * (_X1 - _X0) + _X0
    ys = _Y1 - (np.arange(alto, dtype=np.float32) + 0.5) / lado * (_X1 - _X0)
    tuerce = ndi.zoom(r.normal(0, 1, (12, 40)).astype(np.float32), (alto / 12, lado / 40), order=3)[:alto, :lado]
    fino = ndi.gaussian_filter1d(r.normal(0, 1, 4096).astype(np.float32), 7, mode="wrap")
    grueso = ndi.gaussian_filter1d(r.normal(0, 1, 4096).astype(np.float32), 22, mode="wrap")
    coord = (xs[None, :] * (1 + 0.28 * ((ys - ys[np.argmin(np.abs(ys + 0.36))]) ** 2)[:, None] * 4) + 0.010 * tuerce) * 2100
    hilo = np.abs(np.interp(coord.ravel() % 4096, np.arange(4096), fino / fino.std())).reshape(coord.shape)
    ancho = np.abs(np.interp(coord.ravel() % 4096, np.arange(4096), grueso / grueso.std())).reshape(coord.shape)
    raya = labio * (np.clip(hilo, 0, 1.5) * 0.040 + np.clip(ancho, 0, 1.5) * 0.050 - 0.055)
    surco = np.zeros((alto, lado), np.float32)
    for pts, w, hondo in _lineas(f, m):
        if hondo < 0.008:
            continue
        cv = _curva(pts, 24)
        im = Image.new("L", (lado, alto), 0)
        d = ImageDraw.Draw(im)
        q = _px(cv, lado)
        n = len(q)
        for i in range(n - 1):
            s = (i + 0.5) / n
            d.line([q[i], q[i + 1]], fill=int(255 * np.clip(np.sin(np.pi * (0.06 + 0.88 * s)) ** 0.6, 0, 1)), width=max(1, round(w * 0.45 * ppmm)))
        x0, y0 = np.min(q, 0) - 6 * w * ppmm - 4, 0
        x1 = np.max(q, 0) + 6 * w * ppmm + 4
        caja = (max(0, int(x0[0])), max(0, int(x0[1])), min(lado, int(x1[0]) + 1), min(alto, int(x1[1]) + 1))
        if caja[2] <= caja[0] or caja[3] <= caja[1]:
            continue
        rec = im.crop(caja)
        angosto = np.asarray(rec.filter(ImageFilter.GaussianBlur(0.30 * w * ppmm)), np.float32) / 255
        valle = np.asarray(rec.filter(ImageFilter.GaussianBlur(1.5 * w * ppmm)), np.float32) / 255
        canto = np.asarray(rec.filter(ImageFilter.GaussianBlur(2.6 * w * ppmm)), np.float32) / 255
        surco[caja[1]:caja[3], caja[0]:caja[2]] -= hondo * (1.5 * angosto + 1.6 * valle - 1.5 * canto)
    barba = np.zeros_like(surco)
    if f.get("genero") == "hombre" and float(f.get("barba", 0.3)) > 0:
        p = R.cargar()["V"][R.cargar()["p68"]][:, :2].astype(float)
        for s in (-1, 1):
            i = (lambda a, b: p[b if s > 0 else a])                                                                   # noqa: E731
            borde = [i(0, 16) * (1.02, 1) + (0, -0.05), i(0, 16) + (-s * 0.13, -0.28), i(31, 35) + (s * 0.30, -0.26), i(48, 54) + (s * 0.13, 0.05), i(31, 35) + (s * 0.05, -0.05), (0, p[33, 1] - 0.05),
                     (0, -1.0), (s * 0.9, -1.0), i(3, 13) * (1.1, 1)]
            barba = np.maximum(barba, mascara(np.array(borde), 2.4))
        barba *= 1 - np.clip(labio * 1.4 + mascara(fuera + np.sign(fuera - fuera.mean(0)) * 0.03, 0.6), 0, 1)
        calva = _gauss(np.stack(np.meshgrid(xs, ys), -1), (0, p[57, 1] - 0.055), (0.16, 0.035))
        barba *= 1 - 0.5 * calva
    return {"labio": labio, "ribete": ribete, "raya": raya, "surco": surco, "barba": barba, "boca": mascara(dentro, 0.35), "ppmm": ppmm}


def _llevar(b: dict, dibujo: np.ndarray, xy: np.ndarray) -> np.ndarray:
    """Del lienzo frontal a la textura."""
    lado = b["lado"]
    k = dibujo.shape[1] / (_X1 - _X0)
    col, fila = (xy[:, 0] - _X0) * k - 0.5, (_Y1 - xy[:, 1]) * k - 0.5
    out = np.zeros(lado * lado, np.float32)
    out[b["pix"]] = ndi.map_coordinates(dibujo, [fila, col], order=1, mode="constant")
    return out.reshape(lado, lado)


# ------------------------------------------------------------------ zonas
def _zonas_de_la_cabeza(f: dict) -> dict:
    """Por vértice de la cabeza de referencia: sangre, melanina, grasitud, poros y azulado."""
    V = referencia()
    p = V[R.cargar()["p68"]]
    cans = float(np.clip(0.35 * float(f.get("humedad", 0.0)) + float(f.get("cansancio", 0.15)), 0, 1))
    s, m, g, o, z = (np.zeros(len(V), np.float32) for _ in range(5))
    frente = V[:, 2] > 0.1
    s += 0.34 * _gauss(V, p[30], (0.15, 0.13, 0.25)) + 0.14 * _gauss(V, p[33], (0.25, 0.10, 0.25))
    m -= 0.07 * _gauss(V, (0, p[28, 1], 1.1), (0.10, 0.35, 0.4))
    s += 0.07 * _gauss(V, (0, p[27, 1] + 0.45, 0.9), (0.7, 0.3, 0.9)) * 0 + 0.13 * _gauss(V, p[8] + (0, 0.07, 0), (0.18, 0.12, 0.3))
    m += 0.04 * _gauss(V, (0, p[27, 1] + 0.55, 0.9), (0.9, 0.35, 0.9))
    for k in (-1, 1):
        ala, ext, inn, boca = p[35 if k > 0 else 31], p[45 if k > 0 else 36], p[42 if k > 0 else 39], p[54 if k > 0 else 48]
        sup, inf = (p[43] + p[44]) / 2 if k > 0 else (p[37] + p[38]) / 2, (p[46] + p[47]) / 2 if k > 0 else (p[40] + p[41]) / 2
        s += 0.24 * _gauss(V, ala + (k * 0.03, 0.0, 0), (0.075, 0.08, 0.15))
        s += 0.27 * _gauss(V, (ext[0] * 1.02, ala[1] + 0.02, 0.8), (0.27, 0.20, 0.5))                                   # mejilla
        s += 0.10 * _gauss(V, (ext[0] * 1.35, ala[1] - 0.18, 0.5), (0.25, 0.25, 0.5))
        s += (0.24 + 0.20 * cans) * _gauss(V, sup + (0, 0.035, 0), (0.17, 0.055, 0.2)) + (0.13 + 0.26 * cans) * _gauss(V, inf + (0, -0.055, 0), (0.17, 0.055, 0.2))
        m += (0.10 + 0.10 * cans) * _gauss(V, sup + (0, 0.05, 0), (0.18, 0.06, 0.2)) + (0.05 + 0.24 * cans) * _gauss(V, inf + (-k * 0.04, -0.075, 0), (0.17, 0.060, 0.2))
        m += (0.10 + 0.12 * cans) * _gauss(V, inn + (-k * 0.045, 0.02, 0), (0.06, 0.10, 0.2))
        s += 0.55 * _gauss(V, inn + (-k * 0.005, 0, 0), (0.030, 0.030, 0.08)) + 0.25 * _gauss(V, ext, (0.035, 0.03, 0.08))
        s += 0.10 * _gauss(V, boca + (k * 0.03, 0, 0), (0.06, 0.06, 0.1))
        z += 0.35 * _gauss(V, inf + (0, -0.06, 0), (0.16, 0.05, 0.2)) * (0.4 + cans) + 0.16 * _gauss(V, (k * 0.78, p[27, 1] + 0.30, 0.45), (0.16, 0.20, 0.3))
    oreja = np.clip((np.abs(V[:, 0]) - 0.80) / 0.10, 0, 1) * (np.abs(V[:, 1] - 0.12) < 0.5) * (V[:, 2] < 0.35)
    s += 0.34 * oreja
    g += 0.9 * _gauss(V, (0, p[27, 1] + 0.42, 1.0), (0.42, 0.30, 0.6)) + _gauss(V, p[29], (0.09, 0.30, 0.3)) + 0.8 * _gauss(V, p[8] + (0, 0.08, 0), (0.18, 0.11, 0.3))
    for k in (-1, 1):
        g += 0.45 * _gauss(V, (k * 0.5, p[30, 1] + 0.12, 0.9), (0.20, 0.14, 0.4)) + 0.5 * _gauss(V, p[35 if k > 0 else 31], (0.08, 0.10, 0.2))
        o += 0.9 * _gauss(V, (k * 0.36, p[30, 1] + 0.02, 1.0), (0.22, 0.20, 0.4))
    o += 1.0 * _gauss(V, p[30], (0.18, 0.18, 0.3)) + 0.5 * _gauss(V, (0, p[27, 1] + 0.35, 1.0), (0.4, 0.2, 0.5)) + 0.5 * _gauss(V, p[8] + (0, 0.1, 0), (0.25, 0.12, 0.3))
    cuello = np.clip((-0.70 - V[:, 1]) / 0.25, 0, 1)
    s += 0.05 * cuello
    return {"sangre": s, "melanina": m, "grasa": np.clip(g, 0, 1), "poros": np.clip(0.25 + o, 0, 1) * np.where(frente, 1, 0.4), "azul": z, "cuello": cuello}


def _zonas_del_cuerpo(f: dict) -> dict:
    a = A.cargar()
    V, h, t = a["V"].astype(np.float32), a["head"], a["tail"]
    ix = a["index"]
    s, m, uña = (np.zeros(len(V), np.float32) for _ in range(3))
    N = _normales_de_la_anatomia()
    for l in "LR":
        for d in range(1, 6):
            for k in (1, 2, 3):
                n = f"finger{d}-{k}.{l}"
                if n not in ix:
                    continue
                j = h[ix[n]]
                s += (0.32 if k < 3 else 0.22) * _gauss(V, j, (0.07, 0.07, 0.07))
                if k == 3 or (d == 1 and k == 2 and f"finger1-3.{l}" not in ix):
                    punta, largo = t[ix[n]], float(np.linalg.norm(t[ix[n]] - h[ix[n]]))
                    eje = (punta - h[ix[n]]) / largo
                    q = (V - h[ix[n]]) @ eje / largo
                    cerca = np.linalg.norm(np.cross(V - h[ix[n]], eje), axis=1) < 0.11
                    dorso = N @ _dorso(a, l, d)
                    uña = np.maximum(uña, (np.clip((q - 0.46) / 0.10, 0, 1) * np.clip((1.06 - q) / 0.08, 0, 1) * np.clip((dorso - 0.55) / 0.25, 0, 1) * cerca).astype(np.float32))
                    s += 0.24 * _gauss(V, punta, (0.10, 0.10, 0.10))
        palma = N @ -_dorso(a, l, 3)
        mano = np.linalg.norm(V - h[ix[f"wrist.{l}"]], axis=1) < 2.0
        s += 0.16 * np.clip(palma, 0, 1) * mano
        m -= 0.16 * np.clip(palma, 0, 1) * mano
        codo = h[ix[f"lowerarm01.{l}"]]
        s += 0.20 * _gauss(V, codo + (0, 0, -0.35), (0.35, 0.35, 0.3))
        rod = h[ix[f"lowerleg01.{l}"]]
        s += 0.14 * _gauss(V, rod + (0, 0, 0.5), (0.45, 0.45, 0.4))
    s += 0.05 * _gauss(V, (0, h[ix["neck01"]][1], 0.5), (0.9, 0.9, 0.9))
    return {"sangre": s, "melanina": m, "grasa": np.zeros_like(s) + 0.15, "poros": np.zeros_like(s) + 0.3, "azul": np.zeros_like(s), "uña": uña}


@lru_cache(maxsize=1)
def _normales_de_la_anatomia() -> np.ndarray:
    a = A.cargar()
    from ..academia.tresde.raster import normales_de_vertice
    F = a["f_body"]
    return normales_de_vertice(a["V"].astype(float), np.concatenate([F[:, :3], F[:, [0, 2, 3]]])).astype(np.float32)


def _dorso(a: dict, lado: str, dedo: int) -> np.ndarray:
    """Hacia dónde mira el dorso de un dedo en la pose de reposo."""
    ix, h = a["index"], a["head"]
    eje = h[ix[f"finger{dedo}-2.{lado}"]] - h[ix[f"finger{dedo}-1.{lado}"]]
    otro = h[ix[f"finger{min(5, dedo + 1)}-1.{lado}"]] - h[ix[f"finger{max(2, dedo - 1)}-1.{lado}"]]
    n = np.cross(eje, otro)
    if dedo == 1:
        n = np.cross(eje, h[ix[f"finger2-1.{lado}"]] - h[ix[f"finger1-1.{lado}"]])
        n = np.cross(n, eje) * -1
    n = n / (np.linalg.norm(n) + 1e-9)
    return (n if n[1] > 0 or dedo == 1 else -n).astype(np.float32)


# ------------------------------------------------------------------ los mapas
def mapas(f: dict, zona: str, lado: int = 2048, gesto: dict | None = None) -> dict:
    """-> {"color": uint8 sRGB, "orm": uint8 [aspereza, mojado, cavidad], "alto": milímetros (float32), "px_mm"} de una zona."""
    b = _baldosa(zona, lado)
    ppd, ppmm = b["px_dm"], b["px_dm"] / 100
    r = np.random.default_rng(int(f.get("semilla", 7)) * 1009 + ZONAS.index(zona) * 77)
    edad = float(f["edad"])
    v = float(np.clip((edad - 25) / 50, 0, 1))
    es_cara = zona != "cuerpo"
    z = _zonas_de_la_cabeza(f) if es_cara else _zonas_del_cuerpo(f)
    nb = K.union()["nb"] if es_cara else 0
    lleva = (lambda n: a_textura(b, _con_cuerpo(z[n]) if es_cara else z[n]))                # noqa: E731
    sangre, melan, grasa, poro, azul = (lleva(n) for n in ("sangre", "melanina", "grasa", "poros", "azul"))
    nitido = float(np.clip((ppmm - 1.0) / 3.0, 0, 1))                       # si el mapa no alcanza para dibujar un poro, no se lo dibuja como mancha
    rub = float(f.get("rubor", 1.0))
    sangre *= rub
    # manchado natural: tres escalas de sangre y una de melanina
    sangre += 0.075 * ruido(r, lado, 0.16 * ppd) + 0.060 * ruido(r, lado, 0.055 * ppd) + 0.045 * ruido(r, lado, 0.018 * ppd)
    melan += 0.040 * ruido(r, lado, 0.30 * ppd) + 0.022 * ruido(r, lado, 0.030 * ppd) * (0.4 + 0.6 * nitido) + 0.022 * nitido * ruido(r, lado, 0.007 * ppd)
    xy = None
    if es_cara:
        xyz = a_textura(b, _con_cuerpo(referencia())).reshape(-1, 3)[b["pix"]]
        xy = xyz[:, :2]
        fr = _frontal(f, gesto or {}, max(1024, min(lado, 3072)))
        delante = a_textura(b, _con_cuerpo(np.clip((referencia()[:, 2] + 0.15) / 0.3, 0, 1)))
        labio, ribete, surco, raya, barba, boca = (_llevar(b, fr[k], xy) * delante for k in ("labio", "ribete", "surco", "raya", "barba", "boca"))
    # pecas y lunares: cada uno con su forma
    pecas = float(f.get("pecas", 0.0))
    capa = np.zeros((lado, lado), np.float32)

    def mancha(cx, cy, radio, fuerza, canto=1.0):
        t = int(radio * 2.6) + 2
        x0, y0 = int(cx) - t, int(cy) - t
        if x0 < 0 or y0 < 0 or x0 + 2 * t >= lado or y0 + 2 * t >= lado:
            return
        yy, xx = np.mgrid[0:2 * t, 0:2 * t].astype(np.float32)
        an, el = r.uniform(0, np.pi), r.uniform(0.65, 1.0)
        dx, dy = xx - t + x0 - int(cx), yy - t + y0 - int(cy)
        a_, b_ = dx * np.cos(an) + dy * np.sin(an), (-dx * np.sin(an) + dy * np.cos(an)) / el
        th = np.arctan2(b_, a_)
        rr = np.hypot(a_, b_) / (radio * (1 + 0.16 * np.sin(2 * th + an * 3) + 0.10 * np.sin(3 * th + an * 7)))
        capa[y0:y0 + 2 * t, x0:x0 + 2 * t] = np.maximum(capa[y0:y0 + 2 * t, x0:x0 + 2 * t], fuerza * np.clip((1.25 - rr) / (0.5 * canto), 0, 1))

    if pecas:
        if es_cara:
            V = referencia()
            p = V[R.cargar()["p68"]]
            w = 1.0 * _gauss(V, p[29], (0.16, 0.20, 0.3)) + sum(_gauss(V, (k * 0.40, p[30, 1] + 0.14, 0.9), (0.30, 0.17, 0.5)) for k in (-1, 1)) + 0.16 * _gauss(V, (0, p[27, 1] + 0.45, 0.9), (0.6, 0.25, 0.7)) + 0.02
            w = np.concatenate([np.zeros(nb), w])
            cuantas = int(1500 * pecas)
        else:
            V = A.cargar()["V"]
            w = np.clip((V[:, 1] - 2.5) / 2.0, 0.05, 1) * 1.0
            cuantas = int(1500 * pecas)
        peso = w[b["tri"][:, 0]].astype(np.float64)
        donde = r.choice(len(peso), cuantas, p=peso / peso.sum())
        for q in b["pix"][donde]:
            mancha(q % lado, q // lado, (0.18 + r.gamma(2.4, 0.19)) * ppmm + 0.5, r.uniform(0.16, 0.80) * (0.55 + 0.7 * pecas), 1.6)
    for q in b["pix"][r.integers(0, len(b["pix"]), (int(f.get("lunares", 3)) if es_cara else 10))]:
        mancha(q % lado, q // lado, r.uniform(0.35, 0.95) * ppmm, r.uniform(0.9, 1.6), 0.9)
    if v > 0.35:                                                            # manchas de la edad
        for q in b["pix"][r.integers(0, len(b["pix"]), int(60 * (v - 0.35)))]:
            mancha(q % lado, q // lado, r.uniform(1.0, 3.5) * ppmm, r.uniform(0.12, 0.35), 2.0)
    melan += capa
    # relieve: poros, microrrelieve en celdas, ondulación y líneas
    f1, orilla = celdas(r, lado, 0.95 * ppmm + 1.2)
    g1, mic = celdas(r, lado, 0.42 * ppmm + 1.0)
    hoyo = np.clip(1 - f1 / 0.34, 0, 1) ** 1.5 * np.clip(0.55 + 0.7 * ruido(r, lado, 0.03 * ppd), 0.1, 1.3)
    alto = -0.050 * hoyo * (0.35 + 0.9 * poro) - 0.010 * np.clip(1 - mic / 0.16, 0, 1) - 0.009 * np.clip(1 - orilla / 0.14, 0, 1) * (1 + 1.3 * v)
    hoyo, alto = hoyo * nitido, alto * nitido
    alto += 0.030 * ruido(r, lado, 0.022 * ppd) + 0.055 * ruido(r, lado, 0.060 * ppd) * (1 + 0.8 * v) + 0.006 * ruido(r, lado, 2.2)
    sangre += 0.09 * hoyo * poro
    melan += 0.06 * hoyo * (0.3 + poro)
    base = lineal(rgb(f["piel"]))
    aspero = 0.50 - 0.12 * grasa + 0.045 * ruido(r, lado, 0.05 * ppd) + 0.05 * hoyo + 0.03 * v
    if es_cara:
        fuera_de_labio = 1 - np.clip(labio, 0, 1)
        alto = alto * (0.25 + 0.75 * fuera_de_labio) + surco * (1 - 0.8 * labio) + raya
        sangre = sangre * (0.3 + 0.7 * fuera_de_labio) + labio * (float(f.get("labio_color", 1.0)) * (1.15 - 0.25 * v) + 1.6 * np.clip(-raya, 0, 0.1)) + 0.55 * boca
        melan = melan * (0.35 + 0.65 * fuera_de_labio) + labio * (0.13 + 0.35 * boca + 0.9 * np.clip(-raya - 0.02, 0, 0.1)) - 0.035 * ribete * (1 - v)
        sangre += 0.40 * np.clip(-surco, 0, 0.5)
        aspero = aspero * fuera_de_labio + labio * (0.36 + 0.03 * ruido(r, lado, 0.02 * ppd))
    col = base[None, None] * np.exp(-(np.clip(sangre, -0.3, 3)[..., None] * SANGRE + np.clip(melan, -0.3, 3)[..., None] * MELANINA))
    if azul.any():
        col *= 1 - np.clip(azul, 0, 1)[..., None] * np.array([0.22, 0.14, 0.03], np.float32)
    if es_cara and barba.any():
        k = float(f.get("barba", 0.3))
        d1, _ = celdas(r, lado, 0.55 * ppmm + 1.0)
        folic = np.clip(1 - d1 / 0.26, 0, 1)
        corre = np.clip(barba * (0.8 + 0.35 * ruido(r, lado, 0.06 * ppd)), 0, 1)
        sombra = np.array([0.33, 0.26, 0.18], np.float32) * min(1.0, 0.35 + k)
        col *= 1 - corre[..., None] * sombra
        pelo = lineal(rgb(f.get("barba_color") or f.get("cejas_color") or f["pelo"]["raiz"])) if f.get("pelo") else np.array([0.03, 0.02, 0.015], np.float32)
        col += (pelo - col) * (folic * corre * min(0.85, 0.35 + k))[..., None]
        alto += 0.018 * folic * corre
        aspero += 0.05 * corre
    if not es_cara:
        u = lleva("uña")
        luna = base * np.array([1.02, 0.86, 0.80], np.float32) * 0.9 + 0.06
        col += (luna - col) * u[..., None] * 0.9
        aspero += (0.26 - aspero) * u
        alto = alto * (1 - 0.9 * u)
    if es_cara and f.get("pelo"):                                          # debajo del pelo el cuero se ve oscuro de raíces
        from .pelo import _densidad_de
        cuero = lleva_campo(b, _densidad_de(f))
        cuero = np.clip(cuero * 1.25 + 0.25 * ruido(r, lado, 0.03 * ppd) * (cuero > 0.02), 0, 1)
        raiz = lineal(rgb(f["pelo"]["raiz"])) * 0.9 + base * 0.12
        d2, _ = celdas(r, lado, 0.5 * ppmm + 1.0)
        col += (raiz - col) * (cuero * np.clip(0.72 + 0.28 * np.clip(1 - d2 / 0.3, 0, 1), 0, 1))[..., None]
        aspero += 0.14 * cuero
    mojado = np.zeros_like(aspero)
    hum = float(f.get("humedad", 0.0))
    if hum:                                                                # sudor: película en la zona grasa y gotas sueltas
        parche = np.clip(-0.10 + grasa * 0.95 + 0.45 * ruido(r, lado, 0.05 * ppd), 0, 1) * hum
        aspero -= 0.10 * parche
        mojado = 0.30 * parche
        gota = np.zeros_like(aspero)
        for tam, cuanto in ((3.4, 0.17), (1.7, 0.20)):                     # gotas grandes y chicas, desparejas, solo donde la piel transpira
            gd, _ = celdas(r, lado, tam * ppmm)
            radio = 0.17 * np.clip(0.65 + 0.55 * ruido(r, lado, 2.2 * tam * ppmm), 0.3, 1.2)
            hay = ruido(r, lado, 1.9 * tam * ppmm) > 0.55 - 0.30 * hum
            gota = np.maximum(gota, np.sqrt(np.clip(1 - (gd / radio) ** 2, 0, 1)) * hay * np.clip(grasa * 1.2 - 0.15, 0, 1) * cuanto / 0.2)
        alto += 0.15 * gota * hum
        mojado = np.maximum(mojado, (gota > 0.02) * 0.95)
    sucio = float(f.get("suciedad", 0.0))
    if sucio:                                                              # tierra y roce: se junta donde la piel es áspera y en los pliegues
        q = 0.55 * ruido(r, lado, 0.28 * ppd) + 0.35 * ruido(r, lado, 0.07 * ppd) + 0.25 * ruido(r, lado, 0.02 * ppd)
        k = np.clip((q - 0.22 + 0.30 * sucio) / 0.35, 0, 1) * np.clip(1 - 0.5 * grasa, 0, 1) * 0.75 * sucio
        k = np.clip(k + 0.5 * sucio * np.clip(-alto / 0.08, 0, 1) * k ** 0.5, 0, 0.9)
        if es_cara:
            k *= 1 - 0.7 * labio
        tierra = lineal(np.array([0.33, 0.25, 0.18], np.float32))
        col += (col * 0.45 + tierra * 0.35 - col) * k[..., None]
        aspero += 0.22 * k
        mojado *= 1 - 0.7 * k
    cavidad = np.clip(1 + alto / 0.22, 0.45, 1)
    color = (a_srgb(np.clip(col, 0.002, 1)) * 255 + 0.5).astype(np.uint8)
    orm = (np.stack([np.clip(aspero, 0.12, 0.9), np.clip(mojado, 0, 1), cavidad], -1) * 255 + 0.5).astype(np.uint8)
    return {"color": _estirar(b, color), "orm": _estirar(b, orm), "alto": _estirar(b, alto.astype(np.float32)), "px_mm": ppmm}


def normales(alto: np.ndarray, px_mm: float, fuerza: float = 1.0) -> np.ndarray:
    """De la altura (mm) al mapa de normales (uint8, +Y arriba) que usan los motores de juego."""
    gy, gx = np.gradient(alto * px_mm * fuerza)
    n = np.stack([-gx, gy, np.ones_like(gx)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return ((n * 0.5 + 0.5) * 255 + 0.5).astype(np.uint8)


def medio(f: dict, zona: str = "cara") -> np.ndarray:
    """El color medio de la piel ya pintada (sRGB 0..1): para dibujar en 2D y para comparar."""
    return mapas(f, zona, 256)["color"].reshape(-1, 3).mean(0) / 255


__all__ = ["ZONAS", "a_srgb", "a_textura", "celdas", "labios", "lineal", "mapas", "medio", "normales", "referencia", "ruido"]
