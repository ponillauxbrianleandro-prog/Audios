"""Títere 2D: parte la silueta en piezas (una por hueso, más capa de atrás), completa lo que estaba tapado y lo vuelve a armar en cualquier pose.

No inventa dibujo: cada pieza son píxeles de TU imagen; lo tapado se completa con los colores vecinos de la misma pieza."""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

from ..vision import color
from .rig import BONES, PARENT, body_height

Z = {"back": 0, "thigh_L": 4, "shin_L": 5, "thigh_R": 6, "shin_R": 7, "torso": 10, "head": 20,
     "upperarm_L": 24, "forearm_L": 26, "upperarm_R": 25, "forearm_R": 27}
_RADIUS_LIMITS = {"torso": (0.06, 0.2), "head": (0.06, 0.32), "upperarm": (0.018, 0.07), "forearm": (0.016, 0.065),
                  "thigh": (0.025, 0.09), "shin": (0.02, 0.075)}
ALL_PARTS = tuple(Z)


@dataclass
class Part:
    name: str                       # hueso al que sigue («back» sigue al torso)
    image: Image.Image              # RGBA (alfa sin premultiplicar), recortada
    origin: tuple                   # esquina (x, y) del recorte en la imagen original
    z: int
    soft: float = 0.0               # 0 rígida … 1 muy blanda (movimiento secundario)

    def arrays(self):
        a = np.asarray(self.image, np.float32) / 255.0
        return a[..., :3], a[..., 3]


@dataclass
class Puppet:
    width: int
    height: int
    joints: dict
    parts: list
    radii: dict
    face: dict = field(default_factory=dict)

    def part(self, name):
        for p in self.parts:
            if p.name == name:
                return p
        return None

    # ------------------------------------------------------------------ guardar / cargar
    def save(self, folder: Path):
        folder.mkdir(parents=True, exist_ok=True)
        meta = {"schema_version": 1, "width": self.width, "height": self.height, "joints": self.joints, "radii": self.radii, "face": self.face,
                "parts": []}
        for p in self.parts:
            p.image.save(folder / f"{p.name}.png")
            meta["parts"].append({"name": p.name, "origin": list(p.origin), "z": p.z, "soft": p.soft})
        (folder / "puppet.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")

    @staticmethod
    def load(folder: Path) -> "Puppet":
        meta = json.loads((folder / "puppet.json").read_text("utf-8"))
        parts = [Part(p["name"], Image.open(folder / f"{p['name']}.png").convert("RGBA"), tuple(p["origin"]), p["z"], p.get("soft", 0.0))
                 for p in meta["parts"]]
        return Puppet(meta["width"], meta["height"], meta["joints"], parts, meta["radii"], meta.get("face", {}))


# ---------------------------------------------------------------------------------------------- segmentación por partes
def _seg_dist(yy, xx, a, b):
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy + 1e-6
    t = np.clip(((xx - ax) * dx + (yy - ay) * dy) / L2, 0, 1)
    return np.hypot(xx - (ax + t * dx), yy - (ay + t * dy)).astype(np.float32)


def bone_radii(mask, edt, joints, H):
    radii = {}
    h, w = mask.shape
    for bone, (a, b) in BONES.items():
        pa, pb = np.array(joints[a], np.float64), np.array(joints[b], np.float64)
        ts = np.linspace(0.15, 0.85, 15)
        pts = pa[None] + ts[:, None] * (pb - pa)[None]
        vals = [edt[int(y), int(x)] for x, y in pts if 0 <= x < w and 0 <= y < h and mask[int(y), int(x)]]
        key = bone.split("_")[0]
        lo, hi = _RADIUS_LIMITS[key]
        r = float(np.median(vals)) if vals else lo * H
        radii[bone] = float(np.clip(r, lo * H, hi * H))
    # brazos y piernas: simétricos (un lado tapado no queda finito)
    for a, b in (("upperarm_L", "upperarm_R"), ("forearm_L", "forearm_R"), ("thigh_L", "thigh_R"), ("shin_L", "shin_R")):
        m = (radii[a] + radii[b]) / 2
        radii[a] = radii[b] = float(m)
    return radii


