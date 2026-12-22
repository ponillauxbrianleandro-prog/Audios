"""Comprobación por MUTACIONES de las garantías de seguridad y de datos de Kernel.

Una prueba que no puede fallar no prueba nada. Acá se rompe A PROPÓSITO una protección por vez (en una COPIA temporal del código: el árbol de trabajo no se toca)
y se corre la prueba que la cuida. Si la prueba falla → la mutación fue «detectada». Si pasa → «SOBREVIVIÓ»: esa garantía no estaba realmente protegida.
«ROTA» = la mutación hizo fallar la ejecución por otra razón (sintaxis, colección), y NO cuenta como detectada.
«NO CONCLUYENTE» = la prueba que falló con la mutación TAMBIÉN falla sin ella (inestable o sensible a la carga): no cuenta como detectada. Cada detección se
confirma volviendo a correr esa misma prueba sobre el código sin mutar.

Uso:   python tools/mutation_check.py [nombre …] [--out resultado.json] [--list]
Salida: una línea por mutación y «RESUMEN n / total». Código de salida 0 solo si todas (menos las equivalentes declaradas) fueron detectadas."""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

KERNEL = Path(__file__).resolve().parent.parent
APP, WS, OPS, JOBS = ("kernel_ai/server/" + n for n in ("app.py", "workspace.py", "ops.py", "jobs.py"))
CLI, SVC, MCP = "kernel_ai/cli.py", "kernel_ai/service.py", "kernel_ai/mcp/server.py"
T_SRV, T_CLI, T_MCP = "tests/test_server.py", "tests/test_cli.py", "tests/test_mcp.py"
UI, T_UI = "kernel_ai/ui/", "tests/test_ui_static.py"
PAL, CAP, NPR = "kernel_ai/vision/palette.py", "kernel_ai/artistic/capsule.py", "kernel_ai/artistic/npr.py"
T_VIS, T_ART = "tests/test_vision.py", "tests/test_artistic.py"
IMP, T_IMP = "kernel_ai/server/importer.py", "tests/test_importer.py"

