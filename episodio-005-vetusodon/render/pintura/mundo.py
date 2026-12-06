"""Mundo compartido: candidatos de plantas por bioma (reutiliza mapas y reglas de `world.py`/`biomes.py`, SIN cargar los sprites viejos)."""
import numpy as np
import cv2
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parents[1]
if str(AQUI) not in sys.path:
    sys.path.insert(0, str(AQUI))
import world  # noqa: E402
import biomes  # noqa: E402
from util import fbm  # noqa: E402

_CAND = None
SCNS = {}
MIST = None


def preparar():
    global _CAND, MIST
    if _CAND is not None:
        return
    world.load()
    MIST = fbm((256, 1024), 2.4, 77)
    rng = np.random.default_rng(2024)
    n = 900000
    X = rng.uniform(-128, 128, n)
    Z = rng.uniform(0.5, 495, n)
    m = world.MAPS[0]
    tx = ((X - world.GX0) / world.GRES).astype(int)
    tz = ((Z - world.GZ0) / world.GRES).astype(int)
    clump = cv2.resize(fbm((512, 512), 1.8, 5), (m.shape[1], m.shape[0]))[tz, tx]
    _CAND = dict(X=X, Z=Z, veg=m[tz, tx, 1], tone=m[tz, tx, 2], dist=m[tz, tx, 3], clump=clump)


def escena(name):
    """Mismo reparto determinista que el motor anterior (mismas reglas por bioma)."""
    preparar()
    if name in SCNS:
        return SCNS[name]
    B = biomes.BIOMES[name]
    c = _CAND
    n = len(c["X"])
    rng = np.random.default_rng(sum(map(ord, name)))
    dist = c["dist"] + B.get("dry", 0.0) * (1.0 + 2.2 * c["tone"])
    kind = np.full(n, -1)
    names = []
    lo, hi = np.zeros(n, np.float32), np.ones(n, np.float32)
    for r in B["flora"]:
        u = rng.uniform(0, 1, n)
        ok = (kind < 0) & (u < r["p"]) & (dist > r.get("dmin", 0.3)) & (dist < r.get("dmax", 1e9))
        ok &= (c["veg"] > r.get("vmin", -1)) & (c["clump"] > r.get("cmin", -1)) & (c["clump"] < r.get("cmax", 9))
        ok &= (c["Z"] > r.get("zmin", 0)) & (c["Z"] < r.get("zmax", 1e9))
        if "box" in r:
            x0, x1, z0, z1 = r["box"]
            ok &= (c["X"] > x0) & (c["X"] < x1) & (c["Z"] > z0) & (c["Z"] < z1)
        if r["kind"] not in names:
            names.append(r["kind"])
        kind[ok] = names.index(r["kind"])
        s0, s1 = r.get("sc", (0.6, 1.2))
        lo[ok], hi[ok] = s0, s1
    sel = kind >= 0
    ns = int(sel.sum())
    S = dict(X=c["X"][sel], Z=c["Z"][sel], kind=kind[sel], var=rng.integers(0, 64, ns),
             sc=(lo[sel] + (hi[sel] - lo[sel]) * rng.uniform(0, 1, ns)), ph=rng.uniform(0, 6.28, ns), yaw=rng.uniform(0, 6.28, ns),
             dist=dist[sel], names=names, r=rng.uniform(0, 1, ns), jit=rng.normal(0, 1, (ns, 3)).astype(np.float32))
    SCNS[name] = S
    return S


# nombre de kind del bioma → (especie del banco, tinte RGB, sin_hojas)
_TINTE = dict(dry=(1.18, 1.0, 0.62), snow=(1.05, 1.08, 1.12), autumn=(1.45, 0.95, 0.40), frozen=(0.95, 1.05, 1.12), stone=(0.9, 0.9, 0.9), hi=(1.0, 1.0, 1.0))
_ESP = {"gigantopteris": "seedfern", "branch": "shrub", "rama_alta": "shrub"}


def info_kind(nombre, especies):
    base, *mods = nombre.split("_")
    esp = _ESP.get(nombre, _ESP.get(base, base))
    if esp not in especies:
        return None
    tint = np.ones(3, np.float32)
    nohoja = 0
    for m in mods:
        if m in _TINTE:
            tint = tint * np.array(_TINTE[m], np.float32)
        if m == "bare":
            nohoja = 1
    return esp, tint, nohoja
