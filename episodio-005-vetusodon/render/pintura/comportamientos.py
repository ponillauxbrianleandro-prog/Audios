"""Actor: ejecuta un PLAN (lista de segmentos) sobre un animal, cuadro a cuadro (24 Hz internos), con ruta, marcha por pasos y comportamientos.

  actor = Actor(animal, plan, inicio=(x, z), rumbo=0.0, seed=1)
  actor.avanzar(t)          # simula hasta t (segundos desde el inicio del plano)
  actor.animal              # ya actualizado (pelo, tubos) para dibujar

Segmentos (dict): tipo + dur (s) y parámetros:
  quieto · caminar(ruta=[(x,z),…], vel) · correr(ruta, vel) · olfatear · mirar(ang) · comer · beber · cavar · bostezar · sentarse · alerta · sacudirse ·
  dormir · jugar · girar(rumbo)
"""
import numpy as np

from .fauna import Pose
from .locomocion import Cuerpo, Ruido, TAU, _ss


def _ang(a):
    return (a + np.pi) % (2 * np.pi) - np.pi


class Actor:
    DT = 1.0 / 24.0

    def __init__(self, animal, plan, inicio=(0.0, 0.0), rumbo=0.0, seed=1, viento=(0.8, 0.6, 0.07, 0.33, 1.0, 0.0)):
        self.animal = animal
        self.cuerpo = Cuerpo(animal, seed, inicio, rumbo)
        self.rng = np.random.default_rng(seed + 100)
        self.plan = plan
        self.viento = np.array(viento, float)
        t0 = 0.0
        self.t0 = []
        for s in plan:
            self.t0.append(t0)
            if s["tipo"] in ("caminar", "correr") and "dur" not in s:
                pts = np.array([inicio] + list(s["ruta"])) if False else np.array(s["ruta"])
                s["_len"] = None
            t0 += s.get("dur", 3.0)
        self.t_fin = t0
        self.t = 0.0
        self.pos = np.array([inicio[0], inicio[1]], float)
        self.rumbo = rumbo
        self.vel = 0.0
        self.dist_ruta = 0.0
        self.seg_i = -1
        self.eventos = []                  # (t, nombre, x, z) para sonido y partículas
        self.gaze = [0.0, 0.0]
        self.gaze_t = 0.0
        self.nz = Ruido(seed + 7, 3, 0.2)
        self.salto_t = None
        self._primero = True

    # ---------------------------------------------------------------- ruta
    def _ruta(self, s):
        if "_pts" not in s:
            pts = np.array([self.pos] + [np.array(p, float) for p in s["ruta"]])
            d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
            s["_pts"], s["_d"] = pts, d
            s["dur"] = s.get("dur") or max(1.0, d[-1] / s.get("vel", 0.32) + 1.0)
        return s["_pts"], s["_d"]

    def _punto(self, pts, d, x):
        x = float(np.clip(x, 0, d[-1]))
        k = int(min(np.searchsorted(d, x, side="right") - 1, len(pts) - 2))
        f = (x - d[k]) / max(d[k + 1] - d[k], 1e-9)
        p = pts[k] * (1 - f) + pts[k + 1] * f
        tg = pts[k + 1] - pts[k]
        # suaviza la tangente mirando un poco adelante
        x2 = min(x + 0.12, d[-1])
        k2 = int(min(np.searchsorted(d, x2, side="right") - 1, len(pts) - 2))
        f2 = (x2 - d[k2]) / max(d[k2 + 1] - d[k2], 1e-9)
        p2 = pts[k2] * (1 - f2) + pts[k2 + 1] * f2
        tg = p2 - p if np.linalg.norm(p2 - p) > 1e-4 else tg
        return p, np.arctan2(tg[1], tg[0])

    # ---------------------------------------------------------------- avance
    def avanzar(self, t_obj):
        if self._primero:                      # asienta pelo, pies y resortes antes del primer cuadro
            self._paso(0.0)
            for _ in range(6):
                self._paso(self.DT * 0.5)
        while self.t < t_obj - 1e-9:
            dt = min(self.DT, t_obj - self.t)
            self._paso(dt)
            self.t += dt

    def _segmento(self):
        i = 0
        for k, t0 in enumerate(self.t0):
            if self.t >= t0 - 1e-9:
                i = k
        return i

    def _mirada_ociosa(self, dt, amp=0.5):
        self.gaze_t -= dt
        if self.gaze_t <= 0:
            self.gaze = [amp * (self.rng.random() * 2 - 1), 0.12 * (self.rng.random() * 2 - 1) - 0.02]
            self.gaze_t = 1.2 + 3.0 * self.rng.random()

    def _paso(self, dt):
        t = self.t
        i = self._segmento()
        s = self.plan[min(i, len(self.plan) - 1)]
        if i != self.seg_i:
            self.seg_i = i
            self.dist_ruta = 0.0
            self.salto_t = None
            if s["tipo"] in ("caminar", "correr"):
                self._ruta(s)
            s.setdefault("_t0", t)
        tau = t - self.t0[i]
        durs = s.get("dur", 3.0)
        tipo = s["tipo"]
        obj = {}
        vel = 0.0
        mov = False
        yaw_extra = 0.0
        roll_extra = 0.0
        self._mirada_ociosa(dt)
        # ---- comportamientos → objetivos
        if tipo == "quieto":
            obj.update(cab_yaw=self.gaze[0] * 0.8, cab_pit=self.gaze[1], col_yaw3=self.gaze[0] * 0.15, col_yaw4=self.gaze[0] * 0.15)
        elif tipo in ("caminar", "correr"):
            pts, d = self._ruta(s)
            vmax = s.get("vel", 0.32 if tipo == "caminar" else 1.15)
            rest = d[-1] - self.dist_ruta
            ease_in = _ss(tau / 0.8)
            ease_out = _ss(rest / (0.35 + 0.8 * vmax))
            vel = vmax * ease_in * ease_out * (1 + 0.10 * self.nz(t))
            if rest < 0.02:
                vel = 0.0
            self.dist_ruta = min(d[-1], self.dist_ruta + vel * dt)
            p, ang = self._punto(pts, d, self.dist_ruta)
            self.pos = p
            if vel > 0.02:
                dh = _ang(ang - self.rumbo)
                self.rumbo += np.clip(dh, -2.6 * dt, 2.6 * dt) * (1.0 if abs(dh) > 0.02 else 0.0) + dh * min(1.0, 3.0 * dt) * 0.0
            mov = True
            obj.update(cab_pit=-0.05 + (0.05 if tipo == "caminar" else -0.08), cab_yaw=0.0, cola_yaw=0.0, cola_pit=0.15 if tipo == "correr" else 0.0)
            if tipo == "correr":
                obj.update(pitch=-0.05, col_pit1=0.05, agitado=1.0)
            # curva: la cola y la cabeza anticipan
            dh = _ang(ang - self.rumbo)
            obj["cab_yaw"] = float(np.clip(dh * 1.2, -0.7, 0.7)) * 0.7
            obj["cola_yaw"] = float(np.clip(-dh * 1.5, -0.6, 0.6))
            obj["roll"] = float(np.clip(-dh * 0.25, -0.12, 0.12))
        elif tipo == "olfatear":
            f = _ss(tau / 0.5) * _ss((durs - tau) / 0.5)
            sn = np.sin(TAU * 7.2 * tau)
            obj.update(cab_pit=-0.62 * f + 0.05 * sn * f, col_pit3=-0.10 * f, col_pit4=-0.22 * f, cab_yaw=0.38 * self.nz(t * 1.7) * f + self.gaze[0] * 0.3, bigotes=1.0,
                       agacha=0.012 * f, pitch=-0.05 * f, col_yaw3=0.10 * self.nz(t * 0.9) * f)
        elif tipo == "mirar":
            f = _ss(tau / 0.35) * _ss((durs - tau) / 0.5)
            a = s.get("ang", 0.8)
            obj.update(cab_yaw=0.62 * a * f, col_yaw3=0.20 * a * f, col_yaw4=0.18 * a * f, cab_pit=s.get("alto", 0.08) * f, ojos=1.0, bigotes=0.5)
            if abs(a) > 1.0 and tau > 0.9:
                self.rumbo += np.sign(a) * 0.5 * dt * _ss((tau - 0.9) / 0.6)
        elif tipo == "comer":
            f = _ss(tau / 0.5) * _ss((durs - tau) / 0.4)
            per = 2.9
            ph = (tau % per) / per
            sube = 1.0 if 0.72 < ph < 0.95 else 0.0
            masc = 0.22 * max(0.0, np.sin(TAU * 2.8 * tau)) + 0.04
            obj.update(cab_pit=(-0.78 + 0.55 * sube) * f, col_pit4=-0.30 * f, col_pit3=-0.12 * f, mand=masc * f, bigotes=0.8, agacha=0.015 * f,
                       cab_yaw=0.12 * self.nz(t) * f, cab_roll=0.12 * sube * f)
        elif tipo == "beber":
            f = _ss(tau / 0.8) * _ss((durs - tau) / 0.6)
            obj.update(cab_pit=-1.0 * f, col_pit3=-0.22 * f, col_pit4=-0.32 * f, col_pit0=0.04 * f, agacha=0.035 * f, pitch=-0.10 * f,
                       mand=0.16 * (0.5 + 0.5 * np.sin(TAU * 2.3 * tau)) * f, bigotes=1.0, cola_pit=-0.2 * f)
        elif tipo == "cavar":
            f = _ss(tau / 0.4) * _ss((durs - tau) / 0.4)
            obj.update(cab_pit=-0.50 * f, col_pit3=-0.16 * f, col_pit4=-0.20 * f, pitch=-0.14 * f, agacha=0.02 * f, bigotes=0.6,
                       roll=0.05 * np.sin(TAU * 3.0 * tau) * f, col_yaw1=0.06 * np.sin(TAU * 3.0 * tau) * f)
        elif tipo == "bostezar":
            f = _ss(tau / 0.9) * _ss((durs - tau) / 0.7)
            obj.update(mand=0.78 * f, cab_pit=0.35 * f, ojos=1.0 - 0.9 * f, bigotes=0.3, col_pit4=0.10 * f, agacha=-0.004 * f)
        elif tipo == "sentarse":
            f = _ss(tau / 0.8) * _ss((durs - tau) / 0.7)
            obj.update(agacha=0.075 * f, pitch=0.34 * f, cab_pit=-0.28 * f, col_pit3=-0.1 * f, cola_pit=-0.3 * f, bigotes=0.3)
        elif tipo == "alerta":
            f = _ss(tau / 0.15)
            obj.update(cab_pit=0.18 * f, col_pit3=0.08 * f, erizado=0.85 * f, bigotes=1.0, oreja_i=1.0 * f, oreja_d=1.0 * f, cola_pit=0.30 * f, agacha=-0.012 * f,
                       agitado=1.0, cab_yaw=s.get("ang", 0.0) * 0.6 * f, col_yaw4=s.get("ang", 0.0) * 0.2 * f, ojos=1.0)
        elif tipo == "sacudirse":
            env = np.exp(-tau / 0.55) * _ss(tau / 0.08)
            w = TAU * 7.5
            roll_extra = 0.30 * env * np.sin(w * tau)
            yaw_extra = 0.20 * env * np.sin(w * tau + 1.1)
            obj.update(sacudida=1.0 * env, erizado=0.7 * env, cab_yaw=0.45 * env * np.sin(w * tau + 2.0), cola_yaw=0.7 * env * np.sin(w * tau + 0.6), ojos=0.3, agacha=0.01 * env)
        elif tipo == "dormir":
            f = _ss(tau / 1.5)
            obj.update(agacha=0.11 * f, ojos=1.0 - f, col_yaw0=0.10 * f, col_yaw1=0.28 * f, col_yaw2=0.34 * f, col_yaw3=0.40 * f, col_yaw4=0.30 * f,
                       cab_yaw=0.4 * f, cab_pit=-0.5 * f, cola_yaw=0.8 * f, agitado=-0.5, roll=0.06 * f, bigotes=0.0)
        elif tipo == "jugar":
            per = s.get("per", 0.85)
            ph = (tau % per) / per
            sal = np.sin(np.pi * ph) ** 1.5 if (tau // per) % 2 == 0 else 0.0
            self.cuerpo.brinco = 0.16 * sal
            obj.update(cab_pit=0.1 + 0.15 * sal, pitch=0.20 * sal, col_pit4=0.1 * sal, cola_pit=0.5 * sal, ojos=1.0, bigotes=1.0, agitado=1.0,
                       cab_yaw=0.25 * np.sin(TAU * 1.1 * tau))
        elif tipo == "girar":
            tgt = s.get("rumbo", self.rumbo + 1.0)
            dh = _ang(tgt - self.rumbo)
            self.rumbo += np.clip(dh, -1.6 * dt, 1.6 * dt)
            obj.update(cab_yaw=float(np.clip(dh * 0.5, -0.5, 0.5)), cola_yaw=float(np.clip(-dh * 0.6, -0.5, 0.5)))
        obj["vel_real"] = vel
        obj["agitado"] = obj.get("agitado", 0.0)
        # --- avance de la fase de marcha ligada a la distancia recorrida (más rápida si corre)
        paso_largo = 0.20 * (1.0 + 0.5 * min(vel, 1.5))
        self.cuerpo.fase += TAU * (vel * dt) / paso_largo * 0.5
        self.vel = vel
        # --- pose
        p = self.cuerpo.pose_en(obj, dt, t)
        p.rumbo = self.rumbo + yaw_extra
        p.roll += roll_extra
        y = self.cuerpo.brinco if tipo == "jugar" else 0.0
        p.pos = np.array([self.pos[0], y, self.pos[1]])
        p.sacudida = obj.get("sacudida", 0.0)
        # pies: pasos a demanda; cavar y juego los sobreescriben
        mv = 2 if tipo in ("correr", "jugar") else 1
        self.cuerpo.andar.actualizar(p, vel, dt, t, umbral=0.040 if tipo != "quieto" else 0.075, max_vuelo=mv)
        if tipo == "cavar":
            self._cavar(p, tau, dt)
        elif tipo == "jugar" and y > 0.02:
            p.pata_alt[0] = p.pata_alt[1] = max(p.pata_alt[0], y * 0.7)
        for (te, ip) in self.cuerpo.andar.eventos:
            self.eventos.append((te, "paso", float(self.cuerpo.andar.pie[ip][0]), float(self.cuerpo.andar.pie[ip][2]), ip))
        self.cuerpo.andar.eventos = []
        dt_sim = dt if not self._primero else 0.0
        self._primero = False
        self.animal.actualizar(p, dt_sim, self.viento, t)

    def _cavar(self, p, tau, dt):
        """Patas delanteras rascan alternadas: barrido hacia atrás en el suelo y retorno en el aire."""
        a = self.cuerpo.andar
        fwd = np.array([np.cos(p.rumbo), 0.0, np.sin(p.rumbo)])
        for i in (0, 1):
            ph = (tau * 3.1 + 0.5 * i) % 1.0
            home = a._hip_suelo(p, i) + fwd * 0.05
            if ph < 0.6:
                u = ph / 0.6
                pos = home + fwd * (0.06 - 0.13 * u)
                alt = 0.0
            else:
                u = (ph - 0.6) / 0.4
                pos = home + fwd * (-0.07 + 0.13 * u)
                alt = 0.035 * np.sin(np.pi * u)
            p.patas[i] = pos
            p.pata_alt[i] = alt
            a.pie[i] = pos
            if abs(ph - 0.58) < 0.5 * 3.1 * dt:
                self.eventos.append((self.t, "tierra", float(pos[0]), float(pos[2]), i))
