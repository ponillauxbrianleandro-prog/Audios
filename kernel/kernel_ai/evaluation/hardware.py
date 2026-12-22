"""Auditoría de hardware y entorno: es lo PRIMERO que se hace antes de decidir cuánto entrenar. Solo lectura, sin instalar nada,
sin enviar nada a ningún servicio. Funciona en Linux, macOS, Windows y Android (Termux); lo que no se puede medir se informa como None."""
from __future__ import annotations

import importlib
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

LIBS = ["numpy", "scipy", "PIL", "cv2", "skimage", "torch", "trimesh", "starlette", "uvicorn"]


def _meminfo():
    try:
        kv = {}
        for line in Path("/proc/meminfo").read_text().splitlines():
            k, _, v = line.partition(":")
            kv[k] = int(v.split()[0]) * 1024
        return {"total_gb": round(kv["MemTotal"] / 2**30, 1), "available_gb": round(kv.get("MemAvailable", kv["MemTotal"]) / 2**30, 1)}
    except Exception:
        return {"total_gb": None, "available_gb": None}


def _cpu():
    model, flags = None, set()
    try:
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.startswith("model name") and model is None:
                model = line.split(":", 1)[1].strip()
            elif line.startswith("flags") and not flags:
                flags = set(line.split(":", 1)[1].split())
    except Exception:
        model = platform.processor() or None
    return {"model": model, "logical_cores": os.cpu_count(), "machine": platform.machine(),
            "avx2": "avx2" in flags, "avx512": any(f.startswith("avx512") for f in flags), "amx_bf16": "amx_bf16" in flags}


def _gpu():
    out = {"nvidia_smi": None, "dri_devices": [], "torch_cuda": None}
    exe = shutil.which("nvidia-smi")
    if exe:
        try:
            r = subprocess.run([exe, "--query-gpu=name,memory.total", "--format=csv,noheader"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=10)
            out["nvidia_smi"] = r.stdout.strip() or None
        except Exception:
            pass
    try:
        out["dri_devices"] = sorted(p.name for p in Path("/dev/dri").iterdir())
    except Exception:
        pass
    try:
        import torch
        out["torch_cuda"] = bool(torch.cuda.is_available())
    except Exception:
        pass
    return out


def _libs():
    out = {}
    for name in LIBS:
        try:
            m = importlib.import_module(name)
            out[name] = getattr(m, "__version__", None) or getattr(m, "VERSION", None) or "?"
        except Exception:
            out[name] = None
    return out


def is_termux() -> bool:
    return "com.termux" in os.environ.get("PREFIX", "") or "TERMUX_VERSION" in os.environ


def audit(home: Path | None = None) -> dict:
    """-> informe del equipo + nivel recomendado de entrenamiento. `tier`:
    gpu         hay GPU utilizable por torch: se puede subir resolución y tamaño de modelo
    cpu_medium  ≥ 8 núcleos y ≥ 16 GB
    cpu_small   el resto con torch instalado (es el caso de esta máquina de pruebas)
    inference   sin torch (p. ej. Termux): solo pintar, analizar e investigar; el entrenamiento se hace en otro equipo."""
    libs = _libs()
    cpu, mem, gpu = _cpu(), _meminfo(), _gpu()
    home = Path(home) if home else Path.home()
    try:
        disk = round(shutil.disk_usage(home).free / 2**30, 1)
    except Exception:
        disk = None
    cores, ram = cpu["logical_cores"] or 1, mem["total_gb"] or 0
    if libs.get("torch") and (gpu["torch_cuda"] or gpu["nvidia_smi"]):
        tier = "gpu"
    elif libs.get("torch") and cores >= 8 and ram >= 16:
        tier = "cpu_medium"
    elif libs.get("torch"):
        tier = "cpu_small"
    else:
        tier = "inference"
    plan = {"gpu": {"max_side": 256, "batch": 256, "steps": 6000},
            "cpu_medium": {"max_side": 128, "batch": 128, "steps": 4000},
            "cpu_small": {"max_side": 128, "batch": 128, "steps": 1500},
            "inference": {"max_side": 128, "batch": 0, "steps": 0}}[tier]
    return {"kind": "measured", "platform": {"system": platform.system(), "release": platform.release(), "python": sys.version.split()[0],
                                               "termux": is_termux()},
            "cpu": cpu, "memory": mem, "gpu": gpu, "disk_free_gb": disk, "libs": libs, "tier": tier, "training_plan": plan,
            "notes": ["Las cifras de rendimiento de este equipo son una línea base, no requisitos mínimos.",
                      "Sin GPU, el entrenamiento es de escala chica (imágenes de 128 px, minutos); modelos más grandes corren en otro equipo."]}
