"""Rasterizador propio (NumPy): cámara de agujero, z-buffer, UV con corrección de perspectiva, supermuestreo. Determinista e igual en toda máquina.

Mundo: decímetros, Y arriba, Z hacia la cámara. La cámara está en (x, y, dist) mirando a −Z (puede girar alrededor de un eje vertical)."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np


@dataclass
class Camara:
    f: float
    dist: float
    x: float
    y: float
    size: tuple                              # (ancho, alto) en píxeles
    giro: float = 0.0                        # radianes, alrededor del eje vertical que pasa por `pivote`
    pivote: tuple = (0.0, 0.0, 0.0)
    subida: float = 0.0                      # radianes: la cámara mira un poco desde arriba

    def a_camara(self, P: np.ndarray) -> np.ndarray:
        """Puntos del mundo -> sistema de la cámara (x derecha, y arriba, z = distancia hacia adelante)."""
        P = np.asarray(P, np.float64)
        q = P - np.asarray(self.pivote)
        if self.giro:
            c, s = np.cos(-self.giro), np.sin(-self.giro)
            q = q @ np.array([[c, 0, -s], [0, 1, 0], [s, 0, c]])
        if self.subida:
            c, s = np.cos(self.subida), np.sin(self.subida)
            q = q @ np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
        q = q + np.asarray(self.pivote)
        return np.stack([q[:, 0] - self.x, q[:, 1] - self.y, self.dist - q[:, 2]], 1)

    def proyectar(self, P: np.ndarray) -> tuple:
        """-> (píxeles (n,2), profundidad (n,) positiva)."""
        c = self.a_camara(P)
        z = np.maximum(c[:, 2], 1e-6)
        w, h = self.size
        return np.stack([w / 2 + self.f * c[:, 0] / z, h / 2 - self.f * c[:, 1] / z], 1), z

    def desproyectar(self, uv: np.ndarray, Z: np.ndarray) -> np.ndarray:
        """Píxel + coordenada Z del mundo -> punto del mundo (solo cámara sin giro: la de la referencia)."""
        uv = np.asarray(uv, np.float64)
        d = self.dist - np.asarray(Z, np.float64)
        w, h = self.size
        return np.stack([self.x + (uv[:, 0] - w / 2) * d / self.f, self.y - (uv[:, 1] - h / 2) * d / self.f, np.broadcast_to(Z, d.shape)], 1)

    def a_dict(self) -> dict:
        return {"f": self.f, "dist": self.dist, "x": self.x, "y": self.y, "size": list(self.size), "giro": self.giro, "pivote": list(self.pivote), "subida": self.subida}

    @classmethod
    def de_dict(cls, d: dict) -> "Camara":
        return cls(d["f"], d["dist"], d["x"], d["y"], tuple(d["size"]), d.get("giro", 0.0), tuple(d.get("pivote", (0, 0, 0))), d.get("subida", 0.0))


@dataclass
class Malla:
    V: np.ndarray                            # (n,3)
    F: np.ndarray                            # (m,3)
    UV: np.ndarray                           # (n,2) en [0,1], origen arriba a la izquierda de la textura
    tex: np.ndarray                          # (H,W,4) uint8
    nombre: str = ""
    extra: dict = field(default_factory=dict)


def _fragmentos(tri: np.ndarray, W: int, H: int):
    """Triángulos en pantalla (t,3,2) -> (píxel plano, id de triángulo, baricéntricas) de cada centro de píxel cubierto."""
    xs, ys = tri[..., 0], tri[..., 1]
    x0 = np.clip(np.ceil(xs.min(1) - 0.5), 0, W).astype(np.int64)
    x1 = np.clip(np.floor(xs.max(1) - 0.5) + 1, 0, W).astype(np.int64)
    y0 = np.clip(np.ceil(ys.min(1) - 0.5), 0, H).astype(np.int64)
    y1 = np.clip(np.floor(ys.max(1) - 0.5) + 1, 0, H).astype(np.int64)
    ancho, alto = np.maximum(x1 - x0, 0), np.maximum(y1 - y0, 0)
    vivos = np.nonzero((ancho > 0) & (alto > 0))[0]
    out_p, out_t, out_b = [], [], []
    d = (ys[:, 1] - ys[:, 2]) * (xs[:, 0] - xs[:, 2]) + (xs[:, 2] - xs[:, 1]) * (ys[:, 0] - ys[:, 2])
    lado = np.maximum(ancho, alto)
    for tope in (4, 8, 16, 32, 64, 128, 256, 1 << 20):
        prev = 0 if tope == 4 else tope // 2 if tope < (1 << 20) else 256
        ids = vivos[(lado[vivos] <= tope) & (lado[vivos] > prev)]
        if not len(ids):
            continue
        kx = int(ancho[ids].max())
        ky = int(alto[ids].max())
        por_lote = max(1, 4_000_000 // (kx * ky))
        oy, ox = np.mgrid[0:ky, 0:kx]
        ox, oy = ox.ravel(), oy.ravel()
        for i in range(0, len(ids), por_lote):
            t = ids[i:i + por_lote]
            px = x0[t, None] + ox[None]
            py = y0[t, None] + oy[None]
            dentro_caja = (ox[None] < ancho[t, None]) & (oy[None] < alto[t, None])
            cx, cy = px + 0.5, py + 0.5
            dd = np.where(np.abs(d[t]) < 1e-12, 1e-12, d[t])[:, None]
            l0 = ((ys[t, 1] - ys[t, 2])[:, None] * (cx - xs[t, 2][:, None]) + (xs[t, 2] - xs[t, 1])[:, None] * (cy - ys[t, 2][:, None])) / dd
            l1 = ((ys[t, 2] - ys[t, 0])[:, None] * (cx - xs[t, 2][:, None]) + (xs[t, 0] - xs[t, 2])[:, None] * (cy - ys[t, 2][:, None])) / dd
            l2 = 1.0 - l0 - l1
            eps = -1e-7
            ok = dentro_caja & (l0 >= eps) & (l1 >= eps) & (l2 >= eps) & (np.abs(d[t])[:, None] > 1e-12)
            r, c = np.nonzero(ok)
            out_p.append((py[r, c] * W + px[r, c]).astype(np.int64))
            out_t.append(t[r])
            out_b.append(np.stack([l0[r, c], l1[r, c], l2[r, c]], 1))
    if not out_p:
        return np.zeros(0, np.int64), np.zeros(0, np.int64), np.zeros((0, 3))
    return np.concatenate(out_p), np.concatenate(out_t), np.concatenate(out_b)


def _muestrear(tex: np.ndarray, uv: np.ndarray, vecino: bool = False) -> np.ndarray:
    """Muestreo (n,2) en [0,1] de una textura RGBA: bilineal, o al píxel más cercano (píxel art: nítido y exacto)."""
    h, w = tex.shape[:2]
    if vecino:
        return tex[np.clip(np.floor(uv[:, 1] * h + 1e-6).astype(int), 0, h - 1), np.clip(np.floor(uv[:, 0] * w + 1e-6).astype(int), 0, w - 1)].astype(np.float32)
    x = np.clip(uv[:, 0] * w - 0.5, 0, w - 1)
    y = np.clip(uv[:, 1] * h - 0.5, 0, h - 1)
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    x1, y1 = np.minimum(x0 + 1, w - 1), np.minimum(y0 + 1, h - 1)
    fx, fy = (x - x0)[:, None], (y - y0)[:, None]
    t = tex.astype(np.float32)
    return (t[y0, x0] * (1 - fx) * (1 - fy) + t[y0, x1] * fx * (1 - fy) + t[y1, x0] * (1 - fx) * fy + t[y1, x1] * fx * fy)


def normales_de_cara(V: np.ndarray, F: np.ndarray) -> np.ndarray:
    n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)


def normales_de_vertice(V: np.ndarray, F: np.ndarray) -> np.ndarray:
    n = np.zeros_like(V, dtype=np.float64)
    cara = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    for k in range(3):
        np.add.at(n, F[:, k], cara)
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)


def dibujar(mallas: list, cam: Camara, *, fondo=(0, 0, 0), ss: int = 3, luz: tuple | None = None, buffers: bool = False):
    """Dibuja las mallas. `luz` = (dirección hacia la luz, ambiente, intensidad) para sombrear con normales (None: textura tal cual, sin luces).
    -> imagen uint8 (H,W,3); con `buffers`, además {"pieza": id por píxel, "z": profundidad, "uv": UV, "cara": id de cara} a resolución 1×."""
    W, H = cam.size[0] * ss, cam.size[1] * ss
    cam_ss = Camara(cam.f * ss, cam.dist, cam.x, cam.y, (W, H), cam.giro, cam.pivote, cam.subida)
    n = W * H
    profundo = np.full(n, np.inf)
    color = np.tile(np.asarray(fondo, np.float32)[:3], (n, 1))
    pieza = np.full(n, -1, np.int32)
    uvb = np.zeros((n, 2), np.float32)
    carab = np.full(n, -1, np.int64)
    for mi, m in enumerate(mallas):
        if not len(m.F):
            continue
        uvp, z = cam_ss.proyectar(m.V)
        tri = uvp[m.F]
        zt = z[m.F]
        visibles = (zt > 1e-3).all(1)
        ids_caras = np.nonzero(visibles)[0]
        p, t, b = _fragmentos(tri[visibles], W, H)
        if not len(p):
            continue
        t = ids_caras[t]
        inv = (b / zt[t]).sum(1)
        zf = 1.0 / inv
        persp = (b / zt[t]) * zf[:, None]
        uv = (persp[:, :, None] * m.UV[m.F[t]]).sum(1)
        col = _muestrear(m.tex, uv, m.extra.get("vecino", False))
        opaco = col[:, 3] >= 127.5
        p, t, zf, uv, col = p[opaco], t[opaco], zf[opaco], uv[opaco], col[opaco]
        if not len(p):
            continue
        orden = np.lexsort((zf, p))
        primero = np.ones(len(p), bool)
        primero[1:] = p[orden][1:] != p[orden][:-1]
        g = orden[primero]
        pg, zg = p[g], zf[g]
        gana = zg < profundo[pg] - 1e-9
        pg, g = pg[gana], g[gana]
        c = col[g, :3]
        if luz is not None:
            normal = normales_de_vertice(m.V, m.F)
            nf = (persp_de(m, t[g], cam_ss, p[g], W)[:, :, None] * normal[m.F[t[g]]]).sum(1)
            nf /= np.maximum(np.linalg.norm(nf, axis=1, keepdims=True), 1e-9)
            d, amb, inten = luz
            d = np.asarray(d, np.float64) / np.linalg.norm(d)
            f = amb + inten * np.clip(nf @ d, 0, None)
            c = np.clip(c * f[:, None], 0, 255)
        profundo[pg] = zf[g]
        color[pg] = c
        pieza[pg] = mi
        uvb[pg] = uv[g]
        carab[pg] = t[g]
    img = color.reshape(H, W, 3)
    if ss > 1:
        img = img.reshape(cam.size[1], ss, cam.size[0], ss, 3).mean((1, 3))
    out = np.clip(np.rint(img), 0, 255).astype(np.uint8)
    if not buffers:
        return out
    centro = slice(ss // 2, None, ss)
    return out, {"pieza": pieza.reshape(H, W)[centro, centro], "z": profundo.reshape(H, W)[centro, centro],
                 "uv": uvb.reshape(H, W, 2)[centro, centro], "cara": carab.reshape(H, W)[centro, centro]}


def persp_de(m: Malla, caras: np.ndarray, cam: Camara, pix: np.ndarray, W: int) -> np.ndarray:
    """Baricéntricas con corrección de perspectiva de los píxeles `pix` sobre las `caras` de la malla (para interpolar normales)."""
    uvp, z = cam.proyectar(m.V)
    tri = uvp[m.F[caras]]
    zt = z[m.F[caras]]
    cx, cy = (pix % W) + 0.5, (pix // W) + 0.5
    xs, ys = tri[..., 0], tri[..., 1]
    d = (ys[:, 1] - ys[:, 2]) * (xs[:, 0] - xs[:, 2]) + (xs[:, 2] - xs[:, 1]) * (ys[:, 0] - ys[:, 2])
    d = np.where(np.abs(d) < 1e-12, 1e-12, d)
    l0 = ((ys[:, 1] - ys[:, 2]) * (cx - xs[:, 2]) + (xs[:, 2] - xs[:, 1]) * (cy - ys[:, 2])) / d
    l1 = ((ys[:, 2] - ys[:, 0]) * (cx - xs[:, 2]) + (xs[:, 0] - xs[:, 2]) * (cy - ys[:, 2])) / d
    b = np.stack([l0, l1, 1 - l0 - l1], 1)
    q = b / zt
    return q / q.sum(1, keepdims=True)
