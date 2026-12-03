#!/usr/bin/env python3
"""Ensamblado final: planos intermedios + mezcla → N partes .mp4 (cada una < 95 MB) + unir.sh + .srt aparte.

  python ensamblar_v5.py [--audio ../video/audio/vetusodon_v11.wav] [--partes 5] [--total-mb 400] [--tope-mb 92]
                         [--preset medium] [--filtro hqdn3d=1.2:1.2:4:4] [--tune grain] [--solo 2,3] [--verificar] [--muestra 30]

* Los cortes caen en inicios de escena (preferentemente de capítulo) cerca de D/N; el audio de cada parte se recorta al cuadro exacto.
* Cada parte: x264 2 pasadas a la tasa que da `total-mb` en total; si una parte supera `tope-mb` se recodifica con −8 % de tasa.
* `unir.sh` (Linux/Mac) y `unir.bat` (Windows) concatenan sin recodificar:  ffmpeg -f concat -safe 0 -i partes.txt -c copy vetusodon_completo.mp4
* El .srt NO se quema: se entrega aparte (completo y por parte).
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import render_planos as RP  # noqa: E402

RAIZ = AQUI.parent
SHOTS = RP.SALIDA
FPS = 24
SALIDA = RAIZ / "video" / "entrega_v5"
CAPITULOS = {"04", "08", "11", "17", "25", "28", "33"}


def sh(cmd, **kw):
    return subprocess.run(cmd, check=True, **kw)


def dur(ruta):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(ruta)]).decode().strip())


def cuadros(ruta):
    out = subprocess.check_output(["ffprobe", "-v", "error", "-count_packets", "-select_streams", "v:0", "-show_entries", "stream=nb_read_packets", "-of", "csv=p=0", str(ruta)]).decode().strip()
    return int(out.split(",")[0])


def cortes(planos, n):
    """Índices de plano donde empieza cada parte (la 1ª en 0)."""
    total = round((planos[-1]["t0"] + planos[-1]["dur"]) * FPS) / FPS
    inicios = [(i, planos[i]["t0"], planos[i]["esc"]) for i in range(len(planos)) if i == 0 or planos[i]["esc"] != planos[i - 1]["esc"]]
    elegidos = [0]
    for k in range(1, n):
        objetivo = k * total / n
        mejor = min((c for c in inicios if c[0] > elegidos[-1]), key=lambda c: abs(c[1] - objetivo) - (35.0 if c[2] in CAPITULOS else 0.0))
        elegidos.append(mejor[0])
    return elegidos, total


def codificar(lista, audio, t0, d, kbps, destino, preset, filtro, tune, tag):
    vf = ["-vf", filtro] if filtro else []
    tn = ["-tune", tune] if tune else []
    base = ["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lista), "-ss", f"{t0:.4f}", "-t", f"{d:.4f}", "-i", str(audio)]
    v = ["-c:v", "libx264", "-preset", preset, "-b:v", f"{kbps}k", "-maxrate", f"{int(kbps * 2.2)}k", "-bufsize", f"{int(kbps * 4)}k", "-profile:v", "high", "-level", "4.2",
         "-g", "48", "-keyint_min", "24", "-bf", "3", "-pix_fmt", "yuv420p", "-r", str(FPS)] + vf + tn
    log = str(SALIDA / f"x264_{tag}")
    sh(base + ["-map", "0:v:0"] + v + ["-an", "-pass", "1", "-passlogfile", log, "-f", "null", "/dev/null"])
    sh(base + ["-map", "0:v:0", "-map", "1:a:0"] + v + ["-pass", "2", "-passlogfile", log, "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2",
                                                         "-t", f"{d:.4f}", "-movflags", "+faststart", str(destino)])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--audio", default=str(RAIZ / "video" / "audio" / "vetusodon_v11.wav"))
    ap.add_argument("--partes", type=int, default=5)
    ap.add_argument("--total-mb", type=float, default=400.0)
    ap.add_argument("--tope-mb", type=float, default=92.0)
    ap.add_argument("--preset", default="medium")
    ap.add_argument("--filtro", default="")
    ap.add_argument("--tune", default="")
    ap.add_argument("--solo", default="", help="partes a (re)hacer, p. ej. 2,3")
    ap.add_argument("--verificar", action="store_true", help="solo comprobar que están todos los planos y sus cuadros")
    ap.add_argument("--muestra", type=float, default=0.0, help="codifica solo N segundos de la parte 1 (para medir tamaño/calidad)")
    a = ap.parse_args()
    planos = json.loads((AQUI / "planos.json").read_text())
    R = RP.rangos(planos)
    falta = [i for i in range(len(planos)) if not RP.ruta(i).exists()]
    if falta:
        sys.exit(f"faltan {len(falta)} planos: {falta[:12]}…")
    if a.verificar:
        malos = []
        for i in range(len(planos)):
            n = cuadros(RP.ruta(i))
            if n != R[i][1] - R[i][0]:
                malos.append((i, n, R[i][1] - R[i][0]))
        print("planos con cuadros distintos:", malos or "ninguno")
        return
    SALIDA.mkdir(parents=True, exist_ok=True)
    cs, total = cortes(planos, a.partes)
    fin = cs[1:] + [len(planos)]
    D_audio = dur(a.audio)
    print(f"video {total:.2f} s · audio {D_audio:.2f} s · cortes en planos {cs}")
    kbps = int((a.total_mb * 8 * 1024 * 1024 / total - 128000) / 1000)
    print(f"tasa de video objetivo {kbps} kb/s (≈ {a.total_mb:.0f} MB en total)")
    solo = {int(x) for x in a.solo.split(",") if x}
    partes = []
    for k, (i0, i1) in enumerate(zip(cs, fin), 1):
        t0 = R[i0][0] / FPS
        t1 = R[i1 - 1][1] / FPS
        d = t1 - t0
        lista = SALIDA / f"lista_parte{k}.txt"
        lista.write_text("".join(f"file '{RP.ruta(i).resolve()}'\n" for i in range(i0, i1)))
        destino = SALIDA / f"vetusodon_parte{k}.mp4"
        partes.append(dict(parte=k, t0=round(t0, 3), dur=round(d, 3), planos=[i0, i1 - 1], archivo=destino.name))
        if (solo and k not in solo) or (a.muestra and k != 1):
            continue
        if a.muestra:
            d = min(d, a.muestra)
            destino = SALIDA / "muestra.mp4"
        kb = kbps
        for intento in range(4):
            print(f"parte {k}: {t0:.1f}–{t1:.1f} s ({d:.0f} s) a {kb} kb/s…", flush=True)
            codificar(lista, a.audio, t0, d, kb, destino, a.preset, a.filtro, a.tune, f"p{k}")
            mb = destino.stat().st_size / 1e6
            print(f"   → {mb:.1f} MB", flush=True)
            if a.muestra or mb <= a.tope_mb:
                break
            kb = int(kb * 0.92)
    if a.muestra:
        return
    (SALIDA / "partes.json").write_text(json.dumps(partes, indent=1))
    # lista de unión + scripts
    (SALIDA / "partes.txt").write_text("".join(f"file '{p['archivo']}'\n" for p in partes))
    (SALIDA / "unir.sh").write_text("#!/bin/bash\n# Une las partes en un solo video SIN recodificar (hace falta ffmpeg).\ncd \"$(dirname \"$0\")\"\n"
                                    "ffmpeg -y -f concat -safe 0 -i partes.txt -c copy -movflags +faststart vetusodon_completo.mp4 && echo 'Listo: vetusodon_completo.mp4'\n")
    (SALIDA / "unir.sh").chmod(0o755)
    (SALIDA / "unir.bat").write_text("@echo off\r\ncd /d %~dp0\r\nffmpeg -y -f concat -safe 0 -i partes.txt -c copy -movflags +faststart vetusodon_completo.mp4\r\necho Listo: vetusodon_completo.mp4\r\n")
    py = sys.executable
    sh([py, str(AQUI / "srt_v5.py"), str(SALIDA / "vetusodon.srt"), "--cortes", ",".join(str(p["t0"]) for p in partes), "--total", f"{total:.3f}"])
    tam = [(SALIDA / p["archivo"]).stat().st_size / 1e6 for p in partes if (SALIDA / p["archivo"]).exists()]
    print("tamaños (MB):", [round(x, 1) for x in tam], "· total", round(sum(tam), 1))
    print("ENSAMBLADO: COMPLETO" if all(x < 95 for x in tam) and len(tam) == len(partes) else "ENSAMBLADO: REVISAR TAMAÑOS")


if __name__ == "__main__":
    main()
