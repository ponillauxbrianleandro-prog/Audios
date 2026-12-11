"""Secondary motion of round 6: the fur and the fat are driven by the body, they do not follow it rigidly.

* every clump is a damped spring (swing `a`, degrees) with a second, softer spring for its tip (`b`): the body's acceleration at the clump's anchor (bob, stride, head nod, tail wave) and the
  angular acceleration of the frame it grows on push it, so it LAGS the body, overshoots a little and settles (zeta 0.35-0.55, natural frequency 2.0-3.4 Hz by region: the heavy long tail plume is
  slowest, cheek/crest clumps fastest = overlapping action). A soft travelling breeze (`wind`) is added as a moving equilibrium so the coat also breathes when the cat stands.
* the fat is a heavier, looser spring: belly pouch, cheeks, chest jiggle from the vertical acceleration of the body.
* angles are capped (|a| <= 14 deg, |b| <= 10 deg), so clumps cannot fold through the body; draw order is fixed, so they cannot cross each other.

Everything is precomputed per shot (fixed 120 Hz sub-steps from a warm-up before the shot) and sampled per frame, so frames can be rendered independently by parallel workers.
Parameters: no Albion footage could be obtained (YouTube bot check is never evaded), so the values are standard secondary-animation values (`engine/albion_motion.json` says so).
"""
from __future__ import annotations

import math

import numpy as np

from . import coat as CT

A_MAX, B_MAX = 14.0, 10.0
REGION_HZ = {"crest": 3.4, "flank_mid": 3.0, "flank_low": 2.6, "belly": 2.4, "thigh": 2.8, "legfur": 3.2, "bib": 2.7, "shoulder": 3.0, "mane": 3.4, "cheek": 3.1,
             "crown": 3.6, "chin": 3.0, "tail": 2.0, "chest_low": 2.6, "chest_up": 2.9}
G_LIN = 0.60                  # px/s^2 at the anchor -> rad/s^2 of swing, per (0.5 L)
KAPPA = 0.30                  # swing acceleration -> tip-bend drive


def wrap(d):
    return (d + 180.0) % 360.0 - 180.0


class Track:
    def __init__(self, t0, fps, names, ab, jig):
        self.t0, self.fps, self.names, self.ab, self.jig = t0, fps, names, ab, jig       # ab: (F, n, 2) degrees; jig: dict key -> (F,) px

    def at(self, t):
        x = (t - self.t0) * self.fps
        i = int(np.clip(math.floor(x), 0, self.ab.shape[0] - 2))
        q = float(np.clip(x - i, 0.0, 1.0))
        ab = self.ab[i] * (1 - q) + self.ab[i + 1] * q
        out = {"clump": {n: (float(ab[k, 0]), float(ab[k, 1])) for k, n in enumerate(self.names)}}
        for key, v in self.jig.items():
            out[key] = float(v[i] * (1 - q) + v[i + 1] * q)
        return out


def _second_diff(x, h):
    d = np.zeros_like(x)
    d[1:-1] = (x[2:] - 2 * x[1:-1] + x[:-2]) / (h * h)
    d[0], d[-1] = d[1], d[-2]
    return d


def _smooth(x, k=3):
    if k <= 1:
        return x
    ker = np.ones(k) / k
    pad = k // 2
    xp = np.pad(x, [(pad, pad)] + [(0, 0)] * (x.ndim - 1), mode="edge")
    return np.stack([np.convolve(xp[:, j], ker, mode="valid") for j in range(x.shape[1])], 1) if x.ndim == 2 else np.convolve(xp, ker, mode="valid")


