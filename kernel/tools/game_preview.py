"""Vista previa de un juego de Roblox generado por Kernel, dibujada con el motor (Godot) a partir de las piezas REALES del proyecto.

No es una captura de Roblox (en Linux no hay Roblox Studio): Lune arranca el juego en un runtime simulado, vuelca todas las piezas que construye
(posición, tamaño, giro, color, material), la iluminación del tema y las luces, y Godot las dibuja. Cada pieza sale del mismo código que corre en el juego;
los materiales y la luz son una aproximación con otro renderizador. Sirve para MIRAR el juego —composición, paleta, legibilidad— sin Studio.

    python kernel/tools/game_preview.py JUEGO.zip|CARPETA --out SALIDA [--size 1600x900] [--only mundo,hub,...] [--engine RUTA/engine]

Necesita `lune` (proyecto generado con tests/dump_world.luau) y el motor (`engine godot shot`). Si falta algo, lo dice y sale sin dibujar nada."""
from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
ENGINE_HOME = Path(os.environ.get("KERNEL_ENGINE_HOME", "/opt/kernel-engine"))


def _find(tool: str, extra: list[Path]) -> str | None:
    for p in extra:
        if p.exists():
            return str(p)
    return shutil.which(tool)


def find_lune() -> str | None:
    return _find("lune", [ENGINE_HOME / "cargo" / "bin" / "lune"])


def find_engine() -> str | None:
    env = os.environ.get("KERNEL_ENGINE_BIN")
    return env if env and Path(env).exists() else _find("engine", [REPO / "engine" / "bin" / "engine"])


def _orbit(look, dist: float, elev_deg: float) -> tuple:
    """Cámara a `dist` del punto que mira, `elev_deg` por encima del horizonte, del lado +Z (de donde se mira el mundo)."""
    e = math.radians(elev_deg)
    return (look[0], look[1] + dist * math.sin(e), look[2] + dist * math.cos(e))


COPA = 28.0          # lo más alto que Kernel pone sobre una isla (árboles, cristales): también hay que verlo entero
WORLD_ASPECT = 16 / 9


def _ring(x: float, z: float, r: float, y: float = 0.0, n: int = 16) -> list:
    """`n` puntos sobre el círculo de radio `r`. En perspectiva el borde que más se ensancha en el cuadro NO es el de los cuatro puntos cardinales
    (la parte cercana del círculo se ve más grande): con solo esos cuatro, las islas de los costados se cortaban en la imagen."""
    return [(x + r * math.cos(2 * math.pi * i / n), y, z + r * math.sin(2 * math.pi * i / n)) for i in range(n)]


def _ndc(cam, look, fov: float, aspect: float, p):
    """Dónde cae el punto `p` en el cuadro (x, y en [-1, 1] si entra), con la perspectiva de Godot (fov vertical, +Y arriba); None si queda detrás de la cámara."""
    f = [look[i] - cam[i] for i in range(3)]
    n = math.sqrt(sum(c * c for c in f))
    f = [c / n for c in f]
    right = [-f[2], 0.0, f[0]]                                   # f × (0,1,0): con la cámara mirando hacia -Z, la derecha es +X
    rn = math.hypot(right[0], right[2]) or 1.0
    right = [right[0] / rn, 0.0, right[2] / rn]
    up = [right[1] * f[2] - right[2] * f[1], right[2] * f[0] - right[0] * f[2], right[0] * f[1] - right[1] * f[0]]
    v = [p[i] - cam[i] for i in range(3)]
    depth = sum(v[i] * f[i] for i in range(3))
    if depth <= 0.1:
        return None
    t = math.tan(math.radians(fov) / 2)
    return sum(v[i] * right[i] for i in range(3)) / (depth * t * aspect), sum(v[i] * up[i] for i in range(3)) / (depth * t)


