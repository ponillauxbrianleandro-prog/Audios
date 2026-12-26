"""Material Maker (MIT) en modo CLI: exporta materiales .ptex a mapas PNG con el Godot fijado del motor.

Material Maker 1.8-dev usa shaders de cómputo (RenderingDevice), así que NO funciona con el render GL Compatibility:
necesita Vulkan; aquí corre por software con lavapipe (paquete mesa-vulkan-drivers) bajo Xvfb.

Parche local (engine/patches/material-maker/0001-wait-rendering-device.patch): en el modo CLI el RenderingDevice local
se crea en un hilo mientras la exportación ya empezó; con una GPU de software el hilo tarda más y los primeros shaders
de cómputo se compilaban contra `null` ("Cannot call method 'shader_compile_spirv_from_source' on a null value"),
dejando mapas de normales planos en ~5 de cada 6 ejecuciones. El parche espera (máx. 60 s) a que exista el dispositivo.
`ensure_patched()` lo aplica de forma idempotente sobre la copia en /opt/kernel-engine y falla en voz alta si el texto
de upstream cambió (el commit está fijado, así que no debería).
"""
from __future__ import annotations

import time
from pathlib import Path

from . import env

MM_DIR = env.HOME / "material-maker"
MM_COMMIT = "8ab66fa760e241a125cfcacf54a204778d349f51"
PATCH_MARK = "# kengine-patch: wait-rendering-device"
_ANCHOR = "\t\tawait export_files(expanded_files, output_dir, target, output_file, image_size)\n"
_PATCH = (PATCH_MARK + " (upstream race: the local RenderingDevice is created in a thread\n"
          "\t\t# while the export starts at once; without this the first compute shaders compile against null)\n"
          "\t\tvar kengine_t0 : int = Time.get_ticks_msec()\n"
          "\t\twhile mm_renderer.rendering_device == null and Time.get_ticks_msec() - kengine_t0 < 60000:\n"
          "\t\t\tawait get_tree().process_frame\n"
          "\t\tif mm_renderer.rendering_device == null:\n"
          "\t\t\tprint(\"ERROR: no RenderingDevice available (Vulkan required)\")\n"
          "\t\t\tget_tree().quit(2)\n"
          "\t\t\treturn\n")

# Firmas de que el exportador compiló shaders contra un dispositivo inexistente / shader inválido (resultado no confiable).
FAILURE_SIGNATURES = ("SCRIPT ERROR", "buffer is invalid", "Rendering with invalid shader", "Failed to update buffer",
                      "no RenderingDevice available")


def ensure_patched(mm_dir: Path | None = None) -> str:
    """Aplica (idempotente) el parche de espera del RenderingDevice. Devuelve 'applied' | 'already'."""
    f = (mm_dir or MM_DIR) / "parse_args.gd"
    s = f.read_text()
    if PATCH_MARK in s:
        return "already"
    if s.count(_ANCHOR) != 1:
        raise RuntimeError(f"{f}: el texto de upstream cambió; el parche 0001 no aplica (commit esperado {MM_COMMIT})")
    f.write_text(s.replace(_ANCHOR, "\t\t" + _PATCH + _ANCHOR))
    return "applied"


def _run_once(ptex: Path, out_dir: Path, size: int, target: str, timeout: int) -> tuple[bool, list[str], str, float]:
    cmd = [env.GODOT, "--rendering-driver", "vulkan", "--path", MM_DIR, "--export-material", "--target", target,
           "--output-dir", out_dir, "--size", str(size), ptex]
    lvp = Path("/usr/share/vulkan/icd.d/lvp_icd.json")
    t0 = time.time()
    r = env.run(env.with_xvfb(cmd, "1280x800"), timeout=timeout, env=env.tool_env({"VK_ICD_FILENAMES": str(lvp)} if lvp.exists() else None))
    raw = r.stdout + r.stderr
    log = env.clean(raw)
    files = sorted(p for p in out_dir.glob(ptex.stem + "*") if p.is_file())
    return any(p.suffix == ".png" for p in files), [str(p) for p in files], log, round(time.time() - t0, 2)


def export_material(ptex, out_dir, *, size: int = 512, target: str = "Godot/Godot 4 Standard", timeout: int = 900,
                    attempts: int = 3) -> dict:
    """Exporta `ptex` → PNG en `out_dir`. Reintenta (máx. `attempts`) si el log trae firmas de fallo del renderizador,
    porque un PNG exportado en esas condiciones puede ser un mapa plano que parece válido."""
    ptex, out_dir = Path(ptex).resolve(), Path(out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    patched = ensure_patched()
    ok = False
    files: list[str] = []
    log = ""
    secs = 0.0
    used = 0
    for used in range(1, attempts + 1):
        ok, files, log, secs = _run_once(ptex, out_dir, size, target, timeout)
        if not ok or not any(sig in log for sig in FAILURE_SIGNATURES):
            break   # sin PNG (entrada inválida: no tiene sentido reintentar) o ejecución limpia
    clean = ok and not any(sig in log for sig in FAILURE_SIGNATURES)
    return {"ok": clean, "files": files, "seconds": secs, "attempts": used, "patch": patched, "log": log[-1500:]}
