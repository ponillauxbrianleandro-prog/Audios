"""Réplica pintada (realista): de la imagen a pinceladas con ancho, color y textura, de lo grande a lo fino (silueta → partes → volumen → detalle), una capa para el personaje
(recortado por su silueta) y otra para el escenario. Acá SÍ se mira la imagen (es el entrenamiento); `verify` repite el repintado sin ella.
Cada pincelada se pinta con `paint.stamp`, la MISMA función que usa el repintador: lo que se mide en el entrenamiento es lo que sale pintado."""
from __future__ import annotations

import numpy as np
from scipy import ndimage as ndi

from . import model as M
from . import paint, seer, vector

# etapa, radio del pincel (px), error de celda (ΔE) para pintar, alfa, textura, largo máximo en radios
PASSES = (
    ("partes", 20.0, 9.0, 90, 14, 3.0),
    ("partes", 12.0, 7.0, 90, 12, 3.0),
    ("volumen", 7.0, 5.0, 95, 10, 3.5),
    ("volumen", 4.5, 3.5, 100, 6, 4.0),
    ("detalle", 2.6, 2.4, 100, 0, 4.0),
    ("detalle", 1.6, 1.6, 100, 0, 4.0),
    ("detalle", 1.0, 1.1, 100, 0, 5.0),
)
FINAL_REPEATS = ((0.5, 2.4), (0.5, 1.6), (0.5, 1.1), (0.5, 0.8), (0.7, 0.8), (0.5, 0.6), (0.7, 0.6), (0.5, 0.45), (0.6, 0.35), (0.5, 0.3), (0.6, 0.25), (0.5, 0.2), (0.7, 0.2))              # toques finos (se informa su proporción) tras el pincel fino
MAX_STROKES = 900_000
EDGE_REPEATS = ()   # pasadas finas SOLO en la banda de 3 px del borde del personaje (ahí se pierde el SSIM)


def _rgb24(c):
    c = np.clip(np.rint(c), 0, 255).astype(int)
    return (int(c[0]) << 16) | (int(c[1]) << 8) | int(c[2])


def _blur(u8, sigma):
    f = u8.astype(np.float32)
    return np.stack([ndi.gaussian_filter(f[..., c], sigma) for c in range(3)], -1) if sigma > 0.3 else f


def inpaint_background(u8, char_mask):
    """El escenario detrás del personaje: lo que había alrededor, extendido hacia adentro (se pinta aparte; no es una pieza del personaje)."""
    fg = ndi.binary_dilation(char_mask, iterations=2)
    _, (iy, ix) = ndi.distance_transform_edt(fg, return_indices=True)
    out = u8.copy()
    out[fg] = u8[iy[fg], ix[fg]]
    soft = _blur(out, 3.0)
    out = out.astype(np.float32)
    out[fg] = soft[fg]
    return np.clip(np.rint(out), 0, 255).astype(np.uint8)


def with_fringe(ref_u8, mask, de_min: float = 6.0):
    """Los píxeles del borde que el antialias del original mezcló con el personaje: del anillo de 1 px pegado a la silueta, los que se apartan del escenario extendido por más de `de_min`
    (ΔE) son del personaje (si se dejan afuera, el escenario los pinta con el color puro del fondo y en un borde recto el SSIM cae). -> máscara bool (la medida + ese borde)."""
    mask = np.asarray(mask, bool)
    ring = ndi.binary_dilation(mask) & ~mask
    bg = inpaint_background(ref_u8, mask)
    de = np.linalg.norm(seer.to_lab100(ref_u8) - seer.to_lab100(bg), axis=2)
    return mask | (ring & (de > de_min))


def _de(canvas_u8, target_lab):
    return np.linalg.norm(seer.to_lab100(canvas_u8) - target_lab, axis=2)


