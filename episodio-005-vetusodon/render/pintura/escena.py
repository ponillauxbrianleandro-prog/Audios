"""Cuadro completo del motor de pintura: cielo y suelo (world.py) + flora 3D por bandas de profundidad (niebla y desenfoque por banda) + animales.

  from pintura.escena import Escena
  E = Escena(W, H)
  img = E.cuadro(shot, t)        # float32 RGB 0..1 (H, W, 3), SIN la gradación final (la hace el compositor como siempre)

shot = dict(biome, cam(t,W,H)→world.Camera, focus(t)→z de enfoque (m), aperture, wx (clima), animals(t)→[...], seed)
"""
import time
import numpy as np
import cv2
from numba import njit

from . import raster as R
from . import flora, mundo
from .mundo import world, biomes

TINT_J1 = 0.10                   # variación de luminosidad por planta (antes 0,07 → 0,05 de matiz)
TINT_J2 = 0.08
RAYOS = 0.26                     # intensidad máxima de los rayos de luz entre troncos (0 = apagado)
FOG_MIN = 1.5                    # niebla mínima (algunos biomas tenían 1,0 = casi nada)
FOG_ESC = 190.0                  # metros de «e-pliegue» de la niebla (antes 380: casi nada se veía velado a 10–60 m)
BORDES = np.array([0.05, 0.25, 0.45, 0.7, 1.0, 1.4, 1.9, 2.6, 3.6, 5.0, 7.0, 9.8, 13.5, 19.0, 27.0, 38.0, 54.0, 77.0, 110.0, 160.0, 250.0, 400.0], np.float64)


@njit(cache=True, fastmath=True)
def _componer_banda(base, capa, y0, y1, fr, fg, fb_, f):
    """base = (capa con niebla f) sobre base. Solo filas y0..y1."""
    W = base.shape[1]
    k0 = 1.0 - f
    for y in range(y0, y1):
        for x in range(W):
            a = capa[y, x, 3]
            if a > 0.001:
                r = capa[y, x, 0] * k0 + fr * a * f
                g = capa[y, x, 1] * k0 + fg * a * f
                b = capa[y, x, 2] * k0 + fb_ * a * f
                k = 1.0 - a
                base[y, x, 0] = r + base[y, x, 0] * k
                base[y, x, 1] = g + base[y, x, 1] * k
                base[y, x, 2] = b + base[y, x, 2] * k
                base[y, x, 3] = a + base[y, x, 3] * k


def _coc(cam, z, zf, ap):
    return np.minimum(ap * cam.f * np.abs(1.0 / np.maximum(z, 0.05) - 1.0 / max(zf, 0.2)), 18.0 * cam.W / 1920)


