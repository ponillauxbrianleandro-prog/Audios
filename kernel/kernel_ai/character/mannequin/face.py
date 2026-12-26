"""La cara: ojos, cejas, boca, mejillas y pecas dibujados SOBRE la superficie de la cabeza que ya está en el z-buffer.

Cada rasgo se ancla en el marco de la cabeza (sale de la ficha: tamaño, separación, color, expresión), se proyecta con la cámara y solo se pinta
donde el píxel visible es piel de esa misma zona (el pelo, el sombrero o la máscara que lo tapan lo respetan; de perfil se achata solo)."""
from __future__ import annotations

import math

import numpy as np

from . import body as B
from . import sdf3 as S

F = np.float32

# expresión: (curva de la boca -1..1 (sonrisa +), apertura 0..1, inclinación de cejas, altura de cejas, párpado 0..1)
EXPR = {
    "neutral": (0.05, 0.0, 0.0, 0.0, 0.0), "smile": (0.55, 0.0, 0.0, 0.01, 0.1), "grin": (0.75, 0.55, 0.1, 0.02, 0.2), "worried": (-0.15, 0.1, 0.55, 0.03, 0.0),
    "scared": (-0.1, 0.55, 0.5, 0.05, -0.15), "angry": (-0.35, 0.08, -0.65, -0.01, 0.25), "sad": (-0.4, 0.0, 0.5, 0.0, 0.2),
    "surprised": (0.0, 0.7, 0.0, 0.06, -0.2), "smirk": (0.35, 0.0, -0.15, 0.0, 0.15), "closed": (0.1, 0.0, 0.0, 0.0, 1.0), "serious": (-0.03, 0.0, -0.18, 0.0, 0.12),
    "shout": (-0.2, 0.9, -0.5, 0.02, 0.1),
}


def _surface(blob, c, Rh, hh, x, y):
    """Punto de la superficie de la cabeza que cae sobre (x, y) del marco de la cabeza (unidades de hh), buscando en z; y su normal."""
    z = np.linspace(0.62, -0.1, 90).astype(F) * hh
    P = c + (Rh @ np.stack([np.full_like(z, x * hh), np.full_like(z, y * hh), z]).astype(F)).T
    d = blob.dist(P)
    inside = np.nonzero(d < 0)[0]
    if not len(inside):
        return None, None
    i = int(inside[0])
    if i == 0:
        return None, None
    a, b = d[i - 1], d[i]
    t = a / (a - b) if a != b else 0.5
    p = P[i - 1] * (1 - t) + P[i] * t
    h = 0.004
    n = np.array([blob.dist(p[None] + e * h)[0] - blob.dist(p[None] - e * h)[0] for e in np.eye(3, dtype=F)], F)
    n /= max(float(np.linalg.norm(n)), 1e-9)
    return p.astype(F), n


