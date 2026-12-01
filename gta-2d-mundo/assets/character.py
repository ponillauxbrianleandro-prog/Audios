"""
assets/character.py -- Héroe "NICO-STYLE" (rig 2.5D: esqueleto 3D proyectado a 2D)
================================================================================
Idea: el esqueleto vive en 3D (a=adelante, b=arriba, c=derecha del personaje), se
rota por `yaw` y se proyecta con cámara ortográfica inclinada. Cada pieza (piernas,
brazos, torso de chaqueta, cabeza, pelo, lentes, cadena) se dibuja en 2D con
cel-shading+tinta, ordenada por profundidad. Resultado: puede caminar de perfil,
girar la espalda para mirar una vitrina o girar 3/4 hacia cámara — sin ser 3D real.

Ropa y accesorios son PARAMS intercambiables (ver CHAR_PARAMS).
"""
import math
import numpy as np
from scipy.spatial import ConvexHull
from engine.core import *

CHAR_PARAMS = dict(
    height=420,                       # px de diseño (suela -> coronilla sin pelo)
    skin="#d9a37a",
    jacket="#8c7a2c", jacket_lining="#d9622b", jacket_rib="#4a4632", jacket_stripe="#efe6c8",
    shirt="#b83a35", shirt2="#20475a",      # franela gruesa a cuadros (rojo/azul petróleo)
    jeans="#2b4777", jeans_wear="#5f86b8",
    boots="#b06a30", boot_sole="#e8dcc0",
    hair_root="#e8c36a", hair_tip="#ff3d8b", hair_side="#2b2320",
    chain="#f2c94c",
    glasses_frame="#14121a", lens_a="#2a6f86", lens_b="#0b1e2c",
    quiff=1.35,                       # altura del jopo (0.6 – 1.6)
    glasses=True, chain_on=True, hair_style="pompadour",
    pitch=11.0,                       # inclinación de cámara (grados)
)

def _rot_pt(pt, deg):
    r = math.radians(deg)
    return (pt[0] * math.cos(r) - pt[1] * math.sin(r), pt[0] * math.sin(r) + pt[1] * math.cos(r))

