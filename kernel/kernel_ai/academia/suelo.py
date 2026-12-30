"""La sombra de contacto acompaña a los pies.

En la referencia la sombra está pintada en el piso; si el personaje se mueve y queda ahí, delata un recorte pegado. Acá se busca esa sombra en el
propio dibujo del piso (solo junto a los pies: si no hay, no se inventa), se la borra de la textura y se vuelve a oscurecer el piso bajo los pies de
cada pose, con la misma intensidad y tamaño."""
from __future__ import annotations

import numpy as np
from scipy import ndimage as ndi

from . import posar
from .tresde import raster as R


def _reflejo(i: np.ndarray, n: int) -> np.ndarray:
    """A qué fila o columna original corresponde un índice del relleno espejado (np.pad "reflect")."""
    if n < 2:
        return np.zeros_like(i)
    r = np.mod(i, 2 * n - 2)
    return np.where(r >= n, 2 * n - 2 - r, r)


def _lum(rgb: np.ndarray) -> np.ndarray:
    return rgb[..., 0] * 0.299 + rgb[..., 1] * 0.587 + rgb[..., 2] * 0.114


def _pies(mallas: list, marcas: dict) -> list:
    """[(x, z, altura sobre el piso)] de cada pie: el centro de lo más bajo de cada pierna y la altura a la que quedó."""
    cuerpo = [m.V for m in mallas if "bi" in m.extra]
    V = np.concatenate(cuerpo)
    piso = float(np.percentile(V[:, 1], 0.2))
    out = []
    for lado, otro in (("tobillo_i", "tobillo_d"), ("tobillo_d", "tobillo_i")):
        t, u = marcas[lado], marcas[otro]
        d_t = np.hypot(V[:, 0] - t[0], V[:, 2] - t[2])
        cerca = V[(d_t < 2.5) & (d_t <= np.hypot(V[:, 0] - u[0], V[:, 2] - u[2])) & (V[:, 1] < t[1] + 0.2)]
        if not len(cerca):
            out.append((float(t[0]), float(t[2]), float(t[1] - piso)))
            continue
        base = float(cerca[:, 1].min())
        suela = cerca[cerca[:, 1] < base + 0.6]
        out.append((float(np.median(suela[:, 0])), float(np.median(suela[:, 2])), base))
    return out


def preparar(esc) -> dict | None:
    """-> {"tex": textura del piso sin la sombra, "fuerza", "rx", "rz", "base"} o None si la escena no tiene piso."""
    piso = next((m for m in esc.mallas if m.nombre == "piso"), None)
    if piso is None:
        return None
    tex = piso.tex.copy()
    H, W = tex.shape[:2]
    w, h = esc.cam.size
    margen = max(w, h)
    union = int(np.floor(float(piso.UV[:, 1].min()) * H))                 # fila de la textura donde empieza el piso
    v0, v1 = union + 2, min(H, margen + h)                               # el piso que se ve en la referencia
    marcas = posar.marcas(esc)
    pies = _pies(esc.mallas, marcas)
    out = {"tex": tex, "fuerza": 0.0, "rx": 0.0, "rz": 0.0, "base": float(min(p[2] for p in pies))}
    if v1 - v0 < 6:
        return out
    lum = ndi.gaussian_filter(_lum(tex[v0:v1, :, :3].astype(np.float32)), 1.0)
    nivel = np.percentile(lum, 72, axis=1, keepdims=True)                 # el piso iluminado de esa fila
    nivel = ndi.median_filter(nivel, size=(9, 1))
    oscuro = (nivel - lum) > np.maximum(5.0, 0.07 * nivel)
    oscuro = ndi.binary_opening(oscuro, iterations=1)
    uv, _z = esc.cam.proyectar(np.array([[x, base, z] for x, z, base in pies]))
    comp, _n = ndi.label(oscuro)
    sombra = np.zeros_like(oscuro)
    contacto = []                                                       # píxeles (en la imagen) de la sombra junto a los pies
    for c, caja in enumerate(ndi.find_objects(comp), start=1):
        q = comp[caja] == c
        if q.sum() < 20 or caja[1].stop - caja[1].start > 0.6 * W:        # una junta o un zócalo que cruza todo no es una sombra
            continue
        ys, xs = np.nonzero(q)
        u = _reflejo(xs + caja[1].start - margen, w)                    # los costados de la textura son copias espejadas
        v = ys + caja[0].start + v0 - margen
        toca = ((uv[:, 0] >= u.min() - 0.03 * w) & (uv[:, 0] <= u.max() + 0.03 * w) &
                (uv[:, 1] >= v.min() - 0.04 * h) & (uv[:, 1] <= v.max() + 0.04 * h))
        if toca.any():
            sombra[caja] |= q
            directo = (xs + caja[1].start >= margen) & (xs + caja[1].start < margen + w)
            contacto += list(zip(u[directo], v[directo]))
    if len(contacto) < 20:
        return out
    fuerza = float(np.percentile(((nivel - lum) / np.maximum(nivel, 1.0))[sombra], 75))     # la del centro, no la del borde suave
    c = np.array(contacto, float)
    medio_u = (np.percentile(c[:, 0], 98) - np.percentile(c[:, 0], 2)) / 2
    medio_v = (np.percentile(c[:, 1], 98) - np.percentile(c[:, 1], 2)) / 2
    cam = esc.cam
    d = cam.dist - float(np.mean([p[1] for p in pies]))
    rx = float(medio_u * d / cam.f)
    altura_ojo = max(cam.y - out["base"], 1.0)
    rz = float(np.clip(medio_v * d * d / (cam.f * altura_ojo), 0.5, 3.0))
    sep_m = abs(pies[0][0] - pies[1][0])
    rx = float(np.clip(rx - sep_m / 2, 0.8, 3.0))
    out.update({"fuerza": float(np.clip(fuerza, 0.0, 0.6)), "rx": rx, "rz": float(min(rz, 1.5 * rx))})
    # borrar la sombra: cada píxel toma el de un punto iluminado de su misma fila (conserva el grano)
    llenar = ndi.binary_dilation(sombra, iterations=4)
    azar = np.random.default_rng(7)
    zona = tex[v0:v1]
    for fila in np.nonzero(llenar.any(1))[0]:
        buenos = np.nonzero(~llenar[fila] & ~oscuro[fila])[0]
        if len(buenos) < 8:
            continue
        malos = np.nonzero(llenar[fila])[0]
        zona[fila, malos] = zona[fila, azar.choice(buenos, len(malos))]
    if H > v1 and v1 - union >= 2:                                      # lo de más abajo repite el piso ya limpio
        tex[v1:] = np.pad(tex[union:v1], ((0, H - v1), (0, 0), (0, 0)), mode="symmetric")[v1 - union:]
    return out


