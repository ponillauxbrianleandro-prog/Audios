"""Iluminación 2.5D con luz de color, rebote, AO, rim y reflejos. Trabaja sobre un GBuffer."""
from __future__ import annotations
import numpy as np, cv2, numba
from dataclasses import dataclass, field
from .util import blur, luma, srgb2lin, lin2srgb, smoothstep

@dataclass
class GBuf:
    h: int; w: int
    albedo: np.ndarray = None      # (h,w,3) sRGB 0..1
    normal: np.ndarray = None      # (h,w,3) espacio de vista, z hacia la cámara
    depth: np.ndarray = None       # (h,w) 0 cerca .. 1 lejos
    emis: np.ndarray = None        # (h,w,3) lineal, luz propia
    spec: np.ndarray = None        # (h,w) 0..1 brillo especular
    wet: np.ndarray = None         # (h,w) 0..1 reflejo húmedo
    alpha: np.ndarray = None       # (h,w)
    def __post_init__(self):
        h, w = self.h, self.w
        self.albedo = np.zeros((h, w, 3), np.float32) if self.albedo is None else self.albedo
        if self.normal is None:
            self.normal = np.zeros((h, w, 3), np.float32); self.normal[..., 2] = 1
        self.depth = np.ones((h, w), np.float32) if self.depth is None else self.depth
        self.emis = np.zeros((h, w, 3), np.float32) if self.emis is None else self.emis
        self.spec = np.zeros((h, w), np.float32) if self.spec is None else self.spec
        self.wet = np.zeros((h, w), np.float32) if self.wet is None else self.wet
        self.alpha = np.ones((h, w), np.float32) if self.alpha is None else self.alpha

    def paint(self, mask, albedo=None, normal=None, depth=None, emis=None, spec=None, wet=None, wetval=None):
        """Compone una capa con máscara AA (h,w) sobre el gbuffer."""
        m = mask[..., None]
        if albedo is not None: self.albedo = self.albedo * (1 - m) + albedo * m
        if normal is not None:
            n = self.normal * (1 - m) + normal * m
            self.normal = n / np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-6)
        if depth is not None: self.depth = self.depth * (1 - mask) + depth * mask
        if emis is not None: self.emis = self.emis * (1 - m) + emis * m
        else: self.emis = self.emis * (1 - m)
        if spec is not None: self.spec = self.spec * (1 - mask) + spec * mask
        else: self.spec = self.spec * (1 - mask)
        if wet is not None: self.wet = self.wet * (1 - mask) + wet * mask
        else: self.wet = self.wet * (1 - mask)

def normals_from_height(hmap, strength=1.0, smooth=1.0):
    hm = blur(hmap.astype(np.float32), smooth) if smooth > 0 else hmap
    dx = cv2.Sobel(hm, cv2.CV_32F, 1, 0, ksize=3) / 8.0 * strength
    dy = cv2.Sobel(hm, cv2.CV_32F, 0, 1, ksize=3) / 8.0 * strength
    n = np.stack([-dx, -dy, np.ones_like(dx)], -1)
    return n / np.linalg.norm(n, axis=-1, keepdims=True)

def perturb(normal, hmap, strength=1.0, smooth=0.8):
    """Suma el bump de un mapa de altura a una normal geométrica."""
    b = normals_from_height(hmap, strength, smooth)
    n = normal + np.stack([b[..., 0], b[..., 1], b[..., 2] * 0], -1)
    return n / np.linalg.norm(n, axis=-1, keepdims=True)

@dataclass
class Light:
    dir: tuple                 # hacia DONDE está la luz (vector hacia la fuente), espacio de vista
    color: tuple               # RGB lineal * intensidad
    wrap: float = 0.0          # difusión envolvente (0..1)