class Rig:
    """Evalúa pose -> posiciones 3D -> proyección a pantalla."""
    def __init__(self, params=None):
        self.p = dict(CHAR_PARAMS)
        if params:
            self.p.update(params)
        self.cp = math.cos(math.radians(self.p["pitch"]))
        self.sp = math.sin(math.radians(self.p["pitch"]))
        self.k = self.p["height"] / 420.0

    # --- transformaciones
    def setup(self, pose, x, y):
        self.pose = pose
        self.ox, self.oy = x, y
        th = math.radians(pose.get("yaw", 0.0))
        self.th = th
        self.F = (math.cos(th), 0.0, -math.sin(th))
        self.R = (math.sin(th), 0.0, math.cos(th))
        self.solve()

    def w(self, a, b, c, ox=0.0, oy=0.0, oz=0.0, F=None, R=None):
        """local(a,b,c)->mundo (X,Y,Z)."""
        F = F or self.F
        R = R or self.R
        return (a * F[0] + c * R[0] + ox, b + oy, a * F[2] + c * R[2] + oz)

    def prj(self, P3):
        X, Y, Z = P3
        return (self.ox + X * self.k, self.oy - (Y * self.cp - Z * self.sp) * self.k)

    # --- esqueleto
    def solve(self):
        ps = self.pose
        ph = ps.get("phase", 0.0)
        amp = ps.get("amp", 0.0)
        k = self.k
        J = {}
        self.J = J
        legs = {}
        for side, s in (("R", 0.0), ("L", math.pi)):
            q = ph + s
            th = math.radians(27 * amp * math.sin(q) + ps.get("stance_" + side, 0.0))
            kap = math.radians(amp * (5 + 54 * max(0.0, math.cos(q - 0.25)) ** 1.4) + ps.get("knee_" + side, 0.0))
            rho = math.radians(amp * (-38 * max(0.0, -math.sin(q)) ** 1.2 + 16 * max(0.0, math.sin(q)) ** 2))
            legs[side] = (th, kap, rho)
        # altura de pelvis: apoyar el pie más bajo en el suelo
        low = 1e9
        L1, L2 = 102.0, 98.0
        for side, (th, kap, rho) in legs.items():
            hipY = 0.0
            kn = (L1 * math.sin(th), hipY - L1 * math.cos(th))
            an = (kn[0] + L2 * math.sin(th - kap), kn[1] - L2 * math.cos(th - kap))
            for off in ((-15, -19), (48, -19)):
                o = _rot_pt(off, math.degrees(rho))
                low = min(low, an[1] + o[1])
        pelvisY = -low + 0.0
        bob = ps.get("bob", 0.0)
        pelvisY += bob
        lean = math.radians(ps.get("lean", 3.0))
        sway = ps.get("sway", 0.0)               # desplazamiento lateral de cadera (idle)
        # apertura lateral de piernas
        hipw = 19.0
        J["pelvis"] = (0.0, pelvisY, sway)
        for side, sgn in (("R", 1.0), ("L", -1.0)):
            th, kap, rho = legs[side]
            hip = (0.0, pelvisY, sgn * hipw + sway)
            stw = ps.get("stance_w", 0.0)
            kn = (L1 * math.sin(th), pelvisY - L1 * math.cos(th), sgn * (hipw + 2.0 + stw * 0.5) + sway)
            an = (kn[0] + L2 * math.sin(th - kap), kn[1] - L2 * math.cos(th - kap), sgn * (hipw + 1.0 + stw) + sway)
            heel = _rot_pt((-15, -19), math.degrees(rho))
            toe = _rot_pt((48, -19), math.degrees(rho))
            ball = _rot_pt((30, -19), math.degrees(rho))
            J["hip" + side] = hip
            J["knee" + side] = kn
            J["ankle" + side] = an
            J["heel" + side] = (an[0] + heel[0], an[1] + heel[1], an[2])
            J["ball" + side] = (an[0] + ball[0], an[1] + ball[1], an[2])
            J["toe" + side] = (an[0] + toe[0], an[1] + toe[1], an[2])
        # columna
        sp_len = 125.0
        J["waist"] = (math.sin(lean) * 30, pelvisY + 31, sway * 0.6)
        J["chest"] = (math.sin(lean) * 85, pelvisY + 88, sway * 0.2)
        J["neck"] = (math.sin(lean) * sp_len + 2, pelvisY + 133 + ps.get("breath", 0.0), 0.0)
        # hombros (con torsión opuesta a las caderas al caminar)
        twist = math.radians(ps.get("shoulder_twist", 0.0) * amp * math.sin(ph))
        self.sF = (math.cos(self.th + twist), 0.0, -math.sin(self.th + twist))
        self.sR = (math.sin(self.th + twist), 0.0, math.cos(self.th + twist))
        self.spine_lean = lean
        shw = 47.0
        shy = J["neck"][1] - 12
        for side, sgn in (("R", 1.0), ("L", -1.0)):
            sh = (J["neck"][0] - 4, shy - sgn * ps.get("shoulder_tilt", 0.0), sgn * shw)
            J["sh" + side] = sh
        # brazos
        U1, U2 = 74.0, 66.0
        sw = 24 * amp * math.sin(ph)
        arms = {
            "R": (-sw + ps.get("arm_R", 4.0), 10 + 16 * max(0, -math.sin(ph)) * amp + ps.get("elbow_R", 0.0), ps.get("abd_R", 7.0)),
            "L": (sw + ps.get("arm_L", 4.0), 10 + 16 * max(0, math.sin(ph)) * amp + ps.get("elbow_L", 0.0), ps.get("abd_L", 7.0)),
        }
        for side, sgn in (("R", 1.0), ("L", -1.0)):
            al, be, ab = arms[side]
            al_r, be_r, ab_r = map(math.radians, (al, be, ab))
            sh = J["sh" + side]
            # dirección en local del hombro: a=sin(al)*cos(ab), b=-cos(al), c=sgn*sin(ab)
            def dirv(alpha, ab_):
                return (math.sin(alpha) * math.cos(ab_), -math.cos(alpha) * math.cos(ab_), sgn * math.sin(ab_))
            d1 = dirv(al_r, ab_r)
            el = self._wl(sh, tuple(U1 * v for v in d1), self.sF, self.sR)
            d2 = dirv(al_r + be_r, ab_r * 0.6)
            wr = self._wl(el, tuple(U2 * v for v in d2), self.sF, self.sR)
            J["elbow" + side] = el
            J["wrist" + side] = wr
            hd = dirv(al_r + be_r * 1.15, ab_r * 0.4)
            J["hand" + side] = self._wl(wr, tuple(36 * v for v in hd), self.sF, self.sR)
        # cabeza
        hy = math.radians(ps.get("head_yaw", ps.get("yaw", 0.0)))
        self.hF = (math.cos(hy), 0.0, -math.sin(hy))
        self.hR = (math.sin(hy), 0.0, math.cos(hy))
        self.hpitch = math.radians(ps.get("head_pitch", 0.0))
        nk = J["neck"]
        J["head"] = (nk[0] + 5 * self.F[0] + 7 * math.sin(lean), nk[1] + 44, nk[2] + 5 * self.F[2])

    def _wl(self, o, v, F, R):
        # v ya está en (a,b,c) local del hombro -> mundo, origen o (mundo)
        return (o[0] + v[0] * F[0] + v[2] * R[0], o[1] + v[1], o[2] + v[0] * F[2] + v[2] * R[2])

    def J2(self, name):
        return self.prj(self.J[name])

    # --- punto en marco local del cuerpo (rota pelvis→mundo)
    def bw(self, a, b, c, base):
        o = self.J[base]
        return self.w(a, b, c, o[0], 0.0, o[2])

    # cabeza: punto local -> mundo
    def hw(self, a, b, c):
        h = self.J["head"]
        # pitch (inclinación de cabeza) en el plano a-b local
        cs, sn = math.cos(self.hpitch), math.sin(self.hpitch)
        a, b, c = a * 1.16, b * 1.16, c * 1.16
        a2, b2 = a * cs - b * sn, a * sn + b * cs
        return (h[0] + a2 * self.hF[0] + c * self.hR[0], h[1] + b2, h[2] + a2 * self.hF[2] + c * self.hR[2])

# ---------------------------------------------------------------------- piezas
def _hull_path(pts2, closed_smooth=True, tension=0.4):
    pts = np.array(pts2)
    h = ConvexHull(pts)
    ring = [tuple(pts[i]) for i in h.vertices]
    return smooth(ring, True, tension)

def _hullpts(pts2):
    pts = np.array(pts2)
    h = ConvexHull(pts)
    return [tuple(pts[i]) for i in h.vertices]

def _limb(cv, rig, names, radii, base, tintc=None, ink=2.6, grimeamt=0.25, seed=1):
    pts = [rig.J2(n) for n in names]
    r = [x * rig.k for x in radii]
    pth = tube(pts, r)
    cel(cv, pth, hx(base), ink=ink, tint=tintc)
    if grimeamt:
        grime(cv, pth, grimeamt, freq=0.06, seed=seed)
    return pth, pts

