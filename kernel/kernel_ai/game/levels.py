"""Niveles del plataformas 2D («platformer2d»): generación determinista por semilla + un simulador de la física del jugador que COMPRUEBA que cada nivel se puede terminar.

La generación se apoya en las mismas cifras de física que usa el juego (`PHYS`, que viajan en `data/game.json`): saltos, brechas y escalones se calculan a partir
de ellas con margen, no a ojo. El simulador (`simulate`) es un jugador-robot con una política reactiva simple (correr a la derecha, saltar en las marcas del
nivel, saltar ante un enemigo o unas púas) sobre una física de cajas igual a la del juego. El mismo robot, con la física REAL de Godot, corre dentro del juego
(`--selftest`): ahí se confirma lo que el simulador solo estima. Ninguno de los dos prueba que el nivel sea DIVERTIDO: eso lo juzga una persona jugando."""
from __future__ import annotations

import math

from ..core.rng import rng

T = 64                                    # casilla (px)
PHYS = {"gravity": 2100.0, "run_speed": 330.0, "accel": 2600.0, "air_accel": 1800.0, "friction": 2800.0, "jump_v": 780.0, "jump_cut": 0.5, "max_fall": 1150.0,
        "coyote": 0.10, "buffer": 0.12, "stomp_v": 560.0, "hurt_s": 1.2, "w": 34.0, "h": 92.0, "knock_v": 260.0, "knock_up": 380.0}
WALKER = {"w": 46.0, "h": 40.0, "speed": (60.0, 95.0)}
FLYER = {"w": 48.0, "h": 36.0, "speed": (70.0, 110.0), "bob": 22.0, "period": 2.4, "height": 156.0}   # pasa por encima de la cabeza: se camina por debajo; saltar contra él duele
SPIKE_H = 34.0
BOTTOM = 14 * T                           # el suelo se dibuja hasta acá (más allá de lo que se ve)
MOTE_R = 22.0
KILL_BELOW = 5.0 * T                      # cuánto por debajo del suelo más bajo se considera caída


def jump_apex() -> float:
    return PHYS["jump_v"] ** 2 / (2 * PHYS["gravity"])


def flight_reach(dy_up: float) -> float:
    """Alcance horizontal (px, del centro) de un salto completo a velocidad de carrera hasta una plataforma `dy_up` px más alta (negativo = más baja)."""
    v, g, jv = PHYS["run_speed"], PHYS["gravity"], PHYS["jump_v"]
    disc = jv * jv - 2 * g * dy_up
    if disc < 0:
        return 0.0
    return v * (jv + math.sqrt(disc)) / g + PHYS["w"] / 2


def can_hop(dx_edge: float, dy_up: float, margin: float = 0.78) -> bool:
    """¿Se cruza un hueco de `dx_edge` px (borde a borde) hacia una plataforma `dy_up` px más alta, con margen de seguridad?"""
    return dy_up <= jump_apex() * 0.78 and dx_edge <= margin * flight_reach(dy_up)


def flight(hold: float, dy_up: float = 0.0, dt: float = 1 / 60) -> list[tuple[float, float, float]]:
    """Trayectoria de un salto con el botón sostenido `hold` s, hasta aterrizar sobre una superficie `dy_up` px más alta (negativo: más baja).
    -> [(t, dx, alto_sobre_el_despegue)] con la misma integración (Euler semi-implícito a 60 Hz) que el simulador y que Godot."""
    P = PHYS
    y, vy, t = 0.0, -P["jump_v"], 0.0                     # y hacia abajo; el despegue es y = 0
    out = [(0.0, 0.0, 0.0)]
    cut = False
    for _ in range(400):
        if not cut and t >= hold and vy < 0:
            vy *= P["jump_cut"]
            cut = True
        vy = min(P["max_fall"], vy + P["gravity"] * dt)
        y += vy * dt
        t += dt
        out.append((t, P["run_speed"] * t, -y))
        if vy > 0 and -y <= dy_up:
            break
    return out


def hop_distance(hold: float, dy_up: float = 0.0) -> float:
    return flight(hold, dy_up)[-1][1]


def hold_for(distance: float, dy_up: float = 0.0, lo: float = 0.10, hi: float = 0.42) -> tuple[float, float]:
    """Cuánto sostener el salto para aterrizar a `distance` px del despegue. -> (hold, distancia lograda); si no alcanza, el extremo más cercano."""
    if distance >= hop_distance(hi, dy_up):
        return hi, hop_distance(hi, dy_up)
    if distance <= hop_distance(lo, dy_up):
        return lo, hop_distance(lo, dy_up)
    a, b = lo, hi
    for _ in range(30):
        m = (a + b) / 2
        if hop_distance(m, dy_up) < distance:
            a = m
        else:
            b = m
    return round(b, 3), hop_distance(b, dy_up)


