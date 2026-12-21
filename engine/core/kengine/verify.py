"""verify: ejecuta comprobaciones reales y promueve estados en TOOL_MANIFEST.json solo con evidencia.

Las comprobaciones viven en checks_*.py y se registran con @check (ver registry.py). Los resultados se acumulan en
engine/QA/results.json (una corrida parcial con --only no borra las filas de las demás) y de ahí sale QA_REPORT.md.
"""
from __future__ import annotations

import importlib
import json
import time
from pathlib import Path

from . import env, godot, manifest
from .registry import CHECKS

MODULES = ["checks_core", "checks_3d"]  # se amplía con audio, rojo, inspección, rendimiento...
STORE = env.ENGINE / "QA" / "results.json"


def _load_checks() -> None:
    for m in MODULES:
        importlib.import_module(f"{__package__}.{m}")


def run(quick: bool = False, only: list[str] | None = None) -> dict:
    _load_checks()
    rows, failed = [], 0
    for tool, checks in CHECKS.items():
        if only and tool not in only:
            continue
        results = []
        for name, fn, is_quick in checks:
            if quick and not is_quick:
                continue
            t0 = time.time()
            try:
                ok, note, evid = fn()
            except Exception as e:  # noqa: BLE001
                ok, note, evid = False, f"EXCEPCIÓN: {type(e).__name__}: {e}", []
            results.append({"tool": tool, "check": name, "ok": bool(ok), "note": note[:300], "seconds": round(time.time() - t0, 1),
                            "mode": "quick" if quick else "full",
                            "evidence": [str(Path(e).resolve().relative_to(env.REPO)) for e in evid if Path(e).exists()]})
        if not results:
            continue
        rows += results
        bad = [r for r in results if not r["ok"]]
        failed += len(bad)
        full_ran = len(results) == len(checks)
        if not bad and full_ran:  # 'verified' exige la batería completa de la herramienta
            manifest.set_tool(tool, status="verified", evidence=sorted({e for r in results for e in r["evidence"]}), last_failure=None)
        elif bad:
            manifest.set_tool(tool, last_failure=[f"{r['check']}: {r['note']}" for r in bad])
    _write_report(rows)
    return {"failed": failed, "rows": rows, "summary": {"total": len(rows), "failed": failed,
                                                     "by_tool": {t: all(r["ok"] for r in rows if r["tool"] == t) for t in {r["tool"] for r in rows}}}}


def _write_report(rows: list) -> None:
    store = json.loads(STORE.read_text()) if STORE.exists() else {"rows": {}}
    stamp = time.strftime("%Y-%m-%d %H:%M:%SZ", time.gmtime())
    for r in rows:
        store["rows"][f"{r['tool']}::{r['check']}"] = {**r, "at": stamp}
    store["updated"] = stamp
    STORE.parent.mkdir(parents=True, exist_ok=True)
    STORE.write_text(json.dumps(store, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    allrows = sorted(store["rows"].values(), key=lambda r: (r["tool"], r["check"]))
    lines = ["# QA_REPORT (acumulado por `engine verify`; una corrida parcial solo actualiza sus filas)", "",
             f"Última corrida: {stamp} · Godot: {godot.version() if env.GODOT.exists() else 'n/d'}", "",
             f"Filas: {len(allrows)} · OK: {sum(r['ok'] for r in allrows)} · fallan: {sum(not r['ok'] for r in allrows)}", "",
             "| Herramienta | Comprobación | Resultado | Nota | s | Fecha |", "|---|---|---|---|---|---|"]
    for r in allrows:
        lines.append(f"| {r['tool']} | {r['check']} | {'✅' if r['ok'] else '❌'} | {r['note'][:140].replace('|', '/')} | {r['seconds']} | {r['at'][:10]} |")
    (env.ENGINE / "docs" / "QA_REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
