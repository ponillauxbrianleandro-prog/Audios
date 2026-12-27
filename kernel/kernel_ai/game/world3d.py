"""Mundo 3D del juego «explorador»: una isla generada con un mapa de alturas, sus colecciones, los enemigos que patrullan por tiempo y la ruta del robot.

Todo es determinista por semilla y usa solo NumPy (corre igual en el celular). Unidades: metros; `y` crece hacia arriba (como en Godot).
El suelo se muestrea con `height_at`, que reparte cada celda en los MISMOS dos triángulos que dibuja y colisiona el juego: lo que Kernel calculó es lo que pisa el personaje.
Filas del mapa = z, columnas = x; el origen del mundo está en el centro de la isla."""
from __future__ import annotations

import heapq
import math

import numpy as np

from ..core.rng import rng

CELL = 2.0                    # metros entre muestras del mapa de alturas
WATER_Y = 0.0
WALK_SLOPE = 0.58             # pendiente máxima (Δy/Δx) que usa la ruta del robot (≈30°); el personaje sube hasta ~46°
SPEED = 6.0                   # m/s del personaje: el robot lo usa para estimar tiempos
MOTE_R = 1.0                  # radio de recogida de una mota
GEM_R = 1.15
GEM_LIFT = 2.5                # los cristales flotan a esta altura sobre el suelo: hay que saltar para tomarlos
CORE_Y = 0.9                  # altura (sobre los pies) del punto del cuerpo con el que se tocan las colecciones
MOTE_LIFT = 0.85              # las motas y los corazones flotan a esta altura: se toman caminando
HEART_LIFT = 0.9
HEART_R = 1.1
CLEAR = 0.9                   # holgura (m) entre la ruta y un obstáculo
GOAL_NEED = 0.6               # la baliza solo se enciende con esta fracción de motas

PHYS = dict(speed=SPEED, accel=42.0, air_accel=18.0, friction=55.0, gravity=27.0, jump_v=10.4, jump_cut=0.5, coyote=0.11, buffer=0.12, stomp_v=9.5,
            hurt_s=1.4, knock_v=7.5, knock_up=6.0, max_fall=40.0, r=0.38, h=1.5, turn=16.0, floor_angle=52.0)

DIFFICULTY3D = [   # por nivel: muestras por lado, relieve (m), motas, cristales, corazones, babosas, árboles, rocas, tinte
    dict(res=49, amp=5.0, motes=70, gems=2, hearts=0, slimes=3, trees=46, rocks=22, vias=3, tint="meadow"),
    dict(res=57, amp=6.5, motes=100, gems=3, hearts=1, slimes=5, trees=60, rocks=30, vias=4, tint="caves"),
    dict(res=65, amp=8.5, motes=135, gems=4, hearts=1, slimes=7, trees=72, rocks=40, vias=5, tint="peaks"),
    dict(res=73, amp=8.0, motes=170, gems=5, hearts=1, slimes=9, trees=84, rocks=48, vias=6, tint="isles"),
]


# ------------------------------------------------------------------------------------------------ suelo
def value_noise(r: np.random.Generator, res: int, octaves: int = 4, base: int = 3, persistence: float = 0.5) -> np.ndarray:
    """Ruido de valor suave en [-1, 1] sobre una malla `res`×`res` (interpolación con smoothstep, separable)."""
    out = np.zeros((res, res))
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        n = base * 2 ** o + 1
        lat = r.random((n, n)) * 2.0 - 1.0
        xs = np.linspace(0.0, n - 1 - 1e-9, res)
        i0 = np.floor(xs).astype(int)
        f = xs - i0
        f = f * f * (3.0 - 2.0 * f)
        rows = lat[i0, :] * (1 - f)[:, None] + lat[i0 + 1, :] * f[:, None]
        out += amp * (rows[:, i0] * (1 - f)[None, :] + rows[:, i0 + 1] * f[None, :])
        tot += amp
        amp *= persistence
    return out / tot


def half_extent(res: int) -> float:
    return (res - 1) * CELL / 2.0


def height_at(h: np.ndarray, x: float, z: float) -> float:
    """Altura del suelo en (x, z): cada celda son dos triángulos con la diagonal de (i+1, j) a (i, j+1) (igual que la malla y la colisión del juego)."""
    res = h.shape[0]
    half = half_extent(res)
    fx = (min(max(x, -half), half - 1e-6) + half) / CELL
    fz = (min(max(z, -half), half - 1e-6) + half) / CELL
    i, j = int(fx), int(fz)
    u, v = fx - i, fz - j
    h00, h10, h01, h11 = h[j, i], h[j, i + 1], h[j + 1, i], h[j + 1, i + 1]
    if u + v <= 1.0:
        return float(h00 + u * (h10 - h00) + v * (h01 - h00))
    return float(h11 + (1 - u) * (h01 - h11) + (1 - v) * (h10 - h11))


