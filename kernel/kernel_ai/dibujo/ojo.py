"""Los ojos: esclerótica con venas, iris con fibras hundido detrás de una córnea que refracta, pupila que se abre o se cierra, lagrimal y párpados que siguen la mirada.

Nada brilla solo: el reflejo que da vida es el de las luces de la escena sobre la córnea mojada. Medidas reales (iris de 11,7 mm para 30 mm de abertura) llevadas a la cara."""
from __future__ import annotations

from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from ..pro3d import rostro as R
from .cuerpo import Cuerpo

IRIS_SOBRE_ABERTURA = 0.213                               # radio del iris / largo de la abertura del ojo


def rgb(c) -> np.ndarray:
    return np.array([int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)], float)


def radio_del_iris(c: Cuerpo, lado: str) -> float:
    largo = np.linalg.norm(c.V0[c.cara["ojo_ext_" + lado]] - c.V0[c.cara["ojo_int_" + lado]])
    return float(np.clip(IRIS_SOBRE_ABERTURA * largo, 0.044, 0.064))


def marco(mira: np.ndarray, arriba: np.ndarray | None = None) -> tuple:
    """(derecha, arriba, adelante) del ojo que mira hacia `mira`."""
    m = mira / np.linalg.norm(mira)
    u = np.cross(np.array([0.0, 1.0, 0.0]) if arriba is None else arriba, m)
    u /= np.linalg.norm(u)
    return u, np.cross(m, u), m


def _ruido(r, forma, escala, periodico=(False, False)) -> np.ndarray:
    """Ruido suave en [-1, 1] de tamaño `escala` píxeles (fila, columna)."""
    h, w = forma
    fy, fx = np.fft.fftfreq(h)[:, None], np.fft.rfftfreq(w)[None, :]
    filtro = np.exp(-((fx * escala[1] * 2.2) ** 2 + (fy * escala[0] * 2.2) ** 2))
    n = np.fft.irfft2(np.fft.rfft2(r.standard_normal((h, w))) * filtro, s=(h, w))
    return ((n - n.mean()) / (n.std() * 2.6 + 1e-9)).clip(-1, 1).astype(np.float32)


