"""Geometría 2D mínima y sin dependencias pesadas: contornos (marching squares), simplificación, suavizado y corte por esquinas."""
from __future__ import annotations

import math

import numpy as np


def marching_squares(field, level=0.5):
    """Contornos de nivel de un campo 2D. -> lista de polilíneas [(x, y), ...] en coordenadas de píxel (centro = índice).
    Las polilíneas cerradas repiten el primer punto al final."""
    f = np.asarray(field, np.float32)
    h, w = f.shape
    a, b = f[:-1, :-1], f[:-1, 1:]
    c, d = f[1:, 1:], f[1:, :-1]               # a=(i,j) b=(i,j+1) c=(i+1,j+1) d=(i+1,j)
    idx = (a >= level) * 1 + (b >= level) * 2 + (c >= level) * 4 + (d >= level) * 8
    ci, cj = np.nonzero((idx > 0) & (idx < 15))
    # aristas: ('t',i,j) entre a-b ; ('r',i,j) entre b-c ; ('b',i,j) entre d-c ; ('l',i,j) entre a-d
    def pt(kind, i, j):
        if kind == "t":
            v0, v1 = f[i, j], f[i, j + 1]; t = (level - v0) / (v1 - v0 + 1e-12); return (j + t, float(i))
        if kind == "r":
            v0, v1 = f[i, j + 1], f[i + 1, j + 1]; t = (level - v0) / (v1 - v0 + 1e-12); return (float(j + 1), i + t)
        if kind == "b":
            v0, v1 = f[i + 1, j], f[i + 1, j + 1]; t = (level - v0) / (v1 - v0 + 1e-12); return (j + t, float(i + 1))
        v0, v1 = f[i, j], f[i + 1, j]; t = (level - v0) / (v1 - v0 + 1e-12); return (float(j), i + t)
    def key(kind, i, j):   # clave canónica compartida por celdas vecinas
        if kind == "b":
            return ("t", i + 1, j)
        if kind == "l":
            return ("r", i, j - 1)
        return (kind, i, j)
    table = {1: [("l", "t")], 2: [("t", "r")], 3: [("l", "r")], 4: [("r", "b")], 5: None, 6: [("t", "b")], 7: [("l", "b")],
             8: [("b", "l")], 9: [("t", "b")], 10: None, 11: [("r", "b")], 12: [("r", "l")], 13: [("t", "r")], 14: [("l", "t")]}
    segs = {}
    for i, j in zip(ci.tolist(), cj.tolist()):
        case = int(idx[i, j])
        pairs = table[case]
        if pairs is None:
            center = (a[i, j] + b[i, j] + c[i, j] + d[i, j]) / 4 >= level
            if case == 5:
                pairs = [("l", "b"), ("t", "r")] if center else [("l", "t"), ("r", "b")]
            else:
                pairs = [("l", "t"), ("r", "b")] if center else [("l", "b"), ("t", "r")]
        for e0, e1 in pairs:
            k0, k1 = key(e0, i, j), key(e1, i, j)
            for kk, other in ((k0, k1), (k1, k0)):
                segs.setdefault(kk, []).append(other)
            segs.setdefault(("p", k0), pt(e0, i, j))
            segs.setdefault(("p", k1), pt(e1, i, j))
    visited = set()
    lines = []
    keys = [k for k in segs if k[0] != "p"]
    for k0 in keys:
        if k0 in visited:
            continue
        # camina hasta un extremo abierto (o empieza en cualquier punto si es cerrada)
        chain = [k0]
        visited.add(k0)
        for direction in (0, 1):
            cur = k0
            prev = None
            nbrs = segs[cur]
            if direction == 1 and len(nbrs) < 2:
                break
            nxt = nbrs[direction] if direction < len(nbrs) else None
            while nxt is not None and nxt not in visited:
                visited.add(nxt)
                (chain.append if direction == 0 else (lambda x: chain.insert(0, x)))(nxt)
                prev, cur = cur, nxt
                cand = [n for n in segs[cur] if n != prev]
                nxt = cand[0] if cand else None
            if nxt is not None and nxt in visited and nxt == chain[0 if direction == 0 else -1] and len(chain) > 2:
                chain.append(nxt) if direction == 0 else chain.insert(0, nxt)
        lines.append([segs[("p", k)] for k in chain])
    return lines


def polyline_length(p):
    p = np.asarray(p, np.float32)
    return float(np.linalg.norm(np.diff(p, axis=0), axis=1).sum()) if len(p) > 1 else 0.0


def simplify(poly, eps=0.8):
    """Douglas-Peucker iterativo."""
    P = np.asarray(poly, np.float64)
    n = len(P)
    if n < 3:
        return P.tolist()
    keep = np.zeros(n, bool); keep[0] = keep[-1] = True
    stack = [(0, n - 1)]
    while stack:
        s, e = stack.pop()
        if e <= s + 1:
            continue
        a, b = P[s], P[e]
        ab = b - a
        L = np.hypot(*ab)
        seg = P[s + 1:e]
        d = np.abs(ab[0] * (seg[:, 1] - a[1]) - ab[1] * (seg[:, 0] - a[0])) / L if L > 1e-9 else np.linalg.norm(seg - a, axis=1)
        k = int(d.argmax())
        if d[k] > eps:
            m = s + 1 + k
            keep[m] = True
            stack += [(s, m), (m, e)]
    return P[keep].tolist()


def chaikin(poly, iters=2, closed=False):
    P = np.asarray(poly, np.float64)
    for _ in range(iters):
        if len(P) < 3:
            break
        Q = 0.75 * P[:-1] + 0.25 * P[1:]
        R = 0.25 * P[:-1] + 0.75 * P[1:]
        mid = np.empty((2 * len(Q), 2))
        mid[0::2], mid[1::2] = Q, R
        P = np.vstack([P[:1], mid, P[-1:]]) if not closed else np.vstack([mid, mid[:1]])
    return P.tolist()


def split_at_corners(poly, angle_deg=65.0, min_piece=3):
    """Parte una polilínea en tramos suaves cortando en las esquinas marcadas."""
    P = np.asarray(poly, np.float64)
    if len(P) < 4:
        return [P.tolist()]
    v = np.diff(P, axis=0)
    n = np.linalg.norm(v, axis=1) + 1e-9
    cosang = (v[:-1] * v[1:]).sum(1) / (n[:-1] * n[1:])
    turn = np.degrees(np.arccos(np.clip(cosang, -1, 1)))
    cuts = [0] + [i + 1 for i, t in enumerate(turn) if t > angle_deg] + [len(P) - 1]
    out = []
    for a, b in zip(cuts[:-1], cuts[1:]):
        if b - a >= 1:
            out.append(P[a:b + 1].tolist())
    return out or [P.tolist()]


def resample(poly, step):
    P = np.asarray(poly, np.float64)
    if len(P) < 2:
        return P.tolist()
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    if d[-1] < 1e-9:
        return P[:1].tolist()
    n = max(2, int(d[-1] / step) + 1)
    t = np.linspace(0, d[-1], n)
    return np.stack([np.interp(t, d, P[:, 0]), np.interp(t, d, P[:, 1])], 1).tolist()