def _fit(points, look, elev_deg: float, fov: float, aspect: float, margin: float = 0.05) -> tuple:
    """La cámara más cercana (sobre el arco que mira a `look` desde `elev_deg`) con todos los puntos dentro del cuadro, con `margin` de borde.
    Se busca alejando de a poco: así el encuadre vale para cualquier formato de imagen (el límite puede ser el ancho o el alto)."""
    dist = 4.0
    for _ in range(700):                                         # 4 · 1,015^700 ≈ 130 000: de sobra para cualquier mundo; y el lazo no puede colgarse
        cam = _orbit(look, dist, elev_deg)
        ns = [_ndc(cam, look, fov, aspect, p) for p in points]
        if all(n is not None and abs(n[0]) <= 1 - margin and abs(n[1]) <= 1 - margin for n in ns):
            break
        dist *= 1.015
    return cam


def _frame(points, look, elev_deg: float, fov: float, aspect: float, margin: float = 0.05) -> tuple:
    """Como `_fit`, y además corre el punto mirado (hacia la cámara o alejándose) hasta que el contenido queda centrado en vertical: en una vista aérea lo cercano
    se ve más grande que lo lejano, y centrando en el suelo sobraba cielo arriba y faltaba espacio abajo. Devuelve (cámara, punto mirado)."""
    k = math.tan(math.radians(fov) / 2) / math.sin(math.radians(elev_deg))
    cam = _fit(points, look, elev_deg, fov, aspect, margin)
    for _ in range(8):
        ys = [n[1] for n in (_ndc(cam, look, fov, aspect, p) for p in points) if n is not None]
        c = (min(ys) + max(ys)) / 2
        if abs(c) < 0.02:
            break
        dist = math.dist(cam, look)
        look = (look[0], look[1], look[2] - c * dist * k)           # contenido por debajo del centro (c < 0) → se mira un punto más cercano a la cámara (+Z)
        cam = _fit(points, look, elev_deg, fov, aspect, margin)
    return cam, look


def views_from_dump(dump: dict, aspect: float = 16 / 9) -> list[dict]:
    """Cámaras para mirar el juego: el mundo entero, la isla central, cada zona desde el lado del centro, y la galería de compañeros.
    Todo se calcula de las posiciones de las zonas del propio volcado (no hay números fijos para un mundo en particular)."""
    zones = dump.get("zones") or {}
    wfov, wel, wasp = 40.0, 36.0, WORLD_ASPECT             # vista aérea (36°): desde abajo, la mitad del cuadro era cielo vacío
    pts = _ring(0.0, 0.0, 35.0) + [(0.0, 26.0, 0.0)]       # la isla central y su farol
    for z in zones.values():
        x, zz, r = float(z["x"]), float(z["z"]), float(z.get("radius", 50))
        pts += _ring(x, zz, r) + _ring(x, zz, r * 0.85, COPA)       # el borde de la isla y, sobre ella, lo más alto (árboles, cristales)
    wlook = ((min(p[0] for p in pts) + max(p[0] for p in pts)) / 2, -6.0, (min(p[2] for p in pts) + max(p[2] for p in pts)) / 2)
    wcam, wlook = _frame(pts, wlook, wel, wfov, wasp)
    out = [dict(name="mundo", title="El mundo", cam=wcam, look=wlook, fov=wfov, aspect=wasp, exclude="Gallery"),
           dict(name="hub", title="Isla central", cam=(0, 15, 40), look=(0, 5, 0), fov=54, aspect=aspect, exclude="Gallery")]
    for zid, z in sorted(zones.items()):
        x, zz, r = float(z["x"]), float(z["z"]), float(z.get("radius", 50))
        d = math.hypot(x, zz) or 1.0
        dx, dz = x / d, zz / d
        out.append(dict(name=f"zona_{zid}", title=f"Zona {zid}", zone=zid, cam=(x - dx * r * 1.35, 24, zz - dz * r * 1.35), look=(x + dx * r * 0.1, 3, zz + dz * r * 0.1), fov=62, aspect=aspect, exclude="Gallery"))
    parts = [p for p in dump.get("parts", []) if p["p"].startswith("Gallery.")]
    if parts:
        xs = [p["t"][0] for p in parts]
        zs = [p["t"][2] for p in parts]
        cx, cz = (min(xs) + max(xs)) / 2, (min(zs) + max(zs)) / 2
        # la galería es una fila ancha: se la muestra en una imagen apaisada (3:1) para no desperdiciar la mitad del cuadro en cielo
        gaspect, gfov, gel = 3.0, 7.0, 26.0          # lente larga: las cuatro filas se ven casi del mismo tamaño (con un lente ancho la fila del fondo salía mucho más chica)
        glook = (cx, 2.0, cz)
        gpts = [q for p in parts for q in (tuple(p["t"]), (p["t"][0], p["t"][1] + 3.0, p["t"][2]), (p["t"][0], p["t"][1] - 2.0, p["t"][2]))]    # con las orejas y los tentáculos
        out.append(dict(name="companeros", title="Compañeros (nivel 1)", cam=_fit(gpts, glook, gel, gfov, gaspect, margin=0.04), look=glook, fov=gfov, only="Gallery.", aspect=gaspect))
    tiers = [p for p in dump.get("parts", []) if p["p"].startswith("GalleryTiers.")]
    if tiers:
        xs = [p["t"][0] for p in tiers]
        zs = [p["t"][2] for p in tiers]
        cx, cz = (min(xs) + max(xs)) / 2, sum(zs) / len(zs)
        tpts = [q for p in tiers for q in ((p["t"][0] - 2.0, p["t"][1] + 3.0, p["t"][2]), (p["t"][0] + 2.0, p["t"][1] - 2.0, p["t"][2]))]     # alas, halos y tentáculos
        tlook = (cx, 3.0, cz)
        out.append(dict(name="niveles", title="Niveles 1, 2 y 3", cam=_fit(tpts, tlook, 14.0, 34.0, 2.0, margin=0.06), look=tlook, fov=34.0, aspect=2.0, only="GalleryTiers."))
    return out


