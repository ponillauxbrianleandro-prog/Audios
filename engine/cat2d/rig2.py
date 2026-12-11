"""(round 6, chubby proportions) 2D rig for the profile cat: a deterministic pose per time `t`. Nothing is simulated, so nothing can glitch: feet follow a closed gait curve, the body bobs,
the tail carries a travelling wave, the fur clumps sway with a BOUNDED angle (fixed z-order => they cannot cross).

Local space: origin on the ground under the torso centre, +x = forward (the cat faces right), y is down (up = negative), units = px at scale 1.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

TAU = 2 * math.pi

LIFT = 0.0                                  # the torso sits this much above the first drawing (long legs, Albion's chunky stance)
HIP = np.array([-175.0, -300.0])             # hind leg root (in torso space, before bob/pitch)
SHOULDER = np.array([175.0, -300.0])         # front leg root
FRONT_HOME = 190.0                           # paw home x under the shoulder
HIND_HOME = -200.0
SWAY_MAX = 0.10                              # clump bend limit (fraction of length): about 6 degrees at the tip


def ease(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def ik2(a, target, l1, l2, forward):
    """Two-bone IK: returns the middle joint. `forward` True -> the joint sits on the +x side of the a->target line, else on the -x side."""
    a = np.asarray(a, float); t = np.asarray(target, float)
    d = t - a
    dist = float(np.linalg.norm(d))
    dist = min(max(dist, abs(l1 - l2) + 1e-3), l1 + l2 - 1e-3)
    u = d / (np.linalg.norm(d) + 1e-9)
    cosA = (l1 * l1 + dist * dist - l2 * l2) / (2 * l1 * dist)
    ang = math.acos(min(max(cosA, -1), 1))
    best = None
    for sgn in (1, -1):
        c, s = math.cos(sgn * ang), math.sin(sgn * ang)
        m = a + l1 * np.array([u[0] * c - u[1] * s, u[0] * s + u[1] * c])
        key = m[0] - (a[0] + t[0]) / 2
        if best is None or (key > best[0] if forward else key < best[0]):
            best = (key, m)
    return best[1]


@dataclass
class Gait:
    period: float = 0.62                      # seconds per cycle
    duty: float = 0.55                        # fraction of the cycle a paw is on the ground
    speed: float = 420.0                      # ground speed in local px/s (stride is derived so that stance paws do not slip)
    lift: float = 46.0
    phases: tuple = (0.0, 0.5, 0.5, 0.0)      # near_front, far_front, near_hind, far_hind (trot: diagonals together)
    bob: float = 9.0
    tail_amp: float = 0.30
    head_nod: float = 3.0

    @property
    def stride(self):
        return self.speed * self.duty * self.period


def foot(phi, g: Gait):
    """Paw offset (dx, lift_up, toe_angle_deg) for cycle phase phi in [0,1)."""
    phi = phi % 1.0
    S = g.stride
    if phi < g.duty:                                       # stance: the paw is fixed on the ground (moves back relative to the body)
        u = phi / g.duty
        return S / 2 - S * u, 0.0, 0.0
    u = (phi - g.duty) / (1 - g.duty)                      # swing: arc forward
    e = ease(u)
    return -S / 2 + S * e, g.lift * math.sin(math.pi * u) ** 0.9, -28.0 * math.sin(math.pi * u) + 14.0 * (1 - u) * (u < 0.3)


@dataclass
class Pose:
    t: float
    gait: Gait
    bob: float = 0.0
    pitch: float = 0.0                          # degrees, + = nose down
    legs: dict = field(default_factory=dict)    # name -> dict(joints=[...], paw=(x,y), toe=deg, ankle=(x,y))
    tail: np.ndarray = None                     # (7,2) centre line
    tail_w: tuple = (150, 140, 126, 112, 98, 84, 70)
    head_nod: float = 0.0                       # degrees
    blink: float = 0.0
    ear: float = 0.0
    sway: np.ndarray = None                     # per clump bend
    breath: float = 0.0
    mouth: float = 0.0


def blink_curve(t, times, dur=0.18):
    b = 0.0
    for t0 in times:
        x = (t - t0) / dur
        if 0 <= x <= 1:
            b = max(b, math.sin(math.pi * x) ** 1.2)
    return b


def pose(t, gait: Gait | None = None, n_sway=24, moving=1.0, blink_times=(1.3, 3.9, 6.2, 9.1, 12.6, 15.3), tail_base=216.0, phase0=0.0):
    """`moving` in [0,1] blends from a standing pose (paws planted under the body, breathing) to the gait."""
    g = gait or Gait()
    m = float(np.clip(moving, 0, 1))
    cyc = (t / g.period + phase0)
    p = Pose(t=t, gait=g)
    p.bob = m * g.bob * math.sin(TAU * 2 * cyc + 0.6) + (1 - m) * 1.6 * math.sin(TAU * t / 3.0)
    p.pitch = m * 1.6 * math.sin(TAU * 2 * cyc - 0.4)
    p.breath = math.sin(TAU * t / 3.0)
    p.head_nod = m * g.head_nod * math.sin(TAU * cyc - 0.9) + (1 - m) * 1.2 * math.sin(TAU * t / 3.0 + 1.0)
    p.blink = blink_curve(t, blink_times)
    p.ear = max(0.0, math.sin(TAU * t / 5.3 + 0.5)) ** 12
    # --- legs
    names = ("near_front", "far_front", "near_hind", "far_hind")
    for name, ph in zip(names, g.phases):
        front = name.endswith("front")
        home = FRONT_HOME if front else HIND_HOME
        dx, up, toe = foot(cyc + ph, g)
        dx, up, toe = dx * m, up * m, toe * m
        # paw contact point (ground = y 0); torso moves by bob, so the paw is measured from the ground, not from the body
        stagger = (1.0 - m) * {"far_front": 30.0, "far_hind": -26.0}.get(name, 0.0)          # a standing cat never has both paws of a pair exactly aligned
        paw = np.array([home + dx + stagger, -up])
        root = (SHOULDER if front else HIP) + np.array([0.0, p.bob * 0.0])
        root = root + np.array([0.0, p.bob])
        ankle = paw + np.array([-8.0 if front else -6.0, -46.0])        # the leg ends 46 px above the ground (big paw)
        if front:
            elbow = ik2(root, ankle, 150.0, 140.0, forward=False)
            joints = [root, elbow, ankle]
        else:
            hock = ankle + np.array([-36.0, -96.0]) + np.array([14.0 * math.sin(math.radians(toe)), 0.0])
            knee = ik2(root, hock, 150.0, 130.0, forward=True)
            joints = [root, knee, hock, ankle]
        p.legs[name] = dict(joints=[np.array(j, float) for j in joints], paw=paw, toe=toe, ankle=ankle)
    # --- tail: travelling wave on a base S-curve (root at the rump)
    root = np.array([-290.0, -390.0 + p.bob])
    ang = tail_base
    pts = [root.copy()]
    L = 70.0
    for i in range(6):
        curve = (-14.0, -10.0, 4.0, 18.0, 28.0, 30.0)[i]
        wave = g.tail_amp * 60.0 * math.sin(TAU * (cyc * 1.0 if m > 0.1 else t / 2.6) - 0.8 * i) * (0.4 + 0.12 * i) * (0.4 + 0.6 * m) + (1 - m) * 7 * math.sin(TAU * t / 2.6 - 0.7 * i)
        ang += curve + wave * 0.35
        pts.append(pts[-1] + L * np.array([math.cos(math.radians(ang)), math.sin(math.radians(ang))]))
    p.tail = np.array(pts)
    # --- clump sway: travelling lag along the body, bounded
    k = np.arange(n_sway)
    p.sway = np.clip((0.035 * m + 0.012) * np.sin(TAU * (cyc if m > 0.1 else t / 2.0) - 0.55 * k) + 0.012 * np.sin(TAU * t / 3.0 + k), -SWAY_MAX, SWAY_MAX)
    return p