# (nombre, archivo, texto original, texto mutado, prueba que la cuida, nota)  — nota «equivalente» = no cambia el comportamiento observable
M = [
    # ── servidor: acceso, origen, cabeceras, límites
    ("host", APP, "if not self.lan and host not in LOCAL_HOSTS:", "if False:", T_SRV, ""),
    ("x-kernel", APP, 'if headers.get("x-kernel") != "1":', "if False:", T_SRV, ""),
    ("origin", APP, "if origin and urlsplit(origin).netloc.lower() != headers.get(\"host\", \"\").lower():", "if False:", T_SRV, ""),
    ("options", APP, 'if method == "OPTIONS":   # nunca', 'if False:   # nunca', T_SRV,
     "equivalente: Starlette ya contesta 405 a OPTIONS en estas rutas; la guarda explícita es defensa en profundidad"),
    ("lan-sin-clave", APP, "        if self.lan:\n            ok, set_cookie", "        if False:\n            ok, set_cookie", T_SRV, ""),
    ("bearer-cualquiera", APP, 'if auth.lower().startswith("bearer ") and same(auth[7:].strip(), want):', 'if auth.lower().startswith("bearer "):', T_SRV, ""),
    ("cookie-cualquiera", APP, 'if k == "kernel_token" and same(v, want):', 'if k == "kernel_token":', T_SRV, ""),
    ("token-query-cualquiera", APP, 'if "token" in q and same(q["token"][0], want):', 'if "token" in q:', T_SRV, ""),
    ("cookie-sin-httponly", APP, "httponly=True, ", "", T_SRV, ""),
    ("cookie-sin-samesite", APP, 'samesite="strict", ', "", T_SRV, ""),
    ("csp", APP, "script-src 'self'; ", "", T_SRV, ""),
    ("nosniff", APP, '(b"x-content-type-options", b"nosniff"), ', "", T_SRV, ""),
    ("json-sin-limite", APP, "        if len(raw) > limit:\n            raise WorkspaceError(\"el pedido es demasiado grande\")", "        if False:\n            raise WorkspaceError(\"el pedido es demasiado grande\")", T_SRV, ""),
    ("subida-sin-limite", APP, "return _err(f\"el archivo pesa más de {ws.settings()['max_upload_mb']} MB (límite configurable en Ajustes)\", 413)", "pass", T_SRV, ""),
    ("salida-con-ruta", WS, 'if not isinstance(name, str) or name != Path(name).name or name.startswith("."):', "if not isinstance(name, str):", T_SRV, ""),
    ("borrar-de-verdad", WS, "shutil.move(str(f), str(dst / f\"{cid}-{time.strftime('%Y%m%d-%H%M%S')}.json\"))", "f.unlink()", T_SRV, ""),
    ("interrumpidos", JOBS, "'interrupted'", "'failed'", T_SRV, ""),
    # ── cola de trabajos compartida entre procesos
    ("jobs-sin-latido", JOBS, "for jid in list(self._running):", "for jid in []:", T_SRV, ""),
    ("jobs-nunca-interrumpe", JOBS, "\"WHERE status='running' AND (heartbeat IS NULL OR heartbeat < ?)\"", "\"WHERE status='running' AND 0 AND (heartbeat IS NULL OR heartbeat < ?)\"", T_SRV, ""),
    ("jobs-interrumpe-lo-que-late", JOBS, "\"WHERE status='running' AND (heartbeat IS NULL OR heartbeat < ?)\"", "\"WHERE status='running' AND (heartbeat IS NULL OR heartbeat < ? OR 1)\"", T_SRV, ""),
    # ── datos de la persona: copias, restauración, actualización
    ("restore-pisa-lo-existente", CLI, "            if dest.exists():\n                kept.append(name)\n                continue\n", "            if False:\n                continue\n", T_CLI, ""),
    ("restore-acepta-rutas-fuera", CLI, "if home.resolve() not in dest.parents:", "if False:", T_CLI, ""),
    ("restore-acepta-version-futura", CLI, "if int(meta.get(\"schema_version\", 0)) > SCHEMA_VERSION:", "if False:", T_CLI, ""),
    ("backup-incluye-la-clave", CLI, 'rel.name in ("token", "server.json") or ', "", T_CLI, ""),
    ("backup-incluye-cache", CLI, 'skip_dirs = {"cache", "backups", "logs"}', 'skip_dirs = {"backups", "logs"}', T_CLI, ""),
    ("update-con-cambios-locales", CLI, "    if dirty:\n        warn(", "    if False:\n        warn(", T_CLI, ""),
    ("update-sin-copia-previa", CLI, "    bk = make_backup()\n    say(f\"Copia previa de tus datos: {bk}\")\n", "    bk = Path('x')\n    say(f\"Copia previa de tus datos: {bk}\")\n", T_CLI, ""),
    ("update-sin-ff-only", CLI, 'run("pull", "--ff-only")', 'run("pull", "--no-rebase")', T_CLI, ""),
    ("update-sin-pull-igual-actualiza", CLI, "    if not a.pull:\n        say(", "    if False:\n        say(", T_CLI, ""),
    ("serve-segunda-copia", CLI, "    if _alive(info):\n        say(f\"Kernel ya está corriendo", "    if False:\n        say(f\"Kernel ya está corriendo", T_CLI, ""),
    ("servicio-lan-siempre", SVC, "    if lan:\n        cmd.append(\"--lan\")", "    if True:\n        cmd.append(\"--lan\")", T_CLI, ""),
    # ── MCP
    ("mcp-ofrece-borrar", MCP, '@tool("kernel_cancel_job"', '@tool("kernel_delete_style", "Borra un estilo.", obj({"id": CAPSULE}, ["id"]))\ndef t_del(c, a):\n    return c.ws.capsule_delete(a["id"])\n\n\n@tool("kernel_cancel_job"', T_MCP, ""),
    ("mcp-sin-validar-argumentos", MCP, "        _validate(args if args is not None else {}, t[\"inputSchema\"])\n", "", T_MCP, ""),
    ("mcp-stdout-sucio", MCP, "    if stdout is None:\n        sys.stdout = sys.stderr           # ningún print suelto puede ensuciar el canal del protocolo\n", "", T_MCP, ""),
    ("mcp-error-de-uso-como-protocolo", MCP, "    except UserError as e:\n        return {\"content\": [_text(str(e))], \"isError\": True}\n", "    except UserError as e:\n        raise\n", T_MCP, ""),
    # ── lo que la interfaz necesita del servidor
    ("repintar-ignora-el-modo-pixel", OPS, '    if cap.mode == "pixel":\n        # pixel art no se pinta con trazos', '    if False:\n        # pixel art no se pinta con trazos', T_SRV, ""),
    ("referencia-con-ruta-interna", OPS, 'd.pop("path", None)', "pass", T_SRV, ""),
    ("preguntas-obligatorias", "kernel_ai/server/platforms.py", 'REQUIRED = ("platform", "dimension", "target")', 'REQUIRED = ("platform",)', T_SRV, ""),
    # ── interfaz web (pruebas estáticas; la prueba de navegador real es lenta y no entra acá)
    ("ui-clave-solo-en-espanol", UI + "js/lang/en.js", '  "common.cancel": "Cancel",\n', "", T_UI, ""),
    ("ui-marcador-perdido", UI + "js/lang/en.js", '"tray.n_running": "Jobs: {n} running"', '"tray.n_running": "Jobs running"', T_UI, ""),
    ("ui-clave-inexistente", UI + "js/views/refs.js", 't("common.save")', 't("common.guardar")', T_UI, ""),
    ("ui-clave-sin-uso", UI + "js/views/produce.js", 't("metric.grid")', 't("metric.colors")', T_UI, ""),
    ("ui-texto-sin-traducir", UI + "js/lang/en.js", '"common.cancel": "Cancel"', '"common.cancel": "Cancelar"', T_UI, ""),
    ("ui-innerhtml", UI + "js/dom.js", 'else if (k === "text") el.textContent = v;', 'else if (k === "text") el.innerHTML = v;', T_UI, ""),
    ("ui-eval", UI + "js/dom.js", "export function toast(", "export function toast0(x) { return eval(x); }\nexport function toast(", T_UI, ""),
    ("ui-clave-en-localstorage", UI + "js/dom.js", "export function toast(", 'export function guardar(x) { localStorage.setItem("token", x); }\nexport function toast(', T_UI, ""),
    ("ui-script-en-linea", UI + "index.html", "</body>", "<script>window.x = 1</script></body>", T_UI, ""),
    ("ui-estilo-en-linea", UI + "index.html", '<html lang="es">', '<html lang="es" style="color:red">', T_UI, ""),
    ("ui-icono-inexistente", UI + "manifest.webmanifest", "/ui/icons/icon-192.png", "/ui/icons/icon-193.png", T_UI, ""),
    ("ui-sin-icono-maskable", UI + "manifest.webmanifest", '"purpose": "maskable"', '"purpose": "any"', T_UI, ""),
    ("ui-service-worker-toca-api", UI + "sw.js", 'url.pathname.startsWith("/api/") || ', "", T_UI, ""),
    ("ui-contraste-claro", UI + "css/app.css", "--muted: #5f594e;", "--muted: #9a9486;", T_UI, ""),
    ("ui-contraste-oscuro", UI + "css/app.css", "--muted: #a8a698;", "--muted: #555248;", T_UI, ""),
    ("ui-tema-auto-distinto", UI + "css/app.css", "--line: #3a3c47;", "--line: #3a3c48;", T_UI, ""),
    # ── núcleo artístico: acentos de paleta y color roto
    ("acentos-sin-piso-de-ruido", PAL, "far = d > max(min_de, 2.0 * float(np.percentile(d, 75)))", "far = d > min_de", T_VIS, ""),
    ("acentos-sin-valor", PAL, "extreme = far & ~vivid & ((lab[:, 0] > hi + value_gap) | (lab[:, 0] < lo - value_gap))", "extreme = far & ~vivid & False", T_VIS, ""),
    ("acentos-definen-el-papel", PAL, 'base = [p for p in pal if not p.get("accent")] or pal', "base = pal", T_VIS, ""),
    ("capsula-pixel-con-acentos", CAP, 'if mode == "pixel" and c.get("accent"):', "if False:", T_ART, ""),
    ("papel-desde-un-acento", CAP, 'if p["L"] > 0.85 and not p.get("accent")]', 'if p["L"] > 0.85]', T_ART, ""),
    ("mezcla-con-acento-de-peso-cero", CAP, 'if c.get("accent") and c["weight"] > 0)', 'if c.get("accent"))', T_ART, ""),
    ("color-roto-sin-tope", NPR, "dev *= np.minimum(1.0, (24.0 * amount) / np.maximum(n_de, 1e-6))", "dev *= 1.0", T_ART, ""),
    ("color-roto-ignora-la-mascara", NPR, "res = np.where(m, res, img)", "res = res", T_ART, ""),
    ("color-roto-dos-veces", NPR, "if do_bg and amount_bg > 0 and isinstance(bg, np.ndarray)", "if amount_bg > 0 and isinstance(bg, np.ndarray)", T_ART, ""),
    ("riqueza-ignora-el-modo", NPR, 'if cap.mode not in ("painterly", "smooth"):', "if False:", T_ART, ""),
    # ── traer estilos de una carpeta o de una rama de git (solo se lee texto; nada del repositorio se ejecuta)
    ("git-acepta-http", IMP, 'if parts.scheme != "https":', 'if parts.scheme not in ("https", "http"):', T_IMP, ""),
    ("git-acepta-usuario-y-clave", IMP, 'if "@" in parts.netloc or parts.username or parts.password:', "if False:", T_IMP, ""),
    ("git-acepta-otro-puerto", IMP, "if port not in (None, 443):", "if False:", T_IMP, ""),
    ("git-acepta-maquinas-locales", IMP, "def _public_host(host: str) -> None:\n", "def _public_host(host: str) -> None:\n    return\n", T_IMP, ""),
    ("git-acepta-nombres-numericos", IMP, '(not es_ip and not _TLD_RX.fullmatch(h.rsplit(".", 1)[-1] if "." in h else ""))', "False", T_IMP, ""),
    ("git-acepta-ramas-raras", IMP, 'if not _REF_RX.fullmatch(ref) or ".." in ref or ref.endswith(("/", ".lock", ".")) or "//" in ref or "@{" in ref:', "if False:", T_IMP, ""),
    ("git-acepta-enlaces-simbolicos", IMP, 'mode not in ("100644", "100755")', 'mode not in ("100644", "100755", "120000")', T_IMP, ""),
    ("git-sin-tope-de-tamano", IMP, "elif not size.isdigit() or int(size) > MAX_FILE_BYTES:", "elif not size.isdigit():", T_IMP, ""),
    ("git-sin-tope-de-archivos", IMP, "elif len(found) >= MAX_FILES:", "elif False:", T_IMP, ""),
    ("git-deja-restos", IMP, "shutil.rmtree(tmp, ignore_errors=True)", "pass", T_IMP, ""),
    ("importa-cualquier-txt", IMP, 'FILE_RX = re.compile(r"\\.kernel-?style(\\.(txt|json))?$", re.I)', 'FILE_RX = re.compile(r"\\.(txt|json)$", re.I)', T_IMP, ""),
    ("carpeta-sigue-enlaces", IMP, "if f.is_symlink() or not f.is_file():", "if not f.is_file():", T_IMP, ""),
    ("carpeta-recorre-ocultas", IMP, 'if not d.startswith(".") and depth < MAX_DEPTH', "if depth < MAX_DEPTH", T_IMP, ""),
    ("carpeta-sin-tope-de-profundidad", IMP, "and depth < MAX_DEPTH and not (Path(dirpath) / d).is_symlink()", "and not (Path(dirpath) / d).is_symlink()", T_IMP, ""),
    ("mcp-importa-dos-fuentes-a-la-vez", MCP, "    if len(given) != 1:", "    if len(given) < 1:", T_IMP, ""),
]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("names", nargs="*", help="solo estas mutaciones")
    ap.add_argument("--out", help="guardar el resultado en JSON")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--python", default=sys.executable, help="Python con starlette/uvicorn/pytest (por defecto, el actual)")
    a = ap.parse_args(argv)
    if a.list:
        for m in M:
            print(f"{m[0]:36s} {m[1]:26s} → {m[4]}" + (f"   [{m[5]}]" if m[5] else ""))
        return 0
    todo = [m for m in M if not a.names or m[0] in a.names]
    unknown = set(a.names) - {m[0] for m in M}
    if unknown:
        print("mutaciones desconocidas:", ", ".join(sorted(unknown)), file=sys.stderr)
        return 2
    results = []
    with tempfile.TemporaryDirectory(prefix="kernel-mut-") as tmp:
        root = Path(tmp) / "kernel"
        root.mkdir()
        for d in ("kernel_ai", "tests"):
            shutil.copytree(KERNEL / d, root / d, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
        shutil.copy2(KERNEL / "pyproject.toml", root / "pyproject.toml")
        for name, rel, old, new, test, note in todo:
            path = root / rel
            src = path.read_text(encoding="utf-8")
            if src.count(old) < 1:
                results.append({"mutacion": name, "estado": "NO APLICA (el texto a mutar ya no está: actualizar la tabla)", "equivalente": bool(note)})
                print(f"{name:36s} NO APLICA", flush=True)
                continue
            path.write_text(src.replace(old, new, 1), encoding="utf-8")
            try:
                t0 = time.time()
                r = subprocess.run([a.python, "-m", "pytest", "-q", "-x", test, "-m", "not slow", "-p", "no:cacheprovider"], cwd=root, capture_output=True, text=True, timeout=1200)
                failed = [l for l in r.stdout.splitlines() if l.startswith("FAILED")][:1]
                if r.returncode != 0 and failed:
                    path.write_text(src, encoding="utf-8")                    # control: la MISMA prueba sobre el código sin mutar tiene que pasar
                    test_id = failed[0].removeprefix("FAILED ").split(" - ")[0]       # el id puede llevar espacios dentro de [..] (pruebas parametrizadas): no cortar en el primer espacio
                    ctrl = subprocess.run([a.python, "-m", "pytest", "-q", "-x", test_id, "-p", "no:cacheprovider"], cwd=root, capture_output=True, text=True, timeout=1200)
                    estado = "detectada" if ctrl.returncode == 0 else "NO CONCLUYENTE (esa prueba falla también sin la mutación)"
                elif r.returncode != 0:
                    estado = "ROTA (falló por otra razón, no por una prueba)"
                else:
                    estado = "SOBREVIVIÓ"
                res = {"mutacion": name, "archivo": rel, "estado": estado, "prueba": failed[0][:160] if failed else (r.stdout + r.stderr)[-200:].replace("\n", " | "), "segundos": round(time.time() - t0, 1)}
                if note:
                    res["equivalente"] = note
                results.append(res)
                print(f"{name:36s} {estado:10s} {res['prueba'] if failed else ''}", flush=True)
            finally:
                path.write_text(src, encoding="utf-8")
    det = sum(r["estado"] == "detectada" for r in results)
    equiv = sum(1 for r in results if r["estado"] != "detectada" and r.get("equivalente"))
    bad = [r for r in results if r["estado"] != "detectada" and not r.get("equivalente")]
    print(f"RESUMEN {det} / {len(results)} detectadas" + (f"  ·  {equiv} equivalente(s) declarada(s)" if equiv else "") + (f"  ·  FALLAN: {', '.join(r['mutacion'] for r in bad)}" if bad else ""))
    if a.out:
        Path(a.out).write_text(json.dumps({"detectadas": det, "total": len(results), "equivalentes": equiv, "resultados": results}, indent=1, ensure_ascii=False), encoding="utf-8")
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
