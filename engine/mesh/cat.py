"""The owner's cat as a code-built low-poly mesh (Albion look): lofted fat body, sculpted head, shard tufts with per-tuft colour paths, big aurora eyes.

Local frame (cm): +x forward, y up, z = cat's left; paws touch y = 0. `Cat.soup(pose, look, ...)` returns a world-space triangle soup.
Pose comes from `gait_pose` (analytic cycles with 2-bone IK, reusing engine.forms.animal.ik2) and the gaze controller in `engine.mesh.motion`.
"""
from __future__ import annotations

import numpy as np

from .. import palette_gta6 as PAL
from ..forms.animal import ik2
from . import chunky as CK, geom as G, paint as PT
from ..palette_albion import pastelize
from .raster import concat, make_soup

SEGS = 3
PASTEL_L_SHIFT = 0.04        # extra albedo lift: lighting darkens, the measured band is for the final image
HEAD_C = np.array([31.0, 41.0, 0.0])


def Rx(a):
    c, s = np.cos(a), np.sin(a); return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def Ry(a):
    c, s = np.cos(a), np.sin(a); return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def Rz(a):
    c, s = np.cos(a), np.sin(a); return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def _n(v):
    v = np.asarray(v, np.float64)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def tuft_cols(t, pale, rng, n, warm=None):
    """ring colours (n, SEGS+1, 3) linear: undercoat root, body, light tip. t = gradient position on the poster path (0 pink .. 1 periwinkle)."""
    t = np.clip(t, 0, 1)
    jit = rng.normal(0, 0.035, n)
    r0 = PAL.deep(np.clip(t + 0.10 + jit, 0, 1)) * 0.78
    r1 = PAL.air(np.clip(t + jit, 0, 1)) * 0.96
    r2 = PAL.air(np.clip(t - 0.09 + jit, 0, 1)) * 1.04
    tip = PAL.air(np.clip(t - 0.20 + jit, 0, 1)) * 0.55 + PAL.lin(PAL.PALE_PINK) * 0.55
    pl = PAL.lin(PAL.PALE_PINK)
    pale = np.asarray(pale, np.float32)[:, None]
    if warm is not None:                                         # peach-orange accent (poster accent #FE9450) on warm patches
        w_ = np.asarray(warm, np.float32)[:, None] * 0.55
        og = PAL.lin(PAL.ACCENT_ORANGE)
        r0 = r0 * (1 - w_) + og * 0.55 * w_; r1 = r1 * (1 - w_) + og * 0.92 * w_; r2 = r2 * (1 - w_) + og * 1.00 * w_; tip = tip * (1 - w_) + og * 1.00 * w_
    r0 = r0 * (1 - pale) + (PAL.air(0.30) * 0.85) * pale
    r1 = r1 * (1 - pale) + (pl * 0.82) * pale
    r2 = r2 * (1 - pale) + (pl * 0.97) * pale
    tip = tip * (1 - pale) + (pl * 1.08) * pale
    return np.stack([r0, r1, r2, tip], 1).astype(np.float32)


def albion_patch(P):
    """Big calico-like colour zones in cat-local cm (round 3): returns (t on the poster path 0 pink .. 1 periwinkle, pale = cream weight, warm = peach-orange weight)."""
    P = np.asarray(P, np.float64); x, y, z = P[..., 0], P[..., 1], P[..., 2]
    w = 1.6 * np.sin(0.33 * x + 0.8 * z) + 1.2 * np.sin(0.47 * y - 0.25 * x + 1.1)                 # organic wobble of the patch borders
    saddle = smooth(24.0, 27.5, y + w)                                                            # periwinkle-lilac cape over back / shoulders
    haunch = smooth(-3.0, -8.0, x + 0.6 * w)                                                      # hot pink-peach hind quarters
    t = 0.46 + (0.82 - 0.46) * saddle
    t = t + (0.05 - t) * haunch * (1 - 0.35 * saddle)
    pale = np.clip(smooth(22.0, 17.0, y + 0.8 * w) + smooth(8.0, 13.0, x) * smooth(34.0, 27.0, y) * 0.95, 0, 1)    # cream belly / paws / chest
    warm = np.clip(haunch * smooth(31.0, 25.0, y) * 0.9 + smooth(-15.0, -21.0, x) * 0.6, 0, 1) * (1 - pale)
    return t.astype(np.float32), pale.astype(np.float32), warm.astype(np.float32)


def patch_colour(P):
    """linear rgb for cat-local points (n,3) from albion_patch"""
    t, pale, warm = albion_patch(P)
    base = PAL.air(t) * 0.97
    og = PAL.lin(PAL.ACCENT_ORANGE) * 0.95
    base = base * (1 - warm[:, None] * 0.55) + og * warm[:, None] * 0.55
    return (base * (1 - pale[:, None]) + PAL.lin(PAL.PALE_PINK) * 0.92 * pale[:, None]).astype(np.float32)


