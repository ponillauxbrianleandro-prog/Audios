import subprocess, sys, json
P = "/home/user/Audios/kernel/tools/game_preview.py"
src = open(P, encoding="utf-8").read()
muts = [
 ("el mundo mide solo 4 puntos por isla (el error que cortaba las islas)", "def _ring(x: float, z: float, r: float, y: float = 0.0, n: int = 16)", "def _ring(x: float, z: float, r: float, y: float = 0.0, n: int = 4)"),
 ("derecha e izquierda invertidas en el proyector", "right = [-f[2], 0.0, f[0]]", "right = [f[2], 0.0, -f[0]]"),
 ("el mundo no cuenta lo alto de las islas", " + _ring(x, zz, r * 0.85, COPA)", ""),
 ("el mundo no cuenta la isla central", "pts = _ring(0.0, 0.0, 35.0) + [(0.0, 26.0, 0.0)]", "pts = []"),
 ("el mundo no cuenta el farol", "pts = _ring(0.0, 0.0, 35.0) + [(0.0, 26.0, 0.0)]", "pts = _ring(0.0, 0.0, 35.0)"),
 ("el mundo mira siempre al origen", "wlook = ((min(p[0] for p in pts) + max(p[0] for p in pts)) / 2, -6.0, (min(p[2] for p in pts) + max(p[2] for p in pts)) / 2)", "wlook = (0.0, -6.0, 0.0)"),
 ("el mundo se ajusta para otro formato que el que se renderiza", "wcam, wlook = _frame(pts, wlook, wel, wfov, wasp)", "wcam, wlook = _frame(pts, wlook, wel, wfov, aspect * 0.5)"),
 ("el mundo se ajusta con margen cero", "def _frame(points, look, elev_deg: float, fov: float, aspect: float, margin: float = 0.05)", "def _frame(points, look, elev_deg: float, fov: float, aspect: float, margin: float = 0.0)"),
 ("la galería ignora las orejas", "(p[\"t\"][0], p[\"t\"][1] + 3.0, p[\"t\"][2]), (p[\"t\"][0], p[\"t\"][1] - 2.0, p[\"t\"][2]))]", "tuple(p[\"t\"]), tuple(p[\"t\"]))]"),
 ("los niveles ignoran alas y halos", "tpts = [q for p in tiers for q in ((p[\"t\"][0] - 2.0, p[\"t\"][1] + 3.0, p[\"t\"][2]), (p[\"t\"][0] + 2.0, p[\"t\"][1] - 2.0, p[\"t\"][2]))]", "tpts = [tuple(p[\"t\"]) for p in tiers]"),
 ("la cámara mira hacia el lado equivocado", "return (look[0], look[1] + dist * math.sin(e), look[2] + dist * math.cos(e))", "return (look[0], look[1] + dist * math.sin(e), look[2] - dist * math.cos(e))"),
 ("el ajuste no aleja nunca", "dist *= 1.015", "dist *= 1.0"),
 ("el tamaño ignora el formato de la vista", "size = size_for(size, view[\"aspect\"])", "size = size"),
 ("el mundo no se recentra en vertical", "    for _ in range(8):\n        ys = [n[1]", "    for _ in range(0):\n        ys = [n[1]"),
 ("el recentrado corre el punto mirado para el lado equivocado", "look = (look[0], look[1], look[2] - c * dist * k)", "look = (look[0], look[1], look[2] + c * dist * k)"),
 ("la galería usa un lente ancho", "gaspect, gfov, gel = 3.0, 7.0, 26.0", "gaspect, gfov, gel = 3.0, 30.0, 26.0"),
]
only = sys.argv[1:]
res = []
try:
    for name, old, new in muts:
        if only and name not in only:
            continue
        assert src.count(old) == 1, (name, src.count(old))
        open(P, "w", encoding="utf-8").write(src.replace(old, new))
        mark = "slow" if "prueba lenta" in name else "not slow"
        r = subprocess.run(["/opt/kernel-engine/venv/bin/python", "-m", "pytest", "-q", "-p", "no:cacheprovider", "-m", "not slow", "tests/test_preview.py", "-x"], capture_output=True, text=True, cwd="/home/user/Audios/kernel", timeout=900)
        last = [l for l in (r.stdout + r.stderr).splitlines() if l.startswith(("FAILED", "ERROR"))]
        ok = r.returncode != 0
        print(("DETECTADA " if ok else "SOBREVIVIÓ "), name, "|", (last[-1][:150] if last else ""), flush=True)
        res.append((name, ok, last[-1] if last else ""))
finally:
    open(P, "w", encoding="utf-8").write(src)
json.dump(res, open("/tmp/claude-0/s/066029360061/scratchpad/mut_preview2.json", "w"), ensure_ascii=False, indent=1)
print("restaurado")