def draw_leg(cv, rig, side):
    p = rig.p
    k = rig.k
    hip, kn, an = rig.J2("hip" + side), rig.J2("knee" + side), rig.J2("ankle" + side)
    # jean
    pth = tube([hip, kn, an], [29 * k, 22 * k, 17.5 * k])
    cel(cv, pth, hx(p["jeans"]), ink=2.7, vol=0.65)
    grime(cv, pth, 0.6, freq=0.14, seed=4 if side == "R" else 5)
    # desgaste de rodilla + costura
    cv.save()
    cv.clipPath(pth, skia.ClipOp.kIntersect, True)
    cv.drawCircle(kn[0] - 3 * k, kn[1] - 2 * k, 10 * k, fill(hx(p["jeans_wear"]), 0.5, blur=4 * k))
    seam = [(hip[0] + (kn[0] - hip[0]) * t + 7 * k, hip[1] + (kn[1] - hip[1]) * t) for t in (0.1, 0.5, 0.95)]
    seam2 = [(kn[0] + (an[0] - kn[0]) * t + 5 * k, kn[1] + (an[1] - kn[1]) * t) for t in (0.0, 0.5, 1.0)]
    for sm in (seam, seam2):
        pe = skia.DashPathEffect.Make([3 * k, 2.5 * k], 0)
        pp = stroke(hx("#e8c874"), 1.1 * k, 0.8)
        pp.setPathEffect(pe)
        pa = skia.Path()
        pa.moveTo(*sm[0]); pa.quadTo(*sm[1], *sm[2])
        cv.drawPath(pa, pp)
    # arrugas
    for t in (0.55, 0.7):
        cx, cy = hip[0] + (kn[0] - hip[0]) * t, hip[1] + (kn[1] - hip[1]) * t
        line(cv, [(cx - 15 * k, cy), (cx - 2 * k, cy + 3 * k)], hx("#15223e"), 1.8 * k, 0.55)
    for t in (0.35, 0.55):
        cx, cy = kn[0] + (an[0] - kn[0]) * t, kn[1] + (an[1] - kn[1]) * t
        line(cv, [(cx - 13 * k, cy), (cx + 2 * k, cy + 3 * k)], hx("#15223e"), 1.8 * k, 0.5)
    cv.restore()
    # bota
    heel, ball, toe = rig.J2("heel" + side), rig.J2("ball" + side), rig.J2("toe" + side)
    shaft = tube([(an[0] + (kn[0] - an[0]) * 0.14, an[1] + (kn[1] - an[1]) * 0.14), an], [17 * k, 17.5 * k])
    cel(cv, shaft, hx(p["boots"]), ink=2.6)
    foot = tube([(heel[0] + 2 * k, heel[1] - 8 * k), (ball[0], ball[1] - 7.5 * k), (toe[0] - 2 * k, toe[1] - 6.2 * k)],
                [15.5 * k, 14.2 * k, 11 * k])
    cel(cv, foot, hx(p["boots"]), ink=2.6)
    grime(cv, foot, 0.6, freq=0.16, seed=9)
    # suela clara con tacos
    sole = tube([(heel[0] + 1 * k, heel[1] + 0.5 * k), (ball[0], ball[1] + 0.5 * k), (toe[0] - 1 * k, toe[1] + 0.5 * k)],
                [4.2 * k, 4.2 * k, 4.2 * k])
    cel(cv, sole, hx(p["boot_sole"]), ink=2.0, vol=0.3)
    # cordones
    for t in (0.25, 0.45, 0.65):
        x = an[0] + (ball[0] - an[0]) * t * 0.5 + 3 * k
        y = an[1] - 6 * k + t * 6 * k
        line(cv, [(x - 5 * k, y - 4 * k), (x + 5 * k, y - 1 * k)], hx("#e8dcc0"), 1.6 * k, 0.9)
    # puntera brillo
    cv.drawCircle(toe[0] - 6 * k, toe[1] - 11 * k, 3.5 * k, fill(hx("#ffd9a0"), 0.5, blur=2 * k))

def draw_arm(cv, rig, side, front=True):
    p = rig.p
    k = rig.k
    sh, el, wr, hd = (rig.J2(n + side) for n in ("sh", "elbow", "wrist", "hand"))
    # mano (piel)
    hand = tube([wr, hd], [11 * k, 10 * k])
    # manga
    sleeve = tube([sh, el, wr], [30 * k, 24 * k, 20.5 * k])
    cel(cv, hand, hx(p["skin"]), ink=2.4, tint=None)
    # dedos: líneas
    hv = (hd[0] - wr[0], hd[1] - wr[1])
    L = math.hypot(*hv) or 1
    ux, uy = hv[0] / L, hv[1] / L
    for o in (-3, 0, 3):
        line(cv, [(hd[0] - ux * 4 * k + uy * o * k, hd[1] - uy * 4 * k - ux * o * k), (hd[0] + ux * 2 * k + uy * o * k, hd[1] + uy * 2 * k - ux * o * k)], hx("#2a1812"), 1.2 * k, 0.6)
    cel(cv, sleeve, hx(p["jacket"]), ink=2.9, vol=0.6)
    grime(cv, sleeve, 0.55, freq=0.14, seed=11)
    # arrugas de codo
    cv.save()
    cv.clipPath(sleeve, skia.ClipOp.kIntersect, True)
    for i, o in enumerate((-6, 0, 6)):
        line(cv, [(el[0] - 20 * k, el[1] + o * k * 1.4 + 2), (el[0], el[1] + o * k * 1.4 - 3), (el[0] + 14 * k, el[1] + o * k * 1.4 + 1)], hx("#2a2410"), 1.6 * k, 0.5)
    # sombra bajo hombro
    cv.drawCircle(sh[0], sh[1], 24 * k, fill(hx("#1b1530"), 0.0))
    cv.restore()
    # puño acanalado
    ex, ey = wr[0] - (wr[0] - el[0]) * 0.22, wr[1] - (wr[1] - el[1]) * 0.22
    cuff = tube([(ex, ey), (wr[0] + (wr[0] - el[0]) * 0.04, wr[1] + (wr[1] - el[1]) * 0.04)], [19.5 * k, 19.0 * k])
    cel(cv, cuff, hx(p["jacket_rib"]), ink=2.4, vol=0.4)
    # reloj/pulsera dorada en brazo cercano
    if side == "R":
        bx, by = wr[0] + (el[0] - wr[0]) * 0.02, wr[1] + (el[1] - wr[1]) * 0.02

