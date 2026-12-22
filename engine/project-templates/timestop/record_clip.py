"""Graba el clip «tiempo detenido» (escena completa de t1_scene.gd) con Movie Maker de Godot y lo codifica a MP4.
Uso (python del motor):
  record_clip.py OUT.mp4 [--size 1920x1080] [--fps 30] [--seconds 8.6] [--warm 4] [--crf 18] [--audio pista.wav] [--keep DIR] [--rain=900]
Detalles que importan:
  * El PNG k de Movie Maker muestra el estado de la llamada _process nº k+1; el tiempo de la escena es t = max(nº − warm, 0)/fps.
    Se graban `warm` fotogramas extra a t = 0 (niebla volumétrica, SSAO y sombras se asientan) y se descartan menos uno,
    así el vídeo empieza en t = 0 ya asentado.
  * Todo es determinista: mismo proyecto + mismos argumentos = mismos fotogramas (la semilla del grano depende de t).
"""
import argparse
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

ENGINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ENGINE / "core"))
from kengine import godot  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--size", default="1920x1080")
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--seconds", type=float, default=8.6)
    ap.add_argument("--warm", type=int, default=4)
    ap.add_argument("--driver", default="vulkan")
    ap.add_argument("--audio", default="")
    ap.add_argument("--keep", default="")
    ap.add_argument("--crf", type=int, default=18)
    ap.add_argument("--project", default=str(Path(__file__).resolve().parent))
    a, rest = ap.parse_known_args()
    w, h = (int(x) for x in a.size.split("x"))
    n = int(round(a.seconds * a.fps)) + 1                      # incluye t = 0 y t = seconds
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    work = Path(a.keep) if a.keep else out.parent / (out.stem + "_frames")
    t0 = time.time()
    info = godot.capture_frames(a.project, work, frames=n + a.warm - 1, fps=a.fps, size=a.size, driver=a.driver,
                                user_args=["--mode=scene", "--clip=1", f"--warm={a.warm}", f"--fps={a.fps}", f"--height={h}", *rest],
                                timeout=6 * 3600)
    pngs = sorted(work.glob("frame*.png"))
    print("captura:", info["ok"], len(pngs), "PNG en", info["seconds"], "s", flush=True)
    if not info["ok"]:
        print(info.get("log", ""))
        sys.exit(1)
    # t = 0 está en el PNG de índice warm-1 (la llamada nº warm es la última con t = 0)
    first = a.warm - 1
    # Entrada «image2» con -framerate exacto. NO usar el demuxer «concat» con `duration 0.033333`: la base de tiempo de las imágenes (1/25)
    # redondea esas duraciones y, tras el filtro fps, se pierde un fotograma y se duplica el siguiente cada 6 (tirones; lo detectó align_check).
    cmd = ["ffmpeg", "-v", "error", "-y", "-framerate", str(a.fps), "-start_number", str(first), "-i", str(work / "frame%08d.png")]
    if a.audio:
        cmd += ["-i", a.audio, "-af", "apad"]          # el audio se rellena con silencio: manda la duración del vídeo (termina en negro)
    # RGB -> YUV con la matriz BT.709 y etiquetas coherentes (sin ellas muchos reproductores desplazan los colores)
    cmd += ["-frames:v", str(n), "-vf", "scale=out_color_matrix=bt709:out_range=tv:flags=lanczos,format=yuv420p", "-c:v", "libx264", "-preset", "slow",
            "-crf", str(a.crf), "-profile:v", "high", "-level", "4.1", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
            "-color_range", "tv", "-r", str(a.fps), "-movflags", "+faststart"]
    if a.audio:
        cmd += ["-c:a", "aac", "-b:a", "192k", "-shortest"]
    cmd.append(str(out))
    r = subprocess.run(cmd, capture_output=True, text=True)
    print("ffmpeg rc", r.returncode, r.stderr[-300:], flush=True)
    meta = {"video": out.name, "size": [w, h], "fps": a.fps, "frames": n, "seconds": a.seconds, "driver": a.driver, "godot": godot.version(),
            "user_args": rest, "audio": bool(a.audio), "capture_seconds": info["seconds"], "total_seconds": round(time.time() - t0, 1),
            "frame_dir": str(work), "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    out.with_suffix(".capture.json").write_text(json.dumps(meta, indent=2) + "\n")
    print(json.dumps(meta), flush=True)
    sys.exit(0 if r.returncode == 0 and out.exists() else 1)


if __name__ == "__main__":
    main()
