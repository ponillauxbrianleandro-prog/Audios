"""Mutaciones puntuales sobre una COPIA del proyecto generado: cada una tiene que hacer fallar la prueba de Luau que la vigila (y el proyecto sin mutar pasa)."""
import json, shutil, subprocess, sys, tempfile
from pathlib import Path
SRC = Path(sys.argv[1])
LUNE = "/opt/kernel-engine/cargo/bin/lune"
M = [
 ("cristales con el color de texto en vez del de cristal", "src/server/World.luau", "return pal.crystal or pal.accent", "return pal.accent", "lo que brilla usa el color de cristal"),
 ("pinos con todos los pisos del mismo ancho", "src/server/World.luau", "local w = (8.4 - i * 1.7) * s", "local w = 5 * s", "pinos son pisos redondeados"),
 ("pinos con tres pisos", "src/server/World.luau", "for i = 1, 4 do\n\t\tlocal w = (8.4", "for i = 1, 3 do\n\t\tlocal w = (8.4", "pinos son pisos redondeados"),
 ("rocas con el color del suelo × 0,7 (agujeros negros)", "src/server/World.luau", "stone(pal.ground, 1.0),", "shade(pal.ground, 0.55),", "las piedras son del color de su suelo"),
 ("rocas más claras que el suelo", "src/server/World.luau", "stone(pal.ground, 1.0),", "stone(pal.ground, 1.4),", "las piedras son del color de su suelo"),
 ("compañeros sin escalar la cara con el tamaño", "src/shared/WispModel.luau", "ORIGIN, K = origin, (g.size or 1) / REFERENCE_SIZE", "ORIGIN, K = origin, 1", "la cara asoma del cuerpo"),
 ("volcado sin giro (matriz en ceros)", "tests/lib/dump.luau", "rot[i] = r3(cf._r[i])", "rot[i] = 0", "Volcado del mundo"),
 ("volcado sin las luces", "tests/lib/dump.luau", "table.insert(lights, lightRow(inst))", "local _ = lightRow(inst)", "Volcado del mundo"),
 ("galería sin el nivel 3", "tests/lib/dump.luau", "for tier = 1, 3 do", "for tier = 1, 2 do", "Volcado del mundo"),
 ("volcado con color fuera de rango", "tests/lib/dump.luau", "math.floor(c.R * 255 + 0.5), math.floor(c.G * 255 + 0.5), math.floor(c.B * 255 + 0.5) },\n\t\ta =", "math.floor(c.R * 400 + 0.5), math.floor(c.G * 255 + 0.5), math.floor(c.B * 255 + 0.5) },\n\t\ta =", "Volcado del mundo"),
]
def run(root):
    r = subprocess.run([LUNE, "run", "tests/run"], cwd=root, capture_output=True, text=True, timeout=900)
    out = r.stdout + r.stderr
    fails = [l for l in out.splitlines() if l.startswith("FAIL")]
    res = [l for l in out.splitlines() if l.startswith("RESULT")]
    return r.returncode, res[-1] if res else "", fails
res = []
with tempfile.TemporaryDirectory() as td:
    root = Path(td) / "p"
    shutil.copytree(SRC, root, ignore=shutil.ignore_patterns("*.rbxl", "*.rbxlx", "sourcemap.json"))
    rc, line, fails = run(root)
    print("sin mutar:", rc, line, flush=True)
    base_ok = rc == 0
    for name, rel, old, new, guard in M:
        f = root / rel
        src = f.read_text(encoding="utf-8")
        if src.count(old) != 1:
            print("NO APLICA", name, src.count(old)); res.append({"mutacion": name, "estado": "NO APLICA"}); continue
        f.write_text(src.replace(old, new), encoding="utf-8")
        try:
            rc, line, fails = run(root)
        finally:
            f.write_text(src, encoding="utf-8")
        hit = [x for x in fails if guard in x]
        estado = "detectada" if rc != 0 and hit else ("ROMPIÓ OTRA COSA" if rc != 0 else "SOBREVIVIÓ")
        print(f"{estado:12s} {name}  [{line}]", flush=True)
        res.append({"mutacion": name, "archivo": rel, "estado": estado, "resultado": line, "prueba": (hit or fails or [""])[0][:200]})
    rc, line, fails = run(root)
    print("control final sin mutar:", rc, line)
json.dump({"base_ok": base_ok, "resultados": res, "control_final_ok": rc == 0}, open(sys.argv[2], "w"), indent=1, ensure_ascii=False)
