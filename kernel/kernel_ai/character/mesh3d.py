"""Modelo 3D a partir de tu personaje: cada pieza del títere se «infla» según su silueta (con la vista de costado para la profundidad y la de
espalda para la parte de atrás, si las subiste), con su textura, su esqueleto y un renderizador propio con z-buffer (NumPy).

Coordenadas: x a la derecha, y hacia ABAJO (como la imagen), z hacia quien mira."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

from ..vision import color
from .rig import BONES, PARENT, body_height

DEPTH = {"head": 0.95, "torso": 0.72, "back": 0.22}       # profundidad respecto del ancho de cada pieza (lo demás, 0.95)
CHAIN = ("torso", "head", "upperarm_L", "forearm_L", "upperarm_R", "forearm_R", "thigh_L", "shin_L", "thigh_R", "shin_R")


@dataclass
class MeshPart:
    name: str
    verts: np.ndarray                    # (V,3) en reposo
    uvs: np.ndarray                      # (V,2) en [0,1] de la textura
    normals: np.ndarray                  # (V,3)
    tris_front: np.ndarray               # (T,3)
    tris_back: np.ndarray
    front: np.ndarray                    # float32 HxWx4
    back: np.ndarray
    soft: float = 0.0
    metal: float = 0.0                   # brillo de la superficie (materiales rígidos)
    relieve: np.ndarray | None = None    # float32 HxWx3 (mapa de normales RGB en [0,1], mismo UV que `front`); None = sin mapa


@dataclass
class Model:
    parts: list
    joints: dict
    width: int
    height: int
    body: float
    center: tuple                        # eje vertical para girar la cámara (x, z)
    notes: list = field(default_factory=list)
    attach: dict = field(default_factory=dict)   # pieza (ropa, equipo) -> hueso del que cuelga; vacío = cada pieza es su propio hueso


# ---------------------------------------------------------------------------------------------- construcción
def side_profile(analysis, samples: int = 64):
    """Medio ancho (en alturas de cuerpo) de una vista de costado a cada altura relativa 0 (coronilla) … 1 (pies)."""
    m = analysis.mask > 0.5
    ys, xs = np.nonzero(m)
    if not len(ys):
        return None
    y0, y1 = ys.min(), ys.max()
    body = max(1.0, y1 - y0)
    edt_rows = []
    for t in np.linspace(0, 1, samples):
        y = int(round(y0 + t * body))
        cols = np.nonzero(m[min(y, m.shape[0] - 1)])[0]
        if not len(cols):
            edt_rows.append(0.0)
            continue
        splits = np.split(cols, np.nonzero(np.diff(cols) > 1)[0] + 1)
        widest = max(splits, key=len)
        edt_rows.append(len(widest) / 2 / body)
    return ndi.gaussian_filter1d(np.asarray(edt_rows, np.float32), 1.0)


def _grid_mesh(mask: np.ndarray, depth: np.ndarray, step: int):
    """Malla de la pieza: rejilla sobre la silueta; los nodos de afuera se arriman al borde. -> (xy, z, tris)."""
    h, w = mask.shape
    xs = np.unique(np.append(np.arange(0, w - 1, step), w - 1))
    ys = np.unique(np.append(np.arange(0, h - 1, step), h - 1))
    inside = mask[np.ix_(ys, xs)]
    cells = inside[:-1, :-1] | inside[1:, :-1] | inside[:-1, 1:] | inside[1:, 1:]
    if not cells.any():
        return None
    used = np.zeros((len(ys), len(xs)), bool)
    cy, cx = np.nonzero(cells)
    for dy, dx in ((0, 0), (0, 1), (1, 0), (1, 1)):
        used[cy + dy, cx + dx] = True
    index = -np.ones((len(ys), len(xs)), np.int64)
    uy, ux = np.nonzero(used)
    index[uy, ux] = np.arange(len(uy))
    px = xs[ux].astype(np.float32)
    py = ys[uy].astype(np.float32)
    # arrimar al borde los nodos de afuera
    _d, (iy, ix) = ndi.distance_transform_edt(~mask, return_indices=True)
    out = ~mask[ys[uy], xs[ux]]
    px[out] = ix[ys[uy][out], xs[ux][out]]
    py[out] = iy[ys[uy][out], xs[ux][out]]
    z = depth[np.clip(py.astype(int), 0, h - 1), np.clip(px.astype(int), 0, w - 1)].copy()
    z[out] = 0.0
    a, b, c, d = index[cy, cx], index[cy, cx + 1], index[cy + 1, cx + 1], index[cy + 1, cx]
    tris = np.concatenate([np.stack([a, d, b], 1), np.stack([b, d, c], 1)])
    return np.stack([px, py], 1), z, tris


def _depth_field(mask: np.ndarray, factor: float, limit: float | None = None):
    """Sección redonda: z = sqrt(d·(2R − d)), con R = el radio local de la pieza."""
    padded = np.pad(mask, 1)
    d = ndi.distance_transform_edt(padded)[1:-1, 1:-1].astype(np.float32)
    rmax = float(d.max()) if d.size else 1.0
    size = int(max(3, rmax * 1.6)) | 1
    local = ndi.maximum_filter(d, size)
    local = ndi.gaussian_filter(local, max(1.0, rmax * 0.25))
    local = np.maximum(local, d)
    z = np.sqrt(np.clip(d * (2 * local - d), 0, None)) * factor
    if limit is not None:
        z = np.minimum(z, limit)
    return ndi.gaussian_filter(z, 1.0) * (d > 0)


def _hair_color(rgb, alpha):
    ys, _xs = np.nonzero(alpha > 0.9)
    if not len(ys):
        return np.array([0.4, 0.3, 0.2], np.float32)
    top = ys.min() + (ys.max() - ys.min()) * 0.22
    sel = (alpha > 0.9) & (np.arange(alpha.shape[0])[:, None] <= top)
    return np.median(rgb[sel], axis=0).astype(np.float32)


def _back_texture(part_name: str, rgba: np.ndarray, skin, back_part=None) -> np.ndarray:
    """Textura de la parte de atrás: de tu vista de espalda si existe; si no, estimada a partir del frente."""
    h, w = rgba.shape[:2]
    if back_part is not None:
        im = Image.fromarray((np.clip(back_part, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA").transpose(Image.FLIP_LEFT_RIGHT)
        arr = np.asarray(im.resize((w, h), Image.LANCZOS), np.float32) / 255.0
        return np.dstack([arr[..., :3], np.maximum(arr[..., 3], rgba[..., 3])]).astype(np.float32)
    rgb, a = rgba[..., :3].copy(), rgba[..., 3]
    solid = a > 0.5
    if not solid.any():
        return rgba
    if part_name == "head":
        hair = _hair_color(rgb, a)
        lab = color.rgb_to_oklab(rgb)
        lh = color.rgb_to_oklab(hair[None, None])[0, 0]
        # desde atrás no se ven cara ni rasgos: todo eso es pelo (con la luz de cada zona)
        features = solid & (100 * np.linalg.norm(lab - lh, axis=-1) > 12)
        shade = ndi.gaussian_filter(lab[..., 0], max(1.0, w * 0.05))
        base = float(np.median(shade[solid])) or 0.5
        k = np.clip(0.55 + 0.45 * shade / base, 0.7, 1.2)[..., None]
        fill = np.clip(hair[None, None] * k, 0, 1)
        soft = np.clip(ndi.gaussian_filter(features.astype(np.float32), 2.0) * 1.5, 0, 1)[..., None]
        rgb = rgb * (1 - soft) + fill * soft
    else:
        size = max(3, int(min(h, w) * 0.09)) | 1
        smooth = np.stack([ndi.median_filter(rgb[..., i], size) for i in range(3)], -1)
        rgb = np.where(solid[..., None], smooth * 0.94, rgb)
    return np.dstack([rgb, a]).astype(np.float32)


def prepare_texture(tex: np.ndarray, grow: int = 2, rim: int = 3) -> np.ndarray:
    """Textura lista para envolver: se limpia el borde que quedó mezclado con un fondo claro (de costado se veía como una franja gris) y el color y la
    opacidad se estiran unos píxeles hacia afuera, así no quedan agujeros ni halos en la unión entre adelante y atrás."""
    a = tex[..., 3]
    solid = a > 0.5
    if not solid.any():
        return tex.astype(np.float32)
    own = tex[..., :3].copy()
    core = ndi.binary_erosion(solid, iterations=rim)
    if core.sum() >= 0.3 * solid.sum():                        # en partes muy finas no queda interior del que tomar el color
        _d, (iy, ix) = ndi.distance_transform_edt(~core, return_indices=True)
        inner = own[iy, ix]
        halo = solid & ~core & (color.rgb_to_oklab(own)[..., 0] - color.rgb_to_oklab(inner)[..., 0] > 0.08)     # solo lo más claro: una línea oscura se queda
        own[halo] = inner[halo]
    _d, idx = ndi.distance_transform_edt(~solid, return_indices=True)
    rgb = np.where(solid[..., None], own, own[idx[0], idx[1]])
    alpha = np.maximum(a, ndi.binary_dilation(solid, iterations=grow).astype(np.float32))
    return np.dstack([rgb, alpha]).astype(np.float32)


def build(puppet, *, textures: dict | None = None, side=None, back=None, step: int | None = None, metal_parts=(), profile=None) -> Model:
    """puppet: el títere de la imagen principal; textures: las de materiales/estados; side/back: análisis de otras vistas;
    profile: grosor por altura tomado de un personaje parecido (solo si no hay vista de costado propia)."""
    textures = textures or {}
    body = body_height(puppet.joints)
    step = step or max(2, int(round(body / 150)))
    if side is not None:
        profile = side_profile(side)
    elif profile is not None:
        profile = np.asarray(profile, np.float32)
    top, feet = puppet.joints["head_top"][1], max(puppet.joints["ankle_L"][1], puppet.joints["ankle_R"][1]) + body * 0.04
    torso = puppet.part("torso")
    torso_depth = 0.12 * body
    notes = []
    if torso is not None:
        _rgb, ta = torso.arrays()
        torso_depth = float(_depth_field(ta > 0.5, DEPTH["torso"]).max())
    if profile is not None:
        notes.append("profundidad medida en tu vista de costado" if side is not None else "grosor tomado de un personaje parecido")
        mid = np.clip(((puppet.joints["neck"][1] + puppet.joints["pelvis"][1]) / 2 - top) / max(1.0, feet - top), 0, 1)
        torso_depth = float(profile[int(mid * (len(profile) - 1))] * body)
    if back is not None:
        notes.append("parte de atrás tomada de tu vista de espalda")
    parts = []
    skin = puppet.face.get("skin") if puppet.face else None
    for p in puppet.parts:
        rgba = np.asarray(textures.get(p.name, p.image), np.float32) / 255.0
        mask = rgba[..., 3] > 0.45
        if mask.sum() < 20:
            continue
        factor = DEPTH.get(p.name, 0.95)
        limit = None
        if profile is not None and p.name in ("head", "torso"):
            ys = np.arange(mask.shape[0]) + p.origin[1]
            t = np.clip((ys - top) / max(1.0, feet - top), 0, 1)
            limit = (profile[(t * (len(profile) - 1)).astype(int)] * body)[:, None]
            limit = np.repeat(limit, mask.shape[1], 1)
            factor = 1.6                                  # el perfil manda; la forma redonda solo redondea los bordes
        depth = _depth_field(mask, factor, limit)
        mesh = _grid_mesh(mask, depth, step)
        if mesh is None:
            continue
        xy, z, tris = mesh
        n = len(xy)
        gy, gx = np.gradient(ndi.gaussian_filter(depth, 1.5))
        iy = np.clip(xy[:, 1].astype(int), 0, mask.shape[0] - 1)
        ix = np.clip(xy[:, 0].astype(int), 0, mask.shape[1] - 1)
        fx, fy = gx[iy, ix], gy[iy, ix]
        offset = _z_offset(p.name, torso_depth, puppet)
        front_v = np.stack([xy[:, 0] + p.origin[0], xy[:, 1] + p.origin[1], z + offset], 1)
        back_v = np.stack([xy[:, 0] + p.origin[0], xy[:, 1] + p.origin[1], -z + offset], 1)
        nf = np.stack([-fx, -fy, np.ones(n)], 1)
        nb = np.stack([-fx, -fy, -np.ones(n)], 1)
        normals = np.concatenate([nf, nb]).astype(np.float32)
        normals /= np.linalg.norm(normals, axis=1, keepdims=True)
        uv = np.stack([(xy[:, 0] + 0.5) / mask.shape[1], (xy[:, 1] + 0.5) / mask.shape[0]], 1)
        back_src = None
        if back is not None:
            mirrored = p.name.replace("_L", "_X").replace("_R", "_L").replace("_X", "_R")
            other = back.puppet.part(mirrored) if back.puppet else None
            if other is not None:
                back_src = np.asarray(other.image, np.float32) / 255.0
        parts.append(MeshPart(p.name, np.concatenate([front_v, back_v]).astype(np.float32), np.concatenate([uv, uv]).astype(np.float32),
                              normals, tris.astype(np.int32), (tris[:, ::-1] + n).astype(np.int32), prepare_texture(rgba.astype(np.float32)),
                              prepare_texture(_back_texture(p.name, rgba.astype(np.float32), skin, back_src)), p.soft,
                              1.0 if p.name in metal_parts else 0.0))
    J = puppet.joints
    center = ((J["pelvis"][0] + J["neck"][0]) / 2, 0.0)
    return Model(parts, J, puppet.width, puppet.height, body, center, notes)


def _z_offset(name, torso_depth, puppet):
    """Profundidad de cada pieza en reposo: así, de frente, se tapan entre sí igual que en tu imagen."""
    r = puppet.radii.get(name, torso_depth * 0.3)
    if "arm" in name:
        return torso_depth * 0.55 + r * 0.3
    if name.startswith(("thigh", "shin")):
        return -torso_depth * 0.18
    if name == "head":
        return torso_depth * 0.12
    if name == "back":
        return -torso_depth * 1.15
    return 0.0


# ---------------------------------------------------------------------------------------------- esqueleto en 3D
def _rz(d):
    c, s = math.cos(d), math.sin(d)
    return np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]], np.float64)


def _rx(p):
    c, s = math.cos(p), math.sin(p)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]], np.float64)


def _down(a, b):
    return math.atan2(b[0] - a[0], b[1] - a[1])


def pitches(pose_deg: dict) -> dict:
    """Balanceo hacia adelante/atrás: el explícito de la pose o, si solo hay «acortamiento», el ángulo que lo produce."""
    out = dict(pose_deg.get("pitch") or {})
    for bone, k in (pose_deg.get("scale") or {}).items():
        if bone not in out and bone != "torso" and k < 0.999:
            sign = 1 if bone.startswith(("thigh", "upperarm", "forearm")) else -0.6
            out[bone] = math.degrees(math.acos(max(0.3, min(1.0, k)))) * sign
    return out


def matrices(model: Model, pose_deg: dict) -> dict:
    """{pieza: (R 3x3, t)} tal que punto_en_pose = R @ punto_en_reposo + t."""
    J = model.joints
    H = model.body
    angles = pose_deg.get("angles", {})
    lean = pose_deg.get("lean", 0.0)
    head = pose_deg.get("head", 0.0)
    swing = pitches(pose_deg)
    rx, ry = pose_deg.get("root", (0.0, 0.0))
    root = np.array([rx * H, ry * H, 0.0])
    T = {}
    for bone in CHAIN:
        a, b = BONES[bone]
        rest = _down(J[a], J[b])
        if bone == "torso":
            target = math.pi - math.radians(lean)
        elif bone == "head":
            target = math.pi - math.radians(lean) - math.radians(head)
        else:
            target = math.radians(angles[bone]) if bone in angles else rest
        delta = (target - rest + math.pi) % (2 * math.pi) - math.pi
        R = _rx(math.radians(swing.get(bone, 0.0))) @ _rz(delta)
        if bone == "torso":
            pivot = np.array([J["pelvis"][0], J["pelvis"][1], 0.0])
            world = pivot + root
        else:
            pivot = np.array([J[a][0], J[a][1], 0.0])
            PR, Pt = T[PARENT[bone]] if PARENT.get(bone) in T else T["torso"]
            world = PR @ pivot + Pt
        T[bone] = (R, world - R @ pivot)
    T["back"] = T["torso"]
    return T


def joints_posed(model: Model, T: dict) -> dict:
    out = {}
    for bone, (a, b) in BONES.items():
        R, t = T[bone]
        for name in (a, b):
            p = R @ np.array([model.joints[name][0], model.joints[name][1], 0.0]) + t
            if name not in out or bone != "torso":
                out[name] = p
    R, t = T["torso"]
    out["pelvis"] = R @ np.array([*model.joints["pelvis"], 0.0]) + t
    return out


# ---------------------------------------------------------------------------------------------- renderizador
def view_matrix(yaw: float, pitch: float = 0.0):
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    ry = np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]], np.float64)
    return _rx(math.radians(pitch)) @ ry


def project(model: Model, P: np.ndarray, V: np.ndarray, ground: float):
    """Cámara ortográfica que gira alrededor del eje vertical del personaje (y del piso al inclinarse)."""
    c = np.array([model.center[0], ground, model.center[1]])
    return (P - c) @ V.T + c


def _fragments(screen, z, tris, W, H, max_candidates=1_200_000):
    """Genera los fragmentos de los triángulos por tandas: (pixel, z, triángulo, w1, w2)."""
    p = screen[tris]                                     # (T,3,2)
    x0 = np.clip(np.floor(p[:, :, 0].min(1)).astype(np.int64), 0, W)
    x1 = np.clip(np.ceil(p[:, :, 0].max(1)).astype(np.int64), 0, W)
    y0 = np.clip(np.floor(p[:, :, 1].min(1)).astype(np.int64), 0, H)
    y1 = np.clip(np.ceil(p[:, :, 1].max(1)).astype(np.int64), 0, H)
    e1 = p[:, 1] - p[:, 0]
    e2 = p[:, 2] - p[:, 0]
    area = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]
    keep = np.nonzero((np.abs(area) > 1e-9) & (x1 > x0) & (y1 > y0))[0]
    if not len(keep):
        return
    counts = (x1 - x0)[keep] * (y1 - y0)[keep]
    start = 0
    cum = np.cumsum(counts)
    while start < len(keep):
        base = cum[start - 1] if start else 0
        stop = int(np.searchsorted(cum, base + max_candidates, "right"))
        stop = max(stop, start + 1)
        ids = keep[start:stop]
        n = counts[start:stop]
        tri = np.repeat(ids, n)
        k = np.arange(int(n.sum())) - np.repeat(np.cumsum(n) - n, n)
        width = (x1 - x0)[tri]
        px = x0[tri] + k % width
        py = y0[tri] + k // width
        dx = px + 0.5 - p[tri, 0, 0]
        dy = py + 0.5 - p[tri, 0, 1]
        a = area[tri]
        w1 = (dx * e2[tri, 1] - dy * e2[tri, 0]) / a
        w2 = (e1[tri, 0] * dy - e1[tri, 1] * dx) / a
        ok = (w1 >= -1e-4) & (w2 >= -1e-4) & (w1 + w2 <= 1 + 1e-4)
        tri, px, py, w1, w2 = tri[ok], px[ok], py[ok], w1[ok], w2[ok]
        zt = z[tris[tri]]
        zf = zt[:, 0] * (1 - w1 - w2) + zt[:, 1] * w1 + zt[:, 2] * w2
        yield py * W + px, zf, tri, w1, w2
        start = stop


def _sample(tex, uv):
    h, w = tex.shape[:2]
    x = np.clip(uv[:, 0] * w - 0.5, 0, w - 1.001)
    y = np.clip(uv[:, 1] * h - 0.5, 0, h - 1.001)
    x0, y0 = x.astype(np.int64), y.astype(np.int64)
    fx, fy = (x - x0)[:, None], (y - y0)[:, None]
    x1, y1 = np.minimum(x0 + 1, w - 1), np.minimum(y0 + 1, h - 1)
    # el color se mezcla pesado por el alfa (así el borde no se oscurece)
    out = 0
    weight = 0
    for xi, yi, k in ((x0, y0, (1 - fx) * (1 - fy)), (x1, y0, fx * (1 - fy)), (x0, y1, (1 - fx) * fy), (x1, y1, fx * fy)):
        t = tex[yi, xi]
        a = t[:, 3:4]
        out = out + t[:, :3] * a * k
        weight = weight + a * k
    return out / np.maximum(weight, 1e-6), weight[:, 0]


LIGHT = np.array([-0.45, -0.6, 0.66])
LIGHT = LIGHT / np.linalg.norm(LIGHT)


def _shade(albedo, normals, mode, metal):
    ndl = np.clip(normals @ LIGHT, 0, 1)[:, None]
    facing = np.clip(normals[:, 2:3], 0, 1)
    if mode == "3d2d":                                   # tu arte manda: solo un volumen suave
        out = albedo * (0.9 + 0.16 * ndl)
    else:
        half = LIGHT + np.array([0.0, 0.0, 1.0])
        half /= np.linalg.norm(half)
        spec = np.clip(normals @ half, 0, 1)[:, None] ** 36
        out = albedo * (0.62 + 0.55 * ndl) + spec * 0.16 + (1 - facing) ** 3 * 0.08
    if metal:
        half = LIGHT + np.array([0.0, 0.0, 1.0])
        half /= np.linalg.norm(half)
        spec = np.clip(normals @ half, 0, 1)[:, None] ** 60
        band = np.clip(normals @ np.array([0.7, -0.1, 0.7]), 0, 1)[:, None] ** 24
        out = out + spec * 0.55 + band * 0.25
    return np.clip(out, 0, 1)


def render(model: Model, T: dict, *, size: tuple, offset=(0.0, 0.0), yaw: float = 0.0, pitch: float = 0.0, mode: str = "3d2d",
           sway: float = 0.0, supersample: int = 2, zoom: float = 1.0, check=None):
    """-> (rgb float32 HxWx3, alfa HxW) del modelo en la pose T. size=(ancho, alto) de salida; offset suma a las coordenadas y
    zoom escala el resultado."""
    W, H = size[0] * supersample, size[1] * supersample
    zbuf = np.full(W * H, -np.inf, np.float32)
    rgb = np.zeros((W * H, 3), np.float32)
    hit = np.zeros(W * H, bool)
    V = view_matrix(yaw, pitch)
    ground = max(model.joints["ankle_L"][1], model.joints["ankle_R"][1])
    # al girar, los costados de la parte de adelante toman la textura de atrás (si no, la cara se estira hasta la sien)
    side_k = float(np.clip((abs(math.sin(math.radians(yaw))) - 0.2) * 1.8, 0.0, 1.0))
    for part in model.parts:
        if check:
            check()
        verts = part.verts.astype(np.float64)
        if part.soft and abs(sway) > 1e-3:
            ys = verts[:, 1]
            t = np.clip((ys - ys.min()) / max(1.0, ys.max() - ys.min()), 0, 1)
            verts = verts.copy()
            verts[:, 0] += sway * part.soft * t ** 1.6
        R, t = T.get(part.name, T["torso"])
        P = project(model, verts @ R.T + t, V, ground)
        screen = ((P[:, :2] + np.asarray(offset)) * zoom * supersample).astype(np.float64)
        depth = P[:, 2].astype(np.float32)
        normals = (part.normals @ (V @ R).T).astype(np.float32)
        for tris, tex, other in ((part.tris_front, part.front, part.back), (part.tris_back, part.back, None)):
            for lin, zf, tri, w1, w2 in _fragments(screen, depth, tris, W, H):
                front = zf > zbuf[lin]
                if not front.any():
                    continue
                lin, zf, tri, w1, w2 = lin[front], zf[front], tri[front], w1[front], w2[front]
                order = np.argsort(zf, kind="stable")                  # el más cercano queda último y gana
                lin, zf, tri, w1, w2 = lin[order], zf[order], tri[order], w1[order], w2[order]
                last = np.ones(len(lin), bool)
                by_pixel = np.argsort(lin, kind="stable")
                same = lin[by_pixel][1:] == lin[by_pixel][:-1]
                last[by_pixel[:-1][same]] = False
                lin, zf, tri, w1, w2 = lin[last], zf[last], tri[last], w1[last], w2[last]
                bary = np.stack([1 - w1 - w2, w1, w2], 1)[:, :, None]
                idx = tris[tri]
                uv = (part.uvs[idx] * bary).sum(1)
                col, alpha = _sample(tex, uv)
                if other is not None and side_k > 0:
                    nz = (part.normals[idx, 2] * bary[:, :, 0]).sum(1)
                    w = (np.clip((0.55 - nz) / 0.35, 0, 1) * side_k)[:, None]
                    col = col * (1 - w) + _sample(other, uv)[0] * w
                solid = alpha > 0.5
                if not solid.any():
                    continue
                lin, zf, idx, bary, col = lin[solid], zf[solid], idx[solid], bary[solid], col[solid]
                nrm = (normals[idx] * bary).sum(1)
                nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-6)
                rgb[lin] = _shade(col, nrm, mode, part.metal)
                zbuf[lin] = zf
                hit[lin] = True
    rgb = rgb.reshape(H, W, 3)
    a = hit.reshape(H, W).astype(np.float32)
    if supersample > 1:
        k = supersample
        h, w = H // k, W // k
        a4 = a.reshape(h, k, w, k).mean((1, 3))
        c = (rgb * a[..., None]).reshape(h, k, w, k, 3).sum((1, 3))
        rgb = c / np.maximum(a.reshape(h, k, w, k).sum((1, 3))[..., None], 1e-6)
        a = a4
    return rgb.astype(np.float32), a.astype(np.float32)


def outline(rgb, alpha, color_rgb, width: int):
    """Línea de contorno (cuando el estilo original la tiene)."""
    m = alpha > 0.5
    ring = ndi.binary_dilation(m, iterations=max(1, width)) & ~m
    out = rgb.copy()
    out[ring] = color_rgb
    a = alpha.copy()
    a[ring] = 1.0
    return out, a


def wireframe(model: Model, size, offset, yaw=25.0) -> Image.Image:
    """La malla dibujada (para el procedimiento): caras sombreadas y sus aristas."""
    from PIL import ImageDraw

    k = 2
    im = Image.new("RGB", (size[0] * k, size[1] * k), (246, 245, 241))
    d = ImageDraw.Draw(im)
    V = view_matrix(yaw)
    ground = max(model.joints["ankle_L"][1], model.joints["ankle_R"][1])
    T = matrices(model, {"angles": {}, "root": (0, 0)})
    faces = []
    for part in model.parts:
        R, t = T.get(part.name, T["torso"])
        P = project(model, part.verts.astype(np.float64) @ R.T + t, V, ground)
        nrm = part.normals.astype(np.float64) @ (V @ R).T
        for tris in (part.tris_front, part.tris_back):
            z = P[tris, 2].mean(1)
            n = nrm[tris].mean(1)
            for i in np.nonzero(n[:, 2] > 0.0)[0]:
                faces.append((float(z[i]), (P[tris[i], :2] + np.asarray(offset)) * k, float(np.clip(n[i] @ LIGHT, 0, 1))))
    for _z, pts, lit in sorted(faces, key=lambda f: f[0]):
        shade = int(150 + 90 * lit)
        d.polygon([tuple(q) for q in pts], fill=(shade - 18, shade - 6, shade + 12), outline=(58, 82, 128))
    return im.resize(size, Image.LANCZOS)