def _flat(h: np.ndarray, x: float, z: float, rad: float) -> float:
    """Variación del suelo (máx − mín) en un círculo de radio `rad` alrededor de (x, z)."""
    vals = [height_at(h, x, z)] + [height_at(h, x + rad * math.cos(a), z + rad * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 12, endpoint=False)]
    return max(vals) - min(vals)


def cell_of(res: int, x: float, z: float) -> tuple[int, int]:
    half = half_extent(res)
    return (min(max(int(round((x + half) / CELL)), 0), res - 1), min(max(int(round((z + half) / CELL)), 0), res - 1))   # (i, j)


def pos_of(res: int, i: int, j: int) -> tuple[float, float]:
    half = half_extent(res)
    return (i * CELL - half, j * CELL - half)


def slope_map(h: np.ndarray) -> np.ndarray:
    gx = np.zeros_like(h)
    gz = np.zeros_like(h)
    gx[:, 1:-1] = (h[:, 2:] - h[:, :-2]) / (2 * CELL)
    gx[:, 0], gx[:, -1] = (h[:, 1] - h[:, 0]) / CELL, (h[:, -1] - h[:, -2]) / CELL
    gz[1:-1, :] = (h[2:, :] - h[:-2, :]) / (2 * CELL)
    gz[0, :], gz[-1, :] = (h[1, :] - h[0, :]) / CELL, (h[-1, :] - h[-2, :]) / CELL
    return np.hypot(gx, gz)


def _smooth(a: float, b: float, x: float) -> float:
    t = min(max((x - a) / (b - a), 0.0), 1.0)
    return t * t * (3 - 2 * t)