@lru_cache(maxsize=8)
def iris(color: str, semilla: int = 7, pupila: float = 0.36, lado: int = 1024, dos_tonos: float = 0.45) -> tuple:
    """El iris desplegado: columnas = vuelta, filas = de la pupila (arriba) al limbo (abajo). -> (sRGB (lado/4, lado, 3), altura)."""
    h, w = lado // 4, lado
    r = np.random.default_rng(semilla * 13 + 41)
    s = np.linspace(0, 1, h, dtype=np.float32)[:, None]                    # 0 = borde de la pupila, 1 = limbo
    base = rgb(color).astype(np.float32)
    claro = float(base.max())
    # fibras: hilos radiales que ondulan, se juntan y se separan
    fib = np.zeros((h, w), np.float32)
    for esc, k in ((1.6, 0.40), (3.2, 0.35), (7.0, 0.25)):
        fib += k * _ruido(r, (h, w), (h * 0.55, esc * w / 1024))
    corre = (_ruido(r, (h, w), (h * 0.5, 26 * w / 1024)) * 5 * w / 1024).astype(int)
    fib = fib[np.arange(h)[:, None], (np.arange(w)[None, :] + corre) % w]
    fib = np.clip(fib * 1.5, -1, 1)
    hilos = np.clip(fib, 0, 1) ** 1.3
    # collarete: el anillo dentado a un tercio del camino; adentro, más cálido y apretado
    col = 0.30 + 0.045 * _ruido(r, (1, w), (1, 14 * w / 1024))[0] + 0.02 * _ruido(r, (1, w), (1, 4 * w / 1024))[0]
    dentro = 1 / (1 + np.exp((s - col[None, :]) / 0.018))
    anillo = np.exp(-((s - col[None, :]) / 0.030) ** 2)
    # criptas: huecos ovalados entre las fibras; surcos: arcos concéntricos cerca del limbo
    cripta = np.zeros((h, w), np.float32)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    for _ in range(int(r.integers(16, 30))):
        cy, cx = r.uniform(0.30, 0.66) * h, r.uniform(0, w)
        ry, rx = r.uniform(0.045, 0.11) * h, r.uniform(0.006, 0.017) * w
        dx = (xx - cx + w / 2) % w - w / 2
        cripta = np.maximum(cripta, np.exp(-(((yy - cy) / ry) ** 2 + (dx / rx) ** 2) ** 1.5) * r.uniform(0.4, 1.0))
    surco = sum(np.exp(-((s - p - 0.012 * _ruido(r, (1, w), (1, 60 * w / 1024))) / 0.008) ** 2) for p in (0.66, 0.76, 0.85)) * 0.35
    altura = 0.55 * hilos + 0.55 * anillo - 0.9 * cripta - 0.35 * surco + 0.2 * (1 - s)
    # color: pigmento base + calidez junto a la pupila + manchas sueltas
    tono = base[None, None] * (0.62 + 0.75 * hilos)[..., None]
    calido = np.array([0.56, 0.36, 0.13], np.float32) * (0.55 + 0.6 * claro)
    tono += (calido - tono) * np.clip(dentro * dos_tonos + anillo * 0.35 * dos_tonos, 0, 1)[..., None] * (0.7 + 0.3 * hilos)[..., None]
    tono += (np.clip(base * 1.55 + 0.08, 0, 1) - tono) * (np.clip(anillo * 0.5 + np.clip(hilos - 0.35, 0, 1) * np.exp(-((s - 0.55) / 0.26) ** 2), 0, 1) * 0.55)[..., None]
    for _ in range(int(r.integers(1, 6))):                                  # pecas del iris
        cy, cx = r.uniform(0.35, 0.9) * h, r.uniform(0, w)
        dx = (xx - cx + w / 2) % w - w / 2
        q = np.exp(-(((yy - cy) / (r.uniform(0.02, 0.05) * h)) ** 2 + (dx / (r.uniform(0.004, 0.012) * w)) ** 2))
        tono += (calido * 0.55 - tono) * (q * r.uniform(0.3, 0.75))[..., None]
    tono *= (1 - 0.55 * cripta)[..., None] * (1 - 0.35 * surco)[..., None]
    limbo = np.clip((s + 0.02 * _ruido(r, (1, w), (1, 20 * w / 1024)) - 0.80) / 0.20, 0, 1) ** 1.25
    tono *= (1 - 0.80 * limbo)[..., None]
    gola = np.clip(1 - s / 0.045, 0, 1)                                     # el ribete oscuro de la pupila
    tono *= (1 - 0.75 * gola)[..., None]
    return np.clip(tono, 0.004, 1).astype(np.float32), altura.astype(np.float32)


