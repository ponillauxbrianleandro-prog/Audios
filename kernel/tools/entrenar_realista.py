"""Entrena la escena realista con referencia decreciente (`learning/desvanecido.py`): luces, colores, pelo y revelado.
    python tools/entrenar_realista.py ESCENA.json REFERENCIA.jpg SALIDA_DIR [--siempre 300 --por-tramo 40]
Escribe SALIDA_DIR/aprendido.json (la escena entrenada: con ella se dibuja SIN la referencia), punto de control e imagen final."""
import argparse
import copy
import hashlib
import json
import sys
import time
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from kernel_ai.learning import desvanecido as D          # noqa: E402
from kernel_ai.pro3d import realista as R                # noqa: E402

COLORES = {"piel": 16, "labio": 16, "pelo": 16, "pelo_luz": 18, "vestido": 14, "cuello": 16, "pared": 12, "azulejo": 14, "acero": 18, "marco": 18, "loza": 16}
LUCES = {"principal": (500, 0, 8000), "contra": (350, 0, 6000), "relleno": (150, 0, 3000), "fondo": (350, 0, 6000), "ambiente": (0.12, 0, 2), "haz_energia": (180, 0, 4000), "exposicion": (0.15, -1.5, 1.5)}


def perillas(escena: dict) -> list:
    out = [D.Perilla(f"luz.{k}", p, a, b) for k, (p, a, b) in LUCES.items()]
    out += [D.Perilla(f"material.{k}#{c}", p, 0, 255) for k, p in COLORES.items() for c in range(3)]
    out += [D.Perilla(f"luz.{k}#{c}", 18, 0, 255) for k in ("principal_color", "relleno_color", "fondo_color", "haz_color") for c in range(3)]
    for k in ("desde", "hasta"):
        out += [D.Perilla(f"luz.haz.{k}.{i}", 18, -200, 700) for i in (0, 1)]
    out += [D.Perilla("luz.haz.ancho", 0.35, 0.2, 5), D.Perilla("luz.haz.alto", 1.0, 0.5, 14), D.Perilla("luz.haz.giro", 9, -90, 180),
            D.Perilla("linea_del_pelo", 0.06, 0.4, 0.95, 0.62), D.Perilla("volumen_pelo", 0.03, 0.0, 0.25, 0.10), D.Perilla("raya_x", 0.1, -0.5, 0.6, 0.25)]
    out += [D.Perilla(f"grado.ganancia.{c}", 0.07, 0.4, 2.0) for c in range(3)] + [D.Perilla(f"grado.gamma.{c}", 0.09, 0.4, 2.2) for c in range(3)]
    out += [D.Perilla(f"grado.negro.{c}", 0.015, -0.2, 0.2) for c in range(3)] + [D.Perilla("grado.vineta", 0.1, 0.0, 1.0)]
    return out


class Taller:
    """Dibuja una escena. No conoce la referencia. El revelado no obliga a renderizar de nuevo."""

    def __init__(self, escena: dict, carpeta: Path, escala: float, muestras: int):
        self.carpeta, self.escala, self.muestras = carpeta, escala, muestras
        self.ajuste = R.preparar(escena)[2]
        self.cache: dict = {}

    def __call__(self, escena: dict) -> Image.Image:
        base = {k: v for k, v in escena.items() if k != "grado"}
        clave = hashlib.sha1(json.dumps(base, sort_keys=True).encode()).hexdigest()
        if clave not in self.cache:
            datos, s, _ = R.preparar(base, ajuste=self.ajuste)
            s["escala"], s["muestras"] = self.escala, self.muestras
            out = R.renderizar(datos, s, self.carpeta / "intento.png")
            with Image.open(out) as im:
                self.cache = {**dict(list(self.cache.items())[-8:]), clave: im.convert("RGB")}
        return R.graduar(self.cache[clave], escena.get("grado"))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("escena")
    ap.add_argument("referencia")
    ap.add_argument("salida")
    ap.add_argument("--siempre", type=int, default=300)
    ap.add_argument("--por-tramo", type=int, default=40)
    ap.add_argument("--escala", type=float, default=0.5)
    ap.add_argument("--muestras", type=int, default=12)
    ap.add_argument("--semilla", type=int, default=0)
    a = ap.parse_args()
    out = Path(a.salida)
    out.mkdir(parents=True, exist_ok=True)
    escena = json.loads(Path(a.escena).read_text(encoding="utf-8"))
    escena.setdefault("grado", {"ganancia": [1.0, 1.0, 1.0], "gamma": [1.0, 1.0, 1.0], "negro": [0.0, 0.0, 0.0], "vineta": 0.0})
    with Image.open(a.referencia) as im:
        jurado = D.Jurado(im, {(395, 15, 475, 110): 5.0, (340, 40, 425, 200): 3.0, (330, 100, 540, 408): 2.0})
    taller = Taller(escena, out, a.escala, a.muestras)
    t0 = time.time()

    def aviso(h):
        if h[0] % 20 == 0:
            print(f"intento {h[0]} · consultas {h[1]} · error {h[2]} · {h[3]} · {time.time() - t0:.0f} s", flush=True)

    r = D.entrenar(escena, perillas(escena), taller, jurado, siempre=a.siempre, por_tramo=a.por_tramo, semilla=a.semilla, guardar=out / "punto_de_control.json", aviso=aviso)
    (out / "aprendido.json").write_text(json.dumps(r["escena"], ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "curva.json").write_text(json.dumps({k: r[k] for k in ("historia", "error_inicial", "error_final", "consultas")}), encoding="utf-8")
    datos, s, _ = R.preparar(r["escena"], ajuste=taller.ajuste)
    s["muestras"] = 64
    R.renderizar(datos, s, out / "final.png")
    print("error", r["error_inicial"], "->", r["error_final"], "con", r["consultas"], "consultas")


if __name__ == "__main__":
    main()