def _labels(rgb, m, joints, radii, H):
    h, w = m.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    names = list(BONES)
    D = np.empty((len(names), h, w), np.float32)
    for i, bone in enumerate(names):
        a, b = BONES[bone]
        D[i] = _seg_dist(yy, xx, joints[a], joints[b]) / radii[bone]
    best = D.argmin(0)
    first = D.min(0)
    second = np.partition(D, 1, axis=0)[1]
    # cabeza: todo lo que está por encima de la línea del cuello, cerca del eje (pelo, sombreros, orejas)
    neck, top = np.array(joints["neck"]), np.array(joints["head_top"])
    axis = top - neck
    axis /= np.linalg.norm(axis) + 1e-6
    along = (xx - neck[0]) * axis[0] + (yy - neck[1]) * axis[1]
    across = np.abs((xx - neck[0]) * axis[1] - (yy - neck[1]) * axis[0])
    head_i = names.index("head")
    head_zone = (((along > 0.35 * radii["head"]) | ((along > 0) & (D[head_i] < D[names.index("torso")])))
                 & (across < 1.9 * radii["head"]) & (D[[names.index(n) for n in names if "arm" in n]].min(0) > 1.3))
    best = np.where(head_zone, head_i, best)
    # límites de color: crecer desde los núcleos seguros siguiendo los bordes de la imagen
    lab = color.rgb_to_oklab(rgb)
    grad = np.zeros((h, w), np.float32)
    for c in range(3):
        g = ndi.gaussian_filter(lab[..., c], 0.8)
        grad += ndi.sobel(g, 0) ** 2 + ndi.sobel(g, 1) ** 2
    grad = np.sqrt(grad)
    gimg = np.clip(grad / max(1e-6, float(np.percentile(grad[m], 98))) * 255, 0, 255).astype(np.uint8)
    markers = np.zeros((h, w), np.int16)
    sure = m & (((first < 0.7) & (second > 1.55 * np.maximum(first, 0.05))) | (head_zone & (across < 1.2 * radii["head"])))
    markers[sure] = best[sure] + 1
    markers[~ndi.binary_dilation(m, iterations=1)] = len(names) + 1
    lbl = ndi.watershed_ift(gimg, markers).astype(np.int16) - 1
    lbl[(lbl < 0) | (lbl >= len(names))] = -1
    missing = m & (lbl < 0)
    if missing.any():
        _d, idx = ndi.distance_transform_edt(lbl < 0, return_indices=True)
        lbl = np.where(missing, lbl[idx[0], idx[1]], lbl)
    lbl = np.where(m, lbl, -1)
    # pasada la articulación, el píxel es del hueso siguiente (el muslo no se lleva el pie ni el brazo la mano)
    for upper, lower in (("upperarm_L", "forearm_L"), ("upperarm_R", "forearm_R"), ("thigh_L", "shin_L"), ("thigh_R", "shin_R")):
        for bone, other, beyond in ((upper, lower, True), (lower, upper, False)):
            a, b = (np.array(joints[k], np.float32) for k in BONES[bone])
            d = b - a
            length = float(np.hypot(*d)) + 1e-6
            t = ((xx - a[0]) * d[0] + (yy - a[1]) * d[1]) / (length * length)
            margin = 0.6 * radii[bone] / length
            past = (lbl == names.index(bone)) & ((t > 1 + margin) if beyond else (t < -margin))
            lbl[past] = names.index(other)
    # correcciones: un brazo no se lleva píxeles lejanísimos de su hueso
    for i, bone in enumerate(names):
        if "arm" in bone or "shin" in bone or "thigh" in bone:
            wrong = (lbl == i) & (D[i] > 2.6)
            lbl[wrong] = -2
    lbl[(lbl >= 0) & (first > 3.0) & (lbl != head_i)] = -2
    lbl = _hips(lbl, m, lab, joints, radii, names, D, H, xx, yy)
    return lbl, D, names, first


def _leg_x(joints, side, y):
    hip, knee, ankle = (np.array(joints[f"{k}_{side}"], np.float32) for k in ("hip", "knee", "ankle"))
    a, b = (hip, knee) if y <= knee[1] else (knee, ankle)
    t = np.clip((y - a[1]) / (b[1] - a[1] + 1e-6), 0, 1)
    return a[0] + (b[0] - a[0]) * t