class _Cv:
    """Pincel de la cara: elipses y trazos antialiased sobre el albedo, limitados a los píxeles de piel que están en la misma zona."""

    def __init__(self, albedo, light, buf, skin_id):
        self.a, self.l, self.buf, self.skin = albedo, light, buf, skin_id
        self.cam = buf.cam
        self.ok = buf.role == skin_id

    def px(self, p):
        cam = self.cam
        return ((p[0] - cam.cx) * cam.ppu + cam.W / 2.0, cam.H / 2.0 - (p[1] - cam.cy) * cam.ppu)

    def _put(self, ys, xs, cov, color, p0, n, shade=None):
        cam = self.cam
        zexp = p0[2] - (n[0] * ((xs + 0.5 - cam.W / 2.0) / cam.ppu + cam.cx - p0[0]) + n[1] * ((cam.H / 2.0 - (ys + 0.5)) / cam.ppu + cam.cy - p0[1])) / max(n[2], 0.15)
        valid = self.ok[ys, xs] & (np.abs(self.buf.depth[ys, xs] - zexp) < 0.02)
        cov = cov * valid
        m = cov > 1e-3
        if not m.any():
            return
        ys, xs, cov = ys[m], xs[m], cov[m][:, None]
        self.a[ys, xs] = self.a[ys, xs] * (1 - cov) + np.asarray(color, F) * cov
        if shade is not None:
            self.l[ys, xs] = self.l[ys, xs] * (1 - cov[:, 0]) + self.l[ys, xs] * shade * cov[:, 0]

    def ellipse(self, p0, n, T, color, soft=0.8, shade=None, ring=None):
        """p0: centro 3D; T = (vx, vy): ejes 3D del rasgo (ya con su tamaño); se dibuja con la proyección ortográfica."""
        cx, cy = self.px(p0)
        ax = np.array([T[0][0] * self.cam.ppu, -T[0][1] * self.cam.ppu], F)
        ay = np.array([T[1][0] * self.cam.ppu, -T[1][1] * self.cam.ppu], F)
        M = np.stack([ax, ay], 1)
        det = float(M[0, 0] * M[1, 1] - M[0, 1] * M[1, 0])
        if abs(det) < 1e-3:
            return
        Mi = np.linalg.inv(M).astype(F)
        ext = int(math.ceil(abs(ax[0]) + abs(ay[0]))) + 2, int(math.ceil(abs(ax[1]) + abs(ay[1]))) + 2
        x0, x1 = max(0, int(cx) - ext[0]), min(self.cam.W, int(cx) + ext[0] + 1)
        y0, y1 = max(0, int(cy) - ext[1]), min(self.cam.H, int(cy) + ext[1] + 1)
        if x1 <= x0 or y1 <= y0:
            return
        ys, xs = np.mgrid[y0:y1, x0:x1]
        dx, dy = xs + 0.5 - cx, ys + 0.5 - cy
        u = Mi[0, 0] * dx + Mi[0, 1] * dy
        v = Mi[1, 0] * dx + Mi[1, 1] * dy
        r = np.sqrt(u * u + v * v)
        scale = 0.5 * (np.linalg.norm(ax) + np.linalg.norm(ay))
        cov = np.clip((1.0 - r) * scale / max(soft, 1e-3) + 0.5, 0, 1)
        if ring is not None:
            cov = cov * np.clip((r - ring) * scale / max(soft, 1e-3) + 0.5, 0, 1)
        self._put(ys.ravel(), xs.ravel(), cov.ravel(), color, p0, n, shade)

    def stroke(self, pts3, n, widths, color, soft=0.8):
        """Trazo grueso entre puntos 3D (una polilínea de elipses chicas)."""
        for i in range(len(pts3) - 1):
            a, b = pts3[i], pts3[i + 1]
            steps = max(2, int(np.linalg.norm((b - a)[:2]) * self.cam.ppu / 1.2))
            for t in np.linspace(0, 1, steps):
                p = a * (1 - t) + b * t
                w = widths[i] * (1 - t) + widths[i + 1] * t
                self.ellipse(p, n, (np.array([w, 0, 0], F), np.array([0, w, 0], F)), color, soft)