@dataclass
class Env:
    lights: list = field(default_factory=list)
    sky: tuple = (0.2, 0.2, 0.4)       # ambiente desde arriba
    ground: tuple = (0.15, 0.1, 0.1)   # rebote desde abajo
    ambient: float = 1.0
    rim_color: tuple = (1.0, 0.4, 0.7)
    rim_strength: float = 0.8
    rim_dir: tuple = (-0.6, -0.2)      # dirección 2D en pantalla de donde viene el contraluz
    haze_color: tuple = (0.8, 0.5, 0.7)
    haze_density: float = 0.6
    ao_strength: float = 0.6
    bounce: float = 0.35

def _norm(v):
    v = np.array(v, np.float32); return v / np.linalg.norm(v)

def shade(g: GBuf, env: Env, shadow=None, point_lights=None):
    """Devuelve imagen RGB lineal ya iluminada (sin estilizar)."""
    A = srgb2lin(g.albedo); N = g.normal
    out = np.zeros_like(A)
    amb = (np.array(env.sky, np.float32)[None, None] * (0.5 + 0.5 * -N[..., 1:2]) +
           np.array(env.ground, np.float32)[None, None] * (0.5 + 0.5 * N[..., 1:2])) * env.ambient
    # AO desde profundidad: lo que está detrás de vecinos más cercanos se oscurece
    d_blur = blur(g.depth, 14)
    ao = np.clip(1 - env.ao_strength * np.clip((g.depth - d_blur) * 14, 0, 1), 0, 1)[..., None]
    light = amb * ao
    for L in env.lights:
        ld = _norm(L.dir)
        ndl = (N @ ld)
        ndl = np.clip((ndl + L.wrap) / (1 + L.wrap), 0, 1)
        li = ndl[..., None] * np.array(L.color, np.float32)[None, None]
        if shadow is not None: li = li * shadow[..., None]
        light = light + li
    # luces puntuales: (x, y, z_altura_px, color, radio)
    if point_lights:
        yy, xx = np.mgrid[0:g.h, 0:g.w].astype(np.float32)
        for (px, py, pz, col, rad) in point_lights:
            dx, dy = px - xx, py - yy
            dz = np.full_like(dx, pz)
            dist = np.sqrt(dx * dx + dy * dy + dz * dz) + 1e-3
            ndl = np.clip((N[..., 0] * dx + N[..., 1] * dy + N[..., 2] * dz) / dist, 0, 1)
            fall = 1.0 / (1.0 + (dist / rad) ** 2)
            light = light + (ndl * fall)[..., None] * np.array(col, np.float32)[None, None]
    lit = A * light
    # rim: contraluz de color en bordes (normales que se alejan de la cámara)
    rd = _norm((env.rim_dir[0], env.rim_dir[1], 0.0))
    facing = np.clip(1 - N[..., 2], 0, 1) ** 1.6
    side = np.clip(N[..., 0] * -rd[0] * -1 + N[..., 1] * -rd[1] * -1, 0, 1)
    rim = (facing * (0.35 + 0.65 * side) * env.rim_strength)[..., None] * np.array(env.rim_color, np.float32)[None, None]
    lit = lit + rim * np.clip(0.3 + A, 0, 1.3) * ao
    # especular blinn-phong con la primera luz
    if env.lights:
        L0 = env.lights[0]; ld = _norm(L0.dir); hv = _norm(ld + np.array([0, 0, 1], np.float32))
        ndh = np.clip(N @ hv, 0, 1)
        sp = (g.spec * ndh ** 48)[..., None] * np.array(L0.color, np.float32)[None, None] * 1.2
        lit = lit + sp
    # rebote de color (GI barato): el color iluminado se derrama alrededor
    if env.bounce > 0:
        gi = blur(lit, 38) * 0.6 + blur(lit, 110) * 0.4
        lit = lit + env.bounce * gi * A * 1.4
    lit = lit + g.emis
    # bruma atmosférica por profundidad
    hz = (1 - np.exp(-env.haze_density * 3 * g.depth ** 1.3))[..., None]
    lit = lit * (1 - hz) + np.array(env.haze_color, np.float32)[None, None] * hz * (0.6 + 0.4 * luma(lit)[..., None] ** 0.3)
    return lit
