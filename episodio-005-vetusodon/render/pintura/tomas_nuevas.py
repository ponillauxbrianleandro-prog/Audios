"""Constructor de planos del motor de pintura: de un plano de `planos.json` (tipo, acción, bioma, evento, duración) a un `shot` para `Escena.cuadro`.

  from pintura import tomas_nuevas as TN
  plan = TN.planificar(planos)                     # asigna lugar, acimut y tipo de cámara sin repetir (planificador anti-repetición)
  shot, meta = TN.construir(plano, plan[i], W, H)  # shot = dict(biome, cam, focus, aperture, animals, quitar, empujes, …)

Convenciones del mundo: X derecha, Y arriba, Z al fondo. Cámara: adelante = (sin yaw, cos yaw). Rumbo del animal = atan2(dz, dx).
"""
import numpy as np

from . import mundo
from .mundo import world
from .fauna import Animal, Especie
from .comportamientos import Actor
from .efectos import Efectos

TIPOS = ["gran_angular", "medio", "inserto_insecto", "contrapicado", "primerisimo", "silueta", "picado", "travelling", "grua", "inserto_flora"]
LEAD = 1.1          # segundos de «precalentamiento»: el animal ya está en acción cuando empieza el plano


# ============================================================================================ lugares
_SIT, _ORI = {}, {}


def _dist(x, z):
    return float(world.river_dist(np.array([x]), np.array([z]))[0])


def _grad_agua(x, z):
    """Dirección horizontal (unitaria) hacia el agua (donde baja la distancia a la orilla)."""
    h = 0.6
    gx = _dist(x + h, z) - _dist(x - h, z)
    gz = _dist(x, z + h) - _dist(x, z - h)
    n = np.hypot(gx, gz) + 1e-9
    return -gx / n, -gz / n


def sitios(bioma, n=24):
    """Lugares sobre tierra firme con vegetación densa, repartidos (≥ 14 m entre sí)."""
    if bioma in _SIT:
        return _SIT[bioma]
    S = mundo.escena(bioma)
    cell = 5.0
    ok = (S["Z"] < 310) & (S["Z"] > 6)
    # los lugares se eligen donde hay sotobosque propio del bioma (helechos, licópsidas, arbustos…), no donde solo hay árboles sueltos
    bajos = [i for i, n in enumerate(S["names"]) if n.split("_")[0] in ("fern", "seedfern", "horsetail", "shrub", "treefern", "lycopsid", "gigantopteris", "hongo", "mossmat", "calamites")]
    if (ok & np.isin(S["kind"], bajos)).sum() > 800:
        ok &= np.isin(S["kind"], bajos)
    xe, ze = np.arange(-128, 128 + cell, cell), np.arange(6, 310 + cell, cell)
    Hh, _, _ = np.histogram2d(S["X"][ok], S["Z"][ok], bins=[xe, ze])
    xc, zc = 0.5 * (xe[:-1] + xe[1:]), 0.5 * (ze[:-1] + ze[1:])
    XX, ZZ = np.meshgrid(xc, zc, indexing="ij")
    d = world.river_dist(XX, ZZ)
    cand = (d > 2.0) & (d < 60.0) & (Hh > np.percentile(Hh[Hh > 0], 35))
    ix, iz = np.nonzero(cand)
    rng = np.random.default_rng(sum(map(ord, bioma)) * 7 + 3)
    w = Hh[ix, iz] ** 1.3
    orden = rng.choice(len(ix), size=len(ix), replace=False, p=w / w.sum())
    sel = []
    for k in orden:
        x = XX[ix[k], iz[k]] + rng.uniform(-2, 2)
        z = ZZ[ix[k], iz[k]] + rng.uniform(-2, 2)
        if _dist(x, z) < 1.8:
            continue
        if all(np.hypot(x - s["x"], z - s["z"]) > 14.0 for s in sel):
            sel.append(dict(x=float(x), z=float(z), rumbo=float(rng.uniform(-np.pi, np.pi)), id=len(sel), bioma=bioma))
        if len(sel) >= n:
            break
    buenos = [i for i, n in enumerate(S["names"]) if n.split("_")[0] in ("fern", "seedfern", "horsetail", "shrub", "treefern", "lycopsid", "gigantopteris", "hongo", "mossmat")]
    peq = np.isin(S["kind"], buenos)
    for s in sel:
        s["peq"] = int((peq & (np.hypot(S["X"] - s["x"], S["Z"] - s["z"]) < 6.0)).sum())
    _SIT[bioma] = sel
    return sel