def draw_face(sh: dict, buf: S.Buffers, rig, card: dict, lod: int = 2):
    """Modifica `sh['albedo']` y `sh['light']` en el lugar. Devuelve un dict con dónde cayeron los rasgos (para pruebas y para el pixel art)."""
    f = card["face"]
    if "skin" not in buf.roles or f["eyes"] == "hidden" and card["hat"]["kind"] == "none" and False:
        return {}
    skin_id = buf.roles.index("skin")
    d = rig.dims
    c, Rh, r, jaw = B.head_geometry(rig, card)
    hb, _ = B.head_parts(rig, card)
    hh = d.head_h
    cv = _Cv(sh["albedo"], sh["light"], buf, skin_id)
    from .card import hex_rgb
    eye_c, brow_c, lip_c, glow_c = hex_rgb(f["eye_color"]), hex_rgb(f["brow"]), hex_rgb(f["lip"]), hex_rgb(f["glow"])
    skin_c = np.asarray(hex_rgb(card["skin"]), F)
    expr = EXPR.get(rig.pose.get("expr") or f["expr"], EXPR["neutral"])                # la pose puede pedir una cara (recibir un golpe: susto); si no, la de la ficha
    mouth_curve, mouth_open, brow_tilt, brow_up, lid = expr
    lid = max(lid, float(rig.pose.get("blink") or 0.0))                                 # parpadeo: el párpado baja
    brow_tilt = brow_tilt + f["brow_tilt"] * 0.4
    found = {}
    es, esep, ey = f["eye_size"], f["eye_sep"], f["eye_y"] * 0.1
    ex_ = 0.158 * esep * (d.head_w / (0.73 * hh)) ** 0.5
    ew, eh = 0.092 * es, 0.056 * es

    def feat(x, y, z_lift=0.0):
        p, n = _surface(hb, c, Rh, hh, x, y)
        return p, n

    def axes(n, sx_=1.0, sy_=1.0):
        tx = Rh[:, 0] - n * float(np.dot(Rh[:, 0], n))
        ty = Rh[:, 1] - n * float(np.dot(Rh[:, 1], n))
        return tx / max(float(np.linalg.norm(tx)), 1e-6) * sx_ * hh, ty / max(float(np.linalg.norm(ty)), 1e-6) * sy_ * hh

    eyes = f["eyes"]
    for sx in (1.0, -1.0):
        p, n = feat(sx * ex_, ey)
        if p is None or n[2] < 0.04:
            continue
        found["eye_" + ("l" if sx > 0 else "r")] = p.tolist()
        if eyes == "hidden":
            continue
        if eyes == "glow":
            tx, ty = axes(n, ew * 1.05, eh * 1.15)
            cv.ellipse(p, n, (tx * 1.7, ty * 1.7), tuple(np.asarray(glow_c) * 0.8 + 0.2), 2.2, shade=0.55)
            cv.ellipse(p, n, (tx * 1.05, ty * 1.05), glow_c, 0.9, shade=1.0)
            cv.ellipse(p, n, (tx * 0.45, ty * 0.45), (1.0, 0.85, 0.8), 0.6)
            continue
        closed = eyes == "closed" or lid >= 0.95
        open_k = {"open": 1.0, "narrow": 0.55, "big": 1.35, "closed": 0.0}.get(eyes, 1.0) * (1.0 - max(0.0, lid) * 0.55) * (1.0 + max(0.0, -lid) * 0.5)
        if closed:
            tx, ty = axes(n, ew, 0.010)
            cv.ellipse(p + ty * -0.3, n, (tx, ty), tuple(np.asarray(brow_c) * 0.8), 0.9)
            continue
        tx, ty = axes(n, ew, eh * open_k)
        cv.ellipse(p + ty * 0.25, n, (tx * 1.18, ty * 1.55), tuple(np.clip(skin_c * 0.84, 0, 1)), 1.8, shade=0.93)   # hueco del ojo: sombra suave, no un anillo oscuro
        cv.ellipse(p, n, (tx * 1.02, ty * 1.04), (0.95, 0.94, 0.92), 0.8)                                    # esclerótica
        tx2, ty2 = axes(n, eh * 1.02 * open_k ** 0.5, eh * 1.02 * open_k)
        ip = p + ty * 0.10                                                                                   # el iris queda algo alto: el párpado superior lo tapa un poco
        cv.ellipse(ip, n, (tx2, ty2), tuple(np.clip(np.asarray(eye_c) * 0.78, 0, 1)), 0.7)                   # iris (borde más oscuro…)
        cv.ellipse(ip + ty2 * -0.12, n, (tx2 * 0.78, ty2 * 0.78), eye_c, 0.8)                                # …centro más claro
        cv.ellipse(ip, n, (tx2 * 0.42, ty2 * 0.42), (0.04, 0.035, 0.04), 0.5)                                # pupila
        if lod >= 2:
            cv.ellipse(ip + tx2 * -0.38 + ty2 * 0.42, n, (tx2 * 0.20, ty2 * 0.20), (1, 1, 1), 0.4)          # brillo
        # párpado superior: línea oscura en arco, más marcada hacia afuera; sombra del párpado sobre el ojo
        lid_c = tuple(np.clip(np.asarray(brow_c) * 0.35 + 0.02, 0, 1))
        if lod >= 1:
            arc = [p - tx * 1.04 * sx * 0 - tx * 1.0 + ty * 0.15, p - tx * 0.55 + ty * 0.78, p + ty * 1.02, p + tx * 0.55 + ty * 0.78, p + tx * 1.0 + ty * 0.18]
            cv.stroke(arc, n, [hh * 0.006, hh * 0.0075, hh * 0.0085, hh * 0.0075, hh * 0.007], lid_c, 0.6)
            cv.ellipse(p + ty * 0.78, n, (tx * 0.95, ty * 0.30), tuple(np.clip(skin_c * 0.80, 0, 1)), 1.4, shade=0.95)
        if card["face"].get("lashes") and lod >= 2:
            cv.stroke([p + tx * 0.85 * sx + ty * 0.55, p + tx * 1.30 * sx + ty * 0.95], n, [0.006 * hh, 0.003 * hh], (0.05, 0.04, 0.05), 0.5)
    # cejas
    if eyes not in ("hidden",):
        for sx in (1.0, -1.0):
            p, n = feat(sx * ex_ * 1.04, ey + 0.125 + brow_up)
            if p is None or n[2] < 0.04:
                continue
            tx, ty = axes(n, 1.0, 1.0)
            bw = 0.205 * f["brow_w"] * es ** 0.3
            tilt = brow_tilt * 0.07
            a = p - tx * bw * 0.5 * sx * -1 + ty * (-tilt * sx * -1) * -1
            inner = p - tx * sx * bw * 0.5 + ty * (-tilt)
            outer = p + tx * sx * bw * 0.5 + ty * (tilt) * 0.2
            mid = p + ty * (0.022)
            cv.stroke([inner, mid, outer], n, [0.0105 * hh, 0.0140 * hh, 0.0070 * hh], brow_c, 0.8)
    # nariz: sombra bajo la punta y fosas
    p, n = feat(0.0, -0.14)
    if p is not None and n[2] > 0.05 and lod >= 1:
        tx, ty = axes(n, 0.05, 0.03)
        cv.ellipse(p + ty * -0.6, n, (tx, ty), tuple(np.clip(skin_c * 0.74, 0, 1)), 1.4, shade=0.90)
        found["nose"] = p.tolist()
        if lod >= 2:
            tb, nb = feat(0.0, -0.05)                                                                     # luz sobre el puente
            if tb is not None and nb[2] > 0.05:
                bx, by = axes(nb, 0.016, 0.07)
                cv.ellipse(tb, nb, (bx, by), tuple(np.clip(skin_c * 1.07, 0, 1)), 1.6, shade=1.05)
            for sxn in (1.0, -1.0):                                                                       # fosas y ala de la nariz
                pn_, nn_ = feat(sxn * 0.032, -0.155)
                if pn_ is not None and nn_[2] > 0.05:
                    ax_, ay_ = axes(nn_, 0.012, 0.008)
                    cv.ellipse(pn_, nn_, (ax_, ay_), tuple(np.clip(skin_c * 0.52, 0, 1)), 0.7)
    # boca
    mw = 0.105 * f["mouth"]
    my = -0.285
    p, n = feat(0.0, my)
    if p is not None and n[2] > 0.04:
        found["mouth"] = p.tolist()
        tx, ty = axes(n, 1.0, 1.0)
        curve = mouth_curve * 0.055
        if mouth_open > 0.05:
            ow, oh = mw * (0.55 + 0.35 * mouth_open), 0.035 + 0.075 * mouth_open
            cv.ellipse(p, n, (tx * ow, ty * oh), (0.22, 0.07, 0.08), 0.8)
            if mouth_curve > 0.5:
                cv.ellipse(p + ty * 0.01, n, (tx * ow * 0.85, ty * oh * 0.45), (0.96, 0.94, 0.9), 0.6)
        else:
            pts = [p - tx * mw + ty * (curve * 0.8), p + ty * (-curve * 0.25), p + tx * mw + ty * (curve * 0.8)]
            lipc = np.asarray(lip_c, F)
            skin_lip = np.clip(skin_c * 0.35 + lipc * 0.65, 0, 1)
            if lod >= 2:
                cv.ellipse(p + ty * 0.020, n, (tx * mw * 0.82, ty * 0.017), tuple(np.clip(skin_lip * 0.96, 0, 1)), 0.9, shade=0.97)       # labio superior (más oscuro)
                cv.ellipse(p + ty * (-0.026), n, (tx * mw * 0.70, ty * 0.022), tuple(np.clip(skin_lip * 1.06, 0, 1)), 0.9)               # labio inferior (con luz)
            cv.stroke(pts, n, [0.0055 * hh] * 3, tuple(np.clip(lipc * 0.42, 0, 1)), 0.7)                                              # línea de la boca
            if lod >= 2:
                cv.ellipse(p + ty * (-0.040), n, (tx * mw * 0.45, ty * 0.008), tuple(np.clip(skin_c * 0.88, 0, 1)), 1.4, shade=0.96)     # sombra bajo el labio
    # mejillas y pecas
    if f["cheek"] > 0.02 and lod >= 1:
        for sx in (1.0, -1.0):
            p, n = feat(sx * ex_ * 1.15, -0.13)
            if p is not None and n[2] > 0.1:
                tx, ty = axes(n, 0.085, 0.06)
                cv.ellipse(p, n, (tx, ty), tuple(np.clip(skin_c * np.array([1.0, 0.78, 0.78], F), 0, 1)), 2.5 + 3 * f["cheek"], shade=0.97)
    if f["freckles"] > 0.05 and lod >= 2:
        rng = np.random.default_rng(3)
        for sx in (1.0, -1.0):
            for _ in range(int(7 * f["freckles"])):
                p, n = feat(sx * ex_ * (0.5 + rng.random() * 0.8), -0.07 + rng.random() * 0.08)
                if p is not None and n[2] > 0.1:
                    tx, ty = axes(n, 0.008, 0.008)
                    cv.ellipse(p, n, (tx, ty), tuple(np.clip(skin_c * 0.78, 0, 1)), 0.5)
    return found