def dump_world(project: Path, out_json: Path, lune: str) -> None:
    if not (project / "tests" / "dump_world.luau").exists():
        raise SystemExit("el proyecto no trae tests/dump_world.luau (genéralo de nuevo con una versión de Kernel que lo incluya)")
    r = subprocess.run([lune, "run", "tests/dump_world", str(out_json)], cwd=project, capture_output=True, text=True, timeout=600)
    if r.returncode != 0 or not out_json.exists():
        raise SystemExit("no se pudo volcar el mundo:\n" + (r.stdout + r.stderr)[-1500:])


def size_for(size: str, aspect: float) -> str:
    """El ancho de `size` ("1600x900") con el alto que pide `aspect` (cada vista elige su formato: el mundo y la galería son apaisados)."""
    return f"{int(size.lower().split('x')[0])}x{max(1, round(int(size.lower().split('x')[0]) / aspect))}"


def render_view(engine: str, data: Path, view: dict, out_png: Path, size: str) -> dict:
    proj = REPO / "engine" / "project-templates" / "partview"
    size = size_for(size, view["aspect"])
    a = [f"--data={data}", "--cam=%g,%g,%g" % tuple(view["cam"]), "--look=%g,%g,%g" % tuple(view["look"]), f"--fov={view['fov']}"]
    for k in ("only", "exclude"):
        if view.get(k):
            a.append(f"--{k}={view[k]}")
    rep = out_png.with_suffix(".informe.json")
    a.append(f"--report={rep}")
    r = subprocess.run([engine, "godot", "shot", str(proj), str(out_png), "--scene", "res://partview.tscn", "--size", size, "--frames", "6", "--", *a],
                       capture_output=True, text=True, timeout=900)
    info = json.loads(rep.read_text()) if rep.exists() else {}
    return {"ok": r.returncode == 0 and out_png.exists() and bool(info.get("ok")), "parts": info.get("parts"), "lights": info.get("lights")}