def draw_torso(cv, rig):
    p = rig.p
    k = rig.k
    J = rig.J
    th = rig.th
    ct, st = math.cos(th), math.sin(th)
    pel, ch, nk = J["pelvis"], J["chest"], J["neck"]
    # secciones (b relativo a pelvis, a-centro, semi-ancho lateral, semi-prof)
    ps = rig.pose
    flare = ps.get("hem_flare", 0.0)
    secs = [
        (4, -2 + flare, 52, 36),     # dobladillo
        (24, 0, 55, 38),
        (52, 3, 58, 40),
        (82, 6, 62, 41),            # pecho robusto
        (104, 7, 64, 39),
        (120, 6, 58, 33),           # hombros
        (130, 4, 38, 26),           # base de cuello
    ]
    # eje del torso: interp de pelvis->chest->neck en (a, y)
    def axis(bb):
        t = bb / 133.0
        if t < 0.46:
            u = t / 0.46
            A = pel[0] + (J["chest"][0] - pel[0]) * u
            Y = pel[1] + (J["chest"][1] - pel[1]) * u
            Zc = pel[2] + (J["chest"][2] - pel[2]) * u
        else:
            u = (t - 0.46) / 0.54
            A = J["chest"][0] + (J["neck"][0] - J["chest"][0]) * u
            Y = J["chest"][1] + (J["neck"][1] - J["chest"][1]) * u
            Zc = J["chest"][2] + (J["neck"][2] - J["chest"][2]) * u
        return A, Y, Zc
    left, right, mids = [], [], []
    sx = lambda X, Y, Z: rig.prj((X, Y, Z))
    twistF = rig.sF
    for (bb, ca, sc, sa) in secs:
        A, Y, Zc = axis(bb)
        # el eje A es en mundo X (ya avanzó con lean); añade offset a-local con yaw
        cxw = A + ca * rig.F[0]
        czw = Zc + ca * rig.F[2]
        ext = math.sqrt((sa * ct) ** 2 + (sc * st) ** 2)
        ext_z = math.sqrt((sa * st) ** 2 + (sc * ct) ** 2)
        lx, ly = sx(cxw - ext, Y, czw)
        rx, ry = sx(cxw + ext, Y, czw)
        # vista: el elipse es más baja en z cercano, pero conservamos línea de hombros
        left.append((lx, ly + (ext_z * rig.sp * 0.0) * k))
        right.append((rx, ry))
        mids.append(sx(cxw, Y, czw))
    ring = left + right[::-1]
    # hem inferior curvado (elipse)
    hemL, hemR = left[0], right[0]
    hemmid = ((hemL[0] + hemR[0]) / 2, (hemL[1] + hemR[1]) / 2 + 6 * k)
    ring = [hemL] + [hemmid] + [hemR] + right[1:] [::1] + left[::-1][:0]
    ring = [hemL, hemmid, hemR] + right[1:] + left[::-1][:-1]
    pth = smooth(ring, True, 0.42)
    # camisa asomando bajo la chaqueta (flanela) -- dibujada antes
    shirt_tail = poly([(hemL[0] + 3 * k, hemL[1] - 4 * k), (hemR[0] - 3 * k, hemR[1] - 4 * k),
                       (hemR[0] - 5 * k, hemR[1] + 15 * k), (hemmid[0], hemmid[1] + 22 * k), (hemL[0] + 5 * k, hemL[1] + 15 * k)])
    cel(cv, smooth([(hemL[0] + 4 * k, hemL[1] - 6 * k), (hemR[0] - 4 * k, hemR[1] - 6 * k),
                    (hemR[0] - 6 * k, hemR[1] + 14 * k), (hemmid[0], hemmid[1] + 22 * k),
                    (hemL[0] + 6 * k, hemL[1] + 14 * k)], True, 0.3), hx(p["shirt"]), ink=2.4)
    _plaid(cv, rig, shirt_tail, hemL, hemR, k)
    cel(cv, pth, hx(p["jacket"]), ink=3.2, vol=0.6, d=11 * k)
    grime(cv, pth, 0.6, freq=0.12, seed=21)
    cv.save()
    cv.clipPath(pth, skia.ClipOp.kIntersect, True)
    # dobladillo acanalado con rayas
    rib = poly([(hemL[0] - 8, hemL[1] - 20 * k), (hemR[0] + 8, hemR[1] - 20 * k), (hemR[0] + 8, hemR[1] + 20 * k),
                (hemmid[0], hemmid[1] + 18 * k), (hemL[0] - 8, hemL[1] + 20 * k)])
    cv.drawPath(rib, fill(hx(p["jacket_rib"]), 0.95))
    # costillas
    for i in range(1, 9):
        t = i / 9
        x = hemL[0] + (hemR[0] - hemL[0]) * t
        line(cv, [(x, hemL[1] - 20 * k), (x, hemL[1] + 20 * k)], hx("#000000"), 1.2 * k, 0.35)
    for off, wd in ((-12, 3.2), (-5.5, 3.2)):
        yy = (hemL[1] + hemR[1]) / 2 + off * k
        cv.drawPath(poly([(hemL[0] - 4, hemL[1] - 3 * k + (off + 12) * 0), (hemR[0] + 4, hemR[1] - 3 * k)]) if False else skia.Path(), fill(INK))
        line(cv, [(hemL[0] - 4, hemL[1] + off * k), (hemmid[0], hemmid[1] + off * k + 1 * k), (hemR[0] + 4, hemR[1] + off * k)],
             hx(p["jacket_stripe"]), wd * k, 0.95)
    # luz sobre hem
    # costura central trasera / lateral + arrugas del torso
    ml = mids[2]
    for j in (1, 2, 3):
        x0, y0 = mids[j]
        line(cv, [(x0 - 26 * k, y0 + 6 * k), (x0 - 4 * k, y0 + 9 * k), (x0 + 22 * k, y0 + 5 * k)], hx("#2a2410"), 1.8 * k, 0.45)
    # costura vertical (espalda): visible cuando de espalda
    back_vis = max(0.0, math.sin(th))
    if back_vis > 0.2:
        for j in range(len(mids) - 1):
            pass
        pts = [mids[i] for i in range(1, 6)]
        line(cv, pts, hx("#2a2410"), 2.0 * k, 0.55 * back_vis)
        # yugo de la espalda
        yk = mids[4]
        line(cv, [(yk[0] - 44 * k * back_vis, yk[1] - 4 * k), (yk[0] + 44 * k * back_vis, yk[1] - 4 * k)], hx("#2a2410"), 2 * k, 0.5)
    # forro naranja del cuello visible y parche en hombro
    # sombra de la chaqueta bajo el brazo
    cv.restore()
    return mids, left, right