def orillas(bioma, n=10):
    """Lugares en la orilla (para beber): tierra a 0,9–1,3 m del agua. Rumbo = hacia el agua."""
    if bioma in _ORI:
        return _ORI[bioma]
    rng = np.random.default_rng(sum(map(ord, bioma)) * 11 + 5)
    sel = []
    for _ in range(4000):
        x = rng.uniform(-60, 60)
        z = rng.uniform(8, 280)
        d = _dist(x, z)
        if 0.9 < d < 1.3 and all(np.hypot(x - s["x"], z - s["z"]) > 16.0 for s in sel):
            gx, gz = _grad_agua(x, z)
            sel.append(dict(x=float(x), z=float(z), rumbo=float(np.arctan2(gz, gx)), id=1000 + len(sel), bioma=bioma, orilla=True))
        if len(sel) >= n:
            break
    _ORI[bioma] = sel
    return sel


# ============================================================================================ planificador anti-repetición
def planificar(planos, semilla=11):
    """Para cada plano de paisaje decide (tipo de cámara, lugar, acimut). Reglas: tipos consecutivos distintos · «picado» ≤ 1 de cada 8 ·
    un lugar a lo sumo 2 veces por escena y nunca dentro de los últimos 25 paisajes · acimut y focal distintos si se repite el lugar."""
    rng = np.random.default_rng(semilla)
    res = {}
    hist_sitio = []          # (esc, id)
    ult_tipos = []
    por_esc = {}
    rr = {}                  # rotación de sitios por bioma
    for i, p in enumerate(planos):
        if p.get("modo") not in ("paisaje", "gag"):
            continue
        esc, bioma = p["esc"], p["bioma"]
        tipo = p["tipo"]
        # --- variedad de tipo
        if tipo == "picado" and "picado" in ult_tipos[-8:]:
            tipo = None
        if tipo == (ult_tipos[-1] if ult_tipos else None):
            tipo = None
        if tipo is None:
            usados = {t: ult_tipos[-6:].count(t) for t in TIPOS}
            usados["picado"] += 3
            usados["silueta"] += 1
            mejor = min(usados.values())
            tipo = str(rng.choice([t for t, c in usados.items() if c == mejor and t != (ult_tipos[-1] if ult_tipos else None)]))
        if p["accion"] == "beber" and tipo in ("inserto_insecto", "inserto_flora"):
            tipo = "medio"
        # --- lugar
        lista = orillas(bioma) if p["accion"] == "beber" else sitios(bioma)
        recientes = {h[1] for h in hist_sitio[-25:]}
        en_esc = {}
        for h in por_esc.get(esc, []):
            en_esc[h[0]] = en_esc.get(h[0], 0) + 1
        if tipo == "inserto_flora":                      # el inserto de flora necesita plantas pequeñas y frondosas a la vista
            lista = [s for s in lista if s.get("peq", 99) >= 14] or [s for s in lista if s.get("peq", 99) >= 4] or lista
        libres = [s for s in lista if s["id"] not in recientes and en_esc.get(s["id"], 0) < 2]
        if not libres:
            libres = [s for s in lista if en_esc.get(s["id"], 0) < 2] or lista
        k = rr.get(bioma, int(rng.integers(0, 1000)))
        sitio = libres[k % len(libres)]
        rr[bioma] = k + 7
        # --- acimut respecto al rumbo del animal (±) distinto del anterior en ≥ 60° si es el mismo lugar
        az = float(rng.uniform(0.25, 2.9) * rng.choice([-1, 1]))
        for (s_id, a_prev, k_prev) in por_esc.get(esc, []):
            if s_id == sitio["id"] and abs((az - a_prev + np.pi) % (2 * np.pi) - np.pi) < np.radians(60):
                az = a_prev + np.pi * 0.7
        res[i] = dict(tipo=tipo, sitio=sitio, az=az, semilla=int(rng.integers(1, 10 ** 6)))
        hist_sitio.append((esc, sitio["id"]))
        por_esc.setdefault(esc, []).append((sitio["id"], az, tipo))
        ult_tipos.append(tipo)
    return res


