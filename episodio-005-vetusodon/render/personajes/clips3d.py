#!/usr/bin/env python3
"""Clips de la mascota 3D (Blender Cycles): el gag de suscripción (`gag_suscripcion.py`) y la animación de inicio (`anim_inicio.py`)
con el libro gordo de `mascota_3d.py` en lugar del sprite 2D. El guion de movimiento, el escenario, la sombra, el botón, la campana y el sonido
son los de siempre; solo se cambia de dónde sale el sprite.

Tres pasos, cada uno en su entorno (el guion necesita skia/PIL; el render, bpy):
  1) .venv_render/bin/python render/personajes/clips3d.py enumerar            → assets/mascota3d/clips/poses_clips.json (poses 3D únicas de los dos clips)
  2) .venv_bpy/bin/python    render/personajes/clips3d.py renderizar [N]      → assets/mascota3d/clips/<id>.png (RGBA, reanudable; N = hilos)
  3) .venv_render/bin/python render/personajes/clips3d.py componer gag|inicio SALIDA.mp4 [--frames A:B]

Sprite: lienzo de 1100×1040 px, apoyo del libro en el suelo en (550, 870), 880 px por metro en el plano del suelo, cámara de lente largo (110 mm).
"""
import hashlib
import json
import math
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
CARPETA = RAIZ / "assets" / "mascota3d" / "clips"
JSON_POSES = CARPETA / "poses_clips.json"

LIENZO = (1100, 1040)
ANCLA = (550.0, 870.0)
PX_POR_M = 880.0
FOCAL = 110.0
DIST = FOCAL / 36.0 * LIENZO[0] / PX_POR_M              # distancia a la que 1 m del plano del apoyo mide PX_POR_M píxeles
ELEV, AZ = 22.0, 32.0
sys.path.insert(0, str(AQUI))
import mascota_mapa as _MM                                # sin bpy: la misma constante que usa mascota_3d
ALT_CADERA = _MM.ALT_CADERA
CENTRO_BOCA_ABAJO = 0.150
SPLAY = (1.10, 1.16)
HIP = [(+0.255, -0.165), (+0.255, +0.165), (-0.255, -0.165), (-0.255, +0.165)]
AIRE = [(0.26, -0.20, -0.30), (0.28, 0.17, -0.27), (-0.22, -0.19, -0.26), (-0.24, 0.20, -0.29)]       # patas recogidas al saltar


# ------------------------------------------------------------------------------------------------ 2D (clave del guion) → pose 3D
def _r(x, n=2):
    return round(float(x), n)


def pose3d(key, flipx):
    """key: tupla de pares de `gag_suscripcion._key` (más `rx`, giro sobre el eje largo, y `boca`, que agrega el guion). Devuelve la pose de `mascota_3d.POSE0`."""
    p = dict(key)
    sq = p.get("squash", 1.0)
    sq = float(sq[1] if isinstance(sq, (tuple, list)) else sq)
    sq = min(max(sq, 0.6), 1.4)
    rx = float(p.get("rx", 0.0))
    inv = (1 - math.cos(math.radians(rx))) / 2.0                          # 0 de pie · 1 patas arriba
    hc = ALT_CADERA * (1 - inv) + CENTRO_BOCA_ABAJO * inv
    lx, ly = p.get("look", (-0.9, 0.0))
    yaw0 = 0.0 if flipx else 180.0                                        # giro real al irse hacia la derecha (no un espejo: la mano «3» no se invierte)
    yaw = yaw0 - (-18.0 if flipx else 18.0) * (lx + 0.9)                  # la cabeza gira hacia donde mira
    tilt = float(p.get("tilt", 0.0))
    bob = float(p.get("bob", 0.0))                                        # px (negativo = sube)
    P = dict(
        pos=(0.0, 0.0, _r(hc - ALT_CADERA - bob / PX_POR_M, 3)),
        rot=(_r(rx, 1), _r(tilt + 4.0 * ly, 1), _r(yaw, 1)),
        squash=(_r(1 / math.sqrt(sq), 3), _r(1 / math.sqrt(sq), 3), _r(sq, 3)),
        boca=_r(p.get("boca", 0.0)),
        parpadeo=_r(p.get("blink", 0.0)),
        mirada=(_r(max(-1.0, min(1.0, (lx + 0.9) * 0.8))), _r(max(-1.0, min(1.0, -ly)))),
        cam=(ELEV, -AZ if not flipx else AZ, DIST, FOCAL),                 # siempre desde el lado de la cabeza (se ven los ojos); al irse hacia la derecha el libro da media vuelta
        tgt=(0.0, 0.0, 0.0),
        shift=(0.0, _r((ANCLA[1] - LIENZO[1] / 2) / LIENZO[0], 4)),
    )
    if p.get("mad"):
        P["cejas"] = -1.0
        P["parpadeo"] = max(P["parpadeo"], 0.30)
    leg = p.get("leg")
    spread = float(p.get("spread", 0.0))
    if rx > 90.0 and leg is not None:                                     # patas arriba: patalea con la fase del guion
        ph = 2 * math.pi * float(leg)
        P["patas_local"] = [(_r(bx * -0.2 + 0.20 * math.sin(ph + off), 3), _r(by * 1.1, 3), _r(-0.27 + 0.13 * math.sin(ph + off + 1.0) * (1 if k % 2 == 0 else -1), 3))
                            for k, ((bx, by, _bz), off) in enumerate(zip(AIRE, (0.0, 2.0, 4.0, 1.0)))]
    elif spread > 0.04:                                                   # patas abiertas / recogidas en el salto y la caída
        rest = [(hx * SPLAY[0], hy * SPLAY[1], -(ALT_CADERA - 0.056)) for hx, hy in HIP]
        P["patas_local"] = [tuple(_r(a + (b - a) * spread, 3) for a, b in zip(r, q)) for r, q in zip(rest, AIRE)]
    elif leg is not None:
        P["fase"] = _r(float(leg), 3)
        P["paso"], P["alzada"] = 0.17, 0.085
    return P