class _Fitter:
    def __init__(self, target_u8, region, layer, seed=0):
        self.t = target_u8
        self.region = region
        self.layer = layer
        self.H, self.W = target_u8.shape[:2]
        self.canvas = np.zeros((self.H, self.W, 3), np.float32)
        self.rng = np.random.default_rng(seed)
        self.strokes = []
        self.order = 0

    def base(self, mean_rgb):
        self.canvas[:] = mean_rgb

    def _field(self, R):
        s = max(1.0, 0.8 * R)
        tb = _blur(self.t, s)
        gray = tb @ np.array([0.299, 0.587, 0.114], np.float32)
        gy = ndi.sobel(gray, axis=0)
        gx = ndi.sobel(gray, axis=1)
        return gx, gy

    def run_pass(self, stage, R, thresh, alpha, tex, maxlen_r):
        H, W = self.H, self.W
        tb = _blur(self.t, 0.6 * R) if R >= 2.0 else self.t.astype(np.float32)
        tlab = seer.to_lab100(np.clip(np.rint(tb), 0, 255).astype(np.uint8))
        D = _de(np.clip(np.rint(self.canvas), 0, 255).astype(np.uint8), tlab)
        D[~self.region] = 0.0
        g = max(1, int(round(R)))
        ph, pw = -(-H // g) * g, -(-W // g) * g
        Dp = np.zeros((ph, pw), np.float32)
        Dp[:H, :W] = D
        Rp = np.zeros((ph, pw), np.float32)
        Rp[:H, :W] = self.region
        blk = Dp.reshape(ph // g, g, pw // g, g).transpose(0, 2, 1, 3).reshape(ph // g, pw // g, g * g)
        rb = Rp.reshape(ph // g, g, pw // g, g).transpose(0, 2, 1, 3).reshape(ph // g, pw // g, g * g)
        denom = np.maximum(rb.sum(-1), 1.0)
        err = blk.sum(-1) / denom
        take = (err > thresh) & (rb.mean(-1) > 0.25)
        gy_i, gx_i = np.nonzero(take)
        if not len(gy_i):
            return 0
        am = blk[gy_i, gx_i].argmax(-1)
        sy = np.minimum(H - 1, gy_i * g + am // g)
        sx = np.minimum(W - 1, gx_i * g + am % g)
        order = self.rng.permutation(len(sy))
        fx, fy = self._field(R)
        n_new = 0
        step = max(1.0, 0.9 * R)
        nmax = max(1, int(maxlen_r * R / step))
        for i in order:
            if len(self.strokes) >= MAX_STROKES:
                break
            x, y = float(sx[i]), float(sy[i])
            col = tb[int(y), int(x)]
            gxv, gyv = fx[int(y), int(x)], fy[int(y), int(x)]
            nrm = (gxv * gxv + gyv * gyv) ** 0.5
            if nrm < 1e-3:
                ang = float(self.rng.random() * np.pi)
                dx, dy = np.cos(ang), np.sin(ang)
            else:
                dx, dy = -gyv / nrm, gxv / nrm
            sides = []
            for sgn in (1.0, -1.0):
                px, py, ddx, ddy = x, y, dx * sgn, dy * sgn
                pts = []
                for _ in range(nmax // 2 + 1):
                    qx, qy = px + ddx * step, py + ddy * step
                    ix, iy = int(round(qx)), int(round(qy))
                    if not (0 <= ix < W and 0 <= iy < H) or not self.region[iy, ix]:
                        break
                    tcol = tb[iy, ix]
                    if np.abs(tcol - col).sum() > np.abs(tcol - self.canvas[iy, ix]).sum() + 18.0:
                        break
                    pts.append((qx, qy))
                    n_x, n_y = fx[iy, ix], fy[iy, ix]
                    n_n = (n_x * n_x + n_y * n_y) ** 0.5
                    if n_n > 1e-3:
                        tx_, ty_ = -n_y / n_n, n_x / n_n
                        if tx_ * ddx + ty_ * ddy < 0:
                            tx_, ty_ = -tx_, -ty_
                        ddx, ddy = tx_, ty_
                    px, py = qx, qy
                sides.append(pts)
            back = sides[1][::-1]
            fwd = sides[0]
            chain = back + [(x, y)] + fwd
            if len(chain) < 2:
                chain = [(x - dx * step / 2, y - dy * step / 2), (x, y), (x + dx * step / 2, y + dy * step / 2)]
            p0, p2 = np.array(chain[0]), np.array(chain[-1])
            mid = np.array(chain[len(chain) // 2])
            p1 = 2 * mid - (p0 + p2) / 2
            p = [int(round(v * 4)) for v in (p0[0], p0[1], p1[0], p1[1], p2[0], p2[1])]
            k2 = None
            if R < 5.0 and len(chain) >= 2:                                   # color de cada extremo, tomado del objetivo
                ca = tb[min(H - 1, max(0, int(round(p0[1])))), min(W - 1, max(0, int(round(p0[0]))))]
                cb = tb[min(H - 1, max(0, int(round(p2[1])))), min(W - 1, max(0, int(round(p2[0]))))]
                col, k2 = ca, _rgb24(cb)
            st = {"t": "brush", "l": self.layer, "st": stage, "p": p, "w": int(round(2 * R * 10)), "k": _rgb24(col), "al": int(alpha), "tx": int(tex),
                  "o": self.order, "z": 0}
            if k2 is not None:
                st["k"], st["k2"] = _rgb24(col), k2
            st["a"] = int(round(paint.stroke_length(p)))
            # la pincelada se queda solo si acerca el lienzo al objetivo en lo que toca (si no, se descarta: pintar de más también es un error)
            box = paint.stroke_box(st, W, H)
            if box is None:
                continue
            y0, y1, x0, x1 = box
            before = self.canvas[y0:y1, x0:x1].copy()
            tgt = tb[y0:y1, x0:x1]
            reg = self.region[y0:y1, x0:x1][..., None]
            e0 = float((np.abs(before - tgt) * reg).sum())
            paint.stamp(self.canvas, st)
            e1 = float((np.abs(self.canvas[y0:y1, x0:x1] - tgt) * reg).sum())
            if e1 >= e0:
                self.canvas[y0:y1, x0:x1] = before
                continue
            self.strokes.append(st)
            self.order += 1
            n_new += 1
        return n_new


def _ssim(a, b, mask):
    """SSIM de dos grises (0–255) con ventana gaussiana 11×11 (σ 1,5), promediado dentro de `mask`."""
    a = a.astype(np.float64)
    b = b.astype(np.float64)
    f = lambda x: ndi.gaussian_filter(x, 1.5, truncate=3.5)  # noqa: E731
    mu_a, mu_b = f(a), f(b)
    saa, sbb, sab = f(a * a) - mu_a ** 2, f(b * b) - mu_b ** 2, f(a * b) - mu_a * mu_b
    c1, c2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2
    s = ((2 * mu_a * mu_b + c1) * (2 * sab + c2)) / ((mu_a ** 2 + mu_b ** 2 + c1) * (saa + sbb + c2))
    return float(s[mask].mean())


def _gray(u8):
    return u8.astype(np.float64) @ np.array([0.299, 0.587, 0.114])


def _texture(gray, mask):
    hp = gray - ndi.gaussian_filter(gray, 1.5)
    return float((hp[mask] ** 2).mean())


def measure(img, ref, char_mask, regions=None) -> dict:
    """Las medidas de la réplica pintada: silueta, SSIM y ΔE en el personaje y en el escenario, energía de textura y puntaje de cada región."""
    inner = ndi.binary_erosion(char_mask, iterations=3)
    rim = char_mask & ~inner
    bgm = ~ndi.binary_dilation(char_mask, iterations=6)
    de = np.linalg.norm(seer.to_lab100(img) - seer.to_lab100(ref), axis=2)
    ga, gb = _gray(img), _gray(ref)
    f = lambda x: ndi.gaussian_filter(x, 1.5, truncate=3.5)  # noqa: E731
    mu_a, mu_b = f(ga), f(gb)
    saa, sbb, sab = f(ga * ga) - mu_a ** 2, f(gb * gb) - mu_b ** 2, f(ga * gb) - mu_a * mu_b
    c1, c2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2
    smap = ((2 * mu_a * mu_b + c1) * (2 * sab + c2)) / ((mu_a ** 2 + mu_b ** 2 + c1) * (saa + sbb + c2))
    out = {
        # `ssim` es SIEMPRE sobre la silueta ENTERA (la meta); la erosionada y la del borde de 3 px van aparte para que no se esconda el borde
        "personaje": {"ssim": round(float(smap[char_mask].mean()), 4), "ssim_erosionada_3px": round(float(smap[inner].mean()), 4), "ssim_borde_3px": round(float(smap[rim].mean()), 4),
                      "de_mean": round(float(de[char_mask].mean()), 3), "de_p95": round(float(np.percentile(de[char_mask], 95)), 3),
                      "textura": round(_texture(ga, char_mask) / max(1e-9, _texture(gb, char_mask)), 3)},
        "escenario": {"ssim": round(_ssim(ga, gb, bgm), 4), "de_mean": round(float(de[bgm].mean()), 3), "de_p95": round(float(np.percentile(de[bgm], 95)), 3),
                      "textura": round(_texture(ga, bgm) / max(1e-9, _texture(gb, bgm)), 3)},
        "toda": {"ssim": round(_ssim(ga, gb, np.ones_like(char_mask)), 4), "de_mean": round(float(de.mean()), 3)},
    }
    reg = {}
    for name, (x0, y0, x1, y1) in (regions or {}).items():
        m = np.zeros_like(char_mask)
        m[y0:y1, x0:x1] = True
        reg[name] = {"ssim": round(_ssim(ga, gb, m), 4), "de_mean": round(float(de[m].mean()), 3)}
    out["regiones"] = reg
    return out


GOALS = {"ssim_personaje": 0.98, "de_personaje": 1.5, "textura_personaje": 0.80, "region_ssim": 0.95,
         # silueta (cambio de meta, con motivo: un IoU ≥ 0,995 pide un error medio de borde ≤ 0,16 px, que no se puede medir contra un borde con antialias y JPEG, y que «se cumplía» por circularidad)
         "silueta_distancia_media_px": 0.75, "silueta_pct_a_1_5px": 95.0, "silueta_zonas_mal_px2": 25}


def goals_met(m) -> dict:
    p = m["personaje"]
    g = {"ssim_personaje": p["ssim"] >= GOALS["ssim_personaje"], "de_personaje": p["de_mean"] <= GOALS["de_personaje"], "textura_personaje": p["textura"] >= GOALS["textura_personaje"]}
    for k, v in m.get("regiones", {}).items():
        g["region_" + k] = v["ssim"] >= GOALS["region_ssim"]
    return g


def fit(ref_u8: np.ndarray, char_mask: np.ndarray, *, regions=None, passes=PASSES, final_repeats=FINAL_REPEATS, seed=0, progress=None, parts=None, feather=0, edge_repeats=EDGE_REPEATS) -> tuple:
    """-> (modelo, historial). Cada pasada se mide contra la referencia; el historial es la curva de aprendizaje."""
    H, W = ref_u8.shape[:2]
    char_mask = with_fringe(ref_u8, char_mask)
    scen_t = inpaint_background(ref_u8, char_mask)
    full = np.ones((H, W), bool)
    # el borde del original está suavizado (antialias + JPEG): la capa del personaje se funde con el escenario con un borde de `feather` px, igual que en el repintador,
    # y sus pinceladas llegan `feather` px más allá de la silueta para que ese borde tenga color propio
    reach = ndi.binary_dilation(char_mask, iterations=feather) if feather else char_mask
    alpha = char_mask.astype(np.float32)
    for _ in range(feather):
        pa = np.pad(alpha, 1, mode="edge")
        alpha = sum(pa[i:i + H, j:j + W] for i in range(3) for j in range(3)) / 9.0
    fits = {"escenario": _Fitter(scen_t, full, "escenario", seed), "personaje": _Fitter(ref_u8, reach, "personaje", seed + 1)}
    pal = ["#%02x%02x%02x" % tuple(int(v) for v in np.rint(scen_t.reshape(-1, 3).mean(0))), "#%02x%02x%02x" % tuple(int(v) for v in np.rint(ref_u8[char_mask].mean(0)))]
    fits["escenario"].base(np.array(M_hex(pal[0]), np.float32))
    fits["personaje"].base(np.array(M_hex(pal[1]), np.float32))
    layers = [{"name": "escenario", "z": 0, "cell": 1, "offset": [0, 0], "kind": "painted"}, {"name": "personaje", "z": 1, "cell": 1, "offset": [0, 0], "kind": "painted", "clip": True, "feather": int(feather)}]
    base_strokes = [
        {"t": "poly", "l": "escenario", "st": "silueta", "c": 0, "r": [[[0, 0], [W, 0], [W, H], [0, H]]], "a": W * H, "p": "silueta", "z": 0, "o": 0},
        {"t": "poly", "l": "personaje", "st": "silueta", "c": 1, "r": vector.rings_of(char_mask), "a": int(char_mask.sum()), "p": "silueta", "z": 0, "o": 0},
    ]
    history = []

    def snapshot(label):
        strokes = base_strokes + fits["escenario"].strokes + fits["personaje"].strokes
        model = {"version": M.VERSION, "mode": "painted", "size": [W, H], "bg": "#000000", "palette": pal, "layers": layers, "strokes": strokes}
        if parts:
            from . import partes
            model["parts"] = partes.block(parts, ref_u8)
        return model

    def composite():
        img = np.zeros((H, W, 3), np.float32)
        img = fits["escenario"].canvas + (fits["personaje"].canvas - fits["escenario"].canvas) * alpha[..., None]
        return np.clip(np.rint(img), 0, 255).astype(np.uint8)

    def log(label, n):
        m = measure(composite(), ref_u8, char_mask, regions)
        m["pasada"] = label
        m["nuevas"] = n
        m["pinceladas"] = len(fits["escenario"].strokes) + len(fits["personaje"].strokes)
        history.append(m)
        if progress:
            progress(m)

    log("base", 0)
    todo = [(s, R, T, a, t, ml, f"{s} R={R}") for s, R, T, a, t, ml in passes]
    for k, (R, T) in enumerate(final_repeats):
        todo.append(("detalle", R, T, 100, 0, 5.0, f"detalle repetida {k + 1} R={R} T={T}"))
    for stage, R, T, a, tex, ml, label in todo:
        n = 0
        for name in ("escenario", "personaje"):
            n += fits[name].run_pass(stage, R, T, a, tex, ml)
        log(label, n)
    if edge_repeats:
        full_region = fits["personaje"].region
        fits["personaje"].region = full_region & ~ndi.binary_erosion(char_mask, iterations=3)
        for k, (R, T) in enumerate(edge_repeats):
            n = fits["personaje"].run_pass("detalle", R, T, 100, 0, 5.0)
            log(f"borde {k + 1} R={R} T={T}", n)
        fits["personaje"].region = full_region
    return snapshot("final"), history


def M_hex(h):
    return (int(h[1:3], 16), int(h[3:5], 16), int(h[5:7], 16))