# ============================================================================================ acciones del animal
def _ruta_curva(inicio, rumbo, largo, rng, curva=0.3):
    pts, x, z, r = [], inicio[0], inicio[1], rumbo
    n = max(2, int(largo / 0.35) + 1)
    paso = largo / n
    for k in range(n):
        r += curva * rng.normal() * 0.5
        x += np.cos(r) * paso
        z += np.sin(r) * paso
        pts.append((float(x), float(z)))
    return pts


def plan_accion(accion, dur, inicio, rumbo, rng, ang_cam=0.0):
    """Lista de segmentos del Actor: primero el «precalentamiento» (LEAD s) y luego la acción pedida durante `dur` s."""
    L, D = LEAD, dur
    cam = float(np.clip(ang_cam, -1.1, 1.1))
    v = float(rng.uniform(0.42, 0.58))
    if accion == "caminar":
        return [dict(tipo="caminar", ruta=_ruta_curva(inicio, rumbo, v * (L + D + 0.8), rng), vel=v, dur=L + D + 0.9)]
    if accion == "olfatear":
        return [dict(tipo="caminar", ruta=_ruta_curva(inicio, rumbo, 0.45, rng), vel=0.5, dur=L), dict(tipo="olfatear", dur=D + 0.8)]
    if accion == "rastrear":
        return [dict(tipo="olfatear", dur=L * 0.9), dict(tipo="caminar", ruta=_ruta_curva(inicio, rumbo, 0.30, rng), vel=0.30, dur=1.1 + D * 0.35),
                dict(tipo="olfatear", dur=D * 0.6 + 0.8)]
    if accion == "comer":
        return [dict(tipo="caminar", ruta=_ruta_curva(inicio, rumbo, 0.35, rng), vel=0.4, dur=L), dict(tipo="comer", dur=D + 0.8)]
    if accion == "alerta":
        a = float(rng.choice([-1, 1]) * rng.uniform(0.4, 0.9))
        return [dict(tipo="olfatear", dur=L + min(0.5, D * 0.2)), dict(tipo="alerta", dur=D * 0.6 + 0.4, ang=a), dict(tipo="mirar", dur=D * 0.5 + 0.6, ang=-a * 0.8)]
    if accion == "descansar":
        return [dict(tipo="caminar", ruta=_ruta_curva(inicio, rumbo, 0.3, rng), vel=0.4, dur=L), dict(tipo="sentarse", dur=D + 0.8)]
    if accion == "cavar":
        return [dict(tipo="olfatear", dur=L), dict(tipo="cavar", dur=D + 0.8)]
    if accion == "amasar":
        return [dict(tipo="olfatear", dur=L * 0.8), dict(tipo="cavar", dur=D * 0.5 + 0.5), dict(tipo="sentarse", dur=D * 0.5 + 0.7)]
    if accion == "cavar_echarse":
        return [dict(tipo="cavar", dur=L + D * 0.5), dict(tipo="sentarse", dur=D * 0.5 + 0.8), dict(tipo="dormir", dur=2.0)]
    if accion == "beber":
        return [dict(tipo="caminar", ruta=_ruta_curva(inicio, rumbo, 0.25, rng, 0.05), vel=0.35, dur=L), dict(tipo="beber", dur=D + 0.8)]
    if accion == "bostezar":
        return [dict(tipo="sentarse", dur=L + 0.2), dict(tipo="bostezar", dur=D + 0.8)]
    if accion == "mirar_camara":
        return [dict(tipo="olfatear", dur=L), dict(tipo="mirar", dur=D + 0.8, ang=cam, alto=0.12)]
    if accion == "rascarse":
        return [dict(tipo="sentarse", dur=L + 0.3), dict(tipo="sacudirse", dur=D * 0.55 + 0.4), dict(tipo="bostezar", dur=D * 0.5 + 0.6)]
    if accion == "jugar":
        return [dict(tipo="caminar", ruta=_ruta_curva(inicio, rumbo, 0.3, rng), vel=0.5, dur=L), dict(tipo="jugar", dur=D + 0.8, per=0.8)]
    if accion == "girar":
        return [dict(tipo="caminar", ruta=_ruta_curva(inicio, rumbo, 0.3, rng), vel=0.45, dur=L), dict(tipo="girar", dur=D + 0.8, rumbo=rumbo + float(rng.choice([-1, 1])) * 2.0)]
    return [dict(tipo="olfatear", dur=L + D + 0.8)]