def skirt_rows(m, lab, joints, H):
    """Pollera o túnica: la silueta sigue entera entre las dos piernas y, justo debajo de donde se separan, cambia el color (piel o botas).
    -> (y0, y1, color OKLab de la prenda) o None. Un pantalón no cumple: debajo de la separación sigue siendo pantalón."""
    top = max(0, int(joints["pelvis"][1] - 0.08 * H))
    split = None
    for y in range(top, min(m.shape[0], int(max(joints["knee_L"][1], joints["knee_R"][1]) + 0.15 * H))):
        x0, x1 = sorted((_leg_x(joints, "L", y), _leg_x(joints, "R", y)))
        x0, x1 = int(max(0, x0)), int(min(m.shape[1] - 1, x1))
        if x1 - x0 >= 3 and m[y, x0:x1 + 1].mean() < 0.92:
            split = y
            break
    if split is None or split - top < 0.04 * H:
        return None

    def sample(y, x):
        r = max(1, int(0.008 * H))
        zone = (slice(max(0, y - r), y + r + 1), slice(max(0, int(x) - r), int(x) + r + 1))
        sel = m[zone]
        return np.median(lab[zone][sel], axis=0) if sel.sum() > 3 else None

    above = sample(int(split - 0.025 * H), (_leg_x(joints, "L", split) + _leg_x(joints, "R", split)) / 2)
    if above is None:
        return None
    for side in ("L", "R"):
        below = sample(int(split + 0.035 * H), _leg_x(joints, side, split + 0.035 * H))
        if below is None or 100 * np.linalg.norm(below - above) < 12:
            return None
    return top, split, above


def _hips(lbl, m, lab, joints, radii, names, D, H, xx, yy):
    """El torso no baja por las piernas; una pollera o túnica, en cambio, acompaña al torso y deja las piernas por debajo."""
    torso, thighs = names.index("torso"), [names.index("thigh_L"), names.index("thigh_R")]
    neck, pelvis = np.array(joints["neck"], np.float32), np.array(joints["pelvis"], np.float32)
    d = pelvis - neck
    length = float(np.hypot(*d)) + 1e-6
    t = ((xx - neck[0]) * d[0] + (yy - neck[1]) * d[1]) / (length * length)
    below = (lbl == torso) & (t > 1 + 0.25 * radii["torso"] / length)
    if below.any():
        nearest = np.where(D[thighs[0]] <= D[thighs[1]], thighs[0], thighs[1])
        lbl = np.where(below, nearest, lbl)
    rows = skirt_rows(m, lab, joints, H)
    if rows:                                                  # dentro de la pollera todo (menos brazos y manos) va con el torso
        y0, y1, _color = rows
        band = m & (yy >= y0) & (yy <= y1 + 2)
        legs = np.isin(lbl, thighs + [names.index("shin_L"), names.index("shin_R"), torso, -2])
        lbl = np.where(band & legs, torso, lbl)
    # lo que asoma bajo la pelvis (o bajo el ruedo) con el color de las piernas es de las piernas: si no, al abrirlas quedan muñones
    zone = (lbl == torso) & ((yy > rows[1]) if rows else (t > 1 - 0.15 * radii["torso"] / length))
    legs_px = np.isin(lbl, thighs) & (t > 1 + 0.1 * radii["torso"] / length)
    body_px = (lbl == torso) & (t > 0.45) & (t < 0.85)
    if zone.any() and legs_px.sum() > 30 and body_px.sum() > 30:
        weigh = np.array([0.35, 1.0, 1.0], np.float32)           # la sombra de una tela cambia la luz mucho más que el color
        to_leg = 100 * np.linalg.norm((lab - np.median(lab[legs_px], axis=0)) * weigh, axis=-1)
        to_body = 100 * np.linalg.norm((lab - np.median(lab[body_px], axis=0)) * weigh, axis=-1)
        pants = zone & (to_leg < 14) & (to_leg < 0.6 * to_body)
        nearest = np.where(D[thighs[0]] <= D[thighs[1]], thighs[0], thighs[1])
        lbl = np.where(pants, nearest, lbl)
    return lbl


