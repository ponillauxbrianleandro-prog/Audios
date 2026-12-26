"""Genera los manifiestos y documentos derivados del motor a partir de una sola fuente de verdad (TOOL_MANIFEST.json,
versions.lock.json, requirements.lock.txt, QA/results.json y el registro de comprobaciones). Se vuelve a ejecutar tras cada verify:
  engine manifests
Produce: manifest/{DEPENDENCY,LICENSE}_MANIFEST.json, PROJECT_STATUS.json, QA_CRITERIA.json y docs/INSTALL_LOG.md.
"""
from __future__ import annotations

import importlib
import json
import time
from pathlib import Path

from . import env, manifest
from .registry import CHECKS

MAN = env.ENGINE / "manifest"
DOCS = env.ENGINE / "docs"
NOW = lambda: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())   # noqa: E731


def _lock() -> dict:
    return json.loads((env.ENGINE / "versions.lock.json").read_text(encoding="utf-8"))


def _requirements(name: str = "requirements.lock.txt") -> dict[str, str]:
    out = {}
    for ln in (env.ENGINE / name).read_text().splitlines():
        if "==" in ln and not ln.startswith("#"):
            n, v = ln.split("==", 1)
            out[n.strip()] = v.strip()
    return out


def dependency_manifest() -> dict:
    lock = _lock()
    return {"schema_version": 1, "generated_at": NOW(),
            "system_apt": lock["apt"],
            "binaries": {k: {"version": lock[k].get("version"), "url": lock[k]["url"], "sha256": lock[k]["sha256"], "sha256_origin": lock[k].get("sha256_origin")}
                         for k in ("godot", "export_templates", "blender", "ucupaint")},
            "python": {"interpreter": lock["python"]["interpreter"], "pinned": _requirements(), "requirements_sha256": lock["python"].get("requirements_sha256"),
                       "torch": {"index": lock["python"]["torch"]["index"], "pinned": _requirements("requirements.torch.txt"), "requirements_sha256": lock["python"]["torch"].get("requirements_sha256")}},
            "cargo": lock["cargo"], "godot_mcp": lock["godot_mcp"], "material_maker": lock["material_maker"], "whisper_model": lock["whisper"],
            "install_prefix": lock["prefix_default"], "recipe": "engine/bootstrap.sh"}


def license_manifest() -> dict:
    tools = manifest.load()["tools"]
    rows = {}
    for tid, t in sorted(tools.items()):
        rows[tid] = {"status": t.get("status"), "decision": t.get("decision"), "license": t.get("license"),
                     "license_verified": t.get("license_verified"), "license_evidence": t.get("license_evidence"), "weights_license": t.get("weights_license")}
    unknown = [k for k, v in rows.items() if v["decision"] == "adopt" and not v["license"]]
    return {"schema_version": 1, "generated_at": NOW(),
            "rules": ["La licencia del código y la de los pesos de un modelo se verifican por separado.", "Sin licencia verificable = no se adopta ni se redistribuye.",
                      "Los add-ons GPL (Ucupaint) se usan como proceso/instalación aparte, sin enlazarlos con código propio."],
            "adopted_without_license_info": unknown, "tools": rows}


def qa_criteria() -> dict:
    from . import verify
    verify._load_checks()
    prof = json.loads((env.ENGINE / "audio" / "qa" / "profiles.json").read_text(encoding="utf-8"))
    return {"schema_version": 1, "generated_at": NOW(),
            "principle": "Nada pasa a 'verified' sin salida real inspeccionada, controles negativos cuando son posibles y evidencia en engine/QA/evidence/.",
            "checks": {tool: [{"name": n, "quick": q} for (n, _fn, q) in lst] for tool, lst in CHECKS.items()},
            "audio_qa_profiles": prof,
            "visual": {"orthographic_mirror_iou_min": 0.97, "view_difference_iou_max": 0.85},
            "performance": {"note": "presupuestos de diseño orientativos (no medidos en hardware real)", "budgets": json.loads(json.dumps(__import__("kengine.perf", fromlist=["BUDGETS"]).BUDGETS))},
            "status_meaning": {"selected": "elegida", "installed": "instalada", "integrated": "conectada al motor", "tested": "probada con evidencia parcial u omisiones",
                               "verified": "batería completa sin fallos ni omisiones", "deferred": "pospuesta con motivo", "blocked": "bloqueada por algo externo", "rejected": "descartada con motivo"}}