def _plaid(cv, rig, path, hemL, hemR, k):
    p = rig.p
    cv.save()
    cv.clipPath(path, skia.ClipOp.kIntersect, True)
    w = hemR[0] - hemL[0]
    for i in range(0, 14):
        x = hemL[0] + i * w / 13
        cv.drawRect(skia.Rect.MakeXYWH(x, hemL[1] - 20, 5 * k, 80 * k), fill(hx(p["shirt2"]), 0.75))
    for j in range(0, 4):
        y = hemL[1] + j * 7 * k
        cv.drawRect(skia.Rect.MakeXYWH(hemL[0], y, w, 3 * k), fill(hx("#e8d9a8"), 0.35))
    cv.restore()
    cv.drawPath(path, stroke(INK, 2.2, 0.9)) if False else None

def draw_neck_collar(cv, rig, mids):
    p = rig.p
    k = rig.k
    J = rig.J
    nk = J["neck"]
    th = rig.th
    ct, st = math.cos(th), math.sin(th)
    sa, sc = 29, 33
    ext = math.sqrt((sa * ct) ** 2 + (sc * st) ** 2) * 0.92
    cx = nk[0] + 1 * rig.F[0]
    cy_b = nk[1]
    cz = nk[2]
    base = rig.prj((cx, cy_b - 6, cz))
    top = rig.prj((cx, cy_b + 22, cz))
    ex = ext * k
    # banda del cuello
    ry = max(6.0, (sc * abs(ct) + sa * abs(st)) * rig.sp * 0.55) * k
    band = punion(punion(oval(base[0], base[1], ex, ry), rect(base[0] - ex, top[1], ex * 2, base[1] - top[1])),
                  oval(top[0], top[1], ex, ry))
    # cuello (piel) -- sale del interior
    neck_top = rig.prj((J["head"][0] - 2 * rig.F[0], J["head"][1] - 18, J["head"][2]))
    neck = tube([(top[0], top[1] + 2), neck_top], [13.5 * k, 12 * k])
    # primero el interior
    inner = oval(top[0], top[1], ex * 0.82, ry * 0.9)
    cel(cv, band, hx(p["jacket"]), ink=3.0, vol=0.55)
    cel(cv, inner, hx(p["jacket_lining"]), ink=2.0, vol=0.3, shadow=0.5)
    cel(cv, neck, hx(p["skin"]), ink=2.4, vol=0.6)
    # cuello: sombra bajo mandíbula
    cv.save()
    cv.clipPath(neck, skia.ClipOp.kIntersect, True)
    cv.drawRect(skia.Rect.MakeXYWH(top[0] - 30, neck_top[1], 60, 14 * k), fill(hx("#3a1e2a"), 0.45, blur=5 * k))
    cv.restore()
    # borde de la banda frontal (pelo/forro) – línea de cremallera / costura
    line(cv, [(top[0] - ex, top[1]), (top[0] - ex, base[1])], hx("#1a1608"), 1.2 * k, 0.25)
    return top, ex, ry