def flat(fn):
    """wrap a per-point colour function so every triangle gets ONE colour (evaluated at its centroid): crisp painted planes"""
    def f(Pc):
        c = fn(np.asarray(Pc).reshape(-1, 3, 3).mean(1))
        return np.repeat(c, 3, 0)
    return f


# ----------------------------------------------------------------------------- gait
def gait_pose(t: float, kind: str = "trot", amp: float = 1.0, turn: float = 0.0) -> dict:
    """Analytic cycles (cm, local frame). kind: idle | walk | trot | gallop. Returns feet targets, body bounce/pitch/sway, spine flex, tail chain."""
    if kind == "idle":
        br = np.sin(t * 2 * np.pi * 0.42)
        feet = dict(LF=(13.5, 0.0), RF=(13.5, 0.0), LH=(-14.5, 0.0), RH=(-14.5, 0.0))
        return dict(bounce=0.0, pitch=0.01 * br, sway=0.0, breathe=0.014 * br, feet=feet, lifts=dict(LF=0, RF=0, LH=0, RH=0), turn=turn, flex=0.0,
                    tail=[0.35 + 0.10 * np.sin(t * 1.3 + i * 0.7) for i in range(8)], phase=0.0, speed=0.0, freq=0.0)
    if kind == "gallop":
        freq, stride, lift, stance = 2.5, 44.0, 11.0, 0.40
        offs = dict(LF=0.0, RF=0.08, LH=0.42, RH=0.50)
    elif kind == "trot":
        freq, stride, lift, stance = 1.9, 28.0, 7.5, 0.60
        offs = dict(LF=0.0, RH=0.0, RF=0.5, LH=0.5)
    else:
        freq, stride, lift, stance = 1.15, 20.0, 5.5, 0.72
        offs = dict(LH=0.0, LF=0.25, RH=0.5, RF=0.75)
    phase = (t * freq) % 1.0
    homes = dict(LF=13.5, RF=13.5, LH=-13.5, RH=-13.5)
    feet, lifts = {}, {}
    for k, o in offs.items():
        p = (phase + o) % 1.0
        if p < stance:
            s = p / stance; x = homes[k] + stride * amp * (0.5 - s); y = 0.0
        else:
            s = (p - stance) / (1 - stance); e = s * s * (3 - 2 * s)
            x = homes[k] - stride * amp * 0.5 + stride * amp * e
            y = lift * amp * np.sin(np.pi * s) ** 0.8
        feet[k] = (x, y); lifts[k] = y
    w = 2 * np.pi * phase
    if kind == "gallop":
        bounce = 3.2 * amp * np.cos(w - 0.6); pitch = 0.10 * amp * np.sin(w - 0.6); flex = 0.12 * np.sin(w - 0.3)
        sway = 0.02 * amp * np.sin(w)
    else:
        bounce = (1.0 if kind == "trot" else 0.5) * amp * np.cos(2 * w); pitch = 0.035 * amp * np.sin(2 * w + 0.6); flex = 0.02 * np.sin(2 * w); sway = 0.06 * amp * np.sin(w)
    tail = [0.50 + 0.28 * np.sin(w - i * 0.65) * (0.4 + i * 0.15) + (0.25 if kind == "gallop" else 0) for i in range(8)]
    return dict(bounce=bounce, pitch=pitch, sway=sway, breathe=0.01 * np.sin(w * 3), feet=feet, lifts=lifts, tail=tail, phase=phase, turn=turn, flex=flex,
                speed=stride * amp * freq / stance, freq=freq)


# ----------------------------------------------------------------------------- the cat
SPINE_X = np.array([-22, -18, -12, -6, 0, 6, 12, 17, 20.5])
SPINE_Y = np.array([26.0, 26.5, 25.5, 23.8, 23.0, 24.2, 26.0, 28.0, 29.5])
TORSO_RY = np.array([4.6, 10.2, 12.4, 12.0, 12.2, 12.8, 13.0, 11.0, 6.5])
TORSO_RX = np.array([4.2, 9.2, 11.5, 12.6, 12.6, 12.2, 11.6, 9.6, 5.4])
LEGS = dict(LF=(12.0, 21.0, 7.4, "F"), RF=(12.0, 21.0, -7.4, "F"), LH=(-13.0, 20.5, 8.2, "H"), RH=(-13.0, 20.5, -8.2, "H"))


TORSO_L, FLANK_L = 0.72, 0.68


# round 3 (Albion-clean): tuft budget per group (total <= 70 big tufts) and look switches
ALBION_COUNTS = dict(torso=7, flank=3, bib=6, neck=3, leg=1, boot=0, tail=6, cheek=5, crown=2, brow=0)