# ============================================================================================ cámaras
def _ss(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


def _mira(C, T):
    dx, dy, dz = T[0] - C[0], T[1] - C[1], T[2] - C[2]
    return float(np.arctan2(dx, dz)), float(np.arctan2(dy, np.hypot(dx, dz) + 1e-9))


class Ruido1:
    """Ruido suave 1D reproducible (movimiento de cámara en mano)."""

    def __init__(self, seed, n=3):
        r = np.random.default_rng(seed)
        self.f = r.uniform(0.35, 1.3, (n, 3))
        self.p = r.uniform(0, 6.28, (n, 3))

    def __call__(self, t):
        return (np.sin(2 * np.pi * self.f * t + self.p).sum(0)) / len(self.f)


def parametros_camara(tipo, rng, dur):
    """Parámetros de cada tipo de plano (distancias en metros; k = focal/ancho de imagen)."""
    P = dict(d0=2.0, d1=2.0, h0=0.30, h1=0.30, k0=1.0, k1=1.0, orbita=0.0, ap=0.0030, foco="cuerpo", lado=0.0, pitch=0.0, mano=1.0)
    if tipo == "gran_angular":
        P.update(d0=rng.uniform(3.3, 4.6), h0=rng.uniform(0.35, 0.8), k0=rng.uniform(0.55, 0.68), ap=0.0014, orbita=rng.uniform(-0.12, 0.12))
        P.update(d1=P["d0"] - rng.uniform(0.3, 0.9), h1=P["h0"] + rng.uniform(-0.1, 0.15), k1=P["k0"])
    elif tipo == "medio":
        P.update(d0=rng.uniform(1.5, 2.1), h0=rng.uniform(0.20, 0.36), k0=rng.uniform(0.95, 1.2), ap=0.0026, orbita=rng.uniform(-0.28, 0.28))
        P.update(d1=P["d0"] - rng.uniform(0.0, 0.25), h1=P["h0"], k1=P["k0"] * rng.uniform(1.0, 1.1))
    elif tipo == "primerisimo":
        P.update(d0=rng.uniform(0.75, 1.05), h0=rng.uniform(0.13, 0.22), k0=rng.uniform(1.5, 1.9), ap=0.0050, foco="cabeza", orbita=rng.uniform(-0.2, 0.2))
        P.update(d1=P["d0"] - rng.uniform(0.0, 0.12), h1=P["h0"] + rng.uniform(-0.02, 0.04), k1=P["k0"])
    elif tipo == "contrapicado":
        P.update(d0=rng.uniform(1.0, 1.5), h0=rng.uniform(0.045, 0.085), k0=rng.uniform(0.85, 1.1), ap=0.0026, foco="cabeza", orbita=rng.uniform(-0.2, 0.2))
        P.update(d1=P["d0"] - rng.uniform(0.0, 0.2), h1=P["h0"] + 0.02, k1=P["k0"])
    elif tipo == "picado":
        P.update(d0=rng.uniform(1.4, 2.0), h0=rng.uniform(0.95, 1.35), k0=rng.uniform(0.95, 1.15), ap=0.0020, orbita=rng.uniform(-0.3, 0.3))
        P.update(d1=P["d0"] + 0.1, h1=P["h0"] - rng.uniform(0.1, 0.3), k1=P["k0"])
    elif tipo == "travelling":
        P.update(d0=rng.uniform(1.3, 1.9), h0=rng.uniform(0.17, 0.30), k0=rng.uniform(0.95, 1.15), ap=0.0030, lado=rng.choice([-1.0, 1.0]))
        P.update(d1=P["d0"] + rng.uniform(-0.15, 0.2), h1=P["h0"], k1=P["k0"])
    elif tipo == "grua":
        P.update(d0=rng.uniform(1.6, 2.1), h0=rng.uniform(0.07, 0.14), k0=rng.uniform(0.9, 1.05), ap=0.0024, orbita=rng.choice([-1, 1]) * rng.uniform(0.3, 0.6))
        P.update(d1=P["d0"] + rng.uniform(0.5, 1.0), h1=rng.uniform(0.9, 1.3), k1=P["k0"] * 0.9)
    elif tipo == "silueta":
        P.update(d0=rng.uniform(1.9, 2.8), h0=rng.uniform(0.10, 0.22), k0=rng.uniform(0.85, 1.05), ap=0.0030, orbita=rng.uniform(-0.1, 0.1), pitch=0.08)
        P.update(d1=P["d0"] - 0.2, h1=P["h0"] + 0.03, k1=P["k0"])
    elif tipo == "inserto_insecto":
        P.update(d0=rng.uniform(0.22, 0.32), h0=rng.uniform(0.04, 0.08), k0=rng.uniform(1.7, 2.2), ap=0.0045, foco="insecto", orbita=rng.uniform(-0.15, 0.15))
        P.update(d1=P["d0"] - 0.03, h1=P["h0"], k1=P["k0"])
    elif tipo == "inserto_flora":
        P.update(d0=rng.uniform(0.95, 1.35), h0=rng.uniform(0.22, 0.38), k0=rng.uniform(1.15, 1.45), ap=0.0040, foco="planta", orbita=rng.uniform(-0.15, 0.15))
        P.update(d1=P["d0"], h1=P["h0"] + 0.05, k1=P["k0"])
    return P


# ============================================================================================ construcción del plano
def _planta_cercana(S, x, z, rng, rmin=0.8, rmax=12.0):
    """Planta pequeña y frondosa (helecho, cola de caballo, arbusto…) cerca del lugar (la más cercana ≥ rmin): sujeto de los insertos de flora.
    → (x, z, altura útil, índice en S)"""
    buenos = [i for i, n in enumerate(S["names"]) if n.split("_")[0] in ("fern", "seedfern", "horsetail", "shrub", "treefern", "lycopsid", "gigantopteris")]
    d = np.hypot(S["X"] - x, S["Z"] - z)
    ok = np.nonzero((d > rmin) & (d < rmax) & np.isin(S["kind"], buenos) & (S["sc"] > 0.55))[0]
    if len(ok) == 0:
        ok = np.nonzero((d > rmin) & (d < 30.0) & np.isin(S["kind"], buenos) & (S["sc"] > 0.5))[0]
        if len(ok) == 0:
            return x + 1.0, z + 1.0, 0.3, None
    orden = ok[np.argsort(d[ok])]
    k = int(orden[min(len(orden) - 1, int(rng.integers(0, 3)))])
    nom = S["names"][S["kind"][k]].split("_")[0]
    esp = {"gigantopteris": "seedfern"}.get(nom, nom)
    from .flora import ALTURA
    return float(S["X"][k]), float(S["Z"][k]), float(min(0.55, 0.45 * ALTURA.get(esp, 1.0) * S["sc"][k])), int(k)


def construir(plano, asign, W, H, seed_global=0):
    """→ (shot, meta). `asign` = dict(tipo, sitio, az, semilla) de `planificar`."""
    tipo, sitio, az, semilla = asign["tipo"], asign["sitio"], asign["az"], asign["semilla"] + seed_global
    rng = np.random.default_rng(semilla)
    dur = float(plano["dur"])
    bioma = plano["bioma"]
    S = mundo.escena(bioma)
    P = parametros_camara(tipo, rng, dur)
    if tipo in ("primerisimo", "contrapicado") and plano["accion"] in ("beber", "comer", "olfatear", "cavar", "rastrear", "cavar_echarse", "amasar"):
        az = float(np.sign(az if az != 0 else 1.0) * rng.uniform(1.15, 1.9))         # cabeza baja: se filma de costado (de frente se vería la nuca)
        P["h0"] = min(P["h0"], 0.14)
        P["h1"] = min(P["h1"], 0.14)
    inicio = (sitio["x"], sitio["z"])
    rumbo0 = sitio["rumbo"]
    if plano["accion"] == "mirar_camara":
        rumbo0 = None          # se decide abajo (mirando casi hacia la cámara)
    # --- cámara: posición base respecto al animal
    sx, sz = world.SUN[0], world.SUN[2]
    nh = np.hypot(sx, sz)
    if tipo == "silueta":
        # la cámara mira hacia el sol: el animal queda entre la cámara y el sol
        ang_cam = np.arctan2(sz / nh, sx / nh)             # dirección (animal → sol)
        pos_dir = ang_cam + np.pi                          # animal → cámara = opuesta al sol
        if rumbo0 is None:
            rumbo0 = pos_dir + np.pi + 0.5
    else:
        if rumbo0 is None:
            ang_cam0 = sitio["rumbo"] + az
            rumbo0 = ang_cam0 + np.pi + float(rng.uniform(-0.35, 0.35))   # el animal mira hacia la cámara
        pos_dir = rumbo0 + az
    ang_rel = float(((pos_dir + np.pi) - rumbo0 + np.pi) % (2 * np.pi) - np.pi)
    animal = Animal(esp=Especie("vetusodon", 1.0), seed=semilla % 100000 + 3, densidad=plano.get("_densidad"))
    plan = plan_accion(plano["accion"], dur, inicio, rumbo0, rng, ang_cam=ang_rel)
    actor = Actor(animal, plan, inicio=inicio, rumbo=rumbo0, seed=semilla % 100000 + 11)
    ruido = Ruido1(semilla + 5)
    noise_r = Ruido1(semilla + 9)
    # insecto (para el inserto): se crea con Efectos (necesita la cámara), se decide el punto base aquí
    ev = [(float(t), n) for t, n in (plano.get("evento") or [])]
    if tipo == "inserto_insecto" and not any(n in ("insecto_tierra", "cucaracha", "insecto_vuelo", "libelula") for _, n in ev):
        ev.append((0.2, "insecto_tierra"))
    if tipo == "inserto_flora":
        px, pz, palt, kplanta = _planta_cercana(S, inicio[0], inicio[1], rng)
    else:
        px, pz, palt, kplanta = inicio[0], inicio[1], 0.3, None

    estado = dict(t=-1.0, C=None)
    efx_ref = [None]

    def pos_animal():
        C = animal.d["espina"]["C"].mean(0)
        Hc = animal.d["cabeza"]["C"].mean(0)
        return C, Hc

    def camara_estado(t):
        tt = float(t) + LEAD
        actor.avanzar(tt)
        C, Hc = pos_animal()
        u = _ss(t / max(dur, 1e-3))
        d = P["d0"] + (P["d1"] - P["d0"]) * u
        h = P["h0"] + (P["h1"] - P["h0"]) * u
        k = P["k0"] + (P["k1"] - P["k0"]) * u
        if P["foco"] == "cabeza":
            T = np.array([Hc[0], max(Hc[1], 0.06), Hc[2]])
        elif P["foco"] == "planta":
            T = np.array([px, palt, pz])
        elif P["foco"] == "insecto":
            T = np.array([inicio[0], 0.02, inicio[1]])
            if efx_ref[0] is not None:
                mp = efx_ref[0].macro_pos(float(t))
                if mp is not None:
                    T = mp
        else:
            T = np.array([C[0], max(C[1], 0.09), C[2]])
        a = pos_dir + P["orbita"] * (u - 0.5) * 2.0
        if tipo == "travelling":
            # acimut lateral fijo respecto al rumbo del animal: la cámara avanza con él
            a = actor.rumbo + P["lado"] * (np.pi / 2) + 0.15 * (u - 0.5)
        Cam = np.array([T[0] + np.cos(a) * d, h, T[2] + np.sin(a) * d])
        if P["foco"] == "planta":
            Cam = np.array([px + np.cos(a) * d, h, pz + np.sin(a) * d])
        if tipo == "inserto_insecto":
            Cam = np.array([T[0] + np.cos(a) * d, h, T[2] + np.sin(a) * d])
        n = ruido(t * 0.9) * P["mano"]
        Cam = Cam + np.array([n[0] * 0.004, n[1] * 0.0025, n[2] * 0.004]) * (1.0 + 0.6 * k)
        yaw, pit = _mira(Cam, T)
        r = noise_r(t * 1.1) * P["mano"]
        yaw += r[0] * 0.0012 / max(k, 0.8)
        pit += r[1] * 0.0010 / max(k, 0.8) + P["pitch"]
        return Cam, yaw, pit, k, T

    def cam(t, W_, H_):
        Cam, yaw, pit, k, T = camara_estado(t)
        return world.Camera(W_, H_, k * W_, Cam, yaw, -pit)   # Camera.vh = H/2 - f·tan(pitch): su pitch positivo sube el horizonte (mira hacia abajo)

    def foco(t):
        Cam, yaw, pit, k, T = camara_estado(t)
        zc = (T[0] - Cam[0]) * np.sin(yaw) + (T[2] - Cam[2]) * np.cos(yaw)
        z_cuerpo = zc
        if P["foco"] == "planta":
            Cn, Hc = pos_animal()
            zan = (Cn[0] - Cam[0]) * np.sin(yaw) + (Cn[2] - Cam[2]) * np.cos(yaw)
            u = _ss((t / max(dur, 1e-3) - 0.55) / 0.35)
            return float(max(0.25, zc * (1 - u) + zan * u))
        return float(max(0.2, z_cuerpo))

    # --- limpieza de plantas: camino del animal, círculo de la cámara y «corredor» cámara→sujeto que se recalcula en cada cuadro
    base_q = []
    for sg in plan:
        if "ruta" in sg:
            for (x, z) in [inicio] + list(sg["ruta"]):
                base_q.append((x, z, 0.34))
    base_q.append((inicio[0], inicio[1], 0.46))

    def quitar_t(t):
        Cam, yaw, pit, k, T = camara_estado(float(t))
        out = list(base_q)
        C, Hc = pos_animal()
        out.append((float(C[0]), float(C[2]), 0.40))
        out.append(("alto", float(C[0]), float(C[2]), 1.1))                 # pequeño claro de bosque alrededor del animal
        if tipo == "inserto_insecto":
            out.append((Cam[0], Cam[2], 0.06))
            out.append(("alto", float(Cam[0]), float(Cam[2]), 1.6))
            out.append((Cam[0], Cam[2], Cam[0] + np.sin(yaw) * 40.0, Cam[2] + np.cos(yaw) * 40.0, 0.3, 7.0, "alto"))
            return out
        if tipo == "inserto_flora":
            out.append((Cam[0], Cam[2], 0.10))
            out.append(("alto", float(Cam[0]), float(Cam[2]), 1.8))
            out.append((Cam[0], Cam[2], Cam[0] + np.sin(yaw) * 40.0, Cam[2] + np.cos(yaw) * 40.0, 0.3, 7.0, "alto"))
            dx, dz = px - Cam[0], pz - Cam[2]
            dd = np.hypot(dx, dz) + 1e-9
            out.append((Cam[0], Cam[2], Cam[0] + dx * (1 - 0.30 / dd), Cam[2] + dz * (1 - 0.30 / dd), 0.05, 0.05))
            return out
        out.append((Cam[0], Cam[2], 0.12 if tipo == "primerisimo" else 0.26))
        out.append(("alto", float(Cam[0]), float(Cam[2]), 0.9))
        sujeto = np.array([C[0], C[2]]) if tipo not in ("primerisimo", "contrapicado") else np.array([Hc[0], Hc[2]])
        dist = float(np.hypot(sujeto[0] - Cam[0], sujeto[1] - Cam[2]))
        # corredor en forma de cono (≈ ±14°) cámara → animal: nada alto ni frondoso tapa al sujeto; los lados quedan con árboles (profundidad)
        out.append((Cam[0], Cam[2], sujeto[0], sujeto[1], 0.05, 0.14 + 0.26 * min(dist, 4.0) * (0.6 if tipo == "primerisimo" else 1.0)))
        return out
    # viento y empujes (plantas se apartan al paso del animal)
    def empujes(t):
        actor.avanzar(float(t) + LEAD)
        out = []
        for nombre in ("espina", "cabeza"):
            Cc = animal.d[nombre]["C"].mean(0)
            out.append((Cc[0], Cc[2], 0.16 if nombre == "espina" else 0.10, 0.9))
        return np.array(out, np.float64)

    # extras: efectos por evento
    def cam_fn(t):
        Cam, yaw, pit, k, T = camara_estado(float(t))
        return (Cam[0], Cam[1], Cam[2], yaw)
    efx = Efectos(ev, cam_fn, semilla, (px, pz), bioma, dur, macro=(tipo == "inserto_insecto")) if ev else None
    efx_ref[0] = efx

    def animals(t):
        actor.avanzar(float(t) + LEAD)
        out = [dict(z=_zc(animal, cam(t, W, H)), dibujar=animal.dibujar, sombras=animal.sombras)]
        if efx is not None:
            out += efx.extras(float(t))
        return out

    shot = dict(biome=bioma, cam=lambda t, W_, H_: cam(t, W_, H_), focus=foco, aperture=P["ap"], animals=animals, quitar_t=quitar_t, proteger=([kplanta] if kplanta is not None else None), empujes=empujes, dens=1.0, seed=semilla)
    meta = dict(tipo=tipo, sitio=sitio["id"], az=float(az), accion=plano["accion"], actor=actor, animal=animal, eventos_sonido=lambda: list(actor.eventos))
    return shot, meta


def _zc(animal, cam):
    C = animal.d["espina"]["C"].mean(0)
    return float(max(0.3, (C[0] - cam.pos[0]) * cam.s + (C[2] - cam.pos[2]) * cam.c))
