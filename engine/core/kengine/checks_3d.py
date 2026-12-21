"""Comprobaciones 3D: Blender headless, validación de GLB (Trimesh) e importación/animación real en Godot."""
from __future__ import annotations

import json
import shutil
import tempfile
from pathlib import Path

from . import blender, env, godot, imaging
from .registry import VIEWER, check, ev

DEMO = env.ENGINE / "blender" / "scripts" / "demo_character.py"
_cache: dict = {}


def _build():
    """Construye el personaje demo una sola vez por corrida (lo reutilizan varias comprobaciones)."""
    if "dir" not in _cache:
        d = Path(tempfile.mkdtemp(prefix="kblend_"))
        _cache.update(dir=d, run=blender.run_script(DEMO, [d]))
    return _cache["dir"], _cache["run"]


@check("blender", "versión 4.5 LTS")
def _version():
    v = blender.version()
    return v.startswith("Blender 4.5"), v, []


@check("blender", "script headless: personaje modular + clip 'walk' + GLB; un script con error se detecta", quick=False)
def _headless():
    d, r = _build()
    built = r["ok"] and "DEMO_OK" in r["log"] and (d / "hero.glb").exists() and all((d / f"{n}.png").exists() for n in ("front", "three_quarter", "side"))
    bad = Path(tempfile.mkdtemp(prefix="kbad_")) / "bad.py"
    bad.write_text("raise RuntimeError('fallo provocado')\n")
    detected = not blender.run_script(bad)["ok"]
    return built and detected, f"construido={built} ({r['seconds']} s); control negativo detectado={detected}", []


@check("blender", "GLB validado con Trimesh (estanco, normales, UV, escala, presupuesto) + control negativo", quick=False)
def _glb():
    import numpy as np
    import trimesh
    d, _ = _build()
    rep = blender.glb_report(d / "hero.glb", max_tris=8000)
    out = ev("blender") / "glb_report.json"
    out.write_text(json.dumps(rep, indent=1, ensure_ascii=False) + "\n")
    shutil.copy(d / "hero.glb", ev("blender") / "hero.glb")
    walk = [a for a in rep["animations"] if a["name"] == "walk"]
    good = rep["ok"] and rep["skins"] and rep["skins"][0]["joints"] == 18 and bool(walk) and walk[0]["duration"] >= 0.9
    # Control negativo: una caja con dos caras quitadas NO es estanca; el validador tiene que decirlo.
    box = trimesh.creation.box(extents=(1, 1, 1))
    broken = trimesh.Trimesh(vertices=box.vertices, faces=box.faces[2:], process=False)
    bp = Path(tempfile.mkdtemp(prefix="kneg_")) / "broken.glb"
    broken.export(bp)
    neg = blender.glb_report(bp)
    detected = (not neg["ok"]) and neg["checks"]["estanqueidad"] is False
    # Segundo control: caja con las normales hacia dentro (estanca pero invertida) también debe fallar.
    ip = Path(tempfile.mkdtemp(prefix="kneg_")) / "inverted.glb"
    trimesh.Trimesh(vertices=box.vertices, faces=box.faces[:, ::-1], process=False).export(ip)
    detected &= blender.glb_report(ip)["checks"]["normales_consistentes"] is False
    note = (f"tris={rep['triangles']} cuerpos={rep['bodies']} estancos={rep['watertight_fraction']:.2f} uv={rep['uv_all']} "
            f"huesos={rep['skins'][0]['joints'] if rep['skins'] else 0} walk={walk[0]['duration'] if walk else None}s; controles negativos (caja abierta, caja invertida) detectados={detected}")
    return bool(good) and detected, note, [out, ev("blender") / "hero.glb"]


