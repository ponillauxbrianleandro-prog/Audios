"""Graba varias tomas de la plantilla timestop en UNA corrida de Godot (Movie Maker): una toma por fotograma.
Uso (con el python del motor):  render.py OUT_DIR --views "nombre=cx,cy,cz>lx,ly,lz@fov;..." [--size 960x540] [--driver vulkan|opengl3]
                                          [--warm 3] [--mode=lab --assets=hero ...  (lo no reconocido se pasa al juego)]
Escribe OUT_DIR/<nombre>.png por cada toma. Los primeros `warm` fotogramas se descartan (SSAO, niebla y sombras se asientan)."""
import argparse
import shutil
import sys
import tempfile
from pathlib import Path

ENGINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ENGINE / "core"))
from kengine import godot  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--views", default="")   # vacío = una sola toma con la cámara de la escena (nombre «still»)
    ap.add_argument("--size", default="960x540")
    ap.add_argument("--driver", default="vulkan")
    ap.add_argument("--warm", type=int, default=3)
    ap.add_argument("--project", default=str(Path(__file__).resolve().parent))
    ap.add_argument("--verbose", action="store_true")
    a, rest = ap.parse_known_args()  # lo que no se reconoce va al juego (--mode=lab --assets=hero ...)
    a.user = [x for x in rest if x != "--user"]
    names = [v.split("=")[0] for v in a.views.split(";") if v] or ["still"]
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        info = godot.capture_frames(a.project, td, frames=a.warm + len(names), size=a.size, driver=a.driver,
                                    user_args=[f"--views={a.views}", f"--warm={a.warm}", *a.user], timeout=1500)
        pngs = sorted(Path(td).glob("frame*.png"))
        if len(pngs) < a.warm + len(names):
            print("FALLÓ:", info.get("log", "")[-800:])
            sys.exit(1)
        for nm, p in zip(names, pngs[a.warm - 1:a.warm - 1 + len(names)]):  # el PNG j muestra la toma j+1-warm
            shutil.copy(p, out / f"{nm}.png")
    print("OK", info.get("seconds"), "s", [str(out / f"{n}.png") for n in names])
    if a.verbose:
        print(info.get("log", ""))


if __name__ == "__main__":
    main()