def build_track(specs, pose_at, mkframe, t0, t1, fps=30, sub=4, warm=1.5, wind=1.0, seed=1, jiggle_pts=None, moving_at=None):
    """specs: clump specs; pose_at(t) -> pose; mkframe(pose) -> Frame at scale 1 and origin 0.
    jiggle_pts: dict key -> (anchor kind, rest xy, gain, k_hz, zeta, cap_px): fat masses driven by the vertical acceleration of that point.
    Returns a Track sampled at the output frames t0 + k/fps (k = 0..ceil((t1-t0)*fps))."""
    rng = np.random.default_rng(seed)
    n = len(specs)
    h = 1.0 / (fps * sub)
    nfr = int(math.ceil((t1 - t0) * fps)) + 1
    nsteps = int(round((t1 - t0 + warm) * fps * sub)) + sub + 2
    ts = t0 - warm + np.arange(nsteps + 1) * h
    # kinematics of each anchor along the sub-step grid
    pos = np.zeros((len(ts), n, 2))
    hed = np.zeros((len(ts), n))
    jp = {k: np.zeros((len(ts), 2)) for k in (jiggle_pts or {})}
    mv = np.ones(len(ts))
    for i, t in enumerate(ts):
        ps = pose_at(t)
        F = mkframe(ps)
        for j, sp in enumerate(specs):
            r, hd = CT.anchor_of(sp, F, ps)
            pos[i, j] = r
            hed[i, j] = hd
        for k, (kind, xy, *_rest) in (jiggle_pts or {}).items():
            jp[k][i] = (F.pts_torso([xy])[0] if kind == "torso" else F.pts_head([xy])[0] if kind == "head" else F([xy])[0])
        if moving_at is not None:
            mv[i] = moving_at(t)
    hed = np.unwrap(np.radians(hed), axis=0)
    hed = np.degrees(hed)
    acc = _smooth(np.stack([_second_diff(pos[:, :, 0], h), _second_diff(pos[:, :, 1], h)], -1).reshape(len(ts), -1), 5).reshape(len(ts), n, 2)
    acc = np.clip(acc, -9000.0, 9000.0)
    ang_acc = np.clip(_smooth(_second_diff(hed, h), 5), -2500.0, 2500.0)       # deg/s^2 of the frame the clump grows on
    # spring constants per clump (overlapping action: every region its own frequency, +-12 % jitter)
    hz = np.array([REGION_HZ.get(sp.region, 3.0) for sp in specs]) * (1 + 0.12 * rng.uniform(-1, 1, n))
    k1 = (2 * math.pi * hz) ** 2
    zeta1 = 0.45 + 0.08 * rng.uniform(-1, 1, n)
    c1 = 2 * zeta1 * np.sqrt(k1)
    hz2 = hz * 1.55
    k2 = (2 * math.pi * hz2) ** 2
    c2 = 2 * 0.38 * np.sqrt(k2)
    L = np.array([sp.L for sp in specs])
    gain = np.array([{"tail": 0.30, "legfur": 0.35, "crown": 0.6, "chin": 0.6, "cheek": 0.7, "mane": 0.7}.get(sp.region, 1.0) for sp in specs])
    ph = rng.uniform(0, 2 * math.pi, n)
    # breeze: a travelling wave along the body (head -> tail), amplitude in degrees, a moving equilibrium
    xs = np.array([sp.anchor[1] if sp.anchor[0] in ("torso", "bust") else 0.0 for sp in specs])
    a = np.zeros(n); w = np.zeros(n); b = np.zeros(n); wb = np.zeros(n)
    out_ab = np.zeros((nfr, n, 2))
    jig_state = {k: [0.0, 0.0] for k in (jiggle_pts or {})}
    out_j = {k: np.zeros(nfr) for k in (jiggle_pts or {})}
    next_out = 0
    for i, t in enumerate(ts):
        nrm = np.stack([-np.sin(np.radians(hed[i])), np.cos(np.radians(hed[i]))], 1)
        drive_lin = -G_LIN * np.einsum("nk,nk->n", acc[i], nrm) / (0.5 * L)               # rad/s^2
        drive_deg = gain * (np.degrees(drive_lin) - ang_acc[i])                                   # deg/s^2 (inertia of the body's rotation too)
        amp = wind * (2.6 - 1.2 * (1 - 0) * (mv[i] if moving_at is not None else 0.0))
        eq = amp * np.sin(2 * math.pi * (0.7 * t) - xs / 260.0 + ph * 0.25)
        acc_a = -k1 * (a - eq) - c1 * w + drive_deg
        w += acc_a * h
        a += w * h
        a = np.clip(a, -A_MAX, A_MAX)
        acc_b = -k2 * b - c2 * wb - KAPPA * acc_a
        wb += acc_b * h
        b += wb * h
        b = np.clip(b, -B_MAX, B_MAX)
        tt = t - t0
        if tt >= -1e-9 and next_out < nfr and tt >= next_out / fps - 1e-9:
            out_ab[next_out, :, 0] = a
            out_ab[next_out, :, 1] = b
            next_out += 1
    # fat masses: one vector pass each
    for key, (kind, xy, gain, khz, zeta, cap) in (jiggle_pts or {}).items():
        ay = np.clip(_smooth(_second_diff(jp[key][:, 1], h)[:, None], 5)[:, 0], -9000.0, 9000.0)
        kk = (2 * math.pi * khz) ** 2
        cc = 2 * zeta * math.sqrt(kk)
        x = v = 0.0
        no = 0
        for i, t in enumerate(ts):
            v += (-kk * x - cc * v - gain * ay[i]) * h
            x += v * h
            x = float(np.clip(x, -cap, cap))
            tt = t - t0
            if tt >= -1e-9 and no < nfr and tt >= no / fps - 1e-9:
                out_j[key][no] = x
                no += 1
    return Track(t0, fps, [sp.name for sp in specs], out_ab, out_j)


# ----------------------------------------------------------------------------- convenience for the two views
SIDE_JIGGLE = {"belly": ("torso", (0.0, -168.0), 0.30, 2.6, 0.22, 10.0), "cheek": ("head", (-60.0, 100.0), 0.20, 3.0, 0.25, 7.0)}
BUST_JIGGLE = {"cheek": ("bust", (200.0, 86.0), 0.16, 3.0, 0.25, 9.0), "chest": ("bust", (0.0, 430.0), 0.22, 2.2, 0.25, 10.0)}
