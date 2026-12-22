"""Segundo plano: que Kernel arranque solo y siga trabajando con la ventana cerrada.

Hay dos niveles:
  · `kernel serve --daemon` / `kernel stop`: lo deja corriendo desatendido ahora (sin tocar el sistema; ver cli.py);
  · este módulo: genera el «arranque automático» propio de cada sistema (systemd de usuario, launchd, Programador de tareas, Termux:Boot).

Escribir el archivo y ACTIVARLO son dos pasos: `install` solo escribe (o con `dry_run` solo muestra); activar es una orden aparte (`--enable`)
porque cambia el sistema de la persona.

Estado de verificación (se dice tal cual): el texto de systemd se genera y se valida con `systemd-analyze verify` donde exista; macOS, Windows y
Termux se generan con la sintaxis documentada de cada sistema y NO se probaron en esas máquinas."""
from __future__ import annotations

import os
import plistlib
import shutil
import subprocess
import sys
from pathlib import Path

from .core import paths

UNIT = "kernel.service"
LABEL = "com.kernel-ai.kernel"
TASK = "Kernel AI"


def detect() -> str:
    if os.environ.get("TERMUX_VERSION") or "com.termux" in os.environ.get("PREFIX", "") or "com.termux" in str(Path.home()):
        return "termux"
    if sys.platform.startswith("win"):
        return "windows"
    if sys.platform == "darwin":
        return "macos"
    return "linux"


def command(*, lan: bool = False, port: int | None = None, host: str | None = None, daemon: bool = False, pythonw: bool = False) -> list[str]:
    """Orden que arranca el servidor. En una instalación empaquetada (PyInstaller) el ejecutable ya es la CLI."""
    exe = sys.executable
    if pythonw and os.name == "nt":
        w = Path(exe).with_name("pythonw.exe")
        exe = str(w) if w.exists() else exe
    base = [exe] if getattr(sys, "frozen", False) else [exe, "-m", "kernel_ai.cli"]
    cmd = base + ["serve"]
    if daemon:
        cmd.append("--daemon")
    if lan:
        cmd.append("--lan")
    if host:
        cmd += ["--host", host]
    if port:
        cmd += ["--port", str(int(port))]
    return cmd


def _sd_quote(arg: str) -> str:
    return '"' + arg.replace("\\", "\\\\").replace('"', '\\"') + '"' if any(c in arg for c in ' \t"\'\\') else arg


def systemd_unit(*, lan: bool = False, port: int | None = None) -> str:
    cmd = " ".join(_sd_quote(a) for a in command(lan=lan, port=port))
    return f"""[Unit]
Description=Kernel (IA de arte local)
After=network.target

[Service]
Type=simple
ExecStart={cmd}
Restart=on-failure
RestartSec=5
Environment=PYTHONUNBUFFERED=1
# Los datos de la persona viven en ~/.kernel (o KERNEL_HOME): actualizar o reinstalar Kernel no los toca.

[Install]
WantedBy=default.target
"""


def launchd_plist(*, lan: bool = False, port: int | None = None) -> str:
    log = str(paths.sub("logs") / "server.out")
    return plistlib.dumps({"Label": LABEL, "ProgramArguments": command(lan=lan, port=port), "RunAtLoad": True, "KeepAlive": {"SuccessfulExit": False},
                           "StandardOutPath": log, "StandardErrorPath": log, "ProcessType": "Background"}).decode("utf-8")


def windows_task_command(*, lan: bool = False, port: int | None = None) -> list[str]:
    inner = " ".join('"' + a + '"' if " " in a else a for a in command(lan=lan, port=port, pythonw=True))
    return ["schtasks", "/Create", "/TN", TASK, "/SC", "ONLOGON", "/RL", "LIMITED", "/TR", inner, "/F"]