def pingpong(v: float, length: float) -> float:
    """Igual que `pingpong` de GDScript: va y vuelve entre 0 y `length`."""
    if length <= 0:
        return 0.0
    m = v % (2 * length)
    return m if m <= length else 2 * length - m


# ------------------------------------------------------------------------------------------------ generación
DIFFICULTY = [   # por nivel: longitud tope (casillas), brecha máxima (casillas), vueltas de la receta, y por vuelta: enemigos, púas, cadenas de plataformas
    dict(tiles=230, max_gap=2.2, rounds=2, walkers=3, flyers=0, spikes=1, chains=1, tint="meadow", step=1.0),
    dict(tiles=300, max_gap=2.6, rounds=2, walkers=4, flyers=1, spikes=2, chains=2, tint="caves", step=1.25),
    dict(tiles=380, max_gap=2.8, rounds=2, walkers=5, flyers=2, spikes=3, chains=3, tint="peaks", step=1.5),
    dict(tiles=470, max_gap=3.0, rounds=2, walkers=6, flyers=3, spikes=4, chains=4, tint="isles", step=1.5),
]


class _Builder:
    def __init__(self, seed: int, index: int, spec: dict):
        self.r = rng(seed, "level", index)
        self.spec = spec
        self.x = 0.0
        self.y = 11 * T
        self.runs: list[dict] = []          # tramos de suelo macizo {x0, x1, y}
        self.platforms: list[dict] = []
        self.motes: list[list[float]] = []
        self.gems: list[list[float]] = []
        self.hearts: list[list[float]] = []
        self.spikes: list[dict] = []
        self.enemies: list[dict] = []
        self.checkpoints: list[dict] = []
        self.decor: list[dict] = []
        self.marks: list[dict] = []
        self.ymin, self.ymax = self.y, self.y

    # --- piezas
    def _run(self, n: float):
        self.runs.append({"x0": self.x, "x1": self.x + n * T, "y": self.y})
        self.ymin, self.ymax = min(self.ymin, self.y), max(self.ymax, self.y)
        self.x += n * T

    def _mote_line(self, x0: float, x1: float, y: float, every: float = T * 0.9):
        x = x0
        while x <= x1:
            self.motes.append([round(x, 1), round(y - 52, 1)])
            x += every

    def _arc(self, x_edge: float, y_ground: float, hold: float = 0.42, dy_land: float = 0.0, t_end: float | None = None, every: float = 0.115):
        """Motas siguiendo la trayectoria real del salto que despega en `x_edge` (apoyo `y_ground`) con el botón sostenido `hold` s."""
        fl = flight(hold, dy_land)
        t_last = fl[-1][0] - 0.1 if t_end is None else min(t_end, fl[-1][0] - 0.1)
        t = 0.12
        while t < t_last:
            k = min(len(fl) - 1, int(round(t * 60)))
            self.motes.append([round(x_edge + fl[k][1], 1), round(y_ground - fl[k][2] - 52, 1)])
            t += every

    def jump_at(self, x: float, hold: float = 0.42):
        self.marks.append({"x": round(x, 1), "hold": hold})

    # --- segmentos
    def flat(self, n: int, motes: bool = True):
        x0 = self.x
        self._run(n)
        if motes:
            self._mote_line(x0 + T * 0.6, self.x - T * 0.6, self.y)

    def gap(self, n: float):
        """Foso de `n` casillas con motas en arco; el robot despega al borde y sostiene lo justo para aterrizar ~80 px adentro del suelo siguiente."""
        x_edge = self.x
        y = self.y
        hold, _ = hold_for(n * T + 80.0)
        self.jump_at(x_edge - 4, hold)
        self.x += n * T
        self._arc(x_edge - 4, y, hold)

    def step_up(self, h: float):
        """Escalón hacia arriba de `h` casillas (≤ 1,5): se salta antes de la pared."""
        self.jump_at(self.x - 46, 0.42)
        y_old = self.y
        self.y -= h * T
        self._arc(self.x - 46, y_old, 0.42, dy_land=h * T, t_end=0.5)

    def step_down(self, h: float):
        self.y += h * T

    def spikes_on(self, n_tiles: int):
        """Púas sobre el suelo actual (hay que saltarlas): despegue 56 px antes."""
        x0 = self.x
        self._run(n_tiles + 4)
        sx = x0 + 2 * T
        self.spikes.append({"x": sx, "y": self.y, "w": n_tiles * T})
        self.jump_at(sx - 56, 0.42)
        self._arc(sx - 56, self.y, 0.42, t_end=0.62)
        self._mote_line(x0 + T * 0.4, sx - 80, self.y)

    def walker(self, n: int):
        x0 = self.x
        self._run(n)
        lo, hi = x0 + 1.5 * T, self.x - 1.5 * T
        sp = float(self.r.uniform(*WALKER["speed"]))
        self.enemies.append({"kind": "walker", "x0": lo, "x1": hi, "y": self.y, "speed": round(sp, 1), "phase": round(float(self.r.uniform(0, hi - lo)), 1)})
        self._mote_line(x0 + T * 0.5, lo - T * 0.2, self.y)
        self._mote_line(hi + T * 0.2, self.x - T * 0.5, self.y)

    def flyer(self, n: int):
        x0 = self.x
        self._run(n)
        lo, hi = x0 + 1.5 * T, self.x - 1.5 * T
        sp = float(self.r.uniform(*FLYER["speed"]))
        self.enemies.append({"kind": "flyer", "x0": lo, "x1": hi, "y": self.y - FLYER["height"], "speed": round(sp, 1), "phase": round(float(self.r.uniform(0, hi - lo)), 1),
                             "bob": FLYER["bob"], "period": FLYER["period"]})
        self._mote_line(x0 + T * 0.5, self.x - T * 0.5, self.y)

    def chain(self, n: int, max_gap: float):
        """Foso largo con `n` plataformas flotantes: cada una se centra en el punto donde cae el salto (sostenido lo justo) desde el borde anterior."""
        y0 = self.y
        cur_x, cur_y = self.x, y0                 # borde de donde se despega y su altura
        for i in range(n):
            w = float(self.r.choice([2, 2, 3])) * T
            gap_px = float(self.r.uniform(1.5, max(1.6, min(max_gap, 2.5)))) * T
            dy_up = float(self.r.choice([-1.0, 0.0, 0.0, 1.0])) * T * 0.75
            if not (y0 - 2 * T <= cur_y - dy_up <= y0 + 2 * T):
                dy_up = 0.0
            hold, got = hold_for(gap_px + w / 2, dy_up)
            if abs(got - (gap_px + w / 2)) > 12:                       # el salto no llega o se pasa: acomodar la brecha al salto posible
                gap_px = got - w / 2
            px0 = cur_x + gap_px
            py = cur_y - dy_up
            self.jump_at(cur_x - 4, hold)
            self._arc(cur_x - 4, cur_y, hold, dy_land=dy_up)
            self.platforms.append({"x": round(px0, 1), "y": round(py, 1), "w": w})
            self._mote_line(px0 + T * 0.5, px0 + w - T * 0.5, py)
            if i == n - 1 or i == n // 2:
                self.gems.append([round(px0 + w / 2, 1), round(py - 84, 1)])
            cur_x, cur_y = px0 + w, py
        # suelo de aterrizaje a la altura de y0 (la plataforma puede estar a otra altura)
        dy_up = cur_y - y0
        gap_px = 1.7 * T
        hold, got = hold_for(gap_px + 80.0, dy_up)
        if abs(got - (gap_px + 80.0)) > 12:
            gap_px = got - 80.0
        self.jump_at(cur_x - 4, hold)
        self._arc(cur_x - 4, cur_y, hold, dy_land=dy_up)
        self.x = cur_x + gap_px
        self.y = y0

    # --- cierre
    def decorate(self):
        kinds = ("tree", "bush", "rock", "flower", "bush", "tree", "flower")
        for run in self.runs:
            x = run["x0"] + 1.2 * T
            while x < run["x1"] - T:
                if all(not (s["x"] - T < x < s["x"] + s["w"] + T) for s in self.spikes if abs(s["y"] - run["y"]) < 1):
                    self.decor.append({"kind": str(self.r.choice(kinds)), "x": round(x, 1), "y": run["y"], "back": bool(self.r.random() < 0.6)})
                x += float(self.r.uniform(2.2, 5.5)) * T


