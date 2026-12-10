"""Fur coat for the animal rig: strands rooted on the sculpt strokes by *stable recipes* (stroke, arc parameter t, surface direction u), so the same
hairs follow the body frame after frame. Each clump (spatial cell of the rest pose) owns its own root -> mid -> tip colour ramp in OKLab, derived
from a position-driven gradient (belly coral -> flank magenta -> back violet, pale chest/ears/paws) plus a per-clump hue/lightness jitter, so the
coat is a gradient made of individual clumps. Wind and travel inertia move the tips.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from . import strands as ST
from .forms.sculpt import Field, Stroke

# ---------------------------------------------------------------- GTA VI-ish palette (sRGB 0..1)
CORAL = (1.00, 0.55, 0.36)
PINK = (0.97, 0.40, 0.64)
MAGENTA = (0.82, 0.26, 0.58)
ORCHID = (0.72, 0.38, 0.72)
VIOLET = (0.45, 0.26, 0.86)
PALE = (0.97, 0.80, 0.91)
ORANGE = (1.00, 0.62, 0.34)
CYAN = (0.25, 0.88, 0.92)


def _lab(c):
    return ST.lin2oklab(ST.srgb_to_lin(np.asarray(c, np.float32)))


def _grad(stops, g):
    """stops [(pos, srgb)], g (n,) -> OKLab (n,3)."""
    pos = np.array([p for p, _ in stops], np.float32)
    labs = np.array([_lab(c) for _, c in stops], np.float32)
    return np.stack([np.interp(g, pos, labs[:, i]) for i in range(3)], -1)


def _hash3(cell):
    d = cell @ np.array([12.9898, 78.233, 37.719])
    out = []
    for k in (1.0, 2.7, 5.1):
        v = np.sin(d * k) * 43758.5453
        out.append(v - np.floor(v))
    return np.stack(out, -1)


def _jitter(lab, r, dh=0.5, dl=0.06, dc=0.30):
    """Per-clump variation: rotate hue in the a/b plane, shift L, scale chroma. r: (n,3) uniform randoms."""
    ang = (r[:, 0] - 0.5) * dh
    ca, sa = np.cos(ang), np.sin(ang)
    a = lab[:, 1] * ca - lab[:, 2] * sa
    b = lab[:, 1] * sa + lab[:, 2] * ca
    ch = 1 + (r[:, 2] - 0.5) * dc
    return np.stack([lab[:, 0] + (r[:, 1] - 0.5) * dl * 2, a * ch, b * ch], -1)


@dataclass
class Patch:
    name: str
    strokes: list
    n: int
    length: tuple = (2.0, 3.5)
    width: float = 0.09
    lift: float = 0.6
    role: str = "coat"          # coat | face | leg | tail | ear | paw | ruff
    curl: float = 0.15
    wobble: float = 0.1
    m: int = 5
    spec: float = 0.25
    clump: float = 1.7          # clump cell size (cm)
    pale: float = 0.0           # how much of the patch is the near-white pink (0..1 global bias)
    hole: float = 1.0           # multiplier of the bald zones around eyes / nose / mouth (short fur can come closer)


def _eval_roots(st: Stroke, t, u):
    P, R, Sa = st.dense(0.10)
    Fr = st.frames(P)
    ax = R[:, None] * np.asarray(st.shape, np.float32)[None]
    if len(P) == 1:
        Pt, Ft, At = np.repeat(P, len(t), 0), np.repeat(Fr, len(t), 0), np.repeat(ax, len(t), 0)
    else:
        idx = np.clip(np.searchsorted(Sa, t), 1, len(P) - 1)
        w = ((t - Sa[idx - 1]) / np.maximum(Sa[idx] - Sa[idx - 1], 1e-6))[:, None]
        Pt = P[idx - 1] * (1 - w) + P[idx] * w
        At = ax[idx - 1] * (1 - w) + ax[idx] * w
        Ft = Fr[idx - 1]
    loc = u * At
    root = Pt + np.einsum("nij,nj->ni", Ft, loc)
    nrm = np.einsum("nij,nj->ni", Ft, u / np.maximum(At, 1e-3))
    nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-6)
    tang = Ft[:, :, 0]
    return root.astype(np.float32), nrm.astype(np.float32), tang.astype(np.float32)


class Coat:
    """Create once per shot from the rest-pose stroke dict; call `.strands(S, t, ...)` per frame."""

    def __init__(self, S0: dict, patches: list[Patch], origin, Rc, seed=7, density=1.0):
        self.patches = patches
        self.rec = []                      # one record per (patch, stroke)
        rng = np.random.default_rng(seed)
        self.o = np.asarray(origin, np.float32)
        Rinv = np.linalg.inv(np.asarray(Rc, np.float32))
        for p in patches:
            sts = [S0[n] for n in p.strokes if n in S0]
            if not sts:
                continue
            # allocate roots by an area proxy: arc length * mean radius * perimeter
            areas = []
            for st in sts:
                P, R, Sa = st.dense(0.10)
                ln = max(float(np.linalg.norm(np.diff(P, axis=0), axis=1).sum()), 0.5 * float(R.mean()) if len(P) < 3 else 0.0)
                areas.append(max(ln, 1.0) * float(np.mean(R)) * (np.mean(st.shape) if len(P) > 2 else 4.0))
            areas = np.array(areas) / sum(areas)
            for st, a in zip(sts, areas):
                n = int(p.n * a * density)
                if n < 1:
                    continue
                P, R, Sa = st.dense(0.10)
                if len(P) > 2:                                           # arc parameter weighted by local radius (more hair where the limb is thick)
                    cdf = np.cumsum(R) / np.sum(R)
                    t = np.interp(rng.random(n), cdf, Sa).astype(np.float32)
                else:
                    t = np.zeros(n, np.float32)
                u = rng.normal(size=(n, 3)).astype(np.float32)
                u /= np.linalg.norm(u, axis=1, keepdims=True)
                root, nrm, tang = _eval_roots(st, t, u)
                local = (root - self.o) @ Rinv.T                          # cat-local rest position
                col = self._colors(p, st, local, rng)
                length = (p.length[0] + (p.length[1] - p.length[0]) * rng.random(n)).astype(np.float32)
                self.rec.append(dict(patch=p, name=st.name, t=t, u=u, col=col, length=length, seed=int(rng.integers(1e6)), phase=rng.random(n).astype(np.float32) * 6.28))

    # ------------------------------------------------------------------ colours
    def _colors(self, p: Patch, st: Stroke, loc, rng):
        x, y, z = loc[:, 0], loc[:, 1], loc[:, 2]
        n = len(loc)
        g = np.clip((y - 10.0) / 30.0, 0, 1)                              # belly 0 -> topline 1
        base = _grad([(0.0, CORAL), (0.28, PINK), (0.55, MAGENTA), (0.8, ORCHID), (1.0, VIOLET)], g)
        if p.role == "tail":
            tt = np.clip((-x - 22.0) / 38.0, 0, 1)
            base = _grad([(0.0, VIOLET), (0.45, MAGENTA), (0.85, PINK), (1.0, ORANGE)], tt)
        elif p.role == "face":
            gy = np.clip((y - 33.0) / 16.0, 0, 1)
            base = _grad([(0.0, PINK), (0.5, MAGENTA), (1.0, ORCHID)], gy)
            hx = np.clip((x - 36.0) / 7.0, 0, 1)                           # muzzle toward the nose is paler
            base = base * (1 - 0.7 * hx[:, None] * 0 ) + 0
            pale = _lab(PALE)
            base = base * (1 - hx[:, None]) + pale[None] * hx[:, None]
        elif p.role == "ear":
            base = _grad([(0.0, MAGENTA), (1.0, ORCHID)], np.clip((y - 44.0) / 12.0, 0, 1))
        elif p.role == "leg":
            gl = np.clip(y / 24.0, 0, 1)
            base = _grad([(0.0, PALE), (0.25, PINK), (0.6, MAGENTA), (1.0, ORCHID)], gl)
        # pale chest bib / ruff / inner ear / whisker pad: near-white pink
        bib = np.clip((x - 6.0) / 8.0, 0, 1) * np.clip((31.0 - y) / 8.0, 0, 1) * np.clip(1.2 - np.abs(z) / 9.0, 0, 1)
        if p.role in ("coat", "ruff"):
            bib = bib + p.pale
        if p.role == "ear" and st.tag == "earinner":
            bib = np.ones(n, np.float32)
        base = base * (1 - np.clip(bib, 0, 1)[:, None]) + _lab(PALE)[None] * np.clip(bib, 0, 1)[:, None]
        # clump jitter (a clump = a spatial cell of the rest pose)
        cell = np.floor(loc / p.clump)
        r = _hash3(cell)
        base = _jitter(base, r, dh=0.85, dl=0.09, dc=0.45)
        root = base.copy(); root[:, 0] *= 0.60; root[:, 1] *= 0.92; root[:, 2] -= 0.02          # deep, a bit violet at the skin
        tip = base.copy(); tip[:, 0] = np.minimum(tip[:, 0] * 1.17 + 0.03, 0.97); tip[:, 1] *= 0.90; tip[:, 2] += 0.02   # lighter, warmer sunset-lit tips
        return np.stack([root, base, tip], 1).astype(np.float32)          # (n,3 stops,3 lab)

    # ------------------------------------------------------------------ frame evaluation
    def strands(self, S: dict, t: float, Rc, wind=(-1.0, 0.1, 0.2), wind_amp=0.35, gust=1.0, cam=None, nz_cut=-0.35, extra_dir=None, only=None, view=None) -> list[ST.Strands]:
        Rc = np.asarray(Rc, np.float32)
        back = Rc @ np.array([-1, 0, 0], np.float32)
        wind = np.asarray(wind, np.float32)
        out = []
        # bald spots where the sculpt must show: eyes, nose pad, mouth line
        holes = []
        for nm, rad in (("eyeL", 3.6), ("eyeR", 3.6)):
            if nm in S and S[nm].sid >= 0:
                holes.append((S[nm].extra["center"], S[nm].extra["radius"] * 1.0 + 0.45))
        for nm, rad in (("nosepad", 2.1),):
            if nm in S and S[nm].sid >= 0:
                holes.append((S[nm].pts[0], rad))
        for nm in ("mouth", "mouth2"):
            if nm in S and S[nm].sid >= 0:
                for q in S[nm].pts:
                    holes.append((q, 1.0))
        for r in self.rec:
            st = S.get(r["name"])
            if st is None or st.sid < 0:
                continue
            p: Patch = r["patch"]
            if only is not None and p.name not in only:
                continue
            root, nrm, tang = _eval_roots(st, r["t"], r["u"])
            if cam is not None:                                           # drop roots facing away from the camera (they would be hidden anyway)
                nv = cam.project_dir(nrm)
                keep = nv[:, 2] > nz_cut
                if view is not None:                                          # frustum cull (w, h, margin px): roots outside the crop cannot be seen
                    q = cam.project(root)
                    mg = view[2]
                    keep &= (q[:, 0] > -mg) & (q[:, 0] < view[0] + mg) & (q[:, 1] > -mg) & (q[:, 1] < view[1] + mg)
                if not keep.any():
                    continue
            else:
                keep = np.ones(len(root), bool)
            if p.role == "face" and holes:
                for c, rad in holes:
                    keep &= np.linalg.norm(root - np.asarray(c, np.float32)[None], axis=1) > rad * p.hole
            root, nrm, tang = root[keep], nrm[keep], tang[keep]
            ph, L, col3 = r["phase"][keep], r["length"][keep], r["col"][keep]
            # preferred direction at the root
            if p.role == "tail":
                f0 = tang
            elif p.role == "face":
                head_c = S["_head_frame"][0]
                f0 = root - head_c
                f0 = f0 - nrm * (f0 * nrm).sum(1, keepdims=True) * 0.6 + back[None] * 0.6
            elif p.role == "ear":
                f0 = tang
            elif p.role == "leg":
                f0 = np.array([0, -1, 0], np.float32)[None] + back[None] * 0.25 + nrm * 0.25
            elif p.role == "ruff":
                f0 = np.array([0.25, -1, 0], np.float32)[None] + nrm * 0.4
            else:
                f0 = back[None] * 1.0 + np.array([0, -0.55, 0], np.float32)[None] + nrm * 0.18
            f0 = np.broadcast_to(f0, root.shape).astype(np.float32)
            w = wind

            def wfun(pp, tt, ph=ph, wamp=wind_amp):
                gst = (0.6 + 0.4 * np.sin(t * 2.3 + pp[:, 0] * 0.08 + ph * 0.3)) * gust
                fl = np.sin(t * 7.0 + ph + pp[:, 1] * 0.4)[:, None] * np.array([0.25, 0.4, 0.6], np.float32)
                return (w[None] * (wamp * gst[:, None]) + wamp * 0.45 * fl) * (tt ** 1.6)

            pts, wd = ST.grow(root, nrm, L, flow=lambda pp, f0=f0: f0, m=p.m, lift=p.lift, curl=p.curl, wobble=p.wobble, wind=wfun,
                              seed=r["seed"], width=p.width, taper=0.8, jitter=0.0, gravity=(0, -0.25, 0))
            tt = np.linspace(0, 1, p.m, dtype=np.float32)
            lab = np.where(tt[None, :, None] < 0.55, col3[:, 0:1] + (col3[:, 1:2] - col3[:, 0:1]) * (tt[None, :, None] / 0.55),
                           col3[:, 1:2] + (col3[:, 2:3] - col3[:, 1:2]) * ((tt[None, :, None] - 0.55) / 0.45))
            rgb = np.clip(ST.oklab2lin(lab), 0, None).astype(np.float32)
            out.append(ST.Strands(pts, wd, rgb, np.full(len(pts), 0.96, np.float32), nrm, spec=p.spec, spec_pow=26, spec_tint=(1.0, 0.85, 0.9), tag=p.name))
        return out


def whiskers(S: dict, t: float, Rc, n_side=7, seed=3, length=(8.5, 12.5), cam=None) -> ST.Strands | None:
    """Long pale whiskers rooted on the muzzle, drooping and fluttering a little."""
    hc, Rh = S["_head_frame"]
    rng = np.random.default_rng(seed)
    roots, dirs = [], []
    for sz in (1, -1):
        for i in range(n_side):
            row, col = divmod(i, 3)
            roots.append(hc + Rh @ np.array([8.8 - 0.3 * col, -2.6 + 0.55 * row - 0.2 * col, sz * (2.2 + 0.6 * col)], np.float32))
            sp = 0.25 + 0.22 * (row + col * 0.4)
            dirs.append(Rh @ np.array([0.55, 0.20 - 0.38 * row - 0.12 * col, sz * (0.9 + 0.2 * col) + sz * sp], np.float32))
    for sz in (1, -1):                                                         # eyebrow whiskers
        for i in range(2):
            roots.append(hc + Rh @ np.array([6.6, 3.6 - 0.2 * i, sz * (3.1 + 0.8 * i)], np.float32))
            dirs.append(Rh @ np.array([0.5, 0.65, sz * 0.7], np.float32))
    roots, dirs = np.array(roots, np.float32), np.array(dirs, np.float32)
    dirs /= np.linalg.norm(dirs, axis=1, keepdims=True)
    n = len(roots)
    L = (length[0] + (length[1] - length[0]) * rng.random(n)).astype(np.float32)
    ph = rng.random(n) * 6.28

    def wfun(pp, tt):
        return np.stack([-0.05 * np.sin(t * 3 + ph), 0.05 * np.sin(t * 4.1 + ph * 2), 0.08 * np.sin(t * 2.2 + ph)], -1) * tt[..., None] if np.ndim(tt) else 0

    pts, wd = ST.grow(roots, dirs, L, flow=lambda p: dirs, m=9, lift=1.0, curl=0.0, wobble=0.0, seed=seed, width=0.075, taper=0.7, jitter=0.0, gravity=(0, -0.55, 0), wind=wfun)
    col = np.broadcast_to(ST.srgb_to_lin(np.array([1.0, 0.93, 0.97], np.float32)), pts.shape).copy()
    return ST.Strands(pts, wd, col.astype(np.float32), np.full(n, 0.98, np.float32), None, spec=0.5, spec_pow=40, spec_tint=(1, 1, 1), tag="whisker")