def _attach_extras(lbl, names, joints, radii, m):
    """Piezas lejos de todos los huesos: lo que toca una mano va con el antebrazo (arma, objeto); lo que toca la cabeza, con ella; el resto
    (capa, cola, pelo largo, falda ancha) queda en la capa de atrás."""
    extra = m & (lbl == -2)
    comp, n = ndi.label(extra, structure=np.ones((3, 3)))
    h, w = m.shape
    yy, xx = np.mgrid[0:h, 0:w]
    back = np.zeros_like(m)
    for k in range(1, n + 1):
        c = comp == k
        touch = ndi.binary_dilation(c, iterations=3)
        target = None
        for side in ("L", "R"):
            wx, wy = joints[f"wrist_{side}"]
            if (touch & ((xx - wx) ** 2 + (yy - wy) ** 2 < (1.8 * radii[f"forearm_{side}"]) ** 2)).any():
                target = names.index(f"forearm_{side}")
                break
        if target is None and (touch & (lbl == names.index("head"))).sum() > 0.5 * (touch & ~c & m).sum():
            target = names.index("head")
        if target is None:
            back |= c
            lbl[c] = -3
        else:
            lbl[c] = target
    return lbl, back


def _clean_labels(lbl, m):
    """Cada pieza queda con sus zonas grandes; los pedacitos sueltos pasan a la pieza vecina con la que más contacto tienen."""
    eight = np.ones((3, 3))
    # lengüetas finas (el borde entre dos piernas que quedó en la pieza equivocada): pasan a la pieza de al lado
    disk = np.array([[0, 1, 1, 1, 0], [1, 1, 1, 1, 1], [1, 1, 1, 1, 1], [1, 1, 1, 1, 1], [0, 1, 1, 1, 0]], bool)
    thin = np.zeros(m.shape, bool)
    for value in [v for v in np.unique(lbl[m]) if v != -1]:
        part = lbl == value
        core = ndi.binary_dilation(ndi.binary_opening(part, structure=disk), structure=disk)
        thin |= part & ~core
    if thin.any():
        solid = m & ~thin & (lbl != -1)
        if solid.any():
            _d, idx = ndi.distance_transform_edt(~solid, return_indices=True)
            lbl = np.where(thin, lbl[idx[0], idx[1]], lbl)
    for value in [v for v in np.unique(lbl[m]) if v != -1]:
        comp, n = ndi.label((lbl == value) & m, structure=eight)
        if n <= 1 and not (value == -3 and (lbl == value).sum() < 0.02 * m.sum()):
            continue
        sizes = ndi.sum(np.ones_like(comp), comp, np.arange(1, n + 1))
        # la capa de atrás solo para piezas grandes de verdad (capa, cola, pelo largo): un trozo chico es parte de su vecino
        keep_min = max(0.25 * sizes.max(), 0.004 * m.sum()) if value != -3 else 0.02 * m.sum()
        slices = ndi.find_objects(comp)
        for k in range(n):
            if sizes[k] >= keep_min:
                continue
            sl = tuple(slice(max(0, sc.start - 2), sc.stop + 2) for sc in slices[k])
            c = comp[sl] == k + 1
            ring = ndi.binary_dilation(c, iterations=2) & ~c & m[sl] & (lbl[sl] != value)
            vals = lbl[sl][ring]
            vals = vals[vals != -1]
            if len(vals):
                uniq, counts = np.unique(vals, return_counts=True)
                view = lbl[sl]
                view[c] = uniq[np.argmax(counts)]
    return lbl


