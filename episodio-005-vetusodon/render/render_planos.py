#!/usr/bin/env python3
"""Render por planos (reanudable): cada plano de planos.json → un .mkv intermedio 1080p/24 (x264 crf 22 (intermedio: el disco es justo; la entrega final se recodifica a <92 MB por parte)) en video/cache/v5/shots/.

  python render_planos.py [--workers 2] [--nice 19] [--solo 12,13,40-60] [--modo paisaje,libreta] [--rehacer]

* Cada plano lo renderiza entero un solo proceso (Pipeline propio) → escribe a .tmp y renombra al terminar (a prueba de cortes).
* El rango de cuadros de un plano es [round(t0·24), round(t0_siguiente·24)) para que la suma dé exactamente la duración total.
* ESTADO_RENDER.json (en la carpeta de shots) guarda progreso y tiempos para estimar lo que falta.
"""
import argparse
import json
import multiprocessing as mp
import os
import subprocess
import sys
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
SALIDA = AQUI.parent / "video" / "cache" / "v5" / "shots"
FPS = 24


def rangos(planos):
    ini = [round(p["t0"] * FPS) for p in planos]
    fin = ini[1:] + [round((planos[-1]["t0"] + planos[-1]["dur"]) * FPS)]
    return list(zip(ini, fin))


def ruta(i):
    return SALIDA / f"shot_{i:04d}.mkv"


def _abrir_ffmpeg(destino):
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "1920x1080", "-r", str(FPS), "-i", "-",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p", "-threads", "1", "-f", "matroska", str(destino)]
    return subprocess.Popen(cmd, stdin=subprocess.PIPE)


_P = None


def _trabajo(args):
    i, f0, f1, nice = args
    global _P
    try:
        os.nice(nice)
    except OSError:
        pass
    destino = ruta(i)
    tmp = destino.with_suffix(".tmp.mkv")
    t_ini = time.time()
    if destino.exists():
        return i, True, 0.0, 0, ""
    if tmp.exists() and time.time() - tmp.stat().st_mtime < 600:           # otro proceso lo está haciendo
        return i, True, 0.0, 0, ""
    try:
        if _P is None:
            from pipeline import Pipeline
            _P = Pipeline()
        pl = _P.planos[i]
        if os.environ.get("CRIATURA3D") and pl["modo"] in ("paisaje", "gag", "intro"):
            esperar_sprites(i)
        ff = _abrir_ffmpeg(tmp)
        for f in range(f0, f1):
            t = max(0.0, min(pl["dur"], f / FPS - pl["t0"]))
            img = _P.final(i, t)
            ff.stdin.write(img.tobytes())
        ff.stdin.close()
        ff.wait()
        if ff.returncode != 0:
            raise RuntimeError("ffmpeg falló")
        tmp.rename(destino)
        if os.environ.get("CRIATURA3D"):
            limpiar_sprites(i)
        return i, True, time.time() - t_ini, f1 - f0, ""
    except Exception as e:  # noqa: BLE001
        import traceback
        return i, False, time.time() - t_ini, f1 - f0, traceback.format_exc()[-600:]


def esperar_sprites(i, limite=6 * 3600):
    """El productor 3D (criatura_3d_cola.py) escribe spr/<plano>.ok al terminar los sprites de un plano; si no corre, se avisa y se sigue con el respaldo 2.5D."""
    import criatura_3d_cache as K3
    t0 = time.time()
    ok = K3.SPR / ("%04d.ok" % i)
    while not ok.exists():
        if time.time() - t0 > limite:
            return
        time.sleep(15)


def limpiar_sprites(i):
    import criatura_3d_cache as K3
    for f in K3.SPR.glob("%04d_*.npz" % i):
        f.unlink()
    ok = K3.SPR / ("%04d.ok" % i)
    if ok.exists():
        ok.unlink()


def parsear(sel):
    out = set()
    for tok in sel.split(","):
        if "-" in tok:
            a, b = tok.split("-")
            out.update(range(int(a), int(b) + 1))
        elif tok:
            out.add(int(tok))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--nice", type=int, default=19)
    ap.add_argument("--solo", default="")
    ap.add_argument("--modo", default="")
    ap.add_argument("--rehacer", action="store_true")
    ap.add_argument("--limite", type=int, default=0, help="procesa como mucho N planos (0 = todos)")
    ap.add_argument("--reverso", action="store_true", help="recorre los planos de atrás hacia adelante (para sumar un segundo lanzador)")
    a = ap.parse_args()
    SALIDA.mkdir(parents=True, exist_ok=True)
    planos = json.loads((AQUI / "planos.json").read_text())
    R = rangos(planos)
    sel = parsear(a.solo) if a.solo else set(range(len(planos)))
    modos = set(a.modo.split(",")) if a.modo else None
    cola = []
    for i, p in enumerate(planos):
        if i not in sel or (modos and p["modo"] not in modos):
            continue
        if ruta(i).exists() and not a.rehacer:
            continue
        cola.append((i, R[i][0], R[i][1], a.nice))
    if a.reverso:
        cola.reverse()
    if a.limite:
        cola = cola[:a.limite]
    total = sum(c[2] - c[1] for c in cola)
    print(f"{len(cola)} planos · {total} cuadros ({total / FPS / 60:.1f} min) · {a.workers} procesos", flush=True)
    estado_f = SALIDA / "ESTADO_RENDER.json"
    hechos, t0, cuadros = 0, time.time(), 0
    log = {}
    with mp.get_context("spawn").Pool(a.workers) as pool:
        for i, ok, dt, n, err in pool.imap_unordered(_trabajo, cola):
            hechos += 1
            cuadros += n if ok else 0
            log[i] = dict(ok=ok, seg=round(dt, 1), cuadros=n)
            el = time.time() - t0
            falta = (total - cuadros) * el / max(cuadros, 1)
            print(f"[{hechos}/{len(cola)}] plano {i} {'ok' if ok else 'ERROR'} {dt:.0f}s ({dt / max(n, 1):.2f} s/cuadro) · faltan ≈ {falta / 60:.0f} min{(' ' + err) if err else ''}", flush=True)
            estado_f.write_text(json.dumps(dict(hechos=hechos, de=len(cola), cuadros=cuadros, total=total, transcurrido=round(el), faltan_min=round(falta / 60), planos=log)))
    print("RENDER: COMPLETO" if all(v["ok"] for v in log.values()) else "RENDER: con errores", flush=True)


if __name__ == "__main__":
    main()