@check("blender", "Godot importa el GLB (18 huesos, animación, medidas iguales) y la animación deforma la malla", quick=False)
def _godot_import():
    d, _ = _build()
    rep = blender.glb_report(d / "hero.glb")
    tmp = Path(tempfile.mkdtemp(prefix="kviewer_"))
    base = [f"--model={d / 'hero.glb'}", "--anim=walk", "--yaw=35", "--pitch=10"]
    shots, reps = {}, {}
    for key, t in (("t0", 0.0), ("t1", 0.26), ("t0b", 0.0)):
        rp = tmp / f"{key}.json"
        godot.shot(VIEWER, tmp / f"{key}.png", size="640x480", frames=4, user_args=[*base, f"--t={t}", f"--report={rp}"])
        shots[key] = tmp / f"{key}.png"
        reps[key] = json.loads(rp.read_text()) if rp.exists() else {}
    godot.shot(VIEWER, tmp / "empty.png", size="640x480", frames=4, user_args=[f"--report={tmp / 'e.json'}"])
    r0 = reps["t0"]
    size_ok = all(abs(a - b) / max(b, 1e-6) < 0.02 for a, b in zip(r0.get("aabb_size", [0, 0, 0]), rep["extents"]))
    anim_ok = abs(r0.get("animations", {}).get("walk", 0) - 1.0417) < 0.05
    moved = imaging.changed_fraction(shots["t0"], shots["t1"])
    still = imaging.changed_fraction(shots["t0"], shots["t0b"])  # determinismo: misma pose = mismo cuadro
    cover = imaging.changed_fraction(tmp / "empty.png", shots["t0"])
    sheet_inputs = [d / "front.png", d / "three_quarter.png", d / "side.png", shots["t0"], shots["t1"]]
    sheet = imaging.contact_sheet(sheet_inputs, ev("blender") / "views_sheet.jpg", cols=5, thumb=300,
                                  labels=["Blender frente", "Blender 3/4", "Blender lado", "Godot t=0", "Godot t=0.26 (walk)"])
    ok = (r0.get("ok") and r0.get("bones") == 18 and r0.get("skeletons") == 1 and anim_ok and size_ok
          and moved > 0.01 and still < 0.0005 and cover > 0.04)
    note = (f"huesos={r0.get('bones')} walk={r0.get('animations', {}).get('walk')} medidas_iguales={size_ok} "
            f"píxeles que cambian con la animación={moved:.4f} (misma pose={still:.5f}) cobertura del personaje={cover:.3f}")
    return bool(ok), note, [sheet]


UCU_VERSION, UCU_SHA256 = "3.0.2", "0f3d42b857c364a9d5559b9a3a9dc7b371cb11db9ef141ba3fabf957d9c68eb2"
UCU_PROBE = env.ENGINE / "blender" / "scripts" / "ucupaint_probe.py"


@check("ucupaint", "instalado (versión fijada), capas + máscara + horneado headless con UI virtual; control negativo sin máscara", quick=False)
def _ucupaint():
    import numpy as np
    from PIL import Image
    manifest_toml = env.HOME / "blender-user" / "extensions" / "user_default" / "ucupaint" / "blender_manifest.toml"
    installed = manifest_toml.exists() and f'version = "{UCU_VERSION}"' in manifest_toml.read_text()
    out = Path(tempfile.mkdtemp(prefix="kucu_"))
    stats = {}
    for mode in ("mask", "nomask"):
        r = blender.run_script(UCU_PROBE, [out, mode], ui=True, timeout=600)
        png = out / f"ucu_{mode}.png"
        if not (r["ok"] and png.exists()):
            return False, f"modo {mode}: la sonda falló: {r['log'][-300:]}", []
        a = np.asarray(Image.open(png).convert("RGB")).astype(int)
        red = float(((a[..., 0] > 150) & (a[..., 1] < 120) & (a[..., 2] < 100)).mean())
        green = float(((a[..., 1] > a[..., 0] + 20) & (a[..., 1] > 120)).mean())
        stats[mode] = (round(red, 4), round(green, 4))
    expected = 3.14159265 * 70 ** 2 / 256 ** 2  # círculo pintado en la máscara de 256 px
    ok_mask = abs(stats["mask"][0] - expected) < 0.04 and stats["mask"][1] > 0.6
    ok_neg = stats["nomask"][0] < 0.005 and stats["nomask"][1] > 0.95
    sheet = imaging.contact_sheet([out / "ucu_mask.png", out / "ucu_nomask.png"], ev("ucupaint") / "bake_sheet.jpg", cols=2, thumb=320,
                                  labels=["máscara circular (rojo sobre verde)", "control: máscara negra"])
    note = (f"instalada {UCU_VERSION}={installed}; rojo/verde con máscara={stats['mask']} (círculo esperado {expected:.3f}); "
            f"sin máscara={stats['nomask']}")
    return installed and ok_mask and ok_neg, note, [sheet]