@lru_cache(maxsize=8)
def esclera(semilla: int = 7, cansancio: float = 0.2, lado: int = 1024, edad: float = 30) -> np.ndarray:
    """El blanco del ojo desplegado (columnas = vuelta, filas = del limbo hacia atrás): nunca es blanco, lleva venas finas que nacen en las puntas. -> sRGB."""
    h, w = lado // 2, lado
    r = np.random.default_rng(semilla * 17 + 5)
    s = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    t = np.linspace(0, 2 * np.pi, w, endpoint=False, dtype=np.float32)[None, :]
    punta = np.clip(np.abs(np.cos(t)) ** 1.5, 0, 1)                        # 0 y π = hacia las comisuras
    vejez = float(np.clip((edad - 40) / 45, 0, 1))
    col = np.array([0.815, 0.780, 0.755], np.float32) - vejez * np.array([0.02, 0.05, 0.12], np.float32)
    a = np.ones((h, w, 1), np.float32) * col
    rosa = np.array([0.80, 0.55, 0.52], np.float32)
    k = np.clip((s - 0.10) / 0.75, 0, 1) * (0.14 + 0.5 * punta) * (0.5 + 0.8 * cansancio) * (1 + 0.3 * _ruido(r, (h, w), (40, 60)))
    a = a + (rosa - a) * np.clip(k, 0, 0.85)[..., None]
    a = a + (np.array([0.60, 0.64, 0.70], np.float32) - a) * (np.clip(1 - s / 0.075, 0, 1) ** 1.1 * 0.55)[..., None]      # azulado junto al limbo
    capa = Image.new("L", (w * 2, h * 2), 0)
    d = ImageDraw.Draw(capa)
    for _ in range(int(46 + 90 * cansancio)):
        x = (r.choice([0.0, 0.5]) + r.normal(0, 0.075)) * w * 2
        y = h * 2 * r.uniform(0.55, 1.0)
        fuerza, ancho = r.uniform(0.35, 1.0), r.choice([1, 1, 1, 2, 3], p=[.35, .25, .2, .15, .05])
        dx, dy = r.normal(0, 1.2), -r.uniform(3, 7)
        for paso in range(int(r.integers(25, 90))):
            x2, y2 = x + dx, y + dy
            if y2 < h * 2 * 0.05:
                break
            v = int(255 * fuerza * np.clip((y2 / (h * 2) - 0.03) / 0.5, 0.05, 1))
            d.line([(x, y), (x2, y2)], fill=v, width=int(ancho))
            x, y = x2, y2
            dx = float(np.clip(dx + r.normal(0, 1.5), -6, 6))
            if r.random() < 0.06 and ancho > 1:
                ancho -= 1
    venas = np.asarray(capa.filter(ImageFilter.GaussianBlur(0.8)).resize((w, h), Image.BOX), np.float32)[..., None] / 255.0
    a = a + (np.array([0.72, 0.30, 0.27], np.float32) - a) * venas * (0.34 + 0.45 * cansancio)
    return np.clip(a, 0, 1)


def _revolver(centro, ejes, angulos, radios, n) -> tuple:
    """Superficie de revolución alrededor de la mirada. -> (V, F4, (vuelta, a lo largo) por vértice)."""
    u, v, m = ejes
    t = np.linspace(0, 2 * np.pi, n + 1)
    aa, tt = np.meshgrid(angulos, t, indexing="ij")
    rr = np.broadcast_to(np.asarray(radios, float)[:, None], aa.shape)
    V = centro + rr[..., None] * (np.sin(aa)[..., None] * (np.cos(tt)[..., None] * u + np.sin(tt)[..., None] * v) + np.cos(aa)[..., None] * m)
    k = n + 1
    j, i = np.mgrid[0:len(angulos) - 1, 0:n]
    a = (j * k + i).ravel()
    F = np.stack([a, a + k, a + k + 1, a + 1], 1)
    uv = np.stack([np.tile(np.linspace(0, 1, k), (len(angulos), 1)), np.tile(np.linspace(0, 1, len(angulos))[:, None], (1, k))], -1)
    return V.reshape(-1, 3), F, uv.reshape(-1, 2)