def draw_chain(cv, rig):
    p = rig.p
    k = rig.k
    J = rig.J
    nk = J["neck"]
    th = rig.th
    pts = []
    vis = []
    for i in range(-14, 15):
        t = math.radians(i * 6.4)
        a = 30 * math.cos(t) + 3
        c = 34 * math.sin(t)
        bb = -6 - 52 * math.cos(t) ** 2.4 - 8
        wp = rig.w(a, nk[1] + bb, c, nk[0], 0, nk[2], F=rig.sF, R=rig.sR)
        # chain follows the chest; z visible?
        pts.append(rig.prj(wp))
        vis.append(wp[2])
    # dibuja segmentos con z>-3
    path = skia.Path()
    started = False
    for q, z in zip(pts, vis):
        if z > -2:
            if not started:
                path.moveTo(*q); started = True
            else:
                path.lineTo(*q)
        else:
            started = False
    if path.isEmpty():
        return
    cv.drawPath(path, stroke(INK, 7.4 * k, 0.9))
    pe = skia.DashPathEffect.Make([5.2 * k, 2.2 * k], 0)
    pg = stroke(hx(p["chain"]), 5.0 * k, 1.0, cap=skia.Paint.kButt_Cap)
    pg.setPathEffect(pe)
    cv.drawPath(path, pg)
    pe2 = skia.DashPathEffect.Make([2 * k, 5.4 * k], 1.0)
    ph = stroke(hx("#fff3b8"), 2.0 * k, 0.9, cap=skia.Paint.kButt_Cap)
    ph.setPathEffect(pe2)
    cv.drawPath(path, ph)
    # colgante
    mid = rig.w(33, nk[1] - 62, 0, nk[0], 0, nk[2], F=rig.sF, R=rig.sR)
    if mid[2] > -4:
        q = rig.prj(mid)
        pend = rrect(q[0] - 5.5 * k, q[1] - 2 * k, 11 * k, 16 * k, 3.5 * k)
        cel(cv, pend, hx(p["chain"]), ink=2.0, vol=0.6)
        cv.drawCircle(q[0] - 1 * k, q[1] + 3 * k, 1.8 * k, fill(hx("#fff6c8"), 0.95))

