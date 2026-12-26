"""Comprobación funcional del MCP de Godot (Fulviuus, MIT) contra un proyecto real bajo pantalla virtual."""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from mcp_client import McpClient  # noqa: E402


def _text(r) -> str:
    return "".join(x.get("text", "") for x in r.get("content", []) if x.get("type") == "text")


def run(project_src: str, mcp_dir: str, godot: str, out_dir: str) -> dict:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="mcpchk_"))
    proj = tmp / "p"
    shutil.copytree(project_src, proj, ignore=shutil.ignore_patterns(".godot", "reports", "addons"))
    (proj / "bad.gd").write_text("extends Node\nfunc _ready(:\n\tprint('x'\n")
    c = McpClient(["xvfb-run", "-a", "-s", "-screen 0 1280x720x24", "node", f"{mcp_dir}/dist/index.js"],
                  env={"GODOT_PATH": godot, "GODOT_MCP_ADVANCED": "0", "LIBGL_ALWAYS_SOFTWARE": "1"})
    steps, ok = [], True

    def step(name, fn, expect):
        nonlocal ok
        try:
            t = _text(fn())
            good = expect(t)
        except Exception as e:  # noqa: BLE001
            t, good = f"EXCEPCIÓN: {e}", False
        ok &= good
        steps.append({"step": name, "ok": good, "out": t[:300]})

    try:
        c.initialize()
        tools = c.tools()
        steps.append({"step": "tools/list", "ok": len(tools) == 28, "out": f"{len(tools)} herramientas"})
        ok &= len(tools) == 28
        P = {"project_root": str(proj)}
        step("project_info", lambda: c.call("godot_project_info", P), lambda t: "Engine version: 4.8" in t)
        step("validate_script válido", lambda: c.call("godot_validate_script", {**P, "script": "res://main.gd"}), lambda t: "no errors" in t)
        step("validate_script detecta error", lambda: c.call("godot_validate_script", {**P, "script": "res://bad.gd"}), lambda t: "Parse Error" in t)
        step("build/import", lambda: c.call("godot_build", P, timeout=300), lambda t: "Import succeeded" in t)
        step("install_bridge", lambda: c.call("godot_install_bridge", P), lambda t: "Installed" in t)
        step("run live", lambda: c.call("godot_run", {**P, "live": True, "extra_args": ["--rendering-driver", "opengl3"]}, timeout=180), lambda t: "Launched" in t)
        time.sleep(6)
        step("scene_tree", lambda: c.call("godot_scene_tree", {"max_depth": 3}), lambda t: "Node3D" in t and "Camera3D" in t)
        step("engine_info", lambda: c.call("godot_engine_info", {}), lambda t: "4-stable" in t or '"minor":8' in t)
        step("eval", lambda: c.call("godot_eval", {"expression": "get_tree().current_scene.get_child_count()"}), lambda t: t.strip() == "4")
        shot = out / "mcp_screenshot.png"
        step("screenshot", lambda: c.call("godot_screenshot", {"output": str(shot), "embed": False}), lambda t: "Captured" in t and shot.exists())
        step("stop", lambda: c.call("godot_stop", {}), lambda t: "Stopped" in t)
    finally:
        c.close()
        shutil.rmtree(tmp, ignore_errors=True)
    (out / "mcp_godot_transcript.json").write_text(json.dumps(steps, indent=2, ensure_ascii=False))
    return {"ok": ok, "steps": steps, "evidence": [str(out / "mcp_screenshot.png"), str(out / "mcp_godot_transcript.json")]}