def globo(c: Cuerpo, lado: str, f: dict, *, vueltas: int = 96, fino: bool = True) -> dict:
    """Las capas de un ojo -> {"esclera": (V, F4, uv), "iris": …, "pupila": …, "cornea": …, "radio_iris", "ejes"}. uv: u = vuelta, v = a lo largo."""
    g = c.globos[lado]
    R_, ri = g["radio"], radio_del_iris(c, lado)
    arriba = (c.R if c.R is not None else np.eye(3)) @ np.array([0.0, 1.0, 0.0])
    ejes = marco(g["mira"], arriba)
    limbo = float(np.arcsin(ri / R_))
    esc = _revolver(g["centro"], ejes, np.r_[np.linspace(limbo * 0.985, limbo * 1.35, 8), np.linspace(limbo * 1.45, 2.15, 30 if fino else 14)], np.full(38 if fino else 22, R_), vueltas)
    V, F, uv = esc
    uv = uv.copy()
    ang = np.repeat(np.r_[np.linspace(limbo * 0.985, limbo * 1.35, 8), np.linspace(limbo * 1.45, 2.15, 30 if fino else 14)], vueltas + 1)
    uv[:, 1] = np.clip((ang - limbo) / (1.75 - limbo), 0, 1)
    # iris: un plato apenas cóncavo, 0,5 mm por detrás del borde de la córnea; la pupila es un agujero con fondo negro
    pup = float(f.get("pupila", 0.36))
    u, v, m = ejes
    anillos = 28 if fino else 10
    s = np.linspace(0, 1, anillos)
    rad = ri * (pup + (1.02 - pup) * s)
    fondo = R_ * np.cos(limbo) - 0.004 * g["escala"] - 0.010 * np.sin(np.pi * (1 - s) * 0.5) * 0 + 0.006 * (1 - s)
    t = np.linspace(0, 2 * np.pi, vueltas + 1)
    Vi = (g["centro"] + (rad[:, None] * np.cos(t))[..., None] * u + (rad[:, None] * np.sin(t))[..., None] * v + np.broadcast_to(fondo[:, None], (anillos, vueltas + 1))[..., None] * m).reshape(-1, 3)
    j, i = np.mgrid[0:anillos - 1, 0:vueltas]
    a = (j * (vueltas + 1) + i).ravel()
    Fi = np.stack([a, a + vueltas + 1, a + vueltas + 2, a + 1], 1)
    uvi = np.stack(np.meshgrid(np.linspace(0, 1, vueltas + 1), s), -1).reshape(-1, 2)
    n = 48
    tt = np.linspace(0, 2 * np.pi, n, endpoint=False)
    Vp = g["centro"] + np.concatenate([(ri * pup * 1.15) * (np.cos(tt)[:, None] * u + np.sin(tt)[:, None] * v), np.zeros((1, 3))]) + (fondo[0] - 0.012) * m
    Fp = np.stack([np.arange(n), (np.arange(n) + 1) % n, np.full(n, n), np.full(n, -1)], 1)
    # córnea: casquete de 7,8 mm de radio real sobre un limbo de 5,9, fundido con el globo
    rc = ri * 7.8 / 5.85
    sagita = rc - np.sqrt(max(rc ** 2 - ri ** 2, 1e-9))
    alto = R_ * np.cos(limbo) + sagita
    centro_c = alto - rc
    th = np.r_[np.linspace(0.0005, limbo * 0.9, 22 if fino else 9), np.linspace(limbo * 0.95, limbo * 1.32, 12 if fino else 5)]
    d = centro_c * np.cos(th) + np.sqrt(np.maximum(rc ** 2 - (centro_c * np.sin(th)) ** 2, 0))
    esfera = np.full(len(th), R_ + 0.0012)
    k = np.clip((th / limbo - 0.80) / 0.42, 0, 1)
    k = k * k * (3 - 2 * k)
    perfil = np.maximum(d, 0) * (1 - k) + esfera * k
    cor = _revolver(g["centro"], ejes, th, perfil, vueltas)
    return {"esclera": (V, F, uv), "iris": (Vi, Fi, uvi), "pupila": (Vp, Fp, np.zeros((len(Vp), 2))), "cornea": cor, "radio_iris": ri, "ejes": ejes}


@lru_cache(maxsize=1)
def tarjetas() -> dict:
    """Las láminas de pestañas de la malla como grillas: {lado: [(arriba?, índices (filas de la raíz a la punta, columnas del lagrimal a la cola))]}."""
    d = R.cargar()
    V = d["V"]
    out = {}
    for s in "LR":
        a, b = R.PARTES["pestanas_" + s]
        uv_de = np.zeros((b - a, 2), np.float32)
        m = (d["F"][:, 0] >= a) & (d["F"][:, 0] < b)
        F, FT = d["F"][m], d["FT"][m]
        ok = F >= 0
        uv_de[F[ok] - a] = d["UV"][FT[ok]]
        ojo = R.esfera(V[R.tramo("esclera_" + s)].astype(float))[0]
        grillas = []
        for k in range(6):
            ids = np.arange(a + 114 * k, a + 114 * (k + 1))
            uv = uv_de[ids - a]
            mejor = None
            for eje in (0, 1):                                                # cuál coordenada de textura separa las 6 filas
                orden = ids[np.argsort(uv[:, eje], kind="stable")].reshape(6, 19)
                filas = np.stack([q[np.argsort(V[q, 0])] for q in orden])
                salto = np.linalg.norm(np.diff(V[filas], axis=1), axis=2).max() + np.linalg.norm(np.diff(V[filas], axis=0), axis=2).max()
                if mejor is None or salto < mejor[0]:
                    mejor = (salto, filas)
            g = mejor[1]
            if np.linalg.norm(V[g[0]] - ojo, axis=1).mean() > np.linalg.norm(V[g[-1]] - ojo, axis=1).mean():
                g = g[::-1]
            if s == "R":
                g = g[:, ::-1]
            grillas.append((bool(V[g[-1], 1].mean() > ojo[1] - 0.005), g))
        out[s] = grillas
    return out