def hair_strands(sh: dict, buf: S.Buffers, rig, card: dict) -> int:
    """Hebras del pelo (solo en el estilo pintado): bandas finas que bajan desde la coronilla, ancladas a la CABEZA (giran con ella, no «nadan» entre cuadros).
    Modifica `sh['albedo']` y `sh['light']` en el lugar; devuelve cuántos píxeles tocó."""
    if "hair" not in buf.roles:
        return 0
    m = (buf.role == buf.roles.index("hair")) & np.isfinite(buf.depth)
    if not m.any():
        return 0
    ys, xs = np.nonzero(m)
    cam = buf.cam
    P = np.stack([(xs + 0.5 - cam.W / 2.0) / cam.ppu + cam.cx, (cam.H / 2.0 - (ys + 0.5)) / cam.ppu + cam.cy, buf.depth[ys, xs]], 1).astype(F)
    c, Rh, r, _ = B.head_geometry(rig, card)
    L = (P - c) @ Rh                                                    # coordenadas en el marco de la cabeza
    phi = np.arctan2(L[:, 0], L[:, 2])                                  # longitud alrededor del eje vertical de la cabeza
    h = L[:, 1] / max(float(r[1]), 1e-6)                                # altura relativa (la coronilla es +1)
    flow = np.sin(phi * 44.0 + 2.4 * np.sin(h * 5.0 + phi * 3.0)) * 0.5 + 0.5
    fine = np.sin(phi * 127.0 + h * 11.0) * 0.5 + 0.5
    amp = (0.12 * (flow - 0.5) + 0.035 * (fine - 0.5)).astype(F)
    sh["albedo"][ys, xs] = np.clip(sh["albedo"][ys, xs] * (1.0 + amp)[:, None], 0.0, 1.0)
    sh["light"][ys, xs] = np.clip(sh["light"][ys, xs] * (1.0 + 0.6 * amp), 0.0, 1.4)
    return int(len(ys))