def make_heights(r: np.random.Generator, spec: dict, spawn_xz: tuple[float, float], goal_xz: tuple[float, float]) -> np.ndarray:
    res = spec["res"]
    half = half_extent(res)
    xs = (np.arange(res) - (res - 1) / 2) * CELL
    X, Z = np.meshgrid(xs, xs)
    R = np.sqrt(X ** 2 + Z ** 2) / (half * 0.9)
    R = R * (1.0 + 0.24 * value_noise(r, res, 3, 3))                       # costa irregular
    fall = np.clip(1.0 - R ** 2.2, 0.0, 1.0)
    broad = value_noise(r, res, 3, 2) * 0.5 + 0.5                           # lomas anchas
    ridge = 1.0 - np.abs(value_noise(r, res, 4, 3))                         # crestas
    h = spec["amp"] * fall * (0.18 + 0.55 * broad ** 1.3 + 0.35 * ridge ** 3) + 0.3 * value_noise(r, res, 3, 12) * fall - 0.35
    for _ in range(int(2 + spec["res"] // 30)):                              # colinas sueltas
        ang = float(r.uniform(0, 2 * math.pi))
        rad_ = float(r.uniform(0.1, 0.62)) * half
        cx, cz, sg = math.cos(ang) * rad_, math.sin(ang) * rad_, float(r.uniform(6.0, 11.0))
        h += spec["amp"] * float(r.uniform(0.35, 0.8)) * np.exp(-((X - cx) ** 2 + (Z - cz) ** 2) / (2 * sg ** 2)) * (fall > 0.2)
    gx, gz = goal_xz
    h += spec["amp"] * 0.7 * np.exp(-((X - gx) ** 2 + (Z - gz) ** 2) / (2 * 8.0 ** 2)) * (fall > 0.15)    # la colina de la baliza
    sx, sz = spawn_xz
    d = np.sqrt((X - sx) ** 2 + (Z - sz) ** 2)
    w = np.clip((10.0 - d) / 6.0, 0.0, 1.0)
    w = w * w * (3 - 2 * w)
    h = h * (1 - w) + 1.3 * w                                               # claro llano donde nace el personaje
    return np.where(h < 0, h * 2.4, h)                                      # bajo el agua el fondo cae más rápido


# ------------------------------------------------------------------------------------------------ rutas
_N8 = [(-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)]


def component(free: np.ndarray, start: tuple[int, int]) -> np.ndarray:
    """Celdas alcanzables desde `start` (i, j) moviéndose por celdas libres en 8 direcciones."""
    seen = np.zeros_like(free, bool)
    if not free[start[1], start[0]]:
        return seen
    seen[start[1], start[0]] = True
    stack = [start]
    n = free.shape[0]
    while stack:
        i, j = stack.pop()
        for di, dj in _N8:
            a, b = i + di, j + dj
            if 0 <= a < n and 0 <= b < n and free[b, a] and not seen[b, a]:
                seen[b, a] = True
                stack.append((a, b))
    return seen


def astar(free: np.ndarray, h: np.ndarray, a: tuple[int, int], b: tuple[int, int], extra_cost: np.ndarray | None = None) -> list[tuple[int, int]] | None:
    """Camino de celdas (i, j) de `a` a `b`; cuesta más subir y pasar cerca de lo prohibido (`extra_cost`)."""
    n = free.shape[0]
    if not (free[a[1], a[0]] and free[b[1], b[0]]):
        return None
    g = {a: 0.0}
    prev: dict = {}
    pq = [(math.hypot(a[0] - b[0], a[1] - b[1]), 0.0, a)]
    while pq:
        _, gc, cur = heapq.heappop(pq)
        if cur == b:
            out = [cur]
            while cur in prev:
                cur = prev[cur]
                out.append(cur)
            return out[::-1]
        if gc > g.get(cur, 1e18) + 1e-9:
            continue
        for di, dj in _N8:
            nx, ny = cur[0] + di, cur[1] + dj
            if not (0 <= nx < n and 0 <= ny < n and free[ny, nx]):
                continue
            if di and dj and not (free[cur[1], nx] and free[ny, cur[0]]):       # sin cortar esquinas
                continue
            step = math.hypot(di, dj) + 2.0 * abs(h[ny, nx] - h[cur[1], cur[0]]) / CELL + (0.0 if extra_cost is None else float(extra_cost[ny, nx]))
            ng = gc + step
            if ng < g.get((nx, ny), 1e18):
                g[(nx, ny)] = ng
                prev[(nx, ny)] = cur
                heapq.heappush(pq, (ng + math.hypot(nx - b[0], ny - b[1]), ng, (nx, ny)))
    return None


def los(free: np.ndarray, res: int, p: tuple[float, float], q: tuple[float, float], step: float = 0.5) -> bool:
    """¿Se puede ir en línea recta de p a q sin salir de las celdas libres?"""
    n = max(1, int(math.hypot(q[0] - p[0], q[1] - p[1]) / step))
    for k in range(n + 1):
        t = k / n
        i, j = cell_of(res, p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t)
        if not free[j, i]:
            return False
    return True


def simplify(free: np.ndarray, res: int, pts: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Estira el camino de celdas: deja solo los puntos donde hay que doblar (cada tramo es una recta libre)."""
    if len(pts) <= 2:
        return pts
    out = [pts[0]]
    k = 0
    while k < len(pts) - 1:
        m = len(pts) - 1
        while m > k + 1 and not los(free, res, pts[k], pts[m]):
            m -= 1
        out.append(pts[m])
        k = m
    return out


def polyline(pts: list[tuple[float, float]], step: float) -> list[tuple[float, float]]:
    """Puntos cada `step` metros a lo largo de la poligonal."""
    out = [pts[0]]
    carry = 0.0
    for a, b in zip(pts, pts[1:]):
        d = math.hypot(b[0] - a[0], b[1] - a[1])
        s = step - carry
        while s <= d:
            t = s / d
            out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
            s += step
        carry = d - (s - step)
    return out


def length(pts) -> float:
    return sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:]))


# ------------------------------------------------------------------------------------------------ enemigos
def enemy_pos(e: dict, t: float) -> tuple[float, float]:
    """Posición (x, z) de una babosa en el instante t: recorre un círculo a velocidad constante. Misma fórmula que el juego."""
    a = float(e["phase"]) + float(e["w"]) * t
    return (float(e["cx"]) + float(e["r"]) * math.cos(a), float(e["cz"]) + float(e["r"]) * math.sin(a))


# ------------------------------------------------------------------------------------------------ el nivel
def _scatter(r, cand: np.ndarray, res: int, n: int, min_gap: float, taken: list[tuple[float, float, float]], rad: tuple[float, float],
             avoid: list[tuple[float, float, float]] = (), tries: int = 40) -> list[dict]:
    """Elige hasta `n` posiciones entre las celdas `cand` (máscara), separadas entre sí y lejos de `avoid` (x, z, radio); devuelve {x, z, r}."""
    idx = np.argwhere(cand)
    out: list[dict] = []
    if not len(idx):
        return out
    for _ in range(n * tries):
        if len(out) >= n:
            break
        j, i = idx[int(r.integers(0, len(idx)))]
        x, z = pos_of(res, int(i), int(j))
        x += float(r.uniform(-0.9, 0.9))
        z += float(r.uniform(-0.9, 0.9))
        rr = float(r.uniform(*rad))
        if all(math.hypot(x - tx, z - tz) > min_gap + rr + tr for tx, tz, tr in taken) and all(math.hypot(x - ax, z - az) > rr + ar for ax, az, ar in avoid):
            taken.append((x, z, rr))
            out.append({"x": round(x, 2), "z": round(z, 2), "r": round(rr, 2)})
    return out


def build_level(seed: int, index: int, lang: str = "es", names: list[str] | None = None, tuning: dict | None = None) -> dict:
    """Nivel `index` (0-based) de la semilla `seed`. Devuelve todo lo que el juego necesita (mapa de alturas incluido)."""
    spec = dict(DIFFICULTY3D[min(index, len(DIFFICULTY3D) - 1)])
    spec.update({k: v for k, v in (tuning or {}).items() if k in spec})
    for attempt in range(12):
        lvl = _try_build(seed, index, spec, attempt, names)
        if lvl is not None:
            errs = check(lvl)                                                 # el mapa se ve en una malla de 2 m: la última palabra la tiene la comprobación continua
            if not errs:
                return lvl
            FAILS.append("comprobación: " + errs[0][:60])
    raise RuntimeError(f"no se pudo generar un mundo 3D válido (semilla {seed}, nivel {index + 1})")


FAILS: list[str] = []                                  # motivos por los que un intento no sirvió (para diagnóstico)


def _fail(why: str):
    FAILS.append(why)
    return None


def _erode(m: np.ndarray) -> np.ndarray:
    o = m.copy()
    o[1:, :] &= m[:-1, :]
    o[:-1, :] &= m[1:, :]
    o[:, 1:] &= m[:, :-1]
    o[:, :-1] &= m[:, 1:]
    return o


def _try_build(seed: int, index: int, spec: dict, attempt: int, names: list[str] | None) -> dict | None:
    r = rng(seed, "world3d", index, attempt)
    res = spec["res"]
    half = half_extent(res)
    xs = (np.arange(res) - (res - 1) / 2) * CELL
    X, Z = np.meshgrid(xs, xs)
    ang = float(r.uniform(0, 2 * math.pi))
    spawn_t = (math.cos(ang) * half * 0.55, math.sin(ang) * half * 0.55)
    ang_g = ang + math.pi + float(r.uniform(-0.5, 0.5))
    goal_t = (math.cos(ang_g) * half * 0.5, math.sin(ang_g) * half * 0.5)
    h = make_heights(r, spec, spawn_t, goal_t)
    slope = slope_map(h)
    base = (h > 0.5) & (slope < WALK_SLOPE)
    walk = base & _erode(base)                                               # un anillo de seguridad: la ruta no roza el agua ni lo empinado
    wi = np.argwhere(walk)                                                   # (j, i)
    if len(wi) < 300:
        return _fail('if len(wi) < 300')
    k = int(np.argmin((xs[wi[:, 1]] - spawn_t[0]) ** 2 + (xs[wi[:, 0]] - spawn_t[1]) ** 2))
    s_cell = (int(wi[k][1]), int(wi[k][0]))
    reach = component(walk, s_cell)
    if reach.sum() < max(300, 0.25 * walk.sum()):
        return _fail('if reach.sum() < max(300 0.25  walk.sum())')
    sx, sz = pos_of(res, *s_cell)
    # --- baliza: la celda alcanzable más alta de la mitad lejana, cerca de donde se esperaba
    ri = np.argwhere(reach)
    rx, rz = xs[ri[:, 1]], xs[ri[:, 0]]
    far = np.hypot(rx - sx, rz - sz) > half * 0.9
    if far.sum() < 5:
        return _fail('if far.sum() < 5')
    score = np.where(far, h[ri[:, 0], ri[:, 1]] - 0.03 * np.hypot(rx - goal_t[0], rz - goal_t[1]), -1e9)
    k = int(np.argmax(score))
    g_cell = (int(ri[k][1]), int(ri[k][0]))
    gx, gz = pos_of(res, *g_cell)
    # --- camino principal: de la salida a la baliza pasando por rodeos a uno y otro lado de la recta (así recorre la isla)
    L0 = math.hypot(gx - sx, gz - sz)
    ux, uz = (gx - sx) / L0, (gz - sz) / L0
    nx, nz = -uz, ux
    side = 1.0 if float(r.random()) < 0.5 else -1.0
    vias: list[tuple[int, int]] = []
    nv = int(spec["vias"])
    for q in range(nv):
        for _t in range(80):
            f = (q + 1) / (nv + 1)
            off = side * float(r.uniform(0.25, 0.6)) * half
            ci, cj = cell_of(res, sx + ux * L0 * f + nx * off + float(r.uniform(-5, 5)), sz + uz * L0 * f + nz * off + float(r.uniform(-5, 5)))
            if reach[cj, ci] and slope[cj, ci] < 0.4:
                vias.append((ci, cj))
                break
        side = -side
    stops = [s_cell] + vias + [g_cell]
    extra = np.where(h < 1.0, 3.0, 0.0)                                      # preferir tierra adentro a la playa
    mverts: list[tuple[float, float]] = []                                   # vértices del camino principal: tramos rectos y libres, con los rodeos como vértices fijos
    for a, b in zip(stops, stops[1:]):
        seg = astar(walk, h, a, b, extra)
        if seg is None:
            return _fail("camino principal")
        leg = simplify(walk, res, [pos_of(res, i, j) for i, j in seg])
        mverts += leg if not mverts else leg[1:]
    mline = polyline(mverts, 1.0)                                            # el mismo camino cada metro (el índice = metros recorridos)
    ML = np.asarray(mline)
    if length(mline) < half * 1.2:
        return _fail('if length(mline) < half  1.2')
    # --- puntos de control a 28 %, 55 % y 80 %; babosas que patrullan un círculo que cruza el camino (lejos de los puntos de control)
    cps = [{"x": round(mline[int(len(mline) * f)][0], 2), "z": round(mline[int(len(mline) * f)][1], 2), "m": int(len(mline) * f)} for f in (0.28, 0.55, 0.8)]
    slimes: list[dict] = []
    for _k in range(int(spec["slimes"])):
        for _t in range(150):
            m = int(r.integers(16, max(17, len(mline) - 8)))
            if any(abs(m - e["m"]) < 10 for e in slimes) or any(abs(m - c["m"]) < 7 for c in cps):
                continue
            px, pz = mline[m]
            rad = float(r.uniform(2.6, 3.8))
            off = float(r.uniform(-1.0, 1.0))
            ax_, az_ = mline[min(m + 2, len(mline) - 1)][0] - mline[max(m - 2, 0)][0], mline[min(m + 2, len(mline) - 1)][1] - mline[max(m - 2, 0)][1]
            al = math.hypot(ax_, az_) or 1.0
            cx, cz = px - az_ / al * off, pz + ax_ / al * off
            ring = [(cx + rad * math.cos(a), cz + rad * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 16, endpoint=False)]
            if sum(1 for p in ring if base[cell_of(res, *p)[1], cell_of(res, *p)[0]]) < 16:
                continue
            speed = float(r.uniform(2.0, 3.2))
            slimes.append({"cx": round(cx, 2), "cz": round(cz, 2), "r": round(rad, 2), "w": round(speed / rad * (1 if float(r.random()) < 0.5 else -1), 3),
                           "phase": round(float(r.uniform(0, 2 * math.pi)), 3), "m": m})
            break
    # --- obstáculos: bosques por manchas, fuera del camino, de las babosas y de la salida/baliza
    corridor = [(x, z, 2.0) for x, z in mline[::3]] + [(sx, sz, 7.0), (gx, gz, 5.0)] + [(e["cx"], e["cz"], e["r"] + 1.4) for e in slimes]
    forest = value_noise(r, res, 3, 4)
    taken: list[tuple[float, float, float]] = []
    ok_ground = reach & (slope < 0.40) & (h > 0.7)
    trees = _scatter(r, ok_ground & (forest > -0.1), res, spec["trees"], 2.6, taken, (0.9, 1.5), corridor)
    rocks = _scatter(r, reach & (slope < 0.5) & (h > 0.6), res, spec["rocks"], 2.0, taken, (0.7, 1.6), corridor)
    for t_ in trees:
        t_["h"] = round(float(r.uniform(3.2, 5.2)), 2)
        t_["kind"] = "pine" if float(r.random()) < 0.4 else "round"
        t_["y"] = round(height_at(h, t_["x"], t_["z"]), 2)
        t_["trunk"] = 0.38
    for o in rocks:
        o["y"] = round(height_at(h, o["x"], o["z"]), 2)
        o["sq"] = round(float(r.uniform(0.6, 0.95)), 2)
    obst = [(t_["x"], t_["z"], t_["trunk"] + 0.35) for t_ in trees] + [(o["x"], o["z"], o["r"] * 0.9 + 0.25) for o in rocks]
    block = np.zeros_like(walk)
    for ox, oz, orad in obst:
        block |= (X - ox) ** 2 + (Z - oz) ** 2 < (orad + CLEAR) ** 2
    free = walk & ~block
    reach2 = component(free, s_cell)
    if not reach2[g_cell[1], g_cell[0]] or any(not free[cell_of(res, *p)[1], cell_of(res, *p)[0]] for p in mline[::2]):
        return _fail('if not reach2[g_cell[1] g_cell[0]] or any(not free[cell_of(r')
    danger = np.zeros_like(walk)
    for e in slimes:
        danger |= (X - e["cx"]) ** 2 + (Z - e["cz"]) ** 2 < (e["r"] + 1.6) ** 2
    ok_nd = reach2 & ~danger

    def near_main(x, z):
        d = np.hypot(ML[:, 0] - x, ML[:, 1] - z)
        m = int(np.argmin(d))
        return m, float(d[m])

    # --- colecciones: motas en el camino principal (cada ~3 m) y en anillos junto a él; cristales lejos (hay que saltar); corazones a mitad de camino
    motes: list[tuple[float, float]] = []
    for m in range(4, len(mline) - 3, 3):
        x, z = mline[m]
        if math.hypot(x - sx, z - sz) > 3.0 and math.hypot(x - gx, z - gz) > 3.0:
            motes.append((x, z))
    groups: list[dict] = []
    budget = int(spec["motes"])
    cand_i = np.argwhere(ok_nd)
    tries = 0
    while len(motes) + sum(len(g["pts"]) for g in groups) < budget and tries < 600 and len(cand_i):
        tries += 1
        j, i = cand_i[int(r.integers(0, len(cand_i)))]
        cx, cz = pos_of(res, int(i), int(j))
        m, dist = near_main(cx, cz)
        if not (5.0 < dist < 22.0) or any(math.hypot(cx - g["c"][0], cz - g["c"][1]) < 9.0 for g in groups) or math.hypot(cx - gx, cz - gz) < 10.0 or m > len(mline) - 14:
            continue
        n_ring = int(r.integers(6, 10))
        rr = float(r.uniform(2.0, 2.8))
        pts = []
        for a in np.linspace(0, 2 * math.pi, n_ring, endpoint=False):
            x, z = cx + rr * math.cos(a), cz + rr * math.sin(a)
            ii, jj = cell_of(res, x, z)
            if ok_nd[jj, ii]:
                pts.append((round(x, 2), round(z, 2)))
        if len(pts) >= n_ring - 1:
            groups.append({"c": (cx, cz), "pts": pts, "m": m})
    gems_p: list[tuple[float, float, int]] = []
    thr = float(np.percentile(h[reach2], 40))
    far_c = [(int(i), int(j)) for j, i in cand_i if h[j, i] > thr and slope[j, i] < 0.3 and _flat(h, *pos_of(res, int(i), int(j)), 1.5) < 0.4]
    for _t in range(1600):
        if len(gems_p) >= spec["gems"] or not far_c:
            break
        stage = _t // 400                                                     # si no alcanzan los lugares, se relajan las distancias de a poco
        x, z = pos_of(res, *far_c[int(r.integers(0, len(far_c)))])
        m, dist = near_main(x, z)
        if not (9.0 - 1.5 * stage < dist < 30.0 + 5.0 * stage) or math.hypot(x - sx, z - sz) < 14.0 - 2.0 * stage or m > len(mline) - 14 \
                or any(math.hypot(x - a_, z - b_) < 16.0 - 2.5 * stage for a_, b_, _ in gems_p):
            continue
        gems_p.append((round(x, 2), round(z, 2), m))
    if len(gems_p) < min(2, int(spec["gems"])) or len(motes) + sum(len(g["pts"]) for g in groups) < 0.8 * budget:
        return _fail('if len(gems_p) < min(2 int(spec[gems])) or len(motes)  sum(l')
    hearts_p = []
    for q in range(int(spec["hearts"])):
        m = int(len(mline) * (0.42 + 0.2 * q))
        x, z = mline[m]
        hearts_p.append((round(x + 1.0, 2), round(z + 1.0, 2), m))
    # --- la ruta del robot: sigue el camino principal; donde cuelga un grupo hace el rodeo y vuelve
    hang: dict[int, list] = {}
    for g in groups:
        hang.setdefault(g["m"], []).append(("ring", g))
    for x, z, m in gems_p:
        hang.setdefault(m, []).append(("gem", (x, z)))
    for x, z, m in hearts_p:
        hang.setdefault(m, []).append(("heart", (x, z)))

    bz = ((X - gx) ** 2 + (Z - gz) ** 2) >= 3.8 ** 2                     # los rodeos no pasan junto a la baliza (tocarla con el 60 % de los orbes termina el nivel)
    ok_b, reach_b = ok_nd & bz, reach2 & bz

    def go(a_xz, b_xz):
        ca, cb = cell_of(res, *a_xz), cell_of(res, *b_xz)
        near_ab = (((X - a_xz[0]) ** 2 + (Z - a_xz[1]) ** 2) < 36.0) | (((X - b_xz[0]) ** 2 + (Z - b_xz[1]) ** 2) < 36.0)
        seg = astar(ok_b | (reach2 & near_ab), h, ca, cb) or astar(reach_b | (reach2 & near_ab), h, ca, cb) or astar(reach2, h, ca, cb)
        if seg is None:
            return _fail('if seg is None')
        return simplify(free, res, [a_xz] + [pos_of(res, i, j) for i, j in seg[1:-1]] + [b_xz])

    cum = [0.0]
    for a_, b_ in zip(mverts, mverts[1:]):
        cum.append(cum[-1] + math.hypot(b_[0] - a_[0], b_[1] - a_[1]))

    def at(d):
        d = min(max(d, 0.0), cum[-1])
        q = next((q for q in range(len(cum) - 1) if cum[q + 1] >= d), len(cum) - 2)
        t_ = (d - cum[q]) / ((cum[q + 1] - cum[q]) or 1.0)
        return (mverts[q][0] + (mverts[q + 1][0] - mverts[q][0]) * t_, mverts[q][1] + (mverts[q + 1][1] - mverts[q][1]) * t_)

    def along(d0, d1):
        return [at(d0)] + [mverts[q] for q in range(len(cum)) if d0 + 1e-6 < cum[q] < d1 - 1e-6] + [at(d1)]

    rd = lambda p: [round(p[0], 2), round(p[1], 2)]
    route = [rd(mverts[0])]
    d_cur = 0.0
    for m in sorted(hang):
        d_to = min(float(m), cum[-1])
        route += [rd(p) for p in along(d_cur, d_to)[1:]]
        d_cur = d_to
        tgt = at(d_to)
        cur = tgt
        for kind, obj in hang[m]:
            pts = obj["pts"] if kind == "ring" else [obj]
            for p in pts:
                sg = go(cur, p)
                if sg is None:
                    return _fail('if sg is None')
                route += [rd(q) for q in sg[1:]]
                cur = p
            if kind == "gem":
                route[-1].append(1)                                           # 1 = saltar al llegar (el cristal flota alto)
        sg = go(cur, tgt)
        if sg is None:
            return _fail('if sg is None')
        route += [rd(q) for q in sg[1:]]
    route += [rd(p) for p in along(d_cur, cum[-1])[1:]]
    def route_index(px, pz, start):
        """Índice del vértice de la ruta que viene justo después de pasar por (px, pz): el robot vuelve ahí si reaparece en ese punto de control."""
        for q in range(start, len(route) - 1):
            a, b = route[q], route[q + 1]
            dx, dz = b[0] - a[0], b[1] - a[1]
            l2 = dx * dx + dz * dz
            tt = 0.0 if l2 == 0 else max(0.0, min(1.0, ((px - a[0]) * dx + (pz - a[1]) * dz) / l2))
            if math.hypot(a[0] + tt * dx - px, a[1] + tt * dz - pz) < 0.1:
                return q + 1
        return None

    cp_ri, start_q = [], 0
    for c in cps:
        q = route_index(c["x"], c["z"], start_q)
        if q is None:
            return _fail('el punto de control no está en la ruta')
        cp_ri.append(q)
        start_q = max(0, q - 1)                                               # el siguiente puede caer en el mismo tramo
    all_motes = [[round(x, 2), round(z, 2)] for x, z in motes] + [list(p) for g in groups for p in g["pts"]]
    rl = length([(p[0], p[1]) for p in route])
    lvl = {
        "index": index + 1, "seed": seed, "name": (names[index] if names and index < len(names) else f"Isla {index + 1}"), "tint": spec["tint"],
        "res": res, "cell": CELL, "water_y": WATER_Y, "heights": [round(float(v), 2) for v in h.ravel()],
        "spawn": [round(sx, 2), round(sz, 2)], "spawn_yaw": round(math.atan2(gx - sx, gz - sz), 3), "goal": {"x": round(gx, 2), "z": round(gz, 2), "need": GOAL_NEED},
        "motes": all_motes, "gems": [[x, z] for x, z, _ in gems_p], "hearts": [[x, z] for x, z, _ in hearts_p], "checkpoints": [{"x": c["x"], "z": c["z"], "ri": q} for c, q in zip(cps, cp_ri)],
        "enemies": [{k: v for k, v in e.items() if k != "m"} | {"kind": "slime"} for e in slimes],
        "trees": trees, "rocks": rocks, "tufts": _tufts(r, h, free, res, 90),
        "route": route, "time_limit": int(math.ceil(rl / SPEED * 2.1 + 45)),
    }
    lvl["stats"] = {"motes": len(all_motes), "gems": len(gems_p), "hearts": len(hearts_p), "slimes": len(slimes), "trees": len(trees), "rocks": len(rocks),
                    "checkpoints": len(cps), "route_m": round(rl, 1), "extent": round(2 * half, 1)}
    return lvl


def _tufts(r, h, free, res, n) -> list[dict]:
    idx = np.argwhere(free & (h > 0.5))
    out = []
    if not len(idx):
        return out
    for _ in range(n):
        j, i = idx[int(r.integers(0, len(idx)))]
        x, z = pos_of(res, int(i), int(j))
        x += float(r.uniform(-0.9, 0.9))
        z += float(r.uniform(-0.9, 0.9))
        out.append({"x": round(x, 2), "z": round(z, 2), "y": round(height_at(h, x, z), 2), "kind": "flower" if float(r.random()) < 0.3 else "bush"})
    return out


# ------------------------------------------------------------------------------------------------ comprobaciones geométricas
def heights_of(lvl: dict) -> np.ndarray:
    return np.asarray(lvl["heights"], float).reshape(lvl["res"], lvl["res"])


def check(lvl: dict) -> list[str]:
    """Pruebas de geometría del nivel (devuelve la lista de fallas; vacía = todo bien): colecciones sobre tierra firme, ruta libre de obstáculos y cubriendo todo,
    babosas sobre tierra, baliza al final de la ruta."""
    errs: list[str] = []
    h = heights_of(lvl)
    res = lvl["res"]
    half = half_extent(res)
    obst = [(t["x"], t["z"], t["trunk"]) for t in lvl["trees"]] + [(o["x"], o["z"], o["r"] * 0.9) for o in lvl["rocks"]]

    def dry(x, z, m=0.3):
        return abs(x) < half and abs(z) < half and height_at(h, x, z) > WATER_Y + m

    for kind in ("motes", "gems", "hearts"):
        for k, p in enumerate(lvl[kind]):
            if not dry(p[0], p[1]):
                errs.append(f"{kind}[{k}] en el agua o fuera de la isla")
            if any(math.hypot(p[0] - ox, p[1] - oz) < orad + 0.2 for ox, oz, orad in obst):
                errs.append(f"{kind}[{k}] dentro de un obstáculo")
    route = lvl["route"]
    for a, b in zip(route, route[1:]):
        n = max(1, int(math.hypot(b[0] - a[0], b[1] - a[1]) / 0.5))
        for k in range(n + 1):
            x, z = a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n
            if not dry(x, z):
                errs.append(f"la ruta pisa el agua cerca de ({x:.1f}, {z:.1f})")
                break
            if any(math.hypot(x - ox, z - oz) < orad + 0.3 for ox, oz, orad in obst):
                errs.append(f"la ruta choca con un obstáculo cerca de ({x:.1f}, {z:.1f})")
                break
    if errs:
        return errs[:12]
    dense = polyline([(p[0], p[1]) for p in route], 0.5)
    arr = np.asarray(dense)
    for kind, rad in (("motes", MOTE_R), ("gems", GEM_R), ("hearts", HEART_R)):
        for k, p in enumerate(lvl[kind]):
            if float(np.min(np.hypot(arr[:, 0] - p[0], arr[:, 1] - p[1]))) > rad * 0.8:
                errs.append(f"{kind}[{k}] queda a más de {rad * 0.8:.1f} m de la ruta")
    g = lvl["goal"]
    if math.hypot(route[-1][0] - g["x"], route[-1][1] - g["z"]) > 0.6:
        errs.append("la ruta no termina en la baliza")
    total = length([(p[0], p[1]) for p in route])
    first = next((k for k, p in enumerate(dense) if math.hypot(p[0] - g["x"], p[1] - g["z"]) < 2.4), None)
    if first is not None and first * 0.5 < total - 9.0:                      # tocar la baliza con suficientes orbes termina el nivel: la ruta solo puede llegar a ella al final
        errs.append("la ruta pasa junto a la baliza antes del final")
    for k, p in enumerate(lvl["gems"]):                                      # un cristal sobre una cuesta lo alcanzaría alguien parado cerca, sin saltar
        if _flat(h, p[0], p[1], 1.5) > 0.45:
            errs.append(f"gems[{k}]: el suelo varía demasiado a su alrededor")
    for k, c in enumerate(lvl["checkpoints"]):
        q = int(c["ri"])
        a, b = route[q - 1], route[min(q, len(route) - 1)]
        dx, dz = b[0] - a[0], b[1] - a[1]
        l2 = dx * dx + dz * dz
        tt = 0.0 if l2 == 0 else max(0.0, min(1.0, ((c["x"] - a[0]) * dx + (c["z"] - a[1]) * dz) / l2))
        if math.hypot(a[0] + tt * dx - c["x"], a[1] + tt * dz - c["z"]) > 0.2 or (k and q < int(lvl["checkpoints"][k - 1]["ri"])):
            errs.append(f"checkpoints[{k}]: el índice de la ruta no corresponde")
    for e in lvl["enemies"]:
        for a in np.linspace(0, 2 * math.pi, 12, endpoint=False):
            if not dry(e["cx"] + e["r"] * math.cos(a), e["cz"] + e["r"] * math.sin(a), 0.1):
                errs.append("una babosa patrulla sobre el agua")
                break
    if lvl["time_limit"] < lvl["stats"]["route_m"] / SPEED * 1.5:
        errs.append("el tiempo del nivel no alcanza para la ruta")
    return errs[:12]
