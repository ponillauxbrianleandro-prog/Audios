#!/usr/bin/env python3
"""Productor de sprites 3D de animales (Cycles, entorno .venv_bpy): uno por animal y por cuadro PAR de cada plano de paisaje/gag.

  .venv_bpy/bin/python criatura_3d_cola.py contar [--solo 29,30-40]
  .venv_bpy/bin/python criatura_3d_cola.py producir [--desde 0] [--hasta 9999] [--adelante 25] [--espera]

`producir` recorre los planos en orden; salta los ya hechos (marca spr/<plano>.ok o shot_XXXX.mkv ya renderizado) y no se adelanta más de `--adelante` planos al
consumidor (render_planos), para no llenar el disco: `render_planos` borra los sprites de cada plano al terminarlo (ver `limpiar`).
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
FPS = 24
W, H = 1280, 720
SALIDA = AQUI.parent / "video" / "cache" / "v5" / "shots"


def rangos(planos):
    ini = [round(p["t0"] * FPS) for p in planos]
    fin = ini[1:] + [round((planos[-1]["t0"] + planos[-1]["dur"]) * FPS)]
    return list(zip(ini, fin))


def parsear(sel):
    out = set()
    for tok in sel.split(","):
        if "-" in tok:
            a, b = tok.split("-")
            out.update(range(int(a), int(b) + 1))
        elif tok:
            out.add(int(tok))
    return out


def cuadros_pares(pl, f0, f1):
    """Cuadros pares (índice global de 24 fps) que el consumidor puede pedir para este plano (incluye el último, que se congela en las transiciones)."""
    Fs = set()
    for f in range(f0, f1 + 1):
        t = max(0.0, min(pl["dur"], f / FPS - pl["t0"]))
        F = int(round((pl["t0"] + t) * FPS))
        Fs.add(F - (F % 2))
    return sorted(Fs)


def reclamar(lock):
    """Marca el plano como «en curso» con un archivo de bloqueo creado de forma atómica (contiene el pid). Un bloqueo cuyo proceso ya no existe, o de más de 40 min, se
    considera caído y se retoma (los cuadros ya hechos no se repiten). Devuelve False si otro productor vivo lo tiene."""
    for _ in range(2):
        try:
            fd = os.open(str(lock), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, str(os.getpid()).encode())
            os.close(fd)
            return True
        except FileExistsError:
            try:
                pid = int(lock.read_text() or 0)
                if pid == 0 and time.time() - lock.stat().st_mtime < 5:        # el otro acaba de crearlo y aún no escribió su pid
                    return False
                vivo = pid > 0 and pid != os.getpid()
                if vivo:
                    os.kill(pid, 0)
                if pid == os.getpid():
                    return True
                if vivo and time.time() - lock.stat().st_mtime < 2400:
                    return False
            except (ProcessLookupError, PermissionError):
                pass
            except (OSError, ValueError):
                pass
            lock.unlink(missing_ok=True)
    return False


def limpiar(i):
    import criatura_3d_cache as K3
    for f in K3.SPR.glob("%04d_*.npz" % i):
        f.unlink()
    ok = K3.SPR / ("%04d.ok" % i)
    if ok.exists():
        ok.unlink()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("modo", choices=["contar", "producir"])
    ap.add_argument("--solo", default="")
    ap.add_argument("--desde", type=int, default=0)
    ap.add_argument("--hasta", type=int, default=10 ** 6)
    ap.add_argument("--adelante", type=int, default=25)
    ap.add_argument("--espera", action="store_true", help="si no hay nada que hacer, espera (para dejarlo corriendo junto al consumidor)")
    a = ap.parse_args()
    import world
    import engine
    world.load()
    engine.setup()
    import escenario
    import criatura_3d as K
    import criatura_3d_cache as K3
    K3.SPR.mkdir(parents=True, exist_ok=True)
    planos = json.loads((AQUI / "planos.json").read_text())
    R = rangos(planos)
    sel = parsear(a.solo) if a.solo else set(range(a.desde, min(a.hasta, len(planos) - 1) + 1))
    cuenta = {"cerca": 0, "medio": 0, "lejos": 0, "vacio": 0}
    plan_cnt = {}
    EST = {"cerca": 9.0, "medio": 3.5, "lejos": 0.9}                 # s por sprite (estimación; se actualiza al medir)
    t_ini = time.time()
    hechos = 0
    for i in sorted(sel):
        pl = planos[i]
        if pl["modo"] not in ("paisaje", "gag", "intro"):
            continue
        ok = K3.SPR / ("%04d.ok" % i)
        if a.modo == "producir":
            if ok.exists() or (SALIDA / ("shot_%04d.mkv" % i)).exists():
                continue
            while True:                                                       # no adelantarse demasiado al consumidor
                pend = len(list(K3.SPR.glob("*.ok")))
                if pend < a.adelante:
                    break
                time.sleep(20)
            if not reclamar(K3.SPR / ("%04d.lock" % i)):                       # otro productor ya está con este plano
                continue
        sh = escenario.construir(pl)
        K.fijar_luz(sh)
        Fs = cuadros_pares(pl, *R[i])
        n_an = 0
        for Fe in Fs:
            t = max(0.0, min(pl["dur"], Fe / FPS - pl["t0"]))
            cam = sh["cam"](t, W, H)
            for k, an in enumerate(sh["animals"](t)):
                n_an = max(n_an, k + 1)
                spec = an["spec"]
                if a.modo == "contar":
                    c, r, rest, cid = spec.get("builder", K.C.build)(spec, **an["pose"])
                    Wd = K.mundo_esferas(c, an["heading"], an["pos"])
                    zc = (Wd - cam.pos)[:, 0] * cam.s + (Wd - cam.pos)[:, 2] * cam.c
                    z0 = float(np.median(zc))
                    if z0 < 0.45:
                        cuenta["vacio"] += 1
                        continue
                    px = cam.f * K.ANCHO_REF * spec["scale"] / z0
                    lod = "cerca" if px > K.SIZE_LOD[0] else ("medio" if px > K.SIZE_LOD[1] else "lejos")
                    cuenta[lod] += 1
                    plan_cnt[i] = plan_cnt.get(i, 0) + EST[lod]
                    continue
                f = K3.ruta(i, Fe, k)
                if f.exists():
                    continue
                s = K.sprite(spec, cam, an["pos"], an["heading"], an["pose"], t=t, ruta_tmp="/tmp/sprite3d_%d.exr" % os.getpid())
                if s is None:
                    np.savez_compressed(f, rgb=np.zeros((1, 1, 3), np.float16), a=np.zeros((1, 1), np.float16), x0=0.0, y0=0.0, anc=np.zeros(2), vacio=True)
                else:
                    np.savez_compressed(f, rgb=s["rgb"].astype(np.float16), a=s["a"].astype(np.float16), x0=s["x0"], y0=s["y0"], anc=np.array(s["anc"]), vacio=False)
        if a.modo == "producir":
            ok.write_text(json.dumps(dict(n=len(Fs), animales=n_an)))
            (K3.SPR / ("%04d.lock" % i)).unlink(missing_ok=True)
            hechos += 1
            medias = np.mean(esc_t) if (esc_t := [t for e in K._ESCENAS.values() for t in e.t_render]) else 0
            print("[%d] plano %d · %d cuadros pares · %d animales · medio %.1fs/sprite · %.0f min" % (hechos, i, len(Fs), n_an, medias, (time.time() - t_ini) / 60), flush=True)
    if a.modo == "contar":
        n = cuenta["cerca"] + cuenta["medio"] + cuenta["lejos"]
        h = sum(plan_cnt.values()) / 3600
        print("sprites:", cuenta, "· total", n, "· estimación %.1f h" % h)
        json.dump({str(k): round(v, 1) for k, v in plan_cnt.items()}, open(AQUI / "criatura3d_estimacion.json", "w"))
    else:
        print("PRODUCCION: COMPLETA", flush=True)


if __name__ == "__main__":
    main()