def id_pose(P):
    return hashlib.md5(json.dumps(P, sort_keys=True).encode()).hexdigest()[:14]


# ------------------------------------------------------------------------------------------------ guion: el estado del gag con el giro como pose 3D
def _parchear_guion(G):
    """Ajusta `gag_suscripcion` (y por tanto `anim_inicio`, que lo usa) para componer con los sprites 3D."""
    from functools import lru_cache
    from PIL import Image
    est0 = G.estado

    def estado3d(t):
        s = est0(t)
        pose = dict(s["pose"])
        r = s["roll"]
        if r is not None:                                                  # el giro sobre el eje largo ahora es real (antes se aplastaba el sprite)
            a, k = r
            pose["rx"] = 180.0 * k if a == 0 else (180.0 if a == 1 else 180.0 * (1.0 - k))
            s["roll"] = None
        if s.get("guau", 0.0) > 0.05:
            pose["boca"] = s["guau"]
        pose.pop("flip", None)
        s["pose"] = pose
        return s
    G.estado = estado3d
    G.FOOT_CANVAS_Y = ANCLA[1] / G.SC

    @lru_cache(maxsize=160)
    def sprite(pose_key, flipx):
        f = CARPETA / (id_pose(pose3d(pose_key, flipx)) + ".png")
        if not f.exists():
            raise FileNotFoundError("falta el sprite 3D %s (correr el paso 2 'renderizar')" % f.name)
        return Image.open(f).convert("RGBA")
    G._sprite = sprite
    orig_init = G._init

    def init():                                                            # sin el sprite 2D: solo el fondo y la hoja
        from PIL import Image as _I
        G._BG = _I.fromarray(G.fondo(), "RGB").convert("RGBA")
        G._HOJA = G.MA.hoja_grande(330, 440)
    G._init = init
    return orig_init


def enumerar():
    sys.path.insert(0, str(AQUI.parent))
    import gag_suscripcion as G
    import anim_inicio as AI
    _parchear_guion(G)
    out = {}
    cuenta = {}
    for tag, mod, n in (("gag", G, int(G.DUR * G.FPS)), ("inicio", AI, int(AI.DUR * AI.FPS))):
        usados = set()
        for i in range(n):
            t = i / G.FPS
            s = mod.estado(t) if mod is AI else G.estado(t)
            pose = dict(s["pose"])
            k = G._key(pose)
            flip = bool(s.get("flipx", False))
            P = pose3d(k, flip)
            ident = id_pose(P)
            out[ident] = P
            usados.add(ident)
        cuenta[tag] = (n, len(usados))
    CARPETA.mkdir(parents=True, exist_ok=True)
    JSON_POSES.write_text(json.dumps(out))
    print("cuadros / poses únicas:", cuenta, "| total único:", len(out))


# ------------------------------------------------------------------------------------------------ render (bpy)
def renderizar(hilos=4, muestras=24):
    import time
    sys.path.insert(0, str(AQUI))
    import mascota_3d as M3
    poses = json.loads(JSON_POSES.read_text())
    pend = [(k, v) for k, v in poses.items() if not (CARPETA / (k + ".png")).exists()]
    print("sprites: %d en total, %d por renderizar (%d hilos, %d muestras)" % (len(poses), len(pend), hilos, muestras), flush=True)
    if not pend:
        return
    m = M3.Mascota(px=LIENZO[0], muestras=muestras, sombra=False, hilos=hilos, res=LIENZO)
    t0 = time.time()
    for n, (k, P) in enumerate(pend):
        tmp = CARPETA / (k + ".tmp.png")
        m.render(P, tmp)
        tmp.rename(CARPETA / (k + ".png"))
        if n % 10 == 0 or n == len(pend) - 1:
            dt = (time.time() - t0) / (n + 1)
            print("%d/%d  %.1f s/sprite  faltan ~%.0f min" % (n + 1, len(pend), dt, dt * (len(pend) - n - 1) / 60), flush=True)


# ------------------------------------------------------------------------------------------------ composición (1080p, 24 fps)
def componer(que, salida, extra):
    sys.path.insert(0, str(AQUI.parent))
    import gag_suscripcion as G
    import anim_inicio as AI
    _parchear_guion(G)
    sys.argv = [sys.argv[0], salida] + extra
    (G if que == "gag" else AI).main()


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["enumerar"]:
        enumerar()
    elif a[:1] == ["renderizar"]:
        renderizar(int(a[1]) if len(a) > 1 else 4)
    elif a[:1] == ["componer"] and len(a) >= 3:
        componer(a[1], a[2], a[3:])
    else:
        print(__doc__)