def contact_sheet(shots: dict[str, Path], views: list[dict], title: str, out: Path) -> None:
    from PIL import Image, ImageDraw, ImageFont

    f = next((p for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/dejavu/DejaVuSans.ttf") if os.path.exists(p)), None)
    font = lambda n: ImageFont.truetype(f, n) if f else ImageFont.load_default(size=n)
    bg = (245, 242, 235)
    by = {v["name"]: v for v in views}
    W = 1600
    rows = []

    def tile(name, w):
        im = Image.open(shots[name]).convert("RGB")
        im = im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)
        t = Image.new("RGB", (w, im.height + 34), bg)
        t.paste(im, (0, 34))
        ImageDraw.Draw(t).text((6, 5), by[name]["title"], fill=(40, 36, 32), font=font(20))
        return t

    def row(names, gap=10):
        names = [n for n in names if n in shots]
        if not names:
            return
        w = (W - gap * (len(names) - 1)) // len(names)
        ts = [tile(n, w) for n in names]
        r = Image.new("RGB", (W, max(t.height for t in ts)), bg)
        x = 0
        for t in ts:
            r.paste(t, (x, 0))
            x += t.width + gap
        rows.append(r)

    row(["mundo"])
    row(["hub"] + [v["name"] for v in views if v["name"].startswith("zona_")][:1])
    zones = [v["name"] for v in views if v["name"].startswith("zona_")]
    row(zones[1:3])
    row(zones[3:4] + ["niveles"])
    row(["companeros"])
    head = Image.new("RGB", (W, 74), bg)
    d = ImageDraw.Draw(head)
    d.text((6, 6), title, fill=(30, 28, 26), font=font(30))
    d.text((6, 44), "Vista previa dibujada con el motor (Godot) desde las piezas reales del proyecto. NO es una captura de Roblox: materiales y luz son una aproximación.", fill=(110, 100, 90), font=font(17))
    sheet = Image.new("RGB", (W, head.height + sum(r.height for r in rows) + 10 * len(rows)), bg)
    sheet.paste(head, (0, 0))
    y = head.height
    for r in rows:
        sheet.paste(r, (0, y))
        y += r.height + 10
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out, quality=90)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("project", help="zip o carpeta del juego generado")
    ap.add_argument("--out", required=True)
    ap.add_argument("--size", default="1600x900")
    ap.add_argument("--only", help="nombres de vistas separados por coma")
    ap.add_argument("--engine", help="ruta de engine/bin/engine")
    ap.add_argument("--keep-dump", action="store_true", help="dejar el JSON del volcado junto a las imágenes")
    a = ap.parse_args(argv)
    lune, engine = find_lune(), a.engine or find_engine()
    if not lune or not engine:
        print("faltan herramientas: " + ", ".join(n for n, v in (("lune", lune), ("engine", engine)) if not v), file=sys.stderr)
        return 3
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    src = Path(a.project)
    with tempfile.TemporaryDirectory(prefix="kernel-preview-") as td:
        if src.is_file():
            with zipfile.ZipFile(src) as z:
                z.extractall(td)
            roots = [p for p in Path(td).iterdir() if p.is_dir()]
            proj = roots[0] if len(roots) == 1 else Path(td)
        else:
            proj = src
        data = out / "piezas.json" if a.keep_dump else Path(td) / "piezas.json"
        dump_world(proj, data, lune)
        dump = json.loads(data.read_text(encoding="utf-8"))
        try:
            w, h = (int(n) for n in a.size.lower().split("x"))
        except ValueError:
            raise SystemExit(f"--size tiene que ser ANCHOxALTO (por ejemplo 1600x900), no {a.size!r}")
        views = views_from_dump(dump, aspect=w / h)
        if a.only:
            want = set(a.only.split(","))
            views = [v for v in views if v["name"] in want]
        shots, report = {}, {}
        for v in views:
            png = out / f"{v['name']}.png"
            res = render_view(engine, data, v, png, a.size)
            report[v["name"]] = res
            print(f"{v['name']:18s} {'ok' if res['ok'] else 'FALLÓ'}  piezas={res['parts']} luces={res['lights']}", flush=True)
            if res["ok"]:
                shots[v["name"]] = png
            png.with_suffix(".informe.json").unlink(missing_ok=True)
        (out / "vistas.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
        if shots:
            contact_sheet(shots, views, f"«{dump.get('game', '')}» — vista previa", out / "hoja_vista_previa.jpg")
    return 0 if shots and all(r["ok"] for r in report.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