def termux_boot_script(*, lan: bool = False, port: int | None = None) -> str:
    cmd = " ".join(shlex_quote(a) for a in command(lan=lan, port=port, daemon=True))
    return f"""#!/data/data/com.termux/files/usr/bin/sh
# Requiere la app Termux:Boot. Mantiene el teléfono despierto mientras Kernel trabaja.
termux-wake-lock
{cmd}
"""


def shlex_quote(s: str) -> str:
    import shlex
    return shlex.quote(s)


def plan(target: str | None = None, *, lan: bool = False, port: int | None = None) -> dict:
    """Qué se escribiría y qué hay que ejecutar para activarlo. No toca nada."""
    t = target or detect()
    home = Path.home()
    if t == "linux":
        return {"target": t, "file": home / ".config" / "systemd" / "user" / UNIT, "text": systemd_unit(lan=lan, port=port), "mode": 0o644,
                "enable": [["systemctl", "--user", "daemon-reload"], ["systemctl", "--user", "enable", "--now", UNIT]],
                "disable": [["systemctl", "--user", "disable", "--now", UNIT], ["systemctl", "--user", "daemon-reload"]],
                "verified": "texto validado con systemd-analyze cuando está disponible; no se activó en un systemd real en esta máquina de pruebas"}
    if t == "macos":
        return {"target": t, "file": home / "Library" / "LaunchAgents" / f"{LABEL}.plist", "text": launchd_plist(lan=lan, port=port), "mode": 0o644,
                "enable": [["launchctl", "load", "-w", str(home / "Library" / "LaunchAgents" / f"{LABEL}.plist")]],
                "disable": [["launchctl", "unload", "-w", str(home / "Library" / "LaunchAgents" / f"{LABEL}.plist")]],
                "verified": "sin probar en macOS"}
    if t == "windows":
        return {"target": t, "file": None, "text": " ".join(windows_task_command(lan=lan, port=port)), "mode": None, "enable": [windows_task_command(lan=lan, port=port)],
                "disable": [["schtasks", "/Delete", "/TN", TASK, "/F"]], "verified": "sin probar en Windows"}
    if t == "termux":
        return {"target": t, "file": home / ".termux" / "boot" / "kernel-ai", "text": termux_boot_script(lan=lan, port=port), "mode": 0o755, "enable": [], "disable": [],
                "verified": "sin probar en Android/Termux; hace falta la app Termux:Boot"}
    raise ValueError(f"sistema desconocido: {t}")


def install(target: str | None = None, *, lan: bool = False, port: int | None = None, enable: bool = False, dry_run: bool = False) -> dict:
    p = plan(target, lan=lan, port=port)
    out = {"target": p["target"], "file": str(p["file"]) if p["file"] else None, "written": False, "enabled": False, "commands": [], "verified": p["verified"], "text": p["text"]}
    if dry_run:
        return out
    if p["file"] is not None:
        f: Path = p["file"]
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(p["text"], encoding="utf-8")
        if p["mode"]:
            f.chmod(p["mode"])
        out["written"] = True
    if enable:
        for c in p["enable"]:
            if shutil.which(c[0]) is None:
                out["commands"].append({"cmd": c, "ok": False, "note": f"no está {c[0]} en esta máquina"})
                break
            r = subprocess.run(c, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
            out["commands"].append({"cmd": c, "ok": r.returncode == 0, "note": (r.stderr or r.stdout).strip()[-300:]})
            if r.returncode != 0:
                break
        out["enabled"] = bool(out["commands"]) and all(c["ok"] for c in out["commands"])
    return out


def uninstall(target: str | None = None, *, disable: bool = True) -> dict:
    p = plan(target)
    out = {"target": p["target"], "removed": False, "commands": []}
    if disable:
        for c in p["disable"]:
            if shutil.which(c[0]) is None:
                continue
            r = subprocess.run(c, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
            out["commands"].append({"cmd": c, "ok": r.returncode == 0})
    if p["file"] is not None and Path(p["file"]).exists():
        Path(p["file"]).unlink()
        out["removed"] = True
    return out