# ---------------------------------------------------------------------- cabeza
def draw_head(cv, rig):
    p = rig.p
    k = rig.k
    J = rig.J
    hw = rig.hw
    P2 = rig.prj
    # nube de puntos del cráneo / mandíbula
    sk = []
    for i in range(0, 14):
        v = math.radians(-75 + i * 12.5)
        for j in range(0, 18):
            u = math.radians(j * 20)
            a = 33 * math.cos(v) * math.cos(u)
            c = 29.5 * math.cos(v) * math.sin(u)
            b = 36 * math.sin(v)
            if b < -14:           # estrecha a mandíbula
                f = 0.72 + 0.28 * (b + 36) / 22.0
                c *= f
                a = a * (0.82 + 0.18 * f) + 0
            sk.append(P2(hw(a, b, c)))
    # mentón y nariz y quijada
    jaw = [P2(hw(27, -30, 0)), P2(hw(24, -35, 0)), P2(hw(20, -34, 11)), P2(hw(20, -34, -11)), P2(hw(10, -30, 16)), P2(hw(10, -30, -16))]
    nose = [P2(hw(37, -8, 0)), P2(hw(35, -10, 5)), P2(hw(35, -10, -5)), P2(hw(31, 4, 0))]
    skull = _hull_path(sk + jaw + nose, tension=0.38)
    # --- cuello ya dibujado; cráneo
    # orejas (se dibujan después del pelo); fade lateral
    skin = hx(p["skin"])
    tintk = tone(skin)
    lit, mid, sh, deep = tintk
    sh = mix(sh, hx("#6a2a3a"), 0.18)
    cel(cv, skull, skin, ink=3.0, vol=0.7, d=9 * k, tint=(lit, mid, sh, deep))
    # mandíbula con barba corta
    stub = []
    for i in range(0, 8):
        v = math.radians(-80 + i * 10)
        for j in range(0, 12):
            u = math.radians(j * 30)
            a = 31 * math.cos(v) * math.cos(u) * 0.95
            c = 28 * math.cos(v) * math.sin(u) * 0.9
            b = -12 + 24 * math.sin(v) * 0.9 - 14 * 0.0
            if b < 0:
                stub.append(P2(hw(a, b - 2, c)))
    stub += [P2(hw(26, -29, 0)), P2(hw(22, -33, 9)), P2(hw(22, -33, -9)), P2(hw(31, -12, 0))]
    cv.save()
    cv.clipPath(skull, skia.ClipOp.kIntersect, True)
    try:
        sp = _hull_path(stub, tension=0.35)
        cv.drawPath(sp, fill(hx("#2b1c18"), 0.38))
    except Exception:
        pass
    cv.restore()
    # --- facciales visibles
    face_vis = rig.hF[2] * -1 * 0 + (rig.hF[0] * 0)  # placeholder
    Fz = rig.hF[2]                           # <0 mira hacia cámara? (F_z=-sin)
    # nariz (sombra)
    tip = P2(hw(37, -8, 0))
    bridge = P2(hw(30, 3, 0))
    nostril = P2(hw(33, -10, 0))
    seen_front = math.cos(math.radians(rig.pose.get("head_yaw", rig.pose.get("yaw", 0)))) > -0.2
    hyaw = rig.pose.get("head_yaw", rig.pose.get("yaw", 0))
    back = math.sin(math.radians(hyaw))      # >0 de espaldas
    if back < 0.72:
        # sombra de nariz (lado opuesto a la luz)
        npth = poly([bridge, (tip[0] + 1 * k, tip[1] + 1.5 * k), (nostril[0] - 2 * k, nostril[1] + 3 * k)])
        cv.drawPath(npth, fill(hx("#5a2a2e"), 0.4))
        line(cv, [bridge, tip], hx("#e9b48a"), 1.6 * k, 0.55)
        # boca
        m1, m2 = P2(hw(30, -19, -8)), P2(hw(30, -19, 8))
        mc = P2(hw(32, -19.5, 0))
        pm = skia.Path(); pm.moveTo(*m1); pm.quadTo(*mc, *m2)
        cv.drawPath(pm, stroke(hx("#3a1616"), 2.2 * k, 0.85))
        lip = skia.Path(); lip.moveTo(*m1); lip.quadTo(P2(hw(31, -23, 0))[0], P2(hw(31, -23, 0))[1], *m2)
        cv.drawPath(lip, stroke(hx("#8a3a3a"), 2.0 * k, 0.5))
        # pómulo luz
        cx = P2(hw(24, -7, 15 if rig.hR[2] > 0 else -15))
        cv.drawCircle(cx[0], cx[1], 9 * k, fill(hx("#ffd2a0"), 0.18, blur=4 * k))
    # ceja
    # ---- lentes
    def lens_poly(side):
        s = 1 if side == "R" else -1
        pts = []
        cb, cc = 2.0, 13.4 * s
        for (da, db, dc) in ((0, 7.5, -8.8), (0, 7.5, 8.8), (0, -6.5, 8.8), (0, -6.5, -8.8)):
            pts.append(P2(hw(30.5 - abs(cc + dc) * 0.15, cb + db, cc + dc)))
        return pts
    lenses = {s: lens_poly(s) for s in ("R", "L")}
    if back < 0.9 and p.get("glasses", True):
        for s in ("R", "L"):
            pl = smooth(lenses[s], True, 0.5)
            lensp = (hx(p["lens_a"]), hx(p["lens_b"]))
            bb = pl.getBounds()
            gsh = lin((bb.left(), bb.top()), (bb.right(), bb.bottom()), [lensp[0], lensp[1], hx("#050a10")], [0, 0.55, 1])
            cv.drawPath(pl, fill(INK, shader=gsh))
            cv.save()
            cv.clipPath(pl, skia.ClipOp.kIntersect, True)
            cv.drawPath(poly([(bb.left(), bb.top()), (bb.left() + bb.width() * .5, bb.top()), (bb.left() + bb.width() * 0.15, bb.bottom()), (bb.left() - 4, bb.bottom())]),
                        fill(hx("#e6f6ff"), 0.45))
            cv.restore()
            cv.drawPath(pl, stroke(hx(p["glasses_frame"]), 3.2 * k, 1.0))
        # puente + patillas
        br = [lenses["R"][1] if False else None]
        # puente
        a1 = P2(hw(30.5, 4, 4.6)); a2 = P2(hw(30.5, 4, -4.6))
        line(cv, [a1, P2(hw(32, 5.5, 0)), a2], hx(p["glasses_frame"]), 3.0 * k, 1.0)
    for s in (1, -1):
        c_ = 29.5 * s
        # patilla hasta oreja (lado visible)
        t0 = P2(hw(27, 4.5, 22.4 * s))
        t1 = P2(hw(-1, 2.5, c_))
        zv = hw(0, 0, c_)[2]
        zc = hw(0, 0, 0)[2]
        if zv >= zc - 4 and p.get("glasses", True):
            line(cv, [t0, t1], hx(p["glasses_frame"]), 2.6 * k, 1.0)
    # ---- pelo corto degradado (nuca y laterales) -- cubre la parte trasera del cráneo
    fade = []
    for i in range(0, 8):
        v = math.radians(-35 + i * 11)
        for j in range(0, 20):
            u = math.radians(j * 18)
            a = 34.5 * math.cos(v) * math.cos(u)
            c = 31.0 * math.cos(v) * math.sin(u)
            b = 38.0 * math.sin(v) + 2
            if a > -1 or b < -12:
                continue                              # cara y patilla libres
            fade.append(hw(a, b, c))
    fp = _hull_path([P2(q) for q in fade], tension=0.3)
    cel(cv, fp, hx(p["hair_side"]), ink=2.2, vol=0.35, hl=0.5)
    grime(cv, fp, 0.8, freq=0.2, seed=2)
    # oreja
    for s in (1, -1):
        c_ = 29.0 * s
        zv = hw(0, 0, c_)[2]
        zc = hw(0, 0, 0)[2]
        if zv >= zc - 3:
            e = P2(hw(-3, -2, c_))
            ear = oval(e[0], e[1], 5.5 * k * max(0.35, abs(math.cos(math.radians(hyaw)) * 0.6 + 0.5 * abs(math.sin(math.radians(hyaw))))), 9.5 * k)
            cel(cv, ear, skin, ink=2.2, vol=0.5)
            cv.drawOval(skia.Rect.MakeXYWH(e[0] - 1.5 * k, e[1] - 4 * k, 3 * k, 8 * k), fill(hx("#7a3a30"), 0.4))
    # ---- jopo extravagante (perfil diseñado a mano -> hull 3D por ancho lateral)
    qf = p["quiff"]
    prof = [  # (a, b, semiancho)  pompadour: ola que sube hacia el frente
        (30, 29, 15), (38, 37, 12), (52, 48 + 3 * qf, 8), (62, 58 + 4 * qf, 4),
        (54, 68 + 5 * qf, 7), (38, 74 + 5 * qf, 11), (14, 72 + 4 * qf, 15),
        (-10, 62 + 3 * qf, 19), (-26, 50 + 2 * qf, 22), (-34, 36, 24), (-35, 20, 24),
        (-32, 8, 22), (-20, 20, 27), (0, 30, 28), (18, 31, 24),
    ]
    cap = []
    crest = []
    for (a_, b_, w_) in prof:
        crest.append(hw(a_, b_, w_))
        crest.append(hw(a_, b_, -w_))
    qpts = [P2(q) for q in cap + crest]
    qpath = _hull_path(qpts, tension=0.22)
    bq = qpath.getBounds()
    hsh = lin((bq.left() + bq.width() * 0.2, bq.bottom()), (bq.left() + bq.width() * 0.75, bq.top()),
              [hx(p["hair_root"]), mix(hx(p["hair_root"]), hx(p["hair_tip"]), 0.35), hx(p["hair_tip"])], [0.0, 0.55, 1.0])
    cel(cv, qpath, hx(p["hair_root"]), ink=3.0, vol=0.35, fill_shader=hsh, hl=0.55, d=7 * k)
    # mechones pintados (curvas con luz)
    cv.save()
    cv.clipPath(qpath, skia.ClipOp.kIntersect, True)
    for i in range(9):
        t = i / 8.0
        c_ = (t - 0.5) * 50
        pts = [hw(8 + 6 * (1 - abs(t - .5) * 2), 22, c_ * 0.9), hw(26, 44 + 16 * qf * (1 - abs(t - .5)), c_ * 0.6),
               hw(48 + 5 * (1 - abs(t - .5) * 2), 48 + 20 * qf * (1 - abs(t - .5)), c_ * 0.25)]
        pp = skia.Path()
        q0, q1, q2 = (P2(q) for q in pts)
        pp.moveTo(*q0); pp.quadTo(*q1, *q2)
        cv.drawPath(pp, stroke(hx("#fff2c8"), 2.2 * k, 0.5))
        cv.drawPath(pp, stroke(hx("#7a2a4a"), 1.4 * k, 0.28))
    cv.restore()
    # puntas afiladas
    for (c_, h_) in ((-9, 0), (0, 6), (9, 2)):
        tip_ = P2(hw(70 + h_, 62 + 4 * qf + h_ * 1.2, c_))
        b0 = P2(hw(52, 56 + 3 * qf, c_ - 6))
        b1 = P2(hw(52, 56 + 3 * qf, c_ + 6))
        cel(cv, smooth([b0, tip_, b1], True, 0.25), hx(p["hair_tip"]), ink=2.4, vol=0.3)
    # ceja
    if back < 0.72:
        for s in (1, -1):
            zv = hw(0, 0, 12 * s)[2]
            zc = hw(0, 0, 0)[2]
            if zv >= zc - 8:
                b0 = P2(hw(30, 14, 5 * s)); b1 = P2(hw(30, 15.5, 19 * s))
                line(cv, [b0, b1], hx("#2a1a14"), 3.8 * k, 0.9)