def _clamp_runs(runs):
    return runs


def build_level(seed: int, index: int, lang: str = "es", names: list[str] | None = None, tuning: dict | None = None) -> dict:
    """Nivel `index` (0-based) del juego de semilla `seed`. Todo en píxeles; y crece hacia abajo (como en Godot)."""
    spec = dict(DIFFICULTY[min(index, len(DIFFICULTY) - 1)])
    spec.update({k: v for k, v in (tuning or {}).items() if k in spec})
    b = _Builder(seed, index, spec)
    r = b.r
    # --- recetas: una secuencia de segmentos que sube de dificultad
    b.flat(9)                                                                    # arranque tranquilo
    one = ["gap"] * 3 + ["step"] * 2 + ["walker"] * spec["walkers"] + ["flyer"] * spec["flyers"] + ["spikes"] * spec["spikes"] + ["chain"] * spec["chains"]
    pool = []
    for _ in range(max(1, int(spec["rounds"]))):                               # cada vuelta mezcla de nuevo: no se repite el mismo orden
        pool += [str(p) for p in r.permutation(one)]
    total = spec["tiles"] * T
    last_cp = 0.0
    for kind in pool:
        if b.x >= total - 14 * T:
            break
        if kind == "gap":
            b.flat(int(r.integers(3, 6)))
            b.gap(float(r.uniform(1.6, spec["max_gap"])))
        elif kind == "step":
            b.flat(int(r.integers(3, 5)))
            dh = float(r.choice([1.0, 1.0, spec["step"]]))
            up = b.y - dh * T > 6 * T and (r.random() < 0.55 or b.y > 12 * T)
            if up:
                b.step_up(dh)
            else:
                b.step_down(dh) if b.y + dh * T < 13 * T else b.step_up(dh)
        elif kind == "walker":
            b.flat(int(r.integers(2, 4)))
            b.walker(int(r.integers(8, 12)))
        elif kind == "flyer":
            b.flat(int(r.integers(2, 4)))
            b.flyer(int(r.integers(9, 13)))
        elif kind == "spikes":
            b.flat(int(r.integers(2, 4)))
            b.spikes_on(int(r.integers(1, 3)))
        elif kind == "chain":
            b.flat(int(r.integers(3, 5)))
            b.chain(int(r.integers(2, 4)), spec["max_gap"])
        if b.x - last_cp > 26 * T:                                              # punto de control a mitad de tramo llano
            b.flat(5)
            b.checkpoints.append({"x": round(b.x - 2.5 * T, 1), "y": b.y})
            last_cp = b.x
    b.flat(4)
    if index >= 1:
        b.hearts.append([round(b.x - 3 * T, 1), round(b.y - 70, 1)])
    b.flat(8)
    goal = {"x": round(b.x - 3 * T, 1), "y": b.y}
    b.flat(3, motes=False)
    b.decorate()
    # --- suelo en rectángulos (cada tramo hasta BOTTOM)
    runs = sorted(b.runs, key=lambda q: q["x0"])
    ground = []
    for q in runs:                                                              # fusionar tramos contiguos a la misma altura
        if ground and abs(ground[-1]["x"] + ground[-1]["w"] - q["x0"]) < 0.5 and abs(ground[-1]["y"] - q["y"]) < 0.5:
            ground[-1]["w"] += q["x1"] - q["x0"]
        else:
            ground.append({"x": q["x0"], "y": q["y"], "w": q["x1"] - q["x0"]})
    for gd in ground:
        gd["h"] = BOTTOM - gd["y"] if gd["y"] < BOTTOM else T
        gd["x"], gd["y"], gd["w"] = round(gd["x"], 1), round(gd["y"], 1), round(gd["w"], 1)
    width = runs[-1]["x1"]
    first = runs[0]
    lvl = {
        "index": index + 1, "seed": seed, "name": (names[index] if names and index < len(names) else f"Nivel {index + 1}"), "tint": spec["tint"],
        "width": round(width, 1), "height": float(BOTTOM), "spawn": [round(first["x0"] + 2 * T, 1), first["y"]],
        "kill_y": round(b.ymax + KILL_BELOW, 1), "ground": ground, "platforms": b.platforms, "spikes": b.spikes,
        "motes": [m for m in b.motes if m[0] < width], "gems": b.gems, "hearts": b.hearts, "enemies": b.enemies, "checkpoints": b.checkpoints,
        "goal": goal, "decor": b.decor, "marks": sorted(b.marks, key=lambda m: m["x"]),
        "time_limit": int(round((width / PHYS["run_speed"]) * 1.7 + 25)),
    }
    lvl["stats"] = {"motes": len(lvl["motes"]), "gems": len(lvl["gems"]), "hearts": len(lvl["hearts"]), "walkers": sum(1 for e in lvl["enemies"] if e["kind"] == "walker"),
                    "flyers": sum(1 for e in lvl["enemies"] if e["kind"] == "flyer"), "spikes": len(lvl["spikes"]), "platforms": len(lvl["platforms"]),
                    "checkpoints": len(lvl["checkpoints"]), "tiles": int(width // T)}
    return lvl


# ------------------------------------------------------------------------------------------------ enemigos por tiempo (igual que en el juego)
def enemy_pos(e: dict, t: float) -> tuple[float, float]:
    """Posición del CENTRO-BASE del enemigo en el instante `t` (s): ping-pong en x; los voladores además oscilan en y."""
    x = e["x0"] + pingpong(e["phase"] + e["speed"] * t, e["x1"] - e["x0"])
    y = e["y"]
    if e["kind"] == "flyer":
        y += e.get("bob", FLYER["bob"]) * math.sin(2 * math.pi * t / e.get("period", FLYER["period"]))
    return x, y


def enemy_box(e: dict, t: float) -> tuple[float, float, float, float]:
    """(izq, arriba, der, abajo). El caminante apoya sobre `y`; el volador está centrado en `y`."""
    x, y = enemy_pos(e, t)
    if e["kind"] == "walker":
        return x - WALKER["w"] / 2, y - WALKER["h"], x + WALKER["w"] / 2, y
    return x - FLYER["w"] / 2, y - FLYER["h"] / 2, x + FLYER["w"] / 2, y + FLYER["h"] / 2


# ------------------------------------------------------------------------------------------------ simulador del jugador-robot
def simulate(lvl: dict, *, max_seconds: float | None = None, policy: str = "bot", dt: float = 1 / 60, trace: list | None = None) -> dict:
    """Corre el robot por el nivel con una física de cajas igual a la del juego. `policy`: «bot» (juega), «idle» (no toca nada), «no_jump» (solo corre a la derecha).
    -> {finished, dead, hits, motes, gems, seconds, stomps, x_max}."""
    P = PHYS
    solids = [(g["x"], g["y"], g["x"] + g["w"], g["y"] + g["h"], False) for g in lvl["ground"]]
    solids += [(p["x"], p["y"], p["x"] + p["w"], p["y"] + 28.0, True) for p in lvl["platforms"]]
    spikes = [(s["x"], s["y"] - SPIKE_H, s["x"] + s["w"], s["y"]) for s in lvl["spikes"]]
    motes = [(m[0], m[1]) for m in lvl["motes"]]
    gems = [(m[0], m[1]) for m in lvl["gems"]]
    got_m, got_g = set(), set()
    alive = [True] * len(lvl["enemies"])
    x, y = lvl["spawn"][0], lvl["spawn"][1]
    vx = vy = 0.0
    on_floor = False
    coyote = 0.0
    hold_until = -1.0
    marks = list(lvl["marks"])
    mi = 0
    t = 0.0
    hits = stomps = 0
    by = {"walker": 0, "flyer": 0, "spikes": 0, "fall": 0}
    invuln = 0.0
    x_max = x
    cp = (x, y)
    deaths = 0
    limit = max_seconds or lvl["time_limit"] * 1.5
    half_w, h = P["w"] / 2, P["h"]
    goal_x = lvl["goal"]["x"]
    jumping = False
    while t < limit:
        # ---- política
        want_right = policy in ("bot", "no_jump")
        jump_press = False
        if policy == "bot":
            while mi < len(marks) and x >= marks[mi]["x"]:
                if on_floor or coyote > 0:
                    jump_press = True
                    hold_until = t + marks[mi]["hold"]
                mi += 1
            if on_floor and not jump_press:
                for i, e in enumerate(lvl["enemies"]):
                    if not alive[i] or e["kind"] != "walker":
                        continue
                    l, tp, r, bt = enemy_box(e, t)
                    d = l - (x + half_w)
                    if 0 < d < 150 and abs((bt + tp) / 2 - (y - h / 2)) < 120:
                        jump_press = True
                        hold_until = t + 0.45
                        break
        # ---- movimiento horizontal
        target = P["run_speed"] if want_right else 0.0
        acc = P["accel"] if on_floor else P["air_accel"]
        if vx < target:
            vx = min(target, vx + acc * dt)
        elif vx > target:
            vx = max(target, vx - (P["friction"] if on_floor else P["air_accel"]) * dt)
        if invuln > P["hurt_s"] - 0.25:
            vx = vx  # empujón: se mantiene lo que dejó el golpe
        # ---- salto
        if jump_press and (on_floor or coyote > 0):
            vy = -P["jump_v"]
            on_floor = False
            coyote = 0.0
            jumping = True
        if jumping and t >= hold_until and vy < 0:
            vy *= P["jump_cut"]
            jumping = False
        vy = min(P["max_fall"], vy + P["gravity"] * dt)
        # ---- mover y colisionar (x, luego y)
        nx = x + vx * dt
        for (l, tp, r, bt, one) in solids:
            if one:
                continue
            if nx + half_w > l and nx - half_w < r and y > tp + 0.01 and (y - h) < bt:
                if vx > 0 and x + half_w <= l + 0.5:
                    nx = l - half_w
                    vx = 0.0
                elif vx < 0 and x - half_w >= r - 0.5:
                    nx = r + half_w
                    vx = 0.0
        x = nx
        ny = y + vy * dt
        landed = False
        if vy >= 0:
            for (l, tp, r, bt, one) in solids:
                if x + half_w > l and x - half_w < r and y <= tp + 1.0 and ny >= tp:
                    ny = tp
                    vy = 0.0
                    landed = True
                    jumping = False
        else:
            for (l, tp, r, bt, one) in solids:
                if not one and x + half_w > l and x - half_w < r and (y - h) >= bt - 0.5 and (ny - h) < bt:
                    ny = bt + h
                    vy = 0.0
        y = ny
        on_floor = landed
        coyote = P["coyote"] if landed else max(0.0, coyote - dt)
        # ---- interacciones
        cx, cy = x, y - h / 2
        for i, (mx, my) in enumerate(motes):
            if i not in got_m and abs(mx - cx) < MOTE_R + half_w and abs(my - cy) < MOTE_R + h / 2:
                got_m.add(i)
        for i, (mx, my) in enumerate(gems):
            if i not in got_g and abs(mx - cx) < 30 + half_w and abs(my - cy) < 30 + h / 2:
                got_g.add(i)
        invuln = max(0.0, invuln - dt)
        pl, pt, pr, pb = x - half_w, y - h, x + half_w, y
        for i, e in enumerate(lvl["enemies"]):
            if not alive[i]:
                continue
            l, tp, r, bt = enemy_box(e, t)
            if pr > l and pl < r and pb > tp and pt < bt:
                if vy > 0 and (pb - vy * dt) <= tp + 14:
                    alive[i] = False
                    vy = -P["stomp_v"]
                    stomps += 1
                elif invuln <= 0:
                    hits += 1
                    by[e["kind"]] += 1
                    invuln = P["hurt_s"]
                    vy = -P["knock_up"]
                    vx = -P["knock_v"]
        if invuln <= 0:
            for (l, tp, r, bt) in spikes:
                if pr > l and pl < r and pb > tp and pt < bt:
                    hits += 1
                    by["spikes"] += 1
                    invuln = P["hurt_s"]
                    vy = -P["knock_up"]
                    vx = -P["knock_v"]
                    break
        if y > lvl["kill_y"]:
            deaths += 1
            hits += 1
            by["fall"] += 1
            x, y = cp
            vx = vy = 0.0
            mi = 0
            while mi < len(marks) and marks[mi]["x"] <= x:
                mi += 1
            invuln = P["hurt_s"]
            if deaths >= 3:
                return _result(lvl, False, True, hits, got_m, got_g, t, stomps, x_max, deaths, by)
        for c in lvl["checkpoints"]:
            if x > c["x"] and c["x"] > cp[0]:
                cp = (c["x"], c["y"])
        x_max = max(x_max, x)
        if trace is not None:
            trace.append((round(t, 3), round(x, 1), round(y, 1), round(vx, 1), round(vy, 1), on_floor, hits, deaths))
        if x >= goal_x:
            return _result(lvl, True, False, hits, got_m, got_g, t, stomps, x_max, deaths, by)
        t += dt
    return _result(lvl, False, False, hits, got_m, got_g, t, stomps, x_max, deaths, by)


def _result(lvl, finished, dead, hits, got_m, got_g, t, stomps, x_max, deaths, by=None):
    return {"finished": finished, "dead": dead, "hits": hits, "motes": len(got_m), "motes_total": len(lvl["motes"]), "gems": len(got_g), "gems_total": len(lvl["gems"]),
            "seconds": round(t, 2), "stomps": stomps, "x_max": round(x_max, 1), "deaths": deaths, "hits_by": by or {}}
