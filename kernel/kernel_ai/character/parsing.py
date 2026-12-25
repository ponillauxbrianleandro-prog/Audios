"""Ver bien: aísla al personaje de todo lo demás (fondo, logos, números, íconos, objetos del escenario) y lo divide en partes del cuerpo.

Por qué existe: el recorte de «lo que destaca» (`cutout.py`) se llevaba junto con el personaje lo que estaba pegado a él: un lavatorio, un logo, un
resplandor detrás. Acá se corrige en tres pasadas, todas medidas sobre la propia imagen (nunca se inventa nada):

1. **Fondo por color y borde**: un color cuyas manchas se pegan fuertemente al borde de la imagen (y que la red de «lo que destaca» solo cubre a
   medias) es fondo, esté donde esté (también entre las patas de un resplandor).
2. **Componentes**: se queda la figura principal; lo suelto (números, íconos, logos) sale, salvo lo que toca una mano (un arma, una botella).
3. **Sobre el esqueleto**: nada de lo que quede lejos del cuerpo entra al personaje (lo pegado al borde de la envolvente se queda si es chico).

Lo que sale no se tira: queda en `excluded` con su recuadro y un nombre («texto o número», «logo o ícono», «objeto del fondo») para mostrarlo como
«no es del personaje» y que la persona pueda incluirlo con un toque."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy import ndimage as ndi

from ..vision import color, palette as PAL
from . import rig

F = np.float32
S8 = np.ones((3, 3), bool)

# radios máximos de la envolvente del cuerpo, en alturas de cuerpo (H); a propósito generosos: sirven para sacar lo AJENO, no para recortar ropa
R_HEAD, R_HEAD_X = 0.105, 0.21            # el sombrero ancho entra por el ancho
R_TORSO, R_UPPER, R_FORE, R_HAND = 0.25, 0.11, 0.10, 0.13
R_THIGH, R_SHIN, R_FOOT = 0.17, 0.12, 0.15
PART_NAMES = ("head", "torso", "arm_l", "arm_r", "hand_l", "hand_r", "leg_l", "leg_r", "foot_l", "foot_r")


@dataclass
class Isolation:
    mask: np.ndarray                                  # float32 HxW en [0,1]: solo el personaje
    excluded: list = field(default_factory=list)      # [{name, bbox:[x0,y0,x1,y1], frac, reason, mask_id}]
    excluded_masks: dict = field(default_factory=dict)
    kind: str = "character"
    steps: list = field(default_factory=list)         # lo que hizo, en castellano, para el «Procedimiento»
    background_clusters: int = 0
    joints: dict | None = None
    det: dict | None = None
    height_px: float = 0.0
    partial: dict = field(default_factory=dict)       # {"legs": bool, "feet": bool, "arms": bool}


# ------------------------------------------------------------------------------------------------------------------ fondo por color y borde
def color_clusters(rgb: np.ndarray, k: int = 24, seed: int = 1):
    lab = color.rgb_to_oklab(rgb)
    h, w = lab.shape[:2]
    px = lab.reshape(-1, 3)
    n = min(20000, len(px))
    sub = px[np.random.default_rng(seed).choice(len(px), n, replace=False)]
    cent, _, _ = PAL.kmeans(sub, k, seed=seed)
    lbl = np.empty(len(px), np.int16)
    for i in range(0, len(px), 200000):
        d = ((px[i:i + 200000, None, :] - cent[None]) ** 2).sum(-1)
        lbl[i:i + 200000] = d.argmin(1)
    return lbl.reshape(h, w), cent


def background_clusters(rgb: np.ndarray, salient: np.ndarray, *, k: int = 24, min_bndcon: float = 1.5, max_salient: float = 0.8):
    """Colores de fondo: se pegan al borde (conectividad con el borde = largo de contacto / √área ≥ `min_bndcon`) y la red de «lo que destaca» los cubre
    menos de `max_salient`. -> (máscara de píxeles de fondo, lista de grupos, etiquetas)."""
    h, w = salient.shape
    lbl, cent = color_clusters(rgb, k)
    ring = np.zeros((h, w), bool)
    r = 2
    ring[:r] = ring[-r:] = True
    ring[:, :r] = ring[:, -r:] = True
    s = salient > 0.5
    bg_ids = []
    for c in range(len(cent)):
        m = lbl == c
        area = int(m.sum())
        if area < 0.003 * h * w:
            continue
        touch = int((m & ring).sum())
        bndcon = touch / np.sqrt(area)
        cover = float((m & s).sum()) / area
        if bndcon >= min_bndcon and cover < max_salient:
            bg_ids.append(c)
    bg = np.isin(lbl, bg_ids) if bg_ids else np.zeros((h, w), bool)
    return bg, bg_ids, lbl


# ------------------------------------------------------------------------------------------------------------------ recorte por semillas de saliencia
def seed_cut(rgb: np.ndarray, sal: np.ndarray, *, hi: float = 0.8, lo: float = 0.05, margin: float = 1.0) -> np.ndarray:
    """Recorte por semillas (a lo SalCut): lo MUY destacado es del personaje, lo que no destaca nada y está lejos es fondo; el resto se decide por
    color contra dos modelos (k-means en OKLab) aprendidos de esas semillas. Sirve cuando el fondo no es liso (resplandor, azulejos, escenario),
    donde el modelo de fondo liso del recorte clásico arrastra todo lo que difiere."""
    h, w = sal.shape
    core = sal > hi
    if core.sum() < 0.004 * h * w:
        core = sal > np.percentile(sal, 96)
    lab = color.rgb_to_oklab(rgb) * 100
    side = max(h, w)
    near_sal = ndi.binary_dilation(sal > 0.2, structure=S8, iterations=max(2, int(0.02 * side)))
    far = ~near_sal
    if far.sum() < 400:
        far = sal < lo
    if far.sum() < 200 or core.sum() < 60:
        return sal > 0.5
    rs = np.random.default_rng(11)

    def sample(m, n):
        ys, xs = np.nonzero(m)
        i = rs.choice(len(ys), min(n, len(ys)), replace=False)
        return lab[ys[i], xs[i]]

    fgs, bgs = sample(core, 8000), sample(far, 12000)
    fgc, _, _ = PAL.kmeans(fgs / 100, min(10, max(2, len(fgs) // 60)), seed=5)
    bgc, _, _ = PAL.kmeans(bgs / 100, min(12, max(2, len(bgs) // 60)), seed=6)
    fgc, bgc = fgc * 100, bgc * 100
    area = ndi.binary_dilation(core, structure=S8, iterations=max(3, int(0.12 * side))) & ((sal > lo) | ndi.binary_dilation(core, structure=S8, iterations=3))
    ys, xs = np.nonzero(area)
    px = lab[ys, xs]
    d_fg = np.sqrt(((px[:, None, :] - fgc[None]) ** 2).sum(-1)).min(1)
    d_bg = np.sqrt(((px[:, None, :] - bgc[None]) ** 2).sum(-1)).min(1)
    isfg = np.zeros((h, w), bool)
    isfg[ys, xs] = d_fg + margin < d_bg
    cand = core | isfg
    lbl, n = ndi.label(cand, structure=S8)
    if n:
        hit = np.unique(lbl[core])
        cand = np.isin(lbl, hit[hit > 0])
    return ndi.binary_fill_holes(cand) & (cand | ~np.zeros_like(cand))


# ------------------------------------------------------------------------------------------------------------------ componentes
def _components(m: np.ndarray):
    lbl, n = ndi.label(m, structure=S8)
    if n == 0:
        return lbl, np.zeros(0), np.zeros(0)
    idx = np.arange(1, n + 1)
    return lbl, idx, ndi.sum(m, lbl, idx)


def pick_main(m: np.ndarray, prior: np.ndarray | None = None):
    """Figura principal: la componente grande y centrada (con `prior` = qué destaca, pesa más lo que la red ve). -> (máscara, etiquetas, índice)."""
    lbl, idx, areas = _components(m)
    if len(idx) == 0:
        return m, lbl, 0
    h, w = m.shape
    cy, cx = ndi.center_of_mass(m, lbl, idx)[0] if len(idx) == 1 else (None, None)
    best, best_s = int(idx[0]), -1.0
    coms = ndi.center_of_mass(m, lbl, idx)
    for i, a, (y, x) in zip(idx, areas, coms):
        central = 1.0 - 0.5 * min(1.0, np.hypot((x / w - 0.5) / 0.5, (y / h - 0.5) / 0.5) / 1.4)
        sal = 1.0
        if prior is not None:
            sal = 0.25 + float(prior[lbl == i].mean())
        s = float(a) * central * sal
        if s > best_s:
            best, best_s = int(i), s
    return lbl == best, lbl, best


def _name_for(bbox, area, fig_area, fig_h, others) -> tuple[str, str]:
    """Nombre humano de un trozo que no es del personaje (por forma y tamaño)."""
    x0, y0, x1, y1 = bbox
    bw, bh = x1 - x0 + 1, y1 - y0 + 1
    small = bh < 0.12 * fig_h
    near_row = sum(1 for o in others if o is not bbox and abs((o[1] + o[3]) / 2 - (y0 + y1) / 2) < 0.6 * bh and abs(o[0] - x1) < 2.5 * bh and o[3] - o[1] < 0.2 * fig_h)
    if small and near_row >= 1 and 0.25 < bw / max(1, bh) < 1.6:
        return "texto o número", "letras o cifras sueltas al lado de la figura"
    if area < 0.06 * fig_area:
        return "logo o ícono", "pieza chica separada del cuerpo"
    return "objeto del fondo", "pieza grande que no sigue al cuerpo"


# ------------------------------------------------------------------------------------------------------------------ envolvente del cuerpo
def _capsule(shape, a, b, r):
    """Máscara de la cápsula entre los puntos a y b (x, y) con radio r (px)."""
    h, w = shape
    x0, x1 = int(max(0, min(a[0], b[0]) - r - 2)), int(min(w, max(a[0], b[0]) + r + 3))
    y0, y1 = int(max(0, min(a[1], b[1]) - r - 2)), int(min(h, max(a[1], b[1]) + r + 3))
    out = np.zeros(shape, bool)
    if x1 <= x0 or y1 <= y0:
        return out
    yy, xx = np.mgrid[y0:y1, x0:x1]
    p = np.stack([xx - a[0], yy - a[1]], -1).astype(np.float64)
    d = np.asarray(b, np.float64) - np.asarray(a, np.float64)
    L2 = float(d @ d)
    t = np.clip((p @ d) / L2, 0, 1) if L2 > 1e-9 else np.zeros(p.shape[:2])
    q = p - t[..., None] * d
    out[y0:y1, x0:x1] = (q ** 2).sum(-1) <= r * r
    return out


def body_height(joints: dict) -> float:
    top = joints["head_top"][1]
    low = max(joints["ankle_L"][1], joints["ankle_R"][1])
    return float(max(low - top, 1.0))


def envelope(joints: dict, shape, H: float, scale: float = 1.0):
    """Unión de cápsulas generosas alrededor de cada hueso (más un óvalo ancho para la cabeza con sombrero). Devuelve (envolvente, hands)."""
    J = {k: np.asarray(v, np.float64) for k, v in joints.items()}
    h, w = shape
    env = np.zeros(shape, bool)
    r = lambda f: f * H * scale  # noqa: E731
    top, neck = J["head_top"], J["neck"]
    hc = (top + neck) / 2
    hr = float(np.linalg.norm(top - neck)) * 0.5 + r(R_HEAD) * 0.2
    env |= _capsule(shape, top, neck, max(hr, r(R_HEAD)))
    yy, xx = np.ogrid[:h, :w]
    rx, ry = r(R_HEAD_X), max(hr, r(R_HEAD)) * 1.0
    env |= (((xx - hc[0]) / rx) ** 2 + ((yy - (hc[1] - 0.15 * ry)) / (ry * 1.1)) ** 2) <= 1.0
    sh_c = (J["shoulder_L"] + J["shoulder_R"]) / 2
    hip_c = (J["hip_L"] + J["hip_R"]) / 2
    env |= _capsule(shape, neck, J["pelvis"], r(R_TORSO))
    env |= _capsule(shape, sh_c, hip_c, r(R_TORSO))
    env |= _capsule(shape, J["shoulder_L"], J["shoulder_R"], r(R_UPPER) * 1.4)
    env |= _capsule(shape, J["hip_L"], J["hip_R"], r(R_THIGH) * 1.1)
    hands = np.zeros(shape, bool)
    for s in ("L", "R"):
        env |= _capsule(shape, J["shoulder_" + s], J["elbow_" + s], r(R_UPPER))
        env |= _capsule(shape, J["elbow_" + s], J["wrist_" + s], r(R_FORE))
        env |= _capsule(shape, J["wrist_" + s], J["wrist_" + s], r(R_HAND))
        hands |= _capsule(shape, J["wrist_" + s], J["wrist_" + s], r(R_HAND) * 1.3)
        env |= _capsule(shape, J["hip_" + s], J["knee_" + s], r(R_THIGH))
        env |= _capsule(shape, J["knee_" + s], J["ankle_" + s], r(R_SHIN))
        env |= _capsule(shape, J["ankle_" + s], J["ankle_" + s], r(R_FOOT))
    return env, hands


# ------------------------------------------------------------------------------------------------------------------ modelo de color
CORE = {"head": 0.040, "torso": 0.050, "upper": 0.020, "fore": 0.017, "thigh": 0.028, "shin": 0.022}


def core_mask(joints: dict, shape, H: float) -> np.ndarray:
    """Tubos finos por dentro de cada hueso: lo que está ahí es seguro del cuerpo (no del fondo)."""
    J = {k: np.asarray(v, np.float64) for k, v in joints.items()}
    c = np.zeros(shape, bool)
    r = lambda f: f * H  # noqa: E731
    c |= _capsule(shape, J["head_top"] * 0.45 + J["neck"] * 0.55, J["neck"], r(CORE["head"]))
    c |= _capsule(shape, J["neck"], J["pelvis"], r(CORE["torso"]))
    for s in ("L", "R"):
        c |= _capsule(shape, J["shoulder_" + s], J["elbow_" + s], r(CORE["upper"]))
        c |= _capsule(shape, J["elbow_" + s], J["wrist_" + s], r(CORE["fore"]))
        c |= _capsule(shape, J["hip_" + s], J["knee_" + s], r(CORE["thigh"]))
        c |= _capsule(shape, J["knee_" + s], J["ankle_" + s], r(CORE["shin"]))
    return c


def color_model_pass(rgb: np.ndarray, main: np.ndarray, joints: dict, H: float, env: np.ndarray, *, d_bg_max: float = 8.0, d_fg_min: float = 12.0) -> np.ndarray:
    """Pixeles de `main` con color de fondo y sin ningún color del cuerpo. Dos modelos de color (k-means en OKLab, ΔE×100): el del cuerpo sale de los
    tubos finos por dentro de los huesos; el del fondo, de todo lo que cae lejos de la envolvente. Es conservadora: si el esqueleto cae mal,
    los colores del cuerpo incluyen los del fondo y no se saca nada."""
    h, w = main.shape
    core = core_mask(joints, (h, w), H) & main
    far = ~ndi.binary_dilation(env, structure=S8, iterations=max(2, int(0.03 * H)))
    if core.sum() < 120 or far.sum() < 400:
        return np.zeros_like(main)
    lab = color.rgb_to_oklab(rgb) * 100
    rs = np.random.default_rng(7)

    def sample(m, n):
        ys, xs = np.nonzero(m)
        i = rs.choice(len(ys), min(n, len(ys)), replace=False)
        return lab[ys[i], xs[i]]

    ring = ndi.binary_dilation(main, structure=S8, iterations=max(3, int(0.025 * H))) & ~ndi.binary_dilation(main, structure=S8, iterations=2)
    fgs, bgs = sample(core, 6000), sample(far, 12000)
    if ring.sum() > 200:                                           # lo que rodea al contorno también es «fondo»: un hueco entre las piernas tiene ese color
        bgs = np.concatenate([bgs, sample(ring, 4000)])
    fgc, fg_lbl, _ = PAL.kmeans(fgs / 100, min(8, max(2, len(fgs) // 60)), seed=3)
    bgc, _, _ = PAL.kmeans(bgs / 100, min(12, max(2, len(bgs) // 60)), seed=4)
    fgc, bgc = fgc * 100, bgc * 100
    if len(fgc) > 3:                                              # un color «del cuerpo» que pesa poco y es igual al de afuera es fondo colado en los huesos
        share = np.bincount(fg_lbl, minlength=len(fgc)) / max(1, len(fg_lbl))
        keep = np.ones(len(fgc), bool)
        for i in range(len(fgc)):
            if share[i] < 0.12 and np.sqrt(((bgc - fgc[i]) ** 2).sum(-1)).min() < 8.0:
                keep[i] = False
        if keep.sum() >= 2:
            fgc = fgc[keep]
    ys, xs = np.nonzero(main)
    px = lab[ys, xs]
    d_fg = np.sqrt(((px[:, None, :] - fgc[None]) ** 2).sum(-1)).min(1)
    d_bg = np.sqrt(((px[:, None, :] - bgc[None]) ** 2).sum(-1)).min(1)
    bad = ((d_bg < d_bg_max) & (d_fg > d_fg_min) & (d_fg - d_bg > 4.0)) | ((d_bg < 2.2 * d_bg_max) & (d_fg > 30.0) & (d_fg - d_bg > 15.0))
    out = np.zeros_like(main)
    out[ys[bad], xs[bad]] = True
    return out


# ------------------------------------------------------------------------------------------------------------------ aislar
def _clean_thin(m: np.ndarray, rgb_shape) -> np.ndarray:
    h, w = rgb_shape[:2]
    if max(h, w) >= 360:
        return ndi.binary_opening(m, structure=S8)
    return m


def halo_leak(mask0: np.ndarray, sal: np.ndarray) -> float | None:
    """Si el recorte actual se lleva zonas que la red de «lo que destaca» no ve ni cerca (un resplandor, un marco) devuelve qué fracción es; None si el
    recorte está bien (casi nada lejos de lo destacado) o si la red no es confiable acá (no explica la mayor parte del recorte: sprites chicos)."""
    m = mask0 > 0.5
    if m.sum() < 200:
        return None
    side = max(m.shape)
    near = ndi.binary_dilation(sal > 0.3, iterations=max(1, int(0.05 * side)))
    leak = float((m & ~near).sum() / m.sum())
    cover = float((sal > 0.5).sum() / m.sum())
    return leak if (0.06 < leak < 0.4 and cover > 0.25) else None


def isolate(rgb: np.ndarray, mask0: np.ndarray, *, check=None, user_add: np.ndarray | None = None, user_rem: np.ndarray | None = None,
            choose_kind: str | None = None, saliency: np.ndarray | None = None, bg_uniformity: float = 1.0) -> Isolation:
    """Pasadas 1-3. `mask0`: recorte actual. `saliency`: mapa suave de «lo que destaca» (si el fondo no es liso se recorta por semillas con él).
    `user_add/user_rem`: correcciones de la persona (mandan sobre todo)."""
    h, w = mask0.shape
    steps = []
    leak = halo_leak(mask0, saliency) if saliency is not None else None
    if saliency is not None and (bg_uniformity < 0.75 or leak is not None):
        seeded = seed_cut(rgb, saliency)
        if seeded.sum() >= 0.35 * (mask0 > 0.5).sum() and seeded.sum() >= 200:
            steps.append({"step": "recorte_por_semillas", "px": int(seeded.sum()), "antes": int((mask0 > 0.5).sum()),
                          "texto": ("El fondo no es liso" if bg_uniformity < 0.75 else f"Una parte del recorte ({100 * leak:.0f} %) quedaba lejos de lo que la red ve como protagonista (un resplandor, un marco)") +
                          ": recortó con semillas (lo más destacado = personaje, lo que no destaca y está lejos = fondo; el resto se decide por color)."})
            mask0 = seeded.astype(F)
    m0 = mask0 > 0.5
    bg, bg_ids, lbl = background_clusters(rgb, mask0)
    if (bg & m0).sum() > 0.35 * m0.sum():                       # se llevaría a la figura: no es un fondo plano; solo valen los colores que la red casi no cubre
        bg, bg_ids, lbl = background_clusters(rgb, mask0, max_salient=0.2)
        if (bg & m0).sum() > 0.35 * m0.sum():
            bg, bg_ids = np.zeros_like(bg), []
    steps.append({"step": "fondo_por_color", "grupos_de_color": int(len(bg_ids)), "px_fondo": int((bg & m0).sum()),
                  "texto": f"Sacó {int((bg & m0).sum())} px del recorte que eran del color del fondo (tocan el borde en {len(bg_ids)} grupos de color)."})
    protect = (saliency > 0.9) if saliency is not None else np.zeros_like(m0)
    bg = bg & ~protect
    m1 = m0 & ~bg
    # los huecos cerrados que NO son color de fondo (un ojo claro, un brillo) son del personaje
    filled = ndi.binary_fill_holes(m1)
    hole = filled & ~m1 & ~bg
    hl, hn = ndi.label(hole)
    if hn:                                                       # un hueco grande entre las piernas o el brazo es el fondo visto a través: no se rellena
        sizes = ndi.sum(hole, hl, range(1, hn + 1))
        small = np.isin(hl, [i + 1 for i, a in enumerate(sizes) if a <= max(40, 0.006 * m1.sum())])
        hole = hole & small
    m1 = m1 | hole
    m1 = _clean_thin(m1, rgb.shape)
    main, lab_all, main_id = pick_main(m1, mask0)
    # piezas cerca de la figura (sombrero suelto, mano con un objeto): se deciden con el esqueleto
    candidate = m1.copy()
    det = rig.detect(rgb, main, check=check) if main.sum() >= 200 else None
    if det is None:
        raise ValueError("no hay figura")
    joints = det["joints"]
    H = body_height(joints)
    bbox_h = float(np.ptp(np.nonzero(main.any(1))[0]) + 1)
    if H < 0.55 * bbox_h or H > 1.15 * bbox_h:                # esqueleto desencajado de la silueta: la altura sale de la silueta
        H = bbox_h
    env, hands = envelope(joints, (h, w), H)
    removed = color_model_pass(rgb, main, joints, H, env) & ~protect
    if removed.any():
        steps.append({"step": "modelo_de_color", "px": int(removed.sum()),
                      "texto": f"Sacó {int(removed.sum())} px que, dentro del contorno del cuerpo, tenían el color del fondo y ninguno del personaje (resplandor, mancha, objeto pegado)."})
        main = _clean_thin(main & ~removed, rgb.shape)
        main, _, _ = pick_main(main, mask0)
        candidate = candidate & ~removed
        if main.sum() >= 200:
            det = rig.detect(rgb, main, check=check)
            joints = det["joints"]
            H = body_height(joints)
            bbox_h = float(np.ptp(np.nonzero(main.any(1))[0]) + 1)
            if H < 0.55 * bbox_h or H > 1.15 * bbox_h:
                H = bbox_h
            env, hands = envelope(joints, (h, w), H)
    keep = main & env
    outside = candidate & ~keep
    lbl2, idx2, areas2 = _components(outside)
    fig_area = float(max(keep.sum(), 1))
    add_back = np.zeros_like(keep)
    excluded, ex_masks = [], {}
    bboxes = []
    for i in idx2:
        ys, xs = np.nonzero(lbl2 == i)
        bboxes.append((int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())))
    near_keep = ndi.binary_dilation(keep, structure=S8, iterations=max(1, int(0.006 * max(h, w))))
    for n, (i, a) in enumerate(zip(idx2, areas2)):
        comp = lbl2 == i
        bb = bboxes[n]
        ext = max(bb[2] - bb[0], bb[3] - bb[1]) + 1
        touches_hand = bool((comp & ndi.binary_dilation(hands, iterations=2)).any())
        attached = bool((comp & near_keep).any())
        in_main = bool((comp & main).any())
        if in_main and attached and (a <= 0.025 * fig_area or (touches_hand and ext <= 0.75 * H)):
            add_back |= comp                                    # pelo suelto, un sombrero, un arma en la mano
            continue
        if a < 0.0005 * h * w:
            continue                                           # motas: ni se mencionan
        name, why = _name_for(bb, float(a), fig_area, H, bboxes)
        excluded.append({"name": name, "reason": why, "bbox": list(bb), "frac": round(float(a) / fig_area, 4), "id": f"x{len(excluded)}"})
        ex_masks[f"x{len(excluded) - 1}"] = comp
    final = keep | add_back
    # componentes sueltas que no entraban en `main` (un arma separada del cuerpo por un hueco de 1-2 px): si tocan una mano, se agregan
    lbl3, idx3, areas3 = _components(candidate & ~main & ~final)
    for i, a in zip(idx3, areas3):
        comp = lbl3 == i
        if a >= 0.0005 * h * w:
            touches = bool((comp & ndi.binary_dilation(hands, iterations=3)).any())
            ys, xs = np.nonzero(comp)
            ext = max(xs.max() - xs.min(), ys.max() - ys.min()) + 1
            if touches and ext <= 0.75 * H and a >= 0.004 * fig_area:
                final |= comp
                continue
            bb = (int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max()))
            name, why = _name_for(bb, float(a), fig_area, H, bboxes + [bb])
            excluded.append({"name": name, "reason": why, "bbox": list(bb), "frac": round(float(a) / fig_area, 4), "id": f"x{len(excluded)}"})
            ex_masks[f"x{len(excluded) - 1}"] = comp
    if user_add is not None:
        final |= user_add > 0.5
    if user_rem is not None:
        final &= ~(user_rem > 0.5)
    if final.any():
        hole2 = ndi.binary_fill_holes(final) & ~final & ~bg
        hl2, hn2 = ndi.label(hole2)
        if hn2:                                                  # igual que antes: los huecos grandes son el fondo visto a través (entre las piernas)
            sizes2 = ndi.sum(hole2, hl2, range(1, hn2 + 1))
            hole2 = hole2 & np.isin(hl2, [i + 1 for i, a in enumerate(sizes2) if a <= max(40, 0.006 * final.sum())])
        final = final | hole2
    for e in excluded:
        steps.append({"step": "excluido", "nombre": e["name"], "bbox": e["bbox"], "texto": f"No es del personaje: {e['name']} ({e['reason']}); se puede incluir con un toque."})
    det2 = det
    if abs(int(final.sum()) - int(main.sum())) > 0.03 * main.sum():
        det2 = rig.detect(rgb, final, check=check)
    # figura parcial (¿se ven las piernas / los pies?)
    ys = np.nonzero(final.any(1))[0]
    j2 = det2["joints"]
    H2 = body_height(j2)
    bb_h = float(ys.max() - ys.min() + 1)
    if H2 < 0.55 * bb_h or H2 > 1.15 * bb_h:
        H2 = bb_h
    touches_bottom = bool(final[-2:].any())
    partial = {"feet": touches_bottom, "legs": touches_bottom and (ys.max() - j2["hip_L"][1]) < 0.28 * H2 * 1.6,
               "arms": bool(final[:, :2].any() or final[:, -2:].any())}
    kind = choose_kind or classify(final, det2, h, w)
    steps.append({"step": "figura", "texto": f"La figura principal ocupa {100 * final.mean():.0f} % de la imagen; altura del cuerpo ≈ {H2:.0f} px; " +
                  ("las piernas quedan fuera de cuadro" if partial["legs"] else ("los pies quedan fuera de cuadro" if partial["feet"] else "se ve de pies a cabeza")) + "."})
    out = Isolation(final.astype(F), excluded, ex_masks, kind, steps, len(bg_ids), j2, det2, float(H2), partial)
    return out


def classify(mask: np.ndarray, det: dict, h: int, w: int) -> str:
    """«personaje» si hay una figura con forma de cuerpo; «escenario» si no la hay: la «figura» ocupa casi todo y toca los bordes, es diminuta o es un objeto
    ancho y bajo que la red de poses no reconoce (una casa en un paisaje). Una silueta parada (≥ 1,4 veces más alta que ancha) es una persona o criatura
    aunque la red de poses no la reconozca (armaduras, pixel art, robots). La persona puede forzar «personaje» en las opciones de la ficha."""
    m = mask > 0.5
    if m.sum() < 0.01 * h * w:
        return "environment"
    ys, xs = np.nonzero(m)
    touches = int(ys.min() <= 1) + int(ys.max() >= h - 2) + int(xs.min() <= 1) + int(xs.max() >= w - 2)
    area = float(m.mean())
    if area > 0.7 and touches >= 3:
        return "environment"
    J = det["joints"]
    head, pel = np.asarray(J["head_top"], float), np.asarray(J["pelvis"], float)
    spine = float(np.linalg.norm(head - pel))
    bh, bw = float(ys.max() - ys.min() + 1), float(xs.max() - xs.min() + 1)
    body_like = spine >= 0.25 * bh and J["head_top"][1] < J["pelvis"][1]
    if (det.get("net") or 0) >= 0.3:
        return "character"
    tall = bh >= 1.4 * bw
    if tall and 0.05 <= area <= 0.7 and body_like:
        return "character"
    return "environment" if (touches >= 3 or area < 0.05 or not tall) else "character"


# ------------------------------------------------------------------------------------------------------------------ partes del cuerpo
def _sd_capsule(P, a, b, r, flat=False):
    """Distancia con signo (px) de los puntos P (N,2) a la cápsula a-b de radio r; con `flat` los extremos son planos (fuera del tramo = +inf)."""
    d = b - a
    L2 = float(d @ d)
    t = ((P - a) @ d) / L2 if L2 > 1e-9 else np.zeros(len(P))
    tc = np.clip(t, 0, 1)
    dist = np.linalg.norm(P - (a + tc[:, None] * d), axis=1) - r
    if flat:
        dist = np.where((t < 0) | (t > 1), 1e9, dist)
    return dist


def parts_map(mask: np.ndarray, joints: dict, H: float | None = None) -> tuple[np.ndarray, list]:
    """Asigna cada píxel del personaje a una parte (cabeza, torso, brazos, manos, piernas, pies) por la superficie más cercana de un esqueleto de cápsulas.
    Lo que está sobre la línea de los hombros es cabeza (incluye pelo y sombrero); el torso tiene extremos planos para no tragarse el cuello ni las piernas.
    -> (mapa int8 con -1 fuera del personaje, nombres)."""
    h, w = mask.shape
    m = mask > 0.5
    H = H or body_height(joints)
    J = {k: np.asarray(v, np.float64) for k, v in joints.items()}
    ys, xs = np.nonzero(m)
    Pp = np.stack([xs, ys], 1).astype(np.float64)
    sh_c, hip_c = (J["shoulder_L"] + J["shoulder_R"]) / 2, (J["hip_L"] + J["hip_R"]) / 2
    sh_w = float(np.linalg.norm(J["shoulder_L"] - J["shoulder_R"]))
    segs = []                                                  # (parte, distancia con signo, sesgo)

    def add(name, d, bias=0.0):
        segs.append((PART_NAMES.index(name), d - bias * H))

    # torso: del centro de los hombros al de las caderas, con extremos planos (ancho = el de los hombros, con piso)
    tr = max(sh_w * 0.62, 0.075 * H)
    add("torso", _sd_capsule(Pp, sh_c, hip_c, tr, flat=True), 0.012)
    add("torso", _sd_capsule(Pp, J["shoulder_L"], J["shoulder_R"], 0.035 * H), 0.0)
    add("torso", _sd_capsule(Pp, J["hip_L"], J["hip_R"], 0.05 * H, flat=False), -0.01)
    for s in ("L", "R"):
        sl = s.lower()
        add("arm_" + sl, _sd_capsule(Pp, J["shoulder_" + s], J["elbow_" + s], 0.045 * H), 0.006)
        add("arm_" + sl, _sd_capsule(Pp, J["elbow_" + s], J["wrist_" + s], 0.040 * H), 0.006)
        ext = J["wrist_" + s] + (J["wrist_" + s] - J["elbow_" + s]) * 0.30
        add("hand_" + sl, _sd_capsule(Pp, J["wrist_" + s] - (J["wrist_" + s] - J["elbow_" + s]) * 0.06, ext, 0.046 * H), 0.016)
        add("leg_" + sl, _sd_capsule(Pp, J["hip_" + s], J["knee_" + s], 0.080 * H), -0.004)
        add("leg_" + sl, _sd_capsule(Pp, J["knee_" + s], J["ankle_" + s], 0.062 * H), -0.004)
        fdir = J["ankle_" + s] - J["knee_" + s]
        fn = fdir / max(np.linalg.norm(fdir), 1e-6)
        # pie: lo que está del tobillo para abajo (hasta 0.075H por debajo) y hasta 0.14H a los costados
        foot = np.maximum(np.abs(Pp[:, 0] - J["ankle_" + s][0]) - 0.14 * H, (J["ankle_" + s][1] - 0.025 * H) - Pp[:, 1])
        add("foot_" + sl, np.where(Pp[:, 1] >= J["ankle_" + s][1] - 0.025 * H, np.maximum(foot, -1.0), 1e9), 0.018)
    # cabeza: elipse alrededor del centro de la cabeza (ancha: sombreros) y todo lo que está sobre los hombros
    hc = (J["head_top"] + J["neck"]) / 2
    hl = float(np.linalg.norm(J["head_top"] - J["neck"]))
    ell = np.sqrt(((Pp[:, 0] - hc[0]) / (0.20 * H)) ** 2 + ((Pp[:, 1] - hc[1]) / (0.62 * hl + 0.01 * H)) ** 2) - 1.0
    add("head", ell * 0.1 * H, 0.0)
    above = (Pp[:, 1] < sh_c[1] - 0.025 * H) & (np.abs(Pp[:, 0] - hc[0]) < 0.24 * H)
    add("head", np.where(above, -0.02 * H, 1e9), 0.0)
    best = np.full(len(Pp), 1e18)
    lab = np.full(len(Pp), -1, np.int8)
    for pid, d in segs:
        up = d < best
        best = np.where(up, d, best)
        lab = np.where(up, pid, lab)
    out = np.full((h, w), -1, np.int8)
    out[ys, xs] = lab
    return out, list(PART_NAMES)


def visible_parts(parts: np.ndarray, names: list, H: float) -> dict:
    """Cuánto se ve de cada parte (píxeles / lo esperable), para saber qué hay que completar por reglas de vestuario."""
    expected = {"head": 0.0120, "torso": 0.0330, "arm_l": 0.0100, "arm_r": 0.0100, "hand_l": 0.0010, "hand_r": 0.0010, "leg_l": 0.0170, "leg_r": 0.0170,
                "foot_l": 0.0020, "foot_r": 0.0020}
    out = {}
    for i, nm in enumerate(names):
        a = float((parts == i).sum())
        out[nm] = round(min(1.0, a / max(1.0, expected[nm] * H * H)), 3)
    return out
