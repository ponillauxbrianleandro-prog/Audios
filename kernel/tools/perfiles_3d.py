#!/usr/bin/env python3
"""Mide los constructores de 3D de CUERPO contra mallas humanas reales y escribe la evidencia reproducible (arnés: `kernel_ai/character/solid/verdad.py`; nota: `docs/RONDA2_PADRE.md` §3.g y §3.h).

    python tools/perfiles_3d.py SALIDA [--solo inflado antropometrico ...] [--sin-hoja] [--rapido]

SALIDA/perfiles_medidos.json        por constructor: IoU de costado (90, 60, 45 y 30°) en los 4 cuerpos que el perfil no vio, grosor modelo ÷ real por estación y por altura (con los peores tramos),
                                    control de cabeza grande y, sobre la vaquera y el soldado de `tests/fixtures/refs_usuario/`, la guarda de plausibilidad (violaciones, piezas con proporciones humanas).
SALIDA/hoja_dibujos_perfiles.png    el costado (0°, 45°, 90°) de esos dos dibujos con cada constructor.

Constructores: `inflado` (la línea de base), `antropometrico` (el perfil del chat «Réplica»: `capas.construir(..., perfil="antropometrico")`), `relativo_sin_franja_ni_cotas` y `relativo_con_franja_y_cotas`
(el perfil medido en la malla, sin y con la guarda de plausibilidad) y `control_plano` (el MISMO 3D sin grosor: un constructor que TIENE que sacar mal en el costado; no va en la lista por defecto).
`--rapido` mide solo 2 cuerpos y una cabeza grande (para ver si anda; no es la evidencia).

Qué NO dice: si un dibujo se parece a su costado real (no se conoce); solo si la forma es plausible. La malla es una (MakeHuman, CC0): ver los límites en `verdad.py`."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np                                            # noqa: E402
from PIL import Image, ImageDraw                              # noqa: E402

from kernel_ai.character import mesh3d                        # noqa: E402
from kernel_ai.character.replica import seer                  # noqa: E402
from kernel_ai.character.solid import capas, verdad as VD     # noqa: E402

REFS = ROOT / "tests" / "fixtures" / "refs_usuario"
DIBUJOS = {"vaquera": "img1_pixel_vaquera.jpg", "soldado": "img3_pixel_soldado_logo.jpg"}
NO_VISTOS = ("hombre_flaco", "hombre_robusto", "mujer_flaca", "mujer_robusta")
POR_DEFECTO = ("inflado", "antropometrico", "relativo_sin_franja_ni_cotas", "relativo_con_franja_y_cotas")


def _plano(seen):
    m, ex = VD.inflado(seen)
    return VD.aplanar(m), ex


def constructores() -> dict:
    """{nombre: `construir(seen) -> (Model, ex)`}. El perfil relativo se mide en la malla (hombre y mujer de peso medio)."""
    rel = VD.perfil_relativo()
    return {
        "inflado": VD.inflado,
        "antropometrico": lambda s: capas.construir(s, perfil="antropometrico"),
        "relativo_sin_franja_ni_cotas": VD.con_perfil(rel, acotar=False),
        "relativo_con_franja_y_cotas": VD.con_perfil(rel),
        "control_plano": _plano,
    }


def dibujos() -> dict:
    """La vaquera y el soldado de las referencias del usuario, vistos por `seer` (lo que recibe `capas.construir`)."""
    def abrir(f):
        with Image.open(REFS / f) as im:
            return np.asarray(im.convert("RGB"))
    return {n: seer.see(abrir(f)) for n, f in DIBUJOS.items()}


def _git(*args) -> str:
    try:
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, timeout=30).stdout.strip()
    except Exception:                                         # sin git (carpeta suelta): se dice «desconocido», no se inventa
        return ""


def _tomar(modelo, ex, seen, yaw: float):
    W, H = seen.size
    T = capas.matrices(modelo, capas.pose_relativa(modelo, {}), ex)
    rgb, al = mesh3d.render(modelo, T, size=(int(W * 1.3), H), offset=(W * 0.15, 0), yaw=float(yaw), mode="3d2d", supersample=2)
    im = np.asarray(rgb)
    if im.dtype != np.uint8:
        im = (np.clip(im, 0, 1) * 255).astype(np.uint8)
    if im.ndim == 2:
        im = np.stack([im] * 3, -1)
    a = np.asarray(al) > 0.5
    return np.where(a[..., None], im[..., :3], 255).astype(np.uint8), a


def hoja_dibujos(destino, constructores_: dict, nombres, dibujos_: dict, yaws=(0, 45, 90), alto_fila: int = 520) -> Path:
    """Una fila por dibujo y constructor, una columna por ángulo; todas las vistas de un dibujo comparten el recorte para que se pueda comparar el grosor a ojo."""
    filas = []
    for dib, seen in dibujos_.items():
        mods = {n: constructores_[n](seen) for n in nombres}
        vistas = {(n, y): _tomar(mods[n][0], mods[n][1], seen, y) for n in nombres for y in yaws}
        union = np.zeros_like(next(iter(vistas.values()))[1])
        for _, al in vistas.values():
            union |= al
        ys, _xs = np.nonzero(union)
        y0, y1 = max(0, ys.min() - 3), ys.max() + 4
        ancho = int(1.15 * (ys.max() - ys.min())) // 2 * 2
        for n in nombres:
            fila = []
            for y in yaws:
                im, al = vistas[(n, y)]
                cols = np.nonzero(al.any(0))[0]
                cx = int(cols.mean()) if len(cols) else im.shape[1] // 2
                x0 = max(0, min(im.shape[1] - ancho, cx - ancho // 2))
                fila.append(im[y0:y1, x0:x0 + ancho])
            fila = np.concatenate(fila, 1)
            esc = max(1, int(alto_fila / fila.shape[0]))
            pil = Image.fromarray(fila).resize((fila.shape[1] * esc, fila.shape[0] * esc), Image.NEAREST)
            tit = Image.new("RGB", (pil.width, 18), "white")
            ImageDraw.Draw(tit).text((4, 3), f"{dib} - {n} - yaw {', '.join(str(y) for y in yaws)}", fill=(0, 0, 0))
            filas.append(np.concatenate([np.asarray(tit), np.asarray(pil)], 0))
    W = max(f.shape[1] for f in filas)
    filas = [np.pad(f, ((0, 0), (0, W - f.shape[1]), (0, 0)), constant_values=255) for f in filas]
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.concatenate(filas, 0)).save(destino)
    return destino


def medir(salida, *, solo=POR_DEFECTO, cuerpos=VD.CUERPOS, no_vistos=NO_VISTOS, cabezas=(1.8, 2.4), con_hoja: bool = True, yaws_hoja=(0, 45, 90)) -> dict:
    """Mide cada constructor de `solo` y escribe `perfiles_medidos.json` (+ la hoja) en `salida`. -> el diccionario escrito."""
    salida = Path(salida)
    salida.mkdir(parents=True, exist_ok=True)
    todos = constructores()
    faltan = [n for n in solo if n not in todos]
    if faltan:
        raise SystemExit(f"constructor desconocido: {faltan}; los hay: {list(todos)}")
    sus = dibujos()
    doc = {"commit_medido": _git("rev-parse", "--short", "HEAD") or "desconocido",
           "solido_con_cambios_sin_confirmar": bool(_git("status", "--porcelain", "--", "kernel_ai/character/solid")),
           "que_es": "Medida con `verdad.medir_un_perfil` de los constructores de 3D de cuerpo contra mallas humanas reales (MakeHuman, CC0): IoU de la silueta de costado a ángulos que el 3D no usó, grosor de costado por "
                     "estación y por altura, control de cabeza grande y guarda de plausibilidad sobre los dibujos de las referencias. NO dice si un dibujo se parece a su costado real (no se conoce). Se regenera con "
                     "`python tools/perfiles_3d.py SALIDA` (ver el encabezado del script).",
           "fuente_de_la_malla": VD.FUENTE, "cuerpos": list(cuerpos), "no_vistos": [c for c in no_vistos if c in cuerpos],
           "constructores": {n: VD.medir_un_perfil(todos[n], etiqueta=n, cuerpos=cuerpos, no_vistos=no_vistos, dibujos=sus, cabezas=cabezas) for n in solo}}
    (salida / "perfiles_medidos.json").write_text(json.dumps(doc, indent=1, ensure_ascii=False), encoding="utf-8")
    if con_hoja:
        hoja_dibujos(salida / "hoja_dibujos_perfiles.png", todos, list(solo), sus, yaws=yaws_hoja)
    return doc


def resumen(doc: dict) -> str:
    """Las cifras que se pasan por chat: IoU de costado en los no vistos, error de grosor por altura y el IoU a 90° con la cabeza más grande que se probó."""
    primero = next(iter(doc["constructores"].values()))
    k = max(primero.get("cabeza_grande_en_hombre_robusto", {"1.0": 0}), key=float)
    filas = [f"commit {doc['commit_medido']}{' (con cambios sin confirmar en solid/)' if doc['solido_con_cambios_sin_confirmar'] else ''} · no vistos: {', '.join(doc['no_vistos'])}",
             f"{'constructor':32s} {'IoU 90':>7s} {'60':>6s} {'45':>6s} {'30':>6s}  {'error de grosor por altura':>26s}  {'IoU 90 con cabeza x' + k:>24s}"]
    for n, r in doc["constructores"].items():
        i = r["iou_media_en_no_vistos"]
        cg = r.get("cabeza_grande_en_hombre_robusto", {})
        grande = f"{cg[k]['iou_90']:24.3f}" if k in cg else f"{'-':>24s}"
        filas.append(f"{n:32s} {i['90']:7.3f} {i['60']:6.3f} {i['45']:6.3f} {i['30']:6.3f}  {r['error_medio_por_altura']:26.3f}  {grande}")
    return "\n".join(filas)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("salida", help="carpeta donde se escribe perfiles_medidos.json y la hoja")
    ap.add_argument("--solo", nargs="+", default=list(POR_DEFECTO), help="constructores a medir (por defecto, los cuatro de la evidencia; `control_plano` es el control negativo)")
    ap.add_argument("--sin-hoja", action="store_true", help="no dibuja la hoja de dibujos")
    ap.add_argument("--rapido", action="store_true", help="2 cuerpos y una cabeza grande: solo para ver que anda")
    a = ap.parse_args(argv)
    kw = dict(cuerpos=("hombre_robusto", "mujer_robusta"), no_vistos=("mujer_robusta",), cabezas=(2.4,)) if a.rapido else {}
    doc = medir(a.salida, solo=tuple(a.solo), con_hoja=not a.sin_hoja, **kw)
    print(resumen(doc))
    return 0


if __name__ == "__main__":
    sys.exit(main())