def project_status() -> dict:
    tools = manifest.load()["tools"]
    by: dict[str, list[str]] = {}
    for tid, t in tools.items():
        by.setdefault(t.get("status", "selected"), []).append(tid)
    res = {}
    f = env.ENGINE / "QA" / "results.json"
    if f.exists():
        rows = json.loads(f.read_text(encoding="utf-8"))["rows"]
        res = {"checks_total": len(rows), "passed": sum(1 for r in rows.values() if r["ok"] is True), "failed": sum(1 for r in rows.values() if r["ok"] is False),
               "skipped": sum(1 for r in rows.values() if r["ok"] is None)}
    return {"schema_version": 1, "generated_at": NOW(), "tools_by_status": {k: sorted(v) for k, v in by.items()}, "counts": {k: len(v) for k, v in by.items()}, "qa": res,
            "stages": {"1_engine": "hecho y verificado (ver QA_REPORT.md)", "2_kernel": "hecho: pintor por trazos/píxeles, cápsulas de estilo, aprendizaje, benchmark B0 (engine/QA/evidence/kernel-b0)",
                       "3_app": "hecha: servidor local + interfaz web + CLI + MCP + segundo plano; exportadores Roblox (Rojo) y Godot 2D/3D/híbrido; ejecutable de Linux y rueda verificados (kernel/packaging/README.md); Windows, macOS y Android preparados SIN verificar"},
            "honest_limits": ["sin GPU: render por software y entrenamiento a escala chica", "Roblox Studio no corre en Linux: pruebas con Rojo + Lune + simulación",
                              "exportación Windows/Android no ejecutada aquí (solo cabecera PE / apksigner)", "ElevenLabs sin clave: solo cliente probado contra servidor simulado",
                              "ACE-Step 1.5 diferido (GPU), Stable Audio Open Small bloqueado (token HF)", "SHA-256 de Godot fijado por primera descarga (sin SUMS oficial accesible)",
                              "Kernel: ejecutables de Windows/macOS y Termux (Android) preparados sin verificar; el flujo de GitHub Actions nunca corrió",
                              "Juegos de Godot de Kernel: el robot prueba que se pueden terminar, no que sean divertidos; color y luz medidos solo por software; sin GPU real"]}


def install_log() -> str:
    tools = manifest.load()["tools"]
    L = ["# INSTALL_LOG — cómo se ensambló y cómo se usa cada herramienta", "",
         "> Generado por `engine manifests` desde `manifest/TOOL_MANIFEST.json`. Receta reproducible: `engine/bootstrap.sh` (versiones y SHA-256 en `engine/versions.lock.json`).", "",
         "| Herramienta | Estado | Versión | Licencia | Rol | Notas (cómo se instaló / se usa / límites) |", "|---|---|---|---|---|---|"]
    order = ["verified", "tested", "installed", "integrated", "selected", "blocked", "deferred", "rejected"]
    for st in order:
        for tid, t in sorted(tools.items()):
            if t.get("status") != st:
                continue
            note = (t.get("notes") or "").replace("|", "\\|").replace("\n", " ")
            L.append(f"| {tid} | {st} | {t.get('version', '')} | {t.get('license', '')} | {t.get('role', '')} | {note} |")
    return "\n".join(L) + "\n"


def write_all() -> list[str]:
    MAN.mkdir(parents=True, exist_ok=True)
    out = []
    for name, data in (("DEPENDENCY_MANIFEST.json", dependency_manifest()), ("LICENSE_MANIFEST.json", license_manifest()),
                       ("QA_CRITERIA.json", qa_criteria()), ("PROJECT_STATUS.json", project_status())):
        (MAN / name).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        out.append(f"engine/manifest/{name}")
    (DOCS / "INSTALL_LOG.md").write_text(install_log(), encoding="utf-8")
    out.append("engine/docs/INSTALL_LOG.md")
    return out