@check("trimesh", "malla analítica: volumen, estanqueidad, escala y exportación GLB/STL ida y vuelta")
def _trimesh():
    import numpy as np
    import trimesh
    m = trimesh.creation.icosphere(subdivisions=4, radius=2.0)
    vol_exact = 4 / 3 * np.pi * 2.0 ** 3
    rel = abs(m.volume - vol_exact) / vol_exact
    out = Path(tempfile.mkdtemp(prefix="ktm_"))
    m.export(out / "s.glb")
    m.export(out / "s.stl")
    back = trimesh.load(str(out / "s.stl"))
    ok = m.is_watertight and rel < 0.01 and abs(back.volume - m.volume) / m.volume < 1e-4 and abs(back.extents[0] - 4.0) < 0.05
    return ok, f"trimesh {trimesh.__version__}: volumen esfera error relativo {rel:.4f} (<1 %), estanca={m.is_watertight}, STL ida y vuelta", []


@check("cad", "build123d: pieza paramétrica con volumen analítico exacto + STL estanco + STEP")
def _cad():
    import trimesh
    from build123d import Axis, Box, BuildPart, Cylinder, Locations, Mode, export_step, export_stl, fillet
    with BuildPart() as part:
        Box(40, 20, 10)
        with Locations((10, 0, 5)):
            Cylinder(4, 12, mode=Mode.SUBTRACT)
        fillet(part.edges().filter_by(Axis.Z), radius=2)
    # volumen analítico: caja 8000 - agujero (r=4, altura útil 6) - 4 filetes verticales de r=2 y alto 10
    import math
    exact = 40 * 20 * 10 - math.pi * 4 ** 2 * 6 - 4 * (1 - math.pi / 4) * 2 ** 2 * 10
    p = part.part
    d = Path(tempfile.mkdtemp(prefix="kcad_"))
    export_stl(p, str(d / "p.stl"), tolerance=0.01, angular_tolerance=0.1)
    export_step(p, str(d / "p.step"))
    m = trimesh.load(str(d / "p.stl"))
    rel_cad = abs(p.volume - exact) / exact
    rel_stl = abs(m.volume - exact) / exact
    ok = rel_cad < 1e-6 and rel_stl < 1e-3 and m.is_watertight and (d / "p.step").stat().st_size > 1000
    return ok, f"volumen CAD={p.volume:.3f} analítico={exact:.3f} (err {rel_cad:.1e}); STL err {rel_stl:.1e}, estanco={m.is_watertight}", []


RETOPO = env.ENGINE / "blender" / "scripts" / "retopo_probe.py"


@check("retopo", "Quadriflow (Blender): elipsoide de 3072 caras -> ~400 cuadriláteros estancos con el volumen conservado", quick=False)
def _retopo():
    r = blender.run_script(RETOPO, [400])
    line = next((l for l in r["log"].splitlines() if l.startswith("RETOPO ")), None)
    if not (r["ok"] and line):
        return False, f"la sonda falló: {r['log'][-300:]}", []
    d = json.loads(line[7:])
    b, a = d["before"], d["after"]
    dv = abs(a["volume"] - b["volume"]) / b["volume"]
    ok = (a["tris"] == 0 and a["quads"] > 250 and a["faces"] < b["faces"] / 4 and a["non_manifold_edges"] == 0 and dv < 0.05)
    return ok, f"caras {b['faces']} -> {a['faces']} (cuadriláteros {a['quads']}, tris {a['tris']}), no-manifold={a['non_manifold_edges']}, Δvolumen={dv:.3f}", []