def _foreign(lbl, m, lab, D, names, radii, joints):
    """Por geometría, a un brazo le toca el pelo que tiene detrás, y a la cabeza, las puntas de los hombros; por el color se ve que no son suyos.
    -> (etiquetas corregidas, {pieza: píxeles que tampoco debe llevarse al solapar su articulación})."""
    from scipy.spatial import cKDTree

    yy, xx = np.mgrid[0:m.shape[0], 0:m.shape[1]].astype(np.float32)
    neck, top = np.array(joints["neck"], np.float32), np.array(joints["head_top"], np.float32)
    axis = (top - neck) / (np.hypot(*(top - neck)) + 1e-6)
    along = (xx - neck[0]) * axis[0] + (yy - neck[1]) * axis[1]
    col = lab * np.array([35.0, 100.0, 100.0], np.float32)           # una sombra cambia la luz mucho más que el color

    def distance(sel):
        """Qué tan lejos está el color de cada píxel de los colores de esa zona (los que ocupan al menos el 0,5 % de ella)."""
        pts = col[sel]
        if len(pts) < 60:
            return None
        pts = pts[:: max(1, len(pts) // 3000)]
        out = np.full(m.shape, np.inf, np.float32)
        out[m] = cKDTree(pts).query(col[m], k=[max(1, len(pts) // 200)])[0][:, 0]
        return out

    head, torso = names.index("head"), names.index("torso")
    arms = [names.index(n) for n in ("upperarm_L", "upperarm_R", "forearm_L", "forearm_R")]
    of_head = distance((lbl == head) & (along > 0.5 * radii["head"]))
    not_mine: dict = {}
    if of_head is None:
        return lbl, not_mine
    of_body = None
    for i in [torso] + arms:
        core, near_end = (lbl == i) & (D[i] < 0.6), None
        if i != torso:                                           # la punta de arriba del hueso cae sobre pelo u hombro: no define su color
            a, b = (np.array(joints[k], np.float32) for k in BONES[names[i]])
            t = ((xx - a[0]) * (b[0] - a[0]) + (yy - a[1]) * (b[1] - a[1])) / (float(np.sum((b - a) ** 2)) + 1e-6)
            core, near_end = core & (t > 0.35), t < 0.35
        d = distance(core)
        if d is None:
            continue
        of_body = d if of_body is None else np.minimum(of_body, d)
        if i != torso:
            hair = m & (of_head < 0.6 * d) & (d > 9.0) & ((D[i] > 0.55) | near_end)
            not_mine[names[i]] = hair
            lbl = np.where(hair & (lbl == i), head, lbl)               # ese pelo es de la cabeza: se mueve con ella
    if of_body is not None:
        body = m & (of_body < 0.6 * of_head) & (of_head > 9.0) & (along < 0.15 * radii["head"])
        if body.any():
            not_mine["head"] = body
            near = np.array([torso, names.index("upperarm_L"), names.index("upperarm_R")])
            lbl = np.where(body & (lbl == head), near[D[near].argmin(0)], lbl)
    # ningún píxel se queda sin dueño: una pieza nunca excluye lo que terminó siendo suyo
    return lbl, {name: mask & (lbl != names.index(name)) for name, mask in not_mine.items()}


def _elbows(lbl, joints, radii, names):
    """El codo se corta recto (por la bisectriz de los dos huesos): así ni el brazo ni el antebrazo quedan con dientes del otro al doblarse."""
    yy, xx = np.mgrid[0:lbl.shape[0], 0:lbl.shape[1]].astype(np.float32)
    for side in ("L", "R"):
        s, e, w = (np.array(joints[f"{k}_{side}"], np.float32) for k in ("shoulder", "elbow", "wrist"))
        cut = (e - s) / (np.hypot(*(e - s)) + 1e-6) + (w - e) / (np.hypot(*(w - e)) + 1e-6)
        if np.hypot(*cut) < 0.6:                          # doblado casi del todo: no hay recta que los separe
            continue
        upper, lower = names.index(f"upperarm_{side}"), names.index(f"forearm_{side}")
        reach = 2.2 * max(radii[f"upperarm_{side}"], radii[f"forearm_{side}"])
        near = ((lbl == upper) | (lbl == lower)) & ((xx - e[0]) ** 2 + (yy - e[1]) ** 2 < reach ** 2)
        beyond = (xx - e[0]) * cut[0] + (yy - e[1]) * cut[1] > 0
        lbl = np.where(near, np.where(beyond, lower, upper), lbl)
    return lbl


def _fill_from(source_mask, rgb, target_mask, blur=1.5):
    """Colorea `target_mask` con los píxeles más cercanos de `source_mask` (relleno de lo tapado)."""
    if not source_mask.any() or not target_mask.any():
        return rgb
    _d, idx = ndi.distance_transform_edt(~source_mask, return_indices=True)
    filled = rgb[idx[0], idx[1]]
    if blur:
        filled = np.stack([ndi.gaussian_filter(filled[..., i], blur) for i in range(3)], -1)
    out = rgb.copy()
    out[target_mask] = filled[target_mask]
    return out


def _decontaminate(rgb, soft):
    """Quita el halo del fondo en el borde: los píxeles semitransparentes toman el color del interior más cercano."""
    solid = soft > 0.92
    if not solid.any():
        return rgb
    _d, idx = ndi.distance_transform_edt(~ndi.binary_erosion(solid, iterations=1) if ndi.binary_erosion(solid).any() else ~solid, return_indices=True)
    edge = (soft > 0.01) & ~ndi.binary_erosion(solid, iterations=1)
    out = rgb.copy()
    out[edge] = rgb[idx[0], idx[1]][edge]
    return out


def _disk(shape, center, radius):
    yy, xx = np.ogrid[0:shape[0], 0:shape[1]]
    return (xx - center[0]) ** 2 + (yy - center[1]) ** 2 <= radius * radius


def _polygon(shape, pts):
    from PIL import ImageDraw

    im = Image.new("L", (shape[1], shape[0]), 0)
    ImageDraw.Draw(im).polygon([tuple(map(float, p)) for p in pts], fill=255)
    return np.asarray(im) > 127


def _soft_of(name):
    return {"back": 0.85, "head": 0.08, "torso": 0.05}.get(name, 0.0)


def build(rgb: np.ndarray, mask: np.ndarray, joints: dict, face: dict | None = None) -> Puppet:
    """rgb float32 HxWx3, mask float32 HxW (recorte), joints de rig.detect (píxeles de la imagen)."""
    m = ndi.binary_opening(mask > 0.5) | (mask > 0.9)
    H = body_height(joints)
    edt = ndi.distance_transform_edt(m)
    radii = bone_radii(m, edt, joints, H)
    lbl, D, names, _first = _labels(rgb, m, joints, radii, H)
    lbl, _back = _attach_extras(lbl, names, joints, radii, m)
    lbl = _clean_labels(lbl, m)
    lbl = _elbows(lbl, joints, radii, names)
    lbl, not_mine = _foreign(lbl, m, color.rgb_to_oklab(rgb), D, names, radii, joints)
    back = m & (lbl == -3)
    soft = np.clip(mask, 0, 1)
    rgb = _decontaminate(rgb, soft)
    torso_i = names.index("torso")

    pixels = {n: lbl == i for i, n in enumerate(names)}
    pixels["back"] = back
    textures = {}
    # torso: completar lo que tapan los brazos y la cabeza
    sl, sr, hl, hr = (np.array(joints[k]) for k in ("shoulder_L", "shoulder_R", "hip_L", "hip_R"))
    mid = (sl + sr + hl + hr) / 4
    grow = lambda p: mid + (p - mid) * 1.12  # noqa: E731
    hull = _polygon(m.shape, [grow(sl), grow(sr), grow(hr), grow(hl)])
    for point, side in ((sl, "L"), (sr, "R")):                 # la bola del hombro también es torso: se ve al levantar el brazo
        hull |= _disk(m.shape, point, radii[f"upperarm_{side}"] * 1.1)
    hull &= ndi.binary_dilation(m, iterations=2)
    arm_like = np.isin(lbl, [names.index(n) for n in ("upperarm_L", "upperarm_R", "forearm_L", "forearm_R", "head")])
    hidden_torso = hull & arm_like
    torso_px = pixels["torso"]
    for n in names + ["back"]:
        px = pixels[n]
        if not px.any():
            continue
        tex_rgb = rgb
        extra = np.zeros_like(m)
        if n == "torso" and hidden_torso.any():
            tex_rgb = _fill_from(torso_px, rgb, hidden_torso)
            extra = hidden_torso
        if n.startswith("thigh"):
            a, b = joints[BONES[n][0]], joints[BONES[n][1]]
            yy, xx = np.mgrid[0:m.shape[0], 0:m.shape[1]].astype(np.float32)
            capsule = _seg_dist(yy, xx, a, (a[0] + (b[0] - a[0]) * 0.55, a[1] + (b[1] - a[1]) * 0.55)) <= radii[n] * 0.95
            # puente corto desde la cadera aunque en tu pose haya fondo: al abrir las piernas no queda un hueco bajo el torso
            bridge = _seg_dist(yy, xx, a, (a[0] + (b[0] - a[0]) * 0.35, a[1] + (b[1] - a[1]) * 0.35)) <= radii[n] * 0.8
            joint = _disk(m.shape, a, radii[n] * 1.05) & m
            seam = ndi.binary_dilation(px, iterations=2)           # el borde que comparte con el torso, también con su color
            hidden = ((capsule | joint | seam) & (lbl == torso_i)) | (bridge & ~m)
            if hidden.any():
                tex_rgb = _fill_from(px, tex_rgb, hidden)
                extra = hidden
        px = px | extra
        # solape en la articulación de origen: al rotar no queda un hueco
        if n in BONES and n != "torso" and not n.startswith("thigh"):     # el muslo ya lo tiene, con su propio color
            origin = joints[BONES[n][0]]
            # en la cabeza el solape es solo del ancho del cuello (no se lleva el pecho)
            reach = radii[n] * (1.15 if "arm" in n else 0.4 if n == "head" else 1.05)
            joint = _disk(m.shape, origin, reach) & m
            if n in not_mine:                              # el solape no se lleva lo ajeno (el pelo de atrás rotaría con el brazo)
                joint &= ~not_mine[n]
            px = px | joint
        if n.startswith("upperarm"):                       # punta redondeada en el codo (el antebrazo va encima)
            side = n[-1]
            px = px | (_disk(m.shape, joints[f"elbow_{side}"], radii[n] * 0.95) & (lbl == names.index(f"forearm_{side}")) & m)
        grown = ndi.binary_dilation(px, iterations=2) & (m | extra | ndi.binary_dilation(px & (soft > 0.05), iterations=1))
        if n in not_mine:
            grown &= ~not_mine[n]
        if n == "torso":                                  # el torso va encima de los muslos: no se lleva su borde (ellos solapan por debajo)
            grown &= ~np.isin(lbl, [names.index("thigh_L"), names.index("thigh_R")]) | extra
        alpha = np.where(grown, np.maximum(soft, extra.astype(np.float32)), 0.0)
        alpha = alpha * np.clip(ndi.gaussian_filter(grown.astype(np.float32), 0.6) * 1.6, 0, 1)
        textures[n] = (tex_rgb, alpha)

    parts = []
    for n, (tex_rgb, alpha) in textures.items():
        ys, xs = np.nonzero(alpha > 0.02)
        if len(ys) < 12:
            continue
        x0, x1, y0, y1 = max(0, xs.min() - 2), min(m.shape[1], xs.max() + 3), max(0, ys.min() - 2), min(m.shape[0], ys.max() + 3)
        rgba = np.dstack([tex_rgb[y0:y1, x0:x1], alpha[y0:y1, x0:x1]])
        parts.append(Part(n, Image.fromarray((np.clip(rgba, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA"), (int(x0), int(y0)), Z[n], _soft_of(n)))
    parts.sort(key=lambda p: p.z)
    return Puppet(int(m.shape[1]), int(m.shape[0]), {k: [float(v[0]), float(v[1])] for k, v in joints.items()}, parts,
                  {k: round(v, 2) for k, v in radii.items()}, dict(face or {}))


# ---------------------------------------------------------------------------------------------- cinemática y render
def down_angle(a, b) -> float:
    """Ángulo del segmento a→b medido desde «hacia abajo», positivo hacia la derecha de la imagen (radianes)."""
    return math.atan2(b[0] - a[0], b[1] - a[1])


def _mat(angle, pivot, scale_along=1.0, axis_angle=0.0):
    """Matriz 3x3: escala a lo largo del eje del hueso (acortamiento) y después rota `angle` alrededor de `pivot`."""
    px, py = pivot
    c, s = math.cos(angle), math.sin(angle)
    R = np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]], np.float64)
    if scale_along != 1.0:
        ux, uy = math.sin(axis_angle), math.cos(axis_angle)
        k = scale_along - 1.0
        S = np.array([[1 + k * ux * ux, k * ux * uy, 0], [k * ux * uy, 1 + k * uy * uy, 0], [0, 0, 1]], np.float64)
        R = R @ S
    T = np.array([[1, 0, px], [0, 1, py], [0, 0, 1]], np.float64)
    Ti = np.array([[1, 0, -px], [0, 1, -py], [0, 0, 1]], np.float64)
    return T @ R @ Ti


def transforms(puppet: Puppet, pose: dict) -> dict:
    """pose: {"angles": {hueso: ángulo absoluto objetivo en rad}, "scale": {hueso: factor a lo largo}, "root": (dx, dy) en píxeles}.
    -> {hueso: matriz 3x3 de imagen original a imagen posada}. Cada hueso gira a su ángulo absoluto alrededor de donde quedó su articulación:
    acortar un muslo sube la rodilla pero no deforma la pierna de abajo."""
    J = puppet.joints
    rest = {b: down_angle(J[a], J[c]) for b, (a, c) in BONES.items()}
    target = pose.get("angles", {})
    scales = pose.get("scale", {})
    delta = {}
    for bone in BONES:                                    # los padres están antes que los hijos en BONES
        if target.get(bone) is not None:
            d = target[bone] - rest[bone]
            d = (d + math.pi) % (2 * math.pi) - math.pi
        else:
            d = delta.get(PARENT[bone], 0.0) if PARENT[bone] else 0.0
        delta[bone] = d
    out = {}
    rx, ry = pose.get("root", (0.0, 0.0))
    for bone, (a, _b) in BONES.items():
        parent = PARENT[bone]
        origin = np.array([J[a][0], J[a][1], 1.0])
        if parent:
            where = (out[parent] @ origin)[:2]
        else:
            where = origin[:2] + np.array([rx, ry])
        M = _mat(delta[bone], J[a], scales.get(bone, 1.0), rest[bone])
        shift = where - (M @ origin)[:2]
        out[bone] = np.array([[1, 0, shift[0]], [0, 1, shift[1]], [0, 0, 1]], np.float64) @ M
    out["back"] = out["torso"]
    return out


def joints_posed(puppet: Puppet, T: dict) -> dict:
    out = {}
    for name, p in puppet.joints.items():
        bone = next((b for b, (a, c) in BONES.items() if c == name), None) or next(b for b, (a, c) in BONES.items() if a == name)
        v = T[bone] @ np.array([p[0], p[1], 1.0])
        out[name] = [float(v[0]), float(v[1])]
    return out


def _warp_soft(img: Image.Image, dx_at_bottom: float):
    """Movimiento secundario de piezas blandas: la parte de abajo se atrasa/balancea (desplazamiento creciente con el cuadrado de la altura)."""
    if abs(dx_at_bottom) < 0.4:
        return img
    a = np.asarray(img, np.float32)
    h, w = a.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    off = dx_at_bottom * (yy / max(1, h - 1)) ** 2
    out = np.stack([ndi.map_coordinates(a[..., i], [yy, xx - off], order=1, mode="constant") for i in range(4)], -1)
    return Image.fromarray(np.clip(out + 0.5, 0, 255).astype(np.uint8), "RGBA")


def render(puppet: Puppet, pose: dict, size: tuple | None = None, offset=(0.0, 0.0), textures: dict | None = None, soft_sway: float = 0.0):
    """-> PIL RGBA del personaje posado. `size`/`offset`: lienzo (para que entren brazos levantados). `textures`: piezas modificadas
    (material, estado, cara). `soft_sway`: desplazamiento en píxeles de las piezas blandas."""
    W, H = size or (puppet.width, puppet.height)
    T = transforms(puppet, pose)
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    off = np.array([[1, 0, offset[0]], [0, 1, offset[1]], [0, 0, 1]], np.float64)
    z_order = pose.get("z", {})
    for part in sorted(puppet.parts, key=lambda p: z_order.get(p.name, p.z)):
        img = (textures or {}).get(part.name, part.image)
        if part.soft and soft_sway:
            img = _warp_soft(img, soft_sway * part.soft)
        M = off @ T[part.name if part.name in T else "torso"] @ np.array([[1, 0, part.origin[0]], [0, 1, part.origin[1]], [0, 0, 1]], np.float64)
        Mi = np.linalg.inv(M)
        # solo el rectángulo que ocupa la pieza posada (rápido)
        w, h = img.size
        corners = (M @ np.array([[0, w, w, 0], [0, 0, h, h], [1, 1, 1, 1]], np.float64))[:2]
        bx0, by0 = max(0, int(math.floor(corners[0].min())) - 1), max(0, int(math.floor(corners[1].min())) - 1)
        bx1, by1 = min(W, int(math.ceil(corners[0].max())) + 1), min(H, int(math.ceil(corners[1].max())) + 1)
        if bx1 <= bx0 or by1 <= by0:
            continue
        shift = np.array([[1, 0, bx0], [0, 1, by0], [0, 0, 1]], np.float64)
        A = Mi @ shift
        layer = img.convert("RGBa").transform((bx1 - bx0, by1 - by0), Image.AFFINE, tuple(A[:2].ravel()), resample=Image.BICUBIC)
        canvas.alpha_composite(layer.convert("RGBA"), (bx0, by0))      # transformar premultiplicado evita halos oscuros
    return canvas