class Cat:
    def __init__(self, seed=7, fat=1.20, cheek=1.18, eye=1.28, tuft_scale=1.5, density=0.5, preset=None):
        self.preset = preset
        self.albion = preset == "albion"
        if self.albion:
            tuft_scale = 1.65
            eye = 0.92
        self.fat, self.cheek, self.eye, self.ts, self.dens = fat, cheek, eye, tuft_scale, density
        self.rng = np.random.default_rng(seed)
        if self.albion:                                           # chunky head: manifold3d union -> Taubin -> quadric decimation (engine/mesh/chunky.py)
            self._V, self._F = CK.build_head(cheek)
        else:
            self._V, self._F = G._ico(3)
        self._layout()

    def n_tufts(self):
        return int(sum(len(v["s"]) for v in self.groups.values()) + sum(len(v[0]) for v in self.head_groups.values()))

    # ------------------------------------------------------------------ tuft layout (static, seeded)
    def _layout(self):
        r = self.rng
        ts = self.ts
        g = {}

        def group(name, n, s, phi, L, Wd, a_n, a_f, a_g, flow, pale=0.0):
            if self.albion:                                       # few tufts, stratified along the body so they spread evenly (no random clumps)
                a_n, a_f, a_g = a_n * 0.42, a_f * 1.2, a_g * 0.5     # fur plates lie along the body flow (feathers), they do not stick out radially like spikes
                L = (L[0] * 0.78, L[1] * 0.78); Wd = (Wd[0] * 1.3, Wd[1] * 1.3)    # broad short plates, not long cones
                key = "leg" if name.startswith("leg") else "boot" if name.startswith("boot") else name
                n = ALBION_COUNTS[key]
                n = max(2, n) if n > 0 else 0                           # 0 = group absent (legs end in smooth paws, like Albion)
                strata = (np.arange(n) + r.uniform(0.15, 0.85, n)) / n
                sv = s[0] + (s[1] - s[0]) * r.permutation(strata)
                pv = phi[0] + (phi[1] - phi[0]) * ((np.arange(n) * 0.6180339887 + r.uniform(0, 1)) % 1.0)
                g[name] = dict(s=sv, phi=pv, L=r.uniform(*L, n) * ts, W=r.uniform(*Wd, n) * ts, a_n=a_n, a_f=a_f, a_g=a_g, flow=flow,
                               ph=r.uniform(0, 6.28, n), pale=np.full(n, pale, np.float32), rows=n)
                return
            n = max(4, int(round(n * self.dens)))
            g[name] = dict(s=r.uniform(*s, n), phi=r.uniform(*phi, n), L=r.uniform(*L, n) * ts, W=r.uniform(*Wd, n) * ts, a_n=a_n, a_f=a_f, a_g=a_g, flow=flow,
                           ph=r.uniform(0, 6.28, n), pale=np.full(n, pale, np.float32), rows=n)
        group("torso", 250, (0.06, 0.94), (0, 2 * np.pi), (6.0, 9.5), (5.4, 8.0), 0.85, 0.75, 0.35, "neg_tan")
        group("flank", 70, (0.12, 0.85), (0, 2 * np.pi), (8.0, 12.0), (5.5, 8.0), 0.60, 1.0, 0.30, "neg_tan")
        group("bib", 130, (0.62, 0.98), (np.pi * 1.05, np.pi * 1.95), (6.0, 9.5), (4.4, 6.6), 0.70, 0.35, 0.75, "neg_tan", pale=1.0)
        group("neck", 110, (0.0, 0.9), (0, 2 * np.pi), (6.5, 10.0), (4.6, 7.0), 0.75, 0.5, 0.55, "neg_tan")
        for k in LEGS:
            group("leg" + k, 46, (0.06, 0.96), (0, 2 * np.pi), (4.0, 7.0), (3.2, 5.0), 0.9, 0.5, 0.45, "down")
            group("boot" + k, 16, (0.78, 0.97), (0, 2 * np.pi), (5.0, 8.0), (3.8, 5.4), 0.9, 0.2, 0.8, "down")
        group("tail", 130, (0.05, 0.99), (0, 2 * np.pi), (5.5, 9.0), (4.2, 6.4), 0.85, 0.9, 0.2, "pos_tan")
        if not self.albion:
            g["torso"]["L"] = g["torso"]["L"] * TORSO_L; g["flank"]["L"] = g["flank"]["L"] * FLANK_L        # shorter body tufts: anatomy (shoulder, haunch) stays readable
        # head tufts anchored on icosphere vertices (cheek ruff, brow, crown)
        V = self._V
        Lh = self._head_local(0.0)
        cheek = np.nonzero((np.abs(Lh[:, 2]) > 5.0) & (Lh[:, 1] < 1.5) & (Lh[:, 0] < 6.0) & (Lh[:, 0] > -3.0))[0]
        crown = np.nonzero((Lh[:, 1] > 5.0) & (Lh[:, 0] < 3.0))[0]
        brow = np.nonzero((Lh[:, 1] > 2.5) & (Lh[:, 1] < 6.0) & (Lh[:, 0] > 4.0) & (np.abs(Lh[:, 2]) > 2.5))[0]
        if self.albion:
            AC = ALBION_COUNTS
            self.head_groups = dict(cheek=(r.choice(cheek, AC["cheek"], replace=False), (5.5, 8.5), (4.6, 6.4), 0.0), crown=(r.choice(crown, AC["crown"], replace=False), (3.2, 4.6), (3.0, 4.2), 0.0),
                                    brow=(r.choice(brow, max(AC["brow"], 1), replace=False), (2.6, 3.6), (2.2, 3.0), 0.0))
        else:
            self.head_groups = dict(cheek=(r.choice(cheek, max(6, int(70 * self.dens))), (5.5, 9.0), (4.2, 6.2), 0.0), crown=(r.choice(crown, max(4, int(12 * self.dens))), (2.4, 3.6), (2.8, 3.8), 0.0),
                                    brow=(r.choice(brow, max(4, int(14 * self.dens))), (2.2, 3.4), (1.8, 2.6), 0.0))
        self.groups = g
        self.head_rand = {k: (r.random(len(v[0])), r.uniform(0, 6.28, len(v[0]))) for k, v in self.head_groups.items()}

    def _head_local(self, mouth):
        if self.albion:
            return self._V.copy()
        V = self._V
        ax = np.array([9.8, 8.8, 10.4])
        L = V * ax
        cz = self.cheek

        def bump(c, sig, amp, dirv=None):
            d = L - np.asarray(c); w = np.exp(-(d ** 2).sum(1) / (2 * sig ** 2))
            return w[:, None] * amp * (V if dirv is None else np.asarray(dirv))
        out = L.copy()
        for sz in (1, -1):
            out += bump((2.4, -3.2, sz * 6.8 * cz), 4.4, 2.8)                      # fat cheeks
            out += bump((5.2, 3.8, sz * 4.2), 2.6, 1.1)                            # brow ridges
            out += bump((1.0, 6.5, sz * 6.0), 3.0, 0.8)                            # ear bases
        out += bump((9.6, -3.2, 0), 3.8, 3.1, (1, 0, 0))                           # muzzle
        out += bump((7.2, -6.4, 0), 2.7, 1.4)                                      # chin
        out += bump((9.0, 0.8, 0), 2.6, 0.9, (1, 0.3, 0))                          # nose bridge
        out += bump((-4.0, 1.0, 0), 5.0, -1.2)                                     # flatter back of the skull
        return out

    # ------------------------------------------------------------------ skeleton -> lofts
    def _geometry(self, pose, P: dict):
        f = self.fat
        bn = pose["bounce"] + 3.0
        pt, sw, fl, turn = pose["pitch"], pose["sway"], pose.get("flex", 0.0), pose.get("turn", 0.0)
        br = 1 + pose["breathe"]
        x = SPINE_X
        y = SPINE_Y + bn + pt * x + fl * (x ** 2) * 0.012 * np.sign(1)
        z = sw * x + turn * (x ** 2) * 0.006
        cen = np.stack([x, y, z], 1)
        torso = dict(cen=cen, rx=TORSO_RX * f * br, ry=TORSO_RY * f * br)
        hy, hp, hr = P["head"]
        Rh = Ry(hy) @ Rz(hp) @ Rx(hr)
        hc = HEAD_C + np.array([0, bn, 0.0])
        nb = np.array([14.5, 32.5 + bn, z[6] * 0.5])
        neck_c = np.stack([nb, nb * 0.55 + hc * 0.45 + np.array([0, 0.3, 1.5 * np.sin(hy)]), hc * 0.88 + nb * 0.12 + np.array([-3.0, -3.0, 2.2 * np.sin(hy)])])
        legs = {}
        for k, (hx, hy_, hz, kind) in LEGS.items():
            fx, fy = pose["feet"][k]
            hip = np.array([hx, hy_ + bn, hz])
            if kind == "F":
                elbow, foot = ik2(hip[[0, 1]].astype(np.float32), np.array([fx, fy + 4.2], np.float32), 10.5, 11.0, -1)
                pts = np.array([[hip[0], hip[1] + 3, hz * 0.9], [elbow[0], elbow[1], hz * 1.05], [foot[0], foot[1], hz]])
                rr = np.array([7.4, 6.2, 4.4, 3.9]); pw = np.array([fx + 1.6, fy + 1.9, hz])
                pts = np.vstack([pts, [pw[0] - 1.2, pw[1] + 1.0, hz]])
                rr = np.array([7.0, 5.6, 4.2, 4.0])
                pts = pts[[0, 1, 2, 3]]
            else:
                knee, hock = ik2(hip[[0, 1]].astype(np.float32), np.array([fx - 3.0, fy + 7.0], np.float32), 12.5, 12.5, +1)
                pts = np.array([[hip[0], hip[1] + 2, hz * 0.9], [knee[0], knee[1], hz * 1.05], [hock[0], hock[1], hz], [fx - 0.5, fy + 2.5, hz]])
                rr = np.array([8.4, 6.0, 4.2, 3.9]); pw = np.array([fx + 1.0, fy + 1.9, hz])
            legs[k] = dict(cen=pts, r=rr, paw=pw, fy=fy)
        # tail chain
        p = np.array([-21.0, 27.0 + bn, 0.0]); pts = [p.copy()]
        for i, a in enumerate(pose["tail"]):
            ang = a * (1.0 if i else 0.9)
            d = np.array([-np.cos(ang * 0.9), np.sin(ang * 0.9), 0.35 * np.sin(sw * 8 + i * 0.5) + 0.04 * turn * i])
            p = p + 5.4 * d / np.linalg.norm(d); pts.append(p.copy())
        tail = dict(cen=np.array(pts), r=np.array([3.8, 4.1, 4.4, 4.5, 4.4, 4.0, 3.2, 2.4, 1.5]) * (0.5 + 0.5 * self.fat))
        return dict(torso=torso, neck=dict(cen=neck_c, r=np.array([9.2, 8.8, 8.4])), legs=legs, tail=tail, head=dict(R=Rh, c=hc), bn=bn)

    # ------------------------------------------------------------------ main
    def soup(self, pose, P, world=(np.zeros(3), 0.0, 1.0), prev=None, vel=(0.0, 0.0, 0.0), dt=1 / 30, wind=0.0, t=0.0, detail=1.0):
        """pose from gait_pose; P: dict(head=(yaw,pitch,roll), look=(dir in head frame), blink, mouth, ear=(l,r)); prev: previous pose/params for tuft lag."""
        geo = self._geometry(pose, P)
        parts = []
        meta = {}
        J = 0.0 if self.albion else 0.03                                            # Albion: clean planes, no vertex jitter
        PSUB = 1 if self.albion else 2
        TAPER, RIDGE = (1.9, 0.38) if self.albion else (1.9, 0.45)
        # ---- body lofts (undercoat colour: the deep end of the poster ramp)
        def under_legacy(Pc):
            tt = np.clip(0.02 + 0.95 * np.clip(1 - Pc[:, 1] / 44.0, 0, 1) ** 0.85 + 0.06 * np.sin(Pc[:, 0] * 0.31 + Pc[:, 2] * 0.23), 0, 1)
            return (PAL.deep(tt) * 0.45 + PAL.air(tt) * 0.55) * 0.92
        under = flat(patch_colour) if self.albion else under_legacy
        T = geo["torso"]
        torso, li_t = G.loft(T["cen"], T["rx"], T["ry"], sides=10, jitter=J, seed=3, col=under, mat=PT.FUR, gid=900001)
        neck, li_n = G.loft(geo["neck"]["cen"], geo["neck"]["r"], geo["neck"]["r"] * 0.95, sides=9, jitter=J, seed=4, col=under, mat=PT.FUR, gid=900002, hint=(0, 1, 0))
        lofts = {"torso": li_t, "flank": li_t, "bib": li_t, "neck": li_n}
        parts += [torso, neck]
        belly = G.ellipsoid((-2, 17.5 + geo["bn"], 0), (13.5, 7.0 * self.fat, 11.5 * self.fat), subdiv=2, jitter=J, col=under, mat=PT.FUR, gid=900003)
        parts.append(belly)
        legsoup = {}
        for k, L in geo["legs"].items():
            sp, li = G.loft(L["cen"], L["r"], L["r"] * 0.95, sides=8, jitter=J, seed=11 + hash(k) % 7, col=under, mat=PT.FUR, gid=900010, hint=(0, 0, 1))
            lofts["leg" + k] = li; lofts["boot" + k] = li
            parts.append(sp)
            pw = L["paw"]
            parts.append(G.ellipsoid(pw, (4.9, 2.5, 3.6), subdiv=PSUB, jitter=J, col=under, mat=PT.FUR, gid=900011))
            for j, dz in enumerate((-1.7, 0.0, 1.7)):
                parts.append(G.ellipsoid(pw + np.array([3.9, -0.6, dz]), (1.5, 1.2, 1.3), subdiv=1, col=PAL.air(0.1) * 0.9, mat=PT.PAD, gid=900012))
            parts.append(G.ellipsoid(pw + np.array([0.3, -2.1, 0]), (3.0, 0.7, 2.4), subdiv=1, col=PAL.air(0.05) * 0.9, mat=PT.PAD, gid=900013))
        tl, li_tail = G.loft(geo["tail"]["cen"], geo["tail"]["r"], geo["tail"]["r"] * 0.95, sides=8, jitter=J, seed=21, col=under, mat=PT.FUR, gid=900020, hint=(0, 0, 1))
        lofts["tail"] = li_tail
        parts.append(tl)
        # ---- head
        Rh, hc = geo["head"]["R"], geo["head"]["c"]
        Lh = self._head_local(P.get("mouth", 0.0))
        headc = lambda Pc: PAL.air(np.clip(0.12 + 0.35 * (1 - (Pc[:, 1] + 9) / 18.0) + 0.05 * np.sin(Pc[:, 2] * 0.5), 0, 1)) * 0.95
        Wh = Lh @ Rh.T + hc
        F = self._F
        hp = Wh[F].astype(np.float32)
        # muzzle / chin / lower face is the pale pink (like the owner's cat), upper head follows the gradient
        loc = Lh[F]
        pale_face = smooth(4.5, 9.0, loc[..., 0]) * smooth(0.5, -3.5, loc[..., 1]) * smooth(7.0, 2.0, np.abs(loc[..., 2]))
        Hc = (PAL.air(np.clip(0.06 + 0.5 * (1 - (loc[..., 1] + 9) / 18.0), 0, 1)) * 0.95)
        if self.albion:                                                            # flat per-face colour: pink-peach cap + cheeks, cream muzzle/chin
            lc = loc.mean(1)
            ht = np.clip(0.06 + 0.26 * smooth(2.0, -6.0, lc[:, 1]) + 0.10 * smooth(1.0, -3.0, np.abs(lc[:, 2]) - 4.0), 0, 1)
            wm = (smooth(0.0, 6.0, lc[:, 1]) * 0.6)[:, None]
            hc_ = PAL.air(ht) * 0.97
            hc_ = hc_ * (1 - wm * 0.55) + PAL.lin(PAL.ACCENT_ORANGE) * 0.95 * wm * 0.55
            Hc = np.repeat(hc_[:, None, :], 3, 1)
            pale_face = np.repeat(smooth(3.5, 8.0, lc[:, 0])[:, None] * smooth(0.5, -3.0, lc[:, 1])[:, None], 3, 1)[..., 0] if False else pale_face
        Hc = Hc * (1 - pale_face[..., None]) + (PAL.lin(PAL.PALE_PINK) * 0.9) * pale_face[..., None]
        head = make_soup(hp, Hc.astype(np.float32), None, None, PT.SKIN, 900030, 0.0, 0.0)
        head["mat"][:] = PT.FUR
        parts.append(head)
        # nose + mouth decals (slightly proud of the muzzle)
        def surf_x(y, z, rad=2.0):
            if self.albion:
                return CK.surface_x(self._V, self._F, y, z)
            m = (Lh[:, 1] - y) ** 2 + (Lh[:, 2] - z) ** 2 < rad ** 2
            return float(Lh[m, 0].max()) if m.any() else 11.0
        nose_c = np.array([surf_x(-1.2, 0.0) - 0.2, -1.2, 0.0]); nose_col = PAL.lin("#7A5A8E")
        nose_pts = np.array([[[0, 0.6, -1.5], [0, 0.6, 1.5], [0.4, -1.0, 0]], [[0, 0.6, -1.5], [0.4, -1.0, 0], [0.5, 0.2, -0.4]], [[0, 0.6, 1.5], [0.5, 0.2, 0.4], [0.4, -1.0, 0]]]) + nose_c
        mo = P.get("mouth", 0.0)
        mpts = []
        for sz in (1, -1):
            a = np.array([[0, -2.5, 0], [0, -3.7 - 1.2 * mo, sz * 1.3], [0, -4.5 - 1.8 * mo, sz * 3.0], [0, -4.9 - 1.5 * mo, sz * 4.8]])
            for q in range(4):
                a[q, 0] = surf_x(a[q, 1], a[q, 2]) + 0.12
            for i in range(3):
                n = np.array([0, 0.25, 0]); w = 0.16
                mpts.append([a[i] + n, a[i + 1] + n, a[i] - n * 0.0 + np.array([0, -w, 0])]); mpts.append([a[i + 1] + n, a[i + 1] + np.array([0, -w, 0]), a[i] + np.array([0, -w, 0])])
        deco = np.concatenate([nose_pts, np.array(mpts)]) @ Rh.T + hc
        dc = np.concatenate([np.tile(nose_col, (3, 3, 1)), np.tile(PAL.lin("#3B1450"), (len(mpts), 3, 1))]).astype(np.float32)
        parts.append(make_soup(deco, dc, None, None, PT.SKIN, 900031))
        if mo > 0.15:                                                              # open mouth: dark hollow + tongue
            gap = 1.0 + 3.4 * mo
            hollow = G.ellipsoid(hc + Rh @ np.array([8.6, -4.0 - gap * 0.35, 0]), (2.6, 0.5 + gap * 0.45, 3.4), R=Rh, subdiv=2, col=PAL.lin("#2A0D3A"), mat=PT.SKIN, gid=900032)
            tongue = G.ellipsoid(hc + Rh @ np.array([8.2, -5.1 - gap * 0.4, 0]), (2.0, 0.6, 1.9), R=Rh, subdiv=1, col=PAL.air(0.0) * 0.95, mat=PT.SKIN, gid=900033)
            parts += [hollow, tongue]
        # ears (outer follows the gradient, inner very light pink)
        for sz, ef in ((1, P.get("ear", (0, 0))[0]), (-1, P.get("ear", (0, 0))[1])):
            base = np.array([-1.5, 6.4, sz * 6.0]); tip = np.array([-3.4 - 0.8 * np.sin(ef), 14.2, sz * (9.6 + 2.2 * np.sin(ef))])
            mid = (base + tip) / 2 + np.array([0.7, 0, sz * 0.3])
            cen = (np.stack([base, mid, tip]) @ Rx(sz * ef).T) @ Rh.T + hc
            hint = Rh @ np.array([1.0, 0, 0])
            outer, _ = G.loft(cen, [4.4, 3.2, 0.4], [1.15, 0.95, 0.4], hint=hint, sides=5, jitter=0.02, seed=30 + sz, col=PAL.air(0.05) * 0.95, mat=PT.FUR, gid=900040)
            cen2 = cen + hint * 1.05
            inner, _ = G.loft(cen2, [3.2, 2.2, 0.25], [0.5, 0.45, 0.2], hint=hint, sides=5, col=PAL.lin(PAL.PALE_PINK) * 0.97, mat=PT.SKIN, gid=900041)
            parts += [outer, inner]
        # eyes: smooth spheres whose local +x is the gaze axis; blink squashes them
        er = 3.15 * self.eye
        blink = float(P.get("blink", 0.0))
        look = _n(np.asarray(P.get("look", (1.0, 0.0, 0.0)), np.float64))
        for sz in (1, -1):
            ec = hc + Rh @ np.array([7.3, 1.9, sz * 5.0])
            gx = _n(Rh @ look)
            up = np.array([0, 1.0, 0]); gy = _n(up - gx * (up @ gx)); gz = np.cross(gx, gy)
            Re = np.stack([gx, gy, gz], 1)
            ax = np.array([er, er * max(0.06, 1 - 0.94 * blink), er])
            eye = G.ellipsoid(ec, ax, R=Re, subdiv=3, col=0.5, mat=PT.EYE, gid=900050 + sz, smooth=True, uvfn=lambda Lv, er=er: np.stack([Lv[:, 2] / er, Lv[:, 1] / er], 1))
            parts.append(eye)
        # ---- tufts
        tufts = []
        rows = 0
        for name, gdef in self.groups.items():
            if len(gdef["s"]) == 0:
                continue
            li = lofts[name if name in lofts else name]
            s, phi = gdef["s"], gdef["phi"]
            p, nrm = li.surface(s, phi, off=-0.25)
            Lg, Wg = gdef["L"], gdef["W"]
            if name in ("torso", "flank", "bib"):                                   # keep the legs readable: tufts shrink toward the belly line
                fall = 0.40 + 0.60 * smooth(9.0, 24.0, p[:, 1])
                Lg, Wg = Lg * fall, Wg * (0.65 + 0.35 * fall)
            tt = np.clip(np.interp(s, np.linspace(0, 1, li.n), np.linspace(0, 1, li.n)), 0, 1)
            # flow direction
            c = li.c; tan = np.zeros_like(c); tan[1:-1] = c[2:] - c[:-2]; tan[0] = c[1] - c[0]; tan[-1] = c[-1] - c[-2]
            tan = _n(tan); si = np.clip((s * (li.n - 1)).astype(int), 0, li.n - 1); tg = tan[si]
            if gdef["flow"] == "neg_tan":
                if name in ("torso", "flank", "bib"):
                    tg = -tg                                                     # torso rings run tail->chest: fur streams back
                else:
                    tg = np.stack([-0.4 * np.ones_like(s), -0.8 * np.ones_like(s), np.zeros_like(s)], 1)
            elif gdef["flow"] == "down":
                tg = np.tile(np.array([-0.25, -1.0, 0.0]), (len(s), 1))
            d = _n(gdef["a_n"] * nrm + gdef["a_f"] * tg + gdef["a_g"] * np.array([0, -1.0, 0]))
            # secondary motion: lag against body velocity + wind sway
            vv = np.asarray(vel, np.float64)
            sway = np.sin(t * 2.4 + gdef["ph"]) * 0.5 + np.sin(t * 5.1 + gdef["ph"] * 1.7) * 0.25
            bend = -(vv[None, :] * 0.030) * Lg[:, None] * 0.35 + (wind + 0.35) * sway[:, None] * np.array([0.4, 0.1, 0.9]) * Lg[:, None] * 0.18
            bend[:, 1] -= Lg * 0.12 * gdef["a_g"]
            # colour path position
            hgt = np.clip(p[:, 1] / 44.0, 0, 1)
            patch = 0.10 * np.sin(p[:, 0] * 0.31 + p[:, 2] * 0.23 + gdef["ph"] * 0.4) + 0.07 * np.sin(p[:, 0] * 0.9 - p[:, 2] * 0.6)
            tpos = np.clip(0.02 + 0.95 * (1 - hgt) ** 0.85 + patch, 0, 1)
            pale = gdef["pale"].copy()
            if name == "bib":
                pale = pale * smooth(0.62, 0.78, s)
            warm = None
            if self.albion:                                                        # tufts take the colour of the patch they grow on (+ a little variation), not a height gradient
                tpos, pl_, warm = albion_patch(p)
                tpos = np.clip(tpos + 0.05 * np.sin(gdef["ph"]), 0, 1)
                pale = np.maximum(pale * (1 if name == "bib" else 0), pl_)
            rc = tuft_cols(tpos, pale, self.rng if False else np.random.default_rng(5), len(s), warm=warm)
            tufts.append(G.blades(p, d, nrm, Lg, Wg, bend, rc, segs=SEGS, mat=PT.FUR, gid=np.arange(len(s)) + rows, taper=TAPER, ridge=RIDGE))
            rows += len(s)
        # head tufts
        for name, (idx, Lr, Wr, _) in self.head_groups.items():
            rr, ph = self.head_rand[name]
            pl = Lh[idx]; nl = _n(self._V[idx])
            p = pl @ Rh.T + hc; nrm = nl @ Rh.T
            back = Rh @ np.array([-1.0, -0.2, 0])
            if name == "cheek":
                outw = np.stack([np.zeros(len(idx)), np.full(len(idx), -0.3), np.sign(pl[:, 2])], 1) @ Rh.T
                d = _n(0.6 * nrm + 0.7 * outw + 0.5 * back)
            else:
                d = _n(0.9 * nrm + 0.4 * back)
            L = Lr[0] + (Lr[1] - Lr[0]) * rr; Wd = Wr[0] + (Wr[1] - Wr[0]) * rr
            L, Wd = L * self.ts, Wd * self.ts
            sway = np.sin(t * 2.7 + ph) * 0.5
            bend = (wind + 0.35) * sway[:, None] * np.array([0.3, 0.1, 0.7]) * L[:, None] * 0.15 - np.asarray(vel)[None, :] * 0.011 * L[:, None]
            tpos = np.clip(0.04 + 0.55 * (1 - np.clip(pl[:, 1] / 9 + 0.5, 0, 1)) + 0.07 * np.sin(ph), 0, 1)
            pale = np.zeros(len(idx), np.float32)
            if name == "cheek":
                pale = (smooth(3.0, 8.0, pl[:, 0]) * smooth(7.0, 3.0, np.abs(pl[:, 2]))).astype(np.float32) * 0.6
            warm = None
            if self.albion:
                tpos = np.clip(0.07 + 0.05 * np.sin(ph), 0, 1); warm = np.full(len(idx), 0.6, np.float32) * (name == "crown")
            rc = tuft_cols(tpos, pale, np.random.default_rng(8), len(idx), warm=warm)
            tufts.append(G.blades(p, d, nrm, L, Wd, bend, rc, segs=SEGS, mat=PT.FUR, gid=np.arange(len(idx)) + rows, taper=TAPER, ridge=RIDGE))
            rows += len(idx)
        # whiskers: long, thin, near white
        for sz in (1, -1):
            for j in range(5):
                a = np.array([9.2, -2.6 + 0.7 * j - 0.8, sz * 3.4]) ; dirv = _n(np.array([0.55, -0.05 - 0.10 * (j - 2) * 0.5, sz * (0.9 + 0.12 * j)]))
                base = hc + Rh @ a
                tufts.append(G.blades(base[None], (Rh @ dirv)[None], (Rh @ np.array([0, 1.0, 0]))[None], np.array([12.5 - 0.8 * abs(j - 2)]), np.array([0.34]),
                                      (Rh @ np.array([0.0, -2.6, sz * 0.8]))[None], np.tile((PAL.lin(PAL.PALE_PINK) * 1.15)[None, None], (1, SEGS + 1, 1)), segs=SEGS, mat=PT.WHISKER, gid=[rows], ridge=0.2, taper=1.0))
                rows += 1
        S = concat(*parts, *tufts)
        if self.albion:                                                            # pastel pull of the poster ramp into the band measured on the Albion reference
            m = ((S["mat"] == PT.FUR) | (S["mat"] == PT.SKIN) | (S["mat"] == PT.PAD)) & (S["gid"] != 900031)
            S["C"] = S["C"].copy(); S["C"][m] = pastelize(S["C"][m], 1.0, l_shift=PASTEL_L_SHIFT)
        # local -> world
        pos, yaw, sc = world
        Rw = Ry(yaw) * sc
        S["P"] = (S["P"].reshape(-1, 3) @ Rw.T + np.asarray(pos)).reshape(-1, 3, 3).astype(np.float32)
        nz = np.abs(S["N"]).sum(-1, keepdims=True) > 0
        S["N"] = np.where(nz, (S["N"].reshape(-1, 3) @ Ry(yaw).T).reshape(-1, 3, 3), 0).astype(np.float32)
        meta.update(head_c=hc, Rh=Rh, geo=geo)
        S["gid"] = S["gid"].astype(np.int32)
        return S, meta


def lerp_pose(a: dict, b: dict, w: float) -> dict:
    """Blend two gait poses (w=0 -> a, 1 -> b)."""
    out = {}
    for k in a:
        va, vb = a[k], b[k]
        if isinstance(va, dict):
            out[k] = {kk: tuple((1 - w) * np.asarray(va[kk]) + w * np.asarray(vb[kk])) if isinstance(va[kk], tuple) else (1 - w) * va[kk] + w * vb[kk] for kk in va}
        elif isinstance(va, (list, np.ndarray)):
            out[k] = list((1 - w) * np.asarray(va) + w * np.asarray(vb))
        else:
            out[k] = (1 - w) * va + w * vb
    return out