def draw_character(cv, x, y, pose, params=None, shadow=True, rig=None):
    """Dibuja al héroe con los pies (suela) en (x, y). `pose`: dict (ver anim/controller.py)."""
    rig = rig or Rig(params)
    rig.setup(pose, x, y)
    k = rig.k
    if shadow:
        # sombra proyectada larga (sol bajo a la izquierda -> sombra a la derecha)
        sx = pose.get("shadow_dx", 0.5)
        contact_shadow(cv, x + 24 * k, y + 2 * k, 190 * k, 20 * k, 0.5)
        sh = skia.Path()
        pts = []
        for n in ("ankleR", "kneeR", "hipR", "chest", "neck", "head"):
            q = rig.J2(n)
            pts.append((x + (q[0] - x) * 0.6 + (y - q[1]) * 0.55, y + (q[1] - y) * -0.0 + 4 * k + (y - q[1]) * 0.02))
        sh = tube([(x + 6, y + 6 * k), (x + 70 * k, y + 8 * k), (x + 150 * k, y + 12 * k)], [30 * k, 22 * k, 9 * k], smooth_out=True)
        cv.drawPath(sh, fill(hx("#241a3a"), 0.34, blur=7 * k))
    # orden de dibujo por profundidad Z
    parts = []
    zL = rig.J["hipL"][2]
    zR = rig.J["hipR"][2]
    def zlimb(side, names):
        return sum(rig.J[n + side][2] for n in names) / len(names)
    parts.append((zlimb("L", ("hip", "knee", "ankle")) - 0.0, "legL"))
    parts.append((zlimb("R", ("hip", "knee", "ankle")), "legR"))
    parts.append((zlimb("L", ("sh", "elbow", "wrist")), "armL"))
    parts.append((zlimb("R", ("sh", "elbow", "wrist")), "armR"))
    parts.sort(key=lambda t: t[0])
    # piernas siempre detrás del torso; brazos según z
    legs = [t for t in parts if t[1].startswith("leg")]
    arms = [t for t in parts if t[1].startswith("arm")]
    for z, nm in legs:
        draw_leg(cv, rig, nm[-1])
    behind = [a for a in arms if a[0] < rig.J["pelvis"][2] - 1.5]
    front = [a for a in arms if a[0] >= rig.J["pelvis"][2] - 1.5]
    for z, nm in behind:
        draw_arm(cv, rig, nm[-1])
    mids, left, right = draw_torso(cv, rig)
    top, ex, ry = draw_neck_collar(cv, rig, mids)
    if rig.p.get("chain_on", True):
        draw_chain(cv, rig)
    for z, nm in front:
        draw_arm(cv, rig, nm[-1])
    draw_head(cv, rig)
    return rig

@asset("hero_nico", "character", tags=["hero", "rig3d", "gta4"], params=CHAR_PARAMS,
       doc="Héroe: chaqueta bomber robusta, franela, jeans, botas, cadena dorada, lentes, jopo teñido. Rig 2.5D.")
def build_hero(params=None):
    return Rig(params)
