"""Pintar una vista del personaje: color base por capa, luz y sombra proyectada, pincelada que sigue el volumen, textura del material, costuras, línea de
color y, encima, el pelo mechón por mechón y el rostro. Cada capa se pinta recortada a su propia silueta (bloqueo de alfa)."""
from __future__ import annotations

import dataclasses

import cv2
import numpy as np
from scipy import ndimage as ndi

from ..artistic import brush as B
from . import medios
from ..pro3d import anatomia as A
from . import pelo as P
from .luz import direccion
from .malla import Vista, mirar

LUZ = np.array([-0.42, 0.55, 0.72]) / np.linalg.norm([-0.42, 0.55, 0.72])
TINTA = np.array([0.20, 0.11, 0.08], np.float32)


def rgb(h: str) -> np.ndarray:
    return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], np.float32) / 255.0


def _suave(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


class Pintor:
    def __init__(self, cuerpo, ficha: dict, piezas: list, mechones: list, vista: Vista):
        self.c, self.f, self.v = cuerpo, ficha, vista
        V1, F1 = P.cintas(mechones, vista.giro)
        V0, F0 = P.casquete(cuerpo)
        cintas = np.concatenate([V1, V0]), np.concatenate([F1, F0 + len(V1)])
        from .malla import Pieza
        self.piezas = piezas + [Pieza("pelo", cintas[0], cintas[1], ficha["pelo"]["puntas"], "pelo")]
        self.mechones = mechones
        self.luz = direccion(ficha)
        self.buf = mirar(self.piezas, vista)
        self.r = np.random.default_rng(ficha["semilla"] * 1000 + int(vista.giro * 100) % 997)
        self.k = vista.k / 100.0                 # escala de los pinceles
        W, H = vista.size
        self.lienzo = B.Canvas(W, H, bg=(0.66, 0.64, 0.61), seed=ficha["semilla"])

    # ------------------------------------------------------------------ pinceladas
    def trazo(self, pts, w0, w1, color, alpha=1.0, pincel="round_soft"):
        pts = [tuple(map(float, p)) for p in pts]
        if len(pts) == 2:
            pts = [pts[0], ((pts[0][0] + pts[1][0]) / 2, (pts[0][1] + pts[1][1]) / 2), pts[1]]
        self.lienzo.paint(B.Stroke(pts=pts, w0=float(w0), w1=float(w1), color=tuple(np.clip(color, 0, 1).tolist()), alpha=float(alpha), brush=pincel,
                                   seed=int(self.r.integers(1 << 30))), record=False)

    def puntos_en(self, m: np.ndarray, paso: float) -> np.ndarray:
        """Puntos repartidos con desorden dentro de una máscara."""
        h, w = m.shape
        xs, ys = np.meshgrid(np.arange(0, w, paso), np.arange(0, h, paso))
        p = np.stack([xs.ravel(), ys.ravel()], 1) + self.r.uniform(0, paso, (xs.size, 2))
        ok = (p[:, 0] < w) & (p[:, 1] < h)
        p = p[ok]
        return p[m[p[:, 1].astype(int), p[:, 0].astype(int)]]

    # ------------------------------------------------------------------ fondo y capas
    def fondo(self):
        W, H = self.v.size
        yy = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
        self.lienzo.img[:] = (1 - yy) * np.array([0.70, 0.68, 0.65], np.float32) + yy * np.array([0.56, 0.54, 0.52], np.float32)
        for p in self.puntos_en(np.ones((H, W), bool), 46 * self.k):
            a = self.r.uniform(-0.5, 0.5)
            d = np.array([np.cos(a), np.sin(a)]) * 45 * self.k
            self.trazo([p - d, p + d], 40 * self.k, 30 * self.k, self.lienzo.img[int(p[1]), int(p[0])] * self.r.uniform(0.94, 1.06), 0.35, "flat_bristle")
        piso = self.v.proyectar(np.array([[0.0, self.c.y["piso"] - 0.12, 0.0]]))[0][0]
        for _ in range(60):
            x = piso[0] + self.r.normal(0, 90 * self.k)
            y = piso[1] + self.r.normal(0, 3 * self.k)
            self.trazo([(x - 50 * self.k, y), (x + 50 * self.k, y)], 9 * self.k, 7 * self.k, np.array([0.30, 0.27, 0.26]), 0.14)

    def sombra_proyectada(self) -> np.ndarray:
        """Lo que está delante, hacia la luz, hace sombra sobre lo de atrás."""
        z = np.where(self.buf["id"] >= 0, self.buf["z"], -1e3)
        total = np.zeros(z.shape, np.float32)
        for d in (6, 12, 20):
            dy, dx = -int(round(d * self.k * 0.8)), -int(round(d * self.k * 0.55))
            otro = np.roll(z, (-dy, -dx), (0, 1))
            total += (otro - z > 0.22).astype(np.float32) / 3
        total = ndi.gaussian_filter(total, 2.5 * self.k)
        return total * (self.buf["id"] >= 0)

    def tonos(self, base: np.ndarray, m: np.ndarray, sombra: np.ndarray, piel: bool = False) -> None:
        n = self.buf["normal"]
        luz = np.clip(n @ self.luz, 0, 1)[m][:, None]
        frio = np.array([0.72, 0.56, 0.58] if piel else [0.58, 0.53, 0.63], np.float32)
        oscuro, claro = base * frio, base + (np.array([1.0, 0.93, 0.82]) - base) * 0.24
        col = oscuro + (base - oscuro) * _suave(0.18, 0.56, luz)
        col = col + (claro - col) * _suave(0.70, 0.96, luz)
        s = sombra[m][:, None]
        col = col * (1 - s * (1 - frio) * 0.85)
        borde = np.clip(1 - n[..., 2][m], 0, 1)[:, None] ** 3          # reflejo frío en el borde
        col = col + (np.array([0.62, 0.68, 0.78]) - col) * borde * 0.18
        self.lienzo.img[m] = col
        self.lienzo.cover[m] = 1

    def pincelada_de_volumen(self, m: np.ndarray, paso: float, largo: float, ancho: float, alpha: float, variacion: float) -> None:
        n = self.buf["normal"]
        for p in self.puntos_en(m, paso * self.k):
            x, y = int(p[0]), int(p[1])
            t = np.array([n[y, x, 1], n[y, x, 0]])                  # tangente a la forma
            t = t / np.linalg.norm(t) if np.linalg.norm(t) > 0.15 else np.array([0.55, 0.83])
            t = t + self.r.normal(0, 0.18, 2)
            d = t * largo * self.k / 2
            col = self.lienzo.img[y, x] * (1 + self.r.normal(0, variacion))
            self.trazo([p - d, p + d], ancho * self.k, ancho * self.k * 0.6, col, alpha, "flat_bristle")

    def textura(self, material: str, m: np.ndarray) -> None:
        if material == "punto":          # acanalado: hileras de puntadas verticales
            paso = max(3.0, 6.0 * self.k)
            for p in self.puntos_en(m, paso):
                x, y = int(p[0]), int(p[1])
                x = int(round(x / paso) * paso)
                if x >= m.shape[1] or not m[y, x]:
                    continue
                col = self.lienzo.img[y, x]
                self.trazo([(x, y), (x + self.r.normal(0, 1), y + 7 * self.k)], 1.6 * self.k, 1.0 * self.k, col * 0.82, 0.55, "pencil")
                self.trazo([(x + 2.4 * self.k, y), (x + 2.4 * self.k, y + 5 * self.k)], 1.2 * self.k, 1.0 * self.k, col * 1.12, 0.45, "pencil")
        elif material in ("lona", "sarga"):   # trama cruzada a lápiz
            ang = 0.75 if material == "sarga" else 0.15
            for p in self.puntos_en(m, 7.5 * self.k):
                x, y = int(p[0]), int(p[1])
                for a in (ang, ang + 1.57) if material == "lona" else (ang,):
                    d = np.array([np.cos(a), np.sin(a)]) * 4.5 * self.k
                    self.trazo([p - d, p + d], 1.3 * self.k, 0.8 * self.k, self.lienzo.img[y, x] * self.r.choice([0.80, 1.17]), 0.45, "pencil")
        elif material == "cuero":
            for p in self.puntos_en(m, 6.5 * self.k):
                x, y = int(p[0]), int(p[1])
                d = self.r.normal(0, 2.2 * self.k, 2)
                self.trazo([p, p + d], 2.2 * self.k, 1.0 * self.k, self.lienzo.img[y, x] * self.r.uniform(0.72, 1.28), 0.5, "charcoal")
        elif material == "piel":
            for p in self.puntos_en(m, 5.0 * self.k):
                x, y = int(p[0]), int(p[1])
                col = self.lienzo.img[y, x] * np.array([1.0, self.r.uniform(0.93, 1.06), self.r.uniform(0.92, 1.06)])
                self.trazo([p, p + 1.0], 2.4 * self.k, 2.4 * self.k, col, 0.35)
        # desgaste: manchas tenues
        if material != "piel":
            for p in self.puntos_en(ndi.binary_erosion(m, iterations=3), 55 * self.k):
                d = self.r.normal(0, 9 * self.k, 2)
                self.trazo([p, p + d], 16 * self.k, 6 * self.k, self.lienzo.img[int(p[1]), int(p[0])] * self.r.uniform(0.78, 0.92), 0.22, "dry_brush")

    def linea(self, m: np.ndarray, color: np.ndarray, grosor: float, alpha: float = 0.95) -> None:
        """Contorno de color a trazos, de grosor irregular, con algún trazo de lápiz que se sale."""
        cont, _ = cv2.findContours(m.astype(np.uint8), cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)
        for c in cont:
            if len(c) < 12:
                continue
            p = c[:, 0].astype(float)
            p = ndi.gaussian_filter1d(p, 1.6, axis=0, mode="wrap")
            i = 0
            while i < len(p):
                paso = int(self.r.integers(12, 30) * max(self.k, 0.6))
                q = p[np.arange(i, i + paso + 1) % len(p)]
                mid, a, b = q[len(q) // 2], q[0], q[-1]
                w = grosor * self.k * self.r.uniform(0.55, 1.45)
                self.trazo([a, 2 * mid - (a + b) / 2, b], w, w * self.r.uniform(0.5, 1.0), color, alpha, "ink_line")
                if self.r.random() < 0.10:
                    d = (b - a) * 0.5
                    self.trazo([a - d + self.r.normal(0, 2, 2), b + d], 1.1 * self.k, 0.6 * self.k, color, 0.5, "pencil")
                i += paso

    def costura(self, m: np.ndarray, base: np.ndarray, adentro: float) -> None:
        nucleo = ndi.binary_erosion(m, iterations=max(2, int(adentro * self.k)))
        cont, _ = cv2.findContours(nucleo.astype(np.uint8), cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)
        paso = max(4, int(9 * self.k))
        for c in cont:
            p = c[:, 0].astype(float)
            for i in range(0, len(p) - paso, paso):
                self.trazo([p[i], p[i + paso // 2]], 1.3 * self.k, 1.3 * self.k, base * 0.55, 0.75, "round_hard")
                self.trazo([p[i] + 1.3, p[i + paso // 2] + 1.3], 1.0 * self.k, 1.0 * self.k, base * 1.3, 0.45, "round_hard")

    # ------------------------------------------------------------------ pelo y rostro
    def pintar_pelo(self, m: np.ndarray, sombra: np.ndarray) -> None:
        if not m.any():
            return
        raiz, punta = rgb(self.f["pelo"]["raiz"]), rgb(self.f["pelo"]["puntas"])
        self.lienzo.img[m] = raiz * 0.85 + punta * 0.15
        self.lienzo.cover[m] = 1
        self.lienzo.clip = m.astype(np.float32)
        proy = []
        for me in self.mechones:
            p, z = self.v.proyectar(me["puntos"])
            proy.append((float(z.mean()), p, me))
        luz_y = self.v.proyectar(np.array([self.c.ojo + (0, 1.0, 0)]))[0][0][1]
        for _, p, me in sorted(proy, key=lambda t: t[0]):
            n = len(p)
            ancho = me["ancho"] * self.v.k
            hilos = 2 if me["suelto"] else 9
            tono = 0.86 + 0.3 * me["tono"]
            for h in range(hilos):
                u = self.r.uniform(-0.48, 0.48)
                corrido = self.r.normal(0, 0.10)
                for i in range(0, n - 1, 3):
                    j = min(i + 4, n - 1)
                    mid = (i + j) // 2
                    s = mid / (n - 1)
                    col = raiz + (punta - raiz) * _suave(0.12 + corrido, 0.85 + corrido, s)
                    col = col * tono * (1.0 - 0.28 * (u > 0.22))
                    brillo = np.exp(-((p[mid][1] - luz_y - 8 * self.k * np.sin(p[mid][0] * 0.05)) / (15 * self.k)) ** 2)   # banda de brillo
                    col = col + (np.array([1.0, 0.92, 0.78]) - col) * brillo * (0.55 if h % 3 == 0 else 0.2)
                    col = col * (1 - 0.3 * sombra[np.clip(int(p[mid][1]), 0, m.shape[0] - 1), np.clip(int(p[mid][0]), 0, m.shape[1] - 1)])
                    tang = p[j] - p[i]
                    lado = np.array([-tang[1], tang[0]]) / (np.linalg.norm(tang) + 1e-6)
                    q = [p[k] + lado * u * ancho[k] for k in (i, mid, j)]
                    ctrl = [q[0], 2 * q[1] - (q[0] + q[2]) / 2, q[2]]
                    g = max(1.0, 0.16 * ancho[mid]) if not me["suelto"] else 1.1 * self.k
                    self.trazo(ctrl, g * 1.15, g, col, 0.95, "ink_line")
        self.lienzo.clip = None
        self.linea(m, raiz * 0.55, 1.5, 0.7)

    def _visible(self, P3: np.ndarray) -> tuple:
        p, z = self.v.proyectar(np.atleast_2d(P3))
        W, H = self.v.size
        x, y = np.clip(p[:, 0].astype(int), 0, W - 1), np.clip(p[:, 1].astype(int), 0, H - 1)
        ids = self.buf["id"][y, x]
        nombres = np.array([q.nombre for q in self.piezas] + [""])[ids]
        return p, np.isin(nombres, ["piel", "ojos"]) & (z > self.buf["z"][y, x] - 0.25)

    def rostro(self) -> None:
        c, a, k = self.c, self.c.a, self.k
        if np.cos(self.v.giro) < -0.25:
            return
        cara = A.puntos_de_la_cara(a)
        borde = A.bordes_de_parpado(a)
        nombres = [p.nombre for p in self.piezas]
        ojos_m = self.buf["id"] == nombres.index("ojos")
        piel = rgb(self.f["piel"])
        for s in "LR":
            centro = A.punta(a, c.M, "eye." + s)
            sup, inf = c.V[borde["sup_" + s]], c.V[borde["inf_" + s]]
            p_sup, vis = self._visible(sup)
            if vis.sum() < 4:
                continue
            p_inf = self.v.proyectar(inf)[0]
            # párpados como una sola curva cada uno (los vértices sueltos quiebran el borde)
            a0, a1 = p_sup[0], p_sup[-1]
            medio = (a0 + a1) / 2
            t = np.linspace(0, 1, 9)[:, None]
            curva = lambda h: (1 - t) ** 2 * a0 + 2 * t * (1 - t) * (medio + (0, h)) + t ** 2 * a1       # noqa: E731
            h_sup = float((p_sup[1:-1, 1] - medio[1]).min())
            h_inf = float((p_inf[1:-1, 1] - medio[1]).max())
            p_sup, p_inf = curva(h_sup * 1.35), curva(h_inf * 1.3)
            forma = np.zeros(ojos_m.shape, np.uint8)
            cv2.fillPoly(forma, [np.concatenate([p_sup, p_inf[::-1]]).astype(np.int32)], 1)
            forma = forma.astype(bool) & (ojos_m | (self.buf["id"] == nombres.index("piel")))
            self.lienzo.img[forma] = (0.66, 0.59, 0.56)
            self.lienzo.clip = forma.astype(np.float32)
            iris = self.v.proyectar(np.array([centro + (0, 0, 0.17)]))[0][0]
            rad = 0.10 * self.v.k
            for escala, color in ((2.1, rgb(self.f["ojos"]) * 0.45), (1.75, rgb(self.f["ojos"])), (0.85, np.array([0.06, 0.04, 0.04]))):
                self.trazo([iris - (0.3, 0), iris + (0.3, 0)], rad * escala, rad * escala, color, 1.0, "round_hard")
            self.trazo([iris + (-rad * .45, -rad * .5), iris + (-rad * .3, -rad * .5)], rad * .5, rad * .5, np.array([1.0, 0.97, 0.92]), 0.95, "round_hard")
            self.trazo([p_sup[0], p_sup.mean(0) + (0, 2 * k), p_sup[-1]], 7 * k, 5 * k, TINTA, 0.35)    # sombra del párpado
            self.lienzo.clip = None
            for pts, w, al in ((p_sup, 3.8, 0.97), (p_inf, 1.1, 0.55)):
                for i in range(len(pts) - 1):
                    self.trazo([pts[i], pts[i + 1]], w * k, w * k, TINTA, al, "ink_line")
            self.trazo([p_sup[0] + (0, -5 * k), p_sup.mean(0) + (0, -9 * k), p_sup[-1] + (0, -4 * k)], 1.3 * k, 1.0 * k, piel * 0.58, 0.6, "ink_pen")
            o = centro
            arco = np.array([o + (np.sign(o[0]) * dx, dy, 0.30 - 0.25 * max(dx, 0)) for dx, dy in ((-0.23, 0.255), (-0.06, 0.292), (0.12, 0.308), (0.31, 0.262))])
            p_ceja, vis_c = self._visible(arco + (0, 0, 0.05))
            pelo_c = rgb(self.f["pelo"]["raiz"]) * 1.1
            if vis_c.sum() >= 2:
                for i in range(3):
                    for _ in range(12):
                        t = self.r.random()
                        q = p_ceja[i] * (1 - t) + p_ceja[i + 1] * t + self.r.normal(0, 0.9 * k, 2)
                        d = (p_ceja[i + 1] - p_ceja[i])
                        d = d / (np.linalg.norm(d) + 1e-6) * 7 * k + (0, -2.0 * k)
                        self.trazo([q - d / 2, q + d / 2], 2.8 * k, 0.8 * k, pelo_c, 0.85, "ink_pen")
        # boca
        ids = [cara[n] for n in ("comisura_R", "labio_sup", "comisura_L", "labio_inf", "aleta_L", "aleta_R", "nariz")]
        p, vis = self._visible(c.V[ids])
        if vis[[1, 3]].any():
            cr, ls, cl, li = p[0], p[1], p[2], p[3]
            medio = (ls + li) / 2
            medio[1] = max(medio[1], (cr[1] + cl[1]) / 2)
            labio = np.array([0.66, 0.34, 0.32])
            alto, bajo = medio[1] - ls[1], li[1] - medio[1]
            sup = [cr, ls + (cr - ls) * 0.45 + (0, -alto * 0.15), ls + (cr - ls) * 0.14 + (0, -alto * 0.1), ls + (0, alto * 0.2), ls + (cl - ls) * 0.14 + (0, -alto * 0.1),
                   ls + (cl - ls) * 0.45 + (0, -alto * 0.15), cl, medio + (cl - medio) * 0.4, medio, medio + (cr - medio) * 0.4]
            inf = [cr, medio + (cr - medio) * 0.4, medio, medio + (cl - medio) * 0.4, cl, li + (cl - li) * 0.45, li, li + (cr - li) * 0.45]
            for pts, col, al in ((sup, labio * 0.86, 0.9), (inf, labio * 1.08, 0.85)):
                forma = np.zeros(ojos_m.shape, np.uint8)
                cv2.fillPoly(forma, [np.array(pts).astype(np.int32)], 1)
                suave = ndi.gaussian_filter(forma.astype(np.float32), 1.0 * k)[..., None] * al
                self.lienzo.img[:] = self.lienzo.img * (1 - suave) + col.astype(np.float32) * suave
            self.trazo([cr, medio + (0, 1.2 * k), cl], 2.4 * k, 2.0 * k, labio * 0.38, 0.95, "ink_pen")
            self.trazo([li + (-4 * k, -bajo * 0.45), li + (4 * k, -bajo * 0.45)], 2.8 * k, 2.0 * k, np.array([0.93, 0.70, 0.66]), 0.7)
        if vis[4:].any():
            al_l, al_r, nariz = p[4], p[5], p[6]
            for q, sg in ((al_l, 1), (al_r, -1)):
                self.trazo([q + (0, -2 * k), q + (-sg * 1.5 * k, 2.5 * k), q * 0.55 + nariz * 0.45 + (0, 6 * k)], 2.0 * k, 1.0 * k, piel * 0.55, 0.65, "ink_pen")
            self.trazo([nariz + (-2 * k, -7 * k), nariz + (0, -3 * k)], 5 * k, 3 * k, np.array([1.0, 0.90, 0.80]), 0.45)
        for s, idx in (("L", cara["aleta_L"]), ("R", cara["aleta_R"])):     # rubor
            q, vis_r = self._visible(c.V[[idx]] + (np.array([0.32 if s == "L" else -0.32, 0.12, -0.05])))
            if vis_r[0]:
                self.trazo([q[0] - (7 * k, 0), q[0] + (7 * k, 0)], 20 * k, 20 * k, np.array([0.80, 0.40, 0.36]), 0.16)

    # ------------------------------------------------------------------ cel / anime (3D con 2D sin render: la forma da las bandas)
    def cel(self) -> np.ndarray:
        """Color plano por capa, sombra y brillo en bandas de borde neto según la forma, línea limpia. `ficha["cel"]["bandas"]`: 2 o 3."""
        W, H = self.v.size
        yy = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
        self.lienzo.img[:] = (1 - yy) * np.array([0.86, 0.87, 0.89], np.float32) + yy * np.array([0.70, 0.72, 0.76], np.float32)
        # la línea cae donde está el canto de verdad: acá no valen las capas adelantadas de la pintura
        reales = [dataclasses.replace(q, extra={**q.extra, "adelante": min(q.extra.get("adelante", 0.0), 0.06)}) for q in self.piezas]
        pintada, self.buf = self.buf, mirar(reales, self.v)
        ids = self.buf["id"]
        bandas = int(self.f.get("cel", {}).get("bandas", 2))
        grosor = float(self.f.get("linea", {}).get("grosor", 1.0))
        sombra = self.sombra_proyectada()
        luz = self.buf["normal"] @ self.luz
        pelo = len(self.piezas) - 1
        for n, p in enumerate(self.piezas):
            m = ids == n
            if not m.any() or n == pelo:
                continue
            base = rgb(p.color)
            frio = np.array([0.80, 0.64, 0.66] if p.material == "piel" else [0.64, 0.58, 0.72], np.float32)
            col = np.tile(base, (int(m.sum()), 1))
            peso = ndi.gaussian_filter(m.astype(np.float32), 4 * self.k)                   # las bandas siguen la forma grande, no cada arruga
            forma = (ndi.gaussian_filter(np.where(m, luz, 0.0).astype(np.float32), 4 * self.k) / np.maximum(peso, 1e-6))[m]
            en_sombra = (forma < (0.30 if p.material == "piel" else 0.42)) | (sombra[m] > 0.34)
            col[en_sombra] = base * frio
            if bandas >= 3:
                col[(forma > 0.93) & ~en_sombra] = base + (1.0 - base) * 0.18
                col[forma < 0.08] = base * frio * 0.78
            self.lienzo.img[m] = col
            if "suela" in p.extra:
                self.lienzo.img[m & (self.buf["pos"][..., 1] < p.extra["suela"])] *= 0.5
        self.lienzo.cover[ids >= 0] = 1
        for n, p in enumerate(self.piezas):
            m = ids == n
            if m.sum() > 30 and n != pelo and p.nombre != "ojos":
                self.linea(m, rgb(p.color) * 0.22, (1.9 if p.material != "piel" else 1.4) * grosor, 1.0)
        self.rostro()
        m = ids == pelo
        self.pintar_pelo(m, sombra)
        if m.any():                                                      # el pelo también en planos: tres tonos, según lo pintado
            img = self.lienzo.img
            brillo = img[m] @ np.array([0.3, 0.6, 0.1], np.float32)
            cortes = np.quantile(brillo, [0.42, 0.90])
            tono = rgb(self.f["pelo"]["raiz"]) * 0.45 + rgb(self.f["pelo"]["puntas"]) * 0.55
            plano = np.stack([tono * 0.62, tono, tono + (1.0 - tono) * 0.35])
            mapa = np.zeros(ids.shape, int)
            mapa[m] = np.digitize(brillo, cortes)
            mapa = ndi.median_filter(mapa, size=max(3, int(5 * self.k)))
            img[m] = plano[mapa[m]]
            self.linea(m, tono * 0.3, 1.8 * grosor, 1.0)
        self.linea(ids >= 0, TINTA * 0.8, 3.4 * grosor, 1.0)
        self.buf = pintada
        return self.lienzo.image()

    # ------------------------------------------------------------------ todo
    def pintar(self) -> np.ndarray:
        self.fondo()
        sombra = self.sombra_proyectada()
        ids = self.buf["id"]
        for n, p in enumerate(self.piezas):
            m = ids == n
            if not m.any() or p.material == "pelo":
                continue
            base = rgb(p.color)
            self.lienzo.clip = m.astype(np.float32)
            self.tonos(base, m, sombra, piel=p.material == "piel")
            if p.nombre != "ojos":
                self.pincelada_de_volumen(m, 9, 16, 9, 0.5, 0.035 if p.material == "piel" else 0.085)
                self.textura(p.material, m)
            if "suela" in p.extra:
                suela = m & (self.buf["pos"][..., 1] < p.extra["suela"])
                self.lienzo.img[suela] *= np.array([0.45, 0.42, 0.42], np.float32)
                self.linea(suela, TINTA, 1.6)
            if p.material in ("lona", "sarga", "cuero") and p.nombre != "correa":
                self.costura(m, base, 7)
            self.lienzo.clip = None
        for n, p in enumerate(self.piezas):
            m = ids == n
            if m.sum() > 30 and p.material != "pelo" and p.nombre != "ojos":
                self.linea(m, rgb(p.color) * 0.28 + TINTA * 0.45, 2.3 if p.material != "piel" else 1.7)
        salto = np.hypot(ndi.sobel(np.where(ids >= 0, self.buf["z"], 0.0), 0), ndi.sobel(np.where(ids >= 0, self.buf["z"], 0.0), 1)) > 1.4
        pliegue = salto & ndi.binary_erosion(ids >= 0, iterations=3) & (ids != len(self.piezas) - 1)
        for p in self.puntos_en(pliegue, 3.0):                             # líneas internas: un brazo sobre el torso, un pliegue hondo
            self.trazo([p, p + 1], 1.7 * self.k, 1.4 * self.k, TINTA, 0.6, "ink_line")
        self.rostro()
        self.pintar_pelo(ids == len(self.piezas) - 1, sombra)
        self.linea((ids >= 0) & (ids != len(self.piezas) - 1), TINTA, 2.6, 0.8)
        if self.f.get("medio"):
            fino = np.isin(ids, [n for n, p in enumerate(self.piezas) if p.material in ("piel", "ojo")])
            return medios.repintar(self.lienzo.image(), ids >= 0, self.f["medio"], self.k, self.f["semilla"], fino)
        return self.lienzo.image()