def pestanas(c: Cuerpo, f: dict, *, arriba: int = 150, abajo: int = 82) -> list:
    """Cada pestaña nace en el borde del párpado (se mueve con él), crece hacia la cola, se curva y se junta de a poco con las vecinas. -> [(puntos, radios, color)]."""
    r = np.random.default_rng(int(f["semilla"]) + 51)
    largo_, densas = float(f.get("pestanas_largo", 1.0)), float(f.get("pestanas", 1.0))
    color = rgb(f["pestanas_color"]) if f.get("pestanas_color") else np.array([0.055, 0.040, 0.034])
    g = c.globos["L"]["escala"]
    out = []
    for s in "LR":
        for arr in (True, False):
            hojas = [q for a, q in tarjetas()[s] if a == arr]
            total = int((arriba if arr else abajo) * densas)
            grumos = np.sort(r.uniform(0, 1, max(4, total // 4)))
            for k in range(total):
                q = c.V[hojas[k % len(hojas)] + c.nb]                         # (6, 19, 3) ya deformada con el párpado
                u = (k + r.uniform(0.1, 0.9)) / total
                if arr and u < 0.05 and r.random() < 0.7:
                    continue
                ciclo = (0.80 + 0.30 * np.sin(np.pi * np.clip(u * 0.80 + 0.13, 0, 1))) if arr else (0.62 + 0.30 * np.sin(np.pi * np.clip(u * 0.85 + 0.1, 0, 1)))
                fin = float(np.clip(ciclo * r.uniform(0.72, 1.06) * largo_, 0.2, 1.25))
                cerca = grumos[np.argmin(np.abs(grumos - u))]
                v = np.linspace(0, 1, 9)
                uu = np.clip(u + (cerca - u) * 0.62 * v ** 1.5 + r.normal(0, 0.006) * v, 0, 1) * 18
                vv = np.clip(v * fin, 0, 1) * 5
                i0, j0 = np.minimum(vv.astype(int), 4), np.minimum(uu.astype(int), 17)
                fi, fj = (vv - i0)[:, None], (uu - j0)[:, None]
                p = (q[i0, j0] * (1 - fi) + q[i0 + 1, j0] * fi) * (1 - fj) + (q[i0, j0 + 1] * (1 - fi) + q[i0 + 1, j0 + 1] * fi) * fj
                if fin > 1:                                                   # más larga que la lámina: sigue la misma curva
                    p = p[:1] + (p - p[:1]) * fin
                p = p + r.normal(0, 0.0016, 3) * g * (v[:, None])
                gr = (0.00105 if arr else 0.00062) * r.uniform(0.8, 1.15) * g
                out.append((p, gr * np.clip(1.0 - v ** 2.2, 0.06, 1), np.tile(color * r.uniform(0.8, 1.3), (len(v), 1))))
    return out


def borde_mojado(c: Cuerpo) -> np.ndarray:
    """Por vértice, 0..1: el canto del párpado y el lagrimal, siempre húmedos y rosados."""
    from scipy.spatial import cKDTree
    out = np.zeros(len(c.V), np.float32)
    for s in "LR":
        a, b = R.PARTES["lagrimal_" + s]
        dist, _ = cKDTree(c.V0[a + c.nb:b + c.nb]).query(c.V0[c.nb:c.nb + R.PARTES["cara"][1]])
        out[c.nb:c.nb + R.PARTES["cara"][1]] = np.maximum(out[c.nb:c.nb + R.PARTES["cara"][1]], np.clip(1.25 - dist / 0.012, 0, 1))
    return out


__all__ = ["borde_mojado", "esclera", "globo", "iris", "marco", "pestanas", "radio_del_iris", "rgb", "tarjetas"]