class Escena:
    def __init__(self, W=1280, H=720, nvar=8):
        self.W, self.H = W, H
        mundo.preparar()
        self.banco = flora.Banco(nvar=nvar)
        self.capa = np.zeros((H, W, 4), np.float32)
        self.k = W / 1920.0
        self._kcache = {}
        self.t_perf = {}
        self.mask_animal = np.zeros((H, W), np.float32)
        self._alto_ie = np.array([flora.ALTURA[n] for n in flora.ESPECIES], np.float64)

    # ------------------------------------------------------------------ plantas
    def _kinds(self, S):
        key = id(S)
        if key not in self._kcache:
            tabla = []
            for n in S["names"]:
                tabla.append(mundo.info_kind(n, flora.ESPECIES))
            ie = np.array([(-1 if t is None else self.banco.idx[t[0]]) for t in tabla], np.int32)
            tint = np.array([(np.ones(3, np.float32) if t is None else t[1]) for t in tabla], np.float32)
            noh = np.array([(0 if t is None else t[2]) for t in tabla], np.float32)
            alt = np.array([(1.0 if t is None else flora.ALTURA[t[0]]) for t in tabla], np.float32)
            alc = np.array([(0.3 if t is None else flora.ALCANCE[t[0]]) for t in tabla], np.float32)
            self._kcache[key] = (ie, tint, noh, alt, alc)
        return self._kcache[key]

    def plantas(self, S, cam, quitar=None, ptint=(1, 1, 1), dens=1.0, proteger=None):
        """Selecciona, ordena y clasifica por LOD las plantas visibles. → inst (n,15) ordenado de lejos a cerca, z (n,)"""
        ie_k, tint_k, noh_k, alt_k, alc_k = self._kinds(S)
        W, H = self.W, self.H
        X, Z = S["X"], S["Z"]
        u, v, zc = cam.project(np.stack([X, np.zeros_like(X), Z], 1))
        ie = ie_k[S["kind"]]
        h_px = S["sc"] * alt_k[S["kind"]] * cam.f / np.maximum(zc, 0.05)
        # frustum + tamaño mínimo (lo que mide < 2,5 px lo cubre el mapa de vegetación del suelo)
        vis = (ie >= 0) & (zc > 0.30) & (h_px > 2.2) & (u > -0.35 * W) & (u < 1.35 * W) & (v - h_px < H * 1.1) & (v > -0.25 * H)
        base_vis = vis.copy()
        # adelgazado con la distancia (ya hay mapa de vegetación + panorama)
        kf = np.clip(1.15 - (zc - 45.0) / 330.0, 0.18, 1.0) * dens
        vis &= S["r"] < kf
        # adelgazado propio de los árboles altos (muchísimos y casi siempre tapados por los de delante)
        tall = alt_k[S["kind"]] > 2.0
        keep_t = np.minimum(np.clip(0.08 + (zc - 3.0) / 50.0, 0.08, 0.42), np.clip(1.15 - (zc - 20.0) / 120.0, 0.35, 1.0))     # cerca: claros (pocos troncos delante de la cámara); lejos: menos
        vis &= (~tall) | (S["r"] < keep_t)
        # ningún tronco alto a menos de 4,5 m (en planta) de la cámara: no hay «pilares» colgando del borde del cuadro
        dcam = np.hypot(X - cam.pos[0], Z - cam.pos[2])
        vis &= (~tall) | (dcam > 4.5 * np.clip(S["sc"], 0.8, 1.3))
        if quitar is not None:
            alc = alc_k[S["kind"]] * S["sc"]
            for q in quitar:
                if len(q) == 4:                               # («alto», x, z, r): solo troncos/árboles altos
                    vis &= ~(tall & (((X - q[1]) ** 2 + (Z - q[2]) ** 2) < (q[3] + alc) ** 2))
                elif len(q) == 3:                               # círculo (x, z, radio) + alcance de la planta
                    vis &= ((X - q[0]) ** 2 + (Z - q[1]) ** 2) > (q[2] + alc) ** 2
                else:                                         # corredor (x0, z0, x1, z1, ancho0, ancho1[, 'alto']): cámara → sujeto
                    x0, z0, x1, z1, w0, w1 = q[:6]
                    dx, dz = x1 - x0, z1 - z0
                    L2 = dx * dx + dz * dz + 1e-9
                    s_ = np.clip(((X - x0) * dx + (Z - z0) * dz) / L2, 0.0, 1.0)
                    px, pz = x0 + dx * s_, z0 + dz * s_
                    wq = w0 + (w1 - w0) * s_
                    dentro = ((X - px) ** 2 + (Z - pz) ** 2) < (wq + alc) ** 2
                    vis &= ~(dentro & tall) if len(q) == 7 else ~dentro
        for kp in (proteger or ()):                           # plantas-sujeto de los insertos: nunca se adelgazan ni se limpian
            vis[kp] = base_vis[kp]
        idx = np.nonzero(vis)[0]
        if len(idx) == 0:
            return np.zeros((0, 15)), np.zeros(0)
        hp = h_px[idx]
        kl = W / 1280.0
        lod = np.where(hp >= 210 * kl, 0, np.where(hp >= 80 * kl, 1, np.where(hp >= 26 * kl, 2, 3)))
        kk = S["kind"][idx]
        tint = tint_k[kk] * np.asarray(ptint, np.float32) * (1.0 - TINT_J1 + TINT_J1 * S["jit"][idx][:, :1]) * (1 + TINT_J2 * S["jit"][idx])
        sh = np.where(hp > 14, np.where(alt_k[kk] > 2.0, 0.55, 0.30), 0.0)
        inst = np.zeros((len(idx), 15), np.float64)
        inst[:, 0], inst[:, 1], inst[:, 2], inst[:, 3] = X[idx], Z[idx], S["yaw"][idx], S["sc"][idx]
        inst[:, 4] = S["ph"][idx]
        inst[:, 5] = ie[idx]
        inst[:, 6] = S["var"][idx] % self.banco.nvar
        inst[:, 7] = lod
        inst[:, 8:11] = tint
        inst[:, 11] = 1.0
        inst[:, 12] = 0.0
        inst[:, 13] = noh_k[kk]
        inst[:, 14] = sh
        z = zc[idx]
        o = np.argsort(-z)
        return inst[o], z[o]

    def _sombra(self, shadow, contact, cam, sh, wx):
        """sh = (P (n,3) puntos del cuerpo, R (n,) radios, bajos (n,) bool). Sombra proyectada por el sol + contacto oscuro bajo lo que toca el suelo."""
        P, Rr, bajo = sh
        H, W = self.H, self.W
        tmp = np.zeros((H, W), np.float32)
        tmp2 = np.zeros((H, W), np.float32)
        G = P - world.SUN * (P[:, 1] / world.SUN[1])[:, None]
        G[:, 1] = 0
        u, v, zc = cam.project(G)
        for i in range(len(P)):
            if zc[i] < 0.2 or not (-50 < u[i] < W + 50 and -50 < v[i] < H + 50):
                continue
            rx = Rr[i] * cam.f / zc[i] * 1.1
            ry = max(0.6, Rr[i] * cam.f * cam.pos[1] / zc[i] ** 2 * 1.5)
            cv2.ellipse(tmp, (int(u[i] * 16), int(v[i] * 16)), (int(rx * 16) + 1, int(ry * 16) + 1), 0, 0, 360, 1.0, -1, cv2.LINE_AA, 4)
        G2 = P[bajo].copy()
        G2[:, 1] = 0
        u2, v2, z2 = cam.project(G2)
        R2 = Rr[bajo]
        for i in range(len(G2)):
            if z2[i] < 0.2 or not (-50 < u2[i] < W + 50 and -50 < v2[i] < H + 50):
                continue
            rx = R2[i] * cam.f / z2[i] * 1.5
            ry = max(0.6, R2[i] * cam.f * cam.pos[1] / z2[i] ** 2 * 2.2)
            cv2.ellipse(tmp2, (int(u2[i] * 16), int(v2[i] * 16)), (int(rx * 16) + 1, int(ry * 16) + 1), 0, 0, 360, 1.0, -1, cv2.LINE_AA, 4)
        zm = float(np.mean(zc)) if len(zc) else 3.0
        sg = max(0.8, 0.030 * cam.f / max(zm, 0.3) * 0.8)
        sst = wx.get("shadow", 1.0)
        shadow[:] = np.maximum(shadow, R.gauss(tmp, sg) * 0.72 * sst)
        contact[:] = np.maximum(contact, R.gauss(tmp2, sg * 0.5) * 0.55)

    # ------------------------------------------------------------------ cuadro
    def cuadro(self, shot, t):
        t0 = time.time()
        W, H, k = self.W, self.H, self.k
        B = biomes.BIOMES[shot["biome"]]
        wx = dict(B.get("wx", {}))
        wx.update(shot.get("wx", {}))
        if "dry" in B:
            wx.setdefault("dry", B["dry"])
        L = dict(sun=(1.00, 0.95, 0.86), amb=(0.62, 0.72, 0.86), fog=(0.80, 0.855, 0.905))
        L.update(wx.get("light", {}))
        world.SUN_COL = np.array(L["sun"], np.float32)
        world.SKY_AMB = np.array(L["amb"], np.float32)
        world.FOG_COL = np.array(L["fog"], np.float32)
        ptint = np.array(wx.get("plant_tint", (1, 1, 1)), np.float32)
        cam = shot["cam"](t, W, H)
        zf = shot["focus"](t)
        ap = shot.get("aperture", 0.004)
        fogd = wx.get("fog", 1.0)
        bg = world.sky_rapido(cam, t, wx)
        cinf = float(_coc(cam, 1e9, zf, ap))
        if cinf > 0.4:
            bg = R.gauss(bg, cinf)
        t1 = time.time()
        animales = list(shot.get("animals", lambda t: ())(t))
        shadow = np.zeros((H, W), np.float32)
        contact = np.zeros((H, W), np.float32)
        for an in animales:
            if "sombras" in an:
                self._sombra(shadow, contact, cam, an["sombras"](), wx)
        shadow = np.clip(shadow + contact, 0, 0.92)
        img, (y0g, tz) = world.ground(cam, t, bg, None, shadow, wx, list(shot.get("ripples", lambda t: ())(t)))
        if y0g < H:
            cg = _coc(cam, tz[:, 0], zf, ap)
            if cg.max() > 0.5:
                sub = img[y0g:]
                b1 = R.gauss(sub, 2.5 * k)
                b2 = R.gauss(sub, 7.0 * k)
                w1 = np.clip(cg / (2.5 * k), 0, 1)[:, None, None]
                w2 = np.clip((cg - 2.5 * k) / (4.5 * k), 0, 1)[:, None, None]
                img[y0g:] = sub + (b1 - sub) * w1
                img[y0g:] = img[y0g:] + (b2 - img[y0g:]) * w2
        t2 = time.time()
        acc = np.zeros((H, W, 4), np.float32)
        acc[..., :3] = img
        acc[..., 3] = 1.0
        # ---- 3D: plantas + animales en bandas de profundidad
        S = mundo.escena(shot["biome"])
        quitar = shot["quitar_t"](t) if "quitar_t" in shot else shot.get("quitar")
        inst, z = self.plantas(S, cam, quitar, ptint, shot.get("dens", 1.0), shot.get("proteger"))
        camv = np.array([cam.pos[0], cam.pos[1], cam.pos[2], cam.c, cam.s, cam.f, W / 2, cam.vh], np.float64)
        sun = world.SUN
        luz = np.array([sun[0], sun[1], sun[2], -0.6, -0.8, 0.0, 0.62 * float(np.mean(world.SUN_COL)) * 1.35, 0.46], np.float64)
        wind = wx.get("wind", 1.0)
        d = np.array([0.8, 0.6]) / np.hypot(0.8, 0.6)
        viento = np.array([d[0], d[1], 0.07 * wind, 0.33 + 0.1 * wind, 1.0, 0.0], np.float64)
        empujes = shot.get("empujes", lambda t: np.zeros((0, 4)))(t)
        push = np.zeros((8, 4), np.float64)
        npush = min(8, len(empujes))
        if npush:
            push[:npush] = empujes[:npush]
        fogc = world.FOG_COL
        # la niebla nueva (más fuerte) solo en planos con el foco lejos: en primeros planos (macro) el fondo es una mancha desenfocada y una copa lejana velada se vería como un borrón claro
        kfog = float(np.clip((zf - 0.6) / 0.8, 0.0, 1.0))
        esc_e = 380.0 + (FOG_ESC - 380.0) * kfog
        fog_e = fogd + (max(fogd, FOG_MIN) - fogd) * kfog
        self.zf_ult = float(zf)
        # banda de cada instancia
        bi = np.searchsorted(BORDES, z, side="right") - 1 if len(z) else np.zeros(0, int)
        # objetos extra (animales): cada uno ocupa su propia banda (z, dibujar(layer))
        extras = sorted([(a["z"], a) for a in animales], key=lambda p: -p[0])
        nb = len(BORDES) - 1
        orden = []     # lista de (z_inicio_lejos, tipo, datos)
        for b in range(nb - 1, -1, -1):
            sel = np.nonzero(bi == b)[0]
            lo, hi = BORDES[b], BORDES[b + 1]
            ex_in = [e for e in extras if lo <= e[0] < hi]
            if len(ex_in) == 0:
                if len(sel):
                    orden.append(("p", b, sel[0], sel[-1] + 1))
                continue
            # dividir la banda en torno a cada animal
            cortes = [sel[0] if len(sel) else 0]
            pos = 0
            sel_z = z[sel] if len(sel) else np.zeros(0)
            prev = 0
            for zz, a in sorted(ex_in, key=lambda p: -p[0]):
                n_lejos = int(np.sum(sel_z > zz))
                if n_lejos > prev:
                    orden.append(("p", b, sel[prev], sel[n_lejos - 1] + 1))
                orden.append(("a", b, a, zz))
                prev = n_lejos
            if prev < len(sel):
                orden.append(("p", b, sel[prev], sel[-1] + 1))
        capa = self.capa
        self.mask_animal = np.zeros((H, W), np.float32)
        for item in orden:
            capa[:] = 0
            if item[0] == "p":
                _, b, i0, i1 = item
                zb = float(np.sqrt(BORDES[b] * BORDES[b + 1]))
                flora.dibujar(capa, camv, luz, viento, push, npush, np.ascontiguousarray(inst[i0:i1]), self.banco.tab, self.banco.PR, t, 1.0)
            else:
                _, b, a, zb = item
                a["dibujar"](capa, camv, luz, viento, t)
                self.mask_animal = np.maximum(self.mask_animal, capa[..., 3])      # para medir el contraste entre partes
            f = float(min(0.90, 1 - np.exp(-zb * fog_e / esc_e)))          # perspectiva aérea: lo lejano se aclara y pierde contraste
            sig = float(_coc(cam, zb, zf, ap)) * 0.8
            if sig > 0.45:
                capa_d = R.desenfoque(capa, sig)
            else:
                capa_d = capa
            _componer_banda(acc, capa_d, 0, H, float(fogc[0]), float(fogc[1]), float(fogc[2]), f)
        t3 = time.time()
        if len(inst) and RAYOS > 0.0:
            ntall = float(np.sum(self._alto_ie[inst[:, 5].astype(int)] > 2.0))
            if zf >= 2.0:                                      # en primeros planos muy cercanos (enfoque a < 2 m) no hay rayos: el fondo es puro desenfoque
                self._rayos(acc, cam, RAYOS * min(1.0, ntall / 40.0))
        self.t_perf = dict(cielo=t1 - t0, suelo=t2 - t1, plantas=t3 - t2, n=len(inst))
        return np.ascontiguousarray(acc[..., :3])

    def _rayos(self, acc, cam, fuerza):
        """Rayos de luz entre los troncos: desenfoque radial (a 1/4 de resolución) de lo más brillante hacia la posición del sol en pantalla, sumado con el color del sol
        solo donde NO hay cielo (el cielo no se «enciende»). Si el sol queda detrás de la cámara no hay rayos."""
        if fuerza < 0.01:
            return
        W, H = self.W, self.H
        P = np.asarray(cam.pos, np.float64) + world.SUN * 1000.0
        su, sv, zc = cam.project(P)
        su, sv, zc = float(su), float(sv), float(zc)
        if zc < 1.0:
            return
        s4 = 4
        w4, h4 = W // s4, H // s4
        small = cv2.resize(acc[..., :3], (w4, h4), interpolation=cv2.INTER_AREA)
        lum = small[..., 0] * 0.2126 + small[..., 1] * 0.7152 + small[..., 2] * 0.0722
        src = np.clip((lum - 0.60) / 0.28, 0.0, 1.0) ** 2
        cx, cy = su / s4, sv / s4
        # el sol fuera de cuadro: se acota la distancia para que las muestras no se vayan lejísimos
        dx, dy = cx - w4 / 2, cy - h4 / 2
        dd = np.hypot(dx, dy)
        lim = 3.0 * max(w4, h4)
        if dd > lim:
            cx, cy = w4 / 2 + dx * lim / dd, h4 / 2 + dy * lim / dd
        ray = np.zeros_like(src)
        wsum = 0.0
        n = 26
        for i in range(n):
            tt = 0.60 * (i + 0.5) / n
            M = np.array([[1.0 - tt, 0.0, cx * tt], [0.0, 1.0 - tt, cy * tt]], np.float64)
            w = 0.93 ** i
            ray += w * cv2.warpAffine(src, M, (w4, h4), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_CONSTANT, borderValue=0.0)
            wsum += w
        ray /= wsum
        ray = cv2.GaussianBlur(ray, (0, 0), 1.2)
        ray = cv2.resize(ray, (W, H), interpolation=cv2.INTER_LINEAR)
        srcf = cv2.resize(src, (W, H), interpolation=cv2.INTER_LINEAR)
        add = (ray * (1.0 - srcf) * fuerza)[..., None] * np.asarray(world.SUN_COL, np.float32)[None, None, :]
        acc[..., :3] += add.astype(np.float32)
