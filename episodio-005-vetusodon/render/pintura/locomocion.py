"""Locomoción y comportamiento del animal (sin ciclos senoidales sueltos):

· Andar por PASOS A DEMANDA: cada pata da un paso cuando su pie se aleja de su posición natural más que un umbral y las patas vecinas están apoyadas
  (de ahí sale la marcha de secuencia lateral, el trote y los giros en el lugar sin patinar). Cada pie apoyado queda fijo en el mundo; el pie en vuelo
  describe un arco; el cuerpo se inclina y rueda con el peso.
· Canales de pose con resortes críticamente amortiguados (cabeza, cuello, columna, cola, mandíbula, orejas…): la inercia, la anticipación y las
  transiciones salen solas; encima va ruido suave (no senos puros).
· Comportamientos (olfatear, mirar, comer, beber, cavar, bostezar, sentarse, alerta, sacudirse, dormir, jugar, correr) = objetivos para los canales.
· Plan: lista de segmentos con duración; ruta con velocidad para caminar/correr.
"""
import numpy as np

from .fauna import Pose, _suav

TAU = 2 * np.pi


def _ss(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


class Ruido:
    """Ruido suave de 1D (suma de senos con frecuencias y fases irracionales): sustituye a los senos puros."""

    def __init__(self, seed, n=4, f0=0.35):
        r = np.random.default_rng(seed)
        self.f = f0 * (1.0 + 1.7 * r.random(n)) * (1.618 ** np.arange(n) * 0.5 + 0.5)
        self.p = r.random(n) * TAU
        self.a = 1.0 / (1 + np.arange(n))
        self.a = self.a / self.a.sum()

    def __call__(self, t):
        return float(np.sum(self.a * np.sin(TAU * self.f * t + self.p)))


class Canal:
    """Resorte críticamente amortiguado hacia un objetivo (tiempo de respuesta tr)."""

    def __init__(self, x=0.0, tr=0.2):
        self.x, self.v, self.tr = x, 0.0, tr

    def paso(self, objetivo, dt):
        w = 2.0 / max(self.tr, 1e-3)
        n = max(1, int(np.ceil(dt * w / 0.5)))
        h = dt / n
        for _ in range(n):
            a = -2 * w * self.v - w * w * (self.x - objetivo)
            self.v += a * h
            self.x += self.v * h
        return self.x


class Andar:
    """Pasos a demanda con apoyo fijo en el mundo. Patas: 0 delantera izq, 1 delantera der, 2 trasera izq, 3 trasera der."""
    VECINAS = {0: (1, 2), 1: (0, 3), 2: (3, 0), 3: (2, 1)}

    def __init__(self, animal, seed=0):
        self.a = animal
        self.e = animal.esp
        self.rng = np.random.default_rng(seed)
        self.pie = None
        self.paso_u = np.full(4, -1.0)          # <0: apoyado; 0..1: en vuelo
        self.lift = np.zeros((4, 3))
        self.dest = np.zeros((4, 3))
        self.dur = np.full(4, 0.3)
        self.alt = np.zeros(4)
        self.pie_yaw = np.zeros(4)
        self.yaw_dest = np.zeros(4)
        self.yaw_lift = np.zeros(4)
        self.n_pasos = 0
        self.eventos = []                        # (t, pata) en cada apoyo → sonido de pasos

    def _hip_suelo(self, pose, i):
        e = self.e
        Mw = self.a._mw(pose)
        lado = 1.0 if e.pata_z[i] > 0 else -1.0
        x = e.pata_x[i] + (0.020 * e.e if i < 2 else -0.002 * e.e)
        z = lado * (abs(e.pata_z[i]) + e.sprawl * 0.80)
        o = np.array([pose.pos[0], 0.0, pose.pos[2]])
        return Mw @ np.array([x, 0.0, z]) + o

    def reiniciar(self, pose):
        self.pie = np.array([self._hip_suelo(pose, i) for i in range(4)])
        self.pie_yaw = np.array([pose.rumbo - (1 if i % 2 == 0 else -1) * 0.40 for i in range(4)])
        self.paso_u[:] = -1

    def actualizar(self, pose, vel, dt, t, umbral=0.05, max_vuelo=1, dur_paso=None):
        """Mueve los pies. pose.pos/rumbo ya están puestos. vel = velocidad del cuerpo (m/s)."""
        e = self.e
        if self.pie is None:
            self.reiniciar(pose)
        fwd = np.array([np.cos(pose.rumbo), 0.0, np.sin(pose.rumbo)])
        T = dur_paso or float(np.clip(0.20 + 0.10 / (0.2 + vel * 4), 0.13, 0.42))
        vuelo = [i for i in range(4) if self.paso_u[i] >= 0]
        # avanzar los pasos en vuelo
        for i in vuelo:
            self.paso_u[i] += dt / self.dur[i]
            u = min(self.paso_u[i], 1.0)
            # destino sigue al cuerpo mientras vuela
            home = self._hip_suelo(pose, i) + fwd * (vel * self.dur[i] * (1 - u) + vel * 0.04 + 0.02 * min(vel * 3, 1.0))
            self.dest[i] = home
            s = _ss(u)
            p = self.lift[i] * (1 - s) + home * s
            alt = (0.034 + 0.030 * min(vel * 2.0, 1.0)) * e.e
            p = p.copy()
            self.alt[i] = alt * np.sin(np.pi * u)
            self.pie[i] = p
            self.pie_yaw[i] = self.yaw_lift[i] * (1 - s) + self.yaw_dest[i] * s
            if self.paso_u[i] >= 1.0:
                self.paso_u[i] = -1.0
                self.alt[i] = 0.0
                self.eventos.append((t, i))
                self.n_pasos += 1
        # decidir nuevos pasos
        vuelo = [i for i in range(4) if self.paso_u[i] >= 0]
        if len(vuelo) < max_vuelo:
            cand = []
            for i in range(4):
                if self.paso_u[i] >= 0:
                    continue
                if any(self.paso_u[j] >= 0 for j in self.VECINAS[i]) and vel > 0.02:
                    pass
                home = self._hip_suelo(pose, i) + fwd * (vel * 0.10)
                err = np.linalg.norm((self.pie[i] - home)[[0, 2]])
                # reglas: estirado (pie atrás) o torcido; con velocidad el umbral baja
                thr = umbral * (1.0 - 0.25 * min(vel * 3, 1.0))
                # ¿está atrasado respecto del cuerpo?
                atras = (self.pie[i] - home) @ fwd
                if err > thr * (1.0 if atras < 0 else 1.5):
                    cand.append((err * (1.3 if atras < -0.01 else 1.0), i))
            cand.sort(reverse=True)
            for err, i in cand:
                if len(vuelo) >= max_vuelo:
                    break
                if any(self.paso_u[j] >= 0 for j in self.VECINAS[i][:1]) and max_vuelo < 2:
                    continue
                self.paso_u[i] = 0.0
                self.lift[i] = self.pie[i].copy()
                self.dur[i] = T * (0.9 + 0.2 * self.rng.random())
                self.yaw_lift[i] = self.pie_yaw[i]
                self.yaw_dest[i] = pose.rumbo - (1 if i % 2 == 0 else -1) * (0.40 + 0.10 * self.rng.standard_normal())
                vuelo.append(i)
        pose.patas = self.pie.copy()
        pose.pata_alt = self.alt.copy()
        pose.pie_yaw = self.pie_yaw.copy()
        return len(vuelo)


class Cuerpo:
    """Canales de la pose con resortes + ruido; produce un Pose cada cuadro."""

    def __init__(self, animal, seed=0, pos=(0, 0), rumbo=0.0):
        self.a = animal
        self.rng = np.random.default_rng(seed)
        self.seed = seed
        self.pos = np.array([pos[0], 0.0, pos[1]], float)
        self.rumbo = rumbo
        self.vel = 0.0
        self.t = None
        self.andar = Andar(animal, seed)
        ch = dict(cab_yaw=0.14, cab_pit=0.14, cab_roll=0.2, mand=0.08, agacha=0.3, pitch=0.3, roll=0.25, erizado=0.4, ojos=0.06, bigotes=0.2,
                  oreja_i=0.08, oreja_d=0.08, respira=0.2, sacudida=0.2)
        self.ch = {k: Canal(0.0, v) for k, v in ch.items()}
        self.ch["ojos"].x = 1.0
        self.col_yaw = [Canal(0.0, 0.30 + 0.05 * i) for i in range(5)]
        self.col_pit = [Canal(0.0, 0.30 + 0.05 * i) for i in range(5)]
        self.cola_yaw = [Canal(0.0, 0.25 + 0.07 * i) for i in range(6)]
        self.cola_pit = [Canal(0.0, 0.25 + 0.07 * i) for i in range(6)]
        self.nz = {k: Ruido(seed * 31 + i, 4, 0.22) for i, k in enumerate(["cy", "cp", "cr", "t1", "t2", "t3", "b1", "b2", "r1", "r2", "o1", "o2"])}
        self.fase = 0.0                 # fase de la marcha acumulada (rad)
        self.parpadeo_t = 1.0
        self.parpadeo_u = -1.0
        self.pose = Pose()
        self.y_salto = 0.0
        self.vy = 0.0
        self.brinco = 0.0

    def _set(self, k, objetivo, dt):
        return self.ch[k].paso(objetivo, dt)

    def pose_en(self, obj, dt, t):
        """obj: dict de objetivos (todo opcional). Devuelve Pose."""
        n = self.nz
        g = lambda k, d=0.0: obj.get(k, d)
        speed = obj.get("vel_real", 0.0)
        amp = float(np.clip(speed / 0.35, 0, 1.6))
        ph = self.fase
        # --- columna: S lateral con la marcha + objetivos + ruido
        yaw_t = np.array([0.0, 0.0, 0.0, 0.0, 0.0])
        pit_t = np.zeros(5)
        s1 = np.sin(ph)
        yaw_t[0] = 0.07 * amp * s1 + g("col_yaw0")
        yaw_t[1] = -0.12 * amp * s1 + g("col_yaw1")
        yaw_t[2] = -0.07 * amp * s1 + g("col_yaw2")
        yaw_t[3] = 0.05 * amp * s1 + g("col_yaw3")
        yaw_t[4] = 0.03 * amp * s1 + g("col_yaw4")
        yaw_t += 0.012 * np.array([n["b1"](t), n["b2"](t), n["b1"](t + 3), n["b2"](t + 5), n["b1"](t + 7)])
        pit_t[0] = g("col_pit0")
        pit_t[1] = g("col_pit1")
        pit_t[2] = g("col_pit2")
        pit_t[3] = g("col_pit3")
        pit_t[4] = g("col_pit4")
        pit_t += 0.012 * np.array([n["r1"](t), n["r2"](t), n["r1"](t + 2), n["r2"](t + 4), n["r1"](t + 6)])
        p = self.pose = Pose()
        for i in range(5):
            p.col_yaw[i] = self.col_yaw[i].paso(yaw_t[i], dt)
            p.col_pit[i] = self.col_pit[i].paso(pit_t[i], dt)
        # --- cabeza: estabilización (compensa el giro de la columna) + objetivo de mirada + ruido
        comp = -0.55 * float(np.sum(yaw_t[:4]))
        p.cab_yaw = self._set("cab_yaw", g("cab_yaw") + comp * (1 if amp > 0 else 0.0) + 0.05 * n["cy"](t), dt)
        p.cab_pit = self._set("cab_pit", g("cab_pit") + 0.035 * n["cp"](t) + 0.025 * amp * np.sin(2 * ph - 0.6), dt)
        p.cab_roll = self._set("cab_roll", g("cab_roll") + 0.03 * n["cr"](t), dt)
        p.mand = float(np.clip(self._set("mand", g("mand"), dt), 0, 1.2))
        # --- cola: retardo y cuelga; sigue la marcha con desfase y el giro con inercia
        for i in range(6):
            tw = (0.10 + 0.05 * i) * amp * np.sin(ph - 0.9 * (i + 1)) + g("cola_yaw") * (0.4 + 0.12 * i) + 0.045 * n["t%d" % (1 + i % 3)](t + i)
            tp = g("cola_pit") * (0.5 + 0.1 * i) + 0.03 * n["t2"](t + 1.3 * i) + 0.01 * i
            p.cola_yaw[i] = self.cola_yaw[i].paso(tw, dt)
            p.cola_pit[i] = self.cola_pit[i].paso(tp, dt)
        # --- cuerpo
        p.agacha = self._set("agacha", g("agacha") + 0.006 * amp * (0.5 + 0.5 * np.cos(2 * ph + 0.5)), dt)
        p.pitch = self._set("pitch", g("pitch"), dt)
        p.roll = self._set("roll", g("roll") + 0.035 * amp * np.sin(ph + 1.57) + 0.012 * n["r1"](t), dt)
        p.erizado = self._set("erizado", g("erizado"), dt)
        p.sacudida = g("sacudida")
        p.respira = np.sin(TAU * (0.50 + 0.12 * g("agitado", 0.0)) * t + 0.4) * (1.0 + 0.8 * g("agitado", 0.0))
        p.bigotes = self._set("bigotes", g("bigotes"), dt)
        p.oreja = np.array([self._set("oreja_i", g("oreja_i") + 0.5 * max(0, n["o1"](t) - 0.55) * 2, dt), self._set("oreja_d", g("oreja_d") + 0.5 * max(0, n["o2"](t) - 0.55) * 2, dt)])
        # parpadeo
        self.parpadeo_t -= dt
        if self.parpadeo_t <= 0 and self.parpadeo_u < 0:
            self.parpadeo_u = 0.0
            self.parpadeo_t = 2.0 + 4.0 * self.rng.random()
        oj = g("ojos", 1.0)
        if self.parpadeo_u >= 0:
            self.parpadeo_u += dt / 0.16
            oj *= 1 - np.sin(np.pi * min(self.parpadeo_u, 1.0))
            if self.parpadeo_u >= 1:
                self.parpadeo_u = -1.0
        p.ojos = self._set("ojos", oj, dt) if False else oj
        return p