def poner(info: dict | None, mallas: list) -> list:
    """Las mismas mallas con el piso sin la sombra fija."""
    if not info or not info["fuerza"]:
        return mallas
    return [R.Malla(m.V, m.F, m.UV, info["tex"], m.nombre, m.extra) if m.nombre == "piso" else m for m in mallas]


def al_mundo(cam: R.Camara, uv: np.ndarray, z: np.ndarray) -> np.ndarray:
    """Píxeles (n,2) con su profundidad -> puntos del mundo (inversa de `Camara.proyectar`, con giro y subida)."""
    w, h = cam.size
    X = (uv[:, 0] - w / 2) * z / cam.f
    Y = -(uv[:, 1] - h / 2) * z / cam.f
    q = np.stack([X + cam.x, Y + cam.y, cam.dist - z], 1) - np.asarray(cam.pivote)
    if cam.subida:
        c, s = np.cos(cam.subida), np.sin(cam.subida)
        q = q @ np.array([[1, 0, 0], [0, c, -s], [0, s, c]]).T
    if cam.giro:
        c, s = np.cos(-cam.giro), np.sin(-cam.giro)
        q = q @ np.array([[c, 0, -s], [0, 1, 0], [s, 0, c]]).T
    return q + np.asarray(cam.pivote)


def sombrear(img: np.ndarray, buf: dict, cam: R.Camara, mallas: list, info: dict | None, esc_pose) -> np.ndarray:
    """Oscurece el piso bajo los pies de la pose `esc_pose` (usa los identificadores de pieza y la profundidad del propio dibujo)."""
    if not info or not info["fuerza"]:
        return img
    pisos = [i for i, m in enumerate(mallas) if m.nombre in ("piso", "piso_extendido")]
    ys, xs = np.nonzero(np.isin(buf["pieza"], pisos))
    if not len(ys):
        return img
    P = al_mundo(cam, np.stack([xs + 0.5, ys + 0.5], 1), buf["z"][ys, xs])
    nitida = any(mallas[i].extra.get("vecino") for i in pisos)                  # píxel art: sombra de borde neto, como se dibujó
    alfa = np.zeros(len(ys))
    for x, z, base in _pies(esc_pose.mallas, posar.marcas(esc_pose)):
        alto = max(0.0, base - info["base"])
        q = np.sqrt(((P[:, 0] - x) / info["rx"]) ** 2 + ((P[:, 2] - z) / info["rz"]) ** 2)
        t = (q <= 1.0).astype(float) if nitida else np.clip((1.35 - q) / 0.7, 0.0, 1.0)
        alfa = np.maximum(alfa, info["fuerza"] * t * t * (3 - 2 * t) * float(np.clip(1.0 - alto / 3.0, 0.0, 1.0)))
    out = img.copy()
    out[ys, xs] = np.clip(np.rint(out[ys, xs] * (1.0 - alfa[:, None])), 0, 255).astype(np.uint8)
    return out


def dibujar(mallas: list, cam: R.Camara, info: dict | None, esc_pose, *, ss: int = 3, fondo=(0, 0, 0)) -> tuple:
    """Como `raster.dibujar` con buffers, con la sombra en los pies de `esc_pose`."""
    mallas = poner(info, mallas)
    img, buf = R.dibujar(mallas, cam, ss=ss, fondo=fondo, buffers=True)
    return sombrear(img, buf, cam, mallas, info, esc_pose), buf
